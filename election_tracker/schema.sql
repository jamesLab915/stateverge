-- STATEVERGE ELECTION TRACKER — SQLite schema v1
-- Every data table carries: source_id, last_updated, last_verified, verification_status, notes.
-- change_history triggers are generated in db.py from this schema (one set per data table).

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sources (
    source_id     TEXT PRIMARY KEY,               -- e.g. 'senate_gov_senators_xml_20261015'
    name          TEXT NOT NULL,
    publisher     TEXT NOT NULL,
    url           TEXT NOT NULL,
    source_type   TEXT NOT NULL CHECK (source_type IN
                    ('official_government','academic','nonprofit','media','editorial','derived')),
    license_note  TEXT NOT NULL,
    retrieved_at  TEXT,                            -- ISO-8601 UTC
    local_path    TEXT,                            -- raw snapshot, relative to election_tracker/
    sha256        TEXT,
    notes         TEXT
);

CREATE TABLE IF NOT EXISTS states (
    state_po            TEXT PRIMARY KEY,          -- USPS code
    name                TEXT NOT NULL UNIQUE,
    fips                TEXT NOT NULL UNIQUE,
    census_region       TEXT NOT NULL,
    is_state            INTEGER NOT NULL CHECK (is_state IN (0,1)),   -- DC = 0
    house_seats_2020    INTEGER NOT NULL CHECK (house_seats_2020 >= 0),
    source_id           TEXT NOT NULL REFERENCES sources(source_id),
    last_updated        TEXT NOT NULL,
    last_verified       TEXT,
    verification_status TEXT NOT NULL DEFAULT 'unverified'
                        CHECK (verification_status IN ('verified','unverified','needs_review','disputed')),
    notes               TEXT
);

-- Current seat holders (the "holdover" baseline for Senate math, House composition, governors).
CREATE TABLE IF NOT EXISTS officeholders (
    officeholder_id     INTEGER PRIMARY KEY,
    office              TEXT NOT NULL CHECK (office IN ('senate','house','governor')),
    state_po            TEXT NOT NULL REFERENCES states(state_po),
    district            INTEGER,                   -- house only; 0 = at-large
    senate_class        INTEGER CHECK (senate_class IN (1,2,3)),
    name                TEXT,                      -- NULL when vacant
    party               TEXT CHECK (party IN ('D','R','I','L','G','OTH','VACANT')),  -- NULL = unknown
    caucus              TEXT CHECK (caucus IN ('D','R','NONE')),
    bioguide_id         TEXT,
    as_of               TEXT NOT NULL,             -- date the source reflects
    source_id           TEXT NOT NULL REFERENCES sources(source_id),
    last_updated        TEXT NOT NULL,
    last_verified       TEXT,
    verification_status TEXT NOT NULL DEFAULT 'unverified'
                        CHECK (verification_status IN ('verified','unverified','needs_review','disputed')),
    notes               TEXT,
    UNIQUE (office, state_po, district, senate_class)
);

