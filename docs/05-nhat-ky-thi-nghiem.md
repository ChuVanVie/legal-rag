# 05 — Nhật ký thí nghiệm

## Bảng kết quả (leaderboard) — tập DEV

Mỗi thí nghiệm một dòng. Cột Δ là chênh lệch Recall@5 so với dòng được ghi trong cột "So với".

| ID | Ngày | Giai đoạn | Mô tả ngắn | R@1 | R@5 | R@10 | R@50 | MRR@10 | NDCG@10 | p50 ms | So với | Δ R@5 | Ý nghĩa? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E00 | | 1 | BM25, tách theo khoảng trắng | | | | | | | | — | — | — |
| E01 | | 1 | BM25 + pyvi | | | | | | | | E00 | | |
| E02 | | 1 | BM25 + pyvi + stopword | | | | | | | | E01 | | |
| E10 | | 2 | Dense e5-small | | | | | | | | E01 | | |
| E11 | | 2 | Dense bge-m3 | | | | | | | | E10 | | |
| E20 | | 3 | Hybrid RRF (BM25 + dense tốt nhất) | | | | | | | | | | |
| E21 | | 3 | E20 + rerank top 100 | | | | | | | | E20 | | |
| E30 | | 4 | Chunking theo khoản | | | | | | | | | | |

(Các ID dự kiến ở trên chỉ là gợi ý, cứ thêm hoặc bớt tuỳ ý.)

## Bảng kết quả — tập TEST (chỉ ghi khi chốt cấu hình)

| ID | Ngày | Cấu hình (ID dev) | R@5 | MRR@10 | NDCG@10 | Ghi chú |
|---|---|---|---|---|---|---|
| | | | | | | |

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

_Chưa có._
