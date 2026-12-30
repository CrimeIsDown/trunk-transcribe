#!/bin/sh
# Public geographic reference only. Never put call or address text in requests.
set -eu
cd "$(dirname "$0")"
mkdir -p local
url='https://datacatalog.cookcountyil.gov/resource/78yw-iddh.csv'
query='$select=addrnocom,lst_predir,st_name,lst_type,lat,long,objectid&inc_muni=Chicago&$order=objectid&$limit=50000'
offset=0
tmp=$(mktemp -d local/points.XXXXXXXX)
trap 'rm -rf "$tmp"' EXIT
while true; do
  echo "Reading Chicago address points from row $offset"
  curl --fail --silent --show-error --compressed --retry 3 --max-time 150 "$url?$query&\$offset=$offset" -o "$tmp/page"
  grep -q '^"addrnocom".*"objectid"' "$tmp/page"
  if [ "$offset" -eq 0 ]; then head -1 "$tmp/page" > "$tmp/all"; fi
  tail -n +2 "$tmp/page" >> "$tmp/all"
  rows=$(($(wc -l < "$tmp/page") - 1))
  offset=$((offset + rows))
  [ "$rows" -ge 50000 ] || break
done
[ "$offset" -gt 500000 ]
gzip -c "$tmp/all" > "$tmp/points.csv.gz"
mv "$tmp/points.csv.gz" local/points.csv.gz
echo "Saved $offset rows"
