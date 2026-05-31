# CLAUDE.md

## Trạng thái hiện tại

- Project là ứng dụng desktop CamouFlow dùng Python + PyQt6/QML.
- Source gốc: `https://github.com/Tort1k558/Camouflow`.
- Local repository đã gắn remote `upstream` trỏ về source gốc.
- Đã bổ sung kế hoạch custom theo hướng tách riêng để dễ merge upstream.

## Quyết định kỹ thuật

- Remote API dùng standard library (`http.server`) để không thêm dependency mới.
- API mặc định tắt trong `config.ini` và chỉ bind `127.0.0.1` để an toàn.
- Khi mở API cho máy khác, phải đổi `api_key` khỏi placeholder và cân nhắc firewall.
- Custom code đặt trong `app/remote_api/` để hạn chế conflict khi merge upstream.
- File BAT mở nhanh đặt riêng tại `run_quick.bat`, không sửa `build.bat`.

## Quy tắc cập nhật upstream

- Cập nhật bằng `git fetch upstream` rồi `git merge upstream/main`.
- Giữ custom code càng tách biệt càng tốt.
- Nếu sửa file core, ghi lý do và phạm vi ảnh hưởng vào file này.

## Bước tiếp theo

- Nếu cần nhiều endpoint hơn, ưu tiên thêm trong `app/remote_api/server.py` thay vì sửa GUI bridge.
- Nếu cần điều khiển profile đang mở trong GUI, cần thiết kế cơ chế IPC riêng để tránh coupling trực tiếp với QML bridge.