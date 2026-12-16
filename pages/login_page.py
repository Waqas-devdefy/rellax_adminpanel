import re
import time

import pyotp
from playwright.sync_api import Page, expect

from .base_page import BasePage

MFA_PATH = "/mfa/verify"
MFA_SETUP_PATH = "/mfa/setup"  # first login of a new account: "Set up Authenticator" with a QR code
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

    def login_as_admin(self, email: str, password: str, totp_secret: str = "", ask_code=None, timeout=30_000,
                       on_new_secret=None):
        """Full login (any role): email + password, then the 2FA code, then wait for the panel.

        The code is generated from totp_secret if given; otherwise ask_code() is called and must
        return the 6-digit code the person reads from their authenticator app.
        First login of a new account ("Set up Authenticator"): the setup key the login service sends
        is captured, given to on_new_secret(key) to be saved, and used to finish the setup.
        """
        secrets = []

        def capture(response):
            if "AssociateSoftwareToken" in (response.request.headers.get("x-amz-target") or ""):
                try:
                    secrets.append(response.json()["SecretCode"])
                except Exception:
                    pass

        self.page.on("response", capture)
        self.login(email, password)
        self.page.wait_for_url(lambda url: self.PATH not in url, timeout=timeout)
        # the app passes through "/" first, then shows 2FA setup, the 2FA code page, or the panel
        landed = (self.page.get_by_text("Set up Authenticator").or_(self.mfa_code)
                  .or_(self.page.get_by_role("button", name="Logout")))
        expect(landed.first).to_be_visible(timeout=timeout)
        if MFA_SETUP_PATH in self.page.url:
            if on_new_secret is None:
                raise RuntimeError("This account has no 2FA yet (Set up Authenticator page). "
                                   "Log it in once with tools/login_once.py --role <role> to set it up.")
            expect(self.page.get_by_text("Set up Authenticator")).to_be_visible()
            for _ in range(20):
                if secrets:
                    break
                self.page.wait_for_timeout(500)
            if not secrets:
                raise RuntimeError("Set up Authenticator page: setup key not received")
            totp_secret = secrets[-1]
            on_new_secret(totp_secret)
            self.page.get_by_role("button", name=re.compile("scanned it", re.I)).click()
            code_box = self.mfa_code.or_(self.page.locator("input[inputmode=numeric], input[autocomplete=one-time-code]"))
            expect(code_box.first).to_be_visible(timeout=timeout)
            if MFA_PATH not in self.page.url:  # code asked on the setup screen itself
                code_box.first.fill(totp_code(totp_secret))
                self.page.get_by_role("button", name=re.compile("complete setup|verify|confirm|submit|sign in", re.I)).first.click()
                self.page.wait_for_function(
                    "() => !location.pathname.startsWith('/mfa') || /Unable to Verify|invalid/i.test(document.body.innerText)",
                    timeout=timeout)
        if MFA_PATH in self.page.url:
            expect(self.mfa_code).to_be_visible()
            if not totp_secret and not ask_code:
                raise RuntimeError("Login asks for a 2FA code: set the TOTP_SECRET in .env or type the code when asked")
            tries = 2 if totp_secret else 3  # used or just expired: try the next code / ask again
            for left in range(tries - 1, -1, -1):
                if self._submit_code(totp_code(totp_secret) if totp_secret else ask_code(), timeout):
                    break
                if not left:
                    raise RuntimeError("2FA code rejected ('Unable to Verify'): wrong or expired code, "
                                       "or a code from a different account")
                if not totp_secret:
                    print(f"    Code not accepted. Wait for a NEW code and check it is for {email} ({left} tries left).")
        self.wait_until_logged_in(timeout)
        return self

    def _submit_code(self, code: str, timeout) -> bool:
        """Send one 2FA code. True = accepted, False = the panel says 'Unable to Verify'."""
        self.mfa_code.fill(code)
        with self.page.expect_response(  # wait for this answer, not for an old error still on screen
                lambda r: "cognito-idp" in r.url and r.request.method == "POST", timeout=timeout):
            self.mfa_verify.click()
        self.page.wait_for_function(
            "() => !location.pathname.startsWith('/mfa') || document.body.innerText.includes('Unable to Verify')",
            timeout=timeout)
        return MFA_PATH not in self.page.url

    def wait_until_logged_in(self, timeout=30_000):
        """Logged in = we are past both the sign-in page and the 2FA page."""
        self.page.wait_for_url(
            lambda url: self.PATH not in url and "/mfa/" not in url, timeout=timeout
        )

    def expect_error(self, message: str):
        expect(self.page.get_by_text(message)).to_be_visible()

    def expect_still_on_login(self):
        expect(self.page).to_have_url(re.compile(re.escape(self.PATH)))
