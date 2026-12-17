#!/usr/bin/env python3
"""EN supplement song themes — new distinct compositions for thin emotion buckets.

Wave 1 (x3 of audit gap): sleep +45, loneliness +24, morning_prayer +24.
Each entry is (song_title, [4 seed verse lines]); build_unique_lyrics adds a
slot-unique lead line + chorus, so seeds only need to carry the verse identity.

Consumed by:
  - build_en_supplement_catalog.py  -> Suno generation catalog
  - music_en/build_albums_en.py      -> albums_en.json ingest (supplement albums)
"""
from __future__ import annotations

# Slot offset so supplement lyrics never collide with v1 (0–499) or v2 (1000–1300).
SUPP_SLOT_OFFSET = 5000

# One generation album per emotion (category -> emotion / voice / scene / album title).
# scene must be a key in stateverge_radio_brand.json scene_variants.
SUPP_ALBUMS: list[dict[str, str]] = [
    {
        "category": "en_supp_sleep",
        "emotion": "sleep",
        "voice": "fiona_sv",
        "scene": "city_night",
        "album_title": "Before You Sleep",
        "scene_label": "City Lights of Faith",
    },
    {
        "category": "en_supp_loneliness",
        "emotion": "loneliness",
        "voice": "james_sv",
        "scene": "still_waters",
        "album_title": "Never Alone",
        "scene_label": "Still Waters",
    },
    {
        "category": "en_supp_morning",
        "emotion": "morning_prayer",
        "voice": "fiona_sv",
        "scene": "light_ahead",
        "album_title": "Morning Mercies",
        "scene_label": "Open Road",
    },
]

