# Rellax Admin Panel – UI Automation

Automatic browser tests for the staging admin panel, https://stage.rellax.co.
They log in as each role, click through the panel like a person, and make a report.

- **Start the tests:** double-click `RUN.bat`
- **See the result:** `reports\report.html`
- **Safe by default:** the quick tests change nothing on staging
- **Built with:** Python, pytest and Playwright

**Contents:** [Run the tests](#run-the-tests) · [Read the report](#read-the-report) · [Set up a new PC](#set-up-a-new-pc) ·
[Logins](#logins) · [What is tested](#what-is-tested) · [Test data](#test-data) · [Known bugs](#known-bugs) · [For developers](#for-developers)

## Run the tests

Double-click **`RUN.bat`** and choose a number:

| Key | What it does | Changes staging? | Time |
|---|---|---|---|
| 1 | Check the logins of all roles | No | about 1 min |
| **2** | **Quick tests** of all roles (158 tests) | No | about 4 min |
| 3 | **All flows:** quick tests and 17 create and update tests (175 tests) | Yes, `QA-AUTO` data and one tip, which is put back | about 5 min |
| 4 | Watch the quick tests in a visible browser, one at a time | No | longer |
| 5 | Watch all flows in a visible browser, one at a time | Yes, same as 3 | longer |
| 6 | Open the last report | No | – |
| 7 | Check the [known bugs](#known-bugs) again (5 tests) | No | – |
| 8 | Test one role only | No | – |
| 0 | Exit | – | – |

**For every day, use 2.** Use 3 after a new version of the panel.

## Read the report

The report opens by itself when the tests finish.

| Result | Meaning |
|---|---|
| Passed | The panel works as expected |
| Failed | Something is different. Look at the files below before you report a bug |
| Skipped | The test could not run. The reason is in the report, for example a login problem or a clinic without patients |

Every failed test has a folder, `reports\failures\<test>\`:

- `screenshot.png`: the page when it failed
- `video.webm`: the whole test
- `trace.zip`: every step, to replay with
  `.venv\Scripts\playwright show-trace reports\failures\<test>\trace.zip`

## Set up a new PC

You need Windows and Python (tested with 3.13). Run these in the project folder:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\playwright install chromium
Copy-Item .env.example .env
```

Then fill in `.env` (see [Logins](#logins)) and choose **1** in `RUN.bat` to check it.

## Logins

Logins are in the file `.env`. It is private and is never pushed to GitHub.

| Role | Names in `.env` start with |
|---|---|
| Admin | `ADMIN_` |
| Partner (clinic owner) | `PARTNER_OWNER_` |
| Provider Manager | `PROVIDER_MANAGER_` |
| Provider User | `PROVIDER_USER_` |
| Break Glass user | `BREAK_GLASS_` |

Each role has three lines: `..._EMAIL`, `..._PASSWORD` and `..._TOTP_SECRET`.

- **`TOTP_SECRET` is the 2FA setup key**, the long text under the QR code, not the 6-digit code. With it, the tests make
  the codes themselves. For the Admin, copy the key and run `tools\set_totp_from_clipboard.ps1` to save it.
- **First login of an account:** if the panel asks to set up 2FA, the tests do it and save the key in `.env`.
- **Write every name only once.** A second, empty line hides the first one.

| Problem | What to do |
|---|---|
| One role has a login problem | Read the reason in the window. Only that role is skipped |
| `WRONG ACCOUNT` | The account has another role. Put the right account in `.env` |

Optional settings in `.env`: `HEADLESS=0` shows the browser. `RECORD_VIDEO=0` and `RECORD_TRACE=0` make runs faster, but
failed tests then have no video or trace.

## What is tested

### Admin

| Screen | Quick tests (2) | All flows (3) also test |
|---|---|---|
| Login | Empty fields, wrong email format, wrong password, correct login with 2FA, forgot password form | – |
| Menu | All 8 items open the right page | – |
| Partners | List, search, pages, details, Add form, required fields, wrong email, Add Provider User errors | Create a partner with a logo and check its details. Change home screen, referral code, plan, questionnaire and theme colour. Add a provider user, make them manager and change back. Refuse a duplicate email and a used referral code |
| App Users | List, search, pages, details, Add form, required fields, partner required, wrong email, wrong date | Create a user, check every field and the partner's list. Refuse a duplicate email |
| Analytics | Cards, chart, partner filter | – |
| Relaxation Tips | List, open Edit and leave without saving | Edit one tip, check it, put it back |
| Password Reset | Search a user. Reset is never clicked | – |
| Break Glass | List, Add form, required fields, partner required, end before start | – |
| Resources, Settings | Guides and fields are shown, passwords that do not match | – |

### Other roles

These tests never save anything.

| Role | What is checked |
|---|---|
| Partner, Provider Manager, Provider User | Their own menu opens, admin pages are refused, patients of another clinic are refused, users, study, activations, analytics, notifications and settings |
| Partner and Provider Manager only | Provider Users: list, search and Add form |
| Break Glass user | Sees only patients of its own partner, read-only. Everything else is refused |

### Never automated

Too risky on shared staging: password or OTP reset, health data access, block, sponsor, payments, Export, saving a
Break Glass record, changing Settings, signing the BAA, and deleting provider users.

## Test data

- Names start with `QA-AUTO`. Emails end with `@example.com` and phone numbers are 202-555-01xx, so they belong to nobody.
- Each run of **3** or **5** adds 1 partner, 1 provider user and 1 app user. **They are not deleted.** Ask the developers
  to remove old `QA-AUTO` records now and then.

**Do not delete these.** The tests use them every time:

| Record | Used by |
|---|---|
| Partner `QA-AUTO-Partner-Shared` | Update tests |
| Provider user `qa.auto.provider.shared@example.com` | Update tests |
| App user `qa.auto.user.shared@example.com` | Update tests |
| Patient `qaautopatient@yopmail.com` (clinic `automated`) | Partner, Provider Manager and Provider User tests |
| Patient `qaautobreakglass@yopmail.com` (clinic `adminautomated`) | Break Glass tests |

The three shared records are made again if they are missing. The two patients are not.

## Known bugs

Reported bugs have their own tests, so they do not make the normal report red. Choose **7** in `RUN.bat`:

- **Failed:** the bug is still there.
- **Passed:** the bug is fixed. Remove the `known_bug` mark, and the test joins the normal runs.

Now covered: **Add User and Edit User accept a date of birth in the future.**

All bugs and requests for the developers are in `D:\project\rellax-qa-audit\05-admin-findings-and-requests.md`.

## For developers

### Commands

Always use the Python in `.venv`. Plain `pytest` does not work.

```powershell
# Quick tests, 4 at a time
.venv\Scripts\pytest

# All flows (creates and changes QA-AUTO data)
.venv\Scripts\pytest -m "not risky and not logout and not known_bug"

# One role: admin, partner, manager, provider or breakglass
.venv\Scripts\pytest --only-role partner

# One file
.venv\Scripts\pytest tests\test_partners.py

# Watch one test at a time
.venv\Scripts\pytest --headed --slowmo 400 -n 0

# Logout test. It ends the saved login
.venv\Scripts\pytest -m logout

# Check all logins
.venv\Scripts\python tools\login_once.py --all
```

### Files

| Path | What it is |
|---|---|
| `pages/` | One class per screen. Fix locators here when the panel changes |
| `tests/` | The tests. `clinic_checks.py` holds the checks shared by the three clinic roles |
| `tools/login_once.py` | Checks and renews the logins |
| `tools/discover.py` | Records every screen without saving anything, to help write new tests |
| `data/` | Made-up test data and the test logo |
| `config.py` | Reads `.env`. Refuses any address that is not staging |
| `session_store.py` | Saves the logins between runs |
| `conftest.py`, `pytest.ini` | Test setup, report and markers |

### Rules for new tests

1. Every test gets its own browser tab and can run alone.
2. Wait for the panel's real answer. Avoid fixed waiting times.
3. Validation tests use the `block_writes` fixture. It stops every save, and the test fails with "Validation missing" if the
   panel tries to save.
4. Mark tests that write: `create` or `update`. They must use `QA-AUTO` data only, and put back anything other people use, such as a tip.
5. Do not expect data in a list. Use the first row that has data, or skip with a reason.

The original plan is `D:\project\rellax-qa-audit\03-admin-panel-automation-plan.md`.
