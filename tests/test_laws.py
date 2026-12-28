import datetime as dt
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from qdrant_client import QdrantClient

from legal_rag import laws as L
from legal_rag import text as T
from legal_rag.chunking import chunk_corpus, chunk_tag, parse
from legal_rag.data import Article
from legal_rag.retrievers import dense as DN
from legal_rag.retrievers import qdrant as Q
from legal_rag.retrievers.bm25 import BM25Retriever

TEXT = """CHÍNH PHỦ
Số: 168/2024/NĐ-CP
NGHỊ ĐỊNH
Căn cứ Luật Xử lý vi phạm hành chính;
Chương I
QUY ĐỊNH CHUNG
Điều 1. Phạm vi điều chỉnh
Nghị định này quy định về xử phạt.
Chương II
HÀNH VI VI PHẠM
Mục 1. QUY TẮC GIAO THÔNG
Điều 2. Xử phạt người đi xe máy
1. Phạt tiền từ 400.000 đồng đối với hành vi quy định tại
Điều 5. của Luật khác:
a) Không đội mũ bảo hiểm;
b) Chở quá số người.
2. Phạt tiền từ 600.000 đồng khi tái phạm.
Điều 3. Hiệu lực thi hành
1. Nghị định này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025.
2. Bãi bỏ Điều 6 Nghị định số 100/2019/NĐ-CP.
Nơi nhận:
- Văn phòng Chính phủ;"""


def art(doc, no, text, title="Xe máy"):
    return Article(f"{doc}+{no}", doc, str(no), f"Điều {no}. {title}", text)


OLD = "100/2019/nđ-cp"
BASE = {a.id: a for a in [
    art(OLD, 5, "1. Phạt ô tô vượt đèn đỏ.\n2. Phạt ô tô quá tốc độ."),
    art(OLD, 6, "1. Phạt không đội mũ bảo hiểm 200.000 đồng."),
    art(OLD, 12, "1. Phạt chiếm lòng đường.\n2. Phạt các hành vi sau:\na) Đổ rác ra đường;\nb) Phơi thóc trên đường.\n3. Phạt bày bán hàng."),
]}
DAY = dt.date(2025, 6, 1)


def law(replaces=(), doc="168/2024/nđ-cp", effective="2025-01-01", text="1. Phạt không đội mũ bảo hiểm 400.000 đồng."):
    return L.Law(doc, effective, [{"no": "7", "title": "Điều 7. Xe máy", "text": text}], [t for r in replaces for t in L.parse_replaces(r)])


def txt(tmp_path, text=TEXT):
    f = tmp_path / "luat.txt"
    f.write_text(text, encoding="utf-8")
    return f


def docx(tmp_path, body):
    f = tmp_path / "luat.docx"
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("word/document.xml", f"<w:document {ns}><w:body>{body}</w:body></w:document>")
    return f


def test_tach_dieu_bo_chuong_va_noi_nhan(tmp_path):
    x, warn = L.draft(txt(tmp_path))
    assert (x.doc_id, x.effective) == ("168/2024/nđ-cp", "2025-01-01")
    assert [a["title"] for a in x.articles] == ["Điều 1. Phạm vi điều chỉnh", "Điều 2. Xử phạt người đi xe máy", "Điều 3. Hiệu lực thi hành"]
    assert x.articles[0]["text"] == "Nghị định này quy định về xử phạt."
    assert "Điều 5. của Luật khác" in x.articles[1]["text"] and len(parse(x.articles[1]["text"])[1]) == 2
    assert x.articles[2]["text"].endswith("100/2019/NĐ-CP.")
    assert len(warn) == 1 and "Điều 5." in warn[0]  # nhắc xem lại, vì cũng có thể là thiếu Điều 3, 4


def test_canh_bao_thieu_khoan_ngoai_le_va_du_thao(tmp_path):
    t = TEXT.replace("2. Phạt tiền từ 600", "3. Phạt tiền từ 600").replace("năm 2025.", "năm 2025, trừ khoản 2.").replace("NGHỊ ĐỊNH\n", "DỰ THẢO 2\n")
    warn = " ".join(L.draft(txt(tmp_path, t))[1])
    assert "không thấy khoản 2" in warn and "hiệu lực vào ngày khác" in warn and "DỰ THẢO" in warn


