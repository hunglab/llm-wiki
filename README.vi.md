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
| `Study RAG.` | Bắt đầu học concept |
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

### 3. Học

Những prompt này là đủ. Chúng không phải lệnh CLI.

```text
Study RAG.
Study src-003.
Continue.
I don't understand.
Quiz me.
Save today's study notes.
```

Chủ đề hoặc concept bắt đầu học concept ở Pass 1: intuition và mental model. Source ID, đường dẫn source, hoặc tiêu đề đầy đủ của paper bắt đầu học paper và giữ phương pháp ba pass của paper. `Continue` tiếp tục bài đang học. `I don't understand` dạy lại điểm hiện tại. `Quiz me` kiểm tra unit đó sau khi prerequisite đã được dạy. Nếu một tên ngắn khớp cả concept và paper, agent nói phạm vi đã chọn.

Yêu cầu paper hoặc đường dẫn rõ vẫn dùng được:

```text
Study RAPTOR. Pass 1.
Study raw/papers/2401.18059-raptor.md in Vietnamese. Start with Pass 1.
```

Agent đọc index, trang source hoặc concept, và file raw. Đường dẫn tính từ root của vault. File chưa ingest có thể học mà không ingest. Tên chưa rõ thì hỏi ngắn, không đoán.

Không bắt buộc learner profile. Mặc định là concept-first, intuition trước formalism, độ dài vừa, mỗi lần một unit, và hai câu kiểm tra sau một unit. Copy [mẫu profile](templates/learner-profile.md) thành `learner-profile.md` trong vault riêng để đổi ngôn ngữ, độ sâu, ví dụ, diagram, cách kiểm tra, hoặc việc lưu ghi chú. Thứ tự ưu tiên là câu hiện tại, rồi session override, rồi file đó, rồi default.

`For this session, explain in English.` chỉ áp dụng trong buổi học và không sửa profile. `Update my learner profile` là thay đổi bền. Không đưa profile đã điền vào repo public này.

`Save today's study notes.` đề xuất ghi chú và đường dẫn trong `outputs/study/` nhưng chưa ghi file. `Save today's study notes for review.` là cùng yêu cầu. Review, rồi nhập `Accept study notes.` để lưu. Không tự động commit, push hay ingest.

Các pass, quy tắc giảng và trường profile nằm ở [Hướng dẫn học](RESEARCH_READING.vi.md).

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
