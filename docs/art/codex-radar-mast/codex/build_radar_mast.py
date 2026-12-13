"""Build the neutral Radar Mast point in Blender 5.3.1, in tile units.

The export contains just the fixed mesh and the turning head under RadarMast.
All preview staging happens after the on-disk GLB has passed inspection.
"""

from array import array
import json
import math
import os
import random
import struct
import tempfile
import traceback

import bpy
from mathutils import Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "radar-mast.glb")
PREVIEW = os.path.join(HERE, "preview.png")
MX, MY = -0.040, 0.190
PIVOT = 2.415
PAD = 0.080
LEG = 0.322
AX, AY = 0.769, 0.727
CAB_X, CAB_Y = 0.035, -0.520
SIGNS = (-1, 1)
CORNERS = ((-1, -1), (1, -1), (1, 1), (-1, 1))
Z = Vector((0, 0, 1))
Y = Vector((0, 1, 0))

# The same colour sheet serves five different surface finishes. Each entry
# gives the material name, metallic fraction and roughness.
FINISHES = (
    ("PadConcrete", 0.00, 0.94),
    ("Galvanized", 0.55, 0.74),
    ("FieldPaint", 0.12, 0.84),
    ("DarkIron", 0.37, 0.79),
    ("TeamColor", 0.04, 0.83),
)

# Patch origin (lower left), side in pixels and base colour in sRGB.
PATCHES = {
    "slab":       (  0,   0, 512, (183, 174, 155)),
    "zinc":       (512,   0, 256, (146, 148, 142)),
    "iron":       (768,   0, 256, ( 67,  68,  62)),
    "buff":       (512, 256, 256, (169, 150, 115)),
    "olive":      (768, 256, 256, (110, 110,  80)),
    "cement":     (  0, 512, 256, (151, 145, 131)),
    "team":       (256, 512, 256, (201, 200, 192)),
    "team_dust":  (512, 512, 256, (214, 212, 201)),
    "screen":     (768, 512, 256, ( 76,  78,  62)),
    "zinc_dust":  (  0, 768, 256, (170, 167, 151)),
    "buff_dust":  (256, 768, 256, (189, 169, 135)),
    "olive_dust": (512, 768, 256, (141, 136, 105)),
    "iron_dust":  (768, 768, 256, ( 93,  90,  76)),
}
SLOTS = {"slab": 0, "cement": 0, "zinc": 1, "buff": 2, "olive": 2,
         "iron": 3, "screen": 3, "team": 4}
GUTTER = 5


def saturate(x):
    return max(0.0, min(1.0, x))


