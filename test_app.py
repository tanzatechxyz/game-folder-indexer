import tempfile
from pathlib import Path

import app


def test_scan_save_and_history():
    with tempfile.TemporaryDirectory() as games, tempfile.TemporaryDirectory() as data:
        root = Path(games)
        (root / "Zelda").mkdir()
        (root / "doom").mkdir()
        (root / ".not-a-game").mkdir()
        (root / "readme.txt").write_text("ignore me")

        db_path = Path(data) / "games.sqlite"
        names = app.scan_games(root)
        assert names == ["doom", "Zelda"]

        app.save_snapshot(names, root, db_path)
        latest = app.latest_snapshot(db_path)
        assert latest["count"] == 2
        assert latest["games"] == ["doom", "Zelda"]
        assert latest["source"] == str(root)

        scans = app.recent_scans(db_path)
        assert len(scans) == 1
        assert scans[0]["game_count"] == 2


def test_next_scan_is_future_seconds():
    assert app.seconds_until_next_scan("03:00") > 0
    assert app.seconds_until_next_scan("bad") > 0


if __name__ == "__main__":
    test_scan_save_and_history()
    test_next_scan_is_future_seconds()
    print("ok")
