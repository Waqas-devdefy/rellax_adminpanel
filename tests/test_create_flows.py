"""Create and update flows. WRITES TO STAGING, but only new QA-AUTO-* records
(emails @example.com, phones 202-555-01xx). Not in the quick run:

    .venv\\Scripts\\pytest -m "create or update"          (or RUN.bat -> 3)

Each test can run on its own: the QA partner and QA provider user are created the first time a test
needs them (fixtures below) and then shared by the rest of the run.
Excluded on purpose: password reset, PHI access, block/sponsor/payment, export, break glass, settings.
"""
import re

import pytest
from playwright.sync_api import expect

from data import test_data
from pages.app_users_page import AppUserFormPage, AppUsersListPage
from pages.other_pages import TipsPage
from pages.partners_page import PartnerFormPage, PartnersListPage

RUN = test_data.stamp()
pytestmark = pytest.mark.xdist_group("qa_writes")  # parallel runs keep these together, in order


# ---------- shared QA records (created once per run, on first use) ----------
@pytest.fixture(scope="session")
def qa_records():
    return {}


@pytest.fixture
def qa_partner(admin_page, qa_records) -> dict:
    if "partner" not in qa_records:
        data = test_data.partner(RUN)
        form = PartnerFormPage(admin_page).goto()
        form.fill(data).save_and_wait()
        expect(admin_page).not_to_have_url(re.compile(r"/partners/new$"), timeout=20_000)
        qa_records["partner"] = data
    return qa_records["partner"]


@pytest.fixture
def qa_provider(admin_page, qa_partner, qa_records) -> dict:
    if "provider" not in qa_records:
        data = test_data.provider_user(RUN)
        detail = PartnersListPage(admin_page).goto().open_partner(qa_partner["name"])
        with admin_page.expect_response(lambda r: r.request.method == "POST" and "api-stage" in r.url) as reply:
            dialog = detail.add_provider_user(data["name"], data["email"])
        assert reply.value.ok, f"Create provider user failed: HTTP {reply.value.status}"
        expect(dialog).to_be_hidden(timeout=20_000)
        qa_records["provider"] = data
    return qa_records["provider"]


def provider_row(page, partner: dict, provider: dict):
    detail = PartnersListPage(page).goto().open_partner(partner["name"])
    row = page.locator("tbody tr").filter(has_text=provider["email"]).first
    expect(row).to_be_visible(timeout=15_000)
    return detail, row


# ---------- tests ----------
@pytest.mark.create
def test_c1_create_partner_appears_in_list(admin_page, qa_partner):
    partners = PartnersListPage(admin_page).goto()
    partners.search(qa_partner["name"])
    row = partners.row_with(qa_partner["name"]).first
    expect(row).to_be_visible(timeout=15_000)
    expect(row).to_contain_text(qa_partner["email"])
    expect(row).to_contain_text(qa_partner["location"])


@pytest.mark.create
def test_c1_partner_detail_shows_saved_values(admin_page, qa_partner):
    detail = PartnersListPage(admin_page).goto().open_partner(qa_partner["name"])
    detail.expect_identity(qa_partner["name"], qa_partner["location"])
    detail.expect_sections()


@pytest.mark.update
def test_u2_change_patient_home_screen(admin_page, qa_partner):
    detail = PartnersListPage(admin_page).goto().open_partner(qa_partner["name"])
    current = detail.home_screen.inner_text().strip()
    others = [o for o in detail.options_of(detail.home_screen) if o and o != current]
    if not others:
        pytest.skip("Only one patient home screen option")
    new = others[0]
    detail.choose(detail.home_screen, new)
    detail.click_and_wait_for_save(detail.save_home_screen, "/v1/partners")

    detail = PartnersListPage(admin_page).goto().open_partner(qa_partner["name"])  # reload: really saved?
    expect(detail.home_screen).to_have_text(new)


@pytest.mark.create
def test_c3_create_provider_user(admin_page, qa_partner, qa_provider):
    _, row = provider_row(admin_page, qa_partner, qa_provider)
    expect(row).to_contain_text(qa_provider["name"])
    expect(row.locator("td").nth(3)).to_have_text("Provider User")


@pytest.mark.update
def test_u3_promote_then_demote_provider_user(admin_page, qa_partner, qa_provider):
    """Promote the QA provider user to Provider Manager, check after reload, then demote back."""
    def set_role(role: str):
        detail, row = provider_row(admin_page, qa_partner, qa_provider)
        trigger = row.locator("td").nth(3).get_by_role("button").first
        if trigger.inner_text().strip() == role:
            return
        with admin_page.expect_response(
                lambda r: "api-stage" in r.url and r.request.method != "GET", timeout=30_000) as reply:
            detail.choose(trigger, role)
            confirm = admin_page.get_by_role("alertdialog").or_(admin_page.get_by_role("dialog")).get_by_role(
                "button", name=re.compile(r"^(confirm|yes|continue|update|save|change)", re.I))
            if confirm.count() and confirm.first.is_visible():
                confirm.first.click()
        assert reply.value.ok, f"Role change failed: HTTP {reply.value.status}"

    set_role("Provider Manager")
    _, row = provider_row(admin_page, qa_partner, qa_provider)
    expect(row.locator("td").nth(3)).to_have_text("Provider Manager")

    set_role("Provider User")
    _, row = provider_row(admin_page, qa_partner, qa_provider)
    expect(row.locator("td").nth(3)).to_have_text("Provider User")


@pytest.mark.create
def test_c2_create_app_user(admin_page, qa_partner):
    user = test_data.app_user(qa_partner["name"], RUN)
    form = AppUserFormPage(admin_page).goto()
    form.fill(user).save_and_wait()
    expect(admin_page).not_to_have_url(re.compile(r"/users/new$"), timeout=20_000)

    users = AppUsersListPage(admin_page).goto()
    users.search(user["email"])
    row = users.row_with(user["email"]).first
    expect(row).to_be_visible(timeout=15_000)
    expect(row).to_contain_text(user["last_name"])
    detail = users.open_user_row(row)
    assert detail.value("Email") == user["email"]


@pytest.mark.update
def test_u4_edit_tip_and_restore(admin_page):
    """Edits the last tip in the yearly list, checks it saved, then puts the original text back."""
    tips = TipsPage(admin_page).goto()
    last = tips.rows.count() - 1
    _, original = tips.edit_row(last)
    marker = f"{original} [QA-AUTO {RUN}]"
    try:
        tips.content.fill(marker)
        tips.submit_and_wait()
        tips = TipsPage(admin_page).goto()
        expect(tips.rows.nth(last).locator("td").nth(1)).to_have_text(marker)
    finally:
        tips = TipsPage(admin_page).goto()
        tips.edit_row(last)
        tips.content.fill(original)
        tips.submit_and_wait()
    tips = TipsPage(admin_page).goto()
    expect(tips.rows.nth(last).locator("td").nth(1)).to_have_text(original)
