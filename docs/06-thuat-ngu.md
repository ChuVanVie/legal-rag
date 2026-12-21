# 06 — Thuật ngữ

| Thuật ngữ | Giải thích |
|---|---|
| **RAG** (Retrieval-Augmented Generation) | Tìm tài liệu liên quan trước, rồi đưa tài liệu đó cho LLM để viết câu trả lời. Giúp LLM trả lời dựa trên nguồn thay vì dựa vào trí nhớ. |
| **Corpus** | Kho tài liệu để tìm kiếm. Ở đây là khoảng 61.000 điều luật. |
| **Query** | Câu hỏi của người dùng. |
| **Qrels** (query relevance judgments) | Bảng đáp án: câu hỏi nào ứng với tài liệu nào là đúng. |
| **Retrieval** | Bước tìm kiếm: trả về danh sách tài liệu xếp theo mức liên quan. |
| **BM25** | Thuật toán tìm kiếm theo từ khoá cổ điển. Chấm điểm dựa trên tần suất từ trong tài liệu và độ hiếm của từ trong cả kho. Tham số `k1` điều chỉnh mức bão hoà tần suất, `b` điều chỉnh mức phạt tài liệu dài. |
| **Tách từ (word segmentation)** | Tiếng Việt có từ ghép nhiều âm tiết ("pháp luật", "người lao động"). Tách từ là gom các âm tiết thành từ: "người_lao_động". |
| **Stopword** | Từ rất phổ biến nhưng ít mang nghĩa ("thì", "là", "của"). Bỏ đi có thể giúp BM25 tốt hơn, nhưng cũng có thể làm hại. |
| **Embedding** | Biểu diễn một đoạn văn bản thành một vector số. Hai văn bản có nghĩa gần nhau thì vector cũng gần nhau. |
| **Dense retrieval** | Tìm kiếm bằng embedding: embed câu hỏi, rồi tìm các vector tài liệu gần nhất. Bắt được những câu cùng nghĩa nhưng khác từ. |
| **Bi-encoder** | Model embed câu hỏi và tài liệu **riêng rẽ**. Nhanh, vì tài liệu được embed trước một lần. |
| **Cross-encoder / Reranker** | Model đọc **cả câu hỏi lẫn tài liệu cùng lúc** rồi chấm điểm. Chính xác hơn bi-encoder nhưng chậm, nên chỉ dùng để xếp lại vài chục ứng viên. |
| **Cosine similarity / dot product** | Cách đo độ gần giữa hai vector. Với vector đã chuẩn hoá, hai cách cho kết quả như nhau. |
| **FAISS** | Thư viện tìm kiếm vector nhanh của Meta. |
| **Vector database** | Cơ sở dữ liệu chuyên lưu và tìm vector (Qdrant, Milvus, pgvector), có thêm lọc theo metadata, cập nhật, phân quyền. |
| **Hybrid search** | Kết hợp BM25 và dense để tận dụng điểm mạnh của cả hai. |
| **RRF** (Reciprocal Rank Fusion) | Cách gộp nhiều danh sách kết quả dựa trên **thứ hạng**: `Σ 1/(60 + rank)`. Không cần quan tâm thang điểm của mỗi phương pháp. |
| **Chunking** | Cắt tài liệu dài thành các đoạn nhỏ hơn để embed và tìm kiếm chính xác hơn. |
| **Overlap** | Phần chồng lấn giữa hai chunk liền nhau, để không mất ngữ cảnh ở chỗ cắt. |
| **Token** | Đơn vị văn bản mà model xử lý (thường là một phần của từ). Model nào cũng có giới hạn số token đầu vào. |
| **Recall@k** | Tỷ lệ tài liệu đúng nằm trong top k kết quả. |
| **MRR** | Trung bình của 1/(vị trí kết quả đúng đầu tiên). |
| **NDCG** | Metric chấm điểm thứ tự: kết quả đúng đứng càng cao thì điểm càng cao. Chuẩn hoá về khoảng 0–1. |
| **Baseline** | Phương pháp đơn giản dùng làm mốc so sánh. |
| **Train / Dev / Test** | Train: để học. Dev: để tinh chỉnh và chọn cấu hình. Test: để báo cáo kết quả cuối cùng, không dùng để tinh chỉnh. |
| **Data leakage (rò rỉ dữ liệu)** | Thông tin của tập test lọt vào quá trình huấn luyện hoặc tinh chỉnh, làm kết quả đẹp một cách giả tạo. |
| **Hard negative** | Tài liệu sai nhưng rất giống tài liệu đúng. Rất có giá trị khi fine-tune embedding. |
| **LLM-as-judge** | Dùng LLM để chấm chất lượng câu trả lời theo một rubric. |
| **Faithfulness (bám nguồn)** | Mọi khẳng định trong câu trả lời đều có căn cứ trong ngữ cảnh đã cung cấp. |
| **Hallucination (bịa)** | LLM đưa ra thông tin không có trong nguồn hoặc sai sự thật. |
| **Query rewriting** | Dùng LLM viết lại câu hỏi cho rõ hơn hoặc gần với thuật ngữ trong tài liệu hơn, trước khi tìm kiếm. |
| **HyDE** | Cho LLM viết một "câu trả lời giả định", rồi dùng câu trả lời đó để tìm kiếm thay cho câu hỏi. |
| **Agentic retrieval** | LLM tự quyết định tìm gì, tìm bao nhiêu lần, có cần tìm lại không, thông qua tool use. |
| **Prompt caching** | Lưu tạm phần đầu prompt không đổi để các lần gọi sau rẻ và nhanh hơn. |
| **Structured output** | Ép LLM trả về đúng một JSON schema cho trước. |
| **Tracing** | Ghi lại từng bước của một request (tìm gì, mất bao lâu, tốn bao nhiêu token) để gỡ lỗi và theo dõi. |
| **p50 / p95** | Độ trễ trung vị, và độ trễ mà 95% số request nhanh hơn mức đó. |
