"""What the arenas of the neon city share: one look, one language of colors, pieces that join smoothly. On top of kit.py and looks.py.

    import neon
    c = neon.City("NightMarket")     # a kit.Kit with the materials of the city, c.m["asphalt"], see MATERIALS and COLORS
    neon.deck(c, v, s, outline, 0, 2.5, "asphalt")                       # a fixed floor: visual v, collision s
    neon.road(c, v, s, (20, 0, 0), (34, 0, 3), 9, "tile")                # bridge or ramp between the edges of two floors

The colors of edges mean the same everywhere, a driver has to see in the dark what is what:
    cyan     the edge of a floor that stands still
    amber    a floor that moves and that one can ride
    red      strikes, crushes or pushes; hazard stripes on the floor show how far it reaches
    green    arrows: the way to go, up or on
    magenta, violet, white: only for looks, never along the edge of a floor

Its pictures (mv_neon_*.png) are made once: blender -b --factory-startup --python tools/moving/neon.py
That also makes the demo KitDemoNeon, which git ignores.
"""
import sys
from math import cos, hypot, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
import looks  # noqa: E402
import numpy as np  # noqa: E402
from kit import M, Mesh, R, T, Vector  # noqa: E402
from looks import S, X, Y, cloud, groove, mix, noise, tint  # noqa: E402

LAP = 0.008  # m that a piece lies over another: no wheel feels it
TOP = 0.022  # m that it looks higher: less flickers from far away. What is painted on a road goes on this
DOCK = 0.045  # m between a floor and a part that rests against it
COLORS = {"cyan": (0.05, 0.75, 1.0), "amber": (1.0, 0.55, 0.04), "red": (1.0, 0.07, 0.05), "green": (0.12, 1.0, 0.3), "magenta": (1.0, 0.08, 0.6),
          "violet": (0.5, 0.18, 1.0), "white": (0.95, 0.95, 1.0), "blue": (0.1, 0.25, 1.0)}
rng = np.random.default_rng(77)


# ---------------------------------------------------------------- pictures

def flat(v, steps=40):  # fewer colors make a smaller file
    return np.round(np.clip(v, 0, 1) * steps) / steps


def glyph(size, thick):
    """A sign of a writing that doesn't exist: a few strokes, True where it is lit"""
    y, x = np.mgrid[0:size, 0:size] / size
    lit = np.zeros((size, size), bool)
    for _ in range(int(rng.integers(3, 6))):
        a, b, c = rng.choice((0.15, 0.38, 0.62, 0.85), 3)
        lit |= (abs((x if rng.random() < 0.45 else y) - a) < thick) & (((y if rng.random() < 0.5 else x) >= min(b, c) - thick) & ((y if rng.random() < 0.5 else x) <= max(b, c) + thick))
    return lit


