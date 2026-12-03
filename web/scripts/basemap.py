"""Build web/public/maps/biblical-world.json, the base map behind Theo's maps: coastlines, lakes,
rivers and the names of the seas, from Italy to Persia, from Natural Earth (public domain).

    uv run --with shapely python web/scripts/basemap.py DIR

DIR holds Natural Earth's 10m GeoJSON files (github.com/nvkelso/natural-earth-vector, geojson/):
ne_10m_land, ne_10m_lakes, ne_10m_rivers_lake_centerlines and ne_10m_geography_marine_polys.
The map draws itself from this one file, so no outside map service is needed.
"""

import json
import sys
from pathlib import Path

from shapely import set_precision
from shapely.geometry import box, mapping, shape

BOX = box(8, 20, 62, 46)            # Italy to Persia, southern Arabia to the Black Sea
# Modern dams, reservoirs and canals, out of place on a map of the ancient world
MODERN = ("Baraj", "Reservoir", "Buhayrat al-Assad", "Lake Nasser", "Tharthar", "Habbaniyah", "Razazah",
          "Canal", "Channel", "Csatorna")
OUT = Path(__file__).resolve().parents[1] / "public" / "maps" / "biblical-world.json"


def main(src: Path) -> None:
    feats = []
    for name, layer in (("ne_10m_land", "land"), ("ne_10m_lakes", "lake"),
                        ("ne_10m_rivers_lake_centerlines", "river"),
                        ("ne_10m_geography_marine_polys", "sea")):
        for f in json.loads((src / f"{name}.geojson").read_text())["features"]:
            g = shape(f["geometry"])
            if not g.intersects(BOX):
                continue
            props = {"layer": layer}
            if any(m in (f["properties"].get("name") or "") for m in MODERN):
                continue
            if layer == "sea":           # only a label, at a point inside the sea
                g = g.intersection(BOX)
                if g.is_empty or g.area < 0.5:
                    continue
                props["name"] = f["properties"].get("name")
                g = g.representative_point()
            else:
                g = set_precision(g.intersection(BOX).simplify(0.01), 0.001)
                if layer != "land":
                    props["name"] = f["properties"].get("name")
            if not g.is_empty:
                feats.append({"type": "Feature", "properties": props, "geometry": mapping(g)})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")))
    print(f"{OUT}: {len(feats)} features, {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
