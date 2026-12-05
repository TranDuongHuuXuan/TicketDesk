// TicketDesk — JavaScript chung (tuần 9). Không dùng framework: chỉ DOM và sự kiện.

// Nút ☰ trên điện thoại: mở / đóng menu. aria-expanded báo trạng thái cho trình đọc màn hình.
document.addEventListener("DOMContentLoaded", () => {
  const toggle = document.querySelector(".nav-toggle");
  const nav = document.getElementById(toggle?.getAttribute("aria-controls") || "");
  if (!toggle || !nav) return;

  toggle.addEventListener("click", () => {
    const open = toggle.getAttribute("aria-expanded") !== "true";
    toggle.setAttribute("aria-expanded", String(open));
    nav.classList.toggle("open", open);
  });

  // Phím Esc đóng menu.
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && nav.classList.contains("open")) {
      toggle.setAttribute("aria-expanded", "false");
      nav.classList.remove("open");
      toggle.focus();
    }
  });
});
