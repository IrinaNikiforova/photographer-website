# BUG-002: No responsive layout; fixed 4-column photo grid and 3-column card grid break at phone width (suspected, not confirmed in a browser)

- Severity: Major
- Found in: REQ-004 (no horizontal scroll at phone width is a design check in the test scope for this run), mockup Cabinet (`docs/design/photo-site/Cabinet.dc.html`, 4 photo cards) and Packages (`Packages.dc.html`, three cards). Test cases: none yet.
- Environment: web http://127.0.0.1:8004 (local run, no version or commit recorded)
- Pages and languages: Client area (EN `/en/client`, FR `/fr/client`), Packages (EN `/en/packages`, FR `/fr/packages`, the cards exist only when packages are published); all pages through the shared stylesheet `/static/css/site.css`
- Status: Fixed (CSS only, not verified in a browser). A max-width 600px block in services/web/app/static/css/site.css reduces the photo grid to 2 columns, the card grid to 1 column, and sets the 16px side gutter. Static test in services/web/tests/unit/test_stylesheet.py. QA must still confirm at 390 px before closing.

## Steps to reproduce

1. Sign in as the demo client at /en/sign-in (5 photos are listed in the client area).
2. Open the browser at 390 px width (phone).
3. Open /en/client and look at the photo grid and the like buttons. Check whether the page scrolls sideways.
4. Repeat for /en/packages once packages are published (the catalog has none in this environment).

## Expected result

- The client area photo grid and the Packages card grid reflow to fewer columns on a phone. Photos and like buttons remain usable and the page does not scroll sideways (test scope, phone width 390 px).
- The mockup shows 4 columns (Cabinet) and 3 columns (Packages) on the 1280 px desktop frame only; no phone layout is in the mockup. The phone behaviour is therefore the general requirement that the pages must work at phone width, which the test scope sets.

## Actual result (from source)

- `services/web/app/static/css/site.css` has no `@media` rule at all.
- `.photo-grid` is `grid-template-columns: repeat(4, minmax(0, 1fr))` with a 20 px gap, and `main` keeps `padding: 32px 64px` at every width.
- At 390 px, the content width is about 262 px (390 minus 2 x 64 px). Four columns with three 20 px gaps leave about 50 px per photo. The like button ("♡ Like" with 12 px side padding) is wider than that, so it probably overflows the column and may cause horizontal scroll.
- `.cards` (Packages) is `repeat(3, minmax(0, 1fr))` with a 24 px gap and 28 px card padding. At 390 px each card's text area is about 15 px wide.
- Line references: `site.css` line 33 (`.cards`), line 46 (`.photo-grid`), no media query anywhere in the file.

## Evidence

- Stylesheet excerpt (services/web/app/static/css/site.css lines 33 and 46, as quoted above).
- HTTP 200 for `/en/client` and `/en/packages` confirms the markup, but no rendering was possible.
- Screenshot: not saved (browser unavailable).

## Notes

- Frequency: would occur on every phone-width visit to the client area. Not confirmed.
- Suspected cause: the stylesheet was written for the desktop frame only.
- Proposed fix (for the developer, not applied): add a phone breakpoint that reduces `.photo-grid` to 2 columns (or 1), `.cards` to 1 column, and reduces the `main` and header horizontal padding (for example 16 px). Re-test at 390 px and 1280 px.
- Action for QA: confirm with the browser at 390 px after the fix, and measure `document.documentElement.scrollWidth` against `clientWidth`.
