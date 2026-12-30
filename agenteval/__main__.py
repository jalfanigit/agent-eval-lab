"""Command-line interface for AgentEval Lab."""
import argparse
from contextlib import closing
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3
import sys
from .core import compare, evaluate, get_run, load_benchmark, record, summarize, connect
from .report import write_report

def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m agenteval", description=__doc__)
    parser.add_argument("--db", default="runs/evaluation.sqlite3", help="SQLite database path")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="evaluate a trusted candidate")
    run.add_argument("--candidate", required=True)
    run.add_argument("--benchmark", default="benchmarks/core.json")
    run.add_argument("--label", required=True)
    run.add_argument("--timeout", default=2.0, type=float)
    run.add_argument("--min-score", default=None, type=float, help="return 2 below threshold")
    report = sub.add_parser("report", help="render HTML for latest or selected run")
    report.add_argument("--run-id")
    report.add_argument("--output", default="runs/scorecard.html")
    listing = sub.add_parser("list", help="list recorded run IDs and scores")
    comparison = sub.add_parser("compare", help="compare two runs of the same benchmark")
    comparison.add_argument("baseline")
    comparison.add_argument("current")
    args = parser.parse_args(argv)
    try:
        db = Path(args.db)
        if args.command == "run":
            if args.min_score is not None and not 0 <= args.min_score <= 100:
                raise ValueError("min-score must be between 0 and 100")
            db.parent.mkdir(parents=True, exist_ok=True)
            benchmark = load_benchmark(args.benchmark)
            results = evaluate(args.candidate, benchmark, args.timeout)
            run_id = record(db, args.candidate, args.benchmark, benchmark, args.label, args.timeout, results)
            summary = summarize([asdict(row) for row in results])
            print(json.dumps({"run_id": run_id, "label": args.label, **summary}, indent=2))
            return 2 if args.min_score is not None and summary["score"] < args.min_score else 0
        if not db.is_file():
            raise ValueError("database does not exist; run a benchmark first")
        if args.command == "report":
            saved, rows = get_run(db, args.run_id)
            write_report(args.output, saved, rows)
            print(f"Report: {Path(args.output).resolve()}")
        elif args.command == "compare":
            print(json.dumps(compare(db, args.baseline, args.current), indent=2))
        else:
            with closing(connect(db)) as conn:
                ids = [r["id"] for r in conn.execute("SELECT id FROM runs ORDER BY created_at")]
            for run_id in ids:
                saved, rows = get_run(db, run_id)
                print(json.dumps({"run_id": run_id, "label": saved["label"], "score": summarize(rows)["score"]}))
        return 0
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
