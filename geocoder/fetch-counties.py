"""Fetch selected public address layers by municipality. No query uses call data."""

import gzip
import json
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent / "local"
here.mkdir(exist_ok=True)
sources = {
    "dupage": (
        "https://gis.dupageco.org/arcgis/rest/services/Accela/AccelaDOT/MapServer/2",
        "MUNICIPALITY,STREET_NUM,STREET_PREFIX_DIR,STREET_NAME,STREET_TYPE,STREET_SUFFIX_DIR,STREET_AREA",
        [
            "BARTLETT",
            "HANOVER PARK",
            "ROSELLE",
            "ADDISON",
            "WOOD DALE",
            "BENSENVILLE",
            "ITASCA",
            "ELMHURST",
            "CAROL STREAM",
            "BLOOMINGDALE",
            "GLENDALE HEIGHTS",
            "WESTMONT",
            "VILLA PARK",
            "LOMBARD",
        ],
        2000,
    ),
    "lake": (
        "https://maps.lakecountyil.gov/arcgis/rest/services/GISMapping/WABAddress/MapServer/0",
        "CITY_LONG,FRG_HOUSE,FRG_PREDIR,FRG_STREET,FRG_SUFFIX,FRG_POST",
        [
            "Lake Villa",
            "Buffalo Grove",
            "Gurnee",
            "North Chicago",
            "Waukegan",
            "Libertyville",
            "Vernon Hills",
            "Deerfield",
            "Highland Park",
            "Lake Forest",
        ],
        1000,
    ),
}
sources["lake_more"] = (
    *sources["lake"][:2],
    ["Park City", "Long Grove", "Mundelein", "Grayslake", "Zion", "Lake Zurich"],
    1000,
)
sources["dupage_more"] = (
    *sources["dupage"][:2],
    [
        "WILLOWBROOK",
        "WARRENVILLE",
        "DOWNERS GROVE",
        "WEST CHICAGO",
        "GLEN ELLYN",
        "WHEATON",
        "WINFIELD",
        "NAPERVILLE",
    ],
    2000,
)
sources["lake_roads"] = (
    "https://services3.arcgis.com/HESxeTbDliKKvec2/ArcGIS/rest/services/LakeCounty_Transportation/FeatureServer/1",
    "LSt_PreDir,LSt_Name,LSt_Type,LSt_PosDir,IncMuni_L,IncMuni_R,PostComm_L,PostComm_R,F_ZLEV,T_ZLEV",
    [],
    2000,
)
for label, (url, fields, places, size) in sources.items():
    if len(sys.argv) > 1 and label not in sys.argv[1:]:
        continue
    names = ",".join("'" + s + "'" for s in places)
    where = fields.split(",")[0] + " IN (" + names + ")"
    if label == "lake_roads":
        where = "1=1"
    elif label.startswith("lake"):
        where += " AND STATUS='Current'"

    def request(**params):
        args = [
            "curl",
            "--compressed",
            "-fsS",
            "--max-time",
            "90",
            "--retry-all-errors",
            "--retry",
            "3",
            "-G",
            url + "/query",
        ]
        for k, v in dict(f="json", where=where, **params).items():
            args.extend(["--data-urlencode", f"{k}={v}"])
        data = json.loads(subprocess.check_output(args))
        if "error" in data:
            raise ValueError(data["error"])
        return data

    total = request(returnCountOnly="true")["count"]
    print(label, total, flush=True)
    assert total > 1000
    tmp = here / (label + ".tmp")
    seen = set()
    with gzip.open(tmp, "wt") as out:
        while len(seen) < total:
            page = request(
                outFields="OBJECTID," + fields,
                outSR=4326,
                orderByFields="OBJECTID ASC",
                resultOffset=len(seen),
                resultRecordCount=size,
            )
            assert page["features"]
            for row in page["features"]:
                a = row["attributes"]
                assert a["OBJECTID"] not in seen
                seen.add(a["OBJECTID"])
                xy = row.get("geometry")
                if not xy:
                    continue
                if label == "lake_roads":
                    paths = xy.get("paths", [])
                    if len(paths) == 1 and len(paths[0]) > 1:
                        out.write(
                            json.dumps(
                                [
                                    [a[k] for k in fields.split(",")],
                                    paths[0][0][:2],
                                    paths[0][-1][:2],
                                ]
                            )
                            + "\n"
                        )
                    continue
                out.write(
                    json.dumps(
                        [
                            *(
                                str(a[k] or "").strip().upper()
                                for k in fields.split(",")
                            ),
                            xy["x"],
                            xy["y"],
                        ]
                    )
                    + "\n"
                )
            if len(seen) % 10000 == 0:
                print(label, len(seen), flush=True)
    assert len(seen) == total
    tmp.replace(here / (label + ".jsonl.gz"))
