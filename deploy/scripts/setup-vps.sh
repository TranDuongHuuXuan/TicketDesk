#!/usr/bin/env bash
# Chuẩn bị VPS Ubuntu 22.04 / 24.04 mới cho TicketDesk (tuần 11, Thứ 2). Chạy MỘT lần, bằng root.
#
#   # trên máy mình: đã có SSH key (ssh-keygen -t ed25519) và đã đăng nhập được root bằng key
#   scp deploy/scripts/setup-vps.sh root@<ip>:/root/
#   ssh root@<ip> 'bash /root/setup-vps.sh'
#
# Làm gì:
#   1. cập nhật hệ thống, bật tự cài bản vá bảo mật
#   2. tạo user deploy (sudo, docker), chép SSH key của root sang
#   3. tắt đăng nhập root và đăng nhập bằng mật khẩu qua SSH
#   4. firewall ufw: chỉ mở 22, 80, 443
#   5. cài Docker, Nginx, Certbot, fail2ban
#   6. tạo /srv/ticketdesk, /srv/backup/ticketdesk
#
# QUAN TRỌNG: sau khi chạy xong, MỞ CỬA SỔ TERMINAL MỚI và thử `ssh deploy@<ip>` TRƯỚC khi đóng
# phiên root hiện tại. Lỡ cấu hình sai mà đóng phiên thì chỉ còn cách vào bằng console của nhà cung cấp.
set -euo pipefail

DEPLOY_USER="${DEPLOY_USER:-deploy}"
log() { echo; echo "==> $*"; }

[ "$(id -u)" = "0" ] || { echo "Chạy bằng root."; exit 1; }
[ -s /root/.ssh/authorized_keys ] || {
  echo "root chưa có SSH key (/root/.ssh/authorized_keys rỗng). Thêm key trước, nếu không sẽ bị khoá ngoài."
  exit 1
}

log "1. Cập nhật hệ thống"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get upgrade -yq
apt-get install -yq ca-certificates curl git ufw fail2ban unattended-upgrades nginx certbot python3-certbot-nginx
dpkg-reconfigure -f noninteractive unattended-upgrades

log "2. User $DEPLOY_USER"
if ! id "$DEPLOY_USER" >/dev/null 2>&1; then
  adduser --disabled-password --gecos "" "$DEPLOY_USER"
fi
usermod -aG sudo "$DEPLOY_USER"
install -d -m 700 -o "$DEPLOY_USER" -g "$DEPLOY_USER" "/home/$DEPLOY_USER/.ssh"
install -m 600 -o "$DEPLOY_USER" -g "$DEPLOY_USER" /root/.ssh/authorized_keys \
  "/home/$DEPLOY_USER/.ssh/authorized_keys"
echo "Đặt mật khẩu cho $DEPLOY_USER (dùng khi chạy sudo, KHÔNG dùng để SSH):"
passwd "$DEPLOY_USER"

log "3. SSH: tắt root và mật khẩu"
# Tên bắt đầu bằng 00- để được đọc TRƯỚC 50-cloud-init.conf: sshd lấy giá trị gặp đầu tiên,
# mà cloud-init trên nhiều VPS đặt PasswordAuthentication yes.
cat > /etc/ssh/sshd_config.d/00-ticketdesk-hardening.conf <<'EOF'
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
MaxAuthTries 3
EOF
sshd -t                                    # cú pháp sai thì dừng ở đây, chưa restart
systemctl restart ssh

log "4. Firewall"
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw allow 80,443/tcp
ufw --force enable
ufw status verbose
# Lưu ý: cổng Docker publish ra 0.0.0.0 KHÔNG bị ufw chặn (Docker tự sửa iptables).
# Vì vậy docker-compose.prod.yml chỉ publish 127.0.0.1:8000, db/redis không publish gì.

log "5. Docker"
if ! command -v docker >/dev/null; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  . /etc/os-release
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" > /etc/apt/sources.list.d/docker.list
  apt-get update -q
  apt-get install -yq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
usermod -aG docker "$DEPLOY_USER"
systemctl enable --now docker fail2ban nginx

log "6. Thư mục"
install -d -o "$DEPLOY_USER" -g "$DEPLOY_USER" /srv/ticketdesk
install -d -m 700 -o "$DEPLOY_USER" -g "$DEPLOY_USER" /srv/backup/ticketdesk

log "Xong. Việc tiếp theo (xem docs/week-11/04_HUONG_DAN_TREN_VPS.md):"
echo "  - MỞ TERMINAL MỚI, thử: ssh $DEPLOY_USER@<ip>   (thử được rồi mới đóng phiên root)"
echo "  - ssh root@<ip> phải bị từ chối"
