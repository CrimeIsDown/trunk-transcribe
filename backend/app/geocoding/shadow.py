"""Optional private evaluation feed. No provider calls, retries or return channel."""

import json
import logging
import os
import socket
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.metadata import Metadata
    from app.models.transcript import Transcript

logger = logging.getLogger(__name__)
_dropped = 0
_FIELDS = (
    "short_name",
    "talkgroup",
    "talkgroup_description",
    "talkgroup_tag",
    "talkgroup_group",
    "start_time",
    "stop_time",
)


def offer(call_id: int | str, metadata: "Metadata", transcript: "Transcript") -> None:
    """Send one bounded datagram only for explicitly selected, unencrypted systems."""
    global _dropped
    path = os.getenv("LOCATION_SHADOW_SOCKET")
    if not path or not os.path.isabs(path) or metadata.get("encrypted") != 0:
        return
    systems = [x.strip() for x in os.getenv("LOCATION_SHADOW_SYSTEMS", "").split(",")]
    if not metadata.get("short_name") or metadata["short_name"] not in systems:
        return
    try:
        text = transcript.txt_nosrc
        if not text.strip() or len(text) > 6000:
            raise ValueError
        event = {
            "id": call_id,
            "text": text,
            "metadata": {k: v for k, v in metadata.items() if k in _FIELDS},
        }
        data = json.dumps(
            event, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode()
        if len(data) > 8192:
            raise ValueError
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            sock.setblocking(False)
            sock.sendto(data, path)
    except Exception:
        # Never fail a completed transcription or log payload, path or exception data.
        _dropped += 1
        if _dropped == 1 or _dropped % 100 == 0:
            logger.warning("Location shadow drops in this process: %d", _dropped)
