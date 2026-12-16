"""Shared test setup.

Login: once per run. The session saved by RUN.bat -> 1 (tools/login_once.py) is reused; if it has ended,
the run logs in again (2FA code from ADMIN_TOTP_SECRET, or typed in the window) and saves the new session.

Each test gets its OWN browser tab, already logged in, so one failing test cannot break the next one.
When a test fails, reports/failures/<test>/ gets: screenshot.png, video.webm and trace.zip
(open a trace with: .venv\\Scripts\\playwright show-trace reports\\failures\\<test>\\trace.zip).
"""
import base64
import os
import re
import shutil

import pytest
from playwright.sync_api import expect

import config
import session_store
from pages.login_page import LoginPage, ask_code_in_terminal

FAILURES = config.REPORTS / "failures"
VIDEO_TMP = config.REPORTS / ".video_tmp"


def pytest_sessionstart(session):
    shutil.rmtree(FAILURES, ignore_errors=True)
    shutil.rmtree(VIDEO_TMP, ignore_errors=True)
    shutil.rmtree(config.REPORTS / "screenshots", ignore_errors=True)  # old layout


# ---------- roles: run and report in this order ----------
ROLE_OF_FILE = {"test_partner_owner": "partner", "test_provider_manager": "manager", "test_provider_user": "provider",
                "test_break_glass_role": "breakglass"}  # every other file tests the admin
ROLE_ORDER = list(config.ROLE_NAMES)


def _role_of(nodeid: str) -> str:
    return ROLE_OF_FILE.get(re.split(r"[\\/]", nodeid.split("::")[0])[-1].removesuffix(".py"), "admin")


def pytest_addoption(parser):
    parser.addoption("--only-role", choices=ROLE_ORDER, help="run the tests of one role only")


def pytest_collection_modifyitems(config, items):
    """Order: Admin, Partner (owner), Provider Manager, Provider User, Break Glass. Logout ends the saved session, so it is last."""
    only = config.getoption("--only-role")
    if only:
        config.hook.pytest_deselected(items=[i for i in items if _role_of(i.nodeid) != only])
        items[:] = [i for i in items if _role_of(i.nodeid) == only]
    items.sort(key=lambda i: (i.get_closest_marker("logout") is not None, ROLE_ORDER.index(_role_of(i.nodeid))))


def pytest_html_results_table_header(cells):
    cells.insert(1, '<th class="sortable" data-column-type="role">Role</th>')


def pytest_html_results_table_row(report, cells):
    role = _role_of(report.nodeid)
    cells.insert(1, f'<td class="col-role">{ROLE_ORDER.index(role) + 1}. {config.ROLE_NAMES[role]}</td>')


def pytest_terminal_summary(terminalreporter):
    """One line per role, and why anything was skipped."""
    stats = terminalreporter.stats
    count = lambda kind, role: sum(_role_of(r.nodeid) == role for r in stats.get(kind, []))
    terminalreporter.section("RESULT BY ROLE")
    for role in ROLE_ORDER:
        passed, skipped = count("passed", role), count("skipped", role)
        failed = count("failed", role) + count("error", role)
        if passed + failed + skipped:
            terminalreporter.write_line(
                f"  {config.ROLE_NAMES[role]:<18} {passed:>3} passed  {failed:>3} failed  {skipped:>3} skipped")
    reasons = {r.longrepr[2].removeprefix("Skipped: ") for r in stats.get("skipped", [])
               if isinstance(r.longrepr, tuple)}
    for reason in sorted(reasons):
        terminalreporter.write_line(f"  Skipped because: {reason}")


# ---------- browser settings ----------
@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args, pytestconfig):
    headed = pytestconfig.getoption("--headed", default=False)
    return {**browser_type_launch_args, "headless": config.HEADLESS and not headed}


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "base_url": config.BASE_URL, "viewport": {"width": 1440, "height": 900}}


def _logged_in(browser, context_args) -> bool:
    """Open the panel with the saved session and see whether it lands inside or on the login page."""
    context = session_store.new_context(browser, **context_args)
    page = context.new_page()
    try:
        page.goto("/partners")
        inside = page.get_by_role("link", name="Partners")
        outside = page.get_by_test_id("email")
        expect(inside.or_(outside).first).to_be_visible(timeout=30_000)
        return inside.is_visible()
    finally:
        context.close()


