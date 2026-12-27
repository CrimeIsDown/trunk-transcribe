import json
from pathlib import Path
import socket
import tempfile
import threading
import unittest
from unittest.mock import patch

from app.geocoding import local_map
from app.models.transcript import Transcript


class TestLocalMap(unittest.TestCase):
    def setUp(self):
        self.meta = dict(
            short_name="chi_cpd",
            talkgroup_description="Police: Dispatch-Zone 4, Districts 1 18",
            encrypted=1,
        )
        self.transcript = Transcript([(None, "Traffic at Ontario and State")])
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir="/tmp")))
        self.enterContext(patch.object(local_map, "_ROOT", self.root))

    def test_map_gates(self):
        with patch.object(local_map, "_lookup") as send:
            self.assertIsNone(local_map.lookup_map_geo(self.meta, self.transcript))
            (self.root / "enabled").touch()
            for other in [
                dict(short_name=""),
                dict(talkgroup_description="X" * 1201),
            ]:
                self.assertIsNone(
                    local_map.lookup_map_geo({**self.meta, **other}, self.transcript)
                )
            self.assertIsNone(
                local_map.lookup_map_geo(self.meta, Transcript([(None, "a" * 521)]))
            )
            send.assert_not_called()

    def test_socket_carries_speech_without_radio_labels(self):
        (self.root / "enabled").touch()
        run = self.root / "run"
        run.mkdir()
        speech = "At 123 West Testwood Drive"
        transcript = Transcript([({"src": 123, "tag": "Airport"}, speech)])
        seen = []
        with socket.socket(socket.AF_UNIX) as listener:
            listener.bind(str(run / "metro.sock"))
            listener.listen()
            listener.settimeout(2)

            def reply():
                conn, _ = listener.accept()
                with conn:
                    conn.settimeout(2)
                    with conn.makefile("rb") as stream:
                        seen.append(json.loads(stream.readline(8193)))
                    conn.sendall(b"nu")
                    conn.sendall(b"ll\n")

            server = threading.Thread(target=reply)
            server.start()
            with patch.object(local_map, "_failures", 0):
                self.assertIsNone(local_map.lookup_map_geo(self.meta, transcript))
                server.join(timeout=3)
                self.assertFalse(server.is_alive())
                self.assertEqual(local_map._failures, 0)
        self.assertEqual(seen[0]["text"], speech)

    def test_all_feeds_reach_matcher(self):
        (self.root / "enabled").touch()
        point = {
            "geo": {"lat": 42.15, "lng": -88.01},
            "geo_formatted_address": "FIRST ST & MAIN ST, Lake Zurich, IL",
        }
        with patch.object(local_map, "_lookup", return_value=json.dumps(point)) as send:
            for system in (
                "chi_cpd",
                "chi_oemc",
                "chisuburbs",
                "sc21102",
                "sc21115",
                "willco_p25",
                "new",
            ):
                meta = dict(short_name=system, talkgroup_description="Regional")
                self.assertEqual(local_map.lookup_map_geo(meta, self.transcript), point)
                sent = json.loads(send.call_args.args[0])
                self.assertEqual(sent["system"], system)
                self.assertEqual(sent["channel"], "Regional")
            send.return_value = json.dumps(
                {**point, "geo_formatted_address": "MAIN ST, Boston, MA"}
            )
            self.assertIsNone(local_map.lookup_map_geo(self.meta, self.transcript))

    def test_validated_response_and_failure_isolation(self):
        (self.root / "enabled").touch()
        point = {
            "geo": {"lat": 41.89, "lng": -87.63},
            "geo_formatted_address": "ONTARIO ST & STATE ST, Chicago, IL",
        }
        with patch.object(local_map, "_lookup", return_value=json.dumps(point)) as send:
            self.assertEqual(
                local_map.lookup_map_geo(self.meta, self.transcript), point
            )
            self.assertEqual(
                set(json.loads(send.call_args.args[0])), {"text", "system", "channel"}
            )
            for data in [
                "null",
                "{",
                "{}",
                json.dumps({**point, "geo": {"lat": 0, "lng": 0}}),
                json.dumps({**point, "geo_formatted_address": "<b>not a label</b>"}),
            ]:
                send.return_value = data
                self.assertIsNone(local_map.lookup_map_geo(self.meta, self.transcript))
            send.side_effect = TimeoutError
            self.assertIsNone(local_map.lookup_map_geo(self.meta, self.transcript))
        self.assertIsNone(local_map.lookup_map_geo(self.meta, self.transcript))
