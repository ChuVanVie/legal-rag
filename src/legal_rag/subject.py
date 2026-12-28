"""Bỏ điều luật ghi rõ là dành cho loại xe khác với câu hỏi.

Nghị định xử phạt giao thông có một điều cho ô tô, một điều cho xe máy, một điều cho xe đạp, với lời văn gần như giống nhau.
Hỏi về xe máy mà đưa cả điều về xe đạp thì model nhỏ dễ chép nhầm (docs/05 mục G12).
Chỉ bỏ khi cả câu hỏi và tiêu đề điều đều nêu loại xe và không có loại nào chung.
"""

from __future__ import annotations

import re
import unicodedata

_CAR = r"ô tô"
_MOTO = r"xe mô tô|xe gắn máy"
_BIKE = r"xe đạp|xe thô sơ"
_WALK = r"người đi bộ"
_MACHINE = r"xe máy chuyên dùng|máy kéo"
_ANIMAL = r"súc vật|vật nuôi"
_IN_TITLE = {"car": _CAR, "moto": _MOTO, "bike": _BIKE, "walk": _WALK, "machine": _MACHINE, "animal": _ANIMAL}
_IN_QUESTION = {
    "car": rf"{_CAR}|xe hơi|xe tải|xe khách",
    "moto": rf"{_MOTO}|mô tô|xe máy(?! chuyên dùng)",
    "bike": _BIKE,
    "walk": r"đi bộ",
    "machine": _MACHINE,
    "animal": _ANIMAL,
}
# chỉ xét điều xử phạt theo người điều khiển; các điều khác nhắc tên xe với nghĩa khác
_PENALTY = re.compile(r"xử phạt.*(?:người điều khiển|người đi bộ)", re.IGNORECASE)


def _kinds(text: str, patterns: dict[str, str]) -> set[str]:
    t = unicodedata.normalize("NFC", text).lower()
    return {k for k, p in patterns.items() if re.search(rf"\b(?:{p})\b", t)}


def other_subject(question: str, title: str) -> bool:
    if not _PENALTY.search(title):
        return False
    asked, about = _kinds(question, _IN_QUESTION), _kinds(title, _IN_TITLE)
    return bool(asked and about and not asked & about)
