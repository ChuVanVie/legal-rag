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
| E10 | 2026-12-21 | 2 | Dense e5-small, cắt ở 512 token | .544 | .796 | .854 | .939 | .655 | .702 | 27 | E04 | −1.9 | ✗ p=.39 |
| **E11** | 2026-12-21 | 2 | **E10 + cửa sổ phụ cho điều dài (MaxP)** | .579 | **.839** | .894 | .942 | .699 | .745 | 27 | E10 | +4.4 | ✓ p=.0004 |
| E20 | 2026-12-21 | 3* | Hybrid RRF: E04 + E10 | .584 | .843 | .887 | .966 | .699 | .745 | 29 | E04 | +2.9 | ✗ p=.058 |
| E22 | 2026-12-21 | 3* | Hybrid RRF: E04 + E11 | .634 | .849 | .901 | .966 | .736 | .775 | ≈30 | E20 | +0.5 | ✗ p=.60 |
| **E23** | 2026-12-21 | 3* | **Hybrid cộng điểm min-max 0.5/0.5: E04 + E11** | .647 | **.860** | .914 | .964 | .751 | .788 | 31 | E22 | +1.1 | ✗ p=.16 |
| **E24** | 2026-12-21 | 3 | **Hybrid z-score 0.5/0.5 (dò trên train, S30)** | .653 | **.865** | .920 | .964 | .755 | .792 | 29 | E23 | +0.5 | ✗ p=.37 |
| E21 | 2026-12-21 | 3 | E24 + rerank top 20, MiniLM, cắt 512 token | .619 | .851 | .909 | .964 | .726 | .767 | 2.664 | E24 | −1.5 | ✗ p=.35 |
| **E26** | 2026-12-21 | 3 | **E21 + chấm từng cửa sổ của điều dài (MaxP, 350 âm tiết)** | .706 | **.893** | .925 | .964 | .793 | .823 | 8.937 | E21 | +4.3 | ✓ p=.0001 |
| **E27** | 2026-12-22 | 3 | **E26 với độ sâu 10 thay vì 20** | .709 | **.891** | .920 | .964 | .795 | .823 | 3.998 | E26 | −0.2 | ✗ p=1.0 |
| E25 | | 3 | E26 với bge-reranker-v2-m3 (Colab) | | | | | | | | E26 | | |
| E30 | 2026-12-22 | 4 | BM25 E04, chunk theo khoản, header tiêu đề | .625 | .833 | .896 | .943 | .724 | .763 | 4 | E04 | +1.9 | ✗ p=0.15 |
| E31 | 2026-12-22 | 4 | E30 + số hiệu văn bản trong header | .628 | .833 | .900 | .945 | .729 | .768 | 4 | E30 | +0.0 | ✗ p=1.00 |
| E32 | 2026-12-22 | 4 | E30 + tách khoản dài theo điểm | .607 | .833 | .891 | .945 | .710 | .752 | 5 | E30 | +0.0 | ✗ p=1.00 |
| E33 | 2026-12-22 | 4 | BM25 E04, cửa sổ trượt 200/50 | .605 | .821 | .866 | .942 | .704 | .741 | 5 | E30 | −1.2 | ✗ p=0.28 |
| E34 | 2026-12-22 | 4 | **E24 với BM25 theo khoản (E31)** | .673 | .882 | .923 | .968 | .769 | .804 | 34 | E24 | +1.7 | ✗ p=0.10 |
| **E35** | 2026-12-22 | 4 | **Dense e5-small theo khoản, header số hiệu + tiêu đề** | .665 | **.890** | .928 | .971 | .767 | .805 | 40 | E11 | +5.1 | ✓ p=.0004 |
| **E36** | 2026-12-22 | 4 | **Hybrid 0.5/0.5, BM25 và dense đều theo khoản** | .712 | **.900** | .941 | .975 | .803 | .835 | 46 | E34 | +1.9 | ✓ p=.033 |
| **E37** | 2026-12-22 | 4 | **E36 với trọng số BM25/dense 0.4/0.6 (dò trên train)** | .705 | **.902** | .947 | .975 | .802 | .835 | 51 | E36 | +0.1 | ✗ p=1.0 |
| E38 | 2026-12-22 | 4 | E37 + rerank top 10 (cách chấm như E27) | .715 | .915 | .947 | .975 | .807 | .838 | 3.843 | E37 | +1.3 | ✗ p=.25 |
| **E39** | 2026-12-25 | 6 | **E37 với e5-small fine-tune trên train (2 lượt)** | .737 | **.925** | .955 | .986 | .828 | .857 | 49 | E37 | +2.4 | ✓ p=.049 |

\* Hybrid chạy thử sớm ở giai đoạn 2 vì code đã sẵn. Giai đoạn 3 sẽ dò trọng số và đo đầy đủ.
Độ trễ của dense đo từng câu một (encode câu hỏi cộng tìm kiếm) trên CPU. Số p50 của E22 (41 ms) bị nhiễu do máy bận nên ghi ≈30.

## Bảng kết quả — tập TEST (chỉ ghi khi chốt cấu hình)

Test có 788 câu.

| ID | Ngày | Cấu hình (ID dev) | R@1 | R@5 | R@10 | R@50 | MRR@10 | NDCG@10 | Ghi chú |
|---|---|---|---|---|---|---|---|---|---|
| T1 | 2026-12-21 | **E04** (chốt giai đoạn 1) | .496 | **.789** | .862 | .956 | .621 | .679 | So với E00 trên test: +3.4 R@5, p=.006 (thắng 59, thua 32) |
| T1-raw | 2026-12-21 | E04raw | .489 | .788 | .861 | .956 | .617 | .676 | Corpus gốc, **dùng số này khi so với MTEB** (NDCG@10) |
| T1-sàn | 2026-12-21 | E00 | .439 | .756 | .822 | .933 | .572 | .633 | Mức sàn (docs/03 phần C), không dùng để chọn gì |
| **T2** | 2026-12-22 | **E27** (chốt giai đoạn 3, chính xác) | .636 | **.911** | .931 | .977 | .753 | .797 | So với T2-nhanh: +2.0 R@5, p=.023 (thắng 29, thua 13) |
| T2-nhanh | 2026-12-22 | **E24** (chốt giai đoạn 3, nhanh) | .596 | **.891** | .931 | .977 | .721 | .772 | So với T1: +10.2 R@5, p=.0001 (thắng 85, thua 5) |
| **T3** | 2026-12-22 | **E37** (chốt giai đoạn 4) | .662 | **.918** | .948 | .981 | .769 | .813 | So với T2-nhanh: +2.7 R@5, p=.003 (thắng 36, thua 14) |
| T3-rerank | 2026-12-22 | E38 (E37 + rerank top 10) | .641 | .923 | .948 | .981 | .761 | .807 | So với T3: +0.5 R@5, p=.58 (thắng 17, thua 13); MRR −0.9, p=.39 |
| **T4** | 2026-12-28 | **E39** (E37 + e5-small fine-tune, app đang dùng) | **.709** | **.926** | .957 | .984 | **.801** | .839 | So với T3: +0.9 R@5, p=.38 (thắng 27, thua 20); MRR +3.2, p<.001 |

## Bảng kết quả sinh câu trả lời (giai đoạn 5) — tập DEV

| ID | Ngày | Retrieval | Model sinh | k ngữ cảnh | Trích dẫn đúng | Bám nguồn (TB 0–2) | Đúng câu hỏi (TB 0–2) | Biết từ chối | Token vào/câu | Token ra/câu | Chi phí/câu | p50 s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G1 | 2026-12-23 | E37 | Gemma 4 E4B 4-bit, trên máy, không suy nghĩ, prompt v1 | 5 | 24/25 khi nguồn có đáp án; 24/30 tính chung | chưa chấm | chưa chấm | 7/15 | 4.023 | 189 | 0 đồng | 130 |
| G2-v1 | 2026-12-23 | E37 | như G1, câu mới (`--skip 30`) | 5 | 17/19 khi nguồn có đáp án; 17/20 tính chung | chưa chấm | chưa chấm | **7/10** | 4.046 | 220 | 0 đồng | 133 |
| G2-v2 | 2026-12-23 | E37 | prompt v2, 400 âm tiết mỗi điều, cùng các câu với G2-v1 | 5 | 17/19; 17/20 (2 câu hết token) | chưa chấm | chưa chấm | **1/10** | 2.610 | 550 | 0 đồng | 128 |
| G3-v1 | 2026-12-23 | E37 | như G1, câu mới (`--skip 60`) | 5 | 16/18 khi nguồn có đáp án; 16/20 tính chung | chưa chấm | chưa chấm | 7/15 | 4.443 | 217 | 0 đồng | 129 |
| **G3-v3** | 2026-12-23 | E37 | **prompt v3 (chọn)**, 400 âm tiết mỗi điều, cùng các câu với G3-v1 | 5 | 16/18; 16/20 | 2,0 / 2 (Claude chấm) | 1,63 / 2 (Claude chấm) | 7/15 | 2.855 | 523 | 0 đồng | 133 |
| G4-k3 | 2026-12-24 | E37 | như G3-v3, cùng 20 câu thường | 3 | 17/17 khi nguồn có đáp án; 17/20 tính chung | chưa chấm | chưa chấm | chưa đo | 1.866 | 485 | 0 đồng | 101 |
| G4-k10 | 2026-12-24 | E37 | như G3-v3, cùng 20 câu thường | 10 | 17/20; 17/20 | chưa chấm | chưa chấm | chưa đo | 5.288 | 591 | 0 đồng | 242 |
| G5-đảo | 2026-12-24 | E37 | như G3-v3, cùng 20 câu thường, hạng 1 đứng cuối | 5 | 18/18 khi nguồn có đáp án; 18/20 tính chung | chưa chấm | chưa chấm | chưa đo | 2.855 | 470 | 0 đồng | 135 |
| G6-xuôi | 2026-12-24 | E37 | như G3-v3, câu mới (`--skip 90`) | 5 | 16/18 khi nguồn có đáp án; 16/20 tính chung (1 câu hết token) | chưa chấm | chưa chấm | 8/15 | 2.553 | 577 | 0 đồng | 145 |
| **G6-đảo** | 2026-12-24 | E37 | **cấu hình chọn: v3, k = 5, hạng 1 đứng cuối**, cùng các câu với G6-xuôi | 5 | 18/18; 18/20 | chưa chấm | chưa chấm | 7/15 | 2.553 | 532 | 0 đồng | 140 |
| G9-E37 | 2026-12-28 | E37 | như G6-đảo, câu mới (`--skip 130`) | 5 | 22/26 khi nguồn có đáp án; 22/30 tính chung (2 câu hết token) | chưa chấm | chưa chấm | chưa đo | 2.390 | 678 | 0 đồng | 169 |
| **G9-E39** | 2026-12-26 | **E39** | như G6-đảo, cùng các câu với G9-E37; **cấu hình app đang dùng** | 5 | 23/28; 23/30 | chưa chấm | chưa chấm | chưa đo | 2.288 | 584 | 0 đồng | 150 |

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

