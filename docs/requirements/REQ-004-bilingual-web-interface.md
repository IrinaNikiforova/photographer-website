# REQ-004: Bilingual public site and client area (EN and FR)

- Status: Approved
- Priority: Must
- Owner: Project owner
- Last updated: 2026-12-14

## Description

The studio needs a public website and a client area that a browser can use, in English and in French. The site is the browser interface to the services of REQ-001 (accounts and sign-in), REQ-002 (client photos and likes) and REQ-003 (packages and bookings). Without it, a visitor cannot read about the studio, see the packages, book a session, or sign in to see their own photos.

This requirement states what the pages do and what each language shows. It does not state how the pages are built, which is the architect's decision (ADR-0014 and `docs/architecture/frontend.md`, which is still a Proposed design and is not a source of rules here).

Scope of the first delivery: Home, Packages with the booking flow, About, Sign in and register, and the Client area. The public Works gallery and client photo selection are not part of this delivery and need their own requirements.

## User story

As a visitor or a client of the studio, I want to read the studio information, browse the packages, book a session, and see my own photos in English or French, so that I can use the studio in the language I prefer.

## Business rules

- BR-1 [STATED, owner decision 2026-12-11]: English is the default language of the site. French is available through a language switch. Both languages show the same pages.
- BR-2 [STATED, owner decision 2026-12-11]: The language is part of the address. Pages in English are under the path prefix `/en/`, and pages in French are under `/fr/`.
- BR-3 [STATED, owner decision 2026-12-11, OQ-139]: The language choice is kept per browser. A language choice is stored in a browser cookie when the visitor switches language. The URL prefix sets the language of each page (BR-2). A visit to the site root opens the stored language. When no choice is stored (a first visit), the site root opens English. The browser's Accept-Language header and any other browser language setting are not read, on a first visit or otherwise.
- BR-4 [STATED, owner decision 2026-12-11]: Every text the visitor sees is in the language of the page: navigation, headings, page text, labels, buttons, validation messages and error messages. The English message text of a service error is never shown to a visitor.
- BR-5 [STATED, owner decision 2026-12-11, OQ-142]: A package name and description are entered once by the ADMIN, in one language. They are shown as entered in both languages, and BR-4 does not apply to them.
- BR-6 [DERIVED from BR-3 and BR-8]: The language choice belongs to the browser, not to the account. Switching the language does not end a signed-in session.
- BR-7 [STATED, owner decision 2026-12-11]: The first delivery contains these pages: Home, Packages (with the booking flow), About, Sign in and register, and the Client area. The public Works gallery, the Works navigation item and client photo selection are not part of the first delivery.
- BR-8 [STATED, owner decision 2026-12-11, OQ-036]: Sign-out is local. It ends the signed-in state in the browser only. It does not end the access token at the services, which stays valid until it expires. The MVP has no server-side sign-out, no token revocation and no token refresh.
- BR-9 [STATED, owner decision 2026-12-11]: Photos in the Client area are shown at full size. Thumbnails are not part of the first delivery. Photos are loaded with lazy loading, so a photo is loaded when the visitor reaches it.
- BR-10 [STATED, owner decision 2026-12-11; REQ-002 BR-15, BR-16]: The Client area lists photos newest first, 10 photos per page. The only paging control is "Load more". There is no control to go back to an earlier page.
- BR-11 [STATED, owner decision 2026-12-11; REQ-002 BR-20]: The Client area never shows like counts. The like control shows only whether the client has liked the photo. Like counts stay visible to the ADMIN only.
- BR-12 [STATED, owner decision 2026-12-11; REQ-003 BR-15, BR-22]: Time slots are visible only to a signed-in user. Anonymous visitors see the packages, and a sign-in step in place of the time slots.
- BR-13 [DERIVED from REQ-003 BR-8 and BR-9, and REQ-001 BR-25 and BR-35]: A BLOCKED account cannot see packages or choose one. When the services refuse the account, the browser session ends and the visitor is returned to the sign-in page.
- BR-14 [STATED, owner decision 2026-12-11; REQ-003 BR-12, AC-17]: A package duration is never more than 60 minutes. The page shows the duration of the package as entered, and never a longer one.
- BR-15 [STATED, owner decision 2026-12-11; REQ-001 BR-1, BR-2]: Registration collects five fields: first name, last name, date of birth, e-mail and password. The phone number is not on the registration page. REQ-001 BR-2 keeps it optional in the user record.
- BR-16 [STATED, owner decision 2026-12-11; REQ-001 BR-62]: The forgot-password text is static. It tells the visitor to contact the studio. It has no link and starts no reset.
- BR-17 [DERIVED from REQ-001 BR-39, BR-46 and OQ-030]: Creating an account does not sign the visitor in. The visitor signs in afterwards.
- BR-18 [DERIVED from REQ-001 BR-52]: A registration with an e-mail that is already in use looks the same to the visitor as a successful registration. No account is created or changed.
- BR-19 [STATED, owner decision 2026-12-11, OQ-143]: A registration with the reserved seed e-mail (REQ-001 BR-68) is refused with a generic error message. It is not shown as a success, and the message does not say why.
- BR-20 [STATED, owner decision 2026-12-11, OQ-141]: The Client area and the booking flow are for accounts with role USER. An ADMIN who signs in is shown a notice that admin tools are not part of this release.
- BR-21 [DERIVED from REQ-002 BR-3, BR-5 and BR-21]: A client sees only the photos whose selected user is that client. A photo whose access is revoked or which is deleted is not shown to the client.
- BR-22 [STATED, owner decision 2026-12-11, OQ-035]: A failed sign-in shows one message, the same whatever the cause (a wrong password or an e-mail with no account). The owner chose one common message and no distinction between the two causes.
- BR-23 [STATED, owner decision 2026-12-11, OQ-140]: After a booking is created, the visitor is shown a separate booking confirmation page, not the booking form, with the package name, the day, the start time in America/Toronto time and the number of people.
- BR-24 [STATED, owner decision 2026-12-11, OQ-147; the BA proposal was accepted by the owner]: When the language stored in the cookie and the language of the URL prefix differ, the URL prefix sets the language of that page view, and the stored language is changed to the language of the prefix the visitor used.

