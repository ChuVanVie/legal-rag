# 03 — Đánh giá

Đây là tài liệu quan trọng nhất của dự án. Không đo được thì không biết mình đang
làm tốt lên hay tệ đi.

Hệ thống RAG có hai phần, và **hai phần phải đánh giá riêng**:

```
Câu hỏi ──► [Retrieval: tìm điều luật] ──► [Generation: LLM viết câu trả lời] ──► Câu trả lời
                    ▲                                    ▲
          Đánh giá bằng qrels                 Đánh giá bằng LLM-as-judge
          (có đáp án sẵn, chính xác,          + kiểm tra trích dẫn
          không tốn tiền)                     (tốn tiền, cần kiểm định)
```

Nếu retrieval không tìm được điều luật đúng thì LLM giỏi đến đâu cũng không cứu được.
Vì vậy giai đoạn 1–4 chỉ tập trung vào retrieval.

---

## Phần A — Đánh giá retrieval

### A1. Các metric

Ký hiệu: với mỗi câu hỏi *q*, `R(q)` là tập điều luật đúng (lấy từ qrels), và
`top_k(q)` là k kết quả đầu tiên hệ thống trả về.

**Recall@k:** trong số điều luật đúng, tìm được bao nhiêu % trong top k?

```
Recall@k(q) = |R(q) ∩ top_k(q)| / |R(q)|
```

Đây là **metric quan trọng nhất cho RAG**, vì LLM chỉ đọc k đoạn ngữ cảnh. Điều luật
đúng không nằm trong top k thì LLM không có cách nào biết đến nó.
Nên đo ở k = 1, 3, 5, 10, 20, 50 (k = 50 hoặc 100 dùng cho giai đoạn rerank: điều luật
đúng có nằm trong danh sách ứng viên không).

**MRR@10 (Mean Reciprocal Rank):** điều luật đúng đầu tiên đứng ở vị trí thứ mấy?

```
RR(q) = 1 / (vị trí của kết quả đúng đầu tiên)    (= 0 nếu không có kết quả đúng trong top 10)
MRR@10 = trung bình RR(q) trên mọi câu hỏi
```

**NDCG@10:** chấm điểm cả thứ tự, kết quả đúng càng đứng trên thì điểm càng cao.
Đây là metric chính của MTEB, dùng để so với kết quả công bố của người khác.

```
DCG@k  = Σ_{i=1..k}  rel_i / log2(i + 1)        (rel_i = 1 nếu kết quả thứ i đúng, ngược lại = 0)
IDCG@k = DCG@k của thứ tự lý tưởng (mọi kết quả đúng nằm trên cùng)
NDCG@k = DCG@k / IDCG@k
```

### A2. Ví dụ tính tay

Câu hỏi *q* có 1 điều luật đúng là `D7`. Hệ thống trả về: `[D3, D7, D1, D9, D2]`.

| Metric | Cách tính | Kết quả |
|---|---|---|
| Recall@1 | D7 không nằm ở vị trí 1 | 0 |
| Recall@3 | D7 nằm trong top 3 | 1 |
| RR | D7 ở vị trí 2, nên 1/2 | 0.5 |
| NDCG@5 | DCG = 1/log2(3) = 0.631; IDCG = 1/log2(2) = 1 | 0.631 |

👉 Bài tập ở giai đoạn 1: tự viết hàm tính, kiểm tra bằng ví dụ này, rồi đối chiếu
kết quả với thư viện `ranx` trên toàn bộ tập dev. Hai kết quả phải khớp nhau.

### A3. Metric chính

| Vai trò | Metric | Lý do |
|---|---|---|
| **Chính (dùng để chọn cấu hình)** | **Recall@5** | Khớp với cách dùng thật: đưa 5 đoạn ngữ cảnh vào LLM |
| Phụ | MRR@10, NDCG@10 | Đo chất lượng thứ tự, và so được với các paper/MTEB |
| Phụ | Recall@50 | Mức trần cho reranker |
| Vận hành | Độ trễ p50/p95 (ms/câu), thời gian xây chỉ mục, dung lượng chỉ mục | Một hệ thống chính xác hơn 1% nhưng chậm hơn 10 lần thường không đáng |

### A4. Quy trình đánh giá

1. **Cố định** tập dev và test ngay từ giai đoạn 0 (seed=42, lưu danh sách id ra file).
2. Mọi thí nghiệm chạy trên **dev**. Ghi kết quả vào [05-nhat-ky-thi-nghiem.md](05-nhat-ky-thi-nghiem.md).
3. Chỉ chạy **test** khi kết thúc giai đoạn 1, 3, 4, 6, mỗi lần với đúng một cấu hình đã chốt.
4. Mỗi lần chạy lưu ra `experiments/<ngày>_<tên>/`:
   - `config.yaml`: model, tham số, phiên bản dữ liệu
   - `run.json`: top 100 kết quả cho từng câu hỏi (để phân tích lại mà không phải chạy lại)
   - `metrics.json`
5. **Kiểm định ý nghĩa thống kê:** tập dev chỉ có khoảng vài trăm câu, nên chênh 1–2 điểm
   có thể chỉ là ngẫu nhiên. Dùng paired t-test hoặc randomization test (`ranx.compare`
   có sẵn). Chỉ kết luận "A tốt hơn B" khi p < 0.05.

