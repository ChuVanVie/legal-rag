"""Nối thêm từ của luật vào câu hỏi viết bằng lời đời thường.

"Vượt đèn đỏ" không có trong điều luật nào, luật viết là "không chấp hành hiệu lệnh của đèn tín hiệu giao thông".
Bảng dưới do người viết, chỉ gồm cách nói gần như luôn mang một nghĩa. Câu hỏi gốc giữ nguyên, từ của luật nối ở cuối.
Chỉ dùng để tìm điều luật và chọn khoản, điểm đưa cho model; model vẫn đọc câu hỏi gốc.
"""

from __future__ import annotations

import re
import unicodedata

_DRIVE = r"(?:lái|chạy|đi xe|xe máy|xe hơi|ô tô|tài xế)"
_DRINK = r"(?:uống (?:rượu|bia)|rượu bia|say rượu|say xỉn|nhậu)"

# (cách nói, từ của luật); không phân biệt hoa thường
TRAFFIC: list[tuple[str, str]] = [
    (r"(?:vượt|qua|dừng|lúc|khi)\b[^,.?]{0,20}\bđèn (?:đỏ|vàng)", "không chấp hành hiệu lệnh của đèn tín hiệu giao thông"),
    (rf"{_DRIVE}\b.*\b{_DRINK}|{_DRINK}\b.*\b{_DRIVE}", "điều khiển xe trên đường mà trong máu hoặc hơi thở có nồng độ cồn"),
    (r"xe hơi", "xe ô tô"),
    (r"bằng lái|gplx", "giấy phép lái xe"),
    (r"cà vẹt|giấy tờ xe", "giấy đăng ký xe"),
    (r"xi[ -]?nhan", "tín hiệu báo hướng rẽ khi chuyển hướng, chuyển làn đường"),
    (r"(?:chở|kẹp|tống) (?:3|ba)\b", "chở theo 02 người trên xe"),
    (r"(?:lên|trên) (?:vỉa hè|lề)|leo lề", "điều khiển xe đi trên hè phố"),
    (r"không chính chủ|chưa sang tên|không sang tên", "không làm thủ tục đăng ký sang tên xe"),
    (r"(?<!tốc )(?<!mật )(?<!chế )độ xe", "tự ý thay đổi kết cấu, hình dáng, đặc tính của xe"),
    (r"nón bảo hiểm", "mũ bảo hiểm"),
    (r"đậu xe", "đỗ xe"),
]
OTHER: list[tuple[str, str]] = [
    # đất đai, lao động, dân sự
    (r"sổ đỏ|sổ hồng", "giấy chứng nhận quyền sử dụng đất, quyền sở hữu nhà ở và tài sản khác gắn liền với đất"),
    (r"đuổi việc", "sa thải, đơn phương chấm dứt hợp đồng lao động"),
    (r"tăng ca", "làm thêm giờ"),
    (r"nghỉ đẻ|nghỉ sinh", "nghỉ thai sản"),
    (r"tiền thất nghiệp", "trợ cấp thất nghiệp"),
    (r"ly dị", "ly hôn"),
    (r"(?:tiền|bỏ|mất) cọc", "đặt cọc"),
    (r"đi lính|đi bộ đội", "gọi nhập ngũ, nghĩa vụ quân sự"),
    # trật tự
    (r"đánh bài|cá độ|(?:chơi|đánh|ghi) (?:số )?đề|cờ bạc", "đánh bạc trái phép"),
    (r"ăn trộm|ăn cắp", "trộm cắp tài sản"),
    # viết tắt; không có BHXH, BHYT vì hai chữ này có sẵn trong luật và model đã quen, thêm vào không tốt hơn
    (r"cccd", "thẻ căn cước công dân"),
    (r"cmnd|chứng minh thư", "chứng minh nhân dân"),
]


def _compile(terms: list[tuple[str, str]]) -> list[tuple[re.Pattern, str]]:
    return [(re.compile(rf"\b(?:{p})\b", re.IGNORECASE), legal) for p, legal in terms]


_TRAFFIC, _OTHER = _compile(TRAFFIC), _compile(OTHER)
_MOTORBIKE = re.compile(r"\bxe máy\b(?! chuyên dùng)", re.IGNORECASE)


def legal_terms(question: str) -> list[str]:
    """Từ của luật cho các cách nói có trong câu hỏi, bỏ những từ câu hỏi đã có sẵn."""
    q = unicodedata.normalize("NFC", question)
    traffic = [legal for pattern, legal in _TRAFFIC if pattern.search(q)]
    if traffic and _MOTORBIKE.search(q):  # thêm cho mọi câu có "xe máy" thì điểm trên dev giảm
        traffic.append("xe mô tô, xe gắn máy")
    found = traffic + [legal for pattern, legal in _OTHER if pattern.search(q)]
    return [legal for legal in found if legal.lower() not in q.lower()]


def expand(question: str) -> str:
    terms = legal_terms(question)
    return f"{question} {'; '.join(terms)}" if terms else question
