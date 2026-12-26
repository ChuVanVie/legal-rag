from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from legal_rag import app as APP
from legal_rag import generate as G
from legal_rag import trace as T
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
    monkeypatch.setattr(T, "LOG", tmp_path / "logs" / "ask.jsonl")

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


def test_chua_co_model_fine_tune_thi_dung_e37(tmp_path):
    assert APP.pick_retrieval(tmp_path)[0].stem == "E37"
    f = tmp_path / "e5-small-ft-ep2" / "model.safetensors"
    f.parent.mkdir()
    f.write_bytes(b"")
    assert APP.pick_retrieval(tmp_path)[0].stem == "E39"


def test_canh_bao_khi_diem_tim_thap(make, monkeypatch):
    a, _, c = make()
    with c:
        assert c.post("/ask", json={"question": "Vượt đèn đỏ?"}).json()["unsure"]  # điểm hạng 1 là 2.0
        monkeypatch.setattr(a.retriever, "search", lambda q, k: [(A.id, APP.UNSURE_BELOW)], raising=False)
        assert not c.get("/search", params={"q": "đèn đỏ"}).json()["unsure"]
        monkeypatch.setattr(a.retriever, "search", lambda q, k: [], raising=False)
        assert c.get("/search", params={"q": "đèn đỏ"}).json()["unsure"]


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
        a._ctx, a._draft = [B.id], "đang viết"
        with a._lock:  # model đang bận câu khác vẫn trả lời được, và không xoá tiến độ của câu đó
            assert c.post("/ask", json={"question": "Vượt đèn đỏ?"}).json()["cached"]
        assert (a._ctx, a._draft) == ([B.id], "đang viết")


def test_tien_do_hien_doan_dang_chep(make):
    a, _, c = make()
    a._ctx, a._draft = [B.id, A.id], '{"asked": "x", "quotes": [{"source": 2, "text": "Phạt \\"1\\" triệ'
    with c, a._lock:
        assert c.get("/progress").json() == {"stage": "quoting", "quotes": [{"article_id": A.id, "text": 'Phạt "1" triệ'}]}
    assert a.progress()["stage"] == "idle"


def test_ghi_lai_moi_cau_ke_ca_cau_loi(make):
    a, api, c = make()
    ok = api.parse

    def parse(**kw):
        a.model.load_seconds = 0.0
        a.model.on_text("{")
        return ok(**kw)
    api.parse = parse
    with c:
        for _ in range(2):  # lần hai lấy từ cache
            c.post("/ask", json={"question": "Vượt đèn đỏ?"})
        api.parse = lambda **_: (_ for _ in ()).throw(RuntimeError("hết RAM"))
        c.post("/ask", json={"question": "câu làm hỏng model"})
    rows = T.read(T.LOG)
    assert [(r["status"], r["cached"]) for r in rows] == [("ok", False), ("ok", True), ("error", False)]
    assert rows[0]["cited"] == [A.id] and rows[0]["sources"][0] == [A.id, 2.0] and rows[0]["output_tokens"] == 5
    assert rows[1]["seconds"]["read"] == rows[1]["seconds"]["write"] == 0
    text = T.summary(rows)
    assert "3 câu: 1 câu chạy model, 1 câu lấy từ cache, 0 câu từ chối, 1 câu lỗi" in text and "hết RAM" in text


def test_khong_ghi_duoc_log_van_tra_loi(make, tmp_path, monkeypatch):
    monkeypatch.setattr(T, "LOG", tmp_path / "file" / "ask.jsonl")
    (tmp_path / "file").write_text("")
    with make()[2] as c:
        monkeypatch.setattr(T, "LOG", tmp_path / "file" / "ask.jsonl")
        assert c.post("/ask", json={"question": "Vượt đèn đỏ?"}).status_code == 200