# ---------- login once per run ----------
@pytest.fixture(scope="session")
def admin_login(browser, browser_context_args, pytestconfig):
    if not config.HAS_CREDENTIALS:
        pytest.skip(config.MISSING_LOGIN)
    if session_store.STATE.exists() and _logged_in(browser, browser_context_args):
        return

    def ask_code():
        if os.environ.get("PYTEST_XDIST_WORKER"):  # parallel browsers cannot ask you for a code
            raise RuntimeError("the saved login has ended. Log in first: RUN.bat -> 1, "
                               "or .venv\\Scripts\\python tools\\login_once.py")
        capture = pytestconfig.pluginmanager.getplugin("capturemanager")
        capture.suspend_global_capture(in_=True)  # show the prompt in the window
        try:
            print("\nThe saved login has ended - logging in again.")
            return ask_code_in_terminal()
        finally:
            capture.resume_global_capture()

    context = browser.new_context(**browser_context_args)
    page = context.new_page()
    try:
        LoginPage(page).open().login_as_admin(
            config.ADMIN_EMAIL, config.ADMIN_PASSWORD, config.ADMIN_TOTP_SECRET, ask_code)
        expect(page.get_by_role("link", name="Partners")).to_be_visible(timeout=30_000)
        session_store.save(context, page)
    except Exception as exc:
        config.REPORTS.mkdir(exist_ok=True)
        page.screenshot(path=str(config.REPORTS / "login_failed.png"))
        pytest.exit(f"Admin login failed: {exc}. See reports/login_failed.png", returncode=1)
    finally:
        context.close()


# ---------- partner roles (Provider Manager / Provider User) ----------
def _role_context(role, browser, browser_context_args):
    """Logged-in context for a partner role. Skips (does not fail) when that login is not set up yet."""
    who, prefix = config.ROLE_NAMES[role], config.ROLE_ENV[role]
    if not config.has_login(role):
        pytest.skip(f"{who} login not set up: fill {prefix}_EMAIL / {prefix}_PASSWORD in .env")
    me = session_store.who_is_logged_in(browser, role, **browser_context_args)
    if not me:
        email, password, secret = config.ACCOUNTS[role]
        if not secret:
            pytest.skip(f"{who} saved login has ended: log in with RUN.bat -> 8")
        context = browser.new_context(**browser_context_args)
        page = context.new_page()
        LoginPage(page).open().login_as_admin(email, password, secret)
        expect(page.get_by_role("button", name="Logout")).to_be_visible(timeout=30_000)
        session_store.save(context, page, role)
        context.close()
        me = session_store.who_is_logged_in(browser, role, **browser_context_args) or {"role": None}
    problem = config.wrong_role(role, me["role"])
    if problem:
        pytest.skip(problem)
    context = session_store.new_context(browser, role, **browser_context_args)
    context.set_default_timeout(20_000)
    return context


@pytest.fixture(scope="session")
def partner_context(browser, browser_context_args):
    context = _role_context("partner", browser, browser_context_args)
    yield context
    context.close()


@pytest.fixture
def partner_page(partner_context):
    """The owner gets a "HIPAA BAA Pending" pop-up and first-time tips; close them whenever they cover the page.
    The agreement is never signed."""
    page = partner_context.new_page()
    for name in ("Continue Without Access", "Done"):
        page.add_locator_handler(page.get_by_role("button", name=name, exact=True), lambda button: button.click())
    yield page
    page.close()


@pytest.fixture(scope="session")
def manager_context(browser, browser_context_args):
    context = _role_context("manager", browser, browser_context_args)
    yield context
    context.close()


@pytest.fixture(scope="session")
def provider_context(browser, browser_context_args):
    context = _role_context("provider", browser, browser_context_args)
    yield context
    context.close()


@pytest.fixture(scope="session")
def breakglass_context(browser, browser_context_args):
    context = _role_context("breakglass", browser, browser_context_args)
    yield context
    context.close()


@pytest.fixture
def breakglass_page(breakglass_context):
    page = breakglass_context.new_page()
    yield page
    page.close()


@pytest.fixture
def manager_page(manager_context):
    page = manager_context.new_page()
    yield page
    page.close()


@pytest.fixture
def provider_page(provider_context):
    page = provider_context.new_page()
    yield page
    page.close()


