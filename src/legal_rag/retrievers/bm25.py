"""BM25 trên điều luật, dùng thư viện bm25s (biến thể Lucene).

    score(q, d) = Σ_{t ∈ q}  IDF(t) · tf(t,d)·(k1+1) / (tf(t,d) + k1·(1 − b + b·|d|/avgdl))
    IDF(t)      = ln(1 + (N − df(t) + 0.5) / (df(t) + 0.5))

k1: mức bão hoà tần suất (k1 nhỏ -> từ lặp lại nhiều lần cũng không cộng thêm bao nhiêu).
b : mức phạt độ dài (b = 0 -> không phạt điều dài; b = 1 -> chuẩn hoá hoàn toàn theo độ dài).
"""

from __future__ import annotations

import re

import bm25s

from legal_rag import data as D
from legal_rag import text as T
from legal_rag.chunking import collapse

CHUNK_OVERFETCH = 20

# Cụm hỏi rập khuôn ở cuối câu, lấy từ các n-gram cuối câu phổ biến nhất của tập TRAIN
# (xem docs/05 E03). Chỉ bỏ phần "như thế nào / ra sao", giữ lại nội dung câu hỏi.
_QUERY_TAIL = re.compile(
    r"\s*(được|bị)?\s*(quy định|thực hiện|hiểu|xử lý)?\s*(như thế nào|thế nào|ra sao)\s*\??\s*$",
    re.IGNORECASE,
)


def strip_query_tail(query: str) -> str:
    stripped = _QUERY_TAIL.sub("", query).strip()
    return stripped or query


class BM25Retriever:
    def __init__(
        self,
        corpus: dict[str, D.Article],
        tokenizer: str = "pyvi",
        k1: float = 1.5,
        b: float = 0.75,
        stopword_df: float | None = None,
        strip_query: bool = False,
        chunks: list | None = None,
        chunk_tag: str = "",
        keep: set[str] | None = None,
        extra: list[tuple[list, str, set[str]]] = (),
    ):
        """chunks: nếu có thì index từng chunk, rồi quy kết quả về điều luật cha (MaxP).

        keep: chỉ index chunk của các điều này. extra: các nhóm (chunks, tag, keep) thêm vào, mỗi nhóm có cache riêng.
        """
        self.tokenize = T.TOKENIZERS[tokenizer]
        self.strip_query = strip_query
        self.chunked = chunks is not None
        if self.chunked:
            docs = {}
            for cs, tag, kept in [(chunks, chunk_tag, keep), *extra]:
                toks = T.tokenize_texts(tokenizer, {c.id: c.text for c in cs}, f"{tokenizer}__{tag}")
                docs |= {c.id: toks[c.id] for c in cs if kept is None or c.article_id in kept}
        else:
            docs = T.tokenize_corpus(tokenizer, corpus)
        self.stopwords = T.stopwords_by_df(docs, stopword_df) if stopword_df else set()
        self.ids = list(docs)
        corpus_tokens = [[t for t in docs[i] if t not in self.stopwords] for i in self.ids]

        self.model = bm25s.BM25(k1=k1, b=b, method="lucene")
        self.model.index(corpus_tokens, show_progress=False)
        self.vocab = self.model.vocab_dict

    def query_tokens(self, query: str) -> list[str]:
        if self.strip_query:
            query = strip_query_tail(query)
        return [t for t in self.tokenize(query) if t not in self.stopwords and t in self.vocab]

    def search_many(self, queries: list[str], k: int) -> list[list[tuple[str, float]]]:
        toks = [self.query_tokens(q) for q in queries]
        nonempty = [i for i, t in enumerate(toks) if t]
        results: list[list[tuple[str, float]]] = [[] for _ in queries]
        if not nonempty:
            return results
        k_articles = k
        # một điều có thể chiếm nhiều chunk đầu bảng, nên lấy dư rồi mới gộp
        k = min(k * CHUNK_OVERFETCH if self.chunked else k, len(self.ids))
        docs, scores = self.model.retrieve(
            [toks[i] for i in nonempty], k=k, show_progress=False, n_threads=0
        )
        for row, i in enumerate(nonempty):
            results[i] = [
                (self.ids[d], float(s)) for d, s in zip(docs[row], scores[row]) if s > 0
            ]
            if self.chunked:
                results[i] = collapse(results[i], k_articles)
        return results

    def search(self, query: str, k: int) -> list[tuple[str, float]]:
        return self.search_many([query], k)[0]

    def explain(self, query: str, article_id: str) -> dict[str, float]:
        """Điểm đóng góp của từng từ trong câu hỏi cho một điều luật (để phân tích lỗi)."""
        idx = self.ids.index(article_id)
        out = {}
        for t in dict.fromkeys(self.query_tokens(query)):
            out[t] = float(self.model.get_scores([t])[idx])
        return out


def _self_check() -> None:  # chạy: python -m legal_rag.retrievers.bm25
    corpus = D.load_corpus()
    r = BM25Retriever(corpus, tokenizer="syllable")
    q = "Người lao động được nghỉ bao nhiêu ngày phép năm?"
    for aid, s in r.search(q, 5):
        print(f"{s:7.2f}  {aid:22}  {corpus[aid].title[:80]}")


if __name__ == "__main__":
    _self_check()
