"""Place de la Concorde, a one-tile-per-unit static map prop.
Run with Blender 5.3 in background mode in the output directory.  No inputs.
The atlas is baked directly from the parametrisations used to build the mesh.
"""
import array
import bisect
import json
import math
import os
import random
import struct
import subprocess
import sys
import time
import tempfile
from math import pi, tau, sin, cos, atan2, hypot, sqrt, floor, exp
from pathlib import Path

import bpy
from mathutils import Vector, Quaternion

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
GLB = HERE / "concorde_obelisk.glb"
NAME = "Paris_ConcordeObelisk"
MATS = ("Granite", "Stone", "Bronze", "Paving", "Gilt")
PARTS = ("Base", "Obelisk", "Fountain_1", "Fountain_2")
SIZE = 2048
T0 = time.monotonic()
def log(*args):
    print("[%5.1f]" % (time.monotonic()-T0), *args, flush=True)

def note(report):
    (HERE/"NOTES.md").write_text("""# Paris · Concorde obelisk and fountains

Original static RTS landmark built in Blender 5.3.1. One unit equals one game tile.
The unrotated root sits at street level in the centre of the square. The fountain
axis runs along X and the main pedestal panel faces glTF +Z.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_concorde_obelisk.py` in this directory.
The script builds from an empty scene, bakes the base colour procedurally,
exports the model, starts a second factory-default Blender to test the saved
file, and renders `preview.png` and `preview-top.png`. The ground outside the
square, the sky, the daylight source and the camera appear only in the previews.

## Export check

""" + report + "\n", encoding="utf8")

