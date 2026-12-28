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
    k = next((k for k in khoans if str(k.number) == khoan), None)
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


# --- đề xuất phần bị thay thế ----------------------------------------------------------------------------------------

_DOC_NO = r"\d+(?:-\w+)?/(?:\d{4}/)?[A-ZĐ][\w-]*"
_LIST = r"(?:(?:\s*,\s*|\s+và\s+){0}\b)*"
_TOKEN = re.compile(
    rf"(?P<doc>\b{_DOC_NO})|(?P<to>\bđến\b)"
    rf"|\b(?i:điểm)\s+(?P<diem>[a-zđ]\b{_LIST.format('[a-zđ]')})"
    rf"|\b(?i:khoản)\s+(?P<khoan>\d+[a-zđ]?\b{_LIST.format('[0-9]+[a-zđ]?')})"
    rf"|\b(?i:điều)\s+(?P<dieu>\d+[a-zđ]?\b{_LIST.format('[0-9]+[a-zđ]?')})")
_RELEVANT = re.compile(r"hiệu lực|thi hành|bãi bỏ|thay thế|sửa đổi|tổ chức thực hiện", re.IGNORECASE)
_VERB = re.compile(r"(?P<drop>\b(?:bãi bỏ|huỷ bỏ|hủy bỏ)\b)|(?P<swap>\bthay thế\b(?:\s+cho)?)|(?P<end>\bhết hiệu lực\b)", re.IGNORECASE)
_AMENDED_BY = re.compile(r"\(?(?:đã\s+)?được\s+(?:sửa đổi|bổ sung|thay thế).*?(?=hết hiệu lực|bị bãi bỏ|;|$)", re.IGNORECASE | re.DOTALL)
_EXCEPT = re.compile(r"(?<!phòng )(?<!loại )(?<!khấu )\btrừ\b|\bcụm từ\b", re.IGNORECASE)
_TYPE = r"(?:Bộ luật|Luật|Pháp lệnh|Nghị định|Nghị quyết|Thông tư liên tịch|Thông tư|Quyết định|Chỉ thị)"
_NAMED = re.compile(rf"\b{_TYPE}(?:\s+[^,;.]{{1,80}}?)?\s+số\s*:?\s*$|\b{_TYPE}\s*$", re.IGNORECASE)
# ngoài điểm, khoản, điều và tên văn bản thì chỉ những chữ này được đứng trước số hiệu; có chữ khác là câu cần người đọc
_GLUE = re.compile(r"\b(?:các|những|một số|toàn bộ|cả|của|tại|và|văn bản|quy phạm pháp luật|sau|sau đây|điểm|khoản|điều|đều|bị|từ)\b|[\s,;:.()-]", re.IGNORECASE)


def _statement(s: str, default: str | None) -> list[str]:
    """Các phần mà một câu bãi bỏ nói tới. ValueError khi có chỗ không hiểu.

    Tên văn bản thường nhắc văn bản khác ("Thông tư số A hướng dẫn Nghị định số B"): chỉ A bị bãi bỏ. Vì vậy chữ sau mỗi số hiệu bị
    bỏ qua cho tới dấu phân cách đứng ngay trước một văn bản khác.
    """
    if _EXCEPT.search(s):
        raise ValueError(s)
    out: list[str] = []
    pos, inside = 0, False  # inside: vừa đi qua một số hiệu nằm trong tên văn bản
    docs = list(re.finditer(_DOC_NO, s))
    for n, m in enumerate(docs):
        gap = s[pos:m.start()]
        pos = m.end()
        if n:
            named = _NAMED.search(gap)
            before = gap[:named.start()] if named else gap
            # "..., Điều 5, khoản 2 Điều 6 (của) Nghị định số": lấy cả dãy điều khoản đứng trước
            part = re.search(r"(?:^|[,;.]|\bvà|\bbãi bỏ|\bthay thế)\s*((?:(?:điểm|khoản|điều)\s+\w+(?:(?:\s*,|\s+và)\s+(?:\d+[a-zđ]?|[a-zđ])\b)*[\s,;]*(?:và\s+)?)*(?:của\s+)?)$", before, re.IGNORECASE)
            if not named or not part:
                if not named and not inside and re.search(rf"(?:[,;]|\bvà)\s+{_TYPE}\b[^;.]*\bsố\s*$", gap):
                    raise ValueError(s)  # tên văn bản thứ hai có dấu phẩy, không chắc ranh giới
                inside = True
                continue
            if inside and ";" not in before:
                raise ValueError(s)  # "hướng dẫn Nghị định số B và Nghị định số C": C là tên hay là văn bản bị bỏ?
            inside = False
            prefix = part[1]
        else:
            named = _NAMED.search(gap)
            prefix = gap[:named.start()] if named else gap
            if _GLUE.sub("", _TOKEN.sub("", prefix)):
                raise ValueError(s)
        out += _targets(f"{prefix} {m[0]}", None)
    if docs:
        if re.search(r"[;.]\s*(?:điểm|khoản|điều)\s+\w", s[pos:], re.IGNORECASE):
            raise ValueError(s)
        return out
    if not default or _GLUE.sub("", _TOKEN.sub("", s)):
        raise ValueError(s)
    return _targets(s, default)


