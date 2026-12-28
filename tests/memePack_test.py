"""Checks the Meme Pack cars against the installed game (docs/superpowers/specs/2026-12-27-meme-pack-design.md):
liveries, lights, boosts and weights. What every pack shares is in themePacks_test.py.

Run from the repo root: python tests/memePack_test.py [BeamNG install folder]
Without a folder it reads the one from BeamNG.drive.ini.
"""
import json
import os
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import jbeam  # noqa: E402

DATA = ROOT / "Server/Sumo/Data"
CLIENT = ROOT / "Client"
CLASSES = json.loads((DATA / "allowedConfigs.json").read_text(encoding="utf-8"))
PACK = "Meme Pack"
# config -> (name, boost kind), lightest first
EXPECTED = {
    "vehicles/autobello/meme_sneezy_sumo.pc": ("Sneezy Bello", "sneeze"),
    "vehicles/pigeon/meme_boing_sumo.pc": ("Boing Pigeon", "boing"),
    "vehicles/fullsize/meme_honk_sumo.pc": ("Honk Lord", "honk"),
    "vehicles/van/meme_chonk_sumo.pc": ("Absolute Chonk", "slam"),
}
# The fields each kind uses, and the hard limits of lua/ge/extensions/SumoMemeBoost.lua
FIELDS = {"sneeze": {"push"}, "boing": {"hop"}, "honk": {"shove", "radius"}, "slam": {"hop", "slam", "shove", "radius"}}
LIMITS = {"push": 14, "hop": 12, "slam": 16, "shove": 12, "radius": 14}
# Every boost that pushes moves a 1500 kg car 4.5 m away this far (m), +-10%: a quarter more than a Superhero Pack
# power. Same measure as tests/superheroPack_test.py, explained in docs/superhero-pack-balance.md.
STRENGTH, STRENGTH_SLACK = 2.0, 0.10
SHOVE_LIFT = 1.5  # m/s up for every shoved car (SumoMemeBoost.lua)
LIGHTS = ["headlights", "front indicator L", "front indicator R", "tail lights", "brake lights",
          "rear indicator L", "rear indicator R", "reverse lights"]


def game_folder():
    if len(sys.argv) > 1:
        return Path(sys.argv.pop(1))
    ini = Path(os.environ.get("LOCALAPPDATA", "")) / "BeamNG/BeamNG.drive.ini"
    match = re.search(r"installPath\s*=\s*(.+)", ini.read_text(encoding="utf-8-sig")) if ini.exists() else None
    return Path(match[1].strip()) if match else None


GAME = game_folder()


def per_car(check):
    """Runs a test for every car, and names the car when it fails."""
    def test(self):
        for car in self.cars:
            with self.subTest(car=car[0].stem):
                check(self, *car)
    return test


def rows(part, section):
    return [row for row in part.get(section, [])[1:] if isinstance(row, list)]


def bulbs(config, parts, used):
    """(electric, front) of every light bulb the car spawns with. In 0.41 lights are bulb parts in slots that say
    which electric lights them and where they sit (the car faces -y)."""
    found = []
    for name in used:
        for row in (parts.get(name).get("slots2") or [])[1:]:
            if not isinstance(row, list) or not isinstance(row[-1], dict):
                continue
            variables = row[-1].get("variables") or {}
            if "$electric" not in variables:
                continue
            pick = config["parts"].get(row[0], row[3] if len(row) > 3 else "")
            if pick and parts.get(pick) is not None:
                found.append((variables["$electric"].lower(), variables.get("$posY", 1) < 0))
    return found


def lights(found):
    """Which of LIGHTS the bulbs give."""
    have = set()
    for electric, front in found:
        if front and ("lowbeam" in electric or "highbeam" in electric and "lowhigh" not in electric):
            have.add("headlights")
        for side in "lr":
            if f"signal_{side}" in electric:
                have.add(("front" if front else "rear") + f" indicator {side.upper()}")
        if not front:
            if "lowhigh" in electric:
                have.add("tail lights")
            if "brake" in electric:
                have.add("brake lights")
            if "reverse" in electric:
                have.add("reverse lights")
    return have


def node_mass(config, parts, used):
    """kg of the car's nodes (wheels and fuel come on top), with the variables the config sets."""
    def variable(name):
        if name in config.get("vars", {}):
            return config["vars"][name]
        for part in used:
            for row in rows(parts.get(part), "variables"):
                if row[0] == name:
                    return row[4]
        return 0

    def value(weight):
        if isinstance(weight, str):
            expression = re.sub(r"\$\w+", lambda m: str(variable(m.group())), weight.removeprefix("$="))
            return float(eval(expression, {"__builtins__": {}}))  # only arithmetic on numbers is left
        return weight

    total = 0
    for name in used:
        weight = 25  # the game's default
        for row in parts.get(name).get("nodes", []):
            if isinstance(row, dict):
                weight = row.get("nodeWeight", weight)
            elif isinstance(row, list) and len(row) > 3 and row[0] != "id":
                own = row[-1].get("nodeWeight", weight) if isinstance(row[-1], dict) else weight
                total += value(own)
    return total


