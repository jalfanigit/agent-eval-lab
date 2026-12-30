# AgentEval Lab
**A reproducible, evidence-based evaluation harness for coding-agent outputs.**

AgentEval Lab tests trusted Python implementations against deterministic synthetic requirements, persists case-level evidence in SQLite, and produces a clean, portable HTML scorecard. It demonstrates evaluation design, structured diagnostics, traceability, regression analysis, and CI quality gates without paid APIs or external packages.

> **Provenance:** This is an original AI-assisted portfolio demonstration prepared for Jules Alfani in December 2026. The initial implementation, fixtures, and documentation were generated with AI assistance. It is not prior employer work, a production deployment, an assessment submission, or a claim of independently authored code. Jules can review, run and expand it; future contributions should be described accurately.

## What it evaluates

| Synthetic task | Requirement | Important edge cases |
|---|---|---|
| Interval merge | Merge sorted/unsorted overlapping or touching integer intervals | Empty, contained, touching, negative |
| Request deduplication | Preserve first valid record per case-sensitive ID | Missing ID, empty, duplicate ordering |
| Latency percentile | Nearest-rank percentile over numeric observations | Empty, unsorted, tail outlier |

Each case earns its integer weight only on exact JSON equality. We intentionally weight edge cases more heavily. A case is recorded as pass, fail, runtime error, or timeout. This is a **functional test score, not an LLM quality score** or general statistical benchmark.

## Quickstart (Windows, WSL, Linux, macOS)

Requires Python 3.11+, with no dependencies to install. Open a terminal at the repository root. Use `python3` or `py -3` if your system lacks `python`.

```sh
python -m unittest discover -s tests -v
python -m agenteval run --candidate candidates/flawed.py --label baseline
python -m agenteval run --candidate candidates/reference.py --label reference --min-score 100
python -m agenteval list
python -m agenteval report --output runs/scorecard.html
```

Open `runs/scorecard.html` in your browser. Use the IDs printed by the list command to compare the two runs:

```sh
python -m agenteval compare BASELINE_RUN_ID REFERENCE_RUN_ID
python -m agenteval report --run-id BASELINE_RUN_ID --output runs/baseline.html
```

Replace placeholders with actual run IDs. The first candidate is **deliberately flawed**; use it to inspect why failures matter. Candidate output is not sent to an AI service. The harness does not call any agent API: a human or coding agent creates a candidate Python file, which the evaluator then tests locally.

### Architecture

```mermaid
flowchart LR
    A[Trusted candidate .py] --> C[Runner CLI]
    B[Benchmark JSON] --> C
    C --> D[Fresh worker process per case]
    D --> E[Typed result + timing + expected value]
    E --> F[(SQLite run history)]
    F --> G[HTML scorecard]
    F --> H[Regression comparison]
```

Every run records the candidate and benchmark SHA-256 hashes, UTC timestamp and timeout. Comparisons reject different benchmark hashes. A failing candidate still produces forensic evidence. The `--min-score` flag exits 2 when results are below the threshold, allowing a CI quality gate. Timing includes Python startup and filesystem overhead. It is diagnostic only.

### Run with Docker (optional)
The Dockerfile builds a non-root image; Docker is optional and must be available locally. The example evaluates the packaged trusted candidate:

```sh
docker build -t agenteval-lab .
docker volume create agenteval-runs
docker run --rm -v agenteval-runs:/app/runs agenteval-lab run --candidate candidates/reference.py --label reference --min-score 100
docker run --name agenteval-report -v agenteval-runs:/app/runs agenteval-lab report --output runs/scorecard.html
docker cp agenteval-report:/app/runs/scorecard.html ./scorecard.html
docker rm agenteval-report
```

The named volume retains evaluation history. Docker was not available in the initial validation environment; the native Python commands and integration tests were executed successfully. The Docker commands and GitHub Actions workflow are supplied for local/CI validation, not claimed as tested deployments.

### Safety and limitations

Only run **trusted Python files you have reviewed**. Fresh subprocesses and timeouts separate ordinary failures but do not prevent malicious filesystem/network access, subprocess creation, or resource exhaustion. Docker is a packaging option, not sufficient containment of untrusted code. For production, use a purpose-built sandbox, network restrictions, cgroup/job-object quotas, resource and filesystem limits, and an audited execution boundary. Do not import proprietary code or customer data into this public demo. The sample benchmark is intentionally small; extend the corpus and validate grading independently before operational use.

## Hands-on exercise

See [the walkthrough](docs/WALKTHROUGH.md) for a 20-minute exercise. Add an original boundary case, deliberately break one candidate, review the resulting evidence, fix it, and compare runs. This gives you a real change that you can explain without misrepresenting the initial AI-assisted implementation. 

## Verified demo results

The included sample scorecards are generated from actual runs of the synthetic fixtures on Python 3.12, not fabricated historical or employer data.

| Candidate | Weighted score | Cases passed | Cases failed | Errors |
|---|---:|---:|---:|---:|
| Deliberately flawed sample | 29.17% | 6/15 | 7 | 2 |
| Reference sample | 100.0% | 15/15 | 0 | 0 |

- [Baseline scorecard](docs/sample-baseline-scorecard.html)
- [Reference scorecard](docs/sample-reference-scorecard.html)
- [Regression comparison](docs/sample-comparison.json)

Seven automated tests passed, covering reference accuracy, baseline discrimination, timeout continuation, database and comparison correctness, HTML escaping, CLI quality-gate exit codes, and invalid fixture rejection, and database-handle release. Docker and GitHub Actions are included but were not executed in the initial environment.

## Repository map
- `agenteval/` — CLI, test runner, persistence, report renderer
- `benchmarks/core.json` — original synthetic cases and weights
- `candidates/` — reference and intentionally incorrect baseline
- `tests/` — unit and CLI integration tests
- `docs/` — walkthrough and validated sample scorecard
- `.github/workflows/ci.yml` — Python 3.11/3.12 and Windows/Linux checks
- `Dockerfile` — reproducible Python environment

## Roadmap
Potential extensions: add a Python candidate generator, use independently reviewed hidden fixtures, support exact decimal/numeric tolerances per task, introduce task-level metrics, and implement stronger sandboxing for submitted code. These are ideas, not implemented features.
