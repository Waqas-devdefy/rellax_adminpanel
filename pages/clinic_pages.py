"""Screens of a clinic login (Provider Manager, Provider User). The admin does not have these."""
from playwright.sync_api import expect

from .app_users_page import AppUserFormPage, AppUsersListPage
from .base_page import BasePage, ListPage

# Menu of both clinic roles; a Provider Manager also has "Provider Users"
COMMON_MENU = {"Study": "/study", "App Users": "/users", "Activations": "/transactions", "Analytics": "/analytics",
               "Notifications": "/notifications", "Resources": "/resources"}


class ClinicPage(BasePage):
    def expect_app_loaded(self):
        expect(self.page.get_by_role("link", name="Study")).to_be_visible(timeout=30_000)


class ClinicUsersPage(ClinicPage, AppUsersListPage):
    COLUMNS = [c for c in AppUsersListPage.COLUMNS if c != "Actions"]


class ClinicUserFormPage(ClinicPage, AppUserFormPage):
    pass


class ProviderUsersPage(ClinicPage, ListPage):
    PATH = "/partner-users"
    LIST_API = "/users?page="
    COLUMNS = ["Name", "Email", "Date Joined", "Role"]


class ProviderUserFormPage(ClinicPage):
    PATH = "/partner-users/new"

    def __init__(self, page):
        super().__init__(page)
        self.name = self.field("name")
        self.email = self.field("email")
        self.save_button = page.get_by_role("button", name="Save Provider User")
        self.cancel_button = page.get_by_role("button", name="Cancel")


class StudyPage(ClinicPage, ListPage):
    PATH = "/study"
    LIST_API = "/v1/studies/program/patients?"
    COLUMNS = ["Full Name / Email", "Study ID", "Study Status", "Consent", "Latest THI"]
