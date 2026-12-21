"""Dò tham số k1, b của BM25 trên tập dev (không bao giờ trên test).

    uv run python -m legal_rag.sweep experiments/configs/E01.yaml --id E04

Lưu bảng kết quả ở experiments/runs/<ngày>_<id>_dev/sweep.csv. Token của corpus đã có
cache, nên mỗi cấu hình chỉ mất vài giây để xây lại chỉ mục.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import itertools

from legal_rag import data as D
from legal_rag import evaluate as E
from legal_rag.experiment import RUNS_DIR, TOP_K, build_retriever, load_config

K1 = (0.4, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0)
B = (0.3, 0.5, 0.6, 0.75, 0.9, 1.0)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("config")
    p.add_argument("--id", required=True)
    args = p.parse_args()

    base = load_config(args.config)
    corpus = D.load_corpus(drop_aliases=base.drop_aliases)
    queries, qrels = D.load_queries("dev"), D.load_qrels("dev")
    qids = list(queries)

    rows = []
    for k1, b in itertools.product(K1, B):
        cfg = base.model_copy(deep=True)
        cfg.retriever.k1, cfg.retriever.b = k1, b
        r = build_retriever(cfg, corpus)
        res = r.search_many([queries[q] for q in qids], TOP_K)
        m = E.evaluate({q: [d for d, _ in x] for q, x in zip(qids, res)}, qrels)
        rows.append({"k1": k1, "b": b, **{k: round(v, 4) for k, v in m.items()}})
        print(f"k1={k1:<4} b={b:<4} R@5={m['recall@5']:.4f} MRR@10={m['mrr@10']:.4f}", flush=True)

    d = RUNS_DIR / f"{dt.date.today():%Y-%m-%d}_{args.id}_dev"
    d.mkdir(parents=True, exist_ok=True)
    with (d / "sweep.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    best = max(rows, key=lambda r: (r["recall@5"], r["mrr@10"]))
    print("tốt nhất:", best, "->", d / "sweep.csv")


if __name__ == "__main__":
    main()
