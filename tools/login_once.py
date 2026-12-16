"""Log in to the panel and save the sessions for the test runs.

    .venv\\Scripts\\python tools\\login_once.py --all                   every role in .env, only where needed (RUN.bat -> 1)
    .venv\\Scripts\\python tools\\login_once.py --all --no-ask          same, but never asks for a code (before test runs)
    .venv\\Scripts\\python tools\\login_once.py --role manager          one role, log in again now
                                             (admin, partner, manager, provider, breakglass; add --if-needed)

Logins come from .env (see .env.example). With a role's TOTP_SECRET there, its 2FA code is made automatically and
nothing is asked. Sessions are saved in .auth/ (git-ignored), one per role.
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


class LoginProblem(Exception):
    """A login that cannot be used; the text says what to do."""


def check_role(role: str, me: dict):
    problem = config.wrong_role(role, me["role"])
    if problem:
        raise LoginProblem(problem)


def log_in(browser, role: str, if_needed: bool, ask: bool):
    who = config.ROLE_NAMES[role]
    prefix = config.ROLE_ENV[role]
    if not config.has_login(role):
        raise LoginProblem(f"no login yet. Fill {prefix}_EMAIL and {prefix}_PASSWORD in .env")
    email, password, secret = config.ACCOUNTS[role]
    if if_needed:
        me = session_store.who_is_logged_in(browser, role)
        if me:
            check_role(role, me)
            print(f"  OK   {who:<18} {email}")
            return
    if not secret and not ask:
        raise LoginProblem(f"saved login has ended and there is no {prefix}_TOTP_SECRET in .env. Use RUN.bat -> 1")
    print(f"  ...  {who:<18} logging in", flush=True)
    if not secret:
        print(f"       Have the code for {email} ready in your authenticator app.", flush=True)
    context = browser.new_context(base_url=config.BASE_URL, viewport={"width": 1440, "height": 900})
    page = context.new_page()
    try:
        LoginPage(page).open().login_as_admin(email, password, secret, ask_code=ask_code_in_terminal if ask else None,
                                              timeout=30_000, on_new_secret=lambda k: save_key_in_env(role, k))
        expect(inside_panel(page)).to_be_visible(timeout=30_000)
        session_store.save(context, page, role)
    except Exception as exc:
        config.REPORTS.mkdir(exist_ok=True)
        shot = config.REPORTS / f"login_failed_{role}.png"
        page.screenshot(path=str(shot))
        reason = ("email or password not accepted: check both in .env"
                  if page.get_by_text("Unable to Authenticate").is_visible() else str(exc).splitlines()[0])
        raise LoginProblem(f"{reason} ({email}). Screenshot: reports\\{shot.name}")
    finally:
        context.close()
    me = session_store.who_is_logged_in(browser, role)
    if not me:
        raise LoginProblem("logged in, but the saved session does not open the panel")
    check_role(role, me)
    print(f"  OK   {who:<18} {email} (logged in now)")


def main():
    args = sys.argv[1:]
    every = "--all" in args
    roles = list(config.ACCOUNTS) if every else [args[args.index("--role") + 1] if "--role" in args else "admin"]
    if roles[0] not in config.ACCOUNTS:
        raise SystemExit(f"Unknown role '{roles[0]}'. Use one of: {', '.join(config.ACCOUNTS)}")
    print("Checking logins:")
    failed = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for role in roles:  # one after the other: a 2FA code can be used only once
            try:
                log_in(browser, role, if_needed=every or "--if-needed" in args, ask="--no-ask" not in args)
            except LoginProblem as problem:
                failed.append(role)
                print(f"  PROBLEM  {config.ROLE_NAMES[role]}: {problem}")
    # a problem with another role only skips that role's tests; without the admin nothing can run
    if failed and (not every or "admin" in failed):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
