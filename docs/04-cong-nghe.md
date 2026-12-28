# 04 — Công nghệ và kiến trúc

## 1. Kiến trúc tổng thể

Hệ thống gồm hai luồng: **xây chỉ mục** (chạy một lần) và **trả lời câu hỏi** (chạy mỗi lần hỏi).

```
═══════════════ XÂY CHỈ MỤC (offline, chạy 1 lần) ═══════════════

 corpus.jsonl ─► Làm sạch ─► Chunking ─┬─► Tách từ ─► Chỉ mục BM25
                                       │
                                       └─► Embedding ─► Chỉ mục vector (FAISS → Qdrant)

═══════════════ TRẢ LỜI CÂU HỎI (online, mỗi câu hỏi) ═══════════════

 Câu hỏi ─┬─► BM25 top 100  ─┐
          │                  ├─► Gộp RRF ─► Reranker ─► top 5 ─► LLM ─► Câu trả lời
          └─► Dense top 100 ─┘   (top 100)  (cross-enc)  điều luật        + trích dẫn

                         ▲ mọi bước đều được log: thời gian, kết quả, token, chi phí
```

Mỗi khối là một module độc lập, có cùng một giao diện:

```python
class Retriever(Protocol):
    def search(self, query: str, k: int) -> list[tuple[str, float]]: ...  # [(doc_id, score)]
```

Nhờ vậy, đổi BM25 sang dense hay hybrid chỉ cần đổi một dòng cấu hình, và cùng một
hàm `evaluate()` chấm được mọi retriever.

## 2. Công nghệ theo giai đoạn

### Nền tảng (dùng suốt dự án)

| Hạng mục | Chọn | Lý do | Thay thế |
|---|---|---|---|
| Ngôn ngữ | Python 3.12 (đã có trên máy) | Hệ sinh thái AI/ML | — |
| Quản lý môi trường | `uv` | Nhanh, khoá phiên bản bằng `uv.lock` | `venv` + `pip` (có sẵn) |
| Đọc dữ liệu | `datasets`, `huggingface_hub`, `pandas`/`polars`, `pyarrow` | Đọc trực tiếp JSONL và Parquet từ Hugging Face | — |
| Notebook | Jupyter / VS Code notebook | Khám phá dữ liệu và phân tích lỗi | — |
| Cấu hình thí nghiệm | YAML + `pydantic` | Mỗi lần chạy có một file cấu hình để chạy lại được | Hydra (khi dự án lớn hơn) |
| Đánh giá | Tự viết + `ranx` | `ranx` tính nhanh, có sẵn kiểm định thống kê | `pytrec_eval` |

### Giai đoạn 1 — BM25

| Hạng mục | Chọn | Ghi chú |
|---|---|---|
| BM25 | `bm25s` | Nhanh hơn `rank_bm25` nhiều lần, hợp với 61.000 văn bản |
| Tách từ tiếng Việt | `pyvi` | Nhanh, ghép từ bằng dấu gạch dưới: "học_sinh" |
| Tách từ (để so sánh) | `underthesea` | Chậm hơn, có thể chính xác hơn. Đáng thử. |

### Giai đoạn 2 — Dense retrieval

| Model embedding | Kích thước | Ghi chú |
|---|---|---|
| `intfloat/multilingual-e5-small` | Nhỏ | **Bắt đầu với model này.** Chạy được trên CPU. Bắt buộc thêm tiền tố `"query: "` và `"passage: "` |
| `intfloat/multilingual-e5-base` / `-large` | Vừa / lớn | Cùng họ, để xem kích thước model ảnh hưởng thế nào |
| `BAAI/bge-m3` | Lớn | Hỗ trợ văn bản dài (đến 8192 token), có cả dense, sparse và multi-vector. Nên chạy trên GPU |
| `bkai-foundation-models/vietnamese-bi-encoder` | Vừa | Model riêng cho tiếng Việt (dựa trên PhoBERT). Đầu vào **phải tách từ trước bằng pyvi**, giới hạn độ dài ngắn |

| Hạng mục | Chọn | Ghi chú |
|---|---|---|
| Chạy model | `sentence-transformers` | Một API chung cho mọi model ở trên |
| Tìm kiếm vector | numpy, sau đó `faiss-cpu` | Bắt đầu bằng phép nhân ma trận để hiểu bản chất, sau đó mới dùng FAISS |
| Lưu embedding | File `.npy` + file id | Chỉ embed một lần, các thí nghiệm sau đọc lại từ file |

### Giai đoạn 3 — Hybrid + Rerank

