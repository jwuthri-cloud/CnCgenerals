"""Build, texture, render and export an original 8x8 ore hauler. Blender 5.3.1."""
import bpy
import bmesh
import math
import subprocess
import random
import struct
import sys
import tempfile
import zlib
from pathlib import Path
from collections import Counter
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

ROOT = Path(__file__).resolve().parent
TAU = math.tau
V = Vector
rng = random.Random(4318)
def verify_export():
    """Re-import from disk in a separate factory-startup Blender process."""
    import json
    model=ROOT/'hauler.glb'
    raw=model.read_bytes()
    assert raw[:4]==b'glTF'
    gltf=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(model))
    objs=dict((o.name,o) for o in bpy.context.scene.objects)
    expected={'Harvester':None,'Body':'Harvester','Wheels':'Harvester','Bin':'Harvester',
              'Load':'Bin','Scoop':'Harvester'}
    assert {k:o.parent.name if o.parent else None for k,o in objs.items()}==expected
    mats=sorted(m.name for m in bpy.data.materials)
    assert mats==sorted(['Paint','Olive','Dark','TeamColor','Metal','Ore'])
    assert not any(gltf.get(k) for k in ('animations','cameras','skins'))
    assert not any(o.type in ('CAMERA','LIGHT') for o in objs.values())
    assert len(raw)<5000000
    verts,faces,kinds=[],[],[]
    totals={}
    bymat={}
    for name in expected:
        obj=objs[name]
        if obj.type=='EMPTY': continue
        mesh=obj.data
        assert len(mesh.uv_layers)==1
        mesh.calc_loop_triangles()
        totals[name]=len(mesh.loop_triangles)
        bymat[name]=', '.join(sorted(slot.name for slot in mesh.materials))
        off=len(verts)
        verts.extend(obj.matrix_world@v.co for v in mesh.vertices)
        for poly in mesh.polygons:
            faces.append(tuple(off+i for i in poly.vertices))
            kinds.append(mesh.materials[poly.material_index].name)
    tri=sum(totals.values())
    assert tri==sum(gltf['accessors'][p['indices']]['count']//3 for m in gltf['meshes'] for p in m['primitives'])
    vv=np.array(verts)
    lo,hi=vv.min(axis=0),vv.max(axis=0)
    size=hi-lo
    wheel=objs['Wheels']
    tyre=np.array([wheel.matrix_world@v.co for v in wheel.data.vertices])
    tyrew=tyre[:,0].max()-tyre[:,0].min()
    assert abs(tyre[:,2].min())<.0001 and abs(size[1]-3)<.001
    assert abs(lo[0]+hi[0])<.003 and abs(lo[1]+hi[1])<.003
    assert 1.16<tyrew<1.23 and size[2]<1.3
    assert objs['Harvester'].matrix_world.translation.length<.0001
    assert (objs['Bin'].matrix_world.translation-V((0,1.321,.524))).length<.0001
    assert 'baseColorTexture' in gltf['materials'][0]['pbrMetallicRoughness']
    assert len(gltf['images'])==3 and all('bufferView' in im for im in gltf['images'])
    for m in gltf['materials']:
        for texkey,record in [('base',m['pbrMetallicRoughness']['baseColorTexture']),
                              ('rough',m['pbrMetallicRoughness']['metallicRoughnessTexture']),
                              ('normal',m['normalTexture'])]:
            image=gltf['images'][gltf['textures'][record['index']]['source']]
            target={'base':'Hauler_BaseColor','rough':'Hauler_RoughnessMetallic','normal':'Hauler_Normal'}[texkey]
            assert image['name']==target
            if texkey=='base': assert image['mimeType']=='image/jpeg'
    dims={im.name:tuple(im.size) for im in bpy.data.images}
    for k,dim in [('Hauler_BaseColor',2048),('Hauler_RoughnessMetallic',1024),('Hauler_Normal',2048)]:
        assert dims[k]==(dim,dim)
    # Orthographic visible-area measurement at ~7 mm per ray. Overlapping
    # hatch layers count only once and the ore occludes the floor as in game.
    tree=BVHTree.FromPolygons(verts,faces,all_triangles=True)
    seen=Counter()
    for x in np.arange(lo[0]+.0035,hi[0],.007):
        for y in np.arange(lo[1]+.0035,hi[1],.007):
            face=tree.ray_cast(V((x,y,2)),V((0,0,-1)),3)[2]
            if face is not None: seen[kinds[face]]+=1
    coverage=100*seen['TeamColor']/sum(seen.values())
    def fmt(values):
        return '('+', '.join(f'{float(a):.4f}' if abs(a)>=.00005 else '0.0000' for a in values)+')'
    rows=[]
    for k,parent in expected.items():
        rows.append(f'| {k} | {parent or "—"} | {totals.get(k,0):,} | {bymat.get(k,"—")} |')
    print('\nFRESH GLB RE-IMPORT',flush=True)
    print('Triangles',tri,'bounds',fmt(lo),fmt(hi),'dimensions',fmt(size))
    print('\n'.join(rows))
    print('Materials',mats,'top-down team coverage',round(coverage,2),'%')
    print('Images',dims)
    assert 12000<=tri<=16000,tri
    assert 8<=coverage<=12,coverage
    # The hoist is parked. Check the bin pivot and inherited load motion.
    bed,fill=objs['Bin'],objs['Load']
    pivot=bed.matrix_world.translation.copy()
    before=fill.matrix_world.translation.copy()
    bed.rotation_mode='XYZ'
    bed.rotation_euler.x-=math.radians(35)
    bpy.context.view_layer.update()
    assert (bed.matrix_world.translation-pivot).length<.0001
    assert fill.matrix_world.translation.z>before.z+.2
    bed.rotation_euler.x+=math.radians(35)
    bpy.context.view_layer.update()
    sp=objs['Scoop'].matrix_world.translation
    notes=f"""# USA cargo hauler

Original unarmed 8×8 ore hauler, built and verified with Blender {bpy.app.version_string}. Units are game tiles.

## Export measurements

| Measurement | Value |
| --- | --- |
| Exported triangles | {tri:,} |
| Length, bumper to tail | {size[1]:.4f} |
| Width over tyres | {tyrew:.4f} |
| Width over mirrors | {size[0]:.4f} |
| Cab roof, below hatch | 1.0140 |
| Container rim, including tint inserts | 1.0520 |
| Overall height, including whip | {size[2]:.4f} |
| Lowest tyre point | {abs(tyre[:,2].min()):.4f} |
| GLB file size | {len(raw):,} bytes ({len(raw)/1e6:.3f} MB) |
| Visible top area using TeamColor | {coverage:.1f}% |

The re-imported Blender bounding box runs from `{fmt(lo)}` to `{fmt(hi)}` in XYZ order. The root lies at the ground centre of the footprint. The cab faces Blender −Y, which exports as glTF +Z.

## Nodes and material assignments

| Node | Parent | Triangles | Assigned materials |
| --- | --- | ---: | --- |
{chr(10).join(rows)}

The rear tipping hinge is at Blender XYZ `{fmt(pivot)}`, or glTF XYZ `{fmt((pivot.x,pivot.z,-pivot.y))}`. Rotation around local −X raises the front. A 35° test tip in the re-import left the hinge fixed and carried the load upwards. Hide `Load` to expose the empty bin. The crane's slew pivot is at Blender XYZ `{fmt(sp)}`.

## Surfaces and preview

All six materials use one non-overlapping UV atlas. The GLB embeds a 2048 × 2048 sRGB base colour JPEG, a 1024 × 1024 roughness/metallic map (green/blue channels) and a 2048 × 2048 tangent-space normal map. The bake includes paint chips, panel seams, local contact grime, dust, mud on the tyre shoulders and mineral grain. The neutral hatch and three rim inserts carry the team tint. Dark includes the laminated glass and lamp lenses through their own atlas regions.

The preview uses an orthographic camera pitched 50° down and a hard warm sun over sandy hardpan. The render set is excluded from the export. The eight road wheels form one mesh. The spare belongs to Body.

## Scope

The crane, grab, tailgate and hydraulic hardware are modelled in travel position. Bin tipping and crane slewing use the exported pivots. Individual boom joints, the tailgate and piston extension have no separate animation controls.

## Rebuild

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_hauler.py
```

The build launches a fresh headless Blender process to re-import the finished GLB, print measurements and write these notes.
"""
    (ROOT/'NOTES.md').write_text(notes,encoding='utf-8')

if '--verify-hauler' in sys.argv:
    verify_export()
    sys.exit(0)

bpy.ops.wm.read_factory_settings(use_empty=True)

# Each finish belongs to one of the six game materials. Colour values are sRGB.
# Separate finishes let glass, rubber and parkerised metal share the Dark slot.
FINISH = {
    'sand': ('Paint', (178,157,121), .84, .04),
    'light': ('Paint', (188,169,134), .83, .04),
    'shade': ('Paint', (150,137,105), .87, .06),
    'rail': ('Paint', (127,119,95), .90, .09),
    'olive': ('Olive', (95,100,73), .85, .06),
    'oliveedge': ('Olive', (111,114,85), .81, .08),
    'olivedeep': ('Olive', (77,83,62), .89, .07),
    'team': ('TeamColor', (154,154,154), .83, .06),
    'rubber': ('Dark', (47,47,43), .95, .0),
    'tread': ('Dark', (56,55,49), .95, .0),
    'black': ('Dark', (36,39,37), .86, .20),
    'gun': ('Dark', (57,60,54), .73, .38),
    'hinge': ('Metal', (124,126,118), .58, .64),
    'rod': ('Metal', (149,151,145), .37, .78),
    'glass': ('Dark', (35,51,59), .25, .15),
    'lamp': ('Dark', (161,164,147), .39, .23),
    'rock': ('Ore', (104,130,124), .86, .10),
    'shale': ('Ore', (81,99,94), .94, .05),
    'mineral': ('Ore', (126,153,144), .65, .20),
}
MAT_NAMES = ['Paint','Olive','Dark','Metal','Ore','TeamColor']
FIN = list(FINISH)
class Part:
    def __init__(self, name, origin):
        self.name = name
        self.origin = V(origin)
        self.v, self.f, self.styles, self.seeds = [], [], [], []
        self.serial = 0
    def add(self, verts, faces, style):
        off = len(self.v)
        self.v.extend(V(q) for q in verts)
        self.f.extend(tuple(off+i for i in face) for face in faces)
        self.styles.extend([style]*len(faces) if isinstance(style,str) else style)
        self.seeds.extend([self.serial]*len(faces))
        self.serial += 1

body = Part('Body',(0,0,0))
wheels = Part('Wheels',(0,0,0))
hinge = (0,1.321,.524)
binpart = Part('Bin',hinge)
load = Part('Load',(0,.72,.67))
base = (.315,-.394,.543)
scoop = Part('Scoop',base)
parts = [body,wheels,binpart,load,scoop]

def polygon_normal(points):
    return sum(((b-a).cross(c-a) for a,b,c in
                [(points[0],points[j],points[j+1]) for j in range(1,len(points)-1)]), V((0,0,0)))

def prism(part, points, delta, style):
    points = [V(p) for p in points]
    delta = V(delta)
    if polygon_normal(points).dot(delta) < 0:
        points.reverse()
    n = len(points)
    faces = [tuple(reversed(range(n))), tuple(range(n,n*2))]
    faces += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    part.add(points+[p+delta for p in points], faces, style)

def corners(x0,x1,y0,y1,c=0):
    if not c:
        return [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
    return [(x0+c,y0),(x1-c,y0),(x1,y0+c),(x1,y1-c),
            (x1-c,y1),(x0+c,y1),(x0,y1-c),(x0,y0+c)]

def box(p, x,y,z, sx,sy,sz, st, cut=0):
    prism(p,[(u,v,z-sz/2) for u,v in corners(x-sx/2,x+sx/2,y-sy/2,y+sy/2,cut)],(0,0,sz),st)

def profile(p, axis, uvs, lo, hi, st):
    if axis=='X': prism(p,[(lo,u,v) for u,v in uvs],(hi-lo,0,0),st)
    elif axis=='Y': prism(p,[(u,lo,v) for u,v in uvs],(0,hi-lo,0),st)
    else: prism(p,[(u,v,lo) for u,v in uvs],(0,0,hi-lo),st)

def loft(p, levels, st):
    n = len(levels[0])
    f = [tuple(reversed(range(n)))]
    for j in range(len(levels)-1):
        for i in range(n):
            a,b=j*n+i,j*n+(i+1)%n
            f.append((a,b,b+n,a+n))
    f.append(tuple(range((len(levels)-1)*n,len(levels)*n)))
    p.add([v for row in levels for v in row], f, st)

def frame(axis):
    axis=V(axis).normalized()
    u=axis.cross(V((0,0,1)) if abs(axis.z)<.85 else V((0,1,0))).normalized()
    return u,axis.cross(u).normalized()

def turned(p, center, axis, rings, st, n=12, caps=True):
    # Revolve a polygonal sectional profile about an arbitrary axis.
    d=V(axis).normalized()
    u,v=frame(d)
    c=V(center)
    verts=[c+d*t+r*(u*math.cos(TAU*i/n)+v*math.sin(TAU*i/n))
           for t,r in rings for i in range(n)]
    fs=[]
    for j in range(len(rings)-1):
        for i in range(n):
            a,b=j*n+i,j*n+(i+1)%n
            fs.append((a,b,b+n,a+n))
    if caps:
        fs.extend([tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))])
    p.add(verts,fs,st)

