"""Benchmark loading, process-based execution, and persistent results."""
from collections import Counter
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, label TEXT NOT NULL,
    candidate_sha256 TEXT NOT NULL, benchmark_sha256 TEXT NOT NULL,
    benchmark_name TEXT NOT NULL, timeout_seconds REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS results (
    run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    task_id TEXT NOT NULL, case_id TEXT NOT NULL, status TEXT NOT NULL
        CHECK(status IN ('pass','fail','error','timeout')),
    weight INTEGER NOT NULL CHECK(weight > 0),
    elapsed_ms REAL NOT NULL, expected_json TEXT NOT NULL,
    actual_json TEXT, diagnostic TEXT NOT NULL,
    PRIMARY KEY (run_id, task_id, case_id)
);
"""

@dataclass(frozen=True)
class Result:
    task_id: str
    case_id: str
    status: str
    weight: int
    elapsed_ms: float
    expected_json: str
    actual_json: str | None
    diagnostic: str

def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)

def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()

def load_benchmark(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("name"), str) or not data.get("tasks"):
        raise ValueError("benchmark must define schema_version: 1, name, and nonempty tasks")
    task_ids = set()
    for task in data["tasks"]:
        task_id = task["id"]
        if not isinstance(task_id, str) or task_id in task_ids or not task_id:
            raise ValueError("task IDs must be unique nonempty strings")
        task_ids.add(task_id)
        if not isinstance(task["function"], str) or not task["function"].isidentifier() or not task["cases"]:
            raise ValueError(f"invalid function or missing cases: {task_id}")
        case_ids = set()
        for case in task["cases"]:
            case_id = case["id"]
            weight = case.get("weight", 1)
            if not isinstance(case_id, str) or not case_id or case_id in case_ids:
                raise ValueError(f"duplicate/invalid case ID: {task_id}/{case_id}")
            if type(weight) is not int or weight < 1 or not isinstance(case["args"], list):
                raise ValueError(f"invalid case weight or args: {task_id}/{case_id}")
            canonical(case["expected"])
            case_ids.add(case_id)
    return data

def invoke(candidate, function, args, timeout):
    worker = Path(__file__).with_name("worker.py")
    request = canonical({"candidate": str(candidate.resolve()), "function": function, "args": args})
    started = time.perf_counter()
    # Store stdout/stderr on disk rather than buffering arbitrarily large output.
    # This is an execution convenience, not containment of hostile code.
    with tempfile.TemporaryDirectory(prefix="agenteval-case-") as work:
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            try:
                completed = subprocess.run(
                    [sys.executable, "-I", str(worker)],
                    input=request.encode("utf-8"), stdout=out, stderr=err,
                    cwd=work, timeout=timeout, check=False,
                )
            except subprocess.TimeoutExpired:
                return "timeout", None, f"case exceeded {timeout:g} seconds", (time.perf_counter() - started) * 1000
            ms = (time.perf_counter() - started) * 1000
            out.seek(0); err.seek(0)
            raw = out.read(65537)
            errors = err.read(1024).decode("utf-8", errors="replace")
            if completed.returncode or len(raw) > 65536:
                return "error", None, f"worker exited {completed.returncode}; {errors}" if completed.returncode else "oversized worker output", ms
            try:
                reply = json.loads(raw)
                if not isinstance(reply, dict) or type(reply.get("ok")) is not bool:
                    raise ValueError("invalid worker envelope")
                if not reply["ok"]:
                    return "error", None, str(reply.get("error", "candidate failed"))[:1200], ms
                canonical(reply["value"])
                return "ok", reply["value"], "", ms
            except (ValueError, TypeError, KeyError) as exc:
                return "error", None, f"invalid worker response: {exc}", ms

def evaluate(candidate, benchmark, timeout=2.0):
    candidate = Path(candidate).resolve()
    if candidate.suffix != ".py" or not candidate.is_file():
        raise ValueError("candidate must be an existing Python file")
    if not 0 < timeout <= 60:
        raise ValueError("case timeout must be between 0 and 60 seconds")
    results = []
    for task in benchmark["tasks"]:
        for case in task["cases"]:
            status, value, diagnostic, elapsed = invoke(candidate, task["function"], case["args"], timeout)
            actual = canonical(value) if status == "ok" else None
            expected = canonical(case["expected"])
            if status == "ok":
                status = "pass" if actual == expected else "fail"
                diagnostic = "" if status == "pass" else "actual value differs from expected"
            results.append(Result(task["id"], case["id"], status, case.get("weight", 1),
                                  elapsed, expected, actual, diagnostic))
    return results

def connect(db):
    conn = sqlite3.connect(db)
    try:
        conn.row_factory = sqlite3.Row
        conn.executescript(SCHEMA)
        return conn
    except BaseException:
        conn.close()
        raise

def record(db, candidate, benchmark_path, benchmark, label, timeout, results):
    run_id = uuid.uuid4().hex
    with closing(connect(db)) as conn, conn:
        conn.execute("INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (run_id, datetime.now(timezone.utc).isoformat(), label, digest(candidate),
                      digest(benchmark_path), benchmark["name"], timeout))
        conn.executemany("""INSERT INTO results VALUES (:run_id, :task_id, :case_id, :status, :weight,
                            :elapsed_ms, :expected_json, :actual_json, :diagnostic)""",
                         [{"run_id": run_id, **asdict(row)} for row in results])
    return run_id

def summarize(rows):
    rows = list(rows)
    counts = Counter(row["status"] for row in rows)
    total = sum(row["weight"] for row in rows)
    earned = sum(row["weight"] for row in rows if row["status"] == "pass")
    elapsed = sum(row["elapsed_ms"] for row in rows)
    return {"cases": len(rows), "passed": counts["pass"], "failed": counts["fail"],
            "errors": counts["error"], "timeouts": counts["timeout"],
            "points_earned": earned, "points_possible": total,
            "score": round(100 * earned / total, 2) if total else 0,
            "elapsed_ms": round(elapsed, 2)}

def get_run(db, run_id=None):
    with closing(connect(db)) as conn:
        run = conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone() if run_id else conn.execute(
            "SELECT * FROM runs ORDER BY created_at DESC LIMIT 1").fetchone()
        if run is None:
            raise ValueError("run not found; run a benchmark first")
        rows = conn.execute("SELECT * FROM results WHERE run_id=? ORDER BY task_id, case_id", (run["id"],)).fetchall()
    return dict(run), [dict(row) for row in rows]

def compare(db, base_id, current_id):
    baseline, base_rows = get_run(db, base_id)
    current, current_rows = get_run(db, current_id)
    if baseline["benchmark_sha256"] != current["benchmark_sha256"]:
        raise ValueError("cannot compare runs from different benchmark versions")
    before = {(r["task_id"],r["case_id"]):r for r in base_rows}
    after = {(r["task_id"],r["case_id"]):r for r in current_rows}
    if before.keys() != after.keys():
        raise ValueError("case sets differ")
    regressions = ["/".join(k) for k in before if before[k]["status"] == "pass" != after[k]["status"]]
    improvements = ["/".join(k) for k in before if before[k]["status"] != "pass" == after[k]["status"]]
    a, b = summarize(base_rows), summarize(current_rows)
    return {"baseline": baseline["label"], "current": current["label"], "baseline_score": a["score"],
            "current_score": b["score"], "score_delta_pp": round(b["score"] - a["score"], 2),
            "regressions": regressions, "improvements": improvements}
