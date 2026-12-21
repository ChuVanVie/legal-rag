"""Hybrid: gộp kết quả của nhiều retriever (giai đoạn 3).

Hai cách gộp:
    rrf       Reciprocal Rank Fusion: score(d) = Σ_r 1 / (k_rrf + rank_r(d)).
              Chỉ dùng thứ hạng, không quan tâm thang điểm của từng retriever.
    weighted  Chuẩn hoá điểm từng retriever (trên danh sách ứng viên của câu hỏi đó),
              rồi cộng có trọng số. Hai cách chuẩn hoá:
                minmax  (s - min) / (max - min), về [0, 1]
                zscore  (s - mean) / std
              Điều luật không có trong danh sách của một retriever được tính bằng điểm
              thấp nhất sau chuẩn hoá của danh sách đó (0 với minmax).
    Ngoài ra rrf cũng nhận trọng số: score(d) = Σ_r w_r / (k_rrf + rank_r(d)).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

Ranked = list[tuple[str, float]]


def rrf(lists: Sequence[Ranked], k_rrf: int = 60, weights: Sequence[float] | None = None) -> Ranked:
    weights = weights or [1.0] * len(lists)
    score: dict[str, float] = defaultdict(float)
    for ranked, w in zip(lists, weights):
        for rank, (doc, _) in enumerate(ranked, start=1):
            score[doc] += w / (k_rrf + rank)
    return sorted(score.items(), key=lambda x: (-x[1], x[0]))


def _normalize(vals: list[float], norm: str) -> tuple[list[float], float]:
    """Trả về (điểm đã chuẩn hoá, điểm dành cho điều luật vắng mặt)."""
    if norm == "minmax":
        lo, hi = min(vals), max(vals)
        return [(v - lo) / (hi - lo) if hi > lo else 1.0 for v in vals], 0.0
    if norm == "zscore":
        n = len(vals)
        mean = sum(vals) / n
        std = (sum((v - mean) ** 2 for v in vals) / n) ** 0.5
        z = [(v - mean) / std if std > 0 else 0.0 for v in vals]
        return z, min(z)
    raise ValueError(norm)


def weighted(lists: Sequence[Ranked], weights: Sequence[float], norm: str = "minmax") -> Ranked:
    if len(weights) != len(lists):
        raise ValueError("số trọng số phải bằng số retriever")
    normed = []
    for ranked in lists:
        if ranked:
            z, floor = _normalize([s for _, s in ranked], norm)
            normed.append(({d: v for (d, _), v in zip(ranked, z)}, floor))
        else:
            normed.append(({}, 0.0))
    docs = {d for m, _ in normed for d in m}
    score = {d: sum(w * m.get(d, floor) for (m, floor), w in zip(normed, weights)) for d in docs}
    return sorted(score.items(), key=lambda x: (-x[1], x[0]))


class HybridRetriever:
    def __init__(self, components: list, method: str = "rrf", depth: int = 100,
                 k_rrf: int = 60, weights: Sequence[float] | None = None, norm: str = "minmax"):
        self.components = components
        self.method = method
        self.depth = depth  # số ứng viên lấy từ mỗi retriever trước khi gộp
        self.k_rrf = k_rrf
        self.weights = list(weights) if weights else [1.0] * len(components)
        self.norm = norm

    def _fuse(self, lists: Sequence[Ranked]) -> Ranked:
        if self.method == "rrf":
            return rrf(lists, self.k_rrf, self.weights)
        if self.method == "weighted":
            return weighted(lists, self.weights, self.norm)
        raise ValueError(self.method)

    def search_many(self, queries: list[str], k: int) -> list[Ranked]:
        per_comp = [c.search_many(queries, self.depth) for c in self.components]
        return [self._fuse([pc[i] for pc in per_comp])[:k] for i in range(len(queries))]

    def search(self, query: str, k: int) -> Ranked:
        return self.search_many([query], k)[0]
