"""S1-S3: login and logout. Wrong-login tests use a made-up example.com address, never a real account."""
import pytest
import re

from playwright.sync_api import expect

SIGN_IN = re.compile(r"/sign-in")

from pages.login_page import LoginPage
from pages.sidebar import Sidebar

FAKE_EMAIL = "qa-auto-nouser@example.com"


@pytest.mark.smoke
@pytest.mark.login
def test_login_page_loads(page):
    login = LoginPage(page).open()
    expect(login.password).to_be_visible()
    expect(login.login_button).to_be_enabled()
    expect(login.forgot_password).to_be_visible()


@pytest.mark.smoke
@pytest.mark.negative
def test_login_empty_fields_shows_errors(page):
    login = LoginPage(page).open()
    login.login_button.click()
    login.expect_error("Please enter your email")
    login.expect_error("Please enter your password")
    login.expect_still_on_login()


@pytest.mark.smoke
@pytest.mark.negative
def test_login_invalid_email_format(page):
    login = LoginPage(page).open()
    login.login("not-an-email", "anything")
    login.expect_error("Invalid email address")
    login.expect_still_on_login()


@pytest.mark.smoke
@pytest.mark.negative
def test_login_wrong_credentials(page):
    login = LoginPage(page).open()
    login.login(FAKE_EMAIL, "WrongPass123!")
    login.expect_error("Unable to Authenticate. Please try again")
    login.expect_still_on_login()


@pytest.mark.smoke
@pytest.mark.login
def test_login_valid_admin(admin_page):
    admin_page.goto("/partners")
    expect(admin_page).not_to_have_url(SIGN_IN)
    Sidebar(admin_page).expect_visible("Partners")


@pytest.mark.smoke
@pytest.mark.login
@pytest.mark.logout
def test_logout(admin_page):
    """Runs last (see conftest): logging out ends the shared admin session."""
    sidebar = Sidebar(admin_page)
    sidebar.goto()
    sidebar.logout()
    admin_page.wait_for_url(SIGN_IN, timeout=20_000)
    admin_page.goto("/")  # after logout the panel must not open again
    expect(admin_page).to_have_url(SIGN_IN, timeout=20_000)
