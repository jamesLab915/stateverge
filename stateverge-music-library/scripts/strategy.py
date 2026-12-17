#!/usr/bin/env python3
"""
StateVerge — Strategy Scheduler
将运营策略编码为可执行规则。生成符合 YouTube 2026 政策的上传计划。

Usage:
  python strategy.py plan --days 14                  # Public Domain Classic 扩展库，每天 1 首
  python strategy.py plan --days 30 --per-day 2      # 自定义节奏
  python strategy.py check-spam --per-day 3          # 检查是否触发红线
  python strategy.py phase --subs 50                 # 显示当前阶段建议
  python strategy.py collection-ready                # 检查是否可以开始做合集
"""

import sqlite3, json, argparse, os, sys
from datetime import datetime, timedelta

DB_PATH    = os.path.join(os.path.dirname(__file__), '..', 'data', 'music_library.db')
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), '..', 'output')

# ═══ 策略常量（集中管理，便于调整）═══
STRATEGY = {
    "spam_threshold_per_day": 5,
    "startup_per_day_safe": 1,
    "startup_per_day_max": 2,
    # James/Fiona 原创 MV 走独立管线（非本 DB）— 见 config/stateverge_music_en_publish_schedule.json
    "james_fiona_mv": {
        "channel": "StateVerge Music",
        "artists": ["James-SV", "Fiona-SV"],
        "pipeline_root": "/Volumes/SV_CACHE/stateverge_music_channel_auto",
        "publish_schedule": "config/stateverge_music_en_publish_schedule.json",
        "startup_per_day": 1,
    },
    "music_zh_mv": {
        "channel": "Deep Sleep Sound",
        "pipeline_root": "/Volumes/SV_CACHE/stateverge_music_zh_channel_auto",
        "publish_schedule": "config/stateverge_music_zh_publish_schedule.json",
        "startup_per_day": 1,
        "slot_local_et": "19:00",
    },
    "pd_classic_series": "public_domain_classic",
    "pd_classic_channel": {
        "id": "stateverge_public_domain_classic",
        "title": "StateVerge Public Domain Classic",
        "token": "data/youtube/token_public_domain_classic.json",
        "pipeline_root": "/Volumes/SV_CACHE/stateverge_public_domain_classic_channel_auto",
        "publish_schedule": "config/stateverge_public_domain_classic_publish_schedule.json",
        "startup_per_day": 1,
        "slot_local_et": "20:00",
    },
    "phases": {
        "startup":  {"subs_max": 100,   "mode": "singles_only",            "per_day": 1},
        "early":    {"subs_max": 1000,  "mode": "singles_primary",         "per_day": 2},
        "growth":   {"subs_max": 10000, "mode": "mixed",                   "per_day": 2},
        "scaled":   {"subs_max": None,  "mode": "singles_and_collections", "per_day": 3},
    },
    "collection_unlock": {"min_published_singles": 20, "min_data_days": 30},
    "no_repeat_window": 3,
    "title_structures": [
        "{song} | {scene_desc} | {mood} Music",
        "{song} — {style} Cover | {location} {time} | 4K",
        "{song} | Peaceful {location} | 1 Hour {mood}",
        "{song} ({composer}) | {scene_desc} NYC | Relaxing",
    ],
}

SCENE_DESC = {
    "night_driving":       ("Manhattan Night Drive",  "night drive"),
    "skyline_timelapse":   ("NYC Skyline Timelapse",  "sunrise skyline"),
    "ferry_harbor":        ("Staten Island Ferry",    "harbor crossing"),
    "brooklyn_waterfront": ("Brooklyn Waterfront",    "waterfront sunset"),
    "daytime_manhattan":   ("Daytime Manhattan",      "city daytime"),
    "hoboken_hudson":      ("Hoboken Waterfront",     "Hudson River"),
    "governors_island":    ("Governors Island",       "open sky"),
    "rainy_street":        ("Rainy NYC Street",       "rainy night"),
}

def get_conn():
    if not os.path.exists(DB_PATH):
        print("DB not found. Run: python scripts/init_db.py"); sys.exit(1)
    conn = sqlite3.connect(DB_PATH); conn.row_factory = sqlite3.Row
    return conn


def fetch_pending_pool(conn: sqlite3.Connection, series: str | None) -> list[dict]:
    clause = "AND s.series = ?" if series else ""
    params = (series,) if series else ()
    rows = conn.execute(f"""
        SELECT p.id as prompt_id, s.id as song_id, s.title, s.composer,
               s.category, s.style, s.mood, s.series, p.version_key, p.has_vocals, sc.scene_key,
               ym.title as yt_title_pref
        FROM prompts p JOIN songs s ON s.id = p.song_id
        LEFT JOIN song_scenes ss ON ss.song_id = s.id AND ss.priority = 1
        LEFT JOIN scenes sc ON sc.id = ss.scene_id
        LEFT JOIN youtube_metadata ym ON ym.playlist = s.title AND ym.status IN ('draft', 'scheduled')
        WHERE p.status = 'pending' {clause}
        ORDER BY s.category, s.title, p.version_key
    """, params).fetchall()
    pool = [dict(r) for r in rows]
    seen, unique_pool = set(), []
    for item in sorted(pool, key=lambda x: (x["title"], x["has_vocals"])):
        if item["title"] not in seen:
            unique_pool.append(item)
            seen.add(item["title"])
    return unique_pool


