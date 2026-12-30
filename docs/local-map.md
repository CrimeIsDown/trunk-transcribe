# Local transcript map

The post-transcription worker can ask a local process to identify a place mentioned in a transcript. All systems are eligible, including calls marked encrypted that already have transcripts. Feed identity alone cannot establish an incident location. Search users can see the resulting pins and labels, including on reindexed calls. Apply the same access restrictions you use for transcripts. Local matching sends no speech to an external provider, but it does not make search results private. Check who can access the map, exports, and API before enabling it. Avoid posting real transcripts, audio links, coordinates tied to incidents or search keys in public bug reports.

## Enable or pause

The Linux worker checks for `config/.transcript-map/enabled` on every call. Leave it absent to keep this path off. The standard Compose worker already mounts `config` at `/src/config`. Run the local matcher in a separate process using `config/.transcript-map/run/metro.sock`. Restrict the directory to the matcher and worker and start the matcher before creating the marker. The companion implementation includes a setup guide in `geocoder/README.md` and third-party geographic data notices in `geocoder/SOURCES.md`.

Use an empty `GEOCODING_ENABLED_SYSTEMS` for exclusively local matching. If a configured provider produces a result it wins and the local matcher is skipped. Notification code receives only the existing provider result. The map point uses the regular API and search fields. This feature does not backfill existing calls.

After starting a compatible local matcher and checking the socket, run these commands from the repository root.

```sh
test -S config/.transcript-map/run/metro.sock && (umask 077 && touch config/.transcript-map/enabled)
```

To pause future lookups while retaining existing indexed points, run the following separately.

```sh
mv config/.transcript-map/enabled config/.transcript-map/disabled
```

## Socket contract

One UTF-8 JSON line per Unix stream connection, at most 8192 payload bytes. Only speech (9–520 characters), the system name and the channel description are sent. Radio tags, audio URLs and call IDs are omitted. The socket deadline is 120 ms. Timeouts, connection errors and malformed replies leave the call without a local pin. Warnings contain a failure count only.

```json
{"system":"chi_oemc","channel":"Fire","text":"Traffic at Ontario and State"}
```

Reply with one newline-terminated JSON value, at most 1024 bytes including the newline. Use `null` for uncertain or unsupported calls. A successful response uses the existing Illinois map shape.

```json
{"geo":{"lat":41.89327,"lng":-87.62812},"geo_formatted_address":"ONTARIO ST & STATE ST, Chicago, IL"}
```

## End-to-end check

With the companion matcher and index installed, run `uv run --directory backend python ../geocoder/check-live.py`. This starts a private matcher and invokes the real post-transcription task and search document builder on synthetic calls. The test mocks external writes and notifications. It deliberately stops the matcher and expects one lookup warning before checking that processing continues.
