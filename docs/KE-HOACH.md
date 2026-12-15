# Kế hoạch chỉnh sửa AI Lecturer cho môn IT3120 – Phân tích & thiết kế HTTT

> **Trạng thái:** kế hoạch ban đầu, đã thực hiện. Kết quả cuối cùng nằm trong mã nguồn và báo cáo [`docs/bao-cao`](bao-cao). Một số điểm đã điều chỉnh khi làm: refactor ở mức vừa (đủ cho 8 UC cốt lõi), báo cáo viết bằng LaTeX, biểu đồ vẽ bằng PlantUML; mục 7 (câu hỏi mở) còn chờ nhóm chốt số thành viên và hạn nộp.

Nguồn: guideline báo cáo BTL + slide `ooad_8.1m` (c00–c12, theo IBM DEV475 / RUP) + repo `ronanhansel/prj-swe`.

## 0. Môn học chấm gì → nguyên tắc chỉnh sửa

Môn đi theo quy trình RUP, **dẫn dắt bởi ca sử dụng**:

```
Mô hình UC + Glossary + Đặc tả bổ sung        (c04)
  → Kiến trúc: tầng, gói, cơ chế phân tích       (c06)
  → Phân tích UC: lớp Boundary/Control/Entity,   (c07)
    biểu đồ trình tự/giao tiếp, VOPC
  → Phần tử thiết kế: hệ thống con + interface   (c08, c10)
  → Thiết kế UC: trình tự với phần tử thiết kế   (c09)
  → Thiết kế lớp: thao tác, thuộc tính, quan hệ, (c11)
    kế thừa/đa hình, máy trạng thái
  → Thiết kế CSDL: ánh xạ lớp → bảng, kế thừa    (c12)
```

Hiện trạng repo: code chạy tốt nhưng **không có cấu trúc hướng đối tượng để vẽ ra được**:

- **Router béo.** Nghiệp vụ nằm thẳng trong router FastAPI, tức lớp Boundary đang làm việc của Control.
- **Entity rỗng.** `models.py` chỉ có cột, không có method. Trạng thái là chuỗi, không có ràng buộc chuyển trạng thái.
- **Rẽ nhánh `if type == "mc"` thay cho đa hình.** Chấm bài, trích xuất tài liệu và chọn LLM provider đều làm kiểu này.
- **`services.py` và `jobs.py` là hàm thủ tục.**
- **Có use case bỏ dở.** Câu trả lời tự luận/nộp file luôn `pending_review` nhưng không có chức năng chấm. Chưa có quên mật khẩu (FR-06) và tự đăng xuất (FR-08).
- **SDD mô tả kiến trúc không có trong code** (microservices, Qdrant, MinIO, WebSocket, video avatar).

**Nguyên tắc:**

1. **Thiết kế = code.** Mỗi lớp trong biểu đồ có file/lớp tương ứng và ngược lại. Kiến trúc "production" chỉ xuất hiện ở mục *phương án thay thế* và *hướng phát triển*.
2. **Truy vết được.** Ma trận FR → UC → lớp Control → kịch bản test.
3. **Mỗi pattern nêu trong báo cáo phải có thật trong code**, không kể tên suông.

---

## 1. Mô hình ca sử dụng (Chương 3)

**Tác nhân**
- Người dùng (trừu tượng), khái quát hóa cho Giảng viên và Sinh viên.
- Khách: người chưa đăng nhập.
- Tác nhân hệ thống ngoài: Dịch vụ LLM, Dịch vụ Email (mới, phục vụ UC04).

**Biểu đồ gói và UC** (★ = UC cốt lõi, phân tích và thiết kế đầy đủ ở Chương 4; MỚI = phải code thêm)

