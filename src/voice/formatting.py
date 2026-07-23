"""Vietnamese presentation and speech formatting for synthetic financial values."""

from __future__ import annotations

import re


_GROUPED_VND_AMOUNT_PATTERN = re.compile(
    r"(?<![\w.,])(?P<amount>\d{1,3}(?:[.,]\d{3})+)(?:\s*(?:vnd|đồng))?(?!\w)",
    re.IGNORECASE,
)
_OFFER_TYPE_LABELS = {
    "credit_card": "Ưu đãi thẻ tín dụng tổng hợp",
    "bnpl_limit_increase": "Ưu đãi tăng hạn mức mua trước trả sau tổng hợp",
    "insurance_cross_sell": "Ưu đãi bảo hiểm tổng hợp",
    "personal_loan": "Ưu đãi khoản vay cá nhân tổng hợp",
}


def format_vnd_display(value: object) -> str:
    """Format a whole VND amount for readable Vietnamese UI text."""
    try:
        amount = int(float(value))
    except (TypeError, ValueError):
        return str(value)
    return f"{amount:,}".replace(",", ".") + " VND"


def format_interest_rate_annual(value: object) -> str:
    """Format an annual percentage with a Vietnamese decimal separator."""
    try:
        rate = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{rate:g}".replace(".", ",") + "%/năm"


def format_tenor_months(value: object) -> str:
    """Format a numeric tenor as a Vietnamese duration."""
    try:
        months = int(float(value))
    except (TypeError, ValueError):
        return str(value)
    return f"{months} tháng"


def localize_offer_name(offer_name: object, offer_type: object = None) -> str:
    """Use a Vietnamese customer-facing offer label while preserving raw tool data."""
    normalized_type = str(offer_type or "").strip().lower()
    if normalized_type in _OFFER_TYPE_LABELS:
        return _OFFER_TYPE_LABELS[normalized_type]

    normalized_name = str(offer_name or "").strip().lower()
    for offer_type_key, label in _OFFER_TYPE_LABELS.items():
        if offer_type_key.replace("_", " ") in normalized_name:
            return label
    return str(offer_name or "ưu đãi tổng hợp")


def normalize_vietnamese_tts_text(text: str) -> str:
    """Replace grouped VND digits with words so TTS cannot misread separators."""
    if not text:
        return text
    return _GROUPED_VND_AMOUNT_PATTERN.sub(_grouped_amount_to_words, text)


def _grouped_amount_to_words(match: re.Match[str]) -> str:
    amount = int(match.group("amount").replace(".", "").replace(",", ""))
    return f"{vietnamese_integer_words(amount)} đồng"


def vietnamese_integer_words(value: int) -> str:
    if value == 0:
        return "không"
    if value < 0:
        return f"âm {vietnamese_integer_words(abs(value))}"

    scales = ["", "nghìn", "triệu", "tỷ"]
    groups: list[int] = []
    while value:
        groups.append(value % 1000)
        value //= 1000

    parts: list[str] = []
    for index in range(len(groups) - 1, -1, -1):
        group = groups[index]
        if not group:
            continue
        include_hundreds = index < len(groups) - 1 and group < 100
        words = _vietnamese_three_digit_words(group, include_hundreds=include_hundreds)
        scale = scales[index] if index < len(scales) else ""
        parts.append(f"{words} {scale}".strip())
    return " ".join(parts)


def _vietnamese_three_digit_words(value: int, *, include_hundreds: bool = False) -> str:
    hundreds, remainder = divmod(value, 100)
    tens, units = divmod(remainder, 10)
    digits = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]
    parts: list[str] = []

    if hundreds or include_hundreds:
        parts.extend([digits[hundreds], "trăm"])
    if tens:
        parts.append("mười" if tens == 1 else f"{digits[tens]} mươi")
        if units:
            if units == 1 and tens > 1:
                parts.append("mốt")
            elif units == 5:
                parts.append("lăm")
            else:
                parts.append(digits[units])
    elif units:
        if hundreds or include_hundreds:
            parts.append("lẻ")
        parts.append(digits[units])
    return " ".join(parts)
