# Plan2Wed

A Django wedding planner for events, venues, guests, seating plans, shopping lists and spending statements.

## Local setup

Use Python 3.12 or later.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DJANGO_SECRET_KEY='your-long-random-secret'
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The environment variable keeps sessions consistent between restarts. If it is absent, a temporary development key is generated. `.env.example` documents the variable; `.env` files are not automatically loaded.

## Tests

```sh
python manage.py test
```

Local databases, uploaded media, credentials and Python cache files are excluded from Git. Configure production settings before deployment; the checked-in settings are for local development.

## VPS production settings

Use `DJANGO_SETTINGS_MODULE=config.production` and a fixed, randomly generated
`DJANGO_SECRET_KEY` of at least 50 characters. Store these in `/etc/plan2wed.env`,
readable only by root and the `plan2wed` service group. Never commit this file.
Set `DJANGO_DATABASE=postgresql` to use the local `plan2wed` PostgreSQL database
and role through Unix-socket peer authentication as the `plan2wed` OS user.
Without this flag, SQLite at `/srv/plan2wed/data/db.sqlite3` is used for the
initial export. Back up PostgreSQL separately using `pg_dump`; GitHub stores
code, not live data.
Static assets are collected to `/srv/plan2wed/staticfiles` for Nginx to serve.
The application requires HTTPS and a trusted Nginx proxy that overwrites
`X-Forwarded-Proto`. Bind Gunicorn to a local Unix socket, not a public port.

## Receipt scanning

Shopping lists accept uploaded receipt photos (JPEG, PNG or TIFF, up to 8 MB). Install Tesseract with English language data on the application
server: `brew install tesseract` on macOS or
`sudo apt-get install tesseract-ocr tesseract-ocr-eng tesseract-ocr-osd` on Debian/Ubuntu.
The service must have `tesseract` on its PATH. See the
[Tesseract documentation](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html).
No external OCR account or API key is used. Images are deleted after processing.
Allow uploads of at least 8 MB in the reverse proxy (`client_max_body_size 10m;`
for Nginx) and allow the OCR request up to 25 seconds plus request overhead.

Suggestions assume each item line ends with its total, optionally with a leading
quantity such as `2 x Candles 12.00`. Quantities otherwise default to one.
Users must review unit prices, tax, discounts and matches before confirming.
Confirming replaces matched unpurchased items or creates new purchased items;
the existing spending calculation then updates automatically. PDF and HEIC
receipts should be converted to JPEG/PNG first. No database migration is needed.

## Deploying this release

Follow the [receipt scanning deployment runbook](docs/deployment.md) for server
prerequisites, production checks, activation, smoke testing and rollback.
Check OCR availability under the application service account with
`python manage.py check_receipt_scanner --settings=config.production`.

Receipt OCR applies phone EXIF orientation, white-background greyscale contrast
cleanup and automatic page orientation detection. Install requirements.txt before
restarting the application after an update. Images are limited to 50 megapixels and resized before OCR.

## Email verification and password resets

Each completed signup creates a pending, inactive account and sends a verification
email to the registration/login address after the database transaction commits.
The member opens the signed link and selects **Verify email and activate membership**,
which activates their login and membership together. Opening the link alone does
not activate the account, so email scanners cannot consume it. Members then sign
in using their chosen password. Administrator approval emails are no longer sent.

Links expire after 24 hours, are bound to the account's current email address,
and become unusable after activation or when replaced by a resend. The signup
confirmation and sign-in pages link to `/verify-email/resend/`. Resends use the
same generic response for unknown, active and suspended accounts and are limited
to once per minute per pending member. Delivery failures are logged and members
can retry after that minute. Suspended accounts cannot activate through this flow.

Apply migration `0020_member_email_verification` before restarting the new code.
It adds verification timestamps and a token nonce; it does not change existing
account statuses. Existing active logins continue to work. Existing pending
members can use the resend page. Staff can still manage membership status manually.
Verification timestamps are visible as read-only fields in the member admin.

The sign-in page includes **Forgot your password?** Active accounts
receive a single-use reset link valid for one hour. Unknown and inactive addresses
receive the same confirmation page without an email. Resetting a password does
not activate an account or verify its email address.

