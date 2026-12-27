"""Forward private local datagrams to one warm matcher. Default output is counts only."""

import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import socket
import stat
import subprocess
import sys


def check_private_directory(directory):
    info = directory.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
    ):
        raise ValueError("Use a private directory owned by the listener (0700)")


def check_output(path):
    # This process may run inside a clone of a public repository. Even an
    # owner-only file can be staged by the owner, so keep IDs out of the tree.
    root = Path(__file__).resolve().parents[1]
    if path.resolve().is_relative_to(root):
        raise ValueError("Store call ID exports outside the repository")
    check_private_directory(path.parent)


def listen(path, limit, results, ids):
    if not path.is_absolute():
        raise ValueError("Use an absolute socket path")
    path.parent.mkdir(mode=0o700, exist_ok=True)
    check_private_directory(path.parent)
    if ids:
        check_output(ids)
    with ExitStack() as stack:
        sock = stack.enter_context(socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM))
        sock.bind(str(path))
        stack.callback(path.unlink, missing_ok=True)
        out = stack.enter_context(ids.open("x", buffering=1)) if ids else None
        cmd = [
            shutil.which("node") or "bun",
            str(Path(__file__).with_name("shadow.mjs")),
        ]
        if results:
            cmd.append("--results")
        proc = stack.enter_context(subprocess.Popen(cmd, stdin=subprocess.PIPE))
        sock.settimeout(1)
        count = 0
        while not limit or count < limit:
            if proc.poll() is not None:
                raise RuntimeError("Matcher exited")
            try:
                data = sock.recv(8193)
            except socket.timeout:
                continue
            if len(data) > 8192:
                continue
            try:
                event = json.loads(data.decode("utf-8"))
            except (ValueError, RecursionError):
                continue
            if not isinstance(event, dict) or not isinstance(
                event.get("metadata"), dict
            ):
                continue
            if out:
                # Keep an outcome-independent sampling frame, even for unresolved traffic.
                m = event["metadata"]
                out.write(
                    json.dumps(
                        {
                            "id": event.get("id"),
                            **{
                                k: m.get(k)
                                for k in ("short_name", "talkgroup", "start_time")
                            },
                        }
                    )
                    + "\n"
                )
            proc.stdin.write(json.dumps(event).encode() + b"\n")
            proc.stdin.flush()
            count += 1
    if proc.returncode:
        sys.exit(proc.returncode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument(
        "--limit", type=int, default=0, help="Stop after N events, zero for continuous"
    )
    parser.add_argument(
        "--results",
        action="store_true",
        help="Emit sensitive candidate JSON Lines instead of counts",
    )
    parser.add_argument(
        "--ids",
        type=Path,
        help="New call ID and metadata file in a private directory outside the repository",
    )
    args = parser.parse_args()
    if args.limit < 0:
        parser.error("Negative limit")
    os.umask(0o077)
    try:
        listen(args.path, args.limit, args.results, args.ids)
    except KeyboardInterrupt:
        pass
