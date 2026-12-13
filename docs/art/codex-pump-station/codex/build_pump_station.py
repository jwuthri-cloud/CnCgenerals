"""Build the neutral pump station in Blender 5.3.1, in tile units, Z up.

Run from Blender with --background --factory-startup --python build_pump_station.py.
No external assets. The GLB is checked before any presentation objects are made.
"""
from array import array
import json
from math import cos, sin, pi, hypot, radians, sqrt
import os
import random
import struct
import tempfile
import traceback

import bpy
from mathutils import Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "pump-station.glb")
PREVIEW = os.path.join(HERE, "preview.png")
ROOT = "PumpStation"
PART = "StationWorks"
SIZE = 1024
TAU = 2.0 * pi
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
TX, TY = -0.421, 0.295
HX, HY = 0.610, 0.130
GRADE = 0.080

# Name, roughness, metallic. The five shaders read the same RGB image.
FINISHES = (
    ("CastConcrete", 0.94, 0.00),
    ("FieldPaint",   0.83, 0.10),
    ("Galvanized",   0.76, 0.54),
    ("DarkIron",     0.89, 0.32),
    ("TeamColor",    0.81, 0.08),
)

# Trim sheet in bottom-left pixel coordinates. Each swatch includes its own
# bleed margin. The large islands have dedicated projections on the model.
#            x    y    w    h    material    base sRGB
SWATCH = {
    "shell": (  0,   0, 1024, 352, 1, (160, 151, 116)),
    "yard":  (  0, 352,  512, 512, 0, (181, 169, 148)),
    "lid":   (512, 352,  288, 288, 1, (132, 130, 101)),
    "stucco":(800, 352,  224, 288, 0, (193, 173, 138)),
    "door":  (512, 640,  160, 224, 1, (108, 112,  87)),
    "roof":  (672, 640,  160, 224, 1, (135, 137, 116)),
    "olive": (832, 640,   96, 224, 1, ( 92, 102,  80)),
    "buff":  (928, 640,   96, 224, 1, (159, 139, 100)),
    "cast":  (  0, 864,  176, 160, 0, (153, 144, 128)),
    "zinc":  (176, 864,  160, 160, 2, (136, 142, 140)),
    "iron":  (336, 864,  112, 160, 3, ( 72,  76,  73)),
    "gap":   (448, 864,   96, 160, 3, ( 40,  42,  40)),
    "oxide": (544, 864,   96, 160, 1, (146,  75,  51)),
    "team":  (640, 864,  224, 160, 4, (191, 191, 186)),
    "lime":  (864, 864,  160, 160, 1, (187, 173, 143)),
}
GUTTER = 7
TRIMS = {"olive", "buff", "cast", "zinc", "iron", "gap", "oxide", "team", "lime"}


def clamp(t):
    return min(1.0, max(0.0, t))


def noise_layer(rng, step):
    """A band of interpolated value noise in atlas space."""
    result = array('f', [0.0]) * (SIZE * SIZE)
    width = SIZE // step + 1
    knots = [[rng.uniform(-1, 1) for _ in range(width)] for _ in range(width)]
    fractions = [i / step for i in range(step)]
    for y in range(SIZE):
        row, offset = divmod(y, step)
        a, b = knots[row], knots[row + 1]
        f = fractions[offset]
        line = [lo + f * (hi - lo) for lo, hi in zip(a, b)]
        dst = y * SIZE
        for i in range(width - 1):
            lo = line[i]
            delta = line[i + 1] - lo
            for mix in fractions:
                result[dst] = lo + delta * mix
                dst += 1
    return result


def runoff(rng, width, height, starts):
    """Tapered oxide washes below welds, screws and edge chips."""
    wash = array('f', [0.0]) * (width * height)
    for level, count, fall in starts:
        for _ in range(count):
            x0 = rng.uniform(GUTTER, width - GUTTER)
            y0 = int(GUTTER + level * (height - 2 * GUTTER))
            length = max(2, int(fall * height * rng.uniform(0.22, 1.0)))
            spread = rng.uniform(1.1, 4.8)
            depth = rng.uniform(0.24, 0.86)
            for dy in range(min(length, y0 + 1)):
                f = 1.0 - dy / length
                radius = spread * (0.5 + 0.5 * f)
                mid = x0 + 0.5 * sin(dy * 0.25)
                start = (y0 - dy) * width
                for x in range(max(0, int(mid) - 5), min(width, int(mid) + 6)):
                    k = max(0.0, 1.0 - abs(x - mid) / radius)
                    wash[start + x] += depth * f * k
    return wash


def yard_shade(u, v, grit):
    # Local dirt buildup against the foundations, expansion cuts and oil
    # under the two service valves. Keep the centre of the walkway pale.
    x, y = 2.2 * (u - 0.5), 2.2 * (v - 0.5)
    tank = hypot(x - TX, y - TY) - 0.617
    house = max(abs(x - HX) - 0.372, abs(y - HY) - 0.537)
    tone = -48 * clamp(1 - min(tank, house) / 0.105)
    joint = min(abs(x - 0.197), abs(y + 0.510), abs(y - 0.555))
    if joint < 0.005:
        tone -= 34
    elif joint < 0.011:
        tone += 8
    stain = min(hypot(x - 0.031, y + 0.692), hypot(x + 0.583, y + 0.618))
    tone -= 38 * clamp(1.0 - stain / 0.155 + 0.24 * grit)
    if abs(x) > 1.07 or abs(y) > 1.07 or abs(x) + abs(y) > 1.73:
        tone += 9
    return tone


