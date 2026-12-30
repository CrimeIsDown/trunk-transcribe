"""Build one portable Chicago index from public data. No transcripts used."""

import csv
import gzip
import json
import re
import itertools
from collections import defaultdict
from pathlib import Path

here = Path(__file__).resolve().parent
local = here / "local"


def rows(name):
    with gzip.open(local / (name + ".csv.gz"), "rt", newline="") as src:
        yield from csv.DictReader(src)


def point(lon, lat):
    # Offsets in 1e-5 degrees. One unit is about a metre in Chicago.
    x, y = round((float(lon) + 87) * 100000), round((float(lat) - 41) * 100000)
    if not (-95000 < x < -50000 and 60000 < y < 104000):
        raise ValueError("Out of area")
    return x, y


def name(s):
    return (
        s.strip()
        .upper()
        .replace("DOCTOR MARTIN LUTHER KING JR", "DR MARTIN LUTHER KING JR")
    )


streets = defaultdict(lambda: defaultdict(lambda: [[], []]))
ids = set()
skipped = 0
for r in rows("points"):
    assert r["objectid"] not in ids
    ids.add(r["objectid"])
    # addrnocom agrees with the delivery address on records where add_number differs.
    num = r["addrnocom"]
    try:
        xy = point(r["long"], r["lat"])
        if (
            not num.isdigit()
            or not r["st_name"]
            or r["lst_predir"] not in ("N", "S", "E", "W")
        ):
            raise ValueError()
    except ValueError:
        skipped += 1
        continue
    streets[name(r["st_name"])][r["lst_predir"], r["lst_type"]][0].extend(
        [int(num), *xy]
    )
assert len(ids) - skipped > 500000
print(len(ids), "county rows,", skipped, "excluded")
del ids

nodes = defaultdict(set)
segments = []
for r in rows("streets"):
    n, d, t = name(r["street_nam"]), r["pre_dir"], r["street_typ"]
    if not n or t not in (
        "AVE",
        "ST",
        "PL",
        "DR",
        "RD",
        "BLVD",
        "PKWY",
        "CT",
        "TER",
        "HWY",
        "LN",
        "PLZ",
        "WAY",
        "SQ",
        "ROW",
        "CRES",
        "",
    ):
        continue
    pts = re.findall(r"(-87\.\d+) (4[12]\.\d+)", r["the_geom"])
    if len(pts) < 2:
        continue
    a, b = point(*pts[0]), point(*pts[-1])
    for side, xy in [("f", a), ("t", b)]:
        node, level = r[side + "node_id"], r[side + "_zlev"]
        if node and node != "0" and level:
            nodes[node, level, xy].add((n, t, d))
    segments.extend([*a, *b])
    for side in ("l", "r"):
        start, end = (int(r[side + "_" + part + "_add"] or "0") for part in ("f", "t"))
        if min(start, end) > 0:
            streets[n][d, t][1].extend([start, end, *a, *b])

cross = defaultdict(list)
for (_, _, xy), names in nodes.items():
    for (a, ta, da), (b, tb, db) in itertools.combinations(sorted(names), 2):
        if a != b:
            cross[a + "|" + b].append([ta, tb, *xy, da, db])
print(len(segments) // 4, "street segments,", len(cross), "connected name pairs")
assert len(cross) > 20000 and "DIVISION|STATE" in cross

schools = [
    [r["short_name"], r["address"], *point(r["long"], r["lat"])]
    for r in rows("schools")
]
stations = {}
colors = dict(
    red="RED",
    blue="BLUE",
    g="GREEN",
    brn="BROWN",
    p="PURPLE",
    y="YELLOW",
    pnk="PINK",
    o="ORANGE",
)
for r in rows("stations"):
    lat, lon = re.findall(r"-?\d+\.\d+", r["location"])
    if float(lat) > 42.04:
        continue
    station = stations.setdefault(
        r["map_id"], [r["station_name"].upper(), [], *point(lon, lat)]
    )
    station[1] = sorted(
        set(station[1]) | {v for k, v in colors.items() if r[k] == "true"}
    )

geo = local / "police_districts.geojson"
districts = []
for f in json.loads(geo.read_text())["features"]:
    for poly in f["geometry"]["coordinates"]:
        rings = [[point(*p[:2]) for p in ring] for ring in poly]
        xs, ys = zip(*rings[0])
        districts.append(
            [
                int(f["properties"]["dist_num"]),
                [min(xs), min(ys), max(xs), max(ys)],
                rings,
            ]
        )

stations = [
    s
    for s in stations.values()
    if any(
        lo <= s[2] <= hi and bot <= s[3] <= top
        for _, (lo, bot, hi, top), _ in districts
    )
]
print(len(schools), "schools,", len(stations), "stations")
out = dict(
    streets={
        n: [[d, t, *v] for (d, t), v in parts.items()] for n, parts in streets.items()
    },
    cross=cross,
    segments=segments,
    schools=schools,
    stations=stations,
    districts=districts,
)
tmp = local / "index.tmp"
tmp.write_text(json.dumps(out, separators=(",", ":"), allow_nan=False))
tmp.replace(local / "index.json")
