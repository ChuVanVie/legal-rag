import numpy as np

from legal_rag.retrievers.dense import DenseRetriever


def make(unit_vecs, owners, backend="numpy"):
    """DenseRetriever với embedding giả, không nạp model."""
    r = DenseRetriever.__new__(DenseRetriever)
    order = sorted(range(len(owners)), key=lambda i: owners[i])
    r.unit_emb = np.asarray(unit_vecs, dtype=np.float32)[order]
    unit_owner = [owners[i] for i in order]
    r.ids = sorted(set(owners))
    r.starts = np.flatnonzero([True] + [a != b for a, b in zip(unit_owner, unit_owner[1:])])
    r.n_units = len(owners)
    r.backend = backend
    r.encode_queries = lambda qs: np.asarray([[1.0, 0.0]] * len(qs), dtype=np.float32)
    if backend == "faiss":
        import faiss

        r.index = faiss.IndexFlatIP(2)
        r.index.add(r.unit_emb)
    return r


# A có 1 unit điểm 0.5; B có 2 unit (0.1 và 0.9) -> MaxP cho B = 0.9; C = 0.7
VECS = [[0.5, 0.8], [0.1, 0.9], [0.7, 0.7], [0.9, 0.1]]
OWNERS = ["A", "B", "C", "B"]


def test_maxp_lay_diem_cao_nhat_cua_dieu_luat():
    res = make(VECS, OWNERS).search("q", 3)
    assert [a for a, _ in res] == ["B", "C", "A"]
    assert res[0][1] == np.float32(0.9)


def test_faiss_giong_numpy():
    a = make(VECS, OWNERS).search("q", 3)
    b = make(VECS, OWNERS, backend="faiss").search("q", 3)
    assert [x for x, _ in a] == [x for x, _ in b]
    assert np.allclose([s for _, s in a], [s for _, s in b])