def bake_atlas(scene, scratch):
    """Paint directly in UV space and encode just once, with no lighting bake."""
    rng = random.Random(20410307)
    broad, grain, chips = [noise_layer(rng, scale) for scale in (64, 16, 4)]
    rgba = array('f', [1.0]) * (SIZE * SIZE * 4)
    # The float image is scene-linear. Standard view writes the chosen sRGB.
    linear = [c / 3294.6 if c <= 10 else ((c / 255 + 0.055) / 1.055) ** 2.4
              for c in range(256)]
    washes = {
        "shell": [(0.886, 52, 0.43), (0.486, 33, 0.25), (0.065, 24, 0.08)],
        "door": [(0.98, 9, 0.32), (0.36, 5, 0.18)],
        "stucco": [(1.0, 15, 0.36)],
        "roof": [(0.98, 10, 0.24)],
        "team": [(0.40, 8, 0.14)],
        "zinc": [(0.38, 7, 0.17)],
        "olive": [(0.41, 6, 0.19)],
        "buff": [(0.41, 7, 0.18)],
    }
    for name, (px, py, width, height, slot, base) in SWATCH.items():
        streaks = runoff(rng, width, height, washes.get(name, ()))
        dust_color = (221, 220, 213) if name == "team" else (208, 186, 146)
        for j in range(height):
            v = clamp((j + 0.5 - GUTTER) / (height - 2 * GUTTER))
            for i in range(width):
                u = clamp((i + 0.5 - GUTTER) / (width - 2 * GUTTER))
                ix = (py + j) * SIZE + px + i
                a, b, c = broad[ix], grain[ix], chips[ix]
                speck = rng.uniform(-1, 1)
                tone = 9 * a + 6 * b + 5 * c + 4 * speck
                rust = streaks[j * width + i]
                dust = 0.0
                if name in TRIMS:
                    # Upper strip for upward faces, lower strip for verticals.
                    dust = clamp((v - 0.40) * 2.1) * (0.21 + 0.07 * b)
                    if slot == 3:
                        dust *= 0.37
                    if name == "zinc":
                        tone += 8 * c + 6 * speck
                    if name == "team":
                        tone *= 0.48
                        rust *= 0.37
                elif name == "yard":
                    tone = tone * 1.24 + yard_shade(u, v, b)
                    dust = 0.12 + 0.06 * a
                elif name == "shell":
                    # Butt welds on eight plates, with a dirty foot and drip lines.
                    joint = abs((u * 8 + 0.5) % 1 - 0.5)
                    if joint < 0.008:
                        tone -= 26
                    elif joint < 0.018:
                        tone += 10
                    tone -= 32 * clamp(1 - v * 6) + 26 * clamp((v - 0.81) * 15)
                    tone -= 22 * clamp(1 - abs(v - 0.467) * 28)
                    tone += 3 * cos(2 * pi * 53 * u + 0.25 * b)
                elif name == "lid":
                    radius = hypot(u - 0.5, v - 0.5)
                    tone -= 27 * clamp((radius - 0.454) * 25)
                    if min(abs(u - t) for t in (0.24, 0.56, 0.84)) < 0.004:
                        tone -= 22
                    dust = 0.24 + 0.09 * b
                elif name == "roof":
                    dust = 0.26 + 0.09 * b
                    tone -= 23 * clamp(1 - 30 * min(u, v, 1 - u, 1 - v))
                else:
                    tone -= 38 * clamp(1 - 6 * v) + 34 * clamp((v - 0.88) * 9)
                    if name == "stucco":
                        tone += 4 * speck
                if c + 0.50 * speck < -1.16:
                    if slot == 0:
                        tone -= 27
                    elif slot == 1:
                        rust += 0.46
                rust = clamp(rust * (1.0 + 0.25 * c))
                for channel, (paint, sand, oxide) in enumerate(
                        zip(base, dust_color, (111, 67, 41))):
                    color = paint + (sand - paint) * dust
                    color += (oxide - color) * rust + tone
                    rgba[4 * ix + channel] = linear[max(0, min(255, int(color + 0.5)))]

    temp = bpy.data.images.new("Work Surface", width=SIZE, height=SIZE,
                               alpha=False, float_buffer=True)
    temp.pixels.foreach_set(rgba)
    temp.update()
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    settings = scene.render.image_settings
    settings.file_format = 'JPEG'
    settings.color_mode = 'RGB'
    settings.quality = 94
    path = os.path.join(scratch, "StationFinish.jpg")
    temp.save_render(path, scene=scene)
    bpy.data.images.remove(temp)
    image = bpy.data.images.load(path, check_existing=False)
    image.colorspace_settings.name = 'sRGB'
    image.pack()
    return image


def material(name, roughness, metallic, image=None, color=None):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    shader = tree.nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (-310, 0)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    if image is not None:
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.location = (-680, 0)
        tex.image = image
        tree.links.new(tex.outputs["Color"], shader.inputs["Base Color"])
    else:
        shader.inputs["Base Color"].default_value = (*color, 1.0)
    tree.links.new(shader.outputs["BSDF"], out.inputs["Surface"])
    return mat


# Construction helpers. Coordinates are already in root space. Separate loops at
# hard creases keep the smooth normals of pipes and rolled shells off their caps.
vertices = []
faces = []
face_data = []


def vertex(p):
    vertices.append(Vector(p))
    return len(vertices) - 1