def cyl(p,a,b,r,st,n=10,r2=None):
    a,b=V(a),V(b)
    turned(p,a,b-a,[(0,r),((b-a).length,r if r2 is None else r2)],st,n)

def bar(p,a,b,w,h,st):
    a,b=V(a),V(b)
    u,v=frame(b-a)
    prism(p,[a+u*w*s/2+v*h*t/2 for s,t in [(-1,-1),(1,-1),(1,1),(-1,1)]],b-a,st)

def pipe(p, pts, r, st, n=6):
    # Mitred tubing, including the bends, with shared ring vertices.
    pts=[V(x) for x in pts]
    dirs=[(b-a).normalized() for a,b in zip(pts,pts[1:])]
    axis=dirs[0]
    u,v=frame(axis)
    loops=[]
    for j,point in enumerate(pts):
        d=(dirs[max(0,j-1)]+dirs[min(j,len(dirs)-1)]).normalized()
        u=axis.rotation_difference(d) @ u
        u=(u-d*u.dot(d)).normalized()
        v=d.cross(u)
        loops.append([point+r*(math.cos(TAU*i/n)*u+math.sin(TAU*i/n)*v) for i in range(n)])
        axis=d
    loft(p,loops,st)

def bolt(p,pt,axis,r=.012,st='shade'):
    a=V(pt)
    cyl(p,a,a+V(axis)*.006,r,st,6)

def sideplate(p, s, x, yz, thick, st):
    prism(p,[(s*x,y,z) for y,z in yz],(s*thick,0,0),st)

# Full-length ladder frame, nestled differentials and military double bogies.
for s in (-1,1):
    box(body,s*.293,.02,.397,.080,2.78,.14,'rail')
    box(body,s*.299,.012,.456,.098,2.81,.021,'shade')
for y in (-1.25,-.83,-.27,.18,.69,1.29):
    box(body,0,y,.388,.665,.058,.098,'rail')
for y in (-1.083,-.512,.589,1.161):
    cyl(body,(-.495,y,.245),(.495,y,.245),.052,'black',8)
    turned(body,(0,y,.247),(1,0,0),[(-.105,.046),(-.065,.081),(.035,.093),(.099,.048)],'gun',7)
    for s in (-1,1):
        # Leaf pack under frame, clamped at the axle centre.
        sideplate(body,s,.294,[(y-.148,.32),(y-.145,.348),(y,.306),(y+.145,.348),
                                (y+.148,.32),(y,.279)],.042,'black')
cyl(body,(0,-1.07,.26),(0,1.18,.26),.032,'gun',10)

def tire(p, c, ax, radius, width, seg=20, lug_count=16, spare=False):
    # Carcass shoulder, sidewall crown and bead, with staggered chevron blocks.
    c,ax=V(c),V(ax).normalized()
    u,v=frame(ax)
    R,W=radius,width/2
    turned(p,c,ax,[(W*t,R*r) for t,r in [(-.90,.49),(-.62,.962),(.62,.962),(.96,.80),
           (1,.65),(.84,.49)]],'rubber',seg,False)
    for lane in (-1,1):
        for k in range(lug_count):
            phase=TAU*(k+(.31 if lane>0 else 0))/lug_count
            verts=[]
            # A lug climbs from the sidewall to the tread centre. Its angled
            # centre and shoulder edges give the paired tracks a herringbone.
            for t,r,ang in [(.94,.857,-.19),(.70,.998,-.12),(.038,1,.145)]:
                for edge in (-.225,.225):
                    a=phase+TAU*(ang+edge)/lug_count
                    verts.append(c+ax*(lane*t*W)+(u*math.cos(a)+v*math.sin(a))*r*R)
            for i in (4,5):
                vec=verts[i]-c
                radial=vec-ax*vec.dot(ax)
                verts.append(verts[i]-radial.normalized()*R*.060)
            faces=[(0,2,3,1),(2,4,5,3),(0,6,4,2),(1,3,5,7),(4,6,7,5)]
            if lane>0: faces=[f[::-1] for f in faces]
            # Top faces are wound to point outwards regardless of the axle.
            if polygon_normal([verts[i] for i in faces[0]]).dot(verts[2]-c)<0:
                faces=[f[::-1] for f in faces]
            p.add(verts,faces,'tread')
    # Recessed pressed-steel wheel dish with a dark bead, dish and grease cap.
    turned(p,c,ax,[(W*.77,R*.51),(W*1.005,R*.53),(W*1.045,R*.486),
                   (W*.83,R*.410),(W*.86,R*.345)],'shade',14,True)
    turned(p,c,ax,[(W*.84,R*.276),(W*1.025,R*.255),(W*1.085,R*.188)],'rail',8)
    for i in range(6):
        t=TAU*(i+.5)/6
        q=c+W*.91*ax+R*.354*(u*math.cos(t)+v*math.sin(t))
        turned(p,q,ax,[(0,R*.052),(.006,R*.043)],'gun',5,False)
        u2,v2=frame(ax)
        p.add([q+ax*.006+(u2*math.cos(TAU*i/5)+v2*math.sin(TAU*i/5))*R*.043 for i in range(5)],[(0,1,2,3,4)],'gun')