### E10 — Dense e5-small, cắt ở 512 token
- **Ngày:** 2026-12-21
- **Giả thuyết:** Từ phân tích E04 (L1 chỉ chiếm 2/20 lỗi), dense đứng riêng sẽ không thắng BM25 rõ rệt.
- **Cấu hình:** `intfloat/multilingual-e5-small`, tiền tố `query: `/`passage: `, embed `title + "\n" + text`
  cắt ở 512 token, vector chuẩn hoá và tìm bằng tích vô hướng (numpy). Corpus không có alias.
- **Kết quả:** R@5 = .796 (−1.9 so với E04, p = .39), MRR@10 = .655, R@100 = .961 (BM25 .952).
  Embed cả corpus mất khoảng 1 giờ 40 phút trên CPU.
- **Giả thuyết đúng không?** Đúng: thua nhẹ, không có ý nghĩa thống kê. Nhưng điều đáng chú ý là **thắng 44, thua 52**:
  hai hệ sai ở những câu rất khác nhau. Trần nếu gộp hoàn hảo là 90,9%, so với 85,1% khi gộp hai biến thể BM25 (E00 + E04).
- **Bài học:** Điểm trung bình gần bằng nhau không có nghĩa là hai hệ giống nhau. Bảng thắng/thua theo từng câu mới cho thấy hybrid có tiềm năng.

### E11 — Thêm cửa sổ phụ cho điều dài (MaxP)
- **Ngày:** 2026-12-21
- **Giả thuyết:** 17,6% số điều dài hơn 512 token (25,8% số điều là đáp án, gồm phần lớn Nghị định 100/2019). Phần bị cắt
  mất ở E10 thường là nơi chứa đúng hành vi được hỏi, nên phủ hết thân điều sẽ tăng R@5.
- **Thay đổi so với E10:** mỗi điều dài có thêm các cửa sổ 512 token (lặp lại tiêu đề ở đầu, chồng lấn 64 token),
  tổng cộng 19.527 cửa sổ phụ. Điểm của điều là điểm cao nhất trong các unit của nó.
- **Kết quả:** R@5 = .839 (**+4.4, p = .0004**, thắng 28, thua 7), MRR@10 = .699. Độ trễ gần như không đổi (80.000 vector thay vì 61.000).
- **Giả thuyết đúng không?** Đúng, và kiểm chứng được nguyên nhân: **cả 28 câu thắng đều có đáp án là điều dài**
  (trong khi chỉ 40% câu dev có đáp án dài). 7 câu thua là do cửa sổ của các điều dài khác chen lên trước.
- **So với BM25 (E04):** R@5 +2.5 (p = .20). Dense giờ nhỉnh hơn nhưng chưa có ý nghĩa thống kê.
- **FAISS:** `IndexFlatIP` cho cùng top 5 ở 479/482 câu. Các chỗ khác chỉ là đổi chỗ giữa những điều chênh điểm ≤ 3·10⁻⁷
  (sai số dấu phẩy động). Tốc độ tương đương numpy ở quy mô này.
- **Bài học:** Với văn bản luật, cách xử lý điều dài quan trọng ngang việc chọn model. Đây là gợi ý mạnh cho giai đoạn 4 (chunking).

#### Phân tích theo từng câu: BM25 (E04) và dense (E11)
Hit@5: cả hai đúng 361, chỉ BM25 đúng 34, chỉ dense đúng 46, cả hai sai 41. Trần nếu gộp hoàn hảo là 91,5%.
Đã đọc 16 ví dụ (8 mỗi phía, `python -m legal_rag.compare E04 E11 --show 8 --seed 1`) và 12 ví dụ của E04 so với E10.

**Kiểu câu dense thắng:**
1. **Diễn đạt khác, cùng ý (L1).** "Người bị tuyên bố chết **quay về có được đòi tài sản** đã chia không?"
   → "Điều 73. **Hủy bỏ quyết định tuyên bố chết**" (dense hạng 1, BM25 hạng 8). "Gửi tiền lên trại giam bằng cách nào?"
   → "Chế độ gặp, nhận quà của phạm nhân".
2. **Viết tắt.** "Hồ sơ cấp lại giấy phép hoạt động cho cơ sở **KCB** thuộc **BQP**": dense hạng 2, BM25 hạng 88.
   BM25 không biết KCB = khám chữa bệnh, còn model đa ngôn ngữ đã gặp các viết tắt này khi huấn luyện.
3. **Cụm từ lặp khắp văn bản (L8).** "**Quỹ Tích lũy trả nợ** hoàn trả ngân sách nhà nước…": tên quỹ có trong mọi điều
   của thông tư nên BM25 chọn nhầm điều; dense dựa vào ý chính ("hoàn trả ngân sách") và chọn đúng Điều 11.
   Tương tự với "Ngành nghề được hỗ trợ đào tạo", nơi BM25 đưa "Phạm vi điều chỉnh" lên hạng 1.

**Kiểu câu BM25 thắng:**
1. **Chi tiết hiếm nằm sâu trong điều dài.** "Có **gương chiếu hậu bên trái** vẫn xử phạt?", "Làm việc trên tàu cá quên mang **CMND**":
   dense xếp đáp án ngoài top 100 vì một chi tiết nhỏ bị "pha loãng" trong vector của cả đoạn dài, còn BM25 khớp đúng từ hiếm.
2. **Tên riêng hoặc thuật ngữ chính xác.** "Trách nhiệm của **Bộ Tài nguyên và Môi trường** về công nghiệp an ninh":
   BM25 tìm đúng điều có nhắc đến bộ này, dense chọn một điều "Trách nhiệm của các Bộ" chung chung khác.
   "**Khung giám sát, đánh giá** dự án đầu tư" khớp nguyên văn tiêu đề.
3. **Câu hỏi định nghĩa.** "Thiết bị đầu cuối **được hiểu như thế nào**?" → "Giải thích từ ngữ" của đúng thông tư.
   Dense chọn một điều "Giải thích từ ngữ" của văn bản khác: mọi điều định nghĩa trông giống nhau về ngữ nghĩa,
   chỉ từ khoá mới phân biệt được.

**Cả hai cùng sai (41 câu):** chủ yếu là câu hỏi về một văn bản cụ thể nhưng không nêu số hiệu văn bản (L5),
và các điều "Trách nhiệm của…" hoặc "Phạm vi điều chỉnh" giống nhau giữa nhiều văn bản.

### E20 / E22 / E23 — Hybrid chạy thử sớm
- **Ngày:** 2026-12-21
- **Giả thuyết:** Bảng thắng/thua ở trên cho thấy BM25 và dense sai ở những câu khác nhau, nên gộp lại sẽ vượt cả hai.
- **Kết quả:**
  - E20, RRF với E10: R@5 .843.
  - E22, RRF với E11: R@5 .849, MRR .736.
  - **E23, cộng điểm min-max 0.5/0.5 với E11: R@5 .860, MRR .751, R@1 .647.**
  - So với BM25 (E04), E23 tăng **+4.6 R@5 (p = .001)** và **+7.0 MRR (p = .0001)**.
  - So với dense tốt nhất (E11), E23 tăng +2.1 R@5 (p = .10) và **+5.2 MRR (p = .0001)**.
- **Giả thuyết đúng không?** Đúng. Hybrid cải thiện thứ hạng (MRR, R@1) rõ hơn R@5: đáp án được kéo từ hạng 3–5 lên hạng 1–2.
  R@50 đạt .966 so với .936 (BM25), tức trần cho reranker cao hơn.
- **Lưu ý:** trọng số 0.5/0.5 chưa dò. Chọn giữa RRF và cộng điểm có trọng số là việc của giai đoạn 3, và cần dò trên dev cẩn thận
  (E23 so với E22 chưa có ý nghĩa thống kê). Chưa chạy test.

### Kết luận giai đoạn 2
- Dense e5-small đứng riêng **ngang BM25** khi cắt ở 512 token, và **nhỉnh hơn** khi xử lý trọn điều dài (E11 .839 so với .814,
  chưa có ý nghĩa thống kê). Dự đoán ở E04 ("dense khó thắng rõ rệt") đúng.
- Giá trị thật của dense là **bổ trợ**: hai hệ sai ở những câu khác nhau, và gộp lại thắng BM25 có ý nghĩa thống kê.
- **Chưa làm:** kế hoạch đề nghị so 2–3 model. Mới đo e5-small vì trên CPU mỗi model lớn hơn mất nhiều giờ.
  e5-base hoặc bge-m3 (2048 token, có thể không cần cửa sổ) chạy bằng `notebooks/colab_embed.ipynb` khi có GPU.

---

## Giai đoạn 3 — Hybrid + Rerank

### S30 — Dò cách gộp hybrid trên TRAIN
- **Ngày:** 2026-12-21
- **Vì sao dò trên train:** k1, b của BM25 đã chọn trên dev (E04). Nếu tiếp tục chọn trọng số hybrid trên dev, số dev sẽ
  ngày càng lạc quan hơn thực tế. Train có 1.926 câu chưa dùng cho việc gì, và không chung câu hỏi hay điều luật đáp án với dev/test.
- **Lưới dò (171 cấu hình):** cộng điểm min-max hoặc z-score với w_BM25 ∈ {0; 0,1; …; 1}, và RRF với k ∈ {1, 5, 10, 20, 40, 60, 100}
  × w_BM25 ∈ {0,3 … 0,7}. Mỗi cấu hình thử ở độ sâu 20, 50 và 100.
  Mỗi retriever thành phần chỉ chạy một lần, nên cả lưới mất 2 phút (`python -m legal_rag.sweep_hybrid`).
- **Kết quả** (`experiments/runs/2026-12-21_S30_train/sweep.csv`):
  - Rất phẳng: 15 cấu hình tốt nhất trên train nằm trong khoảng R@5 .847–.854.
  - Train và dev cùng có hình chữ U ngược theo w_BM25, đỉnh ở 0,4–0,5 (z-score, độ sâu 100):

    | w_BM25 | 0 (chỉ dense) | 0,2 | 0,4 | **0,5** | 0,6 | 0,8 | 1 (chỉ BM25) |
    |---|---|---|---|---|---|---|---|
    | train R@5 | .809 | .836 | .851 | **.854** | .846 | .818 | .777 |
    | dev R@5 | .839 | .862 | .869 | .865 | .858 | .850 | .814 |

  - Trên train, **dense đứng riêng hơn BM25 3,2 điểm** (.809 so với .777). Điều này củng cố kết luận E11 > E04 của giai đoạn 2.
  - **RRF với k = 60** (giá trị hay được khuyên dùng) kém k = 5: train .838 so với .853. Với danh sách 100 ứng viên, k lớn làm
    hạng 1 và hạng 10 gần như ngang nhau, nên thông tin "đứng đầu" bị pha loãng.
  - Z-score nhỉnh hơn min-max một chút. Min-max phụ thuộc vào điều có điểm thấp nhất trong danh sách, còn z-score thì ít bị ảnh hưởng hơn.
  - Train thấp hơn dev khoảng 1–3 điểm ở mọi cấu hình, có lẽ tập train khó hơn một chút. Điều quan trọng là thứ tự các cấu hình giữ nguyên.
