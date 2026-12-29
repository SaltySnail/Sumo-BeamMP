"""Checks the split of the client mod into a core zip and asset packs (tools/build_packs.py, tools/assetPacks.json).

Run from the repo root: python tests/assetPacks_test.py
It builds the zips in export/Client (only the packs that changed) and fails when a zip is 100 MB or more,
or when an asset that an arena prefab, lua file or material uses is in no zip.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_packs  # noqa: E402

OUT = ROOT / "export" / "Client"


def quiet(*_):
    pass


class Patterns(unittest.TestCase):
    def test_star_stays_in_one_folder(self):
        p = build_packs.pattern_regex("art/*.dae")
        self.assertTrue(p.match("art/castle.dae"))
        self.assertFalse(p.match("art/ChristmasAssets/pineTree.dae"))

    def test_double_star_spans_folders(self):
        p = build_packs.pattern_regex("levels/*/main/MissionGroup/moving_*/**")
        self.assertTrue(p.match("levels/italy/main/MissionGroup/moving_Carousel/main.materials.json"))
        self.assertFalse(p.match("levels/italy/main/MissionGroup/movingPack/main.materials.json"))

    def test_texture_key_ignores_extension_and_case(self):
        self.assertEqual(build_packs.stem("/art/SumoMaterials/T_X.png"), build_packs.stem("art/sumomaterials/t_x.dds"))


class RealMod(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = build_packs.Plan()

    def test_every_art_folder_has_a_pack(self):
        """A new art folder must be added to tools/assetPacks.json, or it silently grows the core zip."""
        core_patterns = [build_packs.pattern_regex(p) for p in self.plan.config["coreFiles"]]
        folders = {f.split("/")[1] for f in self.plan.files if f.startswith("art/") and f.count("/") >= 2}
        folders.discard(self.plan.config["materialsFolder"].split("/")[1])
        for folder in sorted(folders):
            files = [f for f in self.plan.files if f.startswith(f"art/{folder}/")]
            in_core = [f for f in files if self.plan.zip_of[f] == self.plan.core]
            claimed = all(any(p.match(f) for p in core_patterns) for f in in_core)
            self.assertTrue(claimed, f"art/{folder}/ is in no pack: add it to tools/assetPacks.json")

    def test_textures_follow_their_models(self):
        zip_of = self.plan.zip_of
        self.assertEqual(zip_of["art/SumoMaterials/hw_rind_b.png"], "SumoAssets_Halloween.zip")

    def test_prefab_assets_exist(self):
        files = {f.lower() for f in self.plan.files}
        ours = {f.split("/")[1].lower() for f in self.plan.files if f.startswith("art/")}
        refs = build_packs.asset_references(files=self.plan.files)
        missing = [f"{r} ({Path(s).name})" for r, s in refs.items() if r.split("/")[1] in ours and r not in files]
        self.assertEqual(missing, [])

    def test_built_zips_fit_and_hold_every_asset(self):
        problems = build_packs.build(OUT, self.plan, log=quiet)
        self.assertEqual(problems, [])
        for name in self.plan.zips():
            self.assertLess((OUT / name).stat().st_size, self.plan.config["limitMB"] * 1024 * 1024, name)


class CheckCatchesProblems(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        client, server = self.tmp / "Client", self.tmp / "Server"
        (client / "art" / "PackA").mkdir(parents=True)
        (client / "lua").mkdir()
        (server / "Data" / "arenas" / "X").mkdir(parents=True)
        (client / "art" / "PackA" / "a.dae").write_text("<material id='m-material' name='m'/>")
        (client / "lua" / "x.lua").write_text("-- code")
        self.prefab = server / "Data" / "arenas" / "X" / "obstacles.prefab.json"
        self.prefab.write_text(json.dumps({"shapeName": "/art/PackA/a.dae"}))
        self.config = {"limitMB": 100, "warnMB": 90, "core": "Core.zip", "sharedMaterials": "SumoAssets_M.zip",
                       "materialsFolder": "art/SumoMaterials/", "coreFiles": [],
                       "packs": [{"zip": "SumoAssets_A.zip", "files": ["art/PackA/**"]}]}
        self.client, self.server, self.out = client, server, self.tmp / "out"

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def plan(self):
        return build_packs.Plan(self.config, self.client, self.server)

    def test_clean_build_passes(self):
        self.assertEqual(build_packs.build(self.out, self.plan(), log=quiet), [])
        self.assertEqual(sorted(p.name for p in self.out.glob("*.zip")), ["Core.zip", "SumoAssets_A.zip"])

    def test_list_of_models_follows_their_contents(self):
        def models():
            self.assertEqual(build_packs.build(self.out, self.plan(), log=quiet), [])
            with zipfile.ZipFile(self.out / "Core.zip") as z:
                return json.loads(z.read(build_packs.MODELS_FILE))
        before = models()
        self.assertEqual(list(before), ["art/PackA/a.dae"])
        self.assertEqual(models(), before)
        (self.client / "art" / "PackA" / "a.dae").write_text("<material id='m-material' name='m'/><!-- higher -->")
        self.assertNotEqual(models(), before)  # the core zip has to be built again, although none of its own files changed

    def test_too_big(self):
        (self.client / "art" / "PackA" / "big.bin").write_bytes(os.urandom(2 * 1024 * 1024))  # random: does not pack smaller
        self.config["limitMB"] = 1
        problems = build_packs.build(self.out, self.plan(), log=quiet)
        self.assertTrue(any("SumoAssets_A.zip is" in p for p in problems), problems)

    def test_referenced_asset_in_no_zip(self):
        self.prefab.write_text(json.dumps({"shapeName": "/art/PackA/gone.dae"}))
        problems = build_packs.build(self.out, self.plan(), log=quiet)
        self.assertTrue(any("art/packa/gone.dae" in p for p in problems), problems)

    def test_file_in_two_zips(self):
        build_packs.build(self.out, self.plan(), log=quiet)
        with zipfile.ZipFile(self.out / "Core.zip", "a") as z:
            z.writestr("art/PackA/a.dae", "copy")
        problems = build_packs.check(self.out, self.plan(), log=quiet)
        self.assertTrue(any("in both" in p for p in problems), problems)

    def test_unchanged_pack_is_not_rebuilt_and_old_packs_go(self):
        build_packs.build(self.out, self.plan(), log=quiet)
        (self.out / "SumoAssets_Old.zip").write_bytes(b"old")
        before = (self.out / "SumoAssets_A.zip").stat().st_mtime_ns
        lines = []
        build_packs.build(self.out, self.plan(), log=lines.append)
        self.assertEqual((self.out / "SumoAssets_A.zip").stat().st_mtime_ns, before)
        self.assertIn("  SumoAssets_A.zip: unchanged", lines)
        self.assertFalse((self.out / "SumoAssets_Old.zip").exists())


if __name__ == "__main__":
    unittest.main()
