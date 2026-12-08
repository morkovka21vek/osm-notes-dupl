#!/usr/bin/env python3
"""Find note groups sharing exactly the same stored coordinates."""

import argparse
import csv
import struct
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECORD = struct.Struct("<IiiBIBQ")  # Keep in sync with parser.py.
BOT_UIDS = {3199858, 5060057}


def read_groups(input_path):
    groups = defaultdict(lambda: {"o": [], "c": [], "time": 0})
    with input_path.open("rb") as source:
        while data := source.read(RECORD.size):
            if len(data) != RECORD.size:
                raise ValueError(f"Truncated binary record in {input_path}")
            note_id, lat, lon, commented, uid, stop_word, timestamp = RECORD.unpack(data)
            if uid in BOT_UIDS:
                continue

            flags = int(bool(commented)) + int(bool(stop_word)) * 2
            group = groups[(lat, lon)]
            group["c" if uid else "o"].append((note_id, flags))
            group["time"] = max(timestamp, group["time"])
    return groups


def write_csv(groups, closed_path, opened_path):
    closed_count = 0
    opened_count = 0

    with closed_path.open("w", newline="", encoding="utf-8") as target:
        writer = csv.writer(target)
        writer.writerow(["lat", "lon", "time", "open_notes", "closed_notes"])
        for (lat, lon), group in groups.items():
            if group["o"] and group["c"]:
                writer.writerow([
                    lat, lon, group["time"],
                    ";".join(f"{note_id}:{flags}" for note_id, flags in group["o"]),
                    ";".join(f"{note_id}:{flags}" for note_id, flags in group["c"]),
                ])
                closed_count += 1

    with opened_path.open("w", newline="", encoding="utf-8") as target:
        writer = csv.writer(target)
        writer.writerow(["lat", "lon", "time", "open_notes"])
        for (lat, lon), group in groups.items():
            if len(group["o"]) > 1:
                writer.writerow([
                    lat, lon, group["time"],
                    ";".join(f"{note_id}:{flags}" for note_id, flags in group["o"]),
                ])
                opened_count += 1

    return closed_count, opened_count


def main():
    parser = argparse.ArgumentParser(description="Group notes by exact coordinates.")
    parser.add_argument("--input", type=Path, default=ROOT / "notes.bin")
    parser.add_argument("--closed-output", type=Path, default=ROOT / "dupl_closed_notes.csv")
    parser.add_argument("--opened-output", type=Path, default=ROOT / "dupl_opened_notes.csv")
    args = parser.parse_args()

    groups = read_groups(args.input)
    closed_count, opened_count = write_csv(groups, args.closed_output, args.opened_output)
    print(f"Found {closed_count} mixed groups and {opened_count} open-only groups")


if __name__ == "__main__":
    main()