for s in (-1,1):
    for y in (-1.083,-.512,.589,1.161):
        tire(wheels,(s*.491,y,.247),(s,0,0),.247,.200)
# Spare secured against the back wall of the cab.
spare_smooth={body.serial}
tire(body,(.017,-.605,.744),(0,1,0),.203,.122,16,12,True)
for s in (-1,1):
    bar(body,(s*.14,-.674,.539),(s*.10,-.608,.745),.034,.035,'rail')

# Flat fender crowns with creased, downturned ends and draped rubber aprons.
for s in (-1,1):
    for ya,yb in [(-1.367,-.211),(.312,1.445)]:
        shape=[(ya-.039,.455),(ya,.527),(ya+.035,.543),(yb-.055,.543),
               (yb,.528),(yb+.035,.453),(yb+.012,.448),(yb-.018,.507),(ya+.018,.51),(ya-.017,.449)]
        sideplate(body,s,.351,shape,.242,'sand')
        sideplate(body,s,.574,[(ya,.519),(ya+.039,.539),(yb-.05,.539),(yb,.519),
                               (yb-.036,.509),(ya+.038,.51)],.020,'light')
        x=s*.489
        prism(body,[(x-.088,yb+.021,.478),(x+.088,yb+.021,.478),
                    (x+.08,yb+.047,.146),(x-.080,yb+.047,.137)],(0,.008,0),'rubber')
        for y in (ya+.085,yb-.095):
            bolt(body,(s*.594,y,.525),(s,0,0),.009)

# The front facet carries a separate radiator mask and the raked windscreen.
cab_levels=[(.465,.444,-1.351,-.735,.064),(.525,.506,-1.428,-.704,.065),
            (.697,.516,-1.441,-.704,.072),(.968,.478,-1.315,-.728,.059),
            (.998,.464,-1.298,-.741,.054)]
loft(body,[[(x,y,z) for x,y in corners(-w,w,y0,y1,ch)] for z,w,y0,y1,ch in cab_levels],'sand')
# Roof pressed flange and corner-cut top plate.
box(body,0,-1.023,.998,.939,.567,.018,'shade',.051)
box(body,0,-1.023,1.008,.924,.557,.012,'light',.049)
# A neutral unit-colour hatch panel in a raised, gasketed roof coaming.
box(body,-.128,-1.037,1.018,.478,.394,.014,'black',.051)
box(body,-.128,-1.037,1.029,.467,.384,.021,'team',.047)
box(body,-.128,-1.037,1.041,.418,.337,.010,'team',.038)
for y in (-1.140,-.934):
    cyl(body,(-.350,y-.032,1.038),(-.350,y+.032,1.038),.012,'hinge',8)
pipe(body,[(-.110,-1.195,1.047),(-.110,-1.185,1.069),(-.035,-1.185,1.069),(-.035,-1.195,1.047)],.007,'gun')
# Protected roof vent with a recessed louver field.
box(body,.280,-.935,1.020,.211,.256,.018,'shade',.022)
box(body,.280,-.935,1.033,.165,.214,.010,'black',.013)
for j in range(7):
    box(body,.279,-1.023+j*.029,1.040,.154,.012,.014,'rail')
for s in (-1,1):
    for y in (-1.231,-.809):
        pipe(body,[(s*.403,y-.027,1.013),(s*.403,y-.022,1.039),
                   (s*.403,y+.022,1.039),(s*.403,y+.027,1.013)],.007,'shade')

def front_y(z):
    return -1.441+(z-.697)*(.126/.271)
def front_panel(uv, off, st, thick):
    norm=V((0,-1,.126/.271)).normalized()
    prism(body,[V((x,front_y(z),z))+norm*off for x,z in uv],norm*thick,st)
for s in (-1,1):
    def shield(pts,off,st,depth):
        front_panel([(s*x,z) for x,z in pts],off,st,depth)
    shield([(.014,.719),(.426,.719),(.447,.744),(.404,.937),(.379,.953),(.018,.953)],.002,'shade',.012)
    shield([(.034,.738),(.408,.738),(.420,.751),(.386,.924),(.373,.933),(.035,.933)],.015,'black',.009)
    shield([(.046,.750),(.397,.750),(.406,.761),(.375,.915),(.364,.921),(.046,.921)],.0245,'glass',.002)
    # Parked double-jointed wipers and glazed ballistic corner bolts.
    def windshield_pt(x,z,dist):
        return V((s*x,front_y(z),z))+V((0,-1,.465)).normalized()*dist
    cyl(body,windshield_pt(.310,.729,.026),windshield_pt(.208,.792,.032),.005,'gun',6)
    bar(body,windshield_pt(.105,.785,.032),windshield_pt(.309,.800,.032),.009,.008,'black')
    for x,z in [(.025,.732),(.405,.732),(.387,.941)]:
        bolt(body,windshield_pt(x,z,.016),(0,-.91,.42),.008,'rail')
# Armoured brow shading the glass and a narrow lower drip rail.
box(body,0,-1.321,.971,.838,.042,.026,'light',.009)
box(body,0,-1.445,.694,.860,.033,.022,'shade',.008)

# Side doors follow the taper of the upper shell.
def cab_x(z):
    return .516-(z-.697)*(.038/.271) if z>=.697 else .506+(z-.525)*(.010/.172)
def door(s, yz,off,thick,st):
    prism(body,[(s*(cab_x(z)+off),y,z) for y,z in yz],(s*thick,0,0),st)
for s in (-1,1):
    door(s,[(-1.352,.691),(-1.265,.93),(-1.232,.951),(-.820,.951),(-.79,.919),
            (-.79,.692)],.002,.007,'shade')
    door(s,[(-1.326,.718),(-1.255,.912),(-1.225,.93),(-.837,.93),(-.818,.91),(-.818,.716)],.010,.008,'sand')
    door(s,[(-1.298,.747),(-1.246,.887),(-1.223,.907),(-.865,.907),(-.846,.887),(-.846,.748)],.019,.007,'black')
    door(s,[(-1.280,.760),(-1.233,.880),(-1.211,.892),(-.875,.892),(-.861,.881),(-.861,.761)],.026,.002,'glass')
    door(s,[(-1.348,.687),(-.793,.687),(-.793,.554),(-.836,.534),(-1.31,.534)],.005,.007,'shade')
    door(s,[(-1.329,.675),(-.806,.675),(-.806,.561),(-.843,.549),(-1.298,.549)],.014,.006,'sand')
    sideplate(body,s,.530,[(-.935,.665),(-.819,.665),(-.819,.637),(-.935,.637)],.010,'rail')
    bar(body,(s*.548,-.915,.653),(s*.548,-.841,.653),.012,.013,'black')
    for y in (-1.281,-.845):
        bolt(body,(s*.531,y,.565),(s,0,0),.009)
    # Door-access ladder behind the leading tyre.
    for z,x in [(.261,.533),(.392,.537)]:
        box(body,s*x,-.797,z,.113,.098,.026,'shade')
        for j in (-1,0,1):
            box(body,s*x,-.797+j*.026,z+.015,.088,.012,.005,'gun')
    bar(body,(s*.522,-.835,.258),(s*.522,-.835,.514),.017,.017,'rail')
    bar(body,(s*.522,-.753,.258),(s*.522,-.753,.514),.017,.017,'rail')
    # Triangulated wing-mirror stay and a separate mirror glass inset.
    pipe(body,[(s*.499,-1.226,.881),(s*.593,-1.208,.901),(s*.620,-1.195,.925)],.010,'gun')
    bar(body,(s*.508,-1.235,.797),(s*.593,-1.208,.901),.012,.012,'shade')
    box(body,s*.621,-1.190,.939,.060,.043,.106,'rail',.009)
    box(body,s*.621,-1.165,.939,.046,.007,.082,'glass',.003)
    # Hinged door hardware, small rear pane and an external boarding grip.
    door(s,[(-.957,.762),(-.946,.762),(-.946,.891),(-.957,.891)],.029,.005,'gun')
    for z in (.583,.670):
        cyl(body,(s*.530,-1.286,z-.013),(s*.530,-1.286,z+.013),.012,'shade',6)
    pipe(body,[(s*.508,-.781,.715),(s*.542,-.781,.734),(s*.530,-.773,.840),
               (s*.494,-.773,.851)],.007,'shade',5)
# Short communications whip, a spring foot and roof-hatch captive bolts.
turned(body,(-.371,-.812,1.015),(0,0,1),[(0,.022),(.013,.022),(.018,.012),(.045,.010)],'rail',8)
cyl(body,(-.371,-.812,1.054),(-.385,-.780,1.226),.0038,'gun',6,.0018)
for x in (-.291,.038):
    for y in (-1.172,-.907):
        bolt(body,(x,y,1.046),(0,0,1),.008,'gun')
