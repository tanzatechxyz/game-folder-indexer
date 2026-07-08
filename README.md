# Game Folder Indexer

Small Docker app that scans a read-only folder mount, stores the top-level folder names as game names, serves a tiny GUI, and exposes the data as JSON.

## Run

```bash
docker run \
  -p 8000:8000 \
  -e SCAN_TIME=03:00 \
  -v /path/to/games:/games:ro \
  -v game-folder-indexer-data:/data \
  ghcr.io/tanzatechxyz/game-folder-indexer:latest
```

Open <http://localhost:8000>.

## API

```bash
curl http://localhost:8000/api/games
curl http://localhost:8000/api/scans
curl -X POST http://localhost:8000/api/scan
```

`/api/games` returns the latest saved scan:

```json
{
  "scanned_at": "2026-07-08T03:00:00",
  "source": "/games",
  "count": 2,
  "games": ["Doom", "Zelda"]
}
```

## Config

- `GAMES_DIR`: folder to scan, defaults to `/games`
- `DATA_DIR`: where SQLite data is saved, defaults to `/data`
- `SCAN_TIME`: daily scan time in container local time, defaults to `03:00`
- `PORT`: web/API port, defaults to `8000`

## Build Locally

```bash
python test_app.py
docker build -t game-folder-indexer .
```

## GitHub Package

Pushing to `main` runs `.github/workflows/publish.yml` and publishes:

```text
ghcr.io/tanzatechxyz/game-folder-indexer:latest
ghcr.io/tanzatechxyz/game-folder-indexer:sha-<commit>
```
