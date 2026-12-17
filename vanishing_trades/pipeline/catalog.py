"""选题库加载、评分与 trade 记录规范化。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config import settings

CATALOG_PATH = settings.root / "data" / "trades" / "trades_catalog.json"
STORIES_CATALOG_PATH = settings.root / "data" / "stories" / "stories_catalog.json"

# catalog 缺失时的兜底（与早期 main.py TRADES 一致）
FALLBACK_TRADES: dict[str, dict[str, Any]] = {
    "elevator_operator": {
        "name_zh": "电梯操作员",
        "name_en": "Elevator Operator",
        "context": (
            "20世纪上半叶，摩天大楼里的电梯需要专人手动操控停层、开关门，"
            "电梯操作员穿着制服、记得每位常客。随着自动电梯和按钮面板在"
            "1950-60年代普及，这个曾遍布城市的职业几乎彻底消失。"
        ),
        "ia_query": "elevator operator OR department store elevator 1940s",
        "archive_queries": [
            "elevator operator",
            "department store elevator 1940s",
        ],
    },
    "telephone_operator": {
        "name_zh": "电话接线员",
        "name_en": "Telephone Operator",
        "context": (
            "在自动交换机出现前，每一通电话都要靠接线员在交换台上手动插拔线缆来接通。"
            "这份工作几乎全由女性承担，她们是城市的声音枢纽。"
            "随着程控交换技术普及，接线员岗位在20世纪后半叶逐渐退场。"
        ),
        "ia_query": "telephone switchboard operator vintage",
        "archive_queries": ["telephone switchboard operator", "vintage telephone operator"],
    },
    "iceman": {
        "name_zh": "送冰人",
        "name_en": "Iceman",
        "context": (
            "在家用电冰箱普及前，城市家庭靠冰箱（icebox）保鲜，送冰人每天背着冰块"
            "挨家挨户配送，用冰钳和帆布肩垫把几十斤的冰块扛上楼。"
            "电冰箱在20世纪30-50年代走进千家万户后，这一行随之消亡。"
        ),
        "ia_query": "iceman ice delivery icebox 1920s",
        "archive_queries": ["ice delivery", "ice man", "ice wagon", "giddyap ice"],
        "keywords": ["冰块送货", "送冰", "ice delivery wagon"],
    },
    "lamplighter": {
        "name_zh": "点灯人",
        "name_en": "Lamplighter",
        "context": (
            "电灯普及前，城市街道靠煤气路灯照明，点灯人每到黄昏就提着长杆挨个点亮路灯，"
            "拂晓再逐一熄灭。电气照明在20世纪初取代煤气灯后，点灯人成为历史。"
        ),
        "ia_query": "lamplighter gas street lamp",
        "archive_queries": ["lamplighter", "gas street lamp"],
    },
    "pinsetter": {
        "name_zh": "保龄球摆瓶童",
        "name_en": "Pinsetter",
        "context": (
            "自动摆瓶机出现前，保龄球馆雇用少年坐在球道尽头，手动把击倒的球瓶重新摆好、"
            "并把球送回。1950年代自动摆瓶机普及后，这份属于青少年的工作迅速消失。"
        ),
        "ia_query": "bowling alley pinsetter pin boy",
        "archive_queries": ["bowling pinsetter", "pin boy bowling"],
    },
}


def compute_priority_score(trade: dict[str, Any]) -> float:
    score = (
        trade["visual_strength"] * 0.25
        + trade["story_strength"] * 0.25
        + trade["nostalgia_score"] * 0.20
        + trade["archive_availability"] * 0.20
        + trade["youtube_potential"] * 0.10
        - trade["difficulty"] * 0.15
    )
    return round(score, 2)


def _entry_to_runtime(entry: dict[str, Any], *, id_key: str = "trade") -> dict[str, Any]:
    queries = list(entry.get("archive_queries") or [])
    key = entry.get(id_key) or entry.get("trade") or entry.get("id") or ""
    ia_query = " OR ".join(queries) if queries else str(key).replace("_", " ")
    return {
        "name_zh": entry.get("title_zh") or entry.get("name_zh", ""),
        "name_en": entry.get("title_en") or entry.get("name_en", ""),
        "context": entry.get("context") or entry.get("notes", ""),
        "ia_query": ia_query,
        "archive_queries": queries,
        "keywords": list(entry.get("keywords") or []),
        "priority_score": entry.get("priority_score", 0),
        "era": entry.get("era", ""),
        "content_mode": entry.get("content_mode", "trade"),
    }


def load_catalog_raw() -> dict[str, Any] | None:
    if not CATALOG_PATH.exists():
        return None
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def load_trades() -> dict[str, dict[str, Any]]:
    """返回 {trade_key: runtime_trade_dict}，优先 catalog，否则 fallback。"""
    raw = load_catalog_raw()
    if not raw:
        return dict(FALLBACK_TRADES)
    trades: dict[str, dict[str, Any]] = {}
    for entry in raw.get("trades", []):
        key = entry.get("trade")
        if not key:
            continue
        runtime = _entry_to_runtime(entry)
        runtime["content_mode"] = "trade"
        trades[key] = runtime
    return trades if trades else dict(FALLBACK_TRADES)


def load_stories_raw() -> dict[str, Any] | None:
    if not STORIES_CATALOG_PATH.exists():
        return None
    return json.loads(STORIES_CATALOG_PATH.read_text(encoding="utf-8"))


def load_stories() -> dict[str, dict[str, Any]]:
    """历史往事选题：{story_id: runtime_dict}，content_mode=history。"""
    raw = load_stories_raw()
    if not raw:
        return {}
    stories: dict[str, dict[str, Any]] = {}
    for entry in raw.get("stories", []):
        key = entry.get("id")
        if not key:
            continue
        runtime = _entry_to_runtime(entry, id_key="id")
        runtime["content_mode"] = "history"
        stories[key] = runtime
    return stories


def load_story_entries_sorted() -> list[dict[str, Any]]:
    raw = load_stories_raw()
    if not raw:
        return []
    entries = list(raw.get("stories", []))
    entries.sort(key=lambda t: float(t.get("priority_score", 0)), reverse=True)
    return entries


def get_story(story_id: str) -> dict[str, Any] | None:
    return load_stories().get(story_id)


def list_story_keys() -> list[str]:
    return sorted(load_stories().keys())


def load_catalog_entries_sorted() -> list[dict[str, Any]]:
    raw = load_catalog_raw()
    if not raw:
        return []
    entries = list(raw.get("trades", []))
    entries.sort(key=lambda t: float(t.get("priority_score", 0)), reverse=True)
    return entries


def get_trade(trade_key: str) -> dict[str, Any] | None:
    return load_trades().get(trade_key)


def list_trade_keys() -> list[str]:
    return sorted(load_trades().keys())
