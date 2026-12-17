"""Merge video_analysis.csv results back into asset_library.csv.

Matches by filename (basename of local_path == file column in analysis).
Updates: category, scene_type, notes (summary), usable flag.
"""
import csv
import sys
from pathlib import Path

ASSET_CSV = Path("/Volumes/SV_CACHE/vanishing_trades/data/asset_library/asset_library.csv")
ANALYSIS_CSV = Path("/Volumes/SV_CACHE/vanishing_trades/data/asset_library/video_analysis.csv")
OUT_CSV = ASSET_CSV  # overwrite in-place (backup first)


def main():
    # Load analysis keyed by filename stem
    analysis: dict[str, dict] = {}
    with ANALYSIS_CSV.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            fname = row.get("file", "").strip()
            if fname:
                analysis[fname] = row

    print(f"Loaded {len(analysis)} analysis rows")

    # Read asset library
    with ASSET_CSV.open(encoding="utf-8-sig") as f:
        content = f.read()
    with ASSET_CSV.open(encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        rows = list(reader)

    # Ensure extra columns exist
    for col in ("gpt_summary", "gpt_topics", "gpt_era", "gpt_channel"):
        if col not in fieldnames:
            fieldnames.append(col)

    updated = 0
    for row in rows:
        lp = row.get("local_path", "")
        fname = Path(lp).name if lp else ""
        if not fname:
            continue
        match = analysis.get(fname)
        if not match:
            continue

        channel = match.get("channel_match", "").strip()
        summary = match.get("summary", "").strip()
        topics = match.get("topics", "").strip()
        era = match.get("era", "").strip()
        quality = match.get("quality_score", "").strip()
        error = match.get("error", "").strip()

        if error:
            continue  # skip errored rows

        # Update category based on channel_match
        if channel == "消失的行业":
            row["category"] = "vanishing_trade"
            row["usable"] = "yes"
        elif channel in ("StateVerge NYC", "StateVerge Music ZH", "公共领域古典音乐"):
            row["category"] = channel
        elif channel == "历史案件":
            row["category"] = "historical"
        elif channel == "不适合 / 需人工判断":
            row["category"] = "unfit"
            row["usable"] = "no"

        # Write GPT fields
        row["gpt_summary"] = summary
        row["gpt_topics"] = topics
        row["gpt_era"] = era
        row["gpt_channel"] = channel

        # Use summary as scene_type if empty
        if not row.get("scene_type") and summary:
            row["scene_type"] = summary[:120]

        updated += 1

    # Write back
    ASSET_CSV.write_bytes(b"")  # clear
    with ASSET_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print(f"Updated {updated}/{len(rows)} rows in asset_library.csv")

    # Stats
    cats = {}
    for r in rows:
        c = r.get("category") or "pending"
        cats[c] = cats.get(c, 0) + 1
    for c, n in sorted(cats.items(), key=lambda x: -x[1]):
        print(f"  {n:4d}  {c}")


if __name__ == "__main__":
    main()
