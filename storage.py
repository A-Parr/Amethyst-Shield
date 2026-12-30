import sqlite3
from pathlib import Path
from datetime import datetime, timezone

class Cases:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild TEXT NOT NULL, target TEXT NOT NULL, moderator TEXT NOT NULL,
            action TEXT NOT NULL, reason TEXT NOT NULL, duration INTEGER,
            created TEXT NOT NULL, status TEXT NOT NULL, note TEXT NOT NULL DEFAULT ''
        )""")
        self.db.commit()

    def start(self, guild, target, moderator, action, reason, duration=None):
        with self.db:
            cur = self.db.execute(
                "INSERT INTO cases (guild,target,moderator,action,reason,duration,created,status) VALUES (?,?,?,?,?,?,?,?)",
                (str(guild),str(target),str(moderator),action,reason,duration,datetime.now(timezone.utc).isoformat(timespec="seconds"),"pending"))
            return cur.lastrowid

    def finish(self, case, status, note=""):
        with self.db:
            self.db.execute("UPDATE cases SET status=?,note=? WHERE id=?", (status,note,case))

    def get(self, guild, case):
        return self.db.execute("SELECT * FROM cases WHERE guild=? AND id=?", (str(guild),case)).fetchone()

    def history(self, guild, target, page=1):
        return self.db.execute("SELECT * FROM cases WHERE guild=? AND target=? ORDER BY id DESC LIMIT 5 OFFSET ?", (str(guild),str(target),(page-1)*5)).fetchall()
