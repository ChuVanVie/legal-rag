import pytest

from legal_rag import rerank as R
from legal_rag.data import Article


class FakeBase:
    def __init__(self, ranked):
        self.ranked = ranked

    def search_many(self, queries, k):
        return [self.ranked[:k] for _ in queries]

    def search(self, query, k):
        return self.ranked[:k]


CORPUS = {a: Article(a, "d", a, f"tiêu đề {a}", "nội dung") for a in "ABCDE"}
# A dài: 3 cửa sổ 4 âm tiết (chồng lấn 1); "phạt" chỉ nằm ở cửa sổ cuối
CORPUS["A"] = Article("A", "d", "A", "tiêu đề A", "một hai ba bốn năm sáu bảy tám chín phạt")
BASE = [("A", 5.0), ("B", 4.0), ("C", 3.0), ("D", 2.0), ("E", 1.0)]
CE = {"A": 0.1, "B": 0.9, "C": 0.5}  # điểm cross-encoder giả


@pytest.fixture
def rr(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "RERANK_DIR", tmp_path)
    r = R.RerankRetriever(FakeBase(BASE), CORPUS, "fake/model", depth=3)
    r.calls = 0

    def fake_score(pairs):
        r.calls += len(pairs)
        out = []
        for _, text in pairs:
            if text.startswith("tiêu đề A\n") and "một" not in text:
                out.append(0.95 if "phạt" in text else 0.0)  # cửa sổ của A
            else:
                out.append(CE[text.split("\n")[0][-1]])
        return out

    r._score = fake_score
    return r


def test_xep_lai_top_depth_giu_phan_duoi(rr):
    out = rr.search_many(["q"], 5)[0]
    assert [d for d, _ in out] == ["B", "C", "A", "D", "E"]


def test_cache_khong_cham_lai(rr):
    rr.search_many(["q"], 5)
    rr.search_many(["q"], 5)
    assert rr.calls == 3
    # cache được ghi ra đĩa và đọc lại được
    again = R.ScoreCache(rr.cache.path)
    assert again.scores[R.pair_key("q", "B")] == pytest.approx(0.9)


def test_search_luon_cham_that(rr):
    rr.search_many(["q"], 5)
    assert [d for d, _ in rr.search("q", 2)] == ["B", "C"]
    assert rr.calls == 6


def test_cache_only_bao_loi(rr):
    rr.cache_only = True
    with pytest.raises(RuntimeError):
        rr.search_many(["câu khác"], 5)


def test_windows_maxp(rr):
    rr.mode, rr.win_words, rr.win_overlap = "windows", 4, 1
    units = rr.units("A")
    assert [k for k, _ in units] == ["A", "A#w0", "A#w1", "A#w2"]
    # cửa sổ cuối chứa "phạt" được 0.95 -> A vượt B (0.9)
    assert [d for d, _ in rr.search_many(["q"], 3)[0]] == ["A", "B", "C"]
    assert [d for d, _ in rr.search("q", 3)] == ["A", "B", "C"]
    # điều ngắn chỉ có một đoạn, dùng chung khoá với truncate
    assert [k for k, _ in rr.units("B")] == ["B"]
