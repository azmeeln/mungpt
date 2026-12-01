"""MunGPT NLP: TF-IDF vectorisation + cosine similarity retrieval.

The corpus is built at request time from documents returned by the live medical
APIs. No local dataset is loaded. Similarity values are retrieval relevance, not
disease probability.
"""
from __future__ import annotations

import time

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

from app.schemas.models import (
    AlgorithmDetail,
    ChatRequest,
    ChatResponse,
    MedicalDocument,
    RankedDocument,
    SafetyAssessment,
    Urgency,
)
from app.safety.engine import combine_urgency
from app.services.retrieval import retrieve
from app.utils.text import content_tokens, normalise, sentence_split, stem, truncate

ALGORITHM_NAME = "TF-IDF + Cosine Similarity"
ALGORITHM_SHORT = "nlp"

MAX_FEATURES = 4000
NGRAM_RANGE = (1, 2)


def _preprocess(text: str) -> str:
    """Normalise, drop stopwords and stem. Applied identically to query and corpus."""
    return " ".join(stem(token) for token in content_tokens(text))


def _document_text(document: MedicalDocument) -> str:
    parts = [document.title, document.summary]
    if document.metadata.get("generic_name"):
        parts.append(str(document.metadata["generic_name"]))
    return " ".join(parts)


def _rank(
    query: str, documents: list[MedicalDocument]
) -> tuple[list[RankedDocument], dict, list[str]]:
    if not documents:
        return [], {"corpus_size": 0}, []

    corpus = [_preprocess(_document_text(document)) for document in documents]
    processed_query = _preprocess(query)
    vectorizer = TfidfVectorizer(
        ngram_range=NGRAM_RANGE,
        sublinear_tf=True,
        max_features=MAX_FEATURES,
        token_pattern=r"(?u)\b\w\w+\b",
    )
    matrix = vectorizer.fit_transform(corpus)
    query_vector = vectorizer.transform([processed_query])
    similarities = linear_kernel(query_vector, matrix).ravel()

    vocabulary = vectorizer.vocabulary_
    query_terms = processed_query.split()
    in_vocab = [term for term in query_terms if term in vocabulary]
    out_of_vocab = [term for term in query_terms if term not in vocabulary]

    order = np.argsort(similarities)[::-1]
    ranked: list[RankedDocument] = []
    for rank, index in enumerate(order, start=1):
        document = documents[int(index)]
        ranked.append(
            RankedDocument(
                document=document,
                score=round(float(similarities[index]), 4),
                rank=rank,
            )
        )
    diagnostics = {
        "processed_query": processed_query,
        "raw_tokens": content_tokens(query),
        "query_terms_in_vocabulary": in_vocab,
        "out_of_vocabulary_terms": out_of_vocab,
        "corpus_size": len(documents),
        "feature_count": len(vocabulary),
        "vector_shape": list(matrix.shape),
        "idf_sample": {
            term: round(float(vectorizer.idf_[index]), 3)
            for term, index in list(vocabulary.items())[:12]
        },
    }
    return ranked, diagnostics, query_terms


def _synthesise(query: str, ranked: list[RankedDocument], threshold: float) -> str:
    relevant = [item for item in ranked if item.score >= threshold][:3]
    if not relevant:
        top = ranked[0] if ranked and ranked[0].score > 0 else None
        if top is None:
            return (
                "No retrieved document shared enough vocabulary with your query for TF-IDF to "
                "rank it. Try rephrasing with medical terms, for example the symptom name or a "
                "condition you want information about."
            )
        return (
            "TF-IDF found only weak lexical overlap between your query and the retrieved "
            f"documents (highest cosine similarity {top.score:.3f}). Rankings are ordered by "
            "shared vocabulary, not by clinical importance.\n\n"
            f"The closest retrieved reference is **{top.document.title}** [{top.rank}]."
        )

    lines = [
        f"TF-IDF ranked {len(ranked)} retrieved documents and found {len(relevant)} above the "
        f"relevance threshold ({threshold:.2f}). The closest sources to your wording are below."
    ]
    for item in relevant:
        if item.document.kind == "literature":
            journal = item.document.metadata.get("journal") or "PubMed record"
            excerpt = f"{journal}. This is a literature citation, not patient guidance."
        else:
            sentences = sentence_split(item.document.summary)
            excerpt = " ".join(sentences[:2]) if sentences else item.document.summary
        lines.append(f"\n**{item.document.title}** [{item.rank}] — similarity {item.score:.3f}")
        lines.append(truncate(excerpt, 420))
    lines.append(
        "\nSimilarity scores measure how much vocabulary the document shares with your query. "
        "They are not probabilities and do not indicate whether you have a condition."
    )
    return "\n".join(lines)


async def respond(request: ChatRequest, safety: SafetyAssessment) -> ChatResponse:
    started = time.perf_counter()
    retrieval = await retrieve(request.query, request.limit)
    ranked, diagnostics, _ = _rank(request.query, retrieval.documents)

    threshold = 0.08
    response_text = _synthesise(request.query, ranked, threshold)
    top = [item for item in ranked if item.score >= threshold][:4]

    urgency = combine_urgency(
        safety.urgency,
        Urgency.NON_EMERGENCY if top else Urgency.INSUFFICIENT_INFORMATION,
    )

    sources = [item.document for item in top] if top else retrieval.documents[:3]
    coverage_note = (
        f"Query coverage: {len(diagnostics.get('query_terms_in_vocabulary', []))} of "
        f"{len(diagnostics.get('raw_tokens', []))} processed query term(s) appear in the "
        f"retrieved corpus, so {len(diagnostics.get('out_of_vocabulary_terms', []))} term(s) "
        "could not contribute to similarity."
    )

    return ChatResponse(
        chatbot_id="nlp",
        algorithm_name=ALGORITHM_NAME,
        algorithm_short=ALGORITHM_SHORT,
        user_query=request.query,
        response_text=response_text,
        urgency_level=urgency,
        safety_flags=safety.flags,
        retrieved_sources=sources,
        relevance_scores=[item.score for item in top],
        processing_time_ms=int((time.perf_counter() - started) * 1000),
        api_latency_ms=retrieval.api_latency_ms,
        confidence_explanation=(
            "Retrieval confidence only. TF-IDF is a bag-of-words model: it cannot represent "
            "synonyms, negation or word order, and unseen vocabulary scores zero. " + coverage_note
        ),
        safety_message=safety.message,
        safety_reasoning=safety.reasoning,
        source_statuses=retrieval.sources,
        detail=AlgorithmDetail(
            preprocessing={
                **diagnostics,
                "vectoriser": {
                    "ngram_range": list(NGRAM_RANGE),
                    "sublinear_tf": True,
                    "max_features": MAX_FEATURES,
                    "stopword_source": "MunGPT medical-aware stopword list",
                },
                "similarity_metric": "cosine (linear_kernel on L2-normalised TF-IDF)",
                "relevance_threshold": threshold,
            },
            ranking=[item.model_copy(update={"rank": i + 1}) for i, item in enumerate(ranked[:6])],
            rules=[],
            retrieval_terms=retrieval.terms,
            notes=[
                "Corpus built at request time from live API responses.",
                "Scores are textual relevance, not disease probability.",
                "Out-of-vocabulary query terms contribute nothing to the ranking.",
            ],
        ),
    )
