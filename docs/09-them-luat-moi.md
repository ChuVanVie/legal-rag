# 09. Thêm luật mới vào app

Kho gốc dừng ở năm 2021. Trang này hướng dẫn thêm văn bản mới và bỏ phần luật cũ đã hết hiệu lực. Không cần huấn luyện lại model.

## 1. Chuẩn bị file

| File | Dùng được không |
|---|---|
| Word `.docx` | Được, nên dùng nhất |
| `.txt` (UTF-8) | Được. Có thể chép chữ từ trang web của văn bản rồi dán vào |
| PDF có chữ thật | Được, nhưng phải xem lại kỹ hơn. Chú thích cuối trang và trang ảnh lẻ được bỏ, app sẽ báo |
| Word đời cũ `.doc` | Được nếu máy có `antiword`, vốn đi kèm Git for Windows. Không có thì mở bằng Google Docs rồi tải xuống dạng `.docx` |
| PDF scan, ảnh, PDF scan đã OCR | Không. OCR sai một chữ số là sai mức phạt, mà app không tự phát hiện được |

Nguồn nên dùng: [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn). Với văn bản đã sửa đổi nhiều lần, hãy tìm **văn bản hợp nhất**.
Văn bản chỉ sửa vài điểm thì đọc riêng rất khó hiểu, và app sẽ nhắc điều này.

## 2. Xem thử

```bash
uv run python -m legal_rag.laws add "D:/luat/168.docx"
```

Lệnh này **không lưu gì**. Nó in ra số hiệu, ngày hiệu lực, danh sách điều, **đề xuất phần luật cũ bị thay thế** kèm câu gốc, và những mục cần xem lại.
Hãy so số điều với bản gốc. Nếu app không đọc được số hiệu hoặc ngày hiệu lực thì thêm `--id 168/2024/nđ-cp` hoặc `--effective 2025-01-01`.

## 3. Ghi phần luật cũ hết hiệu lực, rồi lưu

App đọc các câu "bãi bỏ", "thay thế", "hết hiệu lực" rồi đề xuất, bạn đối chiếu với câu gốc in ngay phía trên. Nếu đồng ý:

```bash
uv run python -m legal_rag.laws add "D:/luat/168.docx" --save --replaces auto
```

App chỉ đề xuất khi hiểu trọn câu. Ba phần sau bạn vẫn phải tự đọc:

- **KHÔNG TỰ ĐOÁN ĐƯỢC:** câu có ngoại lệ ("trừ Điều 5"), hoặc bỏ cả chương, phụ lục, một nội dung. Cần bỏ gì thì ghi thêm `--replaces "..."` cạnh `auto`.
- **SỬA nội dung luật cũ:** app không tự sửa chữ trong luật cũ. Nên nhập văn bản hợp nhất nếu có.
- **Bị một văn bản thứ ba bãi bỏ:** đọc file này thì không thể biết, phải tra tình trạng hiệu lực trên vbpl.vn.

Muốn tự ghi thì làm như sau. Ghi thiếu thì app có thể trả lời theo luật cũ.

```bash
uv run python -m legal_rag.laws add "D:/luat/168.docx" --save --replaces "100/2019/nđ-cp+5-11,12.1,12.2.c"
```

Ví dụ trên chỉ minh hoạ cách ghi, **không phải** danh sách đầy đủ của Nghị định 168.

| Cách ghi | Nghĩa |
|---|---|
| `100/2019/nđ-cp` | Cả văn bản |
| `100/2019/nđ-cp+6` | Điều 6 |
| `100/2019/nđ-cp+5-11` | Điều 5 đến Điều 11 |
| `100/2019/nđ-cp+12.1` | Khoản 1 Điều 12 |
| `100/2019/nđ-cp+12.2.c` | Điểm c khoản 2 Điều 12 |
| `auto` | Dùng các phần app đề xuất |
| `none` | Không thay thế gì trong kho |

- Có thể dùng `--replaces` nhiều lần cho nhiều văn bản. Ghi nhầm điều không tồn tại thì app báo lỗi và không lưu.
- Còn mục "CẦN XEM LẠI" thì phải kiểm tra xong rồi thêm `--accept-warnings`.
- Khi lưu, app chỉ tính vector cho phần mới. Thử với 268 khoản mất 44 giây trên i3-10100.
- **Tắt rồi bật lại app** để dùng luật mới.

## 4. Xem và gỡ

