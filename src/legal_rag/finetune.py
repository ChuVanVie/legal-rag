"""Fine-tune multilingual-e5-small trên tập train, chạy bằng CPU (giai đoạn 6, docs/05 mục E39).

    uv run python -m legal_rag.finetune pairs      # chọn đoạn đúng và đoạn sai khó cho từng câu hỏi
    uv run python -m legal_rag.finetune train      # học, lưu model sau mỗi lượt
    uv run python -m legal_rag.finetune check base 1 2 3    # so các lượt trên phần kiểm tra

Chỉ dùng câu hỏi của train. 15% số câu train được giữ lại (phần "kiểm tra", chia theo nhóm điều luật như dev) để chọn
số lượt học, nên dev vẫn là số liệu chưa từng dùng để chọn gì cho model này.

Hàm mất mát: với mỗi câu hỏi, đoạn đúng phải gần hơn mọi đoạn khác trong lô (đoạn của câu khác và các đoạn sai khó).
Gradient được tính theo hai bước (GradCache) để lô 32 câu vẫn vừa RAM: embed cả lô không gradient, tính gradient
theo từng vector, rồi embed lại từng phần nhỏ và lan truyền tiếp.
"""

from __future__ import annotations

import argparse
import json
import random
import time

import numpy as np

from legal_rag import data as D
from legal_rag.retrievers.dense import EMB_DIR, MODELS_DIR, _slug, load_model

BASE = "intfloat/multilingual-e5-small"
NAME = "local/e5-small-ft"  # thêm "-ep<lượt>"
CONFIG = "experiments/configs/E37.yaml"
WORK = D.PROCESSED_DIR / "finetune"
VAL_FRACTION = 0.15
N_HARD = 8          # số đoạn sai khó lưu cho mỗi câu, mỗi lượt học rút ngẫu nhiên một đoạn
SAME_TEXT = 0.7     # đoạn sai trùng từ với đoạn đúng quá mức này thì bỏ: nhiều văn bản chép lại nhau, nhãn chỉ ghi một
MAX_LEN, BATCH, MINI, LR, SCALE, WARMUP = 256, 32, 16, 2e-5, 20.0, 0.1


def split_train(qrels: dict[str, dict[str, int]]) -> tuple[list[str], list[str]]:
    """(câu để học, câu để kiểm tra); hai bên không chung điều luật đúng nào."""
    groups = D._group_by_shared_articles(qrels)
    random.Random(D.SEED).shuffle(groups)
    val: set[str] = set()
    for g in groups:
        if len(val) >= VAL_FRACTION * len(qrels):
            break
        val.update(g)
    return [q for q in qrels if q not in val], sorted(val)


def jaccard(a: str, b: str) -> float:
    x, y = set(a.lower().split()), set(b.lower().split())
    return len(x & y) / max(len(x | y), 1)


def body(text: str) -> str:
    """Bỏ dòng đầu (tên văn bản, tên điều): hai văn bản chép lại nhau chỉ khác ở đó."""
    return text.split("\n", 1)[-1]


def make_pairs() -> None:
    from legal_rag.experiment import build_retriever, load_config, make_chunks

    cfg = load_config(CONFIG)
    corpus = D.load_corpus()
    chunks, tag = make_chunks(cfg.chunking, corpus)
    of: dict[str, list[int]] = {}
    for i, c in enumerate(chunks):
        of.setdefault(c.article_id, []).append(i)
    emb = np.load(EMB_DIR / _slug(BASE) / f"chunks_{tag}_512.npy", mmap_mode="r")

    queries, qrels = D.load_queries("train"), D.load_qrels("train")
    learn, val = split_train(qrels)
    hybrid = build_retriever(cfg, corpus)
    bm25, dense = hybrid.components
    ids = list(queries)
    texts = [queries[q] for q in ids]
    b, d = bm25.search_many(texts, 100), dense.search_many(texts, 100)
    q_emb = dense.encode_queries(texts)
    ranked = {q: [a for a, _ in hybrid._fuse([x, y])] for q, x, y in zip(ids, b, d)}
    row = {q: i for i, q in enumerate(ids)}

    def best(q: str, article: str) -> str:
        idx = of[article]
        return chunks[idx[int(np.argmax(emb[idx] @ q_emb[row[q]]))]].text

    rows = []
    for q in learn:
        gold = [a for a in qrels[q] if a in of]
        for a in gold:
            pos = best(q, a)
            hard = []
            for n in ranked[q][:30]:
                if n in qrels[q]:
                    continue
                t = best(q, n)
                if jaccard(body(t), body(pos)) < SAME_TEXT:
                    hard.append({"article": n, "text": t})
                if len(hard) == N_HARD:
                    break
            rows.append({"qid": q, "query": queries[q], "gold": gold, "article": a, "pos": pos, "neg": hard})
    # phần kiểm tra: tìm trong kho thu nhỏ gồm các điều mà hai hệ gốc xếp cao cho những câu này, cộng đáp án
    pool = {a for q in val for a in qrels[q] if a in of}
    for q in val:
        pool.update([a for a, _ in b[row[q]][:10]] + [a for a, _ in d[row[q]][:10]])
    vrow = {"queries": {q: queries[q] for q in val}, "qrels": {q: qrels[q] for q in val},
            "chunks": [[a, chunks[i].text] for a in sorted(pool) for i in of[a]]}
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "pairs.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    (WORK / "val.json").write_text(json.dumps(vrow, ensure_ascii=False), encoding="utf-8")
    print(f"học {len(learn)} câu, {len(rows)} cặp; kiểm tra {len(val)} câu trên {len(pool)} điều, {len(vrow['chunks'])} khoản")


