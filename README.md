# Rellax Admin Panel – UI Automation

Automated browser tests for the staging admin panel (https://stage.rellax.co).
Python + pytest + Playwright, Page Object Model. Plan: `D:\project\tabeer\rellax-qa-audit\03-admin-panel-automation-plan.md`.

## How to run
Double-click **`RUN.bat`** and choose:

| Key | What it does | Time |
|---|---|---|
| 1 | Check the logins of all roles (automatic, no codes to type) | ~1 min |
| 2 | Quick tests of all roles: up to 158 read-only + validation tests, changes nothing on staging | ~4 min |
| 3 | All flows: quick tests + 17 create/update flows on `QA-AUTO-…` records only | ~5 min |
| 4 / 5 | Same as 2 / 3 but in a visible browser, slowed down, one test at a time | longer |
| 6 | Open the last report | – |

The report (`reports\report.html`) opens at the end. For every **failed** test, `reports\failures\<test>\` has
`screenshot.png`, `video.webm` and `trace.zip` (step-by-step replay:
`.venv\Scripts\playwright show-trace reports\failures\<test>\trace.zip`).

Commands (always use the project's Python in `.venv` – plain `pytest` will not work):
```
.venv\Scripts\pytest                                  quick tests (4 in parallel)
.venv\Scripts\pytest -m "not risky and not logout"    all flows
.venv\Scripts\pytest --headed --slowmo 400 -n 0       watch, one at a time
.venv\Scripts\pytest tests\test_partners.py           one file
.venv\Scripts\pytest -m logout                        logout test (ends the saved login)
```
Faster runs without failure video/trace: set `RECORD_VIDEO=0` / `RECORD_TRACE=0` in `.env`.

## Login details
`.env` (private, git-ignored) holds `ADMIN_EMAIL`, `ADMIN_PASSWORD` and optional `ADMIN_TOTP_SECRET`.
The admin login has 2FA. With `ADMIN_TOTP_SECRET` (setup key from a 2FA reset; save it with
`tools\set_totp_from_clipboard.ps1`) codes are generated automatically and you never type a code.

## What is covered
| Area | Read-only / validation (menu 2) | Create / update (menu 3) |
|---|---|---|
| Login | page loads, empty fields, bad email format, wrong password, valid admin + 2FA | – |
| Navigation | all 8 menu items open the right page | – |
| Partners | columns, search, no-match, paging, detail sections, Add form + Cancel, required-field errors, invalid email, Add Provider User errors | create partner (with logo upload), values on detail page, change Patient Home Screen, add provider user, promote to Provider Manager and demote back |
| App Users | columns, search, no-match, paging, user detail, Add form + Cancel, required-field errors, invalid email | create patient user under the QA partner, check detail |
| Analytics | cards + chart, partner filter finds a partner | – |
| Relaxation Tips | yearly list, Edit opens and leaves without saving | edit last tip, verify, restore original |
| Password Reset | search box (no reset clicked) | – |
| Break Glass | list columns, Add form + Cancel, required-field errors | – (never saved) |
| Resources / Settings | guides shown / fields shown (nothing changed) | – |

**Never automated** (risky on shared staging): password/OTP reset, PHI grant/revoke, block/sponsor/payment,
Export, saving a Break Glass record, Settings changes, deleting provider users.

## Test data
All records start with `QA-AUTO-` and use `@example.com` emails and 202-555-01xx phone numbers (reserved, nobody's).
There is no cleanup yet: the panel has no delete for partners/app users. Ask the developers to remove `QA-AUTO-%` records.

Two fixed test patients are read by the role tests, please keep them: `qaautopatient@yopmail.com` (clinic `automated`:
Partner, Provider Manager, Provider User) and `qaautobreakglass@yopmail.com` (clinic `adminautomated`: Break Glass).

## Findings from automation (check with the developers)
1. **Add User** saves without a Partner – the user guide lists Partner as a form field, but it is not required.
2. **Add Break Glass User** shows no "Partner required" error (guide says Partner is required). Not tested by saving, on purpose.
3. **Add Partner**: if Save is pressed while the logo is still uploading, nothing happens and no message is shown.

## Roles (menu 1 = check logins, menu 8 = test one role)
Tests run and are reported in this order; the report has a Role column and the window ends with a result per role.

| Order | Role | .env lines | Tests |
|---|---|---|---|
| 1 | Admin | `ADMIN_*` | all other test files |
| 2 | Partner (clinic owner) | `PARTNER_OWNER_*` | `tests/test_partner_owner.py` |
| 3 | Provider Manager | `PROVIDER_MANAGER_*` | `tests/test_provider_manager.py` |
| 4 | Provider User | `PROVIDER_USER_*` | `tests/test_provider_user.py` |
| 5 | Break Glass user | `BREAK_GLASS_*` | `tests/test_break_glass_role.py` |

Checks shared by the clinic roles (2-4) are in `tests/clinic_checks.py`; saving is always blocked there. Only the owner and
a manager can see and add Provider Users; only the owner has BAA and the study settings. The BAA is never signed by tests.
Checks that need patients or the study program are skipped, with the reason, while the clinic has none.
In `.env` every name may appear only once: a second, empty line hides the first one.

Logins are automatic: options 2-5 and 8 first check them and log in again where needed, making the 2FA codes from the
keys in `.env`. Nothing is typed. If one role has a login problem, the reason is shown and only that role is skipped.
The server is asked which role each account really has; "WRONG ACCOUNT" means the account in `.env` has another role.
If an account logs in for the first time ("Set up Authenticator"), the login finishes the 2FA setup itself and saves
the key in `.env`, so its codes are automatic afterwards.

## Known bugs (menu 7)
Tests marked `known_bug` re-check bugs already reported to the developers. They are **not** part of options 2–5,
so those reports stay clean. Run **RUN.bat → 7**: FAILED means the bug is still there, PASSED means it is fixed
(then remove the `known_bug` mark so the test joins the normal runs).
- Add User and Edit User accept a date of birth in the future, as Admin, Provider Manager and Provider User (`test_add_user_future_date_of_birth_rejected`, `test_edit_user_future_date_of_birth_rejected`).

Bug list and requests for the developers: `D:\project\rellax-qa-audit\05-admin-findings-and-requests.md`.

## Validation tests never save
Tests that use the `block_writes` fixture stop every save request to the server. If the panel tries to save
when it should refuse, nothing is saved and the test fails with "Validation missing".

## How the tests are built
- One logged-in browser per run; **every test gets its own new tab**, so one failure cannot break the next test.
- Tests wait for the panel's real server replies (lists, saves), not fixed pauses.
- Read-only tests use the first row with real data, not blindly the first row.
- Update tests reuse three fixed records kept on staging: partner `QA-AUTO-Partner-Shared`, provider user
  `qa.auto.provider.shared@example.com`, app user `qa.auto.user.shared@example.com` (created again only if missing).
  Create tests add 1 partner, 1 provider user and 1 app user per full run. Any single flow can run alone.
- The Node.js Playwright starter that was in this folder was moved to `D:\project\rellax_admin_playwright_js`.

## Layout
- `pages/` – one class per screen. Fix locators here when the UI changes.
- `tests/` – the tests. Markers: `smoke`, `login`, `negative`, `create`, `update`, `logout`, `risky`.
- `tools/` – `login_once.py` (menu option 1), `discover.py` (read-only screen mapper), `set_totp_from_clipboard.ps1`.
- `data/test_data.py` – synthetic QA data; `data/qa_logo.png` – test logo.
- `session_store.py` – saved login session; `config.py` – reads `.env`, refuses non-staging URLs.
