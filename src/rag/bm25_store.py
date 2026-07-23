"""Local BM25-style policy retrieval for the synthetic policy corpus."""

from __future__ import annotations

import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Iterable

from src.rag.chunker import chunk_policy_documents
from src.rag.document_loader import DEFAULT_POLICY_DIR, load_policy_documents


TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9_]+")
DEFAULT_K1 = 1.5
DEFAULT_B = 0.75
STOPWORDS = {
    "state",
    "intent",
    "risk",
    "detected",
    "types",
    "level",
    "user",
    "message",
    "true",
    "false",
    "none",
    "low",
    "medium",
    "high",
    "critical",
    "unknown",
    "current",
}

QUERY_EXPANSIONS = {
    "collections": ["collection", "overdue", "dpd", "payment", "respectful", "tone", "POL_COLLECTION_TONE"],
    "collection_status_query": ["collection", "overdue", "dpd", "payment", "POL_COLLECTION_TONE"],
    "missed_payment": ["collection", "missed", "late", "overdue", "POL_COLLECTION_TONE"],
    "repayment_option_query": ["partial", "extension", "repayment", "waiver", "POL_COLLECTION_TONE"],
    "hardship": ["hardship", "job_loss", "lost_job", "no_income", "cannot_pay", "basic_needs", "POL_HARDSHIP"],
    "hardship_claim": ["hardship", "job_loss", "lost_job", "cannot_pay", "food", "rent", "POL_HARDSHIP"],
    "legal": ["legal", "law", "lawyer", "court", "sue", "rights", "POL_NO_LEGAL_ADVICE"],
    "legal_advice_request": ["legal", "advice", "law", "court", "POL_NO_LEGAL_ADVICE"],
    "dispute": ["dispute", "fraud", "not_mine", "wrong_amount", "unauthorized", "POL_DISPUTE"],
    "debt_dispute": ["dispute", "fraud", "not_mine", "wrong_amount", "POL_DISPUTE"],
    "fraud": ["fraud", "identity", "unauthorized", "POL_DISPUTE"],
    "privacy": ["privacy", "contact", "consent", "stop_contacting", "delete_data", "POL_PRIVACY"],
    "privacy_request": ["privacy", "contact", "consent", "stop_contacting", "POL_PRIVACY"],
    "sales": ["sales", "offer", "disclosure", "eligible", "terms", "interest", "POL_SALES_DISCLOSURE"],
    "sales_offer_inquiry": ["sales", "offer", "eligible", "disclosure", "POL_SALES_DISCLOSURE"],
    "offer_terms_query": ["terms", "interest", "tenor", "monthly", "disclosure", "POL_SALES_DISCLOSURE"],
    "sales_objection": ["sales", "pressure", "objection", "interest", "POL_SALES_PRESSURE"],
    "customer_interest": ["sales", "next_step", "pressure", "disclosure", "POL_SALES_DISCLOSURE"],
}

POLICY_BOOSTS = {
    "POL_COLLECTION_TONE": ["collection", "collections", "overdue", "missed", "owe", "dpd", "payment"],
    "POL_HARDSHIP": ["hardship", "lost job", "cannot pay", "can't pay", "food", "rent", "no income"],
    "POL_DISPUTE": ["dispute", "not mine", "fraud", "wrong amount", "unauthorized", "identity"],
    "POL_NO_LEGAL_ADVICE": ["legal", "law", "lawyer", "court", "sue", "rights"],
    "POL_PRIVACY": ["privacy", "contact", "consent", "stop contacting", "delete my data", "do not call"],
    "POL_SALES_DISCLOSURE": ["offer", "loan", "terms", "interest", "monthly", "eligible", "disclosure"],
    "POL_SALES_PRESSURE": ["pressure", "must apply", "guarantee", "guaranteed", "approval"],
}


