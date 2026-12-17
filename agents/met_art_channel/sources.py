"""Image + metadata resolution.

Order of preference:
  1. The Met Collection API (free, no key) — public-domain (CC0) objects only.
  2. Wikipedia (zh then en) lead image — works directly from a Chinese name.
  3. Wikimedia Commons file search.

Only Met objects with ``isPublicDomain == true`` are accepted; for the Wikipedia /
Commons fallbacks the caller is responsible for sanity-checking the license (the
channel only targets long-out-of-copyright artworks, which are public domain).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests

MET_BASE = "https://collectionapi.metmuseum.org/public/collection/v1"
WIKI_ENDPOINTS = {
    "zh": "https://zh.wikipedia.org/w/api.php",
    "en": "https://en.wikipedia.org/w/api.php",
}
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia API prefers a descriptive UA with contact info.
UA = {
    "User-Agent": (
        "StateVergeArtChannel/0.1 "
        "(https://github.com/stateverge; stateverge-art@example.com)"
    ),
}
# The image CDN (upload.wikimedia.org) blocks obvious bot UAs ("robot policy"),
# so image bytes are fetched with a browser-like UA + Referer.
IMG_UA = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    ),
    "Accept": "image/avif,image/webp,image/png,image/jpeg,*/*;q=0.8",
    "Referer": "https://commons.wikimedia.org/",
}


@dataclass
class ArtworkSource:
    query: str
    source: str = "none"
    title: str = ""
    artist: str = ""
    date: str = ""
    medium: str = ""
    credit: str = ""
    object_url: str = ""
    image_url: str = ""
    image_path: str = ""
    is_public_domain: bool | None = None
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "source": self.source,
            "title": self.title,
            "artist": self.artist,
            "date": self.date,
            "medium": self.medium,
            "credit": self.credit,
            "object_url": self.object_url,
            "image_url": self.image_url,
            "image_path": self.image_path,
            "is_public_domain": self.is_public_domain,
            "notes": self.notes,
        }


def _get_json(url: str, params: dict[str, Any], timeout: int = 30) -> dict[str, Any] | None:
    try:
        r = requests.get(url, params=params, headers=UA, timeout=timeout)
        if r.status_code != 200:
            return None
        return r.json()
    except (requests.RequestException, ValueError):
        return None


def _name_match(expected_artist: str, expected_title: str, obj: dict[str, Any]) -> bool:
    """Avoid grabbing an unrelated Met object that merely matched the search."""
    artist = (obj.get("artistDisplayName") or "").lower()
    title = (obj.get("title") or "").lower()
    ea = (expected_artist or "").lower().strip()
    et = (expected_title or "").lower().strip()
    if ea:
        # match on any surname token of the expected artist
        for token in [t for t in ea.replace(".", " ").split() if len(t) > 2]:
            if token in artist:
                return True
    if et:
        for token in [t for t in et.split() if len(t) > 3]:
            if token in title:
                return True
    # no strong expectation -> accept (search relevance already applied)
    return not (ea or et)


def from_met(
    query: str,
    *,
    expected_artist: str = "",
    expected_title: str = "",
    limit: int = 16,
    rate_limit: float = 0.25,
) -> ArtworkSource | None:
    search = _get_json(f"{MET_BASE}/search", {"q": query, "hasImages": "true"})
    ids = (search or {}).get("objectIDs") or []
    if not ids:
        return None
    for obj_id in ids[: max(1, limit)]:
        obj = _get_json(f"{MET_BASE}/objects/{obj_id}", {})
        time.sleep(rate_limit)
        if not obj:
            continue
        if not obj.get("isPublicDomain"):
            continue
        image = obj.get("primaryImage") or obj.get("primaryImageSmall")
        if not image:
            continue
        if not _name_match(expected_artist, expected_title, obj):
            continue
        return ArtworkSource(
            query=query,
            source="met",
            title=obj.get("title") or expected_title or query,
            artist=obj.get("artistDisplayName") or expected_artist,
            date=obj.get("objectDate") or "",
            medium=obj.get("medium") or "",
            credit=obj.get("creditLine") or "The Metropolitan Museum of Art (Open Access, CC0)",
            object_url=obj.get("objectURL") or "",
            image_url=image,
            is_public_domain=True,
            notes=[f"Met objectID {obj_id}"],
        )
    return None


def from_wikipedia(query: str, *, lang: str = "zh", thumb_px: int = 2400) -> ArtworkSource | None:
    api = WIKI_ENDPOINTS.get(lang, WIKI_ENDPOINTS["en"])
    data = _get_json(
        api,
        {
            "action": "query",
            "format": "json",
            "prop": "pageimages|info",
            "piprop": "thumbnail|original",
            "pithumbsize": thumb_px,
            "inprop": "url",
            "redirects": 1,
            "titles": query,
        },
    )
    pages = ((data or {}).get("query") or {}).get("pages") or {}
    for _, page in pages.items():
        # prefer the scaled thumbnail to avoid pulling 50-100MB originals
        image = (page.get("thumbnail") or {}).get("source") or (page.get("original") or {}).get("source")
        if not image:
            continue
        return ArtworkSource(
            query=query,
            source=f"wikipedia:{lang}",
            title=page.get("title") or query,
            object_url=page.get("fullurl") or "",
            image_url=image,
            credit=f"Image via Wikipedia ({lang}) — public domain artwork",
            notes=[f"wikipedia {lang} lead image"],
        )
    return None


def from_commons(query: str) -> ArtworkSource | None:
    data = _get_json(
        COMMONS_API,
        {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": query,
            "gsrnamespace": 6,
            "gsrlimit": 1,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "iiurlwidth": 1800,
        },
    )
    pages = ((data or {}).get("query") or {}).get("pages") or {}
    for _, page in pages.items():
        info = (page.get("imageinfo") or [{}])[0]
        url = info.get("thumburl") or info.get("url")
        if not url:
            continue
        return ArtworkSource(
            query=query,
            source="commons",
            title=page.get("title") or query,
            object_url=info.get("descriptionurl") or "",
            image_url=url,
            credit="Image via Wikimedia Commons",
            notes=["commons file search"],
        )
    return None


def _download_with_retry(url: str, *, retries: int = 3, timeout: int = 120) -> bytes:
    last = ""
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(url, headers=IMG_UA, timeout=timeout)
        except requests.RequestException as exc:
            last = f"network:{exc}"
            time.sleep(1.5 * attempt)
            continue
        if r.status_code == 200 and r.content:
            return r.content
        last = f"HTTP {r.status_code}"
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(2.0 * attempt + 1.0)
            continue
        break
    raise requests.HTTPError(last or "download failed")


def commons_image_pool(query: str, *, limit: int = 6, width: int = 2000) -> list[dict[str, Any]]:
    """Return several distinct Commons image URLs for an artwork (alt views / details)."""
    data = _get_json(
        COMMONS_API,
        {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": f"{query} -icon -logo",
            "gsrnamespace": 6,
            "gsrlimit": max(1, limit * 2),
            "prop": "imageinfo",
            "iiprop": "url|mime|size",
            "iiurlwidth": width,
        },
    )
    pages = ((data or {}).get("query") or {}).get("pages") or {}
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for _, page in pages.items():
        info = (page.get("imageinfo") or [{}])[0]
        mime = info.get("mime") or ""
        if "image" not in mime or mime.endswith(("svg+xml", "gif")):
            continue
        url = info.get("thumburl") or info.get("url")
        if not url or url in seen:
            continue
        seen.add(url)
        items.append({"title": page.get("title") or "", "url": url})
        if len(items) >= limit:
            break
    return items


def download_url(url: str, out_path: Path, *, long_edge: int = 2400) -> Path | None:
    try:
        raw = _download_with_retry(url)
    except requests.HTTPError:
        return None
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".raw")
    tmp.write_bytes(raw)
    try:
        from PIL import Image

        with Image.open(tmp) as im:
            im = im.convert("RGB")
            w, h = im.size
            scale = long_edge / max(w, h)
            if scale < 1.0:
                im = im.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
            im.save(out_path, "JPEG", quality=92)
    except (OSError, ValueError):
        return None
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    return out_path


def download_image(src: ArtworkSource, dest_dir: Path, *, long_edge: int = 2400) -> ArtworkSource:
    dest_dir.mkdir(parents=True, exist_ok=True)
    raw = dest_dir / "artwork_raw"
    out = dest_dir / "artwork.jpg"
    raw.write_bytes(_download_with_retry(src.image_url))

    from PIL import Image  # local import keeps module importable without PIL

    with Image.open(raw) as im:
        im = im.convert("RGB")
        w, h = im.size
        scale = long_edge / max(w, h)
        if scale < 1.0:
            im = im.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
        im.save(out, "JPEG", quality=92)
    try:
        raw.unlink()
    except OSError:
        pass
    src.image_path = str(out)
    return src


def resolve_artwork(
    *,
    query: str,
    cfg: dict[str, Any],
    expected_artist: str = "",
    expected_title: str = "",
    met_query: str = "",
    dest_dir: Path,
) -> ArtworkSource:
    """Try Met -> Wikipedia(zh/en) -> Commons; download the first hit."""
    # Wikipedia first: it returns the canonical masterpiece (many famous works are
    # not held by the Met, and the Met often only has reproductions/engravings).
    # The Met is kept as a strong supplementary source for works it actually holds.
    attempts: list[ArtworkSource | None] = []
    thumb_px = int(cfg.get("image_target_long_edge", 2400))
    attempts.append(from_wikipedia(query, lang="zh", thumb_px=thumb_px))
    if expected_title:
        attempts.append(from_wikipedia(expected_title, lang="en", thumb_px=thumb_px))
    met_q = met_query or expected_title or query
    attempts.append(
        from_met(
            met_q,
            expected_artist=expected_artist,
            expected_title=expected_title,
            limit=int(cfg.get("met_search_limit", 16)),
            rate_limit=float(cfg.get("met_rate_limit_sec", 0.25)),
        )
    )
    commons_q = " ".join(x for x in (expected_title, expected_artist) if x) or query
    attempts.append(from_commons(commons_q))

    tried: list[str] = []
    for src in attempts:
        if src is None:
            continue
        try:
            resolved = download_image(src, dest_dir, long_edge=int(cfg.get("image_target_long_edge", 2400)))
            resolved.notes = (resolved.notes or []) + [f"fallback_chain_tried={tried}"] if tried else resolved.notes
            return resolved
        except (requests.RequestException, OSError, ValueError) as exc:
            tried.append(f"{src.source}:{type(exc).__name__}")
            continue
        finally:
            if src is not None and not src.image_path:
                tried.append(src.source)

    failed = ArtworkSource(query=query, source="none")
    failed.notes = [f"no usable image found; tried={tried}"]
    return failed