def face(indices, skin, uv=None, smooth=False, curved=False):
    points = [vertices[i] for i in indices]
    normal = (points[1] - points[0]).cross(points[-1] - points[0]).normalized()
    if skin == "yard":
        uv = [(p.x / 2.2 + 0.5, p.y / 2.2 + 0.5) for p in points]
    elif skin == "lid":
        uv = [((p.x - TX) / 0.99 + 0.5, (p.y - TY) / 0.99 + 0.5) for p in points]
    elif uv is None:
        # Axis projection for flat stock. On verticals v always points up.
        axis = max(range(3), key=lambda k: abs(normal[k]))
        a, b = ((1, 2), (0, 2), (0, 1))[axis]
        x0, x1 = min(p[a] for p in points), max(p[a] for p in points)
        y0, y1 = min(p[b] for p in points), max(p[b] for p in points)
        uv = [((p[a] - x0) / max(1e-8, x1 - x0),
               (p[b] - y0) / max(1e-8, y1 - y0)) for p in points]
    if skin in TRIMS and not curved:
        base = 0.66 if normal.z > 0.55 else 0.035
        uv = [(u, base + (0.33 if base > 0.5 else 0.36) * v) for u, v in uv]
    px, py, w, h, slot, _ = SWATCH[skin]
    coords = [((px + GUTTER + u * (w - 2 * GUTTER)) / SIZE,
               (py + GUTTER + v * (h - 2 * GUTTER)) / SIZE) for u, v in uv]
    faces.append(tuple(indices))
    face_data.append((slot, smooth, coords))


def block(center, size, skin, cut=0.0, bevel=0.0, top=None):
    """A cast or folded rectangular section with optional cropped corners."""
    x, y, z = center
    w, d, h = (v * 0.5 for v in size)
    if not (0 <= bevel < min(w, d, h) and 0 <= cut < min(w, d)):
        raise ValueError("Invalid block cross section at %r" % (center,))

    def course(level, inset):
        a, b = w - inset, d - inset
        if cut:
            k = cut - (2.0 - sqrt(2.0)) * inset
            outline = [(-a+k, -b), (a-k, -b), (a, -b+k), (a, b-k),
                       (a-k, b), (-a+k, b), (-a, b-k), (-a, -b+k)]
        else:
            outline = [(-a, -b), (a, -b), (a, b), (-a, b)]
        return [vertex((x + u, y + v, z + level)) for u, v in outline]

    rings = [course(-h, bevel)]
    if bevel:
        rings.extend([course(-h + bevel, 0), course(h - bevel, 0)])
    rings.append(course(h, bevel))
    face(rings[0][::-1], skin)
    for lo, hi in zip(rings, rings[1:]):
        for k in range(len(lo)):
            j = (k + 1) % len(lo)
            face((lo[k], lo[j], hi[j], hi[k]), skin)
    face(rings[-1], top or skin)


def basis(axis):
    u = (Z if abs(axis.z) < 0.95 else Y).cross(axis).normalized()
    return u, axis.cross(u)


def tube_uv(start, end, near, far):
    """Use radial height for dust, keeping a strip of grain on level facets."""
    def span(pair):
        a, b = pair
        middle = 0.47 + 0.21 * (a + b)
        half = max(0.036, 0.21 * abs(a - b))
        return middle - half, middle + half

    a, b = span(near)
    c, d = span(far)
    if near[0] + far[0] > near[1] + far[1]:
        a, b, c, d = b, a, d, c
    return [(start, a), (start, b), (end, d), (end, c)]


def lathe(origin, axis, profile, skins, n=16, caps=True, phase=0.0):
    """Profile points are (axial offset, radius), in bottom-to-top order."""
    p, w = Vector(origin), Vector(axis).normalized()
    u, v = basis(w)
    rays = [u * cos(phase + TAU * i / n) + v * sin(phase + TAU * i / n)
            for i in range(n)]
    if isinstance(skins, str):
        skins = [skins] * (len(profile) - 1)
    if len(skins) != len(profile) - 1:
        raise ValueError("One finish required for each lathe course")
    for k, ((a, r), (b, s)) in enumerate(zip(profile, profile[1:])):
        lo = [vertex(p + a * w + r * d) for d in rays]
        hi = [vertex(p + b * w + s * d) for d in rays]
        if k == 0 and caps:
            face(lo[::-1], skins[0])
        for i in range(n):
            j = (i + 1) % n
            uv = [(i / n, 0), ((i+1) / n, 0), ((i+1) / n, 1), (i / n, 1)]
            # Keep a constant dusty crest around horizontal cylinders.
            wrap = abs(w.z) < 0.1 and a != b and skins[k] in TRIMS
            if wrap:
                heights = (rays[i].z, rays[j].z)
                uv = tube_uv(0, 1, heights, heights)
            face((lo[i], lo[j], hi[j], hi[i]), skins[k], uv, a != b, wrap)
        if k == len(profile) - 2 and caps:
            face(hi, skins[-1])


def rod(start, end, r, skin, n=10, caps=True):
    delta = Vector(end) - Vector(start)
    lathe(start, delta, [(0, r), (delta.length, r)], skin, n, caps)


