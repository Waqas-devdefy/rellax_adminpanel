import re

from playwright.sync_api import Page, expect

from .base_page import EMPTY_STATE, BasePage, ListPage


class PartnersListPage(ListPage):
    PATH = "/partners"
    LIST_API = "/v1/partners?"
    COLUMNS = ["Partner Name", "Location", "Email", "Phone", "Date Joined", "Referral Code",
               "Plan", "Active", "Referred", "Actions"]

    def __init__(self, page: Page):
        super().__init__(page)
        self.title = page.get_by_test_id("partner-page-title")
        self.add_button = page.get_by_role("button", name="Add Partner")

    def open_partner_row(self, row) -> "PartnerDetailPage":
        row.locator("a").first.click()
        return PartnerDetailPage(self.page).wait()

    def open_partner(self, name: str) -> "PartnerDetailPage":
        self.search(name)
        row = self.row_with(name).first
        expect(row).to_be_visible(timeout=15_000)
        return self.open_partner_row(row)


class PartnerFormPage(BasePage):
    PATH = "/partners/new"
    REQUIRED_ERRORS = ["Please enter a name", "Please enter a location", "Invalid email address",
                       "Please enter a phone number", "Invalid URL"]  # "Invalid URL" = logo missing

    def __init__(self, page: Page):
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="Add New Partner")
        self.name = self.field("name")
        self.referral_code = self.field("referralCode")
        self.location = self.field("location")
        self.email = self.field("email")
        self.phone = self.field("phone")
        self.logo = page.locator("input[type=file]").first  # logo is an image upload
        self.save_button = page.get_by_role("button", name="Save Partner")
        self.cancel_button = page.get_by_role("button", name="Cancel")

    def goto(self):
        super().goto()
        expect(self.heading).to_be_visible()
        return self

    def fill(self, data: dict):
        self.name.fill(data["name"])
        self.location.fill(data["location"])
        self.email.fill(data["email"])
        self.phone.fill(data["phone"])
        if data.get("logo"):
            # the logo uploads as soon as it is chosen; Save before it finishes is silently ignored
            with self.page.expect_response(lambda r: "/partners/upload" in r.url and r.request.method == "POST") as up:
                self.logo.set_input_files(data["logo"])
            assert up.value.ok, f"logo upload failed: HTTP {up.value.status}"
            # the preview switches to the uploaded file once the form has stored its URL
            expect(self.page.locator(".bg-cover[style*='amazonaws']").first).to_be_attached()
        return self

    def save(self):
        self.save_button.click()

    def save_and_wait(self):
        """Save Partner and wait for the server to create it."""
        return self.click_and_wait_for_save(self.save_button, "/v1/partners")


class PartnerDetailPage(BasePage):
    SECTIONS = ["Partner Settings", "Access and plan", "Patient experience", "Research", "Sponsorship",
                "Referred Users", "Currently Supported Users", "Partner Users"]

    def __init__(self, page: Page):
        super().__init__(page)
        self.title = page.get_by_test_id("partner-details-page-title")
        self.referral_code = self.field("referralCode")
        self.plan = page.locator("[name='planId']")
        self.home_screen = page.get_by_role("combobox", name="Patient Home Screen")
        self.save_home_screen = page.get_by_role("button", name="Save patient home screen")
        self.questionnaire = page.locator("[name='questionnaireId']")
        self.add_provider_user_button = page.get_by_role("button", name="Add Provider User")
        # icon-only save buttons right after each field (they have no accessible name)
        self.save_referral_code = self.referral_code.locator("xpath=following::button[1]")
        self.save_plan = self.plan.locator("xpath=following::button[1]")
        self.save_questionnaire = self.questionnaire.locator("xpath=following::button[1]")
        self.customize_theme_button = page.get_by_role("button", name="Customize Theme")
        self.dialog = page.get_by_role("dialog")

    def wait(self):
        expect(self.title).to_be_visible(timeout=20_000)
        expect(self.referral_code).to_be_visible(timeout=20_000)  # partner data loaded
        return self

    def expect_sections(self):
        for name in self.SECTIONS:
            expect(self.page.get_by_role("heading", name=name, exact=True)).to_be_visible()

    def expect_identity(self, *texts: str):
        for t in texts:
            expect(self.page.get_by_role("heading", name=t, exact=True).first).to_be_visible()

    # ---- theme ----
    def open_theme(self):
        self.customize_theme_button.click()
        dialog = self.page.get_by_role("dialog", name="Customize Partner Theme")
        expect(dialog).to_be_visible()
        return dialog

    def theme_color(self, dialog, label: str):
        return dialog.get_by_role("textbox", name=re.compile(rf"^{re.escape(label)}", re.I))

    # ---- provider users ----
    def partner_users_section(self):
        heading = self.page.get_by_role("heading", name="Partner Users", exact=True)
        return heading.locator("xpath=ancestor::*[.//table or .//p[contains(., 'No results')]][1]")

    def partner_users_rows(self):
        return self.partner_users_section().locator("tbody tr")

    def open_add_provider_user(self):
        self.add_provider_user_button.click()
        expect(self.dialog.get_by_role("heading", name="Add New Provider User")).to_be_visible()
        return self.dialog

    def add_provider_user(self, name: str, email: str):
        d = self.open_add_provider_user()
        d.locator("[name='name']").fill(name)
        d.locator("[name='email']").fill(email)
        d.get_by_role("button", name="Create User").click()
        return d
