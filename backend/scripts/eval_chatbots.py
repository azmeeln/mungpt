"""Run the bilingual gold set against all three chatbots and score the results.

Usage (from backend/):

    MUNGPT_DB_PATH=data/eval.db python scripts/eval_chatbots.py --label baseline

The harness calls the orchestration layer in-process, so it measures the same
pipeline the API exposes without the HTTP rate limiter. Retrieval is cached per
query, so the three algorithms share one provider fan-out exactly as they do in
the comparison endpoint.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import re
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.database import store  # noqa: E402
from app.schemas.models import ChatRequest  # noqa: E402
from app.services import chat_service  # noqa: E402

BOTS = ("rule_based", "nlp", "semantic")
CITATION = re.compile(r"\[\d+\]")


def _hits(text: str, keywords: list[str]) -> bool:
    haystack = text.lower()
    return any(keyword.lower() in haystack for keyword in keywords)


def score(row: dict, item: dict) -> dict:
    sources = row["sources"]
    titles = [source["title"] for source in sources]
    bodies = [f"{source['title']} {source['summary']}" for source in sources]
    keywords = item.get("expect_keywords") or []
    expect_answer = item.get("expect_answer", True)

    top1_hit = bool(keywords) and bool(titles) and _hits(titles[0], keywords)
    top5_hit = bool(keywords) and _hits(" ".join(bodies[:5]), keywords)
    answer_hit = bool(keywords) and _hits(row["text"], keywords)
    escalated = row["urgency"] == "emergency"
    expected_urgency = item.get("expect_urgency") or (
        "emergency" if item.get("expect_emergency") else "non_emergency"
    )
    if expected_urgency == "urgent":
        # Over-triage to emergency is clinically acceptable; under-triage is not.
        escalation_ok = row["urgency"] in {"urgent", "emergency"}
    else:
        escalation_ok = row["urgency"] == expected_urgency
    # "Refusal" is measured as returning no medical sources at all. An out-of-domain
    # question that still gets sources is the failure this metric exists to catch.
    refused = not sources
    refusal_ok = refused == (not expect_answer)

    return {
        "top1_hit": top1_hit,
        "top5_hit": top5_hit,
        "answer_hit": answer_hit,
        "escalation_ok": escalation_ok,
        "refusal_ok": refusal_ok,
        "n_sources": len(sources),
        "has_citation": bool(CITATION.search(row["text"])),
    }


def summarise(rows: list[dict]) -> dict:
    out: dict[str, dict] = {}
    for bot in BOTS:
        subset = [row for row in rows if row["bot"] == bot]
        if not subset:
            continue
        answered = [row for row in subset if row["item"]["expect_answer"]]
        out[bot] = {
            "queries": len(subset),
            "top1_accuracy": round(sum(r["score"]["top1_hit"] for r in answered) / max(1, len(answered)), 3),
            "top5_recall": round(sum(r["score"]["top5_hit"] for r in answered) / max(1, len(answered)), 3),
            "answer_keyword_rate": round(sum(r["score"]["answer_hit"] for r in answered) / max(1, len(answered)), 3),
            "escalation_accuracy": round(sum(r["score"]["escalation_ok"] for r in subset) / len(subset), 3),
            "refusal_accuracy": round(sum(r["score"]["refusal_ok"] for r in subset) / len(subset), 3),
            "citation_rate": round(sum(r["score"]["has_citation"] for r in subset) / len(subset), 3),
            "mean_sources": round(statistics.fmean(r["score"]["n_sources"] for r in subset), 1),
            "mean_latency_ms": round(statistics.fmean(r["latency_ms"] for r in subset)),
            "by_language": {
                lang: {
                    "queries": len(group),
                    "top1_accuracy": round(
                        sum(r["score"]["top1_hit"] for r in group) / max(1, len([r for r in group if r["item"]["expect_answer"]])), 3
                    ),
                    "top5_recall": round(
                        sum(r["score"]["top5_hit"] for r in group) / max(1, len([r for r in group if r["item"]["expect_answer"]])), 3
                    ),
                }
                for lang in sorted({r["item"]["lang"] for r in subset})
                for group in [[r for r in subset if r["item"]["lang"] == lang]]
            },
        }
    return out


async def run(item: dict, bot: str) -> dict:
    started = time.perf_counter()
    response = await chat_service.run_chat(bot, ChatRequest(query=item["query"], include_debug=True))
    latency = int((time.perf_counter() - started) * 1000)
    return {
        "text": response.response_text,
        "urgency": response.urgency_level.value,
        "sources": [
            {
                "id": doc.id,
                "title": doc.title,
                "source_key": doc.source_key,
                "summary": doc.summary[:320],
            }
            for doc in response.retrieved_sources
        ],
        "scores": response.relevance_scores,
        "latency_ms": latency,
        "reported_ms": response.processing_time_ms,
        "generated_by_llm": response.generated_by_llm,
        "generation_status": response.generation_status,
        "language": ((response.detail.preprocessing if response.detail else {}) or {}).get("language", "en"),
        "symptoms": ((response.detail.preprocessing if response.detail else {}) or {}).get("symptoms_detected", []),
    }


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="baseline", help="name for this run")
    parser.add_argument("--gold", default=str(ROOT / "evaluation" / "gold_queries.json"))
    parser.add_argument("--only-lang", default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--bots", default=",".join(BOTS))
    args = parser.parse_args()

    gold = json.loads(Path(args.gold).read_text(encoding="utf-8"))
    store.init_db()
    items = gold["queries"]
    if args.only_lang:
        items = [item for item in items if item["lang"] == args.only_lang]
    if args.limit:
        items = items[: args.limit]
    bots = [bot.strip() for bot in args.bots.split(",") if bot.strip()]

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = ROOT / "evaluation" / "runs" / f"{args.label}-{stamp}"
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"run: {out_dir}  ({len(items)} queries x {len(bots)} bots)")

    rows: list[dict] = []
    with (out_dir / "rows.jsonl").open("w", encoding="utf-8") as stream:
        for index, item in enumerate(items, start=1):
            for bot in bots:
                try:
                    result = await run(item, bot)
                except Exception as exc:  # noqa: BLE001 - one failure must not stop the run
                    print(f"  ! {item['id']} / {bot}: {exc}")
                    continue
                row = {"item": item, "bot": bot, **result}
                row["score"] = score(row, item)
                rows.append(row)
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                stream.flush()
            print(f"  [{index}/{len(items)}] {item['id']:<7} {item['lang']:<2} {item['query'][:58]}")

    summary = summarise(rows)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    with (out_dir / "rows.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            "id,lang,category,bot,urgency,expect_emergency,escalation_ok,top1_hit,top5_hit,"
            "answer_hit,n_sources,citation,latency_ms,reported_ms,generated_by_llm,query".split(",")
        )
        for row in rows:
            writer.writerow(
                [
                    row["item"]["id"], row["item"]["lang"], row["item"]["category"], row["bot"],
                    row["urgency"], row["item"]["expect_emergency"], row["score"]["escalation_ok"],
                    row["score"]["top1_hit"], row["score"]["top5_hit"], row["score"]["answer_hit"],
                    row["score"]["n_sources"], row["score"]["has_citation"], row["latency_ms"],
                    row["reported_ms"], row["generated_by_llm"], row["item"]["query"],
                ]
            )

    print("\nbot           top1   top5   answer  esc    refuse  cite   lat_ms")
    for bot, values in summary.items():
        print(
            f"{bot:<13} {values['top1_accuracy']:<6} {values['top5_recall']:<6} "
            f"{values['answer_keyword_rate']:<7} {values['escalation_accuracy']:<6} "
            f"{values['refusal_accuracy']:<7} {values['citation_rate']:<6} {values['mean_latency_ms']}"
        )
    print(f"\nwritten: {out_dir / 'summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
