"""Analytics, Relaxation Tips, Password Reset, Break Glass Users, Resources, Settings."""
import re

from playwright.sync_api import Page, expect

from .base_page import BasePage, ListPage


class AnalyticsPage(BasePage):
    PATH = "/analytics"

    def __init__(self, page: Page):
        super().__init__(page)
        self.partner_filter = page.get_by_role("combobox").filter(has_text=re.compile("Partner", re.I)).first
        self.chart_heading = page.get_by_role("heading", name="Referred User Stats")
        self.number_cards = page.get_by_role("heading").filter(has_text=re.compile(r"^\d[\d,]*$"))


class TipsPage(BasePage):
    PATH = "/tips"

    def __init__(self, page: Page):
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="Daily Relaxation Tips")
        self.yearly_heading = page.get_by_role("heading", name="Yearly Listing")
        self.date_input = page.locator("input[type=date]").first
        self.rows = page.locator("tbody tr")
        self.content = self.field("content")
        self.submit_button = page.get_by_role("button", name="Submit")

    def goto(self):
        super().goto()
        expect(self.rows.first).to_be_visible(timeout=20_000)
        return self

    def submit_and_wait(self):
        return self.click_and_wait_for_save(self.submit_button, "/v1/tips")

    def edit_row(self, index: int):
        row = self.rows.nth(index)
        date_text = row.locator("td").first.inner_text().strip()
        old = row.locator("td").nth(1).inner_text().strip()
        row.get_by_role("button", name="Edit").click()
        expect(self.content).to_be_visible()
        return date_text, old


class PasswordResetPage(BasePage):
    PATH = "/admin/password-reset"

    def __init__(self, page: Page):
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="Password Reset")
        self.search = page.get_by_placeholder("Search by email...")


class BreakGlassListPage(ListPage):
    PATH = "/admin/break-glass-users"
    LIST_API = "/v1/break-glass?"
    COLUMNS = ["Name", "Partner Name", "Reason", "Grant Period", "Active", "Email", "Actions"]

    def __init__(self, page: Page):
        super().__init__(page)
        self.add_button = page.get_by_role("button", name="Add Break Glass User")


class BreakGlassFormPage(BasePage):
    """Form is only opened and validated; a Break Glass record is never saved (approved incidents only)."""
    PATH = "/admin/break-glass-users/new"
    REQUIRED_ERRORS = ["Please enter a name", "Please enter an end time", "Please enter a reason"]

    def __init__(self, page: Page):
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="Add New Break Glass User")
        self.partner = page.get_by_role("combobox").filter(has_text="Select Partner")
        self.name = self.field("name")
        self.start_time = self.field("startTime")
        self.end_time = self.field("endTime")
        self.reason = self.field("reason")
        self.save_button = page.get_by_role("button", name="Save Break Glass User")
        self.cancel_button = page.get_by_role("button", name="Cancel")

    def goto(self):
        super().goto()
        expect(self.heading).to_be_visible()
        return self


class ResourcesPage(BasePage):
    PATH = "/resources"
    GUIDES = ["Partner Portal Guide", "Patient Guide"]


class SettingsPage(BasePage):
    """Read-only checks: this is the signed-in admin's own password and org-wide settings."""
    PATH = "/settings"

    def __init__(self, page: Page):
        super().__init__(page)
        self.current_password = self.field("oldPassword")
        self.new_password = self.field("newPassword")
        self.confirm_password = self.field("confirmPassword")
        self.change_password_button = page.get_by_role("button", name="Change Password")
        self.referral_code = self.field("referralCode")
        self.questionnaire = page.locator("[name='questionnaireId']")
