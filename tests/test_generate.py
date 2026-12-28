from types import SimpleNamespace as NS

import pytest

from legal_rag import eval_generation as EG
from legal_rag import generate as G
from legal_rag.data import Article

A = Article("100/2019/nđ-cp+5", "100/2019/nđ-cp", "5", "Điều 5. Xe ô tô", "1. Phạt lỗi đèn đỏ.")
B = Article("1/2020/tt-bca+2", "1/2020/tt-bca", "2", "Điều 2. Khác", "Nội dung khác.")
LONG = Article("x+1", "x", "1", "Điều 1", "\n".join(f"{i}. " + "từ " * 30 + ("nồng độ cồn" if i == 7 else "khác") for i in range(1, 11)))


class FakeAPI:
    def __init__(self, output, stop="end_turn"):
        self.calls, self.output, self.stop = [], output, stop
        self.messages = self

    def parse(self, **kw):
        self.calls.append(kw)
        out = self.output(kw["output_format"]) if self.stop == "end_turn" else None
        return NS(stop_reason=self.stop, parsed_output=out, usage=NS(input_tokens=1000, output_tokens=100))


def answer(schema):
    if schema is EG.Verdict:
        return schema(reason="r", faithfulness=2, relevance=1)
    return schema(answer="Phạt.", found=True, citations=[1, 1, 9])


@pytest.fixture(autouse=True)
def tmp_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "GEN_DIR", tmp_path)


def test_trich_dan_quy_ve_article_id_va_cache():
    api = FakeAPI(answer)
    g = G.generate(G.CachedClient("claude-opus-5-5", api), "đèn đỏ?", [A, B])
    assert g.cited == [A.id] and g.invalid_citations == 1
    assert g.cost("claude-opus-5-5") == pytest.approx(0.006)
    G.generate(G.CachedClient("claude-opus-5-5", api), "đèn đỏ?", [A, B])  # client mới, đọc cache từ đĩa
    assert len(api.calls) == 1
    G.generate(G.CachedClient("claude-opus-5-5", api), "câu khác?", [A, B])
    assert len(api.calls) == 2


def test_bi_tu_choi_khong_vao_cache():
    api = FakeAPI(answer, stop="refusal")
    c = G.CachedClient("claude-opus-5-5", api)
    assert G.generate(c, "q", [A]).status == "refusal" and not c.cache


def test_v2_kiem_tung_doan_chep_va_tu_ghi_ten_dieu():
    def out(schema):
        return schema(quotes=[{"source": 1, "text": "Phạt lỗi  đèn đỏ"}, {"source": 2, "text": "bịa"}, {"source": 7, "text": "x"}],
                      found=True, answer="Bị phạt [1]. Khác [1, 7].")
    g = G.generate_v2(G.CachedClient("claude-opus-5-5", FakeAPI(out)), "đèn đỏ?", [A, B])
    assert [q["valid"] for q in g.quotes] == [True, False, False]
    assert g.cited == [A.id, B.id] and g.invalid_citations == 1
    assert "– Điều 5]" in g.answer and "nguồn 7 không tồn tại" in g.answer


def test_dieu_dai_giu_khoan_lien_quan():
    t = G.fit_article(LONG, "nồng độ cồn", 80)
    assert "7. " in t and "nồng độ cồn" in t and G.SKIP_MARK in t
    assert len(t.split()) < 120
    assert G.fit_article(A, "q", 80) == A.text


def test_fit_diem_giu_muc_phat_cua_dung_khoan():
    text = "\n".join(f"{i}. Phạt tiền {i} triệu đồng đối với hành vi:\n" + "\n".join(
        f"{c}) {'sửa chữa xe trên hè phố' if (i, c) == (5, 'b') else 'hành vi khác số ' + str(i)} " + "từ " * 20 for c in "abc") for i in range(1, 9))
    t = G.fit_diem(Article("x+1", "x", "1", "Điều 1", "Đoạn dẫn.\n" + text), "sửa chữa xe trên hè phố", 60)
    assert t.startswith("Đoạn dẫn.") and "5. Phạt tiền 5 triệu" in t and "b) sửa chữa xe" in t and "a) hành vi khác số 5" not in t
    assert "1. Phạt tiền 1 triệu" not in t or len(t.split()) < 120


