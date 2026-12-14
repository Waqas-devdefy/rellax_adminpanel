"""Create and update flows. WRITES TO STAGING, but only new QA-AUTO-* records
(emails @example.com, phones 202-555-01xx). Not in the quick run:

    .venv\\Scripts\\pytest -m "create or update"          (or RUN.bat -> 3)

Each test can run on its own. Update tests reuse one fixed shared QA partner / provider / app user
(created only if missing); create tests make 1 new partner, provider user and app user per run.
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


# ---------- shared QA records ----------
# One fixed QA partner, provider user and app user are kept on staging and reused by every run.
# They are created only if they are missing (first run ever, or after a cleanup).
# Only the "create" tests make new records: 1 partner, 1 provider user and 1 app user per run.
SHARED_PARTNER = {"name": "QA-AUTO-Partner-Shared", "location": "QA Test City",
                  "email": "qa.auto.partner.shared@example.com", "phone": "+12025550100",
                  "logo": test_data.LOGO_FILE}
SHARED_PROVIDER = {"name": "QA-AUTO Provider Shared", "email": "qa.auto.provider.shared@example.com"}
SHARED_APP_USER = {"first_name": "QA-AUTO", "last_name": "User-Shared", "email": "qa.auto.user.shared@example.com",
                   "phone": "+12025550101", "dob": "15-06-1985", "hearing_assistance": True}


@pytest.fixture(scope="session")
def qa_records():
    return {}


def create_partner(page, data: dict):
    PartnerFormPage(page).goto().fill(data).save_and_wait()
    expect(page).not_to_have_url(re.compile(r"/partners/new$"), timeout=20_000)


def create_provider(page, partner: dict, data: dict):
    detail = PartnersListPage(page).goto().open_partner(partner["name"])
    with page.expect_response(lambda r: r.request.method == "POST" and "api-stage" in r.url) as reply:
        dialog = detail.add_provider_user(data["name"], data["email"])
    assert reply.value.ok, f"Create provider user failed: HTTP {reply.value.status}"
    expect(dialog).to_be_hidden(timeout=20_000)


@pytest.fixture
def qa_partner(admin_page, qa_records) -> dict:
    if "partner" not in qa_records:
        partners = PartnersListPage(admin_page).goto()
        partners.search(SHARED_PARTNER["name"])
        if partners.row_with(SHARED_PARTNER["name"]).count() == 0:
            create_partner(admin_page, SHARED_PARTNER)
        qa_records["partner"] = SHARED_PARTNER
    return qa_records["partner"]


@pytest.fixture
def qa_provider(admin_page, qa_partner, qa_records) -> dict:
    if "provider" not in qa_records:
        PartnersListPage(admin_page).goto().open_partner(qa_partner["name"])
        row = admin_page.locator("tbody tr").filter(has_text=SHARED_PROVIDER["email"])
        try:
            expect(row.first).to_be_visible(timeout=8_000)
        except AssertionError:
            create_provider(admin_page, qa_partner, SHARED_PROVIDER)
        qa_records["provider"] = SHARED_PROVIDER
    return qa_records["provider"]


@pytest.fixture
def new_partner(admin_page, qa_records) -> dict:
    """A brand-new partner made by this run (tests the create flow itself)."""
    if "new_partner" not in qa_records:
        data = test_data.partner(RUN)
        create_partner(admin_page, data)
        qa_records["new_partner"] = data
    return qa_records["new_partner"]


def provider_row(page, partner: dict, provider: dict):
    detail = PartnersListPage(page).goto().open_partner(partner["name"])
    row = page.locator("tbody tr").filter(has_text=provider["email"]).first
    expect(row).to_be_visible(timeout=15_000)
    return detail, row


# ---------- tests ----------
@pytest.mark.create
def test_c1_create_partner_appears_in_list(admin_page, new_partner):
    partners = PartnersListPage(admin_page).goto()
    partners.search(new_partner["name"])
    row = partners.row_with(new_partner["name"]).first
    expect(row).to_be_visible(timeout=15_000)
    expect(row).to_contain_text(new_partner["email"])
    expect(row).to_contain_text(new_partner["location"])


@pytest.mark.create
def test_c1_partner_detail_shows_saved_values(admin_page, new_partner):
    detail = PartnersListPage(admin_page).goto().open_partner(new_partner["name"])
    detail.expect_identity(new_partner["name"], new_partner["location"])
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
def test_c3_create_provider_user(admin_page, qa_partner):
    data = test_data.provider_user(RUN)
    create_provider(admin_page, qa_partner, data)
    _, row = provider_row(admin_page, qa_partner, data)
    expect(row).to_contain_text(data["name"])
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


# ---------- phase C: more changes on the QA partner only ----------
def open_partner(page, partner: dict):
    return PartnersListPage(page).goto().open_partner(partner["name"])


@pytest.mark.update
def test_u5_change_referral_code(admin_page, qa_partner):
    detail = open_partner(admin_page, qa_partner)
    new_code = RUN[-6:]
    detail.referral_code.fill(new_code)
    detail.click_and_wait_for_save(detail.save_referral_code, "/v1/partners")
    detail = open_partner(admin_page, qa_partner)
    expect(detail.referral_code).to_have_value(new_code)


@pytest.mark.update
@pytest.mark.negative
def test_u6_referral_code_already_used_is_rejected(admin_page, qa_partner):
    """Give the QA partner another partner's referral code: the panel must refuse it."""
    detail = open_partner(admin_page, qa_partner)
    before = detail.referral_code.input_value()
    partners = PartnersListPage(admin_page).goto()
    taken = next(partners.cell(r, "Referral Code") for r in partners.rows.all()
                 if len(partners.cell(r, "Referral Code")) >= 4 and partners.cell(r, "Referral Code") not in (before, "N/A"))
    detail = open_partner(admin_page, qa_partner)
    detail.referral_code.fill(taken)
    with admin_page.expect_response(lambda r: "/v1/partners" in r.url and r.request.method != "GET") as reply:
        detail.save_referral_code.click()
    assert not reply.value.ok, f"Duplicate referral code was accepted (HTTP {reply.value.status})"
    detail = open_partner(admin_page, qa_partner)
    expect(detail.referral_code).to_have_value(before)