def pictures():
    p = kit.Kit("Neon")
    wet = np.clip(cloud(3) * 4 - 1.9, 0, 1)  # 1 is a puddle
    grain = noise(170) * 0.6 + noise(80) * 0.4
    rgb = mix(tint(0.27 + 0.12 * grain + 0.08 * cloud(5), (0.9, 0.95, 1.1)), (0.13, 0.16, 0.24), wet * 0.85)
    p.texture("asphalt", flat(rgb))
    p.normal("asphalt", grain * 0.35 * (1 - wet) + 0.3 * wet, 2.5)
    joint = groove(X, 4, 0.03) * groove(Y, 4, 0.03)
    shade = rng.random((4, 4))[np.floor(Y * 4).astype(int), np.floor(X * 4).astype(int)]
    p.texture("tile", flat(tint((0.42 + 0.16 * shade + 0.1 * cloud(6)) * (0.35 + 0.65 * joint), (0.95, 0.97, 1.08))))
    p.normal("tile", joint + 0.06 * grain, 3)
    seam = groove(X, 2, 0.012) * groove(Y, 2, 0.012) * groove(Y + 0.25 * (X > 0.5), 1, 0.006)
    p.texture("panel", flat(tint((0.8 + 0.14 * cloud(4)) * (0.35 + 0.65 * seam), (1, 1, 1))))
    p.normal("panel", seam, 3)
    p.texture("hazard", flat(looks.stripes(((1.0, 0.62, 0.03), (0.05, 0.05, 0.06)), count=8, slant=8, worn=0.5)[0]))
    row, col = Y * 16, X * 8  # windows
    inside = (abs(row % 1 - 0.5) < 0.3) & (abs(col % 1 - 0.5) < 0.38)
    pick = rng.random((16, 8))[np.floor(row).astype(int), np.floor(col).astype(int)]
    light = np.where((pick < 0.14)[..., None], (1.0, 0.72, 0.35), np.where((pick < 0.24)[..., None], (0.3, 0.8, 1.0), np.where((pick < 0.3)[..., None], (1.0, 0.25, 0.7), 0.03)))
    p.texture("facade", flat(np.where(inside[..., None], light, 0.075), 24))
    p.texture("facadeglow", flat(np.where((inside & (pick < 0.3))[..., None], light, 0), 24))
    signs, cell = np.zeros((S, S)), S // 4
    for i in range(4):
        for j in range(4):
            signs[i * cell:(i + 1) * cell, j * cell:(j + 1) * cell] = glyph(cell, 0.055)
    p.texture("glyphs", tint(signs, (1, 1, 1)))
    lines = np.zeros((S, S))
    for _ in range(26):  # a circuit: traces with a pad at both ends
        x, y = rng.integers(0, 32, 2) * 16 + 8
        for _ in range(3):
            along, size = rng.random() < 0.5, int(rng.integers(3, 10)) * 16
            q = np.arange(size) % S
            for w in range(-1, 2):
                lines[(y + w) % S if along else (y + q) % S, (x + q) % S if along else (x + w) % S] = 1
            x, y = ((x + size) % S, y) if along else (x, (y + size) % S)
        lines[np.hypot((np.arange(S)[:, None] - y), (np.arange(S)[None, :] - x)) < 7] = 1
    p.texture("circuit", tint(lines, (1, 1, 1)))


class City(kit.Kit):
    def __init__(self, arena):
        super().__init__(arena)
        self.used, self.m = set(), {}
        t = "mv_neon_%s.png"
        make = self.material
        # floors: light enough to see what drives on them
        self.m["asphalt"] = make("asphalt", (0.85, 0.9, 1.0), t % "asphalt", t % "asphalt_nm", rough=0.28)
        self.m["tile"] = make("tile", (0.75, 0.8, 0.9), t % "tile", t % "tile_nm", rough=0.35)
        self.m["ride"] = make("ride", (0.62, 0.5, 0.34), t % "tile", t % "tile_nm", rough=0.4)  # the floor of what moves
        self.m["hazard"] = make("hazard", texture=t % "hazard", rough=0.45)
        # bodies
        for name, color in (("dark", (0.07, 0.08, 0.11)), ("steel", (0.32, 0.35, 0.42)), ("armor", (0.75, 0.77, 0.8)), ("orange", (0.85, 0.26, 0.03)), ("rose", (0.6, 0.05, 0.25)), ("teal", (0.03, 0.3, 0.34))):
            self.m[name] = make(name, color, t % "panel", t % "panel_nm", rough=0.38, metal=0.35)
        self.m["black"] = make("black", (0.02, 0.02, 0.028), rough=0.35)
        self.m["chrome"] = make("chrome", (0.8, 0.83, 0.9), rough=0.12, metal=0.9)
        self.m["rubber"] = make("rubber", (0.045, 0.045, 0.05), rough=0.8)
        self.m["facade"] = make("facade", texture=t % "facade", glowmap=t % "facadeglow", rough=0.4)
        for name, color in COLORS.items():
            self.m[name] = make(name, color, rough=0.35, glow=color)
        for name in ("cyan", "magenta", "amber", "green"):  # writing that shines, and a circuit
            self.m["sign_" + name] = make("sign_" + name, COLORS[name], t % "glyphs", glowmap=t % "glyphs", rough=0.4, glow=COLORS[name])
        for name in ("cyan", "violet"):
            self.m["circuit_" + name] = make("circuit_" + name, tuple(0.12 + 0.2 * x for x in COLORS[name]), t % "circuit", glowmap=t % "circuit", rough=0.3, glow=COLORS[name])
        for name in ("cyan", "magenta", "violet", "amber", "red"):  # holograms, one sees through them
            self.m["holo_" + name] = make("holo_" + name, COLORS[name], rough=0.5, glow=tuple(0.6 * x for x in COLORS[name]), opacity=0.4)

    def _known(self, *meshes):
        super()._known(*meshes)
        self.used |= {m for mesh in meshes if mesh for m in mesh.materials}

    def save(self, *args, **kw):
        self.materials = {name: entry for name, entry in self.materials.items() if name in self.used}
        super().save(*args, **kw)