def sweep(frames, r, skin, n, loop=False):
    """Circular tube along a sequence of (position, unit tangent) pairs."""
    u = basis(frames[0][1])[0]
    rings, heights = [], []
    for center, tangent in frames:
        u = (u - tangent * tangent.dot(u)).normalized()
        v = tangent.cross(u)
        rays = [u * cos(TAU * i / n) + v * sin(TAU * i / n) for i in range(n)]
        rings.append([vertex(center + r * ray) for ray in rays])
        heights.append([ray.z for ray in rays])
    steps = len(rings) if loop else len(rings) - 1
    for k in range(steps):
        l = (k + 1) % len(rings)
        for i in range(n):
            j = (i + 1) % n
            corners = ((k, i), (k, j), (l, j), (l, i))
            upright = abs(frames[k][1].z) > 0.99 and abs(frames[l][1].z) > 0.99
            if upright:
                uv = [(i / n, 0), ((i+1) / n, 0), ((i+1) / n, 1), (i / n, 1)]
            else:
                uv = tube_uv(k / steps, (k+1) / steps,
                             (heights[k][i], heights[k][j]), (heights[l][i], heights[l][j]))
            face([rings[row][col] for row, col in corners], skin, uv, True, not upright)


def pipe(points, r, bend, skin, n=12, steps=5):
    """Tangent quarter bends on an orthogonal run. Ends go inside fittings."""
    pts = [Vector(p) for p in points]
    dirs = [(b - a).normalized() for a, b in zip(pts, pts[1:])]
    frames = [(pts[0], dirs[0])]
    for i, p in enumerate(pts[1:-1]):
        a, b = dirs[i], dirs[i+1]
        if abs(a.dot(b)) > 1e-5:
            raise ValueError("Pipe elbow must be square")
        center = p + (b - a) * bend
        for j in range(steps + 1):
            theta = 0.5 * pi * j / steps
            pos = center + bend * (a * sin(theta) - b * cos(theta))
            tangent = a * cos(theta) + b * sin(theta)
            frames.append((pos, tangent))
    frames.append((pts[-1], dirs[-1]))
    sweep(frames, r, skin, n)


def bolts(center, axis, pitch, count, size, height, skin="zinc"):
    center, axis = Vector(center), Vector(axis).normalized()
    u, v = basis(axis)
    for i in range(count):
        theta = TAU * (i + 0.5) / count
        p = center + pitch * (u * cos(theta) + v * sin(theta))
        rod(p - axis * 0.002, p + axis * height, size, skin, 6)


def hardstand():
    # The vertices at (+/-1.10, +/-0.66) clear the 1.35 capture radius.
    block((0, 0, GRADE / 2), (2.2, 2.2, GRADE), "cast",
          cut=0.440, bevel=0.014, top="yard")
    # Slotted trench drain on the tank side of the apron.
    block((-0.812, -0.583, 0.083), (0.204, 0.427, 0.012), "iron")
    block((-0.812, -0.583, 0.090), (0.161, 0.391, 0.008), "gap")
    for i in range(12):
        block((-0.812, -0.759 + 0.032 * i, 0.095), (0.169, 0.012, 0.010), "zinc")


def storage_tank():
    base = (TX, TY, 0)
    lathe(base, Z, [(0.074, 0.617), (0.137, 0.617), (0.158, 0.595)],
          "cast", 32)
    lathe(base, Z, [(0.151, 0.557), (1.126, 0.557)], "shell", 32, phase=pi/2)
    lathe(base, Z, [(0.154, 0.597), (0.186, 0.597), (0.186, 0.569),
                    (0.213, 0.569)], ["iron", "iron", "olive"], 32)
    bolts((TX, TY, 0.186), Z, 0.581, 12, 0.011, 0.013)
    lathe(base, Z, [(0.613, 0.562), (0.626, 0.562)], "buff", 32)
    # Rolled upper belt turns onto the shallow conical roof, so ownership
    # remains visible even in a vertical projection.
    lathe(base, Z, [(0.992, 0.558), (1.004, 0.578), (1.014, 0.587),
                    (1.151, 0.587), (1.170, 0.573), (1.170, 0.492),
                    (1.180, 0.485), (1.214, 0.268)],
          ["iron", "zinc", "team", "team", "team", "zinc", "lid"], 32)

    # Bolted clean-out plate, double hinge and bridge handle.
    mx, my = TX - 0.090, TY - 0.090
    lathe((mx, my, 0), Z, [(1.196, 0.154), (1.241, 0.154), (1.241, 0.182),
                            (1.262, 0.182), (1.269, 0.178), (1.280, 0.178),
                            (1.291, 0.146)],
          ["olive", "iron", "zinc", "gap", "buff", "buff"], 24)
    bolts((mx, my, 1.286), Z, 0.131, 8, 0.012, 0.016, "iron")
    for dx in (-0.050, 0.050):
        block((mx + dx, my, 1.306), (0.018, 0.033, 0.038), "iron")
        block((mx + dx, my + 0.156, 1.272), (0.040, 0.051, 0.049), "zinc")
    block((mx, my, 1.326), (0.119, 0.033, 0.015), "zinc")

    # Passive breather with a rain hood. The flat top is the height datum.
    bx, by = TX + 0.177, TY + 0.173
    lathe((bx, by, 0), Z, [(1.194, 0.096), (1.234, 0.096), (1.234, 0.052),
                            (1.311, 0.052), (1.320, 0.077), (1.353, 0.077),
                            (1.353, 0.109), (1.371, 0.109), (1.400, 0.049)],
          ["iron", "zinc", "zinc", "zinc", "gap", "iron", "zinc", "zinc"], 16)

    # A fixed ladder follows a radial normal on the clear side of the shell.
    outward, across = Vector((-0.8, -0.6, 0)), Vector((0.6, -0.8, 0))

    def ladder(r, offset, z):
        return Vector((TX, TY, z)) + outward * r + across * offset

    for t in (-0.097, 0.097):
        pipe([ladder(0.52, t, 0.246), ladder(0.623, t, 0.246),
              ladder(0.623, t, 1.253), ladder(0.433, t, 1.253),
              ladder(0.433, t, 1.169)], 0.014, 0.035, "zinc", 8, 3)
        for z in (0.562, 0.946):
            rod(ladder(0.53, t, z), ladder(0.623, t, z), 0.014, "iron", 8, False)
    for i in range(8):
        z = 0.310 + 0.123 * i
        rod(ladder(0.623, -0.097, z), ladder(0.623, 0.097, z),
            0.011, "zinc", 8, False)