def _targets(s: str, default: str | None) -> list[str]:
    """'điểm a, điểm b khoản 2; khoản 3 Điều 5 Nghị định số 1/2020/NĐ-CP' -> ['1/2020/nđ-cp+5.2.a', …]. ValueError khi không chắc."""
    diem: list[str] = []
    khoan: list[str] = []
    parts: list[str] = []
    out: list[str] = []
    to = False
    for m in _TOKEN.finditer(s):
        kind, items = m.lastgroup, re.split(r"\s*,\s*|\s+và\s+", m[0].split(maxsplit=1)[-1])
        if kind == "to":
            to = True
            continue
        if to and (kind != "dieu" or not parts or "." in parts[-1] or not (parts[-1] + items[0]).isdigit()):
            raise ValueError(s)
        if kind == "diem":
            diem += items
        elif kind == "khoan":
            if diem and len(items) > 1:
                raise ValueError(s)
            khoan += [f"{items[0]}.{d}" for d in diem] or items
            diem = []
        elif kind == "dieu":
            if diem or (khoan and len(items) > 1):
                raise ValueError(s)
            if to:
                parts += [str(i) for i in range(int(parts[-1]) + 1, int(items[0]))]
            parts += [f"{items[0]}.{k}" for k in khoan] or items
            khoan = []
        else:
            if diem or khoan:
                raise ValueError(s)
            out += [f"{canonical(m[0])}+{p}" for p in parts] or [canonical(m[0])]
            parts = []
        to = False
    if diem or khoan or to or (parts and not default):
        raise ValueError(s)
    return out + [f"{default}+{p}" for p in parts]


# lời mở đầu không mang nội dung: số khoản, "Kể từ ngày Thông tư này có hiệu lực," và câu đứng trước
_START = re.compile(r"^\s*(?:\d+[a-zđ]?\.|[a-zđ]\)|[-+])\s*|^.*\.\s+(?=[A-ZĐ])|\b(?:kể\s+)?từ ngày\b[^,;]*\bhiệu lực\b[^,;]*,\s*", re.IGNORECASE)
_LEAD = re.compile(rf"^\s*(?:\d+[a-zđ]?\.|[a-zđ]\))|\b(?:kể\s+)?từ ngày\b.*?\bhiệu lực\b(?:\s+(?:thi hành|pháp luật))?|{_TYPE}(?:\s+này)?(?:\s+số)?|{_DOC_NO}"
                   r"|\bhết hiệu lực(?:\s+thi hành)?|\bcó hiệu lực(?:\s+thi hành)?|\bbãi bỏ|\bhuỷ bỏ|\bhủy bỏ|\bthay thế(?:\s+cho)?|\bnày\b|\bđây\b"
                   r"|ngày\s+\d+\s+tháng\s+\d+\s+năm\s+\d+|\bcủa Chính phủ\b|\bnhư\b|\bquy định(?=\s+sau\b)", re.IGNORECASE)


def _only_doc(s: str) -> str | None:
    docs = {canonical(x) for x in re.findall(_DOC_NO, _AMENDED_BY.sub(" ", s))}
    return docs.pop() if len(docs) == 1 else None


@dataclass
class Suggestion:
    replaces: list[str]            # có trong kho, dùng được cho --replaces
    absent: list[str]              # văn bản có nói tới nhưng kho không có
    unsure: list[str]              # câu máy không dám đoán, người đọc phải tự quyết
    amends: list[str]              # câu sửa nội dung luật cũ, app không tự sửa được
    sources: list[tuple[str, list[str]]]  # câu gốc và phần được đề xuất từ câu đó, để người đọc đối chiếu


def _rank(doc_id: str) -> int:
    """Bậc của văn bản, nhỏ là cao. Văn bản bậc dưới không bãi bỏ được văn bản bậc trên."""
    kind = doc_id.rpartition("/")[2]
    for n, pattern in enumerate((r"^qh", r"ubtvqh", r"-cp$|^cp$", r"-ttg$")):
        if re.search(pattern, kind):
            return n
    return 4


