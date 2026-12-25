"""Ghi lại từng câu hỏi của app: tìm được gì, mỗi bước mất bao lâu, tốn bao nhiêu token, lỗi gì.

    uv run python -m legal_rag.trace            # tổng hợp
    uv run python -m legal_rag.trace --last 5   # thêm 5 câu gần nhất

Mỗi câu là một dòng JSON trong data/logs/ask.jsonl (không đưa lên git, có nguyên văn câu hỏi).
Thời gian ở đây là thời gian người dùng thật sự chờ, nên câu lấy từ cache chỉ mất vài chục ms.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

from legal_rag import data as D

LOG = D.ROOT / "data" / "logs" / "ask.jsonl"
STEPS = {"search": "tìm điều luật", "load": "bật model", "read": "model đọc", "write": "model viết", "total": "tổng"}


def write(record: dict) -> None:
    """Không ghi được log thì chỉ báo ra màn hình, không làm hỏng câu trả lời."""
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"time": datetime.now().astimezone().isoformat(timespec="seconds")} | record, ensure_ascii=False) + "\n")
    except OSError as e:
        print(f"không ghi được {LOG}: {e}", file=sys.stderr)


def read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def summary(rows: list[dict]) -> str:
    bad = [r for r in rows if r["status"] != "ok"]
    ran = [r for r in rows if r["status"] == "ok" and not r["cached"]]
    refused = sum(r["status"] == "ok" and not r["answered"] for r in rows)
    out = [f"{len(rows)} câu: {len(ran)} câu chạy model, {sum(r['cached'] for r in rows)} câu lấy từ cache, "
           f"{refused} câu từ chối, {len(bad)} câu lỗi"]
    if ran:
        out.append(f"\nCâu chạy model (n = {len(ran)}), giây    p50     p95")
        for k, name in STEPS.items():
            v = [r["seconds"][k] for r in ran]
            out.append(f"  {name:<32}{np.percentile(v, 50):7.2f} {np.percentile(v, 95):7.2f}")
        tin, tout = (np.mean([r[k] for r in ran]) for k in ("input_tokens", "output_tokens"))
        out.append(f"  token trung bình: vào {tin:.0f}, ra {tout:.0f}; tiền API: 0 đồng (model chạy trên máy)")
    out += [f"\nLỗi {r['time']}: {r['question']} -> {r['status']} {r.get('error', '')}" for r in bad]
    return "\n".join(out)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--last", type=int, default=0)
    a = p.parse_args()
    if not LOG.exists():
        sys.exit(f"chưa có {LOG}: hỏi một câu trong app trước")
    rows = read(LOG)
    print(summary(rows))
    for r in rows[-a.last:] if a.last else []:
        print(f"\n{r['time']}  {r['question']}\n  {r['status']}, cache: {r['cached']}, giây: {r['seconds']}\n  tìm được: {r['sources']}\n  trích dẫn: {r['cited']}")


if __name__ == "__main__":
    main()
