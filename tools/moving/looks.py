"""Detailed shapes and seamless textures for the arenas with moving parts. For use with kit.py, see README.md.

Shapes take a Mesh first and names of materials. A Mesh only wants closed shapes; all of these are closed.
Textures return (rgb, height), 512 x 512: k.texture("wood", rgb), k.normal("wood", height).
"""
from math import cos, pi, radians, sin

import bpy
import numpy as np
from mathutils import Matrix, Vector

T, R = Matrix.Translation, Matrix.Rotation


# ---------------------------------------------------------------- shapes

def rbox(m, center, size, mat, r=0.08, matrix=None, **kw):
    """A box with chamfered edges, r m wide: catches the light, so use it instead of box() for what is seen from close by"""
    x, y, z = (s / 2 for s in size)
    r = min(r, x * 0.9, y * 0.9, z * 0.9)

    def ring(a, b, h):
        return [(-a + r, -b, h), (a - r, -b, h), (a, -b + r, h), (a, b - r, h), (a - r, b, h), (-a + r, b, h), (-a, b - r, h), (-a, -b + r, h)]
    s = r * 0.6
    m.loft([ring(x - s, y - s, -z), ring(x, y, -z + r), ring(x, y, z - r), ring(x - s, y - s, z)], mat, matrix=(matrix or Matrix()) @ T(center), **kw)


def cushion(m, center, size, mat, matrix=None, round_=4, n=24, rings=8, **kw):
    """A stuffed pad. round_: 2 is an egg, 8 nearly a box"""
    x, y, z = (s / 2 for s in size)

    def power(v):
        return abs(v) ** (2 / round_) * (1 if v >= 0 else -1)
    out = []
    for i in range(rings + 1):
        a = -pi / 2 + pi * i / rings
        h, w = power(sin(a)), max(0.03, power(cos(a)))
        out.append([(x * w * power(cos(2 * pi * k / n)), y * w * power(sin(2 * pi * k / n)), z * h) for k in range(n)])
    m.loft(out, mat, matrix=(matrix or Matrix()) @ T(center), **kw)


def inset(outline, d):
    """The outline (counterclockwise, x and y) moved d m inwards"""
    out, n = [], len(outline)
    for i, p in enumerate(outline):
        a, b, c = Vector(outline[i - 1]), Vector(p), Vector(outline[(i + 1) % n])
        u, v = (b - a).normalized(), (c - b).normalized()
        nu, nv = Vector((-u.y, u.x)), Vector((-v.y, v.x))
        w = nu + nv
        w = w / max(0.35, w.dot(nu)) if w.length > 1e-6 else nu
        out.append(tuple(b + w * d))
    return out


def plate(m, outline, top, deep, floor, side=None, trim=None, width=0.35, band=0.3, matrix=None, uv=4.0, uvs=None):
    """A floor of any outline (x, y counterclockwise, no holes), deep m thick, with a trim along its edge: width m of the floor and
    band m of the side. uvs: a function of x and y that places the picture of the floor. For the collision leave trim out"""
    side, n = side or floor, len(outline)
    layers = [(outline, top - deep), (outline, top)]
    if trim:
        layers = [(outline, top - deep), (outline, top - min(band, deep * 0.6)), (outline, top), (inset(outline, width), top)]
    verts = [(*p, z) for ring, z in layers for p in ring]
    faces, mats = [tuple(range(n))[::-1]], [side]
    for r in range(len(layers) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i))
            mats.append(trim if trim and r else side)
    faces.append(tuple(range((len(layers) - 1) * n, len(layers) * n)))
    mats.append(floor)
    given = None
    if uvs:
        given = [[(verts[i][0] / uv, verts[i][1] / uv) if abs(verts[f[0]][2] - verts[f[2]][2]) < 1e-6 else ((verts[i][0] + verts[i][1]) / uv, verts[i][2] / uv) for i in f] for f in faces]
        given[-1] = [uvs(*verts[i][:2]) for i in faces[-1]]
    m.add(verts, faces, mats, uv=uv, uvs=given, matrix=matrix)


def circle(radius, n=48, x=0.0, y=0.0, start=0.0):
    return [(x + radius * cos(start + 2 * pi * i / n), y + radius * sin(start + 2 * pi * i / n)) for i in range(n)]


def rounded(size, r, n=5, x=0.0, y=0.0):
    """Outline of a rectangle with round corners"""
    a, b = size[0] / 2 - r, size[1] / 2 - r
    return [(x + sx * a + r * cos(radians(q + 90 * i / n)), y + sy * b + r * sin(radians(q + 90 * i / n)))
            for sx, sy, q in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)) for i in range(n + 1)]


