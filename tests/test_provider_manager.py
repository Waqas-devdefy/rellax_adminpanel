"""Provider Manager (clinic manager, server role "partner-manager"): all clinic checks + managing the clinic's staff."""
import pytest
from playwright.sync_api import expect

from pages.clinic_pages import COMMON_MENU, ProviderUserFormPage, ProviderUsersPage
from tests.clinic_checks import ClinicChecks, saved_request

pytestmark = [pytest.mark.roles, pytest.mark.smoke]


@pytest.fixture
def clinic_page(manager_page):
    return manager_page


class TestProviderManager(ClinicChecks):
    MENU = [*COMMON_MENU, "Provider Users"]


# ---------- provider users (clinic staff) ----------
def test_provider_user_list_and_search(clinic_page, clinic_blocked):
    staff = ProviderUsersPage(clinic_page).goto()
    staff.expect_columns()
    for row in staff.rows.all():
        assert staff.cell(row, "Role") in ("Provider User", "Provider Manager")
    email = staff.usable_value("Email")
    staff.search(email)
    expect(staff.row_with(email).first).to_be_visible()


@pytest.mark.negative
def test_add_provider_user_required_fields(clinic_page, clinic_blocked):
    form = ProviderUserFormPage(clinic_page).goto()
    form.save_button.click()
    form.expect_field_error("Please enter a name")
    form.expect_field_error("Invalid email address")
    clinic_blocked.expect_none()


def test_add_provider_user_sends_correct_data(clinic_page, clinic_blocked):
    form = ProviderUserFormPage(clinic_page).goto()
    form.name.fill("QA-AUTO Blocked")
    form.email.fill("qa.auto.blocked@example.com")
    sent = saved_request(clinic_page, form.save_button, "/users")
    assert sent == {"name": "QA-AUTO Blocked", "email": "qa.auto.blocked@example.com"}


def test_add_provider_user_cancel(clinic_page, clinic_blocked):
    form = ProviderUserFormPage(clinic_page).goto()
    form.name.fill("QA-AUTO Cancelled")
    form.cancel_button.click()
    form.expect_path("/partner-users")
    clinic_blocked.expect_none()


def test_provider_users_opens_from_menu(clinic_page, clinic_blocked):
    staff = ProviderUsersPage(clinic_page)
    clinic_page.goto("/")
    clinic_page.get_by_role("link", name="Provider Users").click()
    staff.expect_path("/partner-users")
    staff.wait_for_rows()
    staff.expect_no_crash()
