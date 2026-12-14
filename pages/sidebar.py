"""Left navigation menu: 7 links plus Settings and Logout buttons."""
import re

from playwright.sync_api import Page, expect

from .base_page import BasePage

MENU_PATHS = {
    "Partners": "/partners",
    "App Users": "/users",
    "Analytics": "/analytics",
    "Relaxation Tips": "/tips",
    "Password Reset": "/admin/password-reset",
    "Break Glass Users": "/admin/break-glass-users",
    "Resources": "/resources",
    "Settings": "/settings",
}
MENU_ITEMS = list(MENU_PATHS)


class Sidebar(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)

    def item(self, name: str):
        exact = re.compile(rf"^\s*{re.escape(name)}\s*$")
        return self.page.get_by_role("link", name=exact).or_(
            self.page.get_by_role("button", name=exact)
        ).first

    def open(self, name: str):
        self.item(name).click()
        if name in MENU_PATHS:
            self.expect_path(MENU_PATHS[name])

    def expect_visible(self, name: str):
        expect(self.item(name)).to_be_visible()

    def logout(self):
        self.item("Logout").click()