def make_batches(rows: list[dict], epoch: int, size: int = BATCH) -> list[list[dict]]:
    r = random.Random(D.SEED + epoch)
    rows = [x | {"hard": r.choice(x["neg"])} for x in rows if x["neg"]]
    r.shuffle(rows)
    return [rows[i:i + size] for i in range(0, len(rows) - size + 1, size)]


def allowed(batch: list[dict]) -> np.ndarray:
    """(câu, đoạn) được đưa vào so sánh; cột là các đoạn đúng rồi đến các đoạn sai khó.

    Bỏ ô mà đoạn kia thật ra cũng thuộc một điều luật đúng của câu này, trừ chính đoạn đúng của nó.
    """
    arts = [x["article"] for x in batch] + [x["hard"]["article"] for x in batch]
    return np.array([[j == i or a not in x["gold"] for j, a in enumerate(arts)] for i, x in enumerate(batch)])


def loss_fn(q, p, mask, scale: float = SCALE):
    import torch
    s = (q @ p.T * scale).masked_fill(~mask, float("-inf"))
    return torch.nn.functional.cross_entropy(s, torch.arange(len(q)))


def train(epochs: int) -> None:
    import torch

    torch.manual_seed(D.SEED)
    model = load_model(BASE, MAX_LEN)
    model.eval()  # tắt dropout: hai lần embed của GradCache phải ra cùng một vector
    for p in model[0].auto_model.embeddings.parameters():
        p.requires_grad = False  # bảng từ 250.000 dòng: giữ nguyên cho nhẹ và đỡ học vẹt
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=LR, weight_decay=0.01)
    rows = json.loads((WORK / "pairs.json").read_text(encoding="utf-8"))
    total = epochs * len(make_batches(rows, 0))
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: min((s + 1) / (WARMUP * total), (total - s) / ((1 - WARMUP) * total)))

    def embed(texts: list[str]):
        f = model.tokenizer(texts, padding=True, truncation=True, max_length=MAX_LEN, return_tensors="pt")
        return torch.nn.functional.normalize(model(dict(f))["sentence_embedding"], dim=1)

    t0, step = time.time(), 0
    for ep in range(1, epochs + 1):
        losses = []
        for batch in make_batches(rows, ep):
            texts = (["query: " + x["query"] for x in batch] + ["passage: " + x["pos"] for x in batch]
                     + ["passage: " + x["hard"]["text"] for x in batch])
            order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
            parts = [order[i:i + MINI] for i in range(0, len(order), MINI)]
            with torch.no_grad():
                emb = torch.empty(len(texts), model.get_sentence_embedding_dimension())
                for idx in parts:
                    emb[idx] = embed([texts[i] for i in idx])
            emb.requires_grad_(True)
            loss = loss_fn(emb[:len(batch)], emb[len(batch):], torch.from_numpy(allowed(batch)))
            loss.backward()
            for idx in parts:
                (embed([texts[i] for i in idx]) * emb.grad[idx]).sum().backward()
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            opt.step()
            sched.step()
            opt.zero_grad()
            step += 1
            losses.append(loss.item())
            if step % 5 == 0:
                print(f"lượt {ep}, bước {step}/{total}, loss {np.mean(losses[-5:]):.3f}, {time.time() - t0:.0f}s", flush=True)
        model.save(str(MODELS_DIR / f"e5-small-ft-ep{ep}"))
        print(f"xong lượt {ep}, loss trung bình {np.mean(losses):.3f}", flush=True)


def check(names: list[str]) -> None:
    """R@5 và MRR@10 của riêng dense trên phần kiểm tra, kho thu nhỏ."""
    from legal_rag import evaluate as E

    v = json.loads((WORK / "val.json").read_text(encoding="utf-8"))
    owners = np.array([a for a, _ in v["chunks"]])
    texts = ["passage: " + t for _, t in v["chunks"]]
    qids = list(v["queries"])
    for n in names:
        f = WORK / f"val_{n}.npz"
        if not f.exists():
            m = load_model(BASE if n == "base" else f"{NAME}-ep{n}", 512)
            kw = dict(normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
            np.savez(f, q=m.encode(["query: " + v["queries"][q] for q in qids], batch_size=64, **kw),
                     p=m.encode(texts, batch_size=16, **kw))
        z = np.load(f)
        s = z["q"] @ z["p"].T
        run = {}
        for q, r in zip(qids, s):
            seen = dict.fromkeys(owners[np.argsort(-r, kind="stable")].tolist())
            run[q] = list(seen)[:100]
        r = E.evaluate(run, v["qrels"])
        print(n, {k: round(x, 4) for k, x in r.items()}, flush=True)


def main() -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pairs")
    t = sub.add_parser("train")
    t.add_argument("--epochs", type=int, default=3)
    c = sub.add_parser("check")
    c.add_argument("names", nargs="+")
    a = p.parse_args()
    if a.cmd == "pairs":
        make_pairs()
    elif a.cmd == "train":
        train(a.epochs)
    else:
        check(a.names)


if __name__ == "__main__":
    main()