Local development prints emails to the console by default. Production uses SMTP.
Configure the variables in `.env.example` inside `/etc/plan2wed.env`, using your
provider's actual SMTP host, username and password. Keep the existing Django
secret and database settings. Do not commit SMTP credentials. For STARTTLS use
port 587 with `EMAIL_USE_TLS=true` and `EMAIL_USE_SSL=false`; for implicit TLS use
your provider's port (commonly 465), TLS false and SSL true. Never enable both.
The provider must authorise `DEFAULT_FROM_EMAIL` and the domain's required
SPF/DKIM DNS records. Set `PLAN2WED_SITE_URL=https://plan2wed.co.uk` so verification
and reset messages use the public site address.

After configuration, restart the service and register using a test inbox you own,
confirm the verification email, then request a reset from the sign-in page.
Check delivery and spam folders. Email configuration must be completed
before releasing these features; local automated tests use an in-memory backend
and do not verify delivery to real inboxes.

## Predefined shopping lists and CSV import

Each event's shopping items can be assigned to Decorations, Flowers, Food & catering,
Drinks, Clothing & accessories, Gifts & favours, Ceremony supplies, Stationery or
Other. Items appear under expandable category headings with item counts and Expand all /
Collapse all controls. The category filter changes visible groups and opens the
selected group; event spending totals cover all lists.
Existing items migrate to Other and retain their prices. New items may leave cost
blank; these display Not priced and contribute zero to totals until priced.
Receipt review includes a list dropdown and preserves matched items' lists.

Use **Manage shopping lists** alongside Manage venues and Manage guest list on
the wedding plan. Choose an event and add items manually, or upload and preview a CSV.
Manual entry supports optional costs and supplier details, adds items as To buy,
and keeps the chosen event/list selected for adding more items. A downloadable
template is provided. Event shopping pages link here with their event preselected.
Headers: `Item,Quantity,List,Unit cost,Supplier,Notes`. Only Item is required.
Quantity defaults to 1 and missing List uses the selected default. Optional Event
values must match the selected event; choose a different event for other imports.
Preview makes no changes. Confirm adds items as To buy, skipping case-insensitive
duplicate names within the same event/list (including duplicates in the CSV).
Invalid rows reject the whole preview. Limits: UTF-8 CSV, 1 MB, 200 rows.

This feature **requires migration 0016** before restarting the production service.
Back up the database, pull the release, run `python manage.py migrate` and
`python manage.py collectstatic --noinput` in the service environment with
`--settings=config.production`, then restart. Prices previously stored as zero
remain zero; they are not silently changed to unknown prices.

Shared button and native file-picker styles live in `planner/static/planner/buttons.css`.
Collect static files when deploying UI changes to this stylesheet. Primary,
secondary and delete actions share sizing, typography and focus indicators.

## Shared venue directory

Administrators manage **Venue directory** in Django admin, independently of members.
Add the venue name/type, location, optional capacity, facilities, description,
contact details, website and an authorised photo URL. Listings start unpublished;
only published listings appear in the members-only directory. No sample or
unverified venues are inserted into production.

Members open **Browse venue directory** from My account or Manage venues. They can
search names/facilities, filter location/type/minimum capacity, and add a listing
to their plan. Adding copies public contact details into their own venue records;
repeat clicks do not create duplicates. Saved venues can be assigned to events
through Manage venues and event editing. Private notes remain on the member's
copy. Shared listing edits do not overwrite saved member details, and removing a
shared listing does not remove member copies. Directory photos use external URLs;
only publish images you are authorised to display.

Deployment requires migration **0017** before restarting. Back up the live database,
stop the application, pull the release, and run `python manage.py migrate --noinput
--settings=config.production` under the service account and environment. Run
Django checks, then start the application. Add and publish the first listings
through `/admin/planner/directoryvenue/` and test with a member account.

## Suggested events and shopping checklists

**Browse suggested events** on My account opens an administrator-maintained
catalogue. Members review a ceremony and select optional shopping suggestions,
then create a new event or add the selected items to one of their own events.
Events already in the current plan appear greyed out with a disabled
"Already in your plan" button. Matching uses the original template or the event
name, ignoring case and surrounding spaces, and applies when searching too.
Suggestions use the existing shopping categories, start To buy and unpriced,
and can be edited in the shopping list. Reusing an event template does not
create duplicate template events; items with matching names/categories are
skipped without replacing quantities, costs, receipts or private notes.

