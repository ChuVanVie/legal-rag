# Legal RAG — Hỏi đáp pháp luật tiếng Việt

Dự án học RAG (Retrieval-Augmented Generation) "từ gốc đến ngọn" trên bộ dữ liệu
**Zalo AI 2021 – Legal Text Retrieval**: khoảng 61.000 điều luật, khoảng 3.200 câu hỏi
có sẵn đáp án (điều luật liên quan), chia thành train 1.926 / dev 482 / test 788.

Mục tiêu không phải là làm ra chatbot nhanh nhất, mà là **hiểu và đo được** từng
thành phần của một hệ thống RAG: tìm kiếm từ khoá, embedding, hybrid search,
rerank, chunking, sinh câu trả lời có trích dẫn, đánh giá và triển khai.

> ⚠️ Dữ liệu chốt năm 2021, nhiều văn bản đã hết hiệu lực. Dự án dùng để **học kỹ
> thuật**, không dùng để tư vấn pháp luật thật.

![Trang hỏi đáp: câu trả lời bên trái, điều luật gốc với đoạn đã dùng được tô sáng bên phải](docs/images/app.png)

## Tài liệu

| File | Nội dung |
|---|---|
| [docs/01-ke-hoach.md](docs/01-ke-hoach.md) | Lộ trình 8 giai đoạn, mục tiêu học, đầu ra, tiêu chí hoàn thành |
| [docs/02-du-lieu.md](docs/02-du-lieu.md) | Mô tả bộ dữ liệu, cấu trúc file, cách chia train/dev/test, những điều cần kiểm tra |
| [docs/03-danh-gia.md](docs/03-danh-gia.md) | Phương pháp đánh giá: metric, công thức, ví dụ tính tay, quy trình, phân tích lỗi |
| [docs/04-cong-nghe.md](docs/04-cong-nghe.md) | Kiến trúc, công nghệ cho từng giai đoạn, lý do chọn, phương án thay thế, chi phí |
| [docs/05-nhat-ky-thi-nghiem.md](docs/05-nhat-ky-thi-nghiem.md) | Mẫu ghi thí nghiệm và bảng kết quả (leaderboard) |
| [docs/06-thuat-ngu.md](docs/06-thuat-ngu.md) | Giải thích thuật ngữ |
| [docs/07-tong-ket.md](docs/07-tong-ket.md) | Kết quả cuối và các bài học rút ra |
| [docs/08-tong-hop-du-an.md](docs/08-tong-hop-du-an.md) | **Tổng hợp cả dự án trong 10 phút, nên đọc đầu tiên** |
| [docs/09-them-luat-moi.md](docs/09-them-luat-moi.md) | Cách thêm văn bản luật mới và bỏ luật cũ hết hiệu lực |

Thứ tự đọc gợi ý: 08 để nắm tổng thể, rồi 01 → 02 → 03 → 04, còn 05 và 06 dùng để tra cứu trong lúc làm.

## Trạng thái

