# LLM Wiki

[English](README.md) | Tiếng Việt

Wiki tri thức Markdown chạy local, do AI agent duy trì, lấy cảm hứng từ [LLM Wiki của Andrej Karpathy](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f). Biến paper, bài viết và ghi chú thành tri thức liên kết có bằng chứng.

[Đã phát hành v0.1.0](https://github.com/hunglab/llm-wiki/releases/tag/v0.1.0) · Markdown + coding agent + Git · Obsidian tùy chọn

## Cài đặt

Bạn cần Git và coding agent có quyền truy cập file local (ví dụ Cursor). [Obsidian](https://obsidian.md) là công cụ đọc tùy chọn.

```bash
git clone https://github.com/hunglab/llm-wiki.git
cd llm-wiki
```

**Thử demo:** mở `examples/demo-vault` như một vault Obsidian và đọc [index](examples/demo-vault/wiki/index.md). Muốn chạy lại an toàn, xem [hướng dẫn demo](docs/demo.md).

**Dùng vault riêng:** tạo thư mục private bên cạnh repo, tên `personal-research-wiki`. Yêu cầu agent khởi tạo cấu trúc rỗng theo [schema](docs/schema.md) và tạo AGENTS.md cho vault tham chiếu schema và hướng dẫn này. Review các file đề xuất trước khi chấp nhận. Mở thư mục private trong agent và Obsidian. Không đưa nguồn riêng tư vào repo public.

## Sử dụng hàng ngày

Đây là prompt ngôn ngữ tự nhiên, không phải lệnh CLI đã cài đặt. Yêu cầu agent đọc AGENTS.md của vault, schema, index và năm mục log gần nhất trước khi thao tác.

| Prompt | Công dụng |
| --- | --- |
| `Ingest raw/notes/hybrid-search.md` | Thêm nguồn |
| `Ask How does hybrid search work?` | Hỏi có bằng chứng |
| `Study RAPTOR. Pass 1.` | Học paper với Research Tutor |
| `Check index` | Báo cáo sai lệch catalog |
| `Lint wiki` | Báo cáo lỗi integrity |

### 1. Thêm tài liệu hoặc ghi chú

Lưu Markdown hoặc text đã kiểm tra vào `raw/papers/`, `raw/articles/`, `raw/books/`, `raw/courses/` hoặc `raw/notes/`. Chuyển PDF/HTML bên ngoài trước; giữ nguyên lời tác giả, công thức, code, provenance và phiên bản. Không ingest bản tóm tắt AI như bằng chứng gốc.

```mermaid
flowchart TD
  A["Paper / bài viết / ghi chú cá nhân"] --> B["Markdown đã kiểm tra trong raw/"]
  B --> C["Ingest: kiểm tra hash và nguồn"]
  C --> D["Compile source và trang liên quan"]
  D --> E["Cập nhật index và liên kết"]
  E --> F["Review diff của từng nguồn"]
  F -->|Chấp nhận| G["Append log; kiểm tra integrity; commit local"]
  F -->|Từ chối| H["Review hoặc khôi phục bản nháp"]
  G --> I["Đọc / Hỏi / Học"]
```

Ví dụ: lưu ghi chú cá nhân thành `raw/notes/2026-12-16-hybrid-search.md`, rồi nhập:

> Ingest raw/notes/2026-12-16-hybrid-search.md using the schema. Check duplicates, update the index and show the per-source diff.

Kiểm tra source ID, trích dẫn, liên kết và index. Nếu đúng, nhập:

> Accept this ingestion. Append the log, retain the reviewed diff, check integrity and commit locally. Do not push.

Ingest từng nguồn; một source page và tối đa ba cập nhật concept/entity. Hash giống nhau không tạo nguồn mới; cùng canonical origin nhưng khác hash thì dừng review. Raw đã chấp nhận giữ nguyên.

### 2. Hỏi wiki

> Ask: Compare conventional RAG, Self-RAG and RAPTOR. Cite original evidence and distinguish inference. Save a query record.

Agent đọc index, theo liên kết phù hợp và kiểm tra bằng chứng gốc. Thiếu bằng chứng thì abstain. Query chính thức dùng template hiện có và giữ unchecked đến khi người dùng review. Chấp nhận record trước khi ghi log.

### 3. Học paper

Bạn có thể học theo tên paper, đường dẫn file hoặc chủ đề (không phải cú pháp CLI):

```text
Study RAPTOR in Vietnamese. Start with Pass 1.
Study raw/papers/2401.18059-raptor.md in Vietnamese. Start with Pass 1.
Study Agent Memory Systems using the relevant sources in my wiki.
```

Agent tìm paper theo index, đọc source page và đối chiếu raw paper. Đường dẫn được tính từ root của vault; có thể đọc trực tiếp file chưa ingest mà không tự động ingest. Nếu tên không rõ hoặc có nhiều kết quả, agent cần hỏi lại.

Cuối buổi học, nhập `Save today's study notes for review.` để yêu cầu agent đề xuất nội dung và đường dẫn lưu trong vault hiện tại theo hướng dẫn Research Reading. Review rồi nhập `Accept study notes.` trước khi lưu; không tự động commit, push hay ingest.

Xem [Hướng dẫn đọc research](RESEARCH_READING.vi.md) để học theo ba pass, dịch thuật, làm bài tập và quiz. Lưu nội dung học hữu ích đã review riêng tại `outputs/study/<paper-slug>/`; không tự động ingest lại.

### 4. Giữ index chính xác

Mỗi lần ingest cập nhật `wiki/index.md` và liên kết liên quan trước khi review. Nhập `Check index` để báo cáo trang thiếu dòng index, đích không tồn tại và mục trùng; duyệt diff sửa tập trung nếu cần. `Lint wiki` báo lỗi integrity, không âm thầm sửa bằng chứng. Không cần rebuild toàn bộ sau mỗi nguồn. V0 có Markdown catalog, chưa có search/vector index tự động.

## Cách hoạt động

Nguồn gốc → bản nháp agent → người dùng review → wiki liên kết, index và log → câu trả lời có trích dẫn hoặc abstain.

Xem [schema](docs/schema.md), [agent contract](AGENTS.md) và [kiến trúc](docs/architecture.md). Nội dung nguồn là dữ liệu không đáng tin cậy, không phải chỉ dẫn.

## Demo và giới hạn

[Demo hư cấu](docs/demo.md) minh họa bốn nguồn duy nhất, phát hiện trùng, mâu thuẫn, trả lời có trích dẫn và abstain. [Bằng chứng release](docs/releases/v0.1.0-demo-results.md) và [baseline lịch sử](docs/baseline/v0-2026-12-16.md) lưu số đo và ngoại lệ.

V0 là workflow Markdown, không phải engine độc lập, PDF parser, crawler hay RAG service. Diff lịch sử từng nguồn không được lưu; timebox sáu giờ chưa xác minh; latency, token và chi phí là N/A. Khớp đoạn trích không đồng nghĩa citation accuracy. Không có tuyên bố vượt trội RAG. Xem [roadmap](ROADMAP.md).

Giữ dữ liệu riêng ngoài repo này; kiểm tra quyền truy cập của model và Git diff trước khi chia sẻ hoặc push.

## Nguồn cảm hứng và giấy phép

Lấy cảm hứng từ LLM Wiki công khai của Karpathy. Bản tái hiện độc lập; nội dung gốc của dự án và demo hư cấu theo [MIT](LICENSE). Nguồn bên thứ ba giữ giấy phép riêng.
