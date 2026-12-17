"""Static reference data with stated provenance.

Everything here is cross-checked at seed time against the downloaded official snapshots
(House seat counts vs. the Clerk's member list, FIPS vs. the MIT/Census FIPS column).
Rows that pass the cross-check are stored as verified; rows that fail raise.
"""

# (USPS, name, FIPS, Census region, House seats per 2020 apportionment)
STATES = [
    ("AL", "Alabama", "01", "South", 7), ("AK", "Alaska", "02", "West", 1),
    ("AZ", "Arizona", "04", "West", 9), ("AR", "Arkansas", "05", "South", 4),
    ("CA", "California", "06", "West", 52), ("CO", "Colorado", "08", "West", 8),
    ("CT", "Connecticut", "09", "Northeast", 5), ("DE", "Delaware", "10", "South", 1),
    ("DC", "District of Columbia", "11", "South", 0), ("FL", "Florida", "12", "South", 28),
    ("GA", "Georgia", "13", "South", 14), ("HI", "Hawaii", "15", "West", 2),
    ("ID", "Idaho", "16", "West", 2), ("IL", "Illinois", "17", "Midwest", 17),
    ("IN", "Indiana", "18", "Midwest", 9), ("IA", "Iowa", "19", "Midwest", 4),
    ("KS", "Kansas", "20", "Midwest", 4), ("KY", "Kentucky", "21", "South", 6),
    ("LA", "Louisiana", "22", "South", 6), ("ME", "Maine", "23", "Northeast", 2),
    ("MD", "Maryland", "24", "South", 8), ("MA", "Massachusetts", "25", "Northeast", 9),
    ("MI", "Michigan", "26", "Midwest", 13), ("MN", "Minnesota", "27", "Midwest", 8),
    ("MS", "Mississippi", "28", "South", 4), ("MO", "Missouri", "29", "Midwest", 8),
    ("MT", "Montana", "30", "West", 2), ("NE", "Nebraska", "31", "Midwest", 3),
    ("NV", "Nevada", "32", "West", 4), ("NH", "New Hampshire", "33", "Northeast", 2),
    ("NJ", "New Jersey", "34", "Northeast", 12), ("NM", "New Mexico", "35", "West", 3),
    ("NY", "New York", "36", "Northeast", 26), ("NC", "North Carolina", "37", "South", 14),
    ("ND", "North Dakota", "38", "Midwest", 1), ("OH", "Ohio", "39", "Midwest", 15),
    ("OK", "Oklahoma", "40", "South", 5), ("OR", "Oregon", "41", "West", 6),
    ("PA", "Pennsylvania", "42", "Northeast", 17), ("RI", "Rhode Island", "44", "Northeast", 2),
    ("SC", "South Carolina", "45", "South", 7), ("SD", "South Dakota", "46", "Midwest", 1),
    ("TN", "Tennessee", "47", "South", 9), ("TX", "Texas", "48", "South", 38),
    ("UT", "Utah", "49", "West", 4), ("VT", "Vermont", "50", "Northeast", 1),
    ("VA", "Virginia", "51", "South", 11), ("WA", "Washington", "53", "West", 10),
    ("WV", "West Virginia", "54", "South", 2), ("WI", "Wisconsin", "55", "Midwest", 8),
    ("WY", "Wyoming", "56", "West", 1),
]

# 2026 U.S. Senate special elections (seats outside Class II on the 2026 ballot).
# Verification policy: official source, OR two independent reputable secondary sources.
SENATE_SPECIALS_2026 = [
    {
        "state_po": "OH", "senate_class": 3,
        "notes": "Special for the remainder of the term won by J.D. Vance in 2022 (Vance became Vice President "
                 "Jan 2025). Appointee Jon Husted holds the seat (senate.gov Class III list).",
    },
    {
        "state_po": "FL", "senate_class": 3,
        "notes": "Special for the remainder of the term won by Marco Rubio in 2022 (Rubio became Secretary of "
                 "State Jan 2025). Appointee Ashley Moody holds the seat (senate.gov Class III list).",
    },
]