def pump_house():
    # Wall faces at x = 0.256 / 0.964 and y = -0.390 / 0.650.
    block((HX, HY, 0.108), (0.748, 1.078, 0.064), "cast", bevel=0.010)
    block((HX, HY, 0.610), (0.708, 1.040, 0.954), "stucco")
    block((HX, HY, 1.086), (0.749, 1.090, 0.046), "iron")
    block((HX, HY, 1.147), (0.808, 1.170, 0.096), "team", bevel=0.009)
    # Expose 0.077 tile of fascia around the standing-seam roof.
    block((HX, HY, 1.199), (0.654, 1.016, 0.026), "iron", bevel=0.005, top="roof")
    for i in range(5):
        block((HX + 0.123 * (i - 2), HY, 1.219), (0.012, 1.000, 0.017), "olive")
    # A low, broad extract cowl carried by a deep shadowed throat.
    block((HX, 0.395, 1.243), (0.409, 0.307, 0.069), "olive", bevel=0.011)
    block((HX, 0.395, 1.306), (0.360, 0.257, 0.066), "gap")
    block((HX, 0.395, 1.345), (0.436, 0.333, 0.046), "lime", bevel=0.013)
    for dx in (-0.171, 0.171):
        for dy in (-0.119, 0.119):
            block((HX + dx, 0.395 + dy, 1.302), (0.024, 0.024, 0.058), "zinc")

    # Front service entry, its threshold, and two lapped jambs.
    x = 0.732
    block((x, -0.525, 0.092), (0.459, 0.293, 0.034), "cast", bevel=0.006)
    block((x, -0.457, 0.122), (0.437, 0.154, 0.034), "cast", bevel=0.006)
    block((x, -0.398, 0.602), (0.394, 0.041, 0.946), "gap")
    block((x, -0.424, 0.595), (0.342, 0.032, 0.910), "door")
    for dx in (-0.191, 0.191):
        block((x + dx, -0.429, 0.600), (0.027, 0.050, 0.950), "buff")
    block((x, -0.437, 1.066), (0.423, 0.066, 0.033), "lime")
    block((x, -0.444, 0.196), (0.327, 0.011, 0.072), "zinc")
    block((x, -0.443, 0.777), (0.245, 0.015, 0.185), "gap")
    for i in range(5):
        block((x, -0.454, 0.704 + 0.035 * i), (0.228, 0.024, 0.018), "olive")
    for z in (0.266, 0.589, 0.962):
        rod((x + 0.173, -0.449, z - 0.031), (x + 0.173, -0.449, z + 0.031),
            0.010, "iron", 8)
    block((x - 0.127, -0.452, 0.565), (0.034, 0.025, 0.074), "iron")
    block((x - 0.105, -0.472, 0.578), (0.078, 0.020, 0.018), "zinc")

    # Paired intake louvres on the long wall, facing the side camera.
    for y in (0.006, 0.351):
        block((0.971, y, 0.663), (0.044, 0.318, 0.498), "buff")
        block((0.996, y, 0.663), (0.018, 0.285, 0.454), "gap")
        for i in range(9):
            block((1.014, y, 0.463 + 0.050 * i), (0.046, 0.283, 0.026), "olive")
        block((1.005, y, 0.914), (0.090, 0.339, 0.032), "lime")
    block((0.993, -0.271, 0.706), (0.090, 0.146, 0.224), "zinc", bevel=0.008)
    block((1.039, -0.271, 0.711), (0.019, 0.130, 0.195), "olive")
    pipe([(0.998, -0.27, 0.640), (0.998, -0.27, 0.301),
          (0.998, 0.541, 0.301), (0.998, 0.541, 0.517),
          (0.940, 0.541, 0.517)], 0.013, 0.044, "zinc", 8, 3)
    for y in (-0.104, 0.367):
        block((0.982, y, 0.301), (0.060, 0.031, 0.050), "iron")

    # A second, smaller outlet at the back keeps the reverse view finished.
    block((HX, 0.662, 0.767), (0.466, 0.044, 0.306), "gap")
    for i in range(6):
        block((HX, 0.693, 0.646 + 0.048 * i), (0.460, 0.038, 0.027), "olive")
    block((HX, 0.683, 0.930), (0.520, 0.097, 0.034), "buff")


def union(center, axis, r, finish):
    """Two plate flanges, a dark gasket and six hexagonal fasteners."""
    p = Vector(center)
    lathe(p, axis, [(-0.94*r, 1.21*r), (-0.34*r, 1.21*r),
                    (-0.34*r, 1.68*r), (-0.06*r, 1.68*r),
                    (0.06*r, 1.61*r), (0.34*r, 1.68*r),
                    (0.34*r, 1.21*r), (0.94*r, 1.21*r)],
          [finish, finish, finish, "gap", "zinc", "zinc", finish], 16)
    bolts(p + axis * (0.34 * r), axis, 1.43 * r, 6, 0.158 * r, 0.20 * r, "iron")


