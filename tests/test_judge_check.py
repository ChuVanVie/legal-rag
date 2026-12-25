import csv
import json

import pytest

from legal_rag import judge_check as J
from legal_rag.data import Article


def test_kappa_tinh_tay():
    # đồng ý 3/4; pe = 0.5*0.25 + 0.5*0.75 = 0.5 -> kappa = 0.5
    po, k = J.agreement([2, 2, 0, 0], [2, 0, 0, 0])
    assert (po, k) == (0.75, pytest.approx(0.5))
    assert J.agreement([2, 2], [2, 2]) == (1.0, None)


@pytest.mark.parametrize("sep, judged", [(",", True), (";", True), (",", False)])
def test_xuat_roi_so(tmp_path, monkeypatch, sep, judged):
    monkeypatch.setattr(J.D, "load_corpus", lambda: {"x+1": Article("x+1", "x", "1", "Điều 1", "a")})
    rows = [{"qid": f"q{i}", "question": "hỏi, gì?", "answer": "đáp", "ctx": ["x+1"],
             "kind": "normal", "status": "ok", "found": True,
             "quotes": [{"source": 1, "text": "a", "valid": True, "matches": m} for m in (True, False)],
             "verdict": {"reason": "BÍ MẬT", "faithfulness": 2, "relevance": 1} if judged else None} for i in range(3)]
    (tmp_path / "run.json").write_text(json.dumps(rows + [{"qid": "z", "kind": "normal", "status": "ok", "found": False}]), encoding="utf-8")
    (tmp_path / "metrics.json").write_text('{"max_words": 100}', encoding="utf-8")
    J.export(tmp_path, 30)
    assert "BÍ MẬT" not in (tmp_path / "cham_tay.md").read_text(encoding="utf-8")
    assert (tmp_path / "cham_tay.md").read_text(encoding="utf-8").count("> **[1]** a") == 3  # bỏ đoạn không khớp
    with pytest.raises(SystemExit):
        J.export(tmp_path, 30)  # không ghi đè phiếu
    f = tmp_path / "cham_tay.csv"
    data = list(csv.DictReader(f.open(encoding="utf-8-sig", newline="")))
    for r, s in zip(data, "210"):
        r["faithfulness"], r["relevance"] = "2", s
    with f.open("w", newline="", encoding="utf-8-sig") as h:
        w = csv.DictWriter(h, list(data[0]), delimiter=sep)
        w.writeheader()
        w.writerows(data)
    assert [r["qid"] for r in data if r["qid"] == "z"] == []
    out = J.compare(tmp_path)
    assert out["faithfulness"]["nguoi_tb"] == 2 and out["relevance"]["nguoi_tb"] == 1
    if not judged:
        assert "kappa" not in out["relevance"]
        return
    assert out["faithfulness"]["agreement"] == 1 and out["relevance"]["agreement"] == 0.333
    assert len(out["relevance"]["lech"]) == 2


def test_compare_so_voi_diem_claude_khi_khong_co_giam_khao(tmp_path):
    import json

    from legal_rag import judge_check as J
    rows = [{"qid": q, "kind": "normal", "status": "ok", "found": True} for q in "ab"]
    (tmp_path / "run.json").write_text(json.dumps(rows), encoding="utf-8")
    (tmp_path / "cham_tay.csv").write_text("stt,qid,cau_hoi,faithfulness,relevance\n1,a,x,2,2\n2,b,y,2,1\n", encoding="utf-8")
    (tmp_path / "cham_claude.csv").write_text("stt,qid,faithfulness,relevance\n1,a,2,2\n2,b,2,2\n", encoding="utf-8")
    r = J.compare(tmp_path)["relevance"]
    assert r["agreement"] == .5 and r["lech"] == ["câu 2: người 1, máy 2"]
