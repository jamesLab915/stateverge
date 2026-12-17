# Parallax Motion Art Pipeline

Convert real NYC footage (street / skyline / ferry) into stylized **parallax
motion art** — an animated illustrated cityscape loop — fully locally on Apple
Silicon. No paid APIs, no cloud.

```
video ──► frames ──► illustrated frames ──► sharpest keyframe ──► parallax loop ──► + audio ──► final.mp4
        FFmpeg       ComfyUI (SD1.5)         Laplacian var        DepthFlow         FFmpeg
```

## Requirements

- macOS on Apple Silicon (M1/M2/M3), MPS backend (no CUDA)
- Python 3.11+
- FFmpeg: `brew install ffmpeg`
- [ComfyUI](https://github.com/comfyanonymous/ComfyUI) installed at `~/ComfyUI`
  - Checkpoint: `dreamshaper_8.safetensors` in `~/ComfyUI/models/checkpoints/`
  - ControlNet: `control_v11p_sd15_lineart.pth` in `~/ComfyUI/models/controlnet/`
  - The `LineArtPreprocessor` node (from
    [comfyui_controlnet_aux](https://github.com/Fannovel16/comfyui_controlnet_aux))
- DepthFlow: `pip install depthflow`

Install Python deps:

```bash
cd parallax_pipeline
pip install -r requirements.txt
```

## Usage

1. Edit `config.py` (or use CLI flags) to set at least `INPUT_VIDEO`.
2. Start ComfyUI in another terminal:

```bash
cd ~/ComfyUI && python main.py --force-fp16
```

3. Run the pipeline with a style profile:

```bash
# anime style, shorts format (default)
python3 pipeline.py --input /Volumes/SV_CACHE/footage/ferry.mov --profile anime

# cyberpunk, landscape
python3 pipeline.py --input /Volumes/SV_CACHE/footage/times_square.mov --profile cyberpunk --format landscape

# concept art, sunset footage
python3 pipeline.py --input /Volumes/SV_CACHE/footage/sunset.mov --profile concept
```

### Style profiles

| `--profile` | Model | Look |
|-------------|-------|------|
| `anime` (default) | `anything-v5.safetensors` | Clean flat-color anime background, bright daylight |
| `concept` | `deliberate_v3.safetensors` | Golden-hour painterly concept art |
| `cyberpunk` | `meinamix_meinaV11.safetensors` | Neon night, rainy reflective streets |

Each profile sets its own model, prompts, denoise/cfg/steps, and sampler.
Profiles live in `config/profile_*.py`; add a new file to add a profile.

### Common options

```bash
# Resume from a stage (artifacts already done are reused)
python3 pipeline.py --input clip.mov --profile anime --from stylize

# Run a single stage
python3 pipeline.py --input clip.mov --profile anime --only keyframe

# Force a clean re-run (also re-stylizes)
python3 pipeline.py --input clip.mov --profile anime --force
```

Stages: `extract`, `stylize`, `keyframe`, `depthflow`, `merge`.

## Output

Output and work directories auto-include the profile name:

- `/Volumes/SV_CACHE/parallax_deliverables/{clip}_{profile}/final_output.mp4` — final H.264 / AAC
- `/Volumes/SV_CACHE/parallax_deliverables/{clip}_{profile}/parallax_raw.mp4` — silent parallax loop
- `/Volumes/SV_CACHE/parallax_work/{clip}_{profile}/` — temp frames, stylized frames, keyframe (NVMe)

Override with `--work-dir` / `--output-dir`.

## Startup validation

Before running, the pipeline checks (and exits 1 with a clear message if any fail):

1. ComfyUI reachable at `COMFYUI_URL` (only when the `stylize` stage will run)
2. The profile's `SD_MODEL` exists in `/Volumes/SV_CACHE/comfyui_models/checkpoints/`
3. The profile's `CONTROLNET_MODEL` exists in `/Volumes/SV_CACHE/comfyui_models/controlnet/`

## How it works

| Stage | File | What it does |
|-------|------|--------------|
| 1 | `extract_frames.py` | FFmpeg extracts PNG frames at `FPS`. |
| 2 | `stylize_frames.py` | Uploads each frame to ComfyUI, runs SD1.5 + lineart ControlNet img2img, downloads the illustrated result. Batch size 1, 2s gap to ease MPS memory pressure. Failures logged to `failed_frames.txt`. |
| 3 | `select_keyframe.py` | Scores every stylized frame by variance-of-Laplacian (sharpness) and copies the best to `KEYFRAME_PATH`. |
| 4 | `depthflow_render.py` | DepthFlow estimates depth and animates a subtle zoom + horizontal drift parallax loop. |
| 5 | `merge_audio.py` | Extracts the source audio, loops/trims it to the loop length, and muxes it onto the parallax video. |

All stages are resumable: re-running skips work that's already on disk.

## Tuning

Shared, profile-independent settings live in `config/base.py`:

- `PARALLAX_INTENSITY` (0.3) — 0.1 subtle … 0.5 dramatic
- `CONTROLNET_STRENGTH` (0.8) — how strongly lineart guides composition
- `DEPTHFLOW_DURATION` / `DEPTHFLOW_FPS` — loop length and smoothness
- `FRAME_DELAY_SECONDS` — increase if MPS runs out of memory
- `EXTRACT_LONG_EDGE` (1024) — downscale frames before stylization

Per-style settings live in `config/profile_*.py`:

- `SD_MODEL` — checkpoint for this look
- `POSITIVE_PROMPT` / `NEGATIVE_PROMPT` — illustration style
- `DENOISE_STRENGTH` — lower keeps more of the photo, higher is more stylized
- `CFG_SCALE`, `STEPS`, `SAMPLER` (e.g. `euler_a`, `dpm_2m_karras`)

## Troubleshooting

- **ComfyUI not reachable** → start it: `cd ~/ComfyUI && python main.py --force-fp16`
- **DepthFlow missing** → `pip install depthflow`
- **FFmpeg missing** → `brew install ffmpeg`
- **`LineArtPreprocessor` node not found** → install `comfyui_controlnet_aux` custom node.
- **MPS out of memory** → raise `FRAME_DELAY_SECONDS`, lower the ComfyUI resolution, or process fewer frames.
