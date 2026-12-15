"""Checks that are the same for both clinic roles. Not a test file by itself: test_provider_manager.py and
test_provider_user.py run all of these with their own login (fixture clinic_page).

The accounts work in a clinic that other testers use, so saving is always blocked (fixture clinic_blocked):
"save" tests check that the panel sends the right request, and nothing is stored.
Never clicked: Extend Subscription, Invite to study, Pause / Remove, Export, Mark all read, Change Password (filled).
"""
import re

import pytest
from playwright.sync_api import expect

from pages.app_users_page import AppUserDetailPage, AppUsersListPage
from pages.clinic_pages import COMMON_MENU, ClinicPage, ClinicUserFormPage, ClinicUsersPage, StudyPage

NOT_IN_MENU = ["Partners", "Relaxation Tips", "Password Reset", "Break Glass Users"]
REFUSED = ["/partners", "/tips", "/admin/break-glass-users"]                                   # server says 403
SENT_BACK = ["/admin/password-reset", "/partners/new", "/admin/break-glass-users/new"]         # back to /users
NEW_USER = {"first_name": "QA-AUTO", "last_name": "Blocked", "email": "qa.auto.blocked@example.com",
            "phone": "+12025550199", "dob": "15-06-1985"}


def saved_request(page, button, path):
    """Press Save and return the data the panel tries to send (the blocker stops it)."""
    with page.expect_request(lambda r: path in r.url and r.method == "POST") as info:
        button.click()
    return info.value.post_data_json


