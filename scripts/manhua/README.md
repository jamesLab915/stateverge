# manhua pipeline — real-case AI 漫剧 (stage 1 feasibility test)

```
character_bible.json + storyboard.json
        │
        ├─ render_keyframes.py --sheets   → assets/sheets/*.png      (3 character sheets)
        ├─ render_keyframes.py            → assets/keyframes/*.png   (1 per shot)
        ├─ synthesize_vo.py               → audio/vo/*.wav           (local Qwen3-TTS, zh)
        └─ build_video.py                 → output/<topic>_v1.mp4    (Ken Burns + VO + BGM)
```

Everything here runs on the M1 Max. No paid API is required for the default path.

## Run it

```bash
python3 scripts/manhua/render_keyframes.py --topic court_files_xue_wang_demo --sheets
python3 scripts/manhua/make_pose.py --topic court_files_xue_wang_demo   # multi-character shots
python3 scripts/manhua/render_keyframes.py --topic court_files_xue_wang_demo
scripts/tts_qwen/.venv/bin/python scripts/manhua/synthesize_vo.py --topic court_files_xue_wang_demo
python3 scripts/manhua/build_video.py --topic court_files_xue_wang_demo
```

Both render steps are resumable — they skip files that already exist. Use `--force`
to redo, `--only s02,s06` to redo specific shots.

## Tuning findings (measured on this machine, not guesses)

Four things were wrong before this pipeline produced usable frames. All four are now
encoded in the bible + `compose()`; changing any one of them back breaks the output.

1. **Prompt order decides whether build and wardrobe land at all.** With `style_lock`
   leading, SDXL ignored "stocky heavy build" three times running and produced a slim
   white-haired man. `compose()` now emits `lead_tokens` → `identity_tokens` → scene →
   style. Do not reorder.
2. **`photo, photograph, photorealistic, dslr` must be in the negative.** Without it, a
   photographic face reference drags the whole frame to photorealism and the manhua look
   disappears entirely. Sweeping IP-Adapter weight/`end_at`/`embeds_scaling` did *not*
   fix this — only the negative did.
3. **Reference weight 0.45.** At 0.7 the reference overpowered the scene prompt: three
   different storyboard shots came back as near-identical images.
4. **CFG 9, not 7**, and each character carries `negative_tokens` naming what SDXL
   defaults to for them (slim, white hair, hanfu robe, idol face).

**Multi-character shots: solved with OpenPose.** Nine of the forty shots have two or
three people in frame. Four approaches, in the order they were tried:

| approach | result |
|---|---|
| one face reference for both characters | the two faces average into a third invented person |
| per-character references masked to even vertical bands | faces land correctly *where a figure appears*, but a mask cannot make the model draw a figure there — s07 came back with one person instead of three |
| prompt-only, identity from `lead_tokens` | two figures usually appear, distinguishable by build and colour, but faces do not match the references |
| **OpenPose ControlNet + per-figure masked references** (current) | **works.** The pose map puts the figures in frame; the masks make them the right people |

Neither half of the last row works alone, and the masks have to follow the figures:

* `make_pose.py` draws COCO-18 skeletons from the `pose` list on each shot — one entry
  per entry in `chars`, same left-to-right order. `x`/`h`/`base`/`w`/`stance` place and
  size each figure; `w` widens the skeleton for the heavy uncle.
* `pose_bands()` derives each reference's mask from that figure's own position. The band
  is ~1.8x shoulder span, where shoulder span is `0.23 * w * h * frame_height`. Note the
  conversion: `h` is a fraction of frame *height*, so using it directly as a horizontal
  extent overshoots badly — the first version did, every band covered the whole canvas,
  and all three characters came back as the same blended person.
* `base` must be >= `h` or the head sits above the frame. Allow more than the geometric
  minimum: at `cn_strength` 0.8 the framing drifts a little.

Cost: about 105 s/frame versus 95 s without pose.

Rejected approach, recorded so it isn't retried: img2img-stylising the photo reference
into a manhua portrait first. At denoise ≥0.55 SDXL replaced the round face and curly
hair with a generic sharp-jawed idol; below that the style never arrived.

## Character consistency: what's actually installed vs. what's good

