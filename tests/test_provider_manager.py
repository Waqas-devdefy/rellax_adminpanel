"""Provider Manager (clinic manager, server role "partner-manager").

The account works in a clinic that other testers use, so saving is always blocked (fixture manager_blocked):
"save" tests check that the panel sends the right request, and nothing is stored.
Never clicked: Extend Subscription, Invite to study, Pause / Remove, Export, Mark all read, Change Password.
"""
import re

import pytest
from playwright.sync_api import expect

from pages.app_users_page import AppUserDetailPage, AppUsersListPage
from pages.clinic_pages import (CLINIC_MENU, ClinicPage, ClinicUserFormPage, ClinicUsersPage, ProviderUserFormPage,
                                ProviderUsersPage, StudyPage)

pytestmark = [pytest.mark.roles, pytest.mark.smoke]

ADMIN_MENU = ["Partners", "Relaxation Tips", "Password Reset", "Break Glass Users"]
REFUSED = ["/partners", "/tips", "/admin/break-glass-users"]                                   # server says 403
SENT_BACK = ["/admin/password-reset", "/partners/new", "/admin/break-glass-users/new"]         # back to /users
NEW_USER = {"first_name": "QA-AUTO", "last_name": "Blocked", "email": "qa.auto.blocked@example.com",
            "phone": "+12025550199", "dob": "15-06-1985"}


@pytest.fixture(autouse=True)
def _nothing_saved(manager_blocked):
    """Switch the save blocker on for every test in this file."""


def saved_request(page, button, path):
    """Press Save and return the data the panel tries to send (the blocker stops it)."""
    with page.expect_request(lambda r: path in r.url and r.method == "POST") as info:
        button.click()
    return info.value.post_data_json


# ---------- login, menu and access ----------
def test_lands_on_app_users_with_clinic_menu(manager_page):
    manager_page.goto("/")
    expect(manager_page).to_have_url(re.compile(r"/users$"), timeout=30_000)
    for item in CLINIC_MENU:
        expect(manager_page.get_by_role("link", name=re.compile(f"^{item}"))).to_be_visible()
    for item in ADMIN_MENU:
        expect(manager_page.get_by_role("link", name=item, exact=True)).to_have_count(0)


@pytest.mark.parametrize("item", CLINIC_MENU)
def test_menu_opens_page(manager_page, item):
    clinic = ClinicPage(manager_page).goto()
    manager_page.get_by_role("link", name=re.compile(f"^{item}")).click()
    clinic.expect_path(CLINIC_MENU[item])
    clinic.expect_no_crash()


@pytest.mark.parametrize("path", REFUSED)
def test_admin_pages_are_refused(manager_page, path):
    with manager_page.expect_response(lambda r: "api-stage" in r.url and r.status == 403, timeout=30_000):
        manager_page.goto(path)
    expect(manager_page.get_by_text("Unauthorized")).to_be_visible()


@pytest.mark.parametrize("path", SENT_BACK)
def test_admin_only_screens_send_back_to_users(manager_page, path):
    manager_page.goto(path)
    expect(manager_page).to_have_url(re.compile(r"/users$"), timeout=30_000)


# ---------- app users (patients) ----------
def test_user_list_and_search(manager_page):
    users = ClinicUsersPage(manager_page).goto()
    users.expect_columns()
    expect(users.export_button).to_have_count(0)
    email = users.usable_value("Email")
    users.search(email)
    expect(users.row_with(email).first).to_be_visible()


def test_user_details(manager_page):
    users = ClinicUsersPage(manager_page).goto()
    email = users.usable_value("Email")
    detail: AppUserDetailPage = users.open_user_row(users.row_with(email).first)
    detail.expect_fields()
    assert detail.value("Email") == email
    for name in ["Delete", "Block", "Reset Password / OTP"]:
        expect(manager_page.get_by_role("button", name=name, exact=True)).to_have_count(0)


def test_cannot_open_edit_user(manager_page):
    users = ClinicUsersPage(manager_page).goto()
    href = users.rows.first.locator("a").first.get_attribute("href")
    manager_page.goto(href + "/edit")
    expect(manager_page).to_have_url(re.compile(r"/users$"), timeout=30_000)


def test_patient_of_another_clinic_is_refused(admin_page, manager_page):
    """The shared QA app user belongs to QA-AUTO-Partner-Shared, not to this manager's clinic."""
    email = "qa.auto.user.shared@example.com"
    admin_users = AppUsersListPage(admin_page).goto()
    admin_users.search(email)
    if admin_users.row_with(email).count() == 0:
        pytest.skip("Shared QA app user not found: run RUN.bat -> 3 once")
    admin_users.open_user_row(admin_users.row_with(email).first)
    user_path = re.search(r"/users/\d+", admin_page.url).group(0)

    users = ClinicUsersPage(manager_page).goto()
    users.search(email)
    expect(users.row_with(email)).to_have_count(0)
    manager_page.goto(user_path)
    expect(manager_page.get_by_text("PATIENT_NOT_IN_PARTNER_ORG")).to_be_visible(timeout=30_000)
    expect(manager_page.get_by_role("heading", name="User Details")).to_have_count(0)


@pytest.mark.negative
def test_add_user_required_fields(manager_page, manager_blocked):
    form = ClinicUserFormPage(manager_page).goto()
    form.save()
    for text in form.REQUIRED_ERRORS:
        form.expect_field_error(text)
    manager_blocked.expect_none()


