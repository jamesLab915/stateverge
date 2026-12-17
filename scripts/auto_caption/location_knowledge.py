#!/usr/bin/env python3
"""
location_knowledge.py
逆地理编码 + 知识库匹配 + OpenAI生成文案
"""

import requests
import sqlite3
import time
import os
from pathlib import Path
from openai import OpenAI

# ─── 配置 ───────────────────────────────────────────
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
DB_PATH = Path(__file__).parent / "knowledge.db"
CAPTION_LANGUAGE = "zh"  # zh = 中文, en = 英文
# ────────────────────────────────────────────────────

client = OpenAI(api_key=OPENAI_API_KEY)


# ══════════════════════════════════════════════════
# 1. 数据库初始化
# ══════════════════════════════════════════════════

def init_db():
    """初始化知识库SQLite数据库"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # 地点知识表
    c.execute("""
        CREATE TABLE IF NOT EXISTS locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            name_zh TEXT,
            lat REAL,
            lng REAL,
            radius_meters INTEGER DEFAULT 200,
            category TEXT,
            knowledge_zh TEXT,
            knowledge_en TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 已使用记录（避免同一视频重复触发同一地点）
    c.execute("""
        CREATE TABLE IF NOT EXISTS usage_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            video_path TEXT,
            location_name TEXT,
            triggered_at REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()

    # 预置NYC核心知识点
    seed_nyc_knowledge(conn)
    conn.close()
    print(f"✅ 知识库初始化完成: {DB_PATH}")


def seed_nyc_knowledge(conn):
    """预置NYC地标知识点"""
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM locations")
    if c.fetchone()[0] > 0:
        return

    nyc_locations = [
        {"name": "Brooklyn Bridge", "name_zh": "布鲁克林大桥", "lat": 40.7061, "lng": -73.9969, "radius_meters": 300, "category": "bridge", "knowledge_zh": "建于1883年，耗时14年，造价1500万美元。建造期间27人死亡，包括设计师约翰·罗布林本人。曾是世界最长悬索桥。", "knowledge_en": "Built in 1883, took 14 years and $15M. 27 workers died during construction including designer John Roebling himself."},
        {"name": "Manhattan Bridge", "name_zh": "曼哈顿大桥", "lat": 40.7074, "lng": -73.9903, "radius_meters": 300, "category": "bridge", "knowledge_zh": "1909年开通，比布鲁克林大桥晚26年。每天承载约340列地铁。桥上行驶时你能感受到地铁震动。", "knowledge_en": "Opened 1909, carries about 340 subway trains daily. You can feel the vibration when trains cross."},
        {"name": "Times Square", "name_zh": "时代广场", "lat": 40.7580, "lng": -73.9855, "radius_meters": 400, "category": "landmark", "knowledge_zh": "1904年前叫Longacre Square，马车产业中心。《纽约时报》总部迁入后改名。每年除夕有10万人在此跨年。", "knowledge_en": "Called Longacre Square before 1904, center of carriage industry. Renamed when NYT HQ moved here."},
        {"name": "Canal Street", "name_zh": "坎纳街", "lat": 40.7183, "lng": -74.0018, "radius_meters": 250, "category": "street", "knowledge_zh": "1820年代这里真的是一条运河，用于排放Collect Pond湖水。运河填埋后成为街道，名字保留至今。", "knowledge_en": "This was a real canal in the 1820s, draining Collect Pond. Filled in and became a street, the name remained."},
        {"name": "Williamsburg Bridge", "name_zh": "威廉斯堡大桥", "lat": 40.7135, "lng": -73.9723, "radius_meters": 300, "category": "bridge", "knowledge_zh": "1903年开通，是当时世界最长悬索桥，打破布鲁克林大桥记录。20世纪初数十万犹太移民通过此桥进入布鲁克林。", "knowledge_en": "Opened 1903, briefly the world's longest suspension bridge. Hundreds of thousands of Jewish immigrants crossed here."},
        {"name": "Grand Central Terminal", "name_zh": "中央车站", "lat": 40.7527, "lng": -73.9772, "radius_meters": 300, "category": "landmark", "knowledge_zh": "1913年建成，地下共44个站台，是全球站台最多的火车站。大厅天花板上的星座图是反的——据说是从上帝视角绘制。", "knowledge_en": "Built 1913, has 44 platforms, most of any station worldwide. The ceiling constellation map is reversed."},
        {"name": "High Line", "name_zh": "高线公园", "lat": 40.7480, "lng": -74.0048, "radius_meters": 300, "category": "landmark", "knowledge_zh": "废弃货运铁路改建，2009年开放。改建前差点被拆除，是两位普通居民Joshua David和Robert Hammond的请愿救了它。", "knowledge_en": "Converted from abandoned freight rail, opened 2009. Almost demolished before two local residents petitioned to save it."},
        {"name": "Flatiron Building", "name_zh": "熨斗大厦", "lat": 40.7411, "lng": -73.9897, "radius_meters": 200, "category": "landmark", "knowledge_zh": "1902年建成，楼顶最窄处只有1.8米。因形状奇特，当年纽约人打赌它撑不过一年冬天大风。已矗立120年。", "knowledge_en": "Built 1902, the tip is only 1.8m wide. New Yorkers bet it wouldn't survive its first winter. Still standing 120 years later."},
        {"name": "Queensboro Bridge", "name_zh": "皇后区大桥", "lat": 40.7575, "lng": -73.9541, "radius_meters": 350, "category": "bridge", "knowledge_zh": "1909年开通，《了不起的盖茨比》里盖茨比第一次看到曼哈顿的桥。", "knowledge_en": "Opened 1909. In The Great Gatsby, this is the bridge where Gatsby first sees Manhattan."},
        {"name": "Statue of Liberty", "name_zh": "自由女神像", "lat": 40.6892, "lng": -74.0445, "radius_meters": 1000, "category": "landmark", "knowledge_zh": "1886年法国赠送，原本是铜色的，氧化后变绿。火炬内部禁止公众进入，自1916年以来一直关闭。", "knowledge_en": "Gift from France in 1886, originally copper-colored, oxidized to green. The torch has been closed to public since 1916."},
        {"name": "Coney Island", "name_zh": "科尼岛", "lat": 40.5755, "lng": -73.9707, "radius_meters": 600, "category": "neighborhood", "knowledge_zh": "19世纪末曾是全美最大游乐园区，鼎盛期日客流量100万。1903年Luna Park开业时，爱迪生亲自设计灯光秀。", "knowledge_en": "Once the largest amusement district in the US. At its peak drew 1 million visitors daily."},
        {"name": "DUMBO", "name_zh": "DUMBO区", "lat": 40.7033, "lng": -73.9881, "radius_meters": 400, "category": "neighborhood", "knowledge_zh": "名字来自'Down Under the Manhattan Bridge Overpass'。1970年代艺术家因低廉租金聚集，现在同面积租金是全纽约最贵之一。", "knowledge_en": "Name from 'Down Under the Manhattan Bridge Overpass'. Artists moved here for cheap rent in the 70s."},
    ]

    for loc in nyc_locations:
        c.execute("""
            INSERT INTO locations
            (name, name_zh, lat, lng, radius_meters, category, knowledge_zh, knowledge_en)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            loc["name"], loc["name_zh"],
            loc["lat"], loc["lng"],
            loc["radius_meters"], loc["category"],
            loc["knowledge_zh"], loc["knowledge_en"],
        ))

    conn.commit()
    print(f"✅ 预置 {len(nyc_locations)} 个NYC地标知识点")


