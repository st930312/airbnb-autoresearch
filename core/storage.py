import json
import sqlite3
from contextlib import closing
from pathlib import Path

from core.data import sha


class Archive:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS events (
                seq INTEGER PRIMARY KEY, trial TEXT NOT NULL, status TEXT NOT NULL,
                payload TEXT NOT NULL, timestamp TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS state (
                id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL
            );
        """)

    def emit(self, trial, status, payload, *, state=None):
        with self.db:
            self.db.execute("INSERT INTO events(trial,status,payload) VALUES(?,?,?)",
                            (trial, status, json.dumps(payload, allow_nan=False)))
            if state is not None:
                self.db.execute("INSERT OR REPLACE INTO state VALUES(1,?)",
                                (json.dumps(state, allow_nan=False),))

    def events(self):
        return [(trial, status, json.loads(payload)) for trial, status, payload in
                self.db.execute("SELECT trial,status,payload FROM events ORDER BY seq")]

    def cached(self, key):
        for trial, status, payload in reversed(self.events()):
            if status == "completed" and payload.get("cache_key") == key:
                return trial, payload["metrics"]
        return None

    def reconcile(self):
        latest = {trial: (status, payload) for trial, status, payload in self.events()}
        for trial, (status, payload) in latest.items():
            if status == "running":
                self.emit(trial, "interrupted", payload)
        row = self.db.execute("SELECT payload FROM state WHERE id=1").fetchone()
        return json.loads(row[0]) if row else None

    def checkpoint(self, root, name, *, context, artifacts=()):
        if Path(name).name != name or name in {"", ".", ".."}:
            raise ValueError("invalid checkpoint name")
        root.mkdir(parents=True, exist_ok=True)
        destination = root / name
        if destination.exists():
            raise FileExistsError(destination)
        from tempfile import TemporaryDirectory
        from shutil import copyfile

        with TemporaryDirectory(dir=root) as staging:
            snapshot = Path(staging) / "snapshot"
            snapshot.mkdir()
            with closing(sqlite3.connect(snapshot / "archive.sqlite")) as target:
                self.db.backup(target)
            for source in artifacts:
                target = snapshot / source.name
                if target.exists() or source.name == "manifest.json":
                    raise ValueError("conflicting checkpoint artifact name")
                copyfile(source, target)
            manifest = {"context": context, "files": {p.name: sha(p) for p in snapshot.iterdir()}}
            (snapshot / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
            verify(snapshot, context)
            snapshot.rename(destination)
        return destination


def verify(path, context):
    manifest = json.loads((path / "manifest.json").read_text())
    files = {p.name: sha(p) for p in path.iterdir() if p.name != "manifest.json"}
    if manifest["context"] != context or manifest["files"] != files:
        raise ValueError("checkpoint fingerprint or file digest mismatch")
    uri = (path / "archive.sqlite").resolve().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("checkpoint SQLite integrity failure")
    return manifest