# ---------- one logged-in browser per run, a fresh tab for every test ----------
@pytest.fixture(scope="session")
def admin_context(admin_login, browser, browser_context_args):
    """Shares login storage and the browser cache, so each new tab opens the panel quickly."""
    extra = {}
    if config.RECORD_VIDEO:
        VIDEO_TMP.mkdir(parents=True, exist_ok=True)
        extra["record_video_dir"] = str(VIDEO_TMP)
    context = session_store.new_context(browser, **browser_context_args, **extra)
    context.set_default_timeout(20_000)
    if config.RECORD_TRACE:
        context.tracing.start(screenshots=True, snapshots=True, sources=False)
    yield context
    if config.RECORD_TRACE:
        context.tracing.stop()
    context.close()
    shutil.rmtree(VIDEO_TMP, ignore_errors=True)


@pytest.fixture
def admin_page(admin_context, request):
    """A new tab for this test only: a dialog or error left by one test cannot affect the next."""
    if config.RECORD_TRACE:
        admin_context.tracing.start_chunk()
    page = admin_context.new_page()
    yield page

    rep = getattr(request.node, "rep_call", None)
    failed = rep is not None and rep.failed
    folder = FAILURES / _safe(request.node.nodeid)
    if failed:
        folder.mkdir(parents=True, exist_ok=True)
    if config.RECORD_TRACE:
        admin_context.tracing.stop_chunk(path=str(folder / "trace.zip") if failed else None)
    video = page.video
    page.close()
    if video:
        try:
            if failed:
                video.save_as(str(folder / "video.webm"))
            video.delete()
        except Exception:
            pass


class WriteBlocker:
    """Stops every save request (POST/PUT/PATCH/DELETE) to the panel's server in this tab.
    Validation tests use it: if the panel tries to save when it should not, nothing is saved
    and `attempts` shows the request, so the test can fail with 'validation missing'."""

    def __init__(self, page):
        self.attempts: list[str] = []
        page.route("**/api-stage.rellax.co/**", self._handle)

    def _handle(self, route):
        if route.request.method == "GET":
            route.continue_()
        else:
            if "/users/me/onboarding" in route.request.url:  # "tip seen" note the panel sends by itself
                route.fulfill(status=200, content_type="application/json",
                              headers={"Access-Control-Allow-Origin": "*"}, body="{}")
                return
            self.attempts.append(f"{route.request.method} {route.request.url.split('?')[0].split('rellax.co')[-1]}")
            # answer as a refused save, so the panel shows this message instead of a "Failed to fetch" page
            route.fulfill(status=400, content_type="application/json", headers={"Access-Control-Allow-Origin": "*"},
                          body='{"statusCode":400,"message":"Blocked by QA automation - nothing was saved"}')

    def expect_none(self):
        assert not self.attempts, (
            "VALIDATION MISSING (app bug, not a test problem): the panel accepted wrong input and tried to save it. "
            f"The test blocked the save, so nothing was created on staging. Request: {self.attempts}")


@pytest.fixture
def block_writes(admin_page) -> WriteBlocker:
    return WriteBlocker(admin_page)


@pytest.fixture
def breakglass_blocked(breakglass_page) -> WriteBlocker:
    """Break Glass tests only look: any save they would trigger is stopped."""
    return WriteBlocker(breakglass_page)


@pytest.fixture
def clinic_blocked(clinic_page) -> WriteBlocker:
    """Clinic-role tests never save anything.
    clinic_page is defined in each clinic test file (owner, manager or provider login)."""
    return WriteBlocker(clinic_page)


def _safe(nodeid: str) -> str:
    return re.sub(r"[^\w.-]", "_", nodeid.split("::", 1)[-1])[:120]


# ---------- remember the result + screenshot into the HTML report ----------
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call":
        item.rep_call = report
    if report.when != "call" or not report.failed:
        return
    page = next((item.funcargs[n] for n in ("clinic_page", "breakglass_page", "admin_page", "page")
                 if item.funcargs.get(n) is not None), None)
    if page is None or page.is_closed():
        return
    folder = FAILURES / _safe(item.nodeid)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        png = page.screenshot(path=str(folder / "screenshot.png"), full_page=True)
    except Exception:
        return
    html = item.config.pluginmanager.getplugin("html")
    if html:
        extras = getattr(report, "extras", [])
        extras.append(html.extras.png(base64.b64encode(png).decode()))
        extras.append(html.extras.url(page.url))
        extras.append(html.extras.text(f"Video + trace: reports/failures/{folder.name}/", name="Evidence"))
        report.extras = extras
