"""Calculates what decides a pushing match for a car config, from the game's own part files: weight, size, centre of
gravity, bumper heights, power, thrust, grip and how hard the car is to spin round.

Run from the repo root:
    python tools/car_balance.py                        the Superhero Pack next to the Meme Pack
    python tools/car_balance.py "Space Pack" ...       other classes of allowedConfigs.json
    python tools/car_balance.py --check etk800 etkc    compares weight and power with what the game lists for its own cars

It puts a car together like lua/common/jbeam does (part tree, slot variables, merged sections) and adds up the nodes.
The engine part follows combustionEngine.lua and turbocharger.lua. Nothing here runs the physics: the car stands as drawn,
its springs don't sag, and damage is not calculated. How close it gets is in docs/superhero-pack-balance.md.
"""
import argparse
import copy
import json
import math
import os
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import jbeam  # noqa: E402

DATA = ROOT / "Server/Sumo/Data"
CLIENT = ROOT / "Client"
G = 9.81
FUEL_KG_PER_L = {"gasoline": 0.755, "diesel": 0.85}
RPM = 2 * math.pi / 60
PSI = 6894.757


def game_folder():
    ini = Path(os.environ.get("LOCALAPPDATA", "")) / "BeamNG/BeamNG.drive.ini"
    match = re.search(r"installPath\s*=\s*(.+)", ini.read_text(encoding="utf-8-sig")) if ini.exists() else None
    return Path(os.environ.get("BEAMNG_DIR") or (match[1].strip() if match else ""))


# Reading parts ---------------------------------------------------------------------------------------------------------
class ZipEntry:
    """A file in a zip that reads like a Path, for jbeam.Parts."""

    def __init__(self, archive, name):
        self.archive, self.name = archive, name

    def read_text(self, encoding="utf-8", errors="strict"):
        return self.archive.read(self.name).decode(encoding, errors)

    def __str__(self):
        return f"{self.archive.filename}:{self.name}"


class GameParts(jbeam.Parts):
    """Parts straight from the game's zips (nothing is unpacked to disk), then the mod's own folders over them."""

    def __init__(self, archives, folders=(), base=None):
        super().__init__([], base)
        for archive in archives:
            for name in sorted(n for n in archive.namelist() if n.endswith(".jbeam")):
                self.add(ZipEntry(archive, name))
        for folder in folders:
            for path in sorted(Path(folder).rglob("*.jbeam")):
                self.add(path)

    def add(self, entry):
        for name in dict.fromkeys(jbeam.PART_START.findall(entry.read_text(encoding="utf-8-sig", errors="replace"))):
            self.files.setdefault(name, []).append(entry)


class Game:
    def __init__(self, folder=None):
        self.vehicles = Path(folder or game_folder()) / "content/vehicles"
        self.common = GameParts([zipfile.ZipFile(self.vehicles / "common.zip")])
        self.models = {}

    def parts(self, model):
        if model not in self.models:
            self.models[model] = GameParts([zipfile.ZipFile(self.vehicles / f"{model}.zip")],
                                           [CLIENT / "vehicles/common", CLIENT / "vehicles" / model], self.common)
        return self.models[model]


# Variables and expressions ---------------------------------------------------------------------------------------------
class Number(float):
    """0 is true in Lua."""
    def __bool__(self):
        return True


def case(selector, *options):
    index = (1 if selector else 2) if isinstance(selector, bool) else int(selector)
    return options[index - 1] if 0 < index <= len(options) else None


FUNCTIONS = {"case": case, "min": min, "max": max, "abs": abs, "sqrt": math.sqrt, "floor": math.floor, "ceil": math.ceil,
             "pow": pow, "round": round, "sign": lambda x: (x > 0) - (x < 0), "square": lambda x: x * x,
             "clamp": lambda x, a, b: min(max(x, a), b), "Number": Number, "exp": math.exp, "sin": math.sin, "cos": math.cos,
             "tan": math.tan, "rad": math.radians, "deg": math.degrees, "pi": math.pi}