# ---------------------------------------------------------------- floors

def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def deck(c, v, s, outline, top, deep, floor="asphalt", edge="cyan", side="dark", width=0.35, uv=6.0, ribs=True):
    """A floor (see looks.plate): shining edge all around, collision the same shape. s: None when only its looks are wanted.
    Outline counterclockwise and convex, or nearly"""
    looks.plate(v, outline, top, deep, c.m[floor], c.m[side], trim=c.m[edge], width=width, band=0.3, uv=uv)
    if s:
        looks.plate(s, outline, top, deep, c.m[floor])
    if ribs:  # a second, smaller layer under it, with a line of light
        inner = looks.inset(outline, min(2.0, min(hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(outline, outline[1:] + outline[:1])) * 0.2 + 0.4))
        looks.plate(v, inner, top - deep + 0.05, 1.3, c.m[side])


def road(c, v, s, a, b, width, floor="tile", edge="cyan", side="dark", lap=0.7, deep=0.7, steps=14, uv=6.0, ends=(1.0, 1.0)):
    """A bridge or ramp between the edges of two floors: a and b are the middles of those edges (x, y, height of the floor).
    Both ends lie level and lap m over their floor, LAP higher, and the slope begins and stops softly in between.
    A floor with a round edge needs a longer lap: radius - sqrt(radius² - (width / 2)²) + 0.3, give (lap at a, lap at b).
    ends: m of level floor beyond each edge before the slope starts. Returns the steepest slope"""
    a, b = Vector(a), Vector(b)
    lap = lap if isinstance(lap, tuple) else (lap, lap)
    flat_, rise = Vector((b.x - a.x, b.y - a.y, 0)), b.z - a.z
    long = flat_.length
    way = flat_ / long
    across = Vector((-way.y, way.x, 0))
    if abs(rise) < 1e-6:
        along = [-lap[0], 0.0, long, long + lap[1]]
    else:
        run = long - ends[0] - ends[1]
        along = [-lap[0], 0.0] + [ends[0] + run * i / steps for i in range(steps + 1)] + [long, long + lap[1]]

    def height(d):
        if abs(rise) < 1e-6:
            return a.z + LAP
        t = min(1, max(0, (d - ends[0]) / (long - ends[0] - ends[1])))
        soft = 0.2  # part of the way in which the slope grows, and shrinks again
        full = 1 / (1 - soft)
        t = full * t * t / (2 * soft) if t < soft else 1 - full * (1 - t) ** 2 / (2 * soft) if t > 1 - soft else full * (t - soft / 2)
        return a.z + rise * t + LAP
    half, trim = width / 2, 0.35
    ys = [-half, -half + trim, half - trim, half]
    verts, faces, mats, uvs = [], [], [], []
    for d in along:
        p, z = a + way * d, height(d)
        verts += [(*(p + across * y).xy, z) for y in ys] + [(*(p + across * y).xy, z - deep) for y in (half, -half)]
    n = 6
    names = [c.m[edge], c.m[floor], c.m[edge], c.m[side], c.m[side], c.m[side]]
    place = lambda i, k: (along[i] / uv, (ys + [half, -half])[k] / uv)  # noqa: E731
    for i in range(len(along) - 1):
        for k in range(n):
            j = (k + 1) % n
            faces.append((i * n + k, (i + 1) * n + k, (i + 1) * n + j, i * n + j))
            mats.append(names[k])
            uvs.append([place(i, k), place(i + 1, k), place(i + 1, j), place(i, j)])
    last = (len(along) - 1) * n
    for corners in (tuple(range(n)), tuple(range(last + n - 1, last - 1, -1))):
        faces.append(corners)
        mats.append(c.m[side])
        uvs.append([(0, 0)] * n)
    slim_ = (half - 0.45) / half  # both ends look narrower at the back, so they stay on a floor with cut corners
    seen = [Vector((x, y, z + TOP - LAP)) for x, y, z in verts]
    for row in (0, len(along) - 1):
        p = a + way * along[row]
        for q in seen[row * n:(row + 1) * n]:
            q.xy = p.xy + (q.xy - p.xy) * slim_
    v.add([tuple(q) for q in seen], faces, mats, uvs=uvs)
    if s:
        s.add(verts, faces, c.m[floor])
    # both ends lie under a steel plate with bolts that slopes down to the floor. The shining edges stop there, on the edge of the floor
    for d, out in ((0.0, -1), (long, 1)):
        reach = lap[0] if out < 0 else lap[1]
        base = height(d) - LAP
        rings = []
        for q, z in ((reach + 0.18, -0.012), (reach, TOP + 0.018), (-0.1, TOP + 0.018), (-0.28, TOP - 0.012)):
            p = a + way * (d + out * q)
            w = half + 0.03 - 0.45 * max(0.0, min(1.0, q / reach))
            rings.append([(*(p + across * y).xy, base + h) for y, h in ((-w, z), (w, z), (w, -0.12), (-w, -0.12))])
        v.loft(rings, c.m["steel"], uv=3.0)
        n = max(2, round(width / 1.4))
        for i in range(n):
            p = a + way * (d + out * reach / 2) + across * (-half + (i + 0.5) * width / n) * (slim_ + 0.03)
            z = base + TOP + 0.018
            v.lathe([(0.17, z - 0.03), (0.17, z + 0.012), (0.12, z + 0.02)], c.m["chrome"], n=6, matrix=T((p.x, p.y, 0)))
    for y in (-half + 0.8, half - 0.8):  # girders under it
        v.tube([a + way * (d if 0 < d < long else (0.6 if d <= 0 else long - 0.6)) + across * y + Vector((0, 0, height(d) - a.z - deep - 0.1)) for d in along], 0.28, c.m[side], n=6)
    steep = abs(rise) / max(0.1, long - ends[0] - ends[1]) / 0.8 if rise else 0
    print(f"road {tuple(round(q, 1) for q in a)} to {tuple(round(q, 1) for q in b)}: steepest {steep * 100:.0f}%")
    return steep


