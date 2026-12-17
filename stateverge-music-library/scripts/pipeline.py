#!/usr/bin/env python3
"""StateVerge Classic Pipeline v3 — 一键导出当前批次"""
import sqlite3, json, os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'music_library.db')
OUT_DIR = os.path.join(os.path.dirname(__file__), '..', 'output')
LOG_DIR = os.path.join(os.path.dirname(__file__), '..', 'logs')
VIDEO_VERSIONS = [("short_mv",4),("extended",10),("one_hour",60)]

def get_conn():
    conn = sqlite3.connect(DB_PATH); conn.row_factory = sqlite3.Row; return conn

def run():
    if not os.path.exists(DB_PATH): print("DB not found. Run: python scripts/init_db.py"); return
    os.makedirs(OUT_DIR,exist_ok=True); os.makedirs(LOG_DIR,exist_ok=True)
    conn = get_conn(); stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    print(f"\n=== StateVerge Pipeline {stamp} ===\n")

    pending = conn.execute("""
        SELECT p.id, s.id as sid, s.title, s.composer, s.style,
               p.version_key, p.prompt_text, p.bpm, p.has_vocals, sc.scene_key as scene
        FROM prompts p JOIN songs s ON s.id=p.song_id
        LEFT JOIN song_scenes ss ON ss.song_id=s.id AND ss.priority=1
        LEFT JOIN scenes sc ON sc.id=ss.scene_id
        WHERE p.status='pending' ORDER BY s.category, s.title, p.version_key
    """).fetchall()
    tasks = [{"prompt_id":r['id'],"song":r['title'],"composer":r['composer'],"version":r['version_key'],
               "prompt":r['prompt_text'],"bpm":r['bpm'],"has_vocals":bool(r['has_vocals']),
               "primary_scene":r['scene'],"exported_at":datetime.now().isoformat()} for r in pending]
    suno_path = os.path.join(OUT_DIR, f"suno_tasks_{stamp}.json")
    with open(suno_path,'w',encoding='utf-8') as f: json.dump(tasks,f,ensure_ascii=False,indent=2)
    print(f"Suno tasks  : {len(tasks):>3}  -> {suno_path}")

    approved = conn.execute("""
        SELECT p.id as pid, s.id as sid, sc.id as scid
        FROM prompts p JOIN songs s ON s.id=p.song_id
        LEFT JOIN song_scenes ss ON ss.song_id=s.id AND ss.priority=1
        LEFT JOIN scenes sc ON sc.id=ss.scene_id
        WHERE p.status='approved' AND NOT EXISTS (SELECT 1 FROM videos v WHERE v.prompt_id=p.id)
    """).fetchall()
    vc = 0
    for r in approved:
        for vtype,dur in VIDEO_VERSIONS:
            conn.execute("INSERT OR IGNORE INTO videos (song_id,prompt_id,scene_id,version_type,duration_min,status) VALUES (?,?,?,?,?,'pending')",
                         (r['sid'],r['pid'],r['scid'],vtype,dur)); vc+=1
    conn.commit(); print(f"Video rows  : {vc:>3}  (from approved prompts)")

    yt_rows = conn.execute("""
        SELECT s.title, s.composer, s.year, s.style, s.mood, s.category,
               ym.title as yt_title, ym.tags, ym.status
        FROM youtube_metadata ym JOIN songs s ON s.title=ym.playlist
        WHERE ym.status IN ('draft','scheduled') ORDER BY s.category, s.title
    """).fetchall()
    records = [{"song":r['title'],"yt_title":r['yt_title'],"composer":r['composer'],"year":r['year'],
                "style":r['style'],"mood":r['mood'],"category":r['category'],
                "tags":json.loads(r['tags']) if r['tags'] else [],"status":r['status']} for r in yt_rows]
    yt_path = os.path.join(OUT_DIR, f"yt_metadata_{stamp}.json")
    with open(yt_path,'w',encoding='utf-8') as f: json.dump(records,f,ensure_ascii=False,indent=2)
    print(f"YT metadata : {len(records):>3}  -> {yt_path}")

    totals = {k:conn.execute(f"SELECT COUNT(*) FROM {k}").fetchone()[0] for k in ['songs','prompts','videos']}
    pub = conn.execute("SELECT COUNT(*) FROM youtube_metadata WHERE status='published'").fetchone()[0]
    log = {"run_time":datetime.now().isoformat(),"version":"v3",**totals,
           "suno_exported":len(tasks),"yt_records":len(records),"yt_published":pub}
    log_path = os.path.join(LOG_DIR, f"pipeline_{stamp}.json")
    with open(log_path,'w',encoding='utf-8') as f: json.dump(log,f,ensure_ascii=False,indent=2)
    conn.close()
    print(f"\nSongs/Prompts/Videos: {totals['songs']}/{totals['prompts']}/{totals['videos']}  Published:{pub}")
    print(f"Log -> {log_path}\n")

if __name__ == "__main__":
    run()