class ClinicChecks:
    MENU = list(COMMON_MENU)      # menu items this role must see
    HIDDEN: list[str] = []        # extra menu items this role must not see

    @pytest.fixture(autouse=True)
    def _nothing_saved(self, clinic_blocked):
        """Switch the save blocker on for every test."""

    # ---------- login, menu and access ----------
    def test_lands_on_app_users_with_clinic_menu(self, clinic_page):
        clinic_page.goto("/")
        expect(clinic_page).to_have_url(re.compile(r"/users$"), timeout=30_000)
        for item in self.MENU:
            expect(clinic_page.get_by_role("link", name=re.compile(f"^{item}"))).to_be_visible()
        for item in NOT_IN_MENU + self.HIDDEN:
            expect(clinic_page.get_by_role("link", name=item, exact=True)).to_have_count(0)

    @pytest.mark.parametrize("item", COMMON_MENU)
    def test_menu_opens_page(self, clinic_page, item):
        clinic = ClinicPage(clinic_page).goto()
        clinic_page.get_by_role("link", name=re.compile(f"^{item}")).click()
        clinic.expect_path(COMMON_MENU[item])
        clinic.expect_no_crash()

    @pytest.mark.parametrize("path", REFUSED)
    def test_admin_pages_are_refused(self, clinic_page, path):
        with clinic_page.expect_response(lambda r: "api-stage" in r.url and r.status == 403, timeout=30_000):
            clinic_page.goto(path)
        expect(clinic_page.get_by_text("Unauthorized")).to_be_visible()

    @pytest.mark.parametrize("path", SENT_BACK)
    def test_admin_only_screens_send_back_to_users(self, clinic_page, path):
        clinic_page.goto(path)
        expect(clinic_page).to_have_url(re.compile(r"/users$"), timeout=30_000)

    # ---------- app users (patients) ----------
    def test_user_list_and_search(self, clinic_page):
        users = ClinicUsersPage(clinic_page).goto()
        users.expect_columns()
        expect(users.export_button).to_have_count(0)
        email = users.usable_value("Email")
        users.search(email)
        expect(users.row_with(email).first).to_be_visible()

    def test_user_details(self, clinic_page):
        users = ClinicUsersPage(clinic_page).goto()
        email = users.usable_value("Email")
        detail: AppUserDetailPage = users.open_user_row(users.row_with(email).first)
        detail.expect_fields()
        assert detail.value("Email") == email
        for name in ["Delete", "Block", "Reset Password / OTP"]:
            expect(clinic_page.get_by_role("button", name=name, exact=True)).to_have_count(0)

    def test_cannot_open_edit_user(self, clinic_page):
        users = ClinicUsersPage(clinic_page).goto()
        href = users.rows.first.locator("a").first.get_attribute("href")
        clinic_page.goto(href + "/edit")
        expect(clinic_page).to_have_url(re.compile(r"/users$"), timeout=30_000)

    def test_patient_of_another_clinic_is_refused(self, admin_page, clinic_page):
        """The shared QA app user belongs to QA-AUTO-Partner-Shared, not to this clinic."""
        email = "qa.auto.user.shared@example.com"
        admin_users = AppUsersListPage(admin_page).goto()
        admin_users.search(email)
        if admin_users.row_with(email).count() == 0:
            pytest.skip("Shared QA app user not found: run RUN.bat -> 3 once")
        admin_users.open_user_row(admin_users.row_with(email).first)
        user_path = re.search(r"/users/\d+", admin_page.url).group(0)

        users = ClinicUsersPage(clinic_page).goto()
        users.search(email)
        expect(users.row_with(email)).to_have_count(0)
        clinic_page.goto(user_path)
        expect(clinic_page.get_by_text("PATIENT_NOT_IN_PARTNER_ORG")).to_be_visible(timeout=30_000)
        expect(clinic_page.get_by_role("heading", name="User Details")).to_have_count(0)

    @pytest.mark.negative
    def test_add_user_required_fields(self, clinic_page, clinic_blocked):
        form = ClinicUserFormPage(clinic_page).goto()
        form.save()
        for text in form.REQUIRED_ERRORS:
            form.expect_field_error(text)
        clinic_blocked.expect_none()

    def test_add_user_sends_correct_data(self, clinic_page):
        form = ClinicUserFormPage(clinic_page).goto()
        expect(form.partner).to_have_count(0)  # no partner choice: patients go to the own clinic
        sent = saved_request(clinic_page, form.fill(NEW_USER).save_button, "/patient-users")
        assert (sent["firstName"], sent["lastName"], sent["email"], sent["phoneNumber"]) == (
            NEW_USER["first_name"], NEW_USER["last_name"], NEW_USER["email"], NEW_USER["phone"])
        assert sent["dateOfBirth"].startswith("1985-06-15")

    @pytest.mark.known_bug  # BUG-1 also for this role (found 2026-12-15)
    def test_add_user_future_date_of_birth_rejected(self, clinic_page, clinic_blocked):
        form = ClinicUserFormPage(clinic_page).goto()
        form.fill({**NEW_USER, "dob": "01-01-2099"}).save()
        clinic_page.wait_for_timeout(1000)  # give the form time to try a save, which would be blocked
        clinic_blocked.expect_none()

    # ---------- study ----------
    def test_study_list_and_search(self, clinic_page):
        study = StudyPage(clinic_page).goto()
        study.expect_columns()
        study_id = study.usable_value("Study ID")
        study.search(study_id)
        expect(study.row_with(study_id).first).to_be_visible()

    def test_study_patient_details(self, clinic_page):
        study = StudyPage(clinic_page).goto()
        study_id = study.usable_value("Study ID")
        study.row_with(study_id).first.locator("td").first.click()
        expect(clinic_page).to_have_url(re.compile(r"/study/\d+$"))
        expect(clinic_page.get_by_text("Patient Info")).to_be_visible()
        expect(clinic_page.get_by_text(study_id, exact=True)).to_be_visible()

    def test_add_to_study_form_opens(self, clinic_page, clinic_blocked):
        StudyPage(clinic_page).goto()
        clinic_page.get_by_role("button", name="Add to study").click()
        expect(clinic_page).to_have_url(re.compile(r"/study/new$"))
        expect(clinic_page.get_by_text("Add Patient to Study")).to_be_visible()
        expect(clinic_page.get_by_role("button", name="Invite to study")).to_be_visible()
        clinic_blocked.expect_none()

    # ---------- the other clinic screens ----------
    def test_activations(self, clinic_page):
        clinic_page.goto("/transactions")
        for heading in ["Quota Information", "Assigned Users"]:
            expect(clinic_page.get_by_role("heading", name=heading)).to_be_visible(timeout=30_000)
        expect(clinic_page.locator("thead th")).to_have_text(["User", "Status", "Started", "Expires", "View Details"])

    def test_analytics(self, clinic_page):
        with clinic_page.expect_response(lambda r: "/analytics/summary" in r.url, timeout=30_000) as reply:
            clinic_page.goto("/analytics")
        assert reply.value.ok
        for label in ["Today", "Monthly", "Quarterly", "Referred User Stats"]:
            expect(clinic_page.get_by_text(label, exact=True).first).to_be_visible()

    def test_notifications(self, clinic_page, clinic_blocked):
        with clinic_page.expect_response(lambda r: "/v1/notifications?" in r.url, timeout=30_000) as reply:
            clinic_page.goto("/notifications")
        assert reply.value.ok
        expect(clinic_page.get_by_role("button", name="Mark all read")).to_be_visible()
        clinic_blocked.expect_none()  # opening the page must not mark anything

    def test_settings(self, clinic_page, clinic_blocked):
        clinic_page.goto("/settings")
        for heading in ["Account Settings", "General Settings", "Notification Settings"]:
            expect(clinic_page.get_by_role("heading", name=heading)).to_be_visible(timeout=30_000)
        clinic_page.get_by_role("button", name="Change Password").click()  # empty: must be refused
        ClinicPage(clinic_page).expect_field_error("Password must be at least 6 characters long")
        clinic_blocked.expect_none()