# Front service plate, grille and guarded double headlight pockets.
profile(body,'Y',corners(-.311,.311,.516,.675,.019),-1.450,-1.424,'shade')
profile(body,'Y',corners(-.287,.287,.526,.658,.013),-1.453,-1.444,'black')
for j in range(6):
    box(body,0,-1.455,.538+j*.021,.548,.016,.008,'gun')
for x in (-.204,0,.204):
    box(body,x,-1.463,.593,.012,.007,.125,'rail')
for s in (-1,1):
    profile(body,'Y',corners(s*.367-.067,s*.367+.067,.535,.655,.012),-1.446,-1.418,'rail')
    box(body,s*.367,-1.448,.597,.112,.014,.086,'black',.005)
    for x in (s*.339,s*.393):
        cyl(body,(x,-1.451,.60),(x,-1.459,.60),.024,'lamp',10)
    for dx in (-.047,0,.047):
        bar(body,(s*.367+dx,-1.466,.557),(s*.367+dx,-1.466,.640),.007,.007,'shade')
    for z in (.558,.636):
        box(body,s*.367,-1.464,z,.118,.011,.008,'shade')
# Split bumper with a recessed cable drum, roller fairlead and two D shackles.
box(body,0,-1.410,.446,.978,.126,.095,'rail',.032)
for s in (-1,1):
    profile(body,'Y',[(s*x,z) for x,z in [(.143,.407),(.440,.410),(.519,.446),(.519,.502),(.477,.516),(.143,.502)]],-1.493,-1.382,'sand')
    for x in (.195,.446):
        bolt(body,(s*x,-1.494,.471),(0,-1,0),.012,'rail')
    box(body,s*.340,-1.454,.393,.071,.088,.041,'rail')
    pipe(body,[(s*.317,-1.472,.403),(s*.310,-1.478,.369),(s*.320,-1.481,.345),
               (s*.352,-1.481,.345),(s*.365,-1.477,.368),(s*.360,-1.472,.403)],.010,'gun',7)
cyl(body,(-.133,-1.448,.454),(.133,-1.448,.454),.042,'black',12)
for x in np.linspace(-.107,.107,7):
    turned(body,(x,-1.448,.454),(1,0,0),[(-.005,.041),(0,.044),(.005,.041)],'gun',6,False)
for z in (.423,.486):
    cyl(body,(-.128,-1.480,z),(.128,-1.480,z),.010,'gun',8)
# Lockers and a strapped fuel tank occupy the gap between the bogies.
for s in (-1,1):
    for yy in (-.147,.248):
        box(body,s*.391,yy,.324,.178,.035,.155,'rail')
box(body,.455,.060,.351,.194,.397,.228,'rail',.022)
sideplate(body,1,.552,[(-.127,.268),(-.113,.250),(.227,.250),(.251,.270),
                       (.251,.430),(.234,.450),(-.110,.450),(-.127,.430)],.012,'shade')
for y in (-.081,.200):
    box(body,.568,y,.410,.017,.040,.036,'gun')
box(body,.568,.061,.353,.011,.179,.015,'rail')
turned(body,(-.453,-.159,.360),(0,1,0),[(0,.090),(.023,.112),(.375,.112),(.398,.090)],'shade',12)
for y in (-.098,.169):
    cyl(body,(-.453,y-.014,.360),(-.453,y+.014,.360),.115,'rail',12)
cyl(body,(-.45,.091,.462),(-.45,.091,.486),.032,'gun',9)
# Exhaust shield and blackened stack against the cab bulkhead, well clear of the boom.
turned(body,(.404,-.601,.475),(0,0,1),[(0,.032),(.098,.032),(.107,.047),
            (.379,.047),(.392,.033),(.531,.033)],'gun',12)
for z in (.605,.808):
    cyl(body,(.404,-.601,z-.008),(.404,-.601,z+.008),.049,'rail',12)
turned(body,(.404,-.601,1.006),(0,0,1),[(0,.033),(.008,.035),(.008,.024),(-.016,.024)],'black',12,False)
# Small lidded field locker on the crane deck.
box(body,-.414,-.157,.595,.181,.167,.157,'olivedeep',.012)
box(body,-.414,-.157,.678,.192,.174,.020,'oliveedge',.010)
box(body,-.51,-.157,.634,.013,.041,.035,'gun')
box(body,0,-.376,.515,.92,.362,.061,'shade',.035)

# Transversely folded knuckle boom. The cheeks, lugs, pistons and grab are
# part of a single game node rotating about the slew ring at its foot.
cx,cy,cz=-base[0],base[1],base[2]
turned(scoop,(cx,cy,cz),(0,0,1),[(0,.135),(.026,.135),(.034,.115),(.063,.111),(.079,.118)],'gun',16)
for j in range(6):
    a=j*TAU/6
    bolt(scoop,(cx+.121*math.cos(a),cy+.121*math.sin(a),cz+.026),(0,0,1),.010,'shade')
profile(scoop,'Y',[(cx-.086,.616),(cx+.084,.616),(cx+.071,.830),(cx+.027,.877),(cx-.044,.866),(cx-.078,.809)],cy-.069,cy+.069,'sand')
box(scoop,cx+.026,cy,.664,.199,.159,.045,'shade',.011)
# Boom plates are broad at pivots and taper along the load path.
main=[(-.372,.786),(-.285,.769),(.274,.937),(.371,.966),(.389,1.032),
      (.350,1.082),(.294,1.075),(.230,1.044),(-.315,.889),(-.371,.846)]
profile(scoop,'Y',main,-.461,-.337,'sand')
for y in (-.468,-.336):
    profile(scoop,'Y',[(-.342,.813),(-.299,.803),(.258,.964),(.283,.994),
                      (.239,1.004),(-.317,.855)],y,y+.008,'shade')
# Return link mounted alongside the main lift arm.
stick=[(.367,.982),(.396,1.034),(.367,1.077),(.311,1.084),(.254,1.053),
       (-.253,1.025),(-.462,1.004),(-.493,.974),(-.447,.939),(-.258,.962),(.260,.979)]
profile(scoop,'Y',stick,-.317,-.228,'sand')
profile(scoop,'Y',[(-.31,.989),(-.272,1.009),(.251,1.037),(.277,1.015)],-.228,-.220,'light')
for x,z,y0,y1,r in [(-.315,.831,-.476,-.325,.039),(.338,1.024,-.477,-.210,.045),
                    (-.458,.978,-.327,-.208,.026)]:
    cyl(scoop,(x,y0,z),(x,y1,z),r,'hinge',12)
    for y,sy in [(y0,-1),(y1,1)]:
        cyl(scoop,(x,y,z),(x,y+sy*.009,z),r*.66,'gun',8)
def ram(p,a,b,ratio,r):
    a,b=V(a),V(b)
    d=b-a
    cyl(p,a,a+d*ratio,r,'gun',10)
    cyl(p,a+d*(ratio-.055),a+d*(ratio+.005),r*1.09,'rail',10)
    cyl(p,a+d*ratio,b,r*.55,'rod',10)
ram(scoop,(-.271,-.475,.683),(.166,-.475,.950),.59,.027)
ram(scoop,(.283,-.317,1.058),(-.206,-.317,1.022),.60,.022)
# Paired flexible hydraulic lines loop over the knuckle with steel fittings.
for j in range(2):
    y=-.485-j*.017
    pipe(scoop,[(-.329,y,.698),(-.383,y,.748),(-.382,y,.850),(-.337,y,.878),
                (.239,y,1.042),(.288,y,1.091),(.356,y,1.108),(.397,y,1.075),
                (.404,y+.055,1.025),(.377,-.303+j*.016,.994)],.008,'black',6)
    pipe(scoop,[(.320,-.219+j*.014,1.043),(.231,-.216+j*.014,1.05),
                (-.245,-.216+j*.014,1.025),(-.335,-.209+j*.014,.989),
                (-.447,-.212+j*.014,.943)],.006,'black',6)
# Industrial orange-peel form, entirely in dark parkerised steel.
gx,gy=-.456,-.228
turned(scoop,(gx,gy,.846),(0,0,1),[(0,.050),(.034,.061),(.048,.041),(.084,.039),(.098,.026)],'gun',12)
cyl(scoop,(gx,-.281,.951),(gx,-.195,.951),.021,'hinge',10)
for j in range(4):
    a=TAU*(j+.50)/4
    rad=V((math.cos(a),math.sin(a),0))
    tan=V((-math.sin(a),math.cos(a),0))
    levels=[(.036,.866,.029),(.094,.820,.044),(.131,.761,.037),(.120,.708,.025),(.067,.677,.004)]
    verts=[]
    for rr,zz,ww in levels:
        v=V((gx,gy,zz))+rad*rr
        verts.extend([v-tan*ww,v+rad*.014,v+tan*ww,v-rad*.013])
    loft(scoop,[verts[i:i+4][::-1] for i in range(0,len(verts),4)],'gun')
    q=V((gx,gy,.839))+rad*.060
    cyl(scoop,q-tan*.038,q+tan*.038,.014,'hinge',8)

