"""Adds arenas from other Data folders to Server/Sumo/Data/arenas.json: python tools/moving/merge.py <name>=<arenas.json> ..."""
import json
import sys
from pathlib import Path

path = Path(__file__).resolve().parents[2] / "Server/Sumo/Data/arenas.json"
raw = path.read_text(encoding="utf-8")
arenas = json.loads(raw)
for argument in sys.argv[1:]:
    name, source = argument.split("=", 1)
    arenas[name] = json.loads(Path(source).read_text(encoding="utf-8"))[name]
indent = next((len(l) - len(l.lstrip()) for l in raw.splitlines()[1:] if l.strip()), None) if "\n" in raw.strip() else None
path.write_text(json.dumps(arenas, indent=indent, separators=None if indent else (",", ":")), encoding="utf-8")
