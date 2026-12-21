"""So sánh hai thí nghiệm theo từng câu hỏi.

    uv run python -m legal_rag.compare E04 E10            # dev, Hit@5
    uv run python -m legal_rag.compare E04 E10 --show 15  # in thêm ví dụ mỗi phía

"Đúng" = có ít nhất một điều luật đúng trong top k (Hit@k).
"""

from __future__ import annotations

import argparse
import random

from legal_rag import data as D
from legal_rag.experiment import latest_run_dir, load_run


def first_hit(ranked: list[str], rels: dict[str, int]) -> int | None:
    for i, d in enumerate(ranked, 1):
        if d in rels:
            return i
    return None


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("a")
    p.add_argument("b")
    p.add_argument("--split", default="dev")
    p.add_argument("--k", type=int, default=5)
    p.add_argument("--show", type=int, default=0)
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args()

    qs, qr, c = D.load_queries(args.split), D.load_qrels(args.split), D.load_corpus(drop_aliases=False)
    ra = load_run(latest_run_dir(args.a, args.split))
    rb = load_run(latest_run_dir(args.b, args.split))
    ha = {q: first_hit(ra.get(q, []), qr[q]) for q in qr}
    hb = {q: first_hit(rb.get(q, []), qr[q]) for q in qr}
    ok = lambda h: h is not None and h <= args.k  # noqa: E731
    both = [q for q in qr if ok(ha[q]) and ok(hb[q])]
    only_a = [q for q in qr if ok(ha[q]) and not ok(hb[q])]
    only_b = [q for q in qr if ok(hb[q]) and not ok(ha[q])]
    none = [q for q in qr if not ok(ha[q]) and not ok(hb[q])]
    n = len(qr)
    print(f"Hit@{args.k} trên {args.split} ({n} câu)")
    print(f"  cả hai đúng      {len(both):4}  ({len(both) / n:.1%})")
    print(f"  chỉ {args.a:<12} {len(only_a):4}  ({len(only_a) / n:.1%})")
    print(f"  chỉ {args.b:<12} {len(only_b):4}  ({len(only_b) / n:.1%})")
    print(f"  cả hai sai       {len(none):4}  ({len(none) / n:.1%})")
    print(f"  trần nếu gộp hoàn hảo (oracle): {(len(both) + len(only_a) + len(only_b)) / n:.1%}")

    rng = random.Random(args.seed)
    for name, group, r_win, r_lose in ((args.a, only_a, ra, rb), (args.b, only_b, rb, ra)):
        if not args.show:
            break
        print(f"\n===== CHỈ {name} ĐÚNG =====")
        for q in rng.sample(group, min(args.show, len(group))):
            g = next(iter(qr[q]))
            print(f"\nQ: {qs[q]}")
            print(f"  ĐÚNG: {c[g].title[:100]}  [hạng {name}={first_hit(r_win[q], qr[q])}, "
                  f"bên kia={first_hit(r_lose.get(q, []), qr[q]) or '>100'}]")
            print(f"        {c[g].text[:200]!r}")
            print(f"  top1 bên kia: {c[r_lose[q][0]].title[:100] if r_lose.get(q) else '-'}")


if __name__ == "__main__":
    main()
