#!/usr/bin/env python3
"""
StateVerge Music Library CLI
python library.py stats
python library.py list [--category hymn|folk|classical|jazz] [--status pending|generated|approved]
python library.py add --title "Ave Maria" --composer "Schubert" --year 1825 --category classical --style classical-vocal --mood reverent
python library.py add-prompt --title "Ave Maria" --version version_1_lofi --prompt "..." --bpm 56
python library.py scene --scene night_driving
python library.py export-suno [--status pending] [--out output/batch.json]
python library.py export-yt [--out output/yt.json]
python library.py mark-done --prompt-id 5 --suno-url "https://suno.com/..."
"""
import sqlite3, json, argparse, os, sys
from datetime import datetime

DB_PATH    = os.path.join(os.path.dirname(__file__), '..', 'data', 'music_library.db')
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), '..', 'output')

def get_conn():
    if not os.path.exists(DB_PATH): print("DB not found. Run: python scripts/init_db.py"); sys.exit(1)
    conn = sqlite3.connect(DB_PATH); conn.row_factory = sqlite3.Row; return conn

def cmd_stats(_):
    c = get_conn()
    print(f"\nStateVerge Music Library")
    print(f"  Songs       : {c.execute('SELECT COUNT(*) FROM songs').fetchone()[0]}")
    p = c.execute("SELECT COUNT(*) as t, SUM(status='pending') as p, SUM(status='generated') as g, SUM(status='approved') as a FROM prompts").fetchone()
    print(f"  Prompts     : {p['t']}  (pending={p['p']} | generated={p['g']} | approved={p['a']})")
    print(f"  Videos      : {c.execute('SELECT COUNT(*) FROM videos').fetchone()[0]}")
    yt_pub = c.execute("SELECT COUNT(*) FROM youtube_metadata WHERE status='published'").fetchone()[0]
    print(f"  YT published: {yt_pub}\n")
    c.close()

def cmd_list(args):
    c = get_conn()
    where, params = [], []
    if args.category: where.append("s.category=?"); params.append(args.category)
    if args.status:   where.append("p.status=?");   params.append(args.status)
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    rows = c.execute(f"""
        SELECT s.title, s.composer, s.year, s.category, s.style,
               COUNT(p.id) as n,
               SUM(p.status='pending') as pnd,
               SUM(p.status='generated') as gen,
               SUM(p.status='approved') as apv
        FROM songs s LEFT JOIN prompts p ON p.song_id=s.id {clause}
        GROUP BY s.id ORDER BY s.category, s.year
    """, params).fetchall()
    c.close()
    print(f"\n{'#':<4}{'Title':<32}{'Composer':<20}{'Year':<6}{'Cat':<10}{'N':>4}{'P/G/A':>8}")
    print("-"*88)
    for i,r in enumerate(rows,1):
        pga=f"{r['pnd'] or 0}/{r['gen'] or 0}/{r['apv'] or 0}"
        print(f"{i:<4}{r['title']:<32}{r['composer'] or '':<20}{r['year'] or '':<6}{r['category'] or '':<10}{r['n']:>4}{pga:>8}")
    print()

def cmd_add(args):
    c = get_conn()
    try:
        c.execute("INSERT INTO songs (title,composer,year,category,style,mood,public_domain) VALUES (?,?,?,?,?,?,1)",
                  (args.title,args.composer,args.year,args.category,args.style,args.mood))
        c.commit(); print(f"Added: {args.title}")
    except sqlite3.IntegrityError: print(f"Already exists: {args.title}")
    c.close()

def cmd_add_prompt(args):
    c = get_conn()
    song = c.execute("SELECT id FROM songs WHERE title=?", (args.title,)).fetchone()
    if not song: print(f"Song not found: {args.title}"); c.close(); return
    try:
        c.execute("INSERT INTO prompts (song_id,version_key,prompt_text,bpm,has_vocals) VALUES (?,?,?,?,?)",
                  (song['id'],args.version,args.prompt,args.bpm or 0,args.vocals or 0))
        c.commit(); print(f"Prompt added: {args.title} / {args.version}")
    except sqlite3.IntegrityError: print(f"Already exists: {args.title}/{args.version}")
    c.close()

def cmd_scene(args):
    c = get_conn()
    rows = c.execute("""
        SELECT s.title, s.composer, s.style, s.mood, sc.priority,
               COUNT(p.id) as prompts, SUM(p.status='approved') as ready
        FROM songs s JOIN song_scenes sc ON sc.song_id=s.id
        JOIN scenes scn ON scn.id=sc.scene_id
        LEFT JOIN prompts p ON p.song_id=s.id
        WHERE scn.scene_key=? GROUP BY s.id ORDER BY sc.priority
    """, (args.scene,)).fetchall()
    c.close()
    print(f"\nScene: {args.scene}")
    for r in rows:
        print(f"  {'OK' if r['ready'] else '--'} [{r['priority']}] {r['title']} — {r['style']} / {r['mood']}")
    print()

