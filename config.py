"""Reads settings from the .env file (see .env.example)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

BASE_URL = os.getenv("BASE_URL", "https://stage.rellax.co").rstrip("/")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "").strip()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
ADMIN_TOTP_SECRET = os.getenv("ADMIN_TOTP_SECRET", "").replace(" ", "").upper()
if ADMIN_TOTP_SECRET in ("", "YOURKEY"):
    ADMIN_TOTP_SECRET = ""  # no key: the login asks you to type the 6-digit code instead
HEADLESS = os.getenv("HEADLESS", "1") != "0"
# Evidence kept for failed tests (set to 0 in .env to make runs faster)
RECORD_VIDEO = os.getenv("RECORD_VIDEO", "1") != "0"
RECORD_TRACE = os.getenv("RECORD_TRACE", "1") != "0"

REPORTS = ROOT / "reports"

HAS_CREDENTIALS = bool(ADMIN_EMAIL and ADMIN_PASSWORD)
# With ADMIN_TOTP_SECRET the 2FA code is generated automatically; without it you type it once per run.
AUTO_2FA = bool(ADMIN_TOTP_SECRET)
MISSING_LOGIN = "fill ADMIN_EMAIL and ADMIN_PASSWORD in .env"



def _secret(name: str) -> str:
    value = os.getenv(name, "").replace(" ", "").upper()
    return "" if value in ("", "YOURKEY") or "<" in value else value  # "<setup key>" = not filled in


# Logins per role: (email, password, 2FA key). "admin" is the platform admin above.
ACCOUNTS = {
    "admin": (ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_TOTP_SECRET),
    "partner": (os.getenv("PARTNER_OWNER_EMAIL", "").strip(), os.getenv("PARTNER_OWNER_PASSWORD", ""),
                _secret("PARTNER_OWNER_TOTP_SECRET")),
    "manager": (os.getenv("PROVIDER_MANAGER_EMAIL", "").strip(), os.getenv("PROVIDER_MANAGER_PASSWORD", ""),
                _secret("PROVIDER_MANAGER_TOTP_SECRET")),
    "provider": (os.getenv("PROVIDER_USER_EMAIL", "").strip(), os.getenv("PROVIDER_USER_PASSWORD", ""),
                 _secret("PROVIDER_USER_TOTP_SECRET")),
    "breakglass": (os.getenv("BREAK_GLASS_EMAIL", "").strip(), os.getenv("BREAK_GLASS_PASSWORD", ""),
                   _secret("BREAK_GLASS_TOTP_SECRET")),
}
ROLE_ENV = {"admin": "ADMIN", "partner": "PARTNER_OWNER", "manager": "PROVIDER_MANAGER", "provider": "PROVIDER_USER", "breakglass": "BREAK_GLASS"}
ROLE_NAMES = {"admin": "Admin", "partner": "Partner (owner)", "manager": "Provider Manager", "provider": "Provider User",
              "breakglass": "Break Glass user"}
# What the server calls each role (GET /v1/users/me -> role). Used to catch an account saved under the wrong role.
SERVER_ROLES = {"admin": "admin", "partner": "partner", "manager": "partner-manager", "provider": "partner-user",
                "breakglass": "break-glass-user"}


def wrong_role(role: str, server_role: str | None) -> str:
    """Message when the account in .env has another role than its place says; empty when it is right."""
    if server_role in (None, SERVER_ROLES[role]):
        return ""
    real = next((ROLE_NAMES[r] for r, s in SERVER_ROLES.items() if s == server_role), server_role)
    return (f"WRONG ACCOUNT: {ROLE_ENV[role]}_EMAIL in .env ({ACCOUNTS[role][0]}) is a {real}, "
            f"not a {ROLE_NAMES[role]}. Put a real {ROLE_NAMES[role]} account there.")


def has_login(role: str) -> bool:
    email, password, _ = ACCOUNTS[role]
    return bool(email and password)


# Safety: this suite is for staging only.
if "stage" not in BASE_URL:
    raise SystemExit(f"Refusing to run against {BASE_URL}: this suite is for staging only.")