def ride(c, v, s, size, deep=1.6, floor="ride", edge="amber", cell=2.4):
    """The floor of a moving part around its origin, the top at 0: visual and collision. Place it DOCK m from the floors it rests against"""
    x, y = size[0] / 2, size[1] / 2
    looks.plate(v, rect(-x, x, -y, y), 0, deep, c.m[floor], c.m["dark"], trim=c.m[edge], width=0.45, band=0.35, uv=5.0)
    kit.floor_cells(s, size, deep, c.m[floor], cell=cell)


# ---------------------------------------------------------------- on the floor: painted, 1 cm high, no collision

def danger(c, v, x0, x1, y0, y1, z, border=0.7):
    """Hazard stripes around the reach of what strikes, a red line inside of it"""
    for i, r in enumerate((rect(x0, x1, y0, y0 + border), rect(x0, x1, y1 - border, y1), rect(x0, x0 + border, y0 + border, y1 - border), rect(x1 - border, x1, y0 + border, y1 - border))):
        looks.plate(v, r, z + 0.012, 0.05, c.m["hazard"], uv=3.0)
    b = border + 0.25
    for r in (rect(x0 + b, x1 - b, y0 + b, y0 + b + 0.15), rect(x0 + b, x1 - b, y1 - b - 0.15, y1 - b), rect(x0 + b, x0 + b + 0.15, y0 + b + 0.15, y1 - b - 0.15), rect(x1 - b - 0.15, x1 - b, y0 + b + 0.15, y1 - b - 0.15)):
        looks.plate(v, r, z + 0.012, 0.05, c.m["red"])