def test_nhom_tu_choi_khong_chua_dap_an():
    run, qrels = {"q": ["g", "a", "b", "c"]}, {"q": {"g": 1}}
    n, r = EG.make_cases(run, qrels, 1, 1, 2)
    assert n["ctx"] == ["g", "a"] and r["ctx"] == ["a", "b"]
    n, r = EG.make_cases(run, qrels, 1, 1, 2, order="reverse")
    assert n["ctx"] == ["a", "g"] and r["ctx"] == ["b", "a"]
    # đáp án nằm ngoài top k thì không tạo ca từ chối trùng với ca thường
    assert [c["kind"] for c in EG.make_cases({"q": ["a", "b", "g"]}, qrels, 1, 1, 2)] == ["normal"]


def test_danh_gia_mot_cau():
    api = FakeAPI(answer)
    c, j = G.CachedClient("claude-opus-5-5", api), G.CachedClient("claude-haiku-5-5", api)
    row = EG.evaluate_case({"qid": "q", "kind": "normal", "ctx": [A.id, B.id]}, c, j,
                           {A.id: A, B.id: B}, {"q": "đèn đỏ?"}, {"q": {A.id: 1}}, 1200)
    s = EG.summarize([row], c.model, j.model)
    assert (s["citation_hit"], s["faithfulness"], s["relevance"]) == (1.0, 2, 1)


def test_v3_bo_doan_khac_doi_tuong_va_tu_choi_khi_khong_con_doan_nao():
    def out(*matches, text="đèn đỏ", ans="Bị phạt [1]."):
        return lambda schema: schema(asked="xe máy", answer=ans, quotes=[
            {"source": i, "text": text, "applies_to": "ô tô", "matches": m} for i, m in enumerate(matches, 1)])
    g = G.generate_v3(G.CachedClient("claude-opus-5-5", FakeAPI(out(True, False))), "q1", [A, B])
    assert g.found and g.cited == [A.id]
    # không khớp; khớp nhưng chép sai nguồn; model tự viết là không tìm thấy
    for i, o in enumerate((out(False, False), out(True, text="bịa"), out(True, ans=G.REFUSAL + " Vì vậy…"))):
        g = G.generate_v3(G.CachedClient("claude-opus-5-5", FakeAPI(o)), f"q2{i}", [A, B])
        assert not g.found and g.cited == [] and g.answer == G.REFUSAL


def test_cau_loi_tinh_la_sai():
    api, bad = FakeAPI(answer), FakeAPI(answer, stop="max_tokens")
    rows = [EG.evaluate_case({"qid": "q", "kind": k, "ctx": [A.id]}, G.CachedClient("gemma-4-e4b-q4", x), None,
                             {A.id: A}, {"q": q}, {"q": {A.id: 1}}, 1200)
            for q, x, k in (("a", api, "normal"), ("b", bad, "normal"), ("c", bad, "refusal"))]
    s = EG.summarize(rows, "gemma-4-e4b-q4", "none")
    assert (s["n_normal"], s["n_failed"], s["citation_hit"], s["refusal_rate"]) == (2, 2, 0.5, 0.0)
    assert s["false_refusal_when_gold_in_context"] == 0.0


def test_kiem_doan_chep_theo_khoan():
    src = "Điều 1. Xe\n1. Phạt 5 đồng:\na) Xe hỏng còi;\nđ) Xe thừa ghế;\n2. Phạt 9 đồng:\na) Xe sai hầm;\nb) Xe mất biển."
    ok = lambda q: G.quote_in_source(q, src)  # noqa: E731
    assert ok("Xe thừa ghế") and ok("Phạt 5 đồng: a) Xe hỏng còi")
    assert ok("1. Phạt 5 đồng:\n[…]\nd) Xe thừa ghế;")            # sai ký hiệu điểm
    assert ok("Điều 1. Xe\n2. Phạt 9 đồng:\n[...]\nb) Xe mất biển.")  # nhảy từ tên điều tới khoản 2
    assert ok("1. Phạt 5 đồng:\na) Xe hỏng còi;\n2. Phạt 9 đồng:\na) Xe sai hầm;")
    assert not ok("2. Phạt 9 đồng:\n[…]\nd) Xe thừa ghế;")        # mức phạt khoản 2, hành vi khoản 1
    assert not ok("Phạt 9 đồng: … Xe thừa ghế") and not ok("1. Phạt 6 đồng:\na) Xe hỏng còi;")
    assert not ok("") and not ok("…") and not ok("đ) ")


def test_v3_tu_choi_khi_co_mot_doan_bia():
    def out(schema):
        return schema(asked="x", answer="Bị phạt [1].", quotes=[
            {"source": 1, "text": s, "applies_to": "x", "matches": True} for s in ("đèn đỏ", "bịa")])
    g = G.generate_v3(G.CachedClient("claude-opus-5-5", FakeAPI(out)), "q", [A, B])
    assert not g.found and g.answer == G.REFUSAL
