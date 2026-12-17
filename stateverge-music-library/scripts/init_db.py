#!/usr/bin/env python3
import sqlite3, json, os

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'music_library.db')

SCHEMA = """
CREATE TABLE IF NOT EXISTS songs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL UNIQUE, composer TEXT, year INTEGER,
    public_domain INTEGER DEFAULT 1, category TEXT, style TEXT,
    bpm_range TEXT, mood TEXT, copyright_notes TEXT,
    created_at TEXT DEFAULT (datetime('now')), updated_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS prompts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    song_id INTEGER NOT NULL REFERENCES songs(id),
    version_key TEXT NOT NULL, prompt_text TEXT NOT NULL,
    bpm INTEGER, has_vocals INTEGER DEFAULT 0,
    status TEXT DEFAULT 'pending', suno_url TEXT, audio_path TEXT,
    created_at TEXT DEFAULT (datetime('now')), updated_at TEXT DEFAULT (datetime('now')),
    UNIQUE(song_id, version_key)
);
CREATE TABLE IF NOT EXISTS scenes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scene_key TEXT NOT NULL UNIQUE, label TEXT, description TEXT, footage_path TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS song_scenes (
    song_id INTEGER REFERENCES songs(id),
    scene_id INTEGER REFERENCES scenes(id),
    priority INTEGER DEFAULT 1,
    PRIMARY KEY (song_id, scene_id)
);
CREATE TABLE IF NOT EXISTS videos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    song_id INTEGER REFERENCES songs(id), prompt_id INTEGER REFERENCES prompts(id),
    scene_id INTEGER REFERENCES scenes(id), version_type TEXT, duration_min INTEGER,
    output_path TEXT, status TEXT DEFAULT 'pending',
    created_at TEXT DEFAULT (datetime('now')), updated_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS youtube_metadata (
    id INTEGER PRIMARY KEY AUTOINCREMENT, video_id INTEGER REFERENCES videos(id),
    title TEXT, description TEXT, tags TEXT, playlist TEXT,
    yt_video_id TEXT, published_at TEXT, view_count INTEGER DEFAULT 0,
    status TEXT DEFAULT 'draft',
    created_at TEXT DEFAULT (datetime('now')), updated_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS pipeline_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, run_time TEXT DEFAULT (datetime('now')),
    stage TEXT, song_id INTEGER, status TEXT, message TEXT, details TEXT
);
"""

SONGS = [
    ("Amazing Grace",           "John Newton",        1779, "hymn",      "worship",              "54-60", "uplifting"),
    ("What a Friend We Have",   "Joseph Scriven",     1855, "hymn",      "worship",              "58-64", "comforting"),
    ("Blessed Assurance",       "Fanny Crosby",       1873, "hymn",      "worship",              "62-68", "joyful"),
    ("Nearer My God to Thee",   "Sarah Adams",        1841, "hymn",      "worship",              "50-56", "reverent"),
    ("Rock of Ages",            "Augustus Toplady",   1763, "hymn",      "worship",              "58-64", "steadfast"),
    ("Greensleeves",            "Anonymous",          1580, "folk",      "folk-acoustic",        "58-64", "melancholic"),
    ("Scarborough Fair",        "Traditional",        1670, "folk",      "folk-acoustic",        "60-66", "nostalgic"),
    ("Danny Boy",               "Frederic Weatherly", 1913, "folk",      "folk-ballad",          "52-58", "emotional"),
    ("Auld Lang Syne",          "Robert Burns",       1788, "folk",      "folk-ensemble",        "64-70", "nostalgic"),
    ("Shenandoah",              "Traditional",        1800, "folk",      "folk-ambient",         "50-56", "longing"),
    ("Clair de Lune",           "Debussy",            1905, "classical", "classical-piano",      "54-70", "dreamy"),
    ("Gymnopedie No.1",         "Satie",              1888, "classical", "classical-piano",      "50-56", "meditative"),
    ("Nocturne Op.9 No.2",      "Chopin",             1832, "classical", "classical-piano",      "56-62", "romantic"),
    ("Air on the G String",     "Bach",               1717, "classical", "classical-orchestral", "54-60", "majestic"),
    ("Rhapsody in Blue",        "Gershwin",           1924, "jazz",      "jazz-classical",       "64-84", "vibrant"),
    ("Canon in D",              "Pachelbel",          1680, "classical", "classical-piano",      "68-74", "peaceful"),
    ("Moonlight Sonata",        "Beethoven",          1801, "classical", "classical-piano",      "48-54", "melancholic"),
    ("Fur Elise",               "Beethoven",          1810, "classical", "classical-piano",      "62-68", "gentle"),
    ("Ode to Joy",              "Beethoven",          1824, "classical", "orchestral",           "74-82", "triumphant"),
    ("La Mer",                  "Debussy",            1905, "classical", "orchestral",           "58-64", "expansive"),
]