# The grab rests on the starboard side of the deck when travelling.
def crane_stow(v):
    x,y,z=-v.x,v.y+.36,v.z
    ang=math.radians(13)
    return V((x*math.cos(ang)-y*math.sin(ang),x*math.sin(ang)+y*math.cos(ang)-.36,z))
scoop.v=[crane_stow(v) for v in scoop.v]
scoop.origin=crane_stow(V((cx,cy,cz)))
scoop.f=[f[::-1] for f in scoop.f]

# Dump body. Its floor, inner skins, ribs, hinge sleeves and tailgate all
# share the physical rear hinge origin. Empty and full use the same bin.
zp,zt=.551,1.023
wb,wt=.405,.548
yf0,yf1=.104,-.040
yr0,yr1=1.339,1.468
box(binpart,0,.718,zp-.014,.837,1.274,.056,'olivedeep',.024)
box(binpart,0,.720,zp+.008,.798,1.234,.015,'olive',.019)
box(binpart,0,1.325,zp+.016,.779,.026,.011,'hinge',.008)
def side_x(z):
    return wb+(wt-wb)*(z-zp)/(zt-zp)
for s in (-1,1):
    side=[(s*wb,yf0,zp),(s*wb,yr0,zp),(s*wt,yr1,zt),(s*wt,yf1,zt)]
    prism(binpart,side,(s*.021,0,0),'olive')
    # Low longitudinal rail and upper cap are folded channel stock.
    box(binpart,s*.425,.720,.582,.045,1.287,.061,'olivedeep',.012)
    for topy,bottomy in [(-.014,.117),(.319,.382),(.723,.723),(1.099,1.055),(1.436,1.322)]:
        # Raised hat section with sloping shoulders, flanged feet and a blunted top.
        z0,z1=.583,1.006
        loops=[]
        for y,z,r in [(bottomy,z0,.027),(topy,z1,.042)]:
            xx=side_x(z)+.019
            loops.append([(s*(xx+dx),y+dy,z) for dx,dy in
                         [(0,-r-.009),(.010,-r-.009),(.029,-r*.56),
                          (.029,r*.56),(.010,r+.009),(0,r+.009)]])
        if s<0: loops=[row[::-1] for row in loops]
        loft(binpart,loops,'oliveedge')
    # Reinforcement strip at the bottom of the bin sidewall and its rivets.
    for y in (.195,.49,.62,.83,.96,1.234):
        bolt(binpart,(s*(side_x(.622)+.023),y,.622),(s,0,0),.010,'olivedeep')
    # Neutral recognition inserts only on the centre stretch of each rail.
    box(binpart,s*.548,.693,1.050,.049,.955,.004,'team',.006)
# Slanted bulkhead with two visible internal corner fillets.
prism(binpart,[(-wb,yf0,zp),(wb,yf0,zp),(wt,yf1,zt),(-wt,yf1,zt)],(0,-.025,0),'olive')

for x in (-.29,0,.29):
    bar(binpart,(x,yf0-.023,.572),(x,yf1-.029,1.007),.036,.037,'oliveedge')
# Angled rear gate: two pressed panels separated by a spine, hinge knuckles
# at the upper gate and a distinct pair of tipping bearings beneath the floor.
prism(binpart,[(-wb,yr0,zp),(wb,yr0,zp),(wt,yr1,zt),(-wt,yr1,zt)],(0,.025,0),'olive')
# Continuous welded lip with clipped corners. The shallow bevel catches noon light.
outside=corners(-.583,.583,-.074,1.500,.023)
inside=corners(-.517,.517,-.016,1.440,.018)
lip=[]
for xy,z in [(outside,1.005),(outside,1.041),(corners(-.577,.577,-.068,1.494,.021),1.049),(inside,1.049),(inside,1.007)]:
    lip.extend([(x,y,z) for x,y in xy])
lipfaces=[]
for k in range(5):
    for j in range(8):
        a,b=8*k+j,8*k+(j+1)%8
        lipfaces.append((a,b,(b+8)%40,(a+8)%40))
binpart.add(lip,lipfaces,'oliveedge')
box(binpart,0,-.044,1.050,.836,.042,.004,'team',.006)
def end_y(z):
    return yr0+(yr1-yr0)*(z-zp)/(zt-zp)
for s in (-1,1):
    for e,st in [(0,'olivedeep'),(.014,'olive')]:
        x0,x1=.047+e,.395-e
        coords=[(x0,.636+e),(x1-.037,.636+e),(x1,.671+e),(x1+.052,.931-e),
                (x1+.032,.953-e),(x0,.953-e)]
        prism(binpart,[(s*x,end_y(z)+.026+e*.32,z) for x,z in coords],(0,.006,0),st)
    cyl(binpart,(s*.349,1.464,.976),(s*.451,1.464,.976),.024,'hinge',10)
    bar(binpart,(s*.385,1.399,.642),(s*.398,1.360,.552),.027,.032,'gun')
    box(binpart,s*.388,1.335,.542,.090,.115,.052,'olivedeep',.014)
    cyl(binpart,(s*.318,hinge[1],hinge[2]),(s*.432,hinge[1],hinge[2]),.042,'hinge',12)
    cyl(body,(s*.275,hinge[1],hinge[2]),(s*.333,hinge[1],hinge[2]),.052,'rail',12)
bar(binpart,(0,yr0+.029,.593),(0,end_y(.988)+.017,.988),.047,.035,'oliveedge')
box(body,0,1.410,.377,.879,.119,.091,'shade',.027)
for s in (-1,1):
    box(body,s*.377,1.476,.389,.123,.017,.038,'black',.006)
    ram(body,(s*.190,.450,.386),(s*.190,.118,.545),.59,.037)
    cyl(body,(s*.165,.440,.392),(s*.225,.440,.392),.042,'hinge',10)
    bar(binpart,(s*.245,.129,.538),(s*.245,1.322,.538),.061,.065,'olivedeep')

# The fine-grained matrix follows the actual tapered interior. Coarse ore
# breaks through it in bands of angular gangue, mineral and pale crystal.
def pile_z(x,y):
    nx=x/.523
    ny=(y-.716)/.711
    dome=max(0,1.-nx*nx-ny*ny)
    return .910+.172*dome+.014*math.sin(10*x+7*y)+.016*math.cos(16*y-7*x)

def contain(pt):
    x,y,z=pt
    t=min(1,max(0,(z-zp)/(zt-zp)))
    limit=wb+(wt-wb)*t-.004
    front=yf0+(yf1-yf0)*t+.004
    back=yr0+(yr1-yr0)*t-.004
    return (min(limit,max(-limit,x)),min(back,max(front,y)),z)

rows,cols=13,10
grid=[]
for j in range(rows+1):
    for i in range(cols+1):
        x=-.531+1.062*i/cols+(rng.uniform(-.025,.025) if 0<i<cols else 0)
        y=-.013+1.457*j/rows+(rng.uniform(-.034,.034) if 0<j<rows else 0)
        grid.append(contain((x,y,pile_z(x,y)+rng.uniform(-.012,.012))))
faces=[]
for j in range(rows):
    for i in range(cols):
        a=j*(cols+1)+i
        b=a+cols+1
        faces.extend([(a,a+1,b),(a+1,b+1,b)] if rng.random()<.5 else [(a,a+1,b+1),(a,b+1,b)])
load.add(grid,faces,'shale')

def ore_chunk(x,y,size,st):
    # Convex fracture surfaces from irregular corners, with no common flat
    # top or vertical extrusion direction across the heap.
    bm=bmesh.new()
    major=size*rng.uniform(.80,1.32)
    minor=size*rng.uniform(.56,.97)
    h=size*rng.uniform(.68,1.18)
    yaw=rng.uniform(0,TAU)
    co,si=math.cos(yaw),math.sin(yaw)
    slope=rng.uniform(-.40,.40)
    z=pile_z(x,y)-size*.18
    for level,nn,r,zz in [(0,3,.72,-.66),(1,6,1.,.14),(2,4,.53,.75)]:
        offset=rng.uniform(0,TAU)
        for j in range(nn):
            a=offset+TAU*(j+rng.uniform(-.18,.18))/nn
            jitter=rng.uniform(.80,1.16)
            dx=r*jitter*major*math.cos(a)
            dy=r*jitter*minor*math.sin(a)
            dz=(zz+rng.uniform(-.25,.22))*h+dx*slope
            bm.verts.new(contain((x+dx*co-dy*si,y+dx*si+dy*co,z+dz)))
    bmesh.ops.convex_hull(bm,input=list(bm.verts),use_existing_faces=False)
    bm.verts.index_update()
    vs=[v.co.copy() for v in bm.verts]
    fs=[tuple(v.index for v in f.verts) for f in bm.faces]
    load.add(vs,fs,st)
    bm.free()
# Stochastic packing leaves seams of fine, compacted mineral between larger pieces.
for j in range(9):
    for i in range(6):
        x=-.419+.838*i/5+rng.uniform(-.044,.044)
        y=.092+1.247*j/8+rng.uniform(-.044,.044)
        size=rng.uniform(.065,.121)
        ore_chunk(x,y,size,rng.choices(['rock','shale','mineral'],[.60,.31,.09])[0])