def saddle(center, along_x, r):
    x, y, z = center
    axis = X if along_x else Y
    p = Vector(center)
    height = z - r - 0.016 - GRADE
    block((x, y, GRADE + height/2),
          (0.089, 0.191, height) if along_x else (0.191, 0.089, height),
          "cast", bevel=0.008)
    block((x, y, z - r), (0.078, 0.179, 0.048) if along_x else (0.179, 0.078, 0.048),
          "iron")
    rod(p - axis * 0.025, p + axis * 0.025, r + 0.009, "zinc", 12)


def gate_valve(center, axis, scale, paint):
    p = Vector(center)

    def casting(direction, shape, finishes):
        lathe(p, direction, [(d * scale, r * scale) for d, r in shape], finishes, 12)

    casting(axis, [(-0.135, 0.081), (-0.109, 0.081), (-0.107, 0.070),
                   (-0.061, 0.089), (-0.027, 0.100), (0.027, 0.100),
                   (0.061, 0.089), (0.107, 0.070), (0.109, 0.081), (0.135, 0.081)],
            ["zinc", "iron", paint, paint, paint, paint, paint, "iron", "zinc"])
    casting(Z, [(0.041, 0.074), (0.108, 0.074), (0.108, 0.092),
                (0.130, 0.092), (0.143, 0.087), (0.179, 0.054),
                (0.190, 0.054), (0.190, 0.031), (0.221, 0.031)],
            [paint, paint, "iron", "zinc", paint, paint, "iron", "buff"])
    rod(p + Z * (0.212 * scale), p + Z * (0.323 * scale), 0.018 * scale, "zinc", 10)
    wheel = p + Z * (0.289 * scale)
    frames = []
    for i in range(24):
        t = TAU * i / 24
        radial = Vector((cos(t), sin(t), 0))
        frames.append((wheel + radial * (0.119 * scale), Z.cross(radial)))
    sweep(frames, 0.015 * scale, "oxide", 6, loop=True)
    for i in range(4):
        t = TAU * i / 4 + 0.33
        end = wheel + Vector((cos(t), sin(t), 0)) * (0.119 * scale)
        rod(wheel - Z * (0.012 * scale), end, 0.011 * scale, "oxide", 8, False)
    rod(wheel - Z * (0.031 * scale), wheel + Z * (0.015 * scale),
        0.036 * scale, "oxide", 10)
    rod(wheel + Z * (0.014 * scale), wheel + Z * (0.038 * scale),
        0.026 * scale, "iron", 6)


def manifolds():
    # House suction line and the smaller buried distribution branch.
    a, b = 0.358, 0.318
    pipe([(-0.280, -0.175, a), (-0.280, -0.692, a),
          (0.367, -0.692, a), (0.367, -0.364, a)], 0.065, 0.129, "olive", 16)
    pipe([(-0.583, -0.164, b), (-0.583, -0.935, b),
          (0.249, -0.935, b), (0.249, -0.935, 0.094)], 0.053, 0.122, "buff", 14)
    for x, z, r, finish in ((-0.280, a, 0.065, "olive"), (-0.583, b, 0.053, "buff")):
        rod((x, -0.174, z), (x, -0.325, z), r * 1.34, "iron", 16)
        union((x, -0.370, z), -Y, r, finish)
    rod((0.367, -0.369, a), (0.367, -0.422, a), 0.094, "iron", 16)
    union((0.367, -0.478, a), -Y, 0.065, "olive")
    gate_valve((0.031, -0.692, a), X, 1.0, "olive")
    gate_valve((-0.583, -0.618, b), -Y, 0.85, "buff")

    saddle((-0.280, -0.502, a), False, 0.065)
    saddle((0.197, -0.692, a), True, 0.065)
    saddle((-0.373, -0.935, b), True, 0.053)
    saddle((0.043, -0.935, b), True, 0.053)
    lathe((0.249, -0.935, 0), Z, [(0.075, 0.123), (0.115, 0.123),
                                  (0.127, 0.113), (0.127, 0.075), (0.161, 0.075)],
          ["cast", "cast", "iron", "zinc"], 16)
    bolts((0.249, -0.935, 0.127), Z, 0.095, 6, 0.011, 0.014, "iron")


def build(scene, atlas):
    hardstand()
    storage_tank()
    pump_house()
    manifolds()
    if max(hypot(p.x, p.y) for p in vertices) >= 1.35:
        raise ValueError("Station intrudes into the capture ring")
    root = bpy.data.objects.new(ROOT, None)
    root.empty_display_type = 'PLAIN_AXES'
    scene.collection.objects.link(root)
    mesh = bpy.data.meshes.new(PART)
    mesh.from_pydata(vertices, [], faces)
    for name, rough, metal in FINISHES:
        mesh.materials.append(material(name, rough, metal, image=atlas))

    uv_values = array('f')
    for poly, (slot, smooth, uv) in zip(mesh.polygons, face_data):
        poly.material_index = slot
        poly.use_smooth = smooth
        for pair in uv:
            uv_values.extend(pair)
    layer = mesh.uv_layers.new(name="StationUV", do_init=False)
    layer.uv.foreach_set("vector", uv_values)
    if mesh.validate(verbose=True):
        raise ValueError("Invalid geometry required a mesh repair")
    mesh.update()
    obj = bpy.data.objects.new(PART, mesh)
    scene.collection.objects.link(obj)
    obj.parent = root
    bpy.context.view_layer.update()
    return sum(len(f) - 2 for f in faces)


def require(ok, detail):
    if not ok:
        raise ValueError("GLB check failed: " + detail)


