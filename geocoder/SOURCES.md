# Source code and geographic inputs

The [repository license](../LICENSE.txt) applies to source code. The index builder downloads third-party geographic inputs separately. This repository does not distribute the source layers or the generated index. Before distributing one, check the terms for each layer. Retain a record of the versions and dates used in your build.

| Publisher | Layer | Used for |
| --- | --- | --- |
| [Cook County](https://datacatalog.cookcountyil.gov/d/78yw-iddh) | Address points | Chicago and suburban building numbers, postal alternatives |
| [City of Chicago](https://data.cityofchicago.org/d/pr57-gg9e) | Street centerlines | Street ranges and connected intersections |
| [City of Chicago](https://data.cityofchicago.org/d/fthy-xz3r) | Police district boundaries, source layer `24zt-jpfn` | Dispatch district checks |
| [City of Chicago](https://data.cityofchicago.org/d/pb6d-zzuh) and [CTA](https://data.cityofchicago.org/d/8pix-ypme) | Schools and stations | Landmark alternatives |
| [DuPage County](https://gis.dupageco.org/arcgis/rest/services/Accela/AccelaDOT/MapServer/2) | Address points | Building numbers and grid prefixes |
| [Lake County](https://maps.lakecountyil.gov/arcgis/rest/services/GISMapping/WABAddress/MapServer/0) | Address points | Building numbers |
| [Lake County](https://services3.arcgis.com/HESxeTbDliKKvec2/ArcGIS/rest/services/LakeCounty_Transportation/FeatureServer/1) | Transportation network | Shared road endpoints and level checks |
| [U.S. Census Bureau](https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.2025.html) | 2025 TIGER/Line® edges, faces and places | Road connectivity, address ranges and place names |

## Deploying a map

This software normalizes street names, joins records, rounds coordinates and estimates some locations for review. The resulting data can contain errors or become outdated. The publishers do not verify radio transcripts or incident locations.

If you offer an application using the City of Chicago data, include the City's prescribed disclaimer at the access or download site. See the **Use of Data** section of the [City of Chicago Data Terms of Use](https://www.chicago.gov/city/en/narr/foia/data_disclaimer.html) for the exact text and additional agency requirements. Review publisher notices before enabling distribution. A code license does not by itself grant rights to publish recordings or transcripts.
