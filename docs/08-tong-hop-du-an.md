# 08. Tổng hợp dự án

Tài liệu này dành cho người chưa biết gì về dự án. Đọc hết mất khoảng 10 phút. Số liệu cập nhật ngày 2026-12-28.

## 1. Tóm tắt

**Legal RAG** là hệ thống hỏi đáp pháp luật tiếng Việt. Người dùng gõ một câu hỏi, hệ thống tìm trong 60.935 điều luật, trả lời ngắn gọn và chỉ rõ câu trả lời lấy từ điều nào, đoạn nào.

- **Tìm đúng luật:** trên 788 câu hỏi kiểm tra, 92,6% câu có đáp án nằm trong 5 điều tìm được, và 70,9% có đáp án đứng ngay hạng 1. Mỗi lần tìm mất khoảng 45 ms.
- **Trả lời:** model chạy ngay trên máy, không cần GPU, không tốn tiền API, câu hỏi không gửi ra ngoài. Đổi lại, mỗi câu mới mất khoảng 2–5 phút.
- **Độ tin cậy:** app tô sáng đoạn luật đã dùng để người đọc tự đối chiếu, từ chối khi không tìm thấy căn cứ, và cảnh báo khi có thể đã tìm trượt.

Đây là dự án để học kỹ thuật. Dữ liệu chốt năm 2021, nhiều văn bản đã hết hiệu lực, nên **không dùng để tư vấn pháp luật**.

![Trang hỏi đáp: câu trả lời bên trái, điều luật gốc với đoạn đã dùng được tô sáng bên phải](images/app.png)

## 2. Bài toán và dữ liệu

Hỏi thẳng một model ngôn ngữ về luật thì nó có thể bịa số điều hoặc mức phạt. **RAG** (Retrieval-Augmented Generation) xử lý việc này bằng hai bước: tìm điều luật liên quan trước, rồi bắt model chỉ trả lời dựa trên những điều đó.

Dữ liệu lấy từ cuộc thi Zalo AI Challenge 2021:

| | |
|---|---|
| Kho luật | 60.935 điều, thuộc hơn 3.200 văn bản (đã bỏ 490 điều bị trùng do viết sai số hiệu) |
| Câu hỏi có đáp án | 3.196 câu, đa số chỉ có một điều đúng |
| Chia tập | train 1.926, dev 482, test 788 |

Ba tập không có câu hỏi chung và không có điều luật đáp án chung, nên điểm test không bị đẹp giả. Dữ liệu chỉ cho biết điều luật nào đúng, **không có câu trả lời mẫu**. Vì vậy phần tìm kiếm đo được chính xác, còn phần trả lời phải đọc từng câu.

Chi tiết: [02-du-lieu.md](02-du-lieu.md).

## 3. Hệ thống hoạt động thế nào

```mermaid
flowchart TD
    Q[Câu hỏi] --> B[Tìm theo từ khóa<br/>BM25]
    Q --> D[Tìm theo nghĩa<br/>e5-small đã fine-tune]
    B --> H[Gộp điểm 0,4 / 0,6<br/>lấy 5 điều cao nhất]
    D --> H
    H --> M[Gemma 4 chép đoạn luật liên quan<br/>rồi viết câu trả lời]
    M --> K{Code kiểm tra<br/>đoạn chép}
    K -->|Có thật và khớp câu hỏi| A[Câu trả lời kèm trích dẫn]
    K -->|Không đạt| R[Từ chối trả lời]
```

1. **Chuẩn bị, làm một lần.** Mỗi điều luật được cắt theo khoản, thành 213.926 đoạn. Mỗi đoạn vào hai chỉ mục: từ khóa và vector.
2. **Tìm kiếm.** BM25 giỏi khi câu hỏi dùng đúng từ trong luật. Tìm theo nghĩa giỏi khi người hỏi diễn đạt khác. Hai điểm số được đưa về cùng thang rồi cộng lại. Điều luật lấy điểm của khoản khớp nhất.
3. **Chép bằng chứng.** Model phải chép nguyên văn đoạn luật liên quan, và ghi đoạn đó áp dụng cho ai, có khớp câu hỏi không.
4. **Code kiểm tra.** Từng đoạn chép được so với bản gốc. Mức phạt và hành vi phải nằm trong cùng một khoản. Nếu có đoạn dùng để trả lời mà không có thật, hoặc không đoạn nào khớp, hệ thống từ chối.
5. **Hiển thị.** Tên điều luật do code ghi, không phải model, nên không thể dẫn một điều không có trong nguồn. App hiện thêm văn bản được dẫn áp dụng cho ai.

Nguyên tắc chung: việc gì code làm chắc được thì không giao cho model.

## 4. Công nghệ

