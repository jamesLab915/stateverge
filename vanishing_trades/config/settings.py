"""VanishingTrades — Global Configuration

通过环境变量读取密钥；流水线模块统一 `from config import settings`。
本文件同时导出模块级常量（与规格文档一致）及 `settings` 对象（向后兼容）。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# ── Paths ────────────────────────────────────────────────────────────────────
ROOT_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv_file() -> None:
    """加载项目根目录 .env（不覆盖已有环境变量）。"""
    path = ROOT_DIR / ".env"
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def _env(name: str, default: str | None = None) -> str | None:
    val = os.environ.get(name, default)
    if val is not None:
        val = val.strip() or None
    return val


_load_dotenv_file()


def _load_storage_map_env() -> None:
    """加载仓库 config/storage_map.env（仅补 SV_* 卷路径）。"""
    smap = ROOT_DIR.parent / "config" / "storage_map.env"
    if not smap.exists():
        return
    for raw_line in smap.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key.startswith("SV_") or key == "STATEVERGE_LEGACY":
            if key not in os.environ and val:
                os.environ[key] = val


_load_storage_map_env()


def _resolve_data_dir() -> Path:
    """大文件数据根目录：优先外置卷，避免占系统盘。

    顺序：
    1. VANISHING_TRADES_DATA_DIR（显式指定）
    2. $SV_CACHE/vanishing_trades/data（StateVerge 生产卷）
    3. $STATEVERGE_LEGACY/vanishing_trades/data
    4. 项目内 data/（仅开发兜底）
    """
    explicit = _env("VANISHING_TRADES_DATA_DIR")
    if explicit:
        return Path(explicit).expanduser().resolve()

    for env_key in ("SV_CACHE", "STATEVERGE_LEGACY"):
        vol = _env(env_key)
        if vol:
            base = Path(vol).expanduser()
            if base.is_dir():
                return (base / "vanishing_trades" / "data").resolve()

    return (ROOT_DIR / "data").resolve()


DATA_DIR = _resolve_data_dir()
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUT_DIR = DATA_DIR / "output"
DELIVERABLES_DIR = DATA_DIR / "deliverables"
ASSET_LIBRARY_DIR = DATA_DIR / "asset_library"
LOGS_DIR = ROOT_DIR / "logs"
DB_PATH = ROOT_DIR / "vanishing_trades.db"


def _env_first(*names: str, default: str | None = None) -> str | None:
    for name in names:
        val = _env(name)
        if val:
            return val
    return default


# ── API Keys (set via environment variables) ─────────────────────────────────
OPENAI_API_KEY = _env("OPENAI_API_KEY", "") or ""
ELEVENLABS_KEY = _env_first("ELEVENLABS_API_KEY", "ELEVENLABS_KEY", default="") or ""
YOUTUBE_CLIENT = _env_first("YOUTUBE_CLIENT_SECRETS", "YOUTUBE_CLIENT", default="") or ""

# ── OpenAI Models ────────────────────────────────────────────────────────────
SCRIPT_MODEL = "gpt-4o"
METADATA_MODEL = "gpt-4o-mini"

# ── Internet Archive Search ──────────────────────────────────────────────────
IA_SEARCH_FIELDS = [
    "identifier",
    "title",
    "description",
    "subject",
    "date",
    "downloads",
    "mediatype",
    "licenseurl",
    "length",
    "runtime",
]
IA_MAX_RESULTS = 20
IA_LICENSE_TERMS = ["publicdomain", "Public Domain"]

# ── Source Quality Filter ─────────────────────────────────────────────────────
MIN_SOURCE_SCORE = 3

# ── Video Processing ─────────────────────────────────────────────────────────
VIDEO_OUTPUT_RES = "1920:1080"
VIDEO_FPS = 24
VIDEO_BITRATE = _env("VIDEO_BITRATE", "4M") or "4M"
REALESRGAN_SCALE = int(_env("REALESRGAN_SCALE", "2") or "2")
REALESRGAN_MODEL = _env("REALESRGAN_MODEL", "realesr-general-x4v3") or "realesr-general-x4v3"
REALESRGAN_BIN = _env("REALESRGAN_BIN", "realesrgan-ncnn-vulkan") or "realesrgan-ncnn-vulkan"

# ── Script Generation ────────────────────────────────────────────────────────
SCRIPT_LANGUAGE = "zh"  # "zh" | "en" | "both"
TARGET_DURATION = 600  # target narration seconds (~10 min)
MIN_QUALITY_DURATION_SEC = int(TARGET_DURATION * 0.4)  # 成片最低时长（质检）
WORDS_PER_MINUTE = 160  # 中文 TTS 朗读速度（字/分钟）
WORDS_PER_MINUTE_EN = 140  # 英文 TTS 朗读速度（词/分钟）

# ── TTS ──────────────────────────────────────────────────────────────────────
TTS_VOICE_ZH = _env("ELEVENLABS_VOICE_ZH", "pNInz6obpgDQGcFmaJgB") or "pNInz6obpgDQGcFmaJgB"
TTS_VOICE_EN = _env("ELEVENLABS_VOICE_EN", "ErXwobaYiN019PkySvjV") or "ErXwobaYiN019PkySvjV"
TTS_MODEL = "eleven_multilingual_v2"

# ── YouTube Upload ───────────────────────────────────────────────────────────
YT_CATEGORY_ID = "27"
YT_PRIVACY = _env("YOUTUBE_PRIVACY", "private") or "private"
YT_DEFAULT_LANG = "zh-Hans"

# ── Publishing Schedule ──────────────────────────────────────────────────────
PUBLISH_HOUR_ET = 20


def _parse_video_res(res: str) -> tuple[int, int]:
    parts = res.split(":")
    if len(parts) == 2:
        return int(parts[0]), int(parts[1])
    return 1920, 1080


_VIDEO_W, _VIDEO_H = _parse_video_res(VIDEO_OUTPUT_RES)


def target_word_count(lang: str = "zh") -> int:
    """模块级函数：按 TARGET_DURATION 与语言 WPM 估算目标字数/词数。

    单一数据源：始终读取本模块常量，避免与 settings 对象不同步。
    """
    wpm = WORDS_PER_MINUTE if lang == "zh" else WORDS_PER_MINUTE_EN
    return int(TARGET_DURATION / 60 * wpm)


@dataclass(frozen=True)
class Settings:
    """向后兼容的属性名映射（pipeline 各 step 使用）。"""

    # paths
    root: Path = ROOT_DIR
    data_dir: Path = DATA_DIR
    raw_dir: Path = RAW_DIR
    processed_dir: Path = PROCESSED_DIR
    output_dir: Path = OUTPUT_DIR
    deliverables_dir: Path = DELIVERABLES_DIR
    asset_library_dir: Path = ASSET_LIBRARY_DIR
    logs_dir: Path = LOGS_DIR
    db_path: Path = DB_PATH
    log_file: Path = LOGS_DIR / "pipeline.log"

    # API
    openai_api_key: str | None = field(default_factory=lambda: OPENAI_API_KEY or None)
    elevenlabs_api_key: str | None = field(default_factory=lambda: ELEVENLABS_KEY or None)
    youtube_client_secrets: str | None = field(default_factory=lambda: YOUTUBE_CLIENT or None)

    # models
    script_model: str = SCRIPT_MODEL
    metadata_model: str = METADATA_MODEL

    # Internet Archive
    ia_search_fields: tuple[str, ...] = tuple(IA_SEARCH_FIELDS)
    ia_max_results: int = IA_MAX_RESULTS
    ia_license_terms: tuple[str, ...] = tuple(IA_LICENSE_TERMS)
    min_source_score: int = MIN_SOURCE_SCORE

    # TTS
    elevenlabs_model: str = TTS_MODEL
    elevenlabs_voice_zh: str = TTS_VOICE_ZH
    elevenlabs_voice_en: str = TTS_VOICE_EN
    macos_voice_zh: str = "Tingting"
    macos_voice_en: str = "Samantha"

    # video
    video_width: int = _VIDEO_W
    video_height: int = _VIDEO_H
    video_output_res: str = VIDEO_OUTPUT_RES
    video_fps: int = VIDEO_FPS
    video_bitrate: str = VIDEO_BITRATE
    upscale_factor: int = REALESRGAN_SCALE
    realesrgan_model: str = REALESRGAN_MODEL
    realesrgan_bin: str = REALESRGAN_BIN

    # script defaults（镜像模块常量，供属性访问；逻辑以模块函数为准）
    script_language: str = SCRIPT_LANGUAGE
    target_duration: int = TARGET_DURATION
    words_per_minute: int = WORDS_PER_MINUTE
    words_per_minute_en: int = WORDS_PER_MINUTE_EN

    # YouTube
    youtube_privacy: str = YT_PRIVACY
    youtube_category_id: str = YT_CATEGORY_ID
    youtube_default_lang: str = YT_DEFAULT_LANG
    publish_hour_et: int = PUBLISH_HOUR_ET

    def ensure_dirs(self) -> None:
        for d in (
            self.data_dir,
            self.raw_dir,
            self.processed_dir,
            self.output_dir,
            self.deliverables_dir,
            self.asset_library_dir,
            self.logs_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

    def raw_dir_for(self, trade: str) -> Path:
        return self.raw_dir / trade

    def processed_dir_for(self, trade: str) -> Path:
        return self.processed_dir / trade

    def output_path_for(self, trade: str, lang: str) -> Path:
        return self.output_dir / f"{trade}_{lang}.mp4"

    def episode_output_dir_for(self, trade: str, lang: str) -> Path:
        return self.output_dir / trade / lang

    def final_video_path_for(self, trade: str, lang: str) -> Path:
        return self.episode_output_dir_for(trade, lang) / "final.mp4"

    def deliverable_dir_for(self, trade: str, lang: str) -> Path:
        return self.deliverables_dir / trade / lang

    def target_word_count(self, lang: str = "zh") -> int:
        return target_word_count(lang)


settings = Settings()

# 模块级别名：settings 对象字段与常量保持同一引用（frozen 初始化时绑定）
# 修改配置请只改上方模块常量，勿单独改 settings 属性。
