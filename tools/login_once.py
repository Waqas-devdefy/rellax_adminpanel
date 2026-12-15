"""Log in to the panel and save the session for the test runs.

    .venv\\Scripts\\python tools\\login_once.py                       admin: log in now (asks for the 6-digit code)
    .venv\\Scripts\\python tools\\login_once.py --if-needed           only if the saved login has ended (RUN.bat uses this)
    .venv\\Scripts\\python tools\\login_once.py --role manager        Provider Manager test account
    .venv\\Scripts\\python tools\\login_once.py --role provider       Provider User test account

Logins come from .env (see .env.example). Sessions are saved in .auth/ (git-ignored), one per role.
With a TOTP_SECRET in .env the code is generated automatically and nothing is asked.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from playwright.sync_api import expect, sync_playwright  # noqa: E402

import config  # noqa: E402
import session_store  # noqa: E402
from pages.login_page import LoginPage, ask_code_in_terminal  # noqa: E402


def inside_panel(page):
    """Logout is in every role's menu; the login page has the email field."""
    return page.get_by_role("button", name="Logout")


def saved_session_works(browser, role: str) -> bool:
    if not session_store.files(role)[0].exists():
        return False
    context = session_store.new_context(browser, role)
    page = context.new_page()
    try:
        page.goto("/")
        expect(inside_panel(page).or_(page.get_by_test_id("email")).first).to_be_visible(timeout=30_000)
        return inside_panel(page).is_visible()
    finally:
        context.close()


def save_key_in_env(role: str, key: str):
    """Write the role's new 2FA setup key into .env (the line <ROLE>_TOTP_SECRET=)."""
    name = f"{config.ROLE_ENV[role]}_TOTP_SECRET"
    env = config.ROOT / ".env"
    lines = env.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if line.split("=", 1)[0].strip() == name:
            lines[i] = f"{name}={key}"
            break
    else:
        lines.append(f"{name}={key}")
    env.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"2FA was set up for this account. Its setup key is saved in .env ({name}): codes are now automatic.")
    print("To also use this account on your phone, add that key in your authenticator app (\"enter a setup key\").")


def main():
    args = sys.argv[1:]
    if_needed = "--if-needed" in args
    role = args[args.index("--role") + 1] if "--role" in args else "admin"
    if role not in config.ACCOUNTS:
        raise SystemExit(f"Unknown role '{role}'. Use one of: {', '.join(config.ACCOUNTS)}")
    who = config.ROLE_NAMES[role]
    if not config.has_login(role):
        prefix = config.ROLE_ENV[role]
        raise SystemExit(f"{who}: fill {prefix}_EMAIL and {prefix}_PASSWORD in .env first.")
    email, password, secret = config.ACCOUNTS[role]
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        if if_needed and saved_session_works(browser, role):
            print(f"{who} login OK (saved session still valid).")
            return
        print(f"\n=== {who}: {email} ===\nOpening the login page, please wait...", flush=True)
        if not secret:
            print("Have this account's code ready in your authenticator app.", flush=True)
        context = browser.new_context(base_url=config.BASE_URL, viewport={"width": 1440, "height": 900})
        page = context.new_page()
        try:
            LoginPage(page).open().login_as_admin(email, password, secret, ask_code=ask_code_in_terminal,
                                                  timeout=30_000, on_new_secret=lambda k: save_key_in_env(role, k))
            expect(inside_panel(page)).to_be_visible(timeout=30_000)
        except Exception as exc:
            config.REPORTS.mkdir(exist_ok=True)
            shot = config.REPORTS / f"login_failed_{role}.png"
            page.screenshot(path=str(shot))
            raise SystemExit(f"{who} LOGIN FAILED: {exc}\nScreenshot: reports\\{shot.name}")
        session_store.save(context, page, role)
        context.close()
        if not saved_session_works(browser, role):
            raise SystemExit(f"{who} LOGIN FAILED: logged in, but the saved session does not open the panel.")
        print(f"{who} LOGGED IN - session saved.")


if __name__ == "__main__":
    main()
