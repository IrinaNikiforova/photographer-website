# BUG-003: Client area greeting is placed above the page title, not in the header as in the mockup

- Severity: Cosmetic
- Status: Fixed. The greeting is rendered in the header (services/web `base.html` header block, filled by `client.html`) in EN and FR. Covered by tests in services/web/tests/api/test_client_area.py.
- Found in: mockup `docs/design/photo-site/Cabinet.dc.html` (line 20: the greeting is the centre element of the header), REQ-004 (no separate AC on greeting position; mockup is the design reference)
- Environment: web http://127.0.0.1:8004 (local run, no version or commit recorded)
- Pages and languages: Client area, EN `/en/client` and FR `/fr/client`
- Test cases: none yet.

## Steps to reproduce

1. Sign in as the demo client at /en/sign-in (or /fr/sign-in).
2. Look at the header and the main area of the client area.

## Expected result

- The greeting ("Hello, [NAME]" / "Bonjour, [NOM]") sits in the header, between the brand and the header actions, as in the mockup (`Cabinet.dc.html` line 20).

## Actual result

- The header contains only the brand, the navigation (Packages, About), the language switch, "Client area" and "Sign out". The greeting is the first element in `<main>`, above the page title, as a paragraph (`client.html` line 5).

## Evidence

- Client area header and main markup from `GET /en/client` (HTTP 200): header has no greeting; `<main>` starts with `<p class="greeting">Hello, Anna</p>`.
- Template: `services/web/app/templates/client.html` line 5.
- Screenshot: not saved (browser unavailable).

## Notes

- Cosmetic: the greeting text and both languages are correct. Only the position differs.
- Suspected cause: the greeting was put in the page body, not in the header markup of the mockup.
- Fix is optional for the first delivery; the owner decides whether the mockup position is required.
