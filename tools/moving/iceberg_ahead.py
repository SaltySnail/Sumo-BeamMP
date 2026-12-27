"""Makes the arena IcebergAhead: an ocean liner of about 1912 that broke in two beside an iceberg, at night on a black sea.

Run from the repo root: blender -b --factory-startup --python tools/moving/iceberg_ahead.py

                 B B B B B B B B B B B B B (the iceberg, 30 m high)
       R   A A A L L L L L L L L L L L L L L L L    L  the ledge at its foot, snow, floor at 1.2
       R   N N N L L L L L L L L L L L L L L L L    A  an arch of ice over the way N to the floes
       R            /  /          /  /              /  two ramps of ice from the deck up to the ledge
       R  b b b b b M M M M M M M M M s s s s s     M  the boat deck between the funnels, floor at 0
       R  b b b b b M M F D D D F M M s s s s s     b  BOW, a floor that dips 16 degrees into the sea after a foghorn
       R            M M M M M M M M M               s  STERN, a floor that rises 16 degrees after the hull groans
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
END, END_W = 28.0, 20.0  # m, how far bow and stern reach from their hinge, and how wide they are there
LEAN, BOW_DIP, STERN_RISE, WIND = 18.0, 16.0, 16.0, 2.0  # degrees: the underside, how far they tilt, and the other way first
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
ICE, ICE_NM = k.texture("ice", flat(rgb, 28)), k.normal("ice", flat(height, 24), 2.5)
rgb, height = looks.painted((0.8, 0.8, 0.8), rust=0.1, panels=2, rivets=8)
STEEL, STEEL_NM = k.texture("steel", flat(rgb, 32)), k.normal("steel", flat(height, 24), 2.0)


def sea():
    """Black water with long low waves and the stars glinting on it, seamless"""
    wave = noise(4, 12) * 0.45 + noise(8, 32) * 0.35 + noise(16, 64) * 0.2
    rgb = tint(0.02 + 0.12 * wave ** 3, (0.35, 0.55, 1.0))
    glint = looks.rng.random((512, 512)) > 0.9985
    rgb[glint] = (0.55, 0.65, 0.8)
    return flat(rgb, 32)


SEAWATER = k.texture("sea", sea())

deck = k.material("deck", (0.78, 0.55, 0.36), texture=PLANK, normal=PLANK_NM, rough=0.6)
frost = k.material("frost", (0.72, 0.84, 0.95), texture=PLANK, normal=PLANK_NM, rough=0.2)
wreckwood = k.material("wreckwood", (0.42, 0.3, 0.22), texture=PLANK, normal=PLANK_NM, rough=0.75)
snow = k.material("snow", (0.95, 0.97, 1.0), texture=ICE, normal=ICE_NM, rough=0.5)
floe = k.material("floe", (0.7, 0.86, 1.0), texture=ICE, normal=ICE_NM, rough=0.25)
berg = k.material("berg", (0.78, 0.9, 1.0), texture=ICE, normal=ICE_NM, rough=0.3, glow=(0.05, 0.09, 0.14))
deepice = k.material("deepice", (0.22, 0.45, 0.7), texture=ICE, normal=ICE_NM, rough=0.2, glow=(0.02, 0.06, 0.12))
black = k.material("hull", (0.05, 0.05, 0.06), texture=STEEL, normal=STEEL_NM, rough=0.4)
red = k.material("bottom", (0.45, 0.05, 0.03), texture=STEEL, normal=STEEL_NM, rough=0.5)
white = k.material("white", (0.88, 0.87, 0.82), texture=STEEL, normal=STEEL_NM, rough=0.45)
buff = k.material("funnel", (0.85, 0.55, 0.2), texture=STEEL, normal=STEEL_NM, rough=0.45)
soot = k.material("soot", (0.03, 0.03, 0.03), texture=STEEL, normal=STEEL_NM, rough=0.6)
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
water = k.material("water", (0.6, 0.7, 0.9), texture=SEAWATER, rough=0.05, scroll=(1, 0.3, 0.012))
flame = k.material("flare", (1.0, 0.25, 0.15), rough=0.3, glow=(1.0, 0.2, 0.1))
spark = k.material("spark", (1.0, 0.85, 0.4), rough=0.3, glow=(1.0, 0.8, 0.35))
smoke = k.material("smoke", (0.55, 0.55, 0.58), rough=0.9, opacity=0.45)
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
    """The way round the bow is floes frozen together: dark seams across it, sunk in, and lumps of ice on its sides below the floor"""
    x0, x1 = RUN
    for q, y in enumerate((-31.0, -22.0, -13.0, -4.0, 4.5, 33.0)):
        z = 0.0 if y < 28 else LEDGE_Z
        rs = np.random.default_rng(120 + q)
        pts = [(x0 + TRIM_W + (x1 - x0 - 2 * TRIM_W) * t, y + rs.normal() * 0.35) for t in np.linspace(0, 1, 6)]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            looks.plate(v, [(ax, ay - 0.09), (bx, by - 0.09), (bx, by + 0.09), (ax, ay + 0.09)], z + 0.008, 0.05, deepice)
    for q in range(26):  # lumps on the skirts, inside the line of the edge
        rs = np.random.default_rng(140 + q)
        if q < 18:
            side = -1 if q % 2 else 1
            y = -36.0 + 4.3 * (q // 2) + rs.random() * 2.0
            depth = 4.0 + rs.random() * 8.0
            inset = 3.2 * depth / (1 - SEA)
            x = (x0 + inset + 0.6) if side < 0 else (x1 - inset - 0.6)
        else:
            y = -36.5 if q % 2 else -27.5
            x = -44.0 + 2.4 * (q - 18)
            depth = 4.0 + rs.random() * 8.0
            inset = 3.2 * depth / (1 - SEA)
            y = y + inset + 0.6 if q % 2 else y - inset - 0.6
        v.ball((x, y, -depth), 0.9 + rs.random() * 0.6, deepice, n=6, scale=(1.0, 1.4, 0.8))


# ---------------------------------------------------------------- bow and stern

def end_width(y, stern):
    if stern:
        return END_W if y <= 20 else END_W * sqrt(max(0.05, 1 - ((y - 20) / 9.2) ** 2))
    return END_W if y <= 14 else END_W - (END_W - 6.0) * ((y - 14) / (END - 14)) ** 1.6


def tilting_floor(m, wfun, deep, mat, cell=2.4, seam=kit.SEAM):
    """kit.hinged_floor, but as wide as wfun(y) at y: the hinge is the model's x axis at the height of the floor"""
    w0 = wfun(seam)
    nx, ny = max(1, round(w0 / cell)), max(1, round((END - seam) / cell))
    us, ys = [i / nx - 0.5 for i in range(nx + 1)], [seam + (END - seam) * j / ny for j in range(ny + 1)]
    low = [-min(deep, 0.01 + (y - seam) / tan(d(LEAN))) for y in ys]
    verts = [(u * wfun(y), y, 0.0) for y in ys for u in us] + [(u * wfun(y), y, z) for y, z in zip(ys, low) for u in (us[0], us[-1])]
    row, below = nx + 1, (nx + 1) * (ny + 1)
    faces = [(j * row + i, j * row + i + 1, (j + 1) * row + i + 1, (j + 1) * row + i) for j in range(ny) for i in range(nx)]
    for j in range(ny):
        a, b = below + 2 * j, below + 2 * j + 2
        faces += [(a, b, b + 1, a + 1), (j * row, (j + 1) * row, b, a), (j * row + nx, a + 1, b + 1, (j + 1) * row + nx)]
    faces.append((below, below + 1, *[i for i in range(nx, -1, -1)]))
    faces.append((below + 2 * ny + 1, below + 2 * ny, *[ny * row + i for i in range(nx + 1)]))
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
    ys = [kit.SEAM, 0.5, 1.2, 2.2, 3.4, 4.8] + [4.8 + (END - 4.8) * i / 12 for i in range(1, 13)]
    rings = []
    for y in ys:
        h, dd = end_width(y, stern) / 2, min(HULL, 0.01 + (y - kit.SEAM) / tan(d(LEAN)))
        if not stern and y > 22:
            dd = min(dd, HULL - (y - 22) * 0.9)
        if stern and y > 20:
            dd = min(dd, HULL - (y - 20) * 0.7)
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
    for y in np.arange(5.5, END - 3, 1.6):
        h = end_width(y, stern) / 2
        for zz in (-2.6, -4.1):
            for s in (-1, 1):
                v.add(*disc(), porthole, matrix=T((s * (h + 0.005), y, zz)) @ R(d(90 * s), 4, "Y"))


