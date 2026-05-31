# Hướng dẫn cập nhật theo upstream CamouFlow

Source gốc của dự án:

```text
https://github.com/Tort1k558/Camouflow
```

Repo local hiện dùng branch `master`, upstream mặc định là `upstream/main`.

## 1. Kiểm tra remote

```bat
cd /d "D:\Github\2026.05.31 Camouflow-main"
git remote -v
git branch -a
```

Nếu URL upstream bị sai, sửa bằng:

```bat
git remote set-url upstream https://github.com/Tort1k558/Camouflow.git
```

## 2. Cập nhật code mới từ upstream

```bat
cd /d "D:\Github\2026.05.31 Camouflow-main"
git fetch upstream
git merge upstream/main
```

Nếu có conflict, Git sẽ báo file bị conflict. Mở từng file, giữ phần cần thiết, rồi chạy:

```bat
git add FILE_BI_CONFLICT
git commit
```

## 3. Khuyến nghị đổi branch local sang main

Nếu muốn tên branch local giống upstream:

```bat
cd /d "D:\Github\2026.05.31 Camouflow-main"
git branch -m master main
```

Sau đó vẫn update bằng:

```bat
git fetch upstream
git merge upstream/main
```

## 4. Cách giảm conflict

Các phần custom nên tách khỏi source gốc nhiều nhất có thể:

```text
run_quick.bat
config.ini
app/remote_api/
docs/remote-api.md
docs/upstream-update.md
CLAUDE.md
```

Hạn chế sửa sâu các file core như:

```text
app/core/browser_interface.py
app/services/scenario_engine.py
app/ui/qml_app.py
```

Nếu bắt buộc sửa file core, hãy ghi rõ lý do trong `CLAUDE.md` để lần merge sau dễ kiểm tra.

## 5. Kiểm tra thay đổi trước khi merge

Xem upstream thay đổi gì so với local:

```bat
git fetch upstream
git diff master..upstream/main --stat
```

Nếu đã đổi branch local sang `main`:

```bat
git diff main..upstream/main --stat
```