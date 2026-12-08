#!/usr/bin/env python3
"""Generate country pages for potential duplicate OSM notes."""

import argparse
import csv
import html
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from geo import get_countries

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = Path(__file__).resolve().parent / "templates"


def parse_note_list(value):
    """Parse the compact `note_id:flags;...` CSV representation."""
    result = []
    for item in (value or "").split(";"):
        item = item.strip()
        if not item:
            continue
        note_id, flags = item.split(":", 1)
        result.append((int(note_id), int(flags)))
    return result


def load_groups(csv_path, include_closed):
    """Read duplicate groups and distribute them by country."""
    result = defaultdict(list)
    with csv_path.open("r", newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        for row in reader:
            try:
                lat = int(row["lat"]) / 10_000_000
                lon = int(row["lon"]) / 10_000_000
                timestamp = int(row["time"])
                opened = parse_note_list(row.get("open_notes", ""))
                closed = parse_note_list(row.get("closed_notes", "")) if include_closed else []
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(f"Invalid row in {csv_path}: {row!r}") from error

            if not opened or (include_closed and not closed):
                continue

            group = {
                "lat": lat,
                "lon": lon,
                "time": timestamp,
                "o": opened,
                "c": closed,
            }
            for country in get_countries(lat, lon):
                result[country].append(group)

    for groups in result.values():
        groups.sort(key=lambda group: group["time"], reverse=True)
    return result


def note_class(flags):
    classes = {
        0: "",
        1: "commented",
        2: "stop_word",
        3: "commented stop_word",
    }
    return classes.get(flags, "")


def render_note_links(notes):
    links = []
    for note_id, flags in notes:
        class_name = note_class(flags)
        class_attr = f' class="{class_name}"' if class_name else ""
        url = f"https://www.openstreetmap.org/note/{note_id}"
        links.append(
            f'<a{class_attr} href="{url}" target="_blank" '
            f'rel="noopener noreferrer" title="Open OSM note {note_id}">#{note_id}</a>'
        )
    return ", ".join(links)


def map_url(group):
    lat = f'{group["lat"]:.7f}'
    lon = f'{group["lon"]:.7f}'
    return f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=18/{lat}/{lon}"


def render_group(group, include_closed):
    lat = f'{group["lat"]:.7f}'
    lon = f'{group["lon"]:.7f}'
    coordinate = f"{lat}, {lon}"
    all_notes = group["c"] + group["o"]
    note_urls = "\n".join(
        f"https://www.openstreetmap.org/note/{note_id}"
        for note_id, _flags in all_notes
    )
    search_text = " ".join(str(note_id) for note_id, _flags in all_notes)
    search_text += f" {coordinate}"
    updated = datetime.fromtimestamp(group["time"], tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    escaped_note_urls = html.escape(note_urls, quote=True).replace("\n", "&#10;")
    escaped_map_url = html.escape(map_url(group), quote=True)

    if include_closed:
        details = f'''\
      <div class="note-column">
        <h2>Closed <span>{len(group["c"])}</span></h2>
        <p class="note-links">{render_note_links(group["c"])}</p>
      </div>
      <div class="note-column">
        <h2>Open <span>{len(group["o"])}</span></h2>
        <p class="note-links">{render_note_links(group["o"])}</p>
      </div>'''
    else:
        details = f'''\
      <div class="note-column note-column-wide">
        <h2>Open notes <span>{len(group["o"])}</span></h2>
        <p class="note-links">{render_note_links(group["o"])}</p>
      </div>'''

    return f'''\
<article class="duplicate-group" data-search="{html.escape(search_text, quote=True)}">
  <div class="group-heading">
    <span class="group-date" title="Latest activity">{updated}</span>
    <span class="group-coordinates">{coordinate}</span>
    <a class="map-link" href="{escaped_map_url}" target="_blank" rel="noopener noreferrer">Open map</a>
  </div>
  <div class="notes-columns">
{details}
  </div>
  <div class="group-actions">
    <button class="secondary copy-button" type="button" data-copy="{escaped_note_urls}">Copy note links</button>
    <button class="secondary copy-button" type="button" data-copy="{html.escape(coordinate, quote=True)}">Copy coordinates</button>
  </div>
</article>'''


def write_country_pages(groups_by_country, template_name, output_dir, include_closed, date_label):
    template = (TEMPLATES / template_name).read_text(encoding="utf-8")
    for country, groups in sorted(groups_by_country.items()):
        content = "\n".join(render_group(group, include_closed) for group in groups)
        page = (
            template.replace("{{COUNTRY}}", html.escape(country))
            .replace("{{UPDATED}}", date_label)
            .replace("{{COUNT}}", str(len(groups)))
            .replace("<!-- GROUPS -->", content)
        )
        country_dir = output_dir / ("closed" if include_closed else "opened") / country
        country_dir.mkdir(parents=True, exist_ok=True)
        (country_dir / "index.html").write_text(page, encoding="utf-8")


def country_links(groups_by_country, section):
    entries = []
    for country, groups in sorted(groups_by_country.items()):
        entries.append(
            f'<a class="country-link" data-country="{html.escape(country, quote=True)}" '
            f'href="./{section}/{html.escape(country, quote=True)}/">'
            f'<strong>{html.escape(country)}</strong><span>{len(groups)} groups</span></a>'
        )
    return "\n".join(entries) or '<p class="empty">No groups found.</p>'


def main():
    parser = argparse.ArgumentParser(description="Generate static country pages for OSM duplicates.")
    parser.add_argument("--closed-csv", type=Path, default=ROOT / "dupl_closed_notes.csv")
    parser.add_argument("--opened-csv", type=Path, default=ROOT / "dupl_opened_notes.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "pages" / "dupl")
    args = parser.parse_args()

    output_dir = args.output.resolve()
    if output_dir.exists():
        import shutil
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    closed = load_groups(args.closed_csv, include_closed=True)
    opened = load_groups(args.opened_csv, include_closed=False)
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    write_country_pages(
        closed, "country_closed.html", output_dir, include_closed=True, date_label=updated
    )
    write_country_pages(
        opened, "country_opened.html", output_dir, include_closed=False, date_label=updated
    )

    main_template = (TEMPLATES / "main.html").read_text(encoding="utf-8")
    main_page = (
        main_template.replace("<!-- COUNTRIES_CLOSED -->", country_links(closed, "closed"))
        .replace("<!-- COUNTRIES_OPENED -->", country_links(opened, "opened"))
        .replace("{{UPDATED}}", updated)
        .replace("{{CLOSED_COUNT}}", str(sum(map(len, closed.values()))))
        .replace("{{OPENED_COUNT}}", str(sum(map(len, opened.values()))))
    )
    (output_dir / "index.html").write_text(main_page, encoding="utf-8")

    print(
        f"Generated {sum(map(len, closed.values()))} closed/open groups and "
        f"{sum(map(len, opened.values()))} open-only groups in {output_dir}"
    )


if __name__ == "__main__":
    main()
