"""Makes the arena IcebergAhead: an ocean liner of about 1912 that broke in two beside an iceberg, at night on a black sea.

Run from the repo root: blender -b --factory-startup --python tools/moving/iceberg_ahead.py

                 B B B B B B B B B B B B B (the iceberg, 30 m high)
       R   A A A L L L L L L L L L L L L L L L L    L  the ledge at its foot, snow, floor at 1.2
       R   N N N L L L L L L L L L L L L L L L L    A  an arch of ice over the way N to the floes
       R            /  /          /  /              /  two ramps of ice from the deck up to the ledge
       R  b b b b b M M M M M M M M M s s s s s     M  the boat deck between the funnels, floor at 0
       R  b b b b b M M F D D D F M M s s s s s     b  BOW, a floor that dips 16 degrees into the sea after a foghorn
       R            M M M M M M M M M               s  STERN, a floor that rises 18 degrees after the hull groans
       R                    G G                     F  funnels: the west one falls across the deck to the south and is hoisted back
       R C C C C W W W W W W W W W W W              D  a deckhouse with the glass dome of the grand staircase
       R C C C C W W W W W W W W W W W              G  a gangway from the deck to the wreckage, a lifeboat swings across it
                                                    W  wreckage frozen together: a raft with a door on it, lifeboats, trunks, a piano
                                                    R C N  ice floes frozen into a way round the bow: the loop without the dangers
Four parts that cars touch: bow and stern (snap, out of phase), the falling funnel (snap with crush) and the lifeboat (swing).
"""
import sys
from math import atan2, cos, hypot, pi, radians, sin, sqrt, tan
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector  # noqa: E402
from looks import X, Y, cloud, noise, rbox, tint  # noqa: E402

A = "IcebergAhead_"
k = kit.Kit("IcebergAhead")
MX, MY = 16.0, 15.0  # the boat deck reaches from -MX to MX and -MY to MY, floor at 0
END, END_W = 28.0, 20.0  # m, how far the stern reaches from its hinge, and how wide bow and stern are there
BOW_LEN = 25.0  # m, the bow: its tip stays 6 m from the floes, no slot a car wedges in
LEAN, BOW_DIP, STERN_RISE, WIND = 20.0, 16.0, 18.0, 2.0  # degrees: the underside, how far they tilt, and the other way first
HULL = 16.0  # m from the deck down to the keel
SEA = -15.0  # the water
LEDGE_Z = 1.2  # the ledge at the foot of the iceberg
RAMPS = ((-13.0, -5.0), (5.0, 13.0))  # x of the ramps of ice, from y = MY to 22
LEDGE = (-30.0, 30.0, 22.0, 44.0)
GANG = (2.0, 10.0, -23.0, -MY)
WRECK = (-26.0, 22.0, -41.0, -23.0)
RUN = (-56.0, -47.0)  # x of the way of floes round the bow
F_R, F_H, F_UP = 3.0, 15.0, 1.5  # funnel radius, height and how high the falling one's bottom is above the deck
FALL_X, STAY_X = -7.0, 7.0  # x of the falling funnel and the one that stays
BOAT = (6.0, -19.0, 12.5)  # the pivot of the lifeboat over the gangway
BOAT_L = 12.1  # m from the pivot down to its keel
TRIM_W, BAND = 0.35, 0.3


def d(v):
    return radians(v)


def flat(v, steps=48):
    return np.round(np.clip(v, 0, 1) * steps) / steps


# ---------------------------------------------------------------- textures and materials: 7 pictures

rgb, height = looks.planks((0.82, 0.82, 0.82), count=16, worn=0.3)
PLANK, PLANK_NM = k.texture("planks", flat(rgb, 32)), k.normal("planks", flat(height, 24), 2.5)


def ice():
    """Snow with patches of blue ice and cracks"""
    rgb, h = looks.ground((0.9, 0.94, 1.0), (0.52, 0.72, 0.95), 0.42)
    crack = np.clip(1 - np.abs(noise(5) - 0.5) / 0.012, 0, 1) * np.clip(cloud(3) * 2 - 0.6, 0, 1)
    rgb = looks.mix(rgb, (0.25, 0.42, 0.62), crack * 0.8)
    return flat(rgb, 40), h - crack * 0.6


rgb, height = ice()
ICE, ICE_NM = k.texture("ice", flat(rgb, 28)), k.normal("ice", flat((height[::2, ::2] + height[1::2, ::2] + height[::2, 1::2] + height[1::2, 1::2]) / 4, 40), 2.0)
rgb, height = looks.painted((0.8, 0.8, 0.8), rust=0.1, panels=2, rivets=8)
STEEL, STEEL_NM = k.texture("steel", flat(rgb, 32)), k.normal("steel", flat(height, 24), 2.0)


def sea():
    """Dark blue water: long crests that run into each other, and the moon glinting on some of them, seamless"""
    swell = noise(3, 7) * 0.6 + noise(7, 19) * 0.4
    crest = (1 - np.abs(noise(4, 13) * 2 - 1)) ** 5 * 0.6 + (1 - np.abs(noise(9, 31) * 2 - 1)) ** 6 * 0.4
    rgb = looks.mix(tint(0.5 + 0.7 * swell, (0.03, 0.09, 0.2)), (0.2, 0.42, 0.62), np.clip(crest * (0.35 + swell) * 1.1, 0, 1))
    glint = np.clip(crest * noise(23, 61) * 2.6 - 1.15, 0, 1)
    return flat(looks.mix(rgb, (0.8, 0.9, 1.0), glint), 28)


SEAWATER = k.texture("sea", sea())

deck = k.material("deck", (0.78, 0.55, 0.36), texture=PLANK, normal=PLANK_NM, rough=0.6)
frost = k.material("frost", (0.72, 0.84, 0.95), texture=PLANK, normal=PLANK_NM, rough=0.2)
wreckwood = k.material("wreckwood", (0.42, 0.3, 0.22), texture=PLANK, normal=PLANK_NM, rough=0.75)
snow = k.material("snow", (0.95, 0.97, 1.0), texture=ICE, normal=ICE_NM, rough=0.5)
floe = k.material("floe", (0.7, 0.86, 1.0), texture=ICE, normal=ICE_NM, rough=0.25)
berg = k.material("berg", (0.78, 0.9, 1.0), texture=ICE, normal=ICE_NM, rough=0.3, glow=(0.06, 0.13, 0.21))
deepice = k.material("deepice", (0.36, 0.6, 0.86), texture=ICE, normal=ICE_NM, rough=0.2, glow=(0.03, 0.12, 0.23))
heart = k.material("iceheart", (0.42, 0.76, 1.0), texture=ICE, normal=ICE_NM, rough=0.2, glow=(0.07, 0.29, 0.47))  # the light inside the ice
bergsnow = k.material("bergsnow", (0.95, 0.98, 1.0), texture=ICE, normal=ICE_NM, rough=0.6, glow=(0.1, 0.14, 0.19))
foam = k.material("foam", (0.75, 0.88, 1.0), texture=ICE, rough=0.7, glow=(0.12, 0.17, 0.22))
glint = k.material("glint", (0.7, 0.85, 1.0), rough=0.2, glow=(0.5, 0.64, 0.8))
black = k.material("hull", (0.05, 0.05, 0.06), texture=STEEL, normal=STEEL_NM, rough=0.4)
red = k.material("bottom", (0.45, 0.05, 0.03), texture=STEEL, normal=STEEL_NM, rough=0.5)
white = k.material("white", (1.0, 0.98, 0.93), texture=STEEL, normal=STEEL_NM, rough=0.45, glow=(0.11, 0.1, 0.09))
buff = k.material("funnel", (0.85, 0.55, 0.2), texture=STEEL, normal=STEEL_NM, rough=0.45)
soot = k.material("soot", (0.03, 0.03, 0.03), texture=STEEL, normal=STEEL_NM, rough=0.6)
ember = k.material("ember", (0.5, 0.12, 0.03), texture=ICE, rough=0.9, glow=(0.55, 0.13, 0.03))  # the fires below, seen down a funnel
inside = k.material("inside", (0.16, 0.13, 0.11), texture=STEEL, normal=STEEL_NM, rough=0.8)
gold = k.material("gold", (1.0, 0.75, 0.25), rough=0.3, glow=(0.55, 0.38, 0.08))
cyan = k.material("icetrim", (0.4, 0.85, 1.0), rough=0.3, glow=(0.2, 0.6, 0.9))
orange = k.material("orange", (1.0, 0.35, 0.05), rough=0.4, glow=(0.6, 0.18, 0.02))
porthole = k.material("porthole", (1.0, 0.8, 0.45), rough=0.3, glow=(1.0, 0.72, 0.35))
glass = k.material("glass", (0.95, 0.85, 0.55), rough=0.1, glow=(0.6, 0.48, 0.25), opacity=0.55)
brass = k.material("brass", (0.8, 0.6, 0.25), rough=0.25, metal=0.9)
iron = k.material("iron", (0.12, 0.12, 0.13), texture=STEEL, normal=STEEL_NM, rough=0.5, metal=0.6)
rope = k.material("rope", (0.75, 0.65, 0.45), texture=PLANK, rough=0.8)
hazard = k.material("hazard", (1.0, 0.8, 0.05), rough=0.4, glow=(0.35, 0.25, 0.0))
water = k.material("water", (0.7, 0.8, 1.0), texture=SEAWATER, normal=ICE_NM, glowmap=SEAWATER, glow=(0.3, 0.36, 0.45), rough=0.12, scroll=(1, 0.3, 0.012))
mist = [k.material(f"mist{q}", (0.5, 0.62, 0.85), texture=SEAWATER, glowmap=SEAWATER, glow=(0.2, 0.25, 0.32), rough=0.4, opacity=o, scroll=(1, 0.3, 0.012))
        for q, o in (("a", 0.6), ("b", 0.25))]  # where the sea ends in the night
flame = k.material("flare", (1.0, 0.25, 0.15), rough=0.3, glow=(1.0, 0.2, 0.1))
spark = k.material("spark", (1.0, 0.85, 0.4), rough=0.3, glow=(1.0, 0.8, 0.35))
smoke = k.material("smoke", (0.6, 0.58, 0.6), rough=1.0, opacity=0.3, glow=(0.05, 0.045, 0.045))
lamp = k.material("lantern", (1.0, 0.85, 0.5), rough=0.3, glow=(1.0, 0.75, 0.35))
varnish = k.material("varnish", (0.55, 0.32, 0.16), texture=PLANK, normal=PLANK_NM, rough=0.3)
piano = k.material("piano", (0.02, 0.02, 0.025), rough=0.12)
ivory = k.material("ivory", (0.92, 0.9, 0.82), rough=0.3)
leather = k.material("leather", (0.35, 0.18, 0.08), texture=STEEL, rough=0.6)


# ---------------------------------------------------------------- floors

