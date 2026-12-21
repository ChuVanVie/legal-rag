# 05 — Nhật ký thí nghiệm

## Bảng kết quả (leaderboard) — tập DEV

Mỗi thí nghiệm một dòng. Cột Δ là chênh lệch Recall@5 so với dòng được ghi trong cột "So với".
Cột "Ý nghĩa?" dùng paired randomization test trên R@5 từng câu, 10.000 lần hoán đổi; ✓ khi p < 0.05.
Dev có 482 câu. Mọi thí nghiệm dùng corpus đã bỏ alias (60.935 điều), trừ khi ghi khác.

| ID | Ngày | Giai đoạn | Mô tả ngắn | R@1 | R@5 | R@10 | R@50 | MRR@10 | NDCG@10 | p50 ms | So với | Δ R@5 | Ý nghĩa? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E00 | 2026-12-21 | 1 | BM25, tách theo âm tiết | .544 | .766 | .828 | .923 | .646 | .687 | 1.4 | — | — | — |
| E01 | 2026-12-21 | 1 | BM25 + pyvi | .563 | .798 | .860 | .944 | .668 | .712 | 1.2 | E00 | +3.2 | ✓ p=.03 |
| E02 | 2026-12-21 | 1 | E01 + bỏ stopword (df ≥ 30%) | .555 | .784 | .843 | .942 | .658 | .700 | 0.8 | E01 | −1.4 | ✗ p=.12 |
| E03 | 2026-12-21 | 1 | E01 + bỏ cụm "được quy định như thế nào" | .572 | .803 | .860 | .944 | .674 | .716 | 1.1 | E01 | +0.5 | ✗ p=.51 |
| **E04** | 2026-12-21 | 1 | **E01 + k1=0.6, b=0.9 (dò trên dev)** | .577 | **.814** | .872 | .936 | .681 | .725 | 1.2 | E01 | +1.7 | ✗ p=.12 |
| E04raw | 2026-12-21 | 1 | E04 trên corpus gốc (giữ alias) | .562 | .810 | .872 | .936 | .673 | .719 | 1.2 | E04 | −0.4 | ✗ p=.49 |
| E05 | 2026-12-21 | 1 | E04 + index thêm âm tiết của từ ghép | .580 | .803 | .865 | .944 | .682 | .724 | 1.9 | E04 | −1.1 | ✗ p=.39 |
| E10 | | 2 | Dense e5-small | | | | | | | | E04 | | |
| E11 | | 2 | Dense bge-m3 | | | | | | | | E10 | | |
| E20 | | 3 | Hybrid RRF (BM25 + dense tốt nhất) | | | | | | | | | | |
| E21 | | 3 | E20 + rerank top 100 | | | | | | | | E20 | | |
| E30 | | 4 | Chunking theo khoản | | | | | | | | | | |

(Các ID từ E10 trở đi chỉ là gợi ý, cứ thêm hoặc bớt tuỳ ý.)

## Bảng kết quả — tập TEST (chỉ ghi khi chốt cấu hình)

Test có 788 câu.

| ID | Ngày | Cấu hình (ID dev) | R@1 | R@5 | R@10 | R@50 | MRR@10 | NDCG@10 | Ghi chú |
|---|---|---|---|---|---|---|---|---|---|
| T1 | 2026-12-21 | **E04** (chốt giai đoạn 1) | .496 | **.789** | .862 | .956 | .621 | .679 | So với E00 trên test: +3.4 R@5, p=.006 (thắng 59, thua 32) |
| T1-raw | 2026-12-21 | E04raw | .489 | .788 | .861 | .956 | .617 | .676 | Corpus gốc, **dùng số này khi so với MTEB** (NDCG@10) |
| T1-sàn | 2026-12-21 | E00 | .439 | .756 | .822 | .933 | .572 | .633 | Mức sàn (docs/03 phần C), không dùng để chọn gì |

## Bảng kết quả sinh câu trả lời (giai đoạn 5) — tập DEV

| ID | Ngày | Retrieval | Model sinh | k ngữ cảnh | Trích dẫn đúng | Bám nguồn (TB 0–2) | Đúng câu hỏi (TB 0–2) | Biết từ chối | Token vào/câu | Token ra/câu | Chi phí/câu | p50 s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | | | |

---

## Mẫu ghi một thí nghiệm

Sao chép khối dưới đây cho mỗi thí nghiệm:

