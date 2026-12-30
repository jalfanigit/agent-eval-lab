"""Self-contained, accessible HTML report (no CDN dependencies)."""
from collections import defaultdict
from html import escape
from pathlib import Path
from .core import summarize

def render(run, rows):
    h = lambda value: escape(str(value), quote=True)
    summary = summarize(rows)
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["task_id"]].append(row)
    tasks = []
    for task, subset in grouped.items():
        stats = summarize(subset)
        tasks.append(f'<tr><th scope="row">{h(task)}</th><td>{stats["passed"]}/{stats["cases"]}</td><td><div class="progress"><span style="width:{stats["score"]}%"></span></div></td><td>{stats["score"]:.1f}%</td></tr>')
    cases = []
    for row in rows:
        actual = "—" if row["actual_json"] is None else row["actual_json"]
        cases.append(f'<tr><td>{h(row["task_id"])}</td><th scope="row">{h(row["case_id"])}</th><td><span class="badge {h(row["status"])}">{h(row["status"].upper())}</span></td><td>{row["weight"]}</td><td>{row["elapsed_ms"]:.1f}</td><td><code>{h(row["expected_json"])}</code></td><td><code>{h(actual)}</code><small>{h(row["diagnostic"])}</small></td></tr>')
    cards = [("Weighted score", f'{summary["score"]:.1f}%'), ("Cases passed", f'{summary["passed"]} / {summary["cases"]}'), ("Failed / errored", f'{summary["failed"]} / {summary["errors"]}'), ("Timeouts", str(summary["timeouts"]))]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>AgentEval Lab | {h(run["label"])}</title><style>
:root{{--navy:#12253f;--muted:#51637b;--line:#dbe3ed;--teal:#0b827b;--bg:#f2f6fb}}
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.5 system-ui,sans-serif;color:var(--navy);background:var(--bg)}}header{{background:#12253f;color:white;padding:3rem max(1.5rem,calc((100vw - 1180px)/2));border-bottom:5px solid #2dc7b0}}header p{{color:#bcd6df;margin:.35rem 0}}.eyebrow{{font-weight:700;text-transform:uppercase;letter-spacing:.15em;font-size:.75rem;color:#79e3d5}}h1{{font-size:clamp(2rem,5vw,3.2rem);margin:.3rem 0}}main{{max-width:1180px;margin:2rem auto;padding:0 1.25rem}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:1rem}}.card,section{{padding:1.3rem;background:white;border:1px solid var(--line);border-radius:12px;box-shadow:0 5px 18px #20354c08}}.card strong{{font-size:2rem;display:block}}.card span,small{{color:var(--muted)}}section{{margin:1.25rem 0}}h2{{margin:0 0 1rem;font-size:1.35rem}}table{{width:100%;border-collapse:collapse;min-width:680px;text-align:left}}th,td{{padding:.8rem .65rem;border-bottom:1px solid var(--line);vertical-align:top}}thead{{background:#edf2f8}}.scroll{{overflow-x:auto}}.progress{{height:.6rem;background:#e1e9f2;border-radius:8px;min-width:100px}}.progress span{{display:block;height:100%;background:var(--teal);border-radius:8px}}.badge{{font-size:.75rem;font-weight:800;border-radius:5px;padding:.25rem .5rem;white-space:nowrap}}.pass{{color:#086b58;background:#d7f5e9}}.fail,.error,.timeout{{color:#9d301d;background:#fce4dd}}code{{overflow-wrap:anywhere;white-space:pre-wrap;font-size:.85rem}}small{{display:block;overflow-wrap:anywhere}}dl{{display:grid;grid-template-columns:180px 1fr;gap:.5rem}}dt{{font-weight:700}}dd{{margin:0;overflow-wrap:anywhere}}footer{{color:var(--muted);font-size:.83rem;padding:1rem 0 2rem}}@media(max-width:550px){{dl{{grid-template-columns:1fr}}dd{{margin-bottom:.6rem}}}}
</style></head><body><header><div class="eyebrow">Reproducible software evaluation · synthetic benchmark</div><h1>AgentEval Lab</h1><p>Candidate scorecard · {h(run["label"])}</p><p>{h(run["benchmark_name"])} • {h(run["created_at"])}</p></header><main>
<div class="cards">{''.join(f'<div class="card"><span>{h(k)}</span><strong>{h(v)}</strong></div>' for k,v in cards)}</div>
<section><h2>Task performance</h2><div class="scroll"><table><thead><tr><th>Task</th><th>Passes</th><th>Weighted progress</th><th>Score</th></tr></thead><tbody>{''.join(tasks)}</tbody></table></div></section>
<section><h2>Case-level evidence</h2><div class="scroll"><table><thead><tr><th>Task</th><th>Case</th><th>Result</th><th>Weight</th><th>ms</th><th>Expected</th><th>Actual / diagnostic</th></tr></thead><tbody>{''.join(cases)}</tbody></table></div></section>
<section><h2>Reproducibility</h2><dl><dt>Run ID</dt><dd><code>{h(run["id"])}</code></dd><dt>Candidate SHA-256</dt><dd><code>{h(run["candidate_sha256"])}</code></dd><dt>Benchmark SHA-256</dt><dd><code>{h(run["benchmark_sha256"])}</code></dd><dt>Per-case timeout</dt><dd>{h(run["timeout_seconds"])} seconds</dd></dl></section>
<footer>Scores measure only the listed synthetic test cases. Timing includes Python process startup and is not a production performance benchmark. This is an AI-assisted portfolio demonstration, not an employer evaluation or a security sandbox.</footer></main></body></html>"""

def write_report(path, run, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(run, rows), encoding="utf-8")