def floor(v, c, box, z0, z1=None, mat=deck, side=None, trim=gold, open_=None, deep=0.6, taper=0.0, cdeep=3.0, uv=6.0):
    """A rectangular floor, its top from z0 at the south edge to z1 at the north edge, with a trim along the parts of its edges one can
    fall off. open_: per side W E S N, True, False or a list of (from, to) along that side that is open. The collision is one block"""
    x0, x1, y0, y1 = box
    z1 = z0 if z1 is None else z1
    side = side or mat
    open_ = {"W": True, "E": True, "S": True, "N": True, **(open_ or {})}

    def z(y):
        return z0 + (z1 - z0) * (y - y0) / (y1 - y0)

    def spans(s):
        o = open_[s]
        return [(-1e9, 1e9)] if o is True else (o or [])

    def is_open(s, t):
        return any(a <= t <= b for a, b in spans(s))
    xs, ys = {x0, x0 + TRIM_W, x1 - TRIM_W, x1}, {y0, y0 + TRIM_W, y1 - TRIM_W, y1}
    for s in "SN":
        xs |= {t for span in spans(s) for t in span if x0 < t < x1}
    for s in "WE":
        ys |= {t for span in spans(s) for t in span if y0 < t < y1}
    xs, ys = sorted(xs), sorted(ys)
    nx, ny = len(xs) - 1, len(ys) - 1
    verts = [(x, y, z(y)) for y in ys for x in xs]
    faces, mats = [], []
    for j in range(ny):
        for i in range(nx):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            edge = (cy < y0 + TRIM_W and is_open("S", cx)) or (cy > y1 - TRIM_W and is_open("N", cx)) or \
                (cx < x0 + TRIM_W and is_open("W", cy)) or (cx > x1 - TRIM_W and is_open("E", cy))
            faces.append((j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i))
            mats.append(trim if edge else mat)
    rim = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(ny)] + [(i, ny) for i in range(nx, 0, -1)] + [(0, j) for j in range(ny, 0, -1)]
    inset = {s: (taper if spans(s) else 0.6) for s in "WESN"}

    def under(x, y):
        return (x0 + inset["W"] + (x - x0) * (x1 - x0 - inset["W"] - inset["E"]) / (x1 - x0),
                y0 + inset["S"] + (y - y0) * (y1 - y0 - inset["S"] - inset["N"]) / (y1 - y0))
    n, top = len(rim), len(verts)
    for i, j in rim:
        verts.append((xs[i], ys[j], z(ys[j]) - BAND))
    for i, j in rim:
        verts.append((*under(xs[i], ys[j]), z(ys[j]) - deep))
    for q in range(n):
        (i, j), (i2, j2) = rim[q], rim[(q + 1) % n]
        a, b = j * (nx + 1) + i, j2 * (nx + 1) + i2
        mx, my = (xs[i] + xs[i2]) / 2, (ys[j] + ys[j2]) / 2
        s = "S" if j == j2 == 0 else "N" if j == j2 == ny else "W" if i == i2 == 0 else "E"
        faces += [(b, a, top + q, top + (q + 1) % n), (top + (q + 1) % n, top + q, top + n + q, top + n + (q + 1) % n)]
        mats += [trim if is_open(s, mx if s in "SN" else my) else side, side]
    faces.append(tuple(top + n + q for q in range(n))[::-1])
    mats.append(side)
    v.add(verts, faces, mats, uv=uv)
    cv = [(x, y, z(y) - h) for h in (cdeep, 0) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    c.add(cv, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat)


def floors():
    v, c = Mesh(), Mesh()
    gx0, gx1 = GANG[0], GANG[1]
    floor(v, c, (-MX, MX, -MY, MY), 0, mat=deck, side=white, open_={"S": [(-MX, gx0), (gx1, MX)], "N": [(-MX, RAMPS[0][0]), (RAMPS[0][1], RAMPS[1][0]), (RAMPS[1][1], MX)]})
    for x0, x1 in RAMPS:
        floor(v, c, (x0, x1, MY, LEDGE[2]), 0, LEDGE_Z, mat=floe, side=deepice, trim=cyan, open_={"S": False, "N": False}, deep=1.6, taper=1.2, uv=5.0)
    floor(v, c, LEDGE, LEDGE_Z, mat=snow, side=deepice, trim=cyan, deep=LEDGE_Z - SEA + 1, taper=2.5, uv=7.0,
          open_={"S": [(LEDGE[0], RAMPS[0][0]), (RAMPS[0][1], RAMPS[1][0]), (RAMPS[1][1], LEDGE[1])], "N": False, "W": [(LEDGE[2], 28.0)]})
    floor(v, c, GANG, 0, mat=wreckwood, side=iron, trim=orange, open_={"S": False, "N": False}, deep=0.8, uv=4.0)
    floor(v, c, WRECK, 0, mat=wreckwood, side=deepice, trim=orange, deep=-SEA + 1, taper=4.5, uv=5.0,
          open_={"N": [(WRECK[0], gx0), (gx1, WRECK[1])], "W": [(WRECK[2], -38.0), (-26.0, WRECK[3])]})
    floor(v, c, (RUN[1], WRECK[0], -38.0, -26.0), 0, mat=floe, side=deepice, trim=cyan, open_={"W": False, "E": False}, deep=-SEA + 1, taper=3.2, uv=5.0)
    floor(v, c, (RUN[0], RUN[1], -38.0, 10.0), 0, mat=floe, side=deepice, trim=cyan, open_={"N": False, "E": [(-26.0, 10.0)]}, deep=-SEA + 1, taper=3.2, uv=5.0)
    floor(v, c, (RUN[0], RUN[1], 10.0, 28.0), 0, LEDGE_Z, mat=floe, side=deepice, trim=cyan, open_={"S": False, "N": False}, deep=-SEA + 1, taper=3.2, uv=5.0)
    floor(v, c, (RUN[0], RUN[1], 28.0, 40.0), LEDGE_Z, mat=floe, side=deepice, trim=cyan, open_={"S": False, "E": False}, deep=-SEA + 1, taper=3.2, uv=5.0)
    floor(v, c, (RUN[1], LEDGE[0], 28.0, 40.0), LEDGE_Z, mat=snow, side=deepice, trim=cyan, open_={"W": False, "E": False, "N": False}, deep=LEDGE_Z - SEA + 1, taper=2.5, uv=7.0)
    floe_dressing(v)
    k.static(A + "Floors", v, c)


def floe_dressing(v):
    """The way round the bow is floes frozen together: dark seams across it, sunk in"""
    x0, x1 = RUN
    for q, y in enumerate((-31.0, -22.0, -13.0, -4.0, 4.5, 33.0)):
        z = 0.0 if y < 28 else LEDGE_Z
        rs = np.random.default_rng(120 + q)
        pts = [(x0 + TRIM_W + (x1 - x0 - 2 * TRIM_W) * t, y + rs.normal() * 0.35) for t in np.linspace(0, 1, 6)]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            looks.plate(v, [(ax, ay - 0.09), (bx, by - 0.09), (bx, by + 0.09), (ax, ay + 0.09)], z + 0.008, 0.05, deepice)


# ---------------------------------------------------------------- bow and stern

def end_width(y, stern):
    if stern:
        return END_W if y <= 20 else END_W * sqrt(max(0.05, 1 - ((y - 20) / 9.2) ** 2))
    return END_W if y <= 14 else END_W - (END_W - 6.0) * ((y - 14) / (BOW_LEN - 14)) ** 1.6


def tilting_floor(m, wfun, deep, mat, cell=2.5, seam=kit.SEAM, length=END):
    """kit.hinged_floor, but as wide as wfun(y) at y: the hinge is the model's x axis at the height of the floor"""
    w0 = wfun(seam)
    nx, ny = max(1, round(w0 / cell)), max(1, round((length - seam) / cell))
    us, ys = [i / nx - 0.5 for i in range(nx + 1)], [seam + (length - seam) * j / ny for j in range(ny + 1)]
    # below only a few rows of corners: the underside and the sides may have long triangles, the deck may not
    rows = [0, 1, ny // 2, ny]
    verts = [(u * wfun(y), y, 0.0) for y in ys for u in us] + [(u * wfun(ys[j]), ys[j], -min(deep, 0.01 + (ys[j] - seam) / tan(d(LEAN)))) for j in rows for u in (us[0], us[-1])]
    row, below = nx + 1, (nx + 1) * (ny + 1)
    faces = [(j * row + i, j * row + i + 1, (j + 1) * row + i + 1, (j + 1) * row + i) for j in range(ny) for i in range(nx)]
    for q in range(len(rows) - 1):
        a = below + 2 * q
        faces.append((a, a + 2, a + 3, a + 1))
    for side, turn in ((0, 1), (1, -1)):  # west, and east the other way round: every edge once each way, a closed shape
        def t(j):
            return j * row + side * nx
        fan = []
        for q in range(len(rows) - 1):
            ra, rb = rows[q], rows[q + 1]
            la, lb, split = below + 2 * q + side, below + 2 * q + 2 + side, (ra + rb) // 2
            fan += [(t(j), t(j + 1), la if j < split else lb) for j in range(ra, rb)]
            fan.append((t(split), lb, la))
        faces += [f[::turn] for f in fan]
    last = len(rows) - 1
    faces.append((below, below + 1, *range(nx, -1, -1)))
    faces.append((below + 2 * last + 1, below + 2 * last, *(ny * row + i for i in range(nx + 1))))
    m.add(verts, faces, mat)


def cell_box(m, box, z0, z1, mat, cell=3.0):
    """Collision of a box on a deck, its top and bottom in cells: no triangle there is longer than a car (4.5 m)"""
    x0, x1, y0, y1 = box
    nx, ny = max(1, round((x1 - x0) / cell)), max(1, round((y1 - y0) / cell))
    row, half = nx + 1, (nx + 1) * (ny + 1)
    verts = [(x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny, z) for z in (z0, z1) for j in range(ny + 1) for i in range(row)]
    faces = []
    for j in range(ny):
        for i in range(nx):
            a = j * row + i
            faces += [(a, a + row, a + row + 1, a + 1), (half + a, half + a + 1, half + a + row + 1, half + a + row)]
    rim = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(ny)] + [(i, ny) for i in range(nx, 0, -1)] + [(0, j) for j in range(ny, 0, -1)]
    for (i, j), (i2, j2) in zip(rim, rim[1:] + rim[:1]):
        a, b = j * row + i, j2 * row + i2
        faces.append((a, b, half + b, half + a))
    m.add(verts, faces, mat)


def add_uv(m, verts, faces, mats, uv=4.0, top_uv=5.0):
    """Mesh.add with the pictures box mapped, but on what faces up the planks run along y"""
    given = []
    for f in faces:
        p = [Vector(verts[i]) for i in f]
        n = (p[1] - p[0]).cross(p[2] - p[0])
        if len(p) > 3 and n.length < 1e-9:
            n = (p[2] - p[0]).cross(p[3] - p[0])
        a = [abs(c) for c in n]
        axis = a.index(max(a))
        if axis == 2:
            given.append([(q.y / top_uv, q.x / top_uv) for q in p])
        elif axis == 0:
            given.append([(q.y / uv, q.z / uv) for q in p])
        else:
            given.append([(q.x / uv, q.z / uv) for q in p])
    m.add(verts, faces, mats, uvs=given)


def hull(v, stern, floor_mat):
    """The deck and the hull of bow or stern, from the hinge (y = SEAM) to its end. Under the hinge it leans away like the floor"""
    end = END if stern else BOW_LEN
    ys = [kit.SEAM, 0.5, 1.2, 2.2, 3.4, 4.8] + [4.8 + (end - 4.8) * i / 12 for i in range(1, 13)]
    rings = []
    for y in ys:
        h, dd = end_width(y, stern) / 2, min(HULL, 0.01 + (y - kit.SEAM) / tan(d(LEAN)))
        if not stern and y > BOW_LEN - 6:
            dd = min(dd, HULL - (y - BOW_LEN + 6) * 0.9)
        if stern and y > 18.5:
            dd = min(dd, HULL - (y - 18.5) * 1.0)
        low = [max(zz, -dd) for zz in (-BAND, -1.8, min(-1.8, -dd + 3.0), -dd)]
        b = h * (0.82 if not stern else 0.75)
        rings.append([(-h, y, 0), (-h + TRIM_W, y, 0), (h - TRIM_W, y, 0), (h, y, 0), (h, y, low[0]), (h, y, low[1]), (h * 0.99, y, low[2]),
                      (b, y, low[3]), (-b, y, low[3]), (-h * 0.99, y, low[2]), (-h, y, low[1]), (-h, y, low[0])])
    seg = [gold, floor_mat, gold, gold, white, black, red, red, red, black, white, gold]
    n, verts, faces, mats = 12, [p for r in rings for p in r], [], []
    for r in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i))
            mats.append(seg[i])
    faces += [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
    mats += [inside, black]
    add_uv(v, verts, faces, mats)
    # portholes in two rows along both sides, lit
    for y in np.arange(5.5, end - 3, 1.6):
        h = end_width(y, stern) / 2
        for zz in (-2.6, -4.1, -5.6):
            for s in (-1, 1):
                v.add(*disc(), porthole, matrix=T((s * (h + 0.005), y, zz)) @ R(d(90 * s), 4, "Y"))
        for s in (-1, 1):  # the windows of the promenade in the white band
            v.box((s * h, y, -1.05), (0.06, 0.75, 0.85), porthole)


def disc(r=0.28, n=6, thick=0.04):
    verts = [(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), z) for z in (-thick, thick * 0.5) for i in range(n)]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return verts, faces