def test_file_khong_dung_duoc(tmp_path):
    for name, content, msg in [("a.doc", b"<html>", "không phải file Word"), ("a.txt", "Điều".encode("utf-16-le"), "UTF-8|dấu"), ("a.png", b"x", "không hỗ trợ"),
                               ("b.txt", b"Dieu 1. Khong co dau tieng Viet nao ca", "dấu"), ("a.docx", b"x", "hợp lệ")]:
        (tmp_path / name).write_bytes(content)
        with pytest.raises(L.LawError, match=msg):
            L.read_file(tmp_path / name)


def test_docx_bo_chu_an_va_bao_danh_so_tu_dong(tmp_path):
    p = lambda x, pr="": f"<w:p>{pr}<w:r><w:t>{x}</w:t></w:r></w:p>"  # noqa: E731
    body = (p("Điều 1. Mức phạt") + "<w:p><w:r><w:instrText>HYPERLINK x</w:instrText></w:r><w:del><w:r><w:t>cũ</w:t></w:r></w:del>"
            "<w:ins><w:r><w:t>Phạt tiền</w:t></w:r></w:ins></w:p>"
            f"<w:tbl><w:tr><w:tc>{p('Lỗi')}</w:tc><w:tc>{p('Mức phạt')}</w:tc></w:tr></w:tbl>")
    lines, warn = L.read_file(docx(tmp_path, body))
    assert lines == ["Điều 1. Mức phạt", "Phạt tiền", "Lỗi | Mức phạt"] and not warn
    num = '<w:pPr><w:numPr><w:numId w:val="3"/></w:numPr></w:pPr>'
    assert "đánh số tự động" in L.read_file(docx(tmp_path, body + p("Phạt nặng hơn", num)))[1][0]


def test_pdf_noi_dong_va_bo_so_trang():
    pages = [["Điều 1. Xử phạt người điều khiển xe", "máy", "1. Phạt tiền từ 400.000 đồng đến", "600.000 đồng;"],
             ["2", "a) Không đội mũ.", "2. Phạt nặng hơn", "khi tái phạm."], ["3", "Người vi phạm còn bị tước giấy phép."]]
    assert L._reflow(pages) == ["Điều 1. Xử phạt người điều khiển xe máy", "1. Phạt tiền từ 400.000 đồng đến 600.000 đồng;", "a) Không đội mũ.",
                               "2. Phạt nặng hơn khi tái phạm.", "Người vi phạm còn bị tước giấy phép."]


def test_cach_ghi_replaces():
    assert L.parse_replaces("100/2019/NĐ-CP+5-7, 12.1,12.2.c") == [f"{OLD}+{x}" for x in ("5", "6", "7", "12.1", "12.2.c")]
    assert L.parse_replaces("100/2019/nđ-cp") == [OLD]
    with pytest.raises(L.LawError):
        L.parse_replaces("100/2019/nđ-cp+khoản 1")


def test_bo_phan_het_hieu_luc():
    corpus, groups = L.active(BASE, DAY, [law([f"{OLD}+6,12.1,12.2.a"])])
    assert f"{OLD}+6" not in corpus and "168/2024/nđ-cp+7" in corpus
    text = corpus[f"{OLD}+12"].text
    assert "lòng đường" not in text and "Đổ rác" not in text and "Phơi thóc" in text
    assert [k.number for k in parse(text)[1]] == [1, 2, 3]  # số khoản còn nguyên
    assert [g.keep for g in groups] == [{f"{OLD}+5"}, {"168/2024/nđ-cp+7"}, {f"{OLD}+12"}]
    assert groups[0].articles is BASE and "lòng đường" in BASE[f"{OLD}+12"].text  # kho gốc không đổi
    assert L.active(BASE, dt.date(2024, 12, 31), [law([OLD])])[0] == BASE  # chưa tới ngày hiệu lực


def test_luat_moi_lai_bi_thay():
    newer = law(["168/2024/nđ-cp"], doc="1/2025/nđ-cp", effective="2025-05-01")
    corpus, groups = L.active(BASE, DAY, [law(), newer])
    assert "168/2024/nđ-cp+7" not in corpus and "1/2025/nđ-cp+7" in corpus and not groups[1].keep


def test_kiem_truoc_khi_luu(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "LAWS_DIR", tmp_path)
    L.check(law([f"{OLD}+6"]), BASE)
    for bad, msg in [(law([f"{OLD}+99,12.9,12.2.đ"]), r"\+99.*12\.9.*12\.2\.đ"), (law(doc=OLD), "có sẵn")]:
        with pytest.raises(L.LawError, match=msg):
            L.check(bad, BASE)
    x = law()
    x.path.write_text(json.dumps(x.__dict__), encoding="utf-8")
    assert L.load_laws() == [x]
    with pytest.raises(L.LawError, match="đã được thêm"):
        L.check(law(), BASE)


