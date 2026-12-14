"""Screen mapper (READ-ONLY): log in once, then record every screen, detail page and Add form.

Safety rules:
- Only clicks menu links, a row's View/name link, and "Add ..." / "Edit" buttons that OPEN a form.
- Never clicks Save, Submit, Delete, Reset, Export, Grant, Revoke, Block, Logout or similar.
- Every opened form is closed with Escape / Cancel / Back, without saving.
- Table cell text is masked after 3 characters so patient data is not copied into the files.

Output: reports/discovery/<screen>.png and <screen>.txt (headings, labels, inputs, buttons,
table columns, first-row actions, dialogs, data-testid hooks).
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from playwright.sync_api import sync_playwright  # noqa: E402

import config  # noqa: E402
import session_store  # noqa: E402
from pages.login_page import LoginPage, ask_code_in_terminal  # noqa: E402
from pages.sidebar import MENU_ITEMS, Sidebar  # noqa: E402

OUT = config.REPORTS / "discovery"
NEVER_CLICK = re.compile(
    r"save|submit|delete|remove|reset|export|grant|revoke|block|logout|sign out|confirm|"
    r"verify|send|pay|sponsor|promote|demote|deactivate|activate|update",
    re.I,
)

DUMP_JS = r"""() => {
  const vis = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
  const t = e => (e.innerText || e.value || e.placeholder || e.getAttribute('aria-label') || e.title || '')
                  .trim().replace(/\s+/g,' ').slice(0,90);
  const desc = e => {
    const parts = [t(e)];
    for (const a of ['data-testid','name','placeholder','type','role','aria-label','href','id']) {
      const v = e.getAttribute(a);
      if (!v) continue;
      if (a === 'id') { if (!v.startsWith(':r')) parts.push(`[id=${v.slice(0,40)}]`); }
      else parts.push(`[${a}=${v.slice(0,60)}]`);
    }
    return parts.filter(Boolean).join(' ');
  };
  const pick = (sel, root=document) => [...root.querySelectorAll(sel)].filter(vis).map(desc).filter(Boolean);
  const mask = s => s.trim().replace(/\s+/g,' ').slice(0,25).replace(/\S/g, (ch, i) => i < 3 ? ch : '*');
  const dialogs = [...document.querySelectorAll('[role=dialog],[role=alertdialog],dialog[open]')].filter(vis);
  const firstRow = document.querySelector('tbody tr');
  return {
    url: location.href,
    headings: pick('h1,h2,h3,h4,h5'),
    labels: pick('label'),
    inputs: pick('input,select,textarea,[role=combobox],[role=switch],[role=checkbox]'),
    buttons: pick('button,[role=button]'),
    links: pick('main a, [role=main] a'),
    table_columns: pick('th,[role=columnheader]'),
    row_count: document.querySelectorAll('tbody tr').length,
    first_row_cells: firstRow ? [...firstRow.cells].map(c => mask(c.innerText)) : [],
    first_row_actions: firstRow ? pick('a,button,[role=button],[role=combobox],input', firstRow) : [],
    dialogs: dialogs.map(d => ({title: (d.querySelector('h1,h2,h3,[id$=title]')||{}).innerText || '',
                                labels: pick('label', d),
                                inputs: pick('input,select,textarea,[role=combobox],[role=switch]', d),
                                buttons: pick('button', d)})),
    toasts: pick('[role=status],[role=alert],[data-sonner-toast]'),
    testids: [...new Set([...document.querySelectorAll('[data-testid]')].map(e => e.getAttribute('data-testid')))],
  };
}"""


def dump(page, name):
    page.wait_for_timeout(2500)
    slug = re.sub(r"\W+", "_", name.lower()).strip("_")
    page.screenshot(path=str(OUT / f"{slug}.png"), full_page=True)
    data = page.evaluate(DUMP_JS)
    lines = [f"== {name} ==", f"url: {data['url']}", f"rows: {data['row_count']}"]
    for key in ("headings", "labels", "inputs", "buttons", "links", "table_columns",
                "first_row_cells", "first_row_actions", "toasts", "testids"):
        lines.append(f"-- {key}:")
        lines += [f"   {v}" for v in dict.fromkeys(data[key])]
    for i, d in enumerate(data["dialogs"]):
        lines.append(f"-- dialog {i}: {d['title']}")
        for key in ("labels", "inputs", "buttons"):
            lines += [f"   {key}: {v}" for v in d[key]]
    (OUT / f"{slug}.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"  saved {slug}")


def close_form(page, url_before):
    """Close a form without saving: Escape, then Cancel/Close, then Back."""
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
    for name in ("Cancel", "Close"):
        btn = page.get_by_role("button", name=re.compile(rf"^{name}$", re.I))
        if btn.count() and btn.first.is_visible():
            btn.first.click()
            page.wait_for_timeout(500)
    if page.url != url_before:
        page.go_back()
        page.wait_for_load_state("load")
        page.wait_for_timeout(1500)


def open_safely(page, locator, label):
    """Click only if the element's text is not on the never-click list."""
    if not locator.count():
        print(f"  ({label}: not found)")
        return False
    el = locator.first
    text = (el.inner_text() or el.get_attribute("aria-label") or "").strip()
    if NEVER_CLICK.search(text):
        print(f"  ({label}: skipped, '{text}' is on the never-click list)")
        return False
    el.click()
    page.wait_for_load_state("load")
    page.wait_for_timeout(1500)
    return True


