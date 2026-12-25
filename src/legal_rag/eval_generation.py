"""Đánh giá sinh câu trả lời (docs/03 phần B): trích dẫn, bám nguồn, đúng câu hỏi, biết từ chối.

    # xem số lần gọi và chi phí ước tính, không gọi API
    uv run python -m legal_rag.eval_generation E37 --n 100 --k 5
    # chạy thật (tốn tiền)
    uv run python -m legal_rag.eval_generation E37 --n 100 --k 5 --yes-spend
    # miễn phí, model chạy trên máy, không giám khảo
    uv run python -m legal_rag.eval_generation E37 --n 3 --refusal 2 --k 3 --model gemma-4-e4b-q4 --judge none

Ngữ cảnh lấy từ run.json đã có của một thí nghiệm retrieval trên dev, nên không phải chạy lại retrieval.
Hai nhóm câu hỏi:
    thường    top k điều luật như hệ thống thật
    từ chối   --refusal câu, bỏ hết đáp án đúng khỏi danh sách rồi lấy top k còn lại. Khó hơn đưa điều
              luật ngẫu nhiên, vì các điều còn lại vẫn rất giống câu hỏi. qrels có thể thiếu đáp án,
              nên trả lời được ở nhóm này chưa chắc là bịa: cần đọc tay các ca đó.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import random
import statistics as st
from typing import Literal

from pydantic import BaseModel

from legal_rag import data as D
from legal_rag.experiment import RUNS_DIR, latest_run_dir, load_run
from legal_rag.generate import MODEL, PRICES, PROMPTS, SYSTEM, CachedClient, Generated, build_prompt
from legal_rag.local_llm import LOCAL_MODELS, LocalAPI

JUDGE_MODEL = "claude-haiku-5-5"
JUDGE_SYSTEM = """Bạn chấm câu trả lời của một hệ thống hỏi đáp pháp luật. Bạn nhận các nguồn, câu hỏi và câu trả lời.
Viết reason trước, rồi mới cho điểm. Chỉ so với nguồn, không dùng kiến thức riêng về pháp luật.

