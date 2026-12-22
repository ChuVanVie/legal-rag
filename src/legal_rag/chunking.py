"""Chia điều luật thành các đoạn nhỏ (chunk) — giai đoạn 4.

Cấu trúc một điều luật Việt Nam:
    Điều 5. Xử phạt người điều khiển xe ô tô ...        <- title
    <đoạn dẫn, có thể không có>
    1. Phạt tiền từ 200.000 đồng đến 400.000 đồng ...:   <- khoản (dòng dẫn của khoản)
    a) Không chấp hành hiệu lệnh ...;                    <- điểm
    b) ...
    2. ...

Các chiến lược (`strategy`):
    article   cả điều là một chunk (baseline)
    khoan     mỗi khoản một chunk, gồm các điểm của nó
    diem      như `khoan`, nhưng khoản dài hơn `split_over` âm tiết thì tách theo điểm, mỗi chunk
              điểm được ghép dòng dẫn của khoản ("Phạt tiền từ X đến Y đối với...:"),
              nếu không thì điểm mất mức phạt
    window    cửa sổ trượt `size` âm tiết, chồng lấn `overlap` âm tiết

Độ dài tính theo âm tiết (tách theo khoảng trắng) để không phụ thuộc tokenizer của
model nào. Một âm tiết ≈ 1,2 token e5 (đo ở giai đoạn 0: trung vị 183 âm tiết ≈ 226 token).

Mọi chiến lược đều có thể thêm `header` vào đầu mỗi chunk:
    none        chỉ nội dung
    title       "Điều 5. Xử phạt ..." + nội dung
    doc_title   "Nghị định 100/2019/NĐ-CP. Điều 5. Xử phạt ..." + nội dung

Qrels tính theo điều luật, nên kết quả tìm theo chunk phải quy về điều luật cha
bằng `collapse` (điểm của điều = điểm cao nhất trong các chunk của nó).
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from dataclasses import dataclass

from legal_rag import data as D

_KHOAN = re.compile(r"^(\d+)\.(?!\d)\s*")       # "1. " nhưng không phải "1.1."
_DIEM = re.compile(r"^([a-zđ])\)\s*")            # "a) ", "đ) "
# thứ tự chữ cái của điểm trong văn bản pháp luật (không có f, j, w, z; có đ)
_DIEM_ORDER = "a b c d đ e g h i k l m n o p q r s t u v x y".split()

DOC_TYPES = {
    "nđ": "Nghị định", "nd": "Nghị định", "nð": "Nghị định",
    "tt": "Thông tư", "ttlt": "Thông tư liên tịch", "qđ": "Quyết định",
    "qh": "Luật", "hđnn": "Pháp lệnh",
}


@dataclass(frozen=True)
class Chunk:
    id: str           # "<article_id>#<số thứ tự>"
    article_id: str
    kind: str         # article | khoan | diem | window
    text: str         # đã gồm header (nếu có)


@dataclass
class Khoan:
    number: int
    lead: str                 # dòng dẫn của khoản (trước điểm a)
    diem: list[str]           # nội dung từng điểm (kể cả các dòng "-" bên dưới)

    def text(self) -> str:
        return "\n".join([self.lead, *self.diem]).strip()


def doc_label(doc_id: str) -> str:
    """'100/2019/nđ-cp' -> 'Nghị định 100/2019/NĐ-CP' (gần đúng, chỉ dựa vào ký hiệu)."""
    tail = doc_id.split("/")[-1]
    m = re.match(r"[^\d-]+", tail)
    kind = DOC_TYPES.get(m.group(0) if m else "", "Văn bản")
    return f"{kind} {doc_id.upper()}"


def parse(text: str) -> tuple[str, list[Khoan]]:
    """Tách (đoạn dẫn, các khoản). Điều không có khoản -> ("toàn bộ text", []).

    Chỉ coi một dòng "N." là khoản mới nếu N đúng bằng khoản trước + 1 (khoản đầu là 1),
    để danh sách đánh số lồng bên trong một khoản không bị nhận nhầm là khoản.
    Tương tự với điểm: phải đúng chữ cái tiếp theo.
    """
    lead_lines: list[str] = []
    khoans: list[Khoan] = []
    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            continue
        m = _KHOAN.match(line)
        expected = khoans[-1].number + 1 if khoans else 1
        if m and int(m.group(1)) == expected:
            khoans.append(Khoan(number=expected, lead=line, diem=[]))
            continue
        if not khoans:
            lead_lines.append(line)
            continue
        k = khoans[-1]
        md = _DIEM.match(line)
        nxt = _DIEM_ORDER[len(k.diem)] if len(k.diem) < len(_DIEM_ORDER) else None
        if md and md.group(1) == nxt:
            k.diem.append(line)
        elif k.diem:
            k.diem[-1] += "\n" + line   # dòng "-", "+" hoặc dòng tiếp theo thuộc điểm cuối
        else:
            k.lead += "\n" + line
    return "\n".join(lead_lines), khoans


def _words(s: str) -> list[str]:
    return s.split()


def _windows(text: str, size: int, overlap: int) -> list[str]:
    w = _words(text)
    if len(w) <= size:
        return [text]
    step = size - overlap
    return [" ".join(w[i:i + size]) for i in range(0, max(len(w) - overlap, 1), step)]


def _header(a: D.Article, header: str) -> str:
    if header == "none":
        return ""
    if header == "title":
        return a.title + "\n"
    if header == "doc_title":
        return f"{doc_label(a.doc_id)}. {a.title}\n"
    raise ValueError(header)


def chunk_article(
    a: D.Article,
    strategy: str = "khoan",
    header: str = "title",
    max_words: int = 300,
    split_over: int = 200,
    size: int = 200,
    overlap: int = 50,
    lead: str = "prepend",
) -> list[Chunk]:
    """Chia một điều luật.

    max_words: (khoan/diem) giới hạn cứng: chunk nào vẫn dài hơn mức này thì cắt tiếp bằng
               cửa sổ trượt, để không chunk nào vượt quá giới hạn token của model embedding.
               Tính trên nội dung, chưa gồm header. `article` giữ nguyên cả điều làm mốc so sánh.
    split_over:(diem) khoản dài hơn mức này mới bị tách theo điểm.
    lead:      đoạn dẫn trước khoản 1: "prepend" ghép vào đầu mỗi khoản, "separate" để thành chunk riêng.
    """
    h = _header(a, header)
    # 356 điều có text rỗng, nội dung nằm trong title
    body = a.text if a.text.strip() else ""
    pieces: list[tuple[str, str]] = []  # (kind, text)

    if strategy == "article" or not body:
        pieces = [("article", body)]
    elif strategy == "window":
        pieces = [("window", t) for t in _windows(body, size, overlap)]
    elif strategy in ("khoan", "diem"):
        intro, khoans = parse(body)
        if not khoans:
            pieces = [("article", body)]
        else:
            pre = intro + "\n" if (intro and lead == "prepend") else ""
            if intro and lead == "separate":
                pieces.append(("lead", intro))
            for k in khoans:
                if strategy == "diem" and k.diem and len(_words(k.text())) > split_over:
                    pieces += [("diem", f"{pre}{k.lead}\n{d}") for d in k.diem]
                else:
                    pieces.append(("khoan", pre + k.text()))
    else:
        raise ValueError(strategy)

    # chốt an toàn: chunk còn quá dài thì cắt tiếp bằng cửa sổ trượt
    final: list[tuple[str, str]] = []
    for kind, t in pieces:
        if strategy in ("khoan", "diem") and len(_words(t)) > max_words:
            final += [(kind, w) for w in _windows(t, max_words, overlap)]
        else:
            final.append((kind, t))
    return [Chunk(f"{a.id}#{i}", a.id, kind, (h + t).strip()) for i, (kind, t) in enumerate(final)]


def chunk_corpus(corpus: dict[str, D.Article], **kw) -> list[Chunk]:
    out: list[Chunk] = []
    for a in corpus.values():
        out += chunk_article(a, **kw)
    return out


def chunk_tag(chunks: list[Chunk], strategy: str, header: str) -> str:
    """Tên cache của một cách chia: gồm hash nội dung, nên đổi code hay tham số là đổi tên cache."""
    h = hashlib.sha1()
    for c in chunks:
        h.update(f"{c.id}\0{c.text}\0".encode("utf-8"))
    return f"{strategy}-{header}-{h.hexdigest()[:8]}"


def collapse(ranked_chunks: Iterable[tuple[str, float]], k: int) -> list[tuple[str, float]]:
    """Quy kết quả chunk về điều luật cha: giữ lần xuất hiện đầu tiên (= điểm cao nhất)."""
    seen: dict[str, float] = {}
    for chunk_id, score in ranked_chunks:
        aid = chunk_id.rsplit("#", 1)[0]
        if aid not in seen:
            seen[aid] = score
            if len(seen) == k:
                break
    return list(seen.items())