def evaluate(expression, variables):
    source = re.sub(r"\$components[.\w]*", "None", expression[2:])
    names = {}

    def variable(match):
        value = variables.get(match.group())
        names[f"v{len(names)}"] = Number(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else value
        return f"v{len(names) - 1}"
    source = re.sub(r"(?<![\w.])(\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+)", r"Number(\1)", source)
    source = re.sub(r"\$\w+", variable, source)
    source = source.replace("~=", "!=").replace("^", "**").replace("math.", "")
    source = re.sub(r"\bnil\b", "None", source)
    source = re.sub(r"\btrue\b", "True", re.sub(r"\bfalse\b", "False", source))
    return eval(source.strip(), {"__builtins__": {}}, {**FUNCTIONS, **names})  # the game's own part files


def substitute(value, variables):
    """value with every "$name" and "$=expression" in it filled in, also in keys."""
    if isinstance(value, str) and value.startswith("$"):
        if value.startswith("$="):
            try:
                return evaluate(value, variables)
            except (TypeError, NameError, SyntaxError, ZeroDivisionError, AttributeError):
                return None
        if value.startswith("$."):
            return (variables.get("$prefix") or "") + value[2:] + (variables.get("$suffix") or "")
        if value[1:2] in "+*<>":
            return value
        return variables.get(value)
    if isinstance(value, list):
        return [substitute(item, variables) for item in value]
    if isinstance(value, dict):
        return {(substitute(key, variables) if key.startswith("$.") else key): item if key == "variables" else
                substitute(item, variables) for key, item in value.items()}
    return value


def table(rows):
    """Dicts of a jbeam table: a header row, then rows, with loose dicts that set options for the rows after them."""
    if not rows:
        return
    header, options = rows[0], {}
    for row in rows[1:]:
        if isinstance(row, dict):
            options.update(row)
        elif isinstance(row, list):
            entry = dict(options)
            for name, item in zip(header, row):
                entry[name] = item
            for item in row[len(header):]:
                if isinstance(item, dict):
                    entry.update(item)
            if len(row) <= len(header) and row and isinstance(row[-1], dict):
                entry.update(row[-1])
            yield entry


def part_variables(part, scope, chosen):
    found = {}
    for row in table([row if isinstance(row, dict) else [evaluate(x, scope) if isinstance(x, str) and x.startswith("$=") else x
                                                         for x in row] for row in part.get("variables") or []]):
        low, high = row.get("min"), row.get("max")
        value = chosen.get(row["name"], row.get("default"))
        if all(isinstance(x, (int, float)) for x in (low, high, value)):
            found[row["name"]] = min(max(value, min(low, high)), max(low, high))
    return found


# Putting a car together ------------------------------------------------------------------------------------------------
SKIP = {"slots", "slots2", "information", "slotType", "variables"}


def merge(target, source, options):
    """unifyParts in slotSystem.lua: tables are joined, settings of the child part win, "$+x" and "$*x" adjust x."""
    for key, section in source.items():
        if key in SKIP:
            continue
        if isinstance(section, list):
            rows = [options, *section[1:], {name: "" for name in options}]
            if isinstance(target.get(key), list):
                target[key] += rows
            else:
                target[key] = [section[0] if section else [], *rows]
        elif isinstance(section, dict) and isinstance(target.get(key), dict):
            have = target[key]
            for name, value in section.items():
                if name[:1] == "$" and name[1:2] in "+*<>" and isinstance(value, (int, float)):
                    into = name if isinstance(have.get(name), (int, float)) else name[2:]
                    old = have.get(into)
                    if isinstance(old, (int, float)):
                        have[into] = {"+": old + value, "*": old * value, "<": min(old, value), ">": max(old, value)}[name[1]]
                        continue
                have[name] = value
        else:
            target[key] = section


def slot_rows(part):
    rows = part.get("slots2") or part.get("slots") or []
    header = rows[0] if rows else []
    for row in rows[1:]:
        if isinstance(row, list):
            entry = dict(zip(header, row))
            extra = row[-1] if isinstance(row[-1], dict) else {}
            yield entry.get("name") or entry.get("type"), entry.get("default") or "", extra


def assemble(config, parts):
    """The whole car as one part with every section merged, and the names of its parts."""
    chosen, chosen_vars, used = config["parts"], config.get("vars", {}), []
    every = {}

    def collect(name, scope):  # variables of all parts are known everywhere, slot variables only below their slot
        part = parts.get(name)
        own = part_variables(part, scope, chosen_vars)
        every.update(own)
        scope = {**scope, **own}
        for slot, default, extra in slot_rows(part):
            pick = chosen.get(slot, default)
            if pick and parts.get(pick) is not None:
                collect(pick, {**scope, **resolve_slot(extra, scope)})

    def resolve_slot(extra, scope):
        return {name: substitute(value, scope) for name, value in (extra.get("variables") or {}).items()}

    def build(name, scope, options):
        used.append(name)
        raw = parts.get(name)
        part = substitute(copy.deepcopy({k: v for k, v in raw.items() if k not in SKIP}), scope)
        for slot, default, extra in slot_rows(raw):
            pick = chosen.get(slot, default)
            if not pick or parts.get(pick) is None:
                continue
            below = {**scope, **resolve_slot(extra, scope)}
            child_options = {**options, **{k: substitute(v, below) for k, v in extra.items()
                                           if k.startswith(("nodeOffset", "nodeMove"))}}
            merge(part, build(pick, below, child_options), {**child_options, "partOrigin": pick})
        return part

    main = config["mainPartName"]
    collect(main, {})
    return build(main, every, {}), used


def moved(row):
    x, y, z = (float(row[axis]) for axis in ("posX", "posY", "posZ"))
    side = (x > 0) - (x < 0)
    for key, by in row.items():
        if isinstance(by, dict) and key.startswith(("nodeOffset", "nodeMove")):
            dx, dy, dz = (by.get(axis) or 0 for axis in "xyz")
            x, y, z = x + (dx * side if key.startswith("nodeOffset") else dx), y + dy, z + dz
    return x, y, z


def as_list(value):
    return value if isinstance(value, list) else [value] if value else []


# Numbers ---------------------------------------------------------------------------------------------------------------
def curve(points):
    points = sorted((float(p[0]), float(p[1])) for p in points if isinstance(p, list) and isinstance(p[0], (int, float)))

    def at(x):
        if x <= points[0][0]:
            return points[0][1]
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            if x <= x1:
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0) if x1 > x0 else y1
        return points[-1][1]
    return at


