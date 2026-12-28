"""The smallest example of kit.py: one of every new kind of part on a plain floor. Not an arena for players, git ignores what it makes.

Run from the repo root: blender -b --factory-startup --python tools/moving/kit_demo.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
from kit import Mesh, R, at  # noqa: E402

k = kit.Kit("KitDemo")
rgb, height = looks.planks()
plank = k.material("plank", texture=k.texture("plank", rgb), normal=k.normal("plank", height))
red = k.material("red", (0.8, 0.03, 0.03), rough=0.4)
glow = k.material("glow", (1, 0.8, 0.2), glow=(1, 0.7, 0.2))

v, c = Mesh(), Mesh()
looks.plate(v, looks.rounded((60, 60), 3), 0, 2, plank, red, trim=red)
c.box((0, 0, -1), (60, 60, 2), plank)
k.static("KitDemo_Floor", v, c)

v, c = Mesh(), Mesh()  # a glove, +x is its front
v.ball((0, 0, 0), 1.4, red, n=24)
v.tube([(-6, 0, 0), (-1, 0, 0)], .4, plank)
c.lathe([(0.3, -1.3), (1.3, -.6), (1.3, .6), (.3, 1.3)], red, n=10)
k.prop("sumo_demo_glove", "Demo glove", v, c, ground="rubber", reach=9)

v, c = Mesh(), Mesh()  # a jaw, its hinge is the x axis and it reaches to -y
for y, long in ((-1.5, 2.4), (-4, 2.4), (-6.4, 2.2)):
    looks.rbox(v, (0, y, 0.5), (8, long, 1), red)
    for x in (-3, -1, 1, 3):
        c.box((x, y, 0.5), (2, long, 1), red)
for i in range(7):
    v.ball((-3 + i, -7, -0.2), 0.45, glow)
k.prop("sumo_demo_jaw", "Demo jaw", v, c)

v, c = Mesh(), Mesh()
for m in (v, c):
    m.lathe([(2, -6), (2, -3.6), (2, -1.2), (2, 1.2), (2, 3.6), (2, 6)], plank, n=14, matrix=R(kit.radians(90), 4, "Y"))
k.prop("sumo_demo_drum", "Demo drum", v, c, ground="asphalt", friction=0.9)

v, c = Mesh(), Mesh()
looks.rbox(v, (0, 0, -0.2), (6, 6, 0.4), red)
kit.floor_cells(c, (6, 6), 0.4, red)
k.prop("sumo_demo_pad", "Demo pad", v, c, ground="asphalt", friction=0.9)

v, c = Mesh(), Mesh()  # a floor that tilts up at its hinge
for m in (v, c):
    kit.hinged_floor(m, 15, 12, 2, 22, plank)
k.prop("sumo_demo_flap", "Demo flap", v, c, ground="asphalt_wet", friction=0.6)

v = Mesh()  # a boulder that rolls around the floor
v.ball((0, 0, 0), 2, plank, n=20)
k.decor("KitDemo_Boulder", v)

a = k.arena(deep=15)
kit.gravity(a, (0, 0, 20), (260, 260, 90), -5)
a.put("KitDemo_Floor", 0, 0)
for i in range(12):
    a.spawn(-27, -27.5 + 5 * i, 0)
for i in range(8):
    a.goal(-20, -20 + 5 * i)
for i in range(4):
    a.light(*at(90 * i, 18), 12)
beat = dict(wait=2, warn=1, hold=0.6, back=2)
k.save(a, [
    dict(type="punch", model="sumo_demo_glove", position=kit.world(-8, 0, 1.6), heading=0, travel=8, out=0.6, phase=0, warnSound="steam", hitSound="punch", reach=3, **beat),
    dict(type="snap", model="sumo_demo_jaw", position=kit.world(15, 20, 1.2), heading=0, **{"from": -60, "to": 0}, out=0.4, phase=0, warnSound="creak", hitSound="bite", reach=9,
         crush={"from": kit.world(11, 12, -1), "to": kit.world(19, 19, 3)}, **beat),
    dict(type="roll", model="sumo_demo_drum", position=kit.world(5, -37.0, -2), heading=0, startAngle=0, speedStart=1, speedEnd=1, speedUpTime=1),
    dict(type="punch", model="sumo_demo_pad", position=kit.world(20, -36, 0), heading=90, pitch=60, travel=5, out=0.4, phase=0, reach=5, hitSound="boing", **beat),
    dict(type="snap", model="sumo_demo_flap", position=kit.world(0, 30, 0), heading=0, **{"from": 0, "to": 20}, windup=0, wait=4, warn=1.5, out=4, hold=2, back=4, phase=0,
         warnSound="alarm", hitSound="rumble", reach=17, joint=kit.JOINT),
    kit.decor("KitDemo_Boulder", type="turntable", position=kit.world(0, 0, 2), startAngle=0, speedStart=0.2, speedEnd=0.2, speedUpTime=1, offset=[40, 0, 0], spin=-20),
], 60, {"theme": "night"}, listed=False)
