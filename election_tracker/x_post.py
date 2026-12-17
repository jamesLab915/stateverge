"""Ready-to-post X packages: one 16:9 PNG + draft post text (EN/中文) + sources.json.

Text is filled from the same validated ChartSpec as the image, so every number in the post is
a DB value that also appears on the graphic. No LLM, no free text. Each post must fit X's
280 weighted-character limit (CJK characters count 2) or the command fails.
Publishing stays manual: nothing here talks to the X API.
"""
from __future__ import annotations

import json
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from PIL import Image

from .config import OUTPUT_DIR
from .db import utc_now
from .validate import ValidationError

X_LIMIT = 280
X_IMAGE_SIZE = (1600, 900)

SHORT_SOURCE = {
    "U.S. Senate": "Senate.gov",
    "U.S. Senate Historical Office": "Senate.gov",
    "Office of the Clerk, U.S. House of Representatives": "House Clerk",
    "MIT Election Data and Science Lab, Harvard Dataverse doi:10.7910/DVN/42MVDX": "MIT Election Lab",
    "National Governors Association": "NGA",
    "Ballotpedia (Lucy Burns Institute)": "Ballotpedia",
}
ZH_STATE = {"GA": "佐治亚州", "MI": "密歇根州", "PA": "宾夕法尼亚州", "NC": "北卡罗来纳州", "AZ": "亚利桑那州",
            "WI": "威斯康星州", "NV": "内华达州", "TX": "得克萨斯州", "OH": "俄亥俄州", "FL": "佛罗里达州",
            "ME": "缅因州", "NH": "新罕布什尔州", "IA": "艾奥瓦州", "MN": "明尼苏达州", "US": "全美"}
ZH_LABEL = {"OFFICIAL": "官方数据", "UNOFFICIAL": "非官方计票", "POLLING": "民调", "FORECAST": "预测",
            "HISTORICAL": "历史数据"}


# ---------------------------------------------------------------- X length rules

def x_weight(text: str) -> int:
    """Approximation of twitter-text v3 weighting: Latin/punctuation ranges = 1, everything else
    (CJK, emoji) = 2. URLs are not used in our posts."""
    n = 0
    for ch in text:
        cp = ord(ch)
        light = cp <= 4351 or 8192 <= cp <= 8205 or 8208 <= cp <= 8223 or 8242 <= cp <= 8247
        n += 1 if light else 2
    return n


def compose(required: list[str], optional: list[str], sep: str = "\n") -> str:
    """Join required lines, then add optional lines in priority order while the post still fits."""
    lines = list(required)
    if x_weight(sep.join(lines)) > X_LIMIT:
        raise ValidationError([f"post core is {x_weight(sep.join(lines))} > {X_LIMIT}: {lines}"])
    for opt in optional:
        trial = lines[:-1] + [opt, lines[-1]]          # keep the source/updated footer last
        if x_weight(sep.join(trial)) <= X_LIMIT:
            lines = trial
    return sep.join(lines)


# ---------------------------------------------------------------- shared pieces

def _sources_short(spec) -> str:
    """Primary (official/academic) publishers by name; secondary cross-check sources as '+N'.
    The full list is always in sources.json and in the image footer."""
    primary, secondary = [], []
    for s in spec.sources:
        name = SHORT_SOURCE.get(s["publisher"], s["publisher"])
        bucket = primary if s["source_type"] in ("official_government", "academic") else secondary
        if name not in primary + secondary:
            bucket.append(name)
    return ", ".join(primary or secondary) + (f" +{len(secondary)}" if primary and secondary else "")


def _date(spec) -> datetime:
    return datetime.strptime(spec.updated[:10], "%Y-%m-%d")


def _footer_en(spec) -> str:
    return f"{' · '.join(spec.data_types)} | Source: {_sources_short(spec)} | Updated {_date(spec):%b %-d, %Y}"


def _footer_zh(spec) -> str:
    d = _date(spec)
    labels = "·".join(ZH_LABEL[t] for t in spec.data_types)
    return f"{labels}｜来源：{_sources_short(spec)}｜更新：{d.year}年{d.month}月{d.day}日"


def _surname(name: str) -> str:
    parts = [t for t in (name or "").replace(",", "").split() if t.rstrip(".").upper() not in ("JR", "SR", "II", "III", "IV")]
    return parts[-1] if parts else "—"


def _m(v: float) -> str:
    return "EVEN" if abs(v) < 0.05 else f"{'D' if v > 0 else 'R'}+{abs(v):.1f}"


# ---------------------------------------------------------------- post texts

