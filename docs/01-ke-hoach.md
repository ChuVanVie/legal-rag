# 01 — Kế hoạch

## 1. Mục tiêu

### Mục tiêu học
Sau dự án, bạn có thể:
1. Giải thích và tự cài đặt các cách tìm kiếm chính: BM25, dense, hybrid, rerank.
2. Đánh giá một hệ thống tìm kiếm bằng số liệu (Recall@k, MRR, NDCG), thay vì
   đánh giá bằng cảm giác.
3. Biết chỗ nào trong pipeline RAG ảnh hưởng nhiều nhất đến chất lượng, và vì sao.
4. Xây phần "G" (sinh câu trả lời) có trích dẫn, và đo được câu trả lời có bám nguồn hay không.
5. Đóng gói và triển khai một dịch vụ RAG chạy được.

### Mục tiêu sản phẩm (cuối dự án)
Một API và giao diện web nhỏ: người dùng hỏi một câu về pháp luật, hệ thống trả lời
ngắn gọn và trích dẫn đúng điều luật nguồn (tên văn bản, số điều).

### Không làm (ngoài phạm vi)
- Không xử lý hiệu lực văn bản hay cập nhật luật mới (dữ liệu tĩnh năm 2021).
- Không làm hội thoại nhiều lượt ở giai đoạn đầu.
- Không fine-tune LLM. Chỉ có thể fine-tune model embedding ở giai đoạn 6.

## 2. Nguyên tắc làm việc

1. **Đo trước, tối ưu sau.** Mọi thay đổi đều phải so với baseline trên cùng một tập đánh giá.
2. **Mỗi lần chỉ đổi một thứ.** Đổi cùng lúc model và chunking thì không biết cái nào có tác dụng.
3. **Không tinh chỉnh trên tập test.** Tinh chỉnh trên tập dev, chỉ chạy test khi chốt
   cấu hình (xem [03-danh-gia.md](03-danh-gia.md)).
4. **Ghi lại mọi thí nghiệm** vào [05-nhat-ky-thi-nghiem.md](05-nhat-ky-thi-nghiem.md),
   kể cả thí nghiệm thất bại.
5. **Nhìn dữ liệu thật.** Sau mỗi giai đoạn, đọc tay khoảng 20 câu hỏi bị sai.
6. **Tự viết trước, dùng thư viện sau.** Ví dụ: tự viết hàm Recall@k rồi mới đối chiếu
   với thư viện; tự viết vòng RAG rồi mới cân nhắc framework.

## 3. Lộ trình

Thời gian ước tính cho người làm bán thời gian (khoảng 8–10 giờ/tuần). Đi chậm hơn
cũng không sao, quan trọng là hiểu.

### Giai đoạn 0 — Khám phá dữ liệu (≈ 1 tuần)
**Mục tiêu:** Hiểu dữ liệu trước khi viết bất kỳ dòng code tìm kiếm nào.

Việc cần làm:
- Tạo môi trường Python và tải dữ liệu.
- Kiểm tra tên cột thật của corpus, queries, qrels (xem phần "cần kiểm tra" trong
  [02-du-lieu.md](02-du-lieu.md)).
- Thống kê độ dài điều luật và câu hỏi (theo ký tự, theo từ, theo token), số đáp án
  trên mỗi câu hỏi, các văn bản xuất hiện nhiều nhất.
- Đọc tay 30 cặp (câu hỏi, điều luật đúng). Ghi nhận xét: câu hỏi có dùng cùng từ
  với điều luật không? Có cần suy luận không?
- Tách tập dev từ train (tập test đã có sẵn).

**Đầu ra:** `notebooks/00_kham_pha.ipynb`, file `data/processed/` đã chuẩn hoá, mục "Nhận xét" trong `02-du-lieu.md`.
**Hoàn thành khi:** Trả lời được các câu hỏi ở mục 6 của [02-du-lieu.md](02-du-lieu.md).

### Giai đoạn 1 — BM25 baseline (≈ 1 tuần)
**Mục tiêu:** Có con số đầu tiên. Hiểu tìm kiếm theo từ khoá và hiểu các metric.

Việc cần làm:
- Tự cài đặt Recall@k, MRR@10, NDCG@10, rồi đối chiếu với thư viện `ranx`.
- BM25 với 3 cách tách từ: tách theo khoảng trắng, tách từ ghép tiếng Việt (pyvi),
  và có hoặc không bỏ stopword.
- Thử thêm tham số `k1` và `b` của BM25 (trên tập dev).

**Đầu ra:** `src/legal_rag/retrievers/bm25.py`, `src/legal_rag/evaluate.py`, các dòng đầu tiên trong leaderboard.
**Hoàn thành khi:** Giải thích được vì sao tách từ tiếng Việt làm thay đổi kết quả.

### Giai đoạn 2 — Dense retrieval (≈ 1–2 tuần)
**Mục tiêu:** Hiểu embedding, và biết khi nào nó thắng hoặc thua BM25.

Việc cần làm:
- Embed toàn bộ corpus bằng 2–3 model (xem [04-cong-nghe.md](04-cong-nghe.md)), lưu ra file `.npy`.
- Tìm kiếm bằng numpy (tích vô hướng), sau đó chuyển sang FAISS.
- Xử lý điều luật dài hơn giới hạn token của model (cắt bớt hay chia nhỏ? ghi lại ảnh hưởng).
- So sánh với BM25 **theo từng câu hỏi**: câu nào chỉ BM25 tìm đúng, câu nào chỉ dense tìm đúng?

**Đầu ra:** `retrievers/dense.py`, bảng so sánh, ít nhất 10 ví dụ phân tích.
**Hoàn thành khi:** Nêu được 2–3 kiểu câu hỏi mà dense thắng và 2–3 kiểu mà BM25 thắng.

