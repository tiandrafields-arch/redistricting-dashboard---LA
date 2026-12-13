# Civic Lens Version 2, Phase 1 review

Review branch: `v2-civic-lens`. Base commit: `1b414a296f1b3b7c8cf96c52c1aae4b6a39acb6b`. No main branch, scheduled collector, static runoff snapshot, historical dataset, GIS file or archive changes.

## Raw source inspection

Read the XLSX ZIP/XML worksheets and legacy XLS OLE/BIFF records directly; inspected Numbers IWA compressed string data and the adopted shapefile DBF. No original workbook was edited. Dates are registration vintages, not turnout. May is before the 2026 map; November reflects the current congressional plan. Changes include time and registration changes, not only redistricting.

* `data/sources/20261104/registration_statewide_2026_1101_sta_comb.xlsx`: 34 sheets. Sheet1 statewide party/race; Sheet2 statewide sex/age; Sheets3 and 4 congressional party/race summary and parish detail; Sheets5 and 6 congressional sex/age summary and parish detail. November statewide recorded sex: male 1,336,644, female 1,645,010, unknown 2,866, total 2,984,520. All six Sheet5 district totals reconcile to the statewide total.
* `Data/Registration/2026_0501_sta_comb.xls`: same 34-sheet report structure. May statewide recorded sex: male 1,328,766, female 1,633,286, unknown 2,830, total 2,964,882. Sheets3 to 6 supply prior congressional district and parish detail.
* `Data/Registration/2026_0501_par_comb.xls`: 64 sheets, 82 congressional subtotal rows. Aggregated district totals are 522,493; 502,271; 486,104; 484,021; 488,802; 481,191, summing to 2,964,882. Party/race categories reconcile to these totals. No recorded sex header found in this parish workbook; use the statewide report's congressional parish detail (Sheet6) and statewide parish sex table (Sheet2).
* `Data/Registration/SB121_VTD_assignment.numbers`: readable IWA string table contains GEOID20, COUNTYFP20, VTDST20, NAME20, district, TOT_POP, TOT_BLACK, TOT_WHITE, TOT_HISPAN, VAP_TOTAL, VAP_BLACK, VAP_WHITE, RVTOTAL, RVBLACK, RVDEMTOTAL, RVREPTOTAL; includes VTD identifiers and a single district field. It is not yet a verified old/new crosswalk: full numeric tile rows, uniqueness, assignments and registration vintage were not validated. Compare against official block equivalency and precinct assignments; do not treat census VTD IDs as current election precinct IDs without checking.
* `la_cong_adopted_2026/SB_121_Enrolled/`: DBF contains six district records (DISTRICT_I and NAME, ideal population 776292, shape area and length). It does not include precinct assignments. The companion README records June 3 RDH retrieval from the Legislature. The 2024 and 2026 web GeoJSONs are generalized parish/district intersections, not voter movement estimates.

| Snapshot | CD | Total | White | Black | Other race | Democratic | Republican | No party | Other party | Male | Female | Sex unknown |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| May 1 | 5 | 488802 | 333258 | 134749 | 20795 | 155493 | 201913 | 127468 | 3928 | 219855 | 268531 | 416 |
| May 1 | 6 | 481191 | 193625 | 265017 | 22549 | 243576 | 110333 | 123181 | 4101 | 206942 | 273508 | 741 |
| Nov 1 | 5 | 484980 | 306488 | 162495 | 15997 | 168495 | 191391 | 122101 | 2993 | 216458 | 268309 | 213 |
| Nov 1 | 6 | 501112 | 344861 | 125332 | 30919 | 155094 | 201000 | 140233 | 4785 | 226068 | 274296 | 748 |

The registration counts above are raw sheet values; independent same-vintage geographic reassignment counts still require a validated crosswalk. Recorded sex is the SOS category, not self-identified gender.

## Runoff collector

`.github/workflows/runoff-results.yml` active. Successful run 49128511029 (Dec 13 at 9:34:25 a.m. CST) verified state election, candidate identities and counts: CD5 83,499 Firment, 60,718 Moore, 791/791 precincts, 24/24 absentee units; CD6 80,132 Miguez, 62,091 Banks, 541/541 precincts, 11/11 absentee units. State flag unofficial, update timestamp unavailable. Read-only workflow invokes `scripts/collect_runoff_results.py --github-output` and publishes the two job labels. `assets/runoff-results.js` reads them on the live host. The dated December 7 static JSON is a fallback, not evidence of a failed run. Preserve workflow, script, static panels and JSON; official closeout remains separate.

Main's preexisting browser CI run 49145512481 failed at tests/test_parish_focus.py line 46 (strict legacy navigation array); a December 11 run also failed. The new V2 branch has its own scoped browser check. Legacy test expectations need a deliberate migration before merge.

## Phase 1 scope

Four navigation routes via section=overview, congressional, planner, library. Legacy view/group/measure/parish and hashes remain available; old DOM is retained in the 2026 archive. Existing scripts and sources are untouched. Overview includes the audited November baseline, all seven archived federal races, a dated unofficial December collector summary and a separate descriptive equity explorer. The geographic planner uses audited total participation and gaps, not demographic-based targeting, with parish search, sorting, cycle, local aggregate goal/progress and CSV/print. Race and party are descriptive research filters; sex counts are explicitly early/absentee only. No precinct ranking until matched official data. Sections 02 and 04 link existing map/library tools; Phase 2 normalization is not begun. The preview branch is not published on GitHub Pages.

Outstanding: certified full contest files, December audited participation, complete precinct return and participation files, current precinct geometry and validated old/new assignments, recorded sex full-election participation where published, verified future calendar detail.