PROMPTS = {
    "Amazing Grace": [
        ("version_1_vocal",        "Modern worship female vocal cover of Amazing Grace, cinematic piano accompaniment, emotional and uplifting, reverb-heavy, New York City atmosphere, slow tempo 58bpm, strings underneath", 58, 1),
        ("version_2_instrumental", "Amazing Grace instrumental, ambient lo-fi piano, soft pads, gentle NYC night ambience, 56bpm, peaceful and meditative, no vocals", 56, 0),
        ("version_3_cinematic",    "Amazing Grace cinematic orchestral reinterpretation, sweeping strings, French horn, slow sunrise feel, 54bpm, emotional climax", 54, 0),
    ],
    "What a Friend We Have": [
        ("version_1_vocal",        "What a Friend We Have in Jesus, warm worship ballad, female vocal, soft piano and cello, 60bpm, Brooklyn Bridge evening atmosphere, tender and comforting", 60, 1),
        ("version_2_instrumental", "What a Friend We Have instrumental lo-fi, gentle piano loop, ambient city hum, 58bpm, vinyl warmth, no vocals", 58, 0),
    ],
    "Blessed Assurance": [
        ("version_1_vocal",        "Blessed Assurance traditional hymn, uplifting female worship vocal, piano and light strings, 66bpm, Governors Island open sky mood, joyful and assured", 66, 1),
        ("version_2_lofi",         "Blessed Assurance lo-fi reinterpretation, soft piano, gentle brush drums, 64bpm, warm analog sound, NYC waterfront, instrumental", 64, 0),
    ],
    "Nearer My God to Thee": [
        ("version_1_vocal",        "Nearer My God to Thee, slow devotional hymn, solo female voice, sparse piano, 52bpm, Hudson River sunset, deeply moving and reverent", 52, 1),
        ("version_2_ambient",      "Nearer My God to Thee ambient instrumental, soft strings and piano pads, 50bpm, golden light feeling, peaceful and transcendent, no vocals", 50, 0),
    ],
    "Rock of Ages": [
        ("version_1_vocal",        "Rock of Ages classic hymn, powerful worship vocal, organ and strings, 62bpm, Manhattan night skyline, steadfast and powerful", 62, 1),
        ("version_2_lofi",         "Rock of Ages lo-fi piano cover, gentle reinterpretation, soft city night ambience, 60bpm, warm and grounding, no vocals", 60, 0),
    ],
    "Greensleeves": [
        ("version_1_folk",         "Greensleeves acoustic folk reinterpretation, fingerpicked guitar, female breathy vocal, 62bpm, misty NYC waterfront atmosphere, tender and melancholic", 62, 1),
        ("version_2_instrumental", "Greensleeves ambient lo-fi instrumental, soft piano and cello, 60bpm, vinyl warmth, rain ambience, no vocals", 60, 0),
    ],
    "Scarborough Fair": [
        ("version_1_folk",         "Scarborough Fair traditional folk, acoustic guitar, soft female vocal, 64bpm, Brooklyn waterfront sunset, nostalgic and ethereal", 64, 1),
        ("version_2_instrumental", "Scarborough Fair lo-fi instrumental, fingerpicked guitar with light piano, harbor ambience, 62bpm, gentle and wistful, no vocals", 62, 0),
    ],
    "Danny Boy": [
        ("version_1_vocal",        "Danny Boy emotional ballad, warm male tenor vocal, piano and strings, 56bpm, Staten Island Ferry crossing, Irish folk tradition, deeply moving", 56, 1),
        ("version_2_instrumental", "Danny Boy instrumental, solo cello with piano, 54bpm, harbor and water sounds, nostalgic and cinematic, no vocals", 54, 0),
    ],
    "Auld Lang Syne": [
        ("version_1_vocal",        "Auld Lang Syne New Year folk song, warm ensemble vocal, acoustic guitar and piano, 68bpm, NYC skyline midnight, nostalgic and celebratory", 68, 1),
        ("version_2_lofi",         "Auld Lang Syne lo-fi instrumental, soft piano melody, gentle city ambience, 66bpm, reflective and warm, no vocals", 66, 0),
    ],
    "Shenandoah": [
        ("version_1_vocal",        "Shenandoah American folk ballad, deep baritone vocal, sparse acoustic guitar, 52bpm, Hudson River wide open water, longing and majestic", 52, 1),
        ("version_2_ambient",      "Shenandoah ambient instrumental, soft strings and piano, 50bpm, river water sounds, wide and spacious, no vocals", 50, 0),
    ],
    "Clair de Lune": [
        ("version_1_lofi",         "Clair de Lune by Debussy lo-fi jazz piano, late night NYC drive, 68bpm, soft brushed drums, distant city ambience, vinyl warmth, melancholic, instrumental only", 68, 0),
        ("version_2_ambient",      "Clair de Lune ambient, sparse piano notes, reverb hall effect, city rain sounds, 55bpm, floating and dreamy, no rhythm section", 55, 0),
    ],
    "Gymnopedie No.1": [
        ("version_1_lofi",         "Gymnopedie No 1 by Satie lo-fi piano, slow 54bpm, rainy NYC street, soft piano with rain ambience, tape hiss, dreamy and floating, no drums", 54, 0),
        ("version_2_ambient",      "Gymnopedie No 1 ambient, solo piano with reverb, 52bpm, late night city feeling, minimal and meditative, no percussion", 52, 0),
    ],
    "Nocturne Op.9 No.2": [
        ("version_1_lofi",         "Chopin Nocturne Op 9 No 2 lo-fi jazz piano cover, golden hour Manhattan, 60bpm, warm analog piano, subtle jazz reharmonization, soft traffic, nostalgic, instrumental only", 60, 0),
        ("version_2_vocal",        "Nocturne Op 9 No 2 inspired melody, soft female wordless vocal, piano and cello, 58bpm, intimate and romantic, New York evening", 58, 1),
    ],
    "Air on the G String": [
        ("version_1_cinematic",    "Air on the G String by Bach cinematic orchestral lo-fi, sunrise over Manhattan skyline, strings with soft synth pads, 58bpm, reverb-heavy, emotional and expansive, instrumental", 58, 0),
        ("version_2_lofi",         "Air on the G String lo-fi, solo cello and soft piano, 56bpm, sunrise timelapse mood, peaceful and majestic, vinyl warmth, no percussion", 56, 0),
    ],
    "Rhapsody in Blue": [
        ("version_1_lofi",         "Rhapsody in Blue by Gershwin main theme lo-fi jazz, NYC daytime drive, 82bpm, clarinet lead with jazz piano, brushed snare, city energy, warm and vibrant, instrumental", 82, 0),
        ("version_2_ambient",      "Rhapsody in Blue theme ambient jazz, slow 66bpm, late night Manhattan, muted trumpet, soft piano, urban nocturne feeling", 66, 0),
    ],
    "Canon in D": [
        ("version_1_lofi",         "Canon in D by Pachelbel lo-fi, gentle piano loop, soft NYC skyline vibe, 72bpm, warm analog sound, tape hiss, no vocals, study music", 72, 0),
        ("version_2_strings",      "Canon in D string quartet modern arrangement, 70bpm, cinematic and uplifting, golden hour Manhattan feel", 70, 0),
    ],
    "Moonlight Sonata": [
        ("version_1_lofi",         "Moonlight Sonata first movement lo-fi piano, slow 52bpm, night ferry crossing, deep reverb, melancholic and beautiful, vinyl crackle, no drums", 52, 0),
        ("version_2_ambient",      "Moonlight Sonata ambient, synthesizer pads and solo piano, 50bpm, midnight harbor, mysterious and calm", 50, 0),
    ],
    "Fur Elise": [
        ("version_1_lofi",         "Fur Elise by Beethoven lo-fi piano, Hoboken waterfront afternoon, 66bpm, soft piano with gentle city ambience, warm and nostalgic, tape hiss, instrumental", 66, 0),
        ("version_2_ambient",      "Fur Elise ambient, sparse piano notes with reverb, 64bpm, Hudson River waterfront, light and peaceful, no percussion", 64, 0),
    ],
    "Ode to Joy": [
        ("version_1_orchestral",   "Ode to Joy by Beethoven cinematic orchestral cover, uplifting and triumphant, 80bpm, full strings and brass, NYC daytime energy", 80, 0),
        ("version_2_lofi",         "Ode to Joy lo-fi piano version, gentle and warm, 76bpm, soft drums, city ambience, joyful but understated, instrumental", 76, 0),
    ],
    "La Mer": [
        ("version_1_ambient",      "La Mer by Debussy theme ambient lo-fi, Staten Island Ferry crossing New York Harbor, gentle waves sound design, 62bpm, soft orchestral pads, airy and open, peaceful instrumental", 62, 0),
        ("version_2_cinematic",    "La Mer Debussy cinematic orchestral, sweeping strings, 60bpm, Hudson River wide open water, expansive and majestic, wave ambience", 60, 0),
    ],
}

