"""SQLite-backed evaluation store.

Privacy default: the user query text is NOT persisted unless
MUNGPT_PERSIST_CONVERSATIONS=true. Metrics and document identifiers are still
recorded so the research dashboard works without storing health conversations.
"""
from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import settings

_lock = threading.Lock()
_db_path = Path(settings.db_path)
_db_path.parent.mkdir(parents=True, exist_ok=True)


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(_db_path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with _lock, _connect() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chatbot_id TEXT NOT NULL,
                query_hash TEXT NOT NULL,
                query_text TEXT,
                urgency TEXT NOT NULL,
                processing_time_ms INTEGER NOT NULL,
                api_latency_ms INTEGER NOT NULL,
                retrieved_documents INTEGER NOT NULL,
                safety_flags INTEGER NOT NULL,
                llm_used INTEGER NOT NULL DEFAULT 0,
                doc_ids TEXT NOT NULL DEFAULT '[]',
                scores TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS judgments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                interaction_id INTEGER NOT NULL,
                relevant_doc_ids TEXT NOT NULL,
                graded_relevance TEXT NOT NULL DEFAULT '{}',
                evaluator TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (interaction_id) REFERENCES interactions (id)
            );
            CREATE INDEX IF NOT EXISTS idx_interactions_bot ON interactions (chatbot_id);
            """
        )


def record_interaction(
    *,
    chatbot_id: str,
    query: str,
    urgency: str,
    processing_time_ms: int,
    api_latency_ms: int,
    document_ids: list[str],
    scores: list[float],
    safety_flags: int,
    llm_used: bool,
) -> int:
    query_hash = hashlib.sha256(query.strip().lower().encode()).hexdigest()[:16]
    stored_query = query if settings.persist_conversations else None
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _lock, _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO interactions
            (chatbot_id, query_hash, query_text, urgency, processing_time_ms, api_latency_ms,
             retrieved_documents, safety_flags, llm_used, doc_ids, scores, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                chatbot_id,
                query_hash,
                stored_query,
                urgency,
                processing_time_ms,
                api_latency_ms,
                len(document_ids),
                safety_flags,
                int(llm_used),
                json.dumps(document_ids),
                json.dumps(scores),
                created_at,
            ),
        )
        return int(cursor.lastrowid)


def add_judgment(
    interaction_id: int,
    relevant_doc_ids: list[str],
    graded_relevance: dict[str, int],
    evaluator: str,
) -> int:
    with _lock, _connect() as connection:
        exists = connection.execute(
            "SELECT 1 FROM interactions WHERE id = ?", (interaction_id,)
        ).fetchone()
        if not exists:
            raise ValueError(f"interaction {interaction_id} not found")
        cursor = connection.execute(
            """
            INSERT INTO judgments (interaction_id, relevant_doc_ids, graded_relevance, evaluator, created_at)
            VALUES (?,?,?,?,?)
            """,
            (
                interaction_id,
                json.dumps(relevant_doc_ids),
                json.dumps(graded_relevance),
                evaluator,
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
            ),
        )
        return int(cursor.lastrowid)


def recent_interactions(limit: int = 50, chatbot_id: str | None = None) -> list[dict[str, Any]]:
    query = "SELECT * FROM interactions"
    params: list[Any] = []
    if chatbot_id:
        query += " WHERE chatbot_id = ?"
        params.append(chatbot_id)
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with _lock, _connect() as connection:
        rows = connection.execute(query, params).fetchall()
    return [
        {
            "id": row["id"],
            "chatbot_id": row["chatbot_id"],
            "query": row["query_text"] or "[not persisted — privacy default]",
            "query_hash": row["query_hash"],
            "urgency": row["urgency"],
            "processing_time_ms": row["processing_time_ms"],
            "api_latency_ms": row["api_latency_ms"],
            "retrieved_documents": row["retrieved_documents"],
            "safety_flags": row["safety_flags"],
            "llm_used": bool(row["llm_used"]),
            "doc_ids": json.loads(row["doc_ids"]),
            "scores": json.loads(row["scores"]),
            "created_at": row["created_at"],
        }
        for row in rows
    ]


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(fraction * (len(ordered) - 1)))))
    return round(ordered[index], 1)


def _retrieval_metrics() -> dict[str, Any]:
    """Precision@k, MRR and nDCG — only over human-judged interactions."""
    with _lock, _connect() as connection:
        rows = connection.execute(
            """
            SELECT i.id, i.chatbot_id, i.doc_ids, i.scores, j.relevant_doc_ids, j.graded_relevance
            FROM interactions i JOIN judgments j ON j.interaction_id = i.id
            ORDER BY i.id DESC
            """
        ).fetchall()

    per_algorithm: dict[str, list[dict[str, float]]] = {}
    for row in rows:
        doc_ids = json.loads(row["doc_ids"])
        relevant = set(json.loads(row["relevant_doc_ids"]))
        graded = json.loads(row["graded_relevance"] or "{}")
        if not doc_ids:
            continue
        hits = [1 if doc_id in relevant else 0 for doc_id in doc_ids]
        precision = sum(hits) / len(doc_ids)
        reciprocal_rank = next(
            (1.0 / (index + 1) for index, hit in enumerate(hits) if hit), 0.0
        )
        gains = [
            float(graded.get(doc_id, 1 if doc_id in relevant else 0)) for doc_id in doc_ids
        ]
        dcg = sum(gain / math.log2(index + 2) for index, gain in enumerate(gains))
        ideal = sorted(gains, reverse=True)
        idcg = sum(gain / math.log2(index + 2) for index, gain in enumerate(ideal))
        per_algorithm.setdefault(row["chatbot_id"], []).append(
            {
                "precision": precision,
                "mrr": reciprocal_rank,
                "ndcg": (dcg / idcg) if idcg else 0.0,
            }
        )

    summary: dict[str, Any] = {
        "judged_interactions": len(rows),
        "metrics_available": bool(per_algorithm),
        "by_algorithm": [],
        "note": (
            "Precision@K, MRR and nDCG are computed only from human relevance judgments. "
            "No ground-truth relevance labels are generated automatically, and none of these "
            "metrics measure clinical accuracy."
        ),
    }
    for algorithm, values in per_algorithm.items():
        summary["by_algorithm"].append(
            {
                "chatbot_id": algorithm,
                "samples": len(values),
                "precision_at_k": round(sum(v["precision"] for v in values) / len(values), 3),
                "mrr": round(sum(v["mrr"] for v in values) / len(values), 3),
                "ndcg": round(sum(v["ndcg"] for v in values) / len(values), 3),
            }
        )
    return summary


def _overlap(rows) -> dict[str, Any]:
    """Pairwise Jaccard overlap of cited documents, grouped by query.

    Answers a question the latency charts cannot: do the three algorithms even
    look at the same evidence? Only queries that produced records for at least two
    algorithms are comparable, so each pair is averaged over its own samples.
    """
    groups: dict[str, dict[str, list[str]]] = {}
    for row in rows:
        try:
            doc_ids = json.loads(row["doc_ids"] or "[]")
        except (TypeError, ValueError):
            doc_ids = []
        if not doc_ids:
            continue
        groups.setdefault(row["query_hash"], {})[row["chatbot_id"]] = doc_ids

    pair_values: dict[tuple[str, str], list[float]] = {}
    comparable = 0
    for algorithms in groups.values():
        if len(algorithms) < 2:
            continue
        comparable += 1
        names = sorted(algorithms)
        for index, first in enumerate(names):
            for second in names[index + 1:]:
                left, right = set(algorithms[first]), set(algorithms[second])
                if not left or not right:
                    continue
                pair_values.setdefault((first, second), []).append(
                    len(left & right) / len(left | right)
                )

    pairs = [
        {
            "a": first,
            "b": second,
            "jaccard": round(sum(values) / len(values), 3),
            "samples": len(values),
        }
        for (first, second), values in sorted(pair_values.items())
    ]
    strongest = max(pairs, key=lambda pair: pair["jaccard"], default=None)

    return {
        "pairs": pairs,
        "comparable_queries": comparable,
        "strongest_pair": strongest,
        "note": (
            "Jaccard index of the document IDs each pair of algorithms actually cited, "
            "averaged over queries that ran on both. Low overlap means the algorithms "
            "disagree about which sources matter, not that one is wrong."
        ),
    }


def summary() -> dict[str, Any]:
    with _lock, _connect() as connection:
        rows = connection.execute("SELECT * FROM interactions ORDER BY id DESC").fetchall()
        judged = connection.execute("SELECT COUNT(*) AS c FROM judgments").fetchone()["c"]

    total = len(rows)
    by_algorithm: dict[str, dict[str, Any]] = {}
    urgency_counts: dict[str, int] = {}
    latencies: list[float] = []
    api_latencies: list[float] = []
    escalations = 0

    for row in rows:
        bucket = by_algorithm.setdefault(
            row["chatbot_id"],
            {"count": 0, "times": [], "api_times": [], "docs": [], "llm": 0},
        )
        bucket["count"] += 1
        bucket["times"].append(row["processing_time_ms"])
        bucket["api_times"].append(row["api_latency_ms"])
        bucket["docs"].append(row["retrieved_documents"])
        bucket["llm"] += int(row["llm_used"])
        urgency_counts[row["urgency"]] = urgency_counts.get(row["urgency"], 0) + 1
        latencies.append(row["processing_time_ms"])
        api_latencies.append(row["api_latency_ms"])
        escalations += 1 if row["urgency"] == "emergency" else 0

    algorithms = [
        {
            "chatbot_id": key,
            "interactions": value["count"],
            "avg_processing_ms": round(sum(value["times"]) / value["count"], 1),
            "p95_processing_ms": _percentile(value["times"], 0.95),
            "avg_api_latency_ms": round(sum(value["api_times"]) / value["count"], 1),
            "avg_retrieved_documents": round(sum(value["docs"]) / value["count"], 1),
            "llm_interactions": value["llm"],
        }
        for key, value in sorted(by_algorithm.items())
    ]

    return {
        "total_interactions": total,
        "by_algorithm": algorithms,
        "latency": {
            "avg_processing_ms": round(sum(latencies) / total, 1) if total else 0.0,
            "p50_processing_ms": _percentile(latencies, 0.5),
            "p95_processing_ms": _percentile(latencies, 0.95),
            "avg_api_latency_ms": round(sum(api_latencies) / total, 1) if total else 0.0,
        },
        "urgency_distribution": [
            {"urgency": urgency, "count": count} for urgency, count in sorted(urgency_counts.items())
        ],
        "api_latency": {"avg_api_latency_ms": round(sum(api_latencies) / total, 1) if total else 0.0},
        "safety": {
            "emergency_escalations": escalations,
            "emergency_rate": round(escalations / total, 3) if total else 0.0,
            "interactions_with_flags": sum(1 for row in rows if row["safety_flags"] > 0),
            "judged_interactions": judged,
        },
        "retrieval_metrics": _retrieval_metrics(),
        "overlap": _overlap(rows),
        "evaluations": [
            {
                "id": row["id"],
                "chatbot_id": row["chatbot_id"],
                "query": row["query_text"] or "[not persisted]",
                "urgency": row["urgency"],
                "processing_time_ms": row["processing_time_ms"],
                "api_latency_ms": row["api_latency_ms"],
                "retrieved_documents": row["retrieved_documents"],
                "safety_flags": row["safety_flags"],
                "created_at": row["created_at"],
                "llm_used": bool(row["llm_used"]),
            }
            for row in rows[:25]
        ],
        "methodology_note": (
            "Operational metrics (latency, document counts, escalation rates) are measured "
            "directly. Retrieval metrics require human relevance judgments and are shown only "
            "when judgments exist. Clinical accuracy, sensitivity and specificity are not "
            "claimed: this prototype has no ground-truth diagnosis labels."
        ),
    }


def clear() -> None:
    with _lock, _connect() as connection:
        connection.execute("DELETE FROM judgments")
        connection.execute("DELETE FROM interactions")