def sector(r0, r1, a0, a1, step=5.0):
    """Outline of a piece of a ring, from a0 to a1 degrees (less than a full turn)"""
    n = max(1, round((a1 - a0) / step))
    angles = [radians(a0 + (a1 - a0) * i / n) for i in range(n + 1)]
    return [(r1 * cos(a), r1 * sin(a)) for a in angles] + [(r0 * cos(a), r0 * sin(a)) for a in reversed(angles)]


def revolve(m, profile, mats, n=48, matrix=None, uv=4.0, polar=None):
    """Turns a closed profile (radius > 0, z; counterclockwise with the radius to the right) around the z axis: rings, tyres, rims.
    mats: one name, or one per side of the profile. polar: (times around, m per picture) wraps the picture around"""
    k = len(profile)
    verts = [(r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), z) for i in range(n) for r, z in profile]
    faces, names, given = [], [], []
    for i in range(n):
        j, along = (i + 1) % n, 0.0
        for a in range(k):
            b = (a + 1) % k
            step = ((profile[a][0] - profile[b][0]) ** 2 + (profile[a][1] - profile[b][1]) ** 2) ** 0.5
            faces.append((i * k + a, j * k + a, j * k + b, i * k + b))
            names.append(mats if isinstance(mats, str) else mats[a])
            if polar:
                u0, u1, v0, v1 = i / n * polar[0], (i + 1) / n * polar[0], along / polar[1], (along + step) / polar[1]
                given.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
            along += step
    m.add(verts, faces, names, uv=uv, uvs=given or None, matrix=matrix)


def annulus(m, r0, r1, low, high, floor, side=None, n=48, **kw):
    revolve(m, [(r0, low), (r1, low), (r1, high), (r0, high)], [side or floor, side or floor, floor, side or floor], n, **kw)


