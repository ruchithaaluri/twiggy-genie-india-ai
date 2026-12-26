"""
Task 2 Real-Browser E2E Verification & Screenshot Capture.
Runs all 19 user-journey steps against live FastAPI + Next.js using real Google Chrome via Playwright.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS_DIR = ROOT / "docs" / "screenshots"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def _copy_standalone_static() -> None:
    src_static = ROOT / "frontend" / ".next" / "static"
    dst_static = ROOT / "frontend" / ".next" / "standalone" / ".next" / "static"
    if src_static.exists():
        dst_static.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src_static, dst_static, dirs_exist_ok=True)


def _pick_port(preferred: int) -> int:
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", preferred))
        return preferred
    except OSError:
        s.close()
        s2 = socket.socket()
        s2.bind(("127.0.0.1", 0))
        port = s2.getsockname()[1]
        s2.close()
        return port
    finally:
        try:
            s.close()
        except Exception:
            pass


def main() -> None:
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    _copy_standalone_static()

    be_port = _pick_port(8000)
    fe_port = _pick_port(3000)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_url = f"sqlite:///{(Path(tmpdir) / 'e2e_browser.db').as_posix()}"
        env = {
            **os.environ,
            "APP_ENV": "development",
            "DATABASE_URL": db_url,
            "ORDER_SIMULATOR_STEP_SECONDS": "0",
            "ENFORCE_OPERATING_HOURS": "false",
            "LLM_PROVIDER": "local_structured",
            "LLM_API_KEY": "",
            "CORS_ORIGINS": f"http://localhost:{fe_port},http://127.0.0.1:{fe_port},http://localhost:3000,http://127.0.0.1:3000",
            "MCP_SERVER_URL": f"http://127.0.0.1:{be_port}/mcp",
            "NO_PROXY": "127.0.0.1,localhost",
        }

        backend_proc = subprocess.Popen(
            [
                str(ROOT / "backend" / ".venv" / "Scripts" / "python.exe"),
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(be_port),
                "--log-level",
                "warning",
            ],
            cwd=str(ROOT / "backend"),
            env=env,
        )

        fe_env = {**env, "PORT": str(fe_port), "HOSTNAME": "127.0.0.1"}
        frontend_proc = subprocess.Popen(
            ["node", str(ROOT / "frontend" / ".next" / "standalone" / "server.js")],
            cwd=str(ROOT / "frontend" / ".next" / "standalone"),
            env=fe_env,
        )

        try:
            with httpx.Client(trust_env=False) as client:
                for _ in range(60):
                    try:
                        b_ok = client.get(f"http://127.0.0.1:{be_port}/health", timeout=1.0).status_code == 200
                        f_ok = client.get(f"http://127.0.0.1:{fe_port}/", timeout=1.0).status_code == 200
                        if b_ok and f_ok:
                            break
                    except Exception:
                        pass
                    time.sleep(0.5)
                else:
                    raise RuntimeError("Servers did not start in time.")

            console_errors: list[str] = []
            page_errors: list[str] = []
            server_5xx: list[str] = []
            steps_log: list[dict] = []

            def record(step: str, ok: bool = True, detail: str = ""):
                steps_log.append({"step": step, "passed": ok, "detail": detail})
                print(f"[{'PASS' if ok else 'FAIL'}] {step} {detail}")

            with sync_playwright() as p:
                launch_kwargs = {"headless": True}
                if Path(CHROME_PATH).exists():
                    launch_kwargs["executable_path"] = CHROME_PATH
                browser = p.chromium.launch(**launch_kwargs)
                context = browser.new_context(viewport={"width": 1440, "height": 900})
                if be_port != 8000:
                    context.route(
                        "http://localhost:8000/**",
                        lambda route: route.continue_(
                            url=route.request.url.replace("http://localhost:8000", f"http://127.0.0.1:{be_port}")
                        ),
                    )
                page = context.new_page()

                fe_base = f"http://localhost:{fe_port}"

                page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
                page.on("pageerror", lambda err: page_errors.append(str(err)))
                page.on(
                    "response",
                    lambda res: server_5xx.append(f"{res.status} {res.url}") if res.status >= 500 else None,
                )

                # 1. Landing page
                page.goto(f"{fe_base}/", wait_until="networkidle")
                assert "Twiggy" in page.title()
                page.screenshot(path=str(SCREENSHOTS_DIR / "01_landing.png"), full_page=True)
                record("1. Open landing page")

                # 2. Register new user
                page.click('a[href="/register"]')
                page.wait_for_url("**/register")
                page.fill('input[placeholder="Ananya Rao"]', "Ananya QA")
                page.fill('input[placeholder="ananya@example.com"]', "ananya.qa@example.com")
                page.fill('input[type="password"]', "StrongPassword123!")
                page.click('button:has-text("peanut")')
                page.screenshot(path=str(SCREENSHOTS_DIR / "02_register.png"), full_page=True)
                page.click('button[type="submit"]')
                page.wait_for_url("**/chat", timeout=15000)
                record("2. Register a new user")

                # 3. Logout & Login
                page.click('button[title="Logout"]')
                page.wait_for_url("**/login")
                page.fill('input[type="email"]', "ananya.qa@example.com")
                page.fill('input[type="password"]', "StrongPassword123!")
                page.screenshot(path=str(SCREENSHOTS_DIR / "03_login.png"), full_page=True)
                page.click('button[type="submit"]')
                page.wait_for_url("**/chat", timeout=15000)
                record("3. Log in")

                # 4-6. Configure profile (diet, allergies, budget)
                page.click('a[href="/profile"]')
                page.wait_for_url("**/profile")
                page.wait_for_selector("text=Your Dietary & Delivery Profile")
                page.fill('input[type="number"]', "600")
                page.click('button:has-text("dairy")')
                page.click('button:has-text("Save Profile")')
                page.wait_for_selector("text=Profile updated")
                page.screenshot(path=str(SCREENSHOTS_DIR / "04_profile.png"), full_page=True)
                # Restore dairy off & budget 500 for restaurant/chat test
                page.click('button:has-text("dairy")')
                page.fill('input[type="number"]', "500")
                page.click('button:has-text("Save Profile")')
                page.wait_for_selector("text=Profile updated")
                record("4-6. Configure diet, allergies, and budget")

                # 7. Search restaurants & verify Pan-India city selector + unsupported city handling
                page.click('a[href="/restaurants"]')
                page.wait_for_url("**/restaurants")
                page.wait_for_selector("text=Chaat Hub 1")
                page.screenshot(path=str(SCREENSHOTS_DIR / "05_restaurants.png"), full_page=True)

                # Test searchable state-grouped CitySelector: verify Vijayawada has live AP restaurants, and Jaipur shows unsupported -> nearest hub recovery
                page.click('button[aria-label="Filter restaurants by Indian city"]')
                page.wait_for_selector("text=Choose Your City Across India")
                page.fill('input[placeholder*="Search city or state"]', "Vijayawada")
                page.wait_for_selector("text=Andhra Pradesh")
                page.locator('div[role="dialog"] button:has-text("Vijayawada")').first.click()
                page.wait_for_selector("text=Bezawada Spice & Thali")
                page.screenshot(path=str(SCREENSHOTS_DIR / "10_pan_india_city_selector.png"), full_page=False)

                # Test unsupported city (Jaipur) -> nearest hub suggestion
                page.click('button[aria-label="Filter restaurants by Indian city"]')
                page.wait_for_selector("text=Choose Your City Across India")
                page.fill('input[placeholder*="Search city or state"]', "Jaipur")
                page.locator('div[role="dialog"] button:has-text("Jaipur")').first.click()
                page.wait_for_selector("text=No partner restaurants onboarded in Jaipur yet")
                page.wait_for_selector("text=Switch to Delhi")

                # Switch back to Bengaluru via CitySelector so R001 test continues cleanly
                page.click('button[aria-label="Filter restaurants by Indian city"]')
                page.wait_for_selector("text=Choose Your City Across India")
                page.locator('div[role="dialog"] button:has-text("Bengaluru")').first.click()
                page.wait_for_selector("text=Chaat Hub 1")
                record("7. Search restaurants & Andhra Pradesh + Pan-India city filtering")

                # 8-9. Open restaurant & browse menu + add item
                page.click('a[href="/restaurants/R001"]')
                page.wait_for_url("**/restaurants/R001")
                page.wait_for_selector("text=Mysore Masala Dosa")
                page.locator("button:has-text('Add')").first.click()
                page.wait_for_selector("text=Live Cart")
                page.screenshot(path=str(SCREENSHOTS_DIR / "06_menu_and_cart.png"), full_page=True)
                # Clear cart before chat flow
                page.click('button:has-text("Clear")')
                page.wait_for_selector("text=Your cart is empty")
                record("8-9. Open restaurant, browse menu, add/clear cart")

                # 10-16. Genie chat: recommend -> add -> modify qty -> preview -> verify total -> confirm
                page.click('a[href="/chat"]')
                page.wait_for_url("**/chat")
                chat_input = page.locator('input[placeholder*="Ask Genie"]')
                chat_input.fill("order something spicy under 300 in 30 minutes, no peanuts")
                page.click('form button[type="submit"]')
                page.wait_for_selector("text=Awaiting your explicit approval", timeout=20000)
                record("10-12. Genie recommendation & cart add")

                # 13. Modify quantity via multi-turn
                page.click('button:has-text("Make it two")')
                page.wait_for_selector("text=2x Pani Puri", timeout=20000)
                page.wait_for_selector("text=₹218", timeout=20000)
                page.wait_for_selector("text=Diet & Allergen Verified")
                page.screenshot(path=str(SCREENSHOTS_DIR / "07_chat_and_live_cart.png"), full_page=True)
                record("13-15. Multi-turn modify quantity, preview, verify total")

                # 16. Confirm & place order + verify G3 SSE live tracking arrives inside chat
                page.click('button:has-text("Confirm & Place Order")')
                page.wait_for_selector('a:has-text("Track Live Order")', timeout=20000)
                page.wait_for_selector("text=Live Order Update", timeout=15000)
                page.screenshot(path=str(SCREENSHOTS_DIR / "07_chat_and_live_cart.png"), full_page=True)
                record("16. Confirm, place order & receive G3 SSE update in chat")

                # 16b. Verify Bonus Group Order shared link flow & safety
                page.click('button:has-text("Group Link")')
                page.wait_for_url("**/group/GRP-*", timeout=15000)
                page.wait_for_selector("text=Shared Group Order")
                page.fill('input[placeholder="Enter your name..."]', "Rohan")
                page.locator('button:has-text("Add for Me")').first.click()
                page.wait_for_selector("text=Added by Rohan", timeout=10000)
                page.screenshot(path=str(SCREENSHOTS_DIR / "12_group_order.png"), full_page=True)
                record("16b. Shared Group Order link flow")
                page.goto(f"{fe_base}/chat", wait_until="networkidle")
                page.wait_for_selector('a:has-text("Track Live Order")', timeout=15000)

                # 17. Track order & advance simulator
                page.click('a:has-text("Track Live Order")')
                page.wait_for_url("**/orders/ORD-*", timeout=15000)
                page.wait_for_selector("text=Order Summary")
                page.click('button:has-text("Simulate Next Status")')
                page.wait_for_selector("text=accepted your order", timeout=10000)
                page.screenshot(path=str(SCREENSHOTS_DIR / "08_order_tracking.png"), full_page=True)
                record("17. Track order & verify status transition")

                # 18. Order history
                page.click('a[href="/orders"]')
                page.wait_for_url("**/orders")
                page.wait_for_selector("text=Order History")
                page.screenshot(path=str(SCREENSHOTS_DIR / "09_order_history.png"), full_page=True)
                record("18. Open order history")

                # 19. Logout
                page.click('button[title="Logout"]')
                page.wait_for_url("**/login")
                record("19. Log out")

                # 20. Responsive layout checks: Tablet (768x1024) and Mobile (390x844) + accessibility & images
                page.set_viewport_size({"width": 768, "height": 1024})
                page.goto(f"{fe_base}/", wait_until="networkidle")
                tablet_overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")

                page.set_viewport_size({"width": 390, "height": 844})
                page.goto(f"{fe_base}/", wait_until="networkidle")
                mobile_overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
                has_h1 = page.locator("h1").count() > 0
                broken_imgs = page.evaluate("() => Array.from(document.images).filter(i => !i.complete || i.naturalWidth === 0).length")
                page.screenshot(path=str(SCREENSHOTS_DIR / "11_mobile_390px.png"), full_page=True)
                record(
                    "20. Tablet (768px) & Mobile (390px) responsive + a11y + image check",
                    ok=(tablet_overflow <= 2 and mobile_overflow <= 2 and has_h1 and broken_imgs == 0),
                    detail=f"tablet_overflow={tablet_overflow}px, mobile_overflow={mobile_overflow}px, has_h1={has_h1}, broken_imgs={broken_imgs}",
                )

                browser.close()

            report = {
                "chrome_executable": CHROME_PATH if Path(CHROME_PATH).exists() else "playwright-chromium",
                "steps": steps_log,
                "steps_passed": sum(1 for s in steps_log if s["passed"]),
                "steps_total": len(steps_log),
                "console_errors": console_errors,
                "page_errors": page_errors,
                "server_5xx": server_5xx,
                "screenshots": sorted(p.name for p in SCREENSHOTS_DIR.glob("*.png")),
            }
            (ROOT / "eval" / "browser_e2e_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(json.dumps(report, indent=2))
            assert not console_errors, f"Console errors: {console_errors}"
            assert not page_errors, f"Page errors: {page_errors}"
            assert not server_5xx, f"Server 5xx: {server_5xx}"
        finally:
            frontend_proc.terminate()
            backend_proc.terminate()
            frontend_proc.wait(timeout=5)
            backend_proc.wait(timeout=5)


if __name__ == "__main__":
    main()