| Phần | Dùng | Lý do |
|---|---|---|
| Từ khóa | bm25s, tách từ bằng pyvi | Khoảng 1 ms mỗi câu, là mốc so sánh mạnh |
| Embedding | multilingual-e5-small, tự fine-tune | Đủ nhỏ để chạy và huấn luyện bằng CPU |
| Lưu vector | numpy, hoặc Qdrant khi chạy bằng Docker | Kết quả hai cách giống nhau; Qdrant tiện vận hành hơn |
| Trả lời | Gemma 4 E4B bản 4-bit, llama.cpp | Miễn phí, chạy trên máy, cần 5–6 GB RAM |
| Ứng dụng | FastAPI và một trang HTML | Đơn giản, đủ cho một ô hỏi và danh sách kết quả |
| Đóng gói | Docker Compose | Chạy cả hệ thống bằng một lệnh |

Dự án không dùng LangChain hay LlamaIndex. Các bước được tự viết để hiểu và đo được từng phần.

Chi tiết: [04-cong-nghe.md](04-cong-nghe.md).

## 5. Kết quả tìm kiếm

Hai con số chính:

- **R@5:** tỉ lệ câu có đáp án nằm trong 5 điều đầu. Đây là phần model được đọc.
- **MRR@10:** đáp án đứng càng cao thì điểm càng gần 1.

Dự án đã thử 26 cấu hình trên dev. Test chỉ dành cho cấu hình đã chốt và mỗi cấu hình chỉ chạy một lần.

| Bước | R@5 | MRR@10 | Độ trễ | Nhận xét |
|---|---|---|---|---|
| BM25 (E04) | .789 | .621 | 1 ms | Mốc ban đầu |
| Thêm tìm theo nghĩa (E24) | .891 | .721 | 28 ms | **Bước có lợi nhất** |
| Thêm rerank (E27) | .911 | .753 | 2,5 giây | Tốt hơn nhưng chậm |
| Cắt theo khoản, bỏ rerank (E37) | .918 | .769 | 41 ms | Ít nhất ngang rerank, nhanh hơn khoảng 60 lần |
| **Fine-tune embedding (E39)** | **.926** | **.801** | **45 ms** | **Cấu hình chính thức** |

Ở bước cuối, việc đáp án được xếp cao hơn là chắc chắn (MRR, p < .001). Mức tăng R@5 thì nhỏ và có thể do may rủi (p = .38).

Fine-tune mất 42 phút trên CPU thường, cộng khoảng 3 giờ để tính lại vector cho cả kho.

App còn có hai bước thêm sau, **chưa đo trên test** nên bảng trên không tính:

- **Hiểu cách nói đời thường** ("vượt đèn đỏ", "bằng lái"): trên 22 câu tự viết, số câu có đáp án trong top 5 tăng từ 13 lên 21 (G11).
- **Bỏ điều luật dành cho loại xe khác:** trên 44 câu dev bị ảnh hưởng, MRR@10 tăng từ .881 lên .955, R@5 giữ nguyên (G12).

## 6. Chất lượng câu trả lời

> Các số ở mục này do Claude đọc và chấm trên ít câu, **chưa có người kiểm lại**. Chỉ nên dùng để tham khảo.

| Tình huống | Kết quả |
|---|---|
| Đáp án có trong 5 điều tìm được | 55 ca đầu: 36/36 câu dùng được. 30 câu mới: 23/28 |
| Đáp án không có trong 5 điều | 19 câu: 9 từ chối, 5 vẫn đúng nhờ điều khác, 5 hỏng |
| Bám sát luật được dẫn | 2,0/2 trên 19 câu |
| Trả lời đúng điều được hỏi | 1,63/2 trên 19 câu |

Các số này đo trước lần siết bước kiểm đoạn chép ngày 2026-12-28. Riêng 30 câu mới dùng cấu hình tìm kiếm chính thức (E39), các số còn lại đo với E37.

Bốn kiểu lỗi còn lại:

- **Luật có thật nhưng sai đối tượng.** Hỏi về người lao động nói chung, model lấy nghị định về người giúp việc gia đình. Đây là lỗi nguy hiểm nhất, vì câu trả lời trông vẫn có căn cứ.
- **Từ chối dù đã tìm được đáp án.** Xảy ra ở 4/28 câu, một câu đã sửa. Ba câu còn lại do model đọc chưa tốt.
- **Chọn nhầm khoản.** Hỏi mức phạt khi *không có* giấy chứng nhận, model lấy mức của giấy *hết hiệu lực*.
- **Liệt kê thiếu mức phạt.** Hỏi rượu bia khi lái xe máy, model nêu đúng hai mức nhưng bỏ sót mức cao nhất. Hỏi về ô tô thì model lạc sang luật hình sự.

App giảm rủi ro bằng cách hiện luật gốc cạnh câu trả lời, và cảnh báo khi điểm tìm kiếm thấp. Trên dev, cảnh báo bắt được 23 trong 34 câu tìm trượt, và hiện ở 19% số câu.

## 7. Những quyết định đáng chú ý

**Giữ lại vì số liệu ủng hộ:**

- **Cắt theo khoản thay cho rerank.** Chất lượng ít nhất ngang nhau mà nhanh hơn hẳn.
- **Đặt điều luật hạng 1 ở cuối, sát câu hỏi.** Model dẫn đúng nhiều hơn một chút.
- **In phạm vi áp dụng bằng code.** Khi đưa vào prompt, model lúc dùng lúc không.

