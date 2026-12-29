"""Builds the client mod as a core zip plus asset-pack zips, each under the server's upload limit.

The split is set in tools/assetPacks.json. All the zips go to the server's Resources/Client folder.

    python tools/build_packs.py [--out export/Client] [--force] [--plan] [--unused]

--out     folder for the zips (default export/Client). A pack whose files did not change is not rebuilt,
          and the zips are byte-for-byte the same for the same files, so players only download what changed.
--force   rebuild every zip.
--plan    only print which zip gets how much, without writing anything.
--unused  list the art files nothing references (models, textures) and exit.

Exits with an error when a zip is limitMB or larger, or when an asset that an arena prefab, lua file or
material references is in no zip.
"""
import argparse
import fnmatch
import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLIENT = ROOT / "Client"
SERVER = ROOT / "Server" / "Sumo"
CONFIG = Path(__file__).resolve().parent / "assetPacks.json"
STATE_FILE = ".assetPacks-state.json"
IMAGE_EXT = re.compile(r"\.(png|dds|jpg|jpeg|tga)$", re.I)
ZIP_DATE = (2020, 1, 1, 0, 0, 0)
MODELS_FILE = "art/sumoModels.json"  # made here, in the core zip: SumoModelCache.lua finds out with it which models changed


def load_config(path=CONFIG):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def client_files(client=CLIENT):
    return sorted(p.relative_to(client).as_posix() for p in client.rglob("*") if p.is_file())


def pattern_regex(pattern):
    """art/*.dae: * stays inside one folder; levels/**/x: ** spans folders."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out + "$", re.I)


def stem(path):
    """Texture key: lowercase path without leading slash or image extension (BeamNG finds x.dds for x.png)."""
    return IMAGE_EXT.sub("", path.strip().lstrip("/").replace("\\", "/").lower())


def read_text(path):
    return Path(path).read_text(encoding="utf-8", errors="replace")


def loads_lenient(text):
    """BeamNG's JSON reader accepts trailing commas and // comments."""
    try:
        return json.loads(text)
    except ValueError:
        text = re.sub(r'^\s*//.*$', "", text, flags=re.M)
        return json.loads(re.sub(r",(\s*[}\]])", r"\1", text))


def load_materials(client, files):
    """material name -> set of texture keys, and materials file -> set of texture keys."""
    by_name, by_file = {}, {}
    for f in files:
        if not f.lower().endswith("materials.json"):
            continue
        try:
            data = loads_lenient(read_text(client / f))
        except ValueError:
            print(f"warning: {f} is not valid JSON, its textures are not counted", file=sys.stderr)
            continue
        file_tex = by_file.setdefault(f, set())
        for key, mat in data.items():
            if not isinstance(mat, dict):
                continue
            tex = {stem(t) for t in re.findall(r'"([^"]*\.(?:png|dds|jpg|jpeg|tga)|/?art/[^"]+)"', json.dumps(mat), re.I)}
            file_tex |= tex
            for name in {key, mat.get("name"), mat.get("mapTo")}:
                if isinstance(name, str):
                    by_name.setdefault(name, set()).update(tex)
    return by_name, by_file


def dae_info(path):
    """Material names and image file names used by a Collada model."""
    text = read_text(path)
    names = set()
    for tag in re.findall(r"<material\b[^>]*>", text):
        for attr in ("id", "name"):
            m = re.search(rf'\b{attr}="([^"]+)"', tag)
            if m:
                names.add(re.sub(r"-material$", "", m.group(1)))
    names |= {re.sub(r"-material$", "", s) for s in re.findall(r'<instance_material[^>]*symbol="([^"]+)"', text)}
    images = {stem(re.split(r"[\\/]", p)[-1]) for p in re.findall(r"<init_from>\s*([^<]+?)\s*</init_from>", text)}
    return names, images


def asset_references(client=CLIENT, server=SERVER, files=None):
    """Paths under art/ that arena prefabs, server data, lua, ui and json files point at (lowercase, no leading /)."""
    files = files if files is not None else client_files(client)
    sources = [p for p in server.rglob("*") if p.is_file() and p.suffix.lower() in (".json", ".lua")]
    sources += [client / f for f in files if re.search(r"\.(lua|js|html|jbeam|prefab|json)$", f, re.I)
                and not f.lower().endswith("materials.json")]
    refs = {}
    for src in sources:
        for ref in re.findall(r"""["'](/?art/[^"'\s]+\.[A-Za-z0-9]+)["']""", read_text(src)):
            refs.setdefault(ref.lstrip("/").lower(), src)
    return refs


