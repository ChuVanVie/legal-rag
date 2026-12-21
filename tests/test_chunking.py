from legal_rag.chunking import chunk_article, collapse, doc_label, parse
from legal_rag.data import Article

TEXT = """Hành vi vi phạm bị xử phạt như sau:
1. Phạt tiền từ 200.000 đồng đến 400.000 đồng đối với một trong các hành vi sau đây:
a) Không chấp hành hiệu lệnh của biển báo;
b) Chuyển hướng không nhường đường;
- trường hợp đặc biệt
2. Phạt tiền từ 1.000.000 đồng đến 2.000.000 đồng đối với hành vi sau đây:
a) Chạy quá tốc độ;
1. dòng đánh số lồng bên trong, không phải khoản mới
3. Ngoài việc bị phạt tiền, còn bị tước giấy phép lái xe."""

ART = Article(id="100/2019/nđ-cp+5", doc_id="100/2019/nđ-cp", article_no="5",
              title="Điều 5. Xử phạt người điều khiển xe ô tô", text=TEXT)


def test_parse_khoan_diem():
    intro, khoans = parse(TEXT)
    assert intro == "Hành vi vi phạm bị xử phạt như sau:"
    assert [k.number for k in khoans] == [1, 2, 3]
    assert len(khoans[0].diem) == 2
    assert "- trường hợp đặc biệt" in khoans[0].diem[1]          # gạch đầu dòng thuộc điểm b
    assert "dòng đánh số lồng" in khoans[1].diem[0]               # "1." lồng không thành khoản mới
    assert khoans[2].diem == []


def test_khoan_co_header_va_doan_dan():
    ch = chunk_article(ART, strategy="khoan", header="title")
    assert len(ch) == 3
    assert ch[0].id == "100/2019/nđ-cp+5#0"
    assert ch[0].text.startswith("Điều 5. Xử phạt người điều khiển xe ô tô\nHành vi vi phạm")
    assert "Chạy quá tốc độ" in ch[1].text


def test_diem_giu_dong_dan_cua_khoan():
    ch = chunk_article(ART, strategy="diem", header="none", split_over=10)
    diem = [c for c in ch if c.kind == "diem"]
    # điểm "Chạy quá tốc độ" phải mang theo mức phạt của khoản 2
    speed = next(c for c in diem if "Chạy quá tốc độ" in c.text)
    assert "1.000.000 đồng đến 2.000.000 đồng" in speed.text


def test_lead_separate():
    ch = chunk_article(ART, strategy="khoan", header="none", lead="separate")
    assert ch[0].kind == "lead" and len(ch) == 4
    assert not ch[1].text.startswith("Hành vi")


def test_window_va_chot_an_toan():
    long = Article(id="x+1", doc_id="x", article_no="1", title="Điều 1. T",
                   text=" ".join(f"w{i}" for i in range(500)))
    ch = chunk_article(long, strategy="window", header="none", size=200, overlap=50)
    assert [len(c.text.split()) for c in ch] == [200, 200, 200]   # 0-199, 150-349, 300-499
    ch = chunk_article(long, strategy="khoan", header="none", max_words=300, overlap=50)
    assert all(len(c.text.split()) <= 300 for c in ch) and len(ch) == 2
    assert len(chunk_article(long, strategy="article")) == 1   # mốc so sánh: không cắt


def test_dieu_text_rong_dung_title():
    a = Article(id="y+2", doc_id="y", article_no="2",
                title="Điều 2. Thông tư này có hiệu lực từ ngày 01/01/2020.", text="")
    ch = chunk_article(a, strategy="khoan")
    assert len(ch) == 1 and "hiệu lực" in ch[0].text


def test_doc_label_va_collapse():
    assert doc_label("100/2019/nđ-cp") == "Nghị định 100/2019/NĐ-CP"
    assert doc_label("91/2015/qh13") == "Luật 91/2015/QH13"
    ranked = [("A+1#2", 9.0), ("B+1#0", 8.0), ("A+1#0", 7.0), ("C+3#1", 6.0)]
    assert collapse(ranked, 10) == [("A+1", 9.0), ("B+1", 8.0), ("C+3", 6.0)]
    assert collapse(ranked, 2) == [("A+1", 9.0), ("B+1", 8.0)]
