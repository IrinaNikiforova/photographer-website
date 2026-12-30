# BUG-001: Registration form is not on the Sign in page; the second card only links to a separate page

- Severity: Major
- Status: Fixed. The register form is now in the second card of the Sign in and register page (services/web `_register_form.html`, shared with the register page); it posts to the same `pages.register` handler. Covered by tests in services/web/tests/api/test_register.py (AC-11).
- Found in: REQ-004 AC-11 (registration form on the "Sign in and register" page), REQ-004 AC-13 and AC-14 (page of the result), mockup `docs/design/photo-site/Auth.dc.html` (two side-by-side cards, the second card holds the five-field register form)
- Environment: web http://127.0.0.1:8004 (local run, no version or commit recorded; the project has no git repository at this point)
- Pages and languages: Sign in and register, EN `/en/sign-in` and FR `/fr/sign-in`
- Test cases: none yet written for this ticket. Found during the ad hoc design-compare run of 2026-12-17.

## Steps to reproduce

1. Open http://127.0.0.1:8004/en/sign-in (EN) or /fr/sign-in (FR), desktop width 1280.
2. Look at the second card on the page ("Create an account" / "Créer un compte").

## Expected result

- The page shows two side-by-side cards, as in the mockup: sign-in form on the left, and the registration form with five labelled fields (first name, last name, date of birth, e-mail, password), the password hint and the "Create account" button on the right (`Auth.dc.html`, the second card holds the form and the password hint).
- REQ-004 AC-11 names the page "Sign in and register" and requires the registration form with labelled fields on it.

## Actual result

- The second card holds only the heading "Create an account" and a "Register" button that links to a separate page (`/en/register`, `/fr/register`). No registration fields or password hint are on the sign-in page.
- The registration form exists only on the separate register page. Its fields and hint match AC-11 (checked in HTML, see evidence).

## Evidence

- `GET /en/sign-in` response, second card (HTTP 200, HTML excerpt):
  ```html
  <div class="auth-card">
    <h2>Create an account</h2>
    <p><a class="button-primary" href="/en/register">Register</a></p>
  </div>
  ```
- Template: `services/web/app/templates/sign_in.html` lines 22 to 24 (the card links to `pages.register`).
- Screenshot: not saved. The browser tool was unavailable in this run (see the run notes in the handoff).

## Notes

- Frequency: always.
- Workaround: the visitor clicks "Register" and fills the form on the separate page. The form works (new account created, sign-in asked afterwards; checked over HTTP).
- Suspected cause: the template was built as a link card, not as the mockup's register form.
- Scope note: the mockup "Sign in and register" page is in the first delivery (REQ-004 BR-7), so this is not a scope exclusion. If the owner accepts a separate register page, REQ-004 AC-11 and the mockup need to be updated first. Until then this is a defect.
