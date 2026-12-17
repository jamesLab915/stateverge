#!/usr/bin/env python3
"""合规授权素材批量抓取管线 (Pexels + Pixabay)。

仅使用标准库, 无需 pip 安装。按关键词批量下载视频素材, 自动:
  - 选最高分辨率的视频文件
  - 归档到 素材卷/licensed_stock/<provider>/<query>/
  - 写同名 .json 边车文件记录授权信息 (作者/来源/许可)
  - 用 done.txt 做幂等去重, 重跑跳过已下载

API key 从环境变量读取 (二选一或都配):
  export PEXELS_API_KEY=xxx      # https://www.pexels.com/api/  免费
  export PIXABAY_API_KEY=xxx     # https://pixabay.com/api/docs/ 免费

用法:
  python3 scripts/fetch_stock_footage.py "nyc night skyline" "manhattan sunset" --per 15
  python3 scripts/fetch_stock_footage.py "ferry hudson" --provider pexels --out /Volumes/SV_TRANSFER/01_VIDEO/licensed_stock

授权说明:
  Pexels / Pixabay 素材可免费商用、无需署名 (建议仍保留来源信息, 脚本已自动记录)。
  详见各站许可页。请勿用于二次售卖素材本身。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Iterator

UA = "StateVerge-StockFetcher/1.0 (+https://www.91nonexistent.example)"
DEFAULT_OUT = "/Volumes/SV_TRANSFER/01_VIDEO/licensed_stock"


def _get_json(url: str, headers: dict[str, str]) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, **headers})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _slug(text: str) -> str:
    s = re.sub(r"[^\w]+", "_", text.strip().lower()).strip("_")
    return s or "query"


# ---------------------------------------------------------------------------
# Providers -> yield normalized dicts: {id, url, author, source_page, width, height}
# ---------------------------------------------------------------------------

def pexels_search(query: str, per_page: int, key: str) -> Iterator[dict[str, Any]]:
    url = "https://api.pexels.com/videos/search?" + urllib.parse.urlencode(
        {"query": query, "per_page": min(per_page, 80), "size": "large"})
    data = _get_json(url, {"Authorization": key})
    for v in data.get("videos", []):
        files = v.get("video_files") or []
        if not files:
            continue
        best = max(files, key=lambda f: (f.get("width") or 0) * (f.get("height") or 0))
        yield {
            "provider": "pexels",
            "id": str(v.get("id")),
            "url": best.get("link"),
            "author": (v.get("user") or {}).get("name", ""),
            "source_page": v.get("url", ""),
            "width": best.get("width"),
            "height": best.get("height"),
            "ext": "mp4",
        }


def pixabay_search(query: str, per_page: int, key: str) -> Iterator[dict[str, Any]]:
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
        {"key": key, "q": query, "per_page": min(max(per_page, 3), 200)})
    data = _get_json(url, {})
    for v in data.get("hits", []):
        streams = v.get("videos") or {}
        best = max(
            (s for s in streams.values() if s.get("url")),
            key=lambda s: (s.get("width") or 0) * (s.get("height") or 0),
            default=None,
        )
        if not best:
            continue
        yield {
            "provider": "pixabay",
            "id": str(v.get("id")),
            "url": best.get("url"),
            "author": v.get("user", ""),
            "source_page": v.get("pageURL", ""),
            "width": best.get("width"),
            "height": best.get("height"),
            "ext": "mp4",
        }


PROVIDERS = {
    "pexels": (pexels_search, "PEXELS_API_KEY"),
    "pixabay": (pixabay_search, "PIXABAY_API_KEY"),
}


# ---------------------------------------------------------------------------
# Download + archive
# ---------------------------------------------------------------------------

def _load_done(archive: Path) -> set[str]:
    if archive.is_file():
        return set(archive.read_text(encoding="utf-8").split())
    return set()


def _mark_done(archive: Path, key: str) -> None:
    with archive.open("a", encoding="utf-8") as f:
        f.write(key + "\n")


def download_one(item: dict[str, Any], dest_dir: Path) -> Path | None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = f"{item['provider']}_{item['id']}_{item.get('width','?')}x{item.get('height','?')}.{item['ext']}"
    out = dest_dir / name
    if out.exists():
        return out
    req = urllib.request.Request(item["url"], headers={"User-Agent": UA})
    tmp = out.with_suffix(out.suffix + ".part")
    with urllib.request.urlopen(req, timeout=60) as resp, tmp.open("wb") as f:
        while chunk := resp.read(1024 * 256):
            f.write(chunk)
    tmp.rename(out)
    # 授权边车
    out.with_suffix(out.suffix + ".json").write_text(
        json.dumps({
            "provider": item["provider"],
            "id": item["id"],
            "author": item["author"],
            "source_page": item["source_page"],
            "download_url": item["url"],
            "license": "Pexels/Pixabay free license (free commercial use)",
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return out


def run(queries: list[str], providers: list[str], per: int, out_root: Path) -> None:
    archive = out_root / "done.txt"
    out_root.mkdir(parents=True, exist_ok=True)
    done = _load_done(archive)
    total_ok = 0

    for provider in providers:
        search_fn, key_env = PROVIDERS[provider]
        key = os.environ.get(key_env, "").strip()
        if not key:
            print(f"[跳过] {provider}: 未设置 {key_env}")
            continue
        for query in queries:
            print(f"\n=== {provider} : '{query}' ===")
            try:
                items = list(search_fn(query, per, key))
            except Exception as exc:
                print(f"  搜索失败: {exc}")
                continue
            print(f"  命中 {len(items)} 条")
            dest = out_root / provider / _slug(query)
            for it in items:
                uniq = f"{it['provider']}:{it['id']}"
                if uniq in done or not it.get("url"):
                    continue
                try:
                    p = download_one(it, dest)
                    if p:
                        size_mb = p.stat().st_size / 1024 / 1024
                        print(f"  ✓ {p.name} ({size_mb:.1f} MB)")
                        _mark_done(archive, uniq)
                        done.add(uniq)
                        total_ok += 1
                except Exception as exc:
                    print(f"  ✗ {it['id']}: {exc}")
                time.sleep(1.0)  # 礼貌限速

    print(f"\n完成: 新下载 {total_ok} 条 -> {out_root}")


def main() -> None:
    ap = argparse.ArgumentParser(description="合规授权素材批量抓取 (Pexels/Pixabay)")
    ap.add_argument("queries", nargs="+", help="一个或多个关键词, 用引号包裹")
    ap.add_argument("--provider", choices=[*PROVIDERS, "all"], default="all")
    ap.add_argument("--per", type=int, default=15, help="每个关键词每个站点取多少条")
    ap.add_argument("--out", default=DEFAULT_OUT, help="归档根目录")
    args = ap.parse_args()

    providers = list(PROVIDERS) if args.provider == "all" else [args.provider]
    run(args.queries, providers, args.per, Path(args.out))


if __name__ == "__main__":
    main()
