"""S4: every left-menu item opens the right screen without crashing. Read-only."""
import pytest

from pages.sidebar import MENU_ITEMS, MENU_PATHS, Sidebar


@pytest.mark.smoke
@pytest.mark.parametrize("menu", MENU_ITEMS)
def test_menu_opens(admin_page, menu):
    sidebar = Sidebar(admin_page)
    admin_page.goto("/partners")
    sidebar.expect_app_loaded()
    sidebar.expect_visible(menu)
    sidebar.open(menu)
    sidebar.expect_path(MENU_PATHS[menu])
    sidebar.expect_no_crash()


@pytest.mark.smoke
def test_logout_button_visible(admin_page):
    sidebar = Sidebar(admin_page)
    sidebar.goto()
    sidebar.expect_visible("Logout")
