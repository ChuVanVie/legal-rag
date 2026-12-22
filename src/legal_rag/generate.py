"""Sinh câu trả lời có trích dẫn từ các điều luật tìm được (giai đoạn 5).

Mỗi điều luật trong ngữ cảnh được đánh số [1], [2]… Model trả về JSON gồm câu trả lời và danh sách số nguồn
đã dùng, nên trích dẫn luôn quy được về đúng article_id mà không phải tách chuỗi.

Mọi response được lưu ở data/processed/generation/<model>.jsonl theo hash của request: chạy lại
không tốn tiền, đổi prompt hay ngữ cảnh thì tự gọi lại. Không bật model dự phòng khi bị từ chối
(`fallbacks`), để số đo luôn thuộc về đúng một model.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from collections import Counter
from dataclasses import dataclass

from pydantic import BaseModel, Field

from legal_rag import data as D
from legal_rag.chunking import doc_label, parse
from legal_rag.text import tok_syllable

GEN_DIR = D.PROCESSED_DIR / "generation"
MODEL = "claude-opus-5-5"
# USD cho 1 triệu token (vào, ra). Haiku 5.5: giá cho prompt đến 100.000 token.
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-opus-5-6": (4.0, 20.0), "claude-haiku-5-5": (0.1, 0.5),
          "gemma-4-e4b-q4": (0.0, 0.0)}  # chạy trên máy, xem local_llm.py
SKIP_MARK = "[… lược bớt các khoản khác …]"

SYSTEM = """Bạn trả lời câu hỏi pháp luật Việt Nam, chỉ dựa trên các điều luật được cung cấp trong thẻ <nguon>.

- Chỉ nêu những gì có trong nguồn. Không dùng kiến thức bên ngoài, kể cả khi bạn biết câu trả lời.
- Trả lời thẳng vào câu hỏi trước, rồi nêu điều kiện hoặc ngoại lệ nếu nguồn có. Viết ngắn gọn, bằng tiếng Việt.
- Sau mỗi ý, ghi căn cứ dạng [Văn bản – Điều], ví dụ [Nghị định 100/2019/NĐ-CP – Điều 5].
- Nếu nguồn không đủ để trả lời, đặt found = false, nói rõ là không tìm thấy quy định phù hợp trong các điều luật được cung cấp, và để citations rỗng.
- citations là số thứ tự của những nguồn thật sự dùng làm căn cứ.
- Dòng "[… lược bớt các khoản khác …]" nghĩa là điều luật còn nội dung không được đưa vào. Nếu câu trả lời có thể nằm ở phần đó, hãy nói rõ."""


class Answer(BaseModel):
    answer: str
    found: bool = Field(description="false nếu nguồn không đủ để trả lời")
    citations: list[int] = Field(description="số thứ tự các nguồn đã dùng")


@dataclass
class Generated:
    status: str            # "ok" hoặc stop_reason khi không có kết quả dùng được
    answer: str
    found: bool
    cited: list[str]       # article_id
    invalid_citations: int  # số nguồn không tồn tại
    input_tokens: int
    output_tokens: int
    seconds: float

    def cost(self, model: str) -> float:
        i, o = PRICES[model]
        return (self.input_tokens * i + self.output_tokens * o) / 1e6


def fit_article(a: D.Article, query: str, max_words: int) -> str:
    """Nội dung điều luật trong ngân sách max_words âm tiết: điều dài chỉ giữ các khoản khớp câu hỏi nhất.

    Các khoản được giữ nguyên thứ tự gốc, chỗ bị bỏ có đánh dấu. Khoản khớp nhất luôn được giữ trọn.
    """
    if len(a.text.split()) <= max_words:
        return a.text
    intro, khoans = parse(a.text)
    if khoans:
        parts = [k.text() for k in khoans]
    else:
        parts, intro = [p for p in a.text.split("\n") if p.strip()], ""
    toks = [set(tok_syllable(p)) for p in parts]
    df = Counter(t for s in toks for t in s)
    q = set(tok_syllable(query))
    score = [sum(math.log(1 + len(parts) / df[t]) for t in q & s) for s in toks]
    left, keep = max_words - len(intro.split()), set()
    for i in sorted(range(len(parts)), key=lambda i: -score[i]):
        n = len(parts[i].split())
        if not keep or n <= left:
            keep.add(i)
            left -= n
    out, skipped = ([intro] if intro else []), False
    for i, p in enumerate(parts):
        if i in keep:
            out.append(p)
        elif not skipped or out[-1] != SKIP_MARK:
            out.append(SKIP_MARK)
            skipped = True
    return "\n".join(out)


def build_prompt(query: str, articles: list[D.Article], max_words: int = 1200) -> str:
    blocks = [
        f'<nguon so="{i}" van_ban="{doc_label(a.doc_id)}">\n{a.title}\n{fit_article(a, query, max_words)}\n</nguon>'
        for i, a in enumerate(articles, 1)
    ]
    return "\n\n".join(blocks) + f"\n\n<cau_hoi>{query}</cau_hoi>"


class CachedClient:
    """messages.parse có cache trên đĩa. Client của SDK chỉ được tạo khi thật sự phải gọi API."""

    def __init__(self, model: str, client=None, effort: str = "medium", max_tokens: int = 16000):
        self.model, self.effort, self.max_tokens = model, effort, max_tokens
        self._client = client
        self.path = GEN_DIR / f"{model}.jsonl"
        self.cache = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                self.cache[r["key"]] = r
        self.api_calls = 0

    def key(self, system: str, prompt: str, schema: type[BaseModel]) -> str:
        req = [self.model, self.effort, self.max_tokens, system, prompt, schema.model_json_schema()]
        return hashlib.sha256(json.dumps(req, ensure_ascii=False, sort_keys=True).encode()).hexdigest()

    def ask(self, system: str, prompt: str, schema: type[BaseModel]) -> dict:
        k = self.key(system, prompt, schema)
        if k in self.cache:
            return self.cache[k]
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic()
        t0 = time.perf_counter()
        r = self._client.messages.parse(
            model=self.model, max_tokens=self.max_tokens, system=system,
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": self.effort}, output_format=schema,
        )
        self.api_calls += 1
        ok = r.stop_reason == "end_turn" and r.parsed_output is not None
        row = {
            "key": k, "status": "ok" if ok else str(r.stop_reason),
            "output": r.parsed_output.model_dump() if ok else None,
            "input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens,
            "seconds": round(time.perf_counter() - t0, 2),
        }
        if ok:  # lỗi không vào cache, để lần sau thử lại
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            self.cache[k] = row
        return row


def generate(client: CachedClient, query: str, articles: list[D.Article], max_words: int = 1200) -> Generated:
    row = client.ask(SYSTEM, build_prompt(query, articles, max_words), Answer)
    o = row["output"] or {"answer": "", "found": False, "citations": []}
    nums = list(dict.fromkeys(o["citations"]))
    valid = [n for n in nums if 1 <= n <= len(articles)]
    return Generated(row["status"], o["answer"], o["found"], [articles[n - 1].id for n in valid],
                     len(nums) - len(valid), row["input_tokens"], row["output_tokens"], row["seconds"])
