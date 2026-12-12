# Usage: python3 glbtex.py stats A.glb ...   |  python3 glbtex.py tint IN.glb OUT.glb r g b
# Reads the one embedded JPEG of a GLB; 'tint' multiplies its RGB and writes it back (rebuilds the BIN chunk).
import io, json, struct, sys
import numpy as np
from PIL import Image

def load(p):
    b = open(p, 'rb').read()
    jl = struct.unpack_from('<I', b, 12)[0]
    doc = json.loads(b[20:20 + jl])
    binc = b[20 + jl + 8:]
    return doc, bytearray(binc)

def image(doc, binc):
    bv = doc['bufferViews'][doc['images'][0]['bufferView']]
    o = bv.get('byteOffset', 0)
    return Image.open(io.BytesIO(bytes(binc[o:o + bv['byteLength']]))).convert('RGB')

if sys.argv[1] == 'stats':
    for p in sys.argv[2:]:
        a = np.asarray(image(*load(p)), dtype=float)
        lum = a.mean(2)
        m = a[lum > np.percentile(lum, 50)]  # the brighter half: mostly clean stone
        print(p.split('/')[-1], np.round(m.mean(0)).astype(int), np.round(m.mean(0) / m.mean(), 3))
else:
    _, src, dst, r, g, b = sys.argv[1:]
    doc, binc = load(src)
    im = np.asarray(image(doc, binc), dtype=float) * [float(r), float(g), float(b)]
    out = io.BytesIO(); Image.fromarray(np.clip(im, 0, 255).astype('uint8')).save(out, 'JPEG', quality=88)
    new = out.getvalue()
    idx = doc['images'][0]['bufferView']
    old = doc['bufferViews'][idx]; o, n = old.get('byteOffset', 0), old['byteLength']
    chunks, pos = [], 0
    views = sorted(enumerate(doc['bufferViews']), key=lambda kv: kv[1].get('byteOffset', 0))
    data = bytearray()
    for i, v in views:
        blob = new if i == idx else bytes(binc[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])
        while len(data) % 4: data += b'\0'
        v['byteOffset'] = len(data); v['byteLength'] = len(blob); data += blob
    while len(data) % 4: data += b'\0'
    doc['buffers'][0]['byteLength'] = len(data)
    js = json.dumps(doc, separators=(',', ':')).encode()
    while len(js) % 4: js += b' '
    body = struct.pack('<I4s', len(js), b'JSON') + js + struct.pack('<I4s', len(data), b'BIN\0') + data
    open(dst, 'wb').write(struct.pack('<4sII', b'glTF', 2, 12 + len(body)) + body)
