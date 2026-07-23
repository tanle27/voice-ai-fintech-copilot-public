"""Local Chroma vector store for synthetic policy chunks."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable

from src.rag.chunker import chunk_policy_documents
from src.rag.document_loader import DEFAULT_POLICY_DIR, load_policy_documents


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_VECTOR_STORE_DIR = PROJECT_ROOT / "data" / "vector_store"
DEFAULT_COLLECTION_NAME = "synthetic_policy_chunks"
DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"


class MissingRagDependencyError(RuntimeError):
    """Raised when optional RAG dependencies are unavailable."""


def rebuild_vector_store(
    policy_dir: Path | str = DEFAULT_POLICY_DIR,
    persist_dir: Path | str = DEFAULT_VECTOR_STORE_DIR,
    collection_name: str = DEFAULT_COLLECTION_NAME,
    embedding_model: str = DEFAULT_EMBEDDING_MODEL,
    reset: bool = True,
) -> dict:
    """Load policy docs, chunk them, embed them, and persist a Chroma collection."""
    documents = load_policy_documents(policy_dir)
    chunks = chunk_policy_documents(documents)
    return build_vector_store(
        chunks=chunks,
        persist_dir=persist_dir,
        collection_name=collection_name,
        embedding_model=embedding_model,
        reset=reset,
    )


def build_vector_store(
    chunks: list[dict],
    persist_dir: Path | str = DEFAULT_VECTOR_STORE_DIR,
    collection_name: str = DEFAULT_COLLECTION_NAME,
    embedding_model: str = DEFAULT_EMBEDDING_MODEL,
    reset: bool = True,
) -> dict:
    """Persist policy chunks in Chroma using OpenAI embeddings."""
    if not chunks:
        raise ValueError("No chunks were provided for vector store build.")

    chromadb = _import_chromadb()
    client = chromadb.PersistentClient(path=str(Path(persist_dir)))
    if reset:
        try:
            client.delete_collection(collection_name)
        except Exception:
            pass

    collection = client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )
    texts = [chunk["chunk_text"] for chunk in chunks]
    embeddings = embed_texts(texts, model=embedding_model)
    collection.add(
        ids=[chunk["chunk_id"] for chunk in chunks],
        embeddings=embeddings,
        documents=texts,
        metadatas=[_chunk_metadata(chunk) for chunk in chunks],
    )
    return {
        "success": True,
        "persist_dir": str(Path(persist_dir)),
        "collection_name": collection_name,
        "embedding_model": embedding_model,
        "document_count": len({chunk["source_file"] for chunk in chunks}),
        "chunk_count": len(chunks),
    }


def query_vector_store(
    query: str,
    top_k: int = 3,
    persist_dir: Path | str = DEFAULT_VECTOR_STORE_DIR,
    collection_name: str = DEFAULT_COLLECTION_NAME,
    embedding_model: str = DEFAULT_EMBEDDING_MODEL,
) -> list[dict]:
    """Query the local Chroma policy collection."""
    if top_k <= 0:
        raise ValueError("top_k must be positive")

    chromadb = _import_chromadb()
    client = chromadb.PersistentClient(path=str(Path(persist_dir)))
    collection = client.get_collection(name=collection_name)
    query_embedding = embed_texts([query], model=embedding_model)[0]
    raw = collection.query(query_embeddings=[query_embedding], n_results=top_k)
    return _normalize_query_results(raw)


def embed_texts(texts: Iterable[str], model: str = DEFAULT_EMBEDDING_MODEL) -> list[list[float]]:
    """Embed texts with OpenAI embeddings."""
    openai = _import_openai()
    client = openai.OpenAI()
    response = client.embeddings.create(model=model, input=list(texts))
    return [item.embedding for item in response.data]


def _chunk_metadata(chunk: dict) -> dict:
    return {
        "policy_id": chunk.get("policy_id", ""),
        "policy_ids": ",".join(chunk.get("policy_ids") or []),
        "source_file": chunk.get("source_file", ""),
        "topic": chunk.get("topic", ""),
        "title": chunk.get("title", ""),
        "chunk_index": int(chunk.get("chunk_index", 0)),
    }


def _normalize_query_results(raw: dict) -> list[dict]:
    ids = raw.get("ids", [[]])[0]
    documents = raw.get("documents", [[]])[0]
    metadatas = raw.get("metadatas", [[]])[0]
    distances = raw.get("distances", [[]])[0] if raw.get("distances") else [None] * len(ids)

    results: list[dict] = []
    for index, chunk_id in enumerate(ids):
        metadata = metadatas[index] or {}
        distance = distances[index]
        score = None if distance is None else round(1 / (1 + float(distance)), 6)
        results.append(
            {
                "chunk_id": chunk_id,
                "policy_id": metadata.get("policy_id", ""),
                "source_file": metadata.get("source_file", ""),
                "chunk_text": documents[index],
                "score": score,
                "metadata": metadata,
            }
        )
    return results


def _import_chromadb():
    try:
        import chromadb
    except ModuleNotFoundError as exc:
        raise MissingRagDependencyError(
            "chromadb is required for policy RAG. Install dependencies with `pip install -r requirements.txt`."
        ) from exc
    return chromadb


def _import_openai():
    try:
        import openai
    except ModuleNotFoundError as exc:
        raise MissingRagDependencyError(
            "openai is required for policy RAG embeddings. Install dependencies with `pip install -r requirements.txt`."
        ) from exc
    return openai


def main() -> None:
    parser = argparse.ArgumentParser(description="Rebuild the local synthetic policy Chroma vector store.")
    parser.add_argument("--policy-dir", default=str(DEFAULT_POLICY_DIR))
    parser.add_argument("--persist-dir", default=str(DEFAULT_VECTOR_STORE_DIR))
    parser.add_argument("--collection-name", default=DEFAULT_COLLECTION_NAME)
    parser.add_argument("--embedding-model", default=DEFAULT_EMBEDDING_MODEL)
    parser.add_argument("--no-reset", action="store_true")
    args = parser.parse_args()

    result = rebuild_vector_store(
        policy_dir=args.policy_dir,
        persist_dir=args.persist_dir,
        collection_name=args.collection_name,
        embedding_model=args.embedding_model,
        reset=not args.no_reset,
    )
    for key, value in result.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()

