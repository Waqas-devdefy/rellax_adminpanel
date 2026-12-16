"""Analytics, Relaxation Tips, Password Reset, Break Glass, Resources, Settings (read-only + validation).
Nothing here saves data: no password reset, no break glass record, no settings change."""
import re

import pytest
from playwright.sync_api import expect

from pages.other_pages import (AnalyticsPage, BreakGlassFormPage, BreakGlassListPage, PasswordResetPage,
                               ResourcesPage, SettingsPage, TipsPage)


@pytest.mark.smoke
def test_analytics_cards_and_chart(admin_page):
    page = AnalyticsPage(admin_page).goto()
    expect(page.chart_heading).to_be_visible()
    expect(page.number_cards.first).to_be_visible()
    assert page.number_cards.count() >= 3
    expect(page.partner_filter).to_be_visible()


@pytest.mark.smoke
def test_analytics_partner_filter_finds_partner(admin_page):
    """The filter is a search box: typing a real partner name must offer that partner."""
    from pages.partners_page import PartnersListPage
    name = PartnersListPage(admin_page).goto().usable_value("Partner Name")
    page = AnalyticsPage(admin_page).goto()
    options = page.search_options(page.partner_filter, name)
    assert any(name.lower() in o.lower() for o in options), options


@pytest.mark.smoke
def test_tips_list(admin_page):
    page = TipsPage(admin_page).goto()
    expect(page.heading).to_be_visible()
    expect(page.yearly_heading).to_be_visible()
    expect(page.date_input).to_be_visible()
    assert page.rows.count() >= 365


@pytest.mark.smoke
def test_tip_edit_opens_and_cancels_without_saving(admin_page):
    page = TipsPage(admin_page).goto()
    _, old = page.edit_row(0)
    expect(page.content).to_have_value(old)
    expect(page.submit_button).to_be_visible()
    page.goto()  # leave without submitting
    expect(page.rows.first.locator("td").nth(1)).to_have_text(old)


@pytest.mark.smoke
def test_password_reset_search_box(admin_page):
    page = PasswordResetPage(admin_page).goto()
    expect(page.heading).to_be_visible()
    expect(page.search).to_be_editable()


@pytest.mark.smoke
def test_break_glass_list(admin_page):
    page = BreakGlassListPage(admin_page).goto()
    page.expect_columns()
    expect(page.add_button).to_be_visible()


@pytest.mark.smoke
def test_break_glass_form_fields_and_cancel(admin_page):
    BreakGlassListPage(admin_page).goto().add_button.click()
    form = BreakGlassFormPage(admin_page)
    expect(form.heading).to_be_visible()
    for f in (form.partner, form.name, form.start_time, form.end_time, form.reason):
        expect(f).to_be_visible()
    form.cancel_button.click()
    form.expect_path("/admin/break-glass-users")


@pytest.mark.negative
def test_break_glass_empty_shows_required_errors(admin_page):
    form = BreakGlassFormPage(admin_page).goto()
    form.save_button.click()
    for msg in form.REQUIRED_ERRORS:
        form.expect_field_error(msg)
    form.expect_path("/admin/break-glass-users/new")


@pytest.mark.smoke
def test_resources_guides(admin_page):
    ResourcesPage(admin_page).goto()
    for guide in ResourcesPage.GUIDES:
        expect(admin_page.get_by_role("heading", name=guide)).to_be_visible()


@pytest.mark.smoke
def test_settings_page_fields(admin_page):
    with admin_page.expect_response(lambda r: "/v1/users/me" in r.url and r.request.method == "GET" and r.ok) as reply:
        page = SettingsPage(admin_page).goto()
    body = reply.value.json()
    me = body.get("data") or body
    expect(admin_page.get_by_role("heading", name="Account Settings")).to_be_visible()
    for f in (page.current_password, page.new_password, page.confirm_password):
        expect(f).to_be_visible()
    if me.get("activePartnerId"):  # General Settings are about the admin's own clinic; some admins have none
        expect(admin_page.get_by_role("heading", name="General Settings")).to_be_visible()
        expect(page.referral_code).to_be_visible()
    expect(page.change_password_button).to_be_visible()