# ══════════════════════════════════════════════════
# 2. 逆地理编码
# ══════════════════════════════════════════════════

def reverse_geocode(lat: float, lng: float) -> dict:
    """Nominatim免费逆地理编码"""
    url = "https://nominatim.openstreetmap.org/reverse"
    params = {
        "lat": lat,
        "lon": lng,
        "format": "json",
        "zoom": 18,
        "addressdetails": 1,
    }
    headers = {"User-Agent": "StateVerge-DrivingCaption/1.0"}

    try:
        r = requests.get(url, params=params, headers=headers, timeout=10)
        data = r.json()

        address = data.get("address", {})
        return {
            "display_name": data.get("display_name", ""),
            "road": address.get("road", ""),
            "neighbourhood": address.get("neighbourhood", ""),
            "suburb": address.get("suburb", ""),
            "city": address.get("city", "New York"),
            "borough": address.get("borough", ""),
            "postcode": address.get("postcode", ""),
            "raw": address,
        }
    except Exception as e:
        print(f"逆地理编码失败: {e}")
        return {}


def find_nearby_knowledge(lat: float, lng: float) -> dict | None:
    """在知识库中查找附近地标。

    注意：SQLite 不允许在 WHERE 子句里引用 SELECT 的列别名，原实现
    `WHERE dist_sq < ...` 会直接报错。这里改为取出全部地点后在 Python 里
    用 Haversine 近似计算距离并按半径过滤（表很小，性能无忧）。
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM locations")
    rows = [dict(r) for r in c.fetchall()]
    conn.close()

    best = None
    best_dist = None
    for row in rows:
        # 1度纬度 ≈ 111km, 纽约纬度下1度经度 ≈ 85km
        dx = (row["lng"] - lng) * 85000.0
        dy = (row["lat"] - lat) * 111000.0
        dist = (dx * dx + dy * dy) ** 0.5
        if dist <= (row.get("radius_meters") or 200):
            if best_dist is None or dist < best_dist:
                best_dist = dist
                best = row
    return best


# ══════════════════════════════════════════════════
# 3. OpenAI文案生成
# ══════════════════════════════════════════════════

def generate_caption(location_info: dict, geo_info: dict, language: str = "zh") -> str:
    """用OpenAI生成驾驶视频文案"""

    location_name = location_info.get("name_zh") or location_info.get("name", "")
    knowledge = location_info.get(f"knowledge_{language}", "")
    road = geo_info.get("road", "")
    neighbourhood = geo_info.get("neighbourhood", "") or geo_info.get("suburb", "")

    if language == "zh":
        prompt = f"""你是一个NYC驾驶视频的文案写手，风格：冷静、有知识感、不煽情。

