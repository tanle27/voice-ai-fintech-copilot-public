"""Load synthetic markdown policy documents for policy RAG."""

from __future__ import annotations

import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_POLICY_DIR = PROJECT_ROOT / "data" / "policies"

POLICY_ID_PATTERN = re.compile(r"Policy IDs?:\s*(.+)", re.IGNORECASE)
BACKTICK_ID_PATTERN = re.compile(r"`([^`]+)`")


def load_policy_documents(policy_dir: Path | str = DEFAULT_POLICY_DIR) -> list[dict]:
    """Load all markdown policy documents from a directory."""
    directory = Path(policy_dir)
    if not directory.exists():
        raise FileNotFoundError(f"Policy directory does not exist: {directory}")

    documents = [load_policy_document(path) for path in sorted(directory.glob("*.md"))]
    return [document for document in documents if document["text"].strip()]


def load_policy_document(path: Path | str) -> dict:
    """Load one markdown policy document and extract lightweight metadata."""
    document_path = Path(path)
    text = document_path.read_text(encoding="utf-8")
    policy_ids = _extract_policy_ids(text)
    return {
        "source_file": document_path.name,
        "source_path": str(document_path),
        "topic": document_path.stem,
        "title": _extract_title(text) or document_path.stem.replace("_", " ").title(),
        "policy_id": policy_ids[0] if policy_ids else document_path.stem.upper(),
        "policy_ids": policy_ids,
        "text": text.strip(),
    }


def _extract_title(text: str) -> str | None:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return None


def _extract_policy_ids(text: str) -> list[str]:
    ids: list[str] = []
    for line in text.splitlines():
        match = POLICY_ID_PATTERN.search(line)
        if not match:
            continue
        ids.extend(BACKTICK_ID_PATTERN.findall(match.group(1)))
    return ids

