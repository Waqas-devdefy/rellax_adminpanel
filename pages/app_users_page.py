from playwright.sync_api import Page, expect

from .base_page import BasePage, ListPage


class AppUsersListPage(ListPage):
    PATH = "/users"
    LIST_API = "/v1/users?"
    COLUMNS = ["Full Name", "Email", "Date of Birth", "Date Joined", "Subscription Expiry",
               "Hearing Device", "Initial Score", "Latest Score", "Actions"]

    def __init__(self, page: Page):
        super().__init__(page)
        self.add_button = page.get_by_role("button", name="Add User")
        self.export_button = page.get_by_role("button", name="Export")  # never clicked: patient data

    def open_user_row(self, row) -> "AppUserDetailPage":
        row.locator("a").first.click()
        return AppUserDetailPage(self.page).wait()


class AppUserFormPage(BasePage):
    PATH = "/users/new"
    REQUIRED_ERRORS = ["Please enter a first name", "Please enter a last name", "Invalid email address"]

    def __init__(self, page: Page):
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="Add New Patient User")
        self.partner = page.get_by_role("combobox").filter(has_text="Select Partner")
        self.first_name = self.field("firstName")
        self.last_name = self.field("lastName")
        self.email = self.field("email")
        self.phone = self.field("phoneNumber")
        self.date_of_birth = self.field("dateOfBirth")
        self.hearing_assistance = page.get_by_role("switch")
        self.home_screen = page.get_by_role("combobox", name="Patient Home Screen")
        self.save_button = page.get_by_role("button", name="Save User")
        self.cancel_button = page.get_by_role("button", name="Cancel")

    def goto(self):
        super().goto()
        expect(self.heading).to_be_visible()
        return self

    def fill(self, data: dict):
        if data.get("partner"):
            self.choose(self.partner, data["partner"])
        self.first_name.fill(data["first_name"])
        self.last_name.fill(data["last_name"])
        self.email.fill(data["email"])
        if data.get("phone"):
            self.phone.fill(data["phone"])
        if data.get("dob"):
            self.date_of_birth.fill(data["dob"])
        if data.get("hearing_assistance"):
            self.hearing_assistance.click()
            expect(self.hearing_assistance).to_have_attribute("aria-checked", "true")
        if data.get("home_screen"):
            self.choose(self.home_screen, data["home_screen"])
        return self

    def save(self):
        self.save_button.click()

    def save_and_wait(self):
        return self.click_and_wait_for_save(self.save_button, "/patient-users")  # POST /v1/partners/<id>/patient-users


class AppUserDetailPage(BasePage):
    FIELDS = ["Name", "Email", "Date of Birth", "Joined Date", "Subscription Expiry", "Referred By",
              "Patient Home Screen"]

    def __init__(self, page: Page):
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="User Details")

    def wait(self):
        expect(self.heading).to_be_visible(timeout=20_000)
        return self

    def paragraph_after(self, label: str) -> str:
        """Value shown under a small label such as 'Hearing Aid Usage'."""
        return self.page.locator(f"p:text-is('{label}') + p").first.inner_text().strip()

    def value(self, term: str) -> str:
        return self.page.locator(f"dt:text-is('{term}') + dd").first.inner_text().strip()

    def expect_fields(self):
        for term in self.FIELDS:
            expect(self.page.locator(f"dt:text-is('{term}')").first).to_be_visible()
        for h in ["Test Result History", "RTA History"]:
            expect(self.page.get_by_role("heading", name=h)).to_be_visible()
