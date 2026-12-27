"""Optional regional map enrichment. No provider calls or notification decisions."""

import json
import logging
from pathlib import Path
import re
import socket
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.geocoding.types import GeoResponse
    from app.models.metadata import Metadata
    from app.models.transcript import Transcript

_ROOT = Path(__file__).resolve().parents[3] / "config" / ".transcript-map"
_TIMEOUT = 0.12
_failures = 0
logger = logging.getLogger(__name__)


def _lookup(data: bytes) -> bytes:
    deadline = time.monotonic() + _TIMEOUT
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(_TIMEOUT)
        client.connect(str(_ROOT / "run" / "metro.sock"))
        client.settimeout(max(0, deadline - time.monotonic()))
        client.sendall(data + b"\n")
        response = bytearray()
        while len(response) < 1024:
            client.settimeout(max(0, deadline - time.monotonic()))
            chunk = client.recv(1024 - len(response))
            if not chunk:
                break
            response.extend(chunk)
            if response.endswith(b"\n"):
                return bytes(response)
        raise ValueError("Invalid map reply")


def lookup_map_geo(
    metadata: "Metadata", transcript: "Transcript"
) -> "GeoResponse | None":
    """Return a map-only point, or None for disabled, uncertain or failed calls."""
    global _failures
    try:
        if not (_ROOT / "enabled").is_file():
            return None
        system = metadata.get("short_name")
        channel = metadata.get("talkgroup_description") or ""
        if not isinstance(system, str) or not system.strip() or len(system) > 160:
            return None
        if not isinstance(channel, str) or len(channel) > 1200:
            return None
        text = transcript.txt_nosrc
        if not 9 <= len(text) <= 520 or not text.strip():
            return None
        payload = json.dumps(
            {"system": system, "channel": channel, "text": text}, ensure_ascii=False
        ).encode()
        if len(payload) > 8192:
            return None
        result = json.loads(_lookup(payload))
        if result is None:
            return None
        label = result["geo_formatted_address"]
        lat, lng = result["geo"]["lat"], result["geo"]["lng"]
        if not (
            41.1 < lat < 42.55
            and -89.1 < lng < -87.45
            and re.fullmatch(
                r"[0-9A-Z '&.\-]{3,140}, [A-Z][A-Za-z .'-]{1,39}, IL", label
            )
        ):
            raise ValueError("Invalid map point")
        return {"geo": {"lat": lat, "lng": lng}, "geo_formatted_address": label}
    except Exception:
        # Keep transcription working even when the local matcher isn't running.
        _failures += 1
        if _failures == 1 or _failures % 100 == 0:
            logger.warning("Local map failures in this process: %d", _failures)
        return None
