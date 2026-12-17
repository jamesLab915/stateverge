#!/usr/bin/env python3
"""Generate seed_expansion_prompts.sql and apply to music_library.db (60 songs x 2 versions)."""
from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "music_library.db"
SQL_PATH = ROOT / "seed_expansion_prompts.sql"

# (title, version_key, prompt_text, bpm, has_vocals)
PROMPTS: list[tuple[str, str, str, int, int]] = [
    ("Prelude in C", "version_1_lofi", "Bach Prelude in C major lo-fi reinterpretation, gentle arpeggiated piano loop, NYC sunrise skyline, 70bpm, warm analog tone, tape hiss, peaceful and flowing, no vocals, study music", 70, 0),
    ("Prelude in C", "version_2_ambient", "Bach Prelude in C ambient version, soft piano with reverb pads, 68bpm, serene morning light, minimal and meditative, instrumental", 68, 0),
    ("Jesu Joy of Mans Desiring", "version_1_lofi", "Jesu Joy of Mans Desiring lo-fi cover, soft piano with light strings, 64bpm, Staten Island Ferry morning mood, serene and uplifting, vinyl warmth, instrumental", 64, 0),
    ("Jesu Joy of Mans Desiring", "version_2_cinematic", "Jesu Joy of Mans Desiring cinematic orchestral, flowing strings and harp, 62bpm, harbor sunrise, warm and majestic, no vocals", 62, 0),
    ("Ave Maria (Gounod)", "version_1_vocal", "Ave Maria Bach Gounod ambient cover, solo piano and soft female wordless vocal, 56bpm, Hudson River golden hour, reverent and tender, reverb-heavy", 56, 1),
    ("Ave Maria (Gounod)", "version_2_instrumental", "Ave Maria Gounod instrumental, solo piano and cello, 54bpm, peaceful river evening, reverent and serene, no vocals", 54, 0),
    ("Ave Maria (Schubert)", "version_1_cinematic", "Schubert Ave Maria cinematic lo-fi, sparse piano and strings, 54bpm, NYC skyline sunset, deeply moving and peaceful, no lyrics, instrumental", 54, 0),
    ("Ave Maria (Schubert)", "version_2_vocal", "Schubert Ave Maria soft worship cover, gentle female wordless vocal and piano, 52bpm, golden hour skyline, reverent and tender, reverb", 52, 1),
    ("Pavane", "version_1_lofi", "Faure Pavane lo-fi reinterpretation, gentle woodwind and piano, 68bpm, Brooklyn waterfront dusk, elegant and melancholic, soft city ambience, no vocals", 68, 0),
    ("Pavane", "version_2_ambient", "Faure Pavane ambient, flute and soft strings, 66bpm, waterfront evening, graceful and wistful, reverb, instrumental", 66, 0),
    ("Gnossienne No.1", "version_1_lofi", "Satie Gnossienne No 1 lo-fi piano, slow 56bpm, rainy NYC street night, mysterious and hypnotic, tape hiss, sparse and atmospheric, no drums", 56, 0),
    ("Gnossienne No.1", "version_2_ambient", "Satie Gnossienne No 1 ambient, solo piano with deep reverb, 54bpm, late night rain, enigmatic and meditative, instrumental", 54, 0),
    ("Reverie", "version_1_lofi", "Debussy Reverie lo-fi jazz piano, late night Manhattan drive, 64bpm, soft brushed drums, dreamy and floating, vinyl warmth, instrumental only", 64, 0),
    ("Reverie", "version_2_ambient", "Debussy Reverie ambient piano, sparse notes with reverb, 62bpm, night city lights, dreamy and impressionistic, no percussion", 62, 0),
    ("Girl with the Flaxen Hair", "version_1_ambient", "Debussy Girl with the Flaxen Hair ambient piano, 58bpm, NYC skyline soft light, delicate and impressionistic, reverb tail, no percussion", 58, 0),
    ("Girl with the Flaxen Hair", "version_2_lofi", "Debussy Girl with the Flaxen Hair lo-fi, gentle piano and soft pads, 56bpm, morning skyline, tender and serene, vinyl warmth, instrumental", 56, 0),
    ("Liebestraum No.3", "version_1_lofi", "Liszt Liebestraum No 3 lo-fi piano cover, night drive Manhattan, 62bpm, warm romantic piano, soft city ambience, nostalgic, instrumental", 62, 0),
    ("Liebestraum No.3", "version_2_ambient", "Liszt Liebestraum No 3 ambient, flowing piano with reverb, 60bpm, late night romance, tender and dreamy, no drums", 60, 0),
    ("Consolation No.3", "version_1_ambient", "Liszt Consolation No 3 ambient piano, 56bpm, rainy NYC night, gentle and consoling, deep reverb, contemplative, no drums", 56, 0),
    ("Consolation No.3", "version_2_lofi", "Liszt Consolation No 3 lo-fi, soft piano and subtle pads, 54bpm, quiet rain, soothing and reflective, vinyl warmth, instrumental", 54, 0),
    ("Prelude Op.28 No.4", "version_1_lofi", "Chopin Prelude Op 28 No 4 lo-fi piano, slow 52bpm, rainy street melancholy, intimate and sorrowful, vinyl crackle, instrumental", 52, 0),
    ("Prelude Op.28 No.4", "version_2_ambient", "Chopin Prelude Op 28 No 4 ambient, sparse piano with reverb, 50bpm, somber rain, deeply emotional, no percussion", 50, 0),
    ("Raindrop Prelude", "version_1_lofi", "Chopin Raindrop Prelude lo-fi, steady piano pulse, NYC rain on window, 60bpm, contemplative and atmospheric, soft rain ambience, no vocals", 60, 0),
    ("Raindrop Prelude", "version_2_ambient", "Chopin Raindrop Prelude ambient, gentle repeating piano motif, 58bpm, rainy evening, meditative and calm, reverb, instrumental", 58, 0),
    ("Waltz Op.64 No.2", "version_1_lofi", "Chopin Waltz Op 64 No 2 lo-fi jazz piano, daytime Manhattan stroll, 72bpm, light swing feel, warm and graceful, brushed drums, instrumental", 72, 0),
    ("Waltz Op.64 No.2", "version_2_ambient", "Chopin Waltz Op 64 No 2 ambient piano, 70bpm, gentle city afternoon, elegant and flowing, soft reverb, no drums", 70, 0),
    ("Salut dAmour", "version_1_lofi", "Elgar Salut dAmour lo-fi cover, soft violin and piano, 66bpm, Brooklyn waterfront sunset, tender and romantic, warm analog, no vocals", 66, 0),
    ("Salut dAmour", "version_2_ambient", "Elgar Salut dAmour ambient, gentle strings and piano pads, 64bpm, waterfront dusk, sweet and serene, reverb, instrumental", 64, 0),
    ("Meditation from Thais", "version_1_ambient", "Massenet Meditation from Thais ambient cover, solo violin and piano, 58bpm, ferry crossing harbor, deeply emotional and serene, reverb, instrumental", 58, 0),
    ("Meditation from Thais", "version_2_lofi", "Massenet Meditation from Thais lo-fi, soft violin and warm piano, 56bpm, harbor at dusk, tender and reflective, vinyl warmth", 56, 0),
    ("Largo from New World", "version_1_lofi", "Dvorak Largo from New World Symphony lo-fi, English horn and soft strings, 56bpm, NYC skyline dawn, nostalgic and expansive, no vocals", 56, 0),
    ("Largo from New World", "version_2_cinematic", "Dvorak Largo from New World cinematic, warm strings and woodwind, 54bpm, skyline panorama, peaceful and homesick, instrumental", 54, 0),
    ("Morning Mood", "version_1_lofi", "Grieg Morning Mood lo-fi reinterpretation, flute and soft pads, 68bpm, sunrise over Manhattan skyline, fresh and peaceful, ambient, instrumental", 68, 0),
    ("Morning Mood", "version_2_ambient", "Grieg Morning Mood ambient, gentle woodwind and strings, 66bpm, dawn light, calm and awakening, reverb, no vocals", 66, 0),
    ("The Swan", "version_1_ambient", "Saint-Saens The Swan ambient cover, solo cello and piano, 54bpm, ferry gliding across harbor, graceful and serene, water ambience, no vocals", 54, 0),
    ("The Swan", "version_2_lofi", "Saint-Saens The Swan lo-fi, warm cello and soft piano, 52bpm, calm harbor water, elegant and peaceful, vinyl warmth, instrumental", 52, 0),
    ("Sicilienne", "version_1_lofi", "Faure Sicilienne lo-fi, gentle flute and harp, 62bpm, Hoboken waterfront evening, lilting and wistful, soft reverb, instrumental", 62, 0),
    ("Sicilienne", "version_2_ambient", "Faure Sicilienne ambient, soft woodwind and piano, 60bpm, river evening, graceful and melancholic, reverb, no vocals", 60, 0),
    ("Adagio (slow strings)", "version_1_cinematic", "Albinoni Adagio style slow strings lo-fi, night drive Manhattan, 58bpm, mournful and beautiful, deep reverb, cinematic, no vocals, instrumental", 58, 0),
    ("Adagio (slow strings)", "version_2_ambient", "Albinoni Adagio style ambient, organ and slow strings, 56bpm, solemn night, melancholic and majestic, reverb, instrumental", 56, 0),
    ("It Is Well with My Soul", "version_1_vocal", "It Is Well with My Soul modern worship cover, warm female vocal, cinematic piano and strings, 60bpm, ferry crossing peaceful harbor, comforting and hopeful, reverb-heavy", 60, 1),
    ("It Is Well with My Soul", "version_2_instrumental", "It Is Well with My Soul lo-fi piano instrumental, soft pads, 58bpm, calm harbor, peaceful and reassuring, no vocals", 58, 0),
    ("Be Thou My Vision", "version_1_vocal", "Be Thou My Vision Celtic worship cover, female vocal with acoustic guitar and tin whistle, 64bpm, NYC sunrise skyline, devotional and uplifting, Irish folk roots", 64, 1),
    ("Be Thou My Vision", "version_2_instrumental", "Be Thou My Vision instrumental, soft acoustic guitar and flute, 62bpm, skyline dawn, peaceful and reverent, no vocals", 62, 0),
    ("Holy Holy Holy", "version_1_vocal", "Holy Holy Holy reverent worship cover, layered choir-style vocals, organ and strings, 62bpm, Manhattan skyline dawn, majestic and worshipful, cinematic", 62, 1),
    ("Holy Holy Holy", "version_2_instrumental", "Holy Holy Holy instrumental, organ and warm strings, 60bpm, skyline sunrise, reverent and majestic, no vocals", 60, 0),
    ("Great Is Thy Faithfulness", "version_1_vocal", "Great Is Thy Faithfulness lo-fi worship, gentle piano and soft female vocal, 66bpm, Governors Island open sky, faithful and warm, peaceful", 66, 1),
    ("Great Is Thy Faithfulness", "version_2_instrumental", "Great Is Thy Faithfulness instrumental, warm piano and pads, 64bpm, open green space, peaceful and grateful, no vocals", 64, 0),
    ("Come Thou Fount", "version_1_vocal", "Come Thou Fount of Every Blessing folk worship cover, acoustic guitar and warm vocal, 64bpm, Brooklyn waterfront, hopeful and grateful, acoustic", 64, 1),
    ("Come Thou Fount", "version_2_instrumental", "Come Thou Fount instrumental, fingerpicked guitar and soft piano, 62bpm, waterfront, warm and reflective, no vocals", 62, 0),
    ("How Great Thou Art", "version_1_cinematic", "How Great Thou Art cinematic worship instrumental, sweeping strings and piano, 58bpm, NYC skyline panorama, awe-inspiring and majestic, no vocals", 58, 0),
    ("How Great Thou Art", "version_2_vocal", "How Great Thou Art worship cover, powerful warm vocal and orchestra, 56bpm, skyline grandeur, majestic and reverent, cinematic", 56, 1),
    ("Abide with Me", "version_1_lofi", "Abide with Me lo-fi hymn cover, sparse piano and soft cello, 54bpm, night drive Manhattan, tender and reflective, vinyl warmth, instrumental", 54, 0),
    ("Abide with Me", "version_2_vocal", "Abide with Me gentle worship, soft female vocal and piano, 52bpm, quiet night, comforting and intimate, reverb", 52, 1),
    ("All Creatures of Our God", "version_1_vocal", "All Creatures of Our God and King uplifting worship, bright vocal and acoustic instruments, 70bpm, Governors Island daylight, joyful and celebratory, acoustic", 70, 1),
    ("All Creatures of Our God", "version_2_instrumental", "All Creatures of Our God instrumental, bright acoustic guitar and piano, 68bpm, sunny open space, joyful and warm, no vocals", 68, 0),
    ("Praise to the Lord", "version_1_vocal", "Praise to the Lord the Almighty worship cover, organ and warm vocal, 68bpm, daytime Manhattan energy, triumphant and grateful, cinematic", 68, 1),
    ("Praise to the Lord", "version_2_instrumental", "Praise to the Lord instrumental, organ and brass, 66bpm, city daytime, triumphant and warm, no vocals", 66, 0),
    ("Crown Him with Many Crowns", "version_1_vocal", "Crown Him with Many Crowns majestic worship, full vocal and brass, 72bpm, downtown Manhattan, regal and triumphant, cinematic", 72, 1),
    ("Crown Him with Many Crowns", "version_2_instrumental", "Crown Him with Many Crowns instrumental, brass and strings, 70bpm, city grandeur, regal and uplifting, no vocals", 70, 0),
    ("O Come All Ye Faithful", "version_1_instrumental", "O Come All Ye Faithful instrumental worship, piano and soft strings, 66bpm, NYC skyline, reverent and warm, no vocals, peaceful", 66, 0),
    ("O Come All Ye Faithful", "version_2_vocal", "O Come All Ye Faithful worship cover, warm choir-style vocal and organ, 64bpm, skyline winter, joyful and reverent, cinematic", 64, 1),
    ("Joyful Joyful", "version_1_vocal", "Joyful Joyful We Adore Thee uplifting worship, bright vocal and orchestra, 78bpm, daytime Manhattan, jubilant and warm, Beethoven Ode to Joy melody", 78, 1),
    ("Joyful Joyful", "version_2_instrumental", "Joyful Joyful instrumental, full orchestra and piano, 76bpm, city energy, jubilant and triumphant, no vocals", 76, 0),
    ("Fairest Lord Jesus", "version_1_vocal", "Fairest Lord Jesus gentle worship cover, soft female vocal and piano, 60bpm, ferry harbor morning, peaceful and adoring, reverb", 60, 1),
    ("Fairest Lord Jesus", "version_2_instrumental", "Fairest Lord Jesus instrumental, soft piano and strings, 58bpm, harbor morning, peaceful and tender, no vocals", 58, 0),
    ("When I Survey the Cross", "version_1_lofi", "When I Survey the Wondrous Cross lo-fi worship, sparse piano, 54bpm, rainy NYC contemplation, reverent and intimate, vinyl warmth, instrumental", 54, 0),
    ("When I Survey the Cross", "version_2_vocal", "When I Survey the Wondrous Cross worship, soft male vocal and piano, 52bpm, quiet rain, reverent and moving, reverb", 52, 1),
    ("Doxology Old Hundredth", "version_1_vocal", "Doxology Old Hundredth worship cover, layered vocals and organ, 62bpm, NYC skyline sunrise, timeless and warm, short and majestic", 62, 1),
    ("Doxology Old Hundredth", "version_2_instrumental", "Doxology Old Hundredth instrumental, organ and strings, 60bpm, skyline dawn, timeless and reverent, no vocals", 60, 0),
    ("The Water Is Wide", "version_1_vocal", "The Water Is Wide folk cover, soft female vocal and fingerpicked guitar, 60bpm, ferry crossing wide harbor, tender and longing, water ambience, acoustic", 60, 1),
    ("The Water Is Wide", "version_2_instrumental", "The Water Is Wide instrumental, fingerpicked guitar and soft cello, 58bpm, harbor crossing, wistful and gentle, no vocals", 58, 0),
    ("Wayfaring Stranger", "version_1_vocal", "Wayfaring Stranger Appalachian folk cover, haunting baritone vocal, sparse guitar and fiddle, 56bpm, Hudson River journey, mournful and spiritual, acoustic", 56, 1),
    ("Wayfaring Stranger", "version_2_instrumental", "Wayfaring Stranger instrumental, lone fiddle and guitar, 54bpm, river travel, mournful and haunting, no vocals", 54, 0),
    ("Down by the Salley Gardens", "version_1_vocal", "Down by the Salley Gardens Irish folk, gentle female vocal and harp, 62bpm, Brooklyn waterfront sunset, wistful and delicate, soft reverb", 62, 1),
    ("Down by the Salley Gardens", "version_2_instrumental", "Down by the Salley Gardens instrumental, harp and soft flute, 60bpm, waterfront dusk, delicate and wistful, no vocals", 60, 0),
    ("She Moved Through the Fair", "version_1_vocal", "She Moved Through the Fair ethereal folk, breathy vocal and ambient drone, 54bpm, rainy NYC night, haunting and mysterious, atmospheric", 54, 1),
    ("She Moved Through the Fair", "version_2_instrumental", "She Moved Through the Fair instrumental, ambient drone and soft flute, 52bpm, misty night, haunting and ethereal, no vocals", 52, 0),
    ("Loch Lomond", "version_1_vocal", "Loch Lomond Scottish folk cover, warm vocal and acoustic guitar, 64bpm, ferry harbor crossing, nostalgic and stirring, acoustic", 64, 1),
    ("Loch Lomond", "version_2_instrumental", "Loch Lomond instrumental, acoustic guitar and strings, 62bpm, harbor crossing, nostalgic and warm, no vocals", 62, 0),
    ("Star of the County Down", "version_1_vocal", "Star of the County Down upbeat Irish folk, lively fiddle and guitar, 76bpm, daytime Manhattan stroll, cheerful and bright, acoustic", 76, 1),
    ("Star of the County Down", "version_2_instrumental", "Star of the County Down instrumental, fiddle and bodhran, 74bpm, lively city day, cheerful and energetic, no vocals", 74, 0),
    ("The Last Rose of Summer", "version_1_vocal", "The Last Rose of Summer gentle folk ballad, soft female vocal and harp, 56bpm, Brooklyn waterfront, melancholic and beautiful, sparse acoustic", 56, 1),
    ("The Last Rose of Summer", "version_2_instrumental", "The Last Rose of Summer instrumental, harp and soft piano, 54bpm, waterfront evening, melancholic and tender, no vocals", 54, 0),
    ("Black Is the Colour", "version_1_vocal", "Black Is the Colour Appalachian folk, deep emotional vocal and guitar, 58bpm, night drive Manhattan, intense and yearning, vinyl warmth", 58, 1),
    ("Black Is the Colour", "version_2_instrumental", "Black Is the Colour instrumental, slow guitar and cello, 56bpm, night drive, yearning and intense, no vocals", 56, 0),
    ("Red Is the Rose", "version_1_vocal", "Red Is the Rose Irish folk ballad, warm duet-style vocal and guitar, 62bpm, ferry harbor, tender and nostalgic, acoustic", 62, 1),
    ("Red Is the Rose", "version_2_instrumental", "Red Is the Rose instrumental, acoustic guitar and fiddle, 60bpm, harbor evening, nostalgic and warm, no vocals", 60, 0),
    ("Skye Boat Song", "version_1_vocal", "Skye Boat Song Scottish folk, gentle vocal and strings, 60bpm, ferry crossing misty harbor, rocking and wistful, atmospheric", 60, 1),
    ("Skye Boat Song", "version_2_instrumental", "Skye Boat Song instrumental, soft strings and harp, 58bpm, misty crossing, wistful and rocking, no vocals", 58, 0),
    ("Wild Mountain Thyme", "version_1_vocal", "Wild Mountain Thyme folk cover, soft vocal and acoustic guitar, 64bpm, Governors Island open green, hopeful and tender, warm acoustic", 64, 1),
    ("Wild Mountain Thyme", "version_2_instrumental", "Wild Mountain Thyme instrumental, acoustic guitar and soft strings, 62bpm, open green space, hopeful and gentle, no vocals", 62, 0),
    ("Carrickfergus", "version_1_vocal", "Carrickfergus Irish folk ballad, emotional male vocal and piano, 54bpm, Hoboken waterfront, longing and reflective, sparse", 54, 1),
    ("Carrickfergus", "version_2_instrumental", "Carrickfergus instrumental, soft piano and cello, 52bpm, river waterfront, longing and melancholic, no vocals", 52, 0),
    ("The Parting Glass", "version_1_vocal", "The Parting Glass Irish folk, warm vocal with light guitar, 58bpm, night drive farewell mood, bittersweet and warm, acoustic", 58, 1),
    ("The Parting Glass", "version_2_instrumental", "The Parting Glass instrumental, soft guitar and fiddle, 56bpm, farewell night, bittersweet and tender, no vocals", 56, 0),
    ("The Entertainer", "version_1_lofi", "The Entertainer Joplin lo-fi jazz cover, relaxed piano with brushed drums, 68bpm, daytime Manhattan stroll, playful and warm, vinyl warmth, instrumental", 68, 0),
    ("The Entertainer", "version_2_ambient", "The Entertainer Joplin downtempo, mellow piano, 66bpm, city afternoon, playful and laid-back, tape hiss, no vocals", 66, 0),
    ("Maple Leaf Rag", "version_1_lofi", "Maple Leaf Rag Joplin lo-fi reinterpretation, mellow ragtime piano, 72bpm, vintage NYC street energy, nostalgic and bouncy, tape hiss, instrumental", 72, 0),
    ("Maple Leaf Rag", "version_2_swing", "Maple Leaf Rag lo-fi swing, piano with light brushed drums, 70bpm, vintage city, bouncy and warm, vinyl warmth, no vocals", 70, 0),
    ("Solace", "version_1_lofi", "Joplin Solace lo-fi jazz, gentle slow ragtime piano, 60bpm, Brooklyn waterfront evening, tender and reflective, warm analog, no vocals", 60, 0),
    ("Solace", "version_2_ambient", "Joplin Solace ambient jazz, soft piano and upright bass, 58bpm, waterfront dusk, reflective and warm, reverb, instrumental", 58, 0),
    ("St. Louis Blues", "version_1_lofi", "St Louis Blues lo-fi jazz cover, muted trumpet and piano, 64bpm, night drive Manhattan, smoky and soulful, vinyl crackle, instrumental", 64, 0),
    ("St. Louis Blues", "version_2_ambient", "St Louis Blues ambient jazz, soft muted trumpet and piano, 62bpm, late night city, smoky and mellow, no vocals", 62, 0),
    ("The Memphis Blues", "version_1_lofi", "Memphis Blues lo-fi jazz, clarinet and piano, 70bpm, daytime NYC vintage vibe, warm and bluesy, brushed drums, instrumental", 70, 0),
    ("The Memphis Blues", "version_2_swing", "Memphis Blues lo-fi swing, clarinet and upright bass, 68bpm, vintage city day, warm and bouncy, vinyl warmth, no vocals", 68, 0),
    ("After Youve Gone", "version_1_lofi", "After Youve Gone lo-fi jazz ballad, soft piano and upright bass, 62bpm, late night Manhattan, nostalgic and tender, vinyl warmth, instrumental", 62, 0),
    ("After Youve Gone", "version_2_ambient", "After Youve Gone ambient jazz, mellow piano and brushes, 60bpm, quiet night city, nostalgic and warm, no vocals", 60, 0),
    ("Bill Bailey", "version_1_swing", "Bill Bailey Wont You Please Come Home lo-fi swing, light piano and brushed drums, 74bpm, daytime NYC energy, cheerful vintage, instrumental", 74, 0),
    ("Bill Bailey", "version_2_lofi", "Bill Bailey lo-fi jazz, warm piano and upright bass, 72bpm, city afternoon, playful and warm, vinyl warmth, no vocals", 72, 0),
    ("Some of These Days", "version_1_lofi", "Some of These Days lo-fi jazz, warm clarinet and piano, 68bpm, Brooklyn waterfront afternoon, nostalgic and swinging, instrumental", 68, 0),
    ("Some of These Days", "version_2_swing", "Some of These Days lo-fi swing, clarinet and brushed drums, 66bpm, waterfront day, nostalgic and bouncy, vinyl warmth, no vocals", 66, 0),
    ("Alexanders Ragtime Band", "version_1_lofi", "Alexanders Ragtime Band lo-fi jazz cover, bright ragtime piano, 76bpm, vintage Manhattan street, lively and warm, tape hiss, instrumental", 76, 0),
    ("Alexanders Ragtime Band", "version_2_swing", "Alexanders Ragtime Band lo-fi swing, piano and light brass, 74bpm, vintage city energy, lively and cheerful, no vocals", 74, 0),
    ("Down Hearted Blues", "version_1_lofi", "Down Hearted Blues lo-fi jazz, slow muted trumpet and piano, 58bpm, night drive blues mood, smoky and melancholic, vinyl warmth, instrumental", 58, 0),
    ("Down Hearted Blues", "version_2_ambient", "Down Hearted Blues ambient jazz, soft piano and bass, 56bpm, late night blues, melancholic and mellow, no vocals", 56, 0),
    ("Limehouse Blues", "version_1_lofi", "Limehouse Blues lo-fi jazz, clarinet and piano with light percussion, 66bpm, rainy NYC night, moody and atmospheric, vintage, instrumental", 66, 0),
    ("Limehouse Blues", "version_2_ambient", "Limehouse Blues ambient jazz, soft clarinet and piano, 64bpm, rainy night city, moody and smoky, reverb, no vocals", 64, 0),
    ("Avalon", "version_1_lofi", "Avalon lo-fi jazz cover, warm piano and soft brass, 70bpm, Brooklyn waterfront sunset, nostalgic and breezy, vinyl warmth, instrumental", 70, 0),
    ("Avalon", "version_2_swing", "Avalon lo-fi swing, piano and upright bass with brushes, 68bpm, waterfront evening, breezy and warm, no vocals", 68, 0),
]


