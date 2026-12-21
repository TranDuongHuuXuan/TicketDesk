# Tuần 10 — Minh chứng

Chạy thật ngày 15/12/2026 trên máy local (Windows 11, Docker Desktop 29.9).

- Ảnh **09–12**: ảnh chụp màn hình cửa sổ **Windows PowerShell** thật, các lệnh hiện trong ảnh là lệnh đã chạy.
- Ảnh giao diện (02–05, 07–08): Playwright điều khiển Chrome.
- Ảnh 01, 06: log thật hiển thị lại (log build có lược bớt dòng).

Chạy lại được: kiểm tra CI trên Linux — [`scripts/ci-local.sh`](../../scripts/ci-local.sh); thao tác trên ứng dụng trong
Docker — [`scripts/kiem_tra_trong_docker.py`](scripts/kiem_tra_trong_docker.py).
Thư mục: [`minh-chung/`](minh-chung/).

## 1. Đối chiếu yêu cầu tuần 10 với kết quả

| Yêu cầu (theo giáo trình) | Kết quả | Minh chứng |
|---|---|---|
| **Thứ 2** — Image TicketDesk build được | Dockerfile 2 stage, user `app` (uid 1000), không có gcc, 520 MB; build lại khi đổi code 12,5 giây nhờ cache | [01 build + image](minh-chung/01-docker-build-image.png) · [Dockerfile](../../source/backend/Dockerfile) |
| **Thứ 3** — `docker compose up` chạy toàn hệ thống | web, worker, beat, db, redis, mailpit; lên trong 15 giây; healthcheck | [06 compose ps + healthz](minh-chung/06-compose-ps-healthz.png) · [docker-compose.yml](../../docker-compose.yml) |
| **Thứ 3** — Ứng dụng dùng được trong Docker | Gunicorn + WhiteNoise (CSS có mã băm, nén gzip) | [02 web](minh-chung/02-web-trong-docker.png) · [12 log thao tác](minh-chung/12-luong-ung-dung-trong-docker.png) |
| **Thứ 3** — Worker, beat trong container | Đổi trạng thái → worker gửi email; xuất Excel → worker ghi volume `media`, web cho tải | [03](minh-chung/03-doi-trang-thai-trong-docker.png) · [04 email](minh-chung/04-email-tu-worker-trong-docker.png) · [05 Excel](minh-chung/05-xuat-excel-trong-docker.png) · [10 log worker](minh-chung/10-worker-trong-docker.png) |
| **Thứ 4** — `.env.example`, secret | Đủ biến bắt buộc, giá trị giả; `.env` không vào git, không vào image | [.env.example](../../.env.example) · [.dockerignore](../../source/backend/.dockerignore) |
| **Thứ 4** — Mentor clone và chạy được | Bản sao chỉ gồm file sẽ commit (không `.env`, không venv) ở `D:\may-sach`, build không cache 56 giây, lên 13 giây, 37 migration, 5 ticket mẫu | [09 máy sạch](minh-chung/09-may-sach-mot-lenh.png) · [07 đăng nhập](minh-chung/07-may-sach-dang-nhap.png) · [08 danh sách](minh-chung/08-may-sach-danh-sach.png) |
| **Thứ 5** — CI chạy cho mỗi PR | Workflow lint → test (PostgreSQL) → compose → publish; đã chạy thử các bước trên Linux bằng `scripts/ci-local.sh` | [ci.yml](../../.github/workflows/ci.yml) · [11 chạy thử CI](minh-chung/11-ci-chay-thu-tren-linux.png) · ảnh trên GitHub: sau khi push ([hướng dẫn](04_HUONG_DAN_GITHUB.md#1-push-và-xem-ci-chạy)) |
| **Thứ 6** — Image có trên registry (GHCR) | Job `publish` đẩy `ghcr.io/…/ticketdesk` tag `sha-…`, `latest`, `0.10.0` | Sau khi merge vào `main` ([hướng dẫn](04_HUONG_DAN_GITHUB.md#3-merge-và-xem-image-trên-ghcr)) |
| **Thứ 6** — Bảo vệ nhánh `main` | Chủ repo bật trên GitHub | [hướng dẫn](04_HUONG_DAN_GITHUB.md#2-bảo-vệ-nhánh-main) |
| **Bài học** — Tag phiên bản, changelog | `CHANGELOG.md` 0.5 → 0.10; tag `v0.10.0` sau merge | [CHANGELOG.md](../../CHANGELOG.md) |
| **Bài tập 1** — Đóng gói bằng Docker Compose | Hoàn thành | [06](minh-chung/06-compose-ps-healthz.png) · [09](minh-chung/09-may-sach-mot-lenh.png) |
| **Bài tập 2** — CI lint + test cho mỗi PR | Đã viết và chạy thử trên Linux; chạy trên GitHub sau khi push | [11](minh-chung/11-ci-chay-thu-tren-linux.png) |
| **Bài tập 3** — Đẩy image lên GHCR | Đã cấu hình; image xuất hiện sau khi merge | [ci.yml — job publish](../../.github/workflows/ci.yml) |
| Chất lượng | 255 test đạt, coverage 95%, ruff / mypy sạch (cả trên Linux) | [11](minh-chung/11-ci-chay-thu-tren-linux.png) |
| **Câu hỏi kiểm tra** (6 câu) | Đã trả lời | [03_CAU_HOI_KIEM_TRA.md](03_CAU_HOI_KIEM_TRA.md) |

## 2. Build image

![Build image](minh-chung/01-docker-build-image.png)

## 3. Toàn hệ thống bằng một lệnh

![docker compose ps, healthz, WhiteNoise](minh-chung/06-compose-ps-healthz.png)
![Ứng dụng chạy trong Docker](minh-chung/02-web-trong-docker.png)

## 4. Worker và beat trong container

![Nhân viên đổi trạng thái](minh-chung/03-doi-trang-thai-trong-docker.png)
![Email do worker trong container gửi](minh-chung/04-email-tu-worker-trong-docker.png)
![Xuất Excel qua volume dùng chung](minh-chung/05-xuat-excel-trong-docker.png)
![Log worker](minh-chung/10-worker-trong-docker.png)
![Log thao tác](minh-chung/12-luong-ung-dung-trong-docker.png)

Ảnh 10 là log của lần chạy cuối (sau khi build lại image, container worker được tạo lại nên log cũ không còn). Ở lần
khởi động worker **đầu tiên** trong Docker, em thấy worker xử lý ngay 2 task gửi email của ticket #10011 — task tạo lúc
demo tuần 9 khi chưa có worker nào chạy — tức là task nằm chờ trong hàng đợi Redis chứ không mất (quan sát này không có
trong ảnh).

## 5. Máy sạch

![Máy sạch: một lệnh](minh-chung/09-may-sach-mot-lenh.png)
![Máy sạch: đăng nhập](minh-chung/07-may-sach-dang-nhap.png)
![Máy sạch: danh sách ticket mẫu](minh-chung/08-may-sach-danh-sach.png)

## 6. CI

![Các bước CI chạy thử trên Linux](minh-chung/11-ci-chay-thu-tren-linux.png)

Ảnh CI trên GitHub (PR checks, Actions, GHCR, bảo vệ nhánh): bổ sung vào `minh-chung/github/` theo
[04_HUONG_DAN_GITHUB.md](04_HUONG_DAN_GITHUB.md).
