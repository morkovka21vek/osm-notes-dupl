# OSM Notes tools

Static tools for exploring OpenStreetMap notes. The project is published as one GitHub Pages site:

- `/see/` — open notes, text/user/date filters, chart and lazy-loaded JSON data split by country and month.
- `/dupl/` — potential duplicates grouped by country, with direct note links and map locations.

## Build locally

The generators expect the current Planet Notes dump and the country-boundary GeoJSON file in the repository root:

```sh
curl -L https://planet.openstreetmap.org/notes/planet-notes-latest.osn.bz2 \
  | bzip2 -dc > planet-notes-latest.osn
curl -L https://osm-countries-geojson.monicz.dev/osm-countries-0-01.geojson.br \
  | brotli -d > osm-countries.geojson
python -m pip install -r dupl/requirements.txt

# Open-notes site (writes pages/see/)
python see/parser.py --input planet-notes-latest.osn --output pages/see

# Duplicate pipeline (writes notes.bin and then two CSV files)
python dupl/src/parser.py --input planet-notes-latest.osn --output notes.bin
python dupl/src/generator.py --input notes.bin
python dupl/src/by_countries.py --output pages/dupl

# Assemble the complete site
cp index.html pages/index.html
cp dupl/style.css pages/dupl/style.css
cp dupl/dupl.js pages/dupl/dupl.js
```

Serve the `pages/` directory with any static HTTP server. The open-notes interface uses `fetch()`, so opening its HTML directly as `file://` is not supported.

## Duplicate page features

- Note IDs are direct links to OpenStreetMap notes and open in a new tab.
- Each group has a map link for its coordinates.
- `Copy note links` copies all note URLs in the group; `Copy coordinates` copies the location.
- Country and group filters work entirely in the browser.
- Country pages link back to the project, the duplicate index and the open-notes viewer.

## GitHub Pages

`.github/workflows/generator.yml` downloads the Planet Notes dump once, generates the open-notes dataset and duplicate analysis, then publishes both tools under the same Pages artifact. `workflow_dispatch` can reuse the previous parsed-data or duplicate-CSV artifact.

Country boundaries are supplied by [osm-countries-geojson](https://osm-countries-geojson.monicz.dev). Map and note data © [OpenStreetMap](https://www.openstreetmap.org) contributors.
