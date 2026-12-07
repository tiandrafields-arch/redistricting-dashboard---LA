# December runoff participation

Civic Lens Data is the product. Provisional Consulting LLC publishes this dashboard, with analysis by Tiandra Fields.

The December 7 statewide snapshot below is preserved. The updated dashboard also uses the corresponding parish workbook. Its 4,412 detailed rows make it possible to report all six congressional district geographies and verify every parish subtotal across all 16 numeric fields. The Secretary of State’s December election guide confirms that Cameron, Iberia, Orleans and St. Bernard had no election. The dashboard opens with December early and absentee counts and a map for the December 12 election. The November 3 primary archive contains the map of full election turnout audited on November 14.

[Current source record and reproducible builds](../README.md) · [December primary sources and checksums](../data/sources/20261207/source_manifest.json) · [Secretary of State election guide](https://www.sos.la.gov/media/x2jfrc1e/louisiana-election-quick-facts.pdf)

## Original December 7 release notes

# December 12, 2026 runoff election: official early participation release

**Reviewed December 7, 2026.** Louisiana Secretary of State early voting statistics report printed **December 7, 2026 at 3:10:05 a.m. Central Time**. Reporting period through **December 6, 2026**. This is an official administrative report, **not a certification of election results or an audited final participation report**. December 12 Election Day has not yet occurred and absentee receipt deadlines have not passed.

Primary source: https://electionstatistics.sos.la.gov/Data/Early_Voting_Statistics/statewide/2026_1212_StatewideStats.pdf

## Statewide figures

| Metric | Official reported ballots |
| :--- | ---: |
| Early and absentee, combined | 179,353 |
| Early voting in person | 145,244 |
| Absentee ballots reported | 34,109 |
| White race field | 114,113 |
| Black race field | 60,121 |
| Other race fields | 5,119 |
| Democratic registration | 71,595 |
| Republican registration | 79,499 |
| No party | 27,800 |
| Other party | 459 |
| Recorded male | 76,997 |
| Recorded female | 102,290 |
| Unallocated between listed sex columns | 66 |

Each independent classification reconciles to the same statewide total, except that the two reported sex columns leave a residual of 66. The residual is **unallocated**, not automatically an additional sex or gender category.

## Parish coverage

The source includes **60 reported parishes**. It does **not list Cameron, Iberia, Orleans, or St. Bernard** for the December report. These are marked *not reported* rather than displayed as zero; a missing entry does not establish that no one voted or that no local contest appears on a given individual's ballot. Verify the individual December ballot with the Secretary of State.

The structured source in `data/processed/early_voting_2026-12-06.json` preserves the 60 individual parish rows, report date, source URL, statuses, exclusions, and all available count dimensions. Verification confirms each parish's race, party and voting method columns sum to its count, and **every statewide metric equals the sum of all 60 reported parishes**.

The interactive reader is under `#december-early-voting`; its implementation is `assets/december-early-voting-20261207.js` and `assets/december-early-voting-20261207.css`. A parish dropdown, readable totals, CSV export and failure state offer keyboard and screen reader access. This is an election specific data layer, separate from the November 3 Senate turnout choropleth and its historical race and gender estimates.

## Limits on interpretation

* **Not certified:** The Secretary of State publishes official early voting *statistics* before the election. Calling them *certified final turnout* would be inaccurate.
* **Not Election Day turnout:** November Senate race participation and December early voting are not the same measure, election or denominator.
* **Not congressional district turnout:** Parish records cannot safely be converted into congressional district turnout without district and precinct allocations from an appropriate official source.
* **Not votes for a candidate:** Voter race, gender, registration party and voting method do not show candidate selection, party vote share or ballot choice.
* **Not fixed for all time:** Later absentee updates and official audited post election reports may revise these figures. Preserve earlier releases to track administrative revisions without mislabeling them as daily voting.

## Next verification targets

1. Compare a later December 2026 SOS early and absentee snapshot against this dated archive, identifying revisions versus new ballots.
2. After the December 12 election, ingest SOS result portal counts for House Districts 5 and 6, checking every precinct and candidate choice. Do not call reporting complete *certified*.
3. Once SOS publishes audited post election statistics, replace provisional labels where justified and reconcile race and parish denominators.
4. For any detailed congressional district early voting maps, obtain SOS district or precinct level source data and enforce geography boundary crosswalk validation.

## Original design proposal

Earlier design proposal, superseded by the Civic Lens Data design: **civic archival editorial**, warm paper `#F7F4ED`, evergreen `#244D49`, deep ink `#21332F`, and restrained ochre `#A26031`. Use Georgia or a locally available serif for editorial titles and a legible system sans serif for labels. Map scales should be sequential and colorblind accessible; do not encode party affiliation into map coloring. Maintain high contrast, a visible keyboard focus ring, readable source timestamps, and printable tables. Replace old navy map colors only after testing contrast and its legends, not by swapping single hex values.

Published source fields are intentionally aggregate and nonpartisan; no individual voter records or tracking are collected.
