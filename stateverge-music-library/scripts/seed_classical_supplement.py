#!/usr/bin/env python3
"""Seed 45 new public-domain CLASSICAL pieces for StateVerge Public Domain Classic.

Wave 1 (x3 of audit gap): grows the classical pool from 20 -> 65 distinct titles
so 1-3h classical compilations have enough unique material.

Each piece gets ONE instrumental prompt (distinct composition = 1 take), tagged
series='public_domain_classic' so build_pd_classic_catalog.py picks it up.
Idempotent: INSERT OR IGNORE on songs/prompts/song_scenes.
"""
from __future__ import annotations

import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "music_library.db")

# (title, composer, year, style, bpm_range, mood, scene_key, version_key, prompt_text, bpm)
SONGS: list[tuple] = [
    ("Arabesque No.1", "Debussy", 1888, "classical-piano", "64-72", "dreamy", "skyline_timelapse",
     "version_1_lofi", "Debussy Arabesque No 1 lo-fi piano reinterpretation, flowing arpeggios, 70bpm, NYC skyline at soft dawn, dreamy and graceful, warm analog tone, gentle reverb, no vocals, study music", 70),
    ("Gymnopedie No.3", "Satie", 1888, "classical-piano", "50-56", "meditative", "rainy_street",
     "version_1_ambient", "Satie Gymnopedie No 3 ambient piano, slow 54bpm, rainy Manhattan window, sparse and contemplative, deep reverb, tape hiss, peaceful and floating, no percussion, instrumental", 54),
    ("Gnossienne No.3", "Satie", 1890, "classical-piano", "52-58", "mysterious", "night_driving",
     "version_1_lofi", "Satie Gnossienne No 3 lo-fi piano, 56bpm, late night NYC drive, hypnotic and enigmatic, soft city ambience, vinyl warmth, sparse and atmospheric, no drums, instrumental", 56),
    ("Traumerei", "Schumann", 1838, "classical-piano", "52-58", "tender", "brooklyn_waterfront",
     "version_1_lofi", "Schumann Traumerei from Scenes from Childhood lo-fi piano, 56bpm, Brooklyn waterfront dusk, tender and nostalgic, warm analog piano, gentle reverb, no vocals, peaceful instrumental", 56),
    ("Berceuse Op.57", "Chopin", 1844, "classical-piano", "56-62", "soothing", "skyline_timelapse",
     "version_1_ambient", "Chopin Berceuse Op 57 ambient piano lullaby, 58bpm, soft NYC night skyline, delicate and soothing, shimmering high notes, deep reverb, calming and gentle, instrumental", 58),
    ("Nocturne Op.55 No.1", "Chopin", 1843, "classical-piano", "54-60", "melancholic", "night_driving",
     "version_1_lofi", "Chopin Nocturne Op 55 No 1 lo-fi piano, 58bpm, late night Manhattan, melancholic and lyrical, warm analog tone, soft city ambience, vinyl warmth, no vocals, instrumental", 58),
    ("Fantaisie-Impromptu", "Chopin", 1834, "classical-piano", "60-68", "romantic", "skyline_timelapse",
     "version_1_ambient", "Chopin Fantaisie Impromptu middle theme ambient piano, 64bpm, NYC golden hour, flowing and romantic, lush reverb, expressive and warm, no percussion, instrumental", 64),
    ("Tristesse Etude", "Chopin", 1832, "classical-piano", "54-60", "wistful", "brooklyn_waterfront",
     "version_1_lofi", "Chopin Etude Op 10 No 3 Tristesse lo-fi piano, 56bpm, Brooklyn waterfront sunset, wistful and tender, warm analog piano, gentle reverb, nostalgic, no vocals, instrumental", 56),
    ("Un Sospiro", "Liszt", 1845, "classical-piano", "58-64", "flowing", "hoboken_hudson",
     "version_1_ambient", "Liszt Un Sospiro ambient piano, 60bpm, Hudson River evening light, flowing cascading notes, dreamy and serene, deep reverb, expansive and gentle, instrumental", 60),
    ("Impromptu Op.90 No.3", "Schubert", 1827, "classical-piano", "56-62", "serene", "skyline_timelapse",
     "version_1_lofi", "Schubert Impromptu Op 90 No 3 lo-fi piano, 58bpm, NYC skyline soft morning, serene and flowing, warm analog tone, gentle reverb, peaceful and lyrical, instrumental", 58),
    ("Moment Musical No.3", "Schubert", 1828, "classical-piano", "66-74", "gentle", "daytime_manhattan",
     "version_1_lofi", "Schubert Moment Musical No 3 lo-fi piano, 70bpm, light daytime Manhattan stroll, charming and gentle, soft brushed feel, warm analog, no vocals, instrumental", 70),
    ("Serenade Standchen", "Schubert", 1826, "classical-strings", "54-60", "tender", "brooklyn_waterfront",
     "version_1_ambient", "Schubert Serenade Standchen ambient instrumental, solo cello and soft piano, 56bpm, Brooklyn waterfront night, tender and longing, lush reverb, romantic and serene, no vocals", 56),
    ("Mozart Andante K545", "Mozart", 1788, "classical-piano", "62-68", "graceful", "skyline_timelapse",
     "version_1_lofi", "Mozart Piano Sonata No 16 K545 Andante lo-fi piano, 64bpm, NYC skyline soft light, graceful and clear, warm analog tone, gentle reverb, peaceful, no vocals, study music", 64),
    ("Elvira Madigan Andante", "Mozart", 1785, "classical-orchestral", "56-62", "serene", "ferry_harbor",
     "version_1_cinematic", "Mozart Piano Concerto No 21 Andante Elvira Madigan cinematic, soft piano and flowing strings, 58bpm, Staten Island Ferry across the harbor, serene and tender, warm, instrumental", 58),
    ("Song Without Words Op.19", "Mendelssohn", 1830, "classical-piano", "58-64", "warm", "hoboken_hudson",
     "version_1_lofi", "Mendelssohn Song Without Words Op 19 No 1 lo-fi piano, 60bpm, Hudson River afternoon, warm and singing melody, soft analog tone, gentle reverb, peaceful, instrumental", 60),
    ("Venetian Boat Song", "Mendelssohn", 1830, "classical-piano", "54-60", "rocking", "ferry_harbor",
     "version_1_ambient", "Mendelssohn Venetian Boat Song ambient piano, 56bpm, gentle harbor crossing, softly rocking rhythm, dreamy and wistful, deep reverb, water ambience, instrumental", 56),
    ("Pathetique Adagio", "Beethoven", 1798, "classical-piano", "50-56", "reflective", "night_driving",
     "version_1_lofi", "Beethoven Pathetique Sonata 2nd movement Adagio lo-fi piano, 52bpm, late night Manhattan, deeply reflective and tender, warm analog, soft reverb, no vocals, instrumental", 52),
    ("Beethoven Bagatelle", "Beethoven", 1824, "classical-piano", "60-66", "gentle", "brooklyn_waterfront",
     "version_1_ambient", "Beethoven Bagatelle Op 126 ambient piano, 62bpm, Brooklyn waterfront calm evening, gentle and intimate, soft reverb, contemplative and warm, no percussion, instrumental", 62),
    ("Solveigs Song", "Grieg", 1875, "classical-orchestral", "52-58", "longing", "hoboken_hudson",
     "version_1_cinematic", "Grieg Solveigs Song cinematic instrumental, soft strings and woodwind, 54bpm, Hudson River misty evening, longing and beautiful, lush reverb, melancholic and serene, no vocals", 54),
    ("Holberg Suite Air", "Grieg", 1884, "classical-strings", "54-60", "expressive", "skyline_timelapse",
     "version_1_ambient", "Grieg Holberg Suite Air ambient strings, 56bpm, NYC skyline dawn, expressive and warm, lush string reverb, peaceful and flowing, cinematic, no vocals, instrumental", 56),
    ("Pavane pour une infante", "Ravel", 1899, "classical-orchestral", "56-62", "graceful", "skyline_timelapse",
     "version_1_cinematic", "Ravel Pavane pour une infante defunte cinematic, soft horn and strings, 58bpm, NYC skyline soft light, graceful and gently melancholic, lush reverb, serene, instrumental", 58),
    ("Apres un reve", "Faure", 1877, "classical-strings", "54-60", "dreamy", "hoboken_hudson",
     "version_1_ambient", "Faure Apres un reve ambient instrumental, solo cello and piano, 56bpm, Hudson River dusk, dreamy and yearning, lush reverb, tender and floating, no vocals", 56),
    ("Faure Berceuse", "Faure", 1880, "classical-strings", "58-64", "soothing", "brooklyn_waterfront",
     "version_1_lofi", "Faure Berceuse Op 16 lo-fi instrumental, soft violin and piano, 60bpm, Brooklyn waterfront evening, soothing and gentle, warm analog, light reverb, lullaby feel, no vocals", 60),
    ("Humoresque No.7", "Dvorak", 1894, "classical-piano", "66-72", "light", "daytime_manhattan",
     "version_1_lofi", "Dvorak Humoresque No 7 lo-fi piano, 68bpm, light daytime Manhattan, charming and playful yet gentle, warm analog, soft swing feel, no vocals, instrumental", 68),
    ("Songs My Mother Taught Me", "Dvorak", 1880, "classical-strings", "54-60", "nostalgic", "hoboken_hudson",
     "version_1_ambient", "Dvorak Songs My Mother Taught Me ambient instrumental, solo violin and piano, 56bpm, Hudson River golden hour, nostalgic and tender, lush reverb, deeply moving, no vocals", 56),
    ("The Lark Ascending", "Vaughan Williams", 1914, "classical-orchestral", "52-58", "ethereal", "governors_island",
     "version_1_cinematic", "Vaughan Williams The Lark Ascending cinematic, solo violin over soft strings, 54bpm, Governors Island open sky, ethereal and soaring, lush reverb, peaceful and expansive, instrumental", 54),
    ("Nimrod", "Elgar", 1899, "classical-orchestral", "50-56", "majestic", "skyline_timelapse",
     "version_1_cinematic", "Elgar Nimrod from Enigma Variations cinematic strings, 52bpm, NYC skyline panorama at dawn, majestic and deeply emotional, swelling lush strings, reverent, no vocals, instrumental", 52),
    ("Chanson de Matin", "Elgar", 1899, "classical-orchestral", "62-68", "fresh", "skyline_timelapse",
     "version_1_lofi", "Elgar Chanson de Matin lo-fi orchestral, soft violin and piano, 64bpm, NYC sunrise skyline, fresh and bright, warm analog, gentle reverb, hopeful and serene, instrumental", 64),
    ("Vocalise", "Rachmaninoff", 1915, "classical-strings", "52-58", "longing", "hoboken_hudson",
     "version_1_ambient", "Rachmaninoff Vocalise ambient instrumental, solo cello and soft piano, 54bpm, Hudson River evening mist, longing and beautiful, lush reverb, deeply expressive, no vocals", 54),
    ("Rachmaninoff Prelude", "Rachmaninoff", 1892, "classical-piano", "52-58", "brooding", "night_driving",
     "version_1_lofi", "Rachmaninoff Prelude in C sharp minor lo-fi piano, 54bpm, late night Manhattan, brooding and atmospheric, deep resonant tone, soft reverb, cinematic, no vocals, instrumental", 54),
    ("Valse Triste", "Sibelius", 1903, "classical-orchestral", "56-62", "haunting", "rainy_street",
     "version_1_cinematic", "Sibelius Valse Triste cinematic, soft strings in slow waltz, 58bpm, rainy NYC night, haunting and bittersweet, lush reverb, melancholic and graceful, no vocals, instrumental", 58),
    ("Finlandia Hymn", "Sibelius", 1900, "classical-orchestral", "54-60", "hopeful", "skyline_timelapse",
     "version_1_cinematic", "Sibelius Finlandia Hymn cinematic, warm strings and soft brass, 56bpm, NYC skyline sunrise, hopeful and noble, lush reverb, peaceful and uplifting, no vocals, instrumental", 56),
    ("Jupiter Thaxted", "Holst", 1916, "classical-orchestral", "56-62", "noble", "skyline_timelapse",
     "version_1_cinematic", "Holst Jupiter Thaxted hymn theme cinematic, warm strings and horns, 58bpm, NYC skyline panorama, noble and uplifting, lush orchestral reverb, majestic and serene, instrumental", 58),
    ("June Barcarolle", "Tchaikovsky", 1876, "classical-piano", "56-62", "wistful", "ferry_harbor",
     "version_1_lofi", "Tchaikovsky June Barcarolle from The Seasons lo-fi piano, 58bpm, harbor crossing at dusk, wistful and lyrical, warm analog tone, gentle reverb, softly rocking, instrumental", 58),
    ("Sugar Plum Fairy", "Tchaikovsky", 1892, "classical-orchestral", "60-66", "delicate", "skyline_timelapse",
     "version_1_ambient", "Tchaikovsky Dance of the Sugar Plum Fairy ambient, soft celesta and strings, 62bpm, NYC winter skyline, delicate and magical, gentle reverb, peaceful and twinkling, instrumental", 62),
    ("Waltz of the Flowers", "Tchaikovsky", 1892, "classical-orchestral", "62-68", "graceful", "governors_island",
     "version_1_cinematic", "Tchaikovsky Waltz of the Flowers cinematic, flowing strings and harp, 64bpm, Governors Island open green, graceful and warm, lush reverb, elegant and serene, no vocals, instrumental", 64),
    ("Swan Lake Theme", "Tchaikovsky", 1876, "classical-orchestral", "54-60", "haunting", "ferry_harbor",
     "version_1_cinematic", "Tchaikovsky Swan Lake theme cinematic, soft oboe over strings, 56bpm, harbor at twilight, haunting and graceful, lush reverb, melancholic and beautiful, instrumental", 56),
    ("Brahms Lullaby", "Brahms", 1868, "classical-piano", "56-62", "soothing", "skyline_timelapse",
     "version_1_ambient", "Brahms Lullaby Wiegenlied ambient piano and soft strings, 58bpm, NYC night skyline, soothing and tender, deep reverb, gentle lullaby, calming and warm, no vocals, instrumental", 58),
    ("Brahms Intermezzo", "Brahms", 1892, "classical-piano", "52-58", "intimate", "night_driving",
     "version_1_lofi", "Brahms Intermezzo Op 117 No 1 lo-fi piano, 54bpm, late night Manhattan, intimate and consoling, warm analog tone, soft reverb, deeply tender, no vocals, instrumental", 54),
    ("Sarabande in D minor", "Handel", 1733, "classical-strings", "50-56", "solemn", "night_driving",
     "version_1_cinematic", "Handel Sarabande in D minor cinematic strings, 52bpm, night drive Manhattan, solemn and majestic, deep lush reverb, dramatic and beautiful, slow and grand, no vocals, instrumental", 52),
    ("Ombra mai fu", "Handel", 1738, "classical-strings", "52-58", "serene", "ferry_harbor",
     "version_1_ambient", "Handel Largo Ombra mai fu ambient instrumental, soft strings and piano, 54bpm, ferry across calm harbor, serene and reverent, lush reverb, peaceful and noble, no vocals", 54),
    ("Winter Largo", "Vivaldi", 1723, "classical-strings", "52-58", "tender", "rainy_street",
     "version_1_ambient", "Vivaldi Winter Largo from Four Seasons ambient, soft strings and pizzicato, 54bpm, rainy NYC window, tender and warm against the cold, lush reverb, peaceful, no vocals, instrumental", 54),
    ("Spring Allegro", "Vivaldi", 1723, "classical-strings", "66-72", "fresh", "governors_island",
     "version_1_lofi", "Vivaldi Spring from Four Seasons lo-fi strings, 68bpm, Governors Island fresh morning, bright and lively yet gentle, warm analog, soft reverb, hopeful and clear, no vocals", 68),
    ("O Mio Babbino Caro", "Puccini", 1918, "classical-orchestral", "52-58", "tender", "hoboken_hudson",
     "version_1_cinematic", "Puccini O Mio Babbino Caro cinematic instrumental, soft strings and piano carrying the melody, 54bpm, Hudson River golden hour, tender and soaring, lush reverb, deeply moving, no vocals", 54),
    ("Humming Chorus", "Puccini", 1904, "classical-orchestral", "52-58", "dreamy", "ferry_harbor",
     "version_1_ambient", "Puccini Humming Chorus from Madama Butterfly ambient instrumental, soft strings and wordless pad, 54bpm, harbor at dusk, dreamy and serene, lush reverb, peaceful and tender, no vocals", 54),
]


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(songs)").fetchall()}
    if "series" not in cols:
        conn.execute("ALTER TABLE songs ADD COLUMN series TEXT")

    ins_song = ins_prompt = ins_scene = 0
    for (title, composer, year, style, bpm_range, mood, scene_key,
         vk, prompt_text, bpm) in SONGS:
        cur = conn.execute(
            "INSERT OR IGNORE INTO songs (title,composer,year,public_domain,category,style,bpm_range,mood,series) "
            "VALUES (?,?,?,1,'classical',?,?,?,'public_domain_classic')",
            (title, composer, year, style, bpm_range, mood),
        )
        ins_song += cur.rowcount
        # ensure series is set even if the row already existed
        conn.execute("UPDATE songs SET series='public_domain_classic' WHERE title=? AND (series IS NULL OR series='')", (title,))
        sid = conn.execute("SELECT id FROM songs WHERE title=?", (title,)).fetchone()[0]
        cur = conn.execute(
            "INSERT OR IGNORE INTO prompts (song_id,version_key,prompt_text,bpm,has_vocals) VALUES (?,?,?,?,0)",
            (sid, vk, prompt_text, bpm),
        )
        ins_prompt += cur.rowcount
        scr = conn.execute("SELECT id FROM scenes WHERE scene_key=?", (scene_key,)).fetchone()
        if scr:
            cur = conn.execute(
                "INSERT OR IGNORE INTO song_scenes (song_id,scene_id,priority) VALUES (?,?,1)",
                (sid, scr[0]),
            )
            ins_scene += cur.rowcount

    conn.commit()
    classical = conn.execute(
        "SELECT COUNT(*) FROM songs WHERE series='public_domain_classic' AND category='classical'"
    ).fetchone()[0]
    conn.close()
    print(f"Seeded classical supplement: +{ins_song} songs, +{ins_prompt} prompts, +{ins_scene} scene links")
    print(f"public_domain_classic classical songs now: {classical}")


if __name__ == "__main__":
    main()