for i in range(16):
    ore_chunk(rng.uniform(-.461,.461),rng.uniform(.07,1.37),rng.uniform(.025,.055),
              rng.choices(['rock','shale','mineral'],[.43,.37,.20])[0])

def crystal(x,y,z,rad,length,d):
    d=V(d).normalized()
    u,v=frame(d)
    a=rng.uniform(0,TAU)
    verts=[]
    for t,k in [(0,.83),(.81,1.)]:
        for j in range(5):
            angle=TAU*j/5+a
            q=V((x,y,z))+d*(t*length)+rad*k*(u*math.cos(angle)+v*math.sin(angle))
            verts.append(contain(q))
    verts.append(contain(V((x,y,z))+d*length+u*(rad*.29)))
    faces=[(i,(i+1)%5,(i+1)%5+5,i+5) for i in range(5)]
    faces.extend([(5+i,5+(i+1)%5,10) for i in range(5)])
    load.add(verts,faces,'mineral')
for x,y in [(-.245,.475),(.270,.810),(-.055,1.225),(.255,.19)]:
    for i in range(3):
        dx,dy=rng.uniform(-.029,.029),rng.uniform(-.028,.028)
        crystal(x+dx,y+dy,pile_z(x+dx,y+dy)-.014,rng.uniform(.014,.025),
                rng.uniform(.070,.112),(dx*24,dy*24+.34,1))
# Remove enclosed faces before unwrapping. Tests are local to each movable
# object, so tipping the body or hiding the ore never reveals cut-away skins.
def remove_hidden(p):
    tree=BVHTree.FromPolygons(p.v,p.f,all_triangles=False)
    dirs=[]
    for j in range(64):
        z=1-(j+.5)/32
        a=j*2.39996323
        t=math.sqrt(1-z*z)
        dirs.append(V((math.cos(a)*t,math.sin(a)*t,z)))
    keep=[]
    for idx,f in enumerate(p.f):
        if p is load and p.seeds[idx]==0:
            keep.append(idx)
            continue
        vs=[p.v[i] for i in f]
        n=polygon_normal(vs).normalized()
        if n.length_squared < .1: continue
        mid=sum(vs,V((0,0,0)))/len(vs)
        rays=[n]+[d for d in dirs if n.dot(d)>.095]
        def exposed(point):
            start=point+n*.00009
            return any(tree.ray_cast(start,d,4.)[0] is None for d in rays)
        if exposed(mid) or any(exposed(q.lerp(mid,.075)) for q in vs):
            keep.append(idx)
    p.f=[p.f[i] for i in keep]
    p.styles=[p.styles[i] for i in keep]
    p.seeds=[p.seeds[i] for i in keep]

for part in parts:
    remove_hidden(part)
    print(part.name, sum(len(f)-2 for f in part.f), 'triangles',flush=True)

# Set tyre contact to the shared ground plane and establish the game hierarchy.
ground_z=min(q.z for q in wheels.v)
for q in wheels.v: q.z-=ground_z
root=bpy.data.objects.new('Harvester',None)
bpy.context.collection.objects.link(root)
root.empty_display_size=.16
materials={}
for name in MAT_NAMES:
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    materials[name]=m

# Unique planar face islands. The order and packing are deterministic so each
# component owns its own texels, including the inside and underside of the bin.
class Island:
    def __init__(self,p,face_index):
        self.part=p
        self.idx=face_index
        pts=[p.v[i] for i in p.f[face_index]]
        origin=pts[0]
        self.n=polygon_normal(pts).normalized()
        # Align with the longest side to keep thin tubing and frame flanges compact.
        edge=max((b-a for a,b in zip(pts,pts[1:]+pts[:1])),key=lambda q:q.length_squared)
        self.u=(edge-self.n*edge.dot(self.n)).normalized()
        self.v=self.n.cross(self.u)
        flat=np.array([[(pt-origin).dot(self.u),(pt-origin).dot(self.v)] for pt in pts])
        lo=flat.min(axis=0)
        self.base=origin+self.u*lo[0]+self.v*lo[1]
        self.flat=flat-lo
        self.span=self.flat.max(axis=0)
        self.style=FIN.index(p.styles[face_index])
        self.seed=p.seeds[face_index]
        self.mid=sum(pts,V((0,0,0)))/len(pts)

islands=[]
for p in parts:
    mesh=bpy.data.meshes.new(p.name)
    mesh.from_pydata([v-p.origin for v in p.v],[],p.f)
    mesh.update()
    p.obj=bpy.data.objects.new(p.name,mesh)
    bpy.context.collection.objects.link(p.obj)
    parent=binpart.obj if p is load else root
    p.obj.parent=parent
    p.obj.location=p.origin-(binpart.origin if p is load else V((0,0,0)))
    slots=sorted(set(FINISH[f][0] for f in p.styles),key=MAT_NAMES.index)
    for name in slots: mesh.materials.append(materials[name])
    p.uv=mesh.uv_layers.new(name='HaulerAtlas')
    for j,poly in enumerate(mesh.polygons):
        st=p.styles[j]
        poly.material_index=slots.index(FINISH[st][0])
        if st=='rubber' and (p is wheels or len(poly.vertices)==4 and p is body and p.seeds[j] in spare_smooth):
            poly.use_smooth=True
        islands.append(Island(p,j))

SIZE=2048
MARGIN=2
def pack(density):
    for a in islands:
        a.w,a.h=np.maximum(2,np.ceil(a.span*density).astype(int)+1)+2*MARGIN
    # Height-sorted shelves with first-fit placement in the remaining gaps.
    shelves=[]
    ymax=0
    for a in sorted(islands,key=lambda a:(-a.h,-a.w)):
        for shelf in shelves:
            if shelf[0]+a.w<=SIZE:
                a.x,a.y=shelf[0],shelf[1]
                shelf[0]+=a.w
                break
        else:
            if ymax+a.h>SIZE: return False
            a.x,a.y=0,ymax
            shelves.append([a.w,ymax])
            ymax+=a.h
    return True
lo,hi=80,500
while lo<hi:
    den=(lo+hi+1)//2
    if pack(den): lo=den
    else: hi=den-1
density=lo
assert pack(density)
print('Atlas density:',density,'px/tile;',len(islands),'nonoverlapping UV islands',flush=True)

def byte_png(path,pixels):
    # PNG intermediates are removed after the glTF exporter encodes the JPEGs.
    import binascii
    def chunk(name,data):
        return struct.pack('>I',len(data))+name+data+struct.pack('>I',binascii.crc32(name+data)&0xffffffff)
    h,w=pixels.shape[:2]
    raw=b''.join(b'\0'+row.tobytes() for row in pixels[::-1])
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))
                     +chunk(b'IDAT',zlib.compress(raw,3))+chunk(b'IEND',b''))