def test_cli_khong_luu_khi_chua_ro(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(L, "LAWS_DIR", tmp_path / "laws")
    monkeypatch.setattr(L.D, "load_corpus", lambda: BASE)
    monkeypatch.setattr("legal_rag.setup.build_index", lambda: print("INDEX"))
    f = str(txt(tmp_path))
    L.main(["add", f])
    assert "chưa lưu" in capsys.readouterr().out
    for extra, msg in [([], "--replaces"), (["--replaces", "none"], "CẦN XEM LẠI")]:
        with pytest.raises(SystemExit, match=msg):
            L.main(["add", f, "--save", *extra])
    assert not L.load_laws()
    L.main(["add", f, "--save", "--accept-warnings", "--replaces", f"{OLD}+6"])
    assert "INDEX" in capsys.readouterr().out and L.load_laws()[0].replaces == [f"{OLD}+6"]
    L.main(["remove", "168/2024/NĐ-CP"])
    assert not L.load_laws()


def test_tim_thay_luat_moi_khong_thay_luat_cu(tmp_path, monkeypatch):
    """BM25, numpy và Qdrant cùng dùng luật mới, và kho gốc không phải embed lại."""
    calls = []

    class Fake:
        def encode(self, texts, **kw):
            calls.append(len(texts))
            return np.array([[1.0, 0.0] if "bảo hiểm" in t else [0.6, 0.8] for t in texts], dtype=np.float32)

    monkeypatch.setattr(T, "TOKENS_DIR", tmp_path)
    for mod in (DN, Q):
        monkeypatch.setattr(mod, "EMB_DIR", tmp_path)
        monkeypatch.setattr(mod, "load_model", lambda *a: Fake())

    def index(groups):
        parts = []
        for g in groups:
            ch = chunk_corpus(g.articles, strategy="khoan")
            tag = chunk_tag(ch, "khoan", "title")
            DN.build_chunk_embeddings("m", ch, tag)
            parts.append((ch, tag, g.keep))
        return parts

    index(L.active(BASE, DAY, [])[1])
    calls.clear()
    corpus, groups = L.active(BASE, DAY, [law([f"{OLD}+6,12.1"])])
    parts = index(groups)
    assert calls == [1, 3]  # chỉ khoản mới và điều bị bỏ một phần

    (ch, tag, keep), *extra = parts
    q, new = "không đội mũ bảo hiểm", "168/2024/nđ-cp+7"
    bm = BM25Retriever(corpus, tokenizer="syllable", chunks=ch, chunk_tag=tag, keep=keep, extra=extra)
    assert bm.search(q, 5)[0][0] == new and f"{OLD}+6" not in dict(bm.search(q, 5))
    assert not bm.search("chiếm lòng", 5)  # khoản đã bỏ
    ex = [(t, k) for _, t, k in extra]
    dense = DN.DenseRetriever(corpus, "m", chunk_tag=tag, keep=keep, extra=ex)
    want = dense.search(q, 5)
    assert want[0] == (new, 1.0) and {d for d, _ in want} == set(corpus)

    qc = QdrantClient(":memory:")
    Q.upload(qc, "m", tag)
    small = DN.DenseRetriever(corpus, "m", chunk_tag=ex[0][0], keep=ex[0][1], extra=ex[1:])
    got = Q.QdrantRetriever(corpus, "m", tag, qc=qc, keep=keep, extra=small).search(q, 5)
    assert dict(got) == pytest.approx(dict(want)) and got[0][0] == new


def test_pdf_bo_chu_thich_va_so_danh_dau():
    BODY = "Phần lớn trang giấy là chữ cỡ thường. " * 5  # cỡ chữ phổ biến nhất được coi là chữ chính
    p1 = [("18.", 14.0), ("6", 9.0), (" Làm sai lệch dữ liệu\n", 14.0), ("xe trên 175 cm", 14.0), ("3", 9.0), (" trở lên.\n", 14.0),
          ("6", 8.0), (" Khoản này được sửa đổi theo\n", 12.0), ("quy định tại\n", 12.0)]
    p2 = [(BODY + "\n", 14.0), ("19. Hành vi khác.\n", 14.0), ("Bảng nhỏ trong bài\n", 12.0), ("20. Cuối.\n", 14.0), ("Điều 1 của Luật số 118.\n", 12.0)]
    pages, dropped = L._drop_notes([p1, p2])
    assert pages == ["18. Làm sai lệch dữ liệu\nxe trên 175 cm3 trở lên.", f"{BODY}\n19. Hành vi khác.\nBảng nhỏ trong bài\n20. Cuối."] and dropped == 3


def test_luat_va_van_ban_hop_nhat_va_file_thieu_phan_cuoi(tmp_path):
    x, warn = L.draft(txt(tmp_path, TEXT.replace("Số: 168/2024/NĐ-CP", "Luật số: 36/2024/QH15").split("Điều 3.")[0]), effective="2025-01-01")
    assert x.doc_id == "36/2024/qh15" and any("chỉ là một phần" in w for w in warn)
    head = "Luật Đường bộ số 35/2024/QH15 ngày 27 tháng 6 năm 2024, có hiệu lực kể từ ngày 01 tháng 01 năm 2025, được\nsửa đổi, bổ sung bởi:\nLuật số 118/2025/QH15;"
    assert L.draft(txt(tmp_path, TEXT.replace("Số: 168/2024/NĐ-CP", head)))[0].doc_id == "35/2024/qh15"


def test_doc_doi_cu_doc_qua_antiword(tmp_path, monkeypatch):
    f = tmp_path / "luat.doc"
    f.write_bytes(b"\xd0\xcf\x11\xe0")
    monkeypatch.setattr(L, "_antiword", lambda: "antiword")
    monkeypatch.setattr(L.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout=TEXT.encode(), stderr=b""))
    assert len(L.draft(f)[0].articles) == 3
    monkeypatch.setattr(L, "_antiword", lambda: None)
    with pytest.raises(L.LawError, match="cần antiword"):
        L.read_file(f)
    docx(tmp_path, "<w:p><w:r><w:t>Điều 1. Mức phạt</w:t></w:r></w:p>").replace(f)  # .docx đặt nhầm đuôi
    assert L.read_file(f)[0] == ["Điều 1. Mức phạt"]


