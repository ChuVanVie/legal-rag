# 02 — Dữ liệu

## 1. Nguồn

| | |
|---|---|
| Tên | Zalo AI Challenge 2021 — Legal Text Retrieval |
| Bản dùng | [GreenNode/zalo-ai-legal-text-retrieval-vn](https://huggingface.co/datasets/GreenNode/zalo-ai-legal-text-retrieval-vn) (định dạng MTEB, tên task trong MTEB là `ZacLegalTextRetrieval`) |
| Giấy phép | MIT (theo metadata trên Hugging Face) |
| Ngôn ngữ | Tiếng Việt |
| Bản dự phòng | [nntoan209/ZaloLegal](https://huggingface.co/datasets/nntoan209/ZaloLegal): định dạng gốc của cuộc thi (`legal_corpus.json`, `train_question_answer.json`) |

## 2. Bài toán

Cho một câu hỏi tiếng Việt, tìm các **điều luật** trong kho văn bản trả lời được câu hỏi đó.

Ví dụ minh hoạ (không phải dữ liệu thật):
> **Câu hỏi:** Người lao động được nghỉ bao nhiêu ngày phép năm?
> **Điều luật đúng:** Bộ luật Lao động – Điều "Nghỉ hằng năm"

Dữ liệu gốc chỉ có câu hỏi và điều luật liên quan, **không có câu trả lời mẫu**.
Điều này quyết định cách đánh giá ở giai đoạn 5 (xem [03-danh-gia.md](03-danh-gia.md)).

## 3. Cấu trúc file (trên Hugging Face)

| File | Kích thước | Nội dung |
|---|---|---|
| `corpus.jsonl` | 115 MB | Kho điều luật (JSONL) |
| `corpus/test-00000-of-00001.parquet` | 33.6 MB | Kho điều luật (Parquet) |
| `queries.jsonl` | 552 kB | Câu hỏi (JSONL) |
| `queries/test-00000-of-00001.parquet` | 68 kB | Câu hỏi tập test (Parquet) |
| `qrels/train.jsonl` | 231 kB | Đáp án tập train: câu hỏi → điều luật |
| `qrels/test.jsonl` | 73 kB | Đáp án tập test |

### Schema (đã xác nhận ở giai đoạn 0)

```text
corpus.jsonl   _id (str), title (str), text (str)     _id = "<số hiệu văn bản>+<số điều>", ví dụ "47/2011/tt-bca+7"
queries.jsonl  _id (str), text (str)                  chứa cả câu hỏi train lẫn test
qrels/*.jsonl  query-id (str), corpus-id (str), score (int, luôn = 1)
```

Bản tải về: revision `12d76d4d04b94ceada970fcfbe7fec20bfa97389` (lưu ở `data/raw/greennode/REVISION`).
Các file Parquet dùng tên cột `id` thay cho `_id`. Dự án chỉ đọc bản JSONL, qua `src/legal_rag/data.py`.

## 4. Số liệu (đã kiểm tra lại ở giai đoạn 0)

| Chỉ số | Giá trị |
|---|---|
| Điều luật | 61.425 dòng, id không trùng, thuộc 3.271 văn bản. Bỏ 490 điều "alias" (xem 7.7) thì còn **60.935** |
| Câu hỏi trong `queries.jsonl` | 3.298 dòng, nhưng chỉ có **3.196 id khác nhau** (102 dòng lặp y hệt) |
| Câu hỏi có đáp án train / test | 2.432 / 788 (24 câu nằm ở cả hai, xem mục 5) |
| Cặp đáp án train / test | 2.505 / 793 |
| Điều luật khác nhau từng là đáp án | train 1.785, test 447, **không điều nào chung** |
| Bản gốc cuộc thi | 2.556 câu train, 640 câu đánh giá (NAACL 2025 paper), khác với cách chia của bản MTEB |

Con số "818 câu hỏi" trên trang MTEB là số dòng của tập test (có lặp). Còn 788 là số
câu test khác nhau. Dự án có khoảng **3.200 câu hỏi có đáp án**, không phải khoảng 800.

**Hệ quả:**
- Mỗi câu hỏi có khoảng 1 điều luật đúng (trung bình 1,01–1,03; tối đa 3). Vì vậy
  Recall@k gần như bằng Hit@k.
- Chỉ khoảng 2.200 trên 61.000 điều luật từng là đáp án, nên phần lớn kho là "nhiễu".
- Bản MTEB **chia train/test theo điều luật**: điều đúng của test không bao giờ xuất
  hiện trong train. Đây là điều kiện khó hơn so với chia ngẫu nhiên, và quan trọng
  khi fine-tune ở giai đoạn 6.

## 5. Chia tập (đã chốt, `legal_rag.data.make_splits`)

| Tập | Số câu | Dùng để | Lấy từ |
|---|---|---|---|
| **train** | 1.926 | Fine-tune (giai đoạn 6), làm few-shot | `qrels/train.jsonl` trừ dev, trừ 24 câu cũng có trong test |
| **dev** | 482 | Tinh chỉnh tham số, chọn cấu hình, phân tích lỗi | Khoảng 20% câu hỏi train, **chia theo nhóm điều luật**, `seed=42` |
| **test** | 788 | Báo cáo kết quả cuối cùng, chạy ít lần | `qrels/test.jsonl`, giữ nguyên để so được với MTEB |

Danh sách id được lưu ở `data/processed/splits/{train,dev,test}.txt`. Chạy lại
`make_splits(overwrite=True)` cho ra đúng kết quả cũ.

Hai quyết định khác với kế hoạch ban đầu:
1. **Bỏ 24 câu hỏi nằm ở cả qrels train lẫn test.** Câu hỏi có nhiều điều đúng bị
   chia đôi đáp án: một phần ở train, một phần ở test. Ví dụ "Bị thương tật 25%, cơ quan
   nhà nước có khởi tố không?": train có `12/2017/qh14+1`, test có `101/2015/qh13+155`.
   Để chúng trong train thì fine-tune sẽ thấy trước câu hỏi của test.
2. **Dev chia theo nhóm điều luật, không theo từng câu hỏi.** Các câu hỏi có chung điều
   đúng được gom thành một nhóm, rồi cả nhóm vào dev hoặc train. Cách này mô phỏng đúng
   cách bản MTEB tạo test. Nếu chia ngẫu nhiên, dev sẽ dễ hơn test một cách giả tạo
   đối với model đã fine-tune.

Kiểm tra rò rỉ: giữa train, dev và test không có id câu hỏi chung, không có nội dung
câu hỏi trùng, và không có điều luật đúng chung.

> Lưu ý cho test: với 24 câu bị chia đôi đáp án, điều đúng nằm phía train **không**
> được tính là đúng khi chấm test. Đây là một nguồn lỗi nhãn (L7) nhỏ (khoảng 3% câu test).

## 6. Câu hỏi cần trả lời ở giai đoạn 0

Điền câu trả lời vào mục 7 bên dưới.

1. Tên cột thật của mỗi file là gì? `_id` của corpus có dạng gì (có chứa mã văn bản và số điều không)?
2. Phân bố độ dài điều luật (trung vị, p90, p99, lớn nhất) theo số từ và theo số token
   của model embedding định dùng? Bao nhiêu % điều luật dài hơn 512 token?
3. Phân bố độ dài câu hỏi?
4. Mỗi câu hỏi có bao nhiêu điều luật đúng (tối thiểu, trung bình, tối đa)?
5. Văn bản nào (luật, nghị định, thông tư...) xuất hiện nhiều nhất trong đáp án?
6. Trường `title` chứa gì? Có rỗng không?
7. Có điều luật trùng hoặc gần trùng nội dung không?
8. Đọc tay 30 cặp: bao nhiêu % câu hỏi **dùng cùng từ khoá** với điều luật đúng (có lợi
   cho BM25), bao nhiêu % **diễn đạt khác hẳn** (có lợi cho dense)?
9. Có lỗi dữ liệu không: văn bản rỗng, lỗi mã hoá, HTML còn sót?

## 7. Nhận xét (giai đoạn 0, 2026-12-21)

Chi tiết và code nằm ở `notebooks/00_kham_pha.ipynb`. Số liệu dưới đây tính trên corpus
đã bỏ alias (60.935 điều), trừ khi ghi khác.

**7.1 Schema và `_id`.** Xem mục 3. `_id` chứa số hiệu văn bản và số điều, nên tách được
`doc_id` (`47/2011/tt-bca`) và số điều (`7`). Loại văn bản đọc được từ ký hiệu: `tt`
(thông tư, 44%), `nđ` (nghị định, 35%), `qh` (luật, 12%), `ttlt`, `qđ`, `hđnn`. Có
54 điều không theo mẫu `số/năm/ký hiệu` (`21-lct/hđnn8`, văn bản cũ), không ảnh hưởng gì.

**7.2 Độ dài điều luật** (token của tokenizer e5, tính trên `"passage: " + title + text`):

| | Trung vị | Trung bình | p90 | p99 | Max |
|---|---|---|---|---|---|
| Ký tự | 826 | 1.295 | 2.658 | 7.509 | 252.881 |
| Âm tiết | 183 | 287 | 590 | 1.661 | 55.368 |
| Token | 226 | 346 | 694 | 1.937 | 67.399 |

- 17,6% điều luật dài hơn 512 token. **Riêng các điều là đáp án thì tỷ lệ này là 25,8%**
  (trung vị 243, p90 916): điều luật đúng có xu hướng dài hơn mức chung của kho.
- Các model giới hạn 512 token (họ e5) sẽ bị cắt mất phần cuối của khoảng 1/4 số đáp án,
  tức lỗi L3. Đây là lý do mạnh để thử bge-m3 (8192 token) và chunking ở giai đoạn 4.
- Có 4 "điều" dài trên 100.000 ký tự. Đó là các điều kiểu "Sửa đổi, bổ sung một số điều
  của..." gộp cả một văn bản. Ví dụ `12/2017/qh14+1` (sửa Bộ luật Hình sự, 67k token)
  là đáp án của một câu hỏi.

**7.3 Độ dài câu hỏi.** Ngắn và đều: trung vị khoảng 19 âm tiết, khoảng 26 token, tối đa 50
token. Ba tập có phân bố giống nhau. 93% kết thúc bằng dấu "?".

**7.4 Số điều đúng mỗi câu hỏi.** Tối thiểu 1, tối đa 3. Trung bình 1,03 (train), 1,03 (dev),
1,01 (test). Có 97–99% câu hỏi chỉ có đúng 1 điều đúng.

**7.5 Văn bản trong đáp án.** Nghị định chiếm 53% số đáp án (so với 35% của kho), thông tư
32%, luật 11%. Đặc biệt:
- **`100/2019/nđ-cp` (xử phạt vi phạm giao thông) chiếm 26% đáp án test và 22% đáp án dev**,
  nhưng chỉ 5% đáp án train. Dev giống test ở điểm này, đó là hệ quả tốt của cách chia
  theo nhóm.
- Các điều đáp án của nghị định này rất dài (trung vị 807 token, 63% dài hơn 512 token)
  và có cấu trúc "Phạt tiền từ X đến Y đối với một trong các hành vi sau: a) ... b) ...".
  Gần 15% câu hỏi hỏi mức phạt. Kiểu này nhiều khả năng hưởng lợi rõ từ chunking theo khoản.
- Các văn bản xuất hiện nhiều tiếp theo là `91/2015/qh13` (Bộ luật Dân sự),
  `41/2019/qh14`, `155/2020/nđ-cp` (chứng khoán), `35/2019/nđ-cp` (lâm nghiệp),
  `15/2020/nđ-cp` (viễn thông, CNTT).

**7.6 Trường `title`.** Không bao giờ rỗng. 100% có dạng `"Điều N. <tiêu đề điều>"` với N khớp
số điều trong id. Lưu ý:
- `title` là **tiêu đề điều, không phải tên văn bản**. Tên văn bản (ví dụ "Nghị định
  100/2019/NĐ-CP về xử phạt...") không có trong dữ liệu, chỉ có số hiệu trong id. Muốn
  thêm tên văn bản vào chunk ở giai đoạn 4 thì phải tự tạo từ số hiệu.
- **356 điều có `text` rỗng**, toàn bộ nội dung nằm trong `title` (ví dụ "Điều 2. Thông tư
  này có hiệu lực thi hành kể từ ngày..."). Vì vậy **luôn index `title + text`**.

**7.7 Trùng nội dung.**
- **5 nghị định có mặt hai lần với id viết khác**: `nd-cp` hoặc `nð-cp` (chữ eth của
  tiếng Iceland) bên cạnh `nđ-cp`. Gồm `155/2020`, `24/2020`, `91/2019`, `102/2017`,
  `146/2018`, tổng 490 điều có text giống hệt. Qrels **chỉ** dùng bản `nđ-cp`, nên nếu
  giữ cả hai thì tìm ra bản alias vẫn bị chấm sai, đồng thời đẩy bản đúng xuống. Đã bỏ
  bằng `load_corpus(drop_aliases=True)`, là mặc định. Với kết quả cần so trực tiếp với
  MTEB thì chạy thêm với `drop_aliases=False` (corpus gốc).
- Sau khi bỏ alias, còn 1.154 điều (1,9%, 350 nhóm) trùng text với điều khác. Phần lớn
  là điều khoản thủ tục như "có hiệu lực từ...", "trường hợp văn bản dẫn chiếu bị thay
  thế...", hoặc các thông tư phí gần như sao chép nhau (`160/161/163/2016/tt-btc+6`).
  **33 đáp án có bản sao y hệt mang id khác**. Hệ thống tìm ra bản sao sẽ bị chấm sai,
  nên khi phân tích lỗi cần ghi nhận là L7, không phải lỗi retrieval.
- Chưa kiểm tra trùng gần đúng (near-duplicate). Để dành khi cần (L4).

**7.8 Từ khoá: câu hỏi so với điều luật đúng.**
- Đo tự động: tỷ lệ âm tiết của câu hỏi có xuất hiện trong điều luật đúng có **trung
  vị 0,83** (dev), 0,86 (test). Chỉ khoảng 6–8% câu có tỷ lệ dưới 0,6.
  → **BM25 nhiều khả năng sẽ là baseline mạnh.** Đừng ngạc nhiên nếu dense model nhỏ thua nó.
- 37% câu hỏi chứa cụm rập khuôn "được quy định như thế nào". Cụm này không mang thông tin,
  nên là thí nghiệm stopword đáng làm ở giai đoạn 1.
- Đọc tay 30 cặp ngẫu nhiên **từ train** (không nhìn dev/test), Claude phân loại sơ bộ
  (nên đọc lại và chỉnh):

  | Nhóm | Số câu | Ví dụ |
  |---|---|---|
  | Câu hỏi gần như lặp lại **tiêu đề điều** | 13 (43%) | "Căn cứ phân định ranh giới rừng gồm những gì?" → "Điều 3. Căn cứ phân định ranh giới rừng" |
  | Cùng từ khoá, nhưng nằm **sâu trong thân điều** (câu hỏi cụ thể hơn điều) | 7 (23%) | "Gây mất trật tự ở rạp chiếu phim bị phạt bao nhiêu?" → điểm b khoản 1 Điều 5 Nghị định 167/2013 |
  | **Diễn đạt khác** hoặc **cần suy luận** | 10 (33%) | "Nhập khẩu **máy in**…" → "thiết bị in"; "Thẻ BHYT hộ gia đình đóng theo tháng?" → "Phương thức đóng BHYT"; "Phạt **2 tỷ** với tổ chức…" → điều chỉ ghi mức tối đa 1 tỷ cho cá nhân, tổ chức gấp đôi |

  Một số cặp có nhãn đáng ngờ (L6/L7). Ví dụ "Người Mỹ gốc Việt có được đăng ký hộ khẩu
  thường trú?" có đáp án là "Hồ sơ đăng ký thường trú". "Tiêu chuẩn thành viên Hội đồng…"
  có đáp án là điều về "chức năng, nhiệm vụ, cơ cấu" của Hội đồng.
  Có câu cần 2 điều thuộc 2 văn bản: điều gốc và điều sửa đổi bãi bỏ một phần (L5).

**7.9 Lỗi dữ liệu.** Dữ liệu khá sạch:
- Mọi text đã chuẩn Unicode NFC. Có 1 ký tự thay thế `�` (không thuộc đáp án nào).
- Không có HTML hay lỗi mã hoá thật. Phép lọc thô bắt được 35 trường hợp "mojibake" và
  5 "thẻ HTML", nhưng đọc tay thì là chữ "XÃ" trong "CỘNG HÒA XÃ HỘI" và các chỗ để
  trống kiểu `<mã tỉnh>`, `15 < n ≤ 50`.
- 356 điều có text rỗng (xem 7.6), 102 dòng câu hỏi lặp (xem mục 4), 5 văn bản alias
  (xem 7.7).

**Tóm lại, những điều cần nhớ cho các giai đoạn sau:**
1. Index `title + text`, dùng corpus đã bỏ alias.
2. BM25 sẽ khó đánh bại. Cần thử bỏ cụm rập khuôn ở câu hỏi.
3. Khoảng 1/4 số đáp án dài hơn 512 token, nghiêng hẳn về Nghị định 100/2019. Cắt
   ngắn khi embed sẽ gây hại, nên chunking theo khoản là hướng đáng kỳ vọng.
4. Có trần nhãn (L7): khoảng 33 đáp án có bản sao, cộng với 24 câu test bị chia đôi đáp án.

## 8. Lưu ý sử dụng

- Thư mục `data/` không đưa lên git (đã có trong `.gitignore`), trừ `data/processed/splits/` để cố định cách chia tập.
- Dữ liệu đã chuẩn hoá: `data/processed/{corpus,queries,qrels}.parquet`, do notebook 00 tạo.
- Dữ liệu là văn bản pháp luật năm 2021, **không phản ánh pháp luật hiện hành**.
- Khi công bố kết quả, ghi rõ nguồn dữ liệu và phiên bản (commit hash trên Hugging Face).