def test_add_user_sends_correct_data(manager_page):
    form = ClinicUserFormPage(manager_page).goto()
    expect(form.partner).to_have_count(0)  # a manager adds patients to the own clinic only
    sent = saved_request(manager_page, form.fill(NEW_USER).save_button, "/patient-users")
    assert (sent["firstName"], sent["lastName"], sent["email"], sent["phoneNumber"]) == (
        NEW_USER["first_name"], NEW_USER["last_name"], NEW_USER["email"], NEW_USER["phone"])
    assert sent["dateOfBirth"].startswith("1985-06-15")


@pytest.mark.known_bug  # BUG-1 also for this role (found 2026-12-15)
def test_manager_add_user_future_date_of_birth_rejected(manager_page, manager_blocked):
    form = ClinicUserFormPage(manager_page).goto()
    form.fill({**NEW_USER, "dob": "01-01-2099"}).save()
    manager_page.wait_for_timeout(1000)  # give the form time to try a save, which would be blocked
    manager_blocked.expect_none()


# ---------- provider users (clinic staff) ----------
def test_provider_user_list_and_search(manager_page):
    staff = ProviderUsersPage(manager_page).goto()
    staff.expect_columns()
    for row in staff.rows.all():
        assert staff.cell(row, "Role") in ("Provider User", "Provider Manager")
    email = staff.usable_value("Email")
    staff.search(email)
    expect(staff.row_with(email).first).to_be_visible()


@pytest.mark.negative
def test_add_provider_user_required_fields(manager_page, manager_blocked):
    form = ProviderUserFormPage(manager_page).goto()
    form.save_button.click()
    form.expect_field_error("Please enter a name")
    form.expect_field_error("Invalid email address")
    manager_blocked.expect_none()


def test_add_provider_user_sends_correct_data(manager_page):
    form = ProviderUserFormPage(manager_page).goto()
    form.name.fill("QA-AUTO Blocked")
    form.email.fill("qa.auto.blocked@example.com")
    sent = saved_request(manager_page, form.save_button, "/users")
    assert sent == {"name": "QA-AUTO Blocked", "email": "qa.auto.blocked@example.com"}


def test_add_provider_user_cancel(manager_page, manager_blocked):
    form = ProviderUserFormPage(manager_page).goto()
    form.name.fill("QA-AUTO Cancelled")
    form.cancel_button.click()
    form.expect_path("/partner-users")
    manager_blocked.expect_none()


# ---------- study ----------
def test_study_list_and_search(manager_page):
    study = StudyPage(manager_page).goto()
    study.expect_columns()
    study_id = study.usable_value("Study ID")
    study.search(study_id)
    expect(study.row_with(study_id).first).to_be_visible()


def test_study_patient_details(manager_page):
    study = StudyPage(manager_page).goto()
    study_id = study.usable_value("Study ID")
    study.row_with(study_id).first.locator("td").first.click()
    expect(manager_page).to_have_url(re.compile(r"/study/\d+$"))
    expect(manager_page.get_by_text("Patient Info")).to_be_visible()
    expect(manager_page.get_by_text(study_id, exact=True)).to_be_visible()


def test_add_to_study_form_opens(manager_page, manager_blocked):
    StudyPage(manager_page).goto()
    manager_page.get_by_role("button", name="Add to study").click()
    expect(manager_page).to_have_url(re.compile(r"/study/new$"))
    expect(manager_page.get_by_text("Add Patient to Study")).to_be_visible()
    expect(manager_page.get_by_role("button", name="Invite to study")).to_be_visible()
    manager_blocked.expect_none()


# ---------- the other clinic screens ----------
def test_activations(manager_page):
    manager_page.goto("/transactions")
    for heading in ["Quota Information", "Assigned Users"]:
        expect(manager_page.get_by_role("heading", name=heading)).to_be_visible(timeout=30_000)
    expect(manager_page.locator("thead th")).to_have_text(["User", "Status", "Started", "Expires", "View Details"])


def test_analytics(manager_page):
    with manager_page.expect_response(lambda r: "/analytics/summary" in r.url, timeout=30_000) as reply:
        manager_page.goto("/analytics")
    assert reply.value.ok
    for label in ["Today", "Monthly", "Quarterly", "Referred User Stats"]:
        expect(manager_page.get_by_text(label, exact=True).first).to_be_visible()


def test_notifications(manager_page, manager_blocked):
    with manager_page.expect_response(lambda r: "/v1/notifications?" in r.url, timeout=30_000) as reply:
        manager_page.goto("/notifications")
    assert reply.value.ok
    expect(manager_page.get_by_role("button", name="Mark all read")).to_be_visible()
    manager_blocked.expect_none()  # opening the page must not mark anything


def test_settings(manager_page, manager_blocked):
    manager_page.goto("/settings")
    for heading in ["Account Settings", "General Settings", "Notification Settings"]:
        expect(manager_page.get_by_role("heading", name=heading)).to_be_visible(timeout=30_000)
    manager_page.get_by_role("button", name="Change Password").click()  # empty: must be refused
    ClinicPage(manager_page).expect_field_error("Password must be at least 6 characters long")
    manager_blocked.expect_none()
