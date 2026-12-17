#!/usr/bin/env python3
"""Tag songs with series + ensure prompts exist for Public Domain Classic expansion."""
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'music_library.db')

CORE_TITLES = {
    "Amazing Grace", "What a Friend We Have", "Blessed Assurance", "Nearer My God to Thee",
    "Rock of Ages", "Greensleeves", "Scarborough Fair", "Danny Boy", "Auld Lang Syne",
    "Shenandoah", "Clair de Lune", "Gymnopedie No.1", "Nocturne Op.9 No.2",
    "Air on the G String", "Rhapsody in Blue", "Canon in D", "Moonlight Sonata",
    "Fur Elise", "Ode to Joy", "La Mer",
}

EXPANSION_TITLES = {
    "Prelude in C", "Jesu Joy of Mans Desiring", "Ave Maria (Gounod)", "Ave Maria (Schubert)",
    "Pavane", "Gnossienne No.1", "Reverie", "Girl with the Flaxen Hair", "Liebestraum No.3",
    "Consolation No.3", "Prelude Op.28 No.4", "Raindrop Prelude", "Waltz Op.64 No.2",
    "Salut dAmour", "Meditation from Thais", "Largo from New World", "Morning Mood",
    "The Swan", "Sicilienne", "Adagio (slow strings)", "It Is Well with My Soul",
    "Be Thou My Vision", "Holy Holy Holy", "Great Is Thy Faithfulness", "Come Thou Fount",
    "How Great Thou Art", "Abide with Me", "All Creatures of Our God", "Praise to the Lord",
    "Crown Him with Many Crowns", "O Come All Ye Faithful", "Joyful Joyful",
    "Fairest Lord Jesus", "When I Survey the Cross", "Doxology Old Hundredth",
    "The Water Is Wide", "Wayfaring Stranger", "Down by the Salley Gardens",
    "She Moved Through the Fair", "Loch Lomond", "Star of the County Down",
    "The Last Rose of Summer", "Black Is the Colour", "Red Is the Rose", "Skye Boat Song",
    "Wild Mountain Thyme", "Carrickfergus", "The Parting Glass", "The Entertainer",
    "Maple Leaf Rag", "Solace", "St. Louis Blues", "The Memphis Blues", "After Youve Gone",
    "Bill Bailey", "Some of These Days", "Alexanders Ragtime Band", "Down Hearted Blues",
    "Limehouse Blues", "Avalon",
}


def migrate():
    conn = sqlite3.connect(DB_PATH)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(songs)").fetchall()}
    if "series" not in cols:
        conn.execute("ALTER TABLE songs ADD COLUMN series TEXT")
        print("Added column: songs.series")

    for title in CORE_TITLES:
        conn.execute("UPDATE songs SET series='public_domain_classic_core' WHERE title=?", (title,))
    for title in EXPANSION_TITLES:
        conn.execute("UPDATE songs SET series='public_domain_classic' WHERE title=?", (title,))

    conn.commit()
    core = conn.execute("SELECT COUNT(*) FROM songs WHERE series='public_domain_classic_core'").fetchone()[0]
    exp = conn.execute("SELECT COUNT(*) FROM songs WHERE series='public_domain_classic'").fetchone()[0]
    conn.close()
    print(f"Tagged core: {core}  expansion: {exp}")


if __name__ == "__main__":
    migrate()
