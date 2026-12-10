"""Build the base map behind Theo's maps, the Bible lands from Spain to the Indus and from the
Black Sea to Sheba, from Natural Earth (public domain):

- web/public/maps/biblical-world.json: coastlines, lakes, rivers and the names of the seas;
- web/public/maps/biblical-relief.webp: the land coloured by elevation and climate, with shaded
  relief (Natural Earth's cross-blended hypsometric tints), reprojected to the map's projection
  (Web Mercator) with the sea painted in the map's sea colour, so it lines up with the coastlines.

    uv run --with shapely --with pillow --with numpy python web/scripts/basemap.py DIR HYP_TIF

DIR holds Natural Earth's 10m GeoJSON files (github.com/nvkelso/natural-earth-vector, geojson/):
ne_10m_land, ne_10m_lakes, ne_10m_rivers_lake_centerlines and ne_10m_geography_marine_polys.
HYP_TIF is HYP_HR_SR_W.tif from naturalearthdata.com (10m raster, "Cross Blended Hypsometric Tints
with Shaded Relief and Water"). The map draws itself from these two files, so no outside map
service is needed. MapView.tsx must use the same BOUNDS and SEA.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import set_precision
from shapely.geometry import box, mapping, shape

WEST, SOUTH, EAST, NORTH = -10, 12, 70, 48   # Spain to the Indus, Sheba to the Black Sea
BOX = box(WEST, SOUTH, EAST, NORTH)
SEA = (185, 211, 226)                        # #b9d3e2, MapView's sea colour
PER_DEGREE = 60                              # the relief's pixels per degree of longitude
# Modern dams, reservoirs and canals, out of place on a map of the ancient world
MODERN = ("Baraj", "Reservoir", "Buhayrat al-Assad", "Lake Nasser", "Tharthar", "Habbaniyah", "Razazah",
          "Canal", "Channel", "Csatorna")
MAPS = Path(__file__).resolve().parents[1] / "public" / "maps"


def vectors(src: Path) -> list:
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
    return feats


def merc(lat: float) -> float:
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def relief(tif: Path, land: list) -> Image.Image:
    """The hypsometric raster (1/60 degree, equirectangular) cropped to BOX and reprojected to Web
    Mercator, with everything outside the land polygons painted SEA."""
    Image.MAX_IMAGE_PIXELS = None
    src = Image.open(tif)
    deg = src.width / 360                      # source pixels per degree
    crop = src.crop((round((WEST + 180) * deg), round((90 - NORTH) * deg),
                     round((EAST + 180) * deg), round((90 - SOUTH) * deg))).convert("RGB")
    a = np.asarray(crop)
    W = (EAST - WEST) * PER_DEGREE
    y0, y1 = merc(NORTH), merc(SOUTH)
    H = round(W * (y0 - y1) / math.radians(EAST - WEST))
    # each output row's latitude, and the source row and column it comes from
    lats = np.degrees(2 * np.arctan(np.exp(np.linspace(y0, y1, H, endpoint=False) + (y1 - y0) / H / 2)) - math.pi / 2)
    rows = np.clip(((NORTH - lats) * deg).astype(int), 0, a.shape[0] - 1)
    cols = np.clip((np.arange(W) + 0.5) / W * a.shape[1], 0, a.shape[1] - 1).astype(int)
    out = Image.fromarray(a[rows][:, cols])
    # the land mask, drawn from the same polygons as the coastlines
    mask = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(mask)
    px = lambda lon, lat: ((lon - WEST) / (EAST - WEST) * W, (y0 - merc(lat)) / (y0 - y1) * H)
    for f in land:
        g = f["geometry"]
        for poly in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
            draw.polygon([px(*p) for p in poly[0]], fill=255)
            for hole in poly[1:]:
                draw.polygon([px(*p) for p in hole], fill=0)
    return Image.composite(out, Image.new("RGB", (W, H), SEA), mask)


def main(src: Path, tif: Path) -> None:
    feats = vectors(src)
    MAPS.mkdir(parents=True, exist_ok=True)
    out = MAPS / "biblical-world.json"
    out.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")))
    print(f"{out}: {len(feats)} features, {out.stat().st_size // 1024} KB")
    img = relief(tif, [f for f in feats if f["properties"]["layer"] == "land"])
    out = MAPS / "biblical-relief.webp"
    img.save(out, "WEBP", quality=78, method=6)
    print(f"{out}: {img.width}x{img.height}, {out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