def jpeg_size(data):
    """Read width and height from a baseline or progressive JPEG frame."""
    require(data[:2] == b"\xff\xd8", "missing JPEG signature")
    i = 2
    while i + 4 < len(data):
        require(data[i] == 255, "bad JPEG marker")
        while i < len(data) and data[i] == 255:
            i += 1
        marker = data[i]
        i += 1
        if marker in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack_from(">HH", data, i + 3)
            return w, h
        if marker in (0xDA, 0xD9):
            break
        length = struct.unpack_from(">H", data, i)[0]
        require(length >= 2, "bad JPEG segment")
        i += length
    raise ValueError("GLB check failed: no JPEG frame")


def check_export(expected):
    """Inspect the exported asset, independently of the Blender scene."""
    with open(GLB, "rb") as stream:
        blob = stream.read()
    magic, version, total = struct.unpack_from("<4sII", blob)
    require(magic == b"glTF" and version == 2 and total == len(blob), "GLB header")
    require(total < 3_000_000, "file must be smaller than 3 MB")
    n, kind = struct.unpack_from("<I4s", blob, 12)
    require(kind == b"JSON" and n % 4 == 0, "first chunk is not padded JSON")
    doc = json.loads(blob[20:20+n].decode("utf-8"))
    length, kind = struct.unpack_from("<I4s", blob, 20 + n)
    binary = blob[28+n:]
    require(kind == b"BIN\0" and length == len(binary), "binary chunk")
    require(len(doc["buffers"]) == 1 and "uri" not in doc["buffers"][0], "external buffer")
    require(not doc.get("animations") and not doc.get("cameras") and not doc.get("skins"),
            "animation, camera or skin")
    require("KHR_lights_punctual" not in doc.get("extensionsUsed", []), "light")

    nodes = doc["nodes"]
    names = [node.get("name") for node in nodes]
    require(len(names) == 2 and set(names) == {ROOT, PART}, "nodes %r" % names)
    root, child = names.index(ROOT), names.index(PART)
    require(len(doc["scenes"]) == 1 and doc["scenes"][0]["nodes"] == [root], "scene root")
    require("mesh" not in nodes[root] and nodes[root].get("children") == [child],
            "expected an empty parent")
    require(nodes[child].get("mesh") == 0 and len(doc["meshes"]) == 1, "mesh child")
    # Identity transforms make POSITION min/max values world-space bounds and
    # put the parent pivot precisely at the glTF origin.
    identity = {"translation": [0, 0, 0], "scale": [1, 1, 1], "rotation": [0, 0, 0, 1],
                "matrix": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]}
    for node in nodes:
        for key, neutral in identity.items():
            values = node.get(key, neutral)
            require(len(values) == len(neutral) and
                    all(abs(a - b) < 1e-6 for a, b in zip(values, neutral)),
                    "unexpected " + key + " on " + node["name"])

    materials = doc["materials"]
    actual = [m.get("name") for m in materials]
    require(len(materials) == 5 and set(actual) == {f[0] for f in FINISHES},
            "materials %r" % actual)
    for mat in materials:
        pbr = mat["pbrMetallicRoughness"]
        require(0.70 <= pbr.get("roughnessFactor", 1) <= 0.95, "roughness " + mat["name"])
        require(not any(mat.get("emissiveFactor", ())) and "emissiveTexture" not in mat,
                "emission")
        texture = doc["textures"][pbr["baseColorTexture"]["index"]]
        require(texture.get("source") == 0, "base color does not use the atlas")
    require(len(doc["images"]) == 1, "expected a single image")
    image = doc["images"][0]
    require("uri" not in image and "bufferView" in image and image["mimeType"] == "image/jpeg",
            "expected an embedded JPEG")
    view = doc["bufferViews"][image["bufferView"]]
    start = view.get("byteOffset", 0)
    end = start + view["byteLength"]
    require(view["buffer"] == 0 and 0 <= start < end <= len(binary), "image buffer range")
    require(jpeg_size(binary[start:end]) == (SIZE, SIZE), "atlas resolution")

    triangles = 0
    lo, hi = [float("inf")] * 3, [-float("inf")] * 3
    used = set()
    for prim in doc["meshes"][0]["primitives"]:
        require(prim.get("mode", 4) == 4, "non-triangle primitive")
        used.add(prim["material"])
        attrs = prim["attributes"]
        require("TEXCOORD_0" in attrs and "NORMAL" in attrs, "UVs or normals missing")
        pos = doc["accessors"][attrs["POSITION"]]
        count = doc["accessors"][prim["indices"]]["count"] if "indices" in prim else pos["count"]
        require(count > 0 and count % 3 == 0, "incomplete triangles")
        triangles += count // 3
        for k in range(3):
            lo[k] = min(lo[k], pos["min"][k])
            hi[k] = max(hi[k], pos["max"][k])
    require(used == set(range(5)), "unused or missing material")
    require(4000 <= triangles <= 12000 and triangles == expected,
            "%d triangles, source had %d" % (triangles, expected))
    dims = [high - low for low, high in zip(lo, hi)]
    require(all(abs(a - b) <= 0.05 for a, b in zip(dims, (2.2, 1.4, 2.2))),
            "glTF dimensions %r" % dims)
    require(abs(lo[1]) < 1e-5 and all(abs(lo[k] + hi[k]) < 1e-5 for k in (0, 2)),
            "pivot is not at ground centre")
    print("Validated", GLB, total, "bytes,", triangles, "triangles, Y-up bounds", lo, hi)
    print("Nodes", names, "materials", actual)