## Acceptance criteria

- AC-1: Given a visitor with no stored language choice, when the visitor opens the site root, then the English home page is shown. Given a visitor with no stored language choice whose browser prefers French (Accept-Language `fr`), when the visitor opens the site root, then the English home page is shown. Given a visitor who chose French earlier in the same browser, when the visitor opens the site root, then the French home page is shown. [STATED, BR-3, OQ-139]
- AC-2: Given a visitor on an English page, when the visitor selects the language switch, then the same page is shown in French under `/fr/`, and switching again shows the same page in English. Given a signed-in client, when the client switches language, then the client stays signed in. [STATED, BR-1, BR-6]
- AC-3: Given any page in French, including the error page and the not-found page, when it is shown, then no English label, button text, validation message or service error text appears, except package names and descriptions (BR-5). [STATED, BR-4]
- AC-4: Given any visitor, when the navigation is shown, then it contains no Works item, and a request for a Works page shows the not-found page. [STATED, BR-7]
- AC-5: Given an anonymous visitor, when the Packages page is shown, then every published package is listed with its name, description, price in CAD shown without tax, discount text when a discount is entered, duration, and people range when it is entered; no draft package is listed; no time slot is shown; and the page shows a sign-in step in place of the time slots. [STATED, REQ-003 AC-6 and AC-16, BR-12, BR-14]
- AC-6: Given a signed-in client on the Packages page, when the client chooses a day in the calendar, then only the available slots of that day are offered, with start times from 08:00 to 15:00 (the last slot runs from 15:00 to 16:00), labelled with the America/Toronto time zone. [STATED, REQ-003 BR-15, BR-22, BR-23]
- AC-7: Given a slot that becomes occupied after the client saw it, when the client confirms the booking, then no booking is created and the page tells the client that the slot is no longer available. [DERIVED from REQ-003 BR-23 and AC-27 (Proposed)]
- AC-8: Given a signed-in client who chooses a package, an available slot and a number of people, when the client confirms, then the booking is stored with that package, day, slot and number of people. Given the same request with no number of people, then no booking is created and the page asks for the number of people. [STATED, REQ-003 AC-21, AC-40, AC-41]
- AC-9: Given a booking that has been created, when the confirmation is shown, then the separate booking confirmation page displays the content in BR-23 and the booking form is not shown again. [STATED, BR-23, OQ-140]
- AC-25: Given a visitor whose stored language choice is French, when the visitor opens an English page under `/en/`, then the English page is shown and the stored language choice becomes English. Given a visitor whose stored language choice is English, when the visitor opens a French page under `/fr/`, then the French page is shown and the stored language choice becomes French. [STATED, owner decision 2026-12-11, BR-24, OQ-147]
- AC-10: Given a signed-in client whose account has become BLOCKED, when the client next opens a page that needs the account, then the browser session ends, the sign-in page is shown, and no booking is created. [DERIVED from BR-13, REQ-003 AC-8, REQ-001 BR-25]
- AC-11: Given a visitor on the Sign in and register page, when the registration form is shown, then it has labelled fields for first name, last name, date of birth, e-mail and password, and no phone field. The password hint states 5 to 10 characters with at least one letter, one digit and one special character (REQ-001 BR-10, BR-11). The forgot-password text is static, tells the visitor to contact the studio, and has no link. [STATED, BR-15, BR-16]
- AC-12: Given a registration with one of the five fields missing, or with a date of birth that makes the person under 18 on the registration date, when it is submitted, then no account is created and the page shows a message in the language of the page. [DERIVED from REQ-001 AC-2 and BR-44]
- AC-13: Given a successful registration, when the result is shown, then the page shows a success message that asks the visitor to sign in, and the visitor is not signed in. [DERIVED from BR-17]
- AC-14: Given an e-mail that is already in use, when a registration is submitted with the other fields valid, then the page shows the same success message as AC-13, and no account is created or changed. [DERIVED from BR-18, REQ-001 AC-7]
- AC-15: Given a registration with the reserved seed e-mail, when it is submitted, then the page shows a generic error message in the language of the page, not the success message, and no account is created. [STATED, BR-19, OQ-143]
- AC-16: Given an ACTIVE account with role USER, when the visitor signs in with the correct e-mail and password, then the Client area is shown. [DERIVED from REQ-001 BR-46]
- AC-17: Given a sign-in with a wrong password, or with an e-mail that has no account, when the attempt fails, then the page shows the same message in both cases and does not say which of the two was wrong. [STATED, owner decision 2026-12-11, BR-22, OQ-035]
- AC-18: Given an ACTIVE account with role ADMIN, when the ADMIN signs in, then the page shows a notice that admin tools are not part of this release, and the Client area and the booking flow are not shown. [STATED, BR-20, OQ-141]
- AC-19: Given an anonymous visitor, when the visitor opens the Client area, then the visitor is sent to the sign-in page, and no photo is shown. [DERIVED from BR-7 and REQ-002 BR-4]
- AC-20: Given a signed-in client who has more than 10 photos visible to the client, when the Client area is shown, then the first 10 photos are listed newest first, and only photos of that client are listed. Given the first page, when the client selects "Load more", then the next photos (up to 10) are added below the photos already shown, in the same order. When no further photos exist, "Load more" is not shown. [STATED, BR-10; REQ-002 AC-5 and AC-15]
- AC-21: Given a photo in the Client area, when the client selects the like control, then the photo is liked and the control shows the liked state; when the client selects it again, the like is removed. No like count is shown on the page. [STATED, BR-11; REQ-002 AC-8 and AC-10]
- AC-22: Given the Client area, when a page of photos is shown, then each photo is shown at full size, and a photo outside the visible part of the page is loaded only when the client scrolls to it. [STATED, BR-9]
- AC-23: Given a photo that the client can no longer see (its access was revoked or the photo was deleted after the list was loaded), when the client opens it or likes it, then the page shows a "not available" message in the language of the page and does not show the photo. [DERIVED from BR-21, REQ-002 AC-7 and AC-19]
- AC-24: Given a signed-in client, when the client selects sign out, then the browser is signed out and the Client area is no longer shown until the client signs in again, and the access token is not revoked at the services (OQ-036). [STATED, BR-8]

