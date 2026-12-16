"""Partner (clinic owner, server role "partner"): all clinic checks + staff + the owner-only BAA and study settings.

The BAA is a legal agreement: tests only look at it and never sign. Its pop-up is closed with "Continue Without Access".
"""
import re

import pytest
from playwright.sync_api import expect

from pages.clinic_pages import COMMON_MENU, ClinicPage, ClinicUserFormPage, ClinicUsersPage
from tests.clinic_checks import ClinicChecks, StaffChecks, open_with_rows

pytestmark = [pytest.mark.roles, pytest.mark.smoke]


@pytest.fixture
def clinic_page(partner_page):
    return partner_page


class TestPartnerOwner(StaffChecks, ClinicChecks):
    MENU = [*COMMON_MENU, "Provider Users", "BAA"]
    STAFF_COLUMNS = [*StaffChecks.STAFF_COLUMNS, "Actions"]
    USER_COLUMNS = [*ClinicUsersPage.COLUMNS, "Actions"]
    test_cannot_open_edit_user = None  # an owner MAY edit patients, see test_edit_patient_sends_correct_data


def test_edit_patient_sends_correct_data(clinic_page, clinic_blocked):
    """Change the last name and press Save; the save is stopped, so the patient never really changes."""
    users = open_with_rows(ClinicUsersPage(clinic_page), "patients")
    href = users.rows.first.locator("a").first.get_attribute("href")
    clinic_page.goto(href + "/edit")
    expect(clinic_page.get_by_role("heading", name="Edit User")).to_be_visible(timeout=30_000)
    form = ClinicUserFormPage(clinic_page)
    expect(form.first_name).not_to_have_value("")
    form.last_name.fill("Changed")
    # Edit requires a phone and a date of birth, although Add does not (BUG-5 in the findings file)
    if not form.phone.input_value():
        form.phone.fill("+12025550101")
    if not form.date_of_birth.input_value():
        form.date_of_birth.fill("1985-06-15")
    with clinic_page.expect_request(lambda r: r.method == "PUT" and href in r.url) as info:
        form.save()
    assert info.value.post_data_json["lastName"] == "Changed"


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