SCENES = [
    ("night_driving",       "Night Driving",          "Manhattan/Brooklyn streets after dark, dashboard POV"),
    ("skyline_timelapse",   "Skyline Timelapse",       "Fixed camera, day-to-night or sunrise NYC skyline"),
    ("ferry_harbor",        "Ferry / Harbor",          "Staten Island Ferry, Hudson River, harbor water"),
    ("brooklyn_waterfront", "Brooklyn Waterfront",     "DUMBO, Brooklyn Bridge Park, waterfront sunset"),
    ("daytime_manhattan",   "Daytime Manhattan",       "Midtown/downtown streets, busy city energy"),
    ("hoboken_hudson",      "Hoboken / Hudson River",  "Hoboken waterfront, Paulus Hook, river views"),
    ("governors_island",    "Governors Island",        "Open green space, Manhattan backdrop, bay views"),
    ("rainy_street",        "Rainy Street",            "Wet NYC streets, rain on windshield, moody lighting"),
]

SONG_SCENE_MAP = {
    "Amazing Grace":          [("ferry_harbor",1),        ("skyline_timelapse",2)],
    "What a Friend We Have":  [("brooklyn_waterfront",1), ("governors_island",2)],
    "Blessed Assurance":      [("governors_island",1),    ("skyline_timelapse",2)],
    "Nearer My God to Thee":  [("ferry_harbor",1),        ("hoboken_hudson",2)],
    "Rock of Ages":           [("night_driving",1),       ("skyline_timelapse",2)],
    "Greensleeves":           [("night_driving",1),       ("rainy_street",2)],
    "Scarborough Fair":       [("brooklyn_waterfront",1), ("ferry_harbor",2)],
    "Danny Boy":              [("ferry_harbor",1),        ("hoboken_hudson",2)],
    "Auld Lang Syne":         [("skyline_timelapse",1),   ("brooklyn_waterfront",2)],
    "Shenandoah":             [("hoboken_hudson",1),      ("ferry_harbor",2)],
    "Clair de Lune":          [("night_driving",1),       ("rainy_street",2)],
    "Gymnopedie No.1":        [("rainy_street",1),        ("night_driving",2)],
    "Nocturne Op.9 No.2":     [("skyline_timelapse",1),   ("brooklyn_waterfront",2)],
    "Air on the G String":    [("skyline_timelapse",1),   ("ferry_harbor",2)],
    "Rhapsody in Blue":       [("daytime_manhattan",1),   ("brooklyn_waterfront",2)],
    "Canon in D":             [("skyline_timelapse",1),   ("governors_island",2)],
    "Moonlight Sonata":       [("ferry_harbor",1),        ("night_driving",2)],
    "Fur Elise":              [("hoboken_hudson",1),      ("brooklyn_waterfront",2)],
    "Ode to Joy":             [("daytime_manhattan",1),   ("skyline_timelapse",2)],
    "La Mer":                 [("ferry_harbor",1),        ("hoboken_hudson",2)],
}

