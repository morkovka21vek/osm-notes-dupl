from pathlib import Path
import json

from shapely.geometry import Point, shape
from shapely.strtree import STRtree

GEOJSON_PATH = Path(__file__).resolve().parents[1] / "osm-countries.geojson"
with GEOJSON_PATH.open("r", encoding="utf-8") as source:
    geojson = json.load(source)

polygons = []
countries = []

for feature in geojson["features"]:
    polygons.append(shape(feature["geometry"]))
    countries.append(feature["properties"]["tags"]["ISO3166-1"])

tree = STRtree(polygons)


def get_countries(lat, lon):
    point = Point(lon, lat)
    result = []
    for idx in tree.query(point):
        polygon = polygons[idx]
        if polygon.contains(point):
            result.append(countries[idx])
    return result or ["other"]
