"""Phase C read-only and validation checks. Nothing here is saved:
validation tests use `block_writes`, which stops any save request and fails the test if the panel tried one."""
import re

import pytest
from playwright.sync_api import expect

from pages.app_users_page import AppUserFormPage, AppUsersListPage
from pages.other_pages import (AnalyticsPage, BreakGlassFormPage, ForgotPasswordPage, PasswordResetPage,
                               SettingsPage)
from pages.partners_page import PartnersListPage


# ---------- read-only ----------
@pytest.mark.smoke
def test_analytics_partner_filter_updates_figures(admin_page):
    name = PartnersListPage(admin_page).goto().usable_value("Partner Name")
    page = AnalyticsPage(admin_page).goto()
    expect(page.number_cards.first).to_be_visible()
    page.choose_partner(name)
    expect(page.partner_filter).to_contain_text(name)
    expect(page.number_cards.first).to_be_visible()
    expect(page.chart_heading).to_be_visible()


@pytest.mark.smoke
def test_password_reset_search_shows_user_details(admin_page, block_writes):
    """Find a user by email and show their details. 'Reset Password / OTP' is only checked, never clicked."""
    email = AppUsersListPage(admin_page).goto().usable_value("Email")
    page = PasswordResetPage(admin_page).goto()
    page.find_user(email).filter(has_text=email).first.click()
    expect(page.details_heading).to_be_visible()
    assert page.detail("Email") == email
    expect(page.reset_button).to_be_visible()
    block_writes.expect_none()


@pytest.mark.smoke
@pytest.mark.negative
def test_password_reset_unknown_email_shows_no_user(admin_page):
    page = PasswordResetPage(admin_page).goto()
    with admin_page.expect_response(lambda r: "/admin/users/search" in r.url):
        page.search.fill("zz-no-such-user-qa-auto@example.com")
    expect(page.suggestions).to_have_count(0)
    expect(page.details_heading).to_be_hidden()


@pytest.mark.smoke
@pytest.mark.negative
def test_forgot_password_validation(page):
    """No login needed. Only the form checks are tested; no reset email is requested."""
    fp = ForgotPasswordPage(page).goto()
    fp.continue_button.click()
    fp.expect_field_error("Please enter your email")
    fp.email.fill("not-an-email")
    fp.continue_button.click()
    expect(fp.field_errors().filter(has_text=re.compile("invalid", re.I)).or_(
        page.locator("input:invalid")).first).to_be_visible()
    fp.sign_in_link.click()
    expect(page).to_have_url(re.compile(r"/sign-in"))


# ---------- validation (saving is blocked) ----------
@pytest.mark.negative
def test_add_user_partner_is_required(admin_page, block_writes):
    form = AppUserFormPage(admin_page).goto()
    form.first_name.fill("QA-AUTO")
    form.last_name.fill("NoPartner")
    form.email.fill("qa.auto.nopartner@example.com")
    form.save()
    form.expect_field_error("You must select a partner.")
    form.expect_path("/users/new")
    block_writes.expect_none()


@pytest.mark.negative
def test_add_user_date_of_birth_wrong_format(admin_page, block_writes):
    form = AppUserFormPage(admin_page).goto()
    form.date_of_birth.fill("31-02-1990")
    form.save()
    form.expect_field_error("incorrect format")
    block_writes.expect_none()


@pytest.mark.negative
@pytest.mark.known_bug  # BUG-1 in rellax-qa-audit/05: future date of birth accepted (found 2026-12-15)
def test_add_user_future_date_of_birth_rejected(admin_page, block_writes):
    """A patient cannot be born in the future. Fails with 'Validation missing' if the panel tries to save."""
    partner = PartnersListPage(admin_page).goto().usable_value("Partner Name")
    form = AppUserFormPage(admin_page).goto()
    form.fill({"partner": partner, "first_name": "QA-AUTO", "last_name": "FutureDob",
               "email": "qa.auto.futuredob@example.com", "dob": "01-01-2099"})
    form.save()
    admin_page.wait_for_timeout(1000)  # give the form time to try a save, which would be blocked
    block_writes.expect_none()
    expect(form.field_errors().first).to_be_visible()


@pytest.mark.negative
def test_break_glass_end_before_start(admin_page, block_writes):
    form = BreakGlassFormPage(admin_page).goto()
    form.name.fill("QA-AUTO validation")
    form.start_time.fill("2030-01-01T10:00")
    form.end_time.fill("2030-01-01T09:00")
    form.reason.fill("QA-AUTO validation test - must not be saved")
    form.save_button.click()
    form.expect_field_error("Start time must be before end time")
    form.expect_field_error("End time must be after start time")
    block_writes.expect_none()


@pytest.mark.negative
def test_break_glass_partner_is_required(admin_page, block_writes):
    """User guide: Partner is required. Everything else is valid; the panel must not try to save."""
    form = BreakGlassFormPage(admin_page).goto()
    form.name.fill("QA-AUTO validation")
    form.start_time.fill("2030-01-01T09:00")
    form.end_time.fill("2030-01-01T10:00")
    form.reason.fill("QA-AUTO validation test - must not be saved")
    form.save_button.click()
    admin_page.wait_for_timeout(1000)
    block_writes.expect_none()
    form.expect_path("/admin/break-glass-users/new")


@pytest.mark.negative
def test_settings_password_mismatch(admin_page, block_writes):
    """Only the form check: the admin's password is never changed."""
    page = SettingsPage(admin_page).goto()
    page.current_password.fill("Not-The-Real-1!")
    page.new_password.fill("QaAuto-New-1!")
    page.confirm_password.fill("QaAuto-Other-2!")
    page.change_password_button.click()
    page.expect_field_error("Passwords don't match")
    block_writes.expect_none()


@pytest.mark.negative
@pytest.mark.known_bug  # BUG-1: Edit User also accepts a future date of birth (re-checked 2026-12-15)
def test_edit_user_future_date_of_birth_rejected(admin_page, block_writes):
    """Uses the shared QA app user. Saving is blocked, so the user is never changed."""
    users = AppUsersListPage(admin_page).goto()
    users.search("qa.auto.user.shared@example.com")
    if users.row_with("qa.auto.user.shared@example.com").count() == 0:
        pytest.skip("Shared QA app user not found: run RUN.bat -> 3 once")
    users.open_user_row(users.row_with("qa.auto.user.shared@example.com").first)
    admin_page.goto(admin_page.url.rstrip("/") + "/edit")
    form = AppUserFormPage(admin_page)
    expect(admin_page.get_by_role("heading", name="Edit User")).to_be_visible()
    if not form.phone.input_value():
        form.phone.fill("+12025550101")
    form.date_of_birth.fill("2100-12-31")
    form.save()
    admin_page.wait_for_timeout(1000)  # give the form time to try a save, which would be blocked
    block_writes.expect_none()
