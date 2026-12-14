"""App Users list, search, paging, user detail and Add User form (read-only + validation).
Export is never clicked (patient data)."""
import pytest
from playwright.sync_api import expect

from pages.app_users_page import AppUserDetailPage, AppUserFormPage, AppUsersListPage


@pytest.fixture
def users(admin_page):
    return AppUsersListPage(admin_page).goto()


@pytest.mark.smoke
def test_app_users_list_columns(users):
    users.expect_columns()
    expect(users.add_button).to_be_visible()
    expect(users.export_button).to_be_visible()


@pytest.mark.smoke
def test_app_users_search_by_email(users):
    email = users.usable_value("Email")
    users.search(email)
    expect(users.row_with(email).first).to_be_visible()


@pytest.mark.smoke
@pytest.mark.negative
def test_app_users_search_no_match(users):
    users.search("zz-no-such-user-qa-auto@example.com")
    users.expect_no_results()


@pytest.mark.smoke
def test_app_users_pagination(users):
    if not users.next_button.is_enabled():
        pytest.skip("Only one page of users")
    first = users.usable_value("Email")
    users.next_page()
    expect(users.row_with(first)).to_have_count(0)
    users.prev_page()
    expect(users.row_with(first).first).to_be_visible()


@pytest.mark.smoke
def test_app_user_detail_page(users):
    row = users.usable_row("Email")
    email = users.cell(row, "Email")
    detail = users.open_user_row(row)
    detail.expect_fields()
    assert detail.value("Email") == email
    detail.expect_no_crash()


@pytest.mark.smoke
def test_add_user_form_fields_and_cancel(users):
    users.add_button.click()
    form = AppUserFormPage(users.page)
    expect(form.heading).to_be_visible()
    for f in (form.partner, form.first_name, form.last_name, form.email, form.phone,
              form.date_of_birth, form.hearing_assistance, form.home_screen):
        expect(f).to_be_visible()
    form.cancel_button.click()
    form.expect_path("/users")


@pytest.mark.negative
def test_add_user_empty_shows_required_errors(admin_page):
    form = AppUserFormPage(admin_page).goto()
    form.save()
    for msg in form.REQUIRED_ERRORS:
        form.expect_field_error(msg)
    form.expect_path("/users/new")


@pytest.mark.negative
def test_add_user_invalid_email(admin_page):
    form = AppUserFormPage(admin_page).goto()
    form.first_name.fill("QA-AUTO")
    form.last_name.fill("Invalid")
    form.email.fill("not-an-email")
    form.save()
    form.expect_browser_rejects(form.email)
    form.expect_path("/users/new")