def try_form(page, button_name, dump_name):
    url_before = page.url
    btn = page.get_by_role("button", name=re.compile(button_name, re.I)).or_(
        page.get_by_role("link", name=re.compile(button_name, re.I)))
    if open_safely(page, btn, dump_name):
        dump(page, dump_name)
        close_form(page, url_before)


def try_first_row(page, dump_name):
    """Open the first table row's detail (View link/button, or the first link in the row)."""
    row = page.locator("tbody tr").first
    if not row.count():
        print(f"  ({dump_name}: no rows)")
        return False
    target = row.get_by_role("link", name=re.compile(r"view", re.I)).or_(
        row.get_by_role("button", name=re.compile(r"^view$", re.I)))
    if not target.count():
        target = row.get_by_role("link")
    if open_safely(page, target, dump_name):
        dump(page, dump_name)
        return True
    return False


def step(label, fn):
    print(label)
    try:
        fn()
    except Exception as exc:
        print(f"  could not finish {label}: {exc.__class__.__name__}: {str(exc).splitlines()[0][:200]}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if not config.HAS_CREDENTIALS:
        raise SystemExit(config.MISSING_LOGIN)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=config.HEADLESS)
        if session_store.is_fresh():
            context = session_store.new_context(browser)
            context.set_default_timeout(15_000)
            page = context.new_page()
            page.goto("/")
        else:
            context = browser.new_context(base_url=config.BASE_URL, viewport={"width": 1440, "height": 900})
            context.set_default_timeout(15_000)
            page = context.new_page()
            login = LoginPage(page).open()
            login.login_as_admin(config.ADMIN_EMAIL, config.ADMIN_PASSWORD, config.ADMIN_TOTP_SECRET,
                                 ask_code_in_terminal)
        page.wait_for_load_state("load")
        page.wait_for_timeout(1500)
        if "/sign-in" in page.url or "/mfa/" in page.url:
            raise SystemExit("Not logged in: saved session expired. Run tools/login_once.py <code> again.")
        print("Logged in. Mapping screens (read-only)...")
        dump(page, "home")
        sidebar = Sidebar(page)

        def go(name):
            sidebar.open(name)
            dump(page, name)

        for name in MENU_ITEMS:
            step(f"Menu: {name}", lambda n=name: go(n))

        def partners():
            sidebar.open("Partners")
            try_form(page, r"add partner", "partners_add_form")
            sidebar.open("Partners")
            if try_first_row(page, "partner_detail"):
                page.mouse.wheel(0, 3000)
                page.wait_for_timeout(1000)
                dump(page, "partner_detail_scrolled")
                try_form(page, r"add provider user", "partner_add_provider_user_form")
        step("Partners: Add form and detail page", partners)

        def app_users():
            sidebar.open("App Users")
            try_form(page, r"add user", "app_users_add_form")
            sidebar.open("App Users")
            try_first_row(page, "app_user_detail")
        step("App Users: Add form and detail page", app_users)

        def break_glass():
            sidebar.open("Break Glass Users")
            try_form(page, r"add break glass", "break_glass_add_form")
        step("Break Glass: Add form", break_glass)

        def tips():
            sidebar.open("Relaxation Tips")
            try_form(page, r"^edit$", "relaxation_tip_edit_form")
        step("Relaxation Tips: Edit form", tips)

        browser.close()
    print(f"Done. Files in {OUT}")


if __name__ == "__main__":
    main()