- **Chọn:** z-score, 0,5/0,5, độ sâu 100. Đây là cấu hình tốt nhất trên train, và đó là E24.

### E24 — Hybrid z-score 0,5/0,5 (cấu hình hybrid chốt)
- **Ngày:** 2026-12-21
- **Kết quả:** R@5 = .865, MRR@10 = .755, R@1 = .653, R@20 = .949. Độ trễ p50 29 ms (encode câu hỏi chiếm phần lớn).
  - So với BM25 (E04): **+5.1 R@5 (p = .0003), +7.4 MRR (p = .0001)**.
  - So với dense (E11): **+2.6 R@5 (p = .035), +5.6 MRR (p = .0001)**.
  - So với E23 (min-max chọn tay trên dev): +0.5, không có ý nghĩa thống kê. Lợi ích chính của việc dò trên train là con số dev
    **không bị lạc quan**, chứ không phải điểm cao hơn.
- **Trần cho reranker** (tỉ lệ câu có đáp án trong top k): R@10 .920, R@20 .949, R@30 .962, R@50 .964, R@100 .972.
  Rerank top 20 hoặc 30 đã gần chạm trần, nên không cần đưa đủ 100 ứng viên vào reranker.

### E21 — Rerank top 20 bằng MiniLM, cắt ở 512 token (thất bại, có giải thích)
- **Ngày:** 2026-12-21
- **Giả thuyết:** Cross-encoder đọc câu hỏi và điều luật cùng lúc, nên phân biệt được các điều na ná nhau (L8, câu hỏi định nghĩa).
  Rủi ro: model nhẹ, huấn luyện trên mMARCO (câu hỏi tìm kiếm web được dịch máy).
- **Tốc độ trên CPU** (đo trên 64 cặp thật, 512 token):
  - `mmarco-mMiniLMv2-L12` chấm 7,2 cặp/giây.
  - `bge-reranker-v2-m3` chấm 0,6 cặp/giây, tức hơn 30 giây cho mỗi câu ở độ sâu 20, nên model này bắt buộc phải chạy trên Colab.
- **Kết quả:** R@5 = .851 (−1.5 so với E24, p = .35; thắng 21, thua 29). MRR giảm 2.9 (p = .051). Độ trễ **2,7 giây** mỗi câu.
- **Giả thuyết đúng không?** Không. Tách theo độ dài đáp án mới thấy nguyên nhân:

  | Câu hỏi có đáp án là… | Số câu | E24 | E21 |
  |---|---|---|---|
  | điều dài (có cửa sổ phụ ở E11) | 192 | .927 | **.833 (−9.4)** |
  | điều ngắn | 290 | .824 | **.862 (+3.8)** |

  25/29 câu thua có đáp án là điều dài. Cross-encoder cắt mỗi điều ở 512 token, nên không nhìn thấy phần chứa đúng hành vi được hỏi.
  Ví dụ: "Mức phạt khi điều khiển xe ô tô sử dụng Giấy đăng ký xe đã hết hạn" có đáp án là Điều 16 của Nghị định 100/2019,
  rất dài. E24 xếp đáp án hạng 1, E21 đẩy xuống hạng 8 và đưa lên đầu "Điều 19. Xử phạt người điều khiển máy kéo…" (ngắn hơn, nhìn thấy trọn).
- **Bài học:** Lần thứ hai cùng một bài học (sau E10 và E11): với văn bản luật, **mọi thành phần phải nhìn thấy trọn điều luật dài**.
  Ở điều ngắn reranker có giúp (+3.8), nên vấn đề nằm ở cách đưa văn bản vào chứ không ở bản thân reranker.
- **Bước tiếp theo:** E26, chấm từng cửa sổ của điều dài rồi lấy điểm cao nhất. Cửa sổ 350 âm tiết: đo được 1 âm tiết ≈ 1,15 token
  với tokenizer của cả hai reranker, và câu hỏi dài nhất khoảng 48 token, nên 350 × 1,15 + 48 + tiêu đề ≈ 45 < 512.

### E26 — Rerank MiniLM, chấm từng cửa sổ của điều dài (MaxP)
- **Ngày:** 2026-12-21
- **Thay đổi so với E21:** với điều có thân dài hơn 350 âm tiết, chấm thêm từng cửa sổ "tiêu đề + 350 âm tiết" (chồng lấn 50),
  điểm của điều là điểm cao nhất. Số cặp cần chấm tăng từ 9.640 lên 31.198.
- **Kết quả:** **R@5 = .893, MRR@10 = .793, R@1 = .706.**
  - So với E21: +4.3 R@5 (p = .0001; thắng 22, thua 1).
  - **So với E24 (không rerank): +2.8 R@5 (p = .019), +3.8 MRR (p = .002).**
  - Theo nhóm: điều dài .927 → .945 (E24 → E26), điều ngắn .824 → .859. Không còn tụt ở điều dài.
- **Giả thuyết đúng không?** Đúng. Hiệu quả của reranker hiện ra đầy đủ khi nó nhìn thấy trọn điều luật.
- **Cái giá:** độ trễ p50 **8,9 giây**, p95 **23,5 giây** mỗi câu trên CPU, gấp khoảng 300 lần hybrid (29 ms).
  Nguyên nhân là điều dài sinh nhiều cửa sổ, nên số cặp cần chấm tăng gấp ba. Trên GPU con số này sẽ nhỏ hơn nhiều (chưa đo).
- **Biểu đồ:** `docs/img/chat-luong-do-tre.png`.

![Chất lượng theo độ trễ](img/chat-luong-do-tre.png)

- **Còn lại của giai đoạn 3:**
  - E25: reranker lớn bge-reranker-v2-m3, chấm trên Colab bằng `notebooks/colab_rerank.ipynb` với `pairs_E25_dev.jsonl`.
  - Chọn cấu hình chính thức: E24 (nhanh) hay E26/E25 (chính xác)? Câu trả lời tuỳ vào ngân sách độ trễ của giai đoạn 7.
  - Chưa chạy test.

### E27 — Rerank 10 ứng viên thay vì 20
- **Ngày:** 2026-12-22
- **Giả thuyết:** Top 10 của E24 đã chứa đáp án ở 92,0% số câu, nên rerank ít ứng viên hơn sẽ nhanh hơn mà mất ít chất lượng.
- **Dò độ sâu trên dev** (tính từ cache của E26, không phải chấm lại):

  | Độ sâu | R@1 | R@5 | MRR@10 | p so với E24 (R@5) | Số đoạn phải chấm mỗi câu (trung vị / p95) |
  |---|---|---|---|---|---|
  | 20 (E26) | .706 | .893 | .793 | .019 | 51 / 129 |
  | 15 | .706 | .891 | .794 | .030 | 37 / 101 |
  | **10 (E27)** | .709 | **.891** | .795 | .021 | **25 / 71** |
  | 7 | .709 | .888 | .795 | .013 | 17 / 50 |
  | 5 | .709 | .865 | .789 | 1.0 | 11 / 40 |

- **Kết quả:** R@5 = .891 (−0.2 so với E26, p = 1.0; thắng 3, thua 4). Độ trễ đo thật p50 **4,0 giây**, p95 10,4 giây
  (E26: 8,9 và 23,5 giây, cùng 20 câu hỏi).
- **Giả thuyết đúng không?** Đúng. Ở độ sâu 5, R@5 bằng đúng E24 là điều hiển nhiên: chỉ xếp lại trong top 5 thì tập top 5 không đổi.
- **Lưu ý:** độ sâu được chọn trên dev, nhưng khoảng 7–20 rất phẳng nên rủi ro chọn theo nhiễu là nhỏ.
- **Bài học:** Độ trễ tỉ lệ với số đoạn phải chấm, và độ sâu là cách giảm rẻ nhất. Nên dò nó trước khi nghĩ đến model nhỏ hơn.

### Mốc M2 (sau giai đoạn 3)
- **Cấu hình retrieval chính thức:**
  - **E27 (chính xác):** hybrid E24 + rerank top 10 bằng MiniLM theo cửa sổ. Test **R@5 = .911**, MRR@10 = .753, NDCG@10 = .797.
  - **E24 (nhanh):** hybrid BM25 + dense, z-score 0,5/0,5. Test **R@5 = .891**, MRR@10 = .721, NDCG@10 = .772.
- **Đánh đổi chất lượng và độ trễ** (test, CPU): E24 mất 28 ms mỗi câu, E27 mất 2,5 giây (p50; p95 9,6 giây, đo trên 20 câu).
  Rerank thêm +2.0 R@5 (p = .023) và +3.2 MRR (p = .002), đổi lại chậm hơn khoảng 90 lần. R@10 bằng nhau vì rerank chỉ xếp lại trong top 10.
- **Phần lớn cải thiện đến từ hybrid**: +10.2 R@5 so với BM25 trên test, thêm chưa đến 30 ms.
- **Dev và test:** test cao hơn dev (E24 .891 so với .865, E27 .911 so với .891), nên không có dấu hiệu chọn cấu hình quá khớp với dev.
  Thứ tự E04 < E24 < E27 giữ nguyên. Với BM25 thì ngược lại, test thấp hơn dev: hai tập câu hỏi có đặc điểm khác nhau.
- **Test chỉ chạy một lần** cho hai cấu hình này, sau khi đã chốt trên dev.
- **Chưa làm:** E25 (bge-reranker-v2-m3) còn chờ chấm trên Colab. Nếu làm, chỉ so trên dev với E26.

---

## Giai đoạn 4 — Chunking

### E30–E33 — Bốn cách chia, thử trên BM25
- **Ngày:** 2026-12-22
- **Cách làm:** index từng chunk, rồi quy về điều luật cha bằng điểm cao nhất (MaxP). k1, b giữ như E04, chưa dò lại cho chunk.
- **Kết quả BM25 đứng riêng** (p so với E04; train 1.926 câu, dev 482 câu):

  | | Cách chia | train R@5 | train MRR | dev R@5 | dev MRR | train R@5, đáp án dài / ngắn |
  |---|---|---|---|---|---|---|
  | E04 | cả điều | .777 | .636 | .814 | .681 | .782 / .774 |
  | E30 | khoản, tiêu đề | **.818** | .680 | .833 | .724 | .846 / .801 |
  | E31 | khoản, số hiệu + tiêu đề | .817 | .678 | .833 | .729 | .846 / .801 |
  | E32 | khoản rồi điểm | .812 | .675 | .833 | .710 | .837 / .798 |
  | E33 | cửa sổ 200/50 | .800 | .665 | .821 | .704 | .840 / .776 |

  Trên train, cả bốn cách đều hơn E04 (p < .001). Trên dev, MRR tăng có ý nghĩa thống kê (p ≤ .016), R@5 thì chưa (p ≥ .14).
- **Đưa vào hybrid E24** (thay thành phần BM25, dense giữ nguyên E11):

  | BM25 theo | train R@5 | train MRR | p (R@5) | dev R@5 | dev MRR |
  |---|---|---|---|---|---|
  | cả điều (E24) | .854 | .726 | — | .865 | .755 |
  | khoản, tiêu đề | .868 | .748 | .0025 | .872 | .767 |
  | **khoản, số hiệu + tiêu đề (E34)** | **.869** | **.749** | .0015 | **.882** | **.769** |
  | khoản rồi điểm | .868 | .748 | .002 | .868 | .760 |
  | cửa sổ 200/50 | .865 | .735 | .005 | .866 | .766 |