Administrators manage **Suggested events** at `/admin/planner/eventtemplate/`,
including inline item names, categories, quantities and guidance notes. Draft
entries are hidden. Removing a template leaves members' events and items intact.
Migrations 0018–0019 add the tables and seed the existing ceremony summaries,
with starter checklists including Chunni Chadana. All checklists are optional
planning ideas, not religious requirements; confirm family customs and venue
arrangements. Ceremony summaries include source links for background.

Before deploying, back up the database, stop the app, pull the release, run
`python manage.py migrate --noinput --settings=config.production` using the service
account/environment, then restart. Review the seeded suggestions in admin and
try selecting a Chunni event and checklist as a member. No static files changed.

## In-app catalogue administration

Staff can use **Administration** in the app header, with tabs for Members,
Venues, and Events & shopping lists. This uses the same active-staff access gate
as member administration and works without a member profile. The full Django
admin remains available.

Venues supports search, adding/editing shared listings, publication control and
confirmed deletion. Events & shopping lists supports adding/editing suggested
events, publication control, and adding/editing/removing checklist items with
categories, quantities and notes. Select Manage checklist for an event to edit
its suggestions. Unpublishing hides a catalogue entry from members. Shared
changes never overwrite copies members already added to their private plans.
No new migration or static-file collection is needed for these screens.

## Duplicate event checks

Adding or renaming a wedding event checks for the same name within that wedding
plan, ignoring capitalisation and surrounding spaces. Matching names are allowed
in different members' plans. Duplicate submissions show an error beside the event
name; existing events remain editable. Application saves lock the wedding budget
row while checking and writing on PostgreSQL, preventing simultaneous requests
from adding the same named event.

Catalogue suggestions reuse a matching manually added event, preserving its
date, description, guests, costs, notes and shopping items. Automatic Wedding Day
and Reception entries also reuse matching events. Shared event
catalogue forms reject case/space variants of existing names.

No database migration is needed. Existing duplicates are not merged or deleted;
review these individually so their guest lists, costs and shopping remain intact.

## Notifications

Django messages display in a dismissible stack at the top right, below the shared
navigation. Success, information, warning and error messages use distinct pastel
styles and accessible status/alert roles. Success messages close after six seconds,
pausing while hovered or focused. Other notifications stay visible until the
user dismisses them or navigates away. Long stacks scroll within the viewport;
mobile notifications fit the screen width. The shared layout renders messages
once, including guest-list and table-plan feedback.

Collect static files when deploying changes to `planner/messages.css` or
`planner/messages.js`. No database migration is needed.

The shared notification renderer also summarises bound form and formset errors,
including signup/sign-in, duplicate events, receipts, CSV imports and staff
catalogue forms. Event-name errors appear only in the notification stack to avoid
duplicate feedback beneath that input; other field-level guidance remains beside inputs. Validation summaries
are generated only for the current response, so they do not persist into the next
page. Account, save, update and delete actions use the same message display.
Notifications stay visible and dismissible above modal forms in browsers with
popover support; inline form errors remain available as a fallback.

## Internet venue search

The venue directory includes Search Google Maps and Search the web buttons.
They open a new tab using the current location, venue type, name/facilities and
capacity inputs. Saved wedding locations prefill the location. No API key or
billing account is required, and the server makes no provider API requests.
Members can manually add venues they find through Manage venues. Confirm
availability and capacity directly with each venue.

Maps URL documentation: https://developers.google.com/maps/documentation/urls/get-started

## Add a venue from its website

Manage venues includes **Add from a website**. Paste a public HTTPS venue or
contact page to suggest a name, address, phone and email from JSON-LD, page
metadata and contact links. Review and edit the details, then use **Add venue**
to save privately to your plan. Importing alone never saves a venue and does
not change existing venues. No API key or new dependency is required.

The importer fetches one page without executing JavaScript or following contact
links. Some websites block automated access or omit contact information; manual
entry remains available. Requests use validated public IP addresses, hostname
TLS verification, checked redirect destinations, HTTPS on port 443, a 1 MiB
response limit, socket timeouts and a per-user 15 second cache cooldown. With
the default local-memory cache the cooldown is per worker. Website HTML is never
rendered or stored; extracted field values pass through the normal venue form.

## Table plan exports

Open an event’s table plan and choose **Export PDF, print or email**. The preview
provides a PDF download, a print layout and a recipient field for emailing the
PDF attachment. Exports use landscape A4 with three columns, table names and
guest names; unseated guests appear separately. Declined guests and guests no
longer invited to the event are excluded, matching the seating screen. Contact
details and private notes are not exported.