def davit_boat(v, matrix):
    """A lifeboat hanging outboard from two davits, made at the side of the hull that faces +y at y = 0: it hangs at y = 1.7, deck at z = 0"""
    boat_hull(v, [white, white, white, white, white, white, varnish, white], keel=-1.9, matrix=matrix @ T((0, 1.7, 0)))
    v.box((0, 1.7, -0.75), (6.0, 2.0, 0.06), white, matrix=matrix)  # its canvas cover
    for x in (-2.6, 2.6):
        v.tube([(x, 0.05, -3.2), (x, 0.3, -0.6), (x, 0.9, 0.5), (x, 1.7, 0.7)], 0.12, white, n=6, matrix=matrix)
        v.tube([(x, 1.7, 0.65), (x * 0.95, 1.7, -0.6)], 0.03, rope, n=4, matrix=matrix)


def cabin(v, box, z0, high, roof=True, doors=(), step=1.25, sides="WESN"):
    """White superstructure: a chamfered block, a row of lit windows in frames, a rail round its roof. doors: (side, x or y)"""
    x0, x1, y0, y1 = box
    rbox(v, ((x0 + x1) / 2, (y0 + y1) / 2, z0 + high / 2 - 0.05), (x1 - x0, y1 - y0, high + 0.1), white, r=0.12)
    rbox(v, ((x0 + x1) / 2, (y0 + y1) / 2, z0 + high + 0.08), (x1 - x0 + 0.3, y1 - y0 + 0.3, 0.14), varnish, r=0.04)  # the edge of its roof
    for s in sides:
        a, b = (y0, y1) if s in "WE" else (x0, x1)
        count = max(1, int((b - a - 0.8) / step))
        for q in range(count):
            t = (a + b) / 2 + (q - (count - 1) / 2) * step
            door = any(side == s and abs(t - at) < step / 2 for side, at in doors)
            wide, tall, up = (0.85, 1.95, 1.0) if door else (0.75, 0.85, high * 0.6)
            at = (x0 if s == "W" else x1, t) if s in "WE" else (t, y0 if s == "S" else y1)
            for grow, thick, mat in ((0.16, 0.05, brass if not door else iron), (0.0, 0.1, porthole if not door else varnish)):
                size = (thick, wide + grow, tall + grow) if s in "WE" else (wide + grow, thick, tall + grow)
                v.box((*at, z0 + up), size, mat)
            if door:  # its round window
                v.box((*at, z0 + 1.45), (0.14, 0.35, 0.35) if s in "WE" else (0.35, 0.14, 0.35), porthole)
    if roof:
        z = z0 + high + 0.14
        rail(v, [(x0 + 0.1, y0 + 0.1, z), (x1 - 0.1, y0 + 0.1, z), (x1 - 0.1, y1 - 0.1, z), (x0 + 0.1, y1 - 0.1, z), (x0 + 0.1, y0 + 0.1, z)], 0.95, white, white, every=1.9, radius=0.035)


def cowl(v, x, y, z, turn, size=1.0):
    """A ventilator with its red mouth"""
    mt = T((x, y, z)) @ R(d(turn), 4, "Z") @ M.Scale(size, 4)
    v.tube([(0, 0, 0), (0, 0, 1.6), (0.2, 0, 2.2), (0.75, 0, 2.5)], 0.38, white, n=10, matrix=mt)
    v.lathe([(0.4, 0.0), (0.62, 0.35), (0.6, 0.45)], [white, red, red, red], n=12, matrix=mt @ T((0.75, 0, 2.5)) @ R(d(90), 4, "Y"))


def rail(v, points, height, post, bar, every=1.9, radius=0.035, rails=(0.5, 1.0)):
    """looks.fence with a fraction of its triangles"""
    for a, b in zip(points, points[1:]):
        a, b = Vector(a), Vector(b)
        count = max(1, round((b - a).length / every))
        for q in range(count + (tuple(b) == tuple(points[-1]))):
            v.box(a.lerp(b, q / count) + Vector((0, 0, height / 2)), (radius * 2.2, radius * 2.2, height), post)
        for h in rails:
            v.tube([a + Vector((0, 0, height * h)), b + Vector((0, 0, height * h))], radius, bar, n=4)


def bent_rail(v, a, b, out, seed):
    """What is left of the railing along an open edge from a to b (x, y at z = 0): folded outwards over the side, with pieces missing"""
    rs = np.random.default_rng(seed)
    a, b = Vector((*a, 0)), Vector((*b, 0))
    count = max(2, round((b - a).length / 1.5))
    tops = []
    for q in range(count + 1):
        foot = a.lerp(b, q / count) + Vector((out[0], out[1], 0)) * 0.03 + Vector((0, 0, -0.12))
        lean = d(38 + 38 * rs.random())
        top = foot + Vector((out[0] * sin(lean), out[1] * sin(lean), cos(lean))) * 1.1
        v.tube([foot, top], 0.045, white, n=4)
        tops.append((foot, top))
    for (f0, t0), (f1, t1) in zip(tops, tops[1:]):
        if rs.random() < 0.8:
            v.tube([t0, t1.lerp(t0, 0.03)], 0.04, white, n=4)
        if rs.random() < 0.8:
            v.tube([f0.lerp(t0, 0.5), f1.lerp(t1, 0.53)], 0.03, white, n=4)


def chevrons(v, width, y0, count=3):
    """Yellow arrows sunk into a deck that tilts, pointing away from the hinge: what moves"""
    for q in range(count):
        y = y0 + 1.6 * q
        for s in (-1, 1):
            looks.plate(v, [(s * 0.0, y + 0.9), (s * width / 2, y), (s * width / 2, y - 0.7), (0.0, y + 0.2)][::s], 0.008, 0.05, hazard)


def funnel(v, c, x, y, base, coarse, sides=6, stays=True):
    """A cream funnel with a black top on the deck, standing at base"""
    v.lathe([(F_R * 1.06, base - 0.05), (F_R * 1.06, base + 0.6), (F_R, base + 0.7), (F_R, base + F_H - 3.0), (F_R, base + F_H - 0.2), (F_R * 1.04, base + F_H),
             (F_R * 0.92, base + F_H), (F_R * 0.9, base + F_H - 2.6)], [iron, iron, buff, soot, soot, soot, soot, inside, ember], n=28, matrix=T((x, y, 0)))
    v.tube([(x - F_R - 0.25, y, base + 0.7), (x - F_R - 0.25, y, base + F_H + 0.8)], 0.22, buff, n=8)  # a steam pipe
    v.lathe([(F_R + 0.02, base + F_H * 0.52), (F_R + 0.08, base + F_H * 0.53), (F_R + 0.02, base + F_H * 0.54)], brass, n=28, matrix=T((x, y, 0)))
    for q in range(4 if stays else 0):  # stays
        a = pi / 4 + q * pi / 2
        looks.rope(v, (x + F_R * cos(a), y + F_R * sin(a), base + F_H - 2.5), (x + (F_R + 4.5) * cos(a), y + (F_R + 4.5) * sin(a), base + 0.1), 0.3, 0.05, rope)
    if c is not None:
        c.lathe(coarse, iron, n=sides, matrix=T((x, y, 0)))


def end_part(stern):
    v, c = Mesh(), Mesh()
    floor_mat = frost
    tilting_floor(c, lambda y: end_width(y, stern), 2.0, floor_mat, length=END if stern else BOW_LEN)
    hull(v, stern, floor_mat)
    fy, house = 8.6, (-3.2, 3.2, 5.0, 14.0)
    funnel(v, None, 0, fy, 2.6, None, stays=False)
    x0, x1, y0, y1 = house
    yb, out = (y1, 3.2) if stern else (y0, -3.2)  # the stern throws cars back to the hinge, the bow towards its tip
    wedge = [(x0, yb), (x1, yb), (x1 / 2, yb + out / 2), (0, yb + out), (x0 / 2, yb + out / 2)]
    ya = y0 if stern else y1  # the house and its pointed end as one closed block, corners at most 3 m apart along its walls
    ring = [(x0, ya), (0, ya), (x1, ya)] + [(x1, ya + (yb - ya) * q / 3) for q in (1, 2)] + [(x1, yb), (x1 / 2, yb + out / 2), (0, yb + out), (x0 / 2, yb + out / 2), (x0, yb)] + [(x0, ya + (yb - ya) * q / 3) for q in (2, 1)]
    c.add(*prism_outline(ring, -0.1, 2.7), white)
    inner = [(x0 + 0.02, yb - 0.02 * out / abs(out)), (x1 - 0.02, yb - 0.02 * out / abs(out))] + wedge[2:]
    v.add(*prism_outline(inner, -0.05, 2.5), white)
    v.add(*prism_outline([(x * 0.8, yb + (y - yb) * 0.8 - 0.02 * out / abs(out)) for x, y in inner], 2.49, 2.62), gold)
    c.lathe([(F_R, 2.6), (F_R, 2.6 + F_H)], buff, n=5, matrix=T((0, fy, 0)))
    cabin(v, house, 0, 2.6, doors=(("W", 7.0), ("E", 11.0), ("S", 0.0)))
    for s in (-1, 1):
        cowl(v, s * 2.4, 5.7, 2.7, 90 - s * 60)
        cowl(v, s * 2.4, 12.6 if stern else 11.2, 2.7, 90 - s * 40, 0.9)
        looks.plate(v, looks.circle(0.9, 16, s * 6.5, 16.5), 0.008, 0.05, brass)  # hatches, flush with the deck
        for y in (5.0, 14.0):  # lifeboats on their davits
            davit_boat(v, T((s * END_W / 2, y, 0)) @ R(d(-90 * s), 4, "Z"))
        ys = np.linspace(18.4 if stern else 16.6, BOW_LEN - 0.6 if not stern else 20.6, 6 if not stern else 2)
        for q, (ya, yb) in enumerate(zip(ys + 0.2, ys[1:] - 0.2)):  # the railing, torn and bent
            bent_rail(v, (s * end_width(ya, stern) / 2, ya), (s * end_width(yb, stern) / 2, yb), (s, 0), 300 + q + 10 * s)
        bent_rail(v, (s * END_W / 2, 8.6), (s * END_W / 2, 10.4), (s, 0), 330 + s)
        # torn plates and beams where the hull broke, they stay below the deck and go up and down with it
        rs = np.random.default_rng(340 + s)
        for q in range(4):
            z = -1.4 - 1.5 * q
            yy = 0.9 + (-z) / tan(d(LEAN))
            v.add(*prism_outline([(0.0, 0.0), (1.5 + rs.random(), 0.3), (0.5, 0.9 + rs.random())], -0.04, 0.04), black, matrix=T((s * (END_W / 2 + 0.03), yy + 1.0, z)) @ R(d(180 + 40 * rs.random()), 4, "X") @ R(d(90), 4, "Y"))
    chevrons(v, END_W - 3.0, 1.0)
    if stern:  # the after deckhouse: a second storey behind the funnel with the smoking room's glass roof
        cabin(v, (-2.6, 2.6, 11.9, 13.8), 2.74, 2.2, roof=False)
        v.box((0, 12.85, 5.1), (3.6, 1.1, 0.3), glass)
        top = Vector((0, fy + 0.5, 2.6 + F_H - 1.5))
        end = Vector((0, 27.6, 5.6))
    else:  # the bridge, with its wings out over both sides high above the deck
        cabin(v, (-4.4, 4.4, 11.8, 14.2), 2.76, 2.3, step=0.95)
        for s in (-1, 1):
            rbox(v, (s * 7.0, 13.0, 2.95), (5.4, 1.7, 0.2), varnish, r=0.05)
            rail(v, [(s * 4.4, 13.8, 3.05), (s * 9.6, 13.8, 3.05)], 1.0, white, white, every=1.2, radius=0.035)
            rail(v, [(s * 4.4, 12.2, 3.05), (s * 9.6, 12.2, 3.05)], 1.0, white, white, every=1.2, radius=0.035)
            cabin(v, (*sorted((s * 8.6, s * 10.0)), 12.25, 13.75), 3.05, 2.1, roof=False, step=0.8)
            v.tube([(s * 3.2, 13.0, 1.9), (s * 5.6, 13.0, 2.85)], 0.1, white, n=6)
            v.ball((s * 9.3, 13.0, 5.45), 0.22, lamp if s > 0 else flame, n=8)
        top = Vector((0, fy + 0.5, 2.6 + F_H - 1.5))
        end = Vector((0, BOW_LEN - 6.0, 20.0))
    looks.rope(v, top, end, 1.6, 0.04, rope, parts=10)  # a string of lights from the funnel
    looks.bulbs(v, [top.lerp(end, q / 11) - Vector((0, 0, 6.4 * q / 11 * (1 - q / 11) + 0.15)) for q in range(1, 11)], 0.16, lamp)
    if not stern:
        my = BOW_LEN - 6.0  # the foremast with its crow's nest, on a mast house
        rbox(v, (0, my, 1.25), (2.4, 2.4, 2.5), white, r=0.15)
        c.box((0, my, 1.25), (2.4, 2.4, 2.6), white)
        v.tube([(0, my, 2.4), (0, my, 24.0)], 0.32, buff, n=10)
        v.lathe([(1.1, 13.2), (1.1, 14.8), (1.2, 14.9)], [white, white, white, white], n=16, matrix=T((0, my, 0)))
        v.ball((0, my, 15.4), 0.35, lamp, n=8)
        for zz in (8.0, 18.0):
            v.tube([(-3.5, my, zz), (3.5, my, zz)], 0.12, buff, n=6)
        looks.rope(v, (0, my, 23.5), (0, -6, 16.0), 1.5, 0.04, rope, parts=10)
        for s in (-1, 1):  # anchor chains, flush, from the windlass to the hawse pipes
            for i in range(10):
                t = i / 9
                v.box((s * (1.0 + 2.2 * t), my - 1.5 + 5.0 * t, 0.0), (0.25, 0.4, 0.016), iron)
        for s in (-1, 1):
            looks.plate(v, looks.circle(0.8, 16, s * 1.0, my - 2.0), 0.008, 0.05, brass)  # the windlass, flush
            anchor = T((s * (end_width(BOW_LEN - 2.5, False) / 2 + 0.15), BOW_LEN - 2.5, -2.6)) @ R(d(90 * s), 4, "Z")
            v.tube([(0, 0, 0.8), (0, 0, -1.6)], 0.16, iron, n=6, matrix=anchor)
            v.tube([(-1.0, 0, -1.3), (0, 0, -1.8), (1.0, 0, -1.3)], 0.14, iron, n=6, matrix=anchor)
        k.prop("sumo_film_ice_bow", "Iceberg Ahead bow", v, c, ground="ice", friction=0.6)
    else:
        for i, sx in enumerate((-4.6, 0.0, 4.6)):  # three propellers and the rudder under the stern, out of the water when it rises
            py, pz = 27.2 if i == 1 else 25.8, -HULL + 3.6
            v.tube([(sx * 0.9, py - 7, pz + 0.3), (sx, py + 0.3, pz)], 0.35, iron, n=8)
            v.tube([(sx, py - 0.8, pz), (sx * 0.8, py - 2.0, pz + 4.6)], 0.22, black, n=6)  # its bracket
            v.ball((sx, py + 0.4, pz), 0.6, brass, n=10)
            for q in range(3 if i != 1 else 4):
                a = q * 2 * pi / (3 if i != 1 else 4)
                v.box((0, 0, 1.4), (0.18, 0.9, 2.4), brass, matrix=T((sx, py + 0.4, pz)) @ R(a, 4, "Y") @ R(d(25), 4, "Z"))
        v.prism([(-1.0, 1.5), (-1.0, -5.5), (0.6, -5.8), (1.9, -3.5), (1.9, 0.0), (0.8, 1.5)], 0.45, red, matrix=T((0, 28.6, -HULL + 8.2)) @ R(d(90), 4, "Z"))  # the rudder
        wide = end_width(END, True)
        v.box((0, END, -1.05), (wide - 0.05, 0.1, 1.5), white)  # the flat of the stern: windows and portholes
        for x in np.arange(-3, 4) * 1.35:
            v.box((x, END + 0.05, -1.05), (0.8, 0.06, 0.85), porthole)
            v.add(*disc(), porthole, matrix=T((x, END + 0.005, -2.9)) @ R(d(-90), 4, "X"))
        v.box((0, END + 0.02, -1.95), (wide, 0.12, 0.12), gold)
        stern_rail = [(end_width(y, True) / 2 - 0.3, y) for y in np.linspace(21.0, END - 0.3, 6)]
        points = [(x, y, 0) for x, y in stern_rail] + [(-x, y, 0) for x, y in stern_rail[::-1]]
        rail(v, points, 1.1, white, white, every=1.4, radius=0.05, rails=(0.45, 0.95))
        cell_box(c, (0.2 - stern_rail[5][0], stern_rail[5][0] - 0.2, END - 0.6, END - 0.3), 0.0, 1.2, white)  # the rail at the very end is solid
        v.tube([(0, 27.6, 0.0), (0, 30.0, 6.0)], 0.1, white, n=6)  # the flagstaff over the stern
        v.box((0, 30.6, 5.0), (0.03, 1.4, 1.0), red)
        k.prop("sumo_film_ice_stern", "Iceberg Ahead stern", v, c, ground="ice", friction=0.6)


