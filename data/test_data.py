"""Synthetic test data. Every record starts with QA-AUTO- and uses @example.com (never delivered)."""
import random
import time
from pathlib import Path

PREFIX = "QA-AUTO"
LOGO_FILE = str(Path(__file__).with_name("qa_logo.png"))  # 64x64 teal square


def stamp() -> str:
    return time.strftime("%m%d%H%M%S") + str(random.randint(10, 99))


def fake_phone(s: str) -> str:
    """US 202-555-01xx: reserved for fiction, valid format, nobody's real number."""
    return "+12025550" + s[-2:].rjust(3, "1")


def partner(s: str | None = None) -> dict:
    s = s or stamp()
    return {"name": f"{PREFIX}-Partner-{s}", "location": "QA Test City", "email": f"qa.auto.partner.{s}@example.com",
            "phone": fake_phone(s), "logo": LOGO_FILE}


def app_user(partner_name: str | None = None, s: str | None = None) -> dict:
    s = s or stamp()
    return {"partner": partner_name, "first_name": f"{PREFIX}", "last_name": f"User-{s}",
            "email": f"qa.auto.user.{s}@example.com", "phone": fake_phone(s), "dob": "01-01-1990"}


def provider_user(s: str | None = None) -> dict:
    s = s or stamp()
    return {"name": f"{PREFIX} Provider {s}", "email": f"qa.auto.provider.{s}@example.com"}
