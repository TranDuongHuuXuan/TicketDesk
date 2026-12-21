# Tuần 10 — Việc cần làm trên GitHub

Các bước này cần quyền của chủ repo trên GitHub nên thực tập sinh tự làm. Sau mỗi bước, chụp màn hình lưu vào
`docs/week-10/minh-chung/github/` để bổ sung minh chứng.

## 1. Push và xem CI chạy

```powershell
git push -u origin feature/week-10
```

Mở **Pull request** `feature/week-10` → `main`. Ở cuối PR sẽ thấy các check `CI / lint`, `CI / test`,
`CI / compose` chạy (khoảng 3–5 phút).

- Xem chi tiết: tab **Actions** → workflow **CI** → lần chạy mới nhất.
- Chụp: danh sách check xanh trong PR → `github/01-pr-checks.png`; trang chi tiết lần chạy →
  `github/02-actions-run.png`.
- Nếu đỏ: bấm vào job lỗi để xem log; job `compose` khi lỗi tự in `docker compose logs`.

## 2. Bảo vệ nhánh `main`

**Settings → Branches → Add branch ruleset** (hoặc *Add classic branch protection rule*), nhánh `main`:

- [x] Require a pull request before merging
- [x] Require status checks to pass → chọn `lint`, `test`, `compose`
- [x] Block force pushes
- [ ] (tuỳ chọn) Require approvals: 1 — nếu mentor review

Chụp màn hình cấu hình → `github/03-bao-ve-main.png`. Thử push thẳng lên `main` sẽ bị từ chối.

## 3. Merge và xem image trên GHCR

Merge PR khi CI xanh. Workflow chạy lại trên `main`, lần này có thêm job `publish`:

- Image ở trang repo → mục **Packages** (cột phải) → `ticketdesk`, hoặc
  `https://github.com/TranDuongHuuXuan?tab=packages`.
- Mặc định package là **private**. Muốn ai cũng `docker pull` được: trang package → *Package settings* →
  *Change visibility* → Public.
- Chụp trang package (thấy tag `latest`, `sha-…`) → `github/04-ghcr-package.png`.

Thử trên máy:

```powershell
docker pull ghcr.io/tranduonghuuxuan/ticketdesk:latest
```

(tên image trên GHCR luôn viết thường).

## 4. Gắn tag phiên bản

```powershell
git checkout main
git pull
git tag -a v0.10.0 -m "Tuần 10: Docker và CI/CD"
git push origin v0.10.0
```

CI chạy cho tag và đẩy thêm image `0.10.0`, `0.10`. Có thể tạo **Release** trên GitHub từ tag này, dán phần
`[0.10.0]` của `CHANGELOG.md` làm nội dung. Chụp → `github/05-release.png`.

## 5. Mentor thử trên máy sạch

```bash
git clone https://github.com/TranDuongHuuXuan/TicketDesk.git
cd TicketDesk
docker compose up -d --build
# mở http://localhost:8000 — manager / Demo@12345
```

Yêu cầu: Docker Desktop (Windows / macOS) hoặc Docker Engine + Compose v2 (Linux); cổng 8000, 5433, 6379, 1025,
8025 còn trống.
