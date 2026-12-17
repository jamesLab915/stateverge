"""Source adapters: RSS / HTML list / arXiv / GitHub releases → RAW_EVIDENCE."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urljoin

from stateverge_super_agent.intelligence.fetcher import SafeFetcher
from stateverge_super_agent.intelligence.utils import (
    new_id,
    normalize_url,
    sha256_text,
    strip_html,
    truncate,
    utc_now,
)


def _parse_date(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip()
    try:
        if "T" in value or value.endswith("Z"):
            return value.replace("Z", "+00:00")[:25]
        dt = parsedate_to_datetime(value)
        return dt.isoformat()
    except Exception:
        # arXiv style 2024-01-02T12:00:00Z already handled; try YYYY-MM-DD
        m = re.search(r"(\d{4}-\d{2}-\d{2})", value)
        return m.group(1) if m else None


def _base_evidence(source: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
    observed = utc_now()
    raw_text = kwargs.get("raw_text") or kwargs.get("relevant_excerpt") or ""
    row = {
        "evidence_id": new_id("ev"),
        "source_id": source.get("source_id"),
        "source_name": source.get("organization") or source.get("source_id"),
        "source_type": source.get("source_type"),
        "organization": source.get("organization"),
        "region": source.get("region"),
        "url": kwargs.get("url", ""),
        "title": kwargs.get("title", ""),
        "author": kwargs.get("author"),
        "published_at": kwargs.get("published_at"),
        "observed_at": observed,
        "raw_text": "",  # keep registry slim
        "relevant_excerpt": truncate(raw_text, 3500),
        "raw_text_hash": sha256_text(raw_text),
        "claims": [],
        "model_or_product": kwargs.get("model_or_product"),
        "category": kwargs.get("category") or (source.get("categories") or [None])[0],
        "categories": source.get("categories") or [],
        "primary_source": source.get("source_type", "").startswith("OFFICIAL")
        or source.get("source_type") in {"PAPER", "RELEASE_NOTE", "OFFICIAL_REPO", "OFFICIAL_MODEL_CARD"},
        "language": kwargs.get("language", "en"),
        "fetch_status": kwargs.get("fetch_status", "OK"),
        "parse_status": kwargs.get("parse_status", "OK"),
        "confidence": kwargs.get("confidence", 0.5),
        "created_at": observed,
        "lineage_id": kwargs.get("lineage_id") or new_id("lin"),
    }
    return row


class BaseAdapter:
    name = "base"

    def __init__(self, fetcher: SafeFetcher):
        self.fetcher = fetcher

    def fetch(self, source: dict[str, Any]) -> list[dict[str, Any]]:
        raise NotImplementedError


class RssAdapter(BaseAdapter):
    name = "rss"

    def fetch(self, source: dict[str, Any]) -> list[dict[str, Any]]:
        url = source["url"]
        res = self.fetcher.get(url)
        if not res.ok:
            return [
                _base_evidence(
                    source,
                    url=url,
                    title=f"FETCH_FAILED {source['source_id']}",
                    raw_text=res.error,
                    fetch_status="FETCH_FAILED",
                    parse_status="SKIPPED",
                    confidence=0.0,
                )
            ]
        items: list[dict[str, Any]] = []
        try:
            root = ET.fromstring(res.text)
        except ET.ParseError:
            return [
                _base_evidence(
                    source,
                    url=url,
                    title="PARSE_FAILED RSS",
                    raw_text=truncate(strip_html(res.text), 500),
                    fetch_status="OK",
                    parse_status="PARSE_FAILED",
                    confidence=0.0,
                )
            ]

        # RSS 2.0
        channels = root.findall("channel") or root.findall(".//{*}channel")
        entries = []
        if channels:
            entries = channels[0].findall("item") or channels[0].findall("{*}item")
        # Atom
        if not entries:
            entries = root.findall("{http://www.w3.org/2005/Atom}entry") or root.findall(".//{*}entry")

        max_items = int(source.get("max_items") or 5)
        for entry in entries[:max_items]:
            title = (entry.findtext("title") or entry.findtext("{*}title") or "").strip()
            link = ""
            link_el = entry.find("link")
            if link_el is not None:
                link = (link_el.get("href") or (link_el.text or "")).strip()
            if not link:
                link_el = entry.find("{*}link")
                if link_el is not None:
                    link = (link_el.get("href") or (link_el.text or "")).strip()
            pub = (
                entry.findtext("pubDate")
                or entry.findtext("{*}pubDate")
                or entry.findtext("{http://www.w3.org/2005/Atom}published")
                or entry.findtext("{http://www.w3.org/2005/Atom}updated")
                or entry.findtext("{*}published")
                or entry.findtext("{*}updated")
            )
            summary = (
                entry.findtext("description")
                or entry.findtext("{*}description")
                or entry.findtext("{http://www.w3.org/2005/Atom}summary")
                or entry.findtext("{*}summary")
                or entry.findtext("{http://www.w3.org/2005/Atom}content")
                or ""
            )
            items.append(
                _base_evidence(
                    source,
                    url=normalize_url(link or url),
                    title=title or "untitled",
                    published_at=_parse_date(pub),
                    raw_text=strip_html(summary),
                    confidence=0.7,
                )
            )
        return items


class HtmlListAdapter(BaseAdapter):
    name = "html_list"

    def fetch(self, source: dict[str, Any]) -> list[dict[str, Any]]:
        url = source["url"]
        res = self.fetcher.get(url)
        if not res.ok:
            return [
                _base_evidence(
                    source,
                    url=url,
                    title=f"FETCH_FAILED {source['source_id']}",
                    raw_text=res.error,
                    fetch_status="FETCH_FAILED",
                    parse_status="SKIPPED",
                    confidence=0.0,
                )
            ]
        pattern = source.get("link_pattern") or "http"
        hrefs = re.findall(r'href=["\']([^"\']+)["\']', res.text, flags=re.I)
        titles = re.findall(r"<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", res.text, flags=re.I | re.S)
        title_map: dict[str, str] = {}
        for href, inner in titles:
            title_map[urljoin(url, href)] = strip_html(inner)[:200]

        seen: set[str] = set()
        out: list[dict[str, Any]] = []
        max_items = int(source.get("max_items") or 5)
        page_excerpt = truncate(strip_html(res.text), 2500)
        # Always keep a page-level evidence (landing / product status)
        out.append(
            _base_evidence(
                source,
                url=normalize_url(url),
                title=f"{source.get('organization')} page snapshot",
                published_at=None,
                raw_text=page_excerpt,
                confidence=0.45,
                parse_status="PAGE_SNAPSHOT",
            )
        )
        for href in hrefs:
            full = urljoin(url, href)
            if pattern not in full:
                continue
            norm = normalize_url(full)
            if norm in seen or norm.rstrip("/") == normalize_url(url).rstrip("/"):
                continue
            if any(x in norm for x in ("login", "signin", "signup", "privacy", "terms", "cookie")):
                continue
            seen.add(norm)
            out.append(
                _base_evidence(
                    source,
                    url=norm,
                    title=title_map.get(full) or title_map.get(href) or norm.rsplit("/", 1)[-1],
                    published_at=None,
                    raw_text=f"Linked from {url}",
                    confidence=0.4,
                    parse_status="LINK_ONLY",
                )
            )
            if len(out) >= max_items + 1:
                break
        return out


class ArxivAdapter(BaseAdapter):
    name = "arxiv"

    def fetch(self, source: dict[str, Any]) -> list[dict[str, Any]]:
        url = source["url"]
        res = self.fetcher.get(url)
        if not res.ok:
            return [
                _base_evidence(
                    source,
                    url=url,
                    title=f"FETCH_FAILED {source['source_id']}",
                    raw_text=res.error,
                    fetch_status="FETCH_FAILED",
                    parse_status="SKIPPED",
                    confidence=0.0,
                )
            ]
        items: list[dict[str, Any]] = []
        try:
            root = ET.fromstring(res.text)
        except ET.ParseError:
            return [
                _base_evidence(
                    source,
                    url=url,
                    title="PARSE_FAILED arXiv",
                    raw_text="",
                    fetch_status="OK",
                    parse_status="PARSE_FAILED",
                    confidence=0.0,
                )
            ]
        ns = {"a": "http://www.w3.org/2005/Atom"}
        max_items = int(source.get("max_items") or 10)
        for entry in root.findall("a:entry", ns)[:max_items]:
            title = (entry.findtext("a:title", default="", namespaces=ns) or "").strip()
            summary = (entry.findtext("a:summary", default="", namespaces=ns) or "").strip()
            published = entry.findtext("a:published", default="", namespaces=ns)
            link = ""
            for link_el in entry.findall("a:link", ns):
                if link_el.get("type") == "text/html" or link_el.get("rel") == "alternate":
                    link = link_el.get("href") or ""
                    break
            authors = [
                (a.findtext("a:name", default="", namespaces=ns) or "").strip()
                for a in entry.findall("a:author", ns)
            ]
            items.append(
                _base_evidence(
                    source,
                    url=normalize_url(link or url),
                    title=re.sub(r"\s+", " ", title),
                    author=", ".join([a for a in authors if a][:5]) or None,
                    published_at=_parse_date(published),
                    raw_text=summary,
                    confidence=0.75,
                    category="PAPER",
                )
            )
        return items


class GithubReleasesAdapter(BaseAdapter):
    name = "github_releases"

    def fetch(self, source: dict[str, Any]) -> list[dict[str, Any]]:
        url = source["url"]
        res = self.fetcher.get(url)
        if not res.ok:
            return [
                _base_evidence(
                    source,
                    url=url,
                    title=f"FETCH_FAILED {source['source_id']}",
                    raw_text=res.error,
                    fetch_status="FETCH_FAILED",
                    parse_status="SKIPPED",
                    confidence=0.0,
                )
            ]
        try:
            data = json.loads(res.text)
        except json.JSONDecodeError:
            return [
                _base_evidence(
                    source,
                    url=url,
                    title="PARSE_FAILED GitHub JSON",
                    raw_text=truncate(res.text, 300),
                    fetch_status="OK",
                    parse_status="PARSE_FAILED",
                    confidence=0.0,
                )
            ]
        if isinstance(data, dict) and data.get("message"):
            return [
                _base_evidence(
                    source,
                    url=url,
                    title=f"GitHub API: {data.get('message')}",
                    raw_text=str(data.get("message")),
                    fetch_status="FETCH_FAILED",
                    parse_status="SKIPPED",
                    confidence=0.0,
                )
            ]
        items: list[dict[str, Any]] = []
        max_items = int(source.get("max_items") or 5)
        for rel in (data or [])[:max_items]:
            body = rel.get("body") or ""
            items.append(
                _base_evidence(
                    source,
                    url=normalize_url(rel.get("html_url") or url),
                    title=rel.get("name") or rel.get("tag_name") or "release",
                    author=(rel.get("author") or {}).get("login"),
                    published_at=_parse_date(rel.get("published_at") or rel.get("created_at")),
                    raw_text=body,
                    model_or_product=rel.get("tag_name"),
                    confidence=0.8,
                )
            )
        return items


ADAPTERS = {
    "rss": RssAdapter,
    "html_list": HtmlListAdapter,
    "arxiv": ArxivAdapter,
    "github_releases": GithubReleasesAdapter,
}


def run_adapter(fetcher: SafeFetcher, source: dict[str, Any]) -> list[dict[str, Any]]:
    kind = source.get("adapter")
    cls = ADAPTERS.get(kind)
    if not cls:
        return [
            _base_evidence(
                source,
                url=source.get("url", ""),
                title=f"UNKNOWN_ADAPTER {kind}",
                fetch_status="FETCH_FAILED",
                parse_status="SKIPPED",
                confidence=0.0,
            )
        ]
    return cls(fetcher).fetch(source)