- **Nhận xét:**
  - Điều dài hưởng lợi nhiều nhất (+6.4 R@5 trên train với E30): cả điều bị phạt độ dài, còn khoản thì không.
  - Cửa sổ trượt giúp điều dài gần như chia theo khoản, nhưng hầu như không giúp điều ngắn. Chia theo cấu trúc giúp cả hai.
  - Tách tiếp theo điểm không thêm gì. Trái với giả thuyết của E32.
  - Thêm số hiệu văn bản gần như không đổi kết quả. Chọn E31 vì đứng đầu trong hybrid ở cả hai tập, nhưng khác biệt với E30 rất nhỏ.

### E34 — Hybrid E24 với BM25 theo khoản
- **Kết quả dev:** R@5 = .882 (+1.7 so với E24, p = .095; thắng 13, thua 5), MRR@10 = .769, độ trễ p50 34 ms.
  Riêng dev chưa đủ ý nghĩa thống kê, nhưng trên train cùng thay đổi này cho +1.5 R@5 (p = .0015) và +2.2 MRR (p < .001).
- **Bước tiếp theo:** E35, dense theo khoản.

### E35 — Dense e5-small theo khoản
- **Giả thuyết:** vector của một khoản tập trung vào một ý, nên chi tiết hiếm trong điều dài không bị pha loãng như ở cửa sổ 512 token.
- **Chi phí:** embed 213.926 chunk trên CPU mất 2 giờ 42 phút (chỉ làm một lần, kết quả được lưu lại).
- **Kết quả** (p so với E11):

  | | train R@5 | train MRR | dev R@5 | dev MRR | dev R@5, đáp án dài / ngắn |
  |---|---|---|---|---|---|
  | E11, cửa sổ | .809 | .671 | .839 | .699 | .878 / .814 |
  | **E35, khoản** | **.862** | **.749** | **.890** | **.767** | .958 / .845 |

  Tăng ở cả hai tập, cả R@5 lẫn MRR (p ≤ .001).
- **Giả thuyết đúng không?** Đúng, và điều ngắn cũng tăng. E35 đứng riêng đã ngang hybrid E34.
- **Lưu ý:** E35 khác E11 ở hai điểm cùng lúc, cách chia và số hiệu văn bản trong header. Chưa tách được phần đóng góp của từng điểm;
  với BM25 thì số hiệu gần như không có tác dụng (E30 so với E31), nhưng với dense thì chưa thử.

### E36 / E37 — Hybrid với cả hai hệ theo khoản
- **Rủi ro đã nêu:** hai hệ cùng nhìn từng khoản nên có thể sai giống nhau hơn, làm hybrid mất lợi ích. Thực tế hybrid vẫn hơn E35:
  trên dev +3.7 MRR (p < .001), R@5 +1.0 (p = .40); trên train R@5 .878 so với .862 (p = .003).
- **Gộp ba hệ** (thêm dense cửa sổ E11, trọng số bằng nhau): train R@5 .886 so với .878 (p = .06), dev .899 so với .900 (p = 1.0).
  Bỏ, vì phải giữ thêm một index mà lợi ích không rõ.
- **Dò trọng số BM25 trên train** (p so với 0,5):

  | BM25 | train R@5 | train MRR | p (R@5) | dev R@5 | dev MRR |
  |---|---|---|---|---|---|
  | 0,5 (E36) | .878 | .768 | — | .900 | .803 |
  | 0,45 | .882 | .772 | .07 | .902 | .806 |
  | **0,4 (E37)** | **.884** | .776 | .04 | .902 | .802 |
  | 0,35 | .882 | .777 | .19 | .898 | .800 |
  | 0,3 | .882 | .776 | .28 | .902 | .798 |
  | 0,2 | .877 | .769 | .96 | .902 | .790 |
  | 0 (E35) | .862 | .749 | .003 | .890 | .767 |

  Chọn 0,4 theo train. Vùng 0,3–0,45 phẳng, và p chưa hiệu chỉnh cho việc thử nhiều mức, nên lợi thế so với 0,5 là nhỏ.

### E38 — Rerank trên nền E37
- **Kết quả dev:** R@5 = .915 (+1.3 so với E37, p = .25; thắng 18, thua 11), MRR .807 (+0.5, p = .66). Độ trễ p50 3,8 giây, p95 9,0 giây.
- **So với E27** (cùng cách rerank, nền cũ E24): +2.4 R@5 (p = .002; thắng 13, thua 1). Nền tốt hơn thì kết quả sau rerank cũng tốt hơn.
- **Nhận xét:** trên nền E24, rerank thêm +2.6 R@5 và +4.0 MRR. Trên nền E37, phần thêm chỉ còn khoảng một nửa ở R@5, gần như bằng 0 ở MRR,
  và không còn ý nghĩa thống kê với 482 câu.

### Kết luận giai đoạn 4 (trên dev)
- **Cấu hình đề xuất: E37**, không rerank. R@5 = .902, MRR@10 = .802, p50 51 ms. So với E24: +3.6 R@5 (p = .002), +4.7 MRR (p < .001).
- **E37 so với E27:** +1.0 R@5 (p = .45), +0.7 MRR (p = .57). Chưa chứng minh được là hơn, nhưng nhanh hơn khoảng 80 lần.
- **E38** là lựa chọn khi cần R@5 cao nhất và chấp nhận vài giây mỗi câu; lợi ích chưa chắc chắn.
- **Bài học:** chia theo cấu trúc văn bản (khoản) cho cả hai hệ có lợi ngang với thêm một cross-encoder, mà gần như không tốn độ trễ khi truy vấn.

### Mốc sau giai đoạn 4 — kết quả test
- **Cấu hình retrieval chính thức: E37**, thay cho cả E24 lẫn E27. Test **R@5 = .918**, MRR@10 = .769, NDCG@10 = .813, p50 41 ms.
- **So với E24:** +2.7 R@5 (p = .003), +4.9 MRR (p < .001). So với BM25 E04: +12.8 R@5 (p < .001).
- **So với E27:** R@5 +0.7 (p = .44) và MRR +1.6 (p = .11), chưa đủ ý nghĩa thống kê; R@10 +1.7 (p = .011). Nhanh hơn khoảng 60 lần
  (41 ms so với 2,5 giây).
- **Bỏ rerank bằng MiniLM:** trên nền E37 nó không giúp gì rõ ràng trên test (R@5 +0.5, MRR −0.9, đều không có ý nghĩa thống kê) mà mất 3,2 giây mỗi câu
  (p50; p95 10 giây, đo trên 20 câu). Một reranker mạnh hơn (E25, bge-reranker-v2-m3) vẫn có thể cho kết quả khác, chưa thử.
- **Test chỉ chạy một lần** cho mỗi cấu hình, sau khi đã chốt trên train và dev.

---

## Giai đoạn 5 — Sinh câu trả lời

### G1 — Gemma 4 E4B chạy trên máy, prompt v1
- **Ngày:** 2026-12-22 đến 2026-12-23. 30 câu thường và 15 câu bị bỏ đáp án khỏi nguồn.
- **Cấu hình:** ngữ cảnh là top 5 của E37, tối đa 1.200 âm tiết mỗi điều; Gemma 4 E4B 4-bit qua llama.cpp trên CPU i3-10100.
- **Suy nghĩ trước khi trả lời:** trên 4 ca thử (k = 3), tắt suy nghĩ giảm từ 49–285 xuống 30–75 giây mỗi câu mà không thấy kém đi.
  Mẫu quá nhỏ để kết luận.
- **Kết quả tự động:** nguồn có đáp án ở 25/30 câu; model dẫn đúng điều luật ở 24/25, từ chối nhầm 1.
  Nhóm bỏ đáp án: từ chối 7/15. Đọc 8 câu còn lại: khoảng 5 câu trả lời có cơ sở từ điều luật khác (qrels không ghi),
  3 câu lạc đề và đáng lẽ phải từ chối.
- **Đọc các câu có trả lời, đối chiếu nguồn ở những câu đáng ngờ** (Claude đọc, chưa có người chấm): dẫn đúng điều luật **không** đồng nghĩa với trả lời đúng.

  | Lỗi | Câu | Mô tả |
  |---|---|---|
  | Sai số tiền | đèn chiếu sáng gần, xa | Dẫn khoản 3 Điều 5 NĐ 100/2019 nhưng ghi mức phạt của khoản 4 (1–2 triệu thay vì 800 nghìn–1 triệu). Cũng không nói rõ mức 100–200 nghìn chỉ áp dụng cho xe máy |
  | Bỏ sót khoản cần nhất | người bị kiện khi sáp nhập địa giới | Đúng Điều 59 nhưng dùng khoản 3–4 (sáp nhập cơ quan), bỏ khoản 5 nói thẳng về địa giới hành chính |
  | Trả lời dở dang | thiết bị đầu cuối | Kết thúc ở dấu hai chấm, không có nội dung |
  | Kết luận ngược | sửa xe trên hè phố | Nói là được phép, trong khi điều luật nó dẫn phạt hành vi này |
  | Ghi nhầm số điều | chương trình giáo dục | Ghi "Điều 2, Điều 3" (là số khoản) thay vì Điều 31 |
  | Thiếu đáp án do tìm kiếm | anh chị em trong gia đình | Điều đúng (105) đứng hạng 8, ngoài top 5 |
  | Quên ghi căn cứ trong câu trả lời | 3 câu | Danh sách trích dẫn vẫn đúng, chỉ thiếu trong phần chữ |

- **Lỗi tìm kiếm đáng chú ý:** hai câu về phí Bảo tàng Dân tộc học có đáp án ở hạng 18 và 21, vì Điều 4 Thông tư 160/2016 không nhắc tên bảo tàng.
  Tên đó chỉ có thể nằm ở tiêu đề văn bản, thứ mà corpus không có.
- **Sửa bộ đánh giá:** nhóm từ chối giờ chỉ lấy câu có đáp án trong top k. Trước đó, câu mà tìm kiếm đã trượt bị tính ở cả hai nhóm.

### G2 — Prompt v2: chép bằng chứng trước, ngữ cảnh gọn đến từng điểm
- **Thay đổi:** (1) model chép nguyên văn đoạn luật rồi mới trả lời, code kiểm đoạn chép có thật trong nguồn;
  (2) model chỉ ghi số nguồn, code tự điền tên văn bản và số điều; (3) điều dài chỉ giữ các điểm khớp câu hỏi, luôn kèm dòng
  mức phạt của đúng khoản đó, tối đa 400 âm tiết mỗi điều.
