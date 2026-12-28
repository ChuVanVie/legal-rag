"""Chuẩn bị mọi thứ app cần trên máy mới. Chạy lại được: phần nào có rồi thì bỏ qua.

    uv run python -m legal_rag.setup             # dữ liệu, embedding, tách từ
    uv run python -m legal_rag.setup --model     # thêm file Gemma (4,9 GB)

Có QDRANT_URL thì nạp thêm vector vào Qdrant. Embed 213.926 khoản bằng CPU mất khoảng 2 giờ 42 phút
(đo trên i3-10100), bị ngắt thì lần sau chạy tiếp từ khối đang dở.
"""

from __future__ import annotations

import argparse
import os
import time

from huggingface_hub import hf_hub_download, snapshot_download

from legal_rag import data as D
from legal_rag import laws
from legal_rag import text as T
from legal_rag.app import MODEL, RETRIEVAL
from legal_rag.experiment import load_config, make_chunks
from legal_rag.local_llm import LOCAL_DIR, LOCAL_MODELS
from legal_rag.retrievers.dense import build_chunk_embeddings

DATASET, REVISION = "GreenNode/zalo-ai-legal-text-retrieval-vn", "12d76d4d04b94ceada970fcfbe7fec20bfa97389"
GEMMA = "google/gemma-4-E4B-it-qat-q4_0-gguf"


def step(msg: str) -> None:
    print(f"[setup {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def fetch_data() -> None:
    if (D.RAW_DIR / "REVISION").exists():
        return
    step("tải dữ liệu luật")
    snapshot_download(DATASET, repo_type="dataset", local_dir=D.RAW_DIR, revision=REVISION)
    (D.RAW_DIR / "REVISION").write_text(REVISION + "\n", encoding="utf-8")


def fetch_model() -> None:
    f = LOCAL_DIR / LOCAL_MODELS[MODEL]
    if not f.exists():
        step("tải Gemma 4 E4B, 4,9 GB")
        hf_hub_download(GEMMA, f.name, local_dir=LOCAL_DIR)


def wait_qdrant(qc, timeout: float = 60) -> None:
    t0 = time.time()
    while True:
        try:
            qc.get_collections()
            return
        except Exception:  # server đang khởi động
            if time.time() - t0 > timeout:
                raise
            time.sleep(1)


def build_index() -> None:
    """Tách từ và embed kho gốc cùng các văn bản trong data/laws/. Nhóm nào có rồi thì bỏ qua."""
    cfg = load_config(RETRIEVAL)
    _, groups = laws.active(D.load_corpus(drop_aliases=cfg.drop_aliases))
    for i, g in enumerate(groups):
        chunks, tag = make_chunks(cfg.chunking, g.articles)
        name = "kho gốc" if i == 0 else "luật thêm sau"
        for c in cfg.retriever.components:
            if c.type == "bm25":
                step(f"tách từ cho BM25, {name}" + (" (vài phút nếu là lần đầu)" if i == 0 else ""))
                T.tokenize_texts(c.tokenizer, {x.id: x.text for x in chunks}, f"{c.tokenizer}__{tag}")
                continue
            step(f"embedding cho {len(chunks)} khoản, {name}" + (" (vài giờ nếu là lần đầu)" if i == 0 else ""))
            build_chunk_embeddings(c.model, chunks, tag, c.max_len)
            if i == 0 and os.environ.get("QDRANT_URL"):  # luật thêm sau ít, app giữ trong RAM
                from legal_rag.retrievers import qdrant as Q
                qc = Q.client()
                wait_qdrant(qc)
                step("nạp vector vào Qdrant")
                Q.upload(qc, c.model, tag, c.max_len)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model", action="store_true", help="tải cả file Gemma")
    a = p.parse_args()

    fetch_data()
    if a.model:
        fetch_model()
    build_index()
    step("xong")


if __name__ == "__main__":
    main()
