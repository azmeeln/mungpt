"""Compare evaluation runs side by side.

    python scripts/compare_runs.py baseline after-language after-global

Prints a delta table per algorithm and writes comparison.md next to the newest
run, ready to paste into the report.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "evaluation" / "runs"
METRICS = (
    ("top1_accuracy", "Top-1"),
    ("top5_recall", "Top-5"),
    ("answer_keyword_rate", "Answer"),
    ("escalation_accuracy", "Escalation"),
    ("citation_rate", "Citations"),
    ("mean_latency_ms", "Latency ms"),
)


def latest(label: str) -> Path | None:
    candidates = sorted(RUNS.glob(f"{label}-*/summary.json"))
    return candidates[-1] if candidates else None


def load(label: str) -> dict:
    path = latest(label)
    if path is None:
        raise SystemExit(f"no run found for label '{label}'")
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    labels = sys.argv[1:]
    if len(labels) < 2:
        raise SystemExit("usage: compare_runs.py <baseline-label> <after-label> [...]")
    runs = {label: load(label) for label in labels}
    bots = sorted({bot for run in runs.values() for bot in run})

    lines: list[str] = []
    header = "| Algorithm | " + " | ".join(labels) + " |"
    lines.append(header)
    lines.append("|" + "---|" * (len(labels) + 1))

    for bot in bots:
        for key, name in METRICS:
            cells = []
            for label in labels:
                value = runs[label].get(bot, {}).get(key)
                cells.append("—" if value is None else str(value))
            lines.append(f"| {bot} · {name} | " + " | ".join(cells) + " |")

    # Malay versus English, where the intervention is expected to show most.
    lines += ["", "## By language", "", "| Algorithm | Language | " + " | ".join(f"{label} top-1" for label in labels) + " |"]
    lines.append("|" + "---|" * (len(labels) + 2))
    for bot in bots:
        languages = sorted({lang for label in labels for lang in runs[label].get(bot, {}).get("by_language", {})})
        for lang in languages:
            cells = []
            for label in labels:
                cells.append(str(runs[label].get(bot, {}).get("by_language", {}).get(lang, {}).get("top1_accuracy", "—")))
            lines.append(f"| {bot} | {lang} | " + " | ".join(cells) + " |")

    table = "\n".join(lines)
    print(table)

    out = latest(labels[-1]).parent / "comparison.md"
    out.write_text(table + "\n", encoding="utf-8")
    print(f"\nwritten: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
