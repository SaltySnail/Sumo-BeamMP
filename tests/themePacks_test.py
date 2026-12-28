"""Checks the Haunted Pack, Space Pack, Meme Pack and Superhero Pack cars against the installed game.
What only the Meme Pack has (its own boosts, liveries, lights) is in memePack_test.py, the Superhero Pack's in
superheroPack_test.py.

Run from the repo root: python tests/themePacks_test.py [BeamNG install folder]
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
PACKS = ("Haunted Pack", "Space Pack", "Meme Pack", "Superhero Pack")
OWN_BOOSTS = ("Meme Pack", "Superhero Pack")  # every car its own boost, moved by sumoMemeBoost instead of ab3
CAR_COUNT = {"Superhero Pack": 5}  # the others have four
CARS = [(pack, DATA / path) for pack in PACKS for path in CLASSES[pack]]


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
            with self.subTest(car=car[1].stem):
                check(self, *car)
    return test


def rows(part, section):
    return [row for row in part.get(section, [])[1:] if isinstance(row, list)]


class ThemePacks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not GAME or not (GAME / "content/vehicles").is_dir():
            raise unittest.SkipTest("BeamNG not found, pass its folder")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.cars = []
        cls.class_boosts = {}  # class -> settings of its first car
        for model in ["common"] + [path.parent.name for _, path in CARS]:
            with zipfile.ZipFile(GAME / f"content/vehicles/{model}.zip") as archive:
                archive.extractall(cls.temp.name, [n for n in archive.namelist() if n.endswith(".jbeam")])
        game = Path(cls.temp.name) / "vehicles"
        common = jbeam.Parts([game / "common"])
        for pack, path in CARS:
            model = path.parent.name
            config = json.loads(path.read_text(encoding="utf-8"))
            parts = jbeam.Parts([game / model, CLIENT / "vehicles/common", CLIENT / "vehicles" / model], common)
            cls.cars.append((pack, path, config, parts, *jbeam.resolve(config, parts)))

    def boost(self, config, parts):
        part = parts.get(config["parts"][config["model"] + "_mod"])
        return part, part["controller"][1][1]

    def test_four_cars_per_class(self):
        for pack in PACKS:
            self.assertEqual(len(CLASSES[pack]), CAR_COUNT.get(pack, 4))
            self.assertEqual(len(set(CLASSES[pack])), CAR_COUNT.get(pack, 4))

    @per_car
    def test_every_part_exists_and_fits(self, pack, path, config, parts, used, problems, unused):
        self.assertEqual(problems, [])
        self.assertEqual(unused, [])
        self.assertEqual(config["model"], path.parent.name)
        self.assertIn(config["parts"][config["model"] + "_mod"], used)
        info = json.loads(path.with_name(f"info_{path.stem}.json").read_text(encoding="utf-8"))
        self.assertTrue(info["Configuration"] and info["Description"])

    @per_car
    def test_boost_pushes_forward(self, pack, path, config, parts, used, problems, unused):
        # ab3 pushes from its third and fourth wheel to its first and second, so the sign depends on which axle loads first.
        # The Christmas cars, which were tuned in the game, use a positive strength for front first and a negative one for rear first.
        wheels = [row[0] for name in used for row in rows(parts.get(name), "pressureWheels") if row[0] in ("FR", "FL", "RR", "RL")]
        self.assertEqual(len(wheels), 4)
        self.assertEqual(wheels[0][0], wheels[1][0])
        self.assertEqual(wheels[0][1], wheels[2][1])  # pushes along the car, not across
        strength = self.boost(config, parts)[1]["physBoostStrength"]
        if pack in OWN_BOOSTS:
            self.assertEqual(strength, 0)  # sumoMemeBoost moves the car, along the way it faces (memeBoost_test.lua)
            return
        self.assertGreater(strength if wheels[0][0] == "F" else -strength, 0)

    @per_car
    def test_boost_settings_and_sounds_exist(self, pack, path, config, parts, used, problems, unused):
        source = (CLIENT / "lua/controller/ab3.lua").read_text(encoding="utf-8")
        known = set(re.findall(r"jbeamData\.(\w+)", source))
        settings = self.boost(config, parts)[1]
        self.assertEqual(set(settings) - known, set())
        self.assertEqual(settings["motorstorm"], pack == "Haunted Pack")
        for value in settings.values():
            if isinstance(value, str) and value.startswith("file:>"):
                self.assertTrue((CLIENT / value[6:].replace(">", "/")).is_file(), value)

    @per_car
    def test_same_boost_within_a_class(self, pack, path, config, parts, used, problems, unused):
        if pack in OWN_BOOSTS:
            return  # every meme car and hero has its own boost
        settings = dict(self.boost(config, parts)[1])
        settings["physBoostStrength"] = abs(settings["physBoostStrength"])
        settings.pop("flameCount")  # depends on the exhausts
        self.assertEqual(settings, self.class_boosts.setdefault(pack, settings))

    @per_car
    def test_roof_prop_and_flames(self, pack, path, config, parts, used, problems, unused):
        themed = json.loads((CLIENT / "vehicles/common/themepacks/main.materials.json").read_text(encoding="utf-8"))
        flames = json.loads((CLIENT / "vehicles/common/boostfx/boostfx.materials.json").read_text(encoding="utf-8"))
        flame_model = (CLIENT / "vehicles/common/boostfx/boostfx.dae").read_text(encoding="utf-8")
        part, settings = self.boost(config, parts)
        groups, nodes = set(), set()
        for name in used:
            group = []
            for row in parts.get(name).get("nodes", []):
                options = row if isinstance(row, dict) else row[-1] if isinstance(row[-1], dict) else {}
                here = options.get("group", group)
                if isinstance(row, dict):
                    group = here
                elif len(row) > 3:
                    nodes.add(row[0])
                    groups.update([here] if isinstance(here, str) else here)
        for mesh, wanted, *_ in rows(part, "flexbodies"):
            model = (CLIENT / f"vehicles/common/themepacks/{mesh}.dae").read_text(encoding="utf-8")
            self.assertIn(f'<node id="{mesh}"', model)
            self.assertEqual(set(wanted) - groups, set())
            self.assertEqual(set(re.findall(r'<material id="[^"]+" name="([^"]+)"', model)) - set(themed), set())
        props = rows(part, "props")
        self.assertEqual(len(props), settings["flameCount"])
        for row in props:
            self.assertIn(f'<node id="{row[1]}"', flame_model)
            self.assertEqual(set(row[2:5]) - nodes, set())
        for name, glow in part["glowMap"].items():
            self.assertIn(f"{name}-material", flame_model)
            self.assertIn(glow["on"], flames)


if __name__ == "__main__":
    unittest.main()