class Plan:
    def __init__(self, config=None, client=CLIENT, server=SERVER):
        self.config = config or load_config()
        self.client, self.server = Path(client), Path(server)
        self.files = client_files(self.client)
        self.core = self.config["core"]
        self.shared = self.config["sharedMaterials"]
        self.rules = [(self.core, [pattern_regex(p) for p in self.config["coreFiles"]])]
        self.rules += [(p["zip"], [pattern_regex(x) for x in p["files"]]) for p in self.config["packs"]]
        self.zip_of = {}
        materials_folder = self.config["materialsFolder"].lower()
        self.textures = [f for f in self.files if f.lower().startswith(materials_folder)]
        for f in self.files:
            if f.lower().startswith(materials_folder):
                continue
            self.zip_of[f] = next((z for z, pats in self.rules if any(p.match(f) for p in pats)), self.core)
        self._place_textures()

    def _place_textures(self):
        by_name, by_file = load_materials(self.client, self.files)
        users = {}  # texture key -> zips whose models or vehicles use it

        def use(key, zip_name):
            users.setdefault(key, set()).add(zip_name)

        by_base = {}
        for f in self.textures:
            by_base.setdefault(stem(f.rsplit("/", 1)[-1]), set()).add(stem(f))
        for f in self.files:
            if f.lower().endswith(".dae"):
                names, images = dae_info(self.client / f)
                for n in names:
                    for key in by_name.get(n, ()):
                        use(key, self.zip_of[f])
                for img in images:
                    for key in by_base.get(img, ()):
                        use(key, self.zip_of[f])
            elif f.lower().startswith("vehicles/") and f.lower().endswith("materials.json"):
                for key in by_file.get(f, ()):
                    use(key, self.zip_of[f])
        for f, keys in by_file.items():  # textures no model uses: where their materials file is
            for key in keys:
                if key not in users:
                    users.setdefault(("fallback", key), set()).add(self.zip_of[f])
        for f in self.textures:
            key = stem(f)
            zips = users.get(key) or users.get(("fallback", key)) or set()
            self.zip_of[f] = next(iter(zips)) if len(zips) == 1 else self.shared

    def zips(self):
        out = {}
        for f in self.files:
            out.setdefault(self.zip_of[f], []).append(f)
        return dict(sorted(out.items(), key=lambda kv: (kv[0] != self.core, kv[0])))

    def unused(self):
        """Models no arena or lua references, and textures no material of a referenced model or vehicle uses."""
        refs = asset_references(self.client, self.server, self.files)
        by_name, by_file = load_materials(self.client, self.files)
        used = set(map(stem, refs))
        daes = [f for f in self.files if f.lower().endswith(".dae")]
        # vehicle meshes are found by their mesh names (jbeam flexbodies), not by path: only art/ models count
        unused_models = [f for f in daes if f.lower().startswith("art/")
                         and f.lower() not in refs and f.lower()[:-4] + ".cdae" not in refs]
        by_base = {stem(f.rsplit("/", 1)[-1]): stem(f) for f in self.textures}
        for f in daes:
            if f in unused_models:
                continue
            names, images = dae_info(self.client / f)
            for n in names:
                used |= by_name.get(n, set())
            used |= {by_base[i] for i in images if i in by_base}
        for f, keys in by_file.items():
            if f.lower().startswith("vehicles/"):
                used |= keys
        unused_textures = [f for f in self.textures if stem(f) not in used]
        return unused_models, unused_textures


def model_list(client, files):
    """The text of MODELS_FILE: a fingerprint of every model in any of the zips."""
    models = {f: hashlib.sha1((client / f).read_bytes()).hexdigest()[:12] for f in sorted(files) if f.lower().endswith(".dae")}
    return json.dumps(models, indent=0)


def content_hash(client, files, made=None):
    h = hashlib.sha1()
    for f, text in sorted((made or {}).items()):
        h.update(f.encode("utf-8") + b"\0" + text.encode("utf-8"))
    for f in files:
        h.update(f.encode("utf-8") + b"\0")
        h.update(hashlib.sha1((client / f).read_bytes()).digest())
    return h.hexdigest()


