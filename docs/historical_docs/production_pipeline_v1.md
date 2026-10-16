# Historical Documentary Production Pipeline v1

Default production logic for all StateVerge historical / disaster / war / tech / person
documentaries (not specific to Apollo 13 — applies to every future topic on this format).

Core principle: **audit the material first, let the material shape the script, then let the
script drive exactly which visual evidence gets matched in at each moment.** Never write the
script first and go hunting for footage to justify it, and never fabricate footage to cover a
gap — a gap gets a labeled diagram/reconstruction or gets narrated without a visual, not a
fake "real" clip.

## Pipeline stages

```
选题 → 素材可行性审计 → 文案 → 视觉实体标记 → 素材匹配 → 剪辑 → QC
topic  → source audit    → script → visual tagging  → asset match → edit → QC
```

### 1. 选题 (Topic selection)

Pick the event/person/subject.

### 2. 素材可行性审计 (Source feasibility audit) — gates everything downstream

Before writing a single line of narration, build a **SOURCE INVENTORY** by searching
archive.org, NASA Images API (or the equivalent official/public-domain source for the topic),
and any other legitimate public-domain archives. Check at minimum:

- Historical video footage
- Historical photos
- Key-person portraits/photos
- Location and equipment close-ups
- Before/after-event footage
- Real original audio (radio transmissions, recordings, speeches)
- Contemporary news coverage: TV segments, newspaper front pages, radio reports
- Official documents or technical diagrams
- Which key plot beats have **no real footage at all** (name them explicitly — don't discover this gap mid-edit)

Score the topic before proceeding:

```
10-Minute Visual Coverage Score: 87/100
Authentic video: Strong
Historical photos: Strong
Original audio: Strong
Contemporary news coverage: Strong
Key-event close-ups: Medium
Missing footage: Oxygen tank stir / explosion moment
Decision: MAKE
```

**Target runtime is itself an audit input, not a fixed universal target.** Not every topic
naturally supports 10+ minutes without padding — a single short, fast-moving event (e.g. a
34-second disaster) has a hard ceiling on how much genuine material exists about the event
itself. Decide the target length *from* the audit results, don't force the audit to justify a
pre-picked length:
- If the core event has deep, multi-day/multi-phase real material (rescue operations, days of
  mission control response, extended news cycles) → a 10+ minute piece is the right call, and a
  "MAKE" decision should target that.
- If the core event is inherently short and the surrounding material (portraits, diagrams, news
  coverage) is weak per the audit → either commit to a shorter, honest runtime (3-5 minutes) for
  *this specific event*, or deliberately widen the topic scope to real adjacent material (e.g.
  the broader era/technology/organization the event belongs to) to earn extra length — never pad
  with generic or fabricated filler to hit a number.
- When narrowing scope during a session, prefer the shorter-runtime option and flag it to the
  user rather than silently forcing extra minutes through weak or unverified material.

Only proceed to scripting once the material density clears the bar for whichever target runtime
the audit itself justifies. If it doesn't clear the bar even for a short piece, either narrow the
topic, find a different one, or tell the user directly —
never pad the runtime with unrelated stock footage or fabricated recreation to hit the length.

### 3. 文案 (Script)

Write the narration script using only what stage 2 confirmed exists. The script is not plain
prose — every paragraph carries inline visual tags (see below) marking what must appear on
screen at that moment.

### 4. 视觉实体标记 (Visual entity tagging)

Tag every paragraph of the script with the real-world entities it references, e.g.:

```
[PERSON: Jim Lovell | portrait + name]
[EVENT: Saturn V launch | authentic footage | close-up]
[OBJECT: Oxygen Tank No. 2 | diagram / hardware photo]
[ACTION: Cryo tank stir | NO authentic footage | diagram only]
[ORIGINAL AUDIO: "Houston, we've had a problem"]
[EVENT: Service module damage | authentic post-accident footage]
[MEDIA: 1970 TV/news coverage | newspaper headlines]
```

An editor (human or automated) reading these tags should never have to guess what to cut in —
"氧气罐爆炸" as bare narration text is not enough; the tag says what object, what location on
the object, what the action was, and whether authentic footage exists for it at all.

### 5. 素材匹配 (Asset matching) — the "at a glance" rule

For every tag from stage 4, locate and place the matching real visual at that timestamp:

- First mention of an important **person** → their photo + name appears as soon as possible.
- First mention of important **equipment/object** → close-up or diagram appears.
- A major **event** is described → authentic event footage takes priority over generic B-roll.
- A **location** is mentioned → establish a visual of that location.
- Real historical **audio** exists for a moment → let the real audio take over from the AI
  narration at that exact point (with an on-screen label marking it as authentic, not AI).
- Contemporary **social/media reaction** is mentioned → insert period TV footage, newspaper
  front pages, or radio coverage.
- **No authentic footage exists** → explicitly use a labeled diagram / reconstruction /
  simulation. Never substitute an unrelated real clip and let it imply it's the real thing.

### 6. 剪辑 (Edit)

Assemble per the asset-matching map: B-roll + narration + subtitles + name-card overlays +
real-audio overlays + media-coverage inserts, following the existing per-project build script
pattern (e.g. `build_final_v*.py` under the project's scratch working directory).

### 7. QC

Frame-check every tagged moment against the final render to confirm the visual actually lands
at the right timestamp (not just that the filter graph ran without error — verify a preview
frame during each critical window, the same way the real-audio-label overlay bug was caught in
this project's Apollo 13 v4 build).

## Why this exists

This formalizes the process used ad hoc while building the Apollo 13 documentary (verify
footage exists → write narration → tag named individuals/events → insert matching real photos/
audio) into a repeatable pipeline for every future topic on this channel, so a 10-minute piece
reads as a real mini-documentary — event → mission control → families → media → the world
watching → resolution — rather than "AI narration pasted over stock NASA footage."