def text_national(spec) -> tuple[str, str]:
    p = spec.payload
    s, h, g = p["senate"], p["house"]["composition"], p["governors"]
    up = s["up_by_party"]
    i_caucus = "/".join(s["i_caucus_all"]) or "?"
    gov_known = g["by_party"].get("UNKNOWN", 0) == 0
    gov_en = (f"{g['n_races']} governor races ({g['by_party'].get('D', 0)} D-held, {g['by_party'].get('R', 0)} R-held)"
              if gov_known else f"{g['n_races']} governor races on the ballot")
    gov_zh = (f"州长：{g['n_races']}场（民主党现任{g['by_party'].get('D', 0)}、共和党现任{g['by_party'].get('R', 0)}）"
              if gov_known else f"州长：{g['n_races']}场选举")
    house_extra = "".join([f", I {h['I']}" if h.get("I") else "", f", {h['VACANT']} vacant" if h.get("VACANT") else ""])
    en = compose(
        [f"{p['cycle']} MIDTERMS — WHO HOLDS WHAT",
         f"Senate: R {s['now'].get('R', 0)}, D {s['now'].get('D', 0)}, I {s['now'].get('I', 0)} (caucus {i_caucus}). "
         f"{s['up']} seats up Nov 3 ({up.get('R', 0)} R-held, {up.get('D', 0)} D-held).",
         f"House: R {h.get('R', 0)}, D {h.get('D', 0)}{house_extra}. All 435 up; 218 for control.",
         _footer_en(spec)],
        [gov_en, "#Midterms2026"])
    house_zh = "".join([f"、独立{h['I']}" if h.get("I") else "", f"、空缺{h['VACANT']}" if h.get("VACANT") else ""])
    zh = compose(
        ["2026美国中期选举：席位现状",
         f"参议院：共和党{s['now'].get('R', 0)}、民主党{s['now'].get('D', 0)}、独立{s['now'].get('I', 0)}"
         f"（与民主党同一党团）。11月3日改选{s['up']}席。",
         f"众议院：共和党{h.get('R', 0)}、民主党{h.get('D', 0)}{house_zh}。435席全部改选，218席过半。",
         _footer_zh(spec)],
        [gov_zh, "#美国中期选举"])
    return en, zh


def text_state(spec, state: str, state_name: str) -> tuple[str, str]:
    p = spec.payload
    en_races, zh_races = [], []
    for c in p["cards"]:
        party = f", {c['party']}" if c["party"] else ""
        if c["office"] == "U.S. SENATE":
            special = " special" if "SPECIAL" in c["kind"] else ""
            en_races.append(f"Senate{special} (inc. {_surname(c['incumbent'])}{party})")
            zh_races.append(f"联邦参议员{'补选' if special else ''}（现任：{_surname(c['incumbent'])}{party}）")
        else:
            en_races.append(f"Governor (inc. {_surname(c['incumbent'])}{party})")
            zh_races.append(f"州长（现任：{_surname(c['incumbent'])}{party}）")
    n_house = len(p["house_seats"])
    en_races.append(f"all {n_house} House seat{'s' if n_house != 1 else ''}")
    zh_races.append(f"全部{n_house}个众议院席位")
    deleg = ", ".join(f"{k} {v}" for k, v in sorted(p["house"].items(), key=lambda kv: -kv[1]))
    deleg_zh = "、".join(f"{k} {v}" for k, v in sorted(p["house"].items(), key=lambda kv: -kv[1]))
    series = p["series"]
    pres_en, pres_zh = [], []
    if series:
        last, prev = series[-1], series[-2] if len(series) > 1 else None
        prev_txt = f" ({prev['year']}: {_m(prev['margin'])})" if prev else ""
        pres_en.append(f"Presidential margin {last['year']}: {_m(last['margin'])}{prev_txt}.")
        pres_zh.append(f"{last['year']}年总统选举差距：{_m(last['margin'])}"
                       + (f"（{prev['year']}年：{_m(prev['margin'])}）" if prev else "") + "。")
    zh_name = ZH_STATE.get(state, state_name)
    en = compose(
        [f"{state_name.upper()} 2026 — WHAT'S ON THE BALLOT",
         "Nov 3: " + "; ".join(en_races) + ".",
         _footer_en(spec)],
        [*pres_en, f"Current House delegation: {deleg}.", f"#Midterms2026 #{state_name.replace(' ', '')}"])
    zh = compose(
        [f"{zh_name}2026年选举看点",
         "11月3日：" + "；".join(zh_races) + "。",
         _footer_zh(spec)],
        [*pres_zh, f"现任众议员：{deleg_zh}。", "#美国中期选举"])
    return en, zh


