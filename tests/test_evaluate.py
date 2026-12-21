import math

import pytest

from legal_rag.evaluate import evaluate, ndcg_at_k, randomization_test, recall_at_k, rr_at_k

# Ví dụ tính tay trong docs/03-danh-gia.md mục A2
RANKED = ["D3", "D7", "D1", "D9", "D2"]
RELS = {"D7": 1}


def test_vi_du_tinh_tay():
    assert recall_at_k(RANKED, RELS, 1) == 0
    assert recall_at_k(RANKED, RELS, 3) == 1
    assert rr_at_k(RANKED, RELS, 10) == 0.5
    assert ndcg_at_k(RANKED, RELS, 5) == pytest.approx(1 / math.log2(3))  # 0.631


def test_nhieu_dap_an():
    rels = {"A": 1, "B": 1}
    assert recall_at_k(["A", "X", "B"], rels, 2) == 0.5
    assert recall_at_k(["A", "X", "B"], rels, 3) == 1.0
    # thứ tự lý tưởng [A, B]; thực tế A ở 1, B ở 3
    expected = (1 + 1 / math.log2(4)) / (1 + 1 / math.log2(3))
    assert ndcg_at_k(["A", "X", "B"], rels, 10) == pytest.approx(expected)


def test_ngoai_top_k_la_0():
    assert rr_at_k(RANKED, RELS, 1) == 0
    assert ndcg_at_k(RANKED, RELS, 1) == 0


def test_cau_hoi_thieu_trong_run_bi_tinh_0():
    qrels = {"q1": {"D7": 1}, "q2": {"D1": 1}}
    run = {"q1": ["D7"]}
    assert evaluate(run, qrels, ["recall@1"])["recall@1"] == 0.5


def test_randomization_test():
    same = {str(i): float(i % 2) for i in range(50)}
    assert randomization_test(same, same) == 1.0
    better = {q: 1.0 for q in same}
    assert randomization_test(better, same) < 0.01
