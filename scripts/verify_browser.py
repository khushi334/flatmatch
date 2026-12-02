#!/usr/bin/env python3
"""End-to-end browser verification of all 5 FlatMatch UI sections using Edge + Playwright."""

from __future__ import annotations

import functools
import http.server
import socketserver
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT / "frontend"
ARTIFACT_DIR = Path(r"C:\Users\sansk\.gemini\antigravity\brain\df087ebc-7b59-4a4a-b18a-9e5e4656db58")
EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        pass


def start_server() -> tuple[socketserver.TCPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(FRONTEND_DIR))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def main() -> None:
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    server, port = start_server()
    base_url = f"http://127.0.0.1:{port}/index.html"
    console_errors: list[str] = []
    page_errors: list[str] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=EDGE_PATH, headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 880})
            page = context.new_page()

            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # Force Mock Mode config during offline UI verification regardless of deployed config.js
            page.route(
                "**/config.js",
                lambda route: route.fulfill(
                    content_type="application/javascript",
                    body='window.FLATMATCH_CONFIG = { API_BASE_URL: "", AUTH_ENABLED: false };',
                ),
            )

            # 1. Landing page + Mock mode badge check
            page.goto(base_url, wait_until="networkidle")
            assert page.locator("#mock-badge").is_visible(), "Mock mode badge should be visible"
            assert page.locator("#view-landing h1").is_visible()
            page.screenshot(path=str(ARTIFACT_DIR / "01_landing_light.png"), full_page=True)

            # 2. Demo mode drawer + pick persona
            page.click("#demo-toggle-btn")
            page.wait_for_timeout(300)
            assert page.locator("#demo-drawer.is-open").is_visible()
            page.screenshot(path=str(ARTIFACT_DIR / "05_demo_drawer.png"))

            # Click first persona (Night-owl Software Engineer)
            page.locator(".persona-btn").first.click()
            page.wait_for_timeout(500)
            assert "#results" in page.url
            assert page.locator(".match-card").count() >= 1

            # Expand "Why this match?" on first match card
            page.locator("[data-toggle-why]").first.click()
            page.wait_for_timeout(300)
            assert page.locator(".why-box").first.is_visible()
            page.screenshot(path=str(ARTIFACT_DIR / "03_results_expanded.png"), full_page=True)

            # 3. Compare view + SVG radar chart
            page.locator("[data-compare-id]").first.click()
            page.wait_for_timeout(400)
            assert "#compare" in page.url
            assert page.locator(".radar-svg").is_visible()
            assert page.locator(".compare-table tbody tr").count() >= 8
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(150)
            page.screenshot(path=str(ARTIFACT_DIR / "04_compare_radar.png"))

            # 4. Profile wizard (all 5 steps + validation + dark mode)
            page.click('a[href="#profile"]')
            page.wait_for_timeout(200)
            # Clear name to verify inline validation blocks advance
            page.fill("#display_name", "")
            page.click("#wizard-next")
            assert page.locator(".field-error").is_visible()

            page.fill("#display_name", "Rohan Test")
            page.fill("#city", "Bengaluru")
            page.click("#wizard-next")  # -> Routine
            page.click("#wizard-next")  # -> Lifestyle
            page.click("#wizard-next")  # -> Social
            page.fill("#bio", "Testing wizard bio counter!")
            assert "27 / 300" in page.locator("#bio-counter").inner_text()
            page.screenshot(path=str(ARTIFACT_DIR / "02_wizard_step4.png"), full_page=True)
            page.click("#wizard-next")  # -> Review
            page.click("#wizard-submit")
            page.wait_for_timeout(500)
            assert "#results" in page.url

            # 5. Dark mode + Mobile responsive check
            page.click("#theme-toggle")
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(300)
            page.screenshot(path=str(ARTIFACT_DIR / "06_results_dark_mobile.png"), full_page=True)

            browser.close()
    finally:
        server.shutdown()

    if console_errors or page_errors:
        print("Console errors:", console_errors)
        print("Page errors:", page_errors)
        raise SystemExit(1)

    print("All 5 FlatMatch sections + Dark/Mobile verified with 0 console/page errors!")


if __name__ == "__main__":
    main()
