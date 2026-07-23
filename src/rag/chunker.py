"""Chunk synthetic policy markdown documents into retrieval units."""

from __future__ import annotations

from src.rag.document_loader import load_policy_documents


DEFAULT_MAX_CHARS = 900
DEFAULT_OVERLAP_CHARS = 120


def chunk_policy_documents(
    documents: list[dict] | None = None,
    max_chars: int = DEFAULT_MAX_CHARS,
    overlap_chars: int = DEFAULT_OVERLAP_CHARS,
) -> list[dict]:
    """Create small policy chunks from loaded markdown documents."""
    if max_chars <= 100:
        raise ValueError("max_chars must be greater than 100")
    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError("overlap_chars must be non-negative and smaller than max_chars")

    documents = documents if documents is not None else load_policy_documents()
    chunks: list[dict] = []
    for document in documents:
        sections = _split_markdown_sections(document["text"])
        chunk_index = 0
        for section in sections:
            for text in _split_text(section, max_chars=max_chars, overlap_chars=overlap_chars):
                chunk_index += 1
                chunks.append(
                    {
                        "chunk_id": f"{document['topic']}::{chunk_index:03d}",
                        "policy_id": document["policy_id"],
                        "policy_ids": document.get("policy_ids", []),
                        "source_file": document["source_file"],
                        "topic": document["topic"],
                        "title": document["title"],
                        "chunk_index": chunk_index,
                        "chunk_text": text.strip(),
                    }
                )
    return chunks


def _split_markdown_sections(text: str) -> list[str]:
    sections: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        if line.startswith("## ") and current:
            sections.append("\n".join(current).strip())
            current = [line]
        else:
            current.append(line)
    if current:
        sections.append("\n".join(current).strip())
    return [section for section in sections if section]


def _split_text(text: str, max_chars: int, overlap_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        split_at = text.rfind("\n", start, end)
        if split_at <= start + 100:
            split_at = end
        chunk = text[start:split_at].strip()
        if chunk:
            chunks.append(chunk)
        if split_at >= len(text):
            break
        start = max(0, split_at - overlap_chars)
    return chunks