def pick_next(
    remaining: list[dict],
    used_cat: list[str],
    used_scene: list[str],
    window: int,
) -> dict | None:
    pick = None
    for c in remaining:
        if c["category"] not in used_cat[-window:] and c["scene_key"] not in used_scene[-window:]:
            return c
    for c in remaining:
        if c["category"] not in used_cat[-window:]:
            return c
    return remaining[0] if remaining else None


def interchange_warnings(schedule: list[dict]) -> list[tuple[int, int]]:
    warnings = []
    for i in range(len(schedule) - 1):
        a, b = schedule[i], schedule[i + 1]
        if a["category"] == b["category"] and a["scene"] == b["scene"]:
            warnings.append((a["slot"], b["slot"]))
    return warnings

def cmd_check_spam(args):
    per_day = args.per_day; threshold = STRATEGY["spam_threshold_per_day"]
    print(f"\n=== Spam 红线检查 ===")
    print(f"  计划节奏     : 每天 {per_day} 个")
    print(f"  YouTube 阈值 : 持续每天 >{threshold} 个会被标记")
    if per_day > threshold:
        print(f"  状态         : DANGER 超过红线，频道级降权风险")
    elif per_day >= STRATEGY["startup_per_day_max"] + 1:
        print(f"  状态         : WARN 偏快 — 起步期建议每天 {STRATEGY['startup_per_day_safe']}-{STRATEGY['startup_per_day_max']} 个")
    else:
        print(f"  状态         : OK 安全")
    print()

def cmd_phase(args):
    subs = args.subs if getattr(args, 'subs', None) is not None else 0
    phase_name = "scaled"
    for name, cfg in STRATEGY["phases"].items():
        if cfg["subs_max"] is None or subs <= cfg["subs_max"]:
            phase_name = name; break
    cfg = STRATEGY["phases"][phase_name]
    print(f"\n=== 当前阶段：{phase_name} ===")
    print(f"  订阅数       : {subs}")
    print(f"  推荐模式     : {cfg['mode']}")
    print(f"  推荐节奏     : 每天 {cfg['per_day']} 个")
    mode_desc = {
        "singles_only":            "纯单曲。收集归因数据，绝不做合集。",
        "singles_primary":         "单曲为主。可少量测试主题合集。",
        "mixed":                   "单曲 + 合集混合。已验证组合做合集承接长尾。",
        "singles_and_collections": "全面铺开。单曲持续 + 多个1小时合集 + 直播流。",
    }
    print(f"  策略说明     : {mode_desc.get(cfg['mode'], '')}\n")

def cmd_collection_ready(args):
    conn = get_conn()
    published = conn.execute("SELECT COUNT(*) FROM youtube_metadata WHERE status='published'").fetchone()[0]
    conn.close()
    req = STRATEGY["collection_unlock"]
    print(f"\n=== 合集解锁检查 ===")
    print(f"  已发布单曲   : {published} / {req['min_published_singles']} 需求")
    if published >= req['min_published_singles']:
        print(f"  状态         : OK 可以开始做合集")
        print(f"  下一步       : 用数据最好的曲目+场景组合做 1 Hour 主题合集")
    else:
        print(f"  状态         : LOCKED 还需 {req['min_published_singles'] - published} 个已发布单曲")
        print(f"  原因         : 合集应建立在验证数据之上，而非盲目拼接")
    print()