- **Thử trên 7 câu lỗi của G1:**

  | Câu | G1 | (1)+(2) | (1)+(2)+(3) |
  |---|---|---|---|
  | Đèn chiếu sáng gần, xa | sai số tiền | đúng | đúng |
  | Người bị kiện, địa giới | sót khoản 5 | đúng | đúng |
  | Thiết bị đầu cuối | dở dang | đủ | đủ |
  | Chương trình giáo dục | nhầm số điều | đúng | đúng |
  | Sửa xe trên hè phố | kết luận ngược | nhầm khoản | đúng |
  | Bộ phận giảm thanh xe máy | từ chối | sai mức phạt | đúng mức xe máy, nhưng ghi thêm mức của máy kéo cho xe máy |
  | Dữ liệu thủy sản (bỏ đáp án) | lạc đề | lạc đề | lạc đề |

- **Thời gian:** 7 câu này mất 100–244 giây với (3), so với 181–373 giây khi chưa có (3).
- **So trên 20 câu thường và 10 câu bỏ đáp án, đều là câu mới:** v2 **không** tốt hơn v1.

  | | v1 | v2 |
  |---|---|---|
  | Dẫn đúng điều luật | 17/20 | 17/20 |
  | Không ra câu trả lời (hết 1.500 token) | 0 | 2 |
  | Từ chối ở nhóm bỏ đáp án | 7/10 | 1/10 |
  | Trả lời sai đối tượng hoặc lạc đề ở nhóm này (Claude đọc) | 3 | 7 |
  | Trung vị thời gian mỗi câu | 133 giây | 128 giây |

- **v2 mất khả năng từ chối.** Cả 6 câu lệch nhau ở nhóm bỏ đáp án đều nghiêng về v1 (kiểm định dấu, p = .03; mẫu nhỏ).
  Các đoạn v2 chép ở nhóm này đều có thật trong nguồn nhưng nói về đối tượng khác: đèn báo hãm của ô tô cho xe máy, tố cáo cho khiếu nại,
  người lái xe cho nhân viên phục vụ. Kiểm tra "có thật trong nguồn" không bắt được lỗi này. Phỏng đoán: đã chép được gì đó thì model
  nghiêng về found = true. Chưa tách riêng được với ảnh hưởng của ngữ cảnh 400 âm tiết, vì hai thứ đổi cùng lúc.
- **v2 tốt hơn ở câu có đáp án:** đúng ở giấy đăng ký hết hạn (v1 lấy mức của lỗi không mang giấy), nhân viên xe buýt (v1 từ chối nhầm)
  và phụ cấp thu hút (v1 trả lời rỗng). Đổi lại thiếu một giấy tờ ở câu khoanh nợ thuế và hỏng 2 câu do chép quá dài.
- **Sửa bộ đánh giá:** trước đây câu lỗi bị bỏ khỏi mẫu số, nên v2 trông như đạt 94% trích dẫn đúng. Giờ câu lỗi tính là sai (85%).
- Thời gian một câu của v1 là 2.833 giây, chưa rõ nguyên nhân, có thể do máy bận hoặc ngủ. Trung vị không bị ảnh hưởng.
- **Tiếp theo:** prompt v3 giữ bước chép bằng chứng, thêm bước đối chiếu đối tượng cho từng đoạn, để code quyết định từ chối.

### G3 — Prompt v3: đối chiếu đối tượng, code quyết định từ chối
- **Giả thuyết:** v2 trả lời lạc đề vì không có bước hỏi "đoạn này nói về ai". Bắt model ghi điều đó cho từng đoạn chép
  sẽ khôi phục khả năng từ chối mà vẫn giữ phần v2 làm tốt.
- **Thay đổi so với v2:** (1) mỗi đoạn chép kèm `applies_to` và `matches`; (2) tối đa 4 đoạn; (3) code từ chối khi không có đoạn nào
  vừa khớp vừa có thật trong nguồn, hoặc khi model tự viết là không tìm thấy.
- **Thử trên 17 câu khó của G2 (đã dùng để sửa, không phải bằng chứng):** 7/7 câu có đáp án đúng nội dung, không câu nào hết token.
  Nhóm bỏ đáp án: model tự loại hết các đoạn ở 6/10 câu; thêm luật (3) là 8/10. Luật (3) được thêm sau khi đọc chính các câu này.
  Chậm hơn: 84–237 giây mỗi câu.
- **Quy tắc chọn, ghi trước khi chạy câu mới** (`--skip 60`, 20 câu thường và 15 câu bỏ đáp án, so với v1): chọn v3 nếu số câu dẫn đúng
  không thấp hơn v1 quá 1 câu, số câu từ chối không thấp hơn v1, và đọc nội dung thấy ít câu sai hơn. Nếu không, giữ v1.
- **Kết quả trên 35 câu mới:** số tự động hòa. Dẫn đúng 16/20 và từ chối 7/15 ở cả hai bản, không câu nào hết token.
  Điều kiện 1 và 2 đạt, nên điều kiện 3 (đọc nội dung) quyết định.
- **Đọc nội dung, đối chiếu nguồn** (Claude đọc, không giấu tên bản, chưa có người chấm):

  | | v1 | v3 |
  |---|---|---|
  | Sai hoặc không trả lời được, nhóm thường | 2: biển quảng cáo (liệt kê mức phạt của biên giới và quảng cáo, thiếu mức đúng 10–15 triệu), bục bệ hè phố (5–7 thay vì 2–3 triệu) | 2: giảm thanh xe máy (từ chối nhầm), ngành nghề đào tạo (nói vòng, đáng lẽ từ chối) |
  | Sai, rỗng hoặc lạc đề, nhóm bỏ đáp án | 4: đèn soi biển số (lấy mức của ô tô), giấy tình trạng hôn nhân (rỗng), khiếu nại thi hành án, đổ rác | 3: khiếu nại thi hành án, đổ rác, bục bệ hè phố (lấy bục quanh gốc cây, có ghi chú) |
  | Trong đó, đưa mức phạt của hành vi hoặc đối tượng khác | 4 | 2 |
  | Đúng nhưng thiếu, hoặc ghi sai số điều | 1: thai sản (ghi số khoản thành số điều) | 3: hôn nhân (sót trường hợp kết hôn chỉ cấp 1 bản), gói thầu 14 tỷ (nêu ngưỡng 10 tỷ, không kết luận), đổ rác (sót biện pháp khắc phục) |

- **Chọn v3 theo quy tắc đã ghi** (5 câu sai so với 6). Chênh lệch này rất nhỏ, **không** chứng minh v3 đúng hơn v1. Lý do thực tế để
  dùng v3: khi hỏng, nó hay từ chối hơn là đưa số tiền sai; mỗi câu có đoạn luật để người dùng kiểm tra; tên điều luật do code ghi.
- **Giả thuyết chỉ đúng một phần:** v3 lấy lại khả năng từ chối mà v2 đánh mất, nhưng không từ chối tốt hơn v1. Mức 8/10 trên câu dùng để sửa
  còn 7/15 trên câu mới. Một số câu trong nhóm này trả lời được từ điều luật khác (nghỉ thai sản, kinh phí huấn luyện PCCC), nên 15/15 không phải đích.
- **Từ chối nhầm ở câu giảm thanh:** model chép "điểm đ" thành "điểm d" và gắn điểm đó vào cả hai mức phạt. Bước kiểm chép chặn đúng chỗ, giá phải trả là mất câu trả lời.
- **Sửa:** phiếu chấm và giám khảo giờ hiển thị nguồn đúng như model đã đọc. v3 là mặc định của `eval_generation`.
- **Tiếp theo:** chấm tay câu trả lời của v3; k = 3 và 10 ở mục G4.

### G4 — Đưa mấy điều luật vào ngữ cảnh: k = 3, 5, 10
- **Câu hỏi:** ít nguồn hơn có nhanh hơn mà vẫn đúng không; nhiều nguồn hơn có cứu được câu mà đáp án nằm ngoài top 5 không.
- **Cách làm:** prompt v3, cùng 20 câu thường của G3. Không đo khả năng từ chối ở k = 3 và 10. Không ghi trước quy tắc chọn.

  | | k = 3 | k = 5 | k = 10 |
  |---|---|---|---|
  | Có ít nhất một đáp án trong nguồn, cả tập dev (482 câu) | 86,9% | 90,5% | 95,0% |
  | Có đáp án trong nguồn, 20 câu này | 17 | 18 | 20 |
  | Dẫn đúng điều luật theo nhãn | 17/20 | 16/20 | 17/20 |
  | Trả lời đúng nội dung (Claude đọc, không giấu tên bản) | 18/20 | 17/20 | 18/20 |
  | Token vào / ra mỗi câu | 1.866 / 485 | 2.855 / 523 | 5.288 / 591 |
  | Giây mỗi câu, p50 / p95 | 101 / 180 | 133 / 327 | 242 / 359 |

- **Các câu khác nhau giữa ba mức:**
  - Ngành nghề đào tạo (đáp án hạng 7): chỉ k = 10 đúng. k = 3 còn liệt kê tên khóa học như thể là ngành nghề.
  - Lấn đất từ 2010 (đáp án hạng 10): cả ba đều không trả lời được. k = 10 có đáp án trong nguồn mà vẫn nói không tìm thấy.
  - Giảm thanh xe máy (đáp án hạng 1): k = 3 đúng, k = 5 và 10 từ chối nhầm.
  - Kiểm định xe cơ giới: k = 10 trả lời đúng nhưng kéo thêm mức 40–50 triệu của kiểm định an toàn lao động (có ghi chú là loại khác).
  - Nghỉ thai sản: cả ba trả lời đúng bằng điều luật khác với nhãn, nên bị tính là dẫn sai.
- **Kết luận:** 20 câu không phân biệt được ba mức. Căn cứ để chọn là độ phủ trên cả tập dev và thời gian. **Giữ k = 5:** so với k = 3, thêm
  3,5 điểm độ phủ, chậm hơn khoảng 30 giây. k = 10 thêm 4,6 điểm nữa nhưng chậm gần gấp đôi, và model nhỏ chỉ dùng được đáp án ở 1 trong 2 câu có đáp án ngoài top 5.
- **Thời gian đi đâu** (log llama-server của lần chạy k = 10, i3-10100, chỉ dùng CPU): đọc khoảng 39 token/giây, viết khoảng 5 token/giây.
  Mỗi câu đọc trung bình 127 giây và viết 119 giây. Muốn nhanh hơn, ngoài giảm ngữ cảnh còn phải giảm phần model viết ra; ở k = 3 và 5 phần viết còn chiếm tỉ lệ lớn hơn.
  Retrieval chỉ mất 0,05 giây. Thời gian dao động nhiều vì máy vẫn được dùng việc khác.

### G5 — Thứ tự nguồn: hạng 1 đứng đầu hay đứng cuối
- **Giả thuyết:** model nhỏ có thể dùng tốt hơn điều luật nằm sát câu hỏi, tức là đảo để hạng 1 đứng cuối.
- **Cách làm:** k = 5, prompt v3, cùng 20 câu, `--order reverse`. Các điều luật giống hệt G3-v3, chỉ khác thứ tự.
- **Quy tắc, ghi trước khi chạy:** đổi sang thứ tự đảo chỉ khi số câu đúng nội dung tăng từ 2 câu trở lên (17 lên ít nhất 19) và số câu dẫn đúng không giảm. Nếu không, giữ thứ tự hiện tại.
- **Kết quả:** dẫn đúng 16 lên 18/20, đúng nội dung 17 lên 18/20 (Claude đọc, không giấu tên bản), thời gian p50 không đổi (133 và 135 giây).
  - Tốt hơn: giảm thanh xe máy hết bị từ chối nhầm; gói thầu 14 tỷ kết luận thẳng là "không"; hôn nhân nêu đủ trường hợp kết hôn chỉ cấp 1 bản;
    ngành nghề đào tạo (nguồn không có đáp án) từ chối thay vì nói vòng; nghỉ thai sản dẫn cả điều luật theo nhãn.
  - Không câu nào kém đi về nội dung. Đổ rác vẫn sót biện pháp khắc phục.
