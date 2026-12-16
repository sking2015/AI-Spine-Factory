"""Identify the local instance without signalling an OS process or trusting a PID alone."""

import hashlib
import json
import os
import secrets
import socket
from http.client import HTTPConnection, HTTPException
from pathlib import Path

HOST, PORT = "127.0.0.1", 8765
URL = f"http://{HOST}:{PORT}/"
ROOT = Path(__file__).resolve().parent
PID_FILE = ROOT / ".workbench.pid"


def identity(record):
    payload = json.dumps(record, sort_keys=True).encode()
    return hashlib.sha256(payload).hexdigest()


def publish():
    record = {"project": str(ROOT), "pid": os.getpid(), "key": secrets.token_hex(32)}
    tmp = PID_FILE.with_suffix(".tmp")
    tmp.write_bytes(json.dumps(record).encode())
    tmp.replace(PID_FILE)
    return record


def remove(record):
    try:
        if PID_FILE.read_bytes() == record:
            PID_FILE.unlink()
    except FileNotFoundError:
        pass


def call(action, key=None):
    # Fixed loopback destination, no proxy or HTTP redirects.
    conn = HTTPConnection(HOST, PORT, timeout=1.5)
    headers = {"X-Workbench": "1"}
    if key:
        headers["X-Workbench-Key"] = key
    try:
        conn.request("POST" if key else "GET", "/api/" + action, headers=headers)
        response = conn.getresponse()
        if response.status == 409:
            raise RuntimeError("Workbench busy or already stopping. Retry after the task completes.")
        if response.status != 200:
            raise RuntimeError("Port 8765 did not accept the Workbench request. No process was killed.")
        return json.loads(response.read(1024))
    except (OSError, HTTPException, ValueError) as e:
        raise RuntimeError("Cannot verify Workbench on port 8765. Refusing to proceed.") from e
    finally:
        conn.close()


def bind(sock):
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((HOST, PORT))


def running():
    try:
        raw = PID_FILE.read_bytes()
    except FileNotFoundError:
        raw = None
    # Windows can retry a refused loopback connection for several seconds.
    # Only discard a stale record while we exclusively hold the free port.
    with socket.socket() as probe:
        try:
            bind(probe)
        except OSError:
            pass
        else:
            if raw is not None:
                remove(raw)
            return None
    info = call("status")
    try:
        record = json.loads(raw or "{}")
    except ValueError:
        record = None
    if not (
        isinstance(record, dict)
        and record.get("project") == str(ROOT)
        and isinstance(record.get("key"), str)
        and isinstance(info, dict)
        and info.get("pid") == record.get("pid")
        and info.get("identity") == identity(record)
    ):
        raise RuntimeError(
            "Port 8765 or PID record belongs to an unverified instance. No action taken."
        )
    return record