def suggest(law: Law, corpus: dict[str, D.Article]) -> Suggestion:
    """Đọc các câu "bãi bỏ", "thay thế", "hết hiệu lực" để đề xuất --replaces. Chỉ là đề xuất: câu nào không rõ thì đưa vào `unsure`."""
    found: list[str] = []
    out = Suggestion([], [], [], [], [])
    docs = {a.doc_id for a in corpus.values()}
    for a in law.articles:
        if not _RELEVANT.search(a["title"]):
            continue
        # chữ trong ngoặc kép là nội dung mới của luật cũ, không phải lời bãi bỏ
        text = re.sub(r"[“\"][^”\"]*[”\"]", "“…”", a["text"] or a["title"], flags=re.DOTALL)
        about = _only_doc(a["title"])
        lead, khoans = parse(text)
        blocks = [(k.lead, k.diem) for k in khoans]
        if lead:
            ls = lead.split("\n")
            blocks.insert(0, (ls[0], ls[1:]) if ls[0].endswith(":") else (lead, []))
        for head, items in blocks:
            listed = head.rstrip().endswith(":")
            doc = _only_doc(head) or about
            head_verb = _VERB.search(head)
            for s in items if listed and items else [head, *items]:
                verb = _VERB.search(s) or (head_verb if listed else None)
                own = verb is not None and verb.string is s
                s = re.sub(r"(/[A-ZĐ]+)\s*-\s*(?=[A-ZĐ]{2})", r"\1-", " ".join(s.split()))  # "TT- BCT"
                amend = re.search(r"\b(sửa đổi, bổ sung|bổ sung|cụm từ)\b", _AMENDED_BY.sub(" ", s if own or not listed else f"{head} {s}"), re.IGNORECASE)
                if amend and (not own or amend.start() < verb.start() or "cụm từ" in s):
                    if doc in docs:
                        out.amends.append(f"Điều {a['no']}: {s}")
                    continue
                if verb is None:
                    continue
                core = _AMENDED_BY.sub(" ", s)
                v = _VERB.search(core) if own else None
                if v and v.lastgroup == "end":
                    core = core[:v.start()]  # "Nghị định X hết hiệu lực kể từ ngày Nghị định này..."
                elif v and v.lastgroup == "swap":
                    if not re.search(r"\bnày\b[^.;]*$", core[:v.start()]):
                        core = ""  # chỉ nhận "Nghị định này thay thế ..."
                    else:
                        core = core[v.end():]
                elif v and not re.search(_DOC_NO, core[:v.start()]):
                    core = core[v.end():]  # "Bãi bỏ X", còn "X bị bãi bỏ" thì giữ nguyên
                if not re.search(rf"{_DOC_NO}|\b[Đđ]iều \d", core):
                    continue
                try:
                    if _EXCEPT.search(s) or (listed and items and _GLUE.sub("", _LEAD.sub("", head))):
                        raise ValueError(s)
                    got = _statement(_START.sub("", core), doc)
                    if any(_rank(x.partition("+")[0]) < _rank(law.doc_id) for x in got):
                        raise ValueError(s)
                    found += got
                    out.sources.append((f"Điều {a['no']}: {s}", got))
                except ValueError:
                    out.unsure.append(f"Điều {a['no']}: {s}")
    whole = {x for x in found if "+" not in x}
    left = dict(corpus)
    for x in dict.fromkeys(found):
        doc = x.partition("+")[0]
        if doc == law.doc_id or (x != doc and doc in whole):
            continue
        (out.absent if apply_replaces(left, [x]) else out.replaces).append(x)
    return out


def compact(targets: list[str]) -> list[str]:
    """Ngược với parse_replaces: ['d+5', 'd+6', 'd+7'] -> ['d+5-7']."""
    by_doc: dict[str, list[str]] = {}
    for t in targets:
        doc, _, part = t.partition("+")
        by_doc.setdefault(doc, []).append(part)
    out = []
    for doc, parts in by_doc.items():
        runs: list[list[str]] = []
        for p in parts:
            if runs and p.isdigit() and runs[-1][-1].isdigit() and int(p) == int(runs[-1][-1]) + 1:
                runs[-1].append(p)
            else:
                runs.append([p])
        text = ",".join(r[0] if len(r) == 1 else f"{r[0]}-{r[-1]}" for r in runs)
        out.append(f"{doc}+{text}" if text else doc)
    return out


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


def _cut(items: list[str], n: int, width: int = 300) -> None:
    for x in items[:n]:
        print(f"  - {x[:width]}{'…' if len(x) > width else ''}")
    if len(items) > n:
        print(f"  … và {len(items) - n} câu nữa")


