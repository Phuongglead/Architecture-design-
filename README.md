# AI Lecturer

Nền tảng bài giảng do giảng viên ảo trình bày. Giảng viên tải tài liệu môn học,
AI đề xuất bộ slide và lời giảng, giảng viên chỉnh sửa và duyệt. Sinh viên học với
giảng viên ảo **Lumen** (đọc bài bằng giọng nói của trình duyệt, phụ đề chạy theo),
hỏi trợ giảng AI có trích dẫn tài liệu, làm bài kiểm tra; giảng viên chấm phần tự
luận và theo dõi thống kê.

Bài tập lớn học phần **IT3120 – Phân tích và thiết kế hệ thống**. Báo cáo LaTeX
nằm ở [`docs/bao-cao`](docs/bao-cao) (tải cả thư mục lên Overleaf, biên dịch bằng
pdfLaTeX); mã nguồn các biểu đồ UML ở [`docs/uml`](docs/uml).

---

## Kiến trúc

Backend tổ chức theo **mẫu phân tầng**; mỗi gói trong biểu đồ thiết kế là một thư mục:

```
frontend/                 Presentation – Next.js (App Router, TypeScript)
backend/app/
  api/                    Boundary – router FastAPI mỏng + dependency
  application/            Control – một controller cho mỗi gói ca sử dụng, DTO,
                          EventBus (Observer), JobProcessor (Command)
  domain/                 Entity – thực thể có hành vi, máy trạng thái, sự kiện miền
  infrastructure/         Hệ thống con sau giao diện:
    persistence/            Repository + read model thống kê
    ai/                     ILLMService (Claude | Groq | Offline), IRetriever, ITextToSpeech
    storage/  parsing/      IFileStorage (Local | S3), IDocumentParser (PDF | Word | PowerPoint)
    messaging/  mail/       IJobQueue (InProcess | Sync | Redis) + worker, IMailService
  core/                   cấu hình, CSDL, bảo mật, phân cấp lỗi
  bootstrap.py            composition root: chọn cài đặt cụ thể theo cấu hình
```

| Gói ca sử dụng | Ca sử dụng | Controller |
|---|---|---|
| P1 Quản lý tài khoản | UC01–UC05 | `AccountController` |
| P2 Quản lý khóa học | UC06–UC09 | `CourseController` |
| P3 Biên soạn bài giảng | UC10–UC13 | `AuthoringController` + `JobProcessor` |
| P4 Kiểm tra – đánh giá | UC14–UC16 | `AssessmentController` |
| P5 Học tập | UC17–UC20 | `LearningController` |
| P6 Theo dõi – báo cáo | UC21–UC23 | `ReportingController`, `NotificationController` |

---

## Cài đặt và chạy

Yêu cầu: **Python 3.12** với [`uv`](https://docs.astral.sh/uv/), **Node.js 18+**.

**Backend** (cổng 2623):

```bash
cd backend
uv sync
cp .env.example .env              # AI_PROVIDER=offline chạy được không cần khóa API
uv run alembic upgrade head       # tạo / nâng cấp lược đồ CSDL
uv run python -m app.seed         # dữ liệu mẫu (xóa và tạo lại)
uv run uvicorn app.main:app --port 2623
uv run pytest --cov=app           # 87 ca kiểm thử
```

Tài liệu API: http://localhost:2623/docs

**Frontend** (cổng 3000):

```bash
cd frontend
npm ci
npm run dev                       # http://localhost:3000
```

**Worker tùy chọn** (khi đặt `BROKER_URL=redis://...`):

```bash
cd backend
uv run python -m app.infrastructure.messaging.worker
```

### Chọn dịch vụ AI (`backend/.env`)

| `AI_PROVIDER` | Cần thêm |
|---|---|
| `offline` (mặc định) | Không. Trả nội dung mẫu, đủ để chạy mọi luồng. |
| `groq` | `GROQ_API_KEY` |
| `claude` | `ANTHROPIC_API_KEY` (API Anthropic) hoặc `ANTHROPIC_BASE_URL` + `ANTHROPIC_AUTH_TOKEN` (proxy) |

Xem đầy đủ trong [`backend/.env.example`](backend/.env.example).

## Tài khoản demo (sau khi seed)

| Vai trò | Email | Mật khẩu |
|---|---|---|
| Giảng viên | `linh.pham@hust.edu.vn` | `Teach123` |
| Sinh viên | `an.nguyen@sis.hust.edu.vn` | `Learn123` |

Mã tham gia khóa học mẫu: **`SE204X`**. Dữ liệu mẫu có sẵn một khóa học nháp chưa
xuất bản được (minh họa UC09) và một bài làm đang chờ chấm (minh họa UC16). Với
`MAIL_BACKEND=console`, liên kết đặt lại mật khẩu được in ra log của backend.

## Kịch bản trình diễn

**Giảng viên**: mở khóa học → sắp xếp chương → mở một chương → tải PDF/DOCX/PPTX
→ *Generate with AI* (thanh tiến độ, thông báo khi xong) → sửa kịch bản (chương về
*pending*, khóa học đã xuất bản về *draft*) → *Approve* → *Add quiz* → *Publish* →
mục **Grading**: chấm câu tự luận, viết nhận xét.

**Sinh viên**: *My Courses* → *Join course* bằng mã → học (giọng đọc, phụ đề, tự
chuyển slide) → *Ask Lumen* (trích dẫn nguồn, câu trả lời hiện dần) → làm bài kiểm
tra (có câu nộp tệp) → xem trạng thái chờ chấm, rồi điểm và nhận xét.

## Tài liệu

- [`docs/bao-cao`](docs/bao-cao) – báo cáo LaTeX theo khung 7 chương của học phần.
- [`docs/uml`](docs/uml) – mã nguồn PlantUML của 42 biểu đồ; chạy `docs/uml/render.sh` để vẽ lại.
- [`docs/DESIGN.md`](docs/DESIGN.md) – hệ thống thiết kế giao diện "Paper & Ink".
- [`docs/references`](docs/references) – SRS, tài liệu luồng người dùng và SDD phiên bản đầu.