def cmd_export_suno(args):
    c = get_conn()
    rows = c.execute("""
        SELECT p.id as pid, s.title, s.composer, s.style,
               p.version_key, p.prompt_text, p.bpm, p.has_vocals, sc.scene_key as scene
        FROM prompts p JOIN songs s ON s.id=p.song_id
        LEFT JOIN song_scenes ss ON ss.song_id=s.id AND ss.priority=1
        LEFT JOIN scenes sc ON sc.id=ss.scene_id
        WHERE p.status=? ORDER BY s.category, s.title, p.version_key
    """, (args.status or 'pending',)).fetchall()
    c.close()
    tasks = [{"prompt_id":r['pid'],"song":r['title'],"composer":r['composer'],"version":r['version_key'],
              "prompt":r['prompt_text'],"bpm":r['bpm'],"has_vocals":bool(r['has_vocals']),
              "primary_scene":r['scene'],"exported_at":datetime.now().isoformat()} for r in rows]
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out = args.out or os.path.join(OUTPUT_DIR, f"suno_batch_{datetime.now().strftime('%Y%m%d_%H%M')}.json")
    with open(out,'w',encoding='utf-8') as f: json.dump(tasks,f,ensure_ascii=False,indent=2)
    print(f"Exported {len(tasks)} Suno tasks -> {out}")

def cmd_export_yt(args):
    c = get_conn()
    rows = c.execute("""
        SELECT s.title, s.composer, s.year, s.style, s.mood, s.category,
               ym.title as yt_title, ym.tags, ym.status
        FROM youtube_metadata ym JOIN songs s ON s.title=ym.playlist
        WHERE ym.status IN ('draft','scheduled') ORDER BY s.category, s.title
    """).fetchall()
    c.close()
    records = [{"song":r['title'],"yt_title":r['yt_title'],"composer":r['composer'],"year":r['year'],
                "style":r['style'],"mood":r['mood'],"category":r['category'],
                "tags":json.loads(r['tags']) if r['tags'] else [],"status":r['status']} for r in rows]
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out = args.out or os.path.join(OUTPUT_DIR, f"yt_metadata_{datetime.now().strftime('%Y%m%d_%H%M')}.json")
    with open(out,'w',encoding='utf-8') as f: json.dump(records,f,ensure_ascii=False,indent=2)
    print(f"Exported {len(records)} YT records -> {out}")

def cmd_mark_done(args):
    c = get_conn()
    c.execute("UPDATE prompts SET status='generated', suno_url=?, updated_at=datetime('now') WHERE id=?",
              (args.suno_url, args.prompt_id))
    c.commit(); c.close()
    print(f"Prompt {args.prompt_id} marked generated. URL: {args.suno_url}")

def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd')
    sub.add_parser('stats')
    pl=sub.add_parser('list'); pl.add_argument('--category'); pl.add_argument('--status')
    pa=sub.add_parser('add'); pa.add_argument('--title',required=True); pa.add_argument('--composer',required=True); pa.add_argument('--year',type=int); pa.add_argument('--category',required=True); pa.add_argument('--style',required=True); pa.add_argument('--mood')
    pp=sub.add_parser('add-prompt'); pp.add_argument('--title',required=True); pp.add_argument('--version',required=True); pp.add_argument('--prompt',required=True); pp.add_argument('--bpm',type=int); pp.add_argument('--vocals',type=int,default=0)
    ps=sub.add_parser('scene'); ps.add_argument('--scene',required=True)
    pe=sub.add_parser('export-suno'); pe.add_argument('--status',default='pending'); pe.add_argument('--out')
    py=sub.add_parser('export-yt'); py.add_argument('--out')
    pm=sub.add_parser('mark-done'); pm.add_argument('--prompt-id',type=int,required=True); pm.add_argument('--suno-url',required=True)
    args=p.parse_args()
    {'stats':cmd_stats,'list':cmd_list,'add':cmd_add,'add-prompt':cmd_add_prompt,
     'scene':cmd_scene,'export-suno':cmd_export_suno,'export-yt':cmd_export_yt,'mark-done':cmd_mark_done}.get(args.cmd,lambda _:p.print_help())(args)

if __name__ == "__main__":
    main()