def disc(r=0.28, n=8, thick=0.04):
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


def chevrons(v, width, y0, count=3):
    """Yellow arrows sunk into a deck that tilts, pointing away from the hinge: what moves"""
    for q in range(count):
        y = y0 + 1.6 * q
        for s in (-1, 1):
            looks.plate(v, [(s * 0.0, y + 0.9), (s * width / 2, y), (s * width / 2, y - 0.7), (0.0, y + 0.2)][::s], 0.008, 0.05, hazard)


def funnel(v, c, x, y, base, coarse, sides=6):
    """A cream funnel with a black top on the deck, standing at base"""
    v.lathe([(F_R * 1.06, base - 0.05), (F_R * 1.06, base + 0.6), (F_R, base + 0.7), (F_R, base + F_H - 3.0), (F_R, base + F_H - 0.2), (F_R * 1.04, base + F_H)],
            [iron, iron, buff, soot, soot, soot, soot], n=28, matrix=T((x, y, 0)))
    v.lathe([(F_R * 0.9, base + F_H - 0.05), (F_R * 0.9, base + F_H - 2.0)], soot, n=20, matrix=T((x, y, 0)))  # the dark inside
    v.tube([(x - F_R - 0.25, y, base + 0.7), (x - F_R - 0.25, y, base + F_H + 0.8)], 0.22, buff, n=8)  # a steam pipe
    for q in range(4):  # stays
        a = pi / 4 + q * pi / 2
        looks.rope(v, (x + F_R * cos(a), y + F_R * sin(a), base + F_H - 2.5), (x + (F_R + 4.5) * cos(a), y + (F_R + 4.5) * sin(a), base + 0.1), 0.3, 0.05, rope)
    if c is not None:
        c.lathe(coarse, iron, n=sides, matrix=T((x, y, 0)))


