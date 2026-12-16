# Phương pháp đọc research ba lượt với AI

[English](RESEARCH_READING.md) | Tiếng Việt · [Quay lại hướng dẫn](README.vi.md#sử-dụng-hàng-ngày)

Điều chỉnh từ [How to Read a Paper](https://cs.uwaterloo.ca/~brecht/courses/Perf-Eval-Shared/readings/keshav-paper-reading.pdf) của S. Keshav cho AI Engineering thực chiến. Dùng AI như gia sư, không thay thế việc đọc và kiểm tra bằng chứng.

## Bắt đầu

```text
Study RAPTOR in Vietnamese. Start with Pass 1.
```

Nói cho gia sư biết kiến thức nền và mục tiêu. Yêu cầu đọc source page và raw paper, trích locator, phân biệt tuyên bố tác giả với suy luận và nói rõ khi thiếu bằng chứng. Giải thích bằng ngôn ngữ yêu cầu, giữ thuật ngữ kỹ thuật tiếng Anh.

```mermaid
flowchart TD
 A["Pass 1: Hiểu ý tưởng"] --> B{"Liên quan mục tiêu?"}
 B -->|Không| C["Dừng hoặc đánh dấu"]
 B -->|Có| D["Pass 2: Hiểu cơ chế"]
 D --> E{"Đáng triển khai?"}
 E -->|Có| F["Pass 3: Implement và phản biện"]
 E -->|Không| G["Ôn lại và lưu ghi chú hữu ích"]
 F --> G
```

## Pass 1 — Hiểu ý tưởng (10–15 phút)

Đọc tiêu đề, abstract, introduction, hình và conclusion. Yêu cầu tổng quan 3–5 câu, vấn đề, kiến thức nền, đóng góp chính, giới hạn và mức liên quan. Tự giải thích lại bằng lời của mình trước khi tiếp tục.

## Pass 2 — Hiểu cơ chế (30–60 phút)

Đọc phương pháp và kết quả. Yêu cầu kiến trúc, data flow, input/output, pseudocode, ví dụ cụ thể, công thức và ý nghĩa biến, baseline, metric và giới hạn. Phân biệt kết quả tác giả báo cáo với lời giảng. Đối chiếu đoạn khó với bản gốc.

Ví dụ: liên hệ context có giới hạn và external memory của MemGPT với RAM và persistent storage. Đây là phép so sánh, không phải kiến trúc chính xác hay bằng chứng tương đương.

```text
Study RAPTOR. Pass 2. Explain tree construction with a small example.
Translate Algorithm 1 and explain each variable.
```

## Pass 3 — Implement và phản biện (2–4 giờ hoặc hơn)

Tái dựng phương pháp, xác định giả định, implement experiment Python tối giản trong project code, kiểm thử với baseline và tìm failure cases. Yêu cầu gợi ý trước khi xem lời giải hoàn chỉnh. Ghi số đo thật, không bịa kết quả. Chỉ đầu tư thời gian này cho paper liên quan.

## Research Tutor

Mỗi pass chỉ yêu cầu phần cần thiết: vấn đề, kiến thức nền, ý tưởng, kiến trúc, thuật toán, toán học, bằng chứng, ứng dụng, bài tập và quiz. Yêu cầu gia sư kiểm tra trước khi tiết lộ đáp án. Dịch đoạn khó thay vì tự động dịch toàn bộ paper.

Ví dụ buổi học hai giờ: 15 phút tổng quan, 30 phút cơ chế, 15 phút dịch, 45 phút experiment, 15 phút ôn và ghi chú.

## Lưu và đọc lại

Nội dung học tùy chọn nằm ngoài raw evidence và compiled wiki:

```text
outputs/study/2401.18059-raptor/
  overview.vi.md
  deep-dive.vi.md
  translation.vi.md
  exercises.md
  my-notes.md
```

Chỉ tạo file cần thiết. Ghi source ID, phiên bản, raw locator, ngôn ngữ, trạng thái review và ngày. Phân biệt bản dịch, lời giảng AI, suy luận và ghi chú cá nhân. Tôn trọng bản quyền và bảo mật. Không ghi đè raw paper hoặc coi bản dịch là bằng chứng độc lập. Không tự động ingest study outputs; chỉ promote tổng hợp đã kiểm chứng khi được duyệt theo schema.

```text
Quiz me, then propose study notes for review. Do not modify the wiki.
```

### Lưu ghi chú có review

Dùng [template chuẩn](templates/study-note.md) cho mỗi file cần lưu. Trong cùng session học, nhập:

```text
Save today's study notes for review.
```

Agent xác định vault đang học, paper hoặc chủ đề, nguồn và pass đã học; chỉ tổng hợp nội dung hữu ích thực sự có trong session. Đề xuất nội dung, đường dẫn và diff, chưa ghi file. Dùng stem của raw paper làm thư mục; với nhiều nguồn dùng slug chủ đề rõ ràng và liệt kê từng nguồn. Kiểm tra file hiện có, bỏ qua nội dung trùng và đề xuất cập nhật có review thay vì ghi đè. Nếu thiếu context, nguồn hoặc vault không rõ, hỏi lại; không bịa metadata.

Sau khi review, nhập:

```text
Accept study notes.
```

Chỉ ghi đúng đề xuất đã duyệt vào outputs/study/ của vault đang học, đặt review_status: reviewed. Nếu đề xuất mất context hoặc file đích đã thay đổi, yêu cầu review lại. Kiểm tra file đã lưu và báo đường dẫn. Reviewed chỉ có nghĩa người dùng đã duyệt ghi chú, không phải bằng chứng đã xác minh độc lập. Không thay đổi raw, wiki, index hoặc log; không tự động ingest, commit hay push.

Research Tutor là quy ước prompt, không phải service riêng. [Quay lại hướng dẫn](README.vi.md#sử-dụng-hàng-ngày).