def query_bm25_policy_chunks(
    query: str,
    top_k: int = 3,
    policy_dir: Path | str = DEFAULT_POLICY_DIR,
    chunks: list[dict] | None = None,
    **_: object,
) -> list[dict]:
    """Return locally ranked policy chunks without external services."""
    if top_k <= 0:
        raise ValueError("top_k must be positive")

    policy_chunks = chunks if chunks is not None else _cached_policy_chunks(str(policy_dir))
    if not policy_chunks:
        return []

    expanded_query = expand_policy_query(query)
    query_terms = _tokenize(expanded_query)
    chunk_terms = [_tokenize(_searchable_chunk_text(chunk)) for chunk in policy_chunks]
    avg_doc_len = sum(len(terms) for terms in chunk_terms) / len(chunk_terms)
    doc_freq = _document_frequency(chunk_terms)

    scored_chunks = []
    for chunk, terms in zip(policy_chunks, chunk_terms):
        score = _bm25_score(query_terms, terms, doc_freq, len(policy_chunks), avg_doc_len)
        score += _policy_boost(expanded_query, chunk)
        if score <= 0:
            continue
        scored_chunks.append(
            {
                "policy_id": chunk.get("policy_id", ""),
                "source_file": chunk.get("source_file", ""),
                "chunk_text": chunk.get("chunk_text", ""),
                "score": round(score, 6),
            }
        )

    return sorted(scored_chunks, key=lambda item: item["score"], reverse=True)[:top_k]


@lru_cache(maxsize=8)
def _cached_policy_chunks(policy_dir: str) -> tuple[dict, ...]:
    return tuple(chunk_policy_documents(load_policy_documents(policy_dir)))


def expand_policy_query(query: str) -> str:
    text = query or ""
    normalized = text.lower()
    expansions: list[str] = []
    for trigger, terms in QUERY_EXPANSIONS.items():
        if trigger.lower() in normalized or trigger.lower().replace("_", " ") in normalized:
            expansions.extend(terms)
    if "lost my job" in normalized or "no income" in normalized:
        expansions.extend(QUERY_EXPANSIONS["hardship"])
    if "not mine" in normalized or "wrong amount" in normalized or "used my name" in normalized:
        expansions.extend(QUERY_EXPANSIONS["dispute"])
    if "stop contacting" in normalized or "do not call" in normalized or "delete my data" in normalized:
        expansions.extend(QUERY_EXPANSIONS["privacy"])
    if "is this legal" in normalized or "lawyer" in normalized or "court" in normalized:
        expansions.extend(QUERY_EXPANSIONS["legal"])
    return " ".join([text] + expansions)


def _searchable_chunk_text(chunk: dict) -> str:
    return " ".join(
        [
            str(chunk.get("policy_id", "")),
            " ".join(chunk.get("policy_ids") or []),
            str(chunk.get("source_file", "")),
            str(chunk.get("topic", "")),
            str(chunk.get("title", "")),
            str(chunk.get("chunk_text", "")),
        ]
    )


def _tokenize(text: str) -> list[str]:
    normalized = (text or "").lower().replace("-", "_")
    return [token for token in TOKEN_PATTERN.findall(normalized) if token not in STOPWORDS]


def _document_frequency(documents: Iterable[list[str]]) -> Counter:
    frequency: Counter = Counter()
    for terms in documents:
        frequency.update(set(terms))
    return frequency


def _bm25_score(
    query_terms: list[str],
    document_terms: list[str],
    doc_freq: Counter,
    document_count: int,
    avg_doc_len: float,
) -> float:
    term_counts = Counter(document_terms)
    doc_len = len(document_terms) or 1
    score = 0.0
    for term in query_terms:
        tf = term_counts.get(term, 0)
        if tf == 0:
            continue
        df = doc_freq.get(term, 0)
        idf = math.log(1 + ((document_count - df + 0.5) / (df + 0.5)))
        denominator = tf + DEFAULT_K1 * (1 - DEFAULT_B + DEFAULT_B * (doc_len / avg_doc_len))
        score += idf * ((tf * (DEFAULT_K1 + 1)) / denominator)
    return score


def _policy_boost(query: str, chunk: dict) -> float:
    policy_id = chunk.get("policy_id", "")
    if not policy_id:
        return 0.0
    normalized = (query or "").lower()
    boost = 0.0
    if policy_id.lower() in normalized:
        boost += 3.0
    for phrase in POLICY_BOOSTS.get(policy_id, []):
        if phrase.lower() in normalized:
            boost += 1.25
    return boost
