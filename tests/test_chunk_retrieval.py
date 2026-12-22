import numpy as np

from legal_rag import text as T
from legal_rag.chunking import chunk_corpus, chunk_tag
from legal_rag.data import Article
from legal_rag.retrievers import dense as DN
from legal_rag.retrievers.bm25 import BM25Retriever

CORPUS = {
    "x+1": Article("x+1", "x", "1", "Điều 1. Xe máy", "1. Phạt vượt đèn đỏ.\n2. Phạt không đội mũ."),
    "x+2": Article("x+2", "x", "2", "Điều 2. Nghỉ phép", "1. Nghỉ mười hai ngày.\n2. Nghỉ thêm ngày thâm niên."),
}


def test_bm25_chunk_quy_ve_dieu(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "TOKENS_DIR", tmp_path)
    ch = chunk_corpus(CORPUS, strategy="khoan")
    assert len(ch) == 4
    r = BM25Retriever(CORPUS, tokenizer="syllable", chunks=ch, chunk_tag="t")
    res = r.search("nghỉ phép thâm niên", 5)
    assert [a for a, _ in res] == ["x+2"]  # hai chunk cùng khớp, chỉ còn một điều


def test_dense_chunk_giu_dung_dieu_cha(tmp_path, monkeypatch):
    monkeypatch.setattr(DN, "EMB_DIR", tmp_path)

    class Fake:
        def encode(self, texts, **kw):
            return np.array([[1.0, 0.0] if "mũ" in t else [0.0, 1.0] for t in texts], dtype=np.float32)

    monkeypatch.setattr(DN, "load_model", lambda *a: Fake())
    ch = chunk_corpus(CORPUS, strategy="khoan")
    DN.build_chunk_embeddings("m", ch, "t")
    r = DN.DenseRetriever(CORPUS, "m", chunk_tag="t")
    assert r.n_units == 4 and r.ids == ["x+1", "x+2"]
    assert r.search("mũ", 2) == [("x+1", 1.0), ("x+2", 0.0)]


def test_tag_doi_khi_noi_dung_doi():
    a = chunk_corpus(CORPUS, strategy="khoan", header="title")
    b = chunk_corpus(CORPUS, strategy="khoan", header="none")
    assert chunk_tag(a, "s", "h") != chunk_tag(b, "s", "h") == chunk_tag(b, "s", "h")
