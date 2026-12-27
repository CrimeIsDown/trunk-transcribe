#!/bin/sh
# Only bulk public data queries. No transcript words are sent to any service.
set -eu
cd "$(dirname "$0")"
mkdir -p local
tmp=$(mktemp -d local/other.XXXXXXXX)
trap 'rm -rf "$tmp"' EXIT
fetch_rows() {
  name=$1
  offset=0
  while true; do
    echo "$name from $offset"
    curl -fsSL --compressed --retry 3 --max-time 150 -G "https://$2.csv" \
      --data-urlencode "\$select=$3" --data-urlencode "\$where=$4" \
      --data-urlencode "\$order=$5" --data-urlencode "\$offset=$offset" \
      --data-urlencode '$limit=50000' -o "$tmp/page"
    if [ "$offset" = 0 ]; then head -1 "$tmp/page" > "$tmp/$name"; fi
    tail -n +2 "$tmp/page" >> "$tmp/$name"
    count=$(($(wc -l < "$tmp/page") - 1))
    offset=$((offset + count))
    [ "$count" -ge 50000 ] || break
  done
  [ "$offset" -gt 1000 ]
  gzip -c "$tmp/$name" > "$tmp/$name.csv.gz"
  mv "$tmp/$name.csv.gz" local/
  echo "Saved $offset $name rows"
}
fetch_rows cook_extra datacatalog.cookcountyil.gov/resource/78yw-iddh \
  'addrnocom,lst_predir,st_name,lst_type,st_posdir,lat,long,inc_muni,objectid' \
  "upper(inc_muni) in('ARLINGTON HEIGHTS','BARRINGTON','BUFFALO GROVE','INVERNESS','ROLLING MEADOWS','PALATINE','ELK GROVE VILLAGE','HOFFMAN ESTATES','SCHAUMBURG','STREAMWOOD','WHEELING','DES PLAINES','GLENVIEW','PROSPECT HEIGHTS','NILES','PARK RIDGE','MORTON GROVE','LINCOLNWOOD','WILMETTE','WINNETKA','NORTHFIELD','GLENCOE','RIVER FOREST','ROSEMONT','LA GRANGE','LA GRANGE PARK','BROOKFIELD','WESTERN SPRINGS','BURNHAM','LYNWOOD','SOUTH HOLLAND','HOMEWOOD','FLOSSMOOR','HAZEL CREST','RIVERDALE','CALUMET PARK','MIDLOTHIAN','POSEN')" 'objectid'
fetch_rows suburbs datacatalog.cookcountyil.gov/resource/78yw-iddh \
  'addrnocom,lst_predir,st_name,lst_type,st_posdir,lat,long,inc_muni,objectid' \
  "upper(inc_muni) in('SKOKIE','OAK PARK','NORTHBROOK','MOUNT PROSPECT','BARTLETT','DOLTON','FOREST PARK','EVANSTON')" 'objectid'
fetch_rows postal datacatalog.cookcountyil.gov/resource/78yw-iddh \
  'addrnocom,lst_predir,st_name,lst_type,st_posdir,lat,long,post_comm,objectid' \
  "inc_muni='UNINCORPORATED' and post_comm in('SKOKIE','OAK PARK','NORTHBROOK','MOUNT PROSPECT','BARTLETT','DOLTON','FOREST PARK','EVANSTON')" 'objectid'
