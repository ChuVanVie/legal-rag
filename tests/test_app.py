from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from legal_rag import app as APP
from legal_rag import generate as G
from legal_rag.data import Article

A = Article("100/2019/nđ-cp+5", "100/2019/nđ-cp", "5", "Điều 5. Vượt đèn đỏ", "Phạt 1 triệu đồng.")
B = Article("100/2019/nđ-cp+6", "100/2019/nđ-cp", "6", "Điều 6. Không đội mũ", "Phạt 2 triệu đồng.")


class Retriever:
    def search(self, query, k):
        return [(A.id, 2.0), (B.id, 1.0)][:k]


class API:
    """Trả lời theo nguồn cuối cùng, tức là điều luật hạng 1."""

    def __init__(self, matches=True, stop="end_turn"):
        self.messages, self.matches, self.stop, self.prompt = self, matches, stop, ""

    def close(self):
        pass

    def parse(self, *, messages, output_format, **_):
        self.prompt = messages[0]["content"]
        out = output_format(asked="x", answer="Phạt 1 triệu đồng [2].", quotes=[
            {"source": 2, "text": "Phạt 1 triệu đồng.", "applies_to": "x", "matches": self.matches}])
        return SimpleNamespace(stop_reason=self.stop, parsed_output=out if self.stop == "end_turn" else None,
                               usage=SimpleNamespace(input_tokens=10, output_tokens=5))


@pytest.fixture
def make(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "GEN_DIR", tmp_path)

    def f(**kw):
        api = API(**kw)
        a = APP.Assistant({A.id: A, B.id: B}, Retriever(), api)
        return a, api, TestClient(APP.create_app(a), base_url="http://127.0.0.1")
    return f


def test_ask_dan_dung_dieu_luat_khi_dao_thu_tu(make):
    _, api, c = make()
    with c:
        r = c.post("/ask", json={"question": "Vượt đèn đỏ phạt bao nhiêu?"}).json()
    assert api.prompt.index("Không đội mũ") < api.prompt.index("Vượt đèn đỏ")  # hạng 1 đứng cuối
    assert r["answered"] and r["cited"] == [A.id] and r["quotes"][0]["article_id"] == A.id
    assert "Điều 5" in r["answer"] and [s["rank"] for s in r["sources"]] == [1, 2]


@pytest.mark.parametrize("kw,status", [({"matches": False}, "ok"), ({"stop": "max_tokens"}, "max_tokens")])
def test_tu_choi_va_loi_khong_co_trich_dan(make, kw, status):
    with make(**kw)[2] as c:
        r = c.post("/ask", json={"question": "câu hỏi khác"}).json()
    assert r["status"] == status and not r["answered"] and r["cited"] == r["quotes"] == []


def test_search_trang_chu_va_kiem_dau_vao(make):
    with make()[2] as c:
        assert [x["id"] for x in c.get("/search", params={"q": "đèn đỏ", "k": 1}).json()["results"]] == [A.id]
        assert "Hỏi đáp pháp luật" in c.get("/").text
        assert c.post("/ask", json={"question": ""}).status_code == 422
        assert c.get("/health", headers={"host": "evil.example"}).status_code == 400


def test_dang_ban_va_loi_model(make):
    a, _, c = make()
    with c:
        with a._lock:
            assert c.post("/ask", json={"question": "đang bận?"}).status_code == 429
        a.model.parse = lambda **_: (_ for _ in ()).throw(RuntimeError("hỏng"))
        assert c.post("/ask", json={"question": "model hỏng?"}).status_code == 503
        assert not a._lock.locked()  # lỗi vẫn phải nhả khóa


def test_cau_da_co_trong_cache_khong_bat_model(make, monkeypatch):
    a, api, c = make()
    monkeypatch.setattr(APP, "EXAMPLES", ["Vượt đèn đỏ?", "câu chưa hỏi"])
    with c:
        assert not c.post("/ask", json={"question": "Vượt đèn đỏ?"}).json()["cached"]
        assert [e["ready"] for e in c.get("/examples").json()] == [True, False]
        api.parse = None  # gọi tới model là lỗi
        assert c.post("/ask", json={"question": "Vượt đèn đỏ?"}).json()["cached"]


def test_tien_do_hien_doan_dang_chep(make):
    a, _, c = make()
    a._ctx, a._draft = [B.id, A.id], '{"asked": "x", "quotes": [{"source": 2, "text": "Phạt \\"1\\" triệ'
    with c, a._lock:
        assert c.get("/progress").json() == {"stage": "quoting", "quotes": [{"article_id": A.id, "text": 'Phạt "1" triệ'}]}
    assert a.progress()["stage"] == "idle"