def arrow(c, v, x, y, z, heading, size=2.0, mat="green"):
    m = T((x, y, 0)) @ R(radians(heading), 4, "Z")
    looks.plate(v, [(-0.5 * size, 0.55 * size), (0.0, 0), (-0.5 * size, -0.55 * size), (-0.1 * size, -0.55 * size), (0.4 * size, 0), (-0.1 * size, 0.55 * size)][::-1], z + 0.012, 0.05, c.m[mat], matrix=m)


# ---------------------------------------------------------------- the city around it, only to look at

def tower(c, v, far, x, y, w, d, low, high, crown="magenta", steps=2):
    """A block of flats with lit windows, narrower towards the top, with lines of light"""
    z = low
    for i in range(steps):
        up, f = low + (high - low) * (0.62 + 0.38 * i / (steps - 1) if steps > 1 else 1), 1 - 0.22 * i
        for m in (v, far):
            m.box((x, y, (z + up) / 2), (w * f, d * f, up - z), c.m["facade"], uv=16.0)
        v.box((x, y, up + 0.25), (w * f + 0.6, d * f + 0.6, 0.5), c.m["dark"])
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            v.box((x + sx * (w * f / 2 + 0.08), y + sy * (d * f / 2 + 0.08), (z + up) / 2), (0.25, 0.25, up - z - 0.4), c.m[crown])
        z = up + 0.5
    v.tube([(x, y, z), (x, y, z + (high - low) * 0.16)], 0.15, c.m["steel"], n=6)
    v.ball((x, y, z + (high - low) * 0.16), 0.4, c.m["red"], n=8)


def signboard(c, v, matrix, w, h, color="magenta", text=None, size=None):
    """A sign that faces -y of its matrix, around its origin. With text: letters, without: rows of glyphs"""
    v.box((0, 0.2, 0), (w + 0.4, 0.3, h + 0.4), c.m["black"], matrix=matrix)
    for sz in (-1, 1):
        v.tube([(-w / 2 - 0.1, 0, sz * (h / 2 + 0.1)), (w / 2 + 0.1, 0, sz * (h / 2 + 0.1))], 0.09, c.m[color], n=6, matrix=matrix)
    for sx in (-1, 1):
        v.tube([(sx * (w / 2 + 0.1), 0, -h / 2 - 0.1), (sx * (w / 2 + 0.1), 0, h / 2 + 0.1)], 0.09, c.m[color], n=6, matrix=matrix)
    if text:
        looks.letters(v, text, size or min(h * 0.55, 1.15 * w / len(text)), 0.16, c.m[color], matrix @ T((0, -0.02, 0)))
    else:
        cell = min(w, h) / max(1, round(min(w, h) / 1.6))
        nx, nz = max(1, int(w / cell)), max(1, int(h / cell))
        k = "sign_" + (color if "sign_" + color in c.m else "cyan")
        q = [(-nx * cell / 2, 0.03, -nz * cell / 2), (nx * cell / 2, 0.03, -nz * cell / 2), (nx * cell / 2, 0.03, nz * cell / 2), (-nx * cell / 2, 0.03, nz * cell / 2)]
        verts = q + [(a, 0.1, b) for a, _, b in q]
        faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
        front = [(0, 0), (nx / 4, 0), (nx / 4, nz / 4), (0, nz / 4)]
        v.add(verts, faces, [c.m[k]] + [c.m["black"]] * 5, uvs=[front] + [[(0, 0)] * 4] * 5, matrix=matrix)