# ---------------------------------------------------------------- the falling funnel and the lifeboat

def falling_funnel():
    """Its hinge at the origin, at the south foot of the funnel: the funnel stands at y = F_R and falls to -y"""
    v, c = Mesh(), Mesh()
    funnel(v, None, 0, F_R, 0, None)
    for s in (-1, 1):  # the lugs of the hinge
        rbox(v, (s * 1.6, 0.25, 0.4), (0.5, 0.9, 1.2), iron, r=0.1)
    c.lathe([(F_R, 0.0), (F_R, 2.5), (F_R, 5.0), (F_R, 7.5), (F_R, 10.0), (F_R, 12.5), (F_R, F_H)], iron, n=10, matrix=T((0, F_R, 0)))
    k.prop("sumo_film_ice_funnel", "Iceberg Ahead funnel", v, c, ground="metal", friction=0.5)


def boat_hull(m, mats, length=7.0, beam=2.6, depth=1.3, keel=0.0, n=10, upside=False, matrix=None, open_top=True):
    """A clinker lifeboat along x, its keel at z = keel, pointed at both ends"""
    rings = []
    for i in range(n + 1):
        t = i / n
        w = beam / 2 * max(0.05, sin(pi * t) ** 0.6)
        dd = depth * (0.55 + 0.45 * sin(pi * t) ** 0.4)
        x = -length / 2 + length * t
        ring = [(x, -w, depth), (x, -w * 0.92, depth - dd * 0.55), (x, -w * 0.4, depth - dd), (x, w * 0.4, depth - dd), (x, w * 0.92, depth - dd * 0.55), (x, w, depth),
                (x, w * 0.86, depth - 0.45 * min(1, dd)), (x, -w * 0.86, depth - 0.45 * min(1, dd))][:8 if open_top else 6]
        if upside:
            ring = [(px, py, depth - pz) for px, py, pz in ring]
        rings.append([(px, py, pz + keel) for px, py, pz in ring])
    m.loft(rings, mats, matrix=matrix)


def lifeboat():
    """Hangs from the pivot at the origin, along x: it swings around the x axis"""
    v, c = Mesh(), Mesh()
    keel = -BOAT_L
    boat_hull(v, [white, white, white, white, white, white, varnish, white], keel=keel)
    for x in (-2.0, 0.0, 2.0):
        v.box((x, 0, keel + 1.05), (0.35, 2.3, 0.1), varnish)  # thwarts
    for s in (-1, 1):
        v.tube([(-2.5, s * 1.25, keel + 1.35), (2.5, s * 1.25, keel + 1.35)], 0.07, varnish, n=5)  # oars along the gunwales
    v.ball((2.8, 0, keel + 1.6), 0.22, lamp, n=8)
    for s in (-1, 1):
        v.tube([(s * 2.9, 0, keel + 1.3), (s * 0.6, 0, -0.9)], 0.05, rope, n=5)
        v.tube([(s * 2.9, 0.15, keel + 1.3), (s * 0.6, 0.15, -0.9)], 0.05, rope, n=5)
        v.lathe([(0.3, -1.4), (0.3, -0.6)], iron, n=8, matrix=T((s * 0.6, 0, 0)))  # blocks
    v.box((0, 0, -0.3), (2.0, 0.4, 0.4), iron)
    boat_hull(c, iron, keel=keel, n=4, length=7.0, beam=2.6, open_top=False)
    k.prop("sumo_film_ice_boat", "Iceberg Ahead lifeboat", v, c, ground="rubber", friction=0.5)


# ---------------------------------------------------------------- what stands still

