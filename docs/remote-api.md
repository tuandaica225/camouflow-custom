# Hướng dẫn Remote API CamouFlow

Remote API cho phép công cụ bên ngoài gọi HTTP để đọc danh sách profile, đọc danh sách scenario và yêu cầu chạy scenario từ xa.

## 1. Cấu hình

Mở file:

```text
D:\Github\2026.05.31 Camouflow-main\config.ini
```

Section liên quan:

```ini
[remote_api]
enabled = false
host = 127.0.0.1
port = 8765
api_key = ĐIỀN_API_KEY_CỦA_BẠN_VÀO_ĐÂY
```

Ý nghĩa:

- `enabled`: đổi thành `true` để bật API server.
- `host`: mặc định `127.0.0.1` chỉ cho máy local truy cập.
- `port`: cổng HTTP của API.
- `api_key`: token bảo vệ API. Hãy đổi placeholder trước khi mở API cho máy khác.

> Không nên dùng `0.0.0.0` nếu máy đang kết nối mạng công cộng hoặc chưa có firewall.

## 2. Chạy API server

Chạy từ thư mục project:

```bat
cd /d "D:\Github\2026.05.31 Camouflow-main"
python -m app.remote_api.server
```

Nếu dùng virtual environment:

```bat
cd /d "D:\Github\2026.05.31 Camouflow-main"
".venv\Scripts\python.exe" -m app.remote_api.server
```

## 3. Authentication

Nếu `api_key` trong `config.ini` khác placeholder, mọi endpoint trừ `/health` cần header:

```text
X-Api-Key: API_KEY_CỦA_BẠN
```

Ví dụ:

```bat
curl -H "X-Api-Key: API_KEY_CỦA_BẠN" http://127.0.0.1:8765/profiles
```

## 4. Endpoint

### `GET /health`

Kiểm tra server có chạy không.

```bat
curl http://127.0.0.1:8765/health
```

Response mẫu:

```json
{
  "ok": true,
  "service": "CamouFlow Remote API"
}
```

### `GET /profiles`

Lấy danh sách profile. Các trường nhạy cảm như password/token sẽ bị mask.

```bat
curl -H "X-Api-Key: API_KEY_CỦA_BẠN" http://127.0.0.1:8765/profiles
```

### `GET /scenarios`

Lấy danh sách scenario.

```bat
curl -H "X-Api-Key: API_KEY_CỦA_BẠN" http://127.0.0.1:8765/scenarios
```

### `POST /scenario/run`

Yêu cầu chạy một scenario cho một profile.

```bat
curl -X POST ^
  -H "Content-Type: application/json" ^
  -H "X-Api-Key: API_KEY_CỦA_BẠN" ^
  -d "{\"profile\":\"profile1\",\"scenario\":\"Demo scenario\",\"max_accounts\":1}" ^
  http://127.0.0.1:8765/scenario/run
```

Response `202 Accepted` nghĩa là request đã được nhận và scenario được chạy trong background.

## 5. Kết nối từ máy khác trong LAN

1. Đổi `host` trong `config.ini`:

```ini
host = 0.0.0.0
```

2. Đổi `api_key` thành chuỗi mạnh.
3. Mở firewall cho port `8765` nếu cần.
4. Từ máy khác gọi:

```bat
curl -H "X-Api-Key: API_KEY_CỦA_BẠN" http://IP_MAY_CHAY_CAMOUFLOW:8765/health
```

## 6. Lưu ý bảo mật

- Không mở API ra Internet nếu chưa có reverse proxy, HTTPS và firewall.
- Không commit API key thật lên Git.
- Không chia sẻ endpoint `/scenario/run` cho người không tin cậy vì endpoint này có thể mở browser và thao tác profile thật.