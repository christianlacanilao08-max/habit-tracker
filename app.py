#!/usr/bin/env python3
"""Habit tracker backend.

Zero-dependency JSON API built on http.server, persisted to habits.json
next to this file.

Endpoints:
  GET    /api/habits              list all habits (+ derived stats)
  POST   /api/habits              create a habit {"name": "..."}
  POST   /api/habits/<id>/toggle  toggle completion for today
  DELETE /api/habits/<id>         delete a habit
  GET    /api/health              liveness probe
"""

import json
import os
import re
import threading
import uuid
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "5000"))

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "habits.json")

_LOCK = threading.RLock()

# ---------------------------------------------------------------- persistence


def _empty_store():
    return {"habits": []}


def _read_store():
    """Read habits.json, tolerating missing/corrupt files."""
    with _LOCK:
        if not os.path.exists(DATA_FILE):
            return _empty_store()
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError, ValueError):
            return _empty_store()
        if not isinstance(data, dict) or not isinstance(data.get("habits"), list):
            return _empty_store()
        return data


def _write_store(store):
    """Atomically persist the store so a crash can't truncate habits.json."""
    with _LOCK:
        tmp = DATA_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(store, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp, DATA_FILE)


# ---------------------------------------------------------------- domain logic


def _today_iso():
    return date.today().isoformat()


def _clean_name(raw):
    if not isinstance(raw, str):
        return ""
    name = re.sub(r"\s+", " ", raw).strip()
    return name[:80]


def _normalize_habit(habit):
    """Coerce a stored record into the shape the API promises."""
    return {
        "id": str(habit.get("id") or uuid.uuid4().hex[:12]),
        "name": _clean_name(habit.get("name")) or "Untitled habit",
        "createdAt": habit.get("createdAt") or _today_iso(),
        "completions": [
            c for c in habit.get("completions", []) if isinstance(c, str)
        ],
    }


def _decorate(habit):
    """Attach derived stats the frontend renders."""
    completions = set(habit["completions"])
    today = _today_iso()
    return {
        **habit,
        "doneToday": today in completions,
        "streak": _current_streak(completions, today),
        "total": len(completions),
        "last7": _last_seven(completions, today),
    }


def _last_seven(completions, today):
    """Seven (date, done) pairs ending today, oldest first."""
    today_date = date.fromisoformat(today)
    out = []
    for offset in range(6, -1, -1):
        day = (today_date - timedelta(days=offset)).isoformat()
        out.append({"date": day, "done": day in completions})
    return out


def _current_streak(completions, today):
    """Count consecutive days ending today (or yesterday if today isn't done)."""
    today_date = date.fromisoformat(today)
    cursor = today_date
    # A streak stays alive if today isn't logged yet but yesterday was.
    if today not in completions:
        cursor = today_date - timedelta(days=1)
        if cursor.isoformat() not in completions:
            return 0
    streak = 0
    while cursor.isoformat() in completions:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


# ---------------------------------------------------------------- API handlers


def api_list():
    store = _read_store()
    habits = [_decorate(_normalize_habit(h)) for h in store["habits"]]
    habits.sort(key=lambda h: (h["createdAt"], h["name"]))
    return {"habits": habits, "today": _today_iso()}


def api_create(payload):
    if not isinstance(payload, dict):
        return 400, {"error": "Request body must be a JSON object."}
    name = _clean_name(payload.get("name"))
    if not name:
        return 400, {"error": "Habit name is required."}
    with _LOCK:
        store = _read_store()
        if len(store["habits"]) >= 200:
            return 409, {"error": "Habit limit reached (200)."}
        lowered = name.lower()
        for existing in store["habits"]:
            if _clean_name(existing.get("name")).lower() == lowered:
                return 409, {"error": "You already track a habit with that name."}
        habit = _normalize_habit(
            {
                "id": uuid.uuid4().hex[:12],
                "name": name,
                "createdAt": _today_iso(),
                "completions": [],
            }
        )
        store["habits"].append(habit)
        _write_store(store)
    return 201, {"habit": _decorate(habit)}


