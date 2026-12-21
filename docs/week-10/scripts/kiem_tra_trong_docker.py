"""Kiểm tra ứng dụng chạy trong Docker bằng trình duyệt thật (tuần 10).

Đăng nhập, đổi trạng thái ticket (worker gửi email sang Mailpit), xuất Excel (worker ghi
volume media, web cho tải), chụp ảnh từng bước.

Cần: docker compose up -d (đã có tài khoản mẫu), pip install playwright, Google Chrome.
Cách dùng: python kiem_tra_trong_docker.py <thư mục lưu ảnh> <file log>
"""

import json
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT, LOG = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
BASE, MAILPIT = "http://localhost:8000", "http://localhost:8025"
VIEW = {"viewport": {"width": 1280, "height": 860}}
lines = []


def log(text=""):
    print(text, flush=True)
    lines.append(text)


def login(browser, username):
    page = browser.new_context(locale="vi-VN", accept_downloads=True, **VIEW).new_page()
    page.goto(f"{BASE}/accounts/login/")
    page.fill("#id_username", username)
    page.fill("#id_password", "Demo@12345")
    page.click("main button[type=submit]")
    page.wait_for_url(f"{BASE}/tickets/**")
    return page


def mails(subject):
    with urllib.request.urlopen(f"{MAILPIT}/api/v1/search?query=" + urllib.parse.quote(f'subject:"{subject}"')) as r:
        return json.load(r)["messages"]


import urllib.parse  # noqa: E402

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")

    log("[1/3] Trình duyệt → http://localhost:8000 (container web: Gunicorn, settings prod)")
    page = login(browser, "manager")
    css = page.evaluate("getComputedStyle(document.querySelector('.site-header')).borderBottomStyle")
    hrefs = page.eval_on_selector_all("link[rel=stylesheet]", "els => els.map(e => e.getAttribute('href'))")
    log(f"  CSS nạp được (header có viền = '{css}'), file: {hrefs[0]}")
    page.screenshot(path=str(OUT / "02-web-trong-docker.png"))
    log("  → ảnh 02-web-trong-docker.png")

    log("")
    log("[2/3] Nhân viên đổi trạng thái ticket #7 → worker (container) gửi email")
    agent = login(browser, "agent1")
    agent.goto(f"{BASE}/tickets/7/")
    old = agent.inner_text("#ticket-summary .badge")
    target = "RESOLVED" if old != "Resolved" else "IN_PROGRESS"
    agent.select_option("#status-7", value=target)
    agent.click("#ticket-summary form[action$='/status/'] button")
    agent.wait_for_selector(f"#ticket-summary .badge.{target}")
    new = agent.inner_text("#ticket-summary .badge")
    log(f"  trạng thái: {old} → {new}")
    agent.screenshot(path=str(OUT / "03-doi-trang-thai-trong-docker.png"))
    subject = f"[TicketDesk] #7 chuyển sang {new}"
    found = []
    for _ in range(30):
        found = mails(subject)
        if found:
            break
        time.sleep(1)
    log(f"  Mailpit nhận email: \"{found[0]['Subject']}\" → {found[0]['To'][0]['Address']}" if found else "  KHÔNG thấy email")
    mail = browser.new_page(**VIEW)
    mail.goto(f"{MAILPIT}/view/{found[0]['ID']}")
    mail.wait_for_selector("text=TicketDesk")
    mail.wait_for_timeout(1500)
    mail.screenshot(path=str(OUT / "04-email-tu-worker-trong-docker.png"))
    log("  → ảnh 03-doi-trang-thai-trong-docker.png, 04-email-tu-worker-trong-docker.png")

    log("")
    log("[3/3] Xuất Excel: worker ghi file vào volume 'media', web đọc file đó để cho tải")
    page.goto(f"{BASE}/tickets/?q=máy chiếu")
    page.wait_for_selector("#ticket-table")
    page.click("#export-form button")
    page.wait_for_url(f"{BASE}/tickets/exports/")
    page.wait_for_selector("table tr:nth-child(2) >> text=Tải .xlsx", timeout=60_000)
    rows = page.inner_text("table tr:nth-child(2)").split("\t")
    log(f"  dòng mới nhất: {' | '.join(c.strip() for c in rows if c.strip())}")
    with page.expect_download() as info:
        page.click("table tr:nth-child(2) >> text=Tải .xlsx")
    size = Path(info.value.path()).stat().st_size
    log(f"  tải về {info.value.suggested_filename}: {size} byte")
    page.screenshot(path=str(OUT / "05-xuat-excel-trong-docker.png"))
    log("  → ảnh 05-xuat-excel-trong-docker.png")
    browser.close()

LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
