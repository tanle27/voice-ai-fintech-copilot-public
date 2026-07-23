"""Retrieve relevant synthetic policy chunks for a conversation turn."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

from src.rag.bm25_store import query_bm25_policy_chunks
from src.rag.vector_store import (
    DEFAULT_COLLECTION_NAME,
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_VECTOR_STORE_DIR,
    MissingRagDependencyError,
    query_vector_store,
)


RAG_ENABLED_VALUES = {"1", "true", "yes", "on"}


def is_rag_enabled(value: str | None = None) -> bool:
    raw_value = os.getenv("USE_RAG", "false") if value is None else value
    return str(raw_value).strip().lower() in RAG_ENABLED_VALUES


def retrieve_policy_chunks(
    user_message: str,
    current_state: str,
    intent: str,
    risk_result: dict | None = None,
    top_k: int = 3,
    persist_dir: Path | str = DEFAULT_VECTOR_STORE_DIR,
    collection_name: str = DEFAULT_COLLECTION_NAME,
    embedding_model: str = DEFAULT_EMBEDDING_MODEL,
    query_fn: Callable[..., list[dict]] | None = None,
) -> dict:
    """Retrieve top-k policy chunks for the current turn."""
    query = build_policy_query(user_message, current_state, intent, risk_result)
    query_fn = query_fn or query_bm25_policy_chunks
    backend = "custom" if query_fn is not query_bm25_policy_chunks and query_fn is not query_vector_store else (
        "chroma" if query_fn is query_vector_store else "bm25"
    )
    try:
        chunks = query_fn(
            query=query,
            top_k=top_k,
            persist_dir=persist_dir,
            collection_name=collection_name,
            embedding_model=embedding_model,
        )
    except MissingRagDependencyError as exc:
        return {
            "success": False,
            "enabled": True,
            "backend": backend,
            "query": query,
            "retrieved_chunks": [],
            "error_code": "RAG_DEPENDENCY_MISSING",
            "message": str(exc),
        }
    except Exception as exc:
        return {
            "success": False,
            "enabled": True,
            "backend": backend,
            "query": query,
            "retrieved_chunks": [],
            "error_code": "RAG_RETRIEVAL_ERROR",
            "message": str(exc),
        }

    return {
        "success": True,
        "enabled": True,
        "backend": backend,
        "query": query,
        "retrieved_chunks": [
            {
                "policy_id": chunk.get("policy_id", ""),
                "source_file": chunk.get("source_file", ""),
                "chunk_text": chunk.get("chunk_text", ""),
                "score": chunk.get("score"),
            }
            for chunk in chunks[:top_k]
        ],
    }


def build_policy_query(
    user_message: str,
    current_state: str,
    intent: str,
    risk_result: dict | None = None,
) -> str:
    risk_result = risk_result or {}
    parts = [
        f"state: {current_state or 'unknown'}",
        f"intent: {intent or 'unknown'}",
        f"risk detected: {bool(risk_result.get('risk_detected'))}",
        f"risk types: {', '.join(risk_result.get('risk_types') or []) or 'none'}",
        f"risk level: {risk_result.get('risk_level') or 'unknown'}",
        f"user message: {(user_message or '').strip()}",
    ]
    return "\n".join(parts)