def engine_curve(car):
    """[(rpm, Nm at full throttle)] with the turbo or supercharger fully spooled up."""
    engine = car.get("mainEngine")
    if not engine or "torque" not in engine:
        return []
    base = curve(engine["torque"])
    add = [curve(engine[key]) for key in ("torqueModIntake", "torqueModExhaust") if engine.get(key)]
    times = curve(engine["torqueModMult"]) if engine.get("torqueModMult") else lambda rpm: 1
    top = min(engine.get("revLimiterRPM") or engine["maxRPM"], engine["maxRPM"])
    turbo = car.get("turbocharger") if engine.get("turbocharger") else None
    if turbo:
        def last(value):
            return as_list(value)[-1] if as_list(value) else 0
        start = last(turbo.get("wastegateStart"))
        limit = (start + (last(turbo.get("wastegateLimit")) or start + 0.01)) / 2
        pressure = curve(turbo["pressurePSI"])
        max_speed = max(row[0] for row in turbo["pressurePSI"] if isinstance(row[0], (int, float)))
        efficiency = curve(turbo["engineDef"])
        exhaust = curve([[row[0], min(row[2], 1)] for row in turbo["engineDef"] if isinstance(row[0], (int, float))])
    out = []
    for rpm in range(500, int(top) + 1, 50):
        torque = base(rpm) * times(rpm) + sum(extra(rpm) for extra in add)
        if turbo:
            power = 0.9 * rpm / top * exhaust(rpm) * (turbo.get("maxExhaustPower") or 1) - (turbo.get("frictionCoef") or 0.01)
            speed = min(math.sqrt(max(power, 0) / (turbo.get("backPressureCoef") or 0.0005)) / RPM, max_speed)
            torque *= 1 + 0.0000087 * min(pressure(speed), limit) * PSI * efficiency(rpm)
        torque -= engine.get("friction", 0) + engine.get("dynamicFriction", 0) * rpm * RPM
        out.append((rpm, torque))
    return out


