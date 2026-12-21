"""Metric cho retrieval, tự viết (xem docs/03-danh-gia.md, phần A).

Quy ước dữ liệu:
    run   = {query_id: [doc_id, ...]}           đã xếp hạng, tốt nhất đứng đầu
    qrels = {query_id: {doc_id: relevance}}     relevance > 0 là đúng

Mọi metric tính trên từng câu hỏi rồi lấy trung bình. Câu hỏi có trong qrels nhưng
không có trong run thì được tính 0 điểm (không bỏ qua).
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

Run = dict[str, list[str]]
Qrels = dict[str, dict[str, int]]

DEFAULT_METRICS = ("recall@1", "recall@5", "recall@10", "recall@50", "recall@100", "mrr@10", "ndcg@10")


def _relevant(rels: dict[str, int]) -> set[str]:
    return {d for d, r in rels.items() if r > 0}


def recall_at_k(ranked: Sequence[str], rels: dict[str, int], k: int) -> float:
    """|R ∩ top_k| / |R|"""
    relevant = _relevant(rels)
    if not relevant:
        return 0.0
    return len(relevant.intersection(ranked[:k])) / len(relevant)


def rr_at_k(ranked: Sequence[str], rels: dict[str, int], k: int) -> float:
    """1 / vị trí của kết quả đúng đầu tiên trong top k, hoặc 0."""
    relevant = _relevant(rels)
    for i, d in enumerate(ranked[:k], start=1):
        if d in relevant:
            return 1.0 / i
    return 0.0


def ndcg_at_k(ranked: Sequence[str], rels: dict[str, int], k: int) -> float:
    """DCG = Σ rel_i / log2(i+1); chuẩn hoá bằng DCG của thứ tự lý tưởng."""
    dcg = sum(rels.get(d, 0) / math.log2(i + 1) for i, d in enumerate(ranked[:k], start=1))
    ideal = sorted((r for r in rels.values() if r > 0), reverse=True)[:k]
    idcg = sum(r / math.log2(i + 1) for i, r in enumerate(ideal, start=1))
    return dcg / idcg if idcg > 0 else 0.0


_FUNCS = {"recall": recall_at_k, "mrr": rr_at_k, "ndcg": ndcg_at_k}


def _parse(metric: str) -> tuple[str, int]:
    name, _, k = metric.partition("@")
    if name not in _FUNCS or not k.isdigit():
        raise ValueError(f"metric không hợp lệ: {metric!r} (dạng 'recall@5', 'mrr@10', 'ndcg@10')")
    return name, int(k)


def per_query(run: Run, qrels: Qrels, metric: str) -> dict[str, float]:
    """Điểm của từng câu hỏi trong qrels."""
    name, k = _parse(metric)
    f = _FUNCS[name]
    return {q: f(run.get(q, []), rels, k) for q, rels in qrels.items()}


def evaluate(run: Run, qrels: Qrels, metrics: Sequence[str] = DEFAULT_METRICS) -> dict[str, float]:
    """Trung bình mỗi metric trên mọi câu hỏi trong qrels."""
    out = {}
    for m in metrics:
        scores = per_query(run, qrels, m)
        out[m] = sum(scores.values()) / len(scores) if scores else 0.0
    return out


def randomization_test(
    a: dict[str, float], b: dict[str, float], n: int = 10_000, seed: int = 42
) -> float:
    """Paired randomization test hai phía cho chênh lệch trung bình (a - b).

    Ý tưởng: nếu A và B thật ra như nhau, thì việc đổi chỗ điểm A/B của một câu hỏi
    bất kỳ không làm thay đổi gì. Ta đổi chỗ ngẫu nhiên n lần và đếm xem bao nhiêu lần
    chênh lệch ngẫu nhiên lớn bằng chênh lệch thật. Tỷ lệ đó chính là p-value.
    """
    qs = sorted(a.keys() & b.keys())
    diffs = [a[q] - b[q] for q in qs]
    observed = abs(sum(diffs))
    rng = random.Random(seed)
    hits = 0
    for _ in range(n):
        s = sum(d if rng.random() < 0.5 else -d for d in diffs)
        if abs(s) >= observed - 1e-12:
            hits += 1
    return (hits + 1) / (n + 1)