Consistency is validation goal #1, and it is almost entirely a function of which
image model runs. Current machine state: **only `sd_xl_base_1.0.safetensors`**.
`/Volumes/SV_CACHE/comfyui_models` is empty. No Flux, no Kontext, no IPAdapter, no Wan.

| backend | extra download | ~speed/frame on M1 Max | consistency | status |
|---|---|---|---|---|
| `comfy-sdxl` | 0 | ~60–90 s | **medium** — prompt-locked identity only. Face drifts across shots. | wired |
| `comfy-sdxl-ref` (default) | 3.3 GB, installed | ~95 s | **good** — IP-Adapter Plus Face reads `reference_image` per character | wired |
| `comfy-sdxl-ref` + a `pose` spec | +2.3 GB, installed | ~105 s | **good for 2-3 people** — OpenPose places the figures, masked references identify them | wired, automatic when the shot has a pose map |
| FLUX.1 Kontext dev (GGUF Q4) | ~12 GB | ~6–10 min | **best local** — hand it the sheet, ask for a new pose/scene | not wired |
| cloud image API w/ reference images | 0 | seconds | best overall | not wired |

Speeds are estimates for 1216×512 / ~30 steps; measure before trusting them.
`render_keyframes.py` rejects unwired backends with a clear message rather than
silently falling back.

The consistency strategy itself is backend-independent and lives in
`compose()` + `shot_seed()`:

- every character's `identity_tokens` and `wardrobe_tokens` go into the prompt
  **verbatim, in every shot they appear in** — never paraphrased;
- `--seed-mode char` (default) seeds each shot from *who is in frame*, so all
  uncle-solo shots share a seed. `--seed-mode shot` gives per-shot seeds — more
  compositional variety, worse faces. A/B them; that comparison is the test;
- each character owns one colour (navy / light grey / dusty rose). At 3–5 minutes
  and this resolution, silhouette and colour carry recognition far more than face
  detail does. Keep this even after upgrading the model;
- shots with no characters get `people, person, human figure, face` prepended to
  the negative prompt — SDXL otherwise invents extras into empty rooms.

## Multi-voice audio

`storyboard.json` carries `lines` per shot (`who` + `text`) and a `voices` block casting
each `who` to a Qwen3-TTS speaker, an `instruct`, a `target_f0` and a shift allowance.

**Pitch normalisation is the part that matters.** Raw Qwen3-TTS pitch is driven by the
*text*, not by the speaker or the instruct: the uncle's seven lines came back anywhere
between 112 and 291 Hz from one speaker, which reads as several different men. Worse,
instructing "低沉沙哑" on an emotional line *raises* pitch — the model hears intensity, not
register. So each line is measured (autocorrelation f0) and shifted to its character's
target, with a per-voice cap on how far it may be moved:

| voice | speaker | target | cap | measured after |
|---|---|---|---|---|
| narrator | uncle_fu | 126 Hz | 4 st | 108–175 Hz |
| uncle | dylan | 136 Hz | 9 st | 136–173 Hz |
| nephew | aiden | 205 Hz | 5 st | 182–205 Hz |
| aunt | serena | 240 Hz | 5 st | 240 Hz |

The caps differ on purpose. The narrator carries 38 lines and has to sound natural, so it
gets little latitude. The uncle shares scenes with the nephew and must stay clearly below
him, so he gets a lot — `asetrate` moves formants with pitch, and a darker formant suits a
heavy 52-year-old. The nephew and aunt targets were *raised* rather than pushing the uncle
further down, because the uncle tops out near 173 Hz and at the original 176 Hz target the
two men collided.

Narrator and uncle still overlap in range; they are separated by timbre and never speak
across the same cut.

**Mix** (`audio` block in the storyboard): music beds per act span, ducked under the voice
by a sidechain compressor rather than a fixed gain, plus spot SFX at shot-relative
positions, normalised to -16 LUFS / -1.5 dBTP. Measured on the current cut: 6.8 dB of
ducking, bed sitting 15 dB under the voice during a line and ~8 dB under it in the gaps.

Not solved: Qwen3-TTS `generate_voice_clone` (Base model) would lock timbre from a
reference sample per character instead of correcting pitch afterwards. That is the real
fix for the remaining spread, and is untried.