def flyer(c, v, body="rose", lamp="cyan"):
    """A flying car, +x is its front, 5 m long: for decor parts that pass by far away"""
    v.loft([[(x, y * w, z * h + up) for y, z in ((-1, -0.5), (1, -0.5), (1.1, 0), (0.7, 0.5), (-0.7, 0.5), (-1.1, 0))] for x, w, h, up in ((-2.5, 0.8, 0.7, 0.1), (-1.6, 1.0, 1.1, 0.15), (0.2, 1.0, 1.2, 0.15), (1.5, 0.95, 0.7, 0.0), (2.6, 0.6, 0.35, -0.1))], c.m[body])
    for s in (-1, 1):
        v.box((2.42, s * 0.45, -0.05), (0.5, 0.3, 0.16), c.m["white"])
        v.box((-2.5, s * 0.5, 0.1), (0.2, 0.5, 0.16), c.m["red"])
        v.lathe([(0.5, -0.45), (0.6, -0.2), (0.5, -0.1)], c.m["dark"], n=12, matrix=T((s * 1.6, 1.15, 0)))
        v.lathe([(0.5, -0.45), (0.6, -0.2), (0.5, -0.1)], c.m["dark"], n=12, matrix=T((s * 1.6, -1.15, 0)))
        for y in (-1.15, 1.15):
            v.lathe([(0.42, -0.5), (0.42, -0.44)], c.m[lamp], n=12, matrix=T((s * 1.6, y, 0)))


def gravity(a, name, center, size, strength=-4.0, push=None):
    """A zone of less gravity on an arena of kit.arena(): a box of size around center. -9.81 is normal. Show where it is"""
    call = f"onSumoGravityTrigger(data, {strength}{f', {push}' if push else ''})"
    a.lines.append({"name": name, "class": "BeamNGTrigger", "__parent": "SimGroup_", "position": a.world(*center), "luaFunction": f"local function zoneGravity(data)\n\t{call}\nend\n\nzoneGravity",
                    "scale": list(size), "triggerMode": "Overlaps", "triggerTestType": "Bounding box"})


def demo():
    c = City("KitDemoNeon")
    v, s = Mesh(), Mesh()
    deck(c, v, s, rect(-15, 15, -15, 15), 0, 2.5)
    deck(c, v, s, rect(27, 45, -15, 15), 3, 2.5, "tile")
    road(c, v, s, (15, -8, 0), (27, -8, 3), 9)
    deck(c, v, s, looks.circle(13, 48, 0, 36), 0, 2.5, "tile")
    road(c, v, s, (0, 15, 0), (0, 23, 0), 9, lap=(0.7, 13 - (169 - 20.25) ** 0.5 + 0.3))
    danger(c, v, -6, 6, -6, 6, 0)
    for i in range(3):
        arrow(c, v, 9 + 2 * i, -8, 0, 0)
    c.static("KitDemoNeon_Floor", v, s)
    v, far = Mesh(), Mesh()
    tower(c, v, far, -36, 10, 14, 14, -30, 30)
    tower(c, v, far, 60, 30, 12, 16, -30, 42, "cyan")
    signboard(c, v, T((0, 60, 12)), 18, 5, "magenta", "NEON CITY")
    signboard(c, v, T((-28, 5, 10)) @ R(pi / 2, 4, "Z"), 3.2, 12.8, "cyan")
    flyer(c, v)
    c.static("KitDemoNeon_City", v, far=far)
    v, s = Mesh(), Mesh()
    ride(c, v, s, (12 - 2 * DOCK, 9))
    c.prop("sumo_demo_ferry", "Demo ferry", v, s, ground="asphalt", friction=0.9)
    a = c.arena(deep=15)
    a.put("KitDemoNeon_Floor", 0, 0)
    a.put("KitDemoNeon_City", 0, 0, solid=False)
    for i in range(12):
        a.spawn(-12 + 5 * (i % 6), -12 + 5 * (i // 6), 0)
    for i in range(8):
        a.goal(-8 + 4 * (i % 4), 5 + 4 * (i // 4))
    for x, y, color in ((0, 0, "white"), (36, 0, "cyan"), (0, 36, "magenta"), (-25, 10, "violet")):
        a.light(x, y, 12, tuple(0.4 + 0.6 * q for q in COLORS[color]))
    c.save(a, [dict(type="lift", model="sumo_demo_ferry", position=kit.world(21, 7.5, 0), travel=3, wait=3, move=4, phase=0)], 60, {"theme": "night"}, listed=False)


if __name__ == "__main__":
    pictures()
    demo()
