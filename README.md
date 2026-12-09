# Telegram bot tra cứu dự án 5G

Bot tra cứu dữ liệu trong `NAN_5G-P2_QuyHoachVatLy.csv`. Trong group đã cấu hình,
người dùng gửi `/tt <Sitename hoặc Sitecode>`, chọn kết quả inline để xem các cột
từ `Sitename` đến hết hàng. Tìm kiếm không phân biệt chữ hoa/chữ thường và hỗ trợ
một phần tên/mã.

## Cấu hình

1. Tạo bot qua `@BotFather` và lấy token.
2. Sửa `config.env`:

   ```env
   BOT_TOKEN=token_cua_bot
   GROUP_ID=-1001234567890
   ```

   Lấy group ID bằng một bot quản trị Telegram hoặc công cụ quản lý group. Hãy
   bảo vệ token, không gửi token vào group/chat và không đưa `config.env` lên Git.
3. Mời bot vào group. Nếu privacy mode đang bật, dùng lệnh có tên bot, ví dụ
   `/tt@TenBot NA_HNN_HUNG`; hoặc tắt privacy mode qua `@BotFather` để dùng
   trực tiếp `/tt NA_HNN_HUNG` trong group.

## Chạy trên Windows

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python telegram_project_bot.py
```

## Triển khai lên Ubuntu

Chép/checkout toàn bộ dự án vào thư mục cố định trên server (không cần chép
source sang thư mục khác), tạo `config.env` tại đó rồi chạy:

```bash
chmod +x deploy_ubuntu.sh
./deploy_ubuntu.sh
```

Script tạo môi trường ảo `.venv` ngay trong thư mục dự án, cài dependency và
đăng ký dịch vụ `telegram-project-bot` chạy từ chính thư mục này. Cần có Python
3, module `venv`, `systemd` và quyền `sudo`. Script sẽ giới hạn quyền đọc
`config.env` cho user hiện tại.

Các lệnh quản lý:

```bash
./deploy_ubuntu.sh status
./deploy_ubuntu.sh logs
./deploy_ubuntu.sh restart
./deploy_ubuntu.sh stop
```

Bot ghi lỗi update ra journal; dịch vụ tự khởi động lại nếu tiến trình thoát bất
thường. Các nút phân trang hoạt động trong phiên chạy hiện tại; nếu bot khởi
động lại, hãy chạy lại `/tt`.
# ThongTinDuAn