def drivetrain(car):
    """{wheel: gear ratio from the gearbox to it} for every wheel the engine reaches."""
    devices = {row["name"]: row for row in table(car.get("powertrain")) if row.get("name")}
    ratios = {}
    for name, row in devices.items():
        wheel = row.get("connectedWheel") or (car.get(name) or {}).get("connectedWheel")
        if not wheel:
            continue
        ratio, at, seen = 1, name, set()
        while at in devices and at not in seen:
            seen.add(at)
            own = (car.get(at) or {}).get("gearRatio", devices[at].get("gearRatio"))
            if isinstance(own, (int, float)) and own:
                ratio *= abs(own)
            at = devices[at].get("inputName")
        if "mainEngine" in seen or at == "mainEngine":
            ratios[wheel] = ratio
    return ratios


def measure(config, parts):
    car, used = assemble(config, parts)
    nodes, masses = {}, []  # masses: (kg, x, y, z)
    for row in table(car.get("nodes")):
        if not all(isinstance(row.get(axis), (int, float)) for axis in ("posX", "posY", "posZ")):
            continue
        weight = row.get("nodeWeight")
        weight = weight if isinstance(weight, (int, float)) else 25
        x, y, z = moved(row)
        nodes[row["id"]] = dict(pos=(x, y, z), kg=weight, group=as_list(row.get("group")), part=row.get("partOrigin") or "",
                                engine=as_list(row.get("engineGroup")), collides=row.get("collision") is not False)
    masses += [(node["kg"], *node["pos"]) for node in nodes.values()]

    engine = car.get("mainEngine") or {}
    fuel_nodes = [node["pos"] for node in nodes.values() if "fuel" in node["engine"]] or [(0, 0, 0.3)]
    litres = config.get("vars", {}).get("$fuel")
    if litres is None:
        litres = next((row.get("startingFuelCapacity") or row.get("fuelCapacity") or 0
                       for key, row in car.items() if key == "mainTank" and isinstance(row, dict)), 0)
    fuel = litres * FUEL_KG_PER_L.get(engine.get("requiredEnergyType"), 0.755)
    masses += [(fuel / len(fuel_nodes), *pos) for pos in fuel_nodes]

    wheels = {}
    for row in table(car.get("pressureWheels")):
        name = row.get("name")
        if not row.get("node1:") or not isinstance(row.get("radius"), (int, float)) and not row.get("hubRadius"):
            continue
        a, b = nodes[row["node1:"]]["pos"], nodes[row["node2:"]]["pos"]
        wheels[name] = dict(row, pos=tuple((i + j) / 2 for i, j in zip(a, b)))
    for wheel in wheels.values():
        rays = int(wheel.get("numRays") or 10)
        hub = wheel["hubWeight"] if isinstance(wheel.get("hubWeight"), (int, float)) else 2 * rays * (wheel.get("hubNodeWeight") or 25)
        tyre = wheel["tireWeight"] if isinstance(wheel.get("tireWeight"), (int, float)) else 2 * rays * (wheel.get("nodeWeight") or 0)
        wheel["kg"] = hub + tyre
        masses.append((wheel["kg"], *wheel["pos"]))

    kg = sum(m[0] for m in masses)
    cog = [sum(m[0] * m[i] for m in masses) / kg for i in (1, 2, 3)]
    ground = min(wheel["pos"][2] - (wheel.get("radius") or 0.3) for wheel in wheels.values())
    spin = sum(m[0] * ((m[1] - cog[0]) ** 2 + (m[2] - cog[1]) ** 2) for m in masses)

    body = [node["pos"] for node in nodes.values() if node["collides"] and
            not re.search(r"mirror|antenna|exhaust|roof_accessory|_mod$", node["part"] + " ".join(map(str, node["group"])))]
    front, rear = min(p[1] for p in body), max(p[1] for p in body)
    fronts, rears = [w for w in wheels.values() if w["pos"][1] < cog[1]], [w for w in wheels.values() if w["pos"][1] >= cog[1]]
    axle_f, axle_r = (sum(w["pos"][1] for w in side) / len(side) for side in (fronts, rears))
    base = axle_r - axle_f
    share_f = (axle_r - cog[1]) / base

    torque = engine_curve(car)
    power = max((t * rpm * RPM / 735.5 for rpm, t in torque), default=0)
    gears = [r for r in (car.get("gearbox") or {}).get("gearRatios") or [] if isinstance(r, (int, float)) and r > 0]
    drive = drivetrain(car)
    final = max(drive.values(), default=1)
    radius = sum(w.get("radius") or 0.3 for w in wheels.values()) / len(wheels)

    def thrust(speed):  # N at the wheels in the best gear, no slip and no losses; below idle the clutch slips
        best = 0
        for gear in gears:
            rpm = max(speed / radius * gear * final / RPM, 1500)
            if torque and rpm <= torque[-1][0]:
                best = max(best, curve([list(p) for p in torque])(rpm) * gear * final / radius)
        return best

    def grip(wheel, load):  # tyre friction at this load, on asphalt
        no, full, slope = wheel.get("noLoadCoef") or 1, wheel.get("fullLoadCoef") or 0, wheel.get("loadSensitivitySlope") or 0
        return (wheel.get("frictionCoef") or 1) * max(no - slope * load, full)

    driven_f, driven_r = (any(w["name"] in drive for w in side) for side in (fronts, rears))
    traction = 0
    for side, share, driven in ((fronts, share_f, driven_f), (rears, 1 - share_f, driven_r)):
        for wheel in side if driven else ():
            load = kg * G * share / len(side)
            traction += load * grip(wheel, load)

    def heights(y0, y1):  # lowest and highest node at an end of the car
        z = [p[2] - ground for p in body if y0 <= p[1] <= y1]
        return min(z), max(z)

    return dict(
        name=config.get("Configuration") or config["model"], model=config["model"], parts=used,
        kg=kg, power=power, torque=max((t for _, t in torque), default=0), per_tonne=power / kg * 1000,
        length=rear - front, width=max(p[0] for p in body) - min(p[0] for p in body), wheelbase=base,
        track=max(w["pos"][0] for w in wheels.values()) - min(w["pos"][0] for w in wheels.values()),
        cog=cog[2] - ground, front_share=share_f * 100, spin=math.sqrt(spin / kg),
        nose=heights(front, front + 0.25), tail=heights(rear - 0.25, rear),
        driven=("AWD" if driven_f and driven_r else "FWD" if driven_f else "RWD"), traction=traction, push=traction / kg,
        thrust={speed: thrust(speed) for speed in (5, 10, 15, 20)}, gears=gears, final=final,
        shove=[min(thrust(speed), traction) for speed in (5, 10, 15, 20)],  # what reaches the other car
        tyres=sorted({p for p in used if p.lower().startswith("tire_")}),
    )


