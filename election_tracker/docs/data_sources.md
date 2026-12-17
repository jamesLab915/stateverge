# Data sources, licensing and verification policy

Raw snapshots live in `data/raw/<YYYY-MM-DD>/` with a `manifest.json` (URL, retrieved_at, sha256,
license). Seeding and importing read only from a snapshot, so builds are reproducible offline.
`python -m election_tracker fetch-sources` downloads a new snapshot. Each file is a single GET of
something the publisher offers for download; nothing is crawled.

| File | Publisher | Used for | License / terms |
|---|---|---|---|
| `senate_senators_cfm.xml` | U.S. Senate | all 100 senators: party, state, **class**, bioguide | U.S. gov work, public domain |
| `senate_party_division.html` | U.S. Senate Historical Office | cross-check of the 53 R / 45 D / 2 I split | public domain |
| `senate_democrats_members.html` | Senate Democratic Caucus | confirms independents King and Sanders caucus with the Democrats | official caucus site; facts only |
| `clerk_house_MemberData.xml` | Office of the Clerk, U.S. House (published 2026-10-01) | 435 voting seats: holder, party, caucus, vacancies | public domain |
| `nga_governors.html` | National Governors Association | governor **names** (the page has no party field) | robots.txt allows; crawl-delay 10; facts only |
| `mit_1976-2024-president.csv` | MIT Election Data + Science Lab (Harvard Dataverse doi:10.7910/DVN/42MVDX, v10) | presidential results by state, 2000–2024 | **CC0 1.0** |
| `mit_sources-president.tab` | MIT Election Data + Science Lab | per-state official source of each return | CC0 1.0 |

Cited, not downloaded (terms restrict automated access, or only a single fact is needed):

- Ballotpedia, *U.S. Senate special elections, 2026* (OH + FL specials), corroborated by Inside
  Elections, *Florida and Ohio Appointments Fill Out Senate Battlefield*.
- Ballotpedia News (2026-03-09): 26 states hold both governor and Senate races in 2026. Used as an
  independent cross-check of the 36-state governor list.
- U.S. Census Bureau 2020 apportionment (House seats per state). Cross-checked against the Clerk
  file at seed time; FIPS codes are cross-checked against MIT's `state_fips`.

## Verification policy

- `verified`: the value comes from an official source snapshot, **or** from two independent
  reputable secondary sources, **or** from a structural rule cross-checked against one (e.g. the
  governor list).
- `needs_review`: an editorial value typed in by a person or agent. It never appears as fact on a
  publishable image. Rendering it needs `--allow-unverified`, which stamps the image
  **DRAFT · NOT FOR PUBLICATION**.
- A reviewer runs `python -m election_tracker mark-verified <table> <rowid> --by <name>`. The change
  is logged in `change_history` and can be reversed with `rollback`.

## Known source caveats

- **MIT presidential file:** ballot-accounting rows (OVERVOTES, UNDERVOTES, BLANK, VOID, SPOILED;
  50 rows in 2000–2024, e.g. DC 2024) are excluded because they are not votes for any candidate. The
  published `totalvotes` is kept. Fusion lines (NY/CT Working Families, Conservative, etc.) are
  credited to the major-party nominee, and `party_detailed` keeps the ballot line. MEDSL totals can
  differ slightly from FEC compilations (2000 Gore: 50,996,062 here vs ~50.999M in FEC).
- **House incumbents** are matched by district *number*. Mid-decade redistricting since 2024
  (e.g. TX, CA, NC, MO, OH, UT) changed lines, so "incumbent of district N" is not necessarily the
  2026 nominee there. Check against each state's enacted 2026 map before showing district-level
  matchups.
- **Senate appointees:** the 2026-10-15 Senate file lists Alan Armstrong (R-OK) and Darline Graham
  (R-SC) in Class II seats. Both seats are on the 2026 ballot as regular elections. Whether either
  state also runs a separate special for the remainder of the current term has not been verified.
- **Specials:** OH and FL Class III specials are entered (`election_type='special'`). No other 2026
  specials (Senate or House) are entered. The two House vacancies (FL-20, TX-23) are recorded as
  vacant, and any special elections for them are not entered.
- **FiveThirtyEight** shut down in 2025, so it is not a source here. Race ratings (Cook, Sabato,
  Inside Elections) are not connected. They need licensed or permitted access, and ratings are
  stored as FORECAST only.