def ship():
    """The middle of the liner: its hull under the deck with the torn ends, the funnel that stays, the deckhouse with the dome"""
    v, c, far = Mesh(), Mesh(), Mesh()
    top = -0.62
    for s in (-1, 1):  # the sides, white above and black, red at the water
        for z0, z1, mat in ((top, -1.8, white), (-1.8, -HULL + 3.0, black), (-HULL + 3.0, -HULL - 1.0, red)):
            v.box((0, s * (MY - 0.25), (z0 + z1) / 2), (2 * MX - 2.0, 0.5, z0 - z1), mat, uv=4.0)
        for x in np.arange(-MX + 2.2, MX - 1.8, 1.6):
            for zz in (-2.6, -4.1, -5.6):
                v.add(*disc(), porthole, matrix=T((x, s * (MY + 0.005), zz)) @ R(d(-90 * s), 4, "X"))
            v.box((x, s * MY, -1.15), (0.75, 0.08, 0.75), porthole)
    v.box((0, 0, -HULL - 0.6), (2 * MX - 2.0, 2 * MY - 1.0, 0.8), red)
    v.box((0, 0, top - 0.1), (2 * MX - 2.0, 2 * MY - 1.0, 0.2), inside)
    for s in (-1, 1):  # the torn ends: decks and beams inside, a jagged side plating
        x = s * (MX - 1.0)
        v.box((x, 0, -8.2), (0.3, 2 * MY - 1.0, 13.6), inside)
        for zz in (-3.4, -6.4, -9.4, -12.4):
            v.box((s * (MX - 0.55), 0, zz), (0.9, 2 * MY - 1.2, 0.3), iron)
            for yy in (-12.5, -7.5, -2.5, 2.5, 7.5, 12.5):
                v.box((s * (MX - 0.6), yy, zz + 1.35), (0.3, 0.3, 2.7), iron)
        rs = np.random.default_rng(430 + s)
        for zz in (-3.4, -6.4, -9.4, -12.4):  # cabins that are still lit, and steel that glows where it tore
            for yy in np.arange(-10.0, 11.0, 5.0):
                if rs.random() < 0.6:
                    v.box((s * (MX - 0.83), yy, zz + 1.5), (0.06, 2.6 + rs.random(), 1.7), porthole if rs.random() < 0.6 else buff)
                a = yy + 2 * rs.normal()
                v.tube([(s * (MX - 0.1), a + 0.6 * i, zz + 0.12 * rs.normal()) for i in range(5)], [0.02, 0.09, 0.05, 0.1, 0.02], orange, n=4)
        for yy in (-11.0, -3.0, 5.0):
            v.tube([(s * (MX - 1.0), yy, -2.2), (s * (MX - 0.2), yy + 0.8, -2.6), (s * (MX - 0.1), yy + 1.6, -3.6)], 0.2, brass, n=6)
        for sy in (-1, 1):
            v.box((s * (MX - 0.5), sy * (MY - 0.2), -8.2), (1.0, 0.44, 13.6), black)
    far.box((0, 0, -HULL / 2 - 0.4), (2 * MX - 0.1, 2 * MY - 0.1, HULL - 0.8), black)
    # the funnel that stays, on its deckhouse with the glass dome of the grand staircase
    funnel(v, c, STAY_X, 0, 0, [(F_R, -0.5), (F_R, 2.4), (F_R, F_H)], sides=10)
    far.lathe([(F_R * 0.98, 0.1), (F_R * 0.98, F_H - 0.1)], buff, n=8, matrix=T((STAY_X, 0, 0)))
    hx0, hx1 = FALL_X + F_R + 0.45, STAY_X
    cabin(v, (hx0, hx1, -3.0, 3.0), 0, 2.5, roof=False, sides="SN", step=1.2, doors=(("S", 1.2), ("N", 1.2)))
    c.box(((hx0 + hx1) / 2, 0, 1.3), (hx1 - hx0, 6.0, 2.6), white)
    far.box(((hx0 + hx1) / 2, 0, 1.3), (hx1 - hx0, 6.0, 2.6), white)
    dome = T((0.0, 0, 2.6))
    v.lathe([(2.6, 0.0), (2.6, 0.4)] + [(2.6 * cos(a), 0.4 + 1.9 * sin(a)) for a in np.linspace(0.2, pi / 2 - 0.1, 5)], glass, n=24, matrix=dome)
    for q in range(8):  # its iron ribs
        a = q * pi / 4
        v.tube([(2.62 * cos(a) * cos(t), 2.62 * sin(a) * cos(t), 0.4 + 1.92 * sin(t)) for t in np.linspace(0, pi / 2, 6)], 0.05, iron, n=4, matrix=dome)
    c.lathe([(2.6, 0.0), (2.6, 0.4), (1.6, 1.9)], glass, n=8, matrix=dome)
    for x, s in ((-11.0, -1), (-14.0 + 27.5, -1)):
        davit_boat(v, T((x, s * MY, 0)) @ R(d(0 if s > 0 else 180), 4, "Z"))
    for x, y, turn in ((hx0 + 1.2, 2.0, 30), (hx0 + 1.2, -2.0, -30), (hx1 - 4.5, 2.0, 150), (hx1 - 4.5, -2.0, -150)):  # cowl vents on the roof
        cowl(v, x, y, 2.6, turn)
    # officers' cabins at the north edge between the ramps, with a lifeboat on the roof
    cabin(v, (-3.9, 3.9, 12.2, MY), 0, 2.5, doors=(("S", 0.0),))
    c.box((0, (12.2 + MY) / 2, 1.2), (7.8, MY - 12.2, 2.7), white)
    far.box((0, (12.2 + MY) / 2, 1.25), (7.7, MY - 12.3, 2.5), white)
    boat_hull(v, [white, white, white, white, white, white, varnish, white], keel=2.9, matrix=T((0, 13.6, 0)))
    v.box((0, 13.6, 4.05), (5.6, 1.8, 0.1), varnish)
    for x in (-2.0, 2.0):
        v.box((x, 13.6, 3.0), (0.3, 1.8, 0.6), varnish)
    # the four corners at the breaks: plating that tore open and stands up, solid
    for q, (sx, sy) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1))):
        rs = np.random.default_rng(400 + q)
        rbox(v, (sx * 15.17, sy * 13.46, 0.35), (1.6, 3.0, 1.1), white, r=0.06)
        c.box((sx * 15.2, sy * 13.5, 0.5), (1.6, 3.0, 1.4), white)
        for i in range(5):  # jagged plates, hot at their edge
            yy, high = sy * (12.25 + 0.62 * i), 1.3 + 1.3 * rs.random()
            shape = [(-0.42, 0.0), (0.42, 0.0), (0.38, high * 0.7), (0.05, high), (-0.3, high * 0.55)]
            turn = T((sx * (14.75 + 0.9 * (i % 2)), yy, 0.75)) @ R(d(sx * (8 + 22 * rs.random())), 4, "Y") @ R(d(90 + 25 * rs.normal()), 4, "Z") @ R(d(90), 4, "X")
            v.add(*prism_outline(shape, -0.03, 0.03), black if i % 2 else white, matrix=turn)
            v.tube([(0.38, high * 0.7, 0), (0.05, high, 0), (-0.3, high * 0.55, 0)], 0.045, spark, n=4, matrix=turn)
        for i in range(3):
            v.tube([(sx * 15.2, sy * (12.8 + 0.7 * i), 0.8), (sx * (15.6 + 0.5 * i), sy * (12.8 + 0.7 * i), 1.9), (sx * (16.5 + 0.5 * i), sy * (13.0 + 0.7 * i), 1.7)], 0.08, brass, n=6)
    for s in (-1, 1):  # the crack that runs across the deck, flush, and shorter ones beside it
        rs = np.random.default_rng(410 + s)
        pts = [(s * (15.0 + 0.45 * rs.random() * (-1) ** q), -11.6 + 23.2 * q / 18) for q in range(19)]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            wide = 0.08 + 0.16 * rs.random()
            looks.plate(v, [(ax - wide, ay), (ax + wide, ay), (bx + wide, by), (bx - wide, by)], 0.008, 0.05, soot)
            if rs.random() < 0.6:
                reach = 0.8 + 2.4 * rs.random()
                looks.plate(v, [(bx, by), (bx - s * reach, by + 0.5 * rs.normal()), (bx, by + 0.14)][::s], 0.006, 0.05, soot)
    for a, b, out, seed in (((-6.8, -MY), (1.6, -MY), (0, -1), 421), ((-MX, 10.4), (-MX, 11.8), (-1, 0), 423), ((MX, 10.4), (MX, 11.8), (1, 0), 424)):
        bent_rail(v, a, b, out, seed)
    top = Vector((STAY_X - 1.0, 0, F_H - 1.5))
    for y in (-2.6, 2.6):  # strings of lights from the funnel to the deckhouse
        end = Vector((hx0 + 0.4, y, 3.4))
        looks.rope(v, top, end, 1.0, 0.04, rope)
        looks.bulbs(v, [top.lerp(end, q / 9) - Vector((0, 0, 4 * q / 9 * (1 - q / 9) + 0.15)) for q in range(1, 9)], 0.15, lamp)
    for x, y in ((-12.0, 6.0), (12.5, -6.5), (-2.0, 11.5)):  # coils of rope, flush
        looks.annulus(v, 0.25, 0.75, -0.03, 0.008, rope, n=14, matrix=T((x, y, 0)))
    # the socket of the falling funnel, and its hinge
    v.lathe([(F_R + 0.6, -0.08), (F_R + 0.6, 0.75), (F_R + 0.4, 0.85), (F_R - 0.2, 0.85), (0.05, 0.55)], [iron, iron, iron, inside, inside, inside], n=28, matrix=T((FALL_X, 0, 0)))
    c.lathe([(F_R + 0.6, -0.3), (F_R + 0.6, 0.85)], iron, n=10, matrix=T((FALL_X, 0, 0)))
    for s in (-1, 1):
        rbox(v, (FALL_X + s * 2.4, -F_R - 0.15, 1.05), (0.6, 1.0, 0.9), iron, r=0.1)
        v.lathe([(0.25, -0.4), (0.25, 0.4)], brass, n=10, matrix=T((FALL_X + s * 2.0, -F_R, F_UP)) @ R(d(90), 4, "Y"))
    # where it falls: yellow stripes sunk into the deck
    for i in range(6):
        y0 = -F_R - 1.0 - 1.8 * i
        looks.plate(v, [(FALL_X - F_R, y0 - 0.8), (FALL_X + F_R, y0 - 1.6), (FALL_X + F_R, y0 - 0.8), (FALL_X - F_R, y0)], 0.008, 0.05, hazard)
    k.static(A + "Ship", v, c, far=far, sink=-0.012)  # its marks lie on the deck


def gantry():
    """The davit gantry over the gangway that the lifeboat hangs from, standing in the sea"""
    v, c = Mesh(), Mesh()
    x0, x1, y, z = BOAT[0] - 12.0, BOAT[0] + 12.0, BOAT[1], BOAT[2] + 1.0
    for x in (x0, x1):
        v.tube([(x, y, SEA - 1), (x, y, z)], 0.55, white, n=10)
        c.box((x, y, (SEA + z) / 2), (1.0, 1.0, z - SEA), white)
        for s in (-1, 1):
            v.tube([(x, y + s * 3.0, SEA - 1), (x, y, z - 4.0)], 0.25, white, n=8)
    rbox(v, ((x0 + x1) / 2, y, z + 0.4), (x1 - x0 + 1.2, 0.9, 0.9), white, r=0.1)
    for x in (x0, x1):  # knees under the beam
        inward = 1 if x < BOAT[0] else -1
        v.tube([(x, y, z - 3.5), (x + inward * 3.5, y, z + 0.0)], 0.2, white, n=6)
    for xx in np.arange(x0 + 1.0, x1, 2.0):
        v.lathe([(0.12, z + 0.85), (0.08, z + 0.95)], brass, n=6, matrix=T((xx, y, 0)))  # rivets along the top
    v.box((BOAT[0], y, z - 0.25), (1.6, 1.2, 0.6), iron)  # the hanger of the falls
    v.ball((x0 + 0.0, y, z + 1.2), 0.3, lamp, n=8)
    v.ball((x1 - 0.0, y, z + 1.2), 0.3, lamp, n=8)
    c.box(((x0 + x1) / 2, y, z + 0.4), (x1 - x0 + 1.2, 0.9, 0.9), white)
    v.lathe([(0.5, -0.5), (0.5, 0.5)], brass, n=12, matrix=T(BOAT) @ R(d(90), 4, "X"))
    k.static(A + "Gantry", v, c)