CREATE TABLE IF NOT EXISTS races (
    race_id             TEXT PRIMARY KEY,          -- e.g. '2026-SEN-OH-S3', '2026-HOU-TX-07', '2026-GOV-GA'
    cycle_year          INTEGER NOT NULL,
    election_date       TEXT NOT NULL,             -- general election date (ISO)
    state_po            TEXT NOT NULL REFERENCES states(state_po),
    district            INTEGER,                   -- house only; 0 = at-large
    office              TEXT NOT NULL CHECK (office IN ('senate','house','governor','president')),
    senate_class        INTEGER CHECK (senate_class IN (1,2,3)),
    election_type       TEXT NOT NULL CHECK (election_type IN ('regular','special','runoff','primary')),
    incumbent_name      TEXT,
    incumbent_party     TEXT CHECK (incumbent_party IN ('D','R','I','L','G','OTH','VACANT')),
    incumbent_running   INTEGER CHECK (incumbent_running IN (0,1)),   -- NULL = not verified
    race_status         TEXT NOT NULL DEFAULT 'scheduled'
                        CHECK (race_status IN ('scheduled','polls_open','counting','called','certified','cancelled')),
    rating              TEXT CHECK (rating IN ('solid_d','likely_d','lean_d','tossup','lean_r','likely_r','solid_r')),
    rating_source_id    TEXT REFERENCES sources(source_id),
    rating_as_of        TEXT,
    source_id           TEXT NOT NULL REFERENCES sources(source_id),
    last_updated        TEXT NOT NULL,
    last_verified       TEXT,
    verification_status TEXT NOT NULL DEFAULT 'unverified'
                        CHECK (verification_status IN ('verified','unverified','needs_review','disputed')),
    notes               TEXT,
    CHECK (office != 'house' OR district IS NOT NULL),
    CHECK (office != 'senate' OR senate_class IS NOT NULL),
    CHECK (rating IS NULL OR rating_source_id IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS idx_races_cycle_office ON races(cycle_year, office);

CREATE TABLE IF NOT EXISTS candidates (
    candidate_id        INTEGER PRIMARY KEY,
    race_id             TEXT NOT NULL REFERENCES races(race_id),
    name                TEXT NOT NULL,
    party               TEXT NOT NULL CHECK (party IN ('D','R','I','L','G','OTH')),
    party_detailed      TEXT,
    caucus              TEXT CHECK (caucus IN ('D','R','NONE')),
    is_incumbent        INTEGER NOT NULL DEFAULT 0 CHECK (is_incumbent IN (0,1)),
    status              TEXT NOT NULL CHECK (status IN ('declared','nominee','withdrawn','won','lost')),
    source_id           TEXT NOT NULL REFERENCES sources(source_id),
    last_updated        TEXT NOT NULL,
    last_verified       TEXT,
    verification_status TEXT NOT NULL DEFAULT 'unverified'
                        CHECK (verification_status IN ('verified','unverified','needs_review','disputed')),
    notes               TEXT,
    UNIQUE (race_id, name)
);

CREATE TABLE IF NOT EXISTS polls (
    poll_id             INTEGER PRIMARY KEY,
    race_id             TEXT NOT NULL REFERENCES races(race_id),
    pollster            TEXT NOT NULL,
    sponsor             TEXT,
    field_start         TEXT NOT NULL,
    field_end           TEXT NOT NULL,
    sample_size         INTEGER CHECK (sample_size > 0),
    population          TEXT CHECK (population IN ('LV','RV','A','V')),
    methodology         TEXT,                      -- 'live phone', 'online panel', 'IVR/text', ...
    margin_of_error     REAL CHECK (margin_of_error > 0),
    source_id           TEXT NOT NULL REFERENCES sources(source_id),
    last_updated        TEXT NOT NULL,
    last_verified       TEXT,
    verification_status TEXT NOT NULL DEFAULT 'unverified'
                        CHECK (verification_status IN ('verified','unverified','needs_review','disputed')),
    notes               TEXT,
    CHECK (field_end >= field_start)
);

CREATE TABLE IF NOT EXISTS poll_results (
    poll_result_id      INTEGER PRIMARY KEY,
    poll_id             INTEGER NOT NULL REFERENCES polls(poll_id) ON DELETE CASCADE,
    candidate_id        INTEGER REFERENCES candidates(candidate_id),   -- NULL = undecided/other bucket
    label               TEXT NOT NULL,             -- candidate name or 'Undecided'
    pct                 REAL NOT NULL CHECK (pct >= 0 AND pct <= 100),
    source_id           TEXT NOT NULL REFERENCES sources(source_id),
    last_updated        TEXT NOT NULL,
    last_verified       TEXT,
    verification_status TEXT NOT NULL DEFAULT 'unverified'
                        CHECK (verification_status IN ('verified','unverified','needs_review','disputed')),
    notes               TEXT
);

CREATE TABLE IF NOT EXISTS results (
    result_id           INTEGER PRIMARY KEY,
    race_id             TEXT NOT NULL REFERENCES races(race_id),
    candidate_id        INTEGER NOT NULL REFERENCES candidates(candidate_id),
    votes               INTEGER NOT NULL CHECK (votes >= 0),
    reporting_pct       REAL CHECK (reporting_pct >= 0 AND reporting_pct <= 100),
    result_status       TEXT NOT NULL CHECK (result_status IN ('unofficial','official','certified')),
    is_called_winner    INTEGER NOT NULL DEFAULT 0 CHECK (is_called_winner IN (0,1)),
    called_by_source_id TEXT REFERENCES sources(source_id),
    reported_at         TEXT NOT NULL,
    source_id           TEXT NOT NULL REFERENCES sources(source_id),
    last_updated        TEXT NOT NULL,
    last_verified       TEXT,
    verification_status TEXT NOT NULL DEFAULT 'unverified'
                        CHECK (verification_status IN ('verified','unverified','needs_review','disputed')),
    notes               TEXT,
    UNIQUE (race_id, candidate_id, reported_at),
    CHECK (is_called_winner = 0 OR called_by_source_id IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS historical_results (
    hist_id             INTEGER PRIMARY KEY,
    year                INTEGER NOT NULL,
    office              TEXT NOT NULL CHECK (office IN ('president','senate','house','governor')),
    state_po            TEXT NOT NULL REFERENCES states(state_po),
    district            INTEGER,
    candidate           TEXT,                      -- as published; NULL for 'other' buckets
    party_detailed      TEXT,
    party_simplified    TEXT NOT NULL CHECK (party_simplified IN ('D','R','L','OTH')),
    writein             INTEGER NOT NULL DEFAULT 0,
    votes               INTEGER NOT NULL CHECK (votes >= 0),
    total_votes         INTEGER NOT NULL CHECK (total_votes > 0),
    source_id           TEXT NOT NULL REFERENCES sources(source_id),
    last_updated        TEXT NOT NULL,
    last_verified       TEXT,
    verification_status TEXT NOT NULL DEFAULT 'unverified'
                        CHECK (verification_status IN ('verified','unverified','needs_review','disputed')),
    notes               TEXT
);
CREATE INDEX IF NOT EXISTS idx_hist_year_state ON historical_results(year, office, state_po);

CREATE TABLE IF NOT EXISTS events (
    event_id            INTEGER PRIMARY KEY,
    event_type          TEXT NOT NULL CHECK (event_type IN
                          ('filing','primary_result','withdrawal','endorsement','rating_change','poll_release',
                           'debate','lawsuit','redistricting','vacancy','special_election','result','call',
                           'certification','other')),
    race_id             TEXT REFERENCES races(race_id),
    occurred_at         TEXT NOT NULL,
    headline            TEXT NOT NULL,
    details             TEXT,
    importance_score    INTEGER NOT NULL DEFAULT 50 CHECK (importance_score BETWEEN 0 AND 100),
    source_id           TEXT NOT NULL REFERENCES sources(source_id),
    last_updated        TEXT NOT NULL,
    last_verified       TEXT,
    verification_status TEXT NOT NULL DEFAULT 'unverified'
                        CHECK (verification_status IN ('verified','unverified','needs_review','disputed')),
    notes               TEXT
);

-- Fields we know exist but could not verify: surfaced by `gaps` and on charts as "not yet entered".
CREATE TABLE IF NOT EXISTS data_gaps (
    gap_id       INTEGER PRIMARY KEY,
    table_name   TEXT NOT NULL,
    row_key      TEXT NOT NULL,
    field        TEXT NOT NULL,
    reason       TEXT NOT NULL,
    created_at   TEXT NOT NULL,
    resolved_at  TEXT,
    UNIQUE (table_name, row_key, field)
);

CREATE TABLE IF NOT EXISTS change_history (
    change_id    INTEGER PRIMARY KEY,
    table_name   TEXT NOT NULL,
    row_rowid    INTEGER NOT NULL,
    op           TEXT NOT NULL CHECK (op IN ('INSERT','UPDATE','DELETE')),
    old_row      TEXT,                             -- JSON, NULL for INSERT
    new_row      TEXT,                             -- JSON, NULL for DELETE
    changed_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_history_row ON change_history(table_name, row_rowid);

-- Presidential (or any office) state-level summary: D / R / other / total / margin.
CREATE VIEW IF NOT EXISTS historical_state_summary AS
SELECT year, office, state_po,
       SUM(CASE WHEN party_simplified = 'D' THEN votes ELSE 0 END)                AS dem_votes,
       SUM(CASE WHEN party_simplified = 'R' THEN votes ELSE 0 END)                AS rep_votes,
       SUM(CASE WHEN party_simplified NOT IN ('D','R') THEN votes ELSE 0 END)     AS other_votes,
       MAX(total_votes)                                                           AS total_votes,
       ROUND(100.0 * (SUM(CASE WHEN party_simplified = 'D' THEN votes ELSE 0 END)
                    - SUM(CASE WHEN party_simplified = 'R' THEN votes ELSE 0 END))
             / MAX(total_votes), 2)                                               AS margin_d_minus_r_pct,
       MIN(verification_status)                                                   AS verification_status,
       MAX(source_id)                                                             AS source_id,
       MAX(last_updated)                                                          AS last_updated
FROM historical_results
WHERE district IS NULL
GROUP BY year, office, state_po;