## Talking characters (lip sync)

```bash
python3 scripts/manhua/make_talking.py --topic court_files_xue_wang_demo
python3 scripts/manhua/build_talking_sample.py --topic court_files_xue_wang_demo
```

Local Wav2Lip (`/Volumes/SV_CACHE/talkinghead/`, own venv, `wav2lip_gan.pth` +
`s3fd.pth`, ~500 MB). Runs on MPS, about 10 s per line. No API, no credits.

**It does not work on the manhua renders, and the reason is structural.** s3fd, its face
detector, does not fire on illustrated faces at all. Forcing it past that with `--box`
produces lip movement that is genuinely in sync — but Wav2Lip rebuilds the *entire face
box* from a 96x96 latent, so a 300 px manhua face comes back as a blurred smear with the
ink line work gone. Compositing only the mouth ellipse back over the original did not
rescue it: the generated mouth is a soft dark blob rather than a drawn mouth, because a
face of flat colour inside heavy black outlines is nowhere in the model's training
distribution. Both the detector and the generator are trained on photographs.

So talking shots are photoreal. Each character carries a `portrait` in the bible:

| character | portrait | source |
|---|---|---|
| nephew | `assets/portraits/nephew.png` | crop of the James IP master |
| uncle | `assets/portraits/uncle.png` | SDXL, photographic style, from the bible's own `identity_tokens` |
| aunt | `assets/portraits/aunt.png` | same |

A portrait has to be front-facing with a visible, closed mouth, or the detector misses it
or the sync looks wrong. `--pads 0,20,0,0` gives the jaw room; without the bottom pad the
chin gets clipped mid-syllable.

**Hybrid cut (the default).** `build_video.py` cuts to the photoreal character for exactly
the span their line occupies and returns to the illustration either side of it, which is
the same structure as the presenter pipeline's inserted host segments, moved inside the
story. `--no-talking` keeps every shot illustrated.

Three things make the seam hold:

* the talking portraits are generated at the film's own 1216x512 frame, not shot vertical
  and cropped — a 2.375:1 frame is short, so a band cut from a tight vertical portrait only
  catches half a face;
* each insert is desaturated to 0.72 with matched contrast and the same grain, and fades
  in and out over 0.10 s;
* the dialogue windows are computed exactly as `build_shot_audio` lays the lines out, so
  picture and track stay locked with no separate sync pass.

Two frame-accounting bugs had to be fixed for that to be true. Wav2Lip writes 25 fps and
drops the final partial mel chunk, so its picture ran ~0.12 s short of its own audio on
every line; `make_talking.py --fps` now matches the film rate and `grade_talk` holds the
last frame (`tpad=stop_mode=clone`) to fill the window. And segment cuts used `-t`, whose
per-segment rounding accumulated to 1.2 s of drift across ~30 segments and silently
truncated the tail of the mix — segments are now cut by exact frame count with the window
boundaries snapped to the frame grid.

A standalone `build_talking_sample.py` also exists, cutting only the dialogue beats as a
capability demo.

Untried, and the obvious next step if the mouth softness matters: GFPGAN v1.4 (in
`numz/wav2lip_studio`) to restore the generated mouth region. It is trained on real faces,
so it would sharpen a photoreal mouth and would not help an illustrated one.

## Motion

Stage 1 is Ken Burns on stills, which is what this format looks like in practice —
Chinese 漫剧 is mostly panning/zooming panels plus strong VO and SFX, not full AI video.

For real animation on specific shots, drop `<shot_id>.mp4` into
`topics/<topic>/assets/motion/` and `build_video.py` uses it in place of the still.
Budget realistically before committing: Wan 2.2 I2V on MPS is roughly 15–40 min per
5 s clip, so animating all 40 shots is a 10–25 hour job. Animate 5–8 hero shots
(s14, s23, s33, s36, s37) and leave the rest on Ken Burns.

## Fact labelling

Every shot in `storyboard.json` carries `fact: reported | alleged | dramatized`, and
`character_bible.json` carries `publish_mode: anonymized | realname`. These exist so the
legal posture is a data change, not a rewrite. See `script/fact_ledger.md`.
