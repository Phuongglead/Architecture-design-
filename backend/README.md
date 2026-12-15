# AI Lecturer — Backend

FastAPI + SQLAlchemy 2.0, tổ chức theo mẫu phân tầng (xem `README.md` ở thư mục gốc
và Chương 4 của báo cáo).

```bash
uv sync
cp .env.example .env
uv run alembic upgrade head
uv run python -m app.seed
uv run uvicorn app.main:app --port 2623 --reload
uv run pytest --cov=app
```

## Quy ước

- **Router** (`app/api/routers`) chỉ khai báo đường dẫn, kiểm tra vai trò bằng `Depends`,
  rồi gọi đúng một thao tác của controller.
- **Controller** (`app/application/*_controller.py`) điều phối một ca sử dụng: nạp
  thực thể qua repository, gọi thao tác nghiệp vụ, phát sự kiện, `commit()`.
- **Thực thể** (`app/domain`) giữ quy tắc nghiệp vụ và máy trạng thái; không import
  FastAPI hay HTTP. Vi phạm quy tắc thì ném lỗi trong `app.core.errors`.
- **Hệ thống con** (`app/infrastructure`) chỉ được dùng qua giao diện; cài đặt cụ thể
  được chọn trong `app/bootstrap.py` theo `.env`.
- Thay đổi lược đồ: sửa thực thể, rồi
  `uv run alembic revision --autogenerate -m "..."` và kiểm tra bằng `uv run alembic check`.
