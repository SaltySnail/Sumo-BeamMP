"""Puts an arena from this repo on a test server and makes the test bot an admin for a while, for run-test.ps1.

deploy.ps1 never overwrites the server's Data folder, so a new arena has to be copied there by hand. Everything this
changes is first copied to the backup folder.

    python tools/movertestbed/install_arena.py install <Data folder> <arena> <backup folder>
    python tools/movertestbed/install_arena.py admins-add <Data folder> <backup folder> <name>...
    python tools/movertestbed/install_arena.py admins-remove <Data folder> <backup folder>

admins-remove takes back exactly the names admins-add added (saved in the backup folder). When settings.json is still
the file admins-add wrote, it gets its old bytes back; when someone changed it since, only those names are removed.
"""
import json
import shutil
import sys
from pathlib import Path

REPO_DATA = Path(__file__).resolve().parents[2] / "Server/Sumo/Data"


def read_json(path):
    raw = path.read_text(encoding="utf-8-sig")
    indent = next((len(line) - len(line.lstrip()) for line in raw.splitlines()[1:] if line.strip()), None) if "\n" in raw.strip() else None
    return json.loads(raw), indent


def write_json(path, data, indent):
    path.write_text(json.dumps(data, indent=indent, separators=None if indent else (",", ":")) + ("\n" if indent else ""), encoding="utf-8")


def backup(path, folder):
    """Copies a file or folder into the backup folder once: the first copy is the one from before the test"""
    target = folder / path.name
    if target.exists() or not path.exists():
        return
    folder.mkdir(parents=True, exist_ok=True)
    if path.is_dir():
        shutil.copytree(path, target)
    else:
        shutil.copy2(path, target)


def install(data, arena, folder):
    source = REPO_DATA / "arenas" / arena
    repo_arenas, _ = read_json(REPO_DATA / "arenas.json")
    if not (source / "moving.json").exists() or arena not in repo_arenas:
        sys.exit(f"{arena} has no moving.json or no entry in {REPO_DATA / 'arenas.json'}")
    target = data / "arenas" / arena
    changed = []
    backup(data / "arenas.json", folder)
    if target.exists():
        backup(target, folder / "arenas")
    target.mkdir(parents=True, exist_ok=True)
    for file in source.iterdir():
        if file.is_file() and (not (target / file.name).exists() or (target / file.name).read_bytes() != file.read_bytes()):
            shutil.copy2(file, target / file.name)
            changed.append(f"arenas/{arena}/{file.name}")
    arenas, indent = read_json(data / "arenas.json")
    if arenas.get(arena) != repo_arenas[arena]:
        arenas[arena] = repo_arenas[arena]
        write_json(data / "arenas.json", arenas, indent)
        changed.append(f"arenas.json entry {arena}")
    print("installed: " + (", ".join(changed) if changed else "nothing changed"))


def admins_add(data, folder, names):
    path = data / "settings.json"
    backup(path, folder)
    settings, indent = read_json(path)
    admins = settings.get("admins") if isinstance(settings.get("admins"), list) else []
    added = [name for name in names if name not in admins]
    if not added:
        print("admins: nothing to add")
        return
    settings["admins"] = admins + added
    write_json(path, settings, indent)
    (folder / "admins-added.json").write_text(json.dumps({"names": added, "written": path.read_text(encoding="utf-8")}), encoding="utf-8")
    print("admins added: " + ", ".join(added))


def admins_remove(data, folder):
    note = folder / "admins-added.json"
    if not note.exists():
        print("admins: nothing to remove")
        return
    added = json.loads(note.read_text(encoding="utf-8"))
    path = data / "settings.json"
    if path.read_text(encoding="utf-8") == added["written"] and (folder / "settings.json").exists():
        shutil.copy2(folder / "settings.json", path)
    else:
        settings, indent = read_json(path)
        settings["admins"] = [name for name in settings.get("admins", []) if name not in added["names"]]
        write_json(path, settings, indent)
    note.unlink()
    print("admins removed: " + ", ".join(added["names"]))


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    command, data, rest = sys.argv[1], Path(sys.argv[2]), sys.argv[3:]
    if command == "install" and len(rest) == 2:
        install(data, rest[0], Path(rest[1]))
    elif command == "admins-add" and len(rest) >= 2:
        admins_add(data, Path(rest[0]), rest[1:])
    elif command == "admins-remove" and len(rest) == 1:
        admins_remove(data, Path(rest[0]))
    else:
        sys.exit(__doc__)
