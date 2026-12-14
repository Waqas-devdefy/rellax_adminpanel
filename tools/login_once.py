"""Log in to the admin panel and save the session for the test runs.

    .venv\\Scripts\\python tools\\login_once.py              log in now (asks for the 6-digit code)
    .venv\\Scripts\\python tools\\login_once.py --if-needed  only if the saved login has ended (RUN.bat uses this)

Uses ADMIN_EMAIL / ADMIN_PASSWORD from .env. The session (browser storage) is saved in .auth/ (git-ignored).
With ADMIN_TOTP_SECRET in .env the code is generated automatically and nothing is asked.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from playwright.sync_api import expect, sync_playwright  # noqa: E402

import config  # noqa: E402
import session_store  # noqa: E402
from pages.login_page import LoginPage, ask_code_in_terminal  # noqa: E402


def saved_session_works(browser) -> bool:
    if not session_store.STATE.exists():
        return False
    context = session_store.new_context(browser)
    page = context.new_page()
    try:
        page.goto("/partners")
        inside = page.get_by_role("link", name="Partners")
        expect(inside.or_(page.get_by_test_id("email")).first).to_be_visible(timeout=30_000)
        return inside.is_visible()
    finally:
        context.close()


def main():
    if_needed = "--if-needed" in sys.argv
    if not config.HAS_CREDENTIALS:
        raise SystemExit("Fill ADMIN_EMAIL and ADMIN_PASSWORD in .env first.")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        if if_needed and saved_session_works(browser):
            print("Login OK (saved session still valid).")
            return
        if if_needed:
            print("The saved login has ended - logging in again.")
        context = browser.new_context(base_url=config.BASE_URL, viewport={"width": 1440, "height": 900})
        page = context.new_page()
        try:
            LoginPage(page).open().login_as_admin(
                config.ADMIN_EMAIL, config.ADMIN_PASSWORD, config.ADMIN_TOTP_SECRET,
                ask_code=ask_code_in_terminal, timeout=30_000)
            expect(page.get_by_role("link", name="Partners")).to_be_visible(timeout=30_000)
        except Exception as exc:
            config.REPORTS.mkdir(exist_ok=True)
            page.screenshot(path=str(config.REPORTS / "login_failed.png"))
            raise SystemExit(f"LOGIN FAILED: {exc}\nScreenshot: reports\\login_failed.png")
        session_store.save(context, page)
        context.close()
        if not saved_session_works(browser):
            raise SystemExit("LOGIN FAILED: logged in, but the saved session does not open the panel.")
        print("LOGGED IN - session saved. You can run the tests now.")


if __name__ == "__main__":
    main()