YT_TITLES = {
    "Amazing Grace":          ["Amazing Grace | Peaceful New York Skyline Worship | 4K","Amazing Grace — Lo-Fi Cover | Manhattan Sunset | Relaxing Music","Amazing Grace | Staten Island Ferry NYC | 1 Hour Worship"],
    "What a Friend We Have":  ["What a Friend We Have in Jesus | Brooklyn Bridge Evening | Worship","What a Friend We Have — Lo-Fi Cover | NYC Skyline | Relaxing","What a Friend We Have | New York City Night | 1 Hour Peaceful"],
    "Blessed Assurance":      ["Blessed Assurance | Governors Island New York | Worship Music 4K","Blessed Assurance — Lo-Fi Hymn | NYC Waterfront | Relaxing","Blessed Assurance | Manhattan Skyline | 1 Hour Peaceful Worship"],
    "Nearer My God to Thee":  ["Nearer My God to Thee | Hudson River Sunset NYC | Devotional Music","Nearer My God to Thee — Ambient Cover | New York Golden Hour | Relaxing","Nearer My God to Thee | NYC Skyline Timelapse | 1 Hour Peaceful"],
    "Rock of Ages":           ["Rock of Ages | Manhattan Night Skyline | Classic Hymn 4K","Rock of Ages — Lo-Fi Cover | NYC Night Drive | Worship Music","Rock of Ages | New York City at Night | 1 Hour Relaxing Hymn"],
    "Greensleeves":           ["Greensleeves | Manhattan Night Ambience | Relaxing Music 4K","Greensleeves — Lo-Fi Cover | NYC Rain Drive | Study Music","Greensleeves | New York City Streets at Night | 1 Hour Ambient"],
    "Scarborough Fair":       ["Scarborough Fair | Brooklyn Waterfront Sunset | AI Folk Music","Scarborough Fair — Folk Cover | New York Harbor | Relaxing Music","Scarborough Fair | Hudson River Evening | 1 Hour Peaceful"],
    "Danny Boy":              ["Danny Boy | Staten Island Ferry New York | Emotional Music 4K","Danny Boy — Cello Cover | NYC Harbor | Relaxing Instrumental","Danny Boy | Hudson River Crossing | 1 Hour Peaceful"],
    "Auld Lang Syne":         ["Auld Lang Syne | New York City Skyline | New Year Music 4K","Auld Lang Syne — Lo-Fi Cover | Manhattan Night | Relaxing Music","Auld Lang Syne | NYC Midnight Skyline | 1 Hour Nostalgic"],
    "Shenandoah":             ["Shenandoah | Hudson River New York | American Folk Music 4K","Shenandoah — Ambient Cover | NYC Waterfront | Relaxing Music","Shenandoah | Hudson River Sunrise | 1 Hour Peaceful Folk"],
    "Clair de Lune":          ["Clair de Lune | Midnight Drive Through Manhattan | Lo-Fi Piano","Clair de Lune — Debussy | NYC Night Skyline 4K | Study Music","Clair de Lune | Brooklyn Bridge After Dark | 1 Hour Relaxing"],
    "Gymnopedie No.1":        ["Gymnopedie No.1 | Rainy Night New York City | Lo-Fi Piano","Gymnopedie No.1 — Satie | NYC Rain Ambience | Study Music 4K","Gymnopedie No.1 | Manhattan Rainy Street | 1 Hour Relaxing Piano"],
    "Nocturne Op.9 No.2":     ["Nocturne Op.9 No.2 | Manhattan Golden Hour | Lo-Fi Chopin","Nocturne Op.9 No.2 — Chopin | NYC Sunset Skyline | Relaxing Piano","Nocturne Op.9 No.2 | New York City Evening | 1 Hour Study Music"],
    "Air on the G String":    ["Air on the G String | Manhattan Sunrise Timelapse | Bach 4K","Air on the G String — Bach | NYC Skyline Dawn | Cinematic Music","Air on the G String | New York City Sunrise | 1 Hour Peaceful"],
    "Rhapsody in Blue":       ["Rhapsody in Blue | Daytime Manhattan Drive | Gershwin Lo-Fi","Rhapsody in Blue — Jazz Cover | NYC Street 4K | City Music","Rhapsody in Blue | New York City Day | 1 Hour Jazz Ambient"],
    "Canon in D":             ["Canon in D | New York City Skyline | Pachelbel Lo-Fi Piano","Canon in D — Lo-Fi Cover | NYC Golden Hour | Study Music 4K","Canon in D | Manhattan Soft Skyline | 1 Hour Relaxing Classical"],
    "Moonlight Sonata":       ["Moonlight Sonata | Night Ferry New York Harbor | Beethoven Lo-Fi","Moonlight Sonata — Beethoven | NYC Midnight | Relaxing Piano 4K","Moonlight Sonata | Staten Island Ferry Night | 1 Hour Study"],
    "Fur Elise":              ["Fur Elise | Hoboken Waterfront New York | Beethoven Lo-Fi","Fur Elise — Beethoven | Hudson River Afternoon | Relaxing Piano","Fur Elise | NYC Waterfront | 1 Hour Peaceful Classical"],
    "Ode to Joy":             ["Ode to Joy | New York City Daytime Drive | Beethoven Cinematic","Ode to Joy — Beethoven | Manhattan Streets 4K | Uplifting Music","Ode to Joy | NYC Day | 1 Hour Uplifting Classical"],
    "La Mer":                 ["La Mer | Staten Island Ferry New York Harbor | Debussy Ambient","La Mer — Debussy | Hudson River Crossing | Relaxing Music 4K","La Mer | New York Harbor Morning | 1 Hour Peaceful Orchestral"],
}