def facets(m, rings, pick, matrix=None, uv=6.0):
    """A closed shape from outlines of the same length. Every face picks its material: pick(middle, normal)"""
    first, center = [Vector(p) for p in rings[0]], sum((Vector(p) for p in rings[0]), Vector()) / len(rings[0])
    up = sum((Vector(p) for p in rings[-1]), Vector()) / len(rings[-1]) - center
    if sum((first[i] - center).cross(first[(i + 1) % len(first)] - center).dot(up) for i in range(len(first))) < 0:
        rings = [r[::-1] for r in rings]  # turned so that normals point outwards
    n, verts, faces = len(rings[0]), [p for r in rings for p in r], []
    for r in range(len(rings) - 1):
        for i in range(n):
            a, b = r * n + i, r * n + (i + 1) % n
            faces += [(a, b, b + n), (a, b + n, a + n)] if (r + i) % 2 else [(a, b, a + n), (b, b + n, a + n)]
    faces += [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
    mats = []
    for f in faces:
        p = [Vector(verts[i]) for i in f]
        normal = (p[1] - p[0]).cross(p[2] - p[0])
        mats.append(pick(sum(p, Vector()) / len(p), normal.normalized() if normal.length > 1e-9 else Vector((0, 0, 1))))
    m.add(verts, faces, mats, matrix=matrix, uv=uv)


def ice_mat(middle, normal):
    """Snow lies on what is flat, blue ice below, and what looks down or to the side glows from inside"""
    if normal.z > 0.6:
        return bergsnow
    foot = SEA + 2.6 + 0.8 * sin(middle.x * 0.7 + middle.y * 0.5)
    if normal.z < -0.1 or middle.z < foot or (normal.x > 0.86 and normal.z < 0.3):
        return heart
    return deepice if normal.x > 0.4 or normal.z < 0.05 else berg


def crystal(m, x, y, r, z0, z1, seed, south=None, n=7, lean=0.25):
    """A splinter of the iceberg: steep sides with ledges, and a top that broke off at an angle"""
    rs = np.random.default_rng(seed)
    high, turn, cut = z1 - z0, 2 * pi * rs.random(), 2 * pi * rs.random()
    spokes = [0.78 + 0.4 * rs.random() for _ in range(n)]
    dx, dy = rs.normal() * lean * r, abs(rs.normal()) * lean * r
    rings = []
    for t, f in ((0.0, 1.08), (0.3, 1.0), (0.55, 0.9), (0.74, 0.66), (1.0, 0.2)):
        ring = []
        for i in range(n):
            a = turn + 2 * pi * i / n
            rr = r * f * spokes[i] * (1 + 0.1 * rs.normal())
            z = z0 + high * t + (r * 0.55 * cos(a - cut) * min(1, t * 1.6) if t < 1 else r * 0.3 * cos(a - cut)) + 0.05 * r * rs.normal() * (t > 0)
            px, py = x + dx * t * 1.6 + rr * cos(a), y + dy * t * 1.6 + rr * sin(a)
            if south is not None and z < 13:
                py = max(py, south + 0.3 * rs.random())
            ring.append((px, py, z))
        rings.append(ring)
    facets(m, rings, ice_mat)


BODY = (-8.0, 58.0, 41.0, 15.0)  # x, y and half sizes of the iceberg at the water


def body_ring(z, f, north, east, n, seed=3):
    """One outline of the iceberg: ridges and gullies that run up and wind a little, sharp ones"""
    cx, cy, rx, ry = BODY
    out = []
    for i in range(n):
        a = 2 * pi * i / n

        def saw(count, phase, wind):
            return abs(((a / (2 * pi) * count + phase + wind * z) % 1) * 2 - 1) * 2 - 1
        r = f * (1 + 0.1 * saw(5, 0.3, 0.012) + 0.075 * saw(11, 0.7, -0.02) + 0.05 * saw(23, 0.1, 0.03))
        out.append((cx + east + rx * r * cos(a), cy + north + ry * r * sin(a), z))
    return out


def waterline():
    return [(x, max(y, 44.0)) for x, y, z in body_ring(SEA, 1.12, 0, 0, 48)]


def berg_body(m, far):
    n, rs = 66, np.random.default_rng(5)
    rings = []
    for z, f, north, east in ((SEA - 2, 1.12, 0, 0), (SEA + 1.2, 1.07, 0, 0), (SEA + 3.0, 1.13, 0, 0), (-6.0, 1.1, 0, 0), (LEDGE_Z, 1.05, 0, 0), (4.5, 1.02, 0.1, 0), (8.0, 0.97, 0.4, 0), (11.5, 0.88, 1.0, -0.5),
                              (15.0, 0.77, 1.8, -1.5), (18.5, 0.65, 2.6, -2.5), (22.0, 0.52, 3.3, -3.5), (25.5, 0.38, 3.9, -4.5), (29.0, 0.25, 4.3, -5.5), (32.0, 0.13, 4.6, -6.0), (30.5, 0.03, 4.8, -6.5)):  # its top is sunk in, a splinter stands on it
        ring = []
        for i, (x, y, zz) in enumerate(body_ring(z, f, north, east, n)):
            inner = SEA < z < 34
            x, y, zz = x + rs.normal() * 0.35 * inner, y + rs.normal() * 0.3 * inner, zz + rs.normal() * 0.75 * inner
            if z < 14:
                y = max(y, 44.05 + 0.35 * rs.random() + max(0.0, z - 7) * 0.35)
            ring.append((x, y, zz))
        rings.append(ring)
    facets(m, rings, ice_mat)
    far.loft([r[::4] for r in rings[::3] + rings[-1:]], berg)


def iceberg():
    """North: the iceberg, its south face along the ledge, a peak of 36 m, and the arch over the way to the floes"""
    v, c, far = Mesh(), Mesh(), Mesh()
    berg_body(v, far)
    # x, y, radius, top: two horns, a wall of splinters along the ledge, and spurs into the sea
    for q, (x, y, r, top) in enumerate(((-15.0, 61.0, 8.5, 37.0), (-6.0, 63.0, 6.0, 31.0), (17.0, 58.0, 8.0, 27.5), (25.0, 55.0, 5.5, 19.0), (-27.0, 57.0, 6.5, 24.0),
                                        (-36.0, 53.0, 6.0, 17.0), (-12.0, 51.5, 5.0, 19.5), (-20.5, 49.5, 3.8, 13.5), (3.0, 51.0, 5.2, 17.5), (10.5, 49.0, 3.6, 12.0),
                                        (22.0, 49.5, 4.0, 13.5), (-29.0, 48.5, 3.4, 11.5), (33.0, 52.0, 5.0, 9.0), (-44.0, 60.0, 6.0, 9.5), (-20.0, 73.0, 7.0, 15.0),
                                        (8.0, 73.0, 7.5, 18.0), (-2.0, 78.0, 6.0, 6.0), (28.0, 66.0, 6.0, 8.0), (-34.0, 69.0, 6.5, 11.0))):
        base = SEA - 1.5 if y > 56 or abs(x + 6) > 34 else LEDGE_Z - 3
        crystal(v, x, y, r, base, top, 200 + q, south=44.05)
        if q < 5:
            far.lathe([(r, 0.0), (r * 0.9, top * 0.6), (0.3, top)], berg, n=6, matrix=T((x, y, 0)))
    c.box((-8.5, 54.0, (SEA + 12) / 2), (77.0, 20.0, 12 - SEA), berg)
    # the arch: two legs and the bridge of ice over the way to the floes
    ax0, ax1 = -43.0, -34.0
    rs = np.random.default_rng(60)

    def jag(ring, amount):
        return [(x + rs.normal() * amount, y + rs.normal() * amount, z + rs.normal() * amount * 0.6) for x, y, z in ring]
    for y0, y1 in ((24.0, 28.0), (40.0, 44.0)):
        lx0, lx1 = (ax0, ax1) if y0 < 30 else (RUN[1], LEDGE[0])
        c.box(((lx0 + lx1) / 2, (y0 + y1) / 2, (SEA + 9) / 2), (lx1 - lx0, y1 - y0, 9 - SEA), berg)
        legs = []
        for q, (z, out) in enumerate(((SEA - 1, 1.2), (-7.0, 0.9), (LEDGE_Z - 0.5, 0.0), (3.0, -0.05), (5.2, 0.05), (7.2, 0.0), (9.5, -0.6))):
            xs = np.linspace(lx0 - out, lx1 + out, 5)
            legs.append(jag([(x, y0 - out * (1 if y0 < 30 else 0.1), z) for x in xs] + [(x, y1 + out * (1 if y0 > 30 else 0.1), z) for x in xs[::-1]], 0.09 if q > 1 else 0.4))
        facets(v, legs, ice_mat, uv=5.0)
    c.box(((ax0 + ax1) / 2, 34.0, 9.4), (ax1 - ax0, 20.0, 4.0), berg)
    arch = []
    for q, t in enumerate(np.linspace(0, 1, 13)):
        y, bend = 23.6 + 20.6 * t, sin(pi * t)
        lift = 7.4 + 1.4 * bend
        arch.append(jag([(ax0 + 0.6, y, lift), ((ax0 + ax1) / 2, y, lift + 0.5), (ax1 - 0.6, y, lift), (ax1 + 0.5, y, lift + 1.5), (ax1 + 0.1, y, 11.4 + bend), (ax1 - 2.6, y, 12.2 + 2.2 * bend * (0.6 + 0.6 * (q % 2))),
                         (ax0 + 2.4, y, 12.4 + 2.6 * bend * (0.5 + 0.7 * ((q + 1) % 2))), (ax0 - 0.1, y, 11.6 + bend), (ax0 - 0.5, y, lift + 1.5)], 0.16))
    facets(v, arch, ice_mat, uv=5.0)
    for q in range(12):  # icicles under the arch, out of reach
        x, y = ax0 + 0.9 + 0.66 * q, 28.6 + 1.9 * (q * 3 % 6)
        v.lathe([(0.02, -1.0 - 0.45 * (q % 4)), (0.28, 0.1), (0.28, 0.8)], heart, n=5, matrix=T((x, y, 7.4 + 1.4 * sin(pi * (y - 24.0) / 20.0))))
    k.static(A + "Berg", v, c, far=far, sharp=9)


def snow_heap(m, x, y, z, long, wide, high, turn=0.0):
    """Soft snow blown against something solid: only to see, low enough that nobody notices driving through it"""
    m.lathe([(1.0, -0.12), (0.8, 0.35 * high), (0.45, 0.85 * high), (0.06, high)], bergsnow, n=12, matrix=T((x, y, z)) @ R(d(turn), 4, "Z") @ M.Diagonal((long, wide, 1, 1)), uv=5.0)


def road_ice():
    """What gives the way round the bow a shape: walls of pushed up ice along parts of its outer edge, solid, and snow at their foot.
    Between them the edge is open. They stand beside the floor, exactly at its edge"""
    v, c = Mesh(), Mesh()

    def wall(x0, x1, y0, y1, z, highs, seed, side):
        """side: where the road is, seen from the wall"""
        rs = np.random.default_rng(seed)
        along = side in "WE"
        a0, a1 = (y0, y1) if along else (x0, x1)
        c.box(((x0 + x1) / 2, (y0 + y1) / 2, z + min(highs) / 2 - 2.0), (x1 - x0, y1 - y0, min(highs) + 4.0), berg)
        n = len(highs)
        step = (a1 - a0) / n
        for q, high in enumerate(highs):
            a, b = a0 + q * step - 0.35 * (q > 0), a0 + (q + 1) * step + 0.35 * (q < n - 1)
            deep = (x1 - x0 if along else y1 - y0) * (0.75 + 0.35 * rs.random())
            rings = []
            for t, inn, back in ((-1, 0.0, 1.35), (-0.45, 0.0, 1.25), (0.0, 0.0, 1.1), (0.45, 0.02, 1.0), (0.8, 0.14, 0.8), (1.0, 0.36, 0.55)):
                h = z + (high * t if t > 0 else (z - SEA + 1) * t)
                near = [(u, inn * deep + 0.07 * (q % 2) + 0.05 * rs.random()) for u in np.linspace(a + 0.1 * max(t, 0) * step, b - 0.1 * max(t, 0) * step, 4)]
                far_ = [(u, deep * back * (0.85 + 0.3 * rs.random())) for u in np.linspace(b, a, 3)]
                ring = []
                for u, w in near + far_:
                    p = {"E": (x1 - w, u), "W": (x0 + w, u), "N": (u, y1 - w), "S": (u, y0 + w)}[side]
                    ring.append((*p, h + (0.3 * high * rs.normal() * 0.35 if t > 0.4 else 0)))
                rings.append(ring)
            facets(v, rings, ice_mat, uv=5.0)
        for q in range(max(1, round((a1 - a0) / 3.2))):  # snow at its foot
            u = a0 + 1.6 + 3.2 * q
            p = {"E": (x1 + 0.1, u), "W": (x0 - 0.1, u), "N": (u, y1 + 0.1), "S": (u, y0 - 0.1)}[side]
            snow_heap(v, *p, z, 1.9 if not along else 0.9, 0.9 if not along else 1.9, 0.22 + 0.12 * rs.random())
    w = RUN[0]
    wall(w - 3.6, w, -38.0, -27.5, 0.0, (3.4, 5.2, 2.4), 700, "E")
    wall(w - 3.0, w, -17.0, -8.0, 0.0, (1.7, 2.9, 1.9), 701, "E")
    wall(w - 3.8, w, 1.0, 9.5, 0.0, (2.3, 5.8, 3.0), 702, "E")
    wall(w - 3.4, w, 29.0, 40.0, LEDGE_Z, (2.6, 4.4, 6.5), 703, "E")
    wall(-56.0, -47.5, -41.2, -38.0, 0.0, (4.6, 2.6), 704, "N")
    wall(-38.0, -31.0, -41.0, -38.0, 0.0, (1.8, 2.7), 705, "N")
    wall(-56.0, RUN[1], 40.0, 43.5, LEDGE_Z, (5.5, 3.6), 706, "S")
    wall(LEDGE[1], LEDGE[1] + 3.4, 34.0, 44.0, LEDGE_Z, (2.4, 4.2, 6.5), 707, "W")
    wall(LEDGE[0] - 3.2, LEDGE[0], 22.0, 23.9, LEDGE_Z, (2.6,), 708, "E")
    rs = np.random.default_rng(710)
    for q in range(17):  # snow along the foot of the iceberg
        snow_heap(v, -28.0 + 3.5 * q, 44.0, LEDGE_Z, 2.4 + rs.random(), 0.8 + 0.7 * rs.random(), 0.25 + 0.2 * rs.random())
    k.static(A + "Ridges", v, c, sharp=14)
    v = Mesh()  # 8 m of splinters for under the edge of a floor, along x and seen from -y. Its origin lies on the edge, at the water
    for q in range(4):
        crystal(v, 1.0 + 2 * q, 2.3 - 0.5 * (q % 2), 1.7 + 0.5 * (q % 3), -1.5, (12.6, 8.5, 13.4, 10.2)[q], 720 + q, n=6, lean=0.08)
    k.static(A + "Skirt", v, sharp=14)


def wreck():
    """South: what floats, frozen together. A door to share, upturned lifeboats, trunks, a grand piano, deck chairs"""
    v, c = Mesh(), Mesh()
    # the carved door, flush, no collision: "room for two"
    door = T((-12.0, -33.0, 0.0)) @ R(d(12), 4, "Z")
    looks.plate(v, looks.rounded((2.2, 4.6), 0.15), 0.006, 0.06, varnish, matrix=door)
    for yy, tall in ((-1.45, 1.1), (0.05, 1.3), (1.5, 1.0)):  # its carved panels
        looks.plate(v, looks.rounded((1.6, tall), 0.12, y=yy), 0.0112, 0.06, brass, matrix=door)
        looks.plate(v, looks.rounded((1.48, tall - 0.12), 0.1, y=yy), 0.0164, 0.06, leather, matrix=door)
        looks.plate(v, looks.circle(0.3, 12, y=yy), 0.0216, 0.06, varnish, matrix=door)
    looks.plate(v, looks.circle(0.09, 8, 0.95, -0.7), 0.0112, 0.06, brass, matrix=door)
    # upturned lifeboats, solid
    for x, y, turn in ((-21.0, -38.0, 15.0), (17.5, -26.5, -10.0)):
        mt = T((x, y, -0.4)) @ R(d(turn), 4, "Z")
        boat_hull(v, [white, white, white, white, white, white, varnish, white], upside=True, matrix=mt, keel=0)
        c.box((0, 0, 0.6), (6.2, 2.3, 1.2), iron, matrix=mt)  # straight sides: no slope to drive up
    # the grand piano, solid
    pt = T((15.0, -36.5, 0.0)) @ R(d(-25), 4, "Z")
    outline = [(-1.0, -0.75), (1.0, -0.75), (1.0, 0.75), (0.2, 0.8), (-0.6, 0.6), (-1.0, 0.2)]
    looks.plate(v, [(x * 1.3, y * 1.3) for x, y in outline], 1.1, 0.45, piano, matrix=pt)
    looks.plate(v, [(x * 1.3, y * 1.3) for x, y in outline], 0.62, 0.62, piano, matrix=pt)
    v.box((1.42, 0, 0.75), (0.3, 1.8, 0.08), ivory, matrix=pt)
    v.box((0.2, 0.2, 1.7), (1.8, 0.05, 1.1), piano, matrix=pt @ R(d(-12), 4, "Z") @ R(d(-60), 4, "X"))
    c.add(*prism_outline([(x * 1.3, y * 1.3) for x, y in outline], -0.2, 1.1), piano, matrix=pt)
    # trunks and suitcases, solid, in two heaps
    for x, y, z, turn, size in ((4.0, -38.5, 0, 20, (2.4, 1.4, 1.0)), (4.2, -38.4, 0.95, -5, (1.6, 1.0, 0.7)), (-3.5, -27.0, 0, 40, (2.0, 1.2, 0.9))):
        mt = T((x, y, z + size[2] / 2 - 0.05)) @ R(d(turn), 4, "Z")
        rbox(v, (0, 0, 0), size, leather, r=0.06, matrix=mt)
        for q in (-0.3, 0.3):
            v.box((q * size[0], 0, 0), (0.08, size[1] + 0.02, size[2] + 0.02), brass, matrix=mt)
        c.box((0, 0, 0), size, leather, matrix=mt)
    for q, (x, y) in enumerate(((19.6, -39.6), (20.5, -38.8), (19.0, -38.6))):  # barrels, solid
        v.lathe([(0.45, 0.0), (0.5, 0.45), (0.45, 0.9)], [varnish, varnish, iron, iron], n=12, matrix=T((x, y, 0)))
        for zz in (0.15, 0.75):
            v.lathe([(0.47, zz), (0.47, zz + 0.06)], iron, n=12, matrix=T((x, y, 0)))
        c.lathe([(0.48, -0.1), (0.48, 0.9)], iron, n=8, matrix=T((x, y, 0)))
    for x, y, z, turn, size in ((-24.0, -25.2, 0, 10, (1.6, 1.6, 1.2)), (-23.7, -25.4, 1.15, 35, (1.1, 1.1, 0.8))):  # crates
        mt = T((x, y, z + size[2] / 2 - 0.05)) @ R(d(turn), 4, "Z")
        rbox(v, (0, 0, 0), size, varnish, r=0.05, matrix=mt)
        for q in (-1, 1):
            v.box((0, q * (size[1] / 2 + 0.005), 0), (size[0] * 1.2, 0.02, 0.12), iron, matrix=mt @ R(d(45), 4, "Y"))
        c.box((0, 0, 0), size, varnish, matrix=mt)
    for x, y, turn, r in ((-17.0, -36.0, 0, 3.2), (0.0, -33.0, 1, 2.6), (9.0, -39.0, 2, 2.4), (-25.0, -32.0, 3, 2.0), (17.0, -31.0, 4, 2.4), (-9.0, -39.0, 5, 2.0), (6.0, -30.0, 6, 1.9), (-20.0, -29.5, 7, 2.6), (20.0, -24.8, 8, 1.8)):  # frozen snow, flush
        rs = np.random.default_rng(90 + turn)
        a, b = 6.3 * rs.random(), 6.3 * rs.random()
        looks.plate(v, [(x + r * cos(t) * w, y + 0.8 * r * sin(t) * w) for t in np.arange(26) * 2 * pi / 26 for w in [1 + 0.22 * sin(3 * t + a) + 0.12 * sin(5 * t + b) + 0.06 * rs.normal()]], 0.008, 0.05, snow, uv=7.0)
    for x, y, turn in ((-7.0, -27.0, 70), (8.5, -35.0, -20)):  # deck chairs lying flat, flush
        mt = T((x, y, 0)) @ R(d(turn), 4, "Z")
        for q in range(5):
            v.box((0, -0.8 + 0.4 * q, 0.0), (1.6, 0.25, 0.008), varnish, matrix=mt)
        for sx in (-0.75, 0.75):
            v.box((sx, 0, 0.0), (0.08, 2.0, 0.019), iron, matrix=mt)
    for q in range(14):  # icicles under the edges of the wreck
        x = WRECK[0] + 2.0 + 3.3 * q
        v.lathe([(0.25, -0.3), (0.02, -1.6 - (q % 3) * 0.6)], cyan, n=5, matrix=T((x, WRECK[2] + 0.5 + 0.1 * (q % 2), 0)))
    # life rings lying flat, flush
    for x, y in ((-6.0, -39.0), (12.0, -27.5), (-14.0, -25.5)):
        looks.annulus(v, 0.45, 0.8, -0.03, 0.008, orange, n=16, matrix=T((x, y, 0)))
    k.static(A + "Wreck", v, c, sink=-0.014)


def prism_outline(outline, z0, z1):
    n = len(outline)
    verts = [(x, y, z) for z in (z0, z1) for x, y in outline]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return verts, faces


def foam_ring(m, outline, seed, wide=2.0, lift=0.0):
    """Froth round something that stands in the sea: outline is where it goes into the water, counterclockwise"""
    rs = np.random.default_rng(seed)
    pts = []
    for (ax, ay), (bx, by) in zip(outline, outline[1:] + outline[:1]):
        n = max(1, round(hypot(bx - ax, by - ay) / 1.6))
        pts += [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n) for i in range(n)]
    inner, n = looks.inset(pts, 1.2), len(pts)
    outer = [looks.inset(pts, -wide * (0.25 + 0.9 * rs.random()))[i] for i in range(n)]
    verts = [(*p, SEA + z + lift) for ring, z in ((inner, -0.4), (outer, -0.05), (inner, 0.16)) for p in ring]
    faces = [(r * n + i, r * n + (i + 1) % n, (r + 1) % 3 * n + (i + 1) % n, (r + 1) % 3 * n + i) for r in range(3) for i in range(n)]
    m.add(verts, faces, foam, uv=5.0)


