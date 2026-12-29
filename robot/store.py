"""store.py - the robot's notebook on the Mac's disk.

  store.doc("memory", [])   a live list or dict that belongs to that name; change it, then call store.save("memory")
  store.log("joke", "...")  one line in the robot's diary; store.day() gives today's lines back
  store.now()               the local time (tests can replace it)

Everything is a plain JSON file in robot/data, readable only by this Mac user. Before the first change of a day, yesterday's
version of the file is kept in data/backups for two weeks, so a mistake can be undone.
"""
import datetime as dt
import json
import os
import shutil
import threading
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ZONE = ZoneInfo(os.environ.get("BEEP_TZ", "America/New_York"))
KEEP_DAYS = 14


class Store:
    def __init__(self, folder=None):
        self.folder = Path(folder or os.environ.get("ROBOT_DATA") or HERE / "data")
        self.folder.mkdir(parents=True, exist_ok=True)
        os.chmod(self.folder, 0o700)
        self.docs, self.lock = {}, threading.RLock()

    def now(self):
        return dt.datetime.now(ZONE)

    def path(self, name):
        if not name.replace("-", "").replace("_", "").isalnum():
            raise ValueError("bad document name")
        return self.folder / (name + ".json")

    def doc(self, name, default=None):
        with self.lock:
            if name not in self.docs:
                path = self.path(name)
                value = None
                if path.exists():
                    try:
                        value = json.loads(path.read_text("utf-8"))
                    except ValueError:                      # damaged file: set it aside, never overwrite it
                        path.replace(path.with_suffix(".damaged-%d.json" % int(self.now().timestamp())))
                self.docs[name] = value if value is not None else ({} if default is None else default)
            return self.docs[name]

    def save(self, name):
        with self.lock:
            path = self.path(name)
            self._keep_old(path)
            part = path.with_suffix(".part")
            with open(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
                json.dump(self.docs[name], f, ensure_ascii=False, indent=1)
            os.replace(part, path)

    def _keep_old(self, path):
        day = self.folder / "backups" / self.now().strftime("%Y-%m-%d")
        if not path.exists() or (day / path.name).exists():
            return
        day.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, day / path.name)
        for old in sorted((self.folder / "backups").iterdir())[:-KEEP_DAYS]:
            shutil.rmtree(old, ignore_errors=True)

    # ---------------------------------------------------------------- the diary
    def log(self, kind, text="", **more):
        """Write one line in the diary: what the robot did or heard. Keep it short."""
        now = self.now()
        line = {"at": now.isoformat(timespec="seconds"), "kind": kind, "text": str(text)[:300], **more}
        with self.lock:
            path = self.folder / "diary" / (now.strftime("%Y-%m-%d") + ".jsonl")
            path.parent.mkdir(exist_ok=True)
            with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a", encoding="utf-8") as f:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
        return line

    def day(self, days_ago=0):
        """The diary lines of one day, oldest first."""
        path = self.folder / "diary" / ((self.now() - dt.timedelta(days=days_ago)).strftime("%Y-%m-%d") + ".jsonl")
        if not path.exists():
            return []
        lines = []
        for raw in path.read_text("utf-8").splitlines():
            try:
                lines.append(json.loads(raw))
            except ValueError:
                pass
        return lines
