"""Partner (clinic owner, server role "partner"): all clinic checks + staff + the owner-only BAA and study settings.

The BAA is a legal agreement: tests only look at it and never sign. Its pop-up is closed with "Continue Without Access".
"""
import re

import pytest
from playwright.sync_api import expect

from pages.clinic_pages import COMMON_MENU, ClinicPage
from tests.clinic_checks import ClinicChecks, StaffChecks

pytestmark = [pytest.mark.roles, pytest.mark.smoke]


@pytest.fixture
def clinic_page(partner_page):
    return partner_page


class TestPartnerOwner(StaffChecks, ClinicChecks):
    MENU = [*COMMON_MENU, "Provider Users", "BAA"]
    STAFF_COLUMNS = [*StaffChecks.STAFF_COLUMNS, "Actions"]
    test_cannot_open_edit_user = None  # not known yet if an owner may edit patients: check once the clinic has one


def test_baa_opens_from_menu(clinic_page, clinic_blocked):
    clinic = ClinicPage(clinic_page).goto()
    clinic_page.get_by_role("link", name="BAA").click()
    expect(clinic_page).to_have_url(re.compile(r"/agreements"))
    clinic.expect_no_crash()
    clinic_blocked.expect_none()


def test_settings_has_owner_options(clinic_page, clinic_blocked):
    clinic_page.goto("/settings")
    for heading in ["Study program", "Practice Site Code", "Study assessments"]:
        expect(clinic_page.get_by_role("heading", name=heading)).to_be_visible(timeout=30_000)
    expect(clinic_page.get_by_role("button", name="Save patient home screen")).to_be_visible()
    clinic_blocked.expect_none()