def end_part(stern):
    v, c = Mesh(), Mesh()
    floor_mat = frost
    tilting_floor(c, lambda y: end_width(y, stern), 2.0, floor_mat)
    hull(v, stern, floor_mat)
    fy = 9.0
    funnel(v, c, 0, fy, 0, [(F_R, -0.1), (F_R, 2.3), (F_R, F_H)])
    for s in (-1, 1):  # vents beside the funnel, flush with the deck
        looks.plate(v, looks.circle(0.9, 16, s * 6.5, fy - 4), 0.008, 0.05, brass)
        for y in (5.0, 14.0):  # lifeboats on their davits
            davit_boat(v, T((s * END_W / 2, y, 0)) @ R(d(-90 * s), 4, "Z"))
    chevrons(v, END_W - 3.0, 1.2)
    if not stern:
        my = 22.0  # the foremast with its crow's nest, on a mast house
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
                v.box((s * (1.0 + 2.2 * t), 20.5 + 5.0 * t, 0.0), (0.25, 0.4, 0.016), iron)
        for s in (-1, 1):
            looks.plate(v, looks.circle(0.8, 16, s * 1.0, 22.5 - 2.5), 0.008, 0.05, brass)  # the windlass, flush
            anchor = T((s * (end_width(25.5, False) / 2 + 0.15), 25.5, -2.6)) @ R(d(90 * s), 4, "Z")
            v.tube([(0, 0, 0.8), (0, 0, -1.6)], 0.16, iron, n=6, matrix=anchor)
            v.tube([(-1.0, 0, -1.3), (0, 0, -1.8), (1.0, 0, -1.3)], 0.14, iron, n=6, matrix=anchor)
        k.prop("sumo_film_ice_bow", "Iceberg Ahead bow", v, c, ground="ice", friction=0.6)
    else:
        for i, sx in enumerate((-4.6, 0.0, 4.6)):  # three propellers and the rudder under the stern, out of the water when it rises
            py, pz = 27.0 if i == 1 else 25.0, -HULL + 4.8 + 0.6
            v.tube([(sx, py - 4, pz), (sx, py + 0.3, pz)], 0.35, iron, n=8)
            v.ball((sx, py + 0.4, pz), 0.6, brass, n=10)
            for q in range(3 if i != 1 else 4):
                a = q * 2 * pi / (3 if i != 1 else 4)
                v.box((0, 0, 1.4), (0.18, 0.9, 2.4), brass, matrix=T((sx, py + 0.4, pz)) @ R(a, 4, "Y") @ R(d(25), 4, "Z"))
        v.box((0, 28.6, -HULL + 9.0), (0.5, 3.0, 8.5), black)  # the rudder
        rail = [(end_width(y, True) / 2 - 0.3, y) for y in np.linspace(21.0, END - 0.3, 6)]
        rail = [(x, y, 0) for x, y in rail] + [(-x, y, 0) for x, y in rail[::-1]]
        looks.fence(v, rail, 1.1, white, white, every=1.4, radius=0.05, rails=(0.45, 0.95))
        c.box((0, END - 0.45, 0.6), (2 * rail[5][0] - 0.4, 0.3, 1.2), white)  # the rail at the very end is solid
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
    v.box((0, 0, -HULL - 0.6), (2 * MX - 2.0, 2 * MY - 1.0, 0.8), red)
    v.box((0, 0, top - 0.1), (2 * MX - 2.0, 2 * MY - 1.0, 0.2), inside)
    for s in (-1, 1):  # the torn ends: decks and beams inside, a jagged side plating
        x = s * (MX - 1.0)
        v.box((x, 0, -8.2), (0.3, 2 * MY - 1.0, 13.6), inside)
        for zz in (-3.4, -6.4, -9.4, -12.4):
            v.box((s * (MX - 0.55), 0, zz), (0.9, 2 * MY - 1.2, 0.3), iron)
            for yy in (-12.5, -7.5, -2.5, 2.5, 7.5, 12.5):
                v.box((s * (MX - 0.6), yy, zz + 1.35), (0.3, 0.3, 2.7), iron)
        for yy in (-11.0, -3.0, 5.0):
            v.tube([(s * (MX - 1.0), yy, -2.2), (s * (MX - 0.2), yy + 0.8, -2.6), (s * (MX - 0.1), yy + 1.6, -3.6)], 0.2, brass, n=6)
        for sy in (-1, 1):
            v.box((s * (MX - 0.5), sy * (MY - 0.2), -8.2), (1.0, 0.44, 13.6), black)
    far.box((0, 0, -HULL / 2 - 0.4), (2 * MX - 0.1, 2 * MY - 0.1, HULL - 0.8), black)
    # the funnel that stays, on its deckhouse with the glass dome of the grand staircase
    funnel(v, c, STAY_X, 0, 0, [(F_R, -0.5), (F_R, 2.4), (F_R, F_H)], sides=10)
    far.lathe([(F_R * 0.98, 0.1), (F_R * 0.98, F_H - 0.1)], buff, n=8, matrix=T((STAY_X, 0, 0)))
    hx0, hx1 = FALL_X + F_R + 0.45, STAY_X
    rbox(v, ((hx0 + hx1) / 2, 0, 1.27), (hx1 - hx0, 6.0, 2.66), white, r=0.15)
    c.box(((hx0 + hx1) / 2, 0, 1.3), (hx1 - hx0, 6.0, 2.6), white)
    far.box(((hx0 + hx1) / 2, 0, 1.3), (hx1 - hx0, 6.0, 2.6), white)
    for x in np.arange(hx0 + 0.8, hx1 - 3.0, 1.2):
        for s in (-1, 1):
            v.box((x, s * 3.0, 1.5), (0.7, 0.06, 1.1), porthole)
    dome = T((0.0, 0, 2.6))
    v.lathe([(2.6, 0.0), (2.6, 0.4)] + [(2.6 * cos(a), 0.4 + 1.9 * sin(a)) for a in np.linspace(0.2, pi / 2 - 0.1, 5)], glass, n=24, matrix=dome)
    for q in range(8):  # its iron ribs
        a = q * pi / 4
        v.tube([(2.62 * cos(a) * cos(t), 2.62 * sin(a) * cos(t), 0.4 + 1.92 * sin(t)) for t in np.linspace(0, pi / 2, 6)], 0.05, iron, n=4, matrix=dome)
    c.lathe([(2.6, 0.0), (2.6, 0.4), (1.6, 1.9)], glass, n=8, matrix=dome)
    for x, s in ((-11.5, -1), (14.0, -1), (0.0, 1)):
        davit_boat(v, T((x, s * MY, 0)) @ R(d(0 if s > 0 else 180), 4, "Z"))
    for x, y, turn in ((hx0 + 1.2, 2.0, 30), (hx0 + 1.2, -2.0, -30), (hx1 - 4.5, 2.0, 150), (hx1 - 4.5, -2.0, -150)):  # cowl vents on the roof
        mt = T((x, y, 2.6)) @ R(d(turn), 4, "Z")
        v.tube([(0, 0, 0), (0, 0, 1.6), (0.2, 0, 2.2), (0.75, 0, 2.5)], 0.38, white, n=10, matrix=mt)
        v.lathe([(0.4, 0.0), (0.62, 0.35), (0.6, 0.45)], [white, red, red, red], n=12, matrix=mt @ T((0.75, 0, 2.5)) @ R(d(90), 4, "Y"))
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
    k.static(A + "Ship", v, c, far=far)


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


