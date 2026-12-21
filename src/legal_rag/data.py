"""Đọc và chuẩn hoá dữ liệu Zalo Legal Text Retrieval.

Mọi phần khác của dự án chỉ đọc dữ liệu qua module này, để nếu định dạng nguồn
thay đổi thì chỉ phải sửa ở một chỗ.

Schema đã xác nhận (bản GreenNode, revision lưu trong data/raw/greennode/REVISION):
    corpus.jsonl      _id, title, text      _id dạng "<số hiệu văn bản>+<số điều>",
                                            ví dụ "47/2011/tt-bca+7"; title là tiêu đề
                                            điều ("Điều 7. ..."), KHÔNG phải tên văn bản.
                                            357 điều có text rỗng, nội dung nằm trong
                                            title => luôn dùng title + text.
    queries.jsonl     _id, text             chứa cả câu hỏi train lẫn test
    qrels/*.jsonl     query-id, corpus-id, score

Các split của dự án:
    train  qrels/train.jsonl trừ dev và trừ 24 câu hỏi cũng có trong test
    dev    ~20% câu hỏi train, chia theo nhóm điều luật, seed=42 (xem make_splits)
    test   qrels/test.jsonl, giữ nguyên để so được với MTEB
Danh sách id của mỗi split được lưu ở data/processed/splits/<split>.txt.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw" / "greennode"
PROCESSED_DIR = ROOT / "data" / "processed"
SPLITS_DIR = PROCESSED_DIR / "splits"

SPLITS = ("train", "dev", "test")
DEV_FRACTION = 0.2
SEED = 42


@dataclass(frozen=True)
class Article:
    id: str          # "47/2011/tt-bca+7"
    doc_id: str      # "47/2011/tt-bca"  (số hiệu văn bản)
    article_no: str  # "7"
    title: str       # "Điều 7. ..."
    text: str


def split_article_id(article_id: str) -> tuple[str, str]:
    """'47/2011/tt-bca+7' -> ('47/2011/tt-bca', '7')."""
    doc_id, _, article_no = article_id.rpartition("+")
    return doc_id, article_no


def _read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def canonical_doc_id(doc_id: str) -> str:
    """Gộp các cách viết khác của 'nđ' (nghị định): 'nð' (chữ eth) và 'nd'."""
    return doc_id.replace("ð", "đ").replace("/nd-", "/nđ-")


@cache
def load_corpus(drop_aliases: bool = True) -> dict[str, Article]:
    """Kho điều luật, khoá là id điều luật.

    drop_aliases=True bỏ các điều của văn bản có mặt hai lần dưới id viết khác
    (ví dụ '155/2020/nd-cp' và '155/2020/nđ-cp': 5 nghị định, 490 điều, nội dung
    giống hệt). Qrels chỉ dùng bản 'nđ-cp', nên giữ bản kia thì tìm ra nó vẫn bị
    chấm sai. Văn bản chỉ có một cách viết thì giữ nguyên id.
    """
    rows = _read_jsonl(RAW_DIR / "corpus.jsonl")
    if drop_aliases:
        doc_ids = {split_article_id(r["_id"])[0] for r in rows}
        aliases = {d for d in doc_ids if canonical_doc_id(d) != d and canonical_doc_id(d) in doc_ids}
        rows = [r for r in rows if split_article_id(r["_id"])[0] not in aliases]
    corpus: dict[str, Article] = {}
    for row in rows:
        doc_id, article_no = split_article_id(row["_id"])
        corpus[row["_id"]] = Article(
            id=row["_id"],
            doc_id=doc_id,
            article_no=article_no,
            title=row.get("title") or "",
            text=row.get("text") or "",
        )
    return corpus


@cache
def _all_queries() -> dict[str, str]:
    return {row["_id"]: row["text"] for row in _read_jsonl(RAW_DIR / "queries.jsonl")}


@cache
def _raw_qrels(source: str) -> dict[str, dict[str, int]]:
    """source: 'train' hoặc 'test' (tên file gốc)."""
    qrels: dict[str, dict[str, int]] = {}
    for row in _read_jsonl(RAW_DIR / "qrels" / f"{source}.jsonl"):
        qrels.setdefault(row["query-id"], {})[row["corpus-id"]] = int(row["score"])
    return qrels


def _group_by_shared_articles(qrels: dict[str, dict[str, int]]) -> list[list[str]]:
    """Nhóm các câu hỏi có chung ít nhất một điều luật đúng (union-find)."""
    parent = {q: q for q in qrels}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    owner: dict[str, str] = {}
    for q, arts in qrels.items():
        for a in arts:
            if a in owner:
                parent[find(q)] = find(owner[a])
            else:
                owner[a] = q
    groups: dict[str, list[str]] = {}
    for q in sorted(qrels):
        groups.setdefault(find(q), []).append(q)
    return list(groups.values())


def make_splits(overwrite: bool = False) -> dict[str, list[str]]:
    """Tách dev khỏi train (seed=42) và lưu danh sách id ra file.

    Chạy một lần ở giai đoạn 0. Không ghi đè file đã có trừ khi overwrite=True,
    để split không bị thay đổi ngầm giữa các thí nghiệm.
    """
    if not overwrite and all((SPLITS_DIR / f"{s}.txt").exists() for s in SPLITS):
        return {s: split_ids(s) for s in SPLITS}

    raw_train, raw_test = _raw_qrels("train"), _raw_qrels("test")
    test = sorted(raw_test)
    # 24 câu hỏi nằm ở cả qrels train lẫn test (đáp án bị chia đôi). Loại khỏi
    # train/dev để không lộ câu hỏi của test khi fine-tune.
    train_all = sorted(q for q in raw_train if q not in raw_test)

    # Bản MTEB chia train/test theo điều luật (không điều đúng nào của test có
    # trong train). Chia dev theo cùng cách: gom các câu hỏi dùng chung điều luật
    # thành nhóm, rồi rút ngẫu nhiên cả nhóm vào dev đến khi đủ ~20% câu hỏi.
    groups = _group_by_shared_articles({q: raw_train[q] for q in train_all})
    random.Random(SEED).shuffle(groups)
    target = round(len(train_all) * DEV_FRACTION)
    dev_set: set[str] = set()
    for g in groups:
        if len(dev_set) >= target:
            break
        dev_set.update(g)
    dev = sorted(dev_set)
    train = [q for q in train_all if q not in dev_set]

    SPLITS_DIR.mkdir(parents=True, exist_ok=True)
    out = {"train": train, "dev": dev, "test": test}
    for name, ids in out.items():
        (SPLITS_DIR / f"{name}.txt").write_text("\n".join(ids) + "\n", encoding="utf-8")
    split_ids.cache_clear()
    return out


@cache
def split_ids(split: str) -> list[str]:
    if split not in SPLITS:
        raise ValueError(f"split phải là một trong {SPLITS}, nhận được {split!r}")
    path = SPLITS_DIR / f"{split}.txt"
    if not path.exists():
        raise FileNotFoundError(f"{path} chưa có — chạy legal_rag.data.make_splits() trước")
    return path.read_text(encoding="utf-8").split()


def load_queries(split: str) -> dict[str, str]:
    """Câu hỏi của một split: {query_id: text}."""
    allq = _all_queries()
    return {qid: allq[qid] for qid in split_ids(split)}


def load_qrels(split: str) -> dict[str, dict[str, int]]:
    """Đáp án của một split: {query_id: {article_id: score}}."""
    source = "test" if split == "test" else "train"
    raw = _raw_qrels(source)
    return {qid: raw[qid] for qid in split_ids(split)}


if __name__ == "__main__":
    splits = make_splits()
    print({k: len(v) for k, v in splits.items()})
