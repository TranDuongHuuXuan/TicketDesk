# Tuần 11 — Câu hỏi kiểm tra cuối tuần

## 1. Vì sao đặt Nginx trước Gunicorn thay vì mở thẳng Gunicorn ra Internet?

Gunicorn chỉ giỏi một việc: chạy code Python. Những việc còn lại để Nginx làm tốt hơn:

- **HTTPS:** Nginx giữ chứng chỉ Let's Encrypt, và Certbot tự gia hạn chứng chỉ trên Nginx. Gunicorn chỉ nói HTTP
  với Nginx, qua `127.0.0.1`.
- **Kết nối chậm:** Gunicorn có 3 worker đồng bộ. Nếu mở thẳng ra Internet, 3 client mạng chậm (hoặc cố tình gửi
  từng byte, kiểu tấn công slowloris) là chiếm hết worker. Nginx nhận trọn request rồi mới chuyển cho Gunicorn.
- **Chặn sớm:** Nginx từ chối upload quá 10 MB, file ẩn (`.env`, `.git`), và giới hạn số request vào URL đăng nhập.
  Những request này không tốn worker Python nào.
- **Một cổng cho nhiều dịch vụ:** sau này portfolio và TicketDesk dùng chung cổng 443 trên cùng VPS, Nginx phân theo
  tên miền.

Trong TicketDesk, Gunicorn chỉ publish ở `127.0.0.1:8000` (`deploy/docker-compose.prod.yml`). Từ Internet không gọi
được trực tiếp.

## 2. Để `DEBUG=True` trên production nguy hiểm thế nào?

Khi có lỗi, trang lỗi của Django hiện ra:

- toàn bộ settings (Django che bớt những tên có chữ `SECRET` hay `PASSWORD`, nhưng không che hết, ví dụ URL có kèm
  mật khẩu);
- biến môi trường và đường dẫn code;
- câu SQL vừa chạy và giá trị các biến trong từng frame.

Như vậy là lộ secret và cấu trúc hệ thống cho người ngoài. Ngoài ra:

- Django giữ lại mọi câu SQL trong bộ nhớ (`connection.queries`), nên tốn RAM dần.
- Trang 404 liệt kê toàn bộ URL của hệ thống.
- Với TicketDesk, trang đăng nhập sẽ hiện gợi ý tài khoản mẫu (`show_demo_accounts` phụ thuộc vào `DEBUG`).

`prod.py` gán cứng `DEBUG = False`, không đọc từ biến môi trường, nên không thể bật nhầm.

## 3. Muốn xoá một cột đang được dùng, làm migration an toàn thế nào?

Làm trong **hai lần deploy**:

1. **Lần 1:** bỏ mọi chỗ code dùng cột đó (model, serializer, template, filter). Nếu cột đang `NOT NULL` thì cho phép
   `null`, hoặc thêm giá trị mặc định. Lúc này cột vẫn còn trong database.
2. **Lần 2:** khi không còn container nào chạy code cũ, mới tạo migration `RemoveField`.

Lý do: `deploy.sh` chạy `migrate` **trước** khi thay container, nên có một khoảng thời gian code cũ vẫn chạy trên
database đã migrate. Nếu xoá cột ngay trong lần 1, code cũ truy vấn cột đã mất sẽ lỗi 500. Ngoài ra, rollback của
`deploy.sh` chỉ đổi image, không đảo ngược migration. Bản cũ chỉ quay lại được khi database vẫn tương thích với nó.

## 4. Deploy xong site lỗi 500, bạn làm gì trước tiên?

1. **Xem lỗi là gì:** mở Sentry (có stack trace và `release` cho biết lỗi bắt đầu từ commit nào), hoặc chạy
   `docker compose -f docker-compose.prod.yml logs --tail=100 web`.
2. **Nếu không sửa nhanh được thì rollback trước, điều tra sau:** chạy `deploy/scripts/deploy.sh --rollback`. Thông
   thường `deploy.sh` đã tự rollback khi healthcheck lỗi. Nhưng lỗi 500 chỉ ở một trang thì `/healthz/` vẫn trả 200,
   nên phải rollback bằng tay.
3. **Nếu migration làm hỏng dữ liệu:** khôi phục từ bản backup mà `deploy.sh` tạo ngay trước khi migrate.
4. **Báo cho team.** Viết lại sự cố vào runbook (mục Sự cố), rồi thêm test để lỗi đó không lặp lại.

## 5. `SECURE_PROXY_SSL_HEADER` để làm gì?

Người dùng nói HTTPS với Nginx, nhưng Nginx gọi Gunicorn bằng HTTP. Không có setting này, Django thấy mọi request là
HTTP. Hậu quả:

- `SECURE_SSL_REDIRECT` chuyển hướng mãi (HTTPS → HTTP → HTTPS…).
- `request.build_absolute_uri()` tạo link `http://`.
- Header HSTS không được gửi.

`SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")` bảo Django tin header `X-Forwarded-Proto` do Nginx
gửi (`proxy_set_header X-Forwarded-Proto $scheme;`).

Setting này chỉ an toàn khi Django **chỉ** nhận request qua Nginx. Nếu client gọi thẳng được Gunicorn, họ tự gửi
header giả được. Đó là lý do cổng 8000 chỉ mở ở `127.0.0.1`. `healthcheck.py` cũng dựa vào header này để không bị
chuyển hướng sang HTTPS.

## 6. Vì sao nói "backup chưa thử khôi phục thì chưa phải backup"?

Một file backup có thể:

- bị hỏng, hoặc dở dang vì hết ổ đĩa;
- thiếu dữ liệu, ví dụ chỉ có database mà không có file đính kèm;
- khôi phục ra lỗi quyền (file thuộc root, user `app` không đọc được);
- không ai biết lệnh để khôi phục, hay khôi phục mất bao lâu.

Chỉ diễn tập mới chứng minh được những điều đó. Khi diễn tập TicketDesk trên máy local, tôi:

- xoá 500 ticket và file đính kèm, khôi phục lại đủ 500 ticket, 518 bình luận và file đính kèm, mất **13 giây**;
- phát hiện `restore.sh` lỗi giữa chừng thì để site **tắt luôn**, và đã sửa;
- kiểm tra file khôi phục thuộc uid 1000 (user `app`) để web đọc được.

Nếu không diễn tập, những lỗi này chỉ lộ ra đúng lúc đang có sự cố thật.