```bash
uv run python -m legal_rag.laws list
uv run python -m legal_rag.laws remove 168/2024/nđ-cp   # phần luật cũ có hiệu lực trở lại
```

## Dùng với Docker

Đặt file vào thư mục `data/`, rồi thay `uv run` bằng `docker compose run --rm setup`, đường dẫn bắt đầu bằng `/app/data/`. Sau đó chạy `docker compose restart app`. Cách này chưa được chạy thử.

```bash
docker compose run --rm setup python -m legal_rag.laws add /app/data/168.docx
```

## Đã thử với luật thật

Luật Trật tự, an toàn giao thông đường bộ 36/2024/QH15, bản PDF hợp nhất năm 2026: tách đủ 89 điều. So Điều 1–23 với bản PDF Công báo năm 2024: 16 điều giống hệt,
7 điều khác đều do luật sửa đổi hoặc dòng "Xem tiếp Công báo", không có lỗi trích chữ. Trang 74 của bản hợp nhất là ảnh nên thiếu khoản 4–7 Điều 89, app có cảnh báo.

Nghị định 168/2024/NĐ-CP, bản `.doc` từ vbpl.vn: tách đủ 55 điều. File nằm ở `tests/data/168.2024.NĐ.CP.doc` và được test tự động dùng để kiểm tra việc nhập. Thử trong kho tạm, bỏ cả Nghị định 100/2019:

- "Xe máy không đội mũ bảo hiểm" trả lời đúng mức mới, 400.000–600.000 đồng, cho cả người lái và người ngồi sau.
- "Ô tô vượt đèn đỏ" lúc đầu bị từ chối, vì luật viết là "không chấp hành hiệu lệnh của đèn tín hiệu giao thông". Sau khi thêm bảng cách nói đời thường (docs/05 mục G11), app trả lời đúng 18–20 triệu đồng.
- Hỏi về nồng độ cồn khi lái ô tô thì điều đứng đầu là của Nghị định 142/2017 (hàng hải), không phải Nghị định 168.

Phần đề xuất cho Nghị định 168 khớp hoàn toàn với danh sách 185 mục lập riêng trước đó: 180 mục có trong kho, 5 mục không có. Chạy thử trên 3.266 văn bản của kho gốc, app đề xuất
từ 1.077 câu. Đọc ngẫu nhiên vài chục văn bản thì các lỗi tìm thấy đã được sửa, nhưng chưa có số đo độ chính xác, nên vẫn cần người đối chiếu.

Khi nhập nghị định này, nhớ kiểm tra tình trạng mới nhất: theo Công báo và báo chí, Nghị định 238/2026 sửa đổi nó từ 15/8/2026, và Nghị định 81/2026 bãi bỏ toàn bộ Nghị định 100/2019 từ 15/5/2026.

## Cách hoạt động

- Mỗi văn bản là một file JSON trong `data/laws/`, được đưa lên git vì phần đối chiếu hiệu lực làm bằng tay.
- Kho gốc không bị sửa và thí nghiệm không đọc `data/laws/`, nên các số đo cũ vẫn chạy lại được. Khi chưa thêm luật nào, top 50 của E39 trên 482 câu dev giống hệt trước.
- Văn bản có tác dụng từ ngày hiệu lực, xét lúc bật app. Văn bản chưa tới ngày thì vẫn lưu được; đến ngày đó hãy chạy `python -m legal_rag.setup` rồi bật lại app.
- Khoản hoặc điểm bị bãi bỏ được thay bằng "(đã hết hiệu lực)" để số thứ tự không đổi.

## Giới hạn

- Luật mới dùng từ khác với cách dân hay nói thì thêm một dòng vào bảng trong `src/legal_rag/everyday.py`.
- **R@5 = .926 đo trên kho gốc, không áp dụng cho luật mới.** Nên viết 20–30 câu hỏi về luật mới để kiểm tra.
- Ngưỡng cảnh báo "Nên kiểm tra kỹ" cũng chọn trên kho gốc. Thêm nhiều luật thì nên chọn lại.
- Mỗi văn bản chỉ có một ngày hiệu lực. Nếu vài khoản có hiệu lực muộn hơn, app chỉ cảnh báo lúc nhập.
- Phụ lục không được nhập.
- Các câu mẫu có thể không còn câu trả lời lưu sẵn khi luật liên quan thay đổi, nên phải chờ model trả lời lại.
