#!/usr/bin/env python3
"""
extract_gps.py
从iPhone视频提取GPS轨迹，输出时间轴JSON
需要安装 exiftool: brew install exiftool
"""

import subprocess
import json
import sys
from pathlib import Path


def extract_gps_exiftool(video_path: str) -> list[dict]:
    """用exiftool提取iPhone视频GPS数据"""
    cmd = [
        "exiftool",
        "-json",
        "-GPSLatitude",
        "-GPSLongitude",
        "-GPSAltitude",
        "-GPSTimeStamp",
        "-GPSDateStamp",
        "-CreateDate",
        "-Duration",
        video_path,
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"exiftool错误: {result.stderr}")
        return []

    data = json.loads(result.stdout)[0]

    lat = data.get("GPSLatitude")
    lng = data.get("GPSLongitude")

    if not lat or not lng:
        print("警告：视频中未找到GPS数据，请确认拍摄时位置权限已开启")
        return []

    # iPhone视频通常只有起始GPS点，需要用运动传感器推算
    # 这里返回起始点，后续用路段切分逻辑处理
    return [{
        "timestamp": 0.0,
        "lat": parse_gps_coord(lat),
        "lng": parse_gps_coord(lng),
        "altitude": data.get("GPSAltitude", 0),
        "source": "exiftool",
    }]


def extract_gps_ffprobe(video_path: str) -> list[dict]:
    """用ffprobe提取视频流中的GPS轨迹（适用于部分iPhone MOV格式）"""
    cmd = [
        "ffprobe",
        "-v", "quiet",
        "-print_format", "json",
        "-show_streams",
        "-show_format",
        video_path,
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        return []

    data = json.loads(result.stdout)

    # 检查format tags中的位置信息
    tags = data.get("format", {}).get("tags", {})
    location = tags.get("location") or tags.get("com.apple.quicktime.location.ISO6709")

    if not location:
        return []

    # 解析ISO 6709格式: +40.7128-074.0059+010.000/
    gps = parse_iso6709(location)
    if gps:
        return [{"timestamp": 0.0, **gps, "source": "ffprobe"}]

    return []


def parse_iso6709(location_str: str) -> dict:
    """解析 ISO 6709 格式的GPS字符串"""
    import re
    # 格式: +40.7128-074.0059+010/ 或 +40.7128-074.0059/
    pattern = r'([+-]\d+\.?\d*)([+-]\d+\.?\d*)([+-]\d+\.?\d*)?'
    match = re.search(pattern, location_str)
    if match:
        lat = float(match.group(1))
        lng = float(match.group(2))
        alt = float(match.group(3)) if match.group(3) else 0.0
        return {"lat": lat, "lng": lng, "altitude": alt}
    return {}


def parse_gps_coord(coord_str) -> float:
    """处理exiftool返回的GPS坐标（可能是字符串或浮点数）"""
    if isinstance(coord_str, (int, float)):
        return float(coord_str)
    # 处理 "40 deg 42' 46.80\" N" 格式
    import re
    coord_str = str(coord_str)
    parts = re.findall(r'[\d.]+', coord_str)
    if len(parts) >= 3:
        degrees = float(parts[0])
        minutes = float(parts[1])
        seconds = float(parts[2])
        decimal = degrees + minutes / 60 + seconds / 3600
        if 'S' in coord_str or 'W' in coord_str:
            decimal = -decimal
        return decimal
    return float(parts[0]) if parts else 0.0


def get_video_duration(video_path: str) -> float:
    """获取视频时长（秒）"""
    cmd = [
        "ffprobe", "-v", "quiet",
        "-show_entries", "format=duration",
        "-of", "csv=p=0",
        video_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return float(result.stdout.strip())
    except Exception:
        return 0.0


def extract_gps(video_path: str) -> dict:
    """主入口：提取GPS数据，返回结构化结果"""
    print(f"📍 提取GPS数据: {Path(video_path).name}")

    # 先尝试ffprobe（速度快）
    gps_points = extract_gps_ffprobe(video_path)

    # 没有则用exiftool
    if not gps_points:
        gps_points = extract_gps_exiftool(video_path)

    duration = get_video_duration(video_path)

    result = {
        "video": video_path,
        "duration": duration,
        "gps_points": gps_points,
        "has_gps": len(gps_points) > 0,
    }

    if gps_points:
        print(f"✅ GPS提取成功: {gps_points[0]['lat']:.4f}, {gps_points[0]['lng']:.4f}")
    else:
        print("⚠️  未找到GPS数据")

    return result


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python extract_gps.py <视频文件路径>")
        sys.exit(1)

    result = extract_gps(sys.argv[1])
    print(json.dumps(result, indent=2, ensure_ascii=False))