| Gói | UC | Tác nhân | Ghi chú |
|---|---|---|---|
| P1 Tài khoản | UC01 Đăng ký · UC02 Đăng nhập ★ · UC03 Đăng xuất · **UC04 Quên/đặt lại mật khẩu (MỚI)** · UC05 Cập nhật hồ sơ | Khách, Người dùng, Email | UC03 gồm cả tự đăng xuất khi không hoạt động (FR-08, MỚI) |
| P2 Khóa học | UC06 Tạo khóa học · UC07 Quản lý chương (thêm/sửa/xóa/**sắp xếp**) · UC08 Cấu hình giảng viên ảo · UC09 Xuất bản khóa học ★ | Giảng viên | UC09 kèm máy trạng thái Course |
| P3 Biên soạn | UC10 Tải lên tài liệu ★ (include: trích xuất + lập chỉ mục) · UC11 Sinh bài giảng bằng AI ★ · UC12 Sửa kịch bản slide · UC13 Duyệt bài giảng | Giảng viên, LLM | UC11 bất đồng bộ (Job) |
| P4 Kiểm tra | UC14 Soạn bài kiểm tra · UC15 Làm bài kiểm tra ★ · **UC16 Chấm câu tự luận/nộp file (MỚI)** | GV, SV | UC15 là chỗ đa hình đẹp nhất |
| P5 Học tập | UC17 Tham gia khóa học bằng mã · UC18 Học bài giảng ★ · UC19 Hỏi đáp AI ★ (extend UC18) · UC20 Xem bảng điều khiển học tập | SV, LLM | |
| P6 Theo dõi | UC21 Xem thống kê khóa học · UC22 Xuất báo cáo CSV (extend UC21) · UC23 Xem thông báo | GV, Người dùng | |

**Đưa ra khỏi phạm vi** (sửa lại SRS cho khớp, ghi vào "hướng phát triển"):
- Sinh video avatar (FR-32/38 phần video).
- Kéo thả ghép kịch bản (FR-28).
- Avatar riêng cho từng chương (FR-37).
- Đặt lại mật khẩu qua link email thật: dùng `ConsoleMailService` in link ra log, coi là bản cài đặt của interface `IMailService`.

**Tài liệu Chương 3:**
- Biểu đồ gói, biểu đồ UC tổng quan, và 6 biểu đồ UC chi tiết theo gói.
- Đặc tả cho **cả 23 UC** theo mẫu: mã, tên, tác nhân, mô tả, tiền/hậu điều kiện, luồng chính, luồng thay thế/ngoại lệ, dữ liệu vào/ra.
- Biểu đồ hoạt động cho các UC dài: UC11, UC15, UC18.
- Glossary (Bảng chú giải): khóa học, chương, slide, kịch bản, mã tham gia, chunk, job…
- Đặc tả bổ sung (NFR): chỉ giữ những gì đo hoặc kiểm chứng được trên bản build thật.

---

## 2. Kiến trúc mục tiêu (Chương 4.1)

**Mẫu kiến trúc phân tầng** (slide c06), ánh xạ thẳng vào thư mục:

```
<<layer>> Presentation   frontend/ (Next.js)         Boundary – UI: trang, component
<<layer>> Application    backend/app/api/            Boundary – REST: router mỏng
                         backend/app/application/    Control: 1 controller / gói UC
<<layer>> Domain         backend/app/domain/         Entity có hành vi + enum trạng thái
<<layer>> Infrastructure backend/app/infrastructure/ Hệ thống con sau interface:
                           persistence/  (Session, Repository)
                           ai/           (ILLMService, IRetriever, prompts)
                           storage/      (IFileStorage)
                           parsing/      (IDocumentParser)
                           messaging/    (IJobQueue, worker)
                           mail/         (IMailService)          ← MỚI
                           notification/ (Observer)
            backend/app/core/            config, security (JWT/RBAC), deps
```

Quy tắc phụ thuộc: chỉ đi xuống. Domain không import FastAPI hay httpx. Không có phụ thuộc vòng giữa các gói (slide c06 có yêu cầu này).

**Kiến trúc triển khai (deployment diagram):**
- Trình duyệt (Next.js SPA + Web Speech API).
- Node server (Next.js).
- Uvicorn (FastAPI) + worker (tùy chọn).
- SQLite hoặc PostgreSQL.
- Thư mục `uploads/` hoặc S3.
- LLM API bên ngoài.

Nên có `docker-compose.yml` để biểu đồ triển khai có thật.

**Cơ chế kiến trúc** (analysis → design → implementation mechanism, slide c06/c09):

| Cơ chế phân tích | Thiết kế | Cài đặt |
|---|---|---|
| Persistency | Repository + Unit of Work | SQLAlchemy 2.0 + Alembic |
| Security | Token + RBAC guard | JWT HS256, bcrypt, `require_teacher/require_student` |
| Xử lý bất đồng bộ | Job queue + worker | `IJobQueue` ← InProcess / Redis |
| Giao tiếp hệ thống ngoài | Adapter | `ILLMService` ← Claude / Groq / Offline |
| Lưu trữ file | Adapter | `IFileStorage` ← Local / S3 |
| Thông báo | Observer (event) | `JobCompleted` → `NotificationService` |

---

## 3. Phân tích và thiết kế UC (Chương 4.2, 4.3)

**Phân tích** (c07): mỗi UC ★ có:
1. Lớp phân tích B/C/E. Ví dụ UC15: `QuizForm` (B), `TakeQuizControl` (C), `Quiz`, `Question`, `QuizAttempt`, `Enrollment` (E).
2. Biểu đồ trình tự hoặc giao tiếp cho luồng chính.
3. VOPC (biểu đồ lớp tham gia).

**Thiết kế** (c08–c11):
1. Bảng ánh xạ lớp phân tích → phần tử thiết kế. Có trong slide c08.
2. Trình tự mức thiết kế: router → controller → repository/domain → subsystem interface.
3. Biểu đồ lớp thiết kế có thuộc tính/thao tác đầy đủ kiểu dữ liệu.
4. Máy trạng thái cho lớp có vòng đời.

**Kỹ thuật/mẫu thiết kế cho mục 4.2.** Tất cả phải được code thật:

| Mẫu | Ở đâu | Phục vụ chương |
|---|---|---|
| **Kế thừa + đa hình (Template Method)** | `Question` trừu tượng ← `MultipleChoiceQuestion`, `EssayQuestion`, `FileUploadQuestion`, mỗi lớp có `grade(answer)` | c11 Generalization, c12 ánh xạ kế thừa (single-table, `polymorphic_on=type`) |
| **Strategy + Factory** | `ILLMService`, `LLMServiceFactory.create(settings)` | c08 interface/subsystem |
| **Factory Method** | `DocumentParserFactory.for_type("pdf")` → `PdfParser`/`DocxParser`/`PptxParser` | c11 |
| **Adapter** | `IFileStorage`, `IJobQueue`, `IMailService` | c09/c10 subsystem có thể thay thế |
| **State** | `Course.publish()`, `Chapter.approve()/mark_edited()`, `Job.start()/complete()/fail()`; chuyển sai trạng thái thì ném `InvalidTransition` | c11 Define States |
| **Observer** | Sự kiện `LectureGenerated`, `AttemptGraded` → `NotificationService` | c06 (slide có Observer) |
| **Repository / DAO** | `CourseRepository`, `QuizRepository`, … | c06 persistency, c12 |
| **DTO** | Pydantic schemas tại tầng API | 4.2 "mẫu cho webservice" |
| **Dependency Injection** | `Depends()` gắn controller và repo | 4.2 |
| **Mẫu giao diện** | Guard (HOC), AppShell layout, custom hooks (`useAuth`) | 4.2 "mẫu cho lớp giao diện" |

**Máy trạng thái phải vẽ:**
- **Course:** Draft → Published. Sửa nội dung khi đã Published thì quay về Draft (quyết định khi viết đặc tả).
- **Chapter (kịch bản):** Pending → Processing → Pending(chờ duyệt) → Approved. Sửa kịch bản khi đã Approved thì về Pending.
- **Job:** Queued → Processing → Done | Failed, có retry.
- **QuizAttempt (MỚI):** Submitted → PendingReview → Graded.

**Thiết kế CSDL** (c12):
- Biểu đồ ER/mô hình quan hệ từ các entity.
- Bảng ánh xạ lớp → bảng.
- Lớp liên kết: `Enrollment` (SV–Khóa học), `StudentProgress`, `QuizAttempt`.
- Ánh xạ kế thừa của `Question`.
- Khóa, chỉ mục, ràng buộc. Có thể đổi chuỗi trạng thái thành `CHECK`/Enum.
- Migration Alembic khớp mô hình.

---

## 4. Việc phải làm trong code

### 4.1 Tái cấu trúc backend (không đổi API để frontend chạy nguyên)
Làm theo từng gói UC. Sau mỗi bước, `pytest` phải xanh.

1. Tạo khung thư mục `api/ application/ domain/ infrastructure/ core/`.
2. **Domain:** chuyển `models.py` thành `domain/`, thêm method nghiệp vụ và state transition. Tách `Question` thành phân cấp kế thừa.
3. **Application:** mỗi gói có một controller.
   - `AccountController`: UC01–05
   - `CourseController`: UC06–09
   - `AuthoringController`: UC10–13
   - `AssessmentController`: UC14–16
   - `LearningController`: UC17–20
   - `ReportingController`: UC21–23

   Code từ router, `services.py` và `jobs.py` chuyển vào đây. Router chỉ còn parse → gọi controller → trả DTO.
4. **Infrastructure:** đổi `llm_client.py` (hàm) thành các lớp provider sau `ILLMService`. Gom `extract_text` thành `IDocumentParser`. Tạo Repository. Giữ `storage.py` và `broker.py` (đã có Protocol, chỉ đổi chỗ).
5. **Notification:** dùng Observer thay cho việc tạo `Notification` trực tiếp trong `jobs.py`.

### 4.2 Tính năng thêm hoặc sửa
| Việc | Backend | Frontend |
|---|---|---|
| UC04 Quên/đặt lại mật khẩu | `POST /auth/forgot`, `POST /auth/reset` (token 1 lần, hết hạn 15 phút), `IMailService` | Trang `/forgot-password`, `/reset-password` |
| FR-08 Tự đăng xuất | Rút ngắn hạn token (vd. 2h) | Idle timer 30 phút → logout + toast |
| UC16 Chấm bài tự luận | `GET /quizzes/{id}/attempts?pending`, `POST /attempts/{id}/grade`, tính lại điểm, thông báo SV | Trang chấm bài cho GV, SV xem kết quả đã chấm |
| UC15 nộp file thật | Lưu file qua `IFileStorage` (hiện chỉ "record") | Upload thật |
| UC07 sắp xếp chương | API đã có `order_index` | Nút lên/xuống |
| Chạy không cần proxy | Mặc định provider = `offline` nếu không có key, kèm `.env.example` | – |

### 4.3 Dọn repo trước khi đẩy lên repo mới
- **Xóa:** `HANDOFF.md`, `.antigravitycli/`, `_resources/app/*` (mockup), `gen_voice_samples.py` (nếu không dùng).
- **Chuyển SRS/User Flow gốc** vào `docs/references/`. Viết lại `SDD-COVERAGE.md` thành ma trận truy vết.
- **README tiếng Việt:** cài đặt, chạy, tài khoản demo, chế độ offline.
- **Git:** repo mới khởi đầu từ lịch sử sạch hoặc giữ lịch sử cũ (xem câu hỏi mở). Commit theo từng thành viên để thể hiện đóng góp.

### 4.4 Kiểm thử (Chương 6)
- **Unit test domain:** chuyển trạng thái hợp lệ/không hợp lệ, `grade()` của từng loại câu hỏi.
- **Test controller/API:** mỗi UC ★ có ≥1 luồng chính + ≥1 luồng ngoại lệ.
- **E2E 2 luồng chính** (GV soạn → SV học → GV xem thống kê) bằng Playwright, hoặc kịch bản thủ công có ảnh chụp.
- **Bảng kịch bản thử nghiệm** cho báo cáo: Mã | UC | Bước | Dữ liệu vào | Kết quả mong đợi | Kết quả thực tế.

---

## 5. Báo cáo: chương ↔ nguồn

| Chương guideline | Nội dung | Nguồn/công việc |
|---|---|---|
| 1 Đặt vấn đề | Bối cảnh, yêu cầu sơ bộ, giải pháp | Viết lại từ SRS §1–2 |
| 2 Nghiệp vụ (optional, nên làm) | Biểu đồ UC nghiệp vụ, hoạt động quy trình dạy–học, thực thể nghiệp vụ | User Flow doc |
| 3 Yêu cầu | Mục 1 ở trên | Mới |
| 4.1 Kiến trúc | Mục 2 ở trên | Mới, vẽ theo code |
| 4.2 Kỹ thuật thiết kế | Bảng mẫu thiết kế + cơ chế | Mới |
| 4.3 Thiết kế UC | 8 UC ★: lớp + trình tự (+ trạng thái) | Mới |
| (4.4) Thiết kế CSDL | ERD + ánh xạ | Từ `domain/` + Alembic |
| 5 Thực hiện | Cấu trúc mã ↔ gói, môi trường, docker-compose | Từ repo |
| 6 Thử nghiệm | Bảng kịch bản + kết quả pytest/E2E + đánh giá | Mới |
| 7 Kết luận | Đạt được, hạn chế, hướng phát triển (kiến trúc microservices cũ) | SDD cũ → phương án thay thế |

**Công cụ UML:** PlantUML (`docs/uml/*.puml`), lưu cùng repo, diff được, render ra PNG cho báo cáo. Nếu GV yêu cầu StarUML (slide c01 nhắc tới) thì vẽ lại từ đó.

---

## 6. Lộ trình

| Giai đoạn | Việc | Đầu ra |
|---|---|---|
| G0 Khởi tạo | Clone về `E:\`, tạo repo mới, dọn repo (4.3), chạy được ở chế độ offline | Repo mới chạy được |
| G1 Yêu cầu | Danh sách UC, biểu đồ gói/UC, đặc tả 23 UC, glossary, NFR | Chương 3 |
| G2 Phân tích + kiến trúc | B/C/E, trình tự, VOPC cho UC ★; biểu đồ tầng/gói; cơ chế | Khung Chương 4 |
| G3 Refactor | 4.1 theo từng gói (song song theo người), test xanh | Code khớp thiết kế |
| G4 Tính năng mới | 4.2 | UC04, UC16, FR-08… |
| G5 Thiết kế chi tiết + CSDL | Lớp thiết kế, máy trạng thái, ERD vẽ từ code đã refactor | Chương 4 hoàn chỉnh |
| G6 Test + báo cáo | 4.4, Chương 5–7 | Báo cáo + demo |

Thứ tự G1 → G2 trước G3 là cố ý: thiết kế dẫn dắt code (đúng tinh thần môn). G5 vẽ lại từ code để bảo đảm khớp 100%.

---

## 7. Câu hỏi cần chốt
1. Nhóm mấy người? Đề xuất chia theo gói: P1+P6, P2+P3, P4, P5, mỗi người sở hữu UC, code và biểu đồ của gói đó.
2. Hạn nộp? Quyết định có làm E2E/docker-compose hay không.
3. Repo mới giữ lịch sử commit cũ hay bắt đầu sạch?
4. GV có bắt buộc công cụ UML (StarUML/Visual Paradigm) không?
5. Mức refactor: **đầy đủ** như mục 4.1 (khuyến nghị) hay **nhẹ** (chỉ tách controller + đa hình cho 8 UC ★)?