Export access is limited to the event owner and respects the event’s table
planning preference. Email sends only after submitting the recipient form and
uses the configured Django email backend. Install the updated requirements
(including ReportLab) before deploying this feature. No database migration is
required.

### Help bot

Signed-in members can open **Plan2Wed help** on account pages. Choose a topic or type a question about guests, RSVPs, seating, exports, wedding details, budgets, events, shopping, venues or account settings. The bot provides prepared guidance and links to the relevant pages. Each topic offers follow-up questions with specific step-by-step answers. Typed questions match common wording for these answers; ambiguous or unrecognised questions show topic choices. Selecting an answer hides the choices to leave room for the details. Use **Back to topics** to browse again. The answer library is maintained in `planner/static/planner/help-answers.js`.

The help bot runs entirely in the browser, with no AI provider, API key, external requests or AI usage charges. It does not read wedding records or change plans. The conversation lasts for the current page only; **New chat** clears it. No additional configuration, dependency or database migration is needed.

Run help bot matching and interaction checks with `node --test planner/js_tests/help_bot.test.cjs`.

### Sikh wedding homepage artwork

`planner/static/planner/sikh_wedding_illustration.png` was created for Plan2Wed with the built-in image-generation tool. Prompt: an original antique-gold line illustration of a Sikh bride and groom outside a fictional Gurdwara, with family groups, covered heads, floral accents and a transparent background. It replaces the procession and is displayed without cropping on phones. No third-party stock image was used or stock licence purchased. Generated-output use is subject to [OpenAI’s terms](https://openai.com/policies/terms-of-use/); this is not a claim that the image is public domain or exclusive.

### RSVP report

Open **RSVP report** from My account or Guest list. The report counts accepted (Attending), awaiting reply (Invited) and declined guests, with an event breakdown and a guest list filtered by event and status. The initial list shows accepted guests. Summary counts cover all statuses in the selected event or entire guest list; overall totals count each person once, including guests without an event. Guests invited to multiple events appear in each event's counts, so event rows must not be summed for a unique total. Event reports use individual event replies; overall totals count a guest as attending if they accept any event. Use **Print / Save as PDF** to print the selected report. No migration or external service is required.

### Online guest RSVPs and printed invitation cards

In **Guest list**, choose **RSVP link** beside a guest, assign at least one event and select **Create private RSVP link**. Copy the link to share personally or download the locally generated SVG QR code for that guest's printed invitation card. Open the SVG in a browser to print it or place it in your card design; keep its clear white border and test the final printed QR before distributing cards. No QR subscription, external QR service, new dependency or guest account is required. Links use the configured `PLAN2WED_SITE_URL` (production: `https://plan2wed.co.uk`).

Guests see only their name, their hosts and their own invited event names, dates and venue names. They accept or decline each invited event and select **Save replies**, updating the database and event reports immediately. The same link can be used to change the reply later. Replies are stored per guest and event, with a response timestamp. Events without an individual reply use the guest’s saved overall RSVP status. Status changes require an explicit CSRF-protected POST; opening a link or scanning a QR code never records acceptance. No emails are automatically sent.

Treat each link/QR as private: anyone with it can view that guest's invitation and update their reply. **Replace link** invalidates the previous link and printed QR; **Disable link** revokes access while preserving the saved reply. Links are also unavailable when the host membership is inactive, the guest is deleted or no owned events remain assigned. Public pages disable caching and search indexing and avoid third-party assets. Last online reply time appears on the host's invitation page.

Deploy **migrations 0029 and 0030** before restarting the updated app. Back up the production database, stop the existing service, pull the release, run `python manage.py migrate --noinput --settings=config.production` with the service environment and account, collect static files, and start the service. The migration adds nullable invitation tokens and reply timestamps; existing guests receive no public link until their host explicitly creates one. Rolling back code can leave the added columns in place.


### Editable signup policy

Active staff can open **Administration → Signup policy** in the application to
edit the privacy notice as plain text. Saving publishes it immediately on signup
and `/privacy/`, with escaped text and paragraph formatting. Each save assigns a
new version identifier; existing members' acceptance records remain unchanged.
Superusers and staff with the relevant model permission can also edit it in
Django admin. Historical edited wording is not archived by this editor.

Deploy migrations **0032–0033** before restarting. They create the policy record
and seed the existing draft wording and version without changing member records.
Back up the live database first; do not copy the local database to production.
