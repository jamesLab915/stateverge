"""Internet Archive 素材质量评分与过滤。

仅接受明确公域（Public Domain / CC0 / PD Mark）的 **movies** 条目。
评分阈值与许可词均从 config.settings 模块级常量读取。
"""

from __future__ import annotations

from config.settings import IA_LICENSE_TERMS, MIN_SOURCE_SCORE

# 公域许可 URL 必须包含以下片段之一（空 license 不接受）
_PUBLIC_DOMAIN_HINTS = (
    "publicdomain",
    "public domain",
    "creativecommons.org/publicdomain",
    "creativecommons.org/licenses/publicdomain",
    "zero/1.0",
    "mark/1.0",
)
MIN_RELEVANCE_HITS = 1  # 标题/描述/主题至少命中几个检索词

# 标题中出现这些词的素材一律拒绝（军事/战争/新闻无关内容）
_TITLE_BLOCKLIST = (
    "alaska", "aleutian", "kiska", "attu",
    "world war", "wwii", "ww2", "combat", "battle",
    "bombing", "invasion", "troops", "infantry", "artillery",
    "newsreel", "news reel",
)


def _item_text_blob(item: dict) -> str:
    parts: list[str] = []
    for key in ("title", "description", "identifier"):
        v = item.get(key)
        if v:
            parts.append(str(v))
    subj = item.get("subject")
    if isinstance(subj, list):
        parts.extend(str(s) for s in subj)
    elif subj:
        parts.append(str(subj))
    return " ".join(parts)


def is_public_domain(item: dict) -> bool:
    """必须为 Internet Archive movies 且 license 明确为公域。"""
    mediatype = (item.get("mediatype") or "").lower()
    if mediatype and mediatype != "movies":
        return False
    lic = (item.get("licenseurl") or "").strip().lower()
    if not lic:
        return False
    hints = [t.lower() for t in IA_LICENSE_TERMS] + list(_PUBLIC_DOMAIN_HINTS)
    return any(h in lic for h in hints)


def is_permissive(item: dict) -> bool:
    """向后兼容别名：等同 is_public_domain。"""
    return is_public_domain(item)


def relevance_score(item: dict, terms: list[str]) -> int:
    """主题相关度：检索词在元数据中的命中数。"""
    if not terms:
        return 0
    blob = _item_text_blob(item).lower()
    hits = 0
    for term in terms:
        t = term.strip().lower()
        if len(t) < 3:
            continue
        if t in blob:
            hits += 1
    return hits


def passes_relevance_gate(item: dict, terms: list[str]) -> bool:
    return relevance_score(item, terms) >= MIN_RELEVANCE_HITS


def score_item(item: dict) -> float:
    """素材质量粗评分。"""
    score = 0.0
    downloads = int(item.get("downloads") or 0)
    if downloads >= 5000:
        score += 2.0
    elif downloads >= 500:
        score += 1.5
    elif downloads >= 50:
        score += 1.0

    if is_public_domain(item):
        score += 2.0

    runtime = item.get("runtime") or item.get("length")
    if runtime:
        try:
            secs = float(runtime)
            if 30 <= secs <= 1800:
                score += 1.0
        except (TypeError, ValueError):
            pass

    if item.get("title"):
        score += 0.5
    return score


def passes_quality_gate(item: dict) -> bool:
    """公域 + 评分是否达到 MIN_SOURCE_SCORE。"""
    if not is_public_domain(item):
        return False
    return score_item(item) >= MIN_SOURCE_SCORE


def passes_fetch_gate(item: dict, terms: list[str]) -> bool:
    """下载门：公域 movies + 主题相关度。

    硬性要求：标题必须包含至少一个检索关键词，且不含黑名单词。
    避免通过描述/subject 蹭分而实际内容完全无关的素材混入。
    """
    if not is_public_domain(item):
        return False

    title = (item.get("title") or "").lower()

    # 标题黑名单：军事/战争/地名无关内容直接拒绝
    if any(b in title for b in _TITLE_BLOCKLIST):
        return False

    # 标题黑名单优先拒绝后，再做相关度判断：
    # 标题命中关键词 → 只需 rel≥1；标题未命中 → 需要 rel≥3（描述/subject 高度相关）
    title_keywords: set[str] = set()
    for t in terms:
        title_keywords.update(w for w in t.lower().split() if len(w) >= 4)
    title_hit = any(kw in title for kw in title_keywords)

    rel = relevance_score(item, terms)
    if title_hit:
        # 标题直接命中，宽松门槛
        return rel >= MIN_RELEVANCE_HITS and score_item(item) >= MIN_SOURCE_SCORE
    else:
        # 标题未命中，要求描述/subject 高度相关（≥3 词命中）才放行
        return rel >= 3
