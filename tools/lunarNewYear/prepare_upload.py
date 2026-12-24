"""Prepares adding only the Lunar New Year arenas to a server, leaving its other files and settings as they are.

Reads the server's Resources folder and writes the changed files to a staging folder. Never writes to the server.
python tools/lunarNewYear/prepare_upload.py <server Resources folder> <empty staging folder>
"""
import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARENAS = ("LanternTemple", "DragonRing")
resources, staging = Path(sys.argv[1]), Path(sys.argv[2])
if staging.exists() and any(staging.iterdir()):
    raise SystemExit(f"{staging} is not empty")

# client mod: the live zip plus the new files
live_zip, new_zip = resources / "Client/SumoGamemode.zip", staging / "Client/SumoGamemode.zip"
new_zip.parent.mkdir(parents=True, exist_ok=True)
shutil.copyfile(live_zip, new_zip)
client = ROOT / "Client"
files = [p for p in client.rglob("*") if p.is_file() and (
    "LunarNewYearAssets" in p.parts or "lunarNewYear" in p.parts or p.name.startswith("lny_"))]
with zipfile.ZipFile(live_zip) as z:
    before = {i.filename: i.CRC for i in z.infolist()}
clash = [p for p in files if p.relative_to(client).as_posix() in before]
if clash:
    raise SystemExit(f"Already on the server: {clash[:3]}")
with zipfile.ZipFile(new_zip, "a", zipfile.ZIP_DEFLATED) as z:
    for p in files:
        z.write(p, p.relative_to(client).as_posix())
with zipfile.ZipFile(new_zip) as z:
    if z.testzip():
        raise SystemExit("The new zip is damaged")
    after = {i.filename: i.CRC for i in z.infolist()}
assert {k: after.get(k) for k in before} == before and len(after) == len(before) + len(files)

# server data: the live arenas.json plus the new arenas
data = Path("Server/Sumo/Data")
live = json.loads((resources / data / "arenas.json").read_text(encoding="utf-8"))
repo = json.loads((ROOT / data / "arenas.json").read_text(encoding="utf-8"))
if any(a in live for a in ARENAS):
    raise SystemExit("The server already has these arenas")
merged = {**live, **{a: repo[a] for a in ARENAS}}
(staging / data).mkdir(parents=True)
(staging / data / "arenas.json").write_text(json.dumps(merged, indent=4), encoding="utf-8")
assert {k: v for k, v in json.loads((staging / data / "arenas.json").read_text(encoding="utf-8")).items() if k in live} == live
for a in ARENAS:
    shutil.copytree(ROOT / data / "arenas" / a, staging / data / "arenas" / a)

print(f"Client zip: {len(before)} entries kept, {len(files)} added, {live_zip.stat().st_size / 1e6:.1f} -> {new_zip.stat().st_size / 1e6:.1f} MB")
print(f"Arenas: {len(live)} kept, added {', '.join(ARENAS)}")