- [x] Chọn bài toán và bộ dữ liệu
- [x] Viết tài liệu kế hoạch, dữ liệu, đánh giá, công nghệ
- [x] Giai đoạn 0 — Khám phá dữ liệu (kết quả: [02-du-lieu.md mục 7](docs/02-du-lieu.md#7-nhận-xét-giai-đoạn-0-2026-12-21))
- [x] Giai đoạn 1 — BM25 baseline (test R@5 = .789; [05-nhat-ky-thi-nghiem.md](docs/05-nhat-ky-thi-nghiem.md))
- [x] Giai đoạn 2 — Dense retrieval (dev R@5: e5-small .839 so với BM25 .814; hybrid thử trước .860)
- [x] Giai đoạn 3 — Hybrid + Rerank (test R@5: hybrid .891, thêm rerank .911, so với BM25 .789)
- [x] Giai đoạn 4 — Chunking (test R@5: hybrid theo khoản .918 ở 41 ms, không cần rerank)
- [x] Giai đoạn 5 — Sinh câu trả lời (Gemma 4 chạy trên máy; nội dung do Claude chấm, chưa có người kiểm lại)
- [x] Giai đoạn 6 — Kỹ thuật nâng cao (hiện văn bản áp dụng cho ai, G7; cảnh báo khi có thể đã tìm trượt, G8; fine-tune embedding bằng CPU, test R@5 .918 → .926, MRR@10 .769 → .801, E39)
- [x] Giai đoạn 7 — Triển khai (API, trang hỏi đáp, Qdrant, Docker Compose, ghi lại từng câu hỏi; [tổng kết](docs/07-tong-ket.md); chưa thử trọn từ đầu trên máy khác)

## Chạy bằng Docker

```bash
docker compose up --build         # rồi mở http://127.0.0.1:8000 (đổi cổng: APP_PORT=8001)
```

Cần khoảng 9 GB RAM cho Docker và 15 GB ổ đĩa. **Lần đầu mất vài giờ** (đo được 2 giờ 42 phút trên i3-10100): `setup` phải tải khoảng 6 GB và embed 213.926 khoản bằng CPU.
Bị ngắt thì chạy lại lệnh trên, nó làm tiếp phần còn dở. Các lần sau `setup` chỉ mất dưới một phút. Kết quả nằm trong `data/`, dùng chung với cách chạy bên dưới.

## Chạy không cần Docker

```bash
python -m pip install uv          # nếu máy chưa có uv (khi đó gõ `python -m uv` thay cho `uv`)
uv sync                           # tạo .venv và cài thư viện
uv run python -m legal_rag.setup  # tải dữ liệu, tách từ, embed theo khoản (vài giờ, chạy một lần); thêm --model để tải Gemma
uv run python -m legal_rag.data   # tạo data/processed/splits/ (đã cố định, chạy lại ra y hệt)
uv run jupyter lab notebooks/     # notebook 00 tạo data/processed/*.parquet
uv run pytest                     # kiểm tra các hàm metric
uv run python -m legal_rag.experiment experiments/configs/E04.yaml   # chạy 1 thí nghiệm trên dev
uv run python -m legal_rag.app    # API và trang hỏi đáp ở http://127.0.0.1:8000
uv run python -m legal_rag.trace  # tổng hợp độ trễ, token, lỗi của các câu đã hỏi trong app
```

Trang hỏi đáp cần lệnh `legal_rag.setup` chạy xong. Phần trả lời cần thêm llama.cpp và Gemma 4 E4B (4,9 GB), đặt theo hướng dẫn
ở đầu [local_llm.py](src/legal_rag/local_llm.py), và 5–6 GB RAM trống. Không cần API key. Nếu chưa có model, trang vẫn hiện 5 điều luật tìm được.
Câu đã hỏi một lần được lưu trong `data/processed/generation/` nên lần sau hiện ngay; máy mới chưa có file này thì câu mẫu cũng phải chờ model.
App chỉ nghe ở 127.0.0.1 và chưa có đăng nhập, đừng mở ra mạng.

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
│   ├── retrievers/       # bm25.py, dense.py, qdrant.py, hybrid.py
│   ├── rerank.py
│   ├── chunking.py
│   ├── generate.py       # LLM sinh câu trả lời
│   ├── app.py            # API + trang hỏi đáp (giai đoạn 7)
│   ├── setup.py          # chuẩn bị dữ liệu, embedding, model cho máy mới
│   ├── laws.py           # thêm luật mới, bỏ phần hết hiệu lực
│   ├── everyday.py       # đổi cách nói đời thường sang từ của luật khi tìm
│   ├── subject.py        # bỏ điều luật dành cho loại xe khác
│   ├── scope.py          # văn bản quy định gì, áp dụng cho ai
│   ├── finetune.py       # fine-tune e5-small trên train bằng CPU
│   ├── trace.py          # ghi lại từng câu hỏi của app
│   ├── static/           # trang HTML
│   └── evaluate.py       # metric
├── experiments/          # cấu hình + kết quả từng lần chạy
├── compose.yaml, Dockerfile
└── pyproject.toml
```

## Nguồn

- Dữ liệu: [GreenNode/zalo-ai-legal-text-retrieval-vn](https://huggingface.co/datasets/GreenNode/zalo-ai-legal-text-retrieval-vn) (MIT)
- Gốc: [Zalo AI Challenge 2021](https://challenge.zalo.ai/)
