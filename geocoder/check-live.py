"""Test the worker's map path over a real private socket without external writes."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import MagicMock, patch

here = Path(__file__).resolve().parent
if (
    not (here / "live-server.mjs").is_file()
    or not (here / "local/metro.json").is_file()
):
    raise SystemExit(
        "Install the companion matcher and build geocoder/local/metro.json first"
    )
sys.path.insert(0, str(here.parent / "backend"))
os.environ["SENTRY_DSN"] = ""
from app import worker  # noqa: E402
from app.geocoding import local_map  # noqa: E402
from app.models.transcript import Transcript  # noqa: E402
from app.search.adapters import MeilisearchAdapter  # noqa: E402
from tests.test_worker_routing import build_metadata  # noqa: E402

metadata = {
    **build_metadata(),
    "short_name": "chi_cpd",
    "talkgroup_description": "Police: Dispatch-Zone 4, Districts 1 18",
    "encrypted": 1,
}
search = MagicMock()
crossing = "At Ontario and State"
point = {"lat": 41.89327, "lng": -87.62812}


def check(
    text,
    expected,
    system=None,
    expected_geo=point,
    label="ONTARIO ST & STATE ST, Chicago, IL",
    source=None,
):
    meta = (
        metadata
        if system is None
        else {
            **metadata,
            "short_name": system,
            "talkgroup_description": "Fire: Dispatch",
        }
    )
    with (
        patch("app.worker.api_client.call") as api,
        patch("app.notifications.notification.send_notifications") as notify,
        patch(
            "app.radio.analog.process_response",
            return_value=Transcript([(source, text)]),
        ),
    ):
        search.reset_mock()
        worker.post_transcribe_task.run({}, meta, "https://example.invalid/clip", id=1)
        api.assert_called_once()
        search.index_call.assert_called_once()
        notify.assert_called_once()
        assert notify.call_args.args[3] is None
        payload = api.call_args.kwargs["json"]["geo"]
        args = search.index_call.call_args.args
        assert payload == args[4]
        doc = MeilisearchAdapter.build_document(search, *args[:5])
        if expected:
            assert doc["_geo"] == payload["geo"] == expected_geo
            assert (
                doc["geo_formatted_address"]
                == payload["geo_formatted_address"]
                == label
            )
        else:
            assert payload is None and "_geo" not in doc


with (
    tempfile.TemporaryDirectory(dir="/tmp") as directory,
    patch.object(local_map, "_ROOT", Path(directory)),
    patch.object(worker, "search_adapters", [search]),
    patch.dict(
        os.environ, {"GEOCODING_ENABLED_SYSTEMS": "", "LOCATION_SHADOW_SYSTEMS": ""}
    ),
):
    path = Path(directory) / "run" / "metro.sock"
    path.parent.mkdir(mode=0o700)
    marker = path.parent.parent / "enabled"
    runtime = shutil.which("node") or "bun"
    with subprocess.Popen([runtime, "live-server.mjs", str(path)], cwd=here) as service:
        try:
            for _ in range(300):
                if path.is_socket() or service.poll() is not None:
                    break
                time.sleep(0.01)
            assert path.is_socket()
            check(crossing, False)
            marker.touch()
            check(crossing, True)
            check(crossing + ", correction disregard", False)
            check(
                "At 123 West Testwood Drive",
                False,
                source={"src": 123, "tag": "Airport"},
            )
            check(crossing, True, "chi_oemc")
            for system in ("sc21102", "sc21115", "chisuburbs", "willco_p25", "new"):
                check(
                    "At Lake Street and Sullivan Road in Aurora",
                    True,
                    system,
                    {"lat": 41.78886, "lng": -88.32146},
                    "LAKE ST & SULLIVAN RD, Aurora, IL",
                )
                check("At Lake and Sullivan", False, system)
            marker.unlink()
            check(crossing, False)
            assert local_map._failures == 0
        finally:
            service.terminate()
            try:
                service.wait(timeout=3)
            except subprocess.TimeoutExpired:
                service.kill()
    marker.touch()
    check(crossing, False)
    assert local_map._failures == 1
print(
    "Passed worker, map socket, API payload, Meilisearch document, alerts and fallback checks"
)
