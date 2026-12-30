import json
from pathlib import Path
import subprocess
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
from agenteval.core import compare, connect, evaluate, get_run, load_benchmark, record, summarize
from agenteval.report import render
from dataclasses import asdict

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks/core.json"

class HarnessTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bench = load_benchmark(BENCH)
        cls.good = evaluate(ROOT/"candidates/reference.py", cls.bench)
        cls.bad = evaluate(ROOT/"candidates/flawed.py", cls.bench)

    def test_reference_passes(self):
        stats = summarize(asdict(r) for r in self.good)
        self.assertEqual(stats["cases"],15)
        self.assertEqual(stats["score"],100)
        self.assertEqual(stats["points_possible"],24)

    def test_baseline_discriminates(self):
        stats = summarize(asdict(r) for r in self.bad)
        self.assertLess(stats["score"],50)
        self.assertGreater(stats["errors"],0)
        self.assertGreater(stats["failed"],0)

    def test_timeout_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"slow.py"
            p.write_text("import time\ndef run(x):\n    if x == 1: time.sleep(10)\n    return x\n")
            results = evaluate(p, {"tasks":[{"id":"slow","function":"run","cases":[
                {"id":"timeout","args":[1],"expected":1},{"id":"next","args":[2],"expected":2}]}]}, .4)
            self.assertEqual([r.status for r in results],["timeout","pass"])

    def test_database_and_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"history.db"
            a = record(db,ROOT/"candidates/flawed.py",BENCH,self.bench,"<script>",2,self.bad)
            b = record(db,ROOT/"candidates/reference.py",BENCH,self.bench,"reference",2,self.good)
            comparison = compare(db,a,b)
            self.assertGreater(comparison["score_delta_pp"],0)
            self.assertFalse(comparison["regressions"])
            self.assertTrue(comparison["improvements"])
            self.assertTrue(compare(db,b,a)["regressions"])
            run, rows = get_run(db,a)
            html = render(run,rows)
            self.assertIn("&lt;script&gt;",html)
            self.assertNotIn("<script>",html)

    def test_database_handles_closed(self):
        # Keep strong references to detect leaked connections even on Linux,
        # where unlinking a database can succeed despite an open handle.
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"release.db"
            retained = []
            def track(path):
                connection = connect(path)
                retained.append(connection)
                return connection
            with patch("agenteval.core.connect", side_effect=track), patch(
                    "agenteval.__main__.connect", side_effect=track):
                from agenteval.__main__ import main
                run_id = record(db,ROOT/"candidates/reference.py",BENCH,self.bench,
                                "reference",2,self.good)
                self.assertEqual(len(get_run(db,run_id)[1]),15)
                self.assertEqual(compare(db,run_id,run_id)["score_delta_pp"],0)
                self.assertEqual(main(["--db",str(db),"list"]),0)
            self.assertGreaterEqual(len(retained),5)
            try:
                for connection in retained:
                    with self.assertRaises(sqlite3.ProgrammingError):
                        connection.execute("SELECT 1")
            finally:
                for connection in retained:
                    connection.close()
            db.unlink()
            self.assertFalse(db.exists())

    def test_cli_entry_point(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"run.db"
            cmd = [sys.executable,"-m","agenteval","--db",str(db)]
            process = subprocess.run(cmd+["run","--candidate","candidates/reference.py","--label","test","--min-score","100"],
                                     cwd=ROOT, check=True, capture_output=True, text=True)
            self.assertEqual(json.loads(process.stdout)["score"],100)
            output = Path(tmp)/"scorecard.html"
            subprocess.run(cmd+["report","--output",str(output)],cwd=ROOT,check=True,capture_output=True)
            self.assertIn("100.0%",output.read_text())
            failure = subprocess.run(cmd+["run","--candidate","candidates/flawed.py","--label","bad","--min-score","80"],
                                     cwd=ROOT,capture_output=True)
            self.assertEqual(failure.returncode,2)

    def test_duplicate_case_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"bad.json"
            example={"schema_version":1,"name":"bad","tasks":[{"id":"x","function":"f","cases":[
                {"id":"same","args":[],"expected":0},{"id":"same","args":[],"expected":1}]}]}
            p.write_text(json.dumps(example))
            with self.assertRaises(ValueError):
                load_benchmark(p)

if __name__ == "__main__":
    unittest.main()