def barber(m, a, b, radius, mats, turns=2.0, n=12, step=0.35):
    """A pole from a to b with stripes that wind around it. mats: two or more names"""
    a, b = Vector(a), Vector(b)
    turn = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    count = max(2, round((b - a).length / step))
    rings = [[(radius * cos(2 * pi * (k / n + turns * i / count)), radius * sin(2 * pi * (k / n + turns * i / count)), (b - a).length * i / count) for k in range(n)]
             for i in range(count + 1)]
    m.loft(rings, [mats[(k * len(mats) * max(1, n // (3 * len(mats))) // n) % len(mats)] for k in range(n)], matrix=T(a) @ turn)


def pole(m, a, b, radius, mat, n=10):
    m.tube([a, b], radius, mat, n=n)


def rope(m, a, b, sag, radius, mat, parts=8, n=6):
    a, b = Vector(a), Vector(b)
    m.tube([a.lerp(b, i / parts) - Vector((0, 0, sag * 4 * i / parts * (1 - i / parts))) for i in range(parts + 1)], radius, mat, n=n)


def bulbs(m, points, radius, mat, every=1):
    """Small lamps, mat: one name, or some that take turns"""
    for i, p in enumerate(points):
        m.ball(p, radius, mat if isinstance(mat, str) else mat[i // every % len(mat)], n=6)


def spread(a, b, count):
    """count points from a to b"""
    a, b = Vector(a), Vector(b)
    return [a.lerp(b, i / max(1, count - 1)) for i in range(count)]


def fence(m, points, height, post, rail, every=2.0, radius=0.06, rails=(0.5, 1.0), top=None):
    """Posts and rails along points (x, y, z). top: material of a ball on each post"""
    for a, b in zip(points, points[1:]):
        a, b = Vector(a), Vector(b)
        count = max(1, round((b - a).length / every))
        for i in range(count + (tuple(b) == tuple(points[-1]))):
            p = a.lerp(b, i / count)
            rbox(m, p + Vector((0, 0, height / 2)), (radius * 3, radius * 3, height), post, r=radius / 2)
            if top:
                m.ball(p + Vector((0, 0, height + radius)), radius * 2.2, top, n=8)
        for h in rails:
            m.tube([a + Vector((0, 0, height * h - radius)), b + Vector((0, 0, height * h - radius))], radius, rail, n=6)


def cog(m, r0, r1, r2, teeth, low, high, mat, side=None, matrix=None):
    """A gear wheel with a hole of r0 (> 0): its body reaches to r1 and its teeth to r2"""
    outline, inner = [], []
    for i in range(teeth):
        for part, r in ((0.0, r1), (0.28, r1), (0.38, r2), (0.68, r2), (0.78, r1)):
            a = 2 * pi * (i + part) / teeth
            outline.append((r * cos(a), r * sin(a)))
            inner.append((r0 * cos(a), r0 * sin(a)))
    n = len(outline)
    verts = [(*p, z) for ring, z in ((inner, low), (outline, low), (outline, high), (inner, high)) for p in ring]
    faces, mats = [], []
    for r in range(4):
        s = (r + 1) % 4
        for i in range(n):
            j = (i + 1) % n
            faces.append((r * n + i, r * n + j, s * n + j, s * n + i))
            mats.append(mat if r == 2 else side or mat)
    m.add(verts, faces, mats, matrix=matrix)


def star(outer, inner, points=5, start=90.0):
    """Outline, for plate()"""
    return [((outer if i % 2 == 0 else inner) * cos(radians(start + 180 * i / points)), (outer if i % 2 == 0 else inner) * sin(radians(start + 180 * i / points))) for i in range(points * 2)]


def letters(m, text, size, depth, mat, matrix=None):
    """Upright text around the origin that reads along +x when seen from -y. size: about the height of a capital in m"""
    curve = bpy.data.curves.new("text", "FONT")
    curve.body, curve.size, curve.extrude, curve.resolution_u = text, size * 1.4, depth / 2, 3
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    obj = bpy.data.objects.new("text", curve)
    bpy.context.scene.collection.objects.link(obj)
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    turn = (matrix or Matrix()) @ R(radians(90), 4, "X")
    m.add([v.co.copy() for v in mesh.vertices], [tuple(p.vertices) for p in mesh.polygons], mat, matrix=turn)
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.curves.remove(curve)
    bpy.data.meshes.remove(mesh)


# ---------------------------------------------------------------- textures

S = 512
Y, X = (np.mgrid[0:S, 0:S] + 0.5) / S  # 0..1, the first row is the top
rng = np.random.default_rng(2712)


def noise(cells, cells_y=None):
    """Seamless smooth noise, 0..1. cells_y: another number of cells upwards, for stretched noise"""
    cy = cells_y or cells
    grid = rng.random((cy, cells))

    def steps(n):
        t = np.arange(S) * n / S
        i = t.astype(int)
        f = t - i
        return i % n, (i + 1) % n, f * f * (3 - 2 * f)
    (a, b, fx), (c, d, fy) = steps(cells), steps(cy)
    top = grid[np.ix_(c, a)] * (1 - fx) + grid[np.ix_(c, b)] * fx
    bottom = grid[np.ix_(d, a)] * (1 - fx) + grid[np.ix_(d, b)] * fx
    return top * (1 - fy[:, None]) + bottom * fy[:, None]


def cloud(first=4):
    """Noise at several sizes, 0..1"""
    return noise(first) * 0.45 + noise(first * 3) * 0.3 + noise(first * 9) * 0.15 + noise(first * 27) * 0.1


def tint(value, color):
    return np.asarray(color)[None, None, :] * np.broadcast_to(value, (S, S))[..., None]


def mix(a, b, t):
    """a where t is 0, b (a picture or a color) where it is 1"""
    return a * (1 - t[..., None]) + np.asarray(b) * t[..., None]


def groove(v, count, width):
    """0 on the lines between count strips, 1 on the strips. width: part of a strip"""
    f = v * count % 1
    return np.clip(np.minimum(f, 1 - f) / width, 0, 1)


def planks(color=(0.55, 0.36, 0.2), count=6, worn=0.35):
    """Boards that run along x, with nails"""
    board = np.floor(Y * count).astype(int) % count
    shift = rng.random(count)[board]
    seam = groove(X + shift, 1, 0.006)
    grain = noise(5, 90) * 0.5 + noise(9, 170) * 0.5
    gap = groove(Y, count, 0.035) * seam
    rgb = tint((0.62 + 0.3 * rng.random(count)[board]) * (0.72 + 0.45 * grain) * (0.25 + 0.75 * gap), color)
    rgb = mix(rgb, np.asarray(color) * 0.5 + 0.35, np.clip(cloud(3) * 2.6 - 1.5, 0, 1) * worn)
    along, across = np.abs((X + shift + 0.5) % 1 - 0.5) - 0.02, np.abs(Y * count % 1 - 0.5) - 0.25
    nail = np.hypot(along * S, across * S / count) < 3
    rgb[nail] = 0.12
    return rgb, gap * 0.8 + grain * 0.25


def tiles(colors=((0.9, 0.88, 0.8), (0.15, 0.13, 0.13)), count=4, joint=0.03, joint_color=(0.3, 0.28, 0.26)):
    """A checkered floor of count x count tiles, count even"""
    i, j = np.floor(X * count).astype(int), np.floor(Y * count).astype(int)
    pick = (i + j) % len(colors)
    flat = groove(X, count, joint) * groove(Y, count, joint)
    rgb = np.asarray(colors, float)[pick] * (0.85 + 0.12 * rng.random((count, count))[j % count, i % count] + 0.1 * cloud())[..., None]
    return mix(rgb, joint_color, 1 - np.clip(flat * 1.5, 0, 1)), np.clip(flat, 0, 1) + 0.03 * noise(60)


def quilt(color=(0.7, 0.08, 0.08), count=4):
    """Padding: diamonds with a button on every corner"""
    u, v = (X + Y) * count, (X - Y) * count
    bulge = np.abs(np.sin(pi * u) * np.sin(pi * v)) ** 0.5
    corner = np.hypot((u + 0.5) % 1 - 0.5, (v + 0.5) % 1 - 0.5)
    rgb = tint((0.45 + 0.6 * bulge) * (0.92 + 0.1 * noise(120)), color)
    rgb[corner < 0.09] = np.asarray(color) * 1.4 + 0.1
    return rgb, bulge


def stripes(colors, count=8, slant=0, worn=0.0):
    """Stripes along y. slant: whole number, 0 straight, count or more diagonal, like on a barrier"""
    pick = np.floor((X * count + Y * slant)).astype(int) % len(colors)
    rgb = np.asarray(colors, float)[pick] * (0.9 + 0.15 * cloud())[..., None]
    if worn:
        rgb = mix(rgb, (0.25, 0.23, 0.2), np.clip(cloud(5) * 3 - 1.7, 0, 1) * worn)
    return rgb, 0.1 * noise(80)


def painted(color=(0.2, 0.4, 0.5), rust=0.4, panels=2, rivets=6):
    """Painted sheet metal: panels with rivets along their seams, and rust that creeps in"""
    seam = groove(X, panels, 0.012) * groove(Y, panels, 0.012)
    dirt = cloud(4)
    rgb = tint((0.85 + 0.2 * dirt) * (0.4 + 0.6 * seam), color)
    spots = np.clip(dirt * 3.2 - 1.75 + 0.35 * (1 - groove(X, panels, 0.12) * groove(Y, panels, 0.12)), 0, 1) * rust * 1.6
    rgb = mix(rgb, tint(0.5 + noise(70), (0.42, 0.17, 0.06)), np.clip(spots, 0, 1))
    height = seam + 0.15 * spots
    for a, b in ((X, Y), (Y, X)):  # rivets
        d = np.hypot((np.abs((a * panels + 0.5) % 1 - 0.5) - 0.05) * S / panels, ((b * panels * rivets) % 1 - 0.5) * S / panels / rivets)
        height = height + np.clip(1 - d / 4.5, 0, 1) ** 0.5
        rgb = mix(rgb, np.asarray(color) * 1.25 + 0.04, (d < 3) * 0.6)
    return rgb, height


def stone(color=(0.5, 0.48, 0.45), rows=6, columns=4, joint=0.05):
    """Blocks in a brick pattern, rows even"""
    j = np.floor(Y * rows).astype(int)
    x = X + (j % 2) * 0.5 / columns
    i = np.floor(x * columns).astype(int) % columns
    flat = np.minimum(groove(x, columns, joint), groove(Y, rows, joint * rows / columns))
    rough = cloud(6)
    rgb = tint((0.62 + 0.3 * rng.random((rows, columns))[j, i] + 0.35 * rough) * (0.4 + 0.6 * flat), color)
    return rgb, np.clip(flat * 1.2, 0, 1) + 0.35 * rough


def ground(color=(0.4, 0.33, 0.25), second=(0.25, 0.3, 0.12), amount=0.5):
    """Dirt, sand, grass, snow: speckles of the first with patches of the second color"""
    h = cloud(5)
    grain = noise(170) * 0.6 + noise(90) * 0.4
    patches = np.clip((cloud(3) - 1 + amount) * 5 + 0.5, 0, 1)
    return mix(tint(0.65 + 0.4 * h + 0.3 * grain, color), tint(0.6 + 0.4 * h + 0.45 * grain, second), patches), h * 0.7 + grain * 0.35
