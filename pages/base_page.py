import re
from urllib.parse import quote

from playwright.sync_api import Locator, Page, Response, expect

# Text that means a screen crashed instead of loading.
ERROR_TEXTS = ["Something went wrong", "Unexpected Application Error", "Cannot read properties"]
# Red message under a form field (shadcn/react-hook-form)
FIELD_ERROR = "p.text-destructive[id$='-form-item-message']"
EMPTY_STATE = "No results available"
API = "api-stage.rellax.co"


def is_write(part: str):
    """Matcher for a POST/PUT/PATCH/DELETE reply whose URL contains `part`."""
    return lambda r: API in r.url and part in r.url and r.request.method != "GET"


class BasePage:
    PATH = "/"

    def __init__(self, page: Page):
        self.page = page

    def goto(self):
        self.page.goto(self.PATH)
        self.expect_app_loaded()
        return self

    def expect_app_loaded(self):
        """The panel shell (left menu) is rendered, i.e. we are logged in and past the splash screen."""
        expect(self.page.get_by_role("link", name="Partners")).to_be_visible(timeout=30_000)

    def expect_no_crash(self):
        body = self.page.locator("body")
        for text in ERROR_TEXTS:
            expect(body).not_to_contain_text(text)

    def expect_path(self, path: str):
        expect(self.page).to_have_url(re.compile(re.escape(path) + r"/?(\?.*)?$"))

    # ---- saving: wait for the server's reply instead of a fixed pause ----
    def click_and_wait_for_save(self, button: Locator, api_part: str) -> Response:
        with self.page.expect_response(is_write(api_part), timeout=30_000) as info:
            button.click()
        response = info.value
        assert response.ok, f"Save failed: {response.request.method} {api_part} -> HTTP {response.status}"
        return response

    # ---- forms ----
    def field(self, name: str) -> Locator:
        return self.page.locator(f"[name='{name}']")

    def field_errors(self) -> Locator:
        return self.page.locator(FIELD_ERROR)

    def expect_field_error(self, text: str):
        expect(self.field_errors().filter(has_text=text)).to_be_visible()

    def expect_browser_rejects(self, field: Locator):
        """The browser's own check (e.g. type=email) blocks the submit: field is invalid."""
        assert field.evaluate("e => !e.validity.valid"), "browser accepted the value"

    # ---- dropdowns: popup picker (dialog with buttons, maybe a search box) or Radix select ----
    def _open_dropdown(self, trigger: Locator):
        trigger.click()
        picker = self.page.get_by_role("dialog").last
        option = self.page.get_by_role("option").first
        expect(picker.or_(option).first).to_be_visible()
        return picker if picker.is_visible() else None

    @staticmethod
    def _items(picker: Locator) -> Locator:
        return picker.get_by_role("button").filter(has_text=re.compile(r"\S"))

    def choose(self, trigger: Locator, option: str, search: str | None = None):
        picker = self._open_dropdown(trigger)
        if picker is not None:
            box = picker.locator("input")
            if box.count():
                box.first.fill(search if search is not None else option)
            item = self._items(picker).filter(has_text=re.compile(re.escape(option), re.I)).first
        else:
            item = self.page.get_by_role("option", name=re.compile(re.escape(option), re.I)).first
        expect(item).to_be_visible(timeout=15_000)
        item.click()

    def options_of(self, trigger: Locator) -> list[str]:
        """Read the items of a dropdown without choosing one."""
        picker = self._open_dropdown(trigger)
        items = self._items(picker) if picker is not None else self.page.get_by_role("option")
        expect(items.first).to_be_visible()
        texts = [t.strip() for t in items.all_inner_texts()]
        self.page.keyboard.press("Escape")
        return texts

    def search_options(self, trigger: Locator, text: str) -> list[str]:
        """Searchable picker: type text and read the items it offers (nothing is chosen)."""
        picker = self._open_dropdown(trigger)
        assert picker is not None, "dropdown has no search box"
        picker.locator("input").first.fill(text)
        items = self._items(picker).filter(has_text=re.compile(re.escape(text), re.I))
        texts = []
        for _ in range(5):  # the list redraws when the server's answer arrives: read again if caught in between
            expect(items.first).to_be_visible(timeout=15_000)
            texts = [t.strip() for t in items.all_inner_texts()]
            if texts:
                break
        self.page.keyboard.press("Escape")
        return texts


class ListPage(BasePage):
    """A screen with the header search box, a table and Previous/Next paging.
    LIST_API is the server call that fills the table, e.g. "/v1/partners?"."""
    COLUMNS: list[str] = []
    LIST_API = ""

    def __init__(self, page: Page):
        super().__init__(page)
        self.search_box = page.get_by_test_id("header-search")
        self.rows = page.locator("tbody tr")
        self.headers = page.locator("thead th")
        self.next_button = page.get_by_role("button", name="Go to next page")
        self.prev_button = page.get_by_role("button", name="Go to previous page")

    def _list_reply(self, extra: str = ""):
        part = self.LIST_API + extra
        return self.page.expect_response(
            lambda r: API in r.url and part in r.url and r.request.method == "GET", timeout=30_000)

    def goto(self):
        with self._list_reply():
            self.page.goto(self.PATH)
        self.wait_for_rows()
        return self

    def wait_for_rows(self):
        expect(self.rows.first.or_(self.page.get_by_text(EMPTY_STATE).first)).to_be_visible(timeout=20_000)

    def expect_columns(self):
        expect(self.headers).to_have_text(self.COLUMNS)

    def search(self, text: str):
        """Type in the search box and wait for the server's filtered list."""
        with self._list_reply():
            self.search_box.fill(text)
        self.wait_for_rows()

    def next_page(self):
        """Paging may be served from the panel's cache (no server call), so callers check the rows."""
        self.next_button.click()
        self.wait_for_rows()

    def prev_page(self):
        self.prev_button.click()
        self.wait_for_rows()

    # ---- reading rows ----
    def cell(self, row: Locator, column: str) -> str:
        return row.locator("td").nth(self.COLUMNS.index(column)).inner_text().strip()

    def usable_row(self, column: str) -> Locator:
        """First row on the page whose `column` holds a real, searchable value (at least 3 characters).
        Avoids failing on odd live data such as empty or 1-letter names."""
        for i in range(self.rows.count()):
            row = self.rows.nth(i)
            value = self.cell(row, column)
            if len(value) >= 3 and value.upper() != "N/A":
                return row
        raise AssertionError(f"No row on this page has a usable '{column}' value")

    def usable_value(self, column: str) -> str:
        return self.cell(self.usable_row(column), column)

    def row_with(self, text: str) -> Locator:
        return self.rows.filter(has_text=text)

    def expect_no_results(self):
        expect(self.page.get_by_text(EMPTY_STATE).first.or_(self.page.get_by_text("No results").first)).to_be_visible()