```markdown
### E__ — <tên thí nghiệm>
- **Ngày:**
- **Giả thuyết:** Tôi nghĩ <thay đổi X> sẽ <tăng/giảm Y> vì <lý do>.
- **Thay đổi so với E__:** (chỉ một thay đổi)
- **Cấu hình:** experiments/<thư mục>/config.yaml
- **Kết quả:** R@5 = ..., MRR@10 = ..., p-value so với baseline = ...
- **Giả thuyết đúng không?**
- **Phân tích lỗi (≈ 20 câu sai):** L1: _, L2: _, L3: _, ... (mã lỗi xem 03-danh-gia.md mục A5)
- **Ví dụ đáng chú ý:**
- **Bài học:**
- **Bước tiếp theo:**
```

---

## Các thí nghiệm

Cấu hình ở `experiments/configs/`, kết quả ở `experiments/runs/<ngày>_<id>_<split>/`.
Chạy lại: `uv run python -m legal_rag.experiment experiments/configs/E04.yaml`.

### E00 — BM25, tách theo âm tiết
- **Ngày:** 2026-12-21
- **Giả thuyết:** Đây là baseline đơn giản nhất. Câu hỏi dùng nhiều từ giống điều luật (trung vị 83% âm tiết), nên R@5 đã khá cao ngay từ đầu.
- **Cấu hình:** `bm25s` (Lucene), k1=1.5, b=0.75, index `title + text`, chữ thường, bỏ dấu câu.
- **Kết quả:** R@5 = .766, MRR@10 = .646. Độ trễ p50 1,4 ms mỗi câu trên 61.000 điều (chạy CPU).
- **Giả thuyết đúng không?** Đúng. 3/4 câu đã có đáp án trong top 5 dù chưa có gì "thông minh".
- **Đối chiếu metric:** hàm tự viết khớp `ranx` (lệch tối đa 1e-16) ở mọi lần chạy.

### E01 — BM25 + pyvi
- **Ngày:** 2026-12-21
- **Giả thuyết:** Gom âm tiết thành từ ("lao_động") làm khớp chính xác hơn, nên R@5 tăng.
- **Thay đổi so với E00:** tách từ bằng pyvi.
- **Kết quả:** R@5 = .798 (**+3.2, p = .03**, thắng 34, thua 18). Mọi metric đều tăng.
- **Giả thuyết đúng không?** Đúng.
- **Vì sao tách từ làm thay đổi kết quả** (đọc các câu mà E00 và E01 cho kết quả khác nhau):
  - *pyvi thắng nhờ khớp đúng nghĩa từ ghép.* Câu "Xử lý vượt quá **định mức** … tham nhũng":
    tách theo âm tiết thì "mức" khớp nhầm "**Mức** độ nghiêm trọng của hành vi tham nhũng"
    (đáp án ở hạng 88). Với `định_mức` thì đáp án lên **hạng 1**. Tương tự, "bảo đảm thực hiện
    nghĩa vụ trong tương lai" đi từ hạng 8 lên 3. Âm tiết tiếng Việt rất đa nghĩa: "mức",
    "quy", "định", "cơ", "quan" đứng riêng gần như không mang nghĩa. Từ ghép mới mang nghĩa.
  - *pyvi thua khi câu hỏi và điều luật bị tách khác nhau.* Câu hỏi có `anh_chị_em`, còn điều
    luật viết "anh, chị, em" nên thành 3 token rời. Kết quả là đáp án từ hạng 2 rơi ra ngoài
    top 100. Tương tự: `phó_chỉ_huy` không khớp với "Phó Chỉ huy trưởng" (hạng 2 → 20),
    `xe_máy` không khớp với "xe gắn máy". Tách từ là một mô hình thống kê, và nó không nhất
    quán giữa câu hỏi ngắn và văn bản luật dài.
  - Cán cân: pyvi thắng 34 câu, thua 18 câu. Lợi ích từ độ chính xác lớn hơn thiệt hại từ tách không nhất quán.
- **Bài học:** Với tiếng Việt, đơn vị token quyết định cái gì được tính là "khớp". Từ đây trở đi dùng pyvi.

### E02 — Bỏ stopword (df ≥ 30%)
- **Ngày:** 2026-12-21
- **Giả thuyết:** Thay đổi rất nhỏ, vì IDF đã làm các từ phổ biến gần như không có điểm.
- **Thay đổi so với E01:** bỏ 44 từ xuất hiện trong ít nhất 30% số điều luật (và, của, các, có,
  được, quy_định, không, người, trường_hợp…). Danh sách lấy từ chính dữ liệu, không dùng danh sách có sẵn.
- **Kết quả:** R@5 = .784 (−1.4, p = .12, thắng 4, thua 11).
- **Giả thuyết đúng không?** Đúng một nửa. Thay đổi nhỏ và không có ý nghĩa thống kê, nhưng
  theo hướng **giảm**. Lý do có thể là danh sách có các từ mang nghĩa trong ngữ cảnh pháp luật
  như "không", "người", "trường_hợp", "khoản".