### Giai đoạn 3 — Hybrid + Rerank (≈ 1 tuần)
**Mục tiêu:** Ghép các điểm mạnh lại với nhau, như các hệ thống thực tế đang làm.

Việc cần làm:
- Hybrid bằng Reciprocal Rank Fusion (RRF), và so với cách cộng điểm có trọng số đã chuẩn hoá.
- Lấy top 50–100 ứng viên, rồi chấm lại bằng cross-encoder reranker.
- Đo cả **độ trễ**: rerank cải thiện chất lượng bao nhiêu và tốn thêm bao nhiêu ms mỗi câu hỏi?

**Đầu ra:** `retrievers/hybrid.py`, `rerank.py`, biểu đồ chất lượng theo độ trễ.
**Hoàn thành khi:** Chọn được một cấu hình retrieval "chính thức" dựa trên số liệu trên tập dev.

### Giai đoạn 4 — Chunking (≈ 1 tuần)
**Mục tiêu:** Hiểu chunking ảnh hưởng đến kết quả ra sao.

Việc cần làm:
- So sánh: cả điều luật / cắt theo khoản / cửa sổ N token có overlap / thêm tên văn
  bản và tiêu đề điều vào đầu mỗi chunk.
- Chunk được tìm thấy thì quy về điều luật cha để chấm điểm (vì qrels tính theo điều luật).

**Đầu ra:** `chunking.py`, bảng so sánh.
**Hoàn thành khi:** Biết cách chunking nào tốt nhất cho dữ liệu này và giải thích được lý do.

### Giai đoạn 5 — Sinh câu trả lời (≈ 1–2 tuần)
**Mục tiêu:** Hoàn thiện phần "G": LLM trả lời dựa trên điều luật tìm được, có trích dẫn.

Việc cần làm:
- Viết prompt: chỉ trả lời dựa trên ngữ cảnh, trích dẫn `[Văn bản – Điều]`, nói rõ
  "không tìm thấy" khi ngữ cảnh không đủ.
- Đánh giá bằng LLM-as-judge: câu trả lời có bám nguồn không, trích dẫn có đúng điều
  luật không, có trả lời đúng câu hỏi không.
- Kiểm định giám khảo: tự chấm tay 30 câu rồi so với kết quả LLM chấm.
- Thử nghiệm: số đoạn ngữ cảnh đưa vào (k = 3, 5, 10), thứ tự sắp xếp ngữ cảnh.

**Đầu ra:** `generate.py`, bộ đánh giá sinh câu trả lời, báo cáo chi phí và độ trễ.
**Hoàn thành khi:** Có số liệu về độ bám nguồn và độ chính xác trích dẫn trên tập dev.

### Giai đoạn 6 — Nâng cao (≈ 2 tuần, tuỳ chọn)
Chọn 2–3 trong các hướng sau:
- Viết lại câu hỏi (query rewriting) hoặc HyDE bằng LLM.
- Fine-tune model embedding trên tập train (dùng hard negatives lấy từ BM25).
- Agentic retrieval: LLM tự quyết định khi nào tìm lại, đổi cách hỏi.
- Thêm metadata (loại văn bản, năm) để lọc khi tìm kiếm.

**Hoàn thành khi:** Mỗi kỹ thuật thử có một dòng trong leaderboard và một đoạn kết luận.

### Giai đoạn 7 — Triển khai (≈ 1 tuần)
- Chuyển chỉ mục vector sang Qdrant.
- Viết API bằng FastAPI (`POST /ask`, `GET /search`), UI bằng Streamlit hoặc Gradio.
- Đóng gói bằng Docker Compose, có tracing (Langfuse), log chi phí và độ trễ.
- Viết README hướng dẫn chạy, và một bài tổng kết các bài học rút ra.

**Hoàn thành khi:** Người khác clone repo, chạy `docker compose up` là dùng được.

## 4. Mốc kiểm tra

| Mốc | Khi nào | Câu hỏi cần trả lời được |
|---|---|---|
| M1 | Sau giai đoạn 1 | Baseline đạt bao nhiêu? Metric nào là chính, vì sao? |
| M2 | Sau giai đoạn 3 | Cấu hình retrieval tốt nhất là gì? Đánh đổi chất lượng/độ trễ ra sao? |
| M3 | Sau giai đoạn 5 | Hệ thống có bịa không? Bịa trong trường hợp nào? |
| M4 | Sau giai đoạn 7 | Người khác chạy được không? Mỗi câu hỏi tốn bao nhiêu tiền và bao nhiêu thời gian? |

## 5. Rủi ro và cách xử lý

| Rủi ro | Ảnh hưởng | Cách xử lý |
|---|---|---|
| Embed 61.000 điều luật trên CPU quá chậm | Kẹt ở giai đoạn 2 | Dùng model nhỏ trước, chạy bằng GPU trên Colab, lưu embedding ra file để chỉ chạy một lần |
| Tên cột hoặc định dạng dữ liệu khác dự kiến | Mất thời gian ở giai đoạn 0 | Viết một lớp `data.py` duy nhất để chuẩn hoá, các phần khác chỉ đọc qua lớp này |
| Lỡ tinh chỉnh trên tập test | Kết quả ảo | Tách dev/test ngay từ giai đoạn 0, đặt cờ `--split test` phải bật thủ công |
| Chi phí API ở giai đoạn 5 | Tốn tiền | Thử trên 100 câu dev trước, theo dõi `usage`, xem ước tính trong [04-cong-nghe.md](04-cong-nghe.md) |
| Ôm đồm nhiều kỹ thuật | Không xong | Giai đoạn 6 là tuỳ chọn, chỉ làm sau khi xong 0–5 |
