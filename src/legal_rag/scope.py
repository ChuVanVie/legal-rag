"""Mỗi văn bản quy định về việc gì, cho ai (giai đoạn 6, docs/05 mục G7).

Kho dữ liệu không có tên văn bản, nên một điều như "Người lao động … được nghỉ 12 ngày" đọc riêng thì giống quy định chung,
dù cả nghị định chỉ dành cho người giúp việc gia đình. Thông tin đó nằm ở các điều "Phạm vi điều chỉnh" và
"Đối tượng áp dụng" (Điều 1-3) của văn bản. App hiện nguyên văn phần này cạnh câu trả lời, không qua model.
"""

from __future__ import annotations

import re

from legal_rag import data as D

_NAME = r"(phạm vi|đối tượng)( và (phạm vi|đối tượng))?( điều chỉnh và áp dụng| điều chỉnh| áp dụng)?"
HEAD = re.compile(rf"^Điều \d+[.:]?\s*{_NAME}((,| và)?\s*{_NAME})?[.:]?\s*", re.IGNORECASE)
MAX_WORDS = 120


def doc_scopes(corpus: dict[str, D.Article]) -> dict[str, dict[str, str]]:
    """{số hiệu: {"about": phạm vi điều chỉnh, "who": đối tượng áp dụng}}, thiếu phần nào thì không có khoá đó.

    Văn bản sửa đổi không có phạm vi riêng thì `about` là tên Điều 1, cho biết nó sửa văn bản nào.
    """
    out: dict[str, dict[str, str]] = {}
    for a in sorted((a for a in corpus.values() if a.article_no in ("1", "2", "3")), key=lambda a: a.article_no):
        full = " ".join(f"{a.title} {a.text}".split())  # có điều mà nội dung nằm hết trong title
        if m := HEAD.match(full):
            body = full[m.end():]
            kind = "about" if "phạm vi" in m[0].lower() else "who"
        elif a.article_no == "1" and re.match(r"Điều 1\.\s*Sửa đổi", full):
            body, kind = " ".join(a.title.split()).split(". ", 1)[-1], "about"
        else:
            continue
        w = body.split()
        if w:
            out.setdefault(a.doc_id, {}).setdefault(kind, " ".join(w[:MAX_WORDS]) + (" …" if len(w) > MAX_WORDS else ""))
    return out