**Đã thử và bỏ:**

- **Thêm âm tiết rời vào chỉ mục từ khóa:** cứu 14 câu nhưng làm hỏng 20 câu.
- **Rerank mà cắt điều luật ở 512 token:** với các điều dài, R@5 giảm 9,4 điểm, vì phần chứa đáp án bị cắt mất.
- **Cho model đọc lại khi nó từ chối:** thêm 1 câu đúng, nhưng 4 câu khác thành lạc đề.

Quy tắc chọn luôn được ghi **trước** khi chạy, để không tự thuyết phục mình bằng kết quả đẹp. Ví dụ rõ nhất là fine-tune: R@5 tăng 2,3 điểm trên dev nhưng chỉ 0,9 điểm trên test.

Các bài học đầy đủ: [07-tong-ket.md](07-tong-ket.md). Toàn bộ thí nghiệm: [05-nhat-ky-thi-nghiem.md](05-nhat-ky-thi-nghiem.md).

## 8. Cách chạy

```bash
docker compose up --build     # rồi mở http://127.0.0.1:8000
```

- Cần khoảng 9 GB RAM cho Docker và 15 GB ổ đĩa.
- Lần đầu mất vài giờ để tải khoảng 6 GB và tính vector bằng CPU. Các lần sau dưới một phút.
- **Máy mới chạy E37, không phải E39**, vì model fine-tune không nằm trong git. Cách tạo lại nằm ở [mục E39 của nhật ký](05-nhat-ky-thi-nghiem.md#e39--fine-tune-embedding-trên-train).
- App chưa có đăng nhập và chỉ mở trên chính máy đó.

Cách chạy không cần Docker nằm trong [README](../README.md).

## 9. Giới hạn và hướng phát triển

**Giới hạn:**

- Kho gốc dừng ở năm 2021. Có thể [thêm luật mới](09-them-luat-moi.md) từ Word, text hoặc PDF có chữ, nhưng phần nào hết hiệu lực thì phải có người đối chiếu.
- Mỗi câu mới mất vài phút, một lúc chỉ phục vụ một người.
- Chưa có người kiểm chất lượng câu trả lời.
- Chưa ai chạy trọn từ đầu trên máy khác.

**Nên làm tiếp, theo thứ tự lợi ích:**

1. **Model trả lời mạnh hơn, chạy bằng GPU hoặc API.** Giải quyết cả tốc độ lẫn lỗi đọc sai, là hai điểm yếu lớn nhất.
2. **Nhờ người biết luật chấm** khoảng 30–50 câu trả lời.
3. **Giảm số câu tìm trượt**, hiện là 57/788 câu test.
4. **Bổ sung văn bản mới** và viết câu hỏi kiểm tra riêng cho chúng, nếu muốn đi xa hơn mục đích học.

## 10. Câu hỏi thường gặp

**Sao không dùng thẳng ChatGPT hay Claude?**
Model lớn vẫn có thể nhớ sai số điều hoặc mức phạt, và người đọc khó kiểm tra. Ở đây mỗi ý đều kèm đoạn luật gốc. Bước tìm kiếm cũng dùng được với model lớn hơn.

**Hệ thống có bịa không?**
Nó không thể dẫn một điều luật nằm ngoài 5 điều đã tìm, vì tên điều do code ghi. Nhưng nó vẫn có thể hiểu sai hoặc dùng luật cho sai đối tượng, nên người đọc cần xem đoạn gốc.

**92,6% nghĩa là trả lời đúng 92,6%?**
Không. Đó là tỉ lệ tìm được điều luật đúng. Tỉ lệ trả lời đúng thấp hơn và mới đo trên ít câu, xem mục 6.

**Sao chậm vậy?**
Tìm kiếm chỉ mất khoảng 45 ms. Gần như toàn bộ thời gian là model đọc luật và viết câu trả lời bằng CPU.

**Các câu mẫu hiện ngay là làm giả à?**
Không. Đó là câu trả lời thật của model, đã chạy trước và được lưu lại. App ghi rõ điều này cùng thời gian chạy thật ngay dưới câu trả lời.

## 11. Bản đồ mã nguồn

| Muốn xem | File |
|---|---|
| Đọc và chia dữ liệu | `src/legal_rag/data.py` |
| Cắt điều luật thành khoản | `src/legal_rag/chunking.py` |
| Tìm kiếm | `src/legal_rag/retrievers/` |
| Fine-tune embedding | `src/legal_rag/finetune.py` |
| Prompt, trả lời, kiểm đoạn chép | `src/legal_rag/generate.py` |
| Chạy Gemma trên máy | `src/legal_rag/local_llm.py` |
| Thêm luật mới | `src/legal_rag/laws.py` |
| API và trang web | `src/legal_rag/app.py`, `static/index.html` |
| Chỉ số đo và chạy thí nghiệm | `src/legal_rag/evaluate.py`, `experiment.py` |
| Cấu hình và kết quả từng lần chạy | `experiments/` |

Gặp từ lạ thì tra [06-thuat-ngu.md](06-thuat-ngu.md).