class MemePack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not GAME or not (GAME / "content/vehicles").is_dir():
            raise unittest.SkipTest("BeamNG not found, pass its folder")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.cars = []
        models = [path.split("/")[1] for path in CLASSES[PACK]]
        for model in ["common"] + models:
            with zipfile.ZipFile(GAME / f"content/vehicles/{model}.zip") as archive:
                archive.extractall(cls.temp.name, [n for n in archive.namelist() if n.endswith(".jbeam")])
        game = Path(cls.temp.name) / "vehicles"
        common = jbeam.Parts([game / "common"])
        for config_path in CLASSES[PACK]:
            path = DATA / config_path
            model = path.parent.name
            config = json.loads(path.read_text(encoding="utf-8"))
            parts = jbeam.Parts([game / model, CLIENT / "vehicles/common", CLIENT / "vehicles" / model], common)
            cls.cars.append((path, config, parts, *jbeam.resolve(config, parts)))

    def boost(self, config, parts):
        part = parts.get(config["parts"][config["model"] + "_mod"])
        controllers = {row[0]: row[1] for row in rows(part, "controller")}
        return controllers

    def test_class(self):
        self.assertEqual(CLASSES[PACK], list(EXPECTED))

    @per_car
    def test_name_and_livery(self, path, config, parts, used, problems, unused):
        model = path.parent.name
        self.assertEqual(config["parts"]["paint_design"], f"{model}_skin_sumomeme")
        self.assertIn(f"{model}_skin_sumomeme", used)
        self.assertEqual(len(config["paints"]), 3)
        name = EXPECTED[f"vehicles/{model}/{path.name}"][0]
        info = json.loads(path.with_name(f"info_{path.stem}.json").read_text(encoding="utf-8"))
        self.assertEqual(info["Configuration"], name)
        self.assertEqual(config["Configuration"], name)

    @per_car
    def test_every_light_works(self, path, config, parts, used, problems, unused):
        found = lights(bulbs(config, parts, used))
        self.assertEqual([light for light in LIGHTS if light not in found], [])

    @per_car
    def test_meme_boost(self, path, config, parts, used, problems, unused):
        kind = EXPECTED[f"vehicles/{path.parent.name}/{path.name}"][1]
        settings = self.boost(config, parts)["sumoMemeBoost"]
        self.assertEqual(settings["kind"], kind)
        self.assertEqual(set(settings) - {"kind"}, FIELDS[kind])
        for field in FIELDS[kind]:
            self.assertGreater(settings[field], 0, field)
            self.assertLessEqual(settings[field], LIMITS[field], field)

    @per_car
    def test_pushing_boosts_are_even(self, path, config, parts, used, problems, unused):
        settings = self.boost(config, parts)["sumoMemeBoost"]
        if settings["kind"] == "boing":
            return  # dodges, pushes nothing
        if settings["kind"] == "sneeze":  # moves the car itself: half its push passes on, braked at 4 m/s2
            moved = (settings["push"] / 2) ** 2 / 8
        else:
            speed = settings["shove"] * max(0, 1 - 4.5 / settings["radius"])
            moved = speed * 2 * SHOVE_LIFT / 9.81 + speed ** 2 / 16
        self.assertLessEqual(abs(moved - STRENGTH) / STRENGTH, STRENGTH_SLACK, f"{settings['kind']} moves a car {moved:.2f} m")

    @per_car
    def test_ab3_only_charges(self, path, config, parts, used, problems, unused):
        settings = self.boost(config, parts)["ab3"]
        for push in ("physBoostStrength", "engBoostStrengthBase", "engBoostStrengthMax"):
            self.assertEqual(settings[push], 0, push)  # 0, not left out: ab3's defaults push
        self.assertFalse(settings["superBoost"])
        self.assertGreaterEqual(settings["multitank"], 1)
        if settings["multitank"] > 1:
            self.assertGreater(settings["startingPercent"], 0)  # ab3 won't fire a stored charge while the tank is empty
        self.assertTrue(settings.get("chargePureTime") or settings.get("chargeSlipTime"))

    def test_heavier_is_harder_to_shove(self):
        masses = [node_mass(config, parts, used) for _, config, parts, used, _, _ in self.cars]
        self.assertEqual(masses, sorted(masses))  # EXPECTED goes lightest first
        self.assertLess(masses[1], 1000)
        self.assertGreater(masses[3], 2500)


if __name__ == "__main__":
    unittest.main()