def api_toggle(habit_id, payload):
    """Toggle a habit's completion. Optional {"date": "YYYY-MM-DD"}."""
    target = _today_iso()
    if isinstance(payload, dict) and isinstance(payload.get("date"), str):
        try:
            target = date.fromisoformat(payload["date"]).isoformat()
        except ValueError:
            return 400, {"error": "Invalid date; expected YYYY-MM-DD."}
    with _LOCK:
        store = _read_store()
        for idx, raw in enumerate(store["habits"]):
            habit = _normalize_habit(raw)
            if habit["id"] != habit_id:
                continue
            completions = set(habit["completions"])
            if target in completions:
                completions.discard(target)
            else:
                completions.add(target)
            habit["completions"] = sorted(completions)
            store["habits"][idx] = habit
            _write_store(store)
            return 200, {"habit": _decorate(habit)}
    return 404, {"error": "Habit not found."}


def api_delete(habit_id):
    with _LOCK:
        store = _read_store()
        remaining = [
            h for h in store["habits"] if _normalize_habit(h)["id"] != habit_id
        ]
        if len(remaining) == len(store["habits"]):
            return 404, {"error": "Habit not found."}
        store["habits"] = remaining
        _write_store(store)
    return 200, {"deleted": habit_id}


# ---------------------------------------------------------------- HTTP layer


class HabitHandler(BaseHTTPRequestHandler):
    server_version = "HabitTracker/1.0"
    protocol_version = "HTTP/1.1"

    # -- helpers ---------------------------------------------------------

    def _send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_file(self, path, content_type):
        try:
            with open(path, "rb") as fh:
                body = fh.read()
        except OSError:
            self._send_json(404, {"error": "Not found."})
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _read_json(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            return None, "Invalid Content-Length header."
        if length <= 0:
            return {}, None
        if length > 100_000:
            return None, "Request body too large."
        raw = self.rfile.read(length)
        if not raw:
            return {}, None
        try:
            return json.loads(raw.decode("utf-8")), None
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, "Request body is not valid JSON."

    # -- routing ---------------------------------------------------------

    def do_OPTIONS(self):
        self._send_json(204, {})

    def do_GET(self):
        path = urlparse(self.path).path.rstrip("/") or "/"
        if path == "/api/health":
            return self._send_json(200, {"status": "ok", "today": _today_iso()})
        if path == "/api/habits":
            return self._send_json(200, api_list())
        if path == "/habits.json":
            return self._send_json(200, _read_store())

        static = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/index.html": ("index.html", "text/html; charset=utf-8"),
            "/style.css": ("style.css", "text/css; charset=utf-8"),
            "/app.js": ("app.js", "application/javascript; charset=utf-8"),
        }
        if path in static:
            filename, content_type = static[path]
            return self._send_file(os.path.join(BASE_DIR, filename), content_type)
        return self._send_json(404, {"error": "Not found."})

    def do_HEAD(self):
        self.do_GET()

    def do_POST(self):
        path = urlparse(self.path).path.rstrip("/")
        payload, error = self._read_json()
        if error:
            return self._send_json(400, {"error": error})

        if path == "/api/habits":
            status, body = api_create(payload)
            return self._send_json(status, body)

        match = re.fullmatch(r"/api/habits/([A-Za-z0-9_-]+)/toggle", path)
        if match:
            status, body = api_toggle(match.group(1), payload)
            return self._send_json(status, body)

        return self._send_json(404, {"error": "Not found."})

    def do_DELETE(self):
        path = urlparse(self.path).path.rstrip("/")
        match = re.fullmatch(r"/api/habits/([A-Za-z0-9_-]+)", path)
        if match:
            status, body = api_delete(match.group(1))
            return self._send_json(status, body)
        return self._send_json(404, {"error": "Not found."})

    # -- quieter logs ----------------------------------------------------

    def log_message(self, fmt, *args):
        if os.environ.get("HABITS_QUIET"):
            return
        super().log_message(fmt, *args)


def make_server(host=HOST, port=PORT):
    return ThreadingHTTPServer((host, port), HabitHandler)


def main():
    server = make_server()
    print(f"Habit tracker running on http://{HOST}:{PORT}", flush=True)
    print(f"Data file: {DATA_FILE}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
