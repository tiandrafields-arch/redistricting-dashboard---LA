# Civic Lens V2 Phase 3 review

Gate: commit c1a9134aa500b4a63bcf9bef9eb9448fa872dee6 passed V2 run 49149902166 and full legacy run 49149902149. Original mobile assertions unchanged. All Phase 3 edits stay on v2-civic-lens.

## Fixed population comparison

The published 2024 Act 2 and 2026 Act 2 legislative district summary reports were checked (all six district totals), including the original 2024 report's explicit 2020 Population and VAP and the 2026 report's updated 2020-based geography. Both total 4,657,757 population and 3,570,548 VAP. See the pinned sources in v2_fixed_census_population.json. Their registration fields use December 2023 and December 2025, so they cannot identify same-vintage registration changes. May and November also use different dates. The Numbers audit checks raw numeric fields, coverage and unallocated totals against the completed VTD review; 578 unresolved units prevent a complete VTD assignment decomposition without a finer official block crosswalk. No area-weighted allocation or candidate preference inference. Only population and VAP are shown as fixed Census plan totals, not detailed demographic shifts.

## Calendars

SOS index reviewed December 13, 2026. 2027 revision December 2026: six currently listed election dates (Feb 6, Mar 13, Apr 17, May 29, Oct 9, Nov 20). 2028 revision November 2024: Mar 25, May 6, Nov 7, Dec 16. Dates, qualifying and ballot deadlines are transcribed from official index and calendars, with ordinary absentee scope, holiday notes and separate presidential qualifying. An older rendered 2027 PDF image contains a Jan 9 special date and narrower special-election district text; the revised December calendar text and current SOS web notice were preferred. Confirm special election scope and later revisions directly with SOS. Sources: https://www.sos.la.gov/elections-voting/election-dates, https://www.sos.la.gov/media/byfpyc5f/elections-calendar-2027.pdf, https://www.sos.la.gov/media/lppk0ch5/elections-calendar-2028.pdf. No future event or office is guaranteed.

## Boundary education

All 64 parishes have geometry screening reference counts from the existing 3,574 January 2026 precinct records. 1,064 whole geometry changes in 28 parishes, one unresolved. Descriptive cutoffs of 25 and 50 changed geometries are user-controlled filters, not voter counts or inferred party preferences. Public ballot/precinct education only; no demographic or partisan targeting. Precinct lookup uses parish, public identifier/name and geometry status; no precinct turnout until matched audited records exist.

## Audited December turnout

The pending JSON is a status record with no numeric turnout. The browser validates reviewed release schema, date, sources, hashes, unique parish rows and reconciled totals before displaying audited turnout. SOS post-election workbook indexes were not independently accessible during this review; no new audited release claimed. build_v2_december_turnout.py accepts the two official workbooks after documented review of audit date and denominator scope, verifies election date, footer dates and reconciles every state and parish block. Run on review branch and review output; this is not an automated certification or an overwrite of the scheduled House collector. The current loader supports the known SOS format; changes in future workbook format fail closed. No scheduled workflow was modified.
