"""Exercise the private receiver using only synthetic, source-free messages."""

import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

from listen import check_output


def check(results):
    with tempfile.TemporaryDirectory(dir="/tmp") as directory:
        path = Path(directory) / "review.sock"
        command = [sys.executable, "listen.py", str(path), "--limit", "1"]
        ids = path.parent / "review.jsonl"
        if results:
            command.extend(["--results", "--ids", str(ids)])
        with subprocess.Popen(
            command, cwd=Path(__file__).parent, stdout=subprocess.PIPE, text=True
        ) as proc:
            try:
                for _ in range(300):
                    if path.is_socket() or proc.poll() is not None:
                        break
                    time.sleep(0.01)
                assert path.is_socket()
                event = {
                    "id": 42,
                    "metadata": {
                        "short_name": "chi_oemc",
                        "talkgroup": 12,
                        "start_time": 0,
                        "talkgroup_tag": "omitted",
                    },
                    "text": "At Ontario and State",
                }
                with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sender:
                    sender.sendto(json.dumps(event).encode(), str(path))
                output, _ = proc.communicate(timeout=15)
                assert proc.returncode == 0
                row = json.loads(output)
                assert event["text"] not in output
                if results:
                    assert row["publish"] is False and row["id"] == 42
                    assert row["candidates"][0]["city"] == "Chicago"
                    assert ids.stat().st_mode & 0o077 == 0
                    assert json.loads(ids.read_text()) == {
                        "id": 42,
                        "short_name": "chi_oemc",
                        "talkgroup": 12,
                        "start_time": 0,
                    }
                else:
                    assert not ids.exists()
                    assert row == {
                        "received": 1,
                        "matched": 1,
                        "review": 0,
                        "unresolved": 0,
                        "invalid": 0,
                    }
                assert not path.exists()
            finally:
                if proc.poll() is None:
                    proc.kill()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        private = Path(directory)
        for path in [Path(__file__).with_name("ids.jsonl"), private / "ids.jsonl"]:
            private.chmod(0o755)
            try:
                check_output(path)
            except ValueError:
                continue
            raise AssertionError("Unsafe output path accepted")
    check(False)
    check(True)
    print("Aggregate and private result modes passed")
