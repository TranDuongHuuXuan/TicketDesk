// Trang thống kê: cập nhật số liệu bằng fetch, không tải lại trang (tuần 9).
//
// Gọi API JSON có sẵn GET /api/tickets/stats/. Trình duyệt đã đăng nhập bằng session nên
// API nhận luôn (SessionAuthentication); request GET không cần CSRF token.
// Mỗi ô số có data-stat="total" ... ; số nào đổi thì nhấp nháy để người xem thấy.

const REFRESH_MS = 30_000;

function setStatus(box, text, isError = false) {
  box.querySelector(".live-status").textContent = text;
  box.classList.toggle("error", isError);
}

async function refreshStats(box) {
  const button = box.querySelector("button");
  button.disabled = true;
  setStatus(box, "Đang cập nhật…");
  try {
    const resp = await fetch(box.dataset.url, {
      headers: { Accept: "application/json" },
      credentials: "same-origin",
    });
    if (!resp.ok) throw new Error("Lỗi " + resp.status);
    const data = await resp.json();

    for (const el of document.querySelectorAll("[data-stat]")) {
      const value = data.totals[el.dataset.stat];
      const text = value === null || value === undefined ? "—" : String(value).replace(".", ",");
      if (el.textContent.trim() !== text) {
        el.textContent = text;
        el.classList.remove("changed");
        void el.offsetWidth; // chạy lại hiệu ứng
        el.classList.add("changed");
      }
    }
    const time = new Date().toLocaleTimeString("vi-VN");
    setStatus(box, `Cập nhật lúc ${time} · tự làm mới mỗi ${REFRESH_MS / 1000} giây`);
  } catch (error) {
    setStatus(box, `Không cập nhật được (${error.message}). Số liệu đang hiển thị có thể đã cũ.`, true);
  } finally {
    button.disabled = false;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const box = document.querySelector("#stats-live");
  if (!box) return;
  box.querySelector("button").addEventListener("click", () => refreshStats(box));
  // Tab bị ẩn thì không gọi API vô ích.
  setInterval(() => {
    if (!document.hidden) refreshStats(box);
  }, REFRESH_MS);
});