def bake_atlas(tmp):
    # Rasterise model-space positions and edge distance, then bake paint,
    # sediment, abrasion and local ambient occlusion into the common UV layout.
    pos=np.zeros((SIZE,SIZE,3),dtype=np.float32)
    normals=np.zeros_like(pos)
    edge=np.zeros((SIZE,SIZE),np.float32)
    ao=np.ones_like(edge)
    kinds=np.zeros((SIZE,SIZE),np.uint8)
    seeds=np.zeros((SIZE,SIZE),np.int32)
    trees={p:BVHTree.FromPolygons(p.v,p.f) for p in parts}
    rays=[]
    for k in range(14):
        z=(k+.6)/14
        angle=k*2.39996323
        rays.append((math.cos(angle)*math.sqrt(1-z*z),math.sin(angle)*math.sqrt(1-z*z),z))
    for a in islands:
        p=a.part
        sl=np.s_[a.y:a.y+a.h,a.x:a.x+a.w]
        yy,xx=np.mgrid[:a.h,:a.w].astype(np.float32)
        uu=(xx-MARGIN)/density
        vv=(yy-MARGIN)/density
        pos[sl]=np.array(a.base)+uu[...,None]*a.u[:]+vv[...,None]*a.v[:]
        normals[sl]=a.n
        kinds[sl]=a.style
        seeds[sl]=a.seed+parts.index(p)*1119
        dist=np.full_like(uu,1.e3)
        for xy,xy2 in zip(a.flat,np.roll(a.flat,-1,axis=0)):
            dx,dy=xy2-xy
            t=np.clip(((uu-xy[0])*dx+(vv-xy[1])*dy)/max(dx*dx+dy*dy,1e-12),0,1)
            dist=np.minimum(dist,(uu-xy[0]-t*dx)**2+(vv-xy[1]-t*dy)**2)
        edge[sl]=np.sqrt(dist)
        poly=p.obj.data.polygons[a.idx]
        for li,(u,v) in zip(poly.loop_indices,a.flat):
            p.uv.data[li].uv=((a.x+MARGIN+.5+u*density)/SIZE,(a.y+MARGIN+.5+v*density)/SIZE)
        # Local diffuse occlusion is sampled on a coarse grid per face. Softer
        # shadows at contacts are shared by both day and night game lighting.
        dirs=[a.u*dx+a.v*dy+a.n*dz for dx,dy,dz in rays]
        tree=trees[p]
        nx=max(1,int(a.span[0]*12)+1)
        ny=max(1,int(a.span[1]*12)+1)
        def sample(pt):
            occ=0
            pt=pt+a.n*.0012
            for d in dirs:
                hit=tree.ray_cast(pt,d,.135)[3]
                if hit is not None: occ+=(1-hit/.135)**1.2
            return 1.-.30*occ/len(dirs)
        if nx*ny<=2:
            ao[sl]=sample(a.mid)
        else:
            grid=np.array([[sample(a.base+a.u*(i/max(1,nx-1)*a.span[0])
                                   +a.v*(j/max(1,ny-1)*a.span[1])) for i in range(nx)] for j in range(ny)])
            u=np.clip(uu/max(.0001,a.span[0])*(nx-1),0,nx-1)
            v=np.clip(vv/max(.0001,a.span[1])*(ny-1),0,ny-1)
            i,j=u.astype(int),v.astype(int)
            ni,nj=np.minimum(i+1,nx-1),np.minimum(j+1,ny-1)
            du,dv=u-i,v-j
            ao[sl]=(grid[j,i]*(1-du)+grid[j,ni]*du)*(1-dv)+(grid[nj,i]*(1-du)+grid[nj,ni]*du)*dv
    def noise(x,y,z,f):
        # Trilinear value noise, continuous across UV seams.
        xx,yy,zz=x*f,y*f,z*f
        i,j,k=np.floor(xx).astype(np.int32),np.floor(yy).astype(np.int32),np.floor(zz).astype(np.int32)
        fx,fy,fz=xx-i,yy-j,zz-k
        fx=fx*fx*(3-2*fx)
        fy=fy*fy*(3-2*fy)
        fz=fz*fz*(3-2*fz)
        result=0
        for dx in (0,1):
            for dy in (0,1):
                for dz in (0,1):
                    h=((i+dx)*73856093)^((j+dy)*19349663)^((k+dz)*83492791)
                    h=(h^(h>>13))*1274126177
                    t=((h^(h>>16))&65535)/65535.
                    result+=t*(fx if dx else 1-fx)*(fy if dy else 1-fy)*(fz if dz else 1-fz)
        return result
    lookup=np.array([FINISH[k][1] for k in FIN],np.float32)
    rough=np.array([FINISH[k][2] for k in FIN])
    metal=np.array([FINISH[k][3] for k in FIN])
    colours=np.zeros((SIZE,SIZE,3),np.uint8)
    orm=np.empty_like(colours)
    height=np.zeros_like(edge)
    def clip(a): return np.clip(a,0,1)
    def mix(a,b,t): return a*(1-t[...,None])+b*t[...,None]
    for row in range(0,SIZE,64):
        s=np.s_[row:row+64,:]
        x,y,z=pos[s].transpose(2,0,1)
        nx,ny,nz=normals[s].transpose(2,0,1)
        fam=kinds[s]
        e=edge[s]
        painted=np.isin(fam,[FIN.index(k) for k in ['sand','light','shade','rail','olive','oliveedge','olivedeep','team']])
        tire=np.isin(fam,[FIN.index('rubber'),FIN.index('tread')])
        ore=fam>=FIN.index('rock')
        glass=fam==FIN.index('glass')
        n1=noise(x,y,z,3.4)
        n2=noise(x+.42,y,z,15)
        n3=noise(x,y+.78,z,57)
        n4=noise(x,y,z+.58,192)
        streak=noise(x*1.7,y*2.9,z*.32,32)
        ident=((seeds[s].astype(np.int64)*2654435761 % 4891)/4891.-.5)
        base=lookup[fam]
        variation=(n1-.5)*.10+(n2-.5)*.095+(n3-.5)*.085+(n4-.5)*.105
        base=base*(1+variation[...,None]+(ident*(.044+ore*.265))[...,None])
        # Powdery topcoat on upper faces, heavier occluded road grime below.
        fade=painted*(.024+.08*clip(nz))*(.4+n1*.65)
        base=mix(base,[202,189,159],fade)
        dust=clip((.778-z)*.77+(n1-.48)*.39+(n2-.51)*.25)
        dust*=.68+streak*.36
        dust*=np.where(tire,.99,np.where(painted,.73,.39))
        dust*=np.where(ore|glass,0.,1.)
        base=mix(base,[148,131,102],dust)
        # Speckled mud crust clings to shoulders, wheel recesses and sill plates.
        dirt=clip((.67-z)*2.15+(n2-.56)*1.35+(n3-.55)*.68)
        crust=clip((n3*.48+n4*.52-.49)*4.8)*dirt*(tire*.58+painted*.26)
        base=mix(base,[111,96,72],crust)
        # Chipped primer at exposed plate edges with isolated dark substrate.
        near=clip((.009-e)/.008)
        abras=near*clip((n3*.62+n4*.38-.29)*2.15)*painted
        base=mix(base,[190,179,151],abras*.44)
        chip=clip((.008*(.3+n2*.8)-e)*560)*clip((n3*.55+n4*.45-.50)*6)*painted
        base=mix(base,[81,83,72],chip*.73)
        # Olive panels pick up narrow gravity streaks and dust along weld toes.
        olive=np.isin(fam,[FIN.index(k) for k in ['olive','oliveedge','olivedeep']])
        drips=(streak-.5)*.115*olive*(1-np.abs(nz))
        base*=1+drips[...,None]
        # Laminated glass has a cool vertical reflection under fine desert haze.
        glasstone=clip((z-.74)/.20)*.57+n1*.28
        horizon=np.tanh((z-.815+.023*np.sin(y*16+x*8))*27)*.10
        pane=mix(np.array([22,37,45]),np.array([66,89,100]),clip(glasstone+horizon))+((n4-.5)*3)[...,None]
        base=np.where(glass[...,None],pane,base)
        # Raised bead lines on the sidewalls pick up road dust. Tread blocks
        # stay dark in the voids and polished at their contact edges.
        dy=np.minimum.reduce([abs(y-a) for a in (-1.083,-.512,.589,1.161)])
        radius=np.sqrt(dy**2+(z-.247)**2)
        sidewall=(fam==FIN.index('rubber'))*(np.abs(nx)>.65)
        ring=np.exp(-((radius-.159)/.0027)**2)+np.exp(-((radius-.186)/.0024)**2)
        base*=1+(ring*sidewall*.14)[...,None]
        # Mineral veins run through the rock, while coarse dark grains and
        # pale crushed fines remain visible between individual chunks.
        band=noise(x*.79,y*1.8,z*3.8,24)
        vein=clip(1.-np.abs(band-.55)*15.)**2*ore
        vein*=.28+.72*n2
        base=mix(base,[164,178,166],vein*.51)
        grain=clip((n4-.49)*3.0)
        matrix=(fam==FIN.index('shale'))
        base*=1+((grain-.30)*.235*matrix+(n3-.5)*.23*ore)[...,None]
        fleck=clip((n4*.64+n3*.36-.58)*4.8)*ore
        base=mix(base,[140,146,130],fleck*.29)
        # Impressed service-panel joints and domed fasteners are baked at
        # full resolution so the closed lids retain detail at negligible cost.
        wing=painted*(nz>.92)*(abs(z-.543)<.002)*(abs(x)>.38)
        jointdist=np.minimum.reduce([abs(y-q) for q in (-1.302,-.785,-.279,.389,.889,1.375)])
        joint=wing*np.exp(-(jointdist/.0038)**2)
        rivets=np.zeros_like(z)
        for px in (.396,.556):
            rd=np.sqrt((abs(x)-px)**2+(jointdist-.017)**2)
            rivets+=wing*np.exp(-(rd/.0065)**4)
        # Subtle closed-door witness lines in the lower armour.
        base*=1-(joint*.45+rivets*.19)[...,None]
        height[s]=((n3-.5)*.00075+(n4-.5)*.0004)*painted+abras*.00060-chip*.00115
        height[s]+=(n3-.5)*(.0030*tire+.0040*ore)+(n4-.5)*(.0020*tire+.0028*ore)
        height[s]+=vein*.0024-joint*.0025+rivets*.0030+sidewall*ring*.0024
        base*=(ao[s]*(1+(n4-.5)*.075*ore))[...,None]
        colours[s]=np.clip(base,0,255).astype(np.uint8)
        r=clip(rough[fam]+(n2-.5)*.10+(n4-.5)*.09+dust*.07-abras*.06)
        orm[s+(0,)]=255
        orm[s+(1,)]=(r*255).astype(np.uint8)
        orm[s+(2,)]=(clip(metal[fam]*(1-dust*.8)+chip*.10)*255).astype(np.uint8)
    # Tangent-space gradients evaluated inside each island avoid edge bleed
    # from unrelated faces. UV metric is the same in both chart directions.
    normal_pixels=np.zeros_like(colours)
    normal_pixels[:]=[128,128,255]
    for a in islands:
        sl=np.s_[a.y:a.y+a.h,a.x:a.x+a.w]
        by,bx=np.gradient(height[sl])
        nn=np.stack([-bx*density,-by*density,np.ones_like(bx)],axis=-1)
        nn/=np.sqrt((nn*nn).sum(axis=-1,keepdims=True))
        normal_pixels[sl]=np.rint((nn*.5+.5)*255).astype(np.uint8)
    byte_png(tmp/'Hauler_Normal.png',normal_pixels)
    byte_png(tmp/'Hauler_BaseColor.png',colours)
    half=orm.astype(np.uint16).reshape(1024,2,1024,2,3).mean(axis=(1,3)).astype(np.uint8)
    byte_png(tmp/'Hauler_RoughnessMetallic.png',half)

