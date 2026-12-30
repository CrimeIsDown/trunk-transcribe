"""Cache a small subset of eight public TIGER/Line county edge tables."""

import gzip
import json
from pathlib import Path
import shapefile

folder = Path(__file__).resolve().parent / "local/tiger"
with shapefile.Reader(str(folder / "tl_2025_17_place.zip")) as places:
    names = {
        row.PLACEFP: row.NAME for row in places.iterRecords(fields=["PLACEFP", "NAME"])
    }
for county in ["031", "037", "043", "089", "093", "097", "111", "197"]:
    prefix = str(folder / f"tl_2025_17{county}_")
    with shapefile.Reader(prefix + "faces.zip") as faces:
        cities = {
            r.TFID: names.get(r.PLACEFP, "")
            for r in faces.iterRecords(fields=["TFID", "PLACEFP"])
        }
    fields = "MTFCC FULLNAME TNIDF TNIDT TFIDL TFIDR DECKEDROAD GCSEFLG LFROMADD LTOADD RFROMADD RTOADD".split()
    count = 0
    with (
        shapefile.Reader(prefix + "edges.zip") as edges,
        gzip.open(folder / (county + ".gz"), "wt") as out,
    ):
        for item in edges.iterShapeRecords(fields=fields):
            a = item.record
            if (
                a.MTFCC not in ("S1100", "S1200", "S1400", "S1630")
                or len(item.shape.parts) != 1
            ):
                continue
            if not a.FULLNAME and a.MTFCC != "S1630":
                continue
            points = item.shape.points
            # Keep enough precision to distinguish parallel carriageways.
            xy = [[round(x, 6), round(y, 6)] for x, y in (points[0], points[-1])]
            vals = [
                a.MTFCC,
                a.FULLNAME,
                a.TNIDF,
                a.TNIDT,
                *xy,
                cities.get(a.TFIDL),
                cities.get(a.TFIDR),
                a.DECKEDROAD,
                a.GCSEFLG,
                a.LFROMADD,
                a.LTOADD,
                a.RFROMADD,
                a.RTOADD,
            ]
            out.write(json.dumps(vals, separators=(",", ":")) + "\n")
            count += 1
    print(county, count, flush=True)
