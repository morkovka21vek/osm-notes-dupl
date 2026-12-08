# OSM Notes Duplicates

Finds potential duplicate OpenStreetMap notes: notes sharing exactly the same stored coordinates. The generated static pages are grouped by country.

## Page features

- Note IDs link directly to the corresponding OSM note and open in a new tab.
- Every group has an OpenStreetMap map link centred on its coordinates.
- **Copy note links** copies all note URLs in the group; **Copy coordinates** copies the coordinates.
- Country and group filters run locally in the browser; no additional service or API is required.
- Country pages link back to the duplicate index, project home and open-notes viewer.

## Build

Run commands from the repository root. See the root `README.md` for the complete pipeline and GitHub Pages workflow.

```sh
python -m pip install -r dupl/requirements.txt
python dupl/src/parser.py --input planet-notes-latest.osn --output notes.bin
python dupl/src/generator.py --input notes.bin
python dupl/src/by_countries.py --output pages/dupl
```

Country boundaries: [osm-countries-geojson](https://osm-countries-geojson.monicz.dev). Data © [OpenStreetMap](https://www.openstreetmap.org) contributors.
