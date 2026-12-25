# Đưa lên GitHub và phát hành bản cập nhật

## Lần đầu
1. Tạo tài khoản ở github.com, cài GitHub Desktop (desktop.github.com) và đăng nhập.
2. Mở `app/version.py`, sửa `REPO = "ten-github-cua-anh/B-Roll-Studio"`.
3. GitHub Desktop: File > Add local repository > chọn thư mục `B-Roll-Studio` > bấm "create a repository".
4. Trong hộp tạo: để License và Git ignore là None (đã có sẵn) > Create repository.
5. Bấm "Publish repository", tên `B-Roll-Studio`, BỎ TÍCH "Keep this code private" > Publish.
6. Trên web, tab Actions: chờ test Windows và macOS chạy xong (dấu xanh).

## Phát hành bản mới
1. Sửa `VERSION` trong `app/version.py` (ví dụ 0.4.1).
2. GitHub Desktop: gõ mô tả ở ô Summary > Commit to main > Push origin.
3. Trên web: Releases > Draft a new release > Choose a tag: `v0.4.1` (khớp VERSION) > Publish release.

## Cập nhật trong app
Bấm "Kiểm tra cập nhật" > Yes > đóng và mở lại bằng file run_windows.bat / run_mac.command
(để cài thêm thư viện mới nếu có).
Chức năng này dành cho bản tải zip. Thư mục đã nối với git thì dùng Pull trong GitHub Desktop.