with tempfile.TemporaryDirectory(dir=ROOT) as cache:
    tmp=Path(cache)
    bake_atlas(tmp)
    images=[]
    for name,space in [('Hauler_BaseColor','sRGB'),('Hauler_RoughnessMetallic','Non-Color'),('Hauler_Normal','Non-Color')]:
        im=bpy.data.images.load(str(tmp/(name+'.png')))
        im.name=name
        im.colorspace_settings.name=space
        im.pack()
        images.append(im)
    for m in materials.values():
        nt=m.node_tree
        bs=nt.nodes.get('Principled BSDF')
        color=nt.nodes.new('ShaderNodeTexImage')
        color.image=images[0]
        rm=nt.nodes.new('ShaderNodeTexImage')
        rm.image=images[1]
        channels=nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(color.outputs['Color'],bs.inputs['Base Color'])
        nt.links.new(rm.outputs['Color'],channels.inputs['Color'])
        nt.links.new(channels.outputs['Green'],bs.inputs['Roughness'])
        nt.links.new(channels.outputs['Blue'],bs.inputs['Metallic'])
        source=nt.nodes.new('ShaderNodeTexImage')
        source.image=images[2]
        nmap=nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(source.outputs['Color'],nmap.inputs['Color'])
        nt.links.new(nmap.outputs['Normal'],bs.inputs['Normal'])
    bpy.ops.export_scene.gltf(filepath=str(ROOT/'hauler.glb'),export_format='GLB',
        export_yup=True,export_apply=True,export_texcoords=True,export_normals=True,
        export_materials='EXPORT',export_image_format='JPEG',export_jpeg_quality=92,
        export_cameras=False,export_lights=False,export_animations=False,export_extras=False)

# Render-only desert set. All staging is built after the game asset is exported.
def srgb(channel):
    x=channel/255.
    return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def rgb(col):
    return tuple(srgb(k) for k in col)+(1.,)
def make_ground():
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.002))
    ground=bpy.context.object
    ground.name='Preview sand'
    m=bpy.data.materials.new('Preview desert')
    m.use_nodes=True
    ground.data.materials.append(m)
    nt=m.node_tree
    nodes,link=nt.nodes,nt.links.new
    bs=nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.99
    xyz=nodes.new('ShaderNodeNewGeometry').outputs['Position']
    def noise(scale,detail,dist=0):
        n=nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.72
        n.inputs['Distortion'].default_value=dist
        link(xyz,n.inputs['Vector'])
        return n.outputs['Fac']
    def mathnode(op,a,b=None):
        node=nodes.new('ShaderNodeMath')
        node.operation=op
        for i,q in enumerate([a,b]):
            if q is None: continue
            if isinstance(q,(float,int)): node.inputs[i].default_value=q
            else: link(q,node.inputs[i])
        return node.outputs[0]
    def ramp(f,stops):
        n=nodes.new('ShaderNodeValToRGB')
        link(f,n.inputs[0])
        for i,(value,col) in enumerate(stops):
            el=n.color_ramp.elements[i] if i<2 else n.color_ramp.elements.new(value)
            el.position=value
            el.color=rgb(col)
        return n.outputs['Color']
    macro=noise(1.25,5,.27)
    grit=noise(110,2,.24)
    fine=noise(460,1)
    field=mathnode('ADD',mathnode('MULTIPLY',macro,.60),mathnode('MULTIPLY',grit,.40))
    sand=ramp(field,[(.23,(103,84,64)),(.76,(195,174,143)),(.50,(161,140,109))])
    # Two faint, interrupted tread impressions continue away from the rear wheels.
    sep=nodes.new('ShaderNodeSeparateXYZ')
    link(xyz,sep.inputs[0])
    xx,yy=sep.outputs['X'],sep.outputs['Y']
    axle=mathnode('SUBTRACT',mathnode('ABSOLUTE',xx),.491)
    lateral=mathnode('ABSOLUTE',axle)
    mask=mathnode('LESS_THAN',lateral,.092)
    track=mathnode('MULTIPLY',mask,mathnode('GREATER_THAN',yy,.85))
    fade=mathnode('MAXIMUM',0,mathnode('SUBTRACT',1,mathnode('MULTIPLY',mathnode('SUBTRACT',yy,1),.32)))
    track=mathnode('MULTIPLY',track,fade)
    phase=mathnode('MULTIPLY',mathnode('ADD',yy,mathnode('MULTIPLY',lateral,.84)),67)
    tread=mathnode('MULTIPLY',track,mathnode('GREATER_THAN',mathnode('SINE',phase),.03))
    tread=mathnode('MULTIPLY',tread,mathnode('MULTIPLY',macro,.43))
    mix=nodes.new('ShaderNodeMixRGB')
    link(tread,mix.inputs[0])
    link(sand,mix.inputs[1])
    mix.inputs[2].default_value=rgb((98,85,65))
    link(mix.outputs[0],bs.inputs['Base Color'])
    bump=nodes.new('ShaderNodeBump')
    h=mathnode('ADD',mathnode('MULTIPLY',grit,.63),mathnode('MULTIPLY',fine,.37))
    link(mathnode('SUBTRACT',h,tread),bump.inputs['Height'])
    bump.inputs['Distance'].default_value=.007
    bump.inputs['Strength'].default_value=.33
    link(bump.outputs['Normal'],bs.inputs['Normal'])
    # Sparse flakes of gravel bedded into the hardpan.
    gravel=Part('Preview gravel',(0,0,0))
    for j in range(1500):
        x,y=rng.uniform(-4,4),rng.uniform(-4,4)
        if abs(x)<.61 and abs(y)<1.51: continue
        r=rng.uniform(.0025,.0105)*(1.7 if rng.random()<.12 else 1)
        n=5
        ang=rng.random()*TAU
        pts=[(x+math.cos(ang+i*TAU/n)*r,y+math.sin(ang+i*TAU/n)*r*.70,-.0023) for i in range(n)]
        pts.append((x+r*.16,y+r*.12,r*rng.uniform(.17,.54)-.0023))
        gravel.add(pts,[(i,(i+1)%n,n) for i in range(n)],'rock')
    mesh=bpy.data.meshes.new('Ground gravel')
    mesh.from_pydata(gravel.v,[],gravel.f)
    obj=bpy.data.objects.new('Ground gravel',mesh)
    bpy.context.collection.objects.link(obj)
    for color in [(128,110,85),(158,139,110),(168,151,120)]:
        m=bpy.data.materials.new('Preview gravel')
        m.use_nodes=True
        shader=m.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value=rgb(color)
        shader.inputs['Roughness'].default_value=.96
        mesh.materials.append(m)
    for poly,seed in zip(mesh.polygons,gravel.seeds):
        poly.material_index=seed%3

def render_preview():
    make_ground()
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=64
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=5
    scene.world=bpy.data.worlds.new('High desert sky')
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.53,.63,.76,1)
    bg.inputs['Strength'].default_value=.48
    sun=bpy.data.lights.new('Noon sun','SUN')
    sun.energy=3.55
    sun.color=(1.,.925,.815)
    sun.angle=math.radians(1.5)
    obj=bpy.data.objects.new('Noon sun',sun)
    bpy.context.collection.objects.link(obj)
    obj.rotation_euler=V((-.59,.66,-1.33)).to_track_quat('-Z','Y').to_euler()
    data=bpy.data.cameras.new('Front three-quarter')
    cam=bpy.data.objects.new('Front three-quarter',data)
    bpy.context.collection.objects.link(cam)
    scene.camera=cam
    pitch=math.radians(50)
    azimuth=math.radians(58)
    eye=V((math.sin(azimuth)*math.cos(pitch),-math.cos(azimuth)*math.cos(pitch),math.sin(pitch)))
    rot=(-eye).to_track_quat('-Z','Y')
    cam.rotation_euler=rot.to_euler()
    right,up=rot@V((1,0,0)),rot@V((0,1,0))
    pts=[pt for p in parts for pt in p.v]
    hu=[right.dot(pt) for pt in pts]
    vu=[up.dot(pt) for pt in pts]
    focus=right*((min(hu)+max(hu))*.5)+up*((min(vu)+max(vu))*.5)
    cam.location=focus+eye*8
    scene.render.resolution_x=1280
    scene.render.resolution_y=960
    scene.render.resolution_percentage=100
    data.type='ORTHO'
    data.ortho_scale=max((max(hu)-min(hu))/.825,(max(vu)-min(vu))*(1280/960)/.80)
    data.clip_start=.01
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.filepath=str(ROOT/'preview.png')
    bpy.ops.render.render(write_still=True)
subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                '--python',str(Path(__file__).resolve()),'--','--verify-hauler'],check=True)
render_preview()
