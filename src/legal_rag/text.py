"""Tách từ tiếng Việt cho BM25.

Hai cách tách:
    syllable  tách theo âm tiết: "người lao động" -> ["người", "lao", "động"]
    pyvi      gom âm tiết thành từ: "người lao động" -> ["người", "lao_động"]

Cả hai đều chuẩn NFC, chữ thường, bỏ dấu câu. Kết quả tách từ của corpus được lưu
cache ở data/processed/tokens/<tên>.jsonl vì pyvi mất vài phút cho cả kho.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable

from legal_rag import data as D

_WORD = re.compile(r"\w+")
TOKENS_DIR = D.PROCESSED_DIR / "tokens"


def normalize(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def tok_syllable(text: str) -> list[str]:
    return _WORD.findall(normalize(text).lower())


def tok_pyvi(text: str) -> list[str]:
    from pyvi import ViTokenizer  # import chậm, chỉ nạp khi cần

    # pyvi dùng chữ hoa làm đặc trưng nên chạy trên văn bản gốc, sau đó mới hạ chữ thường
    out = []
    for t in ViTokenizer.tokenize(normalize(text)).split():
        t = t.lower()
        if _WORD.search(t):
            out.append(t)
    return out


def expand_compounds(tokens: list[str]) -> list[str]:
    """Giữ từ ghép và thêm các âm tiết của nó: ["lao_động"] -> ["lao_động", "lao", "động"]."""
    out = []
    for t in tokens:
        out.append(t)
        if "_" in t:
            out.extend(p for p in t.split("_") if p)
    return out


def tok_pyvi_syl(text: str) -> list[str]:
    return expand_compounds(tok_pyvi(text))


TOKENIZERS: dict[str, Callable[[str], list[str]]] = {
    "syllable": tok_syllable,
    "pyvi": tok_pyvi,
    "pyvi_syl": tok_pyvi_syl,
}
# tokenizer suy ra từ cache của tokenizer khác, khỏi chạy lại pyvi
_DERIVED = {"pyvi_syl": ("pyvi", expand_compounds)}


def article_text(a: D.Article) -> str:
    """Nội dung được index của một điều luật: title + text (356 điều có text rỗng)."""
    return f"{a.title}\n{a.text}"


def tokenize_corpus(name: str, corpus: dict[str, D.Article]) -> dict[str, list[str]]:
    """Tách từ cả kho, có cache. Cache chứa mọi điều của corpus gốc (kể cả alias)."""
    return tokenize_texts(name, {a.id: article_text(a) for a in corpus.values()}, name)


def tokenize_texts(name: str, texts: dict[str, str], cache_name: str) -> dict[str, list[str]]:
    """Tách từ {id: văn bản} bằng tokenizer `name`, cache ở tokens/<cache_name>.jsonl."""
    if name in _DERIVED:
        src, f = _DERIVED[name]
        src_cache = src + cache_name.removeprefix(name)
        return {i: f(toks) for i, toks in tokenize_texts(src, texts, src_cache).items()}
    path = TOKENS_DIR / f"{cache_name}.jsonl"
    cached: dict[str, list[str]] = {}
    if path.exists():
        with path.open(encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                cached[row["id"]] = row["t"].split(" ") if row["t"] else []
    missing = [i for i in texts if i not in cached]
    if missing:
        tok = TOKENIZERS[name]
        TOKENS_DIR.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            for i, tid in enumerate(missing, 1):
                toks = tok(texts[tid])
                cached[tid] = toks
                f.write(json.dumps({"id": tid, "t": " ".join(toks)}, ensure_ascii=False) + "\n")
                if i % 5000 == 0:
                    print(f"  [{name}] đã tách {i}/{len(missing)} văn bản", flush=True)
    return {i: cached[i] for i in texts}


def doc_frequency(docs: Iterable[list[str]]) -> tuple[Counter, int]:
    df: Counter = Counter()
    n = 0
    for toks in docs:
        df.update(set(toks))
        n += 1
    return df, n


def stopwords_by_df(docs: dict[str, list[str]], min_df_ratio: float) -> set[str]:
    """Stopword = từ xuất hiện trong ít nhất min_df_ratio số điều luật.

    Lấy từ chính dữ liệu thay vì một danh sách có sẵn, để biết chắc vì sao một từ bị bỏ.
    """
    df, n = doc_frequency(docs.values())
    return {t for t, c in df.items() if c / n >= min_df_ratio}
