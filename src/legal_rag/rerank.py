"""Rerank bằng cross-encoder (giai đoạn 3).

Retriever gốc (thường là hybrid) lấy `depth` ứng viên, cross-encoder chấm lại từng cặp
(câu hỏi, điều luật), rồi xếp lại theo điểm mới. Các điều ngoài top `depth` giữ thứ tự cũ
và đứng sau.

Cross-encoder rất chậm trên CPU (bge-reranker-v2-m3: khoảng 0,6 cặp/giây ở 512 token), nên
điểm của từng cặp được cache ở data/processed/rerank/<model>_<max_len>.jsonl, mỗi dòng
{"k": "<sha1(câu hỏi)[:16]>|<article_id>", "s": điểm}. Cache có thể được tính ở nơi khác:

    # 1. xuất các cặp cần chấm (máy này)
    uv run python -m legal_rag.rerank export experiments/configs/E31.yaml --split dev
    # 2. chấm trên Colab GPU: notebooks/colab_rerank.ipynb, đọc pairs và ghi file cache cùng định dạng
    # 3. chép file cache về data/processed/rerank/, rồi chạy thí nghiệm như bình thường
    uv run python -m legal_rag.experiment experiments/configs/E31.yaml

Độ trễ: `search()` (từng câu, dùng khi đo độ trễ) luôn chấm lại, không đọc cache,
nên số đo là thật. `search_many()` (chạy cả tập) thì dùng cache.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from legal_rag import data as D
from legal_rag.text import article_text

RERANK_DIR = D.PROCESSED_DIR / "rerank"

Ranked = list[tuple[str, float]]


def pair_key(query: str, article_id: str) -> str:
    return hashlib.sha1(query.encode("utf-8")).hexdigest()[:16] + "|" + article_id


def cache_path(model_name: str, max_len: int) -> Path:
    return RERANK_DIR / f"{model_name.replace('/', '__')}_{max_len}.jsonl"


class ScoreCache:
    def __init__(self, path: Path):
        self.path = path
        self.scores: dict[str, float] = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    r = json.loads(line)
                    self.scores[r["k"]] = r["s"]

    def add(self, items: dict[str, float]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            for k, s in items.items():
                f.write(json.dumps({"k": k, "s": s}) + "\n")
        self.scores.update(items)


class RerankRetriever:
    """mode="truncate": mỗi điều luật là một đoạn (cross-encoder tự cắt ở max_len token).
    mode="windows": điều có thân dài hơn win_words âm tiết được chấm thêm từng cửa sổ
    "tiêu đề + đoạn thân" (win_words âm tiết, chồng lấn win_overlap); điểm của điều là điểm
    cao nhất trong các đoạn (MaxP), giống dense E11. Đoạn "cả điều" dùng chung khoá cache
    với chế độ truncate nên không phải chấm lại.
    """

    def __init__(self, base, corpus: dict[str, D.Article], model_name: str, depth: int = 20,
                 max_len: int = 512, batch_size: int = 16, cache_only: bool = False,
                 mode: str = "truncate", win_words: int = 250, win_overlap: int = 50):
        self.base = base
        self.corpus = corpus
        self.model_name = model_name
        self.depth = depth
        self.max_len = max_len
        self.batch_size = batch_size
        self.cache_only = cache_only  # True: thiếu điểm trong cache thì báo lỗi thay vì chấm trên CPU
        self.mode = mode
        self.win_words = win_words
        self.win_overlap = win_overlap
        self.cache = ScoreCache(cache_path(model_name, max_len))
        self._model = None

    @property
    def model(self):
        if self._model is None:
            import torch
            from sentence_transformers import CrossEncoder

            torch.set_num_threads(os.cpu_count() or 4)
            self._model = CrossEncoder(self.model_name, max_length=self.max_len, device="cpu")
        return self._model

    def units(self, article_id: str) -> list[tuple[str, str]]:
        """Các đoạn cần chấm của một điều: [(khoá đơn vị, văn bản)]."""
        a = self.corpus[article_id]
        out = [(article_id, article_text(a))]
        if self.mode == "windows":
            from legal_rag.chunking import _windows

            wins = _windows(a.text, self.win_words, self.win_overlap)
            if len(wins) > 1:
                out += [(f"{article_id}#w{i}", f"{a.title}\n{w}") for i, w in enumerate(wins)]
        elif self.mode != "truncate":
            raise ValueError(self.mode)
        return out

    def missing(self, queries: list[str], bases: list[Ranked]) -> list[tuple[str, str, str]]:
        """Các (khoá cache, câu hỏi, văn bản) chưa có điểm."""
        out, seen = [], set()
        for q, b in zip(queries, bases):
            for d, _ in b[: self.depth]:
                for unit, text in self.units(d):
                    k = pair_key(q, unit)
                    if k not in self.cache.scores and k not in seen:
                        seen.add(k)
                        out.append((k, q, text))
        return out

    def _score(self, pairs: list[tuple[str, str]]) -> list[float]:
        return [float(s) for s in self.model.predict(pairs, batch_size=self.batch_size, show_progress_bar=False)]

    def _rerank(self, base: Ranked, scores: dict[str, float]) -> Ranked:
        head = sorted(base[: self.depth], key=lambda x: -scores[x[0]])
        return [(d, scores[d]) for d, _ in head] + base[self.depth:]

    def search_many(self, queries: list[str], k: int) -> list[Ranked]:
        bases = self.base.search_many(queries, max(k, self.depth))
        need = self.missing(queries, bases)
        if need:
            if self.cache_only:
                raise RuntimeError(f"thiếu {len(need)} cặp trong {self.cache.path}; chấm trên Colab rồi chép về")
            print(f"chấm {len(need)} cặp bằng {self.model_name} trên CPU…", flush=True)
            step = 2000  # ghi cache theo từng phần để bị ngắt vẫn giữ được
            for i in range(0, len(need), step):
                part = need[i:i + step]
                scores = self._score([(q, t) for _, q, t in part])
                self.cache.add({key: s for (key, _, _), s in zip(part, scores)})
                print(f"  {min(i + step, len(need))}/{len(need)}", flush=True)
        out = []
        for q, b in zip(queries, bases):
            scores = {d: max(self.cache.scores[pair_key(q, u)] for u, _ in self.units(d)) for d, _ in b[: self.depth]}
            out.append(self._rerank(b, scores)[:k])
        return out

    def search(self, query: str, k: int) -> Ranked:
        """Một câu, chấm lại thật (không đọc cache), để đo độ trễ."""
        b = self.base.search(query, max(k, self.depth))
        head = [d for d, _ in b[: self.depth]]
        units = [(d, text) for d in head for _, text in self.units(d)]
        raw = self._score([(query, text) for _, text in units])
        scores: dict[str, float] = {}
        for (d, _), s in zip(units, raw):
            scores[d] = max(scores.get(d, float("-inf")), s)
        return self._rerank(b, scores)[:k]


def export_pairs(cfg_path: str, split: str, out: Path) -> None:
    """Ghi các cặp cần chấm (chưa có trong cache) ra JSONL cho Colab."""
    from legal_rag.experiment import build_retriever, load_config

    cfg = load_config(cfg_path)
    assert cfg.retriever.type == "rerank"
    corpus = D.load_corpus(drop_aliases=cfg.drop_aliases)
    rr = build_retriever(cfg, corpus)
    texts = list(D.load_queries(split).values())
    need = rr.missing(texts, rr.base.search_many(texts, rr.depth))
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for k, q, t in need:
            f.write(json.dumps({"k": k, "q": q, "p": t}, ensure_ascii=False) + "\n")
    print(f"{len(need)} cặp -> {out}  (file cache Colab cần trả về: {rr.cache.path.name})")


def main() -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export", help="xuất các cặp chưa có điểm, để chấm trên Colab")
    e.add_argument("config")
    e.add_argument("--split", default="dev", choices=["train", "dev", "test"])
    e.add_argument("--out", default=None)
    e.add_argument("--yes-test", action="store_true", help="xác nhận xuất cặp của tập test")
    args = p.parse_args()
    if args.cmd == "export":
        if args.split == "test" and not args.yes_test:
            raise SystemExit("Xuất cặp của test cần --yes-test. Chỉ làm với cấu hình đã chốt.")
        out = Path(args.out) if args.out else RERANK_DIR / f"pairs_{Path(args.config).stem}_{args.split}.jsonl"
        export_pairs(args.config, args.split, out)


if __name__ == "__main__":
    main()