def esc(text: str) -> str:
    return text.replace("'", "''")


def sql_line(title: str, version_key: str, prompt_text: str, bpm: int, has_vocals: int) -> str:
    t, p = esc(title), esc(prompt_text)
    return (
        f"INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals) "
        f"SELECT id, '{version_key}', '{p}', {bpm}, {has_vocals} FROM songs WHERE title='{t}';"
    )


def write_sql() -> None:
    lines = [
        "-- StateVerge Music Library — Expansion Prompts (60 songs x 2 versions)",
        "-- Run AFTER seed_expansion.sql",
        "-- Run: sqlite3 data/music_library.db < seed_expansion_prompts.sql",
        "",
    ]
    lines.extend(sql_line(*row) for row in PROMPTS)
    SQL_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {SQL_PATH} ({len(PROMPTS)} prompts)")


def apply_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    canonical = {(t, vk) for t, vk, *_ in PROMPTS}

    # Remove stale prompts from earlier single-version seed (e.g. version_1_folk)
    stale = conn.execute(
        """
        SELECT p.rowid, s.title, p.version_key
        FROM prompts p
        JOIN songs s ON s.id = p.song_id
        WHERE s.series = 'public_domain_classic'
        """
    ).fetchall()
    removed = 0
    for rowid, title, vk in stale:
        if (title, vk) not in canonical:
            conn.execute("DELETE FROM prompts WHERE rowid=?", (rowid,))
            removed += 1

    inserted = skipped = 0
    missing: list[str] = []
    for title, version_key, prompt_text, bpm, has_vocals in PROMPTS:
        row = conn.execute("SELECT id FROM songs WHERE title=?", (title,)).fetchone()
        if not row:
            missing.append(title)
            continue
        cur = conn.execute(
            "INSERT OR IGNORE INTO prompts (song_id, version_key, prompt_text, bpm, has_vocals) "
            "VALUES (?,?,?,?,?)",
            (row[0], version_key, prompt_text, bpm, has_vocals),
        )
        if cur.rowcount:
            inserted += 1
        else:
            skipped += 1
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM prompts").fetchone()[0]
    expansion = conn.execute(
        "SELECT COUNT(*) FROM prompts p JOIN songs s ON s.id=p.song_id WHERE s.series='public_domain_classic'"
    ).fetchone()[0]
    conn.close()
    print(f"Removed stale: {removed}")
    print(f"Inserted: {inserted}, skipped (exists): {skipped}")
    if missing:
        print(f"Missing songs: {missing}")
    print(f"Total prompts: {total}, expansion series: {expansion}")


if __name__ == "__main__":
    write_sql()
    apply_db()
