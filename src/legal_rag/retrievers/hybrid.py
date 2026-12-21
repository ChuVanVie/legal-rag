"""Hybrid: gộp kết quả của nhiều retriever (giai đoạn 3).

Hai cách gộp:
    rrf       Reciprocal Rank Fusion: score(d) = Σ_r 1 / (k_rrf + rank_r(d)).
              Chỉ dùng thứ hạng, không quan tâm thang điểm của từng retriever.
    weighted  Chuẩn hoá điểm từng retriever về [0, 1] (min-max trên danh sách ứng viên
              của câu hỏi đó), rồi cộng có trọng số. Điều luật không có trong danh sách
              của một retriever được tính 0 điểm từ retriever đó.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

Ranked = list[tuple[str, float]]


def rrf(lists: Sequence[Ranked], k_rrf: int = 60) -> Ranked:
    score: dict[str, float] = defaultdict(float)
    for ranked in lists:
        for rank, (doc, _) in enumerate(ranked, start=1):
            score[doc] += 1.0 / (k_rrf + rank)
    return sorted(score.items(), key=lambda x: (-x[1], x[0]))


def weighted(lists: Sequence[Ranked], weights: Sequence[float]) -> Ranked:
    if len(weights) != len(lists):
        raise ValueError("số trọng số phải bằng số retriever")
    score: dict[str, float] = defaultdict(float)
    for ranked, w in zip(lists, weights):
        if not ranked:
            continue
        vals = [s for _, s in ranked]
        lo, hi = min(vals), max(vals)
        for doc, s in ranked:
            score[doc] += w * ((s - lo) / (hi - lo) if hi > lo else 1.0)
    return sorted(score.items(), key=lambda x: (-x[1], x[0]))


class HybridRetriever:
    def __init__(self, components: list, method: str = "rrf", depth: int = 100,
                 k_rrf: int = 60, weights: Sequence[float] | None = None):
        self.components = components
        self.method = method
        self.depth = depth  # số ứng viên lấy từ mỗi retriever trước khi gộp
        self.k_rrf = k_rrf
        self.weights = list(weights) if weights else [1.0] * len(components)

    def _fuse(self, lists: Sequence[Ranked]) -> Ranked:
        if self.method == "rrf":
            return rrf(lists, self.k_rrf)
        if self.method == "weighted":
            return weighted(lists, self.weights)
        raise ValueError(self.method)

    def search_many(self, queries: list[str], k: int) -> list[Ranked]:
        per_comp = [c.search_many(queries, self.depth) for c in self.components]
        return [self._fuse([pc[i] for pc in per_comp])[:k] for i in range(len(queries))]

    def search(self, query: str, k: int) -> Ranked:
        return self.search_many([query], k)[0]
