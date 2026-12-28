# 09. Thêm luật mới vào app

Kho gốc dừng ở năm 2021. Trang này hướng dẫn thêm văn bản mới và bỏ phần luật cũ đã hết hiệu lực. Không cần huấn luyện lại model.

## 1. Chuẩn bị file

| File | Dùng được không |
|---|---|
| Word `.docx` | Được, nên dùng nhất |
| `.txt` (UTF-8) | Được. Có thể chép chữ từ trang web của văn bản rồi dán vào |
| PDF có chữ thật | Được, nhưng phải xem lại kỹ hơn |
| Word đời cũ `.doc` | Mở bằng Word, LibreOffice hoặc Google Docs rồi lưu thành `.docx` |
| PDF scan, ảnh, PDF scan đã OCR | Không. OCR sai một chữ số là sai mức phạt, mà app không tự phát hiện được |

Nguồn nên dùng: [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn). Với văn bản đã sửa đổi nhiều lần, hãy tìm **văn bản hợp nhất**.
Văn bản chỉ sửa vài điểm thì đọc riêng rất khó hiểu, và app sẽ nhắc điều này.

## 2. Xem thử

```bash
uv run python -m legal_rag.laws add "D:/luat/168.docx"
```

Lệnh này **không lưu gì**. Nó in ra số hiệu, ngày hiệu lực, danh sách điều, các câu nói về bãi bỏ hoặc thay thế, và những mục cần xem lại.
Hãy so số điều với bản gốc. Nếu app không đọc được số hiệu hoặc ngày hiệu lực thì thêm `--id 168/2024/nđ-cp` hoặc `--effective 2025-01-01`.

## 3. Ghi phần luật cũ hết hiệu lực, rồi lưu

Bước này cần người đọc văn bản, thường ở điều "Hiệu lực thi hành" gần cuối. Bỏ qua thì app có thể trả lời theo luật cũ.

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

## Cách hoạt động

- Mỗi văn bản là một file JSON trong `data/laws/`, được đưa lên git vì phần đối chiếu hiệu lực làm bằng tay.
- Kho gốc không bị sửa và thí nghiệm không đọc `data/laws/`, nên các số đo cũ vẫn chạy lại được. Khi chưa thêm luật nào, top 50 của E39 trên 482 câu dev giống hệt trước.
- Văn bản có tác dụng từ ngày hiệu lực, xét lúc bật app. Văn bản chưa tới ngày thì vẫn lưu được; đến ngày đó hãy chạy `python -m legal_rag.setup` rồi bật lại app.
- Khoản hoặc điểm bị bãi bỏ được thay bằng "(đã hết hiệu lực)" để số thứ tự không đổi.

## Giới hạn

- **R@5 = .926 đo trên kho gốc, không áp dụng cho luật mới.** Nên viết 20–30 câu hỏi về luật mới để kiểm tra.
- Ngưỡng cảnh báo "Nên kiểm tra kỹ" cũng chọn trên kho gốc. Thêm nhiều luật thì nên chọn lại.
- Mỗi văn bản chỉ có một ngày hiệu lực. Nếu vài khoản có hiệu lực muộn hơn, app chỉ cảnh báo lúc nhập.
- Phụ lục không được nhập.
- Các câu mẫu có thể không còn câu trả lời lưu sẵn khi luật liên quan thay đổi, nên phải chờ model trả lời lại.
