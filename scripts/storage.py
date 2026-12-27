"""Resolve stable field references against local and configured library roots."""
import json
import os
import re
from pathlib import Path

from sweep import LIBRARY

CONFIG = LIBRARY / "shadow.local.json"
FIELD_ID = re.compile(r"field-[0-9a-f]{12}")


def settings():
    cfg = json.loads(CONFIG.read_text(encoding="utf-8-sig")) if CONFIG.is_file() else {}
    keys = {"studios", "fields", "archives", "curiosities", "collection", "curiosities_cli"}
    if not isinstance(cfg, dict) or cfg.keys() - keys:
        raise ValueError("Unknown settings in shadow.local.json")
    for key in ("fields", "curiosities", "curiosities_cli"):
        value = os.getenv("SHADOW_" + key.upper())
        if value:
            cfg[key] = value
    if not cfg.get("curiosities") and os.getenv("CURIOSITIES_LIBRARY"):
        cfg["curiosities"] = os.environ["CURIOSITIES_LIBRARY"]
    return cfg


def absolute(value):
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise ValueError("Use an absolute directory in shadow.local.json")
    return path.resolve()


class FieldStorage:
    def __init__(self, project, cfg):
        self.project = project
        self.local = project / "runs/fields"
        self.output = absolute(cfg["fields"]) if cfg.get("fields") else self.local
        if not isinstance(cfg.get("archives", []), list):
            raise ValueError("archives must be a list of field directories")
        self.roots = list(dict.fromkeys([self.local, self.output, *map(absolute, cfg.get("archives", []))]))
        self.locations = {}

    def manifests(self):
        self.locations.clear()
        result = []
        for root in self.roots:
            if root == self.local and not root.exists():
                continue
            if not root.is_dir():
                raise ValueError(f"Field directory unavailable: {root}. Check the mount and restart.")
            for folder in root.iterdir():
                if not FIELD_ID.fullmatch(folder.name) or not (folder / "field.json").is_file():
                    continue
                if folder.resolve().parent != root or folder.name in self.locations:
                    raise ValueError(f"Ambiguous field directory: {folder.name}")
                self.locations[folder.name] = folder
                result.append(folder / "field.json")
        return result

    def folder(self, key):
        if key in ("starter","seedplates"):
            return self.local / key
        if not FIELD_ID.fullmatch(key):
            raise ValueError("Invalid field ID")
        return self.locations.get(key, self.output / key)

    def create(self, key):
        if self.output == self.local:
            self.output.mkdir(parents=True, exist_ok=True)
        if not self.output.is_dir():
            raise ValueError("Field destination unavailable. Reconnect storage and retry.")
        if key in self.locations:
            raise ValueError("Field already exists")
        path = self.folder(key)
        path.mkdir()
        return path

    def media(self, ref):
        prefix = "../runs/fields/"
        if ref.startswith(prefix):
            key, *parts = ref[len(prefix):].split("/")
            base = self.folder(key)
            if any(p in ("", ".", "..") or "\\" in p or ":" in p for p in parts):
                raise ValueError("Invalid field path")
            path = base.joinpath(*parts).resolve()
            if not path.is_relative_to(base):
                raise ValueError("Invalid field path")
            return path
        path = (self.project / "field-guide" / ref).resolve()
        if not path.is_relative_to(self.project / "runs"):
            raise ValueError("Expected a studio image")
        return path

    def visible(self, path):
        # Never mount an entire share as a static file directory.
        if path.suffix==".mp4":
            if path.parent.name!="images" or path.name not in ("compare.mp4","ltx.mp4","h3.mp4"):
                return False
        elif path.suffix not in {".png", ".json", ".jpg"} or path.parent.name not in {"images","metadata","noise","inputs"}:
            return False
        folder = path.parent.parent
        return (folder.name in ("starter","seedplates") or FIELD_ID.fullmatch(folder.name)) and folder == self.folder(folder.name)


CONFIGURATION = settings()
STORE = FieldStorage(LIBRARY, CONFIGURATION)