PANS = []  # x, y, turn, scale
FAR_BERGS = ((-98, 92, 0, 0.9), (84, 112, 80, 1.0), (102, -38, 160, 0.7), (-104, -52, 200, 0.8), (30, -128, 250, 1.0), (-20, 140, 310, 1.0))  # tables: as high as wide would widen the vote picture


def sea_disc():
    """A round sea as big as the hall allows, that fades out at its edge. Foam round all that stands in it"""
    v = Mesh()
    n, cx, cy, rx, ry = 72, -1.5, 8.5, 136.0, 158.0
    rings = [(0.3, 0.0), (0.6, 0.0), (0.8, 0.0), (0.9, -0.5), (1.0, -1.8)]
    verts = [(cx, cy, SEA)] + [(cx + rx * f * cos(2 * pi * i / n), cy + ry * f * sin(2 * pi * i / n), SEA + z) for f, z in rings for i in range(n)]
    faces, mats = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)], [water] * n
    for r in range(len(rings) - 1):
        for i in range(n):
            a, b = 1 + r * n + i, 1 + r * n + (i + 1) % n
            faces.append((a, a + n, b + n, b))
            mats.append([water, water, *mist][r])
    low = len(verts)
    verts.append((cx, cy, SEA - 6))  # closed below, else the faces could be turned the wrong way
    faces += [(low, 1 + (len(rings) - 1) * n + (i + 1) % n, 1 + (len(rings) - 1) * n + i) for i in range(n)]
    mats += [mist[1]] * n
    v.add(verts, faces, mats, uv=22.0)
    k.static(A + "Sea", v)
    v = Mesh()
    foam_ring(v, [(-MX + 0.8, -MY + 0.3), (MX - 0.8, -MY + 0.3), (MX - 0.8, MY - 0.3), (-MX + 0.8, MY - 0.3)], 1)
    for s in (-1, 1):
        half = [(y, end_width(y, s > 0) / 2 * 0.85) for y in (q * (1 if s > 0 else BOW_LEN / END) for q in (4.5, 10, 16, 21, 24.5, 26.5))]
        ring = [(s * (MX + y), -s * h) for y, h in half] + [(s * (MX + y), s * h) for y, h in half[::-1]]
        foam_ring(v, ring, 3 + s, wide=3.2, lift=0.02)
    f = 0.94  # how far down the skirts of the floors the water stands
    for q, (x0, x1, y0, y1, w, e, so, no) in enumerate(((*LEDGE, 2.5, 2.5, 2.5, 0), (*WRECK, 4.5, 4.5, 4.5, 4.5), (RUN[0], RUN[1], -38, 40, 3.2, 3.2, 3.2, 3.2), (RUN[1], WRECK[0], -38, -26, 0, 0, 3.2, 3.2))):
        foam_ring(v, [(x0 + w * f, y0 + so * f), (x1 - e * f, y0 + so * f), (x1 - e * f, y1 - no * f), (x0 + w * f, y1 - no * f)], 10 + q, wide=2.6, lift=0.03 * q)
    for x in (BOAT[0] - 12, BOAT[0] + 12):
        foam_ring(v, looks.circle(1.0, 8, x, BOAT[1]), int(20 + x), wide=1.2, lift=0.15)
    body = waterline()
    foam_ring(v, body, 30, wide=3.5, lift=0.12)
    # pans of ice that drift round the floes, below where a car is out, and further away
    rs = np.random.default_rng(33)
    spots = [(-60.5, -34 + 9.5 * q) for q in range(8)] + [(-43.0, -20 + 9 * q) for q in range(3)] + [(-40 + 12 * q, -46 - 3 * (q % 2)) for q in range(6)] + [(38, 30), (40, 41), (29, -36)]
    for q in range(46):
        a, r = 2 * pi * rs.random(), 74 + 52 * rs.random()
        spots.append((-3 + r * cos(a), 6 + r * sin(a) * 1.05))
    PANS.extend((x, y, 360 * rs.random(), 0.6 + 0.8 * rs.random()) for x, y in spots)
    k.static(A + "Foam", v)
    v = Mesh()
    out = [(px * (0.7 + 0.45 * rs.random()), py * (0.7 + 0.45 * rs.random())) for px, py in looks.circle(3.0, 9)]
    looks.plate(v, out, 0.45, 1.3, bergsnow, heart, uv=7.0)
    foam_ring(v, looks.inset(out, 0.4), 41, wide=0.9, lift=-SEA)
    k.static(A + "Pan", v, sharp=14)
    v = Mesh()
    for i in range(5):
        crystal(v, 6 * rs.normal() * (i > 0), 6 * rs.normal() * (i > 0), 10 - 1.6 * i, -1, 6.5 * (1 - 0.15 * i), 500 + i, n=8, lean=0.1)
    top = max(p.co.z for p in v.bm.verts)
    assert top * 1.0 < -4 - SEA, f"far bergs {top:.1f} m high: render.py would frame them in the vote picture"  # low and flat, sizes at most 1
    foam_ring(v, looks.circle(11.5, 14), 42, wide=2.5, lift=-SEA)
    k.static(A + "FarBerg", v, sharp=14)


