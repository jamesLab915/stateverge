#!/usr/bin/env python3
"""Catalog of 20 sad-breakup English songs (generate-only on Suno; downloads only after the owner approves).

Songs 1-5 of build_en_breakup_catalog.py were already submitted; this uses its songs 6-10 plus 15 new ones.
Output: stateverge_en_breakup_catalog_20.json (category en_breakup_sad_b).
    SUNO_PROFILE_DIR=<profile> python3 suno_batch_auto.py --prompts-file stateverge_en_breakup_catalog_20.json --only-category en_breakup_sad_b
No artist names in any prompt; lyrics are original.
"""
from __future__ import annotations

import json
from pathlib import Path

from build_en_breakup_catalog import SONGS as FIRST_TEN

OUT = Path(__file__).parent / "stateverge_en_breakup_catalog_20.json"
CATEGORY = "en_breakup_sad_b"

NEW = [
    ("Last Text, Left on Read", "sad indie pop, soft female vocal, muted guitar, lo-fi drums, late night, quiet heartbreak", """[Verse 1]
Typed it out and deleted it
Typed it out again
Three dots then nothing, then the dots go away
Like you always did back then

[Chorus]
Last text, left on read
Everything I couldn't say is hanging by a thread
You saw it, I know you saw it
And the silence is the answer that you said
Last text, left on read

[Verse 2]
I keep the phone face down now
Like that makes it hurt less
But I flip it when it buzzes
It's never you, I guess

[Chorus]
Last text, left on read
Everything I couldn't say is hanging by a thread
You saw it, I know you saw it
And the silence is the answer that you said
Last text, left on read

[Outro]
Left on read
Left on read"""),
    ("Where the Fireworks Used to Be", "slow cinematic pop ballad, male vocal, reverb piano, soft strings, nostalgic, bittersweet", """[Verse 1]
We watched them from the rooftop
Your head against my chest
The whole sky lit like promises
We thought we'd never rest

[Chorus]
Now I'm standing where the fireworks used to be
Smoke and a quiet sky
Everything that burned so bright
Has learned how to say goodbye
Where the fireworks used to be
It's only me

[Verse 2]
The city kept on glowing
But it never looked the same
Every light is just a reminder
Of the way you said my name

[Chorus]
Now I'm standing where the fireworks used to be
Smoke and a quiet sky
Everything that burned so bright
Has learned how to say goodbye
Where the fireworks used to be
It's only me

[Outro]
Only me"""),
    ("Borrowed Sweater, Borrowed Time", "gentle acoustic folk ballad, warm female vocal, fingerpicked guitar, soft violin, wistful", """[Verse 1]
I still wear your sweater
It's gone soft at the seams
It smells a little less like you
Each time I wash my dreams

[Chorus]
Borrowed sweater, borrowed time
I never meant to keep what wasn't mine
You gave me warmth for a season
Then took the reason
Borrowed sweater, borrowed time

[Verse 2]
I could mail it back to you
With a note that says I'm fine
But I'd rather keep the lie
Wrapped around me one more night

[Chorus]
Borrowed sweater, borrowed time
I never meant to keep what wasn't mine
You gave me warmth for a season
Then took the reason
Borrowed sweater, borrowed time

[Outro]
Borrowed time"""),
    ("Seven Digits I Still Know", "melancholic synth-pop ballad, airy female vocal, soft pads, slow beat, nighttime, longing", """[Verse 1]
I forgot my mother's birthday
Forgot where I left my keys
But seven digits live in me
Like a quiet disease

[Chorus]
Seven digits I still know
By heart, by habit, by hurt
My thumb remembers where to go
Even when my head says no
Seven digits I still know
And none of them will ever call

[Verse 2]
I changed my number, changed my street
Changed the way I take my tea
But the numbers in my pulse
Keep on counting back to me

[Chorus]
Seven digits I still know
By heart, by habit, by hurt
My thumb remembers where to go
Even when my head says no
Seven digits I still know
And none of them will ever call

[Outro]
Seven digits"""),
    ("Empty Seat at the Corner Booth", "slow jazzy soul ballad, smoky male vocal, upright bass, brushed drums, soft piano, late night diner, heartbreak", """[Verse 1]
Same diner, same low light
Same waitress, same old song
I order coffee for two out of habit
And let the other one go on

[Chorus]
Empty seat at the corner booth
That's where you used to be
Telling me the truth with a smile
That never quite reached me
Empty seat at the corner booth
And the check is only mine

[Verse 2]
The jukebox plays our song
Like it never got the news
I tip too much and leave too soon
With nothing left to lose

[Chorus]
Empty seat at the corner booth
That's where you used to be
Telling me the truth with a smile
That never quite reached me
Empty seat at the corner booth
And the check is only mine

[Outro]
Only mine"""),
    ("We Ran Out of Tomorrows", "emotional piano rock ballad, powerful male vocal, building drums, strings, raw, regret", """[Verse 1]
We said there was always time
We said we'd fix it in the spring
We saved all our best words for later
And later never came

[Chorus]
We ran out of tomorrows
Spent them all on maybe
Spent them all on someday
Till there was nothing left to say
We ran out of tomorrows
And now today is all I have

[Verse 2]
I'd trade a thousand yesterdays
For one more ordinary night
Just you across the table
Arguing about the light

[Chorus]
We ran out of tomorrows
Spent them all on maybe
Spent them all on someday
Till there was nothing left to say
We ran out of tomorrows
And now today is all I have

[Outro]
Today is all I have"""),
    ("Train Home Without You", "melancholic folk pop, soft female vocal, acoustic guitar, light percussion, wistful travel, goodbye", """[Verse 1]
Window seat, the city blurs
Your side of the seat is bare
I put my bag where you would sit
And pretend that you were there

[Chorus]
Train home without you
Every mile is a mile too long
The stations all keep calling out
Names that sound like our old song
Train home without you
And I don't know where I belong

[Verse 2]
A stranger asks if the seat is free
I say it's taken, then I laugh
Some seats stay saved for someone
Who is never coming back

[Chorus]
Train home without you
Every mile is a mile too long
The stations all keep calling out
Names that sound like our old song
Train home without you
And I don't know where I belong

[Outro]
Without you"""),
    ("Words I Swallowed", "dark minimal pop ballad, hushed male vocal, sparse piano, low synth, intimate, regret", """[Verse 1]
I swallowed every sorry
Swallowed every plea
Swallowed what I should have said
When you looked at me

[Chorus]
Words I swallowed, words I never said
They sit inside my chest like lead
You walked out while I stayed still
Choking on a quiet will
Words I swallowed
Now they're all that's left

[Verse 2]
I rehearse them in the shower
In the car, in the dark
Every perfect little sentence
Arriving just too far

[Chorus]
Words I swallowed, words I never said
They sit inside my chest like lead
You walked out while I stayed still
Choking on a quiet will
Words I swallowed
Now they're all that's left

[Outro]
All that's left"""),
    ("Your Name in the Rain", "slow atmospheric pop ballad, ethereal female vocal, reverb guitar, soft synth, rainy night, ache", """[Verse 1]
I wrote your name on the windowpane
And let the rain erase it slow
Letter by letter, it ran away
Like everything I used to know

[Chorus]
Your name in the rain
Washing down the glass
Everything I wanted to keep
Is learning how to pass
Your name in the rain
And I'm learning to let it go

[Verse 2]
The streets are shining silver
Like they don't know I'm here
I walk through every puddle
Of the things I held too dear

[Chorus]
Your name in the rain
Washing down the glass
Everything I wanted to keep
Is learning how to pass
Your name in the rain
And I'm learning to let it go

[Outro]
Let it go"""),
    ("Soft Landing on a Hard Goodbye", "tender piano ballad, warm male vocal, light strings, slow, acceptance, gentle heartbreak", """[Verse 1]
You said it kindly, that was worse
I could have taken the storm
But you laid it down like a blanket
And I was left out in the warm

[Chorus]
A soft landing on a hard goodbye
You held my hand as you let it die
No slammed doors, no raised voice
Just the quiet of a choice
A soft landing on a hard goodbye
And I still don't know why it hurts

[Verse 2]
We hugged beside the doorway
Like two old friends would do
Then I watched you down the street
Until the corner took you

[Chorus]
A soft landing on a hard goodbye
You held my hand as you let it die
No slammed doors, no raised voice
Just the quiet of a choice
A soft landing on a hard goodbye
And I still don't know why it hurts

[Outro]
Why it hurts"""),
    ("The Year We Stopped Talking", "indie folk ballad, soft female vocal, acoustic guitar, subtle cello, wistful, slow", """[Verse 1]
First it was the mornings
Then the nights went quiet too
We talked about the weather
Because the weather wasn't you

[Chorus]
That was the year we stopped talking
Not a fight, not a scene
Just a slow and gentle walking
Into the space between
The year we stopped talking
And the love went out unseen

[Verse 2]
Dinner was a song of forks
Of someone else's TV
We were sitting side by side
But we weren't there to see

[Chorus]
That was the year we stopped talking
Not a fight, not a scene
Just a slow and gentle walking
Into the space between
The year we stopped talking
And the love went out unseen

[Outro]
Went out unseen"""),
    ("Ghost in the Passenger Seat", "moody cinematic ballad, low male vocal, reverb guitar, slow pulse, night drive, grief, haunting", """[Verse 1]
Highway lights keep sliding by
Like a film I used to know
I glance to the right out of habit
At the shape where you would go

[Chorus]
There's a ghost in the passenger seat
She sings along to the radio
Feet up on the dashboard like
She never had to go
Ghost in the passenger seat
Riding home with me

[Verse 2]
I pass the exit that we took
The diner and the bridge
Every mile is a memory
I can't get over the ridge

[Chorus]
There's a ghost in the passenger seat
She sings along to the radio
Feet up on the dashboard like
She never had to go
Ghost in the passenger seat
Riding home with me

[Outro]
Riding home with me"""),
    ("Unsent Letters in My Drawer", "quiet acoustic ballad, intimate female vocal, soft piano, warm, reflective, longing", """[Verse 1]
Bottom drawer, beneath the tape
Forty letters, all unsent
Each one starts with dear and ends
With everything I never meant

[Chorus]
Unsent letters in my drawer
Everything I wanted you to know
Folded up and tucked away
Like a ship I couldn't row
Unsent letters in my drawer
And you'll never read a word

[Verse 2]
Some are angry, some are sweet
Some are only three short lines
One just says I'm sorry
One just says I'm fine

[Chorus]
Unsent letters in my drawer
Everything I wanted you to know
Folded up and tucked away
Like a ship I couldn't row
Unsent letters in my drawer
And you'll never read a word

[Outro]
Never read a word"""),
    ("Fading Like a Photograph", "bittersweet piano pop ballad, clear male vocal, soft strings, slow build, nostalgic, acceptance", """[Verse 1]
I found us in a shoebox
Sun-bleached and curling at the edge
Your smile was almost gone already
Like a promise left unsaid

[Chorus]
We're fading like a photograph
Color slipping out of sight
Every year a little less
Of the sun and of the light
Fading like a photograph
But I still see you clear

[Verse 2]
I held it to the window
Tried to catch the way you stood
The moment was a stranger's
Though I knew it once so good

[Chorus]
We're fading like a photograph
Color slipping out of sight
Every year a little less
Of the sun and of the light
Fading like a photograph
But I still see you clear

[Outro]
I still see you clear"""),
    ("Hold the Door, Then Let It Close", "emotional soul ballad, powerful female vocal, warm organ, gospel-tinged piano, slow crescendo, letting go", """[Verse 1]
I held the door for a month of nights
Told myself you'd walk back in
Held it with my shoulder and my pride
Held it with a thinning grin

[Chorus]
So I hold the door, then let it close
Gentle as a final breath
You were the one I could not chase
And the one I couldn't keep
I hold the door, then let it close
And I let the quiet in

[Verse 2]
The hallway light goes dim at last
The latch makes its small sound
I lean against the wood and cry
Then I turn around

[Chorus]
So I hold the door, then let it close
Gentle as a final breath
You were the one I could not chase
And the one I couldn't keep
I hold the door, then let it close
And I let the quiet in

[Outro]
Let the quiet in"""),
]

STYLES = [
    "sad piano ballad, intimate male vocal, soft strings",
]


def main() -> None:
    variants = []
    for s in FIRST_TEN[5:]:
        variants.append({"title": s["title"], "prompt": s["style"], "style": s["style"], "lyrics": s["lyrics"]})
    for title, style, lyrics in NEW:
        variants.append({"title": title, "prompt": style, "style": style, "lyrics": lyrics})
    titles = [v["title"] for v in variants]
    assert len(variants) == 20 and len(set(titles)) == 20, (len(variants), len(set(titles)))
    already = {s["title"] for s in FIRST_TEN[:5]}
    assert not already & set(titles)
    entry = {
        "category": CATEGORY, "style": variants[0]["style"], "prompt": variants[0]["prompt"],
        "title": "Heartbreak Hours II", "no_vocals": False, "n_songs": 2, "wait_sec": 900,
        "target": len(variants) * 2, "submissions_per_round": 5, "submit_gap": 8, "batch_delay": 120,
        "prompt_variants": variants, "batch_version": "breakup_wave2",
    }
    OUT.write_text(json.dumps([entry], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(variants)} songs -> {OUT}")


if __name__ == "__main__":
    main()