地点：{location_name}
周边街道：{road}
区域：{neighbourhood}
背景知识：{knowledge}

请生成一条视频字幕文案，要求：
- 20-35个中文字符
- 以具体事实或数字开头，不用"这里"、"这个"开头
- 不加感叹号，不用形容词堆砌
- 像纪录片旁白，不像广告

只输出文案本身，不要任何解释。"""
    else:
        prompt = f"""You write captions for NYC driving videos. Style: calm, factual, no fluff.

Location: {location_info.get('name', '')}
Road: {road}
Area: {neighbourhood}
Background: {knowledge}

Write one caption:
- 15-25 words
- Start with a specific fact or number
- Documentary tone, not promotional
- No exclamation marks

Output only the caption, nothing else."""

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=100,
            temperature=0.7,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"OpenAI API错误: {e}")
        return knowledge[:40] if knowledge else location_name


def generate_caption_from_geo(geo_info: dict, language: str = "zh") -> str:
    """无知识库匹配时，直接从地理信息生成文案"""
    road = geo_info.get("road", "")
    neighbourhood = geo_info.get("neighbourhood", "") or geo_info.get("suburb", "")
    borough = geo_info.get("borough", "")

    if language == "zh":
        prompt = f"""NYC驾驶视频文案，冷静纪实风格。

当前位置：{borough} {neighbourhood} {road}

生成一条20-30字的驾驶观察文案，关于纽约城市生活或这个区域的特点。
不要编造具体历史数据，只写真实可观察的内容。
只输出文案本身。"""
    else:
        prompt = f"""NYC driving video caption, factual documentary style.

Current location: {road}, {neighbourhood}, {borough}

Write a 12-20 word caption about NYC urban life or this area's character.
Only write observable truths, no fabricated historical data.
Output only the caption."""

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=80,
            temperature=0.8,
        )
        return response.choices[0].message.content.strip()
    except Exception:
        return f"{neighbourhood or borough}, New York"


# ══════════════════════════════════════════════════
# 4. 主入口
# ══════════════════════════════════════════════════

def get_caption_for_location(lat: float, lng: float, language: str = "zh") -> dict:
    """给定GPS坐标，返回文案和地点信息"""
    knowledge = find_nearby_knowledge(lat, lng)

    geo_info = reverse_geocode(lat, lng)
    time.sleep(1)  # Nominatim限速

    if knowledge:
        caption = generate_caption(knowledge, geo_info, language)
        return {
            "caption": caption,
            "location_name": knowledge.get("name_zh") or knowledge.get("name"),
            "source": "knowledge_db",
            "lat": lat,
            "lng": lng,
            "category": knowledge.get("category"),
        }
    else:
        caption = generate_caption_from_geo(geo_info, language)
        location_name = (
            geo_info.get("neighbourhood")
            or geo_info.get("suburb")
            or geo_info.get("borough")
            or "New York"
        )
        return {
            "caption": caption,
            "location_name": location_name,
            "source": "geocode",
            "lat": lat,
            "lng": lng,
            "category": "area",
        }


def add_location_knowledge(name: str, name_zh: str, lat: float, lng: float,
                           knowledge_zh: str, knowledge_en: str,
                           category: str = "landmark", radius: int = 200):
    """向知识库添加新地点"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT INTO locations (name, name_zh, lat, lng, radius_meters, category, knowledge_zh, knowledge_en)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (name, name_zh, lat, lng, radius, category, knowledge_zh, knowledge_en))
    conn.commit()
    conn.close()
    print(f"✅ 已添加: {name_zh or name}")


if __name__ == "__main__":
    init_db()
    print("\n测试布鲁克林大桥附近...")
    result = get_caption_for_location(40.7061, -73.9969, language="zh")
    print(f"地点: {result['location_name']}")
    print(f"文案: {result['caption']}")
    print(f"来源: {result['source']}")
