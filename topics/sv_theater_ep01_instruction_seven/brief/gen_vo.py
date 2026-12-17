"""Generate the three narration lines as separate timed mp3 files (EP01 opening test)."""
import os, sys, pathlib, requests

ROOT = pathlib.Path("/Users/ziweizhang/StateVerge")
T = ROOT / "topics/sv_theater_ep01_instruction_seven"

for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
    s = line.strip()
    if s and not s.startswith("#") and "=" in s:
        k, _, v = s.partition("=")
        os.environ.setdefault(k.strip(), v.strip())

key = os.environ["ELEVENLABS_API_KEY"]
voice = os.environ["ELEVENLABS_VOICE_ID"]
model = os.environ.get("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2")
outdir = T / "audio"; outdir.mkdir(parents=True, exist_ok=True)

for row in (T / "brief/narration_lines.tsv").read_text(encoding="utf-8").splitlines():
    if not row.strip():
        continue
    vid, text = row.split("\t", 1)
    out = outdir / f"{vid}.mp3"
    r = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
        headers={"xi-api-key": key, "Content-Type": "application/json"},
        json={
            "text": text,
            "model_id": model,
            # restrained, low-affect delivery: high stability, zero style exaggeration
            "voice_settings": {"stability": 0.62, "similarity_boost": 0.80,
                               "style": 0.0, "use_speaker_boost": True},
        },
        params={"output_format": "mp3_44100_128"},
        timeout=120,
    )
    if r.status_code != 200:
        print(f"[FAIL] {vid} {r.status_code} {r.text[:300]}"); sys.exit(1)
    out.write_bytes(r.content)
    print(f"[ok] {out}  ({len(r.content)} bytes)")
