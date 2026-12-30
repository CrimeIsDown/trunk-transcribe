#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p local
tmp=$(mktemp -d local/city.XXXXXXXX)
trap 'rm -rf "$tmp"' EXIT
download() {
  curl --fail --silent --show-error --compressed --retry 3 --max-time 150 "https://data.cityofchicago.org/resource/$1" -o "$tmp/$2"
}
cols='objectid,pre_dir,street_nam,street_typ,l_f_add,l_t_add,r_f_add,r_t_add,fnode_id,tnode_id,f_zlev,t_zlev,the_geom'
download 'pb6d-zzuh.csv?$limit=5000' schools
download '8pix-ypme.csv?$limit=5000' stations
for off in 0 50000; do
  download "pr57-gg9e.csv?\$select=$cols&\$limit=50000&\$order=objectid&\$offset=$off" "streets$off"
done
cat "$tmp/streets0" > "$tmp/streets"
tail -n +2 "$tmp/streets50000" >> "$tmp/streets"
[ "$(wc -l < "$tmp/streets")" -gt 50000 ]
[ "$(wc -l < "$tmp/streets50000")" -lt 50001 ]
for dataset in schools stations streets; do
  gzip -c "$tmp/$dataset" > "$tmp/$dataset.csv.gz"
  mv "$tmp/$dataset.csv.gz" local/
done

# The public map (fthy-xz3r) is a view. Fetch its source layer directly.
download '24zt-jpfn.geojson' districts
grep -q '"dist_num"' "$tmp/districts"
mv "$tmp/districts" local/police_districts.geojson
