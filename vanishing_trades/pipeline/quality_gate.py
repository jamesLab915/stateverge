"""Step —— 成片质量门（upload 前质检）。"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from config import settings
from config.settings import MIN_QUALITY_DURATION_SEC
from pipeline import ffmpeg
from pipeline.log import get_logger

log = get_logger("quality_gate")

MIN_FILE_SIZE_MB = 20
MIN_DURATION_SEC = MIN_QUALITY_DURATION_SEC
MIN_WIDTH = 1280
MIN_HEIGHT = 720
MIN_FPS = 23
MAX_FPS = 60
MAX_AV_DURATION_GAP = 3.0
MAX_BLACK_RATIO = 0.35


@dataclass
class CheckResult:
    name: str
    status: str  # pass | warning | fail
    value: Any = None
    message: str = ""


@dataclass
class QualityReport:
    trade: str
    lang: str
    video_path: str
    status: str = "pass"
    checks: list[CheckResult] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "trade": self.trade,
            "lang": self.lang,
            "video_path": self.video_path,
            "status": self.status,
            "checks": [
                {
                    "name": c.name,
                    "status": c.status,
                    "value": c.value,
                    "message": c.message,
                }
                for c in self.checks
            ],
            "summary": self.summary,
        }


class QualityGateError(Exception):
    """质检未通过，阻断 metadata / upload。"""

    def __init__(self, report: QualityReport, message: str) -> None:
        self.report = report
        self.message = message
        super().__init__(message)


def resolve_video_path(trade: str, lang: str, hint: str | Path | None = None) -> Path:
    """定位成片：episode final.mp4 > hint > legacy trade_lang.mp4。"""
    candidates = [
        settings.final_video_path_for(trade, lang),
        Path(hint) if hint else None,
        settings.output_path_for(trade, lang),
    ]
    for p in candidates:
        if p and Path(p).exists():
            return Path(p)
    return settings.final_video_path_for(trade, lang)


def _finalize_status(checks: list[CheckResult]) -> str:
    if any(c.status == "fail" for c in checks):
        return "fail"
    if any(c.status == "warning" for c in checks):
        return "warning"
    return "pass"


def _add_check(report: QualityReport, check: CheckResult) -> None:
    report.checks.append(check)


def run(
    trade: str,
    lang: str,
    video_path: str | Path | None = None,
    script_path: str | Path | None = None,
    *,
    strict: bool = False,
) -> Path:
    """执行质检，写入 quality_report.json，必要时抛出 QualityGateError。"""
    video = resolve_video_path(trade, lang, video_path)
    out_dir = settings.episode_output_dir_for(trade, lang)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / "quality_report.json"

    report = QualityReport(trade=trade, lang=lang, video_path=str(video))

    # 1. 文件存在
    if not video.exists():
        _add_check(
            report,
            CheckResult("file_exists", "fail", False, f"找不到成片：{video}"),
        )
        report.status = "fail"
        report_path.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n")
        raise QualityGateError(report, f"quality_gate failed: 成片不存在 {video}")
    _add_check(report, CheckResult("file_exists", "pass", True, ""))

    media = ffmpeg.probe_media(video)
    report.summary = {
        "duration": media.get("duration"),
        "width": media.get("width"),
        "height": media.get("height"),
        "fps": media.get("fps"),
        "file_size_mb": media.get("file_size_mb"),
        "has_audio": media.get("has_audio"),
        "has_video": media.get("has_video"),
    }

    # 2. 文件大小
    size_mb = float(media.get("file_size_mb") or 0)
    if size_mb < MIN_FILE_SIZE_MB:
        _add_check(
            report,
            CheckResult(
                "file_size_mb",
                "fail",
                size_mb,
                f"文件过小：{size_mb}MB < {MIN_FILE_SIZE_MB}MB",
            ),
        )
    else:
        _add_check(report, CheckResult("file_size_mb", "pass", size_mb, ""))

    # 3. 时长
    duration = float(media.get("duration") or 0)
    if duration < MIN_DURATION_SEC:
        sev = "warning" if duration >= MIN_DURATION_SEC * 0.75 else "fail"
        _add_check(
            report,
            CheckResult(
                "duration_sec",
                sev,
                duration,
                f"时长不足：{duration:.1f}s < {MIN_DURATION_SEC}s",
            ),
        )
    else:
        _add_check(report, CheckResult("duration_sec", "pass", duration, ""))

    # 4. 分辨率
    width = int(media.get("width") or 0)
    height = int(media.get("height") or 0)
    if width < MIN_WIDTH or height < MIN_HEIGHT:
        _add_check(
            report,
            CheckResult(
                "resolution",
                "fail",
                f"{width}x{height}",
                f"分辨率过低：{width}x{height} < {MIN_WIDTH}x{MIN_HEIGHT}",
            ),
        )
    else:
        _add_check(report, CheckResult("resolution", "pass", f"{width}x{height}", ""))

    # 5. FPS
    fps = media.get("fps")
    if fps is None or fps < MIN_FPS or fps > MAX_FPS:
        _add_check(
            report,
            CheckResult(
                "fps",
                "fail",
                fps,
                f"FPS 异常：{fps}（期望 {MIN_FPS}-{MAX_FPS}）",
            ),
        )
    else:
        _add_check(report, CheckResult("fps", "pass", round(fps, 2), ""))

    # 6. 视频流
    if not media.get("has_video"):
        _add_check(report, CheckResult("video_stream", "fail", False, "无视频流"))
    else:
        _add_check(report, CheckResult("video_stream", "pass", True, ""))

    # 7. 音频流
    if not media.get("has_audio"):
        _add_check(report, CheckResult("audio_stream", "fail", False, "无音频流"))
    else:
        _add_check(report, CheckResult("audio_stream", "pass", True, ""))

    # 8. 音视频时长差
    if media.get("has_audio") and media.get("has_video"):
        v_dur = float(media.get("video_duration") or duration)
        a_dur = float(media.get("audio_duration") or duration)
        gap = abs(v_dur - a_dur)
        if gap > MAX_AV_DURATION_GAP:
            _add_check(
                report,
                CheckResult(
                    "av_duration_gap",
                    "fail",
                    gap,
                    f"音视频时长差 {gap:.2f}s > {MAX_AV_DURATION_GAP}s",
                ),
            )
        else:
            _add_check(report, CheckResult("av_duration_gap", "pass", round(gap, 3), ""))

    # 9. 音量 / 静音
    if media.get("has_audio"):
        silence = ffmpeg.detect_silence(video)
        report.summary["mean_volume_db"] = silence.get("mean_volume_db")
        if silence.get("mostly_silent"):
            _add_check(
                report,
                CheckResult(
                    "audio_level",
                    "fail",
                    silence.get("mean_volume_db"),
                    "音频接近静音或平均音量过低",
                ),
            )
        else:
            _add_check(
                report,
                CheckResult("audio_level", "pass", silence.get("mean_volume_db"), ""),
            )

    # 10. 黑帧比例
    if media.get("has_video"):
        black = ffmpeg.detect_black_frames(video)
        report.summary["black_ratio"] = black.get("black_ratio")
        if black.get("high_black_ratio"):
            _add_check(
                report,
                CheckResult(
                    "black_frames",
                    "warning",
                    black.get("black_ratio"),
                    f"黑场比例偏高：{black.get('black_ratio')}",
                ),
            )
        else:
            _add_check(
                report,
                CheckResult("black_frames", "pass", black.get("black_ratio"), ""),
            )

    # 11. 字幕文件（烧录字幕时可能无独立 srt → warning）
    processed = settings.processed_dir_for(trade)
    srt_files = list(processed.glob("**/*.srt"))
    if srt_files:
        _add_check(report, CheckResult("subtitle_file", "pass", str(srt_files[0]), ""))
    else:
        _add_check(
            report,
            CheckResult(
                "subtitle_file",
                "warning",
                None,
                "未找到独立字幕文件（可能已烧录进成片）",
            ),
        )

    # 12. metadata 前置依赖
    script_p = Path(script_path) if script_path else processed / f"script_{lang}.json"
    tts_manifest = processed / f"tts_{lang}" / "manifest.json"
    deps_ok = script_p.exists() and tts_manifest.exists()
    if not deps_ok:
        missing = []
        if not script_p.exists():
            missing.append(str(script_p))
        if not tts_manifest.exists():
            missing.append(str(tts_manifest))
        _add_check(
            report,
            CheckResult(
                "metadata_prerequisites",
                "fail",
                False,
                f"缺少前置文件：{', '.join(missing)}",
            ),
        )
    else:
        _add_check(report, CheckResult("metadata_prerequisites", "pass", True, ""))

    report.status = _finalize_status(report.checks)
    report_path.write_text(
        json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    log.info("质检完成：%s status=%s -> %s", video.name, report.status, report_path)

    if report.status == "fail":
        reasons = [c.message for c in report.checks if c.status == "fail" and c.message]
        raise QualityGateError(report, "quality_gate failed: " + "; ".join(reasons))
    if report.status == "warning" and strict:
        reasons = [c.message for c in report.checks if c.status == "warning" and c.message]
        raise QualityGateError(report, "quality_gate strict warning: " + "; ".join(reasons))

    return report_path
