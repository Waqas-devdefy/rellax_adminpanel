"""Break Glass (emergency access) user: may only look at the patients of its own partner.

Every test here only looks: saving is blocked (fixture breakglass_blocked). Skipped until the
BREAK_GLASS_* login is in .env (RUN.bat -> 1 logs it in; its 2FA key is saved automatically).
"""
import re

import pytest
from playwright.sync_api import expect

from pages.app_users_page import AppUsersListPage

pytestmark = [pytest.mark.roles, pytest.mark.smoke]

UNAUTHORIZED = ["/partners", "/analytics", "/tips", "/admin/break-glass-users"]          # server says 403
SENT_BACK = ["/admin/password-reset", "/resources", "/settings", "/users/new", "/partners/new",
             "/admin/break-glass-users/new"]                                           # app returns to /users
ADMIN_MENU = ["Partners", "Analytics", "Relaxation Tips", "Password Reset", "Break Glass Users", "Resources"]


def open_users(page, need_patient=True) -> AppUsersListPage:
    users = AppUsersListPage(page)
    with page.expect_response(lambda r: "/v1/users?" in r.url, timeout=30_000):
        page.goto("/users")
    users.wait_for_rows()
    if need_patient and users.rows.count() == 0:
        pytest.skip("The Break Glass user's clinic has no patients yet, so there is nothing to check")
    return users


def test_lands_on_app_users_with_only_that_menu(breakglass_page, breakglass_blocked):
    breakglass_page.goto("/")
    expect(breakglass_page).to_have_url(re.compile(r"/users$"), timeout=30_000)
    expect(breakglass_page.get_by_role("link", name="App Users")).to_be_visible()
    expect(breakglass_page.get_by_role("button", name="Logout")).to_be_visible()
    for item in ADMIN_MENU:
        expect(breakglass_page.get_by_role("link", name=item, exact=True)).to_have_count(0)
    expect(breakglass_page.get_by_role("button", name="Settings")).to_have_count(0)
    breakglass_blocked.expect_none()


def test_user_list_is_read_only(breakglass_page, breakglass_blocked):
    users = open_users(breakglass_page)
    expect(breakglass_page.get_by_role("columnheader")).to_have_text(
        ["Full Name", "Email", "Date of Birth", "Date Joined", "Subscription Expiry", "Hearing Device",
         "Initial Score", "Latest Score"])
    for name in ["Add User", "Export"]:
        expect(breakglass_page.get_by_role("button", name=name)).to_have_count(0)
    expect(breakglass_page.get_by_placeholder("Search User")).to_be_visible()
    breakglass_blocked.expect_none()


def test_search_finds_own_patient(breakglass_page, breakglass_blocked):
    open_users(breakglass_page)
    email = breakglass_page.locator("tbody tr").first.locator("td").nth(1).inner_text().strip()
    with breakglass_page.expect_response(lambda r: "/v1/users?" in r.url):
        breakglass_page.get_by_placeholder("Search User").fill(email)
    expect(breakglass_page.locator("tbody tr").filter(has_text=email).first).to_be_visible()
    breakglass_blocked.expect_none()


def test_can_open_own_patient_details(breakglass_page, breakglass_blocked):
    open_users(breakglass_page)
    breakglass_page.locator("tbody tr a").first.click()
    expect(breakglass_page.get_by_role("heading", name="User Details")).to_be_visible(timeout=30_000)
    for h in ["Test Result History", "RTA History"]:
        expect(breakglass_page.get_by_role("heading", name=h)).to_be_visible()
    for name in ["Edit", "Delete", "Block", "Reset Password / OTP"]:
        expect(breakglass_page.get_by_role("button", name=name, exact=True)).to_have_count(0)
    breakglass_blocked.expect_none()


@pytest.mark.parametrize("path", UNAUTHORIZED)
def test_admin_pages_are_refused(breakglass_page, breakglass_blocked, path):
    with breakglass_page.expect_response(lambda r: "api-stage" in r.url and r.status == 403, timeout=30_000):
        breakglass_page.goto(path)
    expect(breakglass_page.get_by_text("Unauthorized")).to_be_visible()
    breakglass_blocked.expect_none()


@pytest.mark.parametrize("path", SENT_BACK)
def test_admin_only_screens_send_back_to_users(breakglass_page, breakglass_blocked, path):
    breakglass_page.goto(path)
    expect(breakglass_page).to_have_url(re.compile(r"/users$"), timeout=30_000)
    breakglass_blocked.expect_none()


def test_patient_of_another_partner_is_refused(admin_page, breakglass_page, breakglass_blocked):
    """The shared QA app user belongs to QA-AUTO-Partner-Shared, not to the Break Glass user's partner."""
    admin_users = AppUsersListPage(admin_page).goto()
    admin_users.search("qa.auto.user.shared@example.com")
    if admin_users.row_with("qa.auto.user.shared@example.com").count() == 0:
        pytest.skip("Shared QA app user not found: run RUN.bat -> 3 once")
    admin_users.open_user_row(admin_users.row_with("qa.auto.user.shared@example.com").first)
    user_path = re.search(r"/users/\d+", admin_page.url).group(0)

    open_users(breakglass_page, need_patient=False)  # not in its list...
    with breakglass_page.expect_response(lambda r: "/v1/users?" in r.url):
        breakglass_page.get_by_placeholder("Search User").fill("qa.auto.user.shared")
    expect(breakglass_page.locator("tbody tr").filter(has_text="qa.auto.user.shared")).to_have_count(0)
    breakglass_page.goto(user_path)  # ...and not by typing its address either
    expect(breakglass_page.get_by_text("PATIENT_NOT_IN_PARTNER_ORG")).to_be_visible(timeout=30_000)
    expect(breakglass_page.get_by_role("heading", name="User Details")).to_have_count(0)
    breakglass_blocked.expect_none()


def test_edit_page_gives_no_form(breakglass_page, breakglass_blocked):
    open_users(breakglass_page)
    href = breakglass_page.locator("tbody tr a").first.get_attribute("href")
    with breakglass_page.expect_response(lambda r: re.search(r"/v1/users/\d+$", r.url.split("?")[0])):
        breakglass_page.goto(href + "/edit")
    breakglass_page.wait_for_timeout(1500)  # give the form time to appear if it were allowed
    expect(breakglass_page.get_by_role("button", name="Save User")).to_have_count(0)
    expect(breakglass_page.locator("[name=firstName]")).to_have_count(0)
    breakglass_blocked.expect_none()