## Out of scope

- The public Works gallery, its navigation item and its category filters (own requirement later).
- Client photo selection: the "Select" controls, the "Selected" filter and "Send selection" (own requirement later).
- Like counts for the client, the "Liked" filter, and totals of photos or likes shown to the client (REQ-002 BR-20 and the owner decision of 2026-12-11).
- Booking change and cancellation by the client (OQ-144, owner decision 2026-12-11).
- The client's own bookings list in the Client area. Out of the first delivery (owner answer of 2026-12-11, OQ-148).
- The one-photo-at-a-time view in the Client area (OQ-145, owner decision 2026-12-11).
- Profile and password change pages.
- Admin tools: photo upload, package management and booking management for others (ADMIN uses the services directly in this release).
- Server-side sign-out, token revocation and token refresh (OQ-036, owner decision 2026-12-11).
- Thumbnails (BR-9).
- Phone number on the registration page (BR-15).
- Any password reset in the site (REQ-001 BR-62; BR-16).
- Tax amounts and any price after the discount. Until OQ-087 is answered, the page shows the price without tax and the discount text only (REQ-003 BR-12).
- Content of the static pages: studio contact details, bio, statistics, years of experience and images are supplied by the owner (OQ-146). This requirement does not fix them.

## Dependencies and open questions