### A5. Phân tích lỗi

Sau mỗi giai đoạn, lấy khoảng 20 câu hỏi mà hệ thống tìm sai (điều luật đúng không nằm
trong top 5) và gán cho mỗi câu một loại lỗi:

| Mã | Loại lỗi | Ví dụ dấu hiệu |
|---|---|---|
| L1 | Lệch từ vựng | Câu hỏi dùng từ đời thường, luật dùng thuật ngữ ("bỏ việc" và "đơn phương chấm dứt hợp đồng") |
| L2 | Lỗi tách từ | "học sinh" bị tách thành "học" + "sinh" |
| L3 | Điều luật quá dài | Phần liên quan nằm cuối điều luật, bị cắt mất khi embed |
| L4 | Nhiều điều luật gần giống | Tìm ra điều luật đúng nội dung nhưng thuộc văn bản khác (nghị định cũ và mới) |
| L5 | Câu hỏi cần suy luận | Phải kết hợp nhiều điều luật |
| L6 | Câu hỏi mơ hồ | Chính mình đọc cũng không chắc đáp án |
| L7 | Nhãn có vấn đề | Kết quả hệ thống trả về có vẻ đúng nhưng không có trong qrels |
| L8 | Điều tổng quát lấn át *(thêm ở giai đoạn 1)* | "Điều 1. Phạm vi điều chỉnh", "Điều 2. Đối tượng áp dụng", "Giải thích từ ngữ" của đúng văn bản đứng trên điều đúng, vì chúng tóm tắt cả văn bản nên chứa đủ từ khoá |

Đếm số câu theo từng loại để biết **lỗi nào phổ biến nhất**, rồi chọn kỹ thuật tiếp theo
để sửa đúng lỗi đó. Ví dụ: nhiều lỗi L1 thì thử dense hoặc viết lại câu hỏi; nhiều lỗi
L3 thì thử chunking.

---

## Phần B — Đánh giá sinh câu trả lời (giai đoạn 5)

Bộ dữ liệu **không có câu trả lời mẫu**, nên không so sánh được với đáp án chuẩn.
Thay vào đó, đo 4 tiêu chí:

| Tiêu chí | Câu hỏi | Cách đo |
|---|---|---|
| **Trích dẫn đúng** | Câu trả lời có trích dẫn điều luật đúng (có trong qrels) không? | Tự động: tách trích dẫn ra khỏi câu trả lời rồi so với qrels |
| **Bám nguồn** | Mọi khẳng định trong câu trả lời có dựa trên ngữ cảnh đã cung cấp không? | LLM-as-judge |
| **Trả lời đúng câu hỏi** | Câu trả lời có đi thẳng vào câu hỏi không? | LLM-as-judge |
| **Biết từ chối** | Khi ngữ cảnh không chứa điều luật đúng, hệ thống có nói "không tìm thấy" không? | Cố ý đưa ngữ cảnh sai vào khoảng 50 câu, đếm tỷ lệ từ chối |

### B1. Rubric cho LLM-as-judge (bản nháp)

Đưa cho giám khảo: câu hỏi, các đoạn ngữ cảnh, câu trả lời. Giám khảo trả về JSON:

```json
{
  "faithfulness": 0 | 1 | 2,   // 2: mọi khẳng định có trong ngữ cảnh; 1: có chi tiết nhỏ không có nguồn; 0: có thông tin bịa
  "relevance": 0 | 1 | 2,      // 2: trả lời trực tiếp; 1: trả lời một phần; 0: lạc đề
  "reason": "giải thích ngắn"
}
```

Lưu ý:
- Yêu cầu giám khảo **giải thích trước rồi mới cho điểm** thì kết quả ổn định hơn.
- Dùng structured output (JSON schema) để kết quả luôn đọc được bằng code.
- Giám khảo nên là model khác với model sinh câu trả lời, hoặc ít nhất dùng prompt khác,
  để giảm thiên vị.

### B2. Kiểm định giám khảo

Đừng tin LLM-as-judge khi chưa kiểm tra:
1. Tự chấm tay 30 câu theo đúng rubric ở trên.
2. Cho LLM chấm 30 câu đó.
3. Tính tỷ lệ đồng ý (hoặc Cohen's kappa). Nếu dưới khoảng 80% thì sửa rubric, rồi lặp lại.

### B3. Chi phí và độ trễ
Với mỗi cấu hình, ghi lại: số token đầu vào và đầu ra trung bình mỗi câu, chi phí mỗi
câu, chi phí cho toàn bộ tập dev, và độ trễ đầu-cuối. Xem cách ước tính trong
[04-cong-nghe.md](04-cong-nghe.md#5-chi-phí-ước-tính).

---

## Phần C — Mốc so sánh

Để biết kết quả của mình ở mức nào, so với:
- **BM25 của chính mình** (giai đoạn 1): mức sàn.
- **Bảng xếp hạng MTEB** (task `ZacLegalTextRetrieval`): kết quả NDCG@10 của các model
  embedding đã công bố. Chạy được bằng thư viện `mteb` để đối chiếu trực tiếp.
- **Các paper dùng ZaloLegal2021**, ví dụ paper NAACL 2025 về truy hồi pháp luật Việt–Anh.

> Lưu ý: chỉ so được khi **cùng tập test và cùng metric**. Ghi rõ điều này khi báo cáo.
