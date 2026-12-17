"""配置 + 环境变量加载。

除本目录 .env 外，还会回退加载仓库根目录 StateVerge/.env 与 .secrets/openai
里的密钥，这样无需重复复制密钥即可直接运行。
"""
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
REPO_ROOT = PROJECT_ROOT.parent

# 本项目 .env 优先；再回退仓库根 .env（不覆盖已存在的变量）
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(REPO_ROOT / ".env", override=False)


def _read_key_file(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "") or _read_key_file(
    REPO_ROOT / ".secrets" / "openai" / "openai_api_key"
)
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "")

# 脚本生成模型
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")

# 视频参数
VIDEO_FPS = 30
CHARS_PER_MINUTE = 65

LONG_WIDTH, LONG_HEIGHT = 1920, 1080
SHORTS_WIDTH, SHORTS_HEIGHT = 1080, 1920

# ffmpeg（找不到 Homebrew 路径时回退到 PATH 中的 ffmpeg）
def _resolve_bin(homebrew: str, name: str) -> str:
    return homebrew if Path(homebrew).exists() else name


FFMPEG_PATH = _resolve_bin("/opt/homebrew/bin/ffmpeg", "ffmpeg")
FFPROBE_PATH = _resolve_bin("/opt/homebrew/bin/ffprobe", "ffprobe")

# 图片 API（全部免费无需 Key）
ARTIC_API = "https://api.artic.edu/api/v1"
ARTIC_IIIF = "https://www.artic.edu/iiif/2"
ARTIC_IIIF_WIDTH = 1686  # IIIF 输出宽度；/full/full 在新版会被限制，指定宽度更稳
MET_API = "https://collectionapi.metmuseum.org/public/collection/v1"
WIKIMEDIA_API = "https://commons.wikimedia.org/w/api.php"

# 字幕字体（CJK）
FONT_PATH = os.getenv("MINGZUO_FONT", "/Library/Fonts/Arial Unicode.ttf")
TITLE_FONT_PATH = os.getenv("MINGZUO_TITLE_FONT", "/System/Library/Fonts/STHeiti Medium.ttc")

# 音频/视频细节
TTS_FALLBACK_SAY = True          # ElevenLabs 失败时回退 macOS say
SAY_VOICE = os.getenv("MINGZUO_SAY_VOICE", "Tingting")
SAY_RATE = int(os.getenv("MINGZUO_SAY_RATE", "175"))
BGM_VOLUME = 0.08
INTRO_SECONDS = 5
OUTRO_SECONDS = 0  # v2 规格未要求片尾，默认关闭
MIN_IMAGE_WIDTH = 1000

CACHE_DIR = PROJECT_ROOT / "cache"
OUTPUT_DIR = PROJECT_ROOT / "output"

# 最终渲染预设（veryfast 适合批量草稿/审片；要更高质量改 medium）
FINAL_PRESET = os.getenv("MINGZUO_PRESET", "veryfast")
FINAL_CRF = os.getenv("MINGZUO_CRF", "20")

# 频道与发布
CHANNEL_NAME = "名作背后"
CHANNEL_TAGLINE = "每一件名作，都藏着一个你不知道的故事"
YT_CATEGORY_ID = "27"  # Education
DEFAULT_PRIVACY = "unlisted"  # 安全起见默认不公开，审片后手动发布

# YouTube OAuth（复用仓库已有的多频道凭据机制）
YT_CLIENT_SECRETS = REPO_ROOT / ".secrets" / "youtube" / "client_secrets.json"
YT_TOKEN_PATH = REPO_ROOT / "data" / "youtube" / "token_mingzuo.json"
