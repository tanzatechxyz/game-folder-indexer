#!/usr/bin/env python3
import json
import os
import sqlite3
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

GAMES_DIR = Path(os.environ.get("GAMES_DIR", "/games"))
DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
DB_PATH = Path(os.environ.get("DB_PATH", DATA_DIR / "games.sqlite"))
SCAN_TIME = os.environ.get("SCAN_TIME", "03:00")
PORT = int(os.environ.get("PORT", "8000"))


def init_db(db_path=DB_PATH):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS scans ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "scanned_at TEXT NOT NULL, "
            "source TEXT NOT NULL, "
            "game_count INTEGER NOT NULL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS games ("
            "scan_id INTEGER NOT NULL, "
            "name TEXT NOT NULL, "
            "FOREIGN KEY(scan_id) REFERENCES scans(id))"
        )


def scan_games(root=GAMES_DIR):
    if not root.exists():
        raise FileNotFoundError(f"{root} does not exist")
    if not root.is_dir():
        raise NotADirectoryError(f"{root} is not a directory")
    return sorted(
        [path.name for path in root.iterdir() if path.is_dir() and not path.name.startswith(".")],
        key=str.casefold,
    )


def save_snapshot(names, root=GAMES_DIR, db_path=DB_PATH):
    init_db(db_path)
    scanned_at = datetime.now().isoformat(timespec="seconds")
    with sqlite3.connect(db_path) as db:
        cursor = db.execute(
            "INSERT INTO scans (scanned_at, source, game_count) VALUES (?, ?, ?)",
            (scanned_at, str(root), len(names)),
        )
        scan_id = cursor.lastrowid
        db.executemany(
            "INSERT INTO games (scan_id, name) VALUES (?, ?)",
            [(scan_id, name) for name in names],
        )
    return {"scanned_at": scanned_at, "source": str(root), "count": len(names), "games": names}


def run_scan(root=GAMES_DIR, db_path=DB_PATH):
    return save_snapshot(scan_games(root), root, db_path)


def latest_snapshot(db_path=DB_PATH):
    init_db(db_path)
    with sqlite3.connect(db_path) as db:
        db.row_factory = sqlite3.Row
        scan = db.execute("SELECT * FROM scans ORDER BY id DESC LIMIT 1").fetchone()
        if not scan:
            return {"scanned_at": None, "source": str(GAMES_DIR), "count": 0, "games": []}
        rows = db.execute(
            "SELECT name FROM games WHERE scan_id = ? ORDER BY name COLLATE NOCASE",
            (scan["id"],),
        ).fetchall()
    return {
        "scanned_at": scan["scanned_at"],
        "source": scan["source"],
        "count": scan["game_count"],
        "games": [row["name"] for row in rows],
    }


def recent_scans(db_path=DB_PATH, limit=20):
    init_db(db_path)
    with sqlite3.connect(db_path) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT scanned_at, source, game_count FROM scans ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def seconds_until_next_scan(scan_time=SCAN_TIME):
    try:
        hour, minute = [int(part) for part in scan_time.split(":", 1)]
        target = datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)
    except ValueError:
        # ponytail: invalid config falls back to a boring 3am scan.
        target = datetime.now().replace(hour=3, minute=0, second=0, microsecond=0)
    if target <= datetime.now():
        target += timedelta(days=1)
    return max(1, int((target - datetime.now()).total_seconds()))


def scheduler():
    while True:
        time.sleep(seconds_until_next_scan())
        try:
            snapshot = run_scan()
            print(f"scanned {snapshot['count']} games at {snapshot['scanned_at']}", flush=True)
        except Exception as error:
            print(f"scan failed: {error}", flush=True)


HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Game Folder Indexer</title>
  <style>
    :root { color-scheme: light dark; font-family: system-ui, -apple-system, Segoe UI, sans-serif; }
    body { margin: 0; background: #f4f6f8; color: #1f2933; }
    main { max-width: 820px; margin: 0 auto; padding: 28px 18px; }
    header { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
    h1 { font-size: 1.6rem; margin: 0; }
    button { border: 0; border-radius: 6px; padding: 10px 14px; background: #2457c5; color: white; font-weight: 650; cursor: pointer; }
    button:disabled { opacity: .6; cursor: wait; }
    .meta { margin: 14px 0 18px; color: #52606d; }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 8px; }
    .game { background: white; border: 1px solid #d9e2ec; border-radius: 6px; padding: 10px 12px; overflow-wrap: anywhere; }
    .empty { padding: 24px 0; color: #52606d; }
    @media (prefers-color-scheme: dark) {
      body { background: #111827; color: #e5e7eb; }
      .meta, .empty { color: #9ca3af; }
      .game { background: #1f2937; border-color: #374151; }
      button { background: #5b8cff; color: #07111f; }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <h1>Game Folder Indexer</h1>
      <button id="scan">Scan now</button>
    </header>
    <p class="meta" id="meta">Loading...</p>
    <section class="grid" id="games"></section>
  </main>
  <script>
    const meta = document.querySelector("#meta");
    const games = document.querySelector("#games");
    const scan = document.querySelector("#scan");

    async function load() {
      const data = await fetch("/api/games").then(r => r.json());
      meta.textContent = data.scanned_at
        ? `${data.count} games, last scanned ${new Date(data.scanned_at).toLocaleString()}`
        : "No scan saved yet.";
      games.innerHTML = data.games.length
        ? data.games.map(name => `<div class="game"></div>`).join("")
        : `<div class="empty">No game folders found.</div>`;
      [...games.querySelectorAll(".game")].forEach((node, index) => node.textContent = data.games[index]);
    }

    scan.addEventListener("click", async () => {
      scan.disabled = true;
      try {
        await fetch("/api/scan", { method: "POST" });
        await load();
      } finally {
        scan.disabled = false;
      }
    });
    load().catch(error => meta.textContent = error.message);
  </script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            self.send(200, "text/html; charset=utf-8", HTML)
        elif path == "/api/games":
            self.json(200, latest_snapshot())
        elif path == "/api/scans":
            self.json(200, {"scans": recent_scans()})
        elif path == "/health":
            self.json(200, {"ok": True})
        else:
            self.json(404, {"error": "not found"})

    def do_POST(self):
        if urlparse(self.path).path != "/api/scan":
            self.json(404, {"error": "not found"})
            return
        try:
            self.json(200, run_scan())
        except Exception as error:
            self.json(500, {"error": str(error)})

    def send(self, status, content_type, body):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def json(self, status, payload):
        self.send(status, "application/json; charset=utf-8", json.dumps(payload).encode())

    def log_message(self, fmt, *args):
        print(fmt % args, flush=True)


def main():
    init_db()
    try:
        print(f"startup scan: {run_scan()['count']} games", flush=True)
    except Exception as error:
        print(f"startup scan failed: {error}", flush=True)
    threading.Thread(target=scheduler, daemon=True).start()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"listening on :{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
