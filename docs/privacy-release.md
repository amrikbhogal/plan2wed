# Membership privacy acknowledgement: review and release

This notice is a draft, not a completed GDPR compliance assessment. The operator
authorised deployment of the draft to the live testing site on 16 December 2026.
Keep the draft warning visible; the operator details and retention processes must
be finalised before general release.
The operator supplied the name Planetbhogal.com. Confirm whether this is the legal
controller name or a trading name; obtain the legal name, postal address and a
working monitored privacy contact before publishing. The current contact is
info@plan2wed.co.uk.

## Included in this change

- Public `/privacy/` notice linked from signup, the Home footer and guest RSVP pages.
- Required, initially unticked checkbox, enforced by Django even when browser
  validation is bypassed. This acknowledges the policy; it is not blanket consent
  to all processing, guest consent, or consent to marketing.
- New accounts save the UTC acceptance timestamp and notice version `2026-12-16-v2`. Earlier test signups retain `2026-12-16`.
  Keep this version's wording in Git; assign a new version when materially changing it.
- Existing accounts remain unacknowledged; no historical acceptance is invented.
  An existing-member notification/re-acknowledgement flow is not part of this change.
- Acceptance metadata is read-only in the member admin. No IP address is added to
  acceptance records; avoid collecting extra identifiers without a reason.

## Decisions required before publication

1. Confirm the controller legal identity/address and privacy contact.
2. Inventory the data and purposes, document each lawful basis and legitimate
   interests assessment where relevant, and distinguish account-controller duties
   from any processor role for professional planners. A planner may need Article 28
   processing terms; a consumer checkbox is not a substitute.
3. Identify actual hosting, email, backup and support providers, subprocessors,
   data-centre locations and any overseas access. Obtain suitable processor
   contracts and document any required UK transfer mechanism and assessment.
   The policy currently names provider categories only, and flags unconfirmed details.
   Google Fonts is loaded externally by the shared base template; assess it or
   self-host fonts. External venue/map links have their own privacy practices.
4. The operator approved the following schedule, replacing the earlier seven-year proposal:
   - Wedding plans and guests: 12 calendar months after the final wedding event.
     Without a dated event, use 12 months of account inactivity. Define activity
     explicitly and record it; routine server requests must not keep accounts alive.
   - Unverified registrations: 30 days from registration.
   - Closed accounts: deletion within 30 days of closure, taking precedence over
     wedding/inactivity deadlines, except narrowly justified retained records.
   - Security logs: 90 days from entry, with specific investigation/legal exceptions.
   - Deleted data in backups: expire within 90 days of live deletion. Reapply
     deletion records after a restore so removed accounts do not reappear.
   Implement and test expiry calculation, closure and activity timestamps, advance
   reminders, member exports, scheduled deletion, narrowly scoped legal holds,
   operational logs and backup expiry before removing the draft status. Do not
   promise these deadlines as operating behaviour before the mechanisms exist.
   Record why each category needs retention and permit earlier erasure where required.
   The signup change alone does not implement this retention system.
5. Review special-category information: religious ceremonies, health/allergy
   information in notes, and other details may need an Article 9 condition in
   addition to an Article 6 basis. Avoid unnecessary collection. A member cannot
   give blanket consent for all their guests. Assess children's data and whether
   a DPIA is required.
6. Set up an identity-checked process for access, correction, export, deletion,
   objection, restriction and complaints; record requests and statutory deadlines.
   For indirect guest collection, establish how notices are delivered and who is
   responsible. Linking the notice on RSVP pages alone may not reach every guest.
7. Maintain tested backups, least-privilege admin access, MFA where supported,
   updates, access reviews, monitoring, a restore drill and a breach-response log.
   Notify the ICO of notifiable breaches without undue delay and within 72 hours
   of awareness; inform affected people without undue delay where high risk applies.
8. Check the ICO data protection fee exemption/registration position. Assess whether
   a DPO is legally required rather than assuming every small service needs one.
9. Audit cookies and third-party requests. Necessary security/session cookies differ
   from optional tracking; obtain consent where required before optional activity.
   Keep marketing preferences separate and optional. No marketing system or optional
   tracker consent is implemented by this change.
10. Remove the public draft banner only after the notice matches actual practices
    and the missing details have been supplied. Arrange UK privacy/legal review
    of the final notice and any service/processor terms.

## Deployment after review and explicit approval

Back up production and record its current commit. Migration 0031 adds nullable
acceptance time and a blank policy version; it does not backfill existing members.
Use the existing service account/environment to apply migrations before restarting
new workers, and collect static files for the checkbox styling. Do not deploy code
that reads the new fields before the migration is applied. No local database should
be copied to production. A code rollback can leave the additive columns in place.

Run `python3 manage.py test`, `python3 manage.py check` and
`python3 manage.py makemigrations --check --dry-run`. After release verify the
public policy, links, unchecked checkbox, rejection without acknowledgement and
successful signup/acceptance record using a controlled test account.

## Official references checked 16 December 2026

- ICO right to be informed: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights/individual-rights/right-to-be-informed/
- ICO contract basis: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/a-guide-to-lawful-basis/contract/
- ICO processor contracts: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/accountability-and-governance/guide-to-accountability-and-governance/contracts/
- ICO special category rules: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/special-category-data/what-are-the-rules-on-special-category-data/
- ICO breach response: https://ico.org.uk/for-organisations/advice-for-small-organisations/personal-data-breaches/72-hours-how-to-respond-to-a-personal-data-breach/
- GOV.UK fee: https://www.gov.uk/data-protection-register-notify-ico-personal-data
- ICO cookies: https://ico.org.uk/for-organisations/advice-for-small-organisations/privacy-notices-and-cookies/cookies-and-privacy-notices-in-detail

Some ICO guidance is being updated following the Data (Use and Access) Act 2025;
recheck relevant requirements when finalising the operating procedures.

## Expanded draft for legal review (version 2026-12-16-v2)

The notice now explains membership acceptable use, professional-planner roles and
separate Article 28 agreements, provider contracts, internal privacy/security
procedures, rights requests, breach handling and first-party cookies. This does
not create a completed planner DPA, provider contract or operational handbook.
The operator and legal adviser must finalise those documents and put the described
procedures into practice. Earlier acceptance records must retain their old version.
No re-acceptance has been invented for existing members.

Cookie descriptions reflect the current Django session/CSRF defaults; verify them
again if settings or third-party services change. This policy edit does not install
an optional tracking consent system or implement the retention automation.
