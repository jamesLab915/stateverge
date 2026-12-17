#!/usr/bin/env python3
"""Build the 'sad breakup' English Suno catalog (10 original songs).

Output: scripts/suno/stateverge_en_breakup_catalog.json, consumed by suno_batch_auto.py
    python3 suno_batch_auto.py --prompts-file stateverge_en_breakup_catalog.json --only-category en_breakup_sad
No artist names appear in any prompt (Suno rejects them); lyrics are original.
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).parent / "stateverge_en_breakup_catalog.json"
CATEGORY = "en_breakup_sad"

SONGS = [
    {
        "title": "Your Coat Still Hangs Here",
        "style": "sad piano ballad, intimate male vocal, soft strings, slow tempo, heartbreak, cinematic, raw emotion",
        "lyrics": """[Verse 1]
Your coat still hangs behind the door
Like you might need it back
I keep on setting out two cups
Then watch the steam go black

[Chorus]
Your coat still hangs here
Like the house forgot to know
That you're not coming through that door
That you were never coming home
I'm learning how to love the quiet
But the quiet loves you more

[Verse 2]
Your voice is in the hallway still
The way you hummed off key
I turn the radio up loud
It never covers me

[Chorus]
Your coat still hangs here
Like the house forgot to know
That you're not coming through that door
That you were never coming home
I'm learning how to love the quiet
But the quiet loves you more

[Bridge]
Tell me when it stops, the missing
Tell me when I'm free
Or tell me that you're missing too
And don't say it to me

[Final Chorus]
Your coat still hangs here
And I can't take it down
Because the day I fold it up
Is the day I let you go""",
    },
    {
        "title": "Two Cups, One Left Cold",
        "style": "acoustic folk pop, breathy female vocal, fingerpicked guitar, gentle, melancholic, late night, tender heartbreak",
        "lyrics": """[Verse 1]
Made coffee for the both of us
The habit's still in my hands
You were never one for mornings
But you always understood

[Chorus]
Two cups, one left cold
Sitting on the table where we used to say
Everything and nothing
Now there's nothing left to say
Two cups, one left cold
And I can't pour it out

[Verse 2]
The sun comes through the window
Like it didn't get the news
It lands upon your empty chair
And lights up all my blues

[Chorus]
Two cups, one left cold
Sitting on the table where we used to say
Everything and nothing
Now there's nothing left to say
Two cups, one left cold
And I can't pour it out

[Bridge]
I could pour it down the sink
I could wash away the stain
But the cup was yours, the cup was ours
And I'm not ready for the rain

[Outro]
Two cups, one left cold
One left cold""",
    },
    {
        "title": "I Kept the Porch Light On",
        "style": "slow country-tinged ballad, warm weary male vocal, pedal steel, brushed drums, longing, midnight, bittersweet",
        "lyrics": """[Verse 1]
Midnight on the front porch steps
Counting every car
Every headlight is a maybe
Every maybe falls apart

[Chorus]
I kept the porch light on
Long after you were gone
Told myself it's for the moths
But we both know what it's for
I kept the porch light on
Like a promise that was wrong

[Verse 2]
Neighbors say I should move on
Say time will make it right
But time has got a way of going
Wrong at night

[Chorus]
I kept the porch light on
Long after you were gone
Told myself it's for the moths
But we both know what it's for
I kept the porch light on
Like a promise that was wrong

[Bridge]
Maybe tomorrow I'll flip the switch
Maybe tomorrow I'll sleep
Maybe tomorrow the dark will feel
Like something I can keep

[Final Chorus]
I kept the porch light on
But the road stays empty and long
And I finally understand
Some lights are just for me""",
    },
    {
        "title": "Half of a Goodbye",
        "style": "indie pop ballad, airy female vocal, reverb guitar, soft synth pads, wistful, slow build, emotional",
        "lyrics": """[Verse 1]
You said it with your eyes
Before you said it out loud
I stood there in the doorway
Trying not to make a sound

[Chorus]
You gave me half a goodbye
And I'm still holding the other half
Don't know what to do with it
It doesn't make me laugh
You gave me half a goodbye
And I'm too proud to ask

[Verse 2]
Walked you to the corner
Pretended it was fine
You turned and almost waved
And I almost said you're mine

[Chorus]
You gave me half a goodbye
And I'm still holding the other half
Don't know what to do with it
It doesn't make me laugh
You gave me half a goodbye
And I'm too proud to ask

[Bridge]
Maybe if I say it
Maybe if I do
The other half will finish
What I couldn't say to you

[Outro]
Half of a goodbye
Half of a goodbye""",
    },
    {
        "title": "The Quiet After You",
        "style": "cinematic ambient ballad, deep male vocal, sparse piano, low strings, slow, empty rooms, grief and acceptance",
        "lyrics": """[Verse 1]
The house is very still now
It never was before
Your laughter filled the corners
Now there's nothing there to hear

[Chorus]
This is the quiet after you
Louder than the fight
Louder than the slamming door
Louder than goodnight
This is the quiet after you
And I don't know what to do

[Verse 2]
The clock sounds like a hammer
The fridge hums like a choir
I never knew how loud a room
Could be without a fire

[Chorus]
This is the quiet after you
Louder than the fight
Louder than the slamming door
Louder than goodnight
This is the quiet after you
And I don't know what to do

[Bridge]
Maybe this is how it heals
Maybe silence is a start
Maybe I will learn to listen
To the rhythm of my heart

[Outro]
The quiet after you
The quiet after you""",
    },
    {
        "title": "Dial Tone Heart",
        "style": "melancholic alt pop, soulful female vocal, muted electric piano, subtle drum machine, late night phone call, regret",
        "lyrics": """[Verse 1]
