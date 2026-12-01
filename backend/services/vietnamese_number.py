"""Chuyển đổi số tiền VNĐ sang chữ tiếng Việt chuẩn văn bản pháp lý."""

_DIGITS = ("không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín")
_SCALES = ("", "nghìn", "triệu", "tỷ", "nghìn tỷ", "triệu tỷ")


def _read_three_digits(number: int, is_highest_group: bool) -> str:
    hundreds = number // 100
    tens = (number % 100) // 10
    ones = number % 10
    parts: list[str] = []

    if hundreds > 0 or not is_highest_group:
        parts.append(f"{_DIGITS[hundreds]} trăm")
        if tens == 0 and ones > 0:
            parts.append("lẻ")

    if tens > 1:
        parts.append(f"{_DIGITS[tens]} mươi")
        if ones == 1:
            parts.append("mốt")
        elif ones == 4:
            parts.append("tư")
        elif ones == 5:
            parts.append("lăm")
        elif ones > 0:
            parts.append(_DIGITS[ones])
    elif tens == 1:
        parts.append("mười")
        if ones == 5:
            parts.append("lăm")
        elif ones > 0:
            parts.append(_DIGITS[ones])
    elif ones > 0:
        parts.append(_DIGITS[ones])

    return " ".join(parts)


def number_to_vietnamese_words(amount: int) -> str:
    """Chuyển số nguyên VNĐ sang chuỗi chữ tiếng Việt viết hoa chữ cái đầu, kết thúc bằng 'đồng chẵn'."""
    try:
        value = int(round(amount))
    except (TypeError, ValueError):
        return "Không đồng"

    if value == 0:
        return "Không đồng"

    prefix = "Âm " if value < 0 else ""
    value = abs(value)

    groups: list[int] = []
    while value > 0:
        groups.append(value % 1000)
        value //= 1000

    group_texts: list[str] = []
    highest_idx = len(groups) - 1
    for idx in range(highest_idx, -1, -1):
        grp = groups[idx]
        if grp == 0:
            continue
        is_highest = idx == highest_idx
        text = _read_three_digits(grp, is_highest_group=is_highest)
        scale = _SCALES[idx] if idx < len(_SCALES) else ""
        if scale:
            group_texts.append(f"{text} {scale}")
        else:
            group_texts.append(text)

    sentence = f"{prefix}{' '.join(group_texts)} đồng chẵn".strip()
    return sentence[0].upper() + sentence[1:]
