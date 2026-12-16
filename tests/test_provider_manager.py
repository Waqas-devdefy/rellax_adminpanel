"""Provider Manager (clinic manager, server role "partner-manager"): all clinic checks + managing the clinic's staff."""
import pytest

from pages.clinic_pages import COMMON_MENU
from tests.clinic_checks import ClinicChecks, StaffChecks

pytestmark = [pytest.mark.roles, pytest.mark.smoke]


@pytest.fixture
def clinic_page(manager_page):
    return manager_page


class TestProviderManager(StaffChecks, ClinicChecks):
    MENU = [*COMMON_MENU, "Provider Users"]
