#!/bin/sh
# Public bulk TIGER/Line layers only. No radio traffic in network queries.
set -eu
cd "$(dirname "$0")"
mkdir -p local/tiger
get_layer() {
  path="local/tiger/${2}.zip"
  if [ ! -s "$path" ]; then
    curl --max-time 160 --retry 3 --retry-all-errors -fsSL "https://www2.census.gov/geo/tiger/TIGER2025/$1/$2.zip" -o "$path.part"
    unzip -tq "$path.part" >/dev/null
    mv "$path.part" "$path"
  fi
  echo "$path"
}
get_layer PLACE tl_2025_17_place
for county in 031 037 043 089 093 097 111 197; do
  get_layer EDGES "tl_2025_17${county}_edges"
  get_layer FACES "tl_2025_17${county}_faces"
done