@pytest.mark.update
def test_u7_change_plan(admin_page, qa_partner):
    detail = open_partner(admin_page, qa_partner)
    current = detail.plan.inner_text().strip()
    plans = [p for p in detail.options_of(detail.plan) if p and p != current]
    new = next((p for p in plans if "10 User" in p), plans[0])
    detail.choose(detail.plan, new)
    detail.click_and_wait_for_save(detail.save_plan, "/v1/partners")
    detail = open_partner(admin_page, qa_partner)
    expect(detail.plan).to_contain_text(new)


@pytest.mark.update
def test_u8_change_questionnaire(admin_page, qa_partner):
    detail = open_partner(admin_page, qa_partner)
    current = detail.questionnaire.inner_text().strip()
    others = [q for q in detail.options_of(detail.questionnaire) if q and q != current]
    if not others:
        pytest.skip("No other questionnaire to choose")
    detail.choose(detail.questionnaire, others[0])
    detail.click_and_wait_for_save(detail.save_questionnaire, "/v1/partners")
    detail = open_partner(admin_page, qa_partner)
    expect(detail.questionnaire).to_contain_text(others[0])


@pytest.mark.update
def test_u9_change_theme_color(admin_page, qa_partner):
    detail = open_partner(admin_page, qa_partner)
    dialog = detail.open_theme()
    box = detail.theme_color(dialog, "Primary Background")
    # pure colours: the colour picker rounds others slightly (#12a4b6 comes back as #12a2b5)
    new = "#0000ff" if box.input_value().lower() != "#0000ff" else "#ff0000"
    box.fill(new)
    detail.click_and_wait_for_save(dialog.get_by_role("button", name="Save Theme"), "/v1/partners")
    detail = open_partner(admin_page, qa_partner)
    expect(detail.theme_color(detail.open_theme(), "Primary Background")).to_have_value(new)