- REQ-001: registration fields and rules (BR-1, BR-2, BR-10, BR-11, BR-39, BR-44, BR-46, BR-52, BR-62, BR-68), sign-in and BLOCKED rules (BR-25, BR-35).
- REQ-002: client photo list, paging, likes and visibility (BR-3, BR-5, BR-9, BR-10, BR-15, BR-16, BR-20, BR-21; AC-5, AC-7, AC-8, AC-10, AC-15, AC-19).
- REQ-003: packages, slots and bookings (BR-8, BR-9, BR-12, BR-15, BR-22, BR-23; AC-6, AC-16, AC-17, AC-21, AC-27, AC-40, AC-41).
- ADR-0014 (Accepted, 2026-12-11): the browser component and session. **OQ-139 answered (2026-12-11):** the owner chose to change ADR-0014 to match BR-3 and AC-1. Until the architect changes decision 11 (which still names `Accept-Language` for the root redirect), the ADR and this requirement differ. The ADR change needs the user's approval before it is made. This requirement is not changed to match the ADR.
- OQ-147 (owner decision 2026-12-11): the BA proposal for a cookie language that differs from the URL prefix is accepted as written (BR-24, AC-25).
- `docs/architecture/frontend.md` (Proposed): design items OI-45 and gap G-13 are answered at requirement level by this file. Design item OI-61 (OQ-141) is answered on 2026-12-11. Design item OI-65 (OQ-140) is answered at requirement level (separate confirmation page). Design item OI-62 (OQ-146) remains open. The design is not a source of rules here and the BA has not changed it.
- Open questions: OQ-035 (sign-in messages), OQ-036 (sign-out, token revocation and token refresh) and OQ-147 (cookie and URL prefix) are Answered by the owner on 2026-12-11. BR-22, AC-17, BR-8, AC-24, BR-24 and AC-25 are [STATED] on that basis. OQ-139 to OQ-145 and OQ-148 are Answered (2026-12-11).
- OQ-146 (static page content: studio contact details, bio, statistics, years of experience, images) is Open. It blocks the static pages (Home and About content). It does not block the approval of this requirement.
- OQ-149 (one sign-in message and a BLOCKED account) and OQ-150 (AC-7 depends on REQ-003 AC-27, which is Proposed) are Open and non-blocking for this requirement's Approved status, as recorded in `open-questions.md`.
- OQ-087 (tax display) is open and is not specific to this requirement's answers (see Out of scope).
- The ADR-0014 change (OQ-139) is an architect item that needs the user's approval. It is not a requirement blocker.

