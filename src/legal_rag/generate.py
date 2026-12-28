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
import re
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


SYSTEM_V2 = """Bạn trả lời câu hỏi pháp luật Việt Nam, chỉ dựa trên các điều luật trong thẻ <nguon>. Không dùng kiến thức bên ngoài.

Làm theo thứ tự:
1. quotes: chép nguyên văn những câu trong nguồn trả lời trực tiếp câu hỏi, từng chữ như trong nguồn. Với mức phạt, chép cả câu nêu số tiền ở đầu khoản lẫn điểm nêu hành vi trong chính khoản đó. Nếu một điều có nhiều khoản gần giống nhau, chọn khoản nói đúng đối tượng và tình huống được hỏi.
2. found: true chỉ khi quotes thật sự trả lời được câu hỏi. Nguồn cùng chủ đề nhưng không trả lời câu hỏi thì found = false và quotes rỗng.
3. answer: viết câu trả lời đầy đủ, chỉ dùng nội dung trong quotes. Trả lời thẳng câu hỏi trước, rồi nêu điều kiện, ngoại lệ và đối tượng áp dụng (ví dụ xe máy hay ô tô). Hành vi bị xử phạt nghĩa là không được làm. Sau mỗi ý ghi số nguồn trong ngoặc vuông, ví dụ [1]. Nếu found = false, nói là không tìm thấy quy định phù hợp trong các điều luật được cung cấp."""


class Quote(BaseModel):
    source: int = Field(description="số thứ tự nguồn")
    text: str = Field(description="đoạn chép nguyên văn")


class AnswerV2(BaseModel):
    quotes: list[Quote]
    found: bool
    answer: str


SYSTEM_V3 = """Bạn trả lời câu hỏi pháp luật Việt Nam, chỉ dựa trên các điều luật trong thẻ <nguon>. Không dùng kiến thức bên ngoài.

Làm theo thứ tự:
1. asked: ghi ngắn gọn câu hỏi hỏi về ai hoặc cái gì (ví dụ xe máy hay ô tô, người lái hay nhân viên phục vụ, khiếu nại hay tố cáo) và cần biết điều gì.
2. quotes: chép nguyên văn những câu trong nguồn liên quan nhất, từng chữ như trong nguồn, nhiều nhất 4 đoạn, mỗi đoạn chỉ gồm phần cần thiết. Với mức phạt, chép cả câu nêu số tiền ở đầu khoản lẫn điểm nêu hành vi trong chính khoản đó. Với mỗi đoạn:
   - applies_to: đoạn này áp dụng cho ai hoặc cái gì, xem cả tên điều luật.
   - matches: true chỉ khi applies_to đúng với asked và đoạn này trả lời điều được hỏi. Cùng chủ đề nhưng khác đối tượng, khác hành vi hoặc khác thủ tục thì là false.
3. answer: viết câu trả lời đầy đủ, chỉ dùng các đoạn có matches = true. Trả lời thẳng câu hỏi trước, rồi nêu điều kiện, ngoại lệ. Hành vi bị xử phạt nghĩa là không được làm. Sau mỗi ý ghi số nguồn trong ngoặc vuông, ví dụ [1]. Nếu không có đoạn nào matches = true, nói là không tìm thấy quy định phù hợp trong các điều luật được cung cấp."""
REFUSAL = "Không tìm thấy quy định phù hợp trong các điều luật được cung cấp."


class QuoteV3(BaseModel):
    source: int = Field(description="số thứ tự nguồn")
    text: str = Field(description="đoạn chép nguyên văn")
    applies_to: str = Field(description="đoạn này áp dụng cho ai hoặc cái gì")
    matches: bool = Field(description="đúng đối tượng và trả lời được điều được hỏi")


class AnswerV3(BaseModel):
    asked: str
    quotes: list[QuoteV3] = Field(max_length=4)
    answer: str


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
    quotes: list[dict] | None = None  # chỉ có ở prompt v2, v3: {source, text, valid}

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


