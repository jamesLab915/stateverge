"""Run with PYTHONPATH=src. No media reads other than path existence checks."""
import argparse
import json
from stateverge.media_identity import inventory_report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("database")
    parser.add_argument("--clips-per-video", type=int, required=True)
    parser.add_argument("--target", type=int, default=2)
    args = parser.parse_args()
    report = inventory_report(args.database, args.clips_per_video, args.target)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
