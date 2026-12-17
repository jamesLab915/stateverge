from pathlib import Path
import subprocess, random, time

VIDEO = Path("/Volumes/SV_CACHE/素材/2026_05_28_14_07_11_IMG_2784.MOV")
MUSIC_DIR = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/rnb")
OUT_DIR = Path("/Volumes/SV_CACHE/renders")
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT = OUT_DIR / f"IMG_2784_rnb_folder_mix_{time.strftime('%Y%m%d_%H%M%S')}.mp4"
LIST = OUT_DIR / "rnb_music_concat_list.txt"

exts = {".mp3", ".m4a", ".wav", ".aac", ".flac"}
tracks = [p for p in MUSIC_DIR.rglob("*") if p.suffix.lower() in exts]

if not tracks:
    raise SystemExit(f"No music found in {MUSIC_DIR}")

random.shuffle(tracks)

def ffconcat_escape(path: Path) -> str:
    s = str(path)
    return s.replace("'", "'\\''")

with LIST.open("w", encoding="utf-8") as f:
    for p in tracks:
        f.write("file '{}'\n".format(ffconcat_escape(p)))

cmd = [
    "ffmpeg", "-y",
    "-i", str(VIDEO),
    "-stream_loop", "-1",
    "-f", "concat",
    "-safe", "0",
    "-i", str(LIST),
    "-filter_complex",
    "[0:a]volume=0.20[a0];"
    "[1:a]volume=0.60[a1];"
    "[a0][a1]amix=inputs=2:duration=first:dropout_transition=3[a]",
    "-map", "0:v",
    "-map", "[a]",
    "-c:v", "copy",
    "-c:a", "aac",
    "-b:a", "320k",
    "-shortest",
    "-movflags", "+faststart",
    str(OUT),
]

print("Using tracks:", len(tracks))
print("Output:", OUT)
subprocess.run(cmd, check=True)
