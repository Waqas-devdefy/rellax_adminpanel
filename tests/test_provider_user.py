"""Provider User (clinic staff, server role "partner-user").

Needs a REAL Provider User account in PROVIDER_USER_* (.env). An account with another role is refused with a clear
message, so a Provider Manager can never be tested here by mistake.
"""
import pytest
from playwright.sync_api import expect

pytestmark = [pytest.mark.roles, pytest.mark.smoke]


def test_provider_user_lands_on_app_users(provider_page):
    provider_page.goto("/")
    expect(provider_page.get_by_test_id("header-search")).to_be_visible(timeout=30_000)
    expect(provider_page.get_by_role("link", name="App Users")).to_be_visible()
    expect(provider_page.get_by_role("link", name="Partners", exact=True)).to_have_count(0)