THEMES: dict[str, list[tuple[str, list[str]]]] = {
    "sleep": [
        ("Rest Now, Weary Heart", [
            "Lay the heavy hours down",
            "Let the silence be your crown",
            "Every worry can release",
            "Sink into His quiet peace",
        ]),
        ("The Night Is Safe in You", [
            "Shadows fall across the floor",
            "Yet I will not fear the door",
            "Darkness here is not my foe",
            "In Your keeping I let go",
        ]),
        ("Lay Your Burdens Down", [
            "Set the weight beside the bed",
            "Quiet now the racing head",
            "What you carried through the day",
            "Give it to the One who'll stay",
        ]),
        ("Quiet the Restless Mind", [
            "Thoughts that will not slow their pace",
            "Find their stillness in His grace",
            "Every echo softly stilled",
            "Every empty space refilled",
        ]),
        ("Under the Wing of Mercy", [
            "Tucked beneath a sheltering hand",
            "Safer than I understand",
            "Feathers warm against the cold",
            "Held the way the loved are held",
        ]),
        ("He Watches While You Sleep", [
            "Close your eyes, the watch is kept",
            "Heaven hasn't slept or slept",
            "Through the hours you cannot see",
            "Love is guarding faithfully",
        ]),
        ("Still Enough to Hear You", [
            "When the noise has finally ceased",
            "In the hush I find my peace",
            "Softer than the streetlight's hum",
            "Your still whisper bids me come",
        ]),
        ("Let the Day Go", [
            "All the things I did not do",
            "I surrender now to You",
            "Unfinished and incomplete",
            "Rest is mercy I will keep",
        ]),
        ("Peace Over the Pillow", [
            "Cotton cool against my cheek",
            "Strength descending on the weak",
            "Breathing slow and breathing deep",
            "Peace will fold me into sleep",
        ]),
        ("Hush, the Storm Has Passed", [
            "Thunder gone behind the hill",
            "All the trembling growing still",
            "What once shook me through and through",
            "Quiet now because of You",
        ]),
        ("Carried Through the Dark", [
            "I will not walk the night alone",
            "Even sleep You call Your own",
            "Through the long unguarded deep",
            "You will carry me asleep",
        ]),
        ("Sleep Beneath His Shadow", [
            "Underneath the highest wing",
            "Quiet as a hidden spring",
            "Here no terror finds its way",
            "Shadowed safe until the day",
        ]),
        ("The City Sleeps, You Hold Me", [
            "Windows dimming one by one",
            "Streetlights soft, the day is done",
            "While a million dreams begin",
            "You are holding me within",
        ]),
        ("No Fear in the Midnight Hour", [
            "When the clock has struck its low",
            "And the lonely night winds blow",
            "I will lay my dread to rest",
            "Trusting I am loved and blessed",
        ]),
        ("Breathe and Be Still", [
            "In and out the gentle air",
            "Slowing down a heart of care",
            "Let the rhythm teach the soul",
            "Stillness is what makes me whole",
        ]),
        ("Mercy Through the Night", [
            "Every hour the moon will keep",
            "Mercy guards me while I sleep",
            "New again before the sun",
            "Faithful love that's never done",
        ]),
        ("Soft Light at the Window", [
            "Just a sliver, just a gleam",
            "Watching over every dream",
            "Pale and patient on the sill",
            "Promising the dawn is real",
        ]),
        ("Your Hand Upon My Head", [
            "Like a blessing softly pressed",
            "Drawing all my fear to rest",
            "Warm and steady, sure and near",
            "Telling me there's nothing here",
        ]),
        ("Tomorrow Can Wait", [
            "All the plans can keep till light",
            "Lay them down and end the fight",
            "Nothing's lost by letting be",
            "Morning holds its own mercy",
        ]),
        ("Safe Until the Morning", [
            "Bolt the door and dim the room",
            "Banish every shape of gloom",
            "Kept and counted, sealed and sure",
            "Safe until the dawn is pure",
        ]),
        ("Lullaby of Grace", [
            "Soft the melody descends",
            "Where the weary spirit mends",
            "Hummed across a tired land",
            "Sung by an unseen hand",
        ]),
        ("The Quiet After Prayer", [
            "When the asking's finally said",
            "And the heart is gently led",
            "Comes a hush I cannot earn",
            "Peace I do not have to learn",
        ]),
        ("Close Your Eyes, He's Near", [
            "You don't have to keep the watch",
            "You don't have to hold the lock",
            "Lay it down and disappear",
            "Into love that's always near",
        ]),
        ("A Calm That Holds the Night", [
            "Not a calm the world can give",
            "Deeper than the way I live",
            "Settling on the restless bed",
            "Holding up the heavy head",
        ]),
        ("Resting in Your Promise", [
            "Every word that You have spoken",
            "Stands when everything is broken",
            "On that ground I lay me down",
            "Pillowed on a faithful crown",
        ]),
        ("Let My Soul Lie Down", [
            "Like a field at end of day",
            "Let the tired green give way",
            "Let the soul at last recline",
            "Underneath a sky that's kind",
        ]),
        ("The Watchman Never Sleeps", [
            "On the wall above the town",
            "Eyes that never once go down",
            "While I drift beyond my fear",
            "He is watching, He is here",
        ]),
        ("Gentle Is the Dark", [
            "Not a void to be afraid",
            "But a cloak that love has made",
            "Tender as a closing eye",
            "Kind as any lullaby",
        ]),
        ("Surrender of the Evening", [
            "I release the day I held",
            "All its triumphs and its yells",
            "Open hands and open chest",
            "This surrender is my rest",
        ]),
        ("Where Worry Cannot Follow", [
            "There's a country in the deep",
            "Where the anxious cannot creep",
            "Past the border of the night",
            "Worry loses all its bite",
        ]),
        ("Stillness Over Manhattan", [
            "Towers humming low and dim",
            "Rivers black against the rim",
            "Over all the sleepless stone",
            "Stillness settles like a home",
        ]),
        ("The Long Night Softens", [
            "Hard edges of the hours fade",
            "All the sharpness gently swayed",
            "What was iron turns to down",
            "As the long night settles down",
        ]),
        ("Held Until I Wake", [
            "Through the watches deep and blind",
            "Love will never fall behind",
            "Whatsoever dreams may take",
            "I am held until I wake",
        ]),
        ("Quiet Waters at Midnight", [
            "By the still and shining stream",
            "Led beside a gentle dream",
            "Where the soul is led to drink",
            "Closer than the heart can think",
        ]),
        ("He Counts the Sleepless Hours", [
            "Every turning, every sigh",
            "Every tear you've held inside",
            "Numbered, gathered, understood",
            "By a love that's only good",
        ]),
        ("Settle, My Anxious Soul", [
            "Like a child against the chest",
            "Cease the striving, take the rest",
            "Hush the questions, still the why",
            "Underneath a quiet sky",
        ]),
        ("The Last Light Fades to Peace", [
            "One by one the lamps go low",
            "And the embered evenings glow",
            "Till the final flicker dies",
            "Into peace behind the eyes",
        ]),
        ("Whisper Me to Sleep", [
            "Speak the soft and ancient word",
            "Quieter than any heard",
            "Let it move across the deep",
            "Whisper me at last to sleep",
        ]),
        ("Rest for the Heavy Laden", [
            "Come to me, the tired and worn",
            "All the weary, all the torn",
            "Lay the laden shoulders down",
            "Trade the burden for a crown",
        ]),
        ("Through the Silent Hours", [
            "When the clock alone is heard",
            "And the night withholds a word",
            "Still a presence fills the space",
            "Patient as a steady grace",
        ]),
        ("A Shelter for the Night", [
            "Build the walls of mercy near",
            "Bar the windows against fear",
            "In this shelter, low and warm",
            "Sleep is safe from every storm",
        ]),
        ("Even Here You Stay", [
            "In the room no one can see",
            "In the dark that frightens me",
            "Even here You will not leave",
            "Even here I can believe",
        ]),
        ("Drift Into His Keeping", [
            "Loose the oars and leave the shore",
            "Let the current carry more",
            "Down the slow and shining deep",
            "Drift into His gentle keep",
        ]),
        ("The Dark Cannot Undo Me", [
            "Let it press against the glass",
            "Let the longest shadows pass",
            "Nothing it can take or do",
            "While I am held secure by You",
        ]),
        ("Morning Will Find You Whole", [
            "Lay the broken evening by",
            "Underneath a mending sky",
            "What the night could not console",
            "Morning light will find you whole",
        ]),
    ],
    "loneliness": [
        ("You Were Never Alone", [
            "All the nights you thought were yours",
            "Empty rooms and shuttered doors",
            "There was Someone in the gray",
            "Closer than you knew to stay",
        ]),
        ("A Friend Who Never Leaves", [
            "People come and people part",
            "Leaving winter in the heart",
            "Here is One who will not go",
            "Constant as the steady glow",
        ]),
        ("In the Empty Room", [
            "Chairs that no one comes to fill",
            "Hours hanging, long and still",
            "Yet the silence is not bare",
            "For a presence fills the air",
        ]),
        ("Seen by Heaven", [
            "When you feel you disappear",
            "When no eyes are drawing near",
            "There is One who looks and stays",
            "Naming you across the days",
        ]),
        ("The City of Strangers", [
            "Million faces, not a friend",
            "Sidewalks with no welcome's end",
            "Yet within the lonely throng",
            "One has known your name all along",
        ]),
        ("Someone Knows Your Name", [
            "In a world that scrolls on by",
            "Where the lonely learn to hide",
            "There's a voice that calls it clear",
            "Speaks your name and draws you near",
        ]),
        ("When No One Calls", [
            "Phone that never lights the dark",
            "Silence settling, cold and stark",
            "Still the heart is not unheard",
            "Heaven answers every word",
        ]),
        ("Closer Than a Brother", [
            "Nearer than the nearest kin",
            "Closer than the skin you're in",
            "When the family ties are frayed",
            "Here's a bond that will not fade",
        ]),
        ("The Ache of Empty Hands", [
            "Nothing in the open palm",
            "Reaching for a steady calm",
            "Into emptiness so wide",
            "Comes a hand to hold inside",
        ]),
        ("He Sits With You Tonight", [
            "On the edge of your despair",
            "There is Someone sitting there",
            "Not to fix and not to scold",
            "Just to hold you in the cold",
        ]),
        ("Not Forgotten", [
            "Though the world has moved along",
            "Though they've lost you in the song",
            "You are written, you are kept",
            "Never once for nothing wept",
        ]),
        ("A Light in the Lonely Hours", [
            "When the evening turns to lead",
            "And the lonely thoughts are fed",
            "Comes a small persistent flame",
            "Burning softly with your name",
        ]),
        ("The One Who Stays", [
            "Everyone has somewhere new",
            "Somewhere better, something true",
            "But the One who made the night",
            "Stays beside you in the light",
        ]),
        ("Even in the Silence", [
            "When no answer comes at all",
            "When the prayers seem just to fall",
            "Still the silence is not void",
            "Love is present, undestroyed",
        ]),
        ("Held When No One's Looking", [
            "In the corner, out of view",
            "Where the lonely make it through",
            "Arms you cannot see or name",
            "Hold you all the more the same",
        ]),
        ("Company in the Quiet", [
            "Not a word need cross the room",
            "Not a sound dispel the gloom",
            "Just a nearness, just a sense",
            "Of a quiet permanence",
        ]),
        ("The Long Way Home Alone", [
            "Empty platform, late and gray",
            "Trudging down the homeward way",
            "Every step a Presence near",
            "Walking too, to calm the fear",
        ]),
        ("You Are Not Invisible", [
            "Though they passed you on the street",
            "Though they never paused to greet",
            "There are eyes that truly see",
            "Holding you in dignity",
        ]),
        ("Beside You in the Crowd", [
            "Lost among the moving sea",
            "Lonelier than you should be",
            "Yet within the pressing throng",
            "One has walked with you along",
        ]),
        ("When the House Is Quiet", [
            "When the family's gone to bed",
            "And the day hangs by a thread",
            "In the kitchen's dim half-light",
            "You are not alone tonight",
        ]),
        ("Heaven Hears the Lonely", [
            "Every sigh into the dark",
            "Every unaccompanied spark",
            "Rises to a listening throne",
            "Heaven hears the ones alone",
        ]),
        ("A Hand in the Darkness", [
            "Groping through the unlit hall",
            "Bracing for another fall",
            "Finds a hand already there",
            "Steady, warm, beyond compare",
        ]),
        ("Never Out of Reach", [
            "Far as you have ever roamed",
            "Long as you have felt unhomed",
            "You are never past the call",
            "Never out of reach at all",
        ]),
        ("Found in the Far Country", [
            "Down the road you walked away",
            "Hungry at the end of day",
            "Long before you turned around",
            "You were sought and you were found",
        ]),
    ],
    "morning_prayer": [
        ("New Mercies at Sunrise", [
            "Morning breaks the eastern gray",
            "Mercies new to start the day",
            "What was spent is fresh again",
            "Grace renewed for all my pain",
        ]),
        ("First Light Over the River", [
            "Gold along the moving stream",
            "Waking up the city's dream",
            "On the water, on the stone",
            "Light declares I'm not alone",
        ]),
        ("This Day Is Yours", [
            "Before my feet have touched the floor",
            "I lay this morning at Your door",
            "Take the hours, take the whole",
            "Take the keeping of my soul",
        ]),
        ("Wake My Soul to Praise", [
            "Rise up, slumbering and dim",
            "Lift the morning's earliest hymn",
            "Let the first breath of the day",
            "Be a word I learn to pray",
        ]),
        ("Morning Has Broken Clean", [
            "Washed and rinsed the night away",
            "Clean the canvas of the day",
            "Nothing yet has marked it through",
            "Open, waiting, fresh and new",
        ]),
        ("Before the City Stirs", [
            "While the avenues are still",
            "Quiet on the harbor hill",
            "In this hush before the noise",
            "I will seek the steady voice",
        ]),
        ("Grace for the Day Ahead", [
            "I do not know what comes my way",
            "What the hours will hold today",
            "But I know the One who leads",
            "And supplies my every need",
        ]),
        ("Dawn Across the Harbor", [
            "Ferries cutting silver wide",
            "Morning riding on the tide",
            "Over all the waking bay",
            "Mercy ushers in the day",
        ]),
        ("I Rise to Seek Your Face", [
            "Early while the dew is new",
            "I will turn my heart to You",
            "Not for what Your hand can give",
            "But to know the One I live",
        ]),
        ("The Sun Climbs Over Brooklyn", [
            "Brick and rooftop catch the flame",
            "Borough waking to its name",
            "And above the rising sound",
            "Faithful love is all around",
        ]),
        ("A Fresh Start in Your Hands", [
            "Yesterday is closed and gone",
            "Here's a clean and dawning dawn",
            "All its failures left behind",
            "In Your hands a start I find",
        ]),
        ("Open My Eyes This Morning", [
            "Not just lids to greet the light",
            "But a heart to see aright",
            "Show me what You'd have me know",
            "As into the day I go",
        ]),
        ("Strength for the Coming Day", [
            "Fill the empty morning cup",
            "Pour the patient power up",
            "For the work and for the wait",
            "Strength to meet whatever's late",
        ]),
        ("The First Prayer of the Day", [
            "Before the email and the rush",
            "In the early holy hush",
            "Let my very first request",
            "Set the compass for the rest",
        ]),
        ("Mercy as the Light Returns", [
            "Sure as sunrise climbs the wall",
            "Mercy answers every call",
            "Faithful as the turning earth",
            "Morning proves again its worth",
        ]),
        ("Sunrise on the Hudson", [
            "Pink and amber on the deep",
            "Waking what the night put to sleep",
            "Bridges glowing, banks aflame",
            "Morning speaking out Your name",
        ]),
        ("Lead Me Through These Hours", [
            "Take my hand at break of day",
            "Walk before me on the way",
            "Every turning, every stair",
            "Let me know that You are there",
        ]),
        ("Today I Choose to Trust", [
            "Whatsoever this day brings",
            "Heavy news or better things",
            "I will set my heart to rest",
            "On the love that knows what's best",
        ]),
        ("Morning Song of Gratitude", [
            "Thank You for the breath I take",
            "Thank You for the eyes that wake",
            "For the floor beneath my feet",
            "For the mercy I will meet",
        ]),
        ("Begin Again With Me", [
            "Whatever yesterday became",
            "Whatever loss or quiet shame",
            "Meet me at the open door",
            "Let us start the day once more",
        ]),
        ("Light Spills Over Manhattan", [
            "Down the canyons made of glass",
            "Morning lets the gold light pass",
            "Touching every weary face",
            "With a fresh and certain grace",
        ]),
        ("Rise and Greet the Mercy", [
            "Up, my soul, the night is through",
            "Mercy waits to walk with you",
            "Meet it at the morning gate",
            "Do not let the kindness wait",
        ]),
        ("Every Morning You Are Faithful", [
            "Like the sunrise never late",
            "Like the dawn that will not wait",
            "Day on day the proof is plain",
            "Faithful love comes round again",
        ]),
        ("The Day Belongs to You", [
            "Not my plans and not my pride",
            "Not the schedule I'd decide",
            "This whole day from end to end",
            "Yours to keep and Yours to spend",
        ]),
    ],
}


def all_titles() -> list[str]:
    out: list[str] = []
    for songs in THEMES.values():
        out.extend(t for t, _ in songs)
    return out


if __name__ == "__main__":
    for emo, songs in THEMES.items():
        print(f"{emo}: {len(songs)} songs")
    titles = all_titles()
    print(f"total: {len(titles)} | unique: {len(set(titles))}")
