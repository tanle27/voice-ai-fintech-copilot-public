"""Voice adapter over the existing v0.5 text copilot."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv

from src.conversation import states
from src.conversation.orchestrator import handle_user_message
from src.voice.audio_io import DEFAULT_VOICE_OUTPUT_DIR, audio_bytes_to_base64, save_audio_bytes, save_tts_audio
from src.voice.formatting import (
    format_interest_rate_annual,
    format_tenor_months,
    format_vnd_display,
    localize_offer_name,
)
from src.voice.stt import transcribe_audio
from src.voice.tts import synthesize_speech, tts_config


PROJECT_ROOT = Path(__file__).resolve().parents[2]
VOICE_ENABLED_VALUES = {"1", "true", "yes", "on"}


def is_voice_enabled(value: str | None = None) -> bool:
    load_dotenv(PROJECT_ROOT / ".env")
    raw_value = os.getenv("USE_VOICE", "false") if value is None else value
    return str(raw_value).strip().lower() in VOICE_ENABLED_VALUES


def handle_voice_turn(
    *,
    conversation_id: str,
    customer_id: str,
    current_state: str,
    conversation_history: list,
    memory: dict | None = None,
    audio_bytes: bytes | None = None,
    audio_filename: str | None = None,
    transcript_text: str | None = None,
    stt_client: Any | None = None,
    tts_client: Any | None = None,
    llm_client: Any | None = None,
    rag_query_fn: Callable[..., list[dict]] | None = None,
    output_dir: Path | str = DEFAULT_VOICE_OUTPUT_DIR,
) -> dict:
    if not is_voice_enabled():
        return {
            "success": False,
            "error_code": "VOICE_DISABLED",
            "message": "Set USE_VOICE=true to enable voice mode.",
        }

    input_audio_path = None
    if transcript_text:
        stt_result = {
            "success": True,
            "provider": "manual",
            "model": "provided_transcript",
            "language": os.getenv("VOICE_LANGUAGE", "vi"),
            "transcript": transcript_text.strip(),
        }
    else:
        if not audio_bytes:
            return {
                "success": False,
                "error_code": "MISSING_AUDIO",
                "message": "audio_bytes or transcript_text is required.",
            }
        input_audio_path = save_audio_bytes(audio_bytes, filename=audio_filename, output_dir=output_dir)
        stt_result = transcribe_audio(input_audio_path, client=stt_client)

    if not stt_result.get("success"):
        return {
            "success": False,
            "error_code": "STT_FAILED",
            "stt_result": stt_result,
            "input_audio_path": str(input_audio_path) if input_audio_path else None,
        }

    transcript = stt_result["transcript"]
    trace = handle_user_message(
        conversation_id=conversation_id,
        customer_id=customer_id,
        user_message=transcript,
        current_state=current_state,
        conversation_history=conversation_history,
        memory=memory,
        llm_client=llm_client,
        rag_query_fn=rag_query_fn,
    )
    vietnamese_response = vietnamese_response_from_trace(trace)
    tts_result = synthesize_speech(vietnamese_response, client=tts_client)
    output_audio_path = None
    output_audio_base64 = ""
    if tts_result.get("success"):
        response_format = tts_result.get("response_format") or tts_config().get("response_format", "mp3")
        output_audio_path = save_tts_audio(
            tts_result["audio_bytes"],
            conversation_id=conversation_id,
            output_dir=output_dir,
            extension=response_format,
        )
        output_audio_base64 = audio_bytes_to_base64(tts_result["audio_bytes"])

    return {
        "success": bool(tts_result.get("success")),
        "conversation_id": conversation_id,
        "customer_id": customer_id,
        "language": os.getenv("VOICE_LANGUAGE", "vi"),
        "input_audio_path": str(input_audio_path) if input_audio_path else None,
        "transcript": transcript,
        "text_response": vietnamese_response,
        "assistant_response": vietnamese_response,
        "output_audio_path": str(output_audio_path) if output_audio_path else None,
        "output_audio_base64": output_audio_base64,
        "stt_result": stt_result,
        "tts_result": {key: value for key, value in tts_result.items() if key != "audio_bytes"},
        "trace": trace,
    }


def vietnamese_response_from_trace(trace: dict) -> str:
    risk_result = trace.get("risk_result") or {}
    current_state = trace.get("current_state")
    intent = (trace.get("intent_result") or {}).get("intent", "")
    tool_results = trace.get("tool_results") or {}
    memory = trace.get("memory") or {}

    if risk_result.get("risk_detected") or current_state == states.HUMAN_ESCALATION:
        return _vietnamese_escalation_response(risk_result)
    if current_state in {states.NEEDS_DISCOVERY, states.ELIGIBILITY_CHECK}:
        return "Dạ, tôi sẽ kiểm tra thông tin tổng hợp có sẵn trước khi trao đổi về ưu đãi. Tôi không thể cam kết phê duyệt khoản vay."
    if current_state == states.OFFER_EXPLANATION:
        return _vietnamese_offer_response(tool_results, memory, intent)
    if current_state in {states.LIGHT_IDENTITY_CHECK, states.COLLECTION_REMINDER}:
        return _vietnamese_collection_status_response(tool_results, memory)
    if current_state == states.REASON_COLLECTION:
        return "Cảm ơn anh/chị đã chia sẻ. Tôi sẽ giữ trao đổi ở mức tôn trọng và dựa trên dữ liệu tổng hợp đã được phê duyệt."
    if current_state == states.REPAYMENT_OPTION:
        return _vietnamese_repayment_option_response(memory)
    if current_state == states.COMMITMENT_CAPTURE:
        commitment = memory.get("customer_commitment")
        if commitment:
            return f"Dạ, tôi đã ghi nhận ý định thanh toán anh/chị vừa nêu: {str(commitment).strip()}. Đây chưa phải là thỏa thuận thanh toán được xác nhận."
        return "Dạ, tôi đã ghi nhận ý định thanh toán của anh/chị. Đây chưa phải là thỏa thuận thanh toán được xác nhận."
    if current_state == states.SUMMARY:
        return "Dạ, tôi có thể tóm tắt cuộc trao đổi dựa trên thông tin tổng hợp và các công cụ đã được phê duyệt."
    return "Dạ, tôi có thể hỗ trợ trong phạm vi bản demo dữ liệu tổng hợp, với cách trao đổi tôn trọng và an toàn."


def _vietnamese_escalation_response(risk_result: dict) -> str:
    risk_types = set(risk_result.get("risk_types") or [])
    if "legal" in risk_types:
        return "Dạ, tôi không thể đưa ra tư vấn pháp lý. Tôi sẽ chuyển nội dung này cho bộ phận phù hợp để con người xem xét."
    if "dispute" in risk_types or "fraud" in risk_types:
        return "Dạ, cảm ơn anh/chị đã nêu vấn đề. Tôi không thể xác nhận hay bác bỏ tranh chấp trong bản demo này, nên sẽ chuyển cho chuyên viên xem xét."
    if "hardship" in risk_types or "vulnerable_customer" in risk_types:
        return "Dạ, cảm ơn anh/chị đã chia sẻ hoàn cảnh. Trường hợp này nên được chuyên viên hỗ trợ xem xét trước khi tiếp tục trao đổi về thanh toán."
    if "complaint" in risk_types:
        return "Dạ, tôi ghi nhận anh/chị muốn gửi khiếu nại. Tôi sẽ chuẩn bị thông tin để chuyển cho bộ phận phụ trách xem xét."
    if "privacy" in risk_types:
        return "Dạ, tôi có thể chuyển yêu cầu liên quan đến quyền riêng tư hoặc liên hệ cho bộ phận hỗ trợ phù hợp."
    if "human_request" in risk_types:
        return "Dạ, tôi có thể chuẩn bị nội dung cuộc trao đổi để chuyển cho nhân viên hỗ trợ."
    return "Dạ, trường hợp này có thể cần con người xem xét, nên tôi sẽ chuẩn bị thông tin để chuyển tiếp an toàn."


def _vietnamese_offer_response(tool_results: dict, memory: dict, intent: str) -> str:
    offer = tool_results.get("offer_eligibility", {})
    offers = offer.get("offers") or []
    selected_offer = offers[0] if offers else memory.get("selected_offer") or {}
    if not selected_offer:
        return "Dạ, tôi chỉ có thể giải thích ưu đãi sau khi kiểm tra thông tin tổng hợp về điều kiện phù hợp."
    name = localize_offer_name(selected_offer.get("offer_name"), selected_offer.get("offer_type"))
    amount = _format_amount(selected_offer.get("max_amount"))
    tenor = format_tenor_months(selected_offer.get("tenor_months", "được cung cấp"))
    rate = format_interest_rate_annual(selected_offer.get("interest_rate_annual", "được cung cấp"))
    payment = _format_amount(selected_offer.get("monthly_payment_estimate"))
    if intent == "offer_terms_query":
        return f"Dạ, với {name}, dữ liệu tổng hợp cho thấy hạn mức tối đa {amount}, kỳ hạn {tenor}, lãi suất {rate}, và khoản thanh toán ước tính hằng tháng {payment}."
    return f"Dạ, ưu đãi tổng hợp hiện có là {name}. Tôi có thể giải thích hạn mức, kỳ hạn, lãi suất và khoản thanh toán ước tính; thông tin này không phải cam kết phê duyệt."


def _vietnamese_collection_status_response(tool_results: dict, memory: dict) -> str:
    status = tool_results.get("collection_status", {}) or memory.get("latest_collection_status", {})
    if status.get("success"):
        amount = _format_amount(status.get("overdue_amount"))
        dpd_days = status.get("dpd_days", "được ghi nhận")
        return f"Dạ, dữ liệu tài khoản tổng hợp cho thấy số tiền quá hạn là {amount}, và khoản vay đang trễ hạn {dpd_days} ngày. Tôi có thể giải thích thông tin, nhưng không thể phê duyệt thay đổi thanh toán tại đây."
    return "Dạ, tôi có thể xem thông tin tài khoản tổng hợp khi dữ liệu thu hồi nợ có sẵn."


def _vietnamese_repayment_option_response(memory: dict) -> str:
    status = memory.get("latest_collection_status", {})
    amount_text = f" cho số tiền quá hạn {_format_amount(status.get('overdue_amount'))}" if status.get("success") else ""
    return f"Dạ, với thông tin hiện có{amount_text}, mọi thay đổi lịch trả, miễn giảm, hoặc thanh toán một phần cần được chuyên viên xác nhận."


def _format_amount(value: object) -> str:
    if value in {None, ""}:
        return "số tiền có sẵn"
    return format_vnd_display(value)
