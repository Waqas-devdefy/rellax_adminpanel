"""Partner-role tests: what a Provider Manager and a Provider User can see and do.

The two test accounts belong to QA-AUTO-Partner-Shared. They are skipped until their logins are in .env
and saved (RUN.bat -> 8). More tests are added once the screens for these roles have been mapped.
"""
import pytest
from playwright.sync_api import expect

ROLE_PAGES = ["manager_page", "provider_page"]


@pytest.mark.roles
@pytest.mark.smoke
@pytest.mark.parametrize("role_page", ROLE_PAGES)
def test_role_can_log_in(role_page, request):
    page = request.getfixturevalue(role_page)
    page.goto("/")
    expect(page.get_by_role("button", name="Logout")).to_be_visible(timeout=30_000)
    expect(page).not_to_have_url("**/sign-in**")
