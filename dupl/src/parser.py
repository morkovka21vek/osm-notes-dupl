#!/usr/bin/env python3
"""Extract compact records for closed and open OSM note duplicate detection."""

import argparse
import struct
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import wordlist

ROOT = Path(__file__).resolve().parents[2]
RECORD = struct.Struct("<IiiBIBQ")  # Keep in sync with generator.py.
BOT_UIDS = {3199858, 5060057}


def parse_osn(input_path, output_path):
    root = None
    count = 0
    with output_path.open("wb") as output:
        for event, elem in ET.iterparse(input_path, events=("start", "end")):
            if event == "start":
                if root is None:
                    root = elem
                continue
            if elem.tag != "note":
                continue

            try:
                last_closer_uid = 0
                commented = False
                stop_word = False

                for comment in elem.findall("comment"):
                    action = comment.attrib.get("action")
                    if action == "closed":
                        last_closer_uid = int(comment.attrib.get("uid", "0"))
                    elif action == "commented" and comment.attrib.get("uid"):
                        commented = True
                    elif action == "opened":
                        continue

                    text = (comment.text or "").casefold()
                    if any(word.casefold() in text for word in wordlist.DUPLICATE_STOP_WORDS):
                        stop_word = True

                date_value = elem.attrib.get("closed_at") or elem.attrib["created_at"]
                dt = datetime.fromisoformat(date_value.replace("Z", "+00:00"))
                output.write(RECORD.pack(
                    int(elem.attrib["id"]),
                    int(float(elem.attrib["lat"]) * 10_000_000),
                    int(float(elem.attrib["lon"]) * 10_000_000),
                    int(commented),
                    last_closer_uid,
                    int(stop_word),
                    int(dt.timestamp()),
                ))
                count += 1
            except (KeyError, ValueError, OverflowError) as error:
                note_id = elem.attrib.get("id", "unknown")
                print(f"Skipping malformed note {note_id}: {error}")
            finally:
                elem.clear()
                if root is not None:
                    root.clear()

    return count


def main():
    parser = argparse.ArgumentParser(description="Parse an OSM notes dump into a compact binary file.")
    parser.add_argument("--input", type=Path, default=ROOT / "planet-notes-latest.osn")
    parser.add_argument("--output", type=Path, default=ROOT / "notes.bin")
    args = parser.parse_args()
    count = parse_osn(args.input, args.output)
    print(f"Parsed {count} notes into {args.output}")


if __name__ == "__main__":
    main()