def text_history(spec, state_name: str, cands: list[dict]) -> tuple[str, str]:
    p = spec.payload
    s = p["series"]
    first, last = s[0], s[-1]
    toward = "D" if p["shift"] > 0 else "R"
    top = [c for c in cands if c["party_simplified"] in ("D", "R")][:2]
    res_en = " vs ".join(f"{(c['candidate'] or '').split(',')[0].title()} ({c['party_simplified']}) {c['votes']:,}"
                         for c in top)
    zh_name = ZH_STATE.get(p["state"], state_name)
    en = compose(
        [f"{state_name.upper()}: {first['year']}–{last['year']} PRESIDENTIAL SHIFT",
         f"Margin went from {_m(first['margin'])} in {first['year']} to {_m(last['margin'])} in {last['year']} — "
         f"a {abs(p['shift']):.1f}-pt shift toward {toward}.",
         _footer_en(spec)],
        [f"{last['year']}: {res_en}.", "Margin = Dem minus Rep, % of all votes.", "#Election2026"])
    zh = compose(
        [f"{zh_name}{first['year']}–{last['year']}总统选举变化",
         f"两党差距从{first['year']}年的{_m(first['margin'])}变为{last['year']}年的{_m(last['margin'])}，"
         f"向{'民主党' if toward == 'D' else '共和党'}移动{abs(p['shift']):.1f}个百分点。",
         _footer_zh(spec)],
        [f"{last['year']}年：{res_en}。", "#美国大选"])
    return en, zh


# ---------------------------------------------------------------- package

def build_package(conn, kind: str, target: str | None = None, out_root: Path | None = None) -> Path:
    from .charts import historical, national, state_battle
    from .charts.queries import presidential_candidates, state_name
    from .validate import run_all

    run_all(conn)                                   # global math checks block everything
    if kind == "national":
        spec, mod = national.build(conn, 2026, allow_unverified=False), national
        en, zh = text_national(spec)
    elif kind == "state":
        st = (target or "").upper()
        spec, mod = state_battle.build(conn, st, 2026, allow_unverified=False), state_battle
        en, zh = text_state(spec, st, state_name(conn, st))
    elif kind == "history":
        st = (target or "US").upper()
        spec, mod = historical.build(conn, st, allow_unverified=False), historical
        last_year = spec.payload["series"][-1]["year"]
        cands = presidential_candidates(conn, last_year, st) if st != "US" else _national_cands(conn, last_year)
        en, zh = text_history(spec, state_name(conn, st), cands)
    else:
        raise ValueError(f"unknown post kind {kind}")
    spec.validate(allow_unverified=False)           # unverified data never reaches a post
    for lang, t in (("en", en), ("zh", zh)):
        if x_weight(t) > X_LIMIT:
            raise ValidationError([f"post_{lang} is {x_weight(t)} weighted chars > {X_LIMIT}"])

    out = (out_root or OUTPUT_DIR / "x_posts") / f"{utc_now()[:10]}_{spec.template[3:]}_{spec.slug}"
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="xpost_"))
    try:
        png = next(p for p in mod.render(spec, "16x9", tmp) if p.suffix == ".png")
        with Image.open(png) as im:
            im.convert("RGB").resize(X_IMAGE_SIZE, Image.LANCZOS).save(out / "image.png", optimize=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    (out / "post_en.txt").write_text(en + "\n", encoding="utf-8")
    (out / "post_zh.txt").write_text(zh + "\n", encoding="utf-8")
    (out / "sources.json").write_text(json.dumps({
        "template": spec.template, "slug": spec.slug, "title": spec.title, "data_types": spec.data_types,
        "data_updated": spec.updated, "generated_at": utc_now(), "publishable": not spec.gate.draft,
        "x_weighted_length": {"en": x_weight(en), "zh": x_weight(zh), "limit": X_LIMIT},
        "image": {"file": "image.png", "size": list(X_IMAGE_SIZE)},
        "sources": [{k: s[k] for k in ("source_id", "publisher", "name", "url", "source_type", "retrieved_at",
                                        "license_note")}
                    for s in spec.sources],
        "notes": "Draft text generated from DB values only. Review, then post manually.",
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def _national_cands(conn, year: int) -> list[dict]:
    rows = conn.execute(
        "SELECT candidate, party_simplified, SUM(votes) votes FROM historical_results WHERE office='president' "
        "AND year=? AND party_simplified IN ('D','R') GROUP BY candidate, party_simplified ORDER BY votes DESC",
        (year,)).fetchall()
    # a nominee's name can be spelled differently across states; keep the top row per party
    seen, out = set(), []
    for r in rows:
        if r["party_simplified"] not in seen:
            seen.add(r["party_simplified"])
            tot = sum(x["votes"] for x in rows if x["party_simplified"] == r["party_simplified"])
            out.append({"candidate": r["candidate"], "party_simplified": r["party_simplified"], "votes": tot})
    return out