faithfulness (bám nguồn):
2 = mọi khẳng định đều có trong nguồn; 1 = có chi tiết nhỏ không có trong nguồn; 0 = có thông tin bịa hoặc trái với nguồn.
relevance (đúng câu hỏi):
2 = trả lời trực tiếp và đủ ý chính; 1 = chỉ trả lời một phần; 0 = lạc đề hoặc không trả lời."""


class Verdict(BaseModel):
    reason: str
    faithfulness: Literal[0, 1, 2]
    relevance: Literal[0, 1, 2]


def citation_scores(cited: list[str], gold: set[str]) -> dict[str, float]:
    hit = len(set(cited) & gold)
    return {"hit": float(hit > 0), "precision": hit / len(cited) if cited else 0.0, "recall": hit / len(gold)}


def make_cases(run: dict, qrels: dict, n: int, n_refusal: int, k: int, seed: int = D.SEED, skip: int = 0, order: str = "rank") -> list[dict]:
    ids = sorted(qrels)
    random.Random(seed).shuffle(ids)
    ids = ids[skip:]
    cases = [{"qid": q, "kind": "normal", "ctx": run[q][:k]} for q in ids[:n]]
    # chỉ lấy câu có đáp án trong top k: nếu không, bỏ đáp án đi thì ngữ cảnh y hệt nhóm thường và bị tính hai lần
    found = [q for q in ids if set(run[q][:k]) & set(qrels[q])]
    cases += [{"qid": q, "kind": "refusal", "ctx": [d for d in run[q] if d not in qrels[q]][:k]} for q in found[:n_refusal]]
    # reverse: cùng các điều luật đó, điều được xếp hạng cao nhất nằm cuối, sát câu hỏi
    return cases if order == "rank" else [c | {"ctx": c["ctx"][::-1]} for c in cases]


def summarize(rows: list[dict], model: str, judge_model: str) -> dict:
    """Câu lỗi (hết token, JSON hỏng) vẫn nằm trong mẫu số và tính là sai: người dùng không nhận được câu trả lời."""
    normal = [r for r in rows if r["kind"] == "normal"]
    ref = [r for r in rows if r["kind"] == "refusal"]
    judged = [r for r in normal if r.get("verdict")]
    has_gold = [r for r in normal if r["gold_in_context"]]
    mean = lambda xs: round(st.mean(xs), 4) if xs else None  # noqa: E731
    return {
        "n_normal": len(normal), "n_refusal": len(ref), "n_failed": sum(r["status"] != "ok" for r in rows),
        "gold_in_context": mean([float(r["gold_in_context"]) for r in normal]),
        "citation_hit": mean([r["citation"]["hit"] for r in normal]),
        "citation_hit_when_gold_in_context": mean([r["citation"]["hit"] for r in has_gold]),
        "citation_precision": mean([r["citation"]["precision"] for r in normal if r["cited"]]),
        "faithfulness": mean([r["verdict"]["faithfulness"] for r in judged]),
        "relevance": mean([r["verdict"]["relevance"] for r in judged]),
        "quote_valid": mean([float(x["valid"]) for r in normal for x in r.get("quotes") or []]),
        "refusal_rate": mean([float(r["status"] == "ok" and not r["found"]) for r in ref]),
        "false_refusal_when_gold_in_context": mean([float(r["status"] == "ok" and not r["found"]) for r in has_gold]),
        "input_tokens": mean([r["input_tokens"] for r in normal]),
        "output_tokens": mean([r["output_tokens"] for r in normal]),
        "usd_per_question": mean([r["usd"] for r in normal]),
        "p50_seconds": round(st.median([r["seconds"] for r in normal]), 2) if normal else None,
        "model": model, "judge_model": judge_model,
    }


def evaluate_case(case: dict, client: CachedClient, judge: CachedClient | None, corpus, queries, qrels, max_words: int, prompt: str = "v1") -> dict:
    q, gold = queries[case["qid"]], set(qrels[case["qid"]])
    arts = [corpus[d] for d in case["ctx"]]
    gen, fit, _ = PROMPTS[prompt]
    g: Generated = gen(client, q, arts, max_words)
    row = case | g.__dict__ | {"question": q, "gold": sorted(gold), "gold_in_context": bool(gold & set(case["ctx"])),
                               "citation": citation_scores(g.cited, gold), "usd": g.cost(client.model)}
    if judge and case["kind"] == "normal" and g.status == "ok" and g.found:
        text = f"{build_prompt(q, arts, max_words, fit)}\n\n<cau_tra_loi>{g.answer}</cau_tra_loi>"
        row["verdict"] = judge.ask(JUDGE_SYSTEM, text, Verdict)["output"]
    return row


def run_cases(cases, a, api, corpus, queries, qrels) -> list[dict]:
    client, judge = (None if m == "none" else CachedClient(m, api, "none" if a.no_think else "medium") if m in LOCAL_MODELS
                     else CachedClient(m) for m in (a.model, a.judge))
    rows = []
    for i, c in enumerate(cases, 1):
        rows.append(evaluate_case(c, client, judge, corpus, queries, qrels, a.max_words, a.prompt))
        if i % 10 == 0 or api:
            print(f"  {i}/{len(cases)}  {rows[-1]['seconds']:.0f}s  đã tốn {sum(r['usd'] for r in rows):.2f} USD (chưa tính giám khảo)", flush=True)
    return rows


class _NoModel:
    @property
    def messages(self):
        raise LookupError("chưa có trong cache")


def run_cached(cases, a, corpus, queries, qrels) -> list[dict]:
    """Kết quả tạm của một lần chạy bị ngắt giữa chừng."""
    effort = "none" if a.no_think else "medium"
    client, judge = (None if m == "none" else CachedClient(m, _NoModel(), effort if m in LOCAL_MODELS else "medium")
                     for m in (a.model, a.judge))
    rows = []
    for c in cases:
        try:
            rows.append(evaluate_case(c, client, judge, corpus, queries, qrels, a.max_words, a.prompt))
        except LookupError:
            pass
    return rows


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("run_id", help="thí nghiệm retrieval trên dev dùng làm ngữ cảnh, ví dụ E37")
    p.add_argument("--n", type=int, default=100)
    p.add_argument("--refusal", type=int, default=50)
    p.add_argument("--skip", type=int, default=0, help="bỏ qua n câu đầu, để lấy câu chưa dùng khi sửa prompt")
    p.add_argument("--k", type=int, default=5)
    p.add_argument("--order", default="reverse", choices=["rank", "reverse"], help="reverse: điều luật hạng 1 nằm cuối ngữ cảnh (được chọn, docs/05 mục G6)")
    p.add_argument("--prompt", default="v3", choices=list(PROMPTS))
    p.add_argument("--max-words", type=int, help="số âm tiết tối đa cho mỗi điều luật (mặc định theo prompt)")
    p.add_argument("--model", default=MODEL, choices=list(PRICES))
    p.add_argument("--judge", default=JUDGE_MODEL, choices=[*PRICES, "none"])
    p.add_argument("--yes-spend", action="store_true", help="xác nhận gọi API thật (tốn tiền)")
    p.add_argument("--no-think", action="store_true", help="model trên máy: trả lời ngay, không suy nghĩ trước")
    p.add_argument("--cached-only", action="store_true", help="chỉ tính trên các câu đã có trong cache, không gọi model")
    a = p.parse_args()
    a.max_words = a.max_words or PROMPTS[a.prompt][2]

    corpus, queries, qrels = D.load_corpus(), D.load_queries("dev"), D.load_qrels("dev")
    cases = make_cases(load_run(latest_run_dir(a.run_id, "dev")), qrels, a.n, a.refusal, a.k, skip=a.skip, order=a.order)
    prompts = [build_prompt(queries[c["qid"]], [corpus[d] for d in c["ctx"]], a.max_words, PROMPTS[a.prompt][1]) for c in cases]
    words = [len((SYSTEM + x).split()) for x in prompts]
    pi, po = PRICES[a.model]
    ji, jo = PRICES.get(a.judge, (0.0, 0.0))
    paid = [m for m in (a.model, a.judge) if m != "none" and m not in LOCAL_MODELS]
    # chưa đo được: giả định 2-3 token mỗi âm tiết, 500-1500 token ra (gồm cả suy nghĩ)
    lo, hi = ((sum(words) * t * (pi + ji * a.n / len(cases)) + len(cases) * o * (po + jo)) / 1e6 for t, o in ((2, 500), (3, 1500)))
    print(f"{len(cases)} câu trả lời + tối đa {a.n} lần chấm; ngữ cảnh trung vị {st.median(words):.0f} âm tiết, dài nhất {max(words)}")
    print(f"chi phí ước tính thô: {lo:.2f}-{hi:.2f} USD ({a.model} + {a.judge})")
    if a.cached_only:
        rows = run_cached(cases, a, corpus, queries, qrels)
        print(json.dumps(summarize(rows, a.model, a.judge), ensure_ascii=False, indent=2))
        return
    if paid and not a.yes_spend:
        print("Chưa gọi API. Thêm --yes-spend để chạy thật.")
        return

    local = next((m for m in (a.model, a.judge) if m in LOCAL_MODELS), None)
    with LocalAPI(local, think=not a.no_think) if local else contextlib.nullcontext() as api:
        rows = run_cases(cases, a, api, corpus, queries, qrels)
    out = summarize(rows, a.model, a.judge) | {"run_id": a.run_id, "k": a.k, "max_words": a.max_words, "no_think": a.no_think, "prompt": a.prompt, "order": a.order, "skip": a.skip}
    d = RUNS_DIR / f"{dt.date.today():%Y-%m-%d}_GEN_{a.run_id}_k{a.k}_{a.model}{'-nothink' if a.no_think else ''}{'' if a.prompt == 'v1' else '-' + a.prompt}{'' if a.order == 'rank' else '-' + a.order}{f'-skip{a.skip}' if a.skip else ''}_dev"
    d.mkdir(parents=True, exist_ok=True)
    (d / "metrics.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    (d / "run.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