- **Theo quy tắc thì chưa đổi** (cần 19, được 18). Quy tắc đặt dở: chỉ 18/20 câu có đáp án trong nguồn nên 18 gần như là trần.
  Không sửa quy tắc sau khi thấy kết quả; kiểm lại trên câu mới ở G6.

### G6 — Kiểm lại thứ tự nguồn trên câu mới
- **Cách làm:** `--skip 90`, 20 câu thường và 15 câu bỏ đáp án, chưa dùng lần nào; k = 5, prompt v3; chạy cả hai thứ tự. Đọc nội dung khi đã trộn và giấu tên hai bản.
- **Ca hỏng** là: nguồn có đáp án mà trả lời sai hoặc từ chối nhầm; hoặc nguồn không có đáp án theo nhãn mà trả lời sai, rỗng hay lạc đề
  (trả lời đúng bằng điều luật khác thì không tính là hỏng). Thiếu ý được ghi riêng, không tính là hỏng.
- **Quy tắc, ghi trước khi chạy:** đổi sang thứ tự đảo nếu số ca hỏng trên 35 câu ít hơn, số câu dẫn đúng không giảm, và số câu từ chối ở nhóm bỏ đáp án
  không giảm quá 1. Nếu không, giữ thứ tự hiện tại.
- **Kết quả** (Claude đọc và lưu điểm trước khi mở khóa tên bản, chưa có người chấm):

  | | xuôi | đảo |
  |---|---|---|
  | Ca hỏng trên 35 câu | 6 | 5 |
  | – nguồn có đáp án (18 câu) | 2: công chứng viên (từ chối nhầm), quân nhân dự bị (hết token) | 0 |
  | – nguồn không có đáp án (17 câu) | 4 | 5 |
  | Dẫn đúng | 16/20 | 18/20 |
  | Từ chối ở nhóm bỏ đáp án | 8/15 | 7/15 |

- **Chọn thứ tự đảo theo quy tắc đã ghi:** ít ca hỏng hơn, dẫn đúng không giảm, từ chối giảm 1. Đây là chênh lệch nhỏ, **không** phải bằng chứng chắc chắn.
  Hai câu lửng lơ (quân nhân dự bị, mỗi bản một câu, lẫn chế độ của người đang đào tạo sĩ quan) không tính là hỏng; nếu tính thì là 7 so với 6, kết luận không đổi.
- **Được và mất:** gộp G5 và G6, khi nguồn có đáp án, thứ tự đảo dẫn đúng 36/36, thứ tự xuôi 32/36 (khác nhau ở 4 câu, sign test p = .13).
  Khi nguồn không có đáp án thì đảo không giúp gì, có thể hơi kém.
- `eval_generation` mặc định dùng thứ tự đảo; muốn chạy như cũ thì thêm `--order rank`.

### Tổng kết giai đoạn 5 (M3)
**Cấu hình:** E37, k = 5, prompt v3, hạng 1 đứng cuối, Gemma 4 E4B 4-bit chạy bằng CPU. Số liệu trên 55 ca của G5 và G6 (40 câu thường, 15 câu bỏ đáp án).
G5 đã được dùng để đề xuất thứ tự đảo nên số của nó hơi lạc quan; G6 là câu mới.

- **Hệ thống có bịa không?** Trong 55 ca này không thấy bịa điều luật hay số tiền: tên điều luật do code ghi, không có số nguồn nào không tồn tại. 107/115 đoạn chép khớp
  từng chữ; các đoạn còn lại chủ yếu bị trượt vì model ghép tên điều với một khoản ở xa.
- **Lỗi thật là lấy luật có thật nhưng không trả lời đúng điều được hỏi:**

  | | Số ca | Dùng được | Từ chối | Hỏng |
  |---|---|---|---|---|
  | Nguồn có đáp án | 36 | 36 | 0 | 0 |
  | Nguồn không có đáp án theo nhãn | 19 | 5 (đúng nhờ điều luật khác) | 9 | **5** |

  Năm ca hỏng: giấy bảo vệ đặc biệt (hỏi định nghĩa, trả lời hình thức), kiểm định nước thải (hỏi điều kiện phòng, trả lời trách nhiệm cán bộ), chốt gác đường sắt
  (tự dựng định nghĩa từ điều khác), máy tuốt lúa (hỏi mức phạt, trả lời miễn phí đường bộ), nhân viên xe buýt (lấy mức phạt của người lái).
- **Thêm một kiểu hỏng gặp khi thử app (2026-12-25, một câu, ngoài 55 ca trên):** hỏi "Người lao động được nghỉ phép năm bao nhiêu ngày?", model lấy Điều 23
  Nghị định 27/2014/NĐ-CP và ghi là cho "người lao động chung". Nghị định này chỉ áp dụng cho người giúp việc gia đình (Điều 1, Điều 2), nhưng bản thân Điều 23
  không nhắc tới điều đó và kho dữ liệu không có tên văn bản, nên model không có cách nào biết. Hướng thử: đưa kèm "Phạm vi điều chỉnh" và "Đối tượng áp dụng"
  của văn bản vào ngữ cảnh, đo trên dev trước khi dùng.
- **Hệ quả:** phần dễ hỏng nhất là khi retrieval trượt. Trên dev, 9,5% câu không có đáp án nào trong top 5. Muốn giảm lỗi thì ưu tiên retrieval và bước từ chối, không phải cách viết câu trả lời.
- **Chi phí và độ trễ:** 0 đồng tiền API; 5–6 GB RAM. Mỗi câu p50 143 giây, p95 239 giây, đọc 2.728 và viết 500 token. Retrieval 0,05 giây. Chậm như vậy thì chưa dùng làm sản phẩm được.
- **Giới hạn:** nội dung do Claude đọc, một lần, ít câu, chưa có người chấm. Nhóm bỏ đáp án là tình huống nhân tạo. "Dùng được" vẫn gồm vài câu thiếu ý (ví dụ thiếu biện pháp khắc phục hậu quả).
- **Điểm theo thang docs/03 (chốt 2026-12-28):** 19 câu trả lời của G3-v3, Claude chấm: bám nguồn 2,0/2 (cả 19 câu đạt 2); đúng câu hỏi 1,63/2 (14 câu đạt 2, 3 câu đạt 1, 2 câu đạt 0).
  Điểm 2,0 nghĩa là câu trả lời khớp nguồn, không nghĩa là nguồn đúng với câu hỏi.
- **Bỏ bước người chấm tay:** kế hoạch ban đầu là người chấm 30 câu để kiểm giám khảo. Bước này không làm, nên cách chấm của Claude **chưa được kiểm chứng** và mọi số về nội dung câu trả lời chỉ nên dùng để tham khảo.
  Phiếu `cham_tay.md` và `cham_tay.csv` vẫn để đó cho ai muốn chấm sau.

## Giai đoạn 7 — Triển khai

### Q1 — Chuyển vector sang Qdrant
- **Câu hỏi:** đổi chỗ chứa vector có làm đổi kết quả không? Chỉ so phần dense của E37 (213.926 vector, top 100 điều), 482 câu dev, cùng vector câu hỏi.

  | | R@5 | MRR@10 | Trùng top 100 với numpy | Cùng top 5 | p50 | p95 |
  |---|---|---|---|---|---|---|
  | numpy (trong RAM) | .890 | .767 | — | — | 16 ms | 21 ms |
  | Qdrant, vét cạn | .890 | .767 | 100% | 482/482 | 34 ms | 62 ms |
  | Qdrant, HNSW mặc định | .888 | .766 | 96% | 473/482 | 11 ms | 32 ms |

- **Chọn vét cạn:** giữ nguyên kết quả đã đo, thêm chưa tới 20 ms trong khi model sinh mất vài phút. HNSW chỉ đáng dùng khi kho lớn hơn nhiều.
- **Được gì:** ở quy mô này Qdrant không nhanh hơn và cũng không tìm đúng hơn numpy. Cái được là app không phải giữ 330 MB vector, và sau này lọc hay thêm văn bản
  không phải dựng lại cả mảng.
- Độ trễ đo trên Docker Desktop (WSL2), chưa tính thời gian embed câu hỏi. Nạp 213.926 vector mất 73 giây từ Windows, 37 giây từ container.

### Q2 — Chạy cả hệ thống bằng Docker Compose
- Trên i3-10100, dữ liệu đã có sẵn: `docker compose up` tới lúc app trả lời mất gần 3 phút. RAM: model 5,4 GB, app 2,4 GB, Qdrant 0,4 GB.
- Một câu mới mất 146 giây (đọc 95, viết 50; 5,1 token/giây), ngang với chạy ngoài Docker.
- Đã kiểm trong container trống: tải dữ liệu ra file giống từng byte, chia ra đúng 213.926 khoản; embed thử 61 khoản khớp vector đã lưu.
  **Chưa** chạy trọn lần đầu vài giờ trên một máy khác.
- Câu mới đó ("Ô tô vượt đèn đỏ bị phạt bao nhiêu tiền?") chỉ được trả lời cho đường ngang, cầu chung (Điều 47), bỏ sót đèn tín hiệu ở ngã tư (Điều 5, hạng 4 trong nguồn).
  Cùng nhóm lỗi "luật có thật nhưng lệch điều được hỏi" ở M3.

## Giai đoạn 6 — Nâng cao

### G7 — Cho biết văn bản áp dụng cho ai
- **Lỗi cần sửa:** "Người lao động được nghỉ phép năm bao nhiêu ngày?" được trả lời bằng nghị định về người giúp việc gia đình như thể là luật chung (xem M3).
- **Dữ liệu:** `src/legal_rag/scope.py` lấy phần đầu các điều "Phạm vi điều chỉnh", "Đối tượng áp dụng" (Điều 1–3) của từng văn bản. Có cho 2.951/3.266 văn bản,
  phủ 96% số điều luật. 4% còn lại chủ yếu là văn bản ban hành kèm quy chế.
- **Thử 1, đưa vào prompt (v4):** thêm thuộc tính `pham_vi` cho mỗi nguồn và dặn model nói rõ khi văn bản chỉ dành cho một nhóm. Thử trên đúng câu hỏng và một câu đối chứng:

  | | Câu nghỉ phép | Câu mũ bảo hiểm (đối chứng) |
  |---|---|---|
  | v3 (đang dùng) | sai: "người lao động chung", 112 giây | đúng, 245 giây |
  | v4, bản đầu | **đúng**, 189 giây | đúng, nhưng chép cả phạm vi vào `applies_to`, 331 giây |
  | v4, `applies_to` viết ngắn | **sai lại**, 312 giây | đúng, 183 giây |

  Chỉ đổi cách dặn về độ dài mà lỗi quay lại, trong khi câu hỏi, nguồn và `pham_vi` y hệt. **Bỏ v4:** model nhỏ dùng thông tin này không ổn định, và sửa prompt tiếp trên một câu
  là chạy theo nhiễu. Chưa đo trên bộ câu mới nên không kết luận v4 tốt hay kém nói chung.
