"""The skull of PirateCove as a distance field: meters, face towards +x, sand at z = 0.

build_models.py turns the field into a mesh, make_materials.py paints its texture from the same field. Only needs numpy.
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np

LOW, HIGH = np.array((-5.9, -4.7, -1.0)), np.array((5.1, 4.7, 12.2))
MIDDLE = np.array((-2.2, 0.0, 6.0))  # the texture is wrapped around this point
SOCKET = np.array((3.55, 1.5, 6.25))


def v(*p):
    return np.array(p, dtype=np.float32)


def join(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def carve(a, b, k):
    return -join(-a, b, k)


def ellipsoid(p, center, radii, pitch=0.0, yaw=0.0):
    q = p - v(*center)
    if yaw:
        c, s = np.cos(yaw), np.sin(yaw)
        q = np.stack((q[..., 0] * c + q[..., 1] * s, q[..., 1] * c - q[..., 0] * s, q[..., 2]), -1)
    if pitch:  # around x: tilts something in the face sideways
        c, s = np.cos(pitch), np.sin(pitch)
        q = np.stack((q[..., 0], q[..., 1] * c + q[..., 2] * s, q[..., 2] * c - q[..., 1] * s), -1)
    r = v(*radii)
    k0 = np.linalg.norm(q / r, axis=-1)
    k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def rod(p, a, b, ra, rb=None):
    a, b = v(*a), v(*b)
    d = b - a
    t = np.clip(((p - a) @ d) / (d @ d), 0, 1)
    return np.linalg.norm(p - a - t[..., None] * d, axis=-1) - (ra + ((ra if rb is None else rb) - ra) * t)


def path(p, points, radius):
    return np.min([rod(p, a, b, radius) for a, b in zip(points, points[1:])], axis=0)


def noise(p, scale, seed=0):
    """Smooth value noise, -1..1"""
    q = p / scale + 100
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)
    total = 0
    for x in (0, 1):
        for y in (0, 1):
            for z in (0, 1):
                n = (i[..., 0] + x) * 73856093 ^ (i[..., 1] + y) * 19349663 ^ (i[..., 2] + z) * 83492791 ^ seed * 2654435
                n = (n ^ (n >> 13)) * 1274126177 & 0x7FFFFFFF
                w = np.abs(1 - x - f[..., 0]) * np.abs(1 - y - f[..., 1]) * np.abs(1 - z - f[..., 2])
                total = total + w * ((n ^ (n >> 16)) % 10007 / 5003.5 - 1)
    return total


def teeth():
    """(x, y, half width, direction it faces) of the teeth on one side, from the middle outwards"""
    result, angle = [], 0.0
    for width in (0.40, 0.33, 0.35, 0.36, 0.40, 0.42):
        for step in range(8):  # follow the dental arch, an ellipse
            if step == 4:
                result.append((1.75 + 2.0 * np.cos(angle), 1.75 * np.sin(angle), width / 2, angle))
            angle += width / 8 / np.hypot(2.0 * np.sin(angle), 1.75 * np.cos(angle))
    return result


CRACKS = [[(2.9, 1.0, 9.9), (2.2, 1.5, 10.5), (1.9, 1.2, 11.0), (0.9, 1.7, 11.2), (0.2, 1.4, 11.5), (-0.8, 2.0, 11.2)],
          [(1.9, 1.2, 11.0), (1.6, 0.4, 11.3), (0.8, 0.1, 11.6)],
          [(1.2, -3.2, 8.9), (0.6, -3.3, 9.5), (0.5, -2.9, 10.2), (-0.3, -2.8, 10.6)],
          [(0.6, -3.3, 9.5), (-0.3, -3.6, 9.3), (-1.1, -3.5, 9.7)]]


def throat(p):
    return ellipsoid(p, (0.1, 0, 2.6), (2.1, 1.8, 3.6))


def field(p, rough=True):
    """Distance to the bone, negative inside. rough=False leaves out what a car can not feel"""
    p = p.astype(np.float32)
    m = p.copy()
    m[..., 1] = np.abs(m[..., 1])  # left and right are the same, apart from the cracks

    d = ellipsoid(m, (-1.0, 0, 7.7), (4.45, 3.7, 3.85))
    d = join(d, ellipsoid(m, (1.2, 0, 8.5), (2.45, 2.7, 2.5)), 0.9)  # forehead
    d = join(d, ellipsoid(m, (1.7, 0, 5.5), (2.0, 2.2, 2.1)), 0.7)  # middle of the face
    d = carve(d, ellipsoid(m, (1.5, 4.35, 6.9), (1.7, 1.35, 1.7)), 0.7)  # temples
    d = join(d, rod(m, (3.6, 0.35, 7.0), (2.95, 2.2, 7.6), 0.44, 0.34), 0.6)  # brow
    d = join(d, rod(m, (2.95, 2.2, 7.5), (2.2, 2.8, 6.3), 0.32, 0.30), 0.6)  # outer rim of the socket
    d = join(d, rod(m, (2.2, 2.8, 6.3), (2.6, 2.4, 5.0), 0.30, 0.48), 0.6)  # cheekbone
    d = join(d, ellipsoid(m, (1.9, 2.75, 5.1), (1.25, 0.55, 0.62), yaw=-0.6), 0.5)
    d = join(d, path(m, [(2.0, 2.8, 5.05), (0.9, 3.3, 5.05), (-0.3, 3.45, 5.25), (-1.7, 3.1, 5.7)], 0.34), 0.45)
    d = join(d, rod(m, (2.95, 0.9, 5.2), (2.9, 1.0, 3.8), 0.75, 0.75), 0.5)  # above the teeth
    d = join(d, rod(m, (3.45, 0, 6.9), (3.95, 0, 5.75), 0.42, 0.22), 0.3)  # bridge of the nose

    d = carve(d, ellipsoid(m, SOCKET, (1.75, 1.08, 0.98), pitch=-0.22, yaw=0.12), 0.22)
    d = carve(d, ellipsoid(m, (3.9, 0.36, 4.75), (1.15, 0.34, 0.62), pitch=0.30), 0.12)  # nose
    d = join(d, rod(m, (3.35, 0, 5.3), (3.55, 0, 4.2), 0.07, 0.10), 0.08)

    # the jaw stands in the sand, slightly open
    along = [(3.42, 0, 0), (3.38, 0.5, 0), (3.2, 0.98, 0), (2.85, 1.42, 0), (2.3, 1.84, 0), (1.6, 2.2, 0), (0.7, 2.54, 0), (-0.4, 2.85, 0)]
    arch = path(m * v(1, 1, 0), along, 0.0)
    high = np.abs(m[..., 2] - 0.62 - 0.09 * m[..., 0]) - 0.62  # lower at the back
    wide = arch - 0.18 - 0.12 * np.clip(1.6 - m[..., 2], 0, 1)
    jaw = np.minimum(np.maximum(wide, high), 0) + np.hypot(np.maximum(wide, 0), np.maximum(high, 0)) - 0.26
    flat = v(0.5, 1, 1)  # the branch that goes up to the ear is a plate
    jaw = join(jaw, rod(m * flat, (-0.15, 2.95, 1.2), (-0.42, 2.95, 4.6), 0.44, 0.36), 0.5)
    jaw = join(jaw, ellipsoid(m, (3.6, 0, 0.5), (0.55, 0.85, 0.6)), 0.5)  # chin
    d = join(d, jaw, 0.18)
    d = join(d, throat(m), 0.15)  # closes the throat, so nobody gets stuck in there

    if not rough:
        return np.minimum(d, ellipsoid(m, (1.75, 0, 2.6), (2.1, 1.85, 2.4)))

    mouth = (m[..., 0] > 0.6) & (m[..., 2] > 0.4) & (m[..., 2] < 4.5) & (m[..., 1] < 2.6)
    d[mouth] = add_teeth(m[mouth], d[mouth])
    d = d + 0.13 * cracks(p)
    return d + 0.035 * noise(p, 0.9, 1) + 0.014 * noise(p, 0.3, 2)


def cracks(p):
    """1 in the middle of a crack, 0 next to it. Seen from the middle of the braincase, so its depth does not matter"""
    flat = lambda q: (lambda k: k / np.maximum(np.linalg.norm(k, axis=-1, keepdims=True), 1e-6) * 3.9)((q - v(-1.0, 0, 7.7)) / v(4.45, 3.7, 3.85))
    q = flat(p)
    near = np.min([rod(q, flat(v(*a)), flat(v(*b)), 0.07, 0.02) for line in CRACKS for a, b in zip(line, line[1:])], axis=0)
    return np.clip(1 - near / 0.07, 0, 1) * (p[..., 2] > 7.9)


def add_teeth(m, d):
    for top, tip in ((3.75, 2.75), (1.15, 2.3)):  # upper and lower jaw, a tooth widens from its root to its tip
        for x, y, w, turn in teeth():
            c, s = np.cos(turn), np.sin(turn)
            root, crown = v(x - 0.22 * c, y - 0.22 * s, top), v(x, y, tip + 0.05 * np.sin(9 * turn))
            axis = crown - root
            t = np.clip(((m - root) @ axis) / (axis @ axis), 0, 1)
            q = m - root - t[..., None] * axis
            along = (q[..., 1] * c - q[..., 0] * s) / (w * (0.80 + 0.26 * t))
            out = (q[..., 0] * c + q[..., 1] * s) / 0.26
            tooth = ((np.abs(along) ** 3 + np.abs(out) ** 3 + np.abs(q[..., 2] / 0.16) ** 3) ** (1 / 3) - 1) * 0.16
            d = join(d, tooth, 0.05)
    return d


def surface(step, rough=True):
    """Naive surface nets: one vertex per cell the surface passes, one quad per grid edge it crosses"""
    axes = [np.arange(l, h + step, step, dtype=np.float32) for l, h in zip(LOW, HIGH)]
    d = np.concatenate([field(np.stack(np.meshgrid(x, axes[1], axes[2], indexing="ij"), -1), rough) for x in axes[0]])
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    nx, ny, nz = (n - 1 for n in d.shape)
    at = lambda c: d[c[0]:c[0] + nx, c[1]:c[1] + ny, c[2]:c[2] + nz]
    total, count = np.zeros((nx, ny, nz, 3), np.float32), np.zeros((nx, ny, nz), np.float32)
    for a in corners:
        for axis in range(3):
            if a[axis]:
                continue
            b = tuple(1 if i == axis else c for i, c in enumerate(a))
            da, db = at(a), at(b)
            hit = (da < 0) != (db < 0)
            t = np.where(hit, da / np.where(hit, da - db, 1), 0)
            point = np.broadcast_to(np.array(a, np.float32), total.shape).copy()
            point[..., axis] += t
            total += point * hit[..., None]
            count += hit
    used = count > 0
    index = np.full(used.shape, -1)
    index[used] = np.arange(used.sum())
    verts = (np.argwhere(used) + total[used] / count[used][:, None]) * step + LOW
    faces = []
    for axis in range(3):
        u, w = (axis + 1) % 3, (axis + 2) % 3
        lo, hi = [slice(1, -1)] * 3, [slice(1, -1)] * 3
        lo[axis], hi[axis] = slice(0, -1), slice(1, None)
        a, b = d[tuple(lo)] < 0, d[tuple(hi)] < 0
        offset = np.array([0 if i == axis else 1 for i in range(3)])
        for sign in (True, False):
            cells = np.argwhere((a != b) & (a == sign)) + offset
            quad = []
            for du, dw in ((1, 1), (0, 1), (0, 0), (1, 0)):
                c = cells.copy()
                c[:, u] -= du
                c[:, w] -= dw
                quad.append(index[c[:, 0], c[:, 1], c[:, 2]])
            faces.append(np.stack(quad if sign else quad[::-1], 1))
    return verts, np.concatenate(faces)


def texture_place(p):
    """Where a point is on the texture: once around, seam at the back"""
    q = np.asarray(p) - MIDDLE
    return np.arctan2(q[..., 1], q[..., 0]) / (2 * np.pi) + 0.5, np.arctan2(q[..., 2], np.hypot(q[..., 0], q[..., 1])) / np.pi + 0.5


def rays(width):
    a = (np.arange(width) + 0.5) / width * 2 * np.pi - np.pi
    e = np.pi / 2 - (np.arange(width // 2) + 0.5) / width * 2 * np.pi
    a, e = np.meshgrid(a, e)
    return np.stack((np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)), -1).astype(np.float32)


def march(ray, reach, steps):  # from the outside in
    for _ in range(steps):
        reach = np.clip(reach - 0.8 * field(MIDDLE + ray * reach[..., None]), 0.3, 9)
    return reach


def in_throat(p):
    """Behind the teeth and between the branches of the jaw, painted plain dark"""
    return throat(v(*p)) < 0.1 and p[2] < 4.4


def paint_strip(ray, far):
    p = (MIDDLE + ray * march(ray, far, 7)[..., None]).astype(np.float32)
    h = 0.05
    n = np.stack([field(p + v(*(h * (i == k) for i in range(3)))) - field(p - v(*(h * (i == k) for i in range(3)))) for k in range(3)], -1)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    open_, weight = 0, 0
    for reach, w in ((0.12, 0.8), (0.3, 1), (0.7, 1.1), (1.4, 1)):
        open_ = open_ + w * np.clip(field(p + n * reach) / reach, 0, 1)
        weight += w
    open_ = np.clip(open_ / weight, 0, 1)[..., None] 
    m = p * v(1, 0, 1) + np.abs(p * v(0, 1, 0))
    mouth = (np.clip((p[..., 0] - 1.2) / 1.4, 0, 1) * np.clip((2.2 - m[..., 1]) / 0.4, 0, 1) * np.clip((3.9 - p[..., 2]) / 0.4, 0, 1) * np.clip((p[..., 2] - 1.3) / 0.4, 0, 1))[..., None]
    open_ = open_ ** (1.7 - 1.0 * mouth)
    z = p[..., 2:]
    blotch = (0.6 * noise(p, 1.6, 3) + 0.4 * noise(p, 0.5, 4))[..., None]
    streak = noise(p * v(1, 1, 0.18), 0.35, 5)[..., None]  # rain runs down
    speck = np.clip(noise(p, 0.16, 6) - 0.5, 0, 1)[..., None]
    bone = v(0.86, 0.79, 0.64) * (1 + 0.10 * blotch + 0.06 * streak)
    bone = bone + (v(0.60, 0.46, 0.28) - bone) * np.clip(0.18 + 0.45 * blotch + 0.2 * streak, 0, 0.55)
    bone = bone * (1 - 0.35 * speck)
    bone = bone + (v(0.88, 0.80, 0.60) - bone) * 0.7 * mouth
    wet = np.clip(1.25 - z / 1.5 + 0.4 * blotch, 0, 1) * (1 - mouth[..., 0:]) * 0.5  # damp and a little green above the sand
    bone = bone + (v(0.30, 0.30, 0.17) - bone) * wet
    bone = bone * (1 - 0.8 * cracks(p)[..., None])
    socket = np.clip(1.4 - ellipsoid(m, SOCKET, (1.75, 1.08, 0.98), pitch=-0.22, yaw=0.12) / 0.12, 0, 1) * np.clip((3.35 - p[..., 0]) / 0.9, 0, 1)
    bone = bone * (1 - 0.93 * socket[..., None])
    color = np.clip(bone * (v(0.10, 0.065, 0.04) + (1 - v(0.10, 0.065, 0.04)) * open_), 0, 1)
    deep = np.exp(-(np.linalg.norm((m - (SOCKET - v(1.7, 0, 0.05))) / v(0.6, 0.5, 0.42), axis=-1) ** 2))[..., None]
    deep = deep * (0.85 + 0.3 * noise(p, 0.22, 7)[..., None])  # embers: red at the edge, yellow in the middle
    glow = np.clip(np.concatenate((0.95 * deep, 0.62 * deep ** 2.2, 0.14 * deep ** 4), -1), 0, 1)
    return color, glow


def paint(width):
    """The base color and the glow, as float pictures (0..1), top row first"""
    height, coarse = width // 2, 4
    far = march(rays(width // coarse), np.full((height // coarse, width // coarse), 9.0, np.float32), 40)
    far = np.max([np.roll(far, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)], axis=0)
    far = np.kron(far, np.ones((coarse, coarse), np.float32)) + 0.05
    with ProcessPoolExecutor(5) as pool:
        strips = list(pool.map(paint_strip, np.array_split(rays(width), 32), np.array_split(far, 32)))
    return np.concatenate([s[0] for s in strips]), np.concatenate([s[1] for s in strips])