I typed your name in the dark
Then deleted every word
Thumb hovering over call
Hoping it won't be heard

[Chorus]
Dial tone heart, still ringing out
Calling you from far away
Dial tone heart, with no one there
To pick up and say stay
I let it ring until it breaks
And then I let it break

[Verse 2]
Your picture on the screen
Looks older every day
Or maybe I look older
Waiting for the thing to say

[Chorus]
Dial tone heart, still ringing out
Calling you from far away
Dial tone heart, with no one there
To pick up and say stay
I let it ring until it breaks
And then I let it break

[Bridge]
Sometimes I wish you'd call me
Just to say you got it wrong
Just to tell me that you miss me
And that you never meant it long

[Outro]
Dial tone heart
Dial tone heart""",
    },
    {
        "title": "Rain on Your Side of the Bed",
        "style": "slow soul ballad, smoky male vocal, warm organ, soft guitar, rainy night, intimate, aching",
        "lyrics": """[Verse 1]
Rain taps on the window
Like it's looking for a way in
I lie on my side of the bed
With the other side thin

[Chorus]
Rain on your side of the bed
Where your shoulder used to be
Rain on your side of the bed
Washing out what's left of me
I keep my hand upon the sheet
Hoping for something to meet

[Verse 2]
Lightning writes your name for a second
Thunder takes it away
I swear I can still smell you
On a pillow turning grey

[Chorus]
Rain on your side of the bed
Where your shoulder used to be
Rain on your side of the bed
Washing out what's left of me
I keep my hand upon the sheet
Hoping for something to meet

[Bridge]
Morning will come with its light
And pretend it's alright
But tonight I let it fall
Let it fall

[Outro]
Rain on your side of the bed""",
    },
    {
        "title": "Almost Was Enough",
        "style": "bittersweet piano pop ballad, clear female vocal, soft cello, gentle build, acceptance, nostalgic, emotional",
        "lyrics": """[Verse 1]
We almost made it to the spring
We almost made it through
We almost said the thing we meant
Almost, me and you

[Chorus]
Almost was enough for a while
Almost made us smile
But almost never holds a house up
Almost never lasts a mile
Almost was enough for a while
And then it wasn't

[Verse 2]
You almost stayed another night
I almost asked you to
We both stood at the crossroads
Waiting for the other to move

[Chorus]
Almost was enough for a while
Almost made us smile
But almost never holds a house up
Almost never lasts a mile
Almost was enough for a while
And then it wasn't

[Bridge]
No villain in this story
Just two people who were scared
We loved each other halfway
And halfway wasn't there

[Outro]
Almost was enough
For a while""",
    },
    {
        "title": "Streetlights Know Your Name",
        "style": "dark moody pop ballad, haunting male vocal, reverb guitar, slow pulse, empty city streets at night, grief",
        "lyrics": """[Verse 1]
I walk the streets we used to walk
The ones that held our laughter
Every corner has a ghost
Of the future we were after

[Chorus]
Streetlights know your name
They flicker when I pass
They remember how you held my hand
They remember how we laughed
Streetlights know your name
They just can't call you back

[Verse 2]
The bench where you said maybe
The bridge where I said stay
The café with the broken sign
Still open anyway

[Chorus]
Streetlights know your name
They flicker when I pass
They remember how you held my hand
They remember how we laughed
Streetlights know your name
They just can't call you back

[Bridge]
Maybe I'll stop walking
Maybe I'll take a different road
But my feet remember where we went
And that's the way they go

[Outro]
Streetlights know your name""",
    },
    {
        "title": "Learning to Breathe Without You",
        "style": "uplifting-sad emotional ballad, powerful female vocal, piano and strings, slow crescendo, healing, hopeful ending",
        "lyrics": """[Verse 1]
Day one, I forgot to eat
Day two, I forgot the way
Day three, I remembered everything
And that was worse than the other days

[Chorus]
I'm learning to breathe without you
One breath, then another one
It hurts in places I didn't know
But it hurts a little less than before
I'm learning to breathe without you
And I'm not going under

[Verse 2]
I put your song on shuffle
Let it play to the end
I cried until the chorus
Then I cried until I laughed again

[Chorus]
I'm learning to breathe without you
One breath, then another one
It hurts in places I didn't know
But it hurts a little less than before
I'm learning to breathe without you
And I'm not going under

[Bridge]
Maybe love is not the thing that leaves
Maybe it's the thing that stays
Maybe when I'm done with grieving
I'll find myself again

[Final Chorus]
I'm learning to breathe without you
And one day soon I'll breathe
Without a trace of you
Without a trace of you""",
    },
]


def main() -> None:
    variants = []
    for s in SONGS:
        variants.append({"title": s["title"], "prompt": s["style"], "style": s["style"], "lyrics": s["lyrics"]})
    entry = {
        "category": CATEGORY,
        "style": SONGS[0]["style"],
        "prompt": SONGS[0]["style"],
        "title": "Heartbreak Hours",
        "no_vocals": False,
        "n_songs": 2,
        "wait_sec": 900,
        "target": len(variants),
        "submissions_per_round": 5,
        "submit_gap": 8,
        "batch_delay": 120,
        "prompt_variants": variants,
        "batch_version": "breakup_wave1",
    }
    OUT.write_text(json.dumps([entry], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    titles = [v["title"] for v in variants]
    assert len(set(titles)) == len(titles) == 10
    print(f"wrote {len(variants)} songs -> {OUT}")


if __name__ == "__main__":
    main()
