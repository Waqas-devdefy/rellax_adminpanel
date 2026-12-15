"""Provider User (clinic staff, server role "partner-user"): all clinic checks, but no access to the clinic's staff."""
import re

import pytest
from playwright.sync_api import expect

from tests.clinic_checks import ClinicChecks

pytestmark = [pytest.mark.roles, pytest.mark.smoke]


@pytest.fixture
def clinic_page(provider_page):
    return provider_page


class TestProviderUser(ClinicChecks):
    HIDDEN = ["Provider Users"]


# ---------- only a manager may see or add provider users ----------
def test_provider_users_list_is_refused(clinic_page, clinic_blocked):
    with clinic_page.expect_response(lambda r: "api-stage" in r.url and r.status == 403, timeout=30_000):
        clinic_page.goto("/partner-users")
    expect(clinic_page.get_by_text("Unauthorized")).to_be_visible()


def test_add_provider_user_sends_back_to_users(clinic_page, clinic_blocked):
    clinic_page.goto("/partner-users/new")
    expect(clinic_page).to_have_url(re.compile(r"/users$"), timeout=30_000)
