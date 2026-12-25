import numpy as np
import torch

from legal_rag import finetune as F
from legal_rag.retrievers.dense import prefixes


def row(q, gold, art, hard):
    return {"qid": q, "query": q, "gold": gold, "article": art, "pos": art, "neg": [{"article": hard, "text": hard}]}


def test_chia_khong_chung_dieu_luat():
    qrels = {f"q{i}": {f"a{i // 2}": 1} for i in range(100)}  # cứ hai câu chung một điều
    learn, val = F.split_train(qrels)
    assert len(val) in (15, 16) and set(learn) | set(val) == set(qrels) and not set(learn) & set(val)
    assert not {a for q in learn for a in qrels[q]} & {a for q in val for a in qrels[q]}
    assert F.split_train(qrels) == (learn, val)


def test_khong_coi_dieu_dung_la_sai():
    # q1 và q2 cùng đáp án A; q3 có hai đáp án A, C; đoạn sai khó của q1 là C
    rows = [row("q1", ["A"], "A", "C"), row("q2", ["A"], "A", "X"), row("q3", ["C", "A"], "C", "Y")]
    batch = [x | {"hard": x["neg"][0]} for x in rows]
    m = F.allowed(batch)
    assert m.tolist() == [[True, False, True, True, True, True],
                          [False, True, True, True, True, True],
                          [False, False, True, False, True, True]]


def test_loss_bo_o_bi_che():
    q = torch.eye(2)
    p = torch.tensor([[1.0, 0], [1.0, 0], [0, 1.0], [0, 1.0]])
    every = torch.ones(2, 4, dtype=torch.bool)
    masked = every.clone()
    masked[0, 1] = False
    assert F.loss_fn(q, p, masked) < F.loss_fn(q, p, every)


def test_lo_co_dinh_theo_luot():
    rows = [row(f"q{i}", [f"a{i}"], f"a{i}", f"b{i}") for i in range(70)] + [row("z", ["z"], "z", "z") | {"neg": []}]
    a, b = F.make_batches(rows, 1), F.make_batches(rows, 2)
    assert [len(x) for x in a] == [32, 32] and a == F.make_batches(rows, 1) and a != b


def test_tien_to_va_do_trung():
    assert prefixes("local/e5-small-ft-ep2") == prefixes(F.BASE) == ("query: ", "passage: ")
    assert F.jaccard(F.body("Thông tư 1\nphạt tiền một triệu"), F.body("Thông tư 2\nphạt tiền một triệu")) == 1
    assert np.isclose(F.jaccard("a b", "b c"), 1 / 3)
