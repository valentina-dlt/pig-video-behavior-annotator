#!/usr/bin/env python3
"""Local-only PiG Annotator server with durable session and CSV autosaving."""
import csv
import io
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "session_data"
SESSION_PATH = DATA_DIR / "session.json"
CSV_PATH = DATA_DIR / "seizure_details.csv"
MAX_BODY = 20 * 1024 * 1024


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".pig-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PROJECT_DIR), **kwargs)

    def log_message(self, fmt, *args):
        return

    def respond(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?")[0] != "/api/session":
            return super().do_GET()
        if not SESSION_PATH.exists():
            return self.respond(200, {"exists": False})
        try:
            session = json.loads(SESSION_PATH.read_text(encoding="utf-8"))
            return self.respond(200, {"exists": True, "session": session})
        except (OSError, ValueError) as exc:
            return self.respond(500, {"error": "Cannot read session.json: " + str(exc)})

    def do_POST(self):
        if self.path != "/api/session":
            return self.respond(404, {"error": "Unknown endpoint"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > MAX_BODY:
                return self.respond(413, {"error": "Invalid session size"})
            packet = json.loads(self.rfile.read(size))
            session = packet["session"]
            csv_text = packet["csv"]
            if not isinstance(session, dict) or not isinstance(csv_text, str):
                raise ValueError("Expected session object and CSV string")
            if not isinstance(session.get("state", {}).get("events"), list):
                raise ValueError("Missing annotation events")
            parsed = list(csv.reader(io.StringIO(csv_text)))
            if not parsed or "seizure_detected" not in parsed[0]:
                raise ValueError("Missing CSV seizure fields")
            if len(parsed) - 1 != len(session["state"]["events"]):
                raise ValueError("CSV row count does not match session event count")
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            # Preserve the immediately preceding good version before replacement.
            for path in (SESSION_PATH, CSV_PATH):
                if path.exists():
                    shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
            session["savedAt"] = datetime.now(timezone.utc).isoformat()
            atomic_write(CSV_PATH, csv_text.encode("utf-8"))
            atomic_write(SESSION_PATH, (json.dumps(session, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            return self.respond(200, {"saved": True, "savedAt": session["savedAt"],
                                      "csv": str(CSV_PATH), "session": str(SESSION_PATH)})
        except (ValueError, KeyError, TypeError, OSError) as exc:
            return self.respond(400, {"error": str(exc)})


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
