import json

import numpy as np
from qdrant_client import QdrantClient

from legal_rag.chunking import chunk_corpus
from legal_rag.data import Article
from legal_rag.retrievers import dense as DN
from legal_rag.retrievers import qdrant as Q


def test_cung_ket_qua_voi_numpy_va_nap_lai_khi_do_dang(tmp_path, monkeypatch):
    """Điều x+1 có nhiều chunk đứng đầu, nên phải lấy thêm mới đủ k điều."""
    corpus = {f"x+{i}": Article(f"x+{i}", "x", str(i), f"Điều {i}.", "\n".join(f"{j}. Khoản {j}." for j in range(1, n + 1)))
              for i, n in [(1, 40), (2, 3), (3, 1)]}
    chunks = chunk_corpus(corpus, strategy="khoan")
    rng = np.random.default_rng(0)
    emb = rng.normal(size=(len(chunks), 8)).astype(np.float32)
    emb[[c.article_id == "x+1" for c in chunks], 0] += 20
    emb /= np.linalg.norm(emb, axis=1, keepdims=True)

    class Fake:
        def encode(self, texts, **kw):
            return np.eye(8, dtype=np.float32)[[0] * len(texts)]

    for mod in (DN, Q):
        monkeypatch.setattr(mod, "EMB_DIR", tmp_path)
        monkeypatch.setattr(mod, "load_model", lambda *a: Fake())
    (tmp_path / "m").mkdir()
    np.save(tmp_path / "m" / "chunks_t_512.npy", emb)
    (tmp_path / "m" / "chunks_t_512.ids.json").write_text(json.dumps([c.article_id for c in chunks]))

    qc = QdrantClient(":memory:")
    name = Q.upload(qc, "m", "t")
    qc.delete(name, [0, 1])  # giả lập lần nạp trước bị ngắt
    Q.upload(qc, "m", "t")
    assert qc.count(name).count == len(chunks)

    want = DN.DenseRetriever(corpus, "m", chunk_tag="t").search("q", 3)
    got = Q.QdrantRetriever(corpus, "m", "t", qc=qc).search("q", 3)
    assert [d for d, _ in got] == [d for d, _ in want] and len(got) == 3
    assert np.allclose([s for _, s in got], [s for _, s in want], atol=1e-6)
