# 07. Tổng kết

Viết ngày 2026-12-25, cập nhật 2026-12-28. Cả 7 giai đoạn đã xong. Giai đoạn 6 gồm: hiện đối tượng áp dụng (G7), cảnh báo khi có thể đã tìm trượt (G8) và fine-tune embedding (E39).
Chi tiết từng thí nghiệm nằm ở [05-nhat-ky-thi-nghiem.md](05-nhat-ky-thi-nghiem.md).

## Kết quả

Tìm đúng điều luật, đo trên 788 câu test. Mỗi cấu hình chỉ chạy test một lần, sau khi đã chốt trên train và dev.

| Bước | Cấu hình | R@5 | MRR@10 | Độ trễ p50 |
|---|---|---|---|---|
| Từ khóa | BM25 + tách từ pyvi (E04) | .789 | .621 | khoảng 1 ms |
| Thêm nghĩa | Hybrid BM25 + e5-small (E24) | .891 | .721 | 28 ms |
| Thêm rerank | E24 + MiniLM, top 10 (E27) | .911 | .753 | 2,5 giây |
| Chia theo khoản, bỏ rerank | E37 | .918 | .769 | 41 ms |
| **Fine-tune e5-small** | **E39** | **.926** | **.801** | **45 ms** |

App dùng **E39**: E37 với e5-small đã fine-tune trên train. So với E37 trên test, đáp án đứng hạng 1 nhiều hơn rõ rệt (.662 lên .709, p < .001), còn mức tăng R@5 chưa đủ ý nghĩa thống kê (p = .38).
Về câu trả lời thì hai cấu hình gần như hòa: đọc mù 30 câu dev, E39 có 25 câu dùng được, E37 có 23, và E39 từ chối nhầm nhiều hơn (G9).

Trả lời bằng Gemma 4 E4B 4-bit trên CPU, 55 ca trên dev, đo khi còn dùng E37 (Claude đọc, chưa có người chấm):

- Khi 5 điều tìm được có đáp án: 36/36 câu trả lời dùng được. Trên 30 câu mới ở G9 thì **kém hơn**: 23/26 với E37, 23/28 với E39.
- Khi không có đáp án: 9/19 từ chối, 5/19 vẫn đúng nhờ điều luật khác, **5/19 hỏng**.
- Không thấy bịa điều luật hay số tiền.
- Mỗi câu mất 143 giây (p50), 239 giây (p95), 0 đồng tiền API.

## Bài học

1. **Hybrid là bước có lợi nhất.** Thêm một model embedding nhỏ vào BM25 được +10,2 điểm R@5, tốn chưa tới 30 ms. Hai cách tìm sai ở những câu khác nhau.
2. **Chia văn bản đúng chỗ đáng hơn thêm model.** Chia theo khoản cho kết quả ít nhất ngang với rerank (hơn .007 trên test, chưa đủ ý nghĩa thống kê) mà nhanh hơn khoảng 60 lần.
3. **Ý hay vẫn phải đo.** Lỗi tách từ là có thật, nhưng cách sửa bằng cách thêm âm tiết cứu 14 câu và làm hỏng 20 câu (E05).
4. **Trích dẫn đúng chưa phải trả lời đúng.** Lỗi còn lại không phải bịa luật, mà là lấy luật có thật cho sai đối tượng: nghị định về người giúp việc
   được trả lời như luật chung, đèn đỏ ở đường ngang được trả lời thay cho đèn đỏ ở ngã tư. Kiểm từng chữ trích dẫn không bắt được lỗi này.
5. **Đừng giao hết quyết định từ chối cho model nhỏ.** Prompt v2 chỉ từ chối 1/10 câu không có đáp án. Ở v3, code quyết định dựa trên việc còn đoạn chép nào vừa khớp bản gốc
   vừa đúng đối tượng hay không. Tốt hơn, nhưng vẫn chưa đủ.
6. **Ghi quy tắc chọn trước khi chạy.** Ở G5, kết quả đẹp nhưng chưa đạt mức đã ghi, nên phải thử lại trên câu mới (G6) thay vì sửa mức.
7. **Công cụ lớn hơn không tự làm kết quả tốt hơn.** Với 213.926 vector, Qdrant vét cạn cho đúng kết quả của numpy và chậm hơn khoảng 20 ms. Lý do dùng nó là vận hành, không phải chất lượng.
8. **Điều gì code làm chắc được thì đừng nhờ model.** Đưa đối tượng áp dụng của văn bản vào prompt lúc có tác dụng lúc không; để app tự in ra cạnh câu trả lời thì luôn đúng với nguồn (G7).
9. **Fine-tune model nhỏ không cần GPU.** 1.685 cặp câu hỏi – điều luật, học 42 phút trên CPU, đáp án đứng hạng 1 trên test tăng từ .662 lên .709. Tốn nhất là embed lại cả kho, khoảng 3 giờ (E39).
10. **Số dev luôn đẹp hơn thật.** R@5 của E39 tăng 2,3 điểm trên dev nhưng chỉ 0,9 điểm trên test (T4). Vì vậy tập test chỉ được chạy một lần.
11. **Đọc từng câu bị đổi, đừng chỉ nhìn tổng.** Bản sửa đầu của bước kiểm đoạn chép làm tăng số câu trả lời được, nhưng một câu trong đó nêu sai mức phạt (G10).

## Mốc M4

- **Người khác chạy được không?** Có `docker compose up`, đã chạy trọn trên máy này với dữ liệu có sẵn. Bước tải dữ liệu và embed đã thử riêng trong container trống.
  **Chưa ai chạy trọn từ đầu trên máy khác**, và lần đầu mất vài giờ vì phải embed bằng CPU.
- **Mỗi câu tốn bao nhiêu?** 0 đồng tiền API, 2–4 phút và khoảng 8 GB RAM khi chạy bằng Docker. Gần như toàn bộ thời gian là model đọc và viết; tìm kiếm chỉ mất vài chục ms.

## Giới hạn

- Dữ liệu chốt năm 2021, nhiều văn bản đã hết hiệu lực. Không dùng để tư vấn pháp luật.
- Chất lượng câu trả lời mới do một model đọc, trên ít câu. Chưa có người chấm để kiểm lại, nên chỉ dùng để tham khảo.
- App chạy cho một người, trên một máy, không có đăng nhập.

## Nên làm tiếp

1. **Giảm tiếp số câu tìm trượt:** còn 7% câu test (57/788) không có đáp án nào trong top 5. Trên dev, app cảnh báo được 23 trong 34 câu như vậy.
2. **Bớt từ chối nhầm:** ở G9, E39 từ chối 4/28 câu dù nguồn có đáp án. Một câu do lỗi kiểm đoạn chép, đã sửa; bước kiểm giờ còn chặn được việc ghép mức phạt của khoản này với hành vi của khoản khác. Ba câu do model tự đánh dấu "không khớp"; cho đọc lại thì hại nhiều hơn lợi nên đã bỏ (G10). Muốn hơn nữa cần model mạnh hơn.
3. **Model nhanh hơn:** GPU hoặc API. Tốc độ hiện tại chỉ hợp để trình diễn với câu đã chạy trước.