- **Bài học:** BM25 không cần stopword. IDF đã làm việc đó, và làm "mềm" hơn.

### E03 — Bỏ cụm "được quy định như thế nào" ở cuối câu hỏi
- **Ngày:** 2026-12-21
- **Giả thuyết:** 37% câu hỏi có cụm này. Nó không mang thông tin nhưng vẫn cộng điểm cho các
  điều có chữ "quy định", nên bỏ đi sẽ tăng R@5.
- **Thay đổi so với E01:** regex bỏ cụm hỏi cuối câu (danh sách lấy từ n-gram cuối câu phổ
  biến nhất của tập **train**).
- **Kết quả:** R@5 = .803 (+0.5, p = .51, thắng 6, thua 4).
- **Giả thuyết đúng không?** Không. Ảnh hưởng gần như bằng 0, cùng lý do với E02: các từ đó có IDF rất thấp.
- **Bài học:** Không giữ lại (phức tạp thêm mà không có lợi đã chứng minh được). Có thể thử lại với dense ở giai đoạn 2,
  vì dense không có IDF để "tự lờ đi" các cụm rập khuôn.

### E04 — Dò k1, b (cấu hình chốt giai đoạn 1)
- **Ngày:** 2026-12-21
- **Giả thuyết:** Kho có nhiều điều cực dài chứa gần như mọi từ. Bão hoà tf sớm (k1 thấp) và phạt
  độ dài mạnh (b cao) sẽ giúp các điều ngắn, đúng trọng tâm nổi lên.
- **Thay đổi so với E01:** k1 1.5 → 0.6, b 0.75 → 0.9. Lưới 7 × 6 trên dev (`python -m legal_rag.sweep`,
  bảng ở `experiments/runs/2026-12-21_E04_dev/sweep.csv`).
- **Kết quả dò:** vùng tốt là k1 0.4–0.8 và b 0.9–1.0, R@5 khoảng .81. k1 cao (2.0) và b thấp (0.3)
  đều tệ, R@5 khoảng .75–.76. Ô tốt nhất (k1=0.6, b=1.0; .817) nằm ở mép lưới, nên chọn
  **k1=0.6, b=0.9** ở giữa vùng tốt để bớt rủi ro khớp may với dev.
- **Kết quả:** R@5 = .814 (+1.7 so với E01, **p = .12, chưa có ý nghĩa**; thắng 14, thua 6).
- **Giả thuyết đúng không?** Hướng thì đúng (k1 thấp và b cao tốt hơn), nhưng mức cải thiện
  chưa đủ lớn để khẳng định với 482 câu.
- **Phân tích lỗi** (92/482 câu có R@5 < 1; đọc tay 20 câu ngẫu nhiên, seed=7):

  | Mã | Số câu | Ví dụ |
  |---|---|---|
  | L4 — Nhiều điều gần giống | **8** | "Giao dịch chứng khoán phái sinh" → ra TT 11/2016 (cũ) thay vì NĐ 158/2020 (mới). "Nhiệm vụ của **Bộ Y tế** trong khắc phục bom mìn" → ra nhiệm vụ của Bộ LĐTBXH và Bộ Quốc phòng trong cùng nghị định, vì "bom, mìn, vật, nổ" lặp ở mọi điều còn "y_tế" chỉ chiếm 2,4 điểm |
  | L8 — Điều "Phạm vi điều chỉnh / Đối tượng áp dụng" lấn át *(mã mới)* | **5** | "Sở hữu kết quả nghiên cứu đề tài cấp Bộ Y tế" → ra Điều 1 và Điều 3 của đúng thông tư đó (điểm 20 so với 15,5) |
  | L5 — Cần suy luận hoặc nhiều điều | 3 | "16 tuổi có được tự mua xe máy?" → đáp án là "Người chưa thành niên" (BLDS) |
  | L1 — Lệch từ vựng | 2 | "Đi học trung cấp lý luận chính trị có bị **trừ lương**?" → "viên chức **được cử tham gia đào tạo, bồi dưỡng** được hưởng tiền lương" (đáp án ngoài top 100) |
  | L3 — Điều dài, phần liên quan chỉ là một khoản | 1 | "Giấy bảo vệ đặc biệt là gì?" → khoản 1 của điều "Giải thích từ ngữ" rất dài, bị phạt độ dài |
  | L7 — Nhãn có vấn đề | 1 | "Bị tuyên bố chết quay về có đòi lại tài sản?" → top 1 là Luật HNGĐ Điều 67 ("vợ, chồng bị tuyên bố đã chết mà trở về"), có vẻ cũng đúng |
  | L2, L6 | 0 | |

  Vị trí của đáp án trong 92 câu sai: hạng 6–10 có 33 câu, 11–50 có 30, 51–100 có 8, ngoài top 100 có 21.
