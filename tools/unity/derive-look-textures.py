# Builds the look textures of unity/Assets/Rts/Textures/ from the downloaded CC0 maps (see the README there).
# Usage: python3 -I tools/unity/derive-look-textures.py <download dir: ph/ and x/> unity/Assets/Rts/Textures
import math, random, sys, os
from PIL import Image, ImageFilter, ImageChops

src, out = sys.argv[1], sys.argv[2]
X = os.path.join(src, 'x'); PH = os.path.join(src, 'ph')
rnd = random.Random(7)

def save(img, rel):
    p = os.path.join(out, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    if rel.endswith('.jpg'): img.convert('RGB').save(p, quality=90)
    else: img.save(p, optimize=True)

# Ground sets from Poly Haven: colour + OpenGL normal, renamed like the ambientCG sets.
for ph, name in [('sparse_grass', 'SparseGrass'), ('gravelly_sand', 'GravellySand'), ('dry_ground_01', 'DryGround01'),
                 ('withered_grass', 'WitheredGrass'), ('burned_ground_01', 'BurnedGround01'),
                 ('aerial_rocks_02', 'AerialRocks02'), ('concrete_floor_02', 'ConcreteFloor02')]:
    save(Image.open(os.path.join(PH, ph + '_diff_1k.jpg')), 'Ground/%s/%s_Color.jpg' % (name, name))
    save(Image.open(os.path.join(PH, ph + '_nor_gl_1k.jpg')), 'Ground/%s/%s_NormalGL.jpg' % (name, name))
save(Image.open(os.path.join(X, 'ScatteredLeaves008_1K-JPG_Color.jpg')), 'Ground/ScatteredLeaves008/ScatteredLeaves008_Color.jpg')
save(Image.open(os.path.join(X, 'ScatteredLeaves008_1K-JPG_NormalGL.jpg')), 'Ground/ScatteredLeaves008/ScatteredLeaves008_NormalGL.jpg')

def sprites(color, opacity, cols, rows):
    c = Image.open(os.path.join(X, color)).convert('RGB'); a = Image.open(os.path.join(X, opacity)).convert('L')
    w, h = c.size; out = []
    for j in range(rows):
        for i in range(cols):
            box = (i * w // cols, j * h // rows, (i + 1) * w // cols, (j + 1) * h // rows)
            s = c.crop(box); s.putalpha(a.crop(box))
            bb = s.getbbox()
            if bb: out.append(s.crop(bb))
    return out

def paste_wrap(canvas, sprite, x, y):
    W, H = canvas.size
    for dx in (-W, 0, W):
        for dy in (-H, 0, H):
            canvas.alpha_composite(sprite, (int(x + dx), int(y + dy))) if -sprite.width < x + dx < W and -sprite.height < y + dy < H else None

def shade(sprite, k):
    r, g, b, a = sprite.split()
    f = lambda v: int(v * k)
    return Image.merge('RGBA', (r.point(f), g.point(f), b.point(f), a))

# The canopy: the nine leaves of LeafSet024 scattered (tiling) in layers, the deeper layers darker, with gaps.
leaves = sprites('LeafSet024_1K-JPG_Color.jpg', 'LeafSet024_1K-JPG_Opacity.jpg', 3, 3)
canopy = Image.new('RGBA', (1024, 1024), (0, 0, 0, 0))
for layer, (count, dark) in enumerate([(420, 0.4), (520, 0.65), (560, 1.0)]):
    for _ in range(count):
        s = rnd.choice(leaves)
        size = rnd.uniform(42, 72)
        s = s.resize((max(4, int(s.width * size / max(s.size))), max(4, int(s.height * size / max(s.size)))), Image.LANCZOS)
        s = s.rotate(rnd.uniform(0, 360), resample=Image.BICUBIC, expand=True)
        paste_wrap(canopy, shade(s, dark * rnd.uniform(0.85, 1.1)), rnd.uniform(0, 1024), rnd.uniform(0, 1024))
save(canopy, 'Foliage/LeafCanopy.png')

# The grass tuft card: blades of Foliage001 fanned out from the bottom middle, darker at the base.
blades = sprites('Foliage001_1K-JPG_Color.jpg', 'Foliage001_1K-JPG_Opacity.jpg', 9, 1)
tuft = Image.new('RGBA', (512, 512), (0, 0, 0, 0))
for _ in range(52):
    s = rnd.choice(blades)
    h = rnd.uniform(230, 480); s = s.resize((max(3, int(s.width * h / s.height * 0.9)), int(h)), Image.LANCZOS)
    if rnd.random() < 0.5: s = s.transpose(Image.FLIP_LEFT_RIGHT)
    lean = rnd.uniform(-38, 38)
    # Darken toward the base.
    grad = Image.linear_gradient('L').resize(s.size).point(lambda v: int(110 + v * 0.57))
    r, g, b, a = s.split(); s = Image.merge('RGBA', (ImageChops.multiply(r, grad), ImageChops.multiply(g, grad), ImageChops.multiply(b, grad), a))
    big = Image.new('RGBA', (s.width * 3, s.height * 2), (0, 0, 0, 0)); big.alpha_composite(s, (s.width, 0))
    big = big.rotate(lean, resample=Image.BICUBIC, center=(big.width // 2, s.height))
    x = 256 + rnd.uniform(-60, 60) - big.width // 2; y = 512 - s.height
    tuft.alpha_composite(big, (int(x), int(y)))
# Dry steppe grass: the green blades lightened and pulled toward straw, so tufts read on sunlit khaki ground.
r, g, b, a = tuft.split()
straw = Image.new('RGB', tuft.size, (168, 160, 104))
tuft = Image.blend(Image.merge('RGB', (r, g, b)), straw, 0.4)
tuft = Image.eval(tuft, lambda v: min(255, int(v * 1.35)))
tuft.putalpha(a)
save(tuft, 'Foliage/GrassTuft.png')

def ring(size, pad, noise_scale):
    # Square ring: clear inside the pad (pad = half-side of the pad as a share of the half-side of the decal), full
    # just past its edge, fading out to the border with a noisy edge.
    n = Image.effect_noise((size // 8, size // 8), 70).filter(ImageFilter.GaussianBlur(2)).resize((size, size), Image.BICUBIC)
    m = Image.new('L', (size, size)); px = m.load(); npx = n.load()
    for y in range(size):
        for x in range(size):
            d = max(abs(x - size / 2), abs(y - size / 2)) / (size / 2)
            r = math.hypot(x - size / 2, y - size / 2) / (size / 2)
            d = 0.6 * d + 0.4 * r * 0.85
            jitter = (npx[x, y] - 128) / 255 * noise_scale
            inner = max(0.0, min(1.0, (d - (pad - 0.06)) / 0.05))
            outer = 1 - max(0.0, min(1.0, (d + jitter - pad) / (1 - pad)))
            px[x, y] = int(255 * inner * outer ** 1.4)
    return m

def radial(size, inner, noise_scale, seed, power=1.5):
    r2 = random.Random(seed)
    n = Image.effect_noise((size // 8, size // 8), 70).filter(ImageFilter.GaussianBlur(2)).resize((size, size), Image.BICUBIC)
    m = Image.new('L', (size, size))
    px = m.load(); npx = n.load()
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - size / 2, y - size / 2) / (size / 2)
            d += (npx[x, y] - 128) / 255 * noise_scale
            v = 1 - max(0.0, min(1.0, (d - inner) / (1 - inner)))
            px[x, y] = int(255 * v ** power)
    return m

# Decals: dirt apron under buildings, a soft contact blob under units, scorch, tyre tracks.
dirt = Image.open(os.path.join(PH, 'gravelly_sand_diff_1k.jpg')).convert('RGB').resize((512, 512), Image.LANCZOS)
dirt = Image.eval(dirt, lambda v: int(v * 0.62)); dirt.putalpha(ring(512, 0.56, 0.6)); save(dirt, 'Decals/DirtApron.png')
blob = Image.new('RGB', (256, 256), (22, 20, 18)); blob.putalpha(radial(256, 0.25, 0.08, 2, 2.2).point(lambda v: int(v * 0.85))); save(blob, 'Decals/ContactBlob.png')
burn = Image.open(os.path.join(PH, 'burned_ground_01_diff_1k.jpg')).convert('RGB').resize((512, 512), Image.LANCZOS)
burn = Image.eval(burn, lambda v: int(v * 0.55)); burn.putalpha(radial(512, 0.2, 0.7, 3, 1.3)); save(burn, 'Decals/Scorch.png')
disp = Image.open(os.path.join(X, 'TireTracks001_1K-JPG_Displacement.jpg')).convert('L')
# The dents (low displacement) carry the mark, softened so the tread lugs do not read as dashes from afar. The strip
# tiles along x (a cross-fade with itself turned half a turn), so one decal can repeat it along a whole road segment.
alpha = disp.point(lambda v: int(max(0, min(255, (150 - v) * 2.6)))).filter(ImageFilter.GaussianBlur(3))
w, h = alpha.size
rolled = ImageChops.offset(alpha, w // 2, 0)
seam = Image.new('L', (w, h)); spx = seam.load()
for x in range(w):
    v = int(255 * (1 - abs(x - w / 2) / (w / 2)))
    for y in range(h): spx[x, y] = v
alpha = Image.composite(alpha, rolled, seam)
# The lugs, smeared along x into a continuous band with a faint tread, so the track reads as one line from afar.
tiled = Image.new('L', (w * 3, h))
for k in range(3): tiled.paste(alpha, (k * w, 0))
smear = tiled.resize((96, h), Image.BILINEAR).resize((w * 3, h), Image.BICUBIC).crop((w, 0, w * 2, h))
alpha = ImageChops.lighter(alpha.point(lambda v: int(v * 0.45)), smear.point(lambda v: int(min(255, v * 1.15))))
# Two tracks side by side (one vehicle), each 3/8 of the strip, with a gap between.
pair = Image.new('L', (w, h)); one = alpha.resize((w, h * 3 // 8), Image.LANCZOS)
pair.paste(one, (0, h // 16)); pair.paste(one, (0, h - h // 16 - one.size[1])); alpha = pair
# Faint dusty marks, not black lines: the wide view sees many of them.
tracks = Image.new('RGB', disp.size, (74, 62, 48)); tracks.putalpha(alpha.point(lambda v: int(v * 0.5))); save(tracks, 'Decals/TyreTracks.png')
print('ok')