def mottling(size, rng):
    """Bake variation at several scales into a square of signed values."""
    field = [0.0] * (size * size)
    for step, weight in ((64, 0.50), (21, 0.32), (7, 0.25), (3, 0.19)):
        side = size // step + 2
        grid = [[rng.uniform(-1, 1) for _ in range(side)] for _ in range(side)]
        samples = [(i // step, (i % step) / step) for i in range(size)]
        for row, (j, t) in enumerate(samples):
            line = [weight * (a + (b - a) * t)
                    for a, b in zip(grid[j], grid[j + 1])]
            offset = row * size
            for col, (i, s) in enumerate(samples):
                field[offset + col] += line[i] + (line[i + 1] - line[i]) * s
    return field


def slab_marks():
    # Project the actual footprints into the pad UVs. The dark falloff is
    # tight to the feet, with broader ochre leaching below the steel.
    marks = [(CAB_X, CAB_Y, 0.416, 0.297, 0.0)]
    for sx, sy in CORNERS:
        marks.append((MX + sx * LEG, MY + sy * LEG, 0.087, 0.087, 0.45))
        marks.append((sx * AX, sy * AY, 0.054, 0.050, 0.75))
    marks.append((0.635, 0.210, 0.131, 0.186, 0.24))
    return marks


def ground_wear(x, y, noise, marks):
    shade, stain = 0.0, 0.0
    d = min(0.884 - max(abs(x), abs(y)), (1.618 - abs(x) - abs(y)) * 0.707)
    shade += 10 * saturate(1 - d / 0.030) - 8 * saturate(1 - d / 0.090)
    # Saw cuts, chipped lips and slightly different pours.
    joint = min(abs(x + 0.126), abs(y - 0.013)) + 0.002 * noise
    if joint < 0.004:
        shade -= 54
    elif joint < 0.009:
        shade += 13
    shade += (3 if x < -0.126 else -2) + (2 if y > 0.013 else -2)
    for cx, cy, w, h, strength in marks:
        dx = abs(x - cx) - w
        dy = abs(y - cy) - h
        if dx > 0.10 or dy > 0.10:
            continue
        gap = max(0.0, dx, dy) + 0.012 * noise
        shade -= 42 * saturate(1 - gap / 0.051) ** 2
        stain += strength * saturate(1 - gap / 0.090) * (0.56 + noise)
    return shade, saturate(stain)


def bake_sheet(scene, folder):
    """Paint a single 1024 px sheet and encode it once with Blender's JPEG writer."""
    rng = random.Random(2041)
    pixels = array("f", [1.0]) * (1024 * 1024 * 4)
    linear = [((v / 255 + 0.055) / 1.055) ** 2.4 if v > 10 else v / 3294.6
              for v in range(256)]
    marks = slab_marks()
    for key, (left, bottom, size, color) in PATCHES.items():
        cloud = mottling(size, rng)
        top = key.endswith("_dust")
        concrete = key in ("slab", "cement")
        # A few broad bleeds with finer streaks coming down from the same edge.
        runs = [[] for _ in range(size)]
        for _ in range(15):
            center = rng.randrange(5, size - 5)
            radius = rng.randint(2, 10)
            reach = rng.uniform(0.08, 0.70)
            for k in range(-radius, radius + 1):
                if 0 <= center + k < size:
                    runs[center + k].append((1 - abs(k) / radius, reach))
        uv = [(i + 0.5 - GUTTER) / (size - 2 * GUTTER) for i in range(size)]
        for j, v in enumerate(uv):
            for i, u in enumerate(uv):
                noise = cloud[j * size + i]
                grain = rng.random() - 0.5
                shade = noise * (23 if concrete else 16) + grain * (27 if concrete else 14)
                rust = 0.0
                if key == "slab":
                    extra, rust = ground_wear((u - 0.5) * 1.768, (v - 0.5) * 1.768,
                                              noise, marks)
                    shade += extra
                elif key == "screen":
                    # Staggered perforations behind the raised horizontal blades.
                    a, b = (i + 4 * ((j // 8) % 2)) % 8 - 3.5, j % 8 - 3.5
                    if a * a + b * b < 7:
                        shade -= 39
                    elif a * a + b * b < 13 and b < 0:
                        shade += 14
                elif top:
                    shade += 10 * noise + 8 * saturate(1 - min(u, v, 1-u, 1-v) * 26)
                else:
                    shade -= 29 * saturate(1 - v * 6 + 0.45 * noise) ** 2
                    shade -= 13 * saturate(1 - (1 - v) * 12)
                    for amount, reach in runs[i]:
                        rust += amount * saturate(1 - (1 - v) / reach + 0.20 * noise)
                    rust *= 0.34 if key == "team" else 0.64
                    if key == "zinc":
                        shade += 6 if noise + 0.20 * grain > 0.04 else -5
                if grain > 0.487:
                    shade += 24
                if grain < -0.483:
                    shade -= 31
                idx = 4 * ((bottom + j) * 1024 + left + i)
                for channel, delta in enumerate((29, 69, 91)):
                    value = int(color[channel] + shade - delta * rust + 0.5)
                    pixels[idx + channel] = linear[max(0, min(255, value))]

    raw = bpy.data.images.new("Sheet in linear RGB", width=1024, height=1024,
                              alpha=False, float_buffer=True)
    raw.pixels.foreach_set(pixels)
    raw.update()
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.quality = 94
    path = os.path.join(folder, "Mast.jpg")
    raw.save_render(filepath=path, scene=scene)
    bpy.data.images.remove(raw)
    sheet = bpy.data.images.load(path, check_existing=False)
    sheet.pack()
    return sheet


def make_materials(sheet):
    materials = []
    for name, metallic, roughness in FINISHES:
        mat = bpy.data.materials.new(name)
        if mat.node_tree is None:
            mat.use_nodes = True
        nodes = mat.node_tree.nodes
        shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
        shader.inputs["Metallic"].default_value = metallic
        shader.inputs["Roughness"].default_value = roughness
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = sheet
        tex.location = (-430, 280)
        mat.node_tree.links.new(tex.outputs["Color"], shader.inputs["Base Color"])
        materials.append(mat)
    return materials


def rectangle(x, y, z, w, d, cut=0.0):
    """Counterclockwise from above, with optional 45-degree corner cuts."""
    a, b = w / 2, d / 2
    if not cut:
        return [(x + sx * a, y + sy * b, z) for sx, sy in CORNERS]
    if not 0 < cut < min(a, b):
        raise ValueError("Invalid corner cut")
    return [(x + u, y + v, z) for u, v in (
        (-a+cut, -b), (a-cut, -b), (a, -b+cut), (a, b-cut),
        (a-cut, b), (-a+cut, b), (-a, b-cut), (-a, -b+cut))]


class Part:
    """Closed solids batched into one mesh. UVs are per corner, in face order."""

    def __init__(self, name):
        self.name = name
        self.verts = []
        self.faces = []
        self.slots = []
        self.uvs = array("f")
        self.rng = random.Random(107)

    def face(self, indices, finish):
        points = [self.verts[i] for i in indices]
        a, b, c = points[:3]
        normal = (b - a).cross(c - a)
        if normal.length_squared < 1.0e-18:
            raise ValueError("Degenerate face in " + self.name)
        normal.normalize()
        self.faces.append(indices)
        self.slots.append(SLOTS[finish])
        patch = finish
        if normal.z > 0.55 and finish + "_dust" in PATCHES:
            patch += "_dust"
        if finish == "cement" and normal.z > 0.55:
            patch = "slab"
        if abs(normal.z) > 0.74:
            coords = [(p.x, p.y) for p in points]
        else:
            horiz = Z.cross(normal).normalized()
            coords = [(p.dot(horiz), p.z) for p in points]
        us, vs = zip(*coords)
        u0, v0 = min(us), min(vs)
        du, dv = max(us) - u0, max(vs) - v0
        left, bottom, size, _ = PATCHES[patch]
        span = size - 2 * GUTTER
        # Give small hardware a crop so a single bolt never gets a whole wall's wear.
        if finish in ("slab", "screen"):
            su, sv = 1.0, 1.0
        else:
            su, sv = min(1, du / 0.44), min(1, dv / 0.48)
            su, sv = max(0.032, su), max(0.032, sv)
        start_u = self.rng.random() * (1 - su)
        start_v = self.rng.random() * (1 - sv)
        if patch == "slab" and finish == "cement":
            # Dusty concrete between the joints, clear of the foundation stains.
            start_u, start_v = 0.045, 0.205
            su, sv = min(su, 0.165), min(sv, 0.155)
        if finish == "team" and normal.z < 0.4 and du > 0.3:
            start_v, sv = 0, 1
        for u, v in coords:
            s = start_u + su * (u - u0) / du
            t = start_v + sv * (v - v0) / dv
            self.uvs.extend(((left + GUTTER + s * span) / 1024,
                             (bottom + GUTTER + t * span) / 1024))

    def loft(self, rings, finish, top=None, bottom=None):
        # Each section winds counterclockwise when looking back at its predecessor.
        start = len(self.verts)
        n = len(rings[0])
        for ring in rings:
            if len(ring) != n:
                raise ValueError("Mismatched loft sections")
            self.verts.extend(Vector(p) for p in ring)
        self.face(tuple(range(start+n-1, start-1, -1)), bottom or finish)
        for k in range(len(rings) - 1):
            level = start + n * k
            for i in range(n):
                a, b = level + i, level + (i+1) % n
                self.face((a, b, b+n, a+n), finish)
        end = start + n * (len(rings)-1)
        self.face(tuple(range(end, end+n)), top or finish)

    def box(self, pos, dims, finish, cut=0.0, bevel=0.0, top=None):
        x, y, z = pos
        w, d, h = dims
        if min(dims) <= 2 * bevel:
            raise ValueError("Bevel exceeds part dimensions")
        lo, hi = z - h / 2, z + h / 2
        profile = ((lo, 0), (hi, 0))
        if bevel:
            profile = ((lo, bevel), (lo+bevel, 0), (hi-bevel, 0), (hi, bevel))
        self.loft([rectangle(x, y, level, w-2*r, d-2*r, cut)
                   for level, r in profile], finish, top)

    def bar(self, a, b, width, finish, depth=None, outward=None):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        if outward is None:
            outward = Z if abs(axis.z) < 0.95 else Y
        u = Vector(outward).cross(axis).normalized()
        v = axis.cross(u) * ((depth or width) / 2)
        u *= width / 2
        self.loft([[p + i*u + j*v for i, j in CORNERS] for p in (a, b)], finish)

    def rod(self, a, b, radius, finish, sides=8, tip=None):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        u = (Y if abs(axis.z) > 0.95 else Z).cross(axis).normalized()
        v = axis.cross(u)
        radial = [math.cos(i * math.tau / sides) * u + math.sin(i * math.tau / sides) * v
                  for i in range(sides)]
        self.loft([[p + r * ray for ray in radial]
                   for p, r in ((a, radius), (b, tip if tip is not None else radius))], finish)

    def drum(self, x, y, low, high, radius, finish, sides=16, tip=None):
        self.rod((x, y, low), (x, y, high), radius, finish, sides, tip)

    def link(self, parent, materials, pivot=(0, 0, 0), yaw=0.0):
        # For the head, drawings use mast-relative XY and absolute elevations.
        # Bake its rest azimuth so resetting local rotation in game is harmless.
        ca, sa = math.cos(yaw), math.sin(yaw)
        coords = [(ca*x - sa*y, sa*x + ca*y, z - pivot[2]) for x, y, z in self.verts]
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(coords, [], self.faces)
        local_slots = {}
        for slot in sorted(set(self.slots)):
            local_slots[slot] = len(mesh.materials)
            mesh.materials.append(materials[slot])
        for polygon, slot in zip(mesh.polygons, self.slots):
            polygon.material_index = local_slots[slot]
        uv = mesh.uv_layers.new(name="UVMap")
        uv.uv.foreach_set("vector", self.uvs)
        mesh.update()
        mesh.calc_loop_triangles()
        expected = sum(len(face) - 2 for face in self.faces)
        if len(mesh.loop_triangles) != expected:
            raise ValueError("Triangulation mismatch in " + self.name)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = parent
        obj.location = pivot
        return expected


def foundation(p):
    # One chamfered casting. Nothing extends below the origin.
    p.loft([rectangle(0, 0, z, w, w, 0.150) for z, w in
            ((0, 1.764), (0.016, 1.800), (0.064, 1.800), (PAD, 1.768))],
           "cement", top="slab")
    for sx, sy in CORNERS:
        x, y = MX + sx * LEG, MY + sy * LEG
        p.loft([rectangle(x, y, PAD, 0.176, 0.176),
                rectangle(x, y, 0.154, 0.150, 0.150)], "cement")
        p.box((x, y, 0.167), (0.143, 0.143, 0.026), "iron")
        p.box((x, y, 0.221), (0.088, 0.088, 0.084), "olive")
        for i, j in CORNERS:
            p.drum(x + i*0.053, y + j*0.053, 0.180, 0.198, 0.012, "zinc", 6)

    # A flush utility cover in the clear space beside the tower.
    p.box((0.635, 0.210, 0.088), (0.262, 0.372, 0.016), "iron", 0.027)
    p.box((0.635, 0.210, 0.099), (0.241, 0.351, 0.010), "olive", 0.021)
    for s in SIGNS:
        p.box((0.635, 0.210 + s*0.118, 0.105), (0.094, 0.028, 0.005), "iron")
        p.box((0.635, 0.210 + s*0.118, 0.110), (0.070, 0.009, 0.010), "zinc")
    for sx, sy in CORNERS:
        p.drum(0.635 + sx*0.095, 0.210 + sy*0.150, 0.104, 0.110, 0.009, "zinc", 6)


def stays(p):
    for sx, sy in CORNERS:
        eye = Vector((sx*AX, sy*AY, 0.158))
        lug = Vector((MX + sx*0.320, MY + sy*0.258, 2.023))
        line = (lug - eye).normalized()
        along = Vector((line.x, line.y, 0)).normalized()
        across = Z.cross(along)
        plate = Vector((eye.x, eye.y, 0.095))
        p.bar(plate - 0.069*along, plate + 0.069*along, 0.104, "iron", 0.030)
        p.bar(eye - 0.050*Z, eye + 0.018*Z, 0.054, "olive", 0.029, across)
        p.rod(eye - 0.033*across, eye + 0.033*across, 0.015, "zinc", 8)
        for s in SIGNS:
            foot = plate + s*0.050*along
            p.drum(foot.x, foot.y, 0.110, 0.124, 0.011, "zinc", 6)
        p.rod(eye, lug, 0.0068, "iron", 6)
        p.rod(eye, eye + 0.075*line, 0.012, "zinc", 6)
        p.rod(eye + 0.075*line, eye + 0.226*line, 0.018, "olive", 6)
        p.rod(eye + 0.226*line, eye + 0.260*line, 0.012, "zinc", 6)
        p.rod(lug - 0.070*line, lug, 0.013, "zinc", 6)
        p.box(lug, (0.056, 0.055, 0.073), "iron")


def cabin(p):
    x, y = CAB_X, CAB_Y
    # Folded shell with the colour of the owner continuing over the eaves.
    p.box((x, y, 0.103), (0.832, 0.594, 0.046), "cement", 0.027, 0.006)
    p.box((x, y, 0.140), (0.809, 0.568, 0.030), "iron", 0.019)
    p.box((x, y, 0.553), (0.800, 0.562, 0.806), "team", 0.018)
    for sx, sy in CORNERS:
        p.box((x + sx*0.388, y + sy*0.269, 0.553), (0.032, 0.032, 0.801), "buff")
    p.box((x, y, 0.956), (0.818, 0.578, 0.019), "iron", 0.022)
    p.box((x, y, 0.989), (0.842, 0.602, 0.052), "team", 0.032, 0.010)
    p.box((x, y, 1.022), (0.578, 0.365, 0.020), "iron", 0.020)
    p.box((x, y, 1.040), (0.556, 0.343, 0.025), "buff", 0.018, 0.006)
    for i in range(-3, 4):
        p.box((x + i*0.074, y, 1.057), (0.018, 0.298, 0.012), "buff", bevel=0.003)

    # Door faces Blender -Y, which becomes glTF +Z.
    door = -0.109
    p.box((door, -0.849, 0.112), (0.407, 0.080, 0.064), "cement", 0.011, 0.006)
    p.box((door, -0.805, 0.534), (0.365, 0.024, 0.783), "iron")
    p.box((door, -0.821, 0.533), (0.337, 0.020, 0.752), "olive", bevel=0.004)
    p.box((door, -0.831, 0.553), (0.278, 0.007, 0.621), "buff")
    p.box((door, -0.825, 0.926), (0.389, 0.058, 0.017), "buff")
    p.box((door, -0.834, 0.199), (0.305, 0.009, 0.063), "zinc")
    for z in (0.260, 0.534, 0.806):
        p.box((door-0.152, -0.837, z), (0.060, 0.016, 0.026), "iron")
        p.drum(door-0.170, -0.846, z-0.029, z+0.029, 0.011, "zinc", 6)
    p.box((door+0.116, -0.844, 0.521), (0.036, 0.021, 0.090), "iron")
    p.box((door+0.088, -0.864, 0.536), (0.084, 0.022, 0.018), "zinc")

    # Sun hood and blades over the inlet, plus a lower inspection panel.
    p.box((0.238, -0.811, 0.699), (0.219, 0.022, 0.233), "buff")
    p.box((0.238, -0.825, 0.699), (0.187, 0.011, 0.199), "iron")
    for i in range(6):
        p.bar((0.148, -0.836, 0.620 + i*0.032), (0.328, -0.836, 0.620 + i*0.032),
              0.033, "olive", 0.012, (0, -0.42, 1))
    p.box((0.238, -0.829, 0.827), (0.236, 0.061, 0.017), "buff")
    p.box((0.238, -0.808, 0.339), (0.213, 0.021, 0.242), "olive")
    p.box((0.238, -0.821, 0.339), (0.193, 0.011, 0.221), "buff")
    for s in SIGNS:
        p.box((0.238 + s*0.078, -0.832, 0.349), (0.014, 0.013, 0.049), "iron")

    # Panel battens and a shallow external air handler on the east wall.
    for s in SIGNS:
        for off in (-0.119, 0.119):
            p.box((x + s*0.401, y + off, 0.551), (0.011, 0.014, 0.789), "team")
    p.box((0.473, -0.543, 0.531), (0.098, 0.325, 0.312), "buff", 0.012, 0.009)
    p.box((0.475, -0.543, 0.698), (0.128, 0.351, 0.026), "olive", 0.011)
    p.rod((0.519, -0.543, 0.537), (0.537, -0.543, 0.537), 0.133, "iron", 16)
    p.rod((0.537, -0.543, 0.537), (0.541, -0.543, 0.537), 0.041, "zinc", 10)
    for i in range(-3, 4):
        half = math.sqrt(0.126**2 - (0.032*i)**2)
        p.box((0.543, -0.543, 0.537 + i*0.032), (0.014, 2*half, 0.011), "zinc")
    for s in SIGNS:
        p.box((0.469, -0.543 + s*0.120, 0.360), (0.099, 0.025, 0.036), "iron")
        p.drum(0.455, -0.543 + s*0.070, 0.138, 0.386, 0.014, "zinc", 8)
    p.box((0.449, -0.543, 0.147), (0.061, 0.188, 0.061), "olive")
    # Cable tray leaves the back of the hut, below the first cross brace.
    p.box((MX, -0.025, 0.121), (0.159, 0.453, 0.082), "iron")
    p.box((MX, -0.025, 0.166), (0.172, 0.450, 0.014), "zinc")
    for offset in (-0.160, -0.025, 0.110):
        p.box((MX, offset, 0.175), (0.181, 0.021, 0.010), "olive")


def lattice(p):
    base, crown = 0.186, 2.022

    def spread(z):
        return LEG - (LEG - 0.168) * (z - base) / (crown - base)

    def corner(sx, sy, z):
        r = spread(z)
        return Vector((MX + sx*r, MY + sy*r, z))

    courses = (0.238, 0.677, 1.115, 1.540, 1.941)
    for sx, sy in CORNERS:
        lower, upper = corner(sx, sy, base), corner(sx, sy, crown)
        p.loft([rectangle(*lower, 0.064, 0.064),
                rectangle(*upper, 0.047, 0.047)], "zinc")
        for z in courses[1:-1]:
            p.box(corner(sx, sy, z), (0.079, 0.079, 0.090), "buff")
        # The two diagonal knees under each projecting deck corner.
        start = corner(sx, sy, 1.666)
        p.bar(start, (MX + sx*0.393, MY + sy*0.218, 2.020), 0.040, "zinc")
        p.bar(start, (MX + sx*0.249, MY + sy*0.333, 2.020), 0.035, "olive")

    for i, left in enumerate(CORNERS):
        right = CORNERS[(i+1) % 4]
        out = Vector(((left[0]+right[0])/2, (left[1]+right[1])/2, 0))
        for z in courses:
            p.bar(corner(*left, z), corner(*right, z), 0.037, "olive", 0.043)
        for low, high in zip(courses, courses[1:]):
            a, b = corner(*left, low), corner(*right, low)
            c, d = corner(*left, high), corner(*right, high)
            p.bar(a + 0.012*out, d + 0.012*out, 0.032, "zinc", 0.019, out)
            p.bar(b - 0.010*out, c - 0.010*out, 0.032, "zinc", 0.019, out)
            # Intersection is above mid-height on a tapered bay.
            fraction = spread(low) / (spread(low) + spread(high))
            center = a.lerp(d, fraction)
            p.rod(center - 0.023*out, center + 0.027*out, 0.049, "olive", 4)
            p.rod(center + 0.027*out, center + 0.038*out, 0.012, "zinc", 6)

    # Rear access ladder follows the taper. The uprights continue up to the
    # break in the handrail, outside the rear lip of the platform.
    def ladder_y(z):
        return MY + spread(z) + 0.248

    for s in SIGNS:
        x = MX + s*0.090
        p.bar((x, ladder_y(0.194), 0.194), (x, ladder_y(2.235), 2.235),
              0.020, "olive")
        for z in courses:
            p.bar((x, MY + spread(z), z), (x, ladder_y(z), z), 0.017, "iron")
    for i in range(15):
        z = 0.251 + 0.135*i
        p.bar((MX-0.090, ladder_y(z), z), (MX+0.090, ladder_y(z), z),
              0.014, "zinc")

    # A pair of risers and their shared clamps leave the open bays legible.
    for off, radius, metal in ((-0.032, 0.026, "iron"), (0.033, 0.017, "olive")):
        p.drum(MX+off, MY-0.041, 0.164, 2.024, radius, metal, 8)
    for z in courses:
        p.box((MX, MY-0.041, z), (0.131, 0.065, 0.030), "zinc")
    p.box((MX, MY-0.041, 0.379), (0.181, 0.118, 0.239), "olive", 0.012, 0.007)


def platform(p):
    # Owner band around a clipped service platform, with a visible top return.
    p.box((MX, MY, 2.024), (0.881, 0.719, 0.048), "iron", 0.089, 0.009)
    p.box((MX, MY, 2.116), (0.924, 0.760, 0.159), "team", 0.096, 0.013)
    p.box((MX, MY, 2.201), (0.790, 0.626, 0.021), "olive", 0.066)
    for s in SIGNS:
        p.box((MX, MY + s*0.372, 2.049), (0.737, 0.024, 0.019), "zinc")
        p.box((MX + s*0.455, MY, 2.049), (0.023, 0.571, 0.019), "zinc")
    # The long rear edge is open in the middle for the ladder.
    rail = [Vector(v) for v in rectangle(MX, MY, 2.195, 0.844, 0.690, 0.082)]
    rail[5:5] = [Vector((MX+0.105, MY+0.345, 2.195)),
                 Vector((MX-0.105, MY+0.345, 2.195))]
    for i, foot in enumerate(rail):
        p.box(foot + 0.013*Z, (0.031, 0.031, 0.029), "iron")
        p.bar(foot, foot + 0.260*Z, 0.015, "zinc")
        if i != 5:
            nxt = rail[(i+1) % len(rail)]
            for rise, size in ((0.132, 0.011), (0.256, 0.017)):
                p.bar(foot + rise*Z, nxt + rise*Z, size, "zinc")

    # Fixed race and drive housing. The rotating part starts at PIVOT.
    p.drum(MX, MY, 2.210, 2.241, 0.226, "iron", 20)
    p.drum(MX, MY, 2.241, 2.348, 0.183, "olive", 20, 0.143)
    p.drum(MX, MY, 2.348, 2.375, 0.169, "zinc", 20)
    p.drum(MX, MY, 2.375, PIVOT, 0.141, "iron", 20)
    for i in range(10):
        angle = i * math.tau / 10
        p.drum(MX+0.202*math.cos(angle), MY+0.202*math.sin(angle),
               2.241, 2.258, 0.013, "buff", 6)


def antenna(p):
    # All of this geometry shares one bearing and turns as a rigid unit.
    p.drum(0, 0, PIVOT, 2.448, 0.170, "buff", 20)
    p.drum(0, 0, 2.448, 2.565, 0.148, "olive", 16, 0.112)
    p.drum(0, 0, 2.565, 2.594, 0.144, "iron", 16)
    p.box((0, 0.025, 2.642), (0.356, 0.286, 0.099), "buff", 0.043, 0.012)
    p.box((0, 0.106, 2.840), (0.210, 0.184, 0.364), "olive", 0.032, 0.011)
    p.box((0, 0.197, 2.944), (0.310, 0.079, 0.139), "buff", 0.014, 0.008)
    for s in SIGNS:
        p.rod((s*0.103, 0.105, 2.856), (s*0.145, 0.105, 2.856), 0.081, "iron", 12)
        p.rod((s*0.145, 0.105, 2.856), (s*0.157, 0.105, 2.856), 0.047, "zinc", 8)

    # A shallow, swept reflector assembled from eight raked cassettes.
    # Work in XZ on its face. Positive offset is towards the rear truss.
    def point(x, z, offset=0.0):
        return (x, -0.082 - 0.171*(x/0.786)**2 + 0.36*(z-2.940) + offset, z)

    def panel(a, b, low, high, front, back, finish, rake=0):
        def section(offset, dz):
            return [point(x, z + dz, offset) for x, z in
                    ((a, low), (b, low), (b, high), (a, high))]
        p.loft([section(back, 0), section(front, rake)], finish)

    steps = [i * 0.174 for i in range(-4, 5)]
    for a, b in zip(steps, steps[1:]):
        panel(a, b, 2.700, 3.180, 0.000, 0.027, "screen")
        panel(a, b, 2.680, 2.718, -0.037, 0.048, "olive")
        panel(a, b, 3.162, 3.200, -0.037, 0.048, "buff")
        for i in range(7):
            z = 2.756 + i*0.060
            panel(a, b, z, z+0.012, -0.029, 0.001, "olive", -0.006)
    for i, x in enumerate(steps):
        w = 0.018 if i % 4 == 0 else 0.010
        panel(x-w, x+w, 2.693, 3.187, -0.041, 0.042, "buff" if i % 2 == 0 else "zinc")
        if i % 2 == 0:
            for z in (2.732, 3.147):
                p.rod(point(x, z, -0.040), point(x, z, -0.052), 0.010, "iron", 6)

    for s in SIGNS:
        # Solid folded end cheeks with diagonal cuts at both corners.
        outline = [(0.696, 2.680), (0.721, 2.680), (0.786, 2.751),
                   (0.786, 3.129), (0.721, 3.200), (0.696, 3.200)]
        if s < 0:
            outline.reverse()
        # Keep the end cap planar by continuing the last chord.
        def cheek(x, z, offset):
            extension = -0.171 * (0.696 + 0.522) * (x-0.696) / 0.786**2
            return (s*x, point(0.696, z, offset)[1] + extension, z)

        p.loft([[cheek(x, z, dy) for x, z in outline] for dy in (0.048, -0.036)], "olive")
        for z in (2.786, 3.094):
            p.rod(cheek(0.744, z, -0.036), cheek(0.744, z, -0.048), 0.014, "buff", 6)

        # Open, triangular rear spine and two smaller pyramids per wing.
        hub = (s*0.107, 0.198, 2.941)
        middle = (s*0.348, 0.115, 2.941)
        outer = (s*0.696, 0.012, 2.941)
        p.bar(hub, middle, 0.038, "olive")
        p.bar(middle, outer, 0.031, "olive")
        p.bar((s*0.136, 0.083, 2.653), middle, 0.038, "zinc")
        p.bar(outer, point(s*0.737, 2.941, 0.029), 0.028, "buff")
        for z in (2.719, 3.161):
            p.bar(hub, point(s*0.348, z, 0.028), 0.023, "zinc")
            p.bar(middle, point(s*0.348, z, 0.028), 0.024, "buff")
            p.bar(middle, point(s*0.696, z, 0.028), 0.023, "zinc")
            p.bar(outer, point(s*0.696, z, 0.028), 0.024, "buff")
            p.bar(hub, point(0.0, z, 0.030), 0.030, "olive")
        for z in (2.796, 3.084):
            p.rod(point(s*0.348, z, -0.032), (s*0.061, -0.451, 2.940),
                  0.010, "zinc", 6)
    p.box((0, -0.462, 2.940), (0.166, 0.110, 0.109), "buff", 0.016, 0.009)
    p.box((0, -0.411, 2.940), (0.188, 0.022, 0.123), "iron")
    p.box((0, -0.524, 2.940), (0.122, 0.017, 0.075), "olive")


def require(condition, message):
    if not condition:
        raise ValueError("Radar Mast export check failed: " + message)


def near(a, b, tolerance=1.0e-5):
    return len(a) == len(b) and all(abs(x-y) <= tolerance for x, y in zip(a, b))


def jpeg_size(data):
    tail = bytes(data[-5:]).rstrip(b"\x00")
    require(bytes(data[:2]) == b"\xff\xd8" and tail.endswith(b"\xff\xd9"), "invalid JPEG")
    pos = 2
    while pos < len(data):
        require(data[pos] == 255, "invalid JPEG marker")
        while data[pos] == 255:
            pos += 1
        marker = data[pos]
        pos += 1
        length = struct.unpack_from(">H", data, pos)[0]
        require(length >= 2, "invalid JPEG segment")
        if marker in (0xC0, 0xC1, 0xC2):
            height, width = struct.unpack_from(">HH", data, pos+3)
            return width, height
        pos += length
    raise ValueError("Missing JPEG frame header")


def inspect_glb(expected):
    """Check the file as exported, including indexed primitives and world bounds."""
    with open(GLB, "rb") as stream:
        raw = stream.read()
    magic, version, total, njson, kind = struct.unpack_from("<4sIII4s", raw)
    require((magic, version, kind) == (b"glTF", 2, b"JSON"), "bad header")
    require(total == len(raw) and total < 3_000_000, "file length or 3 MB limit")
    doc = json.loads(raw[20:20+njson].decode("utf-8"))
    nbin, kind = struct.unpack_from("<I4s", raw, 20+njson)
    binary = memoryview(raw)[28+njson:]
    require(kind == b"BIN\x00" and len(binary) == nbin, "missing binary payload")
    require(len(doc["buffers"]) == 1 and "uri" not in doc["buffers"][0], "external buffer")
    require(not doc.get("animations") and not doc.get("cameras") and not doc.get("skins"),
            "unexpected animation, camera or skin")
    require("KHR_lights_punctual" not in doc.get("extensionsUsed", []), "light in asset")

    images = doc.get("images", [])
    require(len(images) == 1, "expected one sheet")
    image = images[0]
    require("bufferView" in image and "uri" not in image and image["mimeType"] == "image/jpeg",
            "sheet must be an embedded JPEG")
    view = doc["bufferViews"][image["bufferView"]]
    start = view.get("byteOffset", 0)
    require(view["buffer"] == 0 and jpeg_size(binary[start:start+view["byteLength"]]) == (1024, 1024),
            "incorrect atlas dimensions")
    materials = doc["materials"]
    require(len(materials) == 5 and {m["name"] for m in materials} == {f[0] for f in FINISHES},
            "unexpected material names")
    for mat in materials:
        pbr = mat["pbrMetallicRoughness"]
        require(0.70 <= pbr.get("roughnessFactor", 1) <= 0.95, "roughness outside brief")
        require(doc["textures"][pbr["baseColorTexture"]["index"]]["source"] == 0,
                "wrong base colour texture")
        require(not any(mat.get("emissiveFactor", [])), "emissive material")

    nodes = doc["nodes"]
    ids = {n["name"]: i for i, n in enumerate(nodes)}
    require(len(nodes) == 3 and set(ids) == {"RadarMast", "Station", "Radar"}, "wrong node names")
    root = ids["RadarMast"]
    require(doc["scenes"][doc.get("scene", 0)]["nodes"] == [root], "wrong scene root")
    require("mesh" not in nodes[root] and
            set(nodes[root]["children"]) == {ids["Station"], ids["Radar"]}, "wrong hierarchy")
    require(len(doc["meshes"]) == 2, "expected two meshes")
    lower, upper = [math.inf]*3, [-math.inf]*3
    counts = {}
    used = set()
    for node in nodes:
        name = node["name"]
        # Rest yaw is baked. In +Y-up coordinates all nodes have identity
        # rotation and scale, so translation is the entire world transform.
        require("matrix" not in node and near(node.get("scale", [1]*3), [1]*3) and
                near(node.get("rotation", [0, 0, 0, 1]), [0, 0, 0, 1]), "unexpected transform")
        shift = node.get("translation", [0, 0, 0])
        require(near(shift, [MX, PIVOT, -MY] if name == "Radar" else [0, 0, 0]),
                "misplaced origin on " + name)
        if name == "RadarMast":
            continue
        counts[name] = 0
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            require(prim.get("mode", 4) == 4, "non-triangular primitive")
            used.add(prim["material"])
            if name == "Radar":
                require(materials[prim["material"]]["name"] != "TeamColor", "tinted rotor")
            require("TEXCOORD_0" in prim["attributes"], "missing UVs")
            pos = doc["accessors"][prim["attributes"]["POSITION"]]
            count = doc["accessors"][prim["indices"]]["count"] if "indices" in prim else pos["count"]
            require(count > 0 and count % 3 == 0, "incomplete triangle")
            counts[name] += count // 3
            for i in range(3):
                lower[i] = min(lower[i], pos["min"][i] + shift[i])
                upper[i] = max(upper[i], pos["max"][i] + shift[i])
    require(used == set(range(5)), "missing material assignment")
    triangles = sum(counts.values())
    require(counts == expected and 4000 <= triangles <= 12000, "triangle counts " + str(counts))
    size = [b-a for a, b in zip(lower, upper)]
    require(near(size, [1.8, 3.2, 1.8], 0.05), "wrong dimensions " + str(size))
    require(near([lower[0]+upper[0], lower[1], lower[2]+upper[2]], [0, 0, 0]),
            "root must be at ground centre")
    print("Verified", GLB, total, "bytes,", counts, "triangles, glTF XYZ bounds", lower, upper)


def build(scene, folder):
    materials = make_materials(bake_sheet(scene, folder))
    root = bpy.data.objects.new("RadarMast", None)
    scene.collection.objects.link(root)
    root.empty_display_size = 0.12
    fixed, moving = Part("Station"), Part("Radar")
    foundation(fixed)
    cabin(fixed)
    lattice(fixed)
    platform(fixed)
    stays(fixed)
    antenna(moving)
    counts = {
        "Station": fixed.link(root, materials),
        "Radar": moving.link(root, materials, (MX, MY, PIVOT), math.radians(13)),
    }
    bpy.context.view_layer.update()
    result = bpy.ops.export_scene.gltf(
        filepath=GLB, check_existing=False, export_format="GLB",
        export_keep_originals=False, export_image_format="JPEG",
        export_yup=True, export_texcoords=True, export_normals=True,
        export_materials="EXPORT", export_cameras=False, export_lights=False,
        export_animations=False,
    )
    require("FINISHED" in result, "glTF operator cancelled")
    inspect_glb(counts)


def preview_material(name, color):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Roughness"].default_value = 0.93
    return mat, shader


def stage(scene):
    """These objects exist only in the review scene, after export."""
    sand, shader = preview_material("Preview sand", (0.48, 0.36, 0.23))
    nodes, links = sand.node_tree.nodes, sand.node_tree.links
    texcoord = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.4
    noise.inputs["Detail"].default_value = 6
    noise.inputs["Roughness"].default_value = 0.72
    links.new(texcoord.outputs["Object"], noise.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.285, 0.197, 0.112, 1)
    ramp.color_ramp.elements[1].color = (0.655, 0.525, 0.350, 1)
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.23
    bump.inputs["Distance"].default_value = 0.011
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    bpy.ops.mesh.primitive_plane_add(size=280, location=(0, 0, -0.001))
    bpy.context.object.data.materials.append(sand)

    block, _ = preview_material("Preview scale", (0.156, 0.146, 0.115))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(1.075, 1.226, 0.450))
    scale_box = bpy.context.object
    scale_box.dimensions = (0.3, 0.3, 0.9)
    scale_box.data.materials.append(block)

    sky = bpy.data.worlds.new("Noon sky")
    if sky.node_tree is None:
        sky.use_nodes = True
    background = next(n for n in sky.node_tree.nodes if n.type == "BACKGROUND")
    background.inputs["Color"].default_value = (0.67, 0.78, 0.91, 1)
    background.inputs["Strength"].default_value = 0.78
    scene.world = sky
    sun = bpy.data.lights.new("Noon", "SUN")
    sun.energy = 4.1
    sun.color = (1.0, 0.872, 0.711)
    sun.angle = math.radians(4.0)
    light = bpy.data.objects.new("Noon", sun)
    scene.collection.objects.link(light)
    light.location = (2.2, -5.2, 10)
    light.rotation_euler = (-light.location).to_track_quat("-Z", "Y").to_euler()
    camera = bpy.data.objects.new("Review", bpy.data.cameras.new("Review"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.clip_end = 300
    return camera


def preview(scene, folder):
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = engine
            break
        except (TypeError, ValueError):
            continue
    else:
        raise RuntimeError("Eevee is unavailable")
    scene.view_settings.view_transform = "AgX"
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    cam = stage(scene)
    combined = array("f", [0.0]) * (1024 * 512 * 4)
    for index in range(2):
        if index == 0:
            # Explicit screen axes keep the three-quarter camera exactly 50° down.
            az, el = math.radians(39), math.radians(50)
            right = Vector((math.cos(az), math.sin(az), 0))
            eye = Vector((math.sin(az)*math.cos(el), -math.cos(az)*math.cos(el), math.sin(el)))
            up = eye.cross(right)
            target = 0.31*right + 0.72*up
            cam.data.type = "ORTHO"
            cam.data.ortho_scale = 3.78
            cam.location = target + 12*eye
        else:
            # Level, long-lens profile from +X. The ground remains visible
            # below the horizon while the tower's verticals stay parallel.
            target = Vector((0, 0.238, 1.60))
            cam.data.type = "PERSP"
            cam.data.lens = 180
            cam.data.sensor_width = 36
            cam.location = target + Vector((18.9, 0, 0))
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        path = os.path.join(folder, "view%d.png" % index)
        scene.render.filepath = path
        bpy.context.view_layer.update()
        if "FINISHED" not in bpy.ops.render.render(write_still=True):
            raise RuntimeError("Review render cancelled")
        # Join the two display-referred images without applying AgX twice.
        half = bpy.data.images.load(path, check_existing=False)
        data = array("f", [0.0]) * (512 * 512 * 4)
        half.pixels.foreach_get(data)
        bpy.data.images.remove(half)
        row = 512 * 4
        for j in range(512):
            start = (2*j + index) * row
            combined[start:start+row] = data[j*row:(j+1)*row]
    image = bpy.data.images.new("Review pair", width=1024, height=512,
                                alpha=False, float_buffer=False)
    image.pixels.foreach_set(combined)
    image.update()
    image.filepath_raw = PREVIEW
    image.file_format = "PNG"
    image.save()
    print("Saved", PREVIEW)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    # Only the source JPEG and render halves go in the temporary subdirectory.
    with tempfile.TemporaryDirectory(prefix=".mast-", dir=HERE) as folder:
        build(scene, folder)
        try:
            preview(scene, folder)
        except Exception:
            print("Preview failed. The verified GLB remains at", GLB)
            traceback.print_exc()


if __name__ == "__main__":
    main()
