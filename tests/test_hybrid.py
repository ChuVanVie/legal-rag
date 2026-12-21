import pytest

from legal_rag.retrievers.hybrid import HybridRetriever, rrf, weighted

BM25 = [("A", 12.0), ("B", 10.0), ("C", 3.0)]
DENSE = [("C", 0.91), ("A", 0.90), ("D", 0.50)]


def test_rrf_tinh_tay():
    out = dict(rrf([BM25, DENSE], k_rrf=60))
    assert out["A"] == pytest.approx(1 / 61 + 1 / 62)
    assert out["C"] == pytest.approx(1 / 63 + 1 / 61)
    assert out["D"] == pytest.approx(1 / 63)
    # A (hạng 1 + 2) đứng trên C (hạng 3 + 1)
    assert [d for d, _ in rrf([BM25, DENSE])][:2] == ["A", "C"]


def test_rrf_khong_quan_tam_thang_diem():
    scaled = [(d, s * 1000) for d, s in BM25]
    assert rrf([BM25, DENSE]) == rrf([scaled, DENSE])


def test_weighted_minmax():
    out = dict(weighted([BM25, DENSE], [0.5, 0.5]))
    # BM25: A=1, B=7/9, C=0 ; dense: C=1, A=0.4/0.41, D=0
    assert out["A"] == pytest.approx(0.5 * 1 + 0.5 * (0.40 / 0.41))
    assert out["B"] == pytest.approx(0.5 * 7 / 9)
    assert out["D"] == pytest.approx(0.0)


class Fake:
    def __init__(self, ranked):
        self.ranked = ranked

    def search_many(self, queries, k):
        return [self.ranked[:k] for _ in queries]


def test_hybrid_retriever():
    h = HybridRetriever([Fake(BM25), Fake(DENSE)], method="rrf")
    assert [d for d, _ in h.search("q", 2)] == ["A", "C"]


def test_rrf_co_trong_so():
    out = dict(rrf([BM25, DENSE], k_rrf=60, weights=[2.0, 1.0]))
    assert out["A"] == pytest.approx(2 / 61 + 1 / 62)
    assert out["D"] == pytest.approx(1 / 63)


def test_weighted_zscore():
    out = dict(weighted([BM25, DENSE], [1.0, 0.0], norm="zscore"))
    vals = [12.0, 10.0, 3.0]
    mean = sum(vals) / 3
    std = (sum((v - mean) ** 2 for v in vals) / 3) ** 0.5
    assert out["A"] == pytest.approx((12 - mean) / std)
    # D vắng mặt ở BM25: nhận điểm thấp nhất của danh sách BM25 (điểm của C)
    assert out["D"] == pytest.approx((3 - mean) / std)