| Hạng mục | Chọn | Ghi chú |
|---|---|---|
| Gộp kết quả | RRF tự viết (khoảng 10 dòng) | `score = Σ 1/(60 + rank)`. Không cần chuẩn hoá điểm |
| Reranker | `BAAI/bge-reranker-v2-m3` | Cross-encoder đa ngôn ngữ, hỗ trợ tiếng Việt. Chậm trên CPU, nên chỉ rerank top 50–100 |
| Reranker (nhẹ hơn) | Một cross-encoder đa ngôn ngữ nhỏ hơn | Để so sánh đánh đổi chất lượng và độ trễ |

### Giai đoạn 4 — Chunking
Tự viết module chunking (theo khoản, theo cửa sổ token). Tách khoản dựa trên mẫu
"1.", "2.", "a)", "b)" trong điều luật. Không cần thư viện ngoài, vì tự viết sẽ học được nhiều hơn.

### Giai đoạn 5 — Sinh câu trả lời

| Hạng mục | Chọn | Ghi chú |
|---|---|---|
| SDK | `anthropic` (Python SDK chính thức) | Gọi thẳng API, chưa dùng framework |
| Model sinh câu trả lời | `claude-opus-5-5` | Chất lượng tốt nhất trong nhóm Opus, hiểu tiếng Việt tốt |
| Model giám khảo | `claude-haiku-5-5` | Rẻ, đủ dùng cho việc chấm theo rubric (phải kiểm định như mục B2 trong [03](03-danh-gia.md)) |
| Định dạng đầu ra | Structured outputs (JSON schema) | Câu trả lời và trích dẫn luôn đọc được bằng code |
| **Chạy trên máy (đang dùng)** | llama.cpp + Gemma 4 E4B bản nén 4-bit của Google (`src/legal_rag/local_llm.py`) | Miễn phí, không cần key, Apache 2.0, 4,9 GB; khoảng 30–75 giây mỗi câu trên CPU i3-10100 với 3 điều luật |

**Cập nhật 2026-12-22:** dự án chạy bằng model miễn phí trên máy thay vì Claude API. Đường gọi Claude vẫn giữ trong code
nhưng không dùng (phải bật `--yes-spend`). Chưa có giám khảo LLM: để Gemma tự chấm câu trả lời của chính nó thì không đáng tin,
nên nội dung câu trả lời do Claude đọc và chấm, chưa có người kiểm lại (phiếu chấm: `legal_rag.judge_check`).

Xác thực khi dùng Claude API trên máy cá nhân: chạy `ant auth login` (đăng nhập bằng
trình duyệt vào Claude Console), hoặc đặt biến môi trường `ANTHROPIC_API_KEY`.

### Giai đoạn 6 — Nâng cao

| Hạng mục | Chọn |
|---|---|
| Fine-tune embedding | `sentence-transformers` (MultipleNegativesRankingLoss + hard negatives từ BM25) trên Colab GPU |
| Viết lại câu hỏi / HyDE | Gọi LLM trước bước tìm kiếm |
| Agentic retrieval | Vòng lặp tool use tự viết: LLM được dùng công cụ `search(query)` |

### Giai đoạn 7 — Triển khai

| Hạng mục | Chọn | Thay thế |
|---|---|---|
| Vector DB | Qdrant (Docker) | pgvector, Milvus |
| API | FastAPI | Flask |
| UI | Streamlit hoặc Gradio | Next.js (nếu muốn học frontend) |
| Đóng gói | Docker Compose | — |
| Tracing | Langfuse (tự host) | OpenTelemetry + Jaeger |
| Kiểm thử API | Postman CLI (có sẵn trên máy) | pytest + httpx |

**Đã làm (2026-12-24):** FastAPI ở `src/legal_rag/app.py`. UI là một trang HTML do FastAPI phục vụ thay cho Streamlit: chỉ có một ô hỏi và danh sách kết quả,
không đáng thêm một server và một nhóm thư viện nữa. Trang tô sáng đoạn luật model đã dùng và hiện tiến độ thật (llama-server chạy streaming). Kiểm thử bằng pytest với model giả.

