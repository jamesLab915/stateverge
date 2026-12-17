from pathlib import Path
import subprocess, random, time

IN = Path("/Volumes/SV_CACHE/renders/IMG_2784_rnb_folder_mix_cut2m_20260528_235844.mp4")
MUSIC_DIR = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/rnb")
OUT_DIR = Path("/Volumes/SV_CACHE/renders")
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT = OUT_DIR / f"IMG_2784_rnb_music_only_{time.strftime('%Y%m%d_%H%M%S')}.mp4"
LIST = OUT_DIR / "rnb_music_only_concat.ffconcat"

tracks = [p for p in MUSIC_DIR.rglob("*") if p.suffix.lower() in {".mp3",".m4a",".wav",".aac",".flac"}]
if not tracks:
    raise SystemExit("No music found")

random.shuffle(tracks)

def esc(p):
    return str(p).replace("'", "'\\''")

with LIST.open("w", encoding="utf-8") as f:
    f.write("ffconcat version 1.0\n")
    for p in tracks:
        f.write(f"file '{esc(p)}'\n")

cmd = [
    "ffmpeg", "-y",
    "-i", str(IN),
    "-stream_loop", "-1",
    "-f", "concat",
    "-safe", "0",
    "-i", str(LIST),
    "-map", "0:v:0",
    "-map", "1:a:0",
    "-c:v", "copy",
    "-c:a", "aac",
    "-b:a", "320k",
    "-shortest",
    "-movflags", "+faststart",
    str(OUT),
]

print("tracks:", len(tracks))
print("output:", OUT)
subprocess.run(cmd, check=True)
