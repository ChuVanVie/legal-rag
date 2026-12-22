# Legal RAG — Hỏi đáp pháp luật tiếng Việt

Dự án học RAG (Retrieval-Augmented Generation) "từ gốc đến ngọn" trên bộ dữ liệu
**Zalo AI 2021 – Legal Text Retrieval**: khoảng 61.000 điều luật, khoảng 3.200 câu hỏi
có sẵn đáp án (điều luật liên quan), chia thành train 1.926 / dev 482 / test 788.

Mục tiêu không phải là làm ra chatbot nhanh nhất, mà là **hiểu và đo được** từng
thành phần của một hệ thống RAG: tìm kiếm từ khoá, embedding, hybrid search,
rerank, chunking, sinh câu trả lời có trích dẫn, đánh giá và triển khai.

> ⚠️ Dữ liệu chốt năm 2021, nhiều văn bản đã hết hiệu lực. Dự án dùng để **học kỹ
> thuật**, không dùng để tư vấn pháp luật thật.

## Tài liệu

| File | Nội dung |
|---|---|
| [docs/01-ke-hoach.md](docs/01-ke-hoach.md) | Lộ trình 8 giai đoạn, mục tiêu học, đầu ra, tiêu chí hoàn thành |
| [docs/02-du-lieu.md](docs/02-du-lieu.md) | Mô tả bộ dữ liệu, cấu trúc file, cách chia train/dev/test, những điều cần kiểm tra |
| [docs/03-danh-gia.md](docs/03-danh-gia.md) | Phương pháp đánh giá: metric, công thức, ví dụ tính tay, quy trình, phân tích lỗi |
| [docs/04-cong-nghe.md](docs/04-cong-nghe.md) | Kiến trúc, công nghệ cho từng giai đoạn, lý do chọn, phương án thay thế, chi phí |
| [docs/05-nhat-ky-thi-nghiem.md](docs/05-nhat-ky-thi-nghiem.md) | Mẫu ghi thí nghiệm và bảng kết quả (leaderboard) |
| [docs/06-thuat-ngu.md](docs/06-thuat-ngu.md) | Giải thích thuật ngữ |

Thứ tự đọc gợi ý: 01 → 02 → 03 → 04, còn 05 và 06 dùng để tra cứu trong lúc làm.

## Trạng thái

- [x] Chọn bài toán và bộ dữ liệu
- [x] Viết tài liệu kế hoạch, dữ liệu, đánh giá, công nghệ
- [x] Giai đoạn 0 — Khám phá dữ liệu (kết quả: [02-du-lieu.md mục 7](docs/02-du-lieu.md#7-nhận-xét-giai-đoạn-0-2026-12-21))
- [x] Giai đoạn 1 — BM25 baseline (test R@5 = .789; [05-nhat-ky-thi-nghiem.md](docs/05-nhat-ky-thi-nghiem.md))
- [x] Giai đoạn 2 — Dense retrieval (dev R@5: e5-small .839 so với BM25 .814; hybrid thử trước .860)
- [x] Giai đoạn 3 — Hybrid + Rerank (test R@5: hybrid .891, thêm rerank .911, so với BM25 .789)
- [ ] Giai đoạn 4 — Chunking (dev R@5: hybrid theo khoản .902 ở 51 ms, so với .891 của bản rerank 4 giây; chưa chạy test)
- [ ] Giai đoạn 5 — Sinh câu trả lời
- [ ] Giai đoạn 6 — Kỹ thuật nâng cao
- [ ] Giai đoạn 7 — Triển khai

## Chạy

```bash
python -m pip install uv          # nếu máy chưa có uv (khi đó gõ `python -m uv` thay cho `uv`)
uv sync                           # tạo .venv và cài thư viện
uv run python -c "from huggingface_hub import snapshot_download as d; d('GreenNode/zalo-ai-legal-text-retrieval-vn', repo_type='dataset', local_dir='data/raw/greennode', revision='12d76d4d04b94ceada970fcfbe7fec20bfa97389')"
echo 12d76d4d04b94ceada970fcfbe7fec20bfa97389 > data/raw/greennode/REVISION
uv run python -m legal_rag.data   # tạo data/processed/splits/ (đã cố định, chạy lại ra y hệt)
uv run jupyter lab notebooks/     # notebook 00 tạo data/processed/*.parquet
uv run pytest                     # kiểm tra các hàm metric
uv run python -m legal_rag.experiment experiments/configs/E04.yaml   # chạy 1 thí nghiệm trên dev
```

## Cấu trúc thư mục (dự kiến)

```
legal-rag/
├── README.md
├── docs/                 # tài liệu (hiện có)
├── data/                 # dữ liệu tải về (không commit lên git)
│   ├── raw/
│   └── processed/
├── notebooks/            # khám phá, phân tích lỗi
├── src/legal_rag/
│   ├── data.py           # đọc corpus / queries / qrels
│   ├── retrievers/       # bm25.py, dense.py, hybrid.py
│   ├── rerank.py
│   ├── chunking.py
│   ├── generate.py       # LLM sinh câu trả lời
│   └── evaluate.py       # metric
├── experiments/          # cấu hình + kết quả từng lần chạy
├── app/                  # API + UI (giai đoạn 7)
└── pyproject.toml
```

## Nguồn

- Dữ liệu: [GreenNode/zalo-ai-legal-text-retrieval-vn](https://huggingface.co/datasets/GreenNode/zalo-ai-legal-text-retrieval-vn) (MIT)
- Gốc: [Zalo AI Challenge 2021](https://challenge.zalo.ai/)
