"""Index Cook, Lake and DuPage County addresses and Lake County junctions."""

from collections import Counter, defaultdict
import csv
import gzip
import json
import re
from itertools import combinations
from pathlib import Path

here = Path(__file__).resolve().parent
local = here / "local"
cities = {}
counts = Counter()
by_city = defaultdict(lambda: defaultdict(set))


def add(source, city, no, d, name, t, post, lon, lat):
    city = city.title()
    grid = re.fullmatch(r"\d{1,2}[NSEW]\d{3}", no)
    if (
        not city
        or not name
        or not (grid or no.isdigit() and int(no))
        or not lon
        or not lat
    ):
        counts[source + " invalid"] += 1
        return
    if not (-88.6 < float(lon) < -87.35 and 41.4 < float(lat) < 42.55):
        counts[source + " bounds"] += 1
        return
    db = cities.setdefault(
        city,
        dict(
            city=city,
            origin=[-87.95, 41.98],
            streets={},
            cross={},
            segments=[],
            districts=[],
            schools=[],
            stations=[],
        ),
    )
    x, y = [round((float(v) - o) * 1e5) for v, o in zip((lon, lat), db["origin"])]
    name = " ".join(name.upper().replace(".", "").split())
    if name.startswith("SAINT "):
        name = "ST " + name[6:]
    if t == "AV":
        t = "AVE"
    by_city[city][name, d, t, post].add((no if grid else int(no), x, y))
    counts[source + " retained rows"] += 1


for source in ("suburbs", "cook_extra"):
    with gzip.open(local / (source + ".csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            add(
                "Cook",
                *(
                    r[k]
                    for k in (
                        "inc_muni",
                        "addrnocom",
                        "lst_predir",
                        "st_name",
                        "lst_type",
                        "st_posdir",
                        "long",
                        "lat",
                    )
                ),
            )
for source in ["dupage", "lake", "dupage_more", "lake_more"]:
    with gzip.open(local / (source + ".jsonl.gz"), "rt") as f:
        for line in f:
            city, no, d, name, t, post, *area, lon, lat = json.loads(line)
            # Never silently drop a 27W or 1S grid prefix from a house number.
            if any(area):
                no = area[0] + no
                counts[source + " grid rows"] += 1
            add(source, city, no, d, name, t, post, lon, lat)
for city, streets in sorted(by_city.items()):
    db = cities[city]
    for (name, d, t, post), points in sorted(streets.items()):
        flat = []
        for n, x, y in sorted(points, key=lambda p: (str(p[0]), p[1:])):
            flat.extend([n, x, y])
        db["streets"].setdefault(name, []).append([d, t, flat, [], post])
        counts["distinct added points"] += len(points)

# Unincorporated postal points help identify ambiguity. They never qualify for a pin.
compass = {"NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W"}
with gzip.open(local / "postal.csv.gz", "rt") as f:
    for r in csv.DictReader(f):
        db = cities[r["post_comm"].title()]
        if (
            not r["addrnocom"].isdigit()
            or not r["lat"]
            or not r["long"]
            or not r["st_name"]
        ):
            continue
        xy = [
            round((float(v) - o) * 1e5)
            for v, o in zip((r["long"], r["lat"]), db["origin"])
        ]
        tail = compass.get(r["st_posdir"], r["st_posdir"])
        db["streets"].setdefault(r["st_name"], []).append(
            [r["lst_predir"], r["lst_type"], [int(r["addrnocom"]), *xy], [], tail, True]
        )

# Lake County road endpoints. Require shared coordinates, municipal boundary
# and level. Never infer connectivity from two segments crossing in the map.
nodes = defaultdict(set)
with gzip.open(local / "lake_roads.jsonl.gz", "rt") as f:
    for line in f:
        fields, p, q = json.loads(line)
        d, name, t, post, left, right, _, _, lo, hi = fields
        d, name, t, post = [(s or "").strip().upper() for s in (d, name, t, post)]
        if not name or name in ("RAMP", "UNNAMED", "PRIVATE", "UNKNOWN"):
            continue
        for city in {(s or "").title() for s in (left, right)} & cities.keys():
            db = cities[city]

            def xy(point):
                return tuple(round((v - o) * 1e5) for v, o in zip(point, db["origin"]))

            db["segments"].extend([*xy(p), *xy(q)])
            for point, level in [(p, lo), (q, hi)]:
                if level is not None:
                    nodes[
                        city, level, tuple(round(x, 7) for x in point), xy(point)
                    ].add((name, t, d, post))
for (city, _, _, (x, y)), streets in nodes.items():
    for (a, ta, da, pa), (b, tb, dbb, pb) in combinations(sorted(streets), 2):
        if a == b:
            continue
        pairs = cities[city]["cross"].setdefault(a + "|" + b, [])
        pairs.append([ta, tb, x, y, da, dbb, pa, pb])
        counts["junction records"] += 1
print("Lake road areas", sorted({k[0] for k in nodes}))
print(counts)
(local / "expanded.json").write_text(
    json.dumps(cities, separators=(",", ":"), allow_nan=False)
)