TAGS_BASE = ["New York City","NYC music","lo-fi","relaxing music","study music","sleep music",
             "classical music","public domain","AI music","peaceful music","4K NYC",
             "Manhattan","Brooklyn","ambient music"]

TAGS_SONG = {
    "Amazing Grace":["amazing grace","worship music","hymn","christian music","gospel"],
    "What a Friend We Have":["what a friend we have in jesus","worship music","hymn","christian music"],
    "Blessed Assurance":["blessed assurance","worship music","hymn","fanny crosby"],
    "Nearer My God to Thee":["nearer my god to thee","devotional music","hymn","worship"],
    "Rock of Ages":["rock of ages","classic hymn","worship music","christian music"],
    "Greensleeves":["greensleeves","english folk","medieval music","acoustic"],
    "Scarborough Fair":["scarborough fair","folk music","traditional folk","acoustic music"],
    "Danny Boy":["danny boy","irish music","folk ballad","emotional music","cello music"],
    "Auld Lang Syne":["auld lang syne","new year music","robert burns","folk song"],
    "Shenandoah":["shenandoah","american folk","traditional american","folk ballad"],
    "Clair de Lune":["clair de lune","debussy","piano music","classical piano","night drive music"],
    "Gymnopedie No.1":["gymnopedie","satie","piano music","minimalist classical","rainy day music"],
    "Nocturne Op.9 No.2":["chopin nocturne","chopin","piano music","classical piano","nocturne"],
    "Air on the G String":["air on the g string","bach","classical music","strings","baroque music"],
    "Rhapsody in Blue":["rhapsody in blue","gershwin","jazz classical","new york music"],
    "Canon in D":["canon in d","pachelbel","classical music","piano music","study music classical"],
    "Moonlight Sonata":["moonlight sonata","beethoven","piano music","classical piano","night music"],
    "Fur Elise":["fur elise","beethoven","piano music","classical piano"],
    "Ode to Joy":["ode to joy","beethoven","orchestral music","uplifting music"],
    "La Mer":["la mer","debussy","orchestral music","sea music","impressionist classical"],
}

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    for row in SONGS:
        conn.execute("INSERT OR IGNORE INTO songs (title,composer,year,category,style,bpm_range,mood) VALUES (?,?,?,?,?,?,?)", row)
    conn.commit()
    for sk,label,desc in SCENES:
        conn.execute("INSERT OR IGNORE INTO scenes (scene_key,label,description) VALUES (?,?,?)", (sk,label,desc))
    conn.commit()
    for title,versions in PROMPTS.items():
        r = conn.execute("SELECT id FROM songs WHERE title=?", (title,)).fetchone()
        if not r: continue
        for vk,pt,bpm,vocals in versions:
            conn.execute("INSERT OR IGNORE INTO prompts (song_id,version_key,prompt_text,bpm,has_vocals) VALUES (?,?,?,?,?)", (r[0],vk,pt,bpm,vocals))
    conn.commit()
    for title,scene_pairs in SONG_SCENE_MAP.items():
        sr = conn.execute("SELECT id FROM songs WHERE title=?", (title,)).fetchone()
        if not sr: continue
        for sk,priority in scene_pairs:
            scr = conn.execute("SELECT id FROM scenes WHERE scene_key=?", (sk,)).fetchone()
            if not scr: continue
            conn.execute("INSERT OR IGNORE INTO song_scenes (song_id,scene_id,priority) VALUES (?,?,?)", (sr[0],scr[0],priority))
    conn.commit()
    for title,titles_list in YT_TITLES.items():
        tags = json.dumps(TAGS_BASE + TAGS_SONG.get(title,[]))
        if not conn.execute("SELECT id FROM youtube_metadata WHERE title=?", (titles_list[0],)).fetchone():
            conn.execute("INSERT INTO youtube_metadata (video_id,title,tags,playlist,status) VALUES (NULL,?,?,?,'draft')", (titles_list[0],tags,title))
    conn.commit(); conn.close()
    print(f"Database initialised: {DB_PATH}")
    print(f"Songs:{len(SONGS)}  Scenes:{len(SCENES)}  Prompts:{sum(len(v) for v in PROMPTS.values())}")

if __name__ == "__main__":
    init_db()
