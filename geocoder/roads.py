"""Merge Census junctions, address ranges and interchange leads."""

import csv
import gzip
import json
import re
from collections import Counter, defaultdict
from itertools import combinations
from math import hypot
from pathlib import Path
from statistics import median

local = Path(__file__).resolve().parent / "local"
areas = json.loads((local / "expanded.json").read_text())
areas["Chicago"] = json.loads((local / "index.json").read_text())
extra = json.loads((local.parent / "road-towns.json").read_text())
for city in extra:
    assert city not in areas
    areas[city] = dict(
        city=city,
        origin=[-88, 41.9],
        roadsOnly=True,
        streets={},
        cross={},
        segments=[],
        schools=[],
        stations=[],
        districts=[],
    )
# Keep source flags separate. Existing Lake County crossings include level information.
for db in areas.values():
    db["localJunctions"] = db.get("city") is not None and bool(db["cross"])


def xy(city, p):
    return tuple(
        round((a - b) * 1e5) for a, b in zip(p, areas[city].get("origin", [-87, 41]))
    )


def length(p, q):
    return hypot((p[0] - q[0]) * 83000, (p[1] - q[1]) * 111000)


def street(name):
    parts = re.sub(r"['.]", "", name.upper()).split()
    if not parts:
        return
    direction = (
        parts.pop(0)
        if len(parts) > 1 and parts[0] in ("N", "S", "E", "W", "SW", "NW", "NE", "SE")
        else ""
    )
    post = parts.pop() if len(parts) > 2 and parts[-1] in ("N", "S", "E", "W") else ""
    suffix = parts.pop() if len(parts) > 1 and parts[-1] in types else ""
    stem = (
        " ".join(parts).replace("STATE RTE ", "ROUTE ").replace("US HWY ", "US ROUTE ")
    )
    if (
        re.fullmatch(r"[A-Z0-9 ]+", stem)
        and len(stem) > 1
        and not re.search(r"\b(RAMP|SPUR|FRONTAGE|EXPY|FWY)\b", stem)
    ):
        return stem, suffix, direction, post


types = set("WAY TRL PLZ CIR SQ PK ST AVE BLVD DR RD PL CT LN HWY PKWY TER".split())
ramps = defaultdict(list)
counts = Counter()
checks = defaultdict(list)
ranges = defaultdict(list)
for county in ("031", "037", "043", "089", "093", "097", "111", "197"):
    roads = defaultdict(lambda: defaultdict(set))
    positions = {}
    links = defaultdict(set)
    freeway = defaultdict(set)
    for line in gzip.open(local / "tiger" / (county + ".gz")):
        kind, name, a, b, p, q, left, right, deck, gc, *nums = json.loads(line)
        positions[a] = p
        positions[b] = q
        if kind == "S1630":
            links[a].add(b)
            links[b].add(a)
            continue
        if kind == "S1100":
            code = re.fullmatch(r"I-\s*(\d+)", name)
            if code:
                for node in (a, b):
                    freeway[node].add("I-" + code[1])
            continue
        towns = {left, right} & areas.keys()
        if not towns or deck not in ("", "N") or gc != "N":
            continue
        road = street(name)
        if not road:
            continue
        for city in towns:
            db = areas[city]
            roads[a][city].add(road)
            roads[b][city].add(road)
            if city == "Chicago" or db.get("localJunctions"):
                continue
            start, end = xy(city, p), xy(city, q)
            db["segments"].extend([*start, *end])
            if not db.get("roadsOnly"):
                continue
            for town, u, v in [(left, *nums[:2]), (right, *nums[2:])]:
                if (
                    town == city
                    and u.isdigit()
                    and v.isdigit()
                    and 0 < int(u) < 100000
                    and 0 < int(v) < 100000
                    and abs(int(u) - int(v)) <= 200
                ):
                    ranges[city, road].extend([int(u), int(v), *start, *end])
                    counts["ranges"] += 1
    for node, towns in roads.items():
        for city, names in towns.items():
            db = areas[city]
            x, y = xy(city, positions[node])
            for (a, t, d, h), (b, u, e, i) in combinations(sorted(names), 2):
                if a == b:
                    continue
                key = a + "|" + b
                if city == "Chicago" or db.get("localJunctions"):
                    refs = db["cross"].get(key, [])
                    if refs:
                        checks["Chicago" if city == "Chicago" else "Lake"].append(
                            min(
                                hypot((x - r[2]) * 0.83, (y - r[3]) * 1.11)
                                for r in refs
                            )
                        )
                    continue
                db["cross"].setdefault(key, []).append([t, u, x, y, d, e, h, i])
                counts[county] += 1
    # Traverse only links classified as ramps. Stop at the first surface road.
    for source in sorted(freeway.keys() & links.keys()):
        stack = [(source, 0, 0)]
        seen = {source}
        while stack:
            node, depth, dist = stack.pop()
            if depth >= 8:
                continue
            for end in sorted(links[node]):
                if end in seen or end in freeway:
                    continue
                seen.add(end)
                travel = dist + length(positions[node], positions[end])
                if travel > 1500:
                    continue
                if end not in roads:
                    stack.append((end, depth + 1, travel))
                    continue
                for town, streets in roads[end].items():
                    for stem, t, *_ in streets:
                        for route in freeway[source]:
                            ramps[town, route, stem, t].append(positions[end])
