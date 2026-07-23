from pathlib import Path

from src.conversation import states
from src.tools.escalation_tools import detect_escalation_risk
from src.voice.formatting import (
    format_interest_rate_annual,
    format_tenor_months,
    localize_offer_name,
    normalize_vietnamese_tts_text,
)
from src.voice.stt import transcribe_audio
from src.voice.tts import synthesize_speech
from src.voice.voice_orchestrator import _format_amount, handle_voice_turn, vietnamese_response_from_trace


class FakeSTTClient:
    def __init__(self, transcript: str = "Tôi mất việc rồi tháng này không trả được.") -> None:
        self.transcript = transcript
        self.audio_path = None

    def transcribe(self, audio_path: Path | str) -> dict:
        self.audio_path = Path(audio_path)
        return {
            "success": True,
            "provider": "fake",
            "model": "fake-stt",
            "language": "vi",
            "transcript": self.transcript,
        }


class FakeTTSClient:
    def __init__(self) -> None:
        self.text = ""

    def synthesize(self, text: str) -> dict:
        self.text = text
        return {
            "success": True,
            "provider": "fake",
            "model": "fake-tts",
            "voice": "fake",
            "response_format": "mp3",
            "audio_bytes": b"fake-audio",
        }


def test_stt_wrapper_uses_injected_client(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("STT_PROVIDER", "openai")
    audio_path = tmp_path / "input.wav"
    audio_path.write_bytes(b"audio")
    client = FakeSTTClient("Tôi có khoản vay nào không?")

    result = transcribe_audio(audio_path, client=client)

    assert result["success"] is True
    assert result["transcript"] == "Tôi có khoản vay nào không?"
    assert client.audio_path == audio_path


def test_tts_wrapper_uses_injected_client(monkeypatch) -> None:
    monkeypatch.setenv("TTS_PROVIDER", "openai")
    client = FakeTTSClient()

    result = synthesize_speech("Dạ, tôi có thể hỗ trợ.", client=client)

    assert result["success"] is True
    assert result["audio_bytes"] == b"fake-audio"
    assert client.text == "Dạ, tôi có thể hỗ trợ."


def test_tts_normalizes_vietnamese_currency_separators(monkeypatch) -> None:
    monkeypatch.setenv("TTS_PROVIDER", "openai")
    client = FakeTTSClient()

    result = synthesize_speech("Hạn mức là 27.500.000 VND, trả góp 1,500,000.", client=client)

    expected = "Hạn mức là hai mươi bảy triệu năm trăm nghìn đồng, trả góp một triệu năm trăm nghìn đồng."
    assert result["success"] is True
    assert result["speech_text"] == expected
    assert client.text == expected
    assert normalize_vietnamese_tts_text("27,500,000") == "hai mươi bảy triệu năm trăm nghìn đồng"


def test_voice_orchestrator_passes_vietnamese_transcript_to_existing_copilot(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("USE_VOICE", "true")
    monkeypatch.setenv("USE_AGENTS", "true")
    monkeypatch.setenv("USE_LLM", "false")
    monkeypatch.setenv("USE_RAG", "false")
    tts_client = FakeTTSClient()

    result = handle_voice_turn(
        conversation_id="CONV_VOICE_TEST",
        customer_id="CUST_0003",
        current_state=states.START,
        conversation_history=[],
        transcript_text="Tôi mất việc rồi tháng này không trả được.",
        tts_client=tts_client,
        output_dir=tmp_path,
    )

    assert result["success"] is True
    assert result["transcript"] == "Tôi mất việc rồi tháng này không trả được."
    assert "chuyên viên" in result["assistant_response"]
    assert result["output_audio_path"]
    assert result["trace"]["current_state"] == states.HUMAN_ESCALATION
    assert "hardship" in result["trace"]["risk_result"]["risk_types"]
    assert result["trace"]["guardrail_result"]["passed"] is True


def test_vietnamese_escalation_phrases_trigger_risk_detection() -> None:
    cases = [
        ("Tôi mất việc rồi tháng này không trả được.", "hardship"),
        ("Khoản nợ này không phải của tôi.", "dispute"),
        ("Việc thu hồi nợ này có hợp pháp không?", "legal"),
        ("Tôi muốn gặp nhân viên.", "human_request"),
    ]

    for message, expected_risk in cases:
        result = detect_escalation_risk(
            customer_id="CUST_0001",
            user_message=message,
            current_state=states.START,
            conversation_history=[],
            known_flags={},
        )
        assert result["risk_detected"] is True
        assert expected_risk in result["risk_types"]


def test_voice_amounts_use_unambiguous_vietnamese_currency_words() -> None:
    assert _format_amount(27_500_000) == "27.500.000 VND"
    assert _format_amount(1_500_000) == "1.500.000 VND"


def test_voice_offer_response_uses_localized_financial_display_values() -> None:
    response = vietnamese_response_from_trace(
        {
            "current_state": states.OFFER_EXPLANATION,
            "intent_result": {"intent": "offer_terms_query"},
            "tool_results": {
                "offer_eligibility": {
                    "offers": [
                        {
                            "offer_type": "credit_card",
                            "offer_name": "Synthetic Credit Card Offer",
                            "max_amount": 27_500_000,
                            "interest_rate_annual": 17.5,
                            "tenor_months": 18,
                            "monthly_payment_estimate": 1_500_000,
                        }
                    ]
                }
            },
        }
    )

    assert "Ưu đãi thẻ tín dụng tổng hợp" in response
    assert "27.500.000 VND" in response
    assert "18 tháng" in response
    assert "17,5%/năm" in response
    assert "1.500.000 VND" in response
    assert "Synthetic Credit Card Offer" not in response
    assert normalize_vietnamese_tts_text(response).count("đồng") == 2


def test_vietnamese_financial_formatters_are_centralized() -> None:
    assert format_interest_rate_annual(17.5) == "17,5%/năm"
    assert format_tenor_months(18) == "18 tháng"
    assert localize_offer_name("Synthetic Personal Loan Offer", "personal_loan") == "Ưu đãi khoản vay cá nhân tổng hợp"