- **Thử 2, để code hiện (đang dùng):** dưới câu trả lời, app in nguyên văn đối tượng áp dụng của từng văn bản được dẫn; bản dài hơn nằm trong khung điều luật.
  Không qua model nên luôn đúng với nguồn và không thêm thời gian. Câu trả lời của model **không** đổi, vẫn có thể ghi "người lao động chung"; người đọc có ngay thông tin để thấy chỗ lệch.
- **Không giúp được:** câu "Ô tô vượt đèn đỏ" (Q2), vì đường ngang và ngã tư nằm trong cùng một nghị định.
- **Bài học:** khi một thông tin có thể lấy chắc chắn bằng code thì hiện thẳng ra, đừng nhờ model nhỏ nhớ nhắc lại.

### G8 — Báo trước khi có thể đã tìm trượt
- **Câu hỏi:** câu trả lời hỏng gần như chỉ xảy ra khi top 5 không có đáp án (M3). Có đoán được điều đó từ điểm của retrieval, trước khi gọi model không?
- **Cách làm:** chạy E37 trên train (1.926 câu, 210 câu trượt) và dev (482 câu, 46 câu trượt), thử 12 tín hiệu: điểm hạng 1, khoảng cách với các hạng sau, điểm riêng của BM25 và dense,
  hai bên có đồng ý không, độ dài câu hỏi. Không dùng tập test, không gọi model sinh.
- **Kết quả** (AUC đoán "có đáp án trong top 5"; .5 là đoán mò):

  | Tín hiệu | train | dev |
  |---|---|---|
  | **Điểm hạng 1 của hybrid** | .836 | **.824** |
  | Hạng 1 trừ hạng 5 của hybrid | .812 | .813 |
  | Cosine hạng 1 trừ hạng 5 của dense | .828 | .770 |
  | BM25 và dense cùng hạng 1 | .703 | .736 |
  | Hồi quy logistic trên cả 12 | .862 (kiểm chéo) | .828 |

  Gộp cả 12 không hơn rõ một tín hiệu, nên chỉ dùng **điểm hạng 1**.
- **Ngưỡng 3,25**, là mức gắn cờ 20% câu trên train:

  | | Bị cờ | Bắt được câu trượt | Trượt trong số bị cờ | Trượt trong số không bị cờ |
  |---|---|---|---|---|
  | train | 20,0% | 129/210 | 33,5% | 5,3% |
  | dev | 16,6% | 26/46 | 32,5% | 5,0% |

- **Đối chiếu với 55 ca đã đọc ở M3:** bắt được 3/5 ca hỏng (giấy bảo vệ đặc biệt, chốt gác đường sắt, nhân viên xe buýt), sót nước thải (3,31) và máy tuốt lúa;
  báo nhầm 2/36 ca dùng được. Câu nghỉ phép ở G7 (2,52) cũng bị cờ; câu ô tô vượt đèn đỏ (4,50) thì không. Các ca bỏ đáp án là tình huống nhân tạo.
- **Quyết định:** app **cảnh báo** cạnh câu trả lời, không từ chối, vì hai phần ba câu bị cờ vẫn có đáp án.
- **Giới hạn:** ngưỡng gắn với E37. Điểm này không nhận ra câu ngoài lĩnh vực luật: "cách nấu phở bò" được đúng 3,25; những câu đó vẫn nhờ bước từ chối của model.

### E39 — Fine-tune embedding trên train
- **Giả thuyết:** e5-small chưa từng học văn bản luật tiếng Việt. Dạy nó bằng các cặp câu hỏi – điều luật của train thì dense tìm trúng hơn, kéo hybrid lên theo.
- **Chạy trên máy, không cần Colab:** đo thử 64 đoạn mất khoảng 12 giây cho tới và lui (chưa kể lần embed đầu của GradCache), tức cỡ 20 phút mỗi lượt học. Sau đó phải embed lại 213.926 khoản, khoảng 2 giờ 40 phút.
- **Dữ liệu** (`src/legal_rag/finetune.py`): train chia theo nhóm điều luật thành 1.637 câu để học (1.685 cặp) và 289 câu để kiểm tra. Đoạn đúng là khoản gần câu hỏi nhất trong điều đúng
  theo e5 gốc, nên có thể lệch khoản. Đoạn sai khó lấy từ top 30 của E37, bỏ đoạn trùng từ với đoạn đúng từ 70% trở lên vì nhiều văn bản chép lại nhau.
- **Cách học:** 3 lượt, lô 32 câu, mỗi câu 1 đoạn sai khó và mọi đoạn khác trong lô, tốc độ học 2e-5, 256 token, giữ nguyên bảng từ.
- **Quy tắc, ghi trước khi chạy:**
  1. Chọn số lượt theo MRR@10 của riêng dense trên 289 câu kiểm tra (kho thu nhỏ 3.578 điều). Lượt tốt nhất phải hơn e5 gốc ở cả R@5 lẫn MRR@10 thì mới embed lại toàn bộ; không thì dừng.
     Kho thu nhỏ lấy từ top 10 của hai hệ gốc nên có lợi cho model mới; nó chỉ dùng để sàng, không phải kết quả.
  2. E39 = E37 thay dense bằng model mới, **giữ nguyên trọng số 0,4/0,6**. Chạy dev một lần. Nhận nếu R@5 tăng và p < .05. Tăng mà p ≥ .05 thì ghi lại, app vẫn dùng E37.
  3. Không đụng tới test. Điểm trên train không còn dùng để dò được nữa, vì model đã học các câu đó.
- **Bước 1, sàng trên 289 câu kiểm tra** (chỉ dense, kho thu nhỏ; học 3 lượt mất 42 phút):

  | | R@1 | R@5 | R@10 | MRR@10 |
  |---|---|---|---|---|
  | e5 gốc | .607 | .856 | .886 | .721 |
  | lượt 1 | .689 | .870 | .934 | .774 |
  | **lượt 2 (chọn)** | .721 | .898 | .939 | **.805** |
  | lượt 3 | .708 | **.907** | .939 | .797 |

  Lượt 2 hơn e5 gốc ở R@5 (p = .04) và MRR@10 (p < .001). Lượt 2 và 3 không khác nhau rõ (p = .25 và .14); chọn lượt 2 theo quy tắc MRR@10 đã ghi. Đủ điều kiện embed lại toàn bộ.
- **Bước 2, dev với đủ 60.935 điều** (chạy một lần):

  | | R@1 | R@5 | R@10 | MRR@10 | Không có đáp án nào trong top 5 |
  |---|---|---|---|---|---|
  | E37 | .705 | .902 | .947 | .802 | 46/482 |
  | **E39** | .737 | **.925** | .955 | **.828** | **34/482** |

  R@5 tăng 2,4 điểm, thắng 22 câu, thua 10 câu, p = .049. Con số này sát mức .05 nên đã tính lại với 400.000 lần hoán đổi: p = .042, khoảng tin cậy 95% từ +0,3 đến +4,7 điểm.
  MRR@10 tăng có ý nghĩa (p = .013), R@1 thì chưa (p = .07).
- **Kết luận:** đạt quy tắc đã ghi, app chuyển sang E39. Hướng cải thiện khá chắc, độ lớn thì chưa: có thể chỉ hơn một chút.
- **Phần tăng ở hybrid nhỏ hơn ở dense riêng**, đúng như dự đoán: BM25 đã cứu sẵn nhiều câu mà dense gốc bỏ lỡ, và bước sàng dùng kho thu nhỏ có lợi cho model mới.
- **Ngưỡng cảnh báo (G8) chọn lại:** điểm trên các câu đã học không dùng được nữa, nên lấy mức gắn cờ 20% trên 289 câu kiểm tra, ra **3,30**. Trên dev: gắn cờ 19,1%, bắt 23/34 câu trượt;
  25% câu bị cờ trượt thật, câu không bị cờ là 2,8%.
- **Test:** xem T4. **Chưa làm:** chưa dò lại trọng số BM25/dense. Các số đo câu trả lời ở M3 cũng đo với E37.
- **Chi phí:** học 42 phút, embed lại khoảng 3 giờ, đều bằng CPU. Model (449 MB) và embedding không nằm trong git; máy chưa có thì app tự dùng E37.
  Tạo lại trên máy khác, sau khi `legal_rag.setup` đã chạy xong: `python -m legal_rag.finetune pairs`, rồi `train --epochs 3`, rồi chạy lại `legal_rag.setup`.

### G9 — Tìm tốt hơn thì có trả lời tốt hơn không?
- **Vì sao phải hỏi:** sau khi app chuyển sang E39, câu mẫu "Đặt máy tuốt lúa trên đường bộ bị phạt bao nhiêu?" bị từ chối, dù Điều 12 vẫn đứng hạng 1. Model chép tiêu đề của 4 nguồn không liên quan
  (`matches = false`), chạm giới hạn 4 đoạn chép trước khi tới Điều 12 ở cuối. Với E37 câu này trả lời đúng. E39 đổi danh sách 5 điều ở 416/482 câu dev, nên R@5 cao hơn chưa đủ để kết luận.
- **Cách làm:** cùng 30 câu dev chưa dùng (`--skip 130 --n 30 --refusal 0`), cùng model, prompt và k, chỉ đổi retrieval E37 / E39. Trộn hai bản rồi đọc không biết bản nào là của cấu hình nào,
  đánh dấu câu trả lời dùng được hay hỏng theo định nghĩa ở G6; từ chối khi nguồn có đáp án là hỏng.
- **Quy tắc, ghi trước khi chạy:** E39 có số câu dùng được không thấp hơn E37 thì giữ E39. Thấp hơn thì app quay lại E37 cho tới khi sửa được bước đọc. 30 câu chỉ đủ phát hiện chênh lệch lớn.
- **Kết quả** (Claude đọc và lưu điểm trước khi mở khóa tên bản, chưa có người chấm):

  | | E37 | E39 |
  |---|---|---|
  | **Dùng được trên 30 câu** | 23 | **25** |
  | Nguồn có đáp án | 26 | 28 |
  | Từ chối dù nguồn có đáp án | 1 | 4 |
  | Hết token, không ra câu trả lời | 2 | 0 |

- **Giữ E39 theo quy tắc đã ghi**, nhưng coi như **hòa**: chỉ E37 hỏng ở 4 câu, chỉ E39 hỏng ở 2 câu (sign test p = .69).
  Ba câu hỏng của E37 là lửng lơ (đèn soi biển số chỉ nêu mức của xe máy, tin nhắn rác, kinh phí viện trợ). Nếu coi cả ba là dùng được thì E37 thắng 26 so với 25, tức kết luận đảo chiều.
  E39 có 2 câu từ chối đúng vì nguồn không có đáp án (hội đồng vắc xin, đổi bằng lái), được tính là dùng được; nếu không tính thì hai bên bằng nhau, 23.
