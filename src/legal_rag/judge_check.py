"""Kiểm định giám khảo LLM bằng cách so với chấm tay (docs/03 mục B2).

    # 1. tạo phiếu chấm từ một lần chạy eval_generation
    uv run python -m legal_rag.judge_check export experiments/runs/<ngày>_GEN_...
    # 2. đọc cham_tay.md, điền 0/1/2 vào hai cột trống của cham_tay.csv (mở bằng Excel được)
    # 3. so với giám khảo
    uv run python -m legal_rag.judge_check compare experiments/runs/<ngày>_GEN_...

Phiếu không chứa điểm của giám khảo, để người chấm không bị ảnh hưởng. Lần chạy không có giám khảo
(--judge none) vẫn dùng được: `compare` so với cham_claude.csv nếu có (điểm Claude đọc và lưu trước khi
thấy điểm người chấm; đừng mở file này trước khi chấm xong), không thì chỉ báo điểm trung bình của người chấm.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path

from legal_rag import data as D
from legal_rag.generate import PROMPTS, build_prompt

CRITERIA = ("faithfulness", "relevance")


def agreement(a: list[int], b: list[int]) -> tuple[float, float | None]:
    """(tỉ lệ đồng ý, Cohen's kappa). kappa là None khi cả hai chỉ dùng đúng một mức điểm giống nhau."""
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in set(a) | set(b))
    return po, None if pe == 1 else (po - pe) / (1 - pe)


def answered_rows(run_dir: Path) -> list[dict]:
    """Các câu thường mà model có trả lời. Nếu lần chạy có giám khảo thì chỉ lấy câu đã được chấm."""
    rows = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    rows = [r for r in rows if r["kind"] == "normal" and r["status"] == "ok" and r["found"]]
    return [r for r in rows if r.get("verdict")] or rows


def export(run_dir: Path, n: int) -> None:
    csv_path = run_dir / "cham_tay.csv"
    if csv_path.exists():
        raise SystemExit(f"{csv_path} đã có, không ghi đè phiếu đang chấm. Đổi tên file cũ nếu muốn tạo phiếu mới.")
    m = json.loads((run_dir / "metrics.json").read_text(encoding="utf-8"))
    max_words, fit = m["max_words"], PROMPTS[m.get("prompt", "v1")][1]  # người chấm thấy đúng những gì model đã thấy
    rows = answered_rows(run_dir)
    rows = random.Random(D.SEED).sample(rows, min(n, len(rows)))
    corpus = D.load_corpus()
    md = ["# Phiếu chấm tay\n\nRubric: docs/03-danh-gia.md mục B1. Chỉ so câu trả lời với nguồn bên dưới.\n"]
    for i, r in enumerate(rows, 1):
        src = build_prompt(r["question"], [corpus[d] for d in r["ctx"]], max_words, fit)
        quotes = "".join(f"\n> **[{q['source']}]** {'' if q['valid'] else '(không khớp nguyên văn) '}{' / '.join(q['text'].splitlines())}\n"
                         for q in r.get("quotes") or [] if q.get("matches", True))
        quotes = f"**Model dựa vào:**\n{quotes}\n" if quotes else ""
        md.append(f"\n---\n\n## Câu {i} (`{r['qid']}`)\n\n**Hỏi:** {r['question']}\n\n**Trả lời:** {r['answer']}\n\n{quotes}<details><summary>Toàn bộ nguồn</summary>\n\n~~~\n{src}\n~~~\n\n</details>\n")
    (run_dir / "cham_tay.md").write_text("".join(md), encoding="utf-8")
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:  # -sig để Excel đọc đúng tiếng Việt
        w = csv.writer(f)
        w.writerow(["stt", "qid", "cau_hoi", *CRITERIA])
        w.writerows([i, r["qid"], r["question"], "", ""] for i, r in enumerate(rows, 1))
    print(f"{len(rows)} câu -> {csv_path}")


def compare(run_dir: Path) -> dict:
    judge = {r["qid"]: r.get("verdict") for r in answered_rows(run_dir)}
    claude = run_dir / "cham_claude.csv"
    if not any(judge.values()) and claude.exists():
        with claude.open(encoding="utf-8-sig", newline="") as f:
            judge |= {r["qid"]: {c: int(r[c]) for c in CRITERIA} for r in csv.DictReader(f)}
    with (run_dir / "cham_tay.csv").open(encoding="utf-8-sig", newline="") as f:
        text = f.read()
    # Excel bản tiếng Việt lưu CSV bằng dấu chấm phẩy
    human = list(csv.DictReader(text.splitlines(), delimiter=";" if ";" in text.splitlines()[0] else ","))
    out = {}
    for c in CRITERIA:
        done = [r for r in human if r[c].strip()]
        bad = [r["stt"] for r in done if r[c].strip() not in ("0", "1", "2")]
        if bad:
            raise SystemExit(f"{c}: điểm phải là 0, 1 hoặc 2, xem lại câu {', '.join(bad)}")
        if not done:
            raise SystemExit(f"cột {c} chưa có điểm nào")
        h = [int(r[c]) for r in done]
        out[c] = {"n": len(done), "nguoi_tb": round(sum(h) / len(h), 3)}
        if not all(judge[r["qid"]] for r in done):
            continue
        j = [judge[r["qid"]][c] for r in done]
        po, kappa = agreement(h, j)
        out[c] |= {"agreement": round(po, 3), "kappa": None if kappa is None else round(kappa, 3),
                   "lech": [f"câu {r['stt']}: người {x}, máy {y}" for r, x, y in zip(done, h, j) if x != y]}
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["export", "compare"])
    p.add_argument("run_dir", type=Path)
    p.add_argument("--n", type=int, default=30)
    a = p.parse_args()
    if a.cmd == "export":
        export(a.run_dir, a.n)
    else:
        print(json.dumps(compare(a.run_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
