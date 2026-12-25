from legal_rag.data import Article
from legal_rag.scope import doc_scopes


def art(n, title, text="", doc="27/2014/nđ-cp"):
    return Article(f"{doc}+{n}", doc, str(n), title, text)


def test_lay_pham_vi_va_doi_tuong():
    arts = [art(1, "Điều 1. Phạm vi điều chỉnh", "Nghị định này quy định về\nlao động giúp việc."),
            art(2, "Điều 2. Đối tượng áp dụng 1. Người giúp việc gia đình."),  # nội dung nằm trong title
            art(3, "Điều 3. Nguyên tắc", "Không liên quan."),
            art(1, "Điều 1. Phạm vi điều chỉnh và đối tượng áp dụng", "1. Áp dụng cho quân nhân.", "1/2016/tt-bqp"),
            art(1, "Điều 1. Sửa đổi một số điều của Thông tư số 5/2010/TT-BTC", "dài", "9/2012/tt-btc"),
            art(1, "Điều 1. Ban hành quy chế", "x", "8/2012/qđ-ttg"),
            art(1, "Điều 1. Phạm vi điều chỉnh", "dài " * 200, "7/2012/tt-byt")]
    s = doc_scopes({a.id: a for a in arts})
    assert s["27/2014/nđ-cp"] == {"about": "Nghị định này quy định về lao động giúp việc.", "who": "1. Người giúp việc gia đình."}
    assert s["1/2016/tt-bqp"] == {"about": "1. Áp dụng cho quân nhân."}
    assert s["9/2012/tt-btc"] == {"about": "Sửa đổi một số điều của Thông tư số 5/2010/TT-BTC"}
    assert "8/2012/qđ-ttg" not in s and s["7/2012/tt-byt"]["about"].endswith("dài …")