# ---------------------------------------------------------------- decor: what moves out of reach

def decor_shapes():
    v = Mesh()  # puffs of smoke that turn slowly over the funnel
    for q in range(6):
        v.ball((1.6 * cos(2.2 * q), 1.6 * sin(2.2 * q), 0.9 + 1.9 * q), 1.7 + 0.42 * q, smoke, n=18, scale=(1.25, 1, 0.8))
    k.decor(A + "Smoke", v, sharp=80)
    for name, seed in (("GlintsEast", 1), ("GlintsWest", 2)):  # the moon on the water: slivers that come up out of it and sink again
        v, rs = Mesh(), np.random.default_rng(600 + seed)
        for q in range(130):
            far_, side = 40 + 85 * rs.random(), rs.normal() * 0.16
            a = (d(28) if q % 3 else 2 * pi * rs.random()) + side
            x, y = far_ * cos(a), far_ * sin(a)
            long, wide = 0.7 + 1.6 * rs.random(), 0.07 + 0.09 * rs.random()
            z = 0.32 * rs.random()
            looks.plate(v, [(x - wide * 3, y - long), (x + wide, y), (x + wide * 3, y + long), (x - wide, y)], z, 0.03, glint)
        k.decor(A + name, v)
    v = Mesh()  # a floe that bobs
    looks.plate(v, [(x * 1.0, y * 0.8) for x, y in looks.circle(4.0, 9)], 0.5, 1.6, floe, deepice, trim=snow, width=0.5, band=0.4)
    k.decor(A + "Floe", v)
    v = Mesh()  # a lifeboat on the water with its lantern
    boat_hull(v, [white, white, white, white, white, white, varnish, white], keel=-0.6)
    v.tube([(2.8, 0, 0.6), (2.8, 0, 2.0)], 0.05, iron, n=4)
    v.ball((2.8, 0, 2.1), 0.25, lamp, n=8)
    for x in (-1.5, 0.5):
        v.box((x, 0, 0.6), (0.6, 0.8, 0.9), black)  # people huddled in it, dark shapes
        v.ball((x, 0, 1.25), 0.25, black, n=8)
    k.decor(A + "Raft", v)
    v = Mesh()  # a distress rocket: a red star with its trail
    v.ball((0, 0, 0), 0.7, flame, n=10)
    for q in range(8):
        a = q * pi / 4
        v.tube([(0, 0, 0), (1.6 * cos(a), 1.6 * sin(a), -0.8)], 0.08, spark, n=4)
    v.tube([(0, 0, -0.5), (0, 0, -6.0)], [0.25, 0.02], spark, n=5)
    k.decor(A + "Rocket", v)
    v = Mesh()  # sparks from a torn cable
    for q in range(10):
        a = q * 2 * pi / 10
        v.tube([(0, 0, 0), (1.2 * cos(a), 1.2 * sin(a), 0.6 - 0.15 * q)], [0.06, 0.01], spark, n=4)
    k.decor(A + "Sparks", v)
    v = Mesh()  # a torn cable that dangles from the deck and sparks at its end
    v.tube([(0, 0, 0), (0.2, 0, -2.0), (0, 0, -4.5)], 0.09, soot, n=5)
    v.ball((0, 0, -4.6), 0.2, spark, n=6)
    k.decor(A + "Cable", v)


# ---------------------------------------------------------------- the arena

def arena():
    a = k.arena(deep=9)
    for name in ("Floors", "Ship", "Gantry", "Berg", "Ridges", "Wreck"):
        a.put(A + name, 0, 0)
    a.put(A + "Sea", 0, 0, solid=False)
    a.put(A + "Foam", 0, 0, solid=False)
    for x, y, turn, size in PANS:
        a.put(A + "Pan", x, y, SEA, turn, size, solid=False)
    for x0, y0, x1, y1 in ((-30, 22, -13, 22), (-5, 22, 5, 22), (13, 22, 30, 22), (30, 22, 30, 34), (-26, -41, 22, -41), (22, -41, 22, -23), (22, -23, 10, -23), (2, -23, -26, -23),
                           (-31, -38, -26.5, -38), (-47.5, -38, -39, -38), (-26, -26, -47, -26), (-47, -26, -47, 10), (-47, 10, -47, 28), (-56, 28, -56, 9.5), (-56, 1, -56, -8), (-56, -17, -56, -27.5)):
        long = hypot(x1 - x0, y1 - y0)  # splinters of ice under the edges, the floor on their left
        count, turn = max(1, round(long / 8)), atan2(y1 - y0, x1 - x0)
        for q in range(count):
            t = q / count + max(0, 1 - 8 * count / long) / 2 / count
            a.put(A + "Skirt", x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, SEA + 0.12 * (q % 2), turn * 180 / pi, min(1.0, long / count / 8), solid=False)
    for x, y, turn, size in FAR_BERGS:
        a.put(A + "FarBerg", x, y, SEA, turn, size, solid=False)
    warm, cold, flare = (1.0, 0.78, 0.5), (0.6, 0.78, 1.0), (1.0, 0.25, 0.15)
    for x, y in ((-20, 31), (-14, 37), (-8, 31), (8, 31), (14, 37), (20, 31)):
        a.spawn(x, y, -90, LEDGE_Z)
    for x, y in ((-20, -31), (-14, -36), (-8, -31), (12, -31), (18, -35), (-2, -36)):
        a.spawn(x, y, 90, 0)
    for x, y, z in ((-9, 9, 0), (11, 9, 0), (-1.2, -9, 0), (-13, -8.5, 0), (-12, -33, 0), (12, -34, 0), (0, 37, LEDGE_Z),
                    (25, 27, LEDGE_Z), (-38.5, 34, LEDGE_Z), (-51.5, -14, 0), (-51.5, 18, LEDGE_Z * 8 / 18), (6, -28, 0)):
        a.goal(x, y, z)
    for x, y, z, color, power in ((-9, 8, 12, warm, 10), (9, -8, 12, warm, 10), (-9, -9, 12, warm, 9), (9, 9, 12, warm, 9),
                                  (-28, 0, 11, warm, 9), (28, 0, 11, warm, 9), (0, 33, 13, cold, 11), (-22, 34, 12, cold, 10), (22, 34, 12, cold, 10),
                                  (-12, -33, 11, warm, 10), (10, -33, 11, flare, 10), (-51, -20, 11, cold, 10), (-51, 14, 12, cold, 10),
                                  (-38, 34, 6.5, cold, 8), (-10, 40, 22, cold, 11), (-19, 0, -5, flare, 9), (19, 0, -5, flare, 9), (-8, 80, 24, cold, 11)):
        a.light(x, y, z, color, power, 25 if z < 7 else 40)
    return a


floors()
end_part(False)
end_part(True)
falling_funnel()
lifeboat()
ship()
gantry()
iceberg()
road_ice()
wreck()
sea_disc()
decor_shapes()
end_beat = dict(wait=7.0, warn=3.0, out=5.0, hold=3.0, back=5.0)  # 3 s to get off before it starts to tilt
cycle = sum(end_beat.values())
for name, tilt in (("bow", BOW_DIP), ("stern", STERN_RISE)):
    way = d(tilt + WIND)
    print(f"{name}: tip at most {way / 2 * (pi / end_beat['out']) ** 2 * END:.2f} m/s2, {way / 2 * pi / end_beat['out'] * END:.2f} m/s")
fall = dict(wait=8.0, warn=2.0, out=3.8, hold=2.5, back=6.0)
print(f"funnel top at most {d(93) / 2 * pi / fall['out'] * (F_H + 1):.1f} m/s, lifeboat {d(50) * 2 * pi / 7.0 * (BOAT_L - 0.7):.1f} m/s")
parts = [
    dict(type="snap", model="sumo_film_ice_bow", position=kit.world(-MX, 0, 0), heading=90, **{"from": 0, "to": -BOW_DIP}, windup=WIND, phase=0,
         warnSound="foghorn", hitSound="splash", reach=34, joint=kit.JOINT, deck=True, **end_beat),
    dict(type="snap", model="sumo_film_ice_stern", position=kit.world(MX, 0, 0), heading=-90, **{"from": 0, "to": STERN_RISE}, windup=WIND, phase=4.0,
         warnSound="groan", hitSound="rumble", reach=34, joint=kit.JOINT, deck=True, **end_beat),
    dict(type="snap", model="sumo_film_ice_funnel", position=kit.world(FALL_X, -F_R, F_UP), heading=0, **{"from": 0, "to": 90}, windup=3, phase=5.0,
         warnSound="creak", hitSound="crack", reach=19, crush={"from": kit.world(FALL_X - F_R - 0.3, -MY - 1.0, -0.5), "to": kit.world(FALL_X + F_R + 0.3, -F_R - 0.5, 3.0)}, **fall),
    dict(type="swing", model="sumo_film_ice_boat", position=kit.world(*BOAT), heading=90, angle=50, period=7.0, phase=0, reach=14),
    kit.decor(A + "Smoke", type="turntable", position=kit.world(STAY_X, 0, F_H + 0.5), startAngle=0, speedStart=0.25, speedEnd=0.25, speedUpTime=60),
    kit.decor(A + "Rocket", type="punch", position=kit.world(15.5, 18.5, -2.0), heading=0, pitch=90, travel=30, wait=8.0, warn=0.8, out=3.2, hold=4.0, back=6.0, windup=0.5,
              phase=0, warnSound="whoosh", hitSound="crack"),
    kit.decor(A + "Rocket", type="punch", position=kit.world(-12.0, -MY - 2.0, -2.0), heading=0, pitch=90, travel=28, wait=9.0, warn=0.8, out=3.2, hold=4.0, back=6.0, windup=0.5,
              phase=11.0, warnSound="whoosh", hitSound="crack"),
    kit.decor(A + "Sparks", type="turntable", position=kit.world(-MX - 0.6, 12.5, -2.5), startAngle=0, speedStart=1.4, speedEnd=1.4, speedUpTime=10),
    kit.decor(A + "Sparks", type="turntable", position=kit.world(MX + 0.6, -12.5, -2.5), startAngle=0, speedStart=-1.3, speedEnd=-1.3, speedUpTime=10),
    kit.decor(A + "Sparks", type="turntable", position=kit.world(MX - 0.6, 13.6, 2.6), startAngle=0, speedStart=1.4, speedEnd=1.4, speedUpTime=10),
    kit.decor(A + "Sparks", type="turntable", position=kit.world(-MX + 0.6, -13.6, 2.6), startAngle=40, speedStart=-1.3, speedEnd=-1.3, speedUpTime=10),
    kit.decor(A + "GlintsEast", type="lift", position=kit.world(0, 0, SEA - 0.3), travel=0.32, wait=0.1, move=1.5, phase=0),
    kit.decor(A + "GlintsWest", type="lift", position=kit.world(0, 0, SEA - 0.3), travel=0.32, wait=0.1, move=1.9, phase=1.3),
    kit.decor(A + "Cable", type="swing", position=kit.world(MX + 0.3, 12.0, -0.8), heading=90, angle=25, period=3.4, phase=0),
    kit.decor(A + "Cable", type="swing", position=kit.world(-MX - 0.3, -12.5, -0.8), heading=90, angle=22, period=3.9, phase=1.0),
]
for i, (x, y, turn) in enumerate(((-30, -55, 0), (34, -48, 30), (-75, 10, 60), (45, 25, 10))):
    parts.append(kit.decor(A + "Floe", type="lift", position=kit.world(x, y, SEA - 0.9), travel=0.6, wait=0.4, move=2.5 + 0.4 * i, phase=i * 1.3))
for i, (x, y, turn) in enumerate(((-24, -58, 20), (28, -60, -40), (60, 0, 80))):
    parts.append(kit.decor(A + "Raft", type="swing", position=kit.world(x, y, SEA + 0.1), heading=turn, angle=7, period=4.6 + 0.7 * i, phase=i))
k.save(arena(), parts, safezone=40, environment={"theme": "night", "fog": 0.002})
