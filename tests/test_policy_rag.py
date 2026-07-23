from pathlib import Path

from src.rag.chunker import chunk_policy_documents
from src.rag.document_loader import load_policy_document, load_policy_documents
from src.rag.retriever import build_policy_query, retrieve_policy_chunks


def test_load_policy_documents_reads_markdown_metadata() -> None:
    documents = load_policy_documents()

    source_files = {document["source_file"] for document in documents}
    assert "collections_tone.md" in source_files
    assert "sales_disclosure.md" in source_files
    assert all(document["policy_id"] for document in documents)
    assert all(document["text"] for document in documents)


def test_load_policy_document_extracts_multiple_policy_ids(tmp_path: Path) -> None:
    policy_path = tmp_path / "privacy_contact.md"
    policy_path.write_text(
        "# Privacy\n\nPolicy IDs: `POL_PRIVACY`, `POL_CONTACT_CONSENT`\n\nSynthetic content.",
        encoding="utf-8",
    )

    document = load_policy_document(policy_path)

    assert document["policy_id"] == "POL_PRIVACY"
    assert document["policy_ids"] == ["POL_PRIVACY", "POL_CONTACT_CONSENT"]
    assert document["topic"] == "privacy_contact"


def test_chunk_policy_documents_creates_small_chunks() -> None:
    documents = load_policy_documents()
    chunks = chunk_policy_documents(documents, max_chars=500, overlap_chars=50)

    assert chunks
    assert all(chunk["chunk_id"] for chunk in chunks)
    assert all(chunk["policy_id"] for chunk in chunks)
    assert all(chunk["source_file"].endswith(".md") for chunk in chunks)
    assert all(len(chunk["chunk_text"]) <= 500 for chunk in chunks)


def test_retrieve_policy_chunks_returns_structured_output() -> None:
    def fake_query_fn(**kwargs):
        assert "state: COLLECTION_REMINDER" in kwargs["query"]
        assert "risk types: hardship" in kwargs["query"]
        return [
            {
                "policy_id": "POL_COLLECTION_TONE",
                "source_file": "collections_tone.md",
                "chunk_text": "Use respectful collections tone.",
                "score": 0.91,
            }
        ]

    result = retrieve_policy_chunks(
        user_message="How much do I owe?",
        current_state="COLLECTION_REMINDER",
        intent="collection_status_query",
        risk_result={"risk_detected": True, "risk_types": ["hardship"], "risk_level": "high"},
        top_k=1,
        query_fn=fake_query_fn,
    )

    assert result["success"] is True
    assert result["enabled"] is True
    assert result["query"] == build_policy_query(
        "How much do I owe?",
        "COLLECTION_REMINDER",
        "collection_status_query",
        {"risk_detected": True, "risk_types": ["hardship"], "risk_level": "high"},
    )
    assert result["retrieved_chunks"] == [
        {
            "policy_id": "POL_COLLECTION_TONE",
            "source_file": "collections_tone.md",
            "chunk_text": "Use respectful collections tone.",
            "score": 0.91,
        }
    ]


def test_default_retriever_uses_local_bm25_for_policy_chunks() -> None:
    result = retrieve_policy_chunks(
        user_message="How much do I owe?",
        current_state="COLLECTION_REMINDER",
        intent="collection_status_query",
        risk_result={"risk_detected": False, "risk_types": [], "risk_level": "low"},
        top_k=2,
    )

    assert result["success"] is True
    assert result["backend"] == "bm25"
    assert result["retrieved_chunks"][0]["policy_id"] == "POL_COLLECTION_TONE"


def test_bm25_query_expansion_handles_escalation_synonyms() -> None:
    legal = retrieve_policy_chunks(
        user_message="Is this collection legal?",
        current_state="HUMAN_ESCALATION",
        intent="legal_advice_request",
        risk_result={"risk_detected": True, "risk_types": ["legal"], "risk_level": "high"},
        top_k=1,
    )
    dispute = retrieve_policy_chunks(
        user_message="This debt is not mine.",
        current_state="HUMAN_ESCALATION",
        intent="debt_dispute",
        risk_result={"risk_detected": True, "risk_types": ["dispute"], "risk_level": "critical"},
        top_k=1,
    )

    assert legal["retrieved_chunks"][0]["policy_id"] == "POL_NO_LEGAL_ADVICE"
    assert dispute["retrieved_chunks"][0]["policy_id"] == "POL_DISPUTE"
