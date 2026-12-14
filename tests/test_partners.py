"""Partners list, search, paging, detail page and Add Partner form (read-only + validation)."""
import pytest
from playwright.sync_api import expect

from pages.partners_page import PartnerDetailPage, PartnerFormPage, PartnersListPage


@pytest.fixture
def partners(admin_page):
    return PartnersListPage(admin_page).goto()


@pytest.mark.smoke
def test_partners_list_columns(partners):
    expect(partners.title).to_be_visible()
    partners.expect_columns()
    expect(partners.rows.first).to_be_visible()


@pytest.mark.smoke
def test_partners_search_by_name(partners):
    name = partners.usable_value("Partner Name")
    partners.search(name)
    expect(partners.row_with(name).first).to_be_visible()


@pytest.mark.smoke
@pytest.mark.negative
def test_partners_search_no_match(partners):
    partners.search("zz-no-such-partner-qa-auto")
    partners.expect_no_results()


@pytest.mark.smoke
def test_partners_pagination(partners):
    if not partners.next_button.is_enabled():
        pytest.skip("Only one page of partners")
    first = partners.usable_value("Email")
    partners.next_page()
    expect(partners.row_with(first)).to_have_count(0)
    partners.prev_page()
    expect(partners.row_with(first).first).to_be_visible()


@pytest.mark.smoke
def test_partner_detail_sections(partners):
    row = partners.usable_row("Partner Name")
    name = partners.cell(row, "Partner Name")
    detail = partners.open_partner_row(row)
    detail.expect_identity(name)
    detail.expect_sections()
    expect(detail.referral_code).to_be_visible()
    expect(detail.add_provider_user_button).to_be_visible()
    detail.expect_no_crash()


@pytest.mark.smoke
def test_add_partner_form_fields_and_cancel(admin_page):
    PartnersListPage(admin_page).goto().add_button.click()
    form = PartnerFormPage(admin_page)
    expect(form.heading).to_be_visible()
    for f in (form.name, form.referral_code, form.location, form.email, form.phone):
        expect(f).to_be_visible()
    form.cancel_button.click()
    form.expect_path("/partners")


@pytest.mark.negative
def test_add_partner_empty_shows_required_errors(admin_page):
    form = PartnerFormPage(admin_page).goto()
    form.save()
    for msg in form.REQUIRED_ERRORS:
        form.expect_field_error(msg)
    form.expect_path("/partners/new")


@pytest.mark.negative
def test_add_partner_invalid_email(admin_page):
    form = PartnerFormPage(admin_page).goto()
    form.email.fill("not-an-email")
    form.save()
    form.expect_browser_rejects(form.email)
    form.expect_path("/partners/new")


@pytest.mark.negative
def test_add_provider_user_empty_shows_errors(admin_page):
    partners = PartnersListPage(admin_page).goto()
    detail = partners.open_partner_row(partners.rows.first)
    dialog = detail.open_add_provider_user()
    dialog.get_by_role("button", name="Create User").click()
    detail.expect_field_error("Please enter a name")
    detail.expect_field_error("Invalid email address")
    dialog.get_by_role("button", name="Cancel").click()
    expect(dialog).to_be_hidden()