**Docker Compose và Qdrant (2026-12-25):** `compose.yaml` có bốn dịch vụ: `qdrant`, `setup` (chạy một lần: tải dữ liệu và model, embed, nạp Qdrant),
`llm` (llama.cpp, cùng tham số với `local_llm.py`) và `app`. App chọn Qdrant khi có `QDRANT_URL`, và gọi model có sẵn khi có `LLM_URL`; không đặt thì chạy như cũ.
Chỉ `app` mở cổng, và chỉ ở 127.0.0.1. So sánh với numpy: [05 mục Q1](05-nhat-ky-thi-nghiem.md#q1--chuyển-vector-sang-qdrant).

**Tracing (2026-12-25):** ghi mỗi câu hỏi thành một dòng JSON (`src/legal_rag/trace.py`) thay cho Langfuse. Langfuse tự host cần thêm
Postgres, ClickHouse, Redis và kho file, quá nặng cho app một người dùng trên một máy. Mỗi dòng có điều luật tìm được, trích dẫn, token, lỗi,
và thời gian từng bước: tìm, bật model, đọc, viết.

## 3. Vì sao chưa dùng LangChain hay LlamaIndex?

Các framework này giúp làm nhanh, nhưng che mất các bước bên trong. Trong dự án học,
tự viết từng bước (khoảng vài trăm dòng) giúp hiểu rõ chỗ nào ảnh hưởng đến chất
lượng. Sau giai đoạn 5, có thể thử viết lại bằng một framework để so sánh. Đó cũng là
một bài học hay.

## 4. Phần cứng

| Việc | CPU | GPU (Colab T4 miễn phí) |
|---|---|---|
| BM25: xây chỉ mục và tìm kiếm | Vài giây đến vài phút | Không cần |
| Embed 61.000 điều luật bằng e5-small | **Đo thật: khoảng 1 giờ 40 phút** (512 token đầu mỗi điều), cộng 40 phút cho 19.500 cửa sổ phụ | Vài phút |
| Embed bằng bge-m3 hoặc e5-large | Có thể vài giờ | Khoảng chục phút đến vài chục phút |
| Rerank 100 ứng viên mỗi câu hỏi | Chậm (vài giây mỗi câu) | Nhanh |
| Fine-tune embedding | **Đo thật với e5-small: 42 phút** cho 3 lượt, 1.685 cặp; model lớn hơn thì không nên | Nên |

Các con số chỉ là ước lượng, cần đo thật trên máy của bạn ở giai đoạn 2 và ghi vào nhật ký.

**Đo thật (giai đoạn 2, 2026-12-21):** CPU 8 luồng, không có GPU, torch 2.16 bản CPU.
- e5-small embed khoảng 11 điều/giây ở đầu, càng về sau càng chậm. Điều luật được xếp theo độ dài nên các khối cuối
  toàn văn bản dài: mỗi khối 2048 điều mất khoảng 1 phút ở đầu và khoảng 5 phút ở cuối (attention tăng theo bình phương độ dài).
- Truy vấn: encode câu hỏi cộng tìm kiếm mất khoảng 27 ms mỗi câu (p50, từng câu một), hoặc khoảng 9 ms mỗi câu khi chạy theo lô.
  BM25 khoảng 1 ms. FAISS `IndexFlatIP` và numpy cho cùng thứ hạng (chỉ đổi chỗ những điều chênh điểm ≤ 3·10⁻⁷) với tốc độ tương đương:
  ở 80.000 vector, tìm kiếm vét cạn chưa phải nút thắt.
- Kết luận: các model lớn hơn (e5-base/large, bge-m3 2048 token) và reranker nên chạy bằng `notebooks/colab_embed.ipynb`.

**Chiến lược:** việc nặng (embed, rerank toàn bộ tập dev, fine-tune) chạy trên Colab và lưu
kết quả ra file (`.npy`, `run.json`). Việc nhẹ (đánh giá, phân tích) làm trên máy.

## 5. Chi phí ước tính

| Giai đoạn | Chi phí |
|---|---|
| 0–4 | **0 đồng** (chỉ dùng thư viện và model mở) |
| 5–6 | **0 đồng** với model chạy trên máy. Nếu dùng API thì tính như dưới đây |

Cách ước tính cho giai đoạn 5 (ví dụ: 5 điều luật × khoảng 500 token, cộng prompt, tức
khoảng 3.000–4.000 token đầu vào và khoảng 400 token đầu ra mỗi câu):

```
chi phí/câu ≈ token_vào × giá_vào + token_ra × giá_ra
chi phí lần chạy = chi phí/câu × số câu
```

Với bảng giá hiện tại, một lần chạy 100 câu dev bằng Opus 5.5 tốn khoảng vài đô la; bằng
Haiku 5.5 tốn chưa đến 0,1 đô la. Giá có thể thay đổi, hãy kiểm tra bảng giá chính thức
trước khi chạy và **đo con số thật từ trường `usage` trong response**.

Mẹo giảm chi phí:
- Thử nghiệm trên **100 câu dev**, chỉ chạy toàn bộ khi đã chốt cấu hình.
- Dùng **prompt caching** cho phần system prompt cố định.
- Dùng **Batch API** (rẻ hơn khoảng 50%) khi chấm hàng loạt mà không cần kết quả ngay.
- Lưu lại toàn bộ response, để phân tích lại không phải gọi API lần nữa.

## 6. Thư viện dự kiến (để tham khảo, cài dần theo từng giai đoạn)

```text
# giai đoạn 0–1
datasets  huggingface_hub  pandas  pyarrow  jupyter  bm25s  pyvi  underthesea  ranx  pyyaml  pydantic
# giai đoạn 2–4
sentence-transformers  faiss-cpu  torch
# giai đoạn 5
anthropic
# giai đoạn 7
fastapi  uvicorn  qdrant-client  streamlit  langfuse
```
