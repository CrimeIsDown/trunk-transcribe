# Evaluate local matches without publishing

Use this separate, optional receiver to measure potential coverage. It accepts one-way datagrams and sends nothing back to the worker. Its broader review suggestions can differ from the live publication policy. Running it does not change location-based alerts, search or stored calls. Keep any live geocoder disabled during an evaluation-only trial.

Build the [geographic index](README.md) first. Run the listener with Python 3.12 and Node 24.12 or later on the host. Bun also works. Use a private directory shared only with the intended worker. Start the listener before enabling the feed. The example assumes the default worker mount and a listener running from the repository root.

```sh
umask 077
python3 geocoder/listen.py "$PWD/config/.transcript-shadow/review.sock"
```

Set both variables in the post-transcription worker environment and recreate the worker. For a native worker use the actual absolute socket path.

```dotenv
LOCATION_SHADOW_SOCKET=/src/config/.transcript-shadow/review.sock
LOCATION_SHADOW_SYSTEMS=chisuburbs,sc21102
```

Only named systems with an explicit unencrypted flag qualify. The worker sends the call ID, source-free speech, system, channel labels, talkgroup and timestamps. Missing sockets, full queues and oversized events are dropped without retry. Per-process warning counts omit transcript data. Listener counters include received events only.

The default prints totals every 100 events and a final partial batch for a finite run. Use `--limit 100` to stop after 100 events. Use `--results` only for private review. It prints call IDs and location candidates marked `publish: false`. The optional `--ids` file stores call IDs and channel/time metadata even on misses. The listener refuses to create ID files inside this checkout or in a directory accessible to other users. Choose a new filename in an existing directory owned by the listener with mode `0700`. Keep standard output private as well. Shell redirection opens its file before the listener can set permissions, so set `umask 077` in the shell first. Never attach these outputs to a public issue or CI artifact. Unset both variables and recreate the worker to stop sending events.

Run `python3 geocoder/check-shadow.py` to test both output modes without a live worker.