ROWS = [
    ("Weight", lambda c: f"{c['kg']:.0f} kg"),
    ("Length x width", lambda c: f"{c['length']:.2f} x {c['width']:.2f} m"),
    ("Wheelbase", lambda c: f"{c['wheelbase']:.2f} m"),
    ("Track", lambda c: f"{c['track']:.2f} m"),
    ("Centre of gravity", lambda c: f"{c['cog']:.2f} m"),
    ("Weight on the front", lambda c: f"{c['front_share']:.0f}%"),
    ("Front bumper height", lambda c: "{:.2f} to {:.2f} m".format(*c["nose"])),
    ("Rear bumper height", lambda c: "{:.2f} to {:.2f} m".format(*c["tail"])),
    ("Power", lambda c: f"{c['power']:.0f} hp"),
    ("Torque", lambda c: f"{c['torque']:.0f} Nm"),
    ("Power per tonne", lambda c: f"{c['per_tonne']:.0f} hp"),
    ("Driven wheels", lambda c: c["driven"]),
    ("Grip limit", lambda c: f"{c['traction'] / 1000:.1f} kN"),
    ("Grip per kg", lambda c: f"{c['push']:.1f} m/s²"),
    ("Thrust at 5 m/s", lambda c: f"{c['thrust'][5] / 1000:.1f} kN"),
    ("Thrust at 10 m/s", lambda c: f"{c['thrust'][10] / 1000:.1f} kN"),
    ("Thrust at 15 m/s", lambda c: f"{c['thrust'][15] / 1000:.1f} kN"),
    ("Push at 5, 10, 15, 20 m/s", lambda c: " / ".join(f"{x / 1000:.1f}" for x in c["shove"]) + " kN"),
    ("Spin radius", lambda c: f"{c['spin']:.2f} m"),
]


