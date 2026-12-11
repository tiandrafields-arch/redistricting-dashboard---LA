# Louisiana Congressional Voter & Participation Dashboard

A Civic Lens Data product published by Provisional Consulting LLC. Research by Tiandra Fields.

[Open the dashboard](https://tiandrafields-arch.github.io/redistricting-dashboard---LA/)

## December 7, 2026 release

The Louisiana Secretary of State recorded **179,353 early and absentee ballots** through December 6 for the December 12 election. The December 7 report shows **145,244 in person** and **34,109 absentee**. These cumulative figures can change as registrars receive absentee ballots.

The dashboard opens with December participation. The parish map shows total, in person and absentee ballot counts for the 60 participating parishes. Stripes identify the four parishes without a December election. District figures use the congressional code on each detailed workbook row. District 5 recorded 53,347 ballots and District 6 recorded 49,373 across all contests on those ballots.

The closed November 3 primary archive preserves its map, results and registration snapshot. The November 10 workbook revised November early and absentee participation to 536,190, including 448,588 in person and 87,602 absentee. The November 14 post election reports record 1,500,524 voters among 2,985,998 registrants, or 50.25%. The Senate contest view preserves the November 4 snapshot.

[December data and source checksums](data/sources/20261207/source_manifest.json) · [November revised data and sources](data/processed/parish_participation_2026-11-03_revised.json) · [Official statistical definitions](https://www.sos.la.gov/elections-voting/election-results-statistics)

### December parish profiles and congressional returns

The My parish menu carries the selection into the December map, the archived November map and both voting plan forms. A public parish link contains only the two digit parish code. For example, [the East Baton Rouge profile](https://tiandrafields-arch.github.io/redistricting-dashboard---LA/?parish=17#dec-parish-17) also opens the corresponding HTML record when JavaScript is disabled. Its print and PNG versions include the geographic outline, source date, analyst and publisher. Parishes with no December election have a distinct profile without a ballot count.

The [parish coverage record](data/processed/runoff_coverage_2026-12-12.json) compares all six November House parish rosters, the two December runoff rosters and the December election guide. Rebuild it with `python scripts/build_runoff_coverage.py` and run the December HTML renderer. A parish can span multiple congressional districts. Readers should use the state's precinct lookup for their individual ballot.

Each House race shows the source check time, precinct coverage and state reporting status. After returns begin, the panel shows candidate counts, shares and the state's update time when supplied. The checked in [results snapshot](data/processed/runoff_results_20261212.json) and an official link are available during a feed outage. Each published snapshot comes from a deliberate review of the Secretary of State’s election status, candidate list and returns. The source check time belongs to that review. The official portal link beside each race opens the state’s current report. The dashboard follows the state’s official designation even when all precincts have already reported.

The public results check runs every 15 minutes on election night starting at 8:02 p.m. Central, twice daily during the remainder of December and daily from January 1 through January 8. The checks read the state’s public records and the browser reads the latest successful published check. A failure retains the last verified snapshot and source time. A final January 8 review preserves the state’s then current status in the permanent release. The public schedule is separate from personal notifications.

For a reviewed results release, run the collector from the repository root, inspect both districts and publish the JSON and the matching HTML together.

```sh
python scripts/collect_runoff_results.py --snapshot data/processed/runoff_results_20261212.json --html index.html
```


### Reproduce the published figures

Run from the repository root with Python 3.11 or later and openpyxl. The December build and static HTML renderer use the Python standard library. The source records include the official URLs and checksums. The first command verifies archived files and restores any missing originals.

```sh
python scripts/restore_participation_sources.py
python scripts/build_november_participation.py
python scripts/build_december_early_voting.py
python scripts/render_runoff_early_voting.py
```

The December build reconciles all 16 numeric columns across 4,412 detailed rows, the official parish subtotals and the statewide totals. The December map, parish list, district table and data downloads work with JavaScript disabled.

## Historical October release

Release `20261028.parish.2` puts early voting first and replaces the earlier pending display with a verified snapshot of the two supplied Louisiana Secretary of State workbooks. The observation covers the November 3, 2026 election through October 27, 2026. It is not a certified final election return.

| Measure | Reported count |
|:--|--:|
| Cumulative ballots | 520,942 |
| In person | 448,525 |
| Absentee | 72,417 |
| Parishes reconciled | 64 |

Both workbooks carry the print date October 28, 2026, 3:10:06 a.m. Their footers do not specify a timezone. Later absentee receipts and corrections are outside this snapshot.

## Functional dashboard

The page now includes a real interactive parish map using locally cached official Census geometry, a parish selector, party and race composition, voting method comparisons, a searchable table of all 64 parishes, a CSV export, and a statewide or parish participation scenario calculator. Map paths support pointer selection, keyboard activation, zoom, reset and mouse panning. The menu and table remain available when map rendering fails.

Republican registration uses red, Democratic registration blue, and No Party registration purple. Other parties and undecided survey responses use neutral gray but remain separate concepts. Race and voting method use their own scales. No party registration category is interpreted as candidate preference.

The page uses no external runtime JavaScript, map tiles, font services, analytics or tracking scripts. HTML, CSS, JavaScript, data and simplified boundaries are stored in this repository.

## Data and validation

`data/processed/early_voting_2026.json` is the published structured snapshot. Its status is `verified_snapshot`, not `final_verified`, because validation of a reporting snapshot is not election certification.

`data/processed/early_voting_2026_parishes.csv` contains the audited public parish aggregates and explicit SOS code to Census GEOID crosswalk. `scripts/build_early_voting_snapshot.py` builds the JSON and validates category totals and geographic joins. `scripts/validate_early_voting.py` checks the published output and cached boundary checksum.

All 6,869 detailed aggregate rows in the supplied parish workbook were reconciled to its parish summaries and the separate statewide workbook. All 64 parish totals, methods, race and party categories match. The sum of reported male and female counts is 266 below the statewide total. No gender category is inferred from this residual.

Only one observation date is authenticated by these uploads. The release does not fabricate a daily series, historical comparison or congressional district early voting allocation.

[Full source and methodology record](docs/EARLY_VOTING_METHODS.md)

## Boundaries

`data/louisiana_parishes_2026.geojson` is a verified cache of U.S. Census Bureau TIGERweb BAS 2026 parish geometry, vintage January 1, 2026. `data/boundary_source.json` records the precise query, retrieval timestamp and checksum. The display geometry is generalized at 0.005 degrees and uses EPSG:4326 coordinates. The client projects the coordinates for display; this is not an equal area analytical layer.

SOS parish codes are not Census FIPS codes. The explicit crosswalk was checked using normalized parish names and unique GEOIDs. Parish counts are never assigned to congressional districts.

## Registration and congressional research

The existing October 1, 2026 registration JSON remains unchanged: 2,978,143 statewide registrants and the six official congressional district subtotals. These counts are registration, not turnout. The baseline predates the final registration deadline and is not an election certified turnout denominator.

The October source correction remains: 632,478 of 933,052 Black registrants, or 67.79%, are outside District 2. The earlier whole parish estimate of 81% is withdrawn.

[Registration source record](docs/REGISTRATION_UPDATE_2026-10-01.md)

[Participation Lab and litigation research](https://tiandrafields-arch.github.io/louisiana-congressional-participation-lab/)

[Historical dashboard archive](archive/redistricting_dashboard_legacy_2026-10-21.html)

The congressional map and registration layers are not modified by this parish participation release.

## Polling research

The integrated District 6 polling panel retains the JMC survey as reported by WBRZ on October 9, 2026. It clearly discloses that the full pollster report and questionnaire are not archived here. Only explicitly reported categories are charted. The unattributed 419 respondent screenshot is excluded from quantitative comparison. Polling, administrative participation and registration are never combined into candidate predictions.

## Local checks

```sh
python scripts/validate_early_voting.py
node --check assets/dashboard-v20261028.js
python -m pip install playwright==1.55.0
python -m playwright install chromium
python tests/test_dashboard.py
python -m http.server 8000
```

The browser test starts its own local server and verifies real file loading, all 64 map paths, parish selection, calculator arithmetic, keyboard interactions, zoom, table search, CSV export and a phone viewport. GitHub Actions runs the same tests when interface or data files change.

## Commission and support links

The footer keeps two purposes distinct. [Commission Tia Fields](https://www.tiafields.com/engage) for policy research, spatial analysis, dashboard development and data storytelling. [Support CivicLens Data](https://civiclensdata.com/) to support the separate AI powered civic data platform. Platform support is not a campaign contribution.

## Governance

Only aggregate, nonidentifying information is published. Do not add individual voter records, walk lists, phone lists, addresses or private contact information. Raw workbook hashes establish the source files used; they do not imply that a newer online report was retrieved.

Copyright 2026 Tia Fields / Provisional Consulting LLC. Analysis under CC BY 4.0 unless otherwise stated. Third party data retain their original terms. This is independent descriptive research, not an official government publication, legal advice, a candidate forecast or certified election results.

## October 28 polling and Central Time update

The public Polling section includes the 419 respondent District 6 survey from a confidential source verified by Tia Fields, with a pull date of October 28, 2026. Pull date is distinct from the unspecified survey field dates. All ten initial ballot percentages are displayed separately from the JMC survey. Central Time is used across report labels and metadata. See `docs/POLLING_METHODS.md` for disclosure and interpretation rules.

### District maps and GIS downloads

The district explorer compares Louisiana’s 2024 Act 2 (SB 8) and 2026 Act 2 (SB 121). The December report uses the congressional district code in the Secretary of State’s detailed workbook. For a split parish, each count covers ballots across all contests in that district portion. The historical boundary layer carries no December election counts. The participation map uses the entire parish early and absentee count as the denominator for each group’s share.

The dashboard provides public GeoJSON links for ArcGIS Online and a GeoPackage for ArcGIS Pro or QGIS. The Esri Web Map definition references the three public files and includes styling, popups and bookmarks. An ArcGIS author can create a Web Map item in their organization using that definition as the item data. The site serves the layers directly from its own publication. Sources, vintages and individual map downloads are linked beside the explorer.

To regenerate a release, restore the pinned source files, run the December data build, then build geography, printable briefs, website and GIS downloads in order.

```sh
python scripts/restore_participation_sources.py
python scripts/build_december_early_voting.py
python scripts/build_district_geography.py
python scripts/build_district_briefs.py
python scripts/render_runoff_early_voting.py
python scripts/build_gis_downloads.py
```

The geography build requires pyshp 2.x, Shapely 2.1 or later, pyproj 3.x and pdftotext. The PDF build uses ReportLab, Pillow with WebP support and fontTools. The GeoPackage build uses GDAL with ogr2ogr. The published site serves prebuilt files to readers.

## Subsequent absentee reporting

The separate absentee panel preserves the December 6 baseline and displays newer reconciled statewide and detailed workbook snapshots when available. Net changes since December 6 may include revisions; they are not gross receipts since the December 5 close of in person voting. The scheduled collector validates matching election dates, workbook totals and parish coverage, records source hashes and retrieval times, and retains previous successful snapshots on failure. Archived geography and demographic displays remain dated December 6. Automatic publishing depends on workflow permissions and Pages deployment; run `python scripts/collect_absentee_updates.py` for a manual check.