## History

- 2026-12-11 (round 1): created as Draft from the owner decisions of 2026-12-11: English default and French switch; `/en/` and `/fr/` prefixes; first delivery scope; full-size photos with lazy loading; no like counts for the client; "Load more" paging only; 60-minute package maximum; time slots for signed-in users only; registration fields; static forgot-password text; local sign-out. Assumptions and their open questions: BR-3 (OQ-139), BR-5 (OQ-142), BR-19 (OQ-143), BR-20 (OQ-141), BR-22 (OQ-035, existing), BR-23 (OQ-140). Scope questions: OQ-144, OQ-145, OQ-146. No change to REQ-001, REQ-002 or REQ-003.
- 2026-12-11 (round 2): owner answers recorded. BR-3 and AC-1 are [STATED] (OQ-139 (a) and (b): language kept in a browser cookie and in the URL prefix; Accept-Language not used on a first visit; English default). This conflicts with ADR-0014 decision 11, which names Accept-Language for the root redirect; OQ-139 is Conflict for the architect and the user. BR-5 is [STATED] (OQ-142: package names and descriptions shown as entered). BR-19 and AC-15 are [STATED] (OQ-143: generic refusal wording as in the BA draft). BR-20 and AC-18 are [STATED] (OQ-141: ADMIN notice only; booking for USER accounts only). BR-23 and AC-9 are [STATED] for the content (OQ-140); the placement, same page or separate page, is still open, so OQ-140 is Partially answered. Out of scope confirmed: client booking change and cancellation (OQ-144) and the one-photo-at-a-time view (OQ-145). The client's own bookings list stays out of scope by the BA's reading, to be confirmed by the owner. OQ-146 stays open: the owner will provide the static page content. Status stays Draft: the owner has not yet approved REQ-004. No change to REQ-001, REQ-002, REQ-003, ADR-0014 or the design.
- 2026-12-11 (round 3): owner answers recorded. OQ-139 Answered: the owner chose to change ADR-0014 to match BR-3 and AC-1 (cookie and URL prefix; Accept-Language not used on a first visit; English default). BR-3 wording tightened to this; AC-1 gets a second Given with `Accept-Language: fr` on a first visit, which shows English. OQ-140 Answered: the booking confirmation is a separate page (BR-23 and AC-9 updated). The client's own bookings list is out of the first delivery (owner answer, OQ-148; Out of scope updated). New BA proposal (not an owner answer): BR-24 and AC-25 for a cookie language that differs from the URL prefix (OQ-147, Open). OQ-146 stays Open. Status stays Draft.
- 2026-12-14 (round 4): status changed from Draft to Approved by the project owner. Owner answers of 2026-12-11, recorded on 2026-12-14: OQ-147 accepted (the BA proposal): BR-24 and AC-25 are [STATED]; the PROPOSAL marker is removed. OQ-035 answered with one common sign-in message, with no distinction between an unknown e-mail and a wrong password: BR-22 and AC-17 are [STATED]. OQ-036 answered: local sign-out only, with no token revocation and no token refresh in the MVP: BR-8 and AC-24 are [STATED]; the Out of scope line now also names token refresh. OQ-146 stays Open and now blocks only the static pages (Home and About content), not the approval. Wording changed only in BR-8 (no revocation and no refresh sentence added), BR-22 (owner rationale sentence added) and BR-24 (proposal sentence removed); AC-17, AC-24 and AC-25 text is unchanged, only their markers changed. New open questions raised by the BA while recording the answers, non-blocking for the Approved status: OQ-149 (the sign-in message for a BLOCKED account, REQ-001 AC-27) and OQ-150 (AC-7 is DERIVED from REQ-003 AC-27, which is still Proposed). No change to REQ-001, REQ-002, REQ-003, ADR-0014 or the design. Conflicts with REQ-001 recorded in `open-questions.md` (OQ-036 and REQ-001 BR-55, AC-53, AC-54); REQ-001 is not changed.