- **Bài học:**
  1. **Phần lớn lỗi là xếp hạng sai, không phải tìm không ra.** 77% câu sai vẫn có đáp án trong top 100,
     và R@100 = .95. BM25 đã đưa đúng điều luật vào danh sách ứng viên, chỉ xếp nó chưa đủ cao.
     Đây đúng là việc của reranker (giai đoạn 3).
  2. L4 và L8 chiếm 13/20 câu: từ khoá đúng, nhưng là **điều luật bên cạnh**. BM25 không phân biệt
     được từ nào là trọng tâm câu hỏi ("Bộ Y tế") với từ nào là bối cảnh ("bom mìn").
  3. L1 (lệch từ vựng), điểm mạnh chính của dense, chỉ chiếm 2/20. **Dự đoán cho giai đoạn 2:**
     dense đứng riêng khó thắng BM25 rõ rệt trên bộ này. Hybrid và rerank có triển vọng hơn.
- **Bước tiếp theo:** giai đoạn 2 (dense). So mọi kết quả với E04.

### E04raw — E04 trên corpus gốc (giữ 490 điều alias)
- **Ngày:** 2026-12-21
- **Mục đích:** đo ảnh hưởng của việc bỏ alias (02-du-lieu.md mục 7.7), và có số so được với MTEB.
- **Kết quả:** dev R@5 .810 (−0.4; thắng 0, thua 2). Test R@5 .788 (thua 1 câu), NDCG@10 .676 so với .679.
- **Bài học:** Bỏ alias đúng về nguyên tắc nhưng ảnh hưởng nhỏ với BM25. Có thể sẽ lớn hơn với dense,
  vì hai bản giống hệt nhau sẽ có cùng vector và luôn đứng cạnh nhau.

### E05 — Index thêm âm tiết của từ ghép (thất bại)
- **Ngày:** 2026-12-21
- **Giả thuyết:** Phân tích E01 cho thấy pyvi thua khi tách không nhất quán ("anh_chị_em" so với
  "anh, chị, em"). Thêm âm tiết làm lưới an toàn, còn từ ghép vẫn giữ độ chính xác, nên R@5 sẽ tăng.
- **Thay đổi so với E04:** mỗi từ ghép được index thêm các âm tiết của nó:
  `lao_động` → `lao_động`, `lao`, `động`.
- **Kết quả:** R@5 = .803 (−1.1, p = .39, thắng 14, thua 20). MRR gần như không đổi (.682 so với .681).
- **Giả thuyết đúng không?** Không. Lưới an toàn có cứu được 14 câu, nhưng làm hỏng 20 câu.
  Giải thích có thể: mỗi từ ghép giờ được tính hai lần (cả từ ghép lẫn âm tiết), nên nhiễu kiểu
  "mức" khớp "mức độ" mà pyvi đã loại bỏ lại quay về. k1 và b được dò cho pyvi, có thể không còn hợp,
  nhưng không dò lại để tránh "đuổi theo nhiễu" trên dev.
- **Bài học:** Ý tưởng hợp lý từ phân tích lỗi vẫn phải được đo. Lỗi tách từ không nhất quán là
  có thật, nhưng sửa ở tầng BM25 thì được ít mất nhiều. Hãy để dense lo phần này.

### Mốc M1 (sau giai đoạn 1)
- **Baseline đạt bao nhiêu?** BM25 + pyvi (E04): test **R@5 = .789**, MRR@10 = .621,
  NDCG@10 = .679 (corpus gốc: .676). Độ trễ khoảng 1 ms mỗi câu trên CPU. Đây là mức sàn khá cao cho các giai đoạn sau.
- **Metric nào là chính, vì sao?** Vẫn là **R@5**: LLM sẽ đọc 5 điều luật, nên điều đúng phải
  nằm trong top 5. Phân tích lỗi cho thấy thêm một lý do nên theo dõi cả **R@50/R@100**:
  chúng cho biết trần mà reranker có thể đạt (hiện tại .956/.970 trên test).
- **Dev và test:** dev cho số cao hơn test khoảng 2,5 điểm R@5 và 6 điểm MRR. Đó là chênh lệch
  bình thường sau khi đã chọn cấu hình trên dev, cộng với khác biệt giữa hai tập câu hỏi.
  Thứ tự E00 < E04 vẫn giữ nguyên trên test (p = .006).
