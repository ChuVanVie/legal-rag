"""Chạy một thí nghiệm retrieval và lưu kết quả (docs/03-danh-gia.md mục A4).

    uv run python -m legal_rag.experiment experiments/configs/E01.yaml            # dev
    uv run python -m legal_rag.experiment experiments/configs/E01.yaml --split test

Kết quả ở experiments/runs/<ngày>_<id>_<split>/:
    config.yaml   cấu hình + phiên bản dữ liệu
    run.json      top 100 cho từng câu hỏi (không commit, để phân tích lại)
    metrics.json  metric, độ trễ, so sánh với thí nghiệm tham chiếu
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
import time
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, Field

from legal_rag import data as D
from legal_rag import evaluate as E

RUNS_DIR = D.ROOT / "experiments" / "runs"
TOP_K = 100


class BM25Config(BaseModel):
    type: Literal["bm25"] = "bm25"
    tokenizer: Literal["syllable", "pyvi", "pyvi_syl"] = "pyvi"
    k1: float = 1.5
    b: float = 0.75
    stopword_df: float | None = None
    strip_query: bool = False
    use_chunks: bool = True  # False: index cả điều dù thí nghiệm có mục `chunking`


class DenseConfig(BaseModel):
    type: Literal["dense"] = "dense"
    model: str = "intfloat/multilingual-e5-small"
    mode: Literal["truncate", "windows"] = "truncate"
    max_len: int = 512
    backend: Literal["numpy", "faiss", "qdrant"] = "numpy"  # qdrant: chỉ với chunk, server ở QDRANT_URL
    use_chunks: bool = True  # False: index cả điều dù thí nghiệm có mục `chunking`


class HybridConfig(BaseModel):
    type: Literal["hybrid"] = "hybrid"
    components: list[Annotated[BM25Config | DenseConfig, Field(discriminator="type")]]
    method: Literal["rrf", "weighted"] = "rrf"
    depth: int = 100  # số ứng viên lấy từ mỗi retriever
    k_rrf: int = 60
    weights: list[float] | None = None
    norm: Literal["minmax", "zscore"] = "minmax"  # chỉ dùng với method=weighted


class RerankConfig(BaseModel):
    type: Literal["rerank"] = "rerank"
    base: Annotated[BM25Config | DenseConfig | HybridConfig, Field(discriminator="type")]
    model: str = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
    depth: int = 20  # số ứng viên đưa vào cross-encoder
    max_len: int = 512
    batch_size: int = 16
    cache_only: bool = False  # True với model chỉ chấm được trên Colab
    mode: Literal["truncate", "windows"] = "truncate"
    win_words: int = 250  # độ dài cửa sổ (âm tiết) khi mode=windows
    win_overlap: int = 50


class ChunkingConfig(BaseModel):
    """Áp dụng cho mọi thành phần BM25/dense của retriever (docs/01 giai đoạn 4)."""
    strategy: Literal["article", "khoan", "diem", "window"] = "khoan"
    header: Literal["none", "title", "doc_title"] = "title"
    max_words: int = 300
    split_over: int = 200
    size: int = 200
    overlap: int = 50


class ExperimentConfig(BaseModel):
    id: str
    name: str
    hypothesis: str = ""
    compare_to: str | None = None  # id thí nghiệm tham chiếu (cùng split)
    drop_aliases: bool = True
    retriever: BM25Config | DenseConfig | HybridConfig | RerankConfig = Field(discriminator="type")
    chunking: ChunkingConfig | None = None  # None: index cả điều luật như giai đoạn 1-3
    latency_n: int | None = None  # đo độ trễ trên n câu đầu (None: cả tập); dùng cho cấu hình chậm


def build_retriever(cfg: ExperimentConfig, corpus: dict[str, D.Article], groups: list | None = None):
    """groups: các laws.Group khi app có luật thêm sau; thí nghiệm không dùng, chỉ chạy trên kho gốc."""
    if groups:
        ch = [(*make_chunks(cfg.chunking, g.articles), g.keep) for g in groups]
    else:
        ch = [(*make_chunks(cfg.chunking, corpus), None)] if cfg.chunking else None
    return _build(cfg.retriever, corpus, ch)


def make_chunks(c: ChunkingConfig, corpus: dict[str, D.Article]) -> tuple[list, str]:
    from legal_rag.chunking import chunk_corpus, chunk_tag
    chunks = chunk_corpus(corpus, **c.model_dump())
    return chunks, chunk_tag(chunks, c.strategy, c.header)


def _build(r, corpus: dict[str, D.Article], ch: list[tuple[list, str, set | None]] | None = None):
    if r.type == "rerank":
        from legal_rag.rerank import RerankRetriever
        return RerankRetriever(_build(r.base, corpus, ch), corpus, r.model, depth=r.depth, max_len=r.max_len,
                               batch_size=r.batch_size, cache_only=r.cache_only,
                               mode=r.mode, win_words=r.win_words, win_overlap=r.win_overlap)
    if r.type == "hybrid":
        from legal_rag.retrievers.hybrid import HybridRetriever

        return HybridRetriever([_build(c, corpus, ch) for c in r.components], method=r.method,
                               depth=r.depth, k_rrf=r.k_rrf, weights=r.weights, norm=r.norm)
    if not r.use_chunks:
        ch = None
    if r.type == "bm25":
        from legal_rag.retrievers.bm25 import BM25Retriever

        return BM25Retriever(
            corpus, tokenizer=r.tokenizer, k1=r.k1, b=r.b,
            stopword_df=r.stopword_df, strip_query=r.strip_query,
            chunks=ch[0][0] if ch else None, chunk_tag=ch[0][1] if ch else "",
            keep=ch[0][2] if ch else None, extra=ch[1:] if ch else (),
        )
    if r.type == "dense" and r.backend == "qdrant":
        from legal_rag.retrievers.qdrant import QdrantRetriever

        if not ch:
            raise ValueError("backend qdrant chỉ hỗ trợ dense theo chunk")
        extra = None
        if ch[1:]:
            from legal_rag.retrievers.dense import DenseRetriever
            extra = DenseRetriever(corpus, r.model, max_len=r.max_len, chunk_tag=ch[1][1], keep=ch[1][2],
                                   extra=[(tag, keep) for _, tag, keep in ch[2:]])
        return QdrantRetriever(corpus, r.model, chunk_tag=ch[0][1], max_len=r.max_len, keep=ch[0][2], extra=extra)
    if r.type == "dense":
        from legal_rag.retrievers.dense import DenseRetriever

        return DenseRetriever(corpus, r.model, mode=r.mode, max_len=r.max_len, backend=r.backend,
                              chunk_tag=ch[0][1] if ch else None, keep=ch[0][2] if ch else None,
                              extra=[(tag, keep) for _, tag, keep in ch[1:]] if ch else ())
    raise ValueError(r.type)


def ranx_check(run: E.Run, qrels: E.Qrels, mine: dict[str, float]) -> dict[str, float]:
    """Tính lại bằng ranx, trả về chênh lệch lớn nhất so với hàm tự viết."""
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        from ranx import Qrels, Run, evaluate

    # điểm theo thứ hạng để ranx giữ đúng thứ tự khi hai điều luật bằng điểm
    rrun = Run({q: {d: float(len(ds) - i) for i, d in enumerate(ds)} for q, ds in run.items() if ds})
    theirs = evaluate(Qrels(qrels), rrun, list(mine))
    return {m: abs(mine[m] - float(theirs[m])) for m in mine}


def latest_run_dir(exp_id: str, split: str) -> Path | None:
    dirs = sorted(RUNS_DIR.glob(f"*_{exp_id}_{split}"))
    return dirs[-1] if dirs else None


def load_run(run_dir: Path) -> E.Run:
    return json.loads((run_dir / "run.json").read_text(encoding="utf-8"))


def run_experiment(cfg: ExperimentConfig, split: str, retriever=None, save: bool = True) -> dict:
    corpus = D.load_corpus(drop_aliases=cfg.drop_aliases)
    queries, qrels = D.load_queries(split), D.load_qrels(split)

    t0 = time.perf_counter()
    if retriever is None:
        retriever = build_retriever(cfg, corpus)
    build_s = time.perf_counter() - t0

    qids = list(queries)
    results = retriever.search_many([queries[q] for q in qids], TOP_K)
    run = {q: [d for d, _ in res] for q, res in zip(qids, results)}

    # độ trễ: từng câu một, như khi phục vụ người dùng thật
    lat = []
    for q in qids[: cfg.latency_n]:
        t = time.perf_counter()
        retriever.search(queries[q], TOP_K)
        lat.append((time.perf_counter() - t) * 1000)
    lat.sort()

    metrics = E.evaluate(run, qrels)
    out = {
        "id": cfg.id, "split": split, "n_queries": len(qids),
        "metrics": {k: round(v, 4) for k, v in metrics.items()},
        "latency_ms": {"p50": round(statistics.median(lat), 2), "p95": round(lat[max(int(0.95 * len(lat)) - 1, 0)], 2),
                       "n": len(lat)},
        "build_s": round(build_s, 1),
        "ranx_max_abs_diff": max(ranx_check(run, qrels, metrics).values()),
    }

    if cfg.compare_to and (ref_dir := latest_run_dir(cfg.compare_to, split)):
        ref = load_run(ref_dir)
        a = E.per_query(run, qrels, "recall@5")
        b = E.per_query(ref, qrels, "recall@5")
        out["compare"] = {
            "to": cfg.compare_to,
            "delta_recall@5": round(sum(a.values()) / len(a) - sum(b.values()) / len(b), 4),
            "p_value": round(E.randomization_test(a, b), 4),
            "wins": sum(a[q] > b[q] for q in a), "losses": sum(a[q] < b[q] for q in a),
        }

    if save:
        d = RUNS_DIR / f"{dt.date.today():%Y-%m-%d}_{cfg.id}_{split}"
        d.mkdir(parents=True, exist_ok=True)
        conf = cfg.model_dump() | {"split": split, "data_revision": (D.RAW_DIR / "REVISION").read_text().strip()}
        (d / "config.yaml").write_text(yaml.safe_dump(conf, allow_unicode=True, sort_keys=False), encoding="utf-8")
        (d / "run.json").write_text(json.dumps(run, ensure_ascii=False), encoding="utf-8")
        (d / "metrics.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        out["dir"] = str(d.relative_to(D.ROOT))
    return out


def load_config(path: str | Path) -> ExperimentConfig:
    return ExperimentConfig(**yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("config")
    p.add_argument("--split", default="dev", choices=["train", "dev", "test"])
    p.add_argument("--yes-test", action="store_true", help="xác nhận chạy trên test")
    args = p.parse_args()
    if args.split == "test" and not args.yes_test:
        raise SystemExit("Chạy trên test cần thêm --yes-test. Chỉ chạy test với cấu hình đã chốt (docs/03 A4).")
    print(json.dumps(run_experiment(load_config(args.config), args.split), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