# States electing a governor on 2026-11-03. Derived from state constitutional term schedules
# (4-year terms on the midterm cycle; NH and VT 2-year terms). Cross-check at seed time:
# must be 36 states, and 26 of them must also hold a 2026 U.S. Senate race (Ballotpedia, 2026-03-09).
GOVERNOR_STATES_2026 = [
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "FL", "GA", "HI", "ID", "IL", "IA", "KS", "ME", "MD",
    "MA", "MI", "MN", "NE", "NV", "NH", "NM", "NY", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN",
    "TX", "VT", "WI", "WY",
]
GOVERNOR_SENATE_OVERLAP_2026 = 26

# Sources not tied to a downloaded snapshot.
STATIC_SOURCES = [
    {
        "source_id": "census_2020_apportionment",
        "name": "2020 Census Apportionment Results (Table 1)",
        "publisher": "U.S. Census Bureau",
        "url": "https://www.census.gov/data/tables/2020/dec/2020-apportionment-data.html",
        "source_type": "official_government",
        "license_note": "U.S. federal government work — public domain (17 U.S.C. §105).",
        "notes": "Seat counts cross-checked against clerk.house.gov member list at seed time; "
                 "FIPS cross-checked against MIT Election Lab state_fips column.",
    },
    {
        "source_id": "ballotpedia_2026_senate_specials",
        "name": "Ballotpedia: United States Senate special elections, 2026",
        "publisher": "Ballotpedia (Lucy Burns Institute)",
        "url": "https://ballotpedia.org/United_States_Senate_special_elections,_2026",
        "source_type": "nonprofit",
        "license_note": "Cited as reference only; no content copied. Ballotpedia terms restrict automated "
                        "scraping — do not crawl.",
        "notes": "Corroborated by Inside Elections, 'Florida and Ohio Appointments Fill Out Senate Battlefield' "
                 "(https://insideelections.com/news/article/florida-and-ohio-appointments-moody-husted).",
    },
    {
        "source_id": "ballotpedia_2026_gov_senate_overlap",
        "name": "Ballotpedia News: Both gubernatorial and U.S. Senate elections are happening in 26 states in 2026",
        "publisher": "Ballotpedia (Lucy Burns Institute)",
        "url": "https://news.ballotpedia.org/2026/03/09/both-gubernatorial-and-u-s-senate-elections-are-happening-in-26-states-in-2026/",
        "source_type": "nonprofit",
        "license_note": "Cited as reference only; no content copied.",
        "notes": "Used as an independent cross-check of the 36-state governor list (overlap count = 26).",
    },
    {
        "source_id": "editorial_pending_review",
        "name": "StateVerge editorial entry — pending human review",
        "publisher": "StateVerge",
        "url": "internal://review-queue",
        "source_type": "editorial",
        "license_note": "Internal.",
        "notes": "Values typed in by the build agent from general knowledge. NOT verified. Must be checked "
                 "against an official source and marked verified before any publishable render.",
    },
]

# Governor party affiliation is NOT published on the NGA list page. These values are editorial
# entries awaiting human verification (state SOS / governor's office). Never auto-verified.
GOVERNOR_PARTY_PENDING = {
    "AL": "R", "AK": "R", "AZ": "D", "AR": "R", "CA": "D", "CO": "D", "CT": "D", "FL": "R", "GA": "R",
    "HI": "D", "ID": "R", "IL": "D", "IA": "R", "KS": "D", "ME": "D", "MD": "D", "MA": "D", "MI": "D",
    "MN": "D", "NE": "R", "NV": "R", "NH": "R", "NM": "D", "NY": "D", "OH": "R", "OK": "R", "OR": "D",
    "PA": "D", "RI": "D", "SC": "R", "SD": "R", "TN": "R", "TX": "R", "VT": "R", "WI": "D", "WY": "R",
}
