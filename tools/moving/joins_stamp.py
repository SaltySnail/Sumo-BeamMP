"""Which version of an arena's files joins.py approved: joins_passed.json has a stamp per arena, tests/movingJoins_test.py compares it.
A changed arena has another stamp, so the check has to run again before the tests pass."""
import hashlib
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARENAS = ROOT / "Server/Sumo/Data/arenas"
PASSED = Path(__file__).with_name("joins_passed.json")


def drives_on(arena):
    """The parts of moving.json that cars can touch"""
    parts = json.loads((ARENAS / arena / "moving.json").read_text(encoding="utf-8"))["parts"]
    return [p for p in parts if not p.get("decor")]


def files(arena):
    folder, art = ARENAS / arena, set()
    for line in (folder / "obstacles.prefab.json").read_text(encoding="utf-8").splitlines():
        thing = json.loads(line) if line.strip() else {}
        shape = thing.get("shapeName", "")
        if thing.get("collisionType", "Collision Mesh") != "None" and shape:
            art.add(ROOT / "Client" / shape.lstrip("/"))
    for part in drives_on(arena):
        if part.get("model"):
            art.add(ROOT / "Client/vehicles" / part["model"] / (part["model"] + ".jbeam"))
    return [folder / "obstacles.prefab.json", folder / "moving.json", *sorted(p for p in art if p.exists())]


def stamp(arena):
    found = hashlib.sha1()
    for file in files(arena):
        found.update(file.name.encode() + b"\n" + file.read_bytes().replace(b"\r\n", b"\n"))  # git may change the line ends
    return found.hexdigest()[:16]


def approve(arena, good):
    lock = PASSED.with_suffix(".lock")
    for _ in range(200):  # another arena can be checked at the same time
        try:
            os.mkdir(lock)
            break
        except FileExistsError:
            time.sleep(0.05)
    try:
        passed = json.loads(PASSED.read_text(encoding="utf-8")) if PASSED.exists() else {}
        if good:
            passed[arena] = stamp(arena)
        else:
            passed.pop(arena, None)
        PASSED.write_text(json.dumps(passed, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    finally:
        os.rmdir(lock)
