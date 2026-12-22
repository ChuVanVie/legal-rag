"""Biểu đồ chất lượng (R@5 trên dev) theo độ trễ (p50 mỗi câu, CPU), giai đoạn 3.

    uv run python -m legal_rag.plot_tradeoff E04 E10 E11 E24 E21 --out docs/img/chat-luong-do-tre.png

Mỗi điểm là một thí nghiệm đã chạy (đọc metrics.json mới nhất của dev). Chỉ vẽ số đo thật.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from legal_rag.experiment import latest_run_dir  # noqa: E402

# 3 nhóm màu đầu của bảng màu mặc định (đã kiểm định cho biểu đồ phân tán, tối đa 3 màu)
GROUPS = {
    "single": ("Một hệ (BM25 hoặc dense)", "#257de0"),
    "hybrid": ("Hybrid", "#f47230"),
    "rerank": ("Hybrid + rerank", "#00b894"),
}
TEXT, TEXT2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"


def load(exp_id: str) -> dict:
    d = latest_run_dir(exp_id, "dev")
    if d is None:
        raise SystemExit(f"chưa có kết quả dev cho {exp_id}")
    m = json.loads((d / "metrics.json").read_text(encoding="utf-8"))
    cfg = (d / "config.yaml").read_text(encoding="utf-8")
    kind = "rerank" if "type: rerank" in cfg else "hybrid" if "type: hybrid" in cfg else "single"
    return {"id": exp_id, "kind": kind, "r5": m["metrics"]["recall@5"], "ms": m["latency_ms"]["p50"]}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("ids", nargs="+")
    p.add_argument("--out", default="docs/img/chat-luong-do-tre.png")
    p.add_argument("--labels", default="{}", help='JSON {"E04": "BM25"} để ghi chú thêm cạnh ID')
    p.add_argument("--left", nargs="*", default=[], help="các ID đặt nhãn bên trái điểm, để khỏi đè nhau")
    args = p.parse_args()
    extra = json.loads(args.labels)
    pts = [load(i) for i in args.ids]

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig, ax = plt.subplots(figsize=(7.5, 4.6), dpi=160)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    for kind, (name, color) in GROUPS.items():
        g = [x for x in pts if x["kind"] == kind]
        if g:
            ax.scatter([x["ms"] for x in g], [x["r5"] for x in g], s=70, color=color, label=name,
                       edgecolors=SURFACE, linewidths=2, zorder=3)
    for x in pts:
        label = x["id"] + (f" · {extra[x['id']]}" if x["id"] in extra else "")
        left = x["id"] in args.left
        ax.annotate(label, (x["ms"], x["r5"]), xytext=(-7 if left else 7, 5), textcoords="offset points",
                    ha="right" if left else "left", color=TEXT, fontsize=8.5)

    ax.set_xscale("log")
    ax.set_xlabel("Độ trễ p50 mỗi câu hỏi (ms, CPU, thang log)", color=TEXT2)
    ax.set_ylabel("Recall@5 (dev, 482 câu)", color=TEXT2)
    ax.grid(True, color=GRID, linewidth=0.8, zorder=0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=TEXT2)
    lo = min(x["r5"] for x in pts)
    hi = max(x["r5"] for x in pts)
    ax.set_ylim(lo - 0.015, hi + 0.015)
    ax.set_xlim(min(x["ms"] for x in pts) / 2, max(x["ms"] for x in pts) * 8)
    ax.legend(frameon=False, loc="lower right", labelcolor=TEXT)
    ax.set_title("Chất lượng theo độ trễ", loc="left", color=TEXT, fontsize=12)
    fig.tight_layout()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, facecolor=SURFACE)
    print("->", out)


if __name__ == "__main__":
    main()
