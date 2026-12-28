"""Dense retrieval với vector nằm trong Qdrant thay vì trong RAM của app (giai đoạn 7).

Vector vẫn được embed một lần bằng dense.py và lưu ra .npy; `upload` chép chúng vào Qdrant.
Mỗi điểm là một chunk, payload chỉ có id điều luật. Điểm của điều luật = chunk cao nhất, giống DenseRetriever.

Địa chỉ server lấy từ biến môi trường QDRANT_URL.
"""

from __future__ import annotations

import json
import os
import time

import numpy as np
from qdrant_client import QdrantClient
from qdrant_client import models as M

from legal_rag import data as D
from legal_rag.retrievers.dense import EMB_DIR, _slug, load_model, prefixes

OVERFETCH = 4  # một điều có thể chiếm nhiều chunk đầu bảng: lấy dư rồi gộp, thiếu thì lấy gấp đôi


def client(url: str | None = None) -> QdrantClient:
    return QdrantClient(url=url or os.environ["QDRANT_URL"], timeout=120)


def collection_name(model_name: str, chunk_tag: str, max_len: int) -> str:
    return f"{_slug(model_name)}__{chunk_tag}_{max_len}"


def upload(qc: QdrantClient, model_name: str, chunk_tag: str, max_len: int = 512) -> str:
    """Chép embedding vào Qdrant. Đã đủ số điểm thì thôi; lần trước bị ngắt dở thì làm lại từ đầu."""
    f = EMB_DIR / _slug(model_name) / f"chunks_{chunk_tag}_{max_len}.npy"
    emb = np.load(f, mmap_mode="r")
    owners = json.loads(f.with_suffix(".ids.json").read_text(encoding="utf-8"))
    name = collection_name(model_name, chunk_tag, max_len)
    if qc.collection_exists(name):
        if qc.count(name, exact=True).count == len(emb):
            return name
        qc.delete_collection(name)
    # vector đã chuẩn hoá nên tích vô hướng = cosine
    qc.create_collection(name, vectors_config=M.VectorParams(size=emb.shape[1], distance=M.Distance.DOT))
    step = 1000
    for i in range(0, len(emb), step):
        qc.upsert(name, M.Batch(ids=list(range(i, min(i + step, len(emb)))), vectors=emb[i:i + step].tolist(),
                                payloads=[{"article_id": o} for o in owners[i:i + step]]), wait=i + step >= len(emb))
    return name


def wait_indexed(qc: QdrantClient, name: str, timeout: float = 600) -> None:
    """Chờ Qdrant dựng xong chỉ mục HNSW (chạy nền sau khi nạp)."""
    t0 = time.time()
    while qc.get_collection(name).status != M.CollectionStatus.GREEN:
        if time.time() - t0 > timeout:
            raise TimeoutError(f"Qdrant chưa dựng xong chỉ mục {name}")
        time.sleep(1)


class QdrantRetriever:
    def __init__(self, corpus: dict[str, D.Article], model_name: str, chunk_tag: str, max_len: int = 512,
                 exact: bool = True, qc: QdrantClient | None = None, keep: set[str] | None = None, extra=None):
        """exact=True: vét cạn, cùng kết quả với DenseRetriever. False: HNSW, gần đúng.

        keep: chỉ trả về các điều này. extra: DenseRetriever của luật thêm sau, ít nên để trong RAM.
        """
        self.qc = qc or client()
        self.name = collection_name(model_name, chunk_tag, max_len)
        if not self.qc.collection_exists(self.name):
            raise FileNotFoundError(f"Qdrant chưa có {self.name}: chạy python -m legal_rag.setup")
        self.n_units = self.qc.count(self.name, exact=True).count
        self.keep, self.extra = corpus.keys() if keep is None else keep, extra
        self.params = M.SearchParams(exact=exact)
        self.q_prefix, _ = prefixes(model_name)
        self.model = extra.model if extra else load_model(model_name, max_len)

    def _one(self, vector: np.ndarray, k: int) -> list[tuple[str, float]]:
        limit = k * OVERFETCH
        while True:
            points = self.qc.query_points(self.name, query=vector.tolist(), limit=limit, with_payload=True,
                                          search_params=self.params).points
            best: dict[str, float] = {}
            for p in points:  # đã xếp giảm dần, nên lần đầu gặp là điểm cao nhất
                if (aid := p.payload["article_id"]) in self.keep:
                    best.setdefault(aid, p.score)
            if len(best) >= k or len(points) < limit:
                return list(best.items())[:k]
            limit *= 2

    def search_many(self, queries: list[str], k: int) -> list[list[tuple[str, float]]]:
        emb = self.model.encode([self.q_prefix + q for q in queries], batch_size=64,
                                normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
        out = [self._one(v, k) for v in emb]
        if self.extra:  # hai bên không có điều nào chung
            out = [sorted(a + b, key=lambda x: -x[1])[:k] for a, b in zip(out, self.extra.search_vectors(emb, k))]
        return out

    def search(self, query: str, k: int) -> list[tuple[str, float]]:
        return self.search_many([query], k)[0]