def check_file():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    data = GLB.read_bytes()
    magic,version,size,jslen,tag = struct.unpack_from("<4sIII4s",data)
    assert (magic,version,size,tag)==(b'glTF',2,len(data),b'JSON')
    doc = json.loads(data[20:20+jslen])
    start = 28+jslen
    assert data[start-4:start] == b'BIN\x00'
    for img in doc["images"]:
        print("Image",img, flush=True)
        assert "bufferView" in img and "uri" not in img and img["mimeType"]=="image/jpeg"
        view = doc["bufferViews"][img["bufferView"]]
        pos = start+view.get("byteOffset",0)
        assert data[pos:pos+2]==b"\xff\xd8"
    assert len(doc["images"])==len(doc["textures"])==1
    assert all(k not in doc for k in ("animations","cameras","skins"))
    assert "KHR_lights_punctual" not in doc.get("extensions",{})
    assert all("baseColorTexture" in m["pbrMetallicRoughness"] for m in doc["materials"])
    prims = [p for m in doc['meshes'] for p in m['primitives']]
    assert all("TEXCOORD_0" in p["attributes"] and "TEXCOORD_1" not in p["attributes"] for p in prims)
    count = sum(doc["accessors"][p["indices"]]["count"]//3 for p in prims)
    bpy.ops.import_scene.gltf(filepath=str(GLB))
    bpy.context.view_layer.update()
    root = bpy.data.objects[NAME]
    assert root.type=="EMPTY" and root.parent is None and root.matrix_world.translation.length<1e-6
    objects = sorted(bpy.context.scene.objects,key=lambda o:o.name)
    rows = []
    points = []
    total = 0
    for ob in objects:
        nt = 0
        if ob.type=="MESH":
            assert ob.parent==root
            ob.data.calc_loop_triangles()
            nt = len(ob.data.loop_triangles)
            total += nt
            for v in ob.data.vertices:
                x,y,z = ob.matrix_world @ v.co
                points.append((x,z,-y))
        rows.append('| `%s` | %s | %s | %s | %d |' % (ob.name,ob.type,
            ob.parent.name if ob.parent else "—",", ".join(m.name for m in ob.data.materials) if ob.type=="MESH" else "—",nt))
    bounds = [(min(q),max(q)) for q in zip(*points)]
    dims = [b-a for a,b in bounds]
    materials = sorted(m.name for m in bpy.data.materials)
    images = [tuple(i.size) for i in bpy.data.images if i.type == 'IMAGE']
    report = ("Fresh Blender re-import of `concorde_obelisk.glb`\n\n"
              "| Object | Type | Parent | Materials | Triangles |\n|---|---|---|---|---:|\n" +
              "\n".join(rows) + "\n\n"
              f"- **{total:,} triangles** in Blender and {count:,} in the glTF index buffers. "
              f"{100*total/8000:.1f}% of the 8,000 limit.\n"
              f"- **{len(data):,} bytes** ({len(data)/1e6:.3f} MB).\n"
              f"- Dimensions in glTF order (X, height, Z) are **{dims[0]:.4f} × {dims[1]:.4f} × {dims[2]:.4f}**.\n" +
              "- Bounds are " + ", ".join(f"{ax} [{lo:.4f}, {hi:.4f}]" for ax,(lo,hi) in zip("XYZ",bounds)) + ".\n"
              "- Materials are " + ", ".join(materials) + ".\n"
              f"- One UV set and one {images[0][0]} × {images[0][1]} base-colour JPEG, quality 88. "
              f"Image uses bufferView {doc['images'][0]['bufferView']} and has no URI.\n"
              "- No animations, lights, cameras or external files in the GLB.\n")
    print(report, flush=True)
    assert images==[(SIZE,SIZE)] and total==count and total<=8000 and len(data)<6000000
    assert set(materials)==set(MATS) and {ob.name for ob in objects}==set(PARTS+(NAME,))
    assert all(abs(lo-l)<.02 and abs(hi-h)<.02 for (lo,hi),(l,h) in zip(bounds,[(-2.5,2.5),(0,6),(-2.5,2.5)]))
    note(report + """
## Construction and limits

The paving, granite bands, plain framed panels, courses, patina, waterlines,
scorch marks and dark edge wear share a single colour atlas. Basin slabs,
the rim breach, fallen bowl, damaged shaft, impact pits, debris and bent
lamp are part of the static geometry. Fountain 1 is on the negative X side.
The orthographic previews use the packed colour image and soft daylight.
The steps have clearance inside the kerb. The broken rim faces the front
on the positive X side. The other fountain holds the fallen upper dish.
Fine relief and surface dirt are baked into colour only. There is no
separate normal map, water, lighting effect or simulated destruction.
""")
    log("GLB re-import and binary checks passed.")

def verify():
    subprocess.run([bpy.app.binary_path,"-b","--factory-startup","--python-exit-code","1",
        "--python",str(Path(__file__).resolve()),"--","--verify"],check=True)

# Periodic value noise and irregular fracture paths, in tile space.
R = random.Random(1806)
field = [R.random()-.5 for _ in range(65536)]
def noise(x,y):
    i,j = floor(x),floor(y)
    a,b = x-i,y-j
    a *= a*(3-2*a)
    b *= b*(3-2*b)
    k = i + 271*j
    p = field[k&65535]
    q = field[(k+271)&65535]
    return (p+(field[(k+1)&65535]-p)*a)*(1-b)+(q+(field[(k+272)&65535]-q)*a)*b

def clamp(x):
    return 0 if x<0 else (1 if x>1 else x)
def seam(x):
    return abs(x-round(x))
def tone(c,a,t=0):
    return c[0]*a+t,c[1]*a+.28*t,c[2]*a-.62*t
def mix(a,b,t):
    return tuple(x+(y-x)*t for x,y in zip(a,b))

# A sparse lookup for branched surface cracks and local contact dirt.
class Lines:
    def __init__(self):
        self.grid = {}
    def line(self,x,y,a,b,w,depth=0):
        if depth:
            dx,dy = a-x,b-y
            f = R.uniform(-.26,.26)
            u,v = x+.48*dx-dy*f,y+.48*dy+dx*f
            self.line(x,y,u,v,w,depth-1)
            self.line(u,v,a,b,w*.93,depth-1)
            if depth==2 and R.random()<.32:
                self.line(u,v,u+.65*dy+.3*dx,v-.65*dx+.3*dy,.56*w,1)
            return
        for i in range(floor(10*(min(x,a)-3*w)),floor(10*(max(x,a)+3*w))+1):
            for j in range(floor(10*(min(y,b)-3*w)),floor(10*(max(y,b)+3*w))+1):
                self.grid.setdefault((i,j),[]).append((x,y,a-x,b-y,1/max((x-a)**2+(y-b)**2,1.e-12),w))
    def distance(self,x,y):
        d = 5
        for x0,y0,dx,dy,s,w in self.grid.get((floor(x*10),floor(y*10)),()):
            k = clamp(((x-x0)*dx+(y-y0)*dy)*s)
            d = min(d,hypot(x-x0-k*dx,y-y0-k*dy)/w)
        return d

# Each surface has a paint function and a texel budget. Charts are packed with
# four pixels of edge extrusion on each side, including at UV wrap seams.
charts = []
class Chart:
    def __init__(self,w,h,paint):
        self.w,self.h,self.paint = int(w),int(h),paint
        charts.append(self)
    def uv(self,u,v):
        return ((self.x+.5+u*(self.nx-1))/SIZE,(self.y+.5+v*(self.ny-1))/SIZE)
def pack():
    # Maximal empty rectangles, sorted by long side. Narrow strips can occupy
    # the space above an earlier chart even if they cross a previous cut.
    pad = 4
    def attempt(scale):
        free = [(0,0,SIZE,SIZE)]
        for c in sorted(charts,key=lambda c:max(c.w,c.h)+.62*min(c.w,c.h),reverse=True):
            c.nx = max(4,round(c.w*scale))
            c.ny = max(4,round(c.h*scale))
            w,h = c.nx+2*pad,c.ny+2*pad
            candidates = [(min(b-a-w,d-e-h),max(b-a-w,d-e-h),e,a)
                          for a,e,b,d in free if b-a>=w and d-e>=h]
            if not candidates: return False
            _,_,y,x = min(candidates)
            c.x,c.y = x+pad,y+pad
            newer = []
            for a,b,r,t in free:
                if x>=r or y>=t or x+w<=a or y+h<=b:
                    newer.append((a,b,r,t))
                    continue
                if x>a: newer.append((a,b,x,t))
                if y>b: newer.append((a,b,r,y))
                if x+w<r: newer.append((x+w,b,r,t))
                if y+h<t: newer.append((a,y+h,r,t))
            free = []
            for u in set(newer):
                a,b,r,t = u
                if r-a>=2*pad+4 and t-b>=2*pad+4 and not any(
                    u!=v and v[0]<=a and v[1]<=b and v[2]>=r and v[3]>=t for v in newer):
                    free.append(u)
        return True
    sc = SIZE/sqrt(sum((c.w+8)*(c.h+8) for c in charts))
    while not attempt(sc):
        sc *= .98
    log(len(charts),"charts. Texel scale",round(sc,3),"paving",charts[0].nx)
    return pad

# Rows are independent. Spread the pure Python paint functions across four
# local headless processes. Each rebuilds the deterministic chart descriptors,
# then paints every fourth scanline. No external Python installation is used.
STRIDE = 4
def paint_rows(lane,pad):
    pixels = array.array('f',[.26,.25,.235,1])*(SIZE**2//STRIDE)
    lut = [i/255 for i in range(256)]  # byte-backed image in sRGB
    def value(x):
        return lut[max(0,min(255,int(x+.5)))]
    for c in charts:
        W,H = c.nx,c.ny
        uu = [i/(W-1) for i in range(W)]
        for j in range((lane-c.y)%STRIDE,H,STRIDE):
            v = j/(H-1)
            pos = (((j+c.y)//STRIDE)*SIZE+c.x)*4
            for u in uu:
                a,b,d = c.paint(u,v)
                pixels[pos]=value(a)
                pixels[pos+1]=value(b)
                pixels[pos+2]=value(d)
                pos += 4
            pixels[pos:pos+4*pad] = pixels[pos-4:pos]*pad
            pos -= 4*W
            pixels[pos-4*pad:pos] = pixels[pos:pos+4]*pad
    return pixels

def bake():
    pad = pack()
    pixels = array.array('f',[0])*(SIZE**2*4)
    def insert(lane,strip):
        for i in range(SIZE//STRIDE):
            src,dst = 4*i*SIZE,4*(STRIDE*i+lane)*SIZE
            pixels[dst:dst+4*SIZE]=strip[src:src+4*SIZE]
    log("Baking the shared 2048 x 2048 sRGB atlas")
    with tempfile.TemporaryDirectory(prefix=".concorde-",dir=HERE) as tmpdir:
        jobs=[]
        for lane in range(1,STRIDE):
            target=Path(tmpdir)/str(lane)
            proc=subprocess.Popen([bpy.app.binary_path,"-b","--factory-startup","-t","1",
                "--python-exit-code","1","--python",str(Path(__file__).resolve()),
                "--","--scanlines",str(target)],stdout=subprocess.DEVNULL)
            jobs.append((lane,target,proc))
        insert(0,paint_rows(0,pad))
        for lane,target,proc in jobs:
            if proc.wait()==0 and target.is_file():
                rows=array.array('f')
                with target.open("rb") as f:rows.fromfile(f,SIZE**2*4//STRIDE)
            else:
                rows=paint_rows(lane,pad)
            insert(lane,rows)
    for c in charts:
        W,H=c.nx,c.ny
        for j in range(pad):
            for src,dst in [(c.y,c.y-1-j),(c.y+H-1,c.y+H+j)]:
                a = (src*SIZE+c.x-pad)*4
                b = (dst*SIZE+c.x-pad)*4
                l = (W+pad*2)*4
                pixels[b:b+l] = pixels[a:a+l]
    tmp = HERE/".concorde_bake.jpg"
    im = bpy.data.images.new("Concorde bake",width=SIZE,height=SIZE,alpha=False)
    im.colorspace_settings.name = "sRGB"
    im.pixels.foreach_set(pixels)
    im.update()
    im.file_format = "JPEG"
    im.save(filepath=str(tmp),quality=88)
    bpy.data.images.remove(im)
    im = bpy.data.images.load(str(tmp))
    im.name = "Concorde | stone and patina"
    im.pack()
    tmp.unlink()
    log("Packed baked JPEG",im.size[:],im.packed_file.size)
    return im

# Indexed mesh construction. Hold the local chart coordinates until packing.
class Mesh:
    def __init__(self,name):
        self.name=name
        self.verts=[]
        self.lookup={}
        self.polys=[]
        self.hard=set()
    def point(self,p):
        key = tuple(round(f,7) for f in p)
        if key not in self.lookup:
            self.lookup[key]=len(self.verts)
            self.verts.append(key)
        return self.lookup[key]
    def face(self,points,c,uv,mat,smooth=False):
        ids,tex = [],[]
        for p,q in zip(points,uv):
            idx = self.point(p)
            if idx not in ids:
                ids.append(idx)
                tex.append(q)
        if len(ids)>=3: self.polys.append((ids,c,tex,mat,smooth))
    def edge(self,p,q):
        self.hard.add(tuple(sorted((self.point(p),self.point(q)))))
    def count(self):
        return sum(len(f[0])-2 for f in self.polys)
    def object(self,root,mats):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.verts,[],[f[0] for f in self.polys])
        me.update()
        for name in MATS:
            if any(p[3]==name for p in self.polys): me.materials.append(mats[name])
        uv = me.uv_layers.new(name="Concorde")
        for f,(ids,c,local,mat,soft) in zip(me.polygons,self.polys):
            f.material_index = me.materials.find(mat)
            f.use_smooth = soft
            for index,xy in zip(f.loop_indices,local):
                uv.data[index].uv = c.uv(*xy)
        for e in me.edges:
            if tuple(sorted(e.vertices)) in self.hard: e.use_edge_sharp=True
        ob = bpy.data.objects.new(self.name,me)
        bpy.context.collection.objects.link(ob)
        ob.parent=root
        return ob

PINK=(170,144,135)
ASH=(140,135,129)
LIME=(145,138,123)
METAL=(65,79,69)
GOLD=(170,141,73)
IRON=(48,54,51)
GROUND=.033
L=2.145
pave_cracks=Lines()
dirt=Lines()

def paving(u,v):
    x,y = 5*u-2.5,5*v-2.5
    a,b = abs(x),abs(y)
    d = max(a,b)
    grain = noise(173*x,173*y)
    dirt1 = noise(3.4*x,3.4*y)
    dirt2 = noise(13*x,13*y)
    grit = noise(53*x,53*y)
    r = hypot(x,y)
    f = hypot(a-1.65,y)
    l = max(abs(a-L),abs(b-L))
    # Splayed corners and a dressed edging at the asphalt shoulders.
    boundary = min(a-.608,b-1.23,.7071*(a+b-2.49))
    edge = boundary+.013*grit+.019*dirt2
    # Closed courses of setts at the centre, arcs around each fountain and
    # long dressed gutters. Old asphalt survives beyond the paved roundels.
    flag = False
    color=(111,107,99)
    k = 1
    if l<.254:
        s,t = (a-L)*6+.5,(b-L)*6+.5
        flag=True
        color=(125,121,111)
    elif d>2.395:
        s,t = (d-2.395)/.105,(b if a>d-.0001 else a)/.272
        color=(123,119,109)
        flag=True
    elif r<1.43 and r<f+.035:
        if r>1.334:
            s,t = (r-1.334)/.096,atan2(y,x)*40/tau
            color=(131,125,113)
            flag=True
        elif r<.824:
            s,t = r/.165,atan2(y,x)*24/tau
            color=(124,119,113)
            flag=True
        else:
            s = (r-.824)/.085
            t = atan2(y,x)*(42+4*floor(s))/tau+.49*(floor(s)%2)
    elif f<1.08:
        if f<.825 or f>.991:
            s,t = (f-.825)/(.089 if f>.99 else .101),atan2(y,a-1.65)*32/tau
            if f>.99:s=(f-.991)/.089
            color=(127,122,110)
            flag=True
        else:
            s = (f-.825)/.083
            t = atan2(y,a-1.65)*(40+4*floor(s))/tau+.5*floor(s)
    elif edge<0:
        s = y/.084
        t = x/.137+.5*(floor(s)%2)
        if a<.62 and b>1.28:
            t = (a-.01)/.151
            s = b/.26+.5*(floor(t)%2)
            flag=True
            color=(119,114,105)
    elif edge<.103:
        t=(b if boundary==a-.608 else (a if boundary==b-1.23 else (a-b)*.7071))/.247
        s=edge/.103
        color=(124,117,106)
        flag=True
    else:
        color=(76,77,78)
        run=clamp(1-(edge-.103)*9)+clamp(1-(2.395-d)*9)+clamp(1-(l-.25)*10)
        k = .99+.157*dirt1+.13*grit-.209*run+.059*noise(1.6*x,22*y)
        k+=.093*clamp(1-abs(edge-.18)*17)
        s=t=None
    if s is not None:
        s+=grit*.059+dirt2*.036
        t+=grain*.035+grit*.024
        h=field[(floor(t)+619*floor(s))&65535]
        border = min(seam(s),seam(t)*1.36)
        k += h*(.116 if flag else .175)
        k -= .29*clamp(1-border*(16 if flag else 11))+.086*clamp(1-border*4)
        k += .044*clamp(1-abs(border-.103)*10)
    k += .123*dirt1+.133*dirt2+.128*grain+.09*grit
    k -= .23*clamp((.841-f)*12)+.23*clamp(1-abs(r-.844)*12)+.14*clamp(1-l*6)
    k -= .17*clamp(1-(2.5-d)*28)
    k -= .46*clamp(1.16-pave_cracks.distance(x,y))
    stain = clamp(1.1-dirt.distance(x,y)*.55+.33*dirt2)
    k -= .36*stain
    # Windblown soot with coarser grains in the splash zones.
    dust=clamp(.67+.72*dirt1+.4*dirt2+.19*grain-.68*min(
             hypot(x-1.83,y+1.19),hypot(x+.42,y-.93),hypot(x+.99,y+1.51),hypot(x-.18,y+.88)))
    k-=.225*dust+.13*clamp(.3-dirt2-.74*dirt1)
    k-=.25*clamp((grit+.41*grain-.21)*7)*clamp(2*dust+stain)
    return tone(color,k,2.5*dirt1+3*dirt2+2*stain+4*dust)

def aged(c,shade=1,seed=None):
    j = R.random()*30 if seed is None else seed
    def paint(u,v):
        return tone(c,shade*(.97+.12*noise(7*u,j+7*v)+.13*noise(42*u,j+42*v)
            -.115*clamp(1-min(u,1-u,v,1-v)*10)))
    return paint

def slab(m):
    c=Chart(1270,1270,paving)
    p=[(-2.5,-2.5),(2.5,-2.5),(2.5,2.5),(-2.5,2.5)]
    quad=[(0,0),(1,0),(1,1),(0,1)]
    m.face([(x,y,GROUND) for x,y in p],c,quad,"Paving")
    c=Chart(330,12,lambda u,v:tone((89,84,79),.6+.22*v+noise(180*u,v)*.13-.21*clamp(1-seam(23*u)*16)))
    for i,(x,y) in enumerate(p):
        a,b=p[(i+1)%4]
        m.face([(x,y,0),(a,b,0),(a,b,GROUND),(x,y,GROUND)],c,quad,"Paving")
    m.face([(x,y,0) for x,y in p[::-1]],c,quad,"Paving")

# Courses and turnings share a strip unwrapped by profile arc length. The
# third component of a station is local occlusion underneath mouldings.
def sweep(m,stations,n,center,mat,color,res,kind="",*,joints=0,angle=0,missing=0,
          bevel=0,transform=None,flutes=(),smooth=False,fracture=False):
    arc=[0]
    for (r,z,_),(r2,z2,_) in zip(stations,stations[1:]):
        arc.append(arc[-1]+hypot(r-r2,z-z2))
    length=arc[-1]
    side = max(st[0] for st in stations)
    seed = R.uniform(1,44)
    around = side*(8 if bevel else tau)
    def paint(u,v):
        dist=v*length
        i=min(len(arc)-2,bisect.bisect_right(arc,dist)-1)
        k=clamp((dist-arc[i])/(arc[i+1]-arc[i]))
        r,z,h=stations[i]
        r1,z1,h1=stations[i+1]
        z=z+(z1-z)*k
        lum=h+(h1-h)*k
        x=around*u
        a=noise(x*10+seed,dist*8)
        b=noise(x*47,dist*45+seed)
        g=noise(157*x,dist*157)
        streak=noise(39*x+seed,dist*3)+.6*noise(96*x,dist*6)
        drip=clamp(.2+streak*1.55)
        lum += .092*a+.119*b+.102*g
        if joints:
            d=seam(u*joints+.014*b)*(around/joints)
            lum+=.068*field[(floor(u*joints)+int(seed*100))&65535]
            lum-=.28*clamp(1-d*153)+.08*clamp(1-d*54)
        if bevel:
            lum-=.126*clamp(1-seam(u*4)*19)
        if mat=="Stone":
            if abs(z-z1)<.00001:
                # Reduce streaking on horizontal returns.
                drip*=.32
            lum-=.198*drip*(.48+clamp(1-8*min(abs(z-.36),abs(z-1.235),abs(z-.16))))
            if kind=="rim":
                lum-=.2*clamp(1-(z-.04)*24)
                lum-=.144*clamp(1-abs(dist-.078)*240)
                if i>4: lum-=.19*clamp(1-(z-.12)*26)
            if kind=="die":
                lum-=.105*clamp(1-abs(z-.51)*115)
                lum-=.13*clamp(1-abs(z-1.165)*84)
                lum-=.11*clamp(1-abs(z-.81)*55)
                lum-=.10*clamp(1-abs(z-1.385)*100)
                lum-=.30*clamp(1-abs(z-1.25)*6)*drip
                lum-=.19*clamp(1-abs(z-1.5)*6)*(1+streak)
            return tone(color,lum,3*a+b)
        # The casting is dark in the hollows, with patina gathering in runs.
        if kind=="lamp":
            if 11<=i<=12:
                pane=seam(u*n)
                sidewall=clamp((pane-.067)*19)*clamp(min(z-.621,.761-z)*115)
                return mix(tone(IRON,lum),tone((119,123,112),.85+a*.13+.06*k),sidewall)
            return tone(color,lum+.05*cos(tau*u*12),1.5*a)
        patina=clamp(.19+streak*.61+a*.7)
        lum+=.17*a+.08*b-.13*drip
        if kind in ("bowl","column"):
            step=seam(u*(12 if kind=="bowl" else 10))
            rib=clamp((step-.09)*4.8)-.5
            if (kind=="bowl" and i<=3) or (kind=="column" and 4<=i<=9):
                lum+=rib*.24
                lum-=.18*clamp(1-step*18)
                patina+=.22*clamp(1-step*8)
            if kind=="bowl":
                if i==5:
                    lum+=.16*cos(u*36*tau)
                if i>=7:
                    lum+=.102*cos(u*12*tau)
                    lum-=.18*clamp(1-abs(v-.805-a*.018)*42)
        return (color[0]*lum-3*patina,color[1]*lum+10*patina,color[2]*lum+9*patina)
    c=Chart(*res,paint)
    rows=[]
    end = n-missing
    for j,(r,z,h) in enumerate(stations):
        row=[]
        cut = [.013,-.016,-.054,-.033,.025,.003,-.04,.012,-.019,.006]
        for i in range(end+1):
            if bevel:
                p=r-min(r,bevel)
                x,y=[(-p,-r),(p,-r),(r,-p),(r,p),(p,r),(-p,r),(-r,p),(-r,-p)][i%8]
            else:
                a=angle+tau*i/n
                if fracture and i in (0,end):
                    a+=cut[(j+3*int(i==end))%len(cut)]
                rad=r*(.905 if i%2 and j in flutes else 1.)
                x,y=rad*cos(a),rad*sin(a)
            q=(x,y,z)
            if transform:q=transform(q,j)
            row.append(tuple(q[k]+center[k] for k in range(3)))
        rows.append(row)
    def fraction(i):
        return (i//2+(.5*bevel/side if not i%2 else 1-.5*bevel/side))/4 if bevel else i/n
    for j in range(len(rows)-1):
        p,q=rows[j],rows[j+1]
        lo,hi=arc[j]/length,arc[j+1]/length
        for i in range(end):
            a,b=fraction(i),fraction(i+1)
            if bevel and i==7:b=1
            m.face([p[i],p[i+1],q[i+1],q[i]],c,[(a,lo),(b,lo),(b,hi),(a,hi)],mat,smooth)
            if smooth:
                m.edge(p[i],p[i+1])
                m.edge(q[i],q[i+1])
    if fracture:
        for idx in (0,end):
            pts = [r[idx] for r in rows]
            a=angle+tau*idx/n
            pts.extend([(center[0]+r*cos(a),center[1]+r*sin(a),z) for r,z in [(.62,.122),(.62,.044)]])
            cap=Chart(32,48,aged((110,102,88)))
            if idx==end: pts=pts[::-1]
            m.face(pts,cap,[(clamp((hypot(p[0]-center[0],p[1]-center[1])-.62)/.14),
                            clamp((p[2]-.03)/.16)) for p in pts],mat)
    return rows

def kerb(m):
    sweep(m,[(.883,.031,.61),(.886,.082,.96),(.876,.095,1.05),(.817,.095,1),
             (.807,.084,.88),(.807,.032,.61)],28,(0,0,0),"Stone",LIME,(670,35),joints=24,angle=pi/32)

def lamps(m):
    # A hexagonal unlit carriage lantern on an iron post with a stone footing.
    lantern=[(.069,.068,.73),(.069,.101,1.07),(.046,.123,.9),(.04,.199,1),
             (.029,.218,.8),(.017,.247,1),(.013,.545,1.04),(.028,.554,1.2),
             (.024,.587,.86),(.047,.608,1),(.047,.621,.78),(.038,.623,1),
             (.059,.747,1.1),(.065,.76,.98),(.072,.769,1.23),(.023,.807,.94),
             (.018,.828,1.1),(0,.849,.98)]
    for sx,sy in [(-1,-1),(-1,1),(1,1),(1,-1)]:
        loc=(sx*L,sy*L,0)
        def bend(p,j):
            x,y,z=p
            if sx!=1 or sy!=-1 or j<4:return p
            q=Quaternion(Vector((-.24,-.97,0)).normalized(),1.28 if j>4 else .67)
            return q@Vector((x,y,z-.204))+Vector((0,0,.204))
        sweep(m,[(.103,.03,.63),(.103,.06,.94),(.09,.071,1.02),(0,.071,.74)],
              8,loc,"Stone",ASH,(73,20),bevel=.023)
        sweep(m,lantern,6,loc,"Bronze",IRON,(80,124),"lamp",transform=bend,angle=.19)
        if sx==1 and sy==-1:
            for dx,dy in [(-.25,.09),(.14,.17),(-.06,-.19)]:
                pave_cracks.line(L,-L,L+dx,-L+dy,.008,3)

def pedestal(m):
    # Square stepped socle, die and oversailing cornice.
    profile=[(.577,.031,.56),(.577,.081,.94),(.565,.097,1.12),(.517,.097,.67),
             (.517,.151,.97),(.506,.169,1.12),(.456,.169,.65),(.456,.242,.91),
             (.442,.255,1),(.421,.255,.8),(.421,.312,.95),(.392,.341,1.03),
             (.37,.346,.72),(.37,.389,1),(.349,.403,.83),(.349,1.214,.87),
             (.37,1.214,.57),(.37,1.255,1),(.421,1.291,.87),(.45,1.295,.63),
             (.45,1.375,1),(.428,1.393,1.05),(.362,1.393,.78),(.362,1.439,.97),
             (.327,1.469,1.02),(.263,1.469,.73),(.263,1.504,.86),(0,1.504,.62)]
    sweep(m,profile[:7],8,(0,0,0),"Stone",ASH,(665,58),"step",joints=16,bevel=.045)
    sweep(m,profile[6:],8,(0,0,0),"Stone",ASH,(614,320),"die",bevel=.019)
    for i in range(4): panel(m,i)

def panel(m,side):
    # The relief is a blind raised rectangle, integral to the granite die.
    # Radial cuts in the face carry the two impact depressions.
    pits=[(.105,.077,.079),(-.071,-.109,.053),None,None]
    pit=pits[side]
    fissures=Lines()
    if pit:
        x0,y0,r=pit
        for j in range(8):
            a=tau*(j+R.random())/8
            span=r*R.uniform(1.45,3.05)
            fissures.line(x0,y0,x0+cos(a)*span,y0+sin(a)*span,.0065,3)
    def paint(u,v):
        x,y=(u-.5)*.586,(v-.5)*.696
        d=min(.293-abs(x),.348-abs(y))
        g=noise(x*144,y*144)
        a=noise(x*14+8*side,y*14)
        streak=noise(x*55+side,3*y)+.47*noise(x*117,y*6)
        k=.995+.135*g+.08*a+.084*noise(58*x,58*y)
        k-=.17*clamp(1-d*15)+.37*clamp(1-abs(d-.035)*129)
        k-=.1*clamp(1-abs(d-.049)*174)
        k-=.34*clamp(.55+streak*1.3)*clamp(1-(.34-y)*3.7)
        k-=.12*clamp(1-(y+.35)*8)
        k+=.066*streak
        if pit:
            rad=hypot(x-x0,y-y0)/r+.31*a+.11*g
            k-=.41*clamp(1.5-rad)+.23*clamp(1-rad*1.9)
            k-=.35*clamp(1.17-fissures.distance(x,y))
            k-=.15*clamp(1-abs(x-x0)*9)*clamp(1-abs(y-y0+.064)*6)
        return tone(ASH,k,3*a)
    c=Chart(147,174,paint)
    def vert(x,y,d):
        return ((x,-d),(d,x),(-x,d),(-d,-x))[side]+(.807+y,)
    def draw(ring):
        m.face([vert(*p) for p in ring],c,[(.5+x/.586,.5+y/.696) for x,y,d in ring],"Stone")
    prev=None
    for inset,d in [(0,.348),(.009,.368),(.022,.368),(.031,.354),(.044,.355),(.056,.372)]:
        w,h=.293-inset,.348-inset
        pts=[(-w,-h,d),(w,-h,d),(w,h,d),(-w,h,d)]
        if prev:
            for i in range(4):draw([prev[i-1],prev[i],pts[i],pts[i-1]])
        prev=pts
    if not pit:
        draw(pts)
        return
    ring=[[],[],[]]
    for j,p in enumerate(pts):
        q=pts[(j+1)%4]
        for s in range(4):
            x=p[0]+(q[0]-p[0])*s/4
            y=p[1]+(q[1]-p[1])*s/4
            span=hypot(x-x0,y-y0)
            for k,(rad,depth) in enumerate([(span,0),(r*R.uniform(.63,1.28),0),
                                           (r*R.uniform(.26,.59),R.uniform(.009,.019))]):
                ring[k].append((x0+(x-x0)*rad/span,y0+(y-y0)*rad/span,d-depth))
    for j in range(16):
        for outside,inside in zip(ring,ring[1:]):
            draw([outside[j-1],outside[j],inside[j],inside[j-1]])
        draw([ring[2][j-1],ring[2][j],(x0,y0,d-.022)])

def shaft(m):
    # Vary the width of a narrow arris cut on the south-east corner. The
    # stepped profile exposes an irregular, darker fracture across both faces.
    zs=[1.502,1.77,1.812,1.954,2.013,3.49,3.58,3.70,3.765,3.89,4.059,4.11,5.752]
    chips=[.006,.006,.034,.013,.006,.006,.047,.036,.086,.047,.026,.006,.005]
    def facepaint(side):
        def paint(u,v):
            x=u-.5
            y=4.25*v
            xx=u+side
            a=noise(6*xx,y*12)
            b=noise(21*xx,y*52)
            g=noise(85*xx,y*184)
            run=noise(xx*34,2.2*y)
            t=.986+.097*a+.088*b+.15*g+.049*run+.05*v
            # Three very shallow recessed strips, left entirely blank.
            end=clamp(min(y-.105,4.13-y)*48)
            margin=min(.383-abs(x),.116-abs(x-.265*round(x/.265)))
            t-=end*(.063*clamp(margin*88)+.14*clamp(1-abs(margin)*89))
            t+=end*.062*clamp(1-abs(margin-.022)*88)
            t-=.142*clamp(1-min(u,1-u)*16)
            t-=.16*clamp(1-(4.25-y)*15)
            t-=.09*clamp(1-abs(y-.075)*167)
            # A plume rises from the burnt lower corner, fading up the shaft.
            height=.31+.45*max(0,1-abs(1-xx)*1.83)+.14*noise(8*xx,y*2)+.18*run
            soot=clamp(1-y/max(.05,height)+.14*b)*clamp(1.8-y*1.75)
            t-=.595*soot+.142*clamp(1-y*1.3)
            if side<2:
                t-=.14*clamp(1-abs(xx-1)*3.6)*clamp(1-abs(y-2.31)*4)
            return tone(PINK,t,3*a+b-3*soot)
        return paint
    cs=[Chart(124,1210,facepaint(i)) for i in range(4)]
    cut=Chart(35,552,aged((121,100,91),.93))
    rows=[]
    for j,z in enumerate(zs):
        w=.211-.074*(z-1.502)/4.25
        c=chips[j]
        t=.005
        xy=[(-w+t,-w),(w-c,-w),(w,-w+c*.82),(w,w-t),
            (w-t,w),(-w+t,w),(-w,w-t),(-w,-w+t)]
        rows.append([((x,y,z+((-.039 if i==2 else .012) if i in (1,2) and 5<j<11 else 0)),((1+(x,y,-x,-y)[i//2]/w)*.5,(z-1.502)/4.25)) for i,(x,y) in enumerate(xy)])
    for p,q in zip(rows,rows[1:]):
        for i in range(8):
            j=(i+1)%8
            group=[p[i],p[j],q[j],q[i]]
            pos,uv=zip(*group)
            c=cs[i//2]
            if i%2:
                c=cut
                uv=[(0,p[i][1][1]),(1,p[i][1][1]),(1,q[i][1][1]),(0,q[i][1][1])]
            m.face(pos,c,uv,"Granite")
    def gild(u,v):
        g=noise(76*u,76*v)
        a=noise(9*u,9*v)
        fac=.995+.148*a+.104*g-.2*clamp(1-v*11)-.13*clamp(1-seam(u*4)*16)
        return tone(GOLD,fac,6*a)
    c=Chart(257,73,gild)
    for j in range(4):
        p=[(-.137,-.137),(.137,-.137),(.137,.137),(-.137,.137)]
        a,b=p[j],p[(j+1)%4]
        m.face([a+(5.752,),b+(5.752,),(0,0,6)],c,
               [(j/4,0),((j+1)/4,0),((j+.5)/4,1)],"Gilt")

# Clip individual floor slabs to an irregular Voronoi partition. The lifted
# pieces stop short of their neighbours, exposing the dirt below the bed.
def clip_cell(poly,a,b,h):
    out=[]
    for i,(x,y) in enumerate(poly):
        u,v=poly[i-1]
        f,g=a*x+b*y-h,a*u+b*v-h
        if (f>0)!=(g>0):
            t=g/(g-f)
            out.append((u+t*(x-u),v+t*(y-v)))
        if f<=0:out.append((x,y))
    return out

def dry_floor(m,cx):
    marks=Lines()
    spots=[(0,0)]
    while len(spots)<20:
        x,y=R.uniform(-.59,.59),R.uniform(-.59,.59)
        if hypot(x,y)<.608 and min(hypot(x-a,y-b) for a,b in spots)>.141:
            spots.append((x,y))
    for j in range(8):
        a=j*tau/8+R.random()*.23
        marks.line(.149*cos(a),.149*sin(a),.64*cos(a+.24),.64*sin(a+.24),.007,4)
    def paint(u,v):
        x,y=(u-.5)*1.32,(v-.5)*1.32
        r=hypot(x,y)
        a=noise(8*x+cx,8*y)
        b=noise(36*x,36*y)
        g=noise(152*x,152*y)
        tide=r+.037*a+.015*b
        k=.91+.29*a+.178*b+.132*g
        k-=.285*clamp(1-(.65-r)*11)+.28*clamp(1-(r-.145)*9)
        k-=.102*clamp(1-abs(tide-.522)*21)+.22*clamp(1-abs(tide-.547)*133)
        k-=.485*clamp(1.32-marks.distance(x,y))+.114*clamp(1-marks.distance(x,y)*.38)
        return tone((131,121,100),k,6*a+2*g)
    chart=Chart(289,289,paint)
    side=Chart(39,13,aged((57,51,45)))
    for x,y in spots:
        poly=[(.65*cos(tau*j/32),.65*sin(tau*j/32)) for j in range(32)]
        for u,v in spots:
            if (u,v)!=(x,y):
                poly=clip_cell(poly,u-x,v-y,(u*u+v*v-x*x-y*y)/2)
        z=R.uniform(.058,.071)
        dx,dy=R.uniform(-.043,.043),R.uniform(-.043,.043)
        if R.random()<.17: z+=.015
        rim=[]
        for j,(u,v) in enumerate(poly):
            f=R.uniform(.94,.983)
            a,b=x+(u-x)*f,y+(v-y)*f
            rim.append((a,b))
            marks.line(u,v,*poly[j-1],.009)
        xyz=[(cx+a,b,max(.051,z+dx*(a-x)+dy*(b-y))) for a,b in rim]
        m.face(xyz,chart,[(.5+a/1.32,.5+b/1.32) for a,b in rim],"Stone")
        for i,p in enumerate(xyz):
            q=xyz[i-1]
            m.face([q[:2]+(.043,),p[:2]+(.043,),p,q],side,[(0,0),(1,0),(1,1),(0,1)],"Stone")

def fountain(m,cx,broken):
    # The breach is on the right fountain. The left one lost its top tier.
    pos=(cx,0,0)
    gap=0 if broken else 3
    start=-1.042
    sweep(m,[(.747,.032,.68),(.747,.071,.89),(.726,.085,.8),(.726,.139,.94),
             (.755,.151,.77),(.755,.181,1),(.74,.193,1.065),(.638,.193,.97),
             (.631,.17,.76)],32,pos,"Stone",LIME,(697,67),"rim",
          joints=24,angle=start,missing=gap,fracture=bool(gap))
    sweep(m,[(.646,.044,.5),(0,.044,.65)],32,pos,"Stone",(88,78,68),(64,12))
    dry_floor(m,cx)
    # Wide dark metal lining with an exposed silt line below the coping.
    sweep(m,[(.631,.17,1),(.62,.122,1.08),(.62,.044,.55)],32,pos,"Bronze",METAL,(430,24),"liner",
          angle=start,missing=gap)
    # A plain vase-shaped, fluted casting supports the two dishes.
    foot=[(.178,.056,.59),(.178,.107,.89),(.15,.126,1.17),(.117,.133,.74),
          (.111,.171,1.08),(.142,.208,1.15),(.134,.26,1.04),(.081,.339,.97),
          (.074,.393,.88),(.1,.414,1.2),(.093,.438,.74),(.131,.456,.91),(.141,.49,.72)]
    sweep(m,foot,12,pos,"Bronze",METAL,(159,90),"column",flutes=(5,6,7),smooth=True)
    def dish(rad,base,scale,n,pose=None):
        prof=[(.087,-.01,.6),(.147,.042,.86),(.284,.091,1.095),(.351,.153,.91),
              (.353,.17,.69),(.38,.181,1.32),(.38,.205,1.09),(.368,.217,1.38),
              (.338,.206,.78),(.306,.166,.86),(.216,.118,.59),(.096,.099,.39),(0,.099,.55)]
        sweep(m,[(r*rad/.38,base+z*scale,h) for r,z,h in prof],n,pos,"Bronze",METAL,
              (345,108) if n==20 else (203,64),"bowl",transform=pose,flutes=(2,3),smooth=True)
    dish(.38,.455,1,20)
    lower=[(.121,.54,.58),(.116,.586,1),(.079,.62,.9),(.069,.671,1.13),
           (.045,.727,.9),(.046,.756,1.04),(.067,.778,1.19),(.061,.804,.77)]
    if broken:lower+=[(.039,.822,.55),(0,.819,.73)]
    def snapped(p,i):
        x,y,z=p
        if i>=8:z+=.01*sin(77*x+23*y)
        return (x,y,z)
    sweep(m,lower,10,pos,"Bronze",METAL,(95,57),"column",transform=snapped if broken else None,smooth=True)
    rot=Quaternion(Vector((.913,-.409,0)).normalized(),1.013)
    offset=Vector((.383,-.236,.248))
    def fallen(p,j):
        return rot@(Vector(p)-Vector((0,0,1.048)))+offset
    pose=fallen if broken else None
    upper=[(.041,.797,.63),(.066,.825,1.05),(.076,.869,1.1),(.048,.911,.78),
           (.049,.935,1.13),(.075,.958,.84)]
    sweep(m,upper,10,pos,"Bronze",METAL,(87,38),"column",transform=pose,smooth=True)
    dish(.209,.935,.565,14,pose)
    finial=[(.051,.987,.71),(.056,1.049,1.11),(.024,1.078,.9),(.036,1.128,1.16),
            (.023,1.17,1.04),(0,1.204,.91)]
    # The upper finial is missing from the snapped casting.
    if not broken:
        sweep(m,finial,10,pos,"Bronze",METAL,(62,52),"column",smooth=True)

def fragment(m,x,y,z,size,aspect,h,theta,color,mat,n=4):
    # Chipped trapezoidal stone with a slanted upper plane.
    lower=[]
    upper=[]
    c=Chart(max(9,size*193),max(8,aspect*size*191),aged(color,R.uniform(.68,.98)))
    for i in range(n):
        a=tau*i/n+.73+R.uniform(-.16,.16)
        dx,dy=cos(a)*size*.63*R.uniform(.72,1.18),sin(a)*size*aspect*.65
        u,v=dx*cos(theta)-dy*sin(theta),dx*sin(theta)+dy*cos(theta)
        lower.append((x+u,y+v,z))
        f=R.uniform(.56,.97)
        upper.append((x+u*f,y+v*f,z+h*R.uniform(.53,1.32)))
    m.face(upper,c,[(.5+.49*cos(i*tau/n),.5+.49*sin(i*tau/n)) for i in range(n)],mat)
    for i in range(n):
        m.face([lower[i-1],lower[i],upper[i],upper[i-1]],c,[(0,0),(1,0),(1,1),(0,1)],mat)
    if z<.04:dirt.line(x,y,x+.05*size,y+.05*size,.46*size)

def fragments(m):
    # Two displaced lengths of coping and an exposed broken core.
    for x,y,size,ang,h in [(1.68,-.861,.226,.17,.097),(1.934,-.807,.197,.89,.121),
                           (1.816,-.692,.109,-.77,.095),(2.032,-.944,.13,.62,.068)]:
        fragment(m,x,y,.031,size,.65,h,ang,LIME,"Stone",5)
    for x,y,r in [(1.8,-.824,.285),(.36,-.89,.17),(-1.84,-1.34,.21),(-.5,.76,.12)]:
        dirt.line(x-.27*r,y,x+r*.35,y-r*.32,r)
        for j in range(5):
            ang=R.uniform(0,tau)
            k=R.uniform(1.1,2.7)
            pave_cracks.line(x,y,x+k*r*cos(ang),y+k*r*sin(ang),R.uniform(.006,.014),4)
    regions=[(1.79,-.98,.47,16,LIME),(1.38,-1.33,.52,7,LIME),
             (.39,-.96,.29,10,ASH),(.79,-.42,.18,6,PINK),(-1.81,-1.31,.52,10,LIME),
             (-.52,.88,.35,7,ASH),(-1.23,.84,.3,6,LIME),(.41,1.39,.47,6,ASH),
             (-.85,-1.89,.29,5,ASH),(1.99,1.08,.31,6,LIME)]
    for x0,y0,r,count,col in regions:
        for j in range(round(count*.696)):
            d=R.random()**.67*r
            ang=R.uniform(0,tau)
            x,y=x0+d*cos(ang),y0+d*sin(ang)
            if hypot(abs(x)-1.65,y)<.769 or max(abs(x),abs(y))>2.41:continue
            z=.032 if not (.80<hypot(x,y)<.89) else .094
            s=R.uniform(.026,.091)*(1.35-.65*d/r)
            fragment(m,x,y,z,s,R.uniform(.52,1.2),s*R.uniform(.38,.81),ang,col,
                     "Granite" if col==PINK else "Stone",R.choice([3,4,4,5]))

def weather():
    for p,q in [((1.91,2.12),(1.28,1.49)),((1.46,1.63),(1.71,1.12)),
                ((-.92,2.42),(-1.58,1.38)),((-.99,1.94),(-.7,1.81)),
                ((-2.4,.66),(-2.07,1.97)),((-.11,-1.46),(-.87,-1.98)),
                ((1.76,-1.33),(1.02,-1.91)),((1.64,-1.4),(2.41,-1.19)),
                ((-.62,-.01),(-.32,-.81)),((.29,.69),(.72,.57))]:
        pave_cracks.line(*p,*q,R.uniform(.006,.011),5)
    dirt.line(1.64,-.8,1.64,-1.19,.163)
    dirt.line(-1.84,-1.39,-2.04,-1.1,.12)
    dirt.line(-.87,1.03,-.49,1.07,.14)

def construct():
    base,mon,left,right=[Mesh(name) for name in PARTS]
    slab(base)
    kerb(base)
    lamps(base)
    pedestal(mon)
    shaft(mon)
    fountain(left,-1.65,True)
    fountain(right,1.65,False)
    fragments(base)
    weather()
    group=[base,mon,left,right]
    log("Geometry",[(m.name,m.count()) for m in group],"total",sum(m.count() for m in group))
    return group

def materials(image):
    mats={}
    for i,key in enumerate(MATS):
        mat=bpy.data.materials.new(key)
        if mat.node_tree is None: mat.use_nodes=True
        tree=mat.node_tree
        shader=tree.nodes.get("Principled BSDF")
        shader.inputs['Roughness'].default_value=(.93,.94,.83,.98,.79)[i]
        shader.inputs['Metallic'].default_value=(0.,0.,.26,0.,.36)[i]
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.image=image
        tex.location=(-440,260)
        tree.links.new(tex.outputs["Color"],shader.inputs["Base Color"])
        mats[key]=mat
    return mats

def export(group):
    root=bpy.data.objects.new(NAME,None)
    bpy.context.collection.objects.link(root)
    atlas=bake()
    mats=materials(atlas)
    model=[m.object(root,mats) for m in group]
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',export_yup=True,
        export_texcoords=True,export_normals=True,export_apply=True,export_materials='EXPORT',
        export_keep_originals=False,export_image_format="AUTO",export_image_quality=88,
        export_jpeg_quality=88,export_cameras=False,export_lights=False,export_animations=False)
    # Blender can emit one identical glTF texture record per material even
    # when there is only one packed JPEG. Canonicalise those references.
    data=GLB.read_bytes()
    length=struct.unpack_from("<I",data,12)[0]
    doc=json.loads(data[20:20+length])
    assert len(doc["images"])==1 and all(t==doc["textures"][0] for t in doc["textures"])
    doc["textures"]=doc["textures"][:1]
    doc["images"][0]["name"]="Concorde"
    for material in doc["materials"]:
        material["pbrMetallicRoughness"]["baseColorTexture"]["index"]=0
    js=json.dumps(doc,separators=(",",":")).encode()
    js+=b" "*(-len(js)%4)
    tail=data[20+length:]
    GLB.write_bytes(struct.pack("<4sIII4s",b"glTF",2,20+len(js)+len(tail),len(js),b"JSON")+js+tail)
    log("Wrote",GLB.name,GLB.stat().st_size)
    return model

def stage():
    # Only constructed once the export is complete.
    bpy.ops.mesh.primitive_plane_add(size=50,location=(0,0,-.002))
    ob=bpy.context.object
    mat=bpy.data.materials.new("Preview street")
    ob.data.materials.append(mat)
    if mat.node_tree is None: mat.use_nodes=True
    n=mat.node_tree.nodes
    wire=mat.node_tree.links.new
    geom=n.new("ShaderNodeNewGeometry")
    stone=n.new("ShaderNodeTexBrick")
    stone.inputs["Scale"].default_value=1
    stone.inputs["Brick Width"].default_value=.59
    stone.inputs["Row Height"].default_value=.342
    stone.inputs["Mortar Size"].default_value=.004
    stone.inputs["Mortar Smooth"].default_value=.74
    stone.inputs["Color1"].default_value=(.127,.132,.137,1)
    stone.inputs["Color2"].default_value=(.111,.116,.119,1)
    stone.inputs["Mortar"].default_value=(.082,.083,.085,1)
    wire(geom.outputs['Position'],stone.inputs['Vector'])
    grain=n.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value=13
    grain.inputs["Detail"].default_value=5
    grain.inputs["Roughness"].default_value=.72
    wire(geom.outputs['Position'],grain.inputs['Vector'])
    mixnode=n.new("ShaderNodeMixRGB")
    mixnode.blend_type="MULTIPLY"
    mixnode.inputs[0].default_value=.52
    wire(stone.outputs["Color"],mixnode.inputs[1])
    wire(grain.outputs["Fac"],mixnode.inputs[2])
    shader=n["Principled BSDF"]
    shader.inputs["Roughness"].default_value=1
    wire(mixnode.outputs[0],shader.inputs["Base Color"])
    light=bpy.data.lights.new("Cloud-filtered daylight","SUN")
    sun=bpy.data.objects.new("Daylight",light)
    bpy.context.collection.objects.link(sun)
    sun.rotation_euler=Vector((5.5,3.4,-6.5)).to_track_quat('-Z','Y').to_euler()
    light.energy=2.78
    light.angle=math.radians(19)
    light.color=(1,.954,.884)
    scene=bpy.context.scene
    world=bpy.data.worlds.new("Cloud cover")
    scene.world=world
    if world.node_tree is None: world.use_nodes=True
    bg=world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value=(.805,.89,1,1)
    bg.inputs[1].default_value=.79

def previews(objects):
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=9
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_min_samples=3
    scene.cycles.adaptive_threshold=.12
    scene.cycles.max_bounces=2
    scene.cycles.diffuse_bounces=1
    scene.cycles.use_denoising=True
    scene.render.resolution_x=scene.render.resolution_y=1280
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.film_transparent=False
    scene.view_settings.view_transform='Standard'
    scene.view_settings.exposure=-.19
    stage()
    cam=bpy.data.cameras.new("Orthographic")
    cam.type='ORTHO'
    ob=bpy.data.objects.new("Preview camera",cam)
    bpy.context.collection.objects.link(ob)
    scene.camera=ob
    verts=[o.matrix_world@v.co for o in objects for v in o.data.vertices]
    for name,az,el,margin in [('preview',26,50,1.125),('preview-top',0,90,1.103)]:
        ob.rotation_euler=(math.radians(90-el),0,math.radians(az))
        mat=ob.rotation_euler.to_matrix()
        view=[mat.transposed()@v for v in verts]
        x,y=[(min(vals),max(vals)) for vals in zip(*view)][:2]
        ob.location=mat@Vector((sum(x)/2,sum(y)/2,24))
        cam.ortho_scale=margin*max(x[1]-x[0],y[1]-y[0])
        scene.render.filepath=str(HERE/(name+".png"))
        log("Rendering",name)
        bpy.ops.render.render(write_still=True)
    log("Previews finished")

def main():
    if "--verify" in sys.argv:
        check_file()
        return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "--scanlines" in sys.argv:
        target=Path(sys.argv[-1])
        assert target.parent.parent==HERE and target.parent.name.startswith(".concorde-")
        construct()
        with target.open('xb') as f:paint_rows(int(target.name),pack()).tofile(f)
        return
    group=construct()
    count=sum(m.count() for m in group)
    note(f"Rebuilding {count:,} triangles. Export and re-import measurements are pending.\n")
    assert count<=8000
    model=export(group)
    verify()
    previews(model)

if __name__=="__main__":
    main()