- **Tìm tốt hơn không tự thành trả lời tốt hơn:** E39 đưa đáp án vào nguồn thêm 2 câu, nhưng model lại từ chối nhầm nhiều hơn 3 câu (trách nhiệm nhà trường, hầm xe khách, hội đồng vắc xin). Nghẽn giờ nằm ở bước đọc.
- **Cả hai cùng sai:** phạt kiểm định khi không có giấy chứng nhận. Model lấy mức 130–150 triệu của giấy *hết hiệu lực*, mức đúng là 50–75 triệu ở khoản 5.
- **App:** câu mẫu máy tuốt lúa bị từ chối với E39, nên thay bằng câu về di chúc miệng (cả hai cấu hình đều trả lời đúng ở G9). Đây là đổi câu trình diễn, **chưa** sửa lỗi.
- **Bước tiếp theo:** giảm từ chối nhầm (G10).

### G10 — Giảm từ chối nhầm: sửa bước kiểm đoạn chép, bỏ một ý tưởng
- **Nguyên nhân thật của 4 câu E39 từ chối nhầm ở G9:** không câu nào do giới hạn 4 đoạn chép như đã đoán (chỉ câu máy tuốt lúa bị vậy). Một câu (hầm xe) chép đúng luật nhưng gõ "de)" thay cho "e)",
  nên bước kiểm đoạn chép coi là bịa. Ba câu còn lại có chép từ đúng điều luật nhưng model đánh dấu "không khớp".
- **Bước kiểm đoạn chép có hai lỗi ngược chiều nhau:**
  - *Báo sai oan:* chép đúng từng chữ nhưng gõ nhầm ký hiệu điểm, hoặc chép tên điều rồi nhảy thẳng tới khoản 2, đều bị coi là bịa.
  - *Bỏ lọt:* chỉ cần một đoạn hợp lệ là câu trả lời được hiện, kể cả khi có đoạn khác bịa. Câu "xe máy không có bộ phận giảm thanh" có một đoạn ghép mức 300.000–400.000 đồng của khoản 2
    với hành vi ở khoản 1. Bản sửa đầu tiên (chỉ bỏ qua ký hiệu) đã làm câu này hiện ra với hai mức phạt; đọc lại từng câu bị đổi mới thấy.
- **Đã sửa:** kiểm theo cấu trúc khoản: từng dòng phải trùng từng chữ (trừ ký hiệu), và hành vi phải thuộc đúng khoản có mức phạt đã chép. Siết quy tắc trả lời: **mọi** đoạn dùng để trả lời đều phải có thật, nếu không thì từ chối.
- **Tính lại trên các câu đã lưu của prompt v3** (504 đoạn, 8 lần chạy, không gọi lại model): 35 đoạn từ sai thành đúng, 0 đoạn từ đúng thành sai, cả hai lần ghép nhầm mức phạt đều bị bắt.
  Ba câu đổi kết quả: hai câu từ từ chối thành trả lời đúng văn bản (hầm xe; văn bản về đào tạo khởi sự kinh doanh), một câu từ trả lời thành từ chối dù nội dung đúng (thu hồi tài liệu mật, model chép thiếu hai chữ).
  Với G9: E39 từ 25 lên 26/30, E37 từ 23 xuống 22/30. Các bảng ở trên giữ số cũ, đo trước khi sửa. Đây là các câu đã dùng để sửa lỗi nên chưa phải số đo độc lập.
- **Đã thử và bỏ:** khi v3 từ chối thì hỏi lại một lần, chỉ đưa 2 điều hạng cao nhất. Thử trên 17 câu từng bị từ chối (đã đọc, chỉ để thiết kế; Claude đọc). Câu hầm xe đã được sửa bằng code nên không cần hỏi lại. 16 câu còn lại:

  | | Số câu |
  |---|---|
  | Từ chối nhầm thành trả lời đúng | 1 (máy tuốt lúa) |
  | Từ chối thành trả lời lạc đề | 4 (xe thô sơ lấy mức phạt xe máy, hai câu hội đồng vắc xin, trách nhiệm nhà trường) |
  | Vẫn từ chối | 11 |

  Thêm một câu đúng mà mất bốn câu thì không đáng: với pháp luật, trả lời sai nguy hiểm hơn từ chối. Mỗi lần từ chối còn phải chờ lâu hơn. Không chạy kiểm trên câu mới.
- **Bài học:** đọc từng ca trước khi sửa. Nếu nới giới hạn 4 đoạn theo phỏng đoán ở G9 thì mất vài giờ mà không sửa được câu nào trong 4 câu.
- **Bước tiếp theo:** ba câu còn lại là do model đọc chưa tốt; muốn hơn thì phải thử model mạnh hơn, không phải thêm mẹo ở prompt.

### T4 — Chạy test cho E39
- **Quy tắc, ghi trước khi chạy:** E39 đã khóa (chọn trên dev, qua G9 và G10). Chạy test đúng một lần, so R@5 với E37 (T3) bằng cùng kiểm định như trước. Kết quả thế nào cũng báo cáo, không chỉnh lại theo test.
  Nếu R@5 trên test thấp hơn E37 thì app quay lại E37.
- **Kết quả (788 câu):**

  | | E37 (T3) | E39 (T4) | p |
  |---|---|---|---|
  | R@1 | .662 | **.709** | < .001 |
  | R@5 | .918 | .926 | .38 |
  | MRR@10 | .769 | **.801** | < .001 |
  | Câu trượt top 5 | 64 | 57 | |

- **Giữ E39 theo quy tắc.** Fine-tune chắc chắn xếp đáp án lên cao hơn, nhưng **chưa chứng minh được** là đưa thêm đáp án vào top 5.
- **Số dev đã lạc quan:** R@5 trên dev tăng 2,3 điểm (p = .049), trên test chỉ còn 0,9. Đây là lý do phải giữ riêng tập test.

### G11 — Hiểu cách nói đời thường
- **Vấn đề:** "vượt đèn đỏ", "sổ đỏ", "xe hơi", "xi nhan", "đuổi việc" không xuất hiện lần nào trong 60.935 điều luật. Dev chỉ có 1 câu vượt đèn đỏ nên điểm dev không cho thấy lỗi này.
- **Cách làm:** bảng khoảng 25 cách nói (`src/legal_rag/everyday.py`), nối từ của luật vào cuối câu hỏi khi tìm và khi chọn khoản, điểm đưa cho model. Model vẫn đọc câu hỏi gốc.
- **Bộ đo:** 43 câu đời thường tự viết (`experiments/everyday_questions.json`), 21 câu để thiết kế và 22 câu chỉ chấm một lần sau khi chốt bảng. Số câu có điều đúng trong top 5:

  | | Trước | Sau |
  |---|---|---|
  | Câu thiết kế, kho gốc | 12/21 | 20/21 |
  | **Câu giữ kín, kho gốc** | 13/22 | **21/22** |
  | Câu giữ kín, Nghị định 168 thay Nghị định 100 (kho tạm) | 11/22 | 20/22 |

- **Bộ câu hỏi thật:** dev đổi 3/482 câu, R@5 giữ nguyên, MRR của 3 câu đó từ .542 lên .708. Train đổi 16/1.926 câu, R@5 của 16 câu đó từ .594 lên .719, MRR từ .558 xuống .542. Không chạy test.
- **Đã thử và bỏ:** thêm "xe mô tô, xe gắn máy" cho mọi câu có "xe máy" (18 câu dev bị ảnh hưởng, R@5 từ .917 xuống .861), nên chỉ thêm khi câu có lỗi giao thông trong bảng. Mở rộng BHXH, BHYT cũng không giúp.
- **Hỏi model thật, 4 câu:** 3 câu vượt đèn đỏ đúng mức phạt (Nghị định 168: ô tô 18–20 triệu, xe máy 4–6 triệu; kho gốc: ô tô 3–5 triệu).
  "Uống rượu bia lái xe máy" tìm đúng Điều 6 ở hạng 1 nhưng **vẫn bị từ chối**: model chép đủ 4 đoạn của điều về xe đạp rồi dừng. Đây là lỗi bước đọc như câu máy tuốt lúa ở G9, chưa sửa.
- **Giới hạn:** bảng và cả hai bộ câu hỏi do cùng một người viết (Claude), nên số trên lạc quan. Cách nói ngoài bảng không được giúp, ví dụ "vừa lái ô tô vừa nghe điện thoại" vẫn đứng hạng 9.
  Ngưỡng cảnh báo giữ nguyên: ở bộ giữ kín không câu nào trượt mà thiếu cảnh báo, nhưng 12/22 câu bị cảnh báo dù phần lớn đã tìm đúng.

### G12 — Bỏ điều luật dành cho loại xe khác
- **Vì sao:** ở G11, "uống rượu bia lái xe máy" bị từ chối vì model chép 4 đoạn từ điều về xe đạp. Nghị định xử phạt có các điều gần như giống nhau cho ô tô, xe máy, xe đạp.
- **Cách làm:** (`src/legal_rag/subject.py`) khi câu hỏi và tiêu đề điều xử phạt đều nêu loại xe mà không có loại nào chung thì bỏ điều đó, lấy điều hạng sau thế vào. Câu không nêu loại xe thì giữ hết.
- **Kết quả tìm kiếm:** chỉ tính những câu có top 5 thay đổi.

  | | Số câu đổi | R@5 | MRR@10 |
  |---|---|---|---|
  | Dev | 44/482 | 1.0, giữ nguyên | .881 lên **.955** |
  | Train | 9/1.926 | .889, giữ nguyên | .759 lên .815 |

  Không câu nào trên dev và train bị bỏ mất đáp án. Bộ đời thường giữ kín ở G11: R@1 từ 14 lên 16/22, R@5 giữ 21/22 (bộ này đã xem ở G11 nên không còn độc lập). Không chạy test.
- **Hỏi model thật, 5 câu trên kho gốc** (Claude đối chiếu với luật):

  | Câu hỏi | Kết quả |
  |---|---|
  | Xe máy không đội mũ bảo hiểm | Đúng: 200.000–300.000 đồng, cả người lái và người được chở |
  | Ô tô vượt đèn đỏ | Đúng: 3–5 triệu, không còn lẫn mức ở đường ngang như G11 |
  | Uống rượu bia lái xe máy | Hết bị từ chối, nhưng **thiếu mức cao nhất** (6–8 triệu) |
  | Say rượu lái xe hơi | **Hỏng:** Điều 5 đứng hạng 1 nhưng model lại dẫn luật hình sự và mức phạt lái tàu |
  | Xe máy chở 3 người | Lửng lơ: hiểu là chở theo 3 người (400.000–600.000 đồng), trong khi dân hay nói "chở 3" là 3 người trên xe (200.000–300.000 đồng) |

- **Kết luận:** giữ bước lọc vì tìm kiếm tốt hơn rõ, nhưng 5 câu quá ít để nói câu trả lời tốt hơn. Câu có nhiều mức phạt như nồng độ cồn vẫn là điểm yếu của model nhỏ.
