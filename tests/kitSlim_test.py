"""Checks tools/moving/dae.py (kit.slim), which shrinks the .dae files the arena generators export.

Run from the repo root: python tests/kitSlim_test.py
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools/moving"))
from dae import slim  # noqa: E402

# A square of two triangles, as Blender writes it: every corner its own position, normal and texture place, so most are
# the same. Plus an edge without a face, which Blender writes as a <lines> block with only VERTEX: here before the triangles.
DAE = """<COLLADA><library_geometries><geometry id="m-mesh" name="m"><mesh>
<source id="m-mesh-positions"><float_array id="m-mesh-positions-array" count="{pc}">{positions}</float_array>
<technique_common><accessor source="#m-mesh-positions-array" count="{pn}" stride="3"/></technique_common></source>
<source id="m-mesh-normals"><float_array id="m-mesh-normals-array" count="18">0 0 1 0 0 1 0 0 1 0 0 1 0 0 1 0 0 1.0000001</float_array>
<technique_common><accessor source="#m-mesh-normals-array" count="6" stride="3"/></technique_common></source>
<source id="m-mesh-map-0"><float_array id="m-mesh-map-0-array" count="12">0 0 1 0 1 1 0 0 1 1 0 1</float_array>
<technique_common><accessor source="#m-mesh-map-0-array" count="6" stride="2"/></technique_common></source>
<vertices id="m-mesh-vertices"><input semantic="POSITION" source="#m-mesh-positions"/></vertices>
<lines count="1"><input semantic="VERTEX" source="#m-mesh-vertices" offset="0"/><p>6 7</p></lines>
<triangles material="red" count="2"><input semantic="VERTEX" source="#m-mesh-vertices" offset="0"/>
<input semantic="NORMAL" source="#m-mesh-normals" offset="1"/><input semantic="TEXCOORD" source="#m-mesh-map-0" offset="2" set="0"/>
<p>0 0 0 1 1 1 2 2 2 3 3 3 4 4 4 5 5 5</p></triangles>
</mesh></geometry></library_geometries></COLLADA>
"""
CORNERS = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 2), (0.00001, 0, 3)]


def numbers(text, name):
    return [float(v) for v in re.search(r'id="m-mesh-' + name + r'-array" count="\d+">([^<]*)<', text)[1].split()]


def corners(text, kind, offset, stride, name, wide):
    """The values every index of a primitive points to, in order"""
    values = numbers(text, name)
    p = [int(n) for n in re.search(r"<" + kind + r"\b.*?<p>([^<]*)</p>", text, re.S)[1].split()]
    return [tuple(values[i * wide:i * wide + wide]) for i in p[offset::stride]]


class Slim(unittest.TestCase):
    def setUp(self):
        positions = " ".join(f"{c:.6f}" for corner in CORNERS for c in corner)
        self.before = DAE.format(pc=len(CORNERS) * 3, pn=len(CORNERS), positions=positions)
        self.file = Path(tempfile.mkdtemp()) / "m.dae"
        self.file.write_text(self.before, encoding="utf-8")
        slim(self.file)
        self.after = self.file.read_text(encoding="utf-8")

    def test_lines_are_remapped_too(self):
        """A mesh with an edge without a face used to stop slim with a ZeroDivisionError"""
        self.assertEqual(corners(self.after, "lines", 0, 1, "positions", 3), [(0, 0, 2), (0, 0, 3)])

    def test_triangles_point_to_the_same_values(self):
        for offset, name, wide in ((0, "positions", 3), (1, "normals", 3), (2, "map-0", 2)):
            expected = corners(self.before, "triangles", offset, 3, name, wide)
            got = corners(self.after, "triangles", offset, 3, name, wide)
            self.assertEqual(len(got), 6)
            for a, b in zip(expected, got):
                self.assertTrue(all(abs(x - y) < 0.01 for x, y in zip(a, b)), f"{name}: {a} became {b}")

    def test_every_value_only_once(self):
        self.assertEqual(len(numbers(self.after, "positions")), 6 * 3, "4 corners of the square and 2 of the edge")
        self.assertEqual(len(numbers(self.after, "normals")), 3, "one normal")
        self.assertIn('<accessor source="#m-mesh-normals-array" count="1"', self.after)
        self.assertEqual(len(numbers(self.after, "map-0")), 4 * 2)

    def test_twice_changes_nothing(self):
        slim(self.file)
        self.assertEqual(self.file.read_text(encoding="utf-8"), self.after)


if __name__ == "__main__":
    unittest.main()