def _show_suggestion(s: Suggestion, docs: set[str]) -> None:
    if s.replaces:
        print(f"\nĐỀ XUẤT: {len(s.replaces)} phần luật cũ trong kho hết hiệu lực. Hãy đối chiếu với câu gốc:")
        usable = set(s.replaces)
        for sentence, got in s.sources:
            if ok := [x for x in got if x in usable]:
                print(f"  - {sentence[:300]}{'…' if len(sentence) > 300 else ''}\n      => {'; '.join(compact(ok))}")
            # thường chỉ là tên văn bản có nhắc tới, nhưng phải cho người đọc thấy để không sót
            named = {canonical(x) for x in re.findall(_DOC_NO, sentence)} & docs - {x.partition("+")[0] for x in got}
            if named:
                print(f"      ! Câu này còn nhắc {', '.join(sorted(named))}. App không đề xuất bỏ, hãy đọc xem có đúng không")
    if s.absent:
        print(f"\nVăn bản cũng bỏ các phần sau, nhưng kho không có nên không cần làm gì: {'; '.join(compact(s.absent))}")
    if s.unsure:
        print("\nKHÔNG TỰ ĐOÁN ĐƯỢC, bạn cần đọc và tự ghi --replaces nếu có phần luật cũ hết hiệu lực:")
        _cut(s.unsure, 15)
    if s.amends:
        print("\nVăn bản này còn SỬA nội dung luật cũ. App không tự sửa, phần đó trong kho vẫn là bản cũ:")
        _cut(s.amends, 8)


def _preview(law: Law, warn: list[str], s: Suggestion, docs: set[str]) -> None:
    n = sum(max(1, len(parse(a["text"])[1])) for a in law.articles)
    print(f"{doc_label(law.doc_id)}, hiệu lực từ {_date(law.effective)}: {len(law.articles)} điều, {n} khoản\n")
    for a in law.articles:
        print(f"  {a['title'][:90]}  [{len(parse(a['text'])[1])} khoản, {len(a['text'].split())} chữ]")
    _show_suggestion(s, docs)
    # câu đã hiện ở trên thì không lặp lại
    seen = {" ".join(x.split()) for x in [*(x for x, _ in s.sources), *s.unsure, *s.amends]}
    hits = [f"Điều {a['no']}: {x}" for a in law.articles for x in [a["title"], *a["text"].split("\n")] if _REPEALS.search(x)]
    hits = [x for x in hits if " ".join(x.split()) not in seen]
    if hits:
        print("\nCác câu khác có nhắc đến thay thế, bãi bỏ:")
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
    specs = a.replaces or []
    if "none" in specs and len(specs) > 1:
        raise LawError("--replaces none không dùng chung với phần khác")
    base = D.load_corpus()
    before, _ = active(base, dt.date.fromisoformat(law.effective))
    s = suggest(law, before)
    typed = [t for x in specs if x not in ("none", "auto") for t in parse_replaces(x)]
    auto = s.replaces if "auto" in specs else []
    whole = {x for x in typed if "+" not in x}  # tự ghi cả văn bản thì không cần từng phần của nó nữa
    law.replaces = list(dict.fromkeys(typed + [x for x in auto if x.partition("+")[0] not in whole]))
    _preview(law, warn, s, {x.doc_id for x in before.values()})
    check(law, base)
    if law.replaces:
        print(f"\nHết hiệu lực từ {_date(law.effective)}: {'; '.join(compact(law.replaces))}")
    if not a.save:
        accept = " --accept-warnings" if warn or s.unsure else ""
        print("\nMới xem thử, chưa lưu. Đối chiếu với bản gốc, rồi chạy lại lệnh này kèm:")
        if s.replaces:
            print(f"  --save --replaces auto{accept}      nếu đồng ý với đề xuất (thêm --replaces \"...\" để bổ sung)")
        print(f"  --save --replaces \"...\"{accept}     nếu muốn tự ghi, hoặc none nếu không thay thế gì")
        return
    if not specs:
        raise LawError("cần cho biết văn bản này thay thế phần nào: --replaces auto để dùng đề xuất, tự ghi, hoặc none")
    if specs == ["auto"] and not s.replaces:
        raise LawError("không có đề xuất nào để dùng. Hãy tự ghi --replaces, hoặc none")
    if (warn or (auto and s.unsure)) and not a.accept_warnings:
        raise LawError("còn mục CẦN XEM LẠI hoặc KHÔNG TỰ ĐOÁN ĐƯỢC. Kiểm tra xong thì thêm --accept-warnings")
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
    s.add_argument("--replaces", action="append", help='phần luật cũ hết hiệu lực, ghi được nhiều lần; "auto" để dùng đề xuất, "none" nếu không có')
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
