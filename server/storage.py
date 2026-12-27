import logging
import pickle
import sqlite3
from pathlib import Path

from server.rooms import Room


class RoomStore:
    """Keeps every room in one SQLite file, so a restart loses nothing."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.execute("CREATE TABLE IF NOT EXISTS rooms (code TEXT PRIMARY KEY, data BLOB)")

    def load(self) -> dict[str, Room]:
        rooms = {}
        for code, data in self._db.execute("SELECT code, data FROM rooms").fetchall():
            try:
                rooms[code] = pickle.loads(data)
            except Exception:
                # The classes changed since this room was saved.
                logging.exception("Dropping unreadable room %s", code)
                self.delete(code)
        return rooms

    def save(self, room: Room) -> None:
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO rooms VALUES (?, ?)", (room.code, pickle.dumps(room))
            )

    def delete(self, code: str) -> None:
        with self._db:
            self._db.execute("DELETE FROM rooms WHERE code = ?", (code,))

    def close(self) -> None:
        self._db.close()