def jag(ring, amount, seed):
    rs = np.random.default_rng(seed)
    return [(x + rs.normal() * amount, y + rs.normal() * amount, z + rs.normal() * amount * 0.6) for x, y, z in ring]


def rough_loft(m, rings, mat_of, matrix=None):
    """Like Mesh.loft, but every face picks its own material: mat_of(ring, side, z)"""
    n, verts, faces, mats = len(rings[0]), [p for r in rings for p in r], [], []
    for r in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i))
            mats.append(mat_of(r, i, rings[r][i][2]))
    faces += [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
    mats += [mat_of(0, 0, SEA), mat_of(len(rings) - 1, 0, 99)]
    m.add(verts, faces, mats, matrix=matrix, uv=6.0)


def berg_body(m, far, cx, cy, rx, ry, layers, seed, south=None, n=36):
    """A block of ice: outlines from the water up, each smaller, with spires and a flat south face along the ledge.
    layers: (z, scale, shift north). Faces in streaks of blue ice"""
    rs = np.random.default_rng(seed)
    spikes = rs.random(n) ** 3 * 0.35
    rings = []
    for q, (z, f, north) in enumerate(layers):
        ring = []
        for i in range(n):
            a = 2 * pi * i / n
            r = f * (1 + 0.16 * sin(3 * a + seed) + 0.09 * sin(7 * a + 2 * seed) + spikes[i] * (q / len(layers)) + 0.07 * rs.normal())
            x, y = cx + rx * r * cos(a), cy + north + ry * r * sin(a)
            if south is not None and z < 10:
                y = max(y, south + abs(rs.normal()) * 0.25 + max(0.0, z - 6) * 0.6)
            ring.append((x, y, z + rs.normal() * 0.7 * (0 < q < len(layers) - 1)))
        rings.append(ring)
    streak = rs.random(n) < 0.3
    rough_loft(m, rings, lambda r, i, z: deepice if (streak[i] and z < 18) or z < LEDGE_Z - 0.5 else berg)
    if far is not None:
        far.loft([r[::3] for r in rings[1::2] + rings[-1:]], berg)


def iceberg():
    """North: the iceberg, its south face along the ledge, a peak of 30 m, and the arch over the way to the floes"""
    v, c, far = Mesh(), Mesh(), Mesh()
    main = [(SEA - 2, 1.12, 0), (LEDGE_Z, 1.06, 0), (6.0, 1.0, 0.3), (11.0, 0.86, 1.2), (16.0, 0.7, 2.6), (20.5, 0.52, 3.6), (24.5, 0.34, 4.4),
            (27.5, 0.18, 5.0), (30.0, 0.04, 5.2)]
    berg_body(v, far, -8.0, 58.0, 42.0, 15.0, main, 3, south=44.0)
    berg_body(v, far, 22.0, 56.0, 13.0, 10.0, [(SEA - 2.6, 1.1, 0), (LEDGE_Z, 1.04, 0), (9.0, 0.9, 0.5), (15.0, 0.62, 1.5), (19.5, 0.32, 2.2), (22.0, 0.05, 2.5)], 11, south=44.2, n=24)
    berg_body(v, far, -36.0, 52.0, 12.0, 9.0, [(SEA - 3.2, 1.1, 0), (LEDGE_Z, 1.0, 0), (8.0, 0.9, 0.3), (13.0, 0.6, 1.0), (16.5, 0.08, 1.5)], 17, south=44.2, n=24)
    for q, (x, y, h) in enumerate(((-20.0, 50.0, 6.0), (6.0, 48.5, 4.5), (-31.0, 47.0, 4.0))):  # spires of blue ice on the face
        rs = np.random.default_rng(80 + q)
        v.lathe([(2.6, LEDGE_Z + 8.0), (2.0, LEDGE_Z + 8.0 + h * 0.5), (0.05, LEDGE_Z + 8.0 + h)], deepice, n=5,
                wave=lambda kk, a, r, z: (r * (1 + 0.25 * sin(3 * a + q)), z), matrix=T((x, y, 0)))
    c.box((-8.5, 54.0, (SEA + 12) / 2), (77.0, 20.0, 12 - SEA), berg)
    # the arch: two legs and the bridge of ice over the way to the floes
    ax0, ax1 = -43.0, -34.0
    for y0, y1 in ((24.0, 28.0), (40.0, 44.0)):
        lx0, lx1 = (ax0, ax1) if y0 < 30 else (RUN[1], LEDGE[0])
        c.box(((lx0 + lx1) / 2, (y0 + y1) / 2, (SEA + 9) / 2), (lx1 - lx0, y1 - y0, 9 - SEA), berg)
        legs = []
        for q, (z, out) in enumerate(((SEA - 1, 1.2), (LEDGE_Z, 0.0), (7.0, 0.0), (9.5, -0.6))):
            legs.append(jag([(lx0 - out, y0 - out, z), ((lx0 + lx1) / 2, y0 - out - 0.4, z), (lx1 + out, y0 - out, z), (lx1 + out, y1 + out, z),
                             ((lx0 + lx1) / 2, y1 + out + 0.4, z), (lx0 - out, y1 + out, z)], 0.12 if q else 0.5, 60 + q + int(y0)))
        rough_loft(v, legs, lambda r, i, z: deepice if (i + r) % 3 == 0 else berg)
    c.box(((ax0 + ax1) / 2, 34.0, 9.4), (ax1 - ax0, 20.0, 4.0), berg)
    arch = []
    for q, t in enumerate(np.linspace(0, 1, 9)):
        y = 24.0 + 20.0 * t
        lift = 7.4 + 1.4 * sin(pi * t)
        arch.append(jag([(ax0, y, lift), (ax1, y, lift), (ax1 + 0.4, y, lift + 1.6), (ax1 + 0.2, y, 11.6 + sin(pi * t)), ((ax0 + ax1) / 2, y, 12.6 + 1.5 * sin(pi * t)),
                         (ax0 - 0.2, y, 11.8 + sin(pi * t)), (ax0 - 0.4, y, lift + 1.6)], 0.2, 40 + q))
    rough_loft(v, arch, lambda r, i, z: deepice if i in (0, 1) else berg)
    for q in range(7):  # icicles under the arch, out of reach
        x, y = ax0 + 0.8 + 1.25 * q, 29.0 + 2.5 * (q % 3)
        v.lathe([(0.3, 0.3), (0.3, 0.0), (0.02, -1.4 - 0.5 * (q % 3))], cyan, n=5, matrix=T((x, y, 7.4 + 1.4 * sin(pi * (y - 24.0) / 20.0))))
    k.static(A + "Berg", v, c, far=far, sharp=25)


def wreck():
    """South: what floats, frozen together. A door to share, upturned lifeboats, trunks, a grand piano, deck chairs"""
    v, c = Mesh(), Mesh()
    # the carved door, flush, no collision: "room for two"
    door = T((-12.0, -33.0, 0.0)) @ R(d(12), 4, "Z")
    looks.plate(v, looks.rounded((2.2, 4.6), 0.15), 0.009, 0.06, varnish, matrix=door)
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
    for x, y, turn, r in ((-17.0, -36.0, 0, 3.2), (0.0, -33.0, 1, 2.6), (9.0, -39.0, 2, 2.4), (-25.0, -32.0, 3, 2.0), (16.0, -30.5, 4, 2.2)):  # frozen snow, flush
        rs = np.random.default_rng(90 + turn)
        looks.plate(v, [(x + px * (0.7 + 0.5 * rs.random()), y + py * (0.6 + 0.4 * rs.random())) for px, py in looks.circle(r, 10)], 0.008, 0.05, snow)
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
    for x, y in ((-6.0, -39.0), (12.0, -27.5), (-18.0, -27.0)):
        looks.annulus(v, 0.45, 0.8, -0.03, 0.008, orange, n=16, matrix=T((x, y, 0)))
    k.static(A + "Wreck", v, c)


def prism_outline(outline, z0, z1):
    n = len(outline)
    verts = [(x, y, z) for z in (z0, z1) for x, y in outline]
    faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return verts, faces


def sea_plane():
    v = Mesh()
    v.add([(-139, -152, SEA), (136, -152, SEA), (136, 169, SEA), (-139, 169, SEA)], [(3, 2, 1, 0)], water, uv=24.0)  # one face: add() turns it, it faces up
    k.static(A + "Sea", v)


# ---------------------------------------------------------------- decor: what moves out of reach

def decor_shapes():
    v = Mesh()  # puffs of smoke that turn slowly over the funnel
    for q in range(6):
        a = q * pi / 3
        v.ball((2.2 * cos(a), 2.2 * sin(a), 1.0 + 1.6 * q), 1.6 + 0.35 * q, smoke, n=10, scale=(1.3, 1, 0.8))
    k.decor(A + "Smoke", v)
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
    for name in ("Floors", "Ship", "Gantry", "Berg", "Wreck"):
        a.put(A + name, 0, 0)
    a.put(A + "Sea", 0, 0, solid=False)
    warm, cold, flare = (1.0, 0.78, 0.5), (0.6, 0.78, 1.0), (1.0, 0.25, 0.15)
    for x, y in ((-20, 31), (-14, 37), (-8, 31), (8, 31), (14, 37), (20, 31)):
        a.spawn(x, y, -90, LEDGE_Z)
    for x, y in ((-20, -31), (-14, -36), (-8, -31), (12, -31), (18, -35), (-2, -36)):
        a.spawn(x, y, 90, 0)
    for x, y, z in ((-9, 9, 0), (11, 9, 0), (-1.2, -9, 0), (-13, -11, 0), (-12, -33, 0), (12, -34, 0), (0, 37, LEDGE_Z),
                    (25, 27, LEDGE_Z), (-38.5, 34, LEDGE_Z), (-51.5, -14, 0), (-51.5, 18, LEDGE_Z * 8 / 18), (6, -28, 0)):
        a.goal(x, y, z)
    for x, y, z, color, power in ((-9, 8, 12, warm, 10), (9, -8, 12, warm, 10), (-9, -9, 12, warm, 9), (9, 9, 12, warm, 9),
                                  (-28, 0, 11, warm, 9), (28, 0, 11, warm, 9), (0, 33, 13, cold, 11), (-22, 34, 12, cold, 10), (22, 34, 12, cold, 10),
                                  (-12, -33, 11, warm, 10), (10, -33, 11, flare, 10), (-51, -20, 11, cold, 10), (-51, 14, 12, cold, 10),
                                  (-38, 34, 6.5, cold, 8), (0, 50, 25, cold, 11)):
        a.light(x, y, z, color, power, 40)
    return a


floors()
end_part(False)
end_part(True)
falling_funnel()
lifeboat()
ship()
gantry()
iceberg()
wreck()
sea_plane()
decor_shapes()
end_beat = dict(wait=7.0, warn=2.0, out=5.0, hold=3.0, back=5.0)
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
    kit.decor(A + "Rocket", type="punch", position=kit.world(12.0, MY + 2.0, -2.0), heading=0, pitch=90, travel=30, wait=8.0, warn=0.8, out=3.2, hold=4.0, back=6.0, windup=0.5,
              phase=0, warnSound="whoosh", hitSound="crack"),
    kit.decor(A + "Rocket", type="punch", position=kit.world(-12.0, -MY - 2.0, -2.0), heading=0, pitch=90, travel=28, wait=9.0, warn=0.8, out=3.2, hold=4.0, back=6.0, windup=0.5,
              phase=11.0, warnSound="whoosh", hitSound="crack"),
    kit.decor(A + "Sparks", type="turntable", position=kit.world(-MX - 0.6, 12.5, -2.5), startAngle=0, speedStart=1.4, speedEnd=1.4, speedUpTime=10),
    kit.decor(A + "Sparks", type="turntable", position=kit.world(MX + 0.6, -12.5, -2.5), startAngle=0, speedStart=-1.3, speedEnd=-1.3, speedUpTime=10),
    kit.decor(A + "Cable", type="swing", position=kit.world(MX + 0.3, 12.0, -0.8), heading=90, angle=25, period=3.4, phase=0),
    kit.decor(A + "Cable", type="swing", position=kit.world(-MX - 0.3, -12.5, -0.8), heading=90, angle=22, period=3.9, phase=1.0),
]
for i, (x, y, turn) in enumerate(((-30, -55, 0), (34, -48, 30), (-75, 10, 60), (45, 25, 10))):
    parts.append(kit.decor(A + "Floe", type="lift", position=kit.world(x, y, SEA - 0.9), travel=0.6, wait=0.4, move=2.5 + 0.4 * i, phase=i * 1.3))
for i, (x, y, turn) in enumerate(((-24, -58, 20), (28, -60, -40), (60, 0, 80))):
    parts.append(kit.decor(A + "Raft", type="swing", position=kit.world(x, y, SEA + 0.1), heading=turn, angle=7, period=4.6 + 0.7 * i, phase=i))
k.save(arena(), parts, safezone=40, environment={"theme": "night", "fog": 0.002})