def goi_y(text, doc="9/2025/nđ-cp", title="Hiệu lực thi hành", kho=()):
    corpus = {a.id: a for a in [art("1/2020/nđ-cp", n, "1. Một.\n2. Hai:\na) A;\nb) B.") for n in range(1, 9)] + list(kho)}
    return L.suggest(L.Law(doc, "2025-01-01", [{"no": "9", "title": f"Điều 9. {title}", "text": text}]), corpus)


@pytest.mark.parametrize("text, want", [
    ("1. Nghị định này thay thế Nghị định số 1/2020/NĐ-CP ngày 01 tháng 01 năm 2020 của Chính phủ.", ["1/2020/nđ-cp"]),
    ("Nghị định số 1/2020/NĐ-CP hết hiệu lực kể từ ngày Nghị định này có hiệu lực.", ["1/2020/nđ-cp"]),
    ("2. Bãi bỏ điểm a, điểm b khoản 2 Điều 3, Điều 5 đến Điều 7 Nghị định số 1/2020/NĐ-CP.",
     ["1/2020/nđ-cp+3.2.a,3.2.b,5-7"]),
    ("2. Bãi bỏ các quy định sau của Nghị định số 1/2020/NĐ-CP:\na) Điều 4;\nb) Khoản 1 Điều 6.", ["1/2020/nđ-cp+4,6.1"]),
])
def test_de_xuat_phan_bi_bai_bo(text, want):
    s = goi_y(text)
    assert L.compact(s.replaces) == want and not s.unsure
    assert L.parse_replaces(want[0]) == s.replaces


@pytest.mark.parametrize("text", [
    "1. Nghị định số 1/2020/NĐ-CP hết hiệu lực kể từ ngày Nghị định này có hiệu lực, trừ Điều 5.",
    "1. Bãi bỏ Chương II Nghị định số 1/2020/NĐ-CP.",
    "1. Bãi bỏ quy định về lệ phí tại Điều 3 Nghị định số 1/2020/NĐ-CP.",
])
def test_khong_doan_khi_cau_khong_ro(text):
    s = goi_y(text)
    assert not s.replaces and len(s.unsure) == 1


