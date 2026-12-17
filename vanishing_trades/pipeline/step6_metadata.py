"""Step 6 —— GPT-4o-mini 生成 YouTube 元数据。

基于脚本生成标题、描述、标签，输出到
processed/<trade>/metadata_<lang>.json，供 step7 上传使用。
"""

from __future__ import annotations

import json
from pathlib import Path

from config import settings
from pipeline.log import get_logger
from pipeline.openai_client import chat_json
from pipeline.step3_script import load_script

log = get_logger("step6_metadata")

_SYSTEM = (
    "You write high-performing, honest YouTube metadata for short historical "
    "documentaries. No clickbait, no all-caps, no emoji spam."
)

_USER_TMPL = """Generate YouTube metadata for a documentary about a vanishing trade.

Language of the video: {lang_name}
Working title: {title}
Narration excerpt:
{excerpt}

Constraints:
- title: <= 90 characters, in {lang_name}, compelling but accurate.
- description: 2-4 short paragraphs in {lang_name}, ending with a one-line credit
  noting footage is from public-domain archives (Internet Archive).
- tags: 10-15 relevant search tags (mix of {lang_name} and English where natural).

Output JSON only:
{{"title": "...", "description": "...", "tags": ["...", "..."]}}"""

_LANG_NAME = {"zh": "Simplified Chinese", "en": "English"}


def _metadata_path(trade: str, lang: str) -> Path:
    d = settings.processed_dir_for(trade)
    d.mkdir(parents=True, exist_ok=True)
    return d / f"metadata_{lang}.json"


def run(trade: str, script_path: str | Path, lang: str, force: bool = False) -> Path:
    out_path = _metadata_path(trade, lang)
    if out_path.exists() and not force:
        log.info("元数据已存在：%s", out_path.name)
        return out_path

    script = load_script(script_path)
    excerpt = " ".join(script["segments"][:6])[:1200]
    user = _USER_TMPL.format(
        lang_name=_LANG_NAME.get(lang, "English"),
        title=script.get("title", trade),
        excerpt=excerpt,
    )

    log.info("用 %s 生成 %s 元数据", settings.metadata_model, lang)
    data = chat_json(settings.metadata_model, _SYSTEM, user, temperature=0.6)

    metadata = {
        "lang": lang,
        "title": (data.get("title") or script.get("title", trade)).strip()[:100],
        "description": (data.get("description") or "").strip(),
        "tags": [t.strip() for t in data.get("tags", []) if t and t.strip()][:15],
        "categoryId": settings.youtube_category_id,
        "privacyStatus": settings.youtube_privacy,
        "defaultLanguage": settings.youtube_default_lang,
    }
    out_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("元数据写入 %s（标题：%s）", out_path.name, metadata["title"])
    return out_path
