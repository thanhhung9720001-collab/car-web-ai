# Car Price ASM 2

Ứng dụng FastAPI quản lý xe, khách hàng và giao dịch; có xác thực tài khoản, khôi phục mật khẩu qua email, lọc kho xe, dashboard thống kê, biểu đồ và mô hình học máy dự đoán giá xe đã qua sử dụng. Xem thêm API tại `/docs`.

## Chạy tại máy

Yêu cầu Python 3.12 trở lên. Sao chép `.env.example` thành `.env`, cấu hình `JWT_SECRET_KEY` (và `DATABASE_URL` nếu dùng PostgreSQL), sau đó chạy:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```

Mặc định ứng dụng tạo cơ sở dữ liệu SQLite `car_predict.db`. Truy cập `http://127.0.0.1:8000/register` để tạo tài khoản. Cấu hình SMTP để gửi email đặt lại mật khẩu; cấu hình Gemini nếu dùng trợ lý AI trong dashboard.

## Deploy lên Render

1. Đưa mã nguồn lên GitHub, bảo đảm không commit `.env` hoặc thông tin xác thực.
2. Trong Render chọn **New → Blueprint**, kết nối repository và áp dụng `render.yaml`. Blueprint tạo web service Docker và PostgreSQL.
3. Điền `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` và `SMTP_FROM` trong Environment của web service. Để bật trợ lý AI, thêm `GEMINI_API_KEY` lấy từ Google AI Studio. `GEMINI_MODEL` đã được đặt mặc định là `gemini-3.8-flash`; chỉ đổi khi bạn muốn chọn model khác được Gemini API hỗ trợ.
4. Sau khi service có URL HTTPS, đặt `APP_BASE_URL` bằng URL đó (ví dụ `https://ten-ung-dung.onrender.com`) để liên kết đặt lại mật khẩu luôn trỏ tới website đã deploy.
5. Mở `/health`, đăng ký tài khoản, rồi kiểm tra các trang `/inventory`, `/dashboard`, `/ai` và quy trình quên mật khẩu.

`render.yaml` tạo dịch vụ PostgreSQL gói miễn phí nếu gói đó còn được cung cấp cho tài khoản/khu vực. Nếu Render báo không khả dụng, chọn gói PostgreSQL phù hợp trong dashboard và gắn connection string vào `DATABASE_URL`. Render free web service có thể ngủ khi không có truy cập; lần mở đầu tiên sau thời gian ngủ sẽ chậm.

## Deploy bằng Docker

```sh
docker build -t car-price-asm .
docker run --env-file .env -p 8000:8000 car-price-asm
```

Trên nền tảng hỗ trợ container, cung cấp cùng các biến môi trường như `.env.example`, đặt `DATABASE_URL` thành PostgreSQL bền vững và bật HTTPS. Đặt `COOKIE_SECURE=true` khi chạy sau HTTPS. File mô hình và chỉ số đánh giá nằm trong `model_AI/` và được đóng gói cùng ứng dụng.

## Các chức năng ASM 2

- Xem chi tiết xe, khách hàng và giao dịch; lọc kho theo thương hiệu, trạng thái, nhiên liệu, giá, năm và số ghế.
- Đăng ký, đăng nhập, đăng xuất; khôi phục mật khẩu bằng token hết hạn sau 15 phút qua email SMTP.
- Dashboard lọc thời gian, KPI doanh thu/lợi nhuận/tồn kho, biểu đồ theo ngày/tháng và trạng thái/tuổi kho.
- Dự đoán giá bằng pipeline học máy; trang AI hiển thị R², MAE, RMSE và lịch sử dự đoán. Dashboard có trợ lý Gemini.
- Triển khai container bằng Docker; Render Blueprint tham chiếu cấu hình PostgreSQL và health check.
