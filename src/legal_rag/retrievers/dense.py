"""Dense retrieval: embed câu hỏi và điều luật thành vector, tìm theo tích vô hướng.

Mỗi điều luật được biểu diễn bởi một hoặc nhiều "đơn vị" (unit):
    unit đầu tiên   "passage: " + title + text, model tự cắt ở max_seq_length token
    unit phụ        (chế độ windows) các cửa sổ phủ phần thân bị cắt ở unit đầu,
                    mỗi cửa sổ có lặp lại title ở đầu, chồng lấn OVERLAP token
Điểm của điều luật = điểm cao nhất trong các unit của nó (max-pooling, "MaxP").

Embedding được cache ở data/processed/emb/<model>/ và được tính theo từng khối, nên
nếu bị ngắt giữa chừng thì chạy lại sẽ tiếp tục từ khối dang dở.

    uv run python -m legal_rag.retrievers.dense intfloat/multilingual-e5-small --mode truncate
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from legal_rag import data as D
from legal_rag import text as T

EMB_DIR = D.PROCESSED_DIR / "emb"
MODELS_DIR = D.PROCESSED_DIR / "models"  # model tự fine-tune, tên trong config là "local/<thư mục>"
BLOCK = 2048
OVERLAP = 64

# tiền tố bắt buộc của từng họ model (query, passage)
PREFIXES = {
    "intfloat/multilingual-e5-small": ("query: ", "passage: "),
    "intfloat/multilingual-e5-base": ("query: ", "passage: "),
    "intfloat/multilingual-e5-large": ("query: ", "passage: "),
    "BAAI/bge-m3": ("", ""),  # không cần tiền tố; embed trên Colab (notebooks/colab_embed.ipynb)
}


def prefixes(model_name: str) -> tuple[str, str]:
    if model_name.startswith("local/e5-"):
        return "query: ", "passage: "
    return PREFIXES.get(model_name, ("", ""))


def _slug(model_name: str) -> str:
    return model_name.replace("/", "__")


def load_model(model_name: str, max_len: int):
    import os

    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(os.cpu_count() or 4)  # đo thử: 8 luồng nhanh hơn 4 luồng khoảng 8%
    if model_name.startswith("local/"):
        model_name = str(MODELS_DIR / model_name.removeprefix("local/"))
    m = SentenceTransformer(model_name, device="cpu")
    m.max_seq_length = max_len
    return m


def _encode_blocks(model, texts: list[str], out_dir: Path, tag: str, batch_size: int) -> np.ndarray:
    """Encode theo khối BLOCK câu, lưu từng khối để chạy tiếp được. Sắp theo độ dài để bớt padding."""
    parts = out_dir / f"{tag}.parts"
    parts.mkdir(parents=True, exist_ok=True)
    order = np.argsort([len(t) for t in texts], kind="stable")
    n_blocks = (len(texts) + BLOCK - 1) // BLOCK
    t0 = time.time()
    for b in range(n_blocks):
        f = parts / f"{b:05d}.npy"
        if f.exists():
            continue
        idx = order[b * BLOCK:(b + 1) * BLOCK]
        emb = model.encode([texts[i] for i in idx], batch_size=batch_size,
                           normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
        np.save(f, emb.astype(np.float32))
        done = (b + 1) * BLOCK
        print(f"  [{tag}] khối {b + 1}/{n_blocks} ({min(done, len(texts))}/{len(texts)}), "
              f"{time.time() - t0:.0f}s", flush=True)
    sorted_emb = np.concatenate([np.load(parts / f"{b:05d}.npy") for b in range(n_blocks)])
    emb = np.empty_like(sorted_emb)
    emb[order] = sorted_emb  # trả về đúng thứ tự ban đầu
    return emb


def _window_texts(model, corpus: dict[str, D.Article], max_len: int, prefix: str) -> tuple[list[str], list[str]]:
    """Các cửa sổ phủ phần thân điều luật bị cắt ở unit đầu."""
    tok = model.tokenizer
    texts, owners = [], []
    budget = max_len - 2  # trừ <s> và </s>
    for aid, a in corpus.items():
        head = f"{prefix}{a.title}\n"
        head_len = len(tok(head, add_special_tokens=False)["input_ids"])
        body = tok(a.text, add_special_tokens=False)["input_ids"]
        covered = budget - head_len  # số token thân đã nằm trong unit đầu
        if covered <= 0 or len(body) <= covered:
            continue
        size = budget - head_len
        start = covered - OVERLAP
        while start < len(body):
            texts.append(head + tok.decode(body[start:start + size]))
            owners.append(aid)
            start += size - OVERLAP
    return texts, owners


def build_embeddings(model_name: str, mode: str, max_len: int = 512, batch_size: int = 16) -> None:
    """Embed corpus gốc (kể cả alias) để mọi biến thể corpus đều dùng chung."""
    corpus = D.load_corpus(drop_aliases=False)
    out = EMB_DIR / _slug(model_name)
    out.mkdir(parents=True, exist_ok=True)
    _, p_prefix = prefixes(model_name)
    model = load_model(model_name, max_len)

    first = out / f"first_{max_len}.npy"
    if not first.exists():
        ids = list(corpus)
        emb = _encode_blocks(model, [p_prefix + T.article_text(corpus[i]) for i in ids], out, f"first_{max_len}", batch_size)
        np.save(first, emb)
        (out / f"first_{max_len}.ids.json").write_text(json.dumps(ids), encoding="utf-8")

    if mode == "windows":
        extra = out / f"windows_{max_len}.npy"
        if not extra.exists():
            texts, owners = _window_texts(model, corpus, max_len, p_prefix)
            print(f"  {len(texts)} cửa sổ phụ cho {len(set(owners))} điều luật dài", flush=True)
            emb = _encode_blocks(model, texts, out, f"windows_{max_len}", batch_size)
            np.save(extra, emb)
            (out / f"windows_{max_len}.ids.json").write_text(json.dumps(owners), encoding="utf-8")


def build_chunk_embeddings(model_name: str, chunks: list, tag: str, max_len: int = 512, batch_size: int = 16) -> None:
    out = EMB_DIR / _slug(model_name)
    out.mkdir(parents=True, exist_ok=True)
    f = out / f"chunks_{tag}_{max_len}.npy"
    if f.exists():
        return
    _, p_prefix = prefixes(model_name)
    emb = _encode_blocks(load_model(model_name, max_len), [p_prefix + c.text for c in chunks], out, f.stem, batch_size)
    np.save(f, emb)
    f.with_suffix(".ids.json").write_text(json.dumps([c.article_id for c in chunks]), encoding="utf-8")


class DenseRetriever:
    def __init__(self, corpus: dict[str, D.Article], model_name: str, mode: str = "truncate",
                 max_len: int = 512, backend: str = "numpy", chunk_tag: str | None = None,
                 keep: set[str] | None = None, extra: list[tuple[str, set[str]]] = ()):
        """keep: chỉ dùng vector của các điều này. extra: các nhóm (chunk_tag, keep) ghép thêm."""
        out = EMB_DIR / _slug(model_name)
        if chunk_tag:
            embs, owners = [], []
            for tag, kept in [(chunk_tag, keep), *extra]:
                f = out / f"chunks_{tag}_{max_len}.npy"
                if not f.exists():
                    raise FileNotFoundError(f"chưa có {f.name}: chạy python -m legal_rag.setup, "
                                            "hoặc python -m legal_rag.retrievers.dense <model> --chunks <config>")
                embs.append(np.load(f))
                own = json.loads(f.with_suffix(".ids.json").read_text(encoding="utf-8"))
                owners += [o if kept is None or o in kept else None for o in own]  # None: bị lọc ở dưới
            emb = np.concatenate(embs) if len(embs) > 1 else embs[0]
        else:
            emb, owners = self._load_articles(out, model_name, mode, max_len)

        # giữ các unit thuộc corpus đang dùng, gom liền nhau theo điều luật để max-pool bằng reduceat
        keep = [i for i, o in enumerate(owners) if o in corpus]
        keep.sort(key=lambda i: owners[i])
        self.unit_emb = np.ascontiguousarray(emb[keep])
        unit_owner = [owners[i] for i in keep]
        self.ids = sorted(set(unit_owner))
        self.starts = np.flatnonzero([True] + [a != b for a, b in zip(unit_owner, unit_owner[1:])])
        self.n_units = len(keep)

        self.q_prefix, _ = prefixes(model_name)
        self.model = load_model(model_name, max_len)
        self.backend = backend
        if backend == "faiss":
            import faiss

            self.index = faiss.IndexFlatIP(self.unit_emb.shape[1])
            self.index.add(self.unit_emb)

    @staticmethod
    def _load_articles(out: Path, model_name: str, mode: str, max_len: int) -> tuple[np.ndarray, list[str]]:
        if not (out / f"first_{max_len}.npy").exists() or (
            mode == "windows" and not (out / f"windows_{max_len}.npy").exists()
        ):
            raise FileNotFoundError(
                f"chưa có embedding — chạy: python -m legal_rag.retrievers.dense {model_name} --mode {mode}")
        emb = np.load(out / f"first_{max_len}.npy")
        owners = json.loads((out / f"first_{max_len}.ids.json").read_text(encoding="utf-8"))
        if mode == "windows":
            emb = np.concatenate([emb, np.load(out / f"windows_{max_len}.npy")])
            owners += json.loads((out / f"windows_{max_len}.ids.json").read_text(encoding="utf-8"))
        return emb, owners

    def encode_queries(self, queries: list[str]) -> np.ndarray:
        return self.model.encode([self.q_prefix + q for q in queries], batch_size=64,
                                 normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)

    def _article_scores(self, q_emb: np.ndarray) -> np.ndarray:
        unit_scores = q_emb @ self.unit_emb.T  # (n_query, n_unit): tích vô hướng = cosine vì đã chuẩn hoá
        if len(self.starts) == self.n_units:
            return unit_scores
        return np.maximum.reduceat(unit_scores, self.starts, axis=1)

    def search_many(self, queries: list[str], k: int) -> list[list[tuple[str, float]]]:
        return self.search_vectors(self.encode_queries(queries), k)

    def search_vectors(self, q_emb: np.ndarray, k: int) -> list[list[tuple[str, float]]]:
        if self.backend == "faiss":
            return self._search_faiss(q_emb, k)
        out = []
        for i in range(0, len(q_emb), 256):  # chia lô để ma trận điểm không quá lớn
            scores = self._article_scores(q_emb[i:i + 256])
            kk = min(k, scores.shape[1])
            if kk < scores.shape[1]:
                top = np.argpartition(-scores, kk, axis=1)[:, :kk]
            else:
                top = np.tile(np.arange(kk), (len(scores), 1))
            for row, cand in zip(scores, top):
                cand = cand[np.argsort(-row[cand], kind="stable")]
                out.append([(self.ids[j], float(row[j])) for j in cand])
        return out

    def _search_faiss(self, q_emb: np.ndarray, k: int) -> list[list[tuple[str, float]]]:
        # lấy dư unit để sau khi gộp theo điều luật vẫn còn đủ k điều
        scores, idx = self.index.search(q_emb, k * 4 if len(self.starts) != self.n_units else k)
        unit_article = np.repeat(np.arange(len(self.ids)), np.diff(np.append(self.starts, self.n_units)))
        out = []
        for s_row, i_row in zip(scores, idx):
            seen: dict[str, float] = {}
            for s, u in zip(s_row, i_row):
                if u < 0:  # faiss trả -1 khi không đủ kết quả
                    continue
                aid = self.ids[unit_article[u]]
                if aid not in seen:
                    seen[aid] = float(s)
            out.append(list(seen.items())[:k])
        return out

    def search(self, query: str, k: int) -> list[tuple[str, float]]:
        return self.search_many([query], k)[0]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("--mode", choices=["truncate", "windows"], default="truncate")
    p.add_argument("--max-len", type=int, default=512)
    p.add_argument("--batch-size", type=int, default=16)
    p.add_argument("--chunks", help="config thí nghiệm có mục `chunking`: embed từng chunk thay vì cả điều")
    a = p.parse_args()
    if a.chunks:
        from legal_rag.experiment import load_config, make_chunks

        cfg = load_config(a.chunks)
        chunks, tag = make_chunks(cfg.chunking, D.load_corpus(drop_aliases=cfg.drop_aliases))
        print(f"{len(chunks)} chunk, tag {tag}", flush=True)
        build_chunk_embeddings(a.model, chunks, tag, a.max_len, a.batch_size)
        return
    build_embeddings(a.model, a.mode, a.max_len, a.batch_size)


if __name__ == "__main__":
    main()