def fit_diem(a: D.Article, query: str, max_words: int) -> str:
    """Như fit_article nhưng chọn đến từng điểm: mỗi điểm được giữ luôn đi kèm dòng dẫn của khoản
    (nơi ghi mức phạt), để model không ghép nhầm mức phạt của khoản khác."""
    if len(a.text.split()) <= max_words:
        return a.text
    intro, khoans = parse(a.text)
    units = [(i, j) for i, k in enumerate(khoans) for j in (range(len(k.diem)) if k.diem else [-1])]
    if not units:
        return fit_article(a, query, max_words)
    own = [set(tok_syllable(khoans[i].diem[j] if j >= 0 else khoans[i].lead)) for i, j in units]
    df = Counter(t for s in own for t in s)
    q = set(tok_syllable(query))
    score = [sum(math.log(1 + len(units) / df[t]) for t in q & s) for s in own]
    left, keep = max_words - len(intro.split()), set()
    for u in sorted(range(len(units)), key=lambda u: -score[u]):
        i, j = units[u]
        n = len(khoans[i].diem[j].split()) if j >= 0 else 0
        if not any(x == i for x, _ in keep):
            n += len(khoans[i].lead.split())
        if not keep or n <= left:
            keep.add((i, j))
            left -= n
    out = [intro] if intro else []
    for i, k in enumerate(khoans):
        js = [j for x, j in sorted(keep) if x == i]
        if not js:
            if not out or out[-1] != SKIP_MARK:
                out.append(SKIP_MARK)
            continue
        out.append(k.lead)
        for j in range(len(k.diem)):
            if j in js:
                out.append(k.diem[j])
            elif out[-1] != "[…]":
                out.append("[…]")
    return "\n".join(out)