def print_table(cars):
    print("| | " + " | ".join(c["name"] for c in cars) + " |")
    print("|---" * (len(cars) + 1) + "|")
    for name, show in ROWS:
        print(f"| {name} | " + " | ".join(show(c) for c in cars) + " |")
    print()


def measure_class(game, name, classes=None):
    classes = classes or json.loads((DATA / "allowedConfigs.json").read_text(encoding="utf-8"))
    out = []
    for path in classes[name]:
        config = json.loads((DATA / path).read_text(encoding="utf-8"))
        out.append(measure(config, game.parts(config["model"])))
    return out


def check(game, models):
    for model in models:
        archive = zipfile.ZipFile(game.vehicles / f"{model}.zip")
        for name in sorted(archive.namelist()):
            if not name.endswith(".pc"):
                continue
            info = name.rsplit("/", 1)[0] + "/info_" + name.rsplit("/", 1)[1][:-3] + ".json"
            if info not in archive.namelist():
                continue
            listed = jbeam.parse(archive.read(info).decode("utf-8-sig"))
            config = jbeam.parse(archive.read(name).decode("utf-8-sig"))
            if not listed.get("Weight") or "parts" not in config:
                continue
            try:
                car = measure(config, game.parts(model))
            except Exception as error:  # a config this doesn't understand, e.g. an electric one
                print(f"{model:10} {Path(name).stem:32} {type(error).__name__}: {error}")
                continue
            power = listed.get("Power") or 0
            print(f"{model:10} {Path(name).stem:32} {car['kg']:6.0f} kg, listed {listed['Weight']:5.0f} "
                  f"({car['kg'] / listed['Weight'] * 100 - 100:+5.1f}%)   {car['power']:5.0f} hp, listed {power:5.0f} "
                  f"({(car['power'] / power * 100 - 100) if power else 0:+5.1f}%)  {car['driven']} {listed.get('Drivetrain')}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", default=["Superhero Pack", "Meme Pack"])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    game = Game()
    if args.check:
        return check(game, args.names)
    for name in args.names:
        print(f"{name}\n")
        print_table(measure_class(game, name))


if __name__ == "__main__":
    main()