def export_station(expected):
    status = bpy.ops.export_scene.gltf(
        filepath=GLB, export_format='GLB', export_keep_originals=False,
        export_yup=True, export_texcoords=True, export_normals=True,
        export_materials='EXPORT', export_image_format='JPEG',
        export_cameras=False, export_lights=False, export_animations=False,
    )
    require('FINISHED' in status, "export was cancelled")
    check_export(expected)


# Preview-only objects and files are created after the export has passed.
def preview_mesh(scene, name, points, polygons, mat):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], polygons)
    mesh.materials.append(mat)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    return obj


def preview_set(scene):
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'None'
    world = bpy.data.worlds.new("Hazy sky")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    sky = tree.nodes.new("ShaderNodeBackground")
    output = tree.nodes.new("ShaderNodeOutputWorld")
    sky.inputs["Color"].default_value = (0.68, 0.75, 0.80, 1)
    sky.inputs["Strength"].default_value = 0.85
    tree.links.new(sky.outputs[0], output.inputs["Surface"])

    sand = material("Preview sand", 0.95, 0, color=(0.54, 0.40, 0.25))
    tree = sand.node_tree
    bsdf = next(node for node in tree.nodes if node.type == 'BSDF_PRINCIPLED')
    texcoord = tree.nodes.new("ShaderNodeTexCoord")
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 5.5
    noise.inputs["Detail"].default_value = 6
    noise.inputs["Roughness"].default_value = 0.72
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    dark, light = ramp.color_ramp.elements
    dark.position, dark.color = 0.22, (0.39, 0.274, 0.162, 1)
    light.position, light.color = 0.78, (0.67, 0.528, 0.354, 1)
    tree.links.new(texcoord.outputs["Object"], noise.inputs["Vector"])
    tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    preview_mesh(scene, "Sand", [(-80, -80, -0.001), (80, -80, -0.001),
                                (80, 80, -0.001), (-80, 80, -0.001)],
                 [(0, 1, 2, 3)], sand)
    marker = material("Preview scale", 0.89, 0, color=(0.155, 0.171, 0.128))
    ref = preview_mesh(scene, "Infantry scale",
                       [(x, y, z) for z in (0, 0.9) for x, y in
                        ((-0.15, -0.15), (0.15, -0.15), (0.15, 0.15), (-0.15, 0.15))],
                       [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
                        (2, 3, 7, 6), (3, 0, 4, 7)], marker)

    def light_object(name, kind, position, power, color):
        data = bpy.data.lights.new(name, kind)
        data.energy, data.color = power, color
        obj = bpy.data.objects.new(name, data)
        obj.location = position
        obj.rotation_euler = (-Vector(position)).to_track_quat('-Z', 'Y').to_euler()
        scene.collection.objects.link(obj)
        return data

    sun = light_object("Noon", 'SUN', (3.1, -4.2, 10.0), 3.4, (1.0, 0.877, 0.715))
    sun.angle = radians(2.1)
    fill = light_object("Sky fill", 'AREA', (-3.2, -3.6, 4.1), 240, (0.78, 0.86, 1))
    fill.size = 5.0
    bounce = light_object("Sand bounce", 'AREA', (3.0, 2.4, 2.2), 95, (1, 0.91, 0.78))
    bounce.size = 4.0
    camera = bpy.data.objects.new("Review camera", bpy.data.cameras.new("Review camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    return camera, ref


def render_preview(scene, scratch):
    cam, ref = preview_set(scene)
    pixels = array('f', [0]) * (1024 * 512 * 4)
    panel = array('f', [0]) * (512 * 512 * 4)

    def shot(index, target, direction):
        cam.location = Vector(target) + 8.0 * direction
        cam.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
        path = os.path.join(scratch, "view%d.png" % index)
        scene.render.filepath = path
        if 'FINISHED' not in bpy.ops.render.render(write_still=True):
            raise RuntimeError("Eevee render was cancelled")
        image = bpy.data.images.load(path, check_existing=False)
        image.pixels.foreach_get(panel)
        bpy.data.images.remove(image)
        for row in range(512):
            src = row * 512 * 4
            dst = (row * 1024 + index * 512) * 4
            pixels[dst:dst + 2048] = panel[src:src + 2048]

    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 3.30
    ref.location = (1.390, -0.452, 0)
    pitch, yaw = radians(50), radians(-27)
    shot(0, (0.163, -0.083, 0.440),
         Vector((cos(pitch) * sin(yaw), -cos(pitch) * cos(yaw), sin(pitch))))

    # A level long-lens side view shows the ground line and the scale box.
    cam.data.type = 'PERSP'
    cam.data.lens = 86
    cam.data.sensor_width = 36
    ref.location = (0, -1.442, 0)
    shot(1, (0, -0.230, 0.665), X)

    # The panels already have the display transform. Copy their byte-image
    # channels together and save without applying a second render transform.
    sheet = bpy.data.images.new("Pump review", width=1024, height=512, alpha=False)
    sheet.pixels.foreach_set(pixels)
    sheet.update()
    sheet.filepath_raw = PREVIEW
    sheet.file_format = 'PNG'
    sheet.save()
    print("Saved preview", PREVIEW)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    with tempfile.TemporaryDirectory(prefix=".pump-", dir=HERE) as scratch:
        atlas = bake_atlas(scene, scratch)
        expected = build(scene, atlas)
        export_station(expected)
        try:
            render_preview(scene, scratch)
        except Exception:
            print("Preview failed. The validated GLB is still at", GLB)
            traceback.print_exc()


if __name__ == "__main__":
    main()
