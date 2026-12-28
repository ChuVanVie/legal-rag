"""Bổ sung văn bản luật mới vào app (docs/09-them-luat-moi.md).

    python -m legal_rag.laws add "D:/luat/168.docx"                 # xem thử, chưa lưu gì
    python -m legal_rag.laws add "D:/luat/168.docx" --save \\
        --replaces "100/2019/nđ-cp+5-11,12.1,12.2.c"                # lưu và tính vector cho phần mới
    python -m legal_rag.laws list
    python -m legal_rag.laws remove 168/2024/nđ-cp

Đọc .docx, .doc (qua antiword), .txt và PDF có chữ thật. PDF scan bị từ chối: OCR sai một chữ số là sai mức phạt, mà app không tự phát hiện được.

Mỗi văn bản là một file JSON trong data/laws/. Kho gốc trong data/raw/ không bị sửa, nên thí nghiệm cũ vẫn chạy lại ra đúng số cũ;
chỉ app đọc luật mới. Văn bản chỉ có tác dụng từ ngày hiệu lực (xét lúc bật app), kể cả phần nó bãi bỏ.

Cách ghi --replaces: "<số hiệu>" là cả văn bản, "<số hiệu>+<phần>,<phần>" là từng phần, trong đó phần là
    6        Điều 6
    5-11     Điều 5 đến Điều 11
    12.1     khoản 1 Điều 12
    12.2.c   điểm c khoản 2 Điều 12
Dùng "none" khi văn bản không thay thế gì trong kho.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import tempfile
import unicodedata
import zipfile
from dataclasses import dataclass, field, replace
from pathlib import Path
from xml.etree import ElementTree as ET

from legal_rag import data as D
from legal_rag.chunking import _DIEM, _KHOAN, doc_label, parse

LAWS_DIR = D.ROOT / "data" / "laws"
EXPIRED = "(đã hết hiệu lực)"
DRAFT = "file ghi “DỰ THẢO”: có thể chưa phải văn bản được ban hành"

_DIEU = re.compile(r"^Điều\s+(\d+)([a-zđ]?)\s*[.:]\s*(.*)$")
_DIVISION = re.compile(r"^(Phần|Chương|Mục|Tiểu mục)\s+([IVXLC]+|\d+|thứ \w+)\b", re.IGNORECASE)
_END = re.compile(r"^(Nơi nhận|TM\.|KT\.|PHỤ LỤC|Phụ lục [IVX\d]+\s*$|Luật này (đã )?được Quốc hội|\(Xem tiếp Công báo)")
_NUMBER = re.compile(r"số\s*:\s*(\d+)\s*/\s*(\d{4})\s*/\s*(\w+(?:-\w+)*)", re.IGNORECASE)
# văn bản hợp nhất mở đầu bằng "Luật ... số 36/2024/QH15 ..., được sửa đổi, bổ sung bởi: ...": lấy số hiệu của văn bản gốc
_MERGED = re.compile(r"số\s+(\d+)\s*/\s*(\d{4})\s*/\s*(\w+(?:-\w+)*)(?=[^:]*được\s+sửa đổi, bổ sung\s+(?:một số điều\s+)?(?:bởi|theo))", re.IGNORECASE)
_EFFECTIVE = re.compile(r"có hiệu lực(?: thi hành)?(?: kể)? từ ngày\s+(\d{1,2})\s*(?:tháng|/|-)\s*(\d{1,2})\s*(?:năm|/|-)\s*(\d{4})([^.]*)", re.IGNORECASE)
_REPEALS = re.compile(r"bãi bỏ|thay thế (cho )?(các |một số )?(luật|nghị định|thông tư|quyết định|điều|khoản|điểm|cụm từ)|hết hiệu lực (thi hành )?(kể )?từ", re.IGNORECASE)


class LawError(ValueError):
    """Lỗi người dùng sửa được; CLI in ra nguyên văn."""


# --- đọc file -------------------------------------------------------------------------------------------------------

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MC_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
# khung chữ, bản dự phòng của nó và chữ đã xoá khi bật Track Changes
_SKIP = {_MC_FALLBACK, _W + "txbxContent", _W + "del", _W + "moveFrom"}


def _run_text(e: ET.Element) -> str:
    if e.tag in _SKIP:
        return ""
    if e.tag == _W + "t":
        return e.text or ""
    if e.tag == _W + "tab":
        return " "
    if e.tag in (_W + "br", _W + "cr"):
        return "\n"
    if e.tag == _W + "noBreakHyphen":
        return "-"
    return "".join(_run_text(c) for c in e)


def _all_text(e: ET.Element) -> str:
    return unicodedata.normalize("NFC", "".join(x.text or "" for x in e.iter(_W + "t")))


def _read_docx(path: Path) -> tuple[list[str], list[str]]:
    try:
        with zipfile.ZipFile(path) as z:
            body = ET.fromstring(z.read("word/document.xml")).find(_W + "body")
            styles = ET.fromstring(z.read("word/styles.xml")) if "word/styles.xml" in z.namelist() else None
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as e:
        raise LawError(f"không đọc được {path.name}: không phải file Word .docx hợp lệ") from e
    numbered = {s.get(_W + "styleId") for s in styles.iter(_W + "style") if s.find(f".//{_W}numPr") is not None} if styles is not None else set()
    lines: list[str] = []
    auto = 0

    def walk(e: ET.Element) -> None:
        nonlocal auto
        for c in e:
            if c.tag == _W + "p":
                text = _run_text(c)
                style = c.find(f"{_W}pPr/{_W}pStyle")
                num = c.find(f"{_W}pPr/{_W}numPr/{_W}numId")
                on = num.get(_W + "val") != "0" if num is not None else style is not None and style.get(_W + "val") in numbered
                auto += bool(on and text.strip())
                lines.extend(text.split("\n"))
            elif c.tag == _W + "tr":  # mỗi hàng của bảng thành một dòng
                cells = [" ".join(_run_text(p) for p in tc.iter(_W + "p")) for tc in c.iter(_W + "tc")]
                lines.append(" | ".join(" ".join(x.split()) for x in cells if x.strip()))
            elif c.tag not in _SKIP:
                walk(c)

    walk(body)
    warn = [DRAFT] if any(re.search(r"dự\s+thảo", _all_text(x), re.IGNORECASE) for x in body.iter(_W + "txbxContent")) else []
    if auto:
        warn.append(f"{auto} đoạn dùng đánh số tự động của Word, số khoản/điểm của chúng không nằm trong chữ. "
                       "Mở file bằng Word, lưu dạng Plain Text (.txt, UTF-8) rồi nhập file .txt đó")
    return lines, warn


def _full_page_image(page) -> bool:
    try:
        objs = page["/Resources"]["/XObject"].get_object()
        return any(o.get("/Subtype") == "/Image" and int(o.get("/Width", 0)) * int(o.get("/Height", 0)) > 500_000
                   for o in (objs[k].get_object() for k in objs))
    except (KeyError, AttributeError, TypeError):
        return False


def _reflow(pages: list[list[str]]) -> list[str]:
    """PDF ngắt dòng theo khổ giấy: nối lại thành đoạn, bỏ số trang và dòng đầu/cuối trang lặp lại."""
    norm = lambda s: re.sub(r"\d+", "#", s)  # noqa: E731
    seen: dict[str, int] = {}
    for p in pages:
        for s in {norm(x) for x in p[:2] + p[-2:]}:
            seen[s] = seen.get(s, 0) + 1
    # "5. ..." hay "a) ..." mở đầu trang là nội dung, dù bỏ số thì trông giống nhau
    running = {s for s, n in seen.items() if n >= max(3, len(pages) // 4) and not re.match(r"^(#\.\s|[a-zđ]\)|-)", s)}
    out: list[str] = []
    for p in pages:
        for i, line in enumerate(p):
            edge = i < 2 or i >= len(p) - 2
            if edge and (re.fullmatch(r"[-–\s]*\d+[-–\s]*", line) or norm(line) in running):
                continue
            prev = out[-1] if out else ""
            starts = _DIEU.match(line) or _KHOAN.match(line) or _DIEM.match(line) or _DIVISION.match(line) or _END.match(line) \
                or line[0] in "-+–“\"" or re.match(r"\d+[a-zđ]\. ", line)  # khoản chèn thêm, như 18a
            # hết đoạn khi dòng trước đã có dấu kết và dòng này viết hoa; tiêu đề điều không có dấu kết nên chỉ xét chữ hoa
            new = starts or not prev or (line[0].isupper() and (prev[-1] in ".;:”\"" or _DIEU.match(prev) or prev.isupper()))
            if new:
                out.append(line)
            else:
                out[-1] = f"{prev} {line}"
    return out


def _antiword() -> str | None:
    """antiword đọc .doc đời cũ. Git for Windows có kèm, nhưng không nằm trong PATH của PowerShell."""
    if exe := shutil.which("antiword"):
        return exe
    if git := shutil.which("git"):
        exe = Path(git).resolve().parents[1] / "mingw64" / "bin" / "antiword.exe"
        return str(exe) if exe.exists() else None
    return None


def _read_doc(path: Path) -> tuple[list[str], list[str]]:
    with path.open("rb") as f:
        magic = f.read(4)
    if magic == b"PK\x03\x04":  # nhiều trang đặt đuôi .doc cho file .docx
        return _read_docx(path)
    advice = "Mở bằng Google Docs, Word hoặc LibreOffice rồi lưu thành .docx"
    if magic != b"\xd0\xcf\x11\xe0":
        raise LawError(f"{path.name} mang đuôi .doc nhưng không phải file Word. {advice}")
    exe = _antiword()
    if not exe:
        raise LawError(f"cần antiword để đọc .doc (có sẵn trong Git for Windows). Hoặc: {advice}")
    with tempfile.TemporaryDirectory() as d:  # antiword trên Windows không mở được tên file có dấu
        shutil.copyfile(path, Path(d) / "law.doc")
        r = subprocess.run([exe, "-m", "UTF-8.txt", "-w", "0", "law.doc"], cwd=d, capture_output=True, timeout=120)
    text = r.stdout.decode("utf-8", errors="replace")
    if r.returncode or not text.strip():
        raise LawError(f"antiword không đọc được {path.name}: {r.stderr.decode(errors='replace').strip()[:200]}. {advice}")
    bad = text.count("\ufffd")
    # antiword vẽ bảng bằng dấu |, kể cả bảng "Nơi nhận" và chữ ký ở cuối
    return [re.sub(r"^[\s|]+|[\s|]+$", "", x) for x in text.splitlines()], [f"{bad} ký tự không đọc được"] if bad else []


Run = tuple[str, float]  # (chữ, cỡ chữ)


def _runs(page) -> list[Run]:
    out: list[Run] = []
    page.extract_text(visitor_text=lambda t, cm, tm, font, size: out.append((t, size * abs(tm[3] or tm[0]) * abs(cm[3] or cm[0]))))
    return out


def _drop_notes(pages: list[list[Run]]) -> tuple[list[str], int]:
    """Bỏ chú thích cuối trang và số đánh dấu chú thích, dựa vào cỡ chữ. Trả về (chữ từng trang, số dòng chú thích đã bỏ).

    Văn bản hợp nhất có rất nhiều: "18.⁶ Làm gián đoạn" mà giữ số 6 thì thành "18.6", không còn là khoản 18.
    """
    count: dict[float, int] = {}
    for runs in pages:
        for t, s in runs:
            count[round(s, 1)] = count.get(round(s, 1), 0) + len(t.strip())
    body = max(count, key=count.get, default=0)
    out, dropped, in_note = [], 0, False
    for runs in pages:
        lines: list[tuple[str, str, bool]] = []  # (chữ đầy đủ, chữ đã bỏ số đánh dấu, cỡ chữ nhỏ)
        full, kept, small, total = "", "", 0, 0
        for t, s in [*runs, ("\n", body)]:
            for i, part in enumerate(t.split("\n")):
                if i:
                    lines.append((full, kept, total > 0 and small > total / 2))
                    full, kept, small, total = "", "", 0, 0
                n = len(part.strip())
                total, small = total + n, small + n * (s < 0.9 * body)
                full += part
                # số nhỏ sau đơn vị đo là số mũ (cm3, m2)
                mark = s < 0.8 * body and re.fullmatch(r"\s*\d{1,3}\s*", part) and not re.search(r"(?<!\w)[cdkm]?m$", kept)
                kept += "" if mark else part
        lines = [x for x in lines if x[0].strip()]
        tail = len(lines)
        while tail and lines[tail - 1][2]:
            tail -= 1
        start = next((i for i in range(tail, len(lines)) if re.match(r"\s*\d{1,3}\s*\D", lines[i][0])), None)
        if in_note and tail < len(lines):  # chú thích dài chảy từ trang trước sang
            start = tail
        in_note = start is not None
        dropped += len(lines) - start if in_note else 0
        out.append("\n".join(kept for _, kept, _ in lines[:start]))
    return out, dropped


def _read_pdf(path: Path) -> tuple[list[str], list[str]]:
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError
    try:
        pdf = PdfReader(path)
        runs = [_runs(p) for p in pdf.pages]
        images = [_full_page_image(p) for p in pdf.pages]
    except (PyPdfError, OSError) as e:
        raise LawError(f"không đọc được {path.name}: {e}") from e
    texts = ["".join(t for t, _ in x) for x in runs]
    empty = [i for i, t in enumerate(texts, 1) if len(t.strip()) < 50]
    advice = "Hãy tìm bản Word, hoặc chép chữ từ trang của văn bản vào file .txt"
    if len(empty) > len(texts) / 2:
        raise LawError(f"{path.name} là bản scan: {len(empty)}/{len(texts)} trang không có chữ. App chưa hỗ trợ OCR. {advice}")
    if sum(images) > len(texts) / 2:
        raise LawError(f"{path.name} là bản scan có lớp chữ do máy OCR, số tiền và số điều có thể sai. {advice}")
    # vài trang lẻ là ảnh (thường là trang ký): chữ OCR của chúng không đáng tin nên bỏ hẳn
    scans = sorted({*empty, *(i for i, x in enumerate(images, 1) if x)})
    warn = [f"trang {', '.join(map(str, scans))} trống hoặc là ảnh nên không được nhập, hãy xem trang đó có điều khoản nào không"] if scans else []
    texts, dropped = _drop_notes([[] if i in scans else x for i, x in enumerate(runs, 1)])
    if dropped:
        warn.append(f"đã bỏ {dropped} dòng chữ nhỏ cuối trang vì coi là chú thích")
    return _reflow([_clean(t.split("\n")) for t in texts]), warn


def _clean(lines: list[str]) -> list[str]:
    out = (" ".join(unicodedata.normalize("NFC", x).replace("\u200b", "").replace("\xad", "").split()) for x in lines)
    return [x for x in out if x]


def read_file(path: Path) -> tuple[list[str], list[str]]:
    """(các dòng, cảnh báo)."""
    kind = path.suffix.lower()
    if not path.is_file():
        raise LawError(f"không có file {path}")
    if kind == ".docx":
        lines, warn = _read_docx(path)
    elif kind == ".pdf":
        lines, warn = _read_pdf(path)
    elif kind == ".txt":
        raw = path.read_bytes()
        try:
            lines, warn = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig").splitlines(), []
        except UnicodeDecodeError as e:
            raise LawError(f"{path.name} không phải UTF-8. Lưu lại với Encoding là UTF-8") from e
    elif kind == ".doc":
        lines, warn = _read_doc(path)
    else:
        raise LawError(f"không hỗ trợ {kind or 'file không có đuôi'}, chỉ nhận .docx, .doc, .pdf, .txt")
    lines = _clean(lines)
    letters = [c for c in "".join(lines).lower() if c.isalpha()]
    if not letters:
        raise LawError(f"{path.name} không có chữ")
    if sum(c in "ăâđêôơưáàảãạéèẻẽẹíìỉĩịóòỏõọúùủũụýỳỷỹỵấầẩẫậắằẳẵặếềểễệốồổỗộớờởỡợứừửữự" for c in letters) < 0.15 * len(letters):
        raise LawError(f"{path.name} gần như không có dấu tiếng Việt: có thể dùng font cũ (TCVN3, VNI). Chuyển sang Unicode trước")
    return lines, warn


# --- tách văn bản ---------------------------------------------------------------------------------------------------

@dataclass
class Law:
    doc_id: str
    effective: str  # YYYY-MM-DD
    articles: list[dict]  # {"no", "title", "text"}
    replaces: list[str] = field(default_factory=list)
    source: str = ""

    def corpus(self) -> dict[str, D.Article]:
        return {f"{self.doc_id}+{a['no']}": D.Article(f"{self.doc_id}+{a['no']}", self.doc_id, a["no"], a["title"], a["text"])
                for a in self.articles}

    @property
    def path(self) -> Path:
        return LAWS_DIR / f"{self.doc_id.replace('/', '-')}.json"


def _drop_division(lines: list[str]) -> list[str]:
    """Bỏ "Chương II / QUY ĐỊNH CỤ THỂ" của phần sau, vốn dính vào cuối điều trước nó."""
    for i in range(max(1, len(lines) - 6), len(lines)):
        tail = lines[i:]
        if _DIVISION.match(tail[0]) and not any(x[-1] in ".;:" and len(x.split()) > 3 for x in tail):
            return lines[:i]
    return lines


def split_articles(lines: list[str]) -> tuple[list[dict], list[str]]:
    """Tách thành từng điều. Số điều phải liên tiếp, nên "Điều 5." được nhắc tới giữa câu không bị nhận nhầm."""
    warn: list[str] = []
    blocks: list[tuple[str, list[str]]] = []
    n = 0
    for line in lines:
        m = _DIEU.match(line)
        if m and (int(m[1]) == n + 1 if not m[2] else int(m[1]) == n):
            n = int(m[1])
            blocks.append((m[1] + m[2], [line]))
            continue
        if m and int(m[1]) > n:
            warn.append(f"thấy “{line[:60]}” ngay sau Điều {n}: có thể thiếu điều, hoặc đây là đoạn trích văn bản khác")
        if blocks:
            blocks[-1][1].append(line)
    if not blocks:
        raise LawError("không tìm thấy “Điều 1.” ở đầu dòng nào")
    last = blocks[-1][1]
    end = next((i for i, x in enumerate(last) if i and _END.match(x)), len(last))
    del last[end:]

    out = []
    for no, ls in blocks:
        ls = _drop_division(ls)
        out.append({"no": no, "title": ls[0], "text": "\n".join(ls[1:])})
        # khoản nhảy số thì chunking gộp cả vào khoản trước
        want = 1
        for x in ls[1:]:
            if m := _KHOAN.match(x):
                if int(m[1]) == want:
                    want += 1
                elif want > 1 and int(m[1]) == want + 1:
                    warn.append(f"Điều {no}: có khoản {m[1]} nhưng không thấy khoản {want}")
                    want += 2
    return out, warn


def canonical(doc_id: str) -> str:
    return D.canonical_doc_id(unicodedata.normalize("NFC", re.sub(r"\s+", "", doc_id)).lower())


def draft(path: Path, doc_id: str | None = None, effective: str | None = None) -> tuple[Law, list[str]]:
    """Đọc một file thành Law chưa lưu, kèm những điều người dùng phải xem lại."""
    lines, warn = read_file(path)
    first = next((i for i, x in enumerate(lines) if _DIEU.match(x)), len(lines))
    head = "\n".join(lines[:first])
    articles, w = split_articles(lines)
    warn += w
    if re.search(r"^dự thảo", head, re.IGNORECASE | re.MULTILINE) and DRAFT not in warn:
        warn.append(DRAFT)
    if sum("Sửa đổi, bổ sung" in a["title"] for a in articles) > len(articles) / 2:
        warn.append("đây là văn bản sửa đổi, các điều chỉ ghi phần thay đổi nên đọc riêng rất khó hiểu. Nên nhập văn bản hợp nhất nếu có")
    if not doc_id:
        m = _MERGED.search(head) or _NUMBER.search(head)
        if not m:
            raise LawError("không đọc được số hiệu văn bản, hãy ghi rõ, ví dụ --id 168/2024/nđ-cp")
        doc_id = f"{m[1]}/{m[2]}/{m[3]}"
    doc_id = canonical(doc_id)
    if not re.fullmatch(r"\d+/\d{4}/[\w-]+", doc_id):
        raise LawError(f"số hiệu “{doc_id}” sai dạng, cần như 168/2024/nđ-cp")
    if not any(re.search(r"hiệu lực", a["title"], re.IGNORECASE) for a in articles[-5:]):
        warn.append(f"không thấy điều “Hiệu lực thi hành” ở cuối, file dừng ở Điều {articles[-1]['no']}: có thể chỉ là một phần của văn bản")
    m = _EFFECTIVE.search("\n".join(a["text"] or a["title"] for a in articles))
    if m and re.search(r"\btrừ\b", m[4]):
        warn.append("có phần hiệu lực vào ngày khác, app chỉ hiểu một ngày cho cả văn bản: “" + m[0].strip()[:200] + "”")
    if not effective:
        if not m:
            raise LawError("không đọc được ngày hiệu lực, hãy ghi rõ, ví dụ --effective 2025-01-01")
        effective = f"{int(m[3]):04}-{int(m[2]):02}-{int(m[1]):02}"
    try:
        effective = dt.date.fromisoformat(effective).isoformat()
    except ValueError as e:
        raise LawError(f"ngày hiệu lực “{effective}” sai, cần dạng 2025-01-01") from e
    return Law(doc_id, effective, articles, source=path.name), warn


# --- phần hết hiệu lực ----------------------------------------------------------------------------------------------

_PART = re.compile(r"(\d+[a-zđ]?)(?:-(\d+)|\.(\d+)(?:\.([a-zđ]))?)?")


def parse_replaces(spec: str) -> list[str]:
    """'100/2019/nđ-cp+5-7,12.1' -> ['100/2019/nđ-cp+5', ..., '100/2019/nđ-cp+12.1']."""
    doc, plus, parts = spec.partition("+")
    doc = canonical(doc)
    if not plus:
        return [doc]
    out = []
    for p in parts.replace(" ", "").split(","):
        m = _PART.fullmatch(p)
        if not m or (m[2] and not m[1].isdigit()):
            raise LawError(f"không hiểu “{p}” trong “{spec}”, xem cách ghi --replaces ở đầu laws.py")
        out += [f"{doc}+{i}" for i in range(int(m[1]), int(m[2]) + 1)] if m[2] else [f"{doc}+{p}"]
    return out


def _expire(text: str, khoan: str, diem: str | None) -> str | None:
    """Thay khoản (hoặc điểm) bằng một dòng báo hết hiệu lực, giữ số thứ tự để các khoản sau vẫn tách đúng. None nếu không có."""
    lead, khoans = parse(text)
    k = next((k for k in khoans if k.number == int(khoan)), None)
    if k is None:
        return None
    if diem is None:
        k.lead, k.diem = f"{khoan}. {EXPIRED}", []
    else:
        i = next((i for i, d in enumerate(k.diem) if d.startswith(f"{diem})")), None)
        if i is None:
            return None
        k.diem[i] = f"{diem}) {EXPIRED}"
    return "\n".join([*([lead] if lead else []), *(k.text() for k in khoans)])


def apply_replaces(corpus: dict[str, D.Article], targets: list[str]) -> list[str]:
    """Bỏ khỏi corpus những phần hết hiệu lực. Trả về các mục không tìm thấy."""
    missing = []
    for t in targets:
        doc, _, part = t.partition("+")
        no, _, rest = part.partition(".")
        ids = [f"{doc}+{no}"] if no else [i for i, a in corpus.items() if a.doc_id == doc]
        ids = [i for i in ids if i in corpus]
        if not ids:
            missing.append(t)
        elif not rest:
            for i in ids:
                del corpus[i]
        else:
            khoan, _, diem = rest.partition(".")
            a = corpus[ids[0]]
            text = _expire(a.text, khoan, diem or None)
            if text is None:
                missing.append(t)
            else:
                corpus[a.id] = replace(a, text=text)
    return missing


# --- kho mà app dùng ------------------------------------------------------------------------------------------------

@dataclass
class Group:
    """Một nhóm điều được tách từ và embed riêng. `keep`: những điều trong nhóm còn dùng."""
    articles: dict[str, D.Article]
    keep: set[str]


def load_laws() -> list[Law]:
    laws = [Law(**json.loads(p.read_text(encoding="utf-8"))) for p in sorted(LAWS_DIR.glob("*.json"))]
    return sorted(laws, key=lambda x: (x.effective, x.doc_id))


def active(base: dict[str, D.Article], today: dt.date | None = None, laws: list[Law] | None = None) -> tuple[dict[str, D.Article], list[Group]]:
    """(kho đang có hiệu lực, các nhóm để index).

    Nhóm đầu luôn là nguyên kho gốc, nên vector đã tính được dùng lại. Mỗi văn bản mới là một nhóm.
    Điều bị bỏ một phần nằm ở nhóm cuối, vì nội dung đã đổi thì phải tính vector lại.
    """
    day = (today or dt.date.today()).isoformat()
    corpus = dict(base)
    groups = [base]
    for law in load_laws() if laws is None else laws:
        if law.effective <= day:
            apply_replaces(corpus, law.replaces)
            groups.append(law.corpus())
            corpus |= groups[-1]
    out = [Group(g, {i for i, a in g.items() if corpus.get(i) is a}) for g in groups]
    done = set().union(*(g.keep for g in out))
    if edited := {i: a for i, a in corpus.items() if i not in done}:
        out.append(Group(edited, set(edited)))
    return corpus, out


def check(law: Law, base: dict[str, D.Article]) -> None:
    """Báo lỗi nếu không thể thêm văn bản này."""
    others = load_laws()
    if any(x.doc_id == law.doc_id for x in others):
        raise LawError(f"{law.doc_id} đã được thêm. Muốn thay thì chạy `remove {law.doc_id}` trước")
    if any(a.doc_id == law.doc_id for a in base.values()):
        raise LawError(f"{law.doc_id} đã có sẵn trong kho gốc")
    # kiểm trên kho ngay trước khi văn bản này có hiệu lực, để thấy cả lỗi trùng với văn bản thêm trước đó
    before, _ = active(base, dt.date.fromisoformat(law.effective), others)
    if missing := apply_replaces(before, law.replaces):
        raise LawError("không có trong kho, hoặc đã hết hiệu lực từ trước: " + ", ".join(missing))


# --- CLI ------------------------------------------------------------------------------------------------------------

def _date(iso: str) -> str:
    return dt.date.fromisoformat(iso).strftime("%d/%m/%Y")


def _preview(law: Law, warn: list[str]) -> None:
    n = sum(max(1, len(parse(a["text"])[1])) for a in law.articles)
    print(f"{doc_label(law.doc_id)}, hiệu lực từ {_date(law.effective)}: {len(law.articles)} điều, {n} khoản\n")
    for a in law.articles:
        print(f"  {a['title'][:90]}  [{len(parse(a['text'])[1])} khoản, {len(a['text'].split())} chữ]")
    hits = [f"Điều {a['no']}: {x}" for a in law.articles for x in [a["title"], *a["text"].split("\n")] if _REPEALS.search(x)]
    if hits:
        print("\nCác câu có thể nói về việc thay thế luật cũ:")
        for x in hits[:30]:
            print(f"  - {x[:220]}")
        if len(hits) > 30:
            print(f"  … và {len(hits) - 30} câu nữa")
    if warn:
        print("\nCẦN XEM LẠI:")
        for x in warn[:15]:
            print(f"  ! {x}")
        if len(warn) > 15:
            print(f"  … và {len(warn) - 15} mục nữa. Nhiều như vậy thường là file bị lỗi")


def _add(a: argparse.Namespace) -> None:
    law, warn = draft(Path(a.file), a.id, a.effective)
    law.replaces = [t for s in a.replaces or [] if s != "none" for t in parse_replaces(s)]
    base = D.load_corpus()
    _preview(law, warn)
    check(law, base)
    if law.replaces:
        print(f"\nHết hiệu lực từ {_date(law.effective)}: {', '.join(law.replaces)}")
    if not a.save:
        print("\nMới xem thử, chưa lưu. Đối chiếu với bản gốc, rồi chạy lại kèm --replaces và --save.")
        return
    if not a.replaces:
        raise LawError("cần cho biết văn bản này thay thế phần nào bằng --replaces, hoặc --replaces none")
    if warn and not a.accept_warnings:
        raise LawError("còn mục CẦN XEM LẠI. Kiểm tra xong thì thêm --accept-warnings")
    LAWS_DIR.mkdir(parents=True, exist_ok=True)
    law.path.write_text(json.dumps(law.__dict__, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nĐã lưu {law.path}")
    if law.effective > dt.date.today().isoformat():
        print(f"Văn bản chưa có hiệu lực. Từ ngày {_date(law.effective)} hãy chạy `python -m legal_rag.setup` rồi bật lại app.")
        return
    from legal_rag.setup import build_index
    build_index()
    print("Xong. Tắt rồi bật lại app để dùng luật mới.")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Bổ sung văn bản luật mới")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("add", help="đọc file, xem thử; thêm --save để lưu")
    s.add_argument("file")
    s.add_argument("--id", help="số hiệu, khi không đọc được từ file")
    s.add_argument("--effective", help="ngày hiệu lực YYYY-MM-DD, khi không đọc được từ file")
    s.add_argument("--replaces", action="append", help='phần luật cũ hết hiệu lực, ghi được nhiều lần; "none" nếu không có')
    s.add_argument("--save", action="store_true")
    s.add_argument("--accept-warnings", action="store_true", help="đã kiểm tra các mục cần xem lại")
    sub.add_parser("list", help="các văn bản đã thêm")
    s = sub.add_parser("remove", help="gỡ một văn bản, phần luật cũ nó thay thế có hiệu lực trở lại")
    s.add_argument("id")
    a = p.parse_args(argv)
    try:
        if a.cmd == "add":
            _add(a)
        elif a.cmd == "list":
            for x in load_laws():
                print(f"{x.doc_id}  từ {_date(x.effective)}  {len(x.articles)} điều  thay thế: {', '.join(x.replaces) or 'không'}")
        else:
            law = next((x for x in load_laws() if x.doc_id == canonical(a.id)), None)
            if law is None:
                raise LawError(f"chưa thêm {a.id}")
            law.path.unlink()
            print(f"Đã gỡ {law.doc_id}. Tắt rồi bật lại app.")
            from legal_rag.setup import build_index
            build_index()  # điều bị bỏ một phần có thể đổi nội dung
    except LawError as e:
        raise SystemExit(f"Lỗi: {e}") from None


if __name__ == "__main__":
    main()
