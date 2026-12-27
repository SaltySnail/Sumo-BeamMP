"""Checks the Superhero Pack cars against the installed game (docs/superpowers/specs/2026-12-27-superhero-pack-design.md):
the class, liveries, four-wheel drive, the balance between the five and the strength of their powers. Fails when a hero
leaves the ranges in docs/superhero-pack-balance.md. What every pack shares is in themePacks_test.py.

Run from the repo root: python tests/superheroPack_test.py [BeamNG install folder]
Without a folder it reads the one from BeamNG.drive.ini.
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import car_balance  # noqa: E402
import jbeam  # noqa: E402

DATA = ROOT / "Server/Sumo/Data"
CLIENT = ROOT / "Client"
CLASSES = json.loads((DATA / "allowedConfigs.json").read_text(encoding="utf-8"))
PACK = "Superhero Pack"
# config -> (key, name, power kind), lightest first
EXPECTED = {
    "vehicles/vivace/hero_midnight_sumo.pc": ("midnight", "Inspector Midnight", "grapple"),
    "vehicles/etkc/hero_hurry_sumo.pc": ("hurry", "Captain Hurry", "dash"),
    "vehicles/etk800/hero_rivet_sumo.pc": ("rivet", "Professor Rivet", "coil"),
    "vehicles/vivace/hero_gale_sumo.pc": ("gale", "Gale Warning", "updraft"),
    "vehicles/etk800/hero_boulder_sumo.pc": ("boulder", "Boulder Dad", "pound"),
}
# The fields each kind uses, and the hard limits of lua/ge/extensions/SumoMemeBoost.lua
FIELDS = {"dash": {"push"}, "pound": {"hop", "slam", "shove", "radius"}, "coil": {"shove", "radius", "cone"},
          "grapple": {"pull", "radius", "cone"}, "updraft": {"shove", "radius", "lift"}}
LIMITS = {"push": 14, "hop": 12, "slam": 16, "shove": 12, "radius": 14, "pull": 12, "lift": 8, "cone": 180}
SHOVE_LIFT = 1.5  # m/s up for every shoved car (SumoMemeBoost.lua)
LABELS = {"dash": ["dash"], "pound": ["leap", "pound"], "coil": ["coil"], "grapple": ["grapple"], "updraft": ["updraft"]}

# The ranges the five stay in (docs/superhero-pack-balance.md)
WEIGHT_SPREAD = 0.05  # (heaviest - lightest) / average
POWER_SPREAD = 0.08  # hp per tonne
GRIP_SPREAD = 0.05  # grip limit
COG_SPREAD = 0.1  # m, centre of gravity height
MAX_COG = 0.6  # m
STRENGTH, STRENGTH_SLACK = 1.6, 0.15  # m a power moves a 1500 kg car 4.5 m away, +-15%
TARGET_DISTANCE = 4.5  # m
REFILL, FIRST = 8, 5  # s


def strength(kind, settings):
    """How far (m) the power moves a 1500 kg car 4.5 m away, straight ahead: flying time with the lift, then sliding to a
    stop at 8 m/s2. A dash moves the hero itself: half its push, braked at 4 m/s2."""
    if kind == "dash":
        speed = settings["push"] / 2
        return speed ** 2 / (2 * 4)
    radius = settings["radius"]
    speed = (settings.get("pull") or settings.get("shove") or 0) * max(0, 1 - TARGET_DISTANCE / radius)
    lift = max(settings.get("lift", 0), SHOVE_LIFT)
    return speed * 2 * lift / 9.81 + speed ** 2 / 16


def spread(values):
    return (max(values) - min(values)) / (sum(values) / len(values))


class SuperheroPack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = car_balance.game_folder()
        if not folder or not (Path(folder) / "content/vehicles").is_dir():
            raise unittest.SkipTest("BeamNG not found, pass its folder")
        cls.game = car_balance.Game(folder)
        cls.cars = []
        for config_path in CLASSES[PACK]:
            path = DATA / config_path
            config = json.loads(path.read_text(encoding="utf-8"))
            parts = cls.game.parts(config["model"])
            cls.cars.append((path, config, parts, *jbeam.resolve(config, parts), car_balance.measure(config, parts)))

    def per_car(self, check):
        for car in self.cars:
            with self.subTest(car=car[0].stem):
                check(*car)

    def boost(self, config, parts):
        part = parts.get(config["parts"][config["model"] + "_mod"])
        return {row[0]: row[1] for row in part["controller"][1:] if isinstance(row, list)}

    def expected(self, path):
        return EXPECTED[f"vehicles/{path.parent.name}/{path.name}"]

    def test_class(self):
        self.assertEqual(CLASSES[PACK], list(EXPECTED))

    def test_every_part_fits(self):
        def check(path, config, parts, used, problems, unused, measured):
            self.assertEqual(problems, [])
            self.assertEqual(unused, [])
            self.assertIn(config["parts"][config["model"] + "_mod"], used)
        self.per_car(check)

    def test_name_and_livery(self):
        def check(path, config, parts, used, problems, unused, measured):
            key, name = self.expected(path)[:2]
            model = config["model"]
            self.assertEqual(config["Configuration"], name)
            info = json.loads(path.with_name(f"info_{path.stem}.json").read_text(encoding="utf-8"))
            self.assertEqual(info["Configuration"], name)
            self.assertTrue(info["Description"])
            livery = f"{model}_skin_sumohero_{key}"
            self.assertIn(livery, config["parts"].values())
            self.assertIn(livery, used)
            self.assertTrue((CLIENT / f"vehicles/{model}/sumo_hero_{key}_b.color.png").is_file())
            self.assertTrue(path.with_suffix(".jpg").is_file())
            self.assertLess(path.with_suffix(".jpg").stat().st_size, 400_000)  # the server's limit for car pictures
        self.per_car(check)

    def test_four_wheel_drive_stays_locked(self):
        # Both transfer cases are clutches a computer opens when an axle slips: the ETK's stays shut without its computer,
        # the Vivace's rally one is always shut, but only with its race computer.
        def check(path, config, parts, used, problems, unused, measured):
            self.assertEqual(measured["driven"], "AWD")
            if config["model"] == "vivace":
                self.assertEqual(config["parts"]["vivace_transfer_case"], "vivace_transfer_case_AWD_rally")
                self.assertEqual(config["parts"]["vivace_DSE"], "vivace_DSE_race")
            else:
                self.assertEqual(config["parts"]["etk_transfer_case"], "etk_transfer_case_AWD")
                self.assertEqual(config["parts"]["etk_DSE"], "")
        self.per_car(check)

    def test_balanced(self):
        measured = [car[-1] for car in self.cars]
        self.assertLessEqual(spread([c["kg"] for c in measured]), WEIGHT_SPREAD, [round(c["kg"]) for c in measured])
        self.assertLessEqual(spread([c["per_tonne"] for c in measured]), POWER_SPREAD, [round(c["per_tonne"]) for c in measured])
        self.assertLessEqual(spread([c["traction"] for c in measured]), GRIP_SPREAD, [round(c["traction"]) for c in measured])
        cogs = [c["cog"] for c in measured]
        self.assertLessEqual(max(cogs) - min(cogs), COG_SPREAD, cogs)
        self.assertLessEqual(max(cogs), MAX_COG, cogs)
        self.assertEqual(len({tuple(c["tyres"]) for c in measured}), 1, [c["tyres"] for c in measured])
        kgs = [c["kg"] for c in measured]
        self.assertEqual(kgs, sorted(kgs))  # EXPECTED goes lightest first

    def test_power(self):
        def check(path, config, parts, used, problems, unused, measured):
            kind = self.expected(path)[2]
            settings = self.boost(config, parts)["sumoMemeBoost"]
            self.assertEqual(settings["kind"], kind)
            self.assertEqual(set(settings) - {"kind"}, FIELDS[kind])
            for field in FIELDS[kind]:
                self.assertGreater(settings[field], 0, field)
                self.assertLessEqual(settings[field], LIMITS[field], field)
            if "cone" in settings:
                self.assertLess(settings["cone"], 90)  # in front of the nose, not beside it
            moved = strength(kind, settings)
            self.assertLessEqual(abs(moved - STRENGTH) / STRENGTH, STRENGTH_SLACK, f"{kind} moves a car {moved:.2f} m")
            for label in LABELS[kind]:
                self.assertTrue((CLIENT / f"art/sound/hero/{label}.wav").is_file(), label)
        self.per_car(check)

    def test_power_refills_alone(self):
        def check(path, config, parts, used, problems, unused, measured):
            settings = self.boost(config, parts)["ab3"]
            for push in ("physBoostStrength", "engBoostStrengthBase", "engBoostStrengthMax"):
                self.assertEqual(settings[push], 0, push)  # 0, not left out: ab3's defaults push
            self.assertFalse(settings["superBoost"])
            self.assertFalse(settings["motorstorm"])
            self.assertEqual(settings["multitank"], 1)
            self.assertEqual(settings["chargePureTime"], REFILL)
            self.assertLess(settings["chargePureMinSpeed"], 0)  # also standing still
            self.assertAlmostEqual(REFILL * (1 - settings["startingPercent"]), FIRST)
        self.per_car(check)


if __name__ == "__main__":
    unittest.main()