def build_prompt(query: str, articles: list[D.Article], max_words: int = 1200, fit=fit_article, pick: str = "") -> str:
    """pick: câu dùng để chọn khoản, điểm của điều dài, khi khác câu hỏi (xem everyday.py)."""
    blocks = [
        f'<nguon so="{i}" van_ban="{doc_label(a.doc_id)}">\n{a.title}\n{fit(a, pick or query, max_words)}\n</nguon>'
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


def _norm(s: str) -> str:
    return " ".join(re.findall(r"\w+", s.casefold()))


MARK = r"(?:\d{1,2}|[a-zđ]{1,2})[.)]\s+"  # ký hiệu khoản, điểm ở đầu dòng: "3. ", "đ) "


def quote_in_source(quote: str, source: str) -> bool:
    """Đoạn chép có thật trong nguồn không. Từng dòng phải trùng từng chữ, trừ ký hiệu khoản, điểm (model hay gõ sai).
    Được bỏ bớt dòng ở giữa, nhưng các dòng đi sau dòng dẫn của một khoản phải thuộc đúng khoản đó:
    ghép mức phạt của khoản này với hành vi của khoản khác là sai."""
    bare = lambda s: _norm(re.sub(rf"^\s*{MARK}", "", s))  # noqa: E731
    has = lambda part, whole: f" {part} " in f" {whole} "  # noqa: E731  # trùng trọn từ
    if not bare(quote):
        return False
    if has(_norm(quote), _norm(source)):  # chép liền một mạch
        return True
    blocks: list[list[str]] = [[]]  # blocks[0]: tên điều và phần trước khoản 1
    for line in source.split("\n"):
        if re.match(r"\s*\d{1,2}\.\s", line):
            blocks.append([])
        blocks[-1].append(line)
    texts = [(_norm("\n".join(b)), " ".join(map(bare, b))) for b in blocks]
    leads = [bare(b[0]) if b else "" for b in blocks]
    lines = [x for x in re.split(r"\n|\.\.\.|…", re.sub(r"\[[^\]\n]*(?:…|\.\.\.)[^\]\n]*\]", "\n", quote)) if _norm(x)]
    now: set[int] = set()  # các khoản có thể đang được chép
    for x in lines:
        n, m = _norm(x), bare(x)
        at = {i for i, (full, plain) in enumerate(texts) if has(n, full) or (m and has(m, plain))}
        if not at:
            return False
        lead = {i for i in at if i and (has(m, leads[i]) or (leads[i] and m.startswith(leads[i])))}
        if lead:
            now = lead
        elif at != {0} and now:
            now &= at
            if not now:
                return False
    return bool(lines)


def generate_v2(client: CachedClient, query: str, articles: list[D.Article], max_words: int = 1200) -> Generated:
    """Model chép bằng chứng trước, trả lời sau. Code kiểm từng đoạn chép có thật trong nguồn không,
    và thay số nguồn [1] bằng tên điều luật nên phần căn cứ không thể ghi nhầm số điều."""
    row = client.ask(SYSTEM_V2, build_prompt(query, articles, max_words, fit_diem), AnswerV2)
    o = row["output"] or {"quotes": [], "found": False, "answer": ""}
    return _from_quotes(row, o, query, articles, max_words)


def generate_v3(client: CachedClient, query: str, articles: list[D.Article], max_words: int = 1200, pick: str = "") -> Generated:
    """Như v2, thêm bước đối chiếu đối tượng cho từng đoạn chép. Có trả lời hay không do code quyết định:
    phải có đoạn khớp, và mọi đoạn khớp đều có thật trong nguồn, nếu không thì từ chối, kể cả khi model
    vẫn viết câu trả lời (một đoạn bịa là đủ để câu trả lời nêu sai mức phạt, docs/05 mục G10). Model tự viết "không tìm thấy" cũng tính là từ chối."""
    row = client.ask(SYSTEM_V3, build_prompt(query, articles, max_words, fit_diem, pick), AnswerV3)
    if row["output"] is None:
        return _from_quotes(row, {"quotes": [], "found": False, "answer": ""}, pick or query, articles, max_words)
    g = _from_quotes(row, row["output"] | {"found": True}, pick or query, articles, max_words)
    used = [q["valid"] for q in g.quotes if q["matches"]]
    if _norm(g.answer).startswith(_norm(REFUSAL)) or not used or not all(used):
        g.found, g.answer, g.cited, g.invalid_citations = False, REFUSAL, [], 0
    return g


def _from_quotes(row: dict, o: dict, query: str, articles: list[D.Article], max_words: int) -> Generated:
    shown = [f"{a.title}\n{fit_diem(a, query, max_words)}" for a in articles]
    ok = lambda n: 1 <= n <= len(articles)  # noqa: E731
    quotes = [q | {"valid": ok(q["source"]) and quote_in_source(q["text"], shown[q["source"] - 1])} for q in o["quotes"]]
    inline = [int(n) for g in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", o["answer"]) for n in g.split(",")]
    nums = list(dict.fromkeys(inline + [q["source"] for q in quotes if q.get("matches", True)])) if o["found"] else []

    def label(m: re.Match) -> str:
        ns = [int(n) for n in m[1].split(",")]
        return "[" + "; ".join(f"{doc_label(articles[n - 1].doc_id)} – {articles[n - 1].title.split('.')[0]}"
                               if ok(n) else f"nguồn {n} không tồn tại" for n in ns) + "]"

    answer = re.sub(r"\[(\d+(?:\s*,\s*\d+)*)\]", label, o["answer"])
    return Generated(row["status"], answer, o["found"], [articles[n - 1].id for n in nums if ok(n)],
                     sum(not ok(n) for n in nums), row["input_tokens"], row["output_tokens"], row["seconds"], quotes)


def generate(client: CachedClient, query: str, articles: list[D.Article], max_words: int = 1200) -> Generated:
    row = client.ask(SYSTEM, build_prompt(query, articles, max_words), Answer)
    o = row["output"] or {"answer": "", "found": False, "citations": []}
    nums = list(dict.fromkeys(o["citations"]))
    valid = [n for n in nums if 1 <= n <= len(articles)]
    return Generated(row["status"], o["answer"], o["found"], [articles[n - 1].id for n in valid],
                     len(nums) - len(valid), row["input_tokens"], row["output_tokens"], row["seconds"])


# prompt -> (hàm sinh, cách rút gọn điều luật, số âm tiết mặc định cho mỗi điều). v3 được chọn, xem docs/05 mục G3.
PROMPTS = {"v1": (generate, fit_article, 1200), "v2": (generate_v2, fit_diem, 400), "v3": (generate_v3, fit_diem, 400)}
