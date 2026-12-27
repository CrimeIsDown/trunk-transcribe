# Local Illinois geocoder

This optional service reads speech, system and channel from one private Unix socket. It returns one exact location or `null`. It never contacts a geocoding provider. The post-transcription worker controls publication. The service has no access to call records, search credentials or notifications.

## Try it without downloads

With Node 24, run `node geocoder/smoke-test.mjs` from the repository root. The test constructs a fictional street network in memory. It needs no recorded speech, credentials, database, API server or network connection.

[Source and data notices](SOURCES.md) cover the code license, geographic inputs and deployment obligations. Keep recordings, call IDs, exports, service configuration and generated indexes out of commits and issue reports. Use invented addresses for new incident examples.

## Matching policy

[The router](router.mjs) checks the town and channel. [The resolver](resolver.mjs) searches street names, connected junctions, building points and possible alternatives. [The live matcher](live-match.mjs) allows a single exact crossing or a directed numbered point with a public venue cue. Crossings require “and” or “at”. Only address points undergo the residential and sensitive wording exclusions. All such cues are heuristics. A location mention does not establish the incident scene or guarantee a building's use.

* Chicago Police, Fire and OEMC use Chicago. Dispatch-zone matches must fall within one of the supplied police districts.
* Shared suburban and state systems can use an explicit indexed town. Otherwise the result must be unique across the loaded region with a corroborating channel town or two fully typed suburban streets. Will County requires town support. Coverage gaps can make a candidate look unique.
* New systems require a named Illinois municipality. The live path never carries information forward from an earlier call. Estimates, ramps, spelling corrections and review-only candidates stay off the map.

## Build an index

Use an empty staging directory or checkout. These commands run from `geocoder/`. Downloads use public geographic data only. They can take several minutes. The runtime has no Python dependency.

1. Use Python 3.12, uv, curl, unzip and Node 24. Fetch Cook County addresses, Chicago centerlines, schools, stations and police districts, DuPage and Lake County layers and Census TIGER/Line edges, faces and places for eight counties. Source URLs and query fields are in the fetch scripts. Check each publisher's current terms before redistributing data.
2. Build a fresh index and test it. The included checks expect 143 Illinois municipalities, including 60 with roads only. A change in coverage needs review before replacing the running index.

```sh
set -eu
sh fetch-points.sh
sh fetch-city.sh
sh fetch-cook.sh
python3 fetch-counties.py
sh fetch-tiger.sh
uv run --no-project --python 3.12 --with pyshp==2.3.1 python extract-roads.py
python3 prepare.py
python3 expand.py
python3 roads.py
node road-eval.mjs
node live-eval.mjs
node socket-eval.mjs
```

The last three commands are offline. They exercise the generated index, exclusions, a competing server, recovery after a killed process and log privacy. Never add generated files or private transcript exports to Git.

## Run on Linux

From the repository root, the following example uses a root worker and a non-root matcher. The worker already mounts `config`. Use a private directory owned by the service user for the socket. The worker must have access to that socket. Choose an empty runtime directory outside the checkout. Copy only the files listed below. Do not mount the entire data cache.

```sh
set -eu
runtime=$(mktemp -d "$PWD/../map-runtime.XXXXXXXX")
mkdir "$runtime/local"
for module in adapter feeds live-match live-server resolver router; do
  cp "geocoder/$module.mjs" "$runtime/"
done
cp geocoder/road-towns.json "$runtime/"
cp geocoder/local/metro.json "$runtime/local/"
chmod -R a+rX "$runtime"
ipc="$PWD/config/.transcript-map"
install -d -m 0700 "$ipc"
install -d -m 0700 -o 65534 -g 65534 "$ipc/run"
docker run -d --name transcript-map-metro --network none --user 65534:65534 \
  --read-only --cap-drop ALL --security-opt no-new-privileges \
  --memory 1536m --cpus 1 --pids-limit 48 --restart unless-stopped \
  --mount type=bind,source="$runtime",target=/app,readonly \
  --mount type=bind,source="$ipc/run",target=/ipc \
  --workdir /app node:24-bookworm-slim node live-server.mjs /ipc/metro.sock
```

The example uses POSIX shell syntax and Linux tools. Keep the runtime directory in place while the container exists. Only one matcher should own the socket. Review `docker logs transcript-map-metro` for readiness and five-minute counts. The service reports totals by feed before database writes. A line containing `{"stats":true}` returns the same counters.

With the local map worker installed, leave `GEOCODING_ENABLED_SYSTEMS` empty for local-only operation. Verify the socket before running `touch config/.transcript-map/enabled`. Compare a new hit's point and formatted address with its stored call. To pause, move the marker to `config/.transcript-map/disabled` before stopping the container. Existing pins remain. For upgrades, stage the new runtime separately and keep the previous directory available for rollback.

### Example request

Send one newline-terminated UTF-8 JSON object per stream connection. The worker reads one response line with a 120 ms socket deadline.

```json
{"system":"sc21102","channel":"Fire","text":"At Lake Street and Sullivan Road in Aurora"}
```

```json
{"geo":{"lat":41.78886,"lng":-88.32146},"geo_formatted_address":"LAKE ST & SULLIVAN RD, Aurora, IL"}
```