for (city, (name, t, d, h)), values in ranges.items():
    areas[city]["streets"].setdefault(name, []).append([d, t, [], values, h])
for row in csv.DictReader(gzip.open(local / "streets.csv.gz", "rt")):
    if row["street_typ"] not in ("ER", "XR"):
        continue
    m = re.fullmatch(
        r"(KENNEDY|DAN RYAN|BISHOP FORD|EISENHOWER|STEVENSON|I55|I57|CHICAGO SKYWAY|LSD|EDENS) (.+)",
        row["street_nam"],
    )
    if not m or re.search(
        r"\b(IB|OB|NB|SB|WB|EB|EXPY|FWY|FEEDER|RAMP|KENNEDY|RYAN|STEVENSON|EISENHOWER|LSD)\b",
        m[2],
    ):
        continue
    route = {"I55": "STEVENSON", "I57": "I-57", "LSD": "LAKE SHORE DRIVE"}.get(
        m[1], m[1]
    )
    road = street(re.sub(r" AV$", " AVE", m[2]))
    if not road or re.search(r"\b(I\d+|EXPRESS)\b", road[0]):
        continue
    for x, y in re.findall(r"(-87\.\d+) (4[12]\.\d+)", row["the_geom"]):
        ramps["Chicago", route, *road[:2]].append((float(x), float(y)))
for (city, route, cross, t), pts in sorted(ramps.items()):
    center = tuple(map(median, zip(*pts)))
    if max(length(center, p) for p in pts) > 1200:
        continue
    areas[city].setdefault("ramps", []).append([route, cross, t, *xy(city, center)])
    counts["ramp groups"] += 1
for region, errors in checks.items():
    print(
        region,
        len(errors),
        "common names",
        sum(e <= 100 for e in errors),
        "within 100m",
        round(median(errors), 1),
        "median metres",
    )
print(
    counts,
    len(areas),
    "areas",
    sum(bool(d["cross"]) for d in areas.values()),
    "with junctions",
)
empty = [c for c in areas if not areas[c]["streets"] or not areas[c]["cross"]]
if len(areas) != 143 or empty:
    raise ValueError(f"Unexpected area coverage ({len(areas)} areas, empty {empty})")
tmp = local / "metro.tmp"
tmp.write_text(
    json.dumps(dict(sorted(areas.items())), separators=(",", ":"), allow_nan=False)
)
tmp.replace(local / "metro.json")
