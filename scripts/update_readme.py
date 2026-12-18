"""Write the README's "Headline results" section from analysis/output/headline.json.

    python scripts/update_readme.py

Why a script: spec rule 1 says no result number is ever typed by hand. The
README section between the HEADLINE markers is replaced with lines generated
from the JSON that ``analysis.make_all`` computed from the data. If the JSON
does not exist the README is left unchanged and the script exits with an error.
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


def main() -> int:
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
