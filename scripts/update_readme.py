"""Write the README's "Headline results" section from analysis/output/headline.json.

    python scripts/update_readme.py

Why a script: spec rule 1 says no result number is ever typed by hand. The
README section between the HEADLINE markers is replaced with lines generated
from the JSON that ``analysis.make_all`` computed from the data. If the JSON
does not exist the README is left unchanged and the script exits with an error.

    python scripts/update_readme.py --smoke

fills the SMOKE markers in the Status section from the operational reports
saved by ``scripts/run_report.py --save docs/runs/smoke30_*.json``. Those are
pipeline-health numbers (crashes, parse failures, loops, speed), not results.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
START, END = "<!-- HEADLINE:START -->", "<!-- HEADLINE:END -->"


def fmt(value: object, unit: str) -> str:
    if isinstance(value, float):
        if unit == "percent":
            return f"{value:.1f}%"
        if unit == "percentage points":
            return f"{value:.1f} pp"
        return f"{value:.2f}"
    return str(value)


def replace_between(content: str, start: str, end: str, lines: list[str]) -> str:
    before, rest = content.split(start, 1)
    _, after = rest.split(end, 1)
    return before + start + "\n" + "\n".join(lines) + "\n" + end + after


def smoke() -> int:
    """Fill the SMOKE section from docs/runs/smoke30_*.json."""
    reports = [json.loads(p.read_text()) for p in sorted((REPO / "docs" / "runs").glob("smoke30_*.json"))]
    if not reports:
        print("no docs/runs/smoke30_*.json; run scripts/run_report.py --save first", file=sys.stderr)
        return 1
    lines = []
    for r in reports:
        n = r["episodes"]
        lines.append(
            f"- `{', '.join(r['models'])}`: {r['status_counts'].get('ok', 0)}/{n} episodes finished without a crash, "
            f"{r['parse_failure_rate_steps']:.1%} of steps unparseable, {r['non_local_requests']} non-local requests, "
            f"{r['termination_counts'].get('stuck', 0)}/{n} episodes ended in a loop, "
            f"{r['seconds_per_episode_mean']:.0f} s per episode.")
    readme = REPO / "README.md"
    readme.write_text(replace_between(readme.read_text(), "<!-- SMOKE:START -->", "<!-- SMOKE:END -->", lines))
    print(f"README smoke section updated from {len(reports)} report(s).")
    return 0


def main() -> int:
    if "--smoke" in sys.argv[1:]:
        return smoke()
    source = REPO / "analysis" / "output" / "headline.json"
    if not source.exists():
        print(f"{source} not found. Run `python -m analysis.make_all` on real data first.", file=sys.stderr)
        return 1
    payload = json.loads(source.read_text())
    lines = [f"Generated from `{source.relative_to(REPO)}`. Do not edit by hand.", ""]
    for key, value in payload.get("meta", {}).items():
        lines.append(f"- {key}: `{value}`")
    lines.append("")
    for item in payload["numbers"]:
        unit = str(item.get("unit", ""))
        text = f"- **{item.get('label', item.get('key'))}**: {fmt(item.get('value'), unit)}"
        if item.get("ci_low") is not None and item.get("ci_high") is not None:
            text += f" (95% CI {fmt(item['ci_low'], unit)} to {fmt(item['ci_high'], unit)})"
        if item.get("n") is not None:
            text += f", n = {item['n']}"
        lines.append(text)
    readme = REPO / "README.md"
    content = readme.read_text()
    before, rest = content.split(START, 1)
    _, after = rest.split(END, 1)
    readme.write_text(before + START + "\n" + "\n".join(lines) + "\n" + END + after)
    print(f"README headline section updated with {len(payload['numbers'])} numbers.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
