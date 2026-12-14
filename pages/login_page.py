import re
import time

import pyotp
from playwright.sync_api import Page, expect

from .base_page import BasePage

MFA_PATH = "/mfa/verify"
_last_totp_step = None  # an authenticator code is accepted only once, so never reuse one


def ask_code_in_terminal() -> str:
    """Ask the person running the tests for the 6-digit code from their authenticator app."""
    while True:
        code = input("\n>>> Enter the 6-digit code from your authenticator app: ").strip().replace(" ", "")
        if len(code) == 6 and code.isdigit():
            return code
        print("    That is not 6 digits, try again.")


def totp_code(secret: str) -> str:
    """Current 6-digit authenticator code. Waits for a fresh code if this one was already used
    or expires in under 5 seconds (so it doesn't run out while we type it)."""
    global _last_totp_step
    totp = pyotp.TOTP(secret)
    while True:
        now = time.time()
        step = int(now // totp.interval)
        if step != _last_totp_step and totp.interval - (now % totp.interval) > 5:
            _last_totp_step = step
            return totp.at(now)
        time.sleep(1)


class LoginPage(BasePage):
    PATH = "/sign-in"

    def __init__(self, page: Page):
        super().__init__(page)
        self.email = page.get_by_test_id("email")
        self.password = page.get_by_test_id("password")
        self.login_button = page.get_by_role("button", name="Login")
        self.forgot_password = page.get_by_role("link", name="Forgot password?")
        self.mfa_heading = page.get_by_role("heading", name="Two-Factor Authentication")
        self.mfa_code = page.get_by_placeholder("Enter 6-digit code")
        self.mfa_verify = page.get_by_role("button", name="Verify and Sign In")

    def open(self):
        self.page.goto(self.PATH)
        expect(self.email).to_be_visible(timeout=30_000)  # app shows a splash screen first
        return self

    def login(self, email: str, password: str):
        """Fill email + password and press Login (first step only)."""
        self.email.fill(email)
        self.password.fill(password)
        self.login_button.click()
        return self

    def login_as_admin(self, email: str, password: str, totp_secret: str = "", ask_code=None, timeout=30_000):
        """Full admin login: email + password, then the 2FA code, then wait for the panel.

        The code is generated from totp_secret if given; otherwise ask_code() is called and must
        return the 6-digit code the person reads from their authenticator app.
        """
        self.login(email, password)
        self.page.wait_for_url(lambda url: self.PATH not in url, timeout=timeout)
        if MFA_PATH in self.page.url:
            expect(self.mfa_code).to_be_visible()
            if totp_secret:
                code = totp_code(totp_secret)
            elif ask_code:
                code = ask_code()
            else:
                raise RuntimeError("Login asks for a 2FA code: set ADMIN_TOTP_SECRET or type the code when asked")
            self.mfa_code.fill(code)
            self.mfa_verify.click()
            rejected = self.page.get_by_text("Unable to Verify")
            self.page.wait_for_function(
                "() => !location.pathname.startsWith('/mfa') || document.body.innerText.includes('Unable to Verify')",
                timeout=timeout,
            )
            if rejected.is_visible():
                raise RuntimeError("2FA code rejected ('Unable to Verify'): wrong or expired code")
        self.wait_until_logged_in(timeout)
        return self

    def wait_until_logged_in(self, timeout=30_000):
        """Logged in = we are past both the sign-in page and the 2FA page."""
        self.page.wait_for_url(
            lambda url: self.PATH not in url and MFA_PATH not in url, timeout=timeout
        )

    def expect_error(self, message: str):
        expect(self.page.get_by_text(message)).to_be_visible()

    def expect_still_on_login(self):
        expect(self.page).to_have_url(re.compile(re.escape(self.PATH)))
