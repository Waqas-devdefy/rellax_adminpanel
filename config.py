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

# Safety: this suite is for staging only.
if "stage" not in BASE_URL:
    raise SystemExit(f"Refusing to run against {BASE_URL}: this suite is for staging only.")
