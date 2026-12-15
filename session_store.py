"""Saved admin session (cookies + localStorage + sessionStorage) in .auth/, git-ignored.

tools/login_once.py creates it with one 2FA code; tests and tools reuse it while it is fresh,
so a whole hour of runs needs only one code.
"""
import json
import time

from playwright.sync_api import expect

import config

DIR = config.ROOT / ".auth"
STATE = DIR / "state.json"                      # admin (kept for older code)
SESSION_STORAGE = DIR / "session_storage.json"


def files(role: str = "admin"):
    """Saved-session files for a role: admin uses the original names, others get their own."""
    if role == "admin":
        return STATE, SESSION_STORAGE
    return DIR / f"{role}_state.json", DIR / f"{role}_session_storage.json"
MAX_AGE_MIN = 24 * 60  # the panel refreshes tokens itself; an ended session falls back to a new login


def save(context, page, role: str = "admin"):
    state, session_storage = files(role)
    DIR.mkdir(exist_ok=True)
    context.storage_state(path=str(state))
    data = page.evaluate("() => JSON.stringify(Object.assign({}, sessionStorage))")
    session_storage.write_text(data, encoding="utf-8")


def who_is_logged_in(browser, role: str, **context_args) -> dict | None:
    """Open the panel with the role's saved session and ask the server who this is: {"role", "email"}.
    None = no saved session, it has ended, or it belongs to another account than the one now in .env."""
    if not files(role)[0].exists():
        return None
    context = new_context(browser, role, **context_args)
    page = context.new_page()
    replies = []
    page.on("response", lambda r: replies.append(r) if r.ok and r.request.method == "GET"
            and r.url.split("?")[0].endswith("/v1/users/me") else None)
    try:
        page.goto("/")
        inside = page.get_by_role("button", name="Logout")
        expect(inside.or_(page.get_by_test_id("email")).first).to_be_visible(timeout=30_000)
        if not inside.is_visible() or not replies:
            return None
        body = replies[-1].json()
        me = body.get("data") or body
        email = (me.get("email") or "").lower()
        if email and email != config.ACCOUNTS[role][0].lower():
            return None
        return {"role": me.get("role"), "email": email}
    finally:
        context.close()


def is_fresh() -> bool:
    return STATE.exists() and (time.time() - STATE.stat().st_mtime) < MAX_AGE_MIN * 60


def age_minutes() -> float:
    return (time.time() - STATE.stat().st_mtime) / 60 if STATE.exists() else float("inf")


def describe() -> dict:
    """Key names and counts only, never values."""
    state = json.loads(STATE.read_text(encoding="utf-8"))
    ls = [k["name"] for o in state.get("origins", []) for k in o.get("localStorage", [])]
    ss = list(json.loads(SESSION_STORAGE.read_text(encoding="utf-8")).keys()) if SESSION_STORAGE.exists() else []
    short = lambda keys: sorted({k.split(".")[0] + ("." + k.split(".")[-1] if "." in k else "") for k in keys})
    return {"cookies": len(state.get("cookies", [])), "localStorage": short(ls), "sessionStorage": short(ss)}


def new_context(browser, role: str = "admin", **context_args):
    """A browser context that starts already logged in from the role's saved session."""
    state, session_storage = files(role)
    args = {"base_url": config.BASE_URL, "viewport": {"width": 1440, "height": 900}, **context_args}
    context = browser.new_context(**args, storage_state=str(state))
    if session_storage.exists():
        data = session_storage.read_text(encoding="utf-8")
        context.add_init_script(
            "(() => { if (location.origin !== %s) return; const d = %s;"
            " for (const k in d) if (sessionStorage.getItem(k) === null) sessionStorage.setItem(k, d[k]); })()"
            % (json.dumps(config.BASE_URL), data)
        )
    return context
