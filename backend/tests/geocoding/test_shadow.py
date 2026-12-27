import json
import os
import socket
import tempfile
import unittest
from unittest.mock import patch

from app.geocoding import shadow
from app.models.transcript import Transcript


class TestShadow(unittest.TestCase):
    def setUp(self):
        self.env = {
            "LOCATION_SHADOW_SOCKET": "/missing/review.sock",
            "LOCATION_SHADOW_SYSTEMS": "one, two",
        }
        self.metadata = {
            "short_name": "two",
            "encrypted": 0,
            "talkgroup": 12,
            "srcList": [{"src": 123}],
        }
        self.transcript = Transcript([({"src": 123, "tag": "secret"}, "Test message")])

    def test_opt_in_and_encryption(self):
        for options in [
            {},
            {"LOCATION_SHADOW_SYSTEMS": "two"},
            {"LOCATION_SHADOW_SOCKET": "/tmp/review.sock"},
            {**self.env, "LOCATION_SHADOW_SYSTEMS": "*"},
            {**self.env, "LOCATION_SHADOW_SYSTEMS": "one"},
            {**self.env, "LOCATION_SHADOW_SOCKET": "relative"},
        ]:
            with (
                patch.dict(os.environ, options, clear=True),
                patch.object(shadow.socket, "socket") as factory,
            ):
                shadow.offer(1, self.metadata, self.transcript)
                factory.assert_not_called()
        with (
            patch.dict(os.environ, self.env),
            patch.object(shadow.socket, "socket") as factory,
        ):
            for encrypted in (1, None):
                shadow.offer(
                    1, {**self.metadata, "encrypted": encrypted}, self.transcript
                )
            factory.assert_not_called()

    def test_only_allowlisted_fields_reach_socket(self):
        with (
            tempfile.TemporaryDirectory(dir="/tmp") as directory,
            socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as listener,
        ):
            path = directory + "/events"
            listener.bind(path)
            listener.settimeout(1)
            with patch.dict(
                os.environ, {**self.env, "LOCATION_SHADOW_SOCKET": path}, clear=True
            ):
                shadow.offer("id", self.metadata, self.transcript)
            self.assertEqual(
                json.loads(listener.recv(8192)),
                {
                    "id": "id",
                    "metadata": {"short_name": "two", "talkgroup": 12},
                    "text": "Test message",
                },
            )

    def test_full_queue_and_size_limits(self):
        with (
            patch.dict(os.environ, self.env),
            patch.object(shadow.socket, "socket") as factory,
            patch.object(shadow, "_dropped", 0),
            self.assertLogs(shadow.logger) as logs,
        ):
            sock = factory.return_value.__enter__.return_value
            sock.sendto.side_effect = BlockingIOError("secret")
            shadow.offer(1, self.metadata, self.transcript)
            sock.setblocking.assert_called_once_with(False)
            for text in ["a" * 6001, "界" * 3000, "   "]:
                shadow.offer(1, self.metadata, Transcript([(None, text)]))
            self.assertEqual(shadow._dropped, 4)
            sock.sendto.assert_called_once()
            self.assertNotIn("secret", str(logs.output))