def test_khong_bo_van_ban_chi_duoc_nhac_ten():
    s = goi_y("Thông tư này thay thế Thông tư số 5/2019/TT-BCA hướng dẫn Nghị định số 1/2020/NĐ-CP.", doc="9/2025/tt-bca",
              kho=[art("5/2019/tt-bca", 1, "Một.")])
    assert s.replaces == ["5/2019/tt-bca"]
    s = goi_y("Bãi bỏ Thông tư số 5/2019/TT-BCA về đăng ký xe và bãi bỏ Điều 2 Thông tư số 6/2019/TT-BCA.", doc="9/2025/tt-bca",
              kho=[art("5/2019/tt-bca", 1, "Một."), art("6/2019/tt-bca", 2, "Hai.")])
    assert s.replaces == ["5/2019/tt-bca", "6/2019/tt-bca+2"]
    # thông tư không bãi bỏ được nghị định
    s = goi_y("Bãi bỏ Nghị định số 1/2020/NĐ-CP.", doc="9/2025/tt-bca")
    assert not s.replaces and s.unsure
    # quyền bãi bỏ quyết định trong nội dung luật không phải là lời bãi bỏ
    assert goi_y("Bãi bỏ Nghị định số 1/2020/NĐ-CP.", title="Thẩm quyền của Tòa án").replaces == []


def test_cau_sua_doi_va_phan_kho_khong_co():
    s = goi_y("1. Sửa đổi, bổ sung khoản 1 Điều 3 Nghị định số 1/2020/NĐ-CP như sau: “1. Bãi bỏ Điều 5.”")
    assert not s.replaces and len(s.amends) == 1
    s = goi_y("1. Bãi bỏ Điều 3, Điều 99 Nghị định số 1/2020/NĐ-CP.")
    assert (s.replaces, s.absent) == (["1/2020/nđ-cp+3"], ["1/2020/nđ-cp+99"])


def test_cli_dung_de_xuat(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(L, "LAWS_DIR", tmp_path / "laws")
    monkeypatch.setattr(L.D, "load_corpus", lambda: {f"{OLD}+{n}": art(OLD, n, "1. Cũ.") for n in (5, 6)})
    monkeypatch.setattr("legal_rag.setup.build_index", lambda: None)
    f = str(txt(tmp_path))
    L.main(["add", f])
    out = capsys.readouterr().out
    assert "ĐỀ XUẤT: 1 phần" in out and f"=> {OLD}+6" in out and "--replaces auto" in out and not L.load_laws()
    with pytest.raises(SystemExit):
        L.main(["add", f, "--save", "--replaces", "none", "--replaces", "auto"])
    L.main(["add", f, "--save", "--accept-warnings", "--replaces", "auto", "--replaces", f"{OLD}+5"])
    assert L.load_laws()[0].replaces == [f"{OLD}+5", f"{OLD}+6"]


@pytest.mark.skipif(L._antiword() is None, reason="cần antiword để đọc .doc")
def test_nhap_nghi_dinh_168_that():
    """File .doc thật từ vbpl.vn. Kho giả chỉ có vài điều của Nghị định 100, đủ để thấy luật mới đè luật cũ."""
    law, warn = L.draft(Path(__file__).parent / "data" / "168.2024.NĐ.CP.doc")
    assert (law.doc_id, law.effective) == ("168/2024/nđ-cp", "2025-01-01")
    assert [a["no"] for a in law.articles] == [str(n) for n in range(1, 56)]
    assert sum(max(1, len(parse(a["text"])[1])) for a in law.articles) == 334
    assert len(warn) == 1 and "hiệu lực vào ngày khác" in warn[0]

    base = {a.id: a for a in [art(OLD, 6, "1. Phạt cũ."), art(OLD, 12, "1. Một.\n2. Hai:\na) A;\nb) B;\nc) C."), art(OLD, 39, "1. Còn.")]}
    s = L.suggest(law, base)
    assert s.replaces == [f"{OLD}+6", f"{OLD}+12.1", f"{OLD}+12.2.c"]
    assert len(s.replaces) + len(s.absent) == 185 and not s.unsure

    law.replaces = s.replaces
    before, _ = L.active(base, dt.date(2024, 12, 31), [law])
    after, _ = L.active(base, dt.date(2025, 1, 1), [law])
    assert before == base
    assert f"{OLD}+6" not in after and after[f"{OLD}+39"] is base[f"{OLD}+39"]
    assert "C." not in after[f"{OLD}+12"].text and "b) B" in after[f"{OLD}+12"].text
    assert "mũ bảo hiểm" in after["168/2024/nđ-cp+7"].text