@pytest.mark.create
@pytest.mark.negative
def test_c4_partner_duplicate_email_is_rejected(admin_page, qa_partner):
    """A second partner with the QA partner's email must be refused (if it is not, a QA-AUTO duplicate is left)."""
    dup = test_data.partner()
    dup["email"] = qa_partner["email"]
    form = PartnerFormPage(admin_page).goto().fill(dup)
    with admin_page.expect_response(lambda r: r.url.split("?")[0].endswith("/v1/partners")
                                    and r.request.method == "POST") as reply:
        form.save_button.click()
    assert not reply.value.ok, f"Duplicate partner email was accepted (HTTP {reply.value.status})"
    form.expect_path("/partners/new")


@pytest.fixture
def qa_app_user(admin_page, qa_partner, qa_records) -> dict:
    """The shared app user of the shared QA partner, with every optional field filled."""
    if "app_user" not in qa_records:
        user = dict(SHARED_APP_USER, partner=qa_partner["name"])
        users = AppUsersListPage(admin_page).goto()
        users.search(user["email"])
        if users.row_with(user["email"]).count() == 0:
            form = AppUserFormPage(admin_page).goto()
            form.fill(user)
            homes = [h for h in form.options_of(form.home_screen) if h and h != form.home_screen.inner_text().strip()]
            if homes:
                form.choose(form.home_screen, homes[0])
            form.save_and_wait()
            expect(admin_page).not_to_have_url(re.compile(r"/users/new$"), timeout=20_000)
        qa_records["app_user"] = user
    return qa_records["app_user"]


@pytest.mark.create
def test_c5_app_user_all_fields_saved(admin_page, qa_app_user):
    users = AppUsersListPage(admin_page).goto()
    users.search(qa_app_user["email"])
    detail = users.open_user_row(users.row_with(qa_app_user["email"]).first)
    assert detail.value("Email") == qa_app_user["email"]
    assert "1985" in detail.value("Date of Birth"), detail.value("Date of Birth")
    assert qa_app_user["partner"] in detail.value("Referred By")
    assert detail.value("Patient Home Screen") not in ("", "N/A")


@pytest.mark.create
def test_c5_app_user_listed_under_partner(admin_page, qa_partner, qa_app_user):
    open_partner(admin_page, qa_partner)
    referred = admin_page.get_by_role("heading", name="Referred Users").locator("xpath=following::table[1]")
    expect(referred.locator("tbody tr").filter(has_text=qa_app_user["email"])).to_have_count(1)


@pytest.mark.create
@pytest.mark.negative
def test_c6_app_user_duplicate_email_is_rejected(admin_page, qa_app_user):
    dup = test_data.app_user(qa_app_user["partner"])
    dup["email"] = qa_app_user["email"]
    form = AppUserFormPage(admin_page).goto().fill(dup)
    with admin_page.expect_response(lambda r: "/patient-users" in r.url and r.request.method == "POST") as reply:
        form.save_button.click()
    assert not reply.value.ok, f"Duplicate app user email was accepted (HTTP {reply.value.status})"
    form.expect_path("/users/new")


@pytest.mark.create
@pytest.mark.negative
def test_c7_provider_user_duplicate_email_is_rejected(admin_page, qa_partner, qa_provider):
    detail = open_partner(admin_page, qa_partner)
    with admin_page.expect_response(lambda r: "/users" in r.url and r.request.method == "POST") as reply:
        detail.add_provider_user("QA-AUTO Duplicate", qa_provider["email"])
    assert not reply.value.ok, f"Duplicate provider user email was accepted (HTTP {reply.value.status})"
    admin_page.keyboard.press("Escape")
    _, row = provider_row(admin_page, qa_partner, qa_provider)
    rows = admin_page.locator("tbody tr").filter(has_text=qa_provider["email"])
    expect(rows).to_have_count(1)
