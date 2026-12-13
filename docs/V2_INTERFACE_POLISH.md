# Civic Lens interface polish

## Review branch

Branch: `v2_interface_polish`

Production base: `0d75bb0bf1b4babec9d0574011098a625a7d1467`

This branch contains the requested interface changes and their regression coverage. It does not deploy or merge production.

## Interface changes

1. Removed the internal resident review label.
2. Moved the parish and election selectors into one sticky bar immediately below primary navigation. Overview, Parish Comparison, Explorer, planning geography, and precinct geography use the same active parish. Additional comparisons use a search field. Preserved archive controls remain inside the archive.
3. Statewide Overview Card 2 now reports participation gap: 1,485,474 registered voters and 49.75% who did not vote. Both values are calculated from the verified November audit. Selecting a parish restores the difference from statewide turnout in percentage points. December remains pending when its audit is unavailable.
4. Added a compact race selector with U.S. Senate selected initially and House Districts 1 through 6 available individually. Exactly one race panel is displayed. Arrow keys, Home, End, and direct race anchors work.
5. Added Source and audit notes disclosures to the primary KPI cards, voting method and registration cards, and each November race panel. Source dates, scope, unofficial status, and certification caveats remain available.
6. Hydrated resident views from the same verified source snapshots embedded in the document, then refreshed the canonical files asynchronously. Direct parish, demographic, and election links render immediately. December links show the pending December banner on initial load.

The sticky shell height is measured after layout and font changes. Scroll offsets keep modern headings and legacy anchors clear. Version 2 navigation uses immediate scrolling to avoid a second smooth animation moving a heading beneath the bar. The calendar follows the URL when navigating Back or Forward, and changing election or demographic context preserves edited planning goals.

## Data and archive preservation

No source dataset, CSV file, data pipeline, election collector, scheduled collector workflow, or Version 1 archive file changed.

The existing archive portion of `index.html`, from `details#v2-legacy` through the end of the document, remains byte identical to the production base. Its SHA256 is `b12fd7681269a530d1c8abf67fdb67f6be83525aac141812451e758315f69aff`.

The existing filtered data and planning CSV schemas, filenames, coverage definitions, and counts remain intact. Tests still download and inspect these exports.

Historical `view`, `group`, and `measure` parameters remain owned by the archive. The `congressional` and `planner` section aliases still open the appropriate Explorer modules. The exact Concordia entry remains supported:

`?view=overview&group=all&measure=rate&parish=15#runoffs`

The inline initial snapshot is a rendering copy of four existing sources, not a new data authority. `test_initial_snapshot_matches_sources` compares the complete embedded baseline, neighbor reference, December audit state, and 79 November registration rows with their canonical files. A future change to any of these canonical snapshots requires the rendering copy to be refreshed as well. The browser retains the original source validation before accepting either initial or refreshed data.

## Verification coverage

The interface suite runs Chromium at 320px, 390px, 768px, and 1440px. At each width it checks:

1. One shared parish selector and one shared election selector.
2. Sticky positioning after scrolling both Comparison and Explorer, heading clearance, and no horizontal document overflow.
3. Statewide gap, parish comparison, cross section state changes, and URL updates.
4. Context Bridge preservation of parish and election.
5. All seven race choices, one visible table, and keyboard interaction.
6. Closed source disclosures that reveal the preserved caveats when opened.
7. Exact Concordia legacy parameters, runoff anchor placement, and browser history.
8. Zero console errors, page exceptions, and HTTP failures in the successful local acceptance scenarios.

Initial hydration is also tested while the real local source responses are delayed. Comparison rows, demographic rows, and the December pending banner must already exist at DOMContentLoaded before the baseline response finishes. These tests do not replace the data with fabricated fixtures.

The existing Version 2 suites retain their source reconciliation, calendar, geography, goal storage, alias, and CSV assertions. The older results release test now visits the preserved November archive for its original seven races and 41 candidates, then checks the current Concordia planner and the Orleans no election guard separately.

Both the resident verification workflow and the existing dashboard regression workflow run on this branch. The resident workflow additionally saves screenshots and machine readable results as the `resident-interface-verification` artifact. The current outcome is available in the branch's GitHub Actions runs and pull request checks.

## Public network scope

Local browser acceptance verifies this branch's assets and preserved data. Tests using controlled runoff fixtures separately verify valid, unofficial, official, and unavailable source behavior. These fixtures are explicit regression scenarios and do not establish live API availability.

The preceding production verification observed HTTP 403 responses from the public GitHub runoff workflow API. This polish pass does not change that API integration or its collectors. Any real network verification is reported separately from local acceptance and must not be represented as a production deployment of this branch.