def cmd_plan(args):
    conn = get_conn()
    days = args.days
    per_day = args.per_day or STRATEGY["startup_per_day_safe"]
    series = args.series or STRATEGY["pd_classic_series"]
    total_slots = days * per_day

    if per_day > STRATEGY["spam_threshold_per_day"]:
        print(f"REJECTED 每天 {per_day} 个超过 spam 红线 ({STRATEGY['spam_threshold_per_day']})")
        conn.close()
        return

    pool = fetch_pending_pool(conn, series)
    conn.close()
    if not pool:
        print(f"没有 pending prompt（series={series}）。先导入曲目库。")
        return

    schedule, used_cat, used_scene = [], [], []
    window = STRATEGY["no_repeat_window"]
    title_idx = 0
    remaining = pool.copy()
    start_date = datetime.now().date()

    for slot in range(total_slots):
        pick = pick_next(remaining, used_cat, used_scene, window)
        if pick is None:
            break
        remaining.remove(pick)
        used_cat.append(pick["category"])
        used_scene.append(pick["scene_key"])
        day_offset = slot // per_day
        pub_date = start_date + timedelta(days=day_offset)
        structure = STRATEGY["title_structures"][title_idx % len(STRATEGY["title_structures"])]
        title_idx += 1
        scene_label, scene_short = SCENE_DESC.get(
            pick["scene_key"], (pick["scene_key"] or "NYC", "NYC")
        )
        title = structure.format(
            song=pick["title"],
            composer=pick["composer"],
            scene_desc=scene_label,
            location=scene_label,
            style=pick["style"].split("-")[0] if pick["style"] else "lo-fi",
            mood=(pick["mood"] or "relaxing").capitalize(),
            time=scene_short,
        )
        schedule.append({
            "slot": slot + 1,
            "series": series,
            "publish_date": pub_date.isoformat(),
            "day": day_offset + 1,
            "prompt_id": pick["prompt_id"],
            "song": pick["title"],
            "composer": pick["composer"],
            "category": pick["category"],
            "scene": pick["scene_key"],
            "version": pick["version_key"],
            "has_vocals": bool(pick["has_vocals"]),
            "title": title,
            "ai_disclosure_required": True,
            "video_type": "short_mv",
        })

    warnings = interchange_warnings(schedule)
    jf = STRATEGY["james_fiona_mv"]
    mzh = STRATEGY["music_zh_mv"]
    pdc = STRATEGY["pd_classic_channel"]
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    out_path = os.path.join(OUTPUT_DIR, f"upload_plan_{stamp}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({
            "generated_at": datetime.now().isoformat(),
            "strategy_phase": "startup",
            "days": days,
            "per_day": per_day,
            "series": series,
            "youtube_channel": {
                "id": pdc["id"],
                "title": pdc["title"],
                "token": pdc["token"],
                "pipeline_root": pdc["pipeline_root"],
                "publish_schedule": pdc["publish_schedule"],
                "per_day": per_day,
                "slot_local_et": pdc["slot_local_et"],
            },
            "james_fiona_mv": {
                "channel": jf["channel"],
                "per_day": jf["startup_per_day"],
                "pipeline_root": jf["pipeline_root"],
                "publish_schedule": jf["publish_schedule"],
                "slot_local_et": "18:00",
            },
            "music_zh_mv": {
                "channel": mzh["channel"],
                "per_day": mzh["startup_per_day"],
                "pipeline_root": mzh["pipeline_root"],
                "publish_schedule": mzh["publish_schedule"],
                "slot_local_et": mzh["slot_local_et"],
            },
            "channel_total_per_day_note": (
                f"三音乐频道各 1/天：{jf['channel']} @ 18:00 ET + "
                f"{mzh['channel']} @ {mzh['slot_local_et']} ET + "
                f"{pdc['title']} @ {pdc['slot_local_et']} ET "
                f"= 3 MV/天（三个独立频道，各自 spam 计数）"
            ),
            "total_videos": len(schedule),
            "rules_applied": {
                "spam_safe": per_day <= STRATEGY["startup_per_day_max"],
                "no_repeat_window": window,
                "ai_disclosure": "required on every upload",
                "collections": "locked until 20 published singles",
            },
            "interchangeable_warnings": warnings,
            "schedule": schedule,
        }, f, ensure_ascii=False, indent=2)

    print(f"\n=== Public Domain Classic 上传计划 ({days}天 × 每天{per_day}个 = {len(schedule)}个) ===")
    print(f"  频道: {pdc['title']} @ {pdc['slot_local_et']} ET")
    print(f"  {jf['channel']}（EN 原创）: {jf['startup_per_day']}/天 @ 18:00 ET")
    print(f"  {mzh['channel']}（国语原创）: {mzh['startup_per_day']}/天 @ {mzh['slot_local_et']} ET\n")
    print(f"{'Day':<5}{'Date':<12}{'Song':<28}{'Cat':<10}{'Scene':<20}")
    print("-" * 75)
    for s in schedule:
        print(
            f"{s['day']:<5}{s['publish_date']:<12}{s['song'][:26]:<28}"
            f"{s['category']:<10}{s['scene'] or '':<20}"
        )
    print("\n差异化自检：", end="")
    if warnings:
        print(f"WARN {len(warnings)} 处连续视频类别+场景相同（建议手动调整）")
        for a, b in warnings:
            print(f"    slot {a} <-> {b}")
    else:
        print("OK 无连续可互换视频，通过审核员核心测试")
    print("\n  AI 披露提醒  : 每个上传必须勾选 'Altered or synthetic content'")
    print("  合集状态     : 锁定（需先发布20个单曲）")
    print(f"\n计划文件 -> {out_path}\n")

def main():
    p = argparse.ArgumentParser(description="StateVerge Strategy Scheduler")
    sub = p.add_subparsers(dest='cmd')
    pp = sub.add_parser("plan")
    pp.add_argument("--days", type=int, default=14)
    pp.add_argument("--per-day", type=int)
    pp.add_argument(
        "--series",
        default=None,
        help="SQLite songs.series（默认 public_domain_classic）",
    )
    pc = sub.add_parser('check-spam'); pc.add_argument('--per-day', type=int, required=True)
    pf = sub.add_parser('phase'); pf.add_argument('--subs', type=int, default=0)
    sub.add_parser('collection-ready')
    args = p.parse_args()
    {'plan':cmd_plan,'check-spam':cmd_check_spam,'phase':cmd_phase,'collection-ready':cmd_collection_ready}.get(args.cmd, lambda _: p.print_help())(args)

if __name__ == "__main__":
    main()
