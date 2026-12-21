"""Dò cách gộp hybrid trên tập TRAIN, rồi xem lại các cấu hình tốt nhất trên dev.

    uv run python -m legal_rag.sweep_hybrid experiments/configs/E22.yaml --id S30

Vì sao train: k1, b của BM25 đã được dò trên dev (E04). Nếu dò tiếp trọng số hybrid trên dev,
con số dev sẽ ngày càng "lạc quan" hơn thực tế. Train có 1.926 câu chưa dùng cho việc gì,
không chung câu hỏi hay điều luật đáp án với dev/test (02-du-lieu.md mục 5).

Mỗi retriever thành phần chỉ chạy một lần cho mỗi split (top DEPTH, có điểm). Mọi cách gộp
sau đó chỉ là tính toán trên các danh sách đã có, nên cả lưới chạy trong vài phút.
Kết quả: experiments/runs/<ngày>_<id>_train/sweep.csv
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt

from legal_rag import data as D
from legal_rag import evaluate as E
from legal_rag.experiment import RUNS_DIR, _build, load_config
from legal_rag.retrievers.hybrid import rrf, weighted

DEPTH = 100
W_BM25 = [round(0.1 * i, 1) for i in range(11)]  # trọng số của BM25, dense nhận 1 - w
K_RRF = [1, 5, 10, 20, 40, 60, 100]
W_RRF = [0.3, 0.4, 0.5, 0.6, 0.7]
DEPTHS = [20, 50, 100]


def component_lists(cfg, split: str):
    corpus = D.load_corpus(drop_aliases=cfg.drop_aliases)
    queries = D.load_queries(split)
    qids = list(queries)
    lists = []
    for c in cfg.retriever.components:
        r = _build(c, corpus)
        res = r.search_many([queries[q] for q in qids], DEPTH)
        lists.append(res)
    return qids, lists


def grid():
    for depth in DEPTHS:
        for norm in ("minmax", "zscore"):
            for w in W_BM25:
                yield {"method": "weighted", "norm": norm, "depth": depth, "w_bm25": w, "k_rrf": ""}
        for k in K_RRF:
            for w in W_RRF:
                yield {"method": "rrf", "norm": "", "depth": depth, "w_bm25": w, "k_rrf": k}


def fuse(params: dict, lists_q: list) -> list[str]:
    d = params["depth"]
    cut = [lst[:d] for lst in lists_q]
    ws = [params["w_bm25"], round(1 - params["w_bm25"], 1)]
    if params["method"] == "rrf":
        out = rrf(cut, params["k_rrf"], ws)
    else:
        out = weighted(cut, ws, params["norm"])
    return [doc for doc, _ in out[:100]]


def score_all(qids, lists, qrels) -> list[dict]:
    rows = []
    for params in grid():
        run = {q: fuse(params, [lst[i] for lst in lists]) for i, q in enumerate(qids)}
        m = E.evaluate(run, qrels)
        rows.append(params | {k: round(v, 4) for k, v in m.items()})
    return rows


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("config", help="config hybrid có đúng 2 thành phần: BM25 trước, dense sau")
    p.add_argument("--id", required=True)
    p.add_argument("--top", type=int, default=10, help="số cấu hình tốt nhất (theo train) đem xem trên dev")
    args = p.parse_args()

    cfg = load_config(args.config)
    assert cfg.retriever.type == "hybrid" and [c.type for c in cfg.retriever.components] == ["bm25", "dense"]

    by_split = {}
    for split in ("train", "dev"):
        qids, lists = component_lists(cfg, split)
        by_split[split] = score_all(qids, lists, D.load_qrels(split))
        print(f"xong {split}: {len(by_split[split])} cấu hình", flush=True)

    key = lambda r: (r["recall@5"], r["mrr@10"])  # noqa: E731
    metric_keys = [k for k in by_split["train"][0] if "@" in k]
    rows = [t | {f"dev_{k}": d[k] for k in metric_keys} for t, d in zip(by_split["train"], by_split["dev"])]
    out_dir = RUNS_DIR / f"{dt.date.today():%Y-%m-%d}_{args.id}_train"
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "sweep.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    print(f"\nTop {args.top} theo TRAIN (R@5, rồi MRR@10), kèm số dev:")
    hdr = f"{'method':8} {'norm':6} {'depth':>5} {'w_bm25':>6} {'k':>4} | {'tr R@5':>6} {'tr MRR':>6} | {'dev R@5':>7} {'dev MRR':>7}"
    print(hdr)
    for r in sorted(rows, key=key, reverse=True)[: args.top]:
        print(f"{r['method']:8} {r['norm']:6} {r['depth']:>5} {r['w_bm25']:>6} {r['k_rrf']!s:>4} | "
              f"{r['recall@5']:>6.3f} {r['mrr@10']:>6.3f} | {r['dev_recall@5']:>7.3f} {r['dev_mrr@10']:>7.3f}")
    print("->", out_dir / "sweep.csv")


if __name__ == "__main__":
    main()