def write_zip(client, files, target, made=None):
    """made: path -> text of files that are not in the client folder. Same files in, same bytes out: sorted entries, fixed dates, so an unchanged pack keeps its hash."""
    tmp = target.with_name(target.name + ".building")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        made = {f: text.encode("utf-8") for f, text in (made or {}).items()}
        for f in sorted([*files, *made]):
            info = zipfile.ZipInfo(f, ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            info.create_system = 0
            z.writestr(info, made[f] if f in made else (client / f).read_bytes(), compresslevel=6)
    os.replace(tmp, target)


def is_ours(name, config):
    return name.lower() == config["core"].lower() or fnmatch.fnmatch(name.lower(), "sumoassets_*.zip")


def build(out_dir, plan=None, force=False, log=print):
    plan = plan or Plan()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    state_path = out_dir.parent / f".{out_dir.name}{STATE_FILE}"  # beside the folder, so it is never packaged
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    zips = plan.zips()
    new_state = {}
    for name, files in zips.items():
        made = {MODELS_FILE: model_list(plan.client, plan.files)} if name == plan.core else None
        digest = content_hash(plan.client, files, made)
        target = out_dir / name
        if not force and state.get(name) == digest and target.exists():
            log(f"  {name}: unchanged")
        else:
            write_zip(plan.client, files, target, made)
            log(f"  {name}: built")
        new_state[name] = digest
    for old in out_dir.glob("*.zip"):
        if old.name not in zips and is_ours(old.name, plan.config):
            old.unlink()
            log(f"  {old.name}: removed (no longer part of the mod)")
    state_path.write_text(json.dumps(new_state, indent=2), encoding="utf-8")
    return check(out_dir, plan, log=log)


def shown(path):
    path = Path(path)
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()


def check(out_dir, plan=None, log=print):
    """Problems with the zips in out_dir: too big, a Client file missing, or a referenced asset in no zip."""
    plan = plan or Plan()
    limit, warn = plan.config["limitMB"] * 1024 * 1024, plan.config["warnMB"] * 1024 * 1024
    problems, entries = [], {}
    for name in plan.zips():
        path = Path(out_dir) / name
        if not path.exists():
            problems.append(f"{name} was not built")
            continue
        size = path.stat().st_size
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.lower() in entries:
                    problems.append(f"{n} is in both {entries[n.lower()]} and {name}")
                entries.setdefault(n.lower(), name)
        note = ""
        if size >= limit:
            problems.append(f"{name} is {size / 1048576:.1f} MB, the server takes less than {plan.config['limitMB']} MB")
        elif size >= warn:
            note = "  <- close to the limit: move a folder to another pack in tools/assetPacks.json"
        log(f"  {size / 1048576:6.1f} MB  {name}{note}")
    if problems:
        return problems
    missing = [f for f in plan.files if f.lower() not in entries]
    problems += [f"{f} is in no zip" for f in missing[:20]]
    ours = {f.split("/")[1].lower() for f in plan.files if f.lower().startswith("art/") and f.count("/") >= 1}
    for ref, src in sorted(asset_references(plan.client, plan.server, plan.files).items()):
        top = ref.split("/")[1]
        if ref not in entries and top in ours:
            problems.append(f"{ref} (used in {shown(src)}) is in no zip")
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "export" / "Client"))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--unused", action="store_true")
    args = ap.parse_args()
    plan = Plan()
    if args.unused:
        models, textures = plan.unused()
        for title, items in (("Models nothing references", models), ("Textures nothing uses", textures)):
            total = sum((CLIENT / f).stat().st_size for f in items)
            print(f"{title} ({len(items)}, {total / 1048576:.1f} MB):")
            for f in items:
                print(f"  {(CLIENT / f).stat().st_size / 1048576:5.1f} MB  {f}")
        return 0
    if args.plan:
        for name, files in plan.zips().items():
            size = sum((CLIENT / f).stat().st_size for f in files)
            print(f"  {size / 1048576:6.1f} MB unpacked, {len(files):5} files  {name}")
        return 0
    print(f"Building client zips in {args.out}")
    problems = build(args.out, plan, force=args.force)
    for p in problems:
        print(f"ERROR: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
