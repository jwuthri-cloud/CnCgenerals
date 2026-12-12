"""Build, texture, export, render and audit an original expeditionary headquarters.

Run with Blender 5.3.1: blender -b --factory-startup --python build_hq.py
The material baker evaluates the surface recipes directly in each face's UV island.
All temporary images live beside the output files and are removed at the end.
"""
import bpy
import bmesh
import numpy as np
import math
import random
import struct
import json
import os
import sys
import subprocess
import tempfile
from pathlib import Path
from collections import Counter
from mathutils import Vector, Quaternion

ROOT = Path(__file__).resolve().parent
DEST = ROOT / "hq.glb"
PARTS = ('Base', 'Radar', 'Dish', 'Door', 'Conveyor', 'Masts', 'Scaffold', 'Rubble')
MATERIALS = ('Paint', 'Olive', 'Dark', 'Metal', 'Glass', 'TeamColor')
def audit_glb():
    """Inspect the delivered bytes in an empty second Blender process."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    raw=DEST.read_bytes()
    n=struct.unpack('<I',raw[12:16])[0]
    doc=json.loads(raw[20:20+n])
    bpy.ops.import_scene.gltf(filepath=str(DEST))
    bpy.context.view_layer.update()
    loaded={o.name:o for o in bpy.context.scene.objects}
    assert set(loaded)==set(PARTS)|{'HQ'}, sorted(loaded)
    assert loaded['HQ'].parent is None and loaded['HQ'].location.length<1e-5
    assert not doc.get('cameras') and not doc.get('animations')
    lo=np.full(3,np.inf); hi=-lo; counts={}; mat_use={}; ro=[]
    for name in PARTS:
        obj=loaded[name]; assert obj.parent==loaded['HQ']
        mesh=obj.data; mesh.calc_loop_triangles()
        counts[name]=len(mesh.loop_triangles)
        v=np.array([tuple(obj.matrix_world @ pt.co) for pt in mesh.vertices])
        lo=np.minimum(lo,v.min(axis=0)); hi=np.maximum(hi,v.max(axis=0))
        if name=='Rubble': assert v[:,2].max()<=.6001
        if name=='Scaffold': assert 1.40<=v[:,2].max()<=1.60
        mat_use[name]=sorted({mesh.materials[p.material_index].name for p in mesh.polygons})
        ro.append(f'| {name} | HQ | {counts[name]:,} | {", ".join(mat_use[name])} |')
        print(name,'parent:',obj.parent.name,'triangles:',counts[name],'materials:',mat_use[name],
              'bounds:',v.min(axis=0),v.max(axis=0),flush=True)
    total=sum(counts.values()); names={m['name'] for m in doc['materials']}
    print('Fresh-import totals:',total,'triangles;',len(raw),'bytes; extents:',hi-lo,'bounds:',lo,hi,'materials:',sorted(names),flush=True)
    assert 12000<=total<=20000 and len(raw)<5000000
    assert np.all(np.abs(lo[:2]+2)<.01001) and np.all(np.abs(hi[:2]-2)<.01001)
    assert np.all(lo[:2]>=-2.00001) and np.all(hi[:2]<=2.00001) and abs(lo[2])<.0001 and hi[2]<=3.0001
    assert names==set(MATERIALS)
    assert len(doc['images'])==3 and all('bufferView' in im for im in doc['images'])
    assert all(len(loaded[name].data.uv_layers)==1 for name in PARTS)
    expected={'HQ base colour':((2048,2048),'image/jpeg'),
              'HQ roughness metallic':((1024,1024),'image/jpeg'),
              'HQ surface normal':((1024,1024),'image/png')}
    for im in doc['images']:
        dims,mime=expected[im['name']]
        assert tuple(bpy.data.images[im['name']].size)==dims and im['mimeType']==mime
    tm=next(m for m in doc['materials'] if m['name']=='TeamColor')
    assert np.allclose(tm['pbrMetallicRoughness']['baseColorFactor'],(.323143,.323143,.323143,1))

    # Quantify the portion of the assembled plan that can carry a tint.
    loaded['Scaffold'].hide_viewport=True; loaded['Rubble'].hide_viewport=True
    bpy.context.view_layer.update(); deps=bpy.context.evaluated_depsgraph_get()
    tinted=hit_count=0
    for x in np.linspace(-1.99,1.99,180):
        for y in np.linspace(-1.99,1.99,180):
            hit,point,normal,face_index,obj,matrix=bpy.context.scene.ray_cast(deps,(x,y,3.1),(0,0,-1))
            if hit:
                hit_count+=1
                mat=obj.data.materials[obj.data.polygons[face_index].material_index]
                tinted+=mat.name=='TeamColor'
    coverage=100*tinted/hit_count
    print(f'TeamColor visible plan coverage: {coverage:.2f}%',flush=True)
    assert 8<=coverage<=12
    def fmt(v): return '('+', '.join(f'{a:.3f}' for a in v)+')'
    pivots=[]
    for name,detail in [('Radar','Azimuth bearing at the base of the geodesic shell'),
                        ('Dish','Vertical slew bearing below the reflector fork'),
                        ('Door','Top roller, aligned with the local X axis'),
                        ('Conveyor','Centre of the lower drive pulley at the hopper')]:
        pt=loaded[name].matrix_world.translation
        pivots.append(f'| {name} | {fmt(pt)} | {fmt((pt.x,pt.z,-pt.y))} | {detail} |')
    sc_z=max((loaded['Scaffold'].matrix_world@v.co).z for v in loaded['Scaffold'].data.vertices)
    ru_z=max((loaded['Rubble'].matrix_world@v.co).z for v in loaded['Rubble'].data.vertices)
    report=[
        '# Expeditionary headquarters','',
        f'Fresh import in Blender {bpy.app.version_string} measured **{total:,} triangles**, including '
        f'{counts["Scaffold"]:,} for Scaffold and {counts["Rubble"]:,} for Rubble. '
        f'The completed headquarters uses {total-counts["Scaffold"]-counts["Rubble"]:,} triangles.','',
        f'The binary GLB is **{len(raw):,} bytes** ({len(raw)/1000000:.3f} MB). '
        f'The imported Blender-space bounds run from {fmt(lo)} to {fmt(hi)}, giving dimensions of '
        f'{fmt(hi-lo)} tiles. The front faces Blender −Y and glTF +Z. One unit equals one tile.','',
        '## Object hierarchy and materials','',
        '| Object | Parent | Triangles | Assigned materials |','| --- | --- | ---: | --- |',
        '| HQ | Scene | 0 | Root empty at the ground centre |',*ro,'',
        '## Moving-part pivots','','| Part | Blender XYZ | glTF XYZ | Placement |',
        '| --- | --- | --- | --- |',*pivots,'',
        '## Surfaces and state selection','',
        'All eight meshes share one UV set, with a distinct padded island for every polygon. '
        'The embedded set contains a 2048 × 2048 JPEG albedo atlas, a 1024 × 1024 roughness/metallic atlas '
        '(green/blue channels), and a 1024 × 1024 PNG tangent-space normal atlas. The script bakes '
        'weathering in object-space coordinates before packing the images. TeamColor uses a neutral '
        f'grey tint on roof cassettes, the command window shade and the covered link. A top-down ray sample measured {coverage:.1f}% '
        'TeamColor coverage of the completed footprint.','',
        f'Scaffold reaches {sc_z:.3f} tiles. Rubble reaches {ru_z:.3f} tiles. '
        'For normal play, show Base, Radar, Dish, Door, Conveyor and Masts. For construction '
        'or destruction, show only Scaffold or Rubble under HQ. Both alternatives are exported '
        'at their working positions, so a viewer that draws every node will superimpose them. '
        'The left and right panels of preview-states.png show construction and destruction respectively.','',
        'The preview stage, sun and cameras are render-only. The delivered asset contains no animation.','',
        'Rebuild with `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_hq.py`. '
        'Use the same command with `-- --audit` appended to repeat just the import checks.','']
    (ROOT/'NOTES.md').write_text(chr(10).join(report))

if '--audit' in sys.argv:
    audit_glb()
    sys.exit(0)

PI = math.pi
TAU = math.tau
V = Vector
rng = random.Random(5719)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
group = 'Base'
origins = {s: V((0,0,0)) for s in PARTS}
faces = {s: [] for s in PARTS}
# The same paint material also carries concrete, earth-filled textile, and ceramic
# radome finishes. Surface identities are baked into the common atlas.
# Values are the dry, unlit sRGB albedos.
recipes = {
    'ramp': ('Paint',(153,145,127)),
    'cassette': ('Paint',(187,169,138)), 'team_lid': ('TeamColor',(154,154,154)),
    'wrecksoil': ('Paint',(103,96,78)), 'wrecksheet': ('Paint',(145,131,106)),
    'paint': ('Paint',(177,158,124)), 'light': ('Paint',(194,178,147)),
    'roof': ('Paint',(187,169,138)), 'frame': ('Paint',(146,129,98)),
    'rib': ('Paint',(172,151,116)), 'trim': ('Paint',(157,141,110)),
    'fabric': ('Paint',(157,145,116)), 'earth': ('Paint',(139,124,100)),
    'slab': ('Paint',(148,137,117)), 'apron': ('Paint',(157,144,120)),
    'concrete': ('Paint',(166,157,138)), 'radome': ('Paint',(204,201,182)),
    'wood': ('Paint',(156,137,104)), 'rock': ('Paint',(108,103,88)),
    'olive': ('Olive',(99,101,77)), 'canvas': ('Olive',(107,111,83)),
    'crate': ('Olive',(106,108,82)), 'camo': ('Olive',(111,114,86)),
    'dark': ('Dark',(61,61,53)), 'rubber': ('Dark',(56,55,49)),
    'recess': ('Dark',(44,45,41)), 'belt': ('Dark',(74,72,62)),
    'vent': ('Dark',(65,66,58)), 'mast': ('Metal',(102,103,91)),
    'metal': ('Metal',(132,132,115)), 'wire': ('Metal',(112,111,97)),
    'steel': ('Metal',(103,102,90)), 'lamp': ('Glass',(199,201,180)),
    'glass': ('Glass',(59,76,78)), 'team': ('TeamColor',(154,154,154)),
}

def face(points, skin):
    pts = [V(p) for p in points]
    if len(pts) >= 3 and (pts[1]-pts[0]).cross(pts[2]-pts[0]).length > 1e-10:
        faces[group].append((pts,skin))

def box(x,y,z,w,d,h,skin, angle=0):
    """Centred in XY, with its lower face at z."""
    c,s=math.cos(angle),math.sin(angle)
    poly=[(x+a*c-b*s,y+a*s+b*c) for a,b in
          [(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]]
    prism(poly,z,z+h,skin)

def prism(poly,z0,z1,skin,top=None):
    a=[(x,y,z0) for x,y in poly]; b=[(x,y,z1) for x,y in poly]
    shell(a,b,skin,top)

def shell(a,b,skin,top=None):
    face(a[::-1],skin); face(b,top or skin)
    for i in range(len(a)):
        j=(i+1)%len(a)
        face((a[i],a[j],b[j],b[i]),skin)

def outline(x,y,w,d,k):
    k=min(k,w*.48,d*.48)
    return [(x+i,y+j) for i,j in [(-w/2+k,-d/2),(w/2-k,-d/2),
        (w/2,-d/2+k),(w/2,d/2-k),(w/2-k,d/2),(-w/2+k,d/2),
        (-w/2,d/2-k),(-w/2,-d/2+k)]]

def pad(x,y,z,w,d,h,k,skin,top=None):
    # Inset feet and cassettes bed directly against their supporting surface.
    # Preserve the underside of ground pads, cantilevered trims and deck frames.
    poly=outline(x,y,w,d,k)
    lower=[(a,b,z) for a,b in poly]; upper=[(a,b,z+h) for a,b in poly]
    if z<.001 or skin in ('frame','steel'): face(lower[::-1],skin)
    face(upper,top or skin)
    for i in range(8):
        j=(i+1)%8; face((lower[i],lower[j],upper[j],upper[i]),skin)

def tube(a,b,r,skin,n=8,r2=None,caps=True):
    a,b=V(a),V(b); v=(b-a).normalized()
    if v.length < .5: return
    u=v.cross(V((0,0,1)) if abs(v.z)<.9 else V((0,1,0))).normalized()
    w=v.cross(u); r2=r if r2 is None else r2
    ring=[u*math.cos(TAU*i/n)+w*math.sin(TAU*i/n) for i in range(n)]
    lower=[a+r*s for s in ring]; upper=[b+r2*s for s in ring]
    if caps:
        face(lower[::-1],skin); face(upper,skin)
    for i in range(n):
        j=(i+1)%n
        face((lower[i],lower[j],upper[j],upper[i]),skin)

def cyl(x,y,z,r,h,skin,n=12,r2=None):
    tube((x,y,z),(x,y,z+h),r,skin,n,r2)

def beam(a,b,w,skin,n=4):
    tube(a,b,w,skin,n,caps=False)

def sheet(a,b,z,h,skin,step=.092,depth=.014):
    """Roll-formed sheet with a trapezoidal corrugation, outward to the right."""
    a,b=V((*a,z)),V((*b,z)); t=(b-a).normalized(); out=V((t.y,-t.x,0))
    n=max(2,round((b-a).length/step)); prev=a
    for j in range(n):
        for k,dep in ((.18,0),(.28,depth),(.64,depth),(.76,0),(1,0)):
            nxt=a+(b-a)*((j+k)/n)+out*dep
            face((prev,nxt,nxt+V((0,0,h)),prev+V((0,0,h))),skin)
            prev=nxt

def railing(a,b,z,h=.17):
    a,b=V((*a,z)),V((*b,z)); n=max(1,math.ceil((b-a).length/.34))
    for i in range(n+1):
        p=a.lerp(b,i/n)
        beam(p,p+V((0,0,h+.009)),.009,'mast',5)
    for off in (h,h*.48):
        beam(a+V((0,0,off)),b+V((0,0,off)),.008,'metal',5)

def module(x,y,z,w,d,h,garage=False):
    # Interlocking floor and roof rails, recessed wall fields, corner fittings.
    pad(x,y,z,w+.018,d+.018,.046,.023,'frame')
    pad(x,y,z+.045,w,d,.035,.020,'trim')
    cap=z+h
    pad(x,y,cap-.065,w+.036,d+.035,.050,.024,'frame')
    pad(x,y,cap-.015,w+.025,d+.026,.026,.023,'light','roof')
    corners=[(x-w/2,y-d/2),(x+w/2,y-d/2),(x+w/2,y+d/2),(x-w/2,y+d/2)]
    for i,(cx,cy) in enumerate(corners):
        nx,ny=corners[(i+1)%4]
        if not (garage and i==0):
            sheet((cx,cy),(nx,ny),z+.077,h-.143,'rib')
        pad(cx,cy,z+.026,.07,.07,h-.038,.009,'trim')
        for zz in (z+.04,cap-.065):
            box(cx,cy,zz,.077,.078,.043,'frame')
        # The dark ISO handling pockets sit in their forged corner castings.
        box(cx,cy-.040,cap-.055,.030,.002,.013,'dark')
    return cap+.011

def roof_lid(x,y,z,w,d,skin):
    pad(x,y,z,w,d,.010,.026,'frame')
    pad(x,y,z+.010,w-.021,d-.021,.016,.025,skin,'team_lid' if skin=='team' else 'cassette')
    for yy in (y-d*.35,y+d*.35):
        box(x-w*.46,yy,z+.022,.027,.044,.014,'metal')

def window(x,y,z,w,h,side=False):
    def layer(offset,ww,hh,zz,ss):
        if side: box(x+offset,y,zz,.015,ww,hh,ss)
        else: box(x,y-offset,zz,ww,.015,hh,ss)
    layer(.007,w+.035,h+.033,z-.016,'trim')
    layer(.018,w+.012,h+.012,z-.006,'rubber')
    layer(.028,w,h,z,'glass')
    layer(.034,.014,h,z,'frame')
    layer(.044,w+.053,.022,z+h+.014,'light')

def personnel_door(x,y,z):
    box(x,y,z,.285,.036,.494,'frame')
    box(x,y-.023,z+.015,.252,.021,.464,'dark')
    box(x,y-.037,z+.023,.231,.014,.446,'trim')
    window(x,y-.048,z+.306,.161,.091)
    box(x+.075,y-.053,z+.212,.045,.018,.014,'metal')
    for i in range(3):
        box(x,y-.042-(2-i)*.057,.041,.334,.153,.033*(i+1),'concrete')

def stairs(x,y,z,w,count,run,rise):
    for i in range(count):
        box(x,y+i*run,z,w,run+.004,rise*(i+1),'concrete')
        box(x,y+i*run-run*.44,z+rise*(i+1),w,.014,.006,'metal')

def hvac(x,y,z,w,d,h,fan=True):
    for dx in (-w*.32,w*.32): box(x+dx,y,z,.036,d+.023,.029,'rubber')
    pad(x,y,z+.029,w,d,h,.019,'trim')
    pad(x,y,z+.029+h,w+.016,d+.014,.016,.014,'light')
    box(x,y-d/2-.004,z+.055,w*.80,.006,h*.66,'vent')
    for j in range(4):
        box(x,y-d/2-.009,z+.061+j*h*.15,w*.78,.016,.009,'metal')
    if fan:
        r=min(w,d)*.36; zz=z+h+.048
        cyl(x,y,zz-.007,r+.015,.008,'frame',16)
        cyl(x,y,zz,r,.007,'recess',16)
        for j in range(7):
            a=TAU*j/7
            pts=[(x+r*s*math.cos(a+k),y+r*s*math.sin(a+k),zz+.009)
                 for s,k in ((.18,0),(.86,.28),(.83,.69),(.25,.40))]
            face(pts,'steel')
        for j in (-2,-1,0,1,2):
            dx=j*r*.31; dy=(r*r-dx*dx)**.5
            beam((x+dx,y-dy,zz+.020),(x+dx,y+dy,zz+.020),.004,'mast')
        cyl(x,y,zz+.011,r*.20,.012,'metal',9)

def ladder(x,y,z,h):
    for xx in (x-.064,x+.064):
        beam((xx,y,z),(xx,y,z+h),.011,'metal',6)
        for zz in (z+.055,z+h-.11): beam((xx,y,zz),(xx,y+.057,zz),.009,'steel')
    for j in range(max(2,int(h/.084))):
        zz=z+.054+j*.084
        beam((x-.067,y,zz),(x+.067,y,zz),.008,'metal',5)

def basket(x,y,w,d,h):
    z=.036
    o=outline(x,y,w,d,.037)
    lo=[(a,b,z) for a,b in o]
    hi=[(a,b,z+h+rng.uniform(-.008,.008)) for a,b in o]
    for i in range(8):
        j=(i+1)%8
        face((lo[i],lo[j],hi[j],hi[i]),'fabric')
        if i%2==0: beam(lo[i],hi[i],.006,'wire')
    inner=[(x+(a-x)*.93,y+(b-y)*.93,c-.015) for a,b,c in hi]
    for i in range(8):
        j=(i+1)%8; face((hi[i],hi[j],inner[j],inner[i]),'fabric')
    mid=(x+.012,y-.016,z+h+.011)
    for i in range(8): face((inner[i],inner[(i+1)%8],mid),'earth')

def crate(x,y,z,w,d,h,angle=0):
    box(x,y,z,w,d,h,'crate',angle)
    box(x,y,z+h-.016,w+.014,d+.014,.024,'olive',angle)
    c,s=math.cos(angle),math.sin(angle)
    for u in (-w*.31,w*.31):
        box(x+u*c,y+u*s,z+.004,.019,d+.012,h+.009,'frame',angle)
    for u in (-w*.31,w*.31):
        box(x+u*c+d*.5*s,y+u*s-d*.5*c,z+h*.68,.036,.012,.037,'steel',angle)

def dish(center,axis,r,skin='light',n=18):
    p=V(center); ax=V(axis).normalized()
    u=ax.cross(V((0,0,1))).normalized(); v=ax.cross(u)
    rings=[]
    for t in (0.13,.54,1):
        rings.append([p+u*(r*t*math.cos(TAU*i/n))+v*(r*t*math.sin(TAU*i/n))
                      +ax*(r*.32*t*t) for i in range(n)])
    face(rings[0],skin)
    for a,b in zip(rings,rings[1:]):
        for i in range(n):
            j=(i+1)%n; face((a[i],b[i],b[j],a[j]),skin)
    back=p-ax*(r*.15); focus=p+ax*r*.76
    for i in range(n):
        j=(i+1)%n
        face((back,rings[-1][j],rings[-1][i]),'trim')
        if i%3==0: beam(back,rings[-1][i],r*.021,'metal')
    for i in (0,n//3,2*n//3): beam(rings[-1][i],focus,r*.018,'steel',5)
    tube(focus-ax*r*.055,focus+ax*r*.075,r*.087,'dark',8)

def truss(x,y,z,h,r0,r1,bays,skin='mast',fallen=False):
    def point(t,i):
        r=r0+(r1-r0)*t; a=TAU*i/3+.3
        if fallen: return V((x+t*h,y+r*math.cos(a)+.23*t,z+r*math.sin(a)+.04*math.sin(PI*t)))
        return V((x+r*math.cos(a),y+r*math.sin(a),z+t*h))
    for i in range(3):
        beam(point(0,i),point(1,i),.013 if not fallen else .011,skin,6)
    for j in range(bays):
        lo,hi=j/bays,(j+1)/bays
        for i in range(3):
            k=(i+1)%3
            beam(point(lo,i),point(lo,k),.0067,skin)
            a,b=(i,k) if j%2==0 else (k,i)
            beam(point(lo,a),point(hi,b),.007,skin)
    for i in range(3): beam(point(1,i),point(1,(i+1)%3),.006,skin)

# A thin compacted sub-base, poured wheel apron, and open approach on -Y.
pad(0,0,0,4,4,.034,.063,'earth','slab')
pad(-.63,-1.58,.034,1.94,.825,.022,.03,'concrete','apron')
pad(1.14,-1.36,.034,1.42,1.18,.018,.045,'slab','apron')
for x in (-1.47,.22):
    box(x,-1.58,.054,.019,.80,.01,'frame')

# The front module is genuinely hollow. Return walls, a high dark liner, and a
# rolled-up shutter reveal the parking pocket under the upper head rail.
bx,by=-.64,-.54
roof1=module(bx,by,.058,1.91,1.49,.825,True)
front=by-1.49/2
for x in (-1.445,.167):
    box(x,front,.087,.294,.116,.674,'frame')
    box(x,front-.064,.105,.224,.018,.630,'rib')
    box(x+(-.087 if x>0 else .087),front-.091,.093,.043,.055,.651,'dark')
    for z in (.17,.62):
        box(x,front-.079,z,.125,.015,.036,'trim')
    box(x,front-.077,.108,.266,.051,.09,'concrete')
box(bx,front,.742,1.90,.113,.106,'trim')
box(bx,front-.067,.749,1.43,.036,.025,'dark')
box(bx,front-.076,.838,1.88,.079,.029,'light')
# A cast approach rises continuously to the module floor rails.
ramp_front,ramp_back=-1.666,front+.034
ramp_outline=[(-1.302,ramp_front),(.022,ramp_front),(.022,ramp_back),(-1.302,ramp_back)]
ramp_floor=[(x,y,.055) for x,y in ramp_outline]
ramp_deck=[(x,y,.059 if i<2 else .140) for i,(x,y) in enumerate(ramp_outline)]
shell(ramp_floor,ramp_deck,'concrete','ramp')
for xx in (-1.276,-.005):
    beam((xx,ramp_front+.014,.064),(xx,ramp_back-.010,.144),.006,'steel',5)
# Longitudinal internal rails, a service bulkhead and a pair of inset luminaires.
box(bx,by+.29,.09,1.63,.045,.67,'dark')
box(bx,by-.22,.728,1.57,.90,.037,'recess')
for x in (-1.21,-.07):
    box(x,by-.27,.098,.031,1.15,.008,'steel')
    box(x,by+.262,.62,.15,.016,.032,'lamp')
for x in (-1.46,.17):
    box(x,front-.098,.663,.11,.049,.054,'dark')
    box(x,front-.126,.674,.083,.006,.031,'lamp')
group='Door'
origins[group]=V((bx,front+.006,.745))
tube((bx-.672,front+.040,.746),(bx+.672,front+.040,.746),.066,'dark',12)
for i in range(4):
    zz=.581+i*.042
    box(bx,front+.005,zz,1.332,.033,.040,'steel')
    box(bx,front-.014,zz+.004,1.329,.008,.010,'dark')
box(bx,front+.001,.573,1.342,.045,.017,'rubber')
group='Base'

roof2=module(-.48,.826,.05,2.40,1.015,.728)
roof3=module(-.54,.854,.789,1.73,.899,.728)
roof4=module(1.243,.604,.052,.889,1.21,.767)
# Face of the upper operations module, with hooded clerestory windows.
for x,w in ((-1.115,.305),(-.733,.323),(.072,.267)):
    window(x,.387,1.157,w,.147)
box(-.321,.389,.817,.285,.046,.532,'frame')
box(-.321,.359,.831,.249,.02,.504,'light')
window(-.321,.344,1.138,.171,.132)
box(-.236,.337,1.015,.044,.025,.013,'steel')
for yy in (.69,1.036): window(.333,yy,1.125,.224,.137,True)
# Folding command-window shade, held out from the wall on two short stays.
for xx in (-1.30,-.551):
    beam((xx,.387,1.218),(xx,.292,1.400),.009,'metal',5)
face(((-1.329,.282,1.395),(-.526,.282,1.395),(-.526,.391,1.43),(-1.329,.391,1.43)),'team')
beam((-1.334,.282,1.395),(-.521,.282,1.395),.010,'frame',5)
# Exposed seam covers and upper service catwalk.
pad(-.485,.259,.788,1.81,.253,.050,.018,'steel','frame')
railing((-.99,.130),(-.54,.130),.844,.129)
railing((-.105,.13),(.39,.13),.844,.129)
ladder(.335,.11,.083,.774)
# Lower covered passage and elevated link connecting the prefabs.
for y in (.48,.87):
    box(.747,y,.07,.026,.026,.64,'frame')
box(.734,.675,.127,.26,.43,.042,'steel')
pad(.730,.687,.678,.40,.56,.050,.034,'frame','team')
for yy in (.46,.91): box(.733,yy,.722,.34,.027,.017,'metal')
box(-.496,.277,.068,.78,.44,.651,'trim')
pad(-.496,.278,.715,.88,.465,.051,.023,'roof')

# Roof sheet cassettes, recessed channels, tie-downs, and service equipment.
for xx,ww,skin in ((-1.285,.491,'roof'),(-.718,.565,'roof'),(-.066,.654,'team')):
    for yy,dd in ((-.930,.614),(-.189,.816)):
        roof_lid(xx,yy,roof1+.006,ww,dd,skin)
# Small fold-down handles project beyond the lid outlines.
for x,y,z in ((-.067,-1.102,roof1+.047),(1.009,.251,roof4+.043),(-1.18,.57,roof3+.039)):
    for xx in (x-.045,x+.045): beam((xx,y,z-.010),(xx,y,z+.023),.0055,'steel',5)
    beam((x-.045,y,z+.023),(x+.045,y,z+.023),.006,'steel',5)
# Right roof: one longitudinal grey cassette alongside the roof terminal.
roof_lid(1.008,.601,roof4+.002,.306,1.106,'team')
roof_lid(1.431,.596,roof4+.002,.467,1.106,'roof')
roof_lid(-1.165,.854,roof3,.429,.78,'team')
roof_lid(.067,.864,roof3,.403,.788,'roof')
hvac(.002,-.308,roof1+.052,.392,.35,.157)
hvac(-1.308,.827,roof2+.012,.245,.276,.184)
hvac(1.423,1.018,roof4+.049,.334,.257,.13)
for x in (-.416,-.381):
    beam((x,-1.171,roof1+.041),(x,.055,roof1+.041),.012,'metal',7)
for y in (-1.075,-.647,-.20):
    box(-.399,y,roof1+.035,.094,.026,.036,'trim')
# Side-mounted HVAC condensers and drain lines on the receiving module.
for y in (.294,.703):
    box(1.714,y,.424,.090,.276,.208,'frame')
    box(1.766,y,.434,.013,.247,.176,'vent')
    for i in range(5): box(1.781,y,.442+.032*i,.029,.239,.009,'metal')
    beam((1.722,y-.093,.426),(1.722,y-.093,.133),.010,'steel',6)
window(1.701,.966,.529,.214,.108,True)
personnel_door(1.519,-.019,.12)
# Small secondary stair servicing the upper gallery of the stacked modules.
stairs(-1.545,.115,.048,.210,4,.061,.061)
railing((-1.642,.034),(-1.642,.303),.298,.126)

# Short cylindrical instrument room. The rotating dome has a circular bearing
# and a clipped geodesic shell, with its actual triangular panel joints.
rx,ry=-.496,.864
cyl(rx,ry,roof3+.008,.495,.046,'frame',32)
cyl(rx,ry,roof3+.054,.456,.132,'light',32)
for i in range(24):
    a=TAU*i/24
    box(rx+.456*math.cos(a),ry+.456*math.sin(a),roof3+.062,.012,.019,.11,'trim',a)
cyl(rx,ry,roof3+.184,.472,.029,'dark',40)
group='Radar'
zring=roof3+.213
origins[group]=V((rx,ry,zring))
cyl(rx,ry,zring,.484,.030,'trim',40)
R=.519; cz=zring+.169
bm=bmesh.new()
bmesh.ops.create_icosphere(bm,subdivisions=2,radius=R)
cut=zring+.028
for f in bm.faces:
    pts=[v.co.copy()+V((rx,ry,cz)) for v in f.verts]
    clipped=[]
    for i,p in enumerate(pts):
        q=pts[(i+1)%len(pts)]
        if p.z>=cut: clipped.append(p)
        if (p.z>=cut)!=(q.z>=cut):
            clipped.append(p.lerp(q,(cut-p.z)/(q.z-p.z)))
    if len(clipped)<3: continue
    mid=sum(clipped,V())/len(clipped)
    ins=[p.lerp(mid,.023) for p in clipped]
    norm=f.normal.normalized() if f.normal.length>.1 else (mid-V((rx,ry,cz))).normalized()
    outer=[p-norm*.0015 for p in clipped]
    face(ins,'radome')
    for i in range(len(ins)):
        j=(i+1)%len(ins); face((outer[i],outer[j],ins[j],ins[i]),'trim')
bm.free()
group='Base'
# Satellite terminal: pedestal fixed to roof, fork and reflector slew together.
dx,dy=1.426,.436
cyl(dx,dy,roof4+.033,.159,.028,'trim',16)
cyl(dx,dy,roof4+.061,.073,.100,'steel',12)
group='Dish'
dz=roof4+.156
origins[group]=V((dx,dy,dz))
cyl(dx,dy,dz,.093,.042,'dark',12)
for xx in (dx-.072,dx+.072):
    beam((xx,dy,dz+.027),(xx,dy+.011,dz+.161),.024,'mast',6)
dish((dx,dy,dz+.16),(.39,-.52,.76),.271,'light',24)
group='Base'

# Roof camouflage scrim. Each strip sags into the roof span; irregularly cut
# apertures and the woven camouflage material let the pale roof show through.
x0,x1=-1.522,-.616; y0,y1=-1.193,-.048
for xx in (x0,x1):
    for yy in (y0,y1):
        beam((xx,yy,roof1+.034),(xx,yy,roof1+.227),.012,'mast',6)
nx,ny=11,13
grid={}
for j in range(ny+1):
    for i in range(nx+1):
        u,v=i/nx,j/ny
        xx=x0+(x1-x0)*u; yy=y0+(y1-y0)*v
        if 0<i<nx: xx+=rng.uniform(-.012,.012)
        if 0<j<ny: yy+=rng.uniform(-.012,.012)
        zz=roof1+.228-.077*math.sin(PI*u)-.061*math.sin(PI*v)+.019*math.sin(3*PI*v+u)
        grid[i,j]=V((xx,yy,zz))
for j in range(ny):
    for i in range(nx):
        a,b,c,d=grid[i,j],grid[i+1,j],grid[i+1,j+1],grid[i,j+1]
        if (i*3+j*7+i*j)%5<2: a,b,c,d=b,c,d,a
        if rng.random()<.60:
            # A slit is a cut inside the leaf, so the carrier scrim stays continuous.
            mid=a.lerp(c,rng.uniform(.39,.61))
            l=mid.lerp(a,.56); r=mid.lerp(c,.52)
            u=mid.lerp(b,.13)-V((0,0,.009)); v=mid.lerp(d,.17)+V((0,0,.007))
            face((a,b,u,l),'camo'); face((b,c,r,u),'camo')
            face((c,d,v,r),'camo'); face((d,a,l,v),'camo')
        else: face((a,b,c,d),'camo')
for edge in ([grid[i,0] for i in range(nx+1)],[grid[i,ny] for i in range(nx+1)],
             [grid[0,j] for j in range(ny+1)],[grid[nx,j] for j in range(ny+1)]):
    for a,b in zip(edge,edge[1:]): beam(a,b,.007,'olive')

# Loose scalloped selvedge, with gravity pulling the middle clear of the eave.
for edge,direction in (([grid[i,0] for i in range(nx+1)],V((0,-1,0))),
                       ([grid[0,j] for j in range(ny+1)],V((-1,0,0)))):
    fringe=[]
    for j,p in enumerate(edge):
        t=j/(len(edge)-1); drop=(.034+.064*math.sin(PI*t))*rng.uniform(.71,1.13)
        fringe.append(p+direction*.023-V((0,0,drop)))
    for j in range(len(edge)-1): face((edge[j],edge[j+1],fringe[j+1],fringe[j]),'camo')
# The low drop-off pit has a splayed wear liner and an exposed inclined belt.
hx,hy=1.10,-1.31
pad(hx,hy,.049,1.11,.68,.041,.072,'concrete')
outer=outline(hx,hy,1.053,.622,.082)
inner=outline(hx,hy,.906,.482,.066)
throat=outline(hx,hy+.040,.49,.18,.039)
for i in range(8):
    j=(i+1)%8
    a,b=outer[i],outer[j]; c,d=inner[i],inner[j]
    face(((*a,.089),(*b,.089),(*b,.245),(*a,.245)),'frame')
    face(((*a,.245),(*b,.245),(*d,.245),(*c,.245)),'metal')
    face(((*c,.245),(*d,.245),(*throat[j],.095),(*throat[i],.095)),'steel')
    beam((*a,.242),(*b,.242),.008,'light')
face([(*p,.095) for p in throat],'recess')
for xx in (.69,.89,1.31,1.51):
    box(xx,hy-.32,.096,.025,.034,.134,'trim')
def stone(x,y,z,r,skin='rock',flat=.7):
    n=rng.choice((5,6,7)); a0=rng.uniform(0,TAU)
    ring=[(x+math.cos(a0+TAU*i/n)*r*rng.uniform(.78,1.12),
           y+math.sin(a0+TAU*i/n)*r*rng.uniform(.58,.90),z+r*rng.uniform(.08,.21)) for i in range(n)]
    top=(x+r*.12,y-r*.16,z+r*flat)
    for i in range(n): face((ring[i],ring[(i+1)%n],top),skin)
for i in range(29):
    xx=hx+rng.uniform(-.223,.223); yy=hy+rng.uniform(-.033,.095)
    stone(xx,yy,.10,rng.uniform(.026,.066))
for i in range(13):
    stone(hx+rng.uniform(-.41,.44),hy-rng.uniform(.34,.49),.053,rng.uniform(.011,.027))
start=V((1.079,-1.042,.182)); end=V((1.079,.015,.591))
along=(end-start).normalized(); across=V((1,0,0)); up=across.cross(along).normalized()
def beltpoint(t,u,h):
    return start.lerp(end,t)+across*u+up*h
for s in (-1,1):
    for h in (-.093,.014):
        beam(beltpoint(0,s*.149,h),beltpoint(1,s*.149,h),.014,'frame',5)
    for i in range(6):
        t=i/6
        beam(beltpoint(t,s*.149,-.09),beltpoint(t+1/6,s*.149,.014),.009,'steel')
    for t in (.21,.70,.93):
        p=beltpoint(t,s*.152,-.075)
        beam((p.x,p.y,.061),p,.020,'trim')
        box(p.x,p.y,.041,.075,.084,.023,'steel')
for t in (0,.32,.66,.97):
    tube(beltpoint(t,-.166,-.018),beltpoint(t,.166,-.018),.040,'steel',10)
box(1.081,-.014,.469,.428,.035,.295,'trim')
box(1.081,-.039,.493,.371,.024,.220,'recess')
box(1.081,-.090,.706,.444,.138,.035,'light')
group='Conveyor'
origins[group]=start.copy()
a=[beltpoint(0,-.132,-.028),beltpoint(0,.132,-.028),beltpoint(1,.132,-.028),beltpoint(1,-.132,-.028)]
b=[p+up*.042 for p in a]; shell(a,b,'rubber','belt')
for i in range(1,13):
    t=i/13
    for s in (-1,1): beam(beltpoint(t,0,.019),beltpoint(t-.023,s*.113,.019),.006,'rubber')
group='Base'

# Earth-filled perimeter cells leave two independent front approaches open.
for i in range(8): basket(-1.845,-1.503+i*.426,.258,.415,.285 if i<3 else .355)
for i in range(8): basket(-1.607+i*.453,1.842,.446,.256,.361 if i<5 else .301)
for i in range(3): basket(1.845,.445+i*.442,.257,.432,.317)
basket(-1.625,-1.805,.68,.256,.247)

# Servicing equipment in the rear court, plus transit cases next to the apron.
pad(.354,1.515,.035,.704,.330,.052,.024,'concrete')
pad(.354,1.515,.088,.644,.283,.241,.029,'olive')
box(.354,1.515,.329,.661,.295,.029,'crate')
box(.39,1.363,.132,.354,.019,.154,'vent')
for i in range(8): box(.229+i*.043,1.350,.143,.012,.018,.132,'mast')
cyl(.557,1.53,.356,.027,.096,'dark',8)
for xx in (-.760,-.326): box(xx,1.515,.046,.094,.274,.076,'frame')
tube((-.891,1.52,.219),(-.19,1.52,.219),.132,'olive',16)
for xx in (-.759,-.329):
    tube((xx,1.52,.219),(xx+.028,1.52,.219),.137,'metal',16)
cyl(-.518,1.51,.348,.044,.029,'steel',9)
crate(.278,-1.732,.055,.262,.224,.151,-.048)
crate(.319,-1.493,.056,.232,.203,.152,.052)
crate(.304,-1.508,.219,.190,.163,.118,-.058)
crate(-1.603,-1.507,.055,.224,.221,.179,.10)
# Low electrical trunking and a wall-mounted junction cabinet.
box(.333,-.713,.224,.031,.35,.281,'frame')
box(.356,-.713,.234,.016,.317,.253,'olive')
for zz in (.156,.182):
    beam((.341,-1.075,zz),(.341,-.284,zz),.010,'metal',6)
for yy in (-1.014,-.49,-.299):
    box(.342,yy,.140,.026,.029,.064,'frame')

# Forward area light, two separately hooded LED flood heads.
lx,ly=.489,-.486
pad(lx,ly,.038,.132,.132,.055,.021,'concrete')
cyl(lx,ly,.091,.028,.16,'frame',8)
cyl(lx,ly,.243,.019,1.083,'mast',8,.013)
box(lx,ly,1.30,.250,.036,.034,'steel')
for off in (-.09,.09):
    box(lx+off,ly,1.309,.111,.083,.074,'dark')
    box(lx+off,ly-.044,1.319,.091,.007,.047,'lamp')
    box(lx+off,ly-.019,1.383,.121,.12,.011,'mast')

# Instrument masts, with tie-downs seated inside the footprint.
group='Masts'
mx,my=-1.575,1.393
pad(mx,my,.034,.276,.265,.090,.023,'concrete')
truss(mx,my,.122,2.32,.125,.044,10)
cyl(mx,my,2.414,.034,.225,'steel',8,.019)
cyl(mx,my,2.632,.015,.290,'mast',7,.006)
for zz in (2.49,2.57):
    beam((mx-.087,my,zz),(mx+.087,my,zz),.008,'metal',6)
# A compact directional panel and a microwave link on opposite sides.
box(mx-.105,my-.015,1.745,.061,.106,.325,'light')
beam((mx,my,2.035),(mx+.115,my-.015,2.035),.017,'steel',6)
dish((mx+.115,my-.015,2.042),(.86,-.47,.16),.122,'trim',12)
for x,y,z in ((-1.945,.287,.335),(-.635,1.877,.39),(-1.894,1.811,.363)):
    beam((mx,my,2.237),(x,y,z),.0045,'wire')
    tube((x,y,z-.018),(x,y,z+.014),.022,'steel',6)
mx,my=1.505,1.447
pad(mx,my,.034,.166,.174,.07,.014,'concrete')
cyl(mx,my,.103,.043,1.01,'frame',10,.032)
cyl(mx,my,1.11,.031,.834,'mast',9,.025)
cyl(mx,my,1.94,.024,.487,'metal',8,.016)
cyl(mx,my,2.424,.011,.313,'mast',7,.005)
for zz,r in ((.73,.046),(1.115,.042),(1.943,.033),(2.399,.026)):
    cyl(mx,my,zz,r,.027,'dark',8)
beam((mx-.236,my,2.211),(mx+.202,my,2.211),.012,'mast',6)
for off,h in ((-.214,.131),(-.094,.103),(.036,.087),(.164,.065)):
    beam((mx+off,my-h,2.211),(mx+off,my+h,2.211),.008,'metal',5)
box(mx+.054,my,1.694,.061,.094,.284,'light')
for x,y,z in ((1.858,.576,.36),(.691,1.865,.34),(1.901,1.849,.34)):
    beam((mx,my,2.038),(x,y,z),.0048,'wire')
    cyl(x,y,z-.013,.020,.026,'steel',6)

# Alternate construction state. Scaffold bays share their posts at the corners.
group='Scaffold'
pad(0,0,0,4,4,.031,.063,'earth','slab')
def scaffold(x0,x1,y0,y1,level,nx,ny):
    xs=np.linspace(x0,x1,nx+1); ys=np.linspace(y0,y1,ny+1)
    edges=[[(x,y0) for x in xs],[(x1,y) for y in ys],[(x,y1) for x in xs[::-1]],[(x0,y) for y in ys[::-1]]]
    for x,y in set(p for e in edges for p in e):
        box(x,y,.031,.081,.076,.024,'frame')
        beam((x,y,.054),(x,y,level+.175),.015,'metal',5)
        tube((x,y,level-.015),(x,y,level+.015),.022,'steel',4,caps=False)
    for ed in edges:
        for z in (level*.5,level,level+.135):
            beam((*ed[0],z),(*ed[-1],z),.012,'metal',4)
        for i,(a,b) in enumerate(zip(ed,ed[1:])):
            lo,hi=(.068,level) if i%2==0 else (level,.068)
            beam((*a,lo),(*b,hi),.010,'mast',5)
    for x in np.linspace(x0,x1,4):
        beam((x,y0,level),(x,y1,level),.014,'steel')
    for i in range(3):
        box((x0+x1)/2,y0+.073+i*.083,level+.013,x1-x0+.075,.075,.027,'wood')
    for i in range(2):
        box(x1-.079-i*.080,(y0+y1)/2,level+.046,.074,y1-y0+.04,.027,'wood')
scaffold(-1.51,.437,-1.28,.091,.876,3,2)
scaffold(-1.38,.53,.331,1.328,1.345,3,1)
scaffold(.816,1.644,-.083,1.058,.668,1,2)
sheet((-1.426,-1.17),(-1.426,-.148),.041,.587,'rib',.105)
sheet((-.996,1.206),(.39,1.206),.059,.826,'rib',.119)
sheet((.930,.572),(1.531,.572),.048,.389,'rib',.108)
ladder(-.399,-1.355,.052,.986)
for i in range(3):
    box(-.998,-1.617,.032+i*.026,.815,.152,.024,'wood',-.117)
for i in range(4):
    tube((.303,-1.644+i*.045,.058),(1.282,-1.502+i*.045,.058),.018,'mast',6)
crate(1.317,-.684,.031,.324,.248,.191,-.07)

# Destroyed state: fractured folded skins, roof sandwiches, broken ceramic
# triangles, and a continuous toppled section of the communications mast.
group='Rubble'
pad(0,0,0,4,4,.030,.063,'earth','slab')
debris_start=len(faces[group])
def mound(x,y,w,d,h,skin,n):
    a0=rng.uniform(0,TAU)
    outer=[]; middle=[]
    for i in range(n):
        a=TAU*i/n+a0
        outer.append((x+w*math.cos(a)*rng.uniform(.78,1),y+d*math.sin(a)*rng.uniform(.77,1),.031))
        middle.append((x+w*.53*math.cos(a),y+d*.53*math.sin(a),h*rng.uniform(.59,.87)))
    for i in range(n):
        j=(i+1)%n
        face((outer[i],outer[j],middle[i]),skin)
        face((middle[i],outer[j],middle[j]),skin)
        face((middle[i],middle[j],(x+.07,y-.04,h)),skin)
for p in ((-.43,.067,1.28,1.14,.285),(.85,.79,.79,.65,.191),(.93,-.94,.64,.46,.13)):
    mound(*p,'wrecksoil',11)
def folded_panel(x,y,z,w,d,angle,lift,skin):
    u=V((math.cos(angle),math.sin(angle),0)); v=V((-u.y,u.x,0)); p=V((x,y,z))
    seg=max(3,round(w/.117)); prev=None
    for j in range(seg*3+1):
        s=j/(seg*3)
        corr=(0,.016,.017)[j%3]
        uoff=w*(s-.5)
        bow=lift*max(0,1-abs((s-.28)/.75))
        line=[]
        for k,t in enumerate((-.5,.00,.5)):
            cut=rng.uniform(-.038,.02) if k in (0,2) else 0
            twist=.13*math.sin(s*5+.37)*t
            buckle=.056*math.sin(9*s+1.1*t)+.035*abs(t)*math.cos(s*18)
            line.append(p+u*(uoff+.037*math.sin(t*4+s*4))+v*(d*t+cut)+
                        V((0,0,corr+bow+twist+buckle+(.045 if k==1 else 0))))
        if prev:
            for k in range(2): face((prev[k],line[k],line[k+1],prev[k+1]),skin)
        prev=line
for item in [(-.64,-.68,.164,1.06,.47,-.24,.158,'rib'),(-1.04,.38,.144,.923,.42,.83,.191,'light'),
             (.12,.66,.212,1.102,.46,-.39,.244,'rib'),(.524,-.14,.122,.758,.32,1.47,.224,'frame'),
             (1.12,.76,.160,.688,.34,.34,.145,'team'),(-.81,.02,.265,.82,.33,.47,.211,'roof'),
             (.59,-.96,.109,.562,.32,-.34,.164,'rib'),(-1.26,-.19,.121,.58,.261,.35,.145,'trim')]:
    folded_panel(*item[:-1],'wrecksheet' if item[-1]=='rib' else item[-1])
# A crushed doorway and torn roof laminates bridge the main pile.
for x,z in ((-.82,.194),(.10,.26)):
    beam((x,-.93,.038),(x+.065,-.587,z),.038,'frame')
beam((-.755,-.587,.194),(.165,-.587,.26),.041,'trim')
for i in range(48):
    a=rng.uniform(0,TAU); r=rng.uniform(.11,1.12)
    x=-.17+r*math.cos(a); y=.02+r*.86*math.sin(a)
    h=.070+.15*max(0,1-r); w=rng.uniform(.056,.192)
    direction=rng.uniform(0,TAU)
    u=V((math.cos(direction)*w,math.sin(direction)*w,rng.uniform(-.020,.063)))
    v=V((-u.y*.63,u.x*.63,rng.uniform(-.031,.049))); p=V((x,y,h))
    face((p-u-v,p+u-v*.6,p+u*.57+v+V((0,0,.032)),p-u*.82+v),rng.choice(('trim','wrecksheet','steel','dark','frame')))
for i in range(27):
    a=rng.uniform(0,TAU); r=rng.uniform(.18,1.60)
    x,y=r*math.cos(a),r*.83*math.sin(a)
    z=.041+max(0,.22*(1-r))
    beam((x,y,z),(x+rng.uniform(-.39,.37),y+rng.uniform(-.32,.32),z+rng.uniform(.032,.19)),
         rng.uniform(.018,.040),rng.choice(('frame','steel','metal')))
for i in range(14):
    x,y=rng.uniform(-.68,.60),rng.uniform(.34,1.04); z=rng.uniform(.206,.346)
    a=rng.uniform(0,TAU); size=rng.uniform(.108,.232)
    pts=[(x+size*math.cos(a+j*TAU/3),y+size*math.sin(a+j*TAU/3),z+rng.uniform(-.044,.073)) for j in range(3)]
    shell([(px,py,pz-.016) for px,py,pz in pts],pts,'trim','radome')
truss(-1.593,-1.227,.137,2.234,.109,.037,8,'mast',True)
for i in range(77):
    x,y=rng.uniform(-1.78,1.78),rng.uniform(-1.71,1.73)
    stone(x,y,.032+max(0,.108*(1-math.hypot(x,y))),rng.uniform(.019,.099),rng.choice(('rock','earth','concrete')))

# Settle low curled edges against the construction pad at ground level.
for points,skin in faces['Rubble'][debris_start:]:
    for point in points:
        point.z=max(point.z,.030)

# Each face has a private, padded island. Packing all eight objects together
# preserves a single set of UVs even when state meshes occupy the same area.
class Island:
    def __init__(self,points,skin,part):
        self.points,self.skin,self.part=points,skin,part
        normal=V()
        for a,b in zip(points,points[1:]+points[:1]):
            normal+=(a-points[0]).cross(b-points[0])
        n=normal.normalized()
        if abs(n.z)<.72: u=V((0,0,1)).cross(n).normalized()
        else: u=(V((1,0,0))-n*n.x).normalized()
        v=n.cross(u).normalized()
        xy=np.asarray([((p-points[0]).dot(u),(p-points[0]).dot(v)) for p in points])
        if np.ptp(xy[:,1])>np.ptp(xy[:,0]):
            u,v=v,-u
            xy=np.stack((xy[:,1],-xy[:,0]),axis=-1)
        low=xy.min(axis=0)
        self.xy=xy-low
        self.dims=np.maximum(self.xy.max(axis=0),1e-7)
        self.p=np.asarray(points[0]+u*low[0]+v*low[1],dtype=np.float32)
        self.u=np.asarray(u,dtype=np.float32); self.v=np.asarray(v,dtype=np.float32)
        self.normal_z=n.z
        self.weight=.68 if part in ('Scaffold','Rubble') else 1.0
        if skin in ('fabric','earth'): self.weight*=1.48
        if skin in ('camo','cassette','team_lid'): self.weight*=2.0
        if skin=='slab': self.weight*=.85
        if n.z<-.75: self.weight*=.31

N=2048
GUTTER=2
islands=[Island(pts,s,g) for g in PARTS for pts,s in faces[g]]
skin_ids={s:i for i,s in enumerate(recipes)}
def pack(density):
    for a in islands:
        a.iw,a.ih=np.maximum(2,np.ceil(a.dims*a.weight*density).astype(int))
    order=sorted(islands,key=lambda a:(-a.ih,-a.iw))
    x=y=row=0
    for a in order:
        w,h=a.iw+2*GUTTER,a.ih+2*GUTTER
        if w>N: return False
        if x+w>N:
            y+=row; x=row=0
        if y+h>N: return False
        a.x=x+GUTTER; a.y=y+GUTTER
        x+=w; row=max(row,h)
    return True
low,high=12,280
for _ in range(12):
    mid=(low+high)/2
    if pack(mid): low=mid
    else: high=mid
assert pack(low)
print(f'Atlas density {low:.1f} texels/tile; {len(islands)} padded islands',flush=True)
objects={}
root=bpy.data.objects.new('HQ',None); scene.collection.objects.link(root)
mats={name:bpy.data.materials.new(name) for name in MATERIALS}
for name,mat in mats.items(): mat.use_nodes=True
for g in PARTS:
    verts=[]; index={}; polygons=[]; uv=[]; mi=[]
    for a in (q for q in islands if q.part==g):
        indices=[]
        for p in a.points:
            key=tuple(round(c,7) for c in p)
            if key not in index: index[key]=len(verts); verts.append(p-origins[g])
            indices.append(index[key])
        polygons.append(indices)
        # Half-texel centres and mirrored image-row convention for PNG writing.
        uv.extend((a.xy/a.dims*(a.iw-1,a.ih-1)+(a.x+.5,a.y+.5))/N)
        mi.append(MATERIALS.index(recipes[a.skin][0]))
    mesh=bpy.data.meshes.new(g+' mesh'); mesh.from_pydata(verts,[],polygons); mesh.update()
    obj=bpy.data.objects.new(g,mesh); scene.collection.objects.link(obj); obj.parent=root
    obj.location=origins[g]; objects[g]=obj
    for m in mats.values(): mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index',mi)
    uvmap=mesh.uv_layers.new(name='HQ Atlas')
    uvmap.uv.foreach_set('vector',np.asarray(uv,dtype=np.float32).ravel())
    mesh.update()
print('Mesh triangle totals', {g:sum(len(p.vertices)-2 for p in o.data.polygons) for g,o in objects.items()},flush=True)

# Bake continuous 3D field noise in physical coordinates. Independent layers
# control dust, stains, grain, mesh wires, track impressions, and coating loss.
def lattice(i,j,k):
    with np.errstate(over='ignore'):
        h=i.astype(np.uint32)*np.uint32(1597334677)^j.astype(np.uint32)*np.uint32(3812015801)^k.astype(np.uint32)*np.uint32(2798796415)
        h=(h^(h>>16))*np.uint32(2246822519)
        return ((h^(h>>13))&65535).astype(np.float32)/65535

def noise(x,y,z,f):
    xx=x*f+5.3; yy=y*f-7.6; zz=z*f+2.9
    i=np.floor(xx).astype(np.int32); j=np.floor(yy).astype(np.int32); k=np.floor(zz).astype(np.int32)
    u=xx-i; v=yy-j; t=zz-k
    u=u*u*(3-2*u); v=v*v*(3-2*v); t=t*t*(3-2*t)
    val=np.zeros_like(x)
    for dz in (0,1):
        for dy in (0,1):
            for dx in (0,1):
                val+=lattice(i+dx,j+dy,k+dz)*(u if dx else 1-u)*(v if dy else 1-v)*(t if dz else 1-t)
    return val-.5

def rectdist(x,y,cx,cy,w,d):
    return np.hypot(np.maximum(abs(x-cx)-w/2,0),np.maximum(abs(y-cy)-d/2,0))

def png(path,arr):
    import zlib
    arr=np.ascontiguousarray(arr[::-1])
    h,w=arr.shape[:2]
    def chunk(name,data):
        return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data)&0xffffffff)
    data=b''.join(b'\0'+row.tobytes() for row in arr)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))
                     +chunk(b'IDAT',zlib.compress(data,4))+chunk(b'IEND',b''))

def bake(folder):
    pos=np.zeros((N,N,3),np.float32); sid=np.zeros((N,N),np.uint8)
    normalz=np.zeros((N,N),np.float32); edge=np.zeros_like(normalz)
    variations=np.zeros_like(normalz); stamping=np.zeros_like(normalz)
    for a in islands:
        xx=np.clip(np.arange(-GUTTER,a.iw+GUTTER)/(a.iw-1),0,1)*a.dims[0]
        yy=np.clip(np.arange(-GUTTER,a.ih+GUTTER)/(a.ih-1),0,1)*a.dims[1]
        xx,yy=np.meshgrid(xx,yy)
        s=np.s_[a.y-GUTTER:a.y+a.ih+GUTTER,a.x-GUTTER:a.x+a.iw+GUTTER]
        pos[s]=a.p+xx[:,:,None]*a.u+yy[:,:,None]*a.v
        sid[s]=skin_ids[a.skin]; normalz[s]=a.normal_z
        variations[s]=rng.uniform(-1,1)
        edge[s]=np.minimum(np.minimum(xx,a.dims[0]-xx),np.minimum(yy,a.dims[1]-yy))
        if a.skin in ('team_lid','cassette') and a.normal_z>.94:
            dx=np.minimum(xx,a.dims[0]-xx); dy=np.minimum(yy,a.dims[1]-yy)
            lip=np.minimum(np.minimum(dx,dy),(dx+dy-.039)*.707)
            stamping[s]=-27*np.exp(-((lip-.029)/.0065)**2)+9*np.exp(-((lip-.040)/.007)**2)
            bolt=np.hypot(dx-.019,dy-.042)
            stamping[s]-=27*np.exp(-(bolt/.0085)**2)
    color=np.zeros((N,N,3),np.uint8); rm=np.zeros_like(color); height=np.zeros((N,N),np.float32)
    palette=np.array([rgb for _,rgb in recipes.values()],np.float32)
    for row in range(0,N,96):
        s=np.s_[row:min(row+96,N),:]
        x,y,z=pos[s].transpose(2,0,1); ids=sid[s]; nz=normalz[s]; ed=edge[s]
        def mask(*skins): return np.isin(ids,[skin_ids[v] for v in skins])
        macro=noise(x,y,z,2.8); mid=noise(x,y,z,15); fine=noise(x,y,z,65)
        grain=noise(x,y,z,188)
        rand=lattice(np.floor(x*421).astype(np.int32),np.floor(y*419).astype(np.int32),np.floor(z*423).astype(np.int32))-.5
        col=palette[ids].copy()
        soil=mask('earth','slab','apron','concrete','rock','wrecksoil')
        base=macro*14+mid*10+fine*8+grain*6+rand*3
        base+=soil*(macro*13+mid*14+fine*14+rand*14)
        col+=(base+stamping[s])[:,:,None]
        col+=variations[s][:,:,None]*np.where(mask('radome'),4.5,2.9)[:,:,None]
        # Wind-driven wash gathers at the foot of each stacked module.
        foot=np.maximum(0,z-.048)
        foot=np.where((z>.785)&(y>.34)&(y<1.35)&(x<.37),np.maximum(z-.785,0),foot)
        vertical=np.clip(1-abs(nz),0,1)
        stain=(.64+noise(x*1.5,y*1.5,z*.12,29))*np.exp(-foot*6.8)*vertical
        paint=mask('paint','light','roof','frame','rib','trim','team','team_lid','cassette','olive','crate','wrecksheet')
        col-=((stain*37+np.maximum(0,-mid-.15)*13)*paint)[:,:,None]*np.array([.95,1.,1.12])
        # Localized runs below the two wall-mounted condenser cabinets.
        run=(x>1.65)&(x<1.73)&(z<.44)&((abs(y-.294)<.136)|(abs(y-.703)<.136))
        col-=((.65+noise(x,y*2,z*.1,23))*np.exp(-abs(z-.41)*5)*run*19)[:,:,None]
        edgewear=np.clip(1-ed/.012,0,1)*np.clip((fine+grain*.77-.105)*3.3,0,1)*paint
        col+=edgewear[:,:,None]*np.array([23,23,23])
        # Dry small chips show a darker phosphate primer.
        chip=(ed<.0065)&((mid+fine*1.3+rand*.46)>.36)&paint
        col[chip]=col[chip]*.72+np.array([4,5,2])
        # Bare fine gravel, dark compressed turnout at the threshold.
        approach=mask('apron','ramp')
        track=np.exp(-((abs(x+.64)-.444)/.139)**4)*np.clip((-y-.31)*1.40,0,1)*(x<.31)
        tread=(np.cos((y+np.abs(x+.64)*.32)*112)>.55)
        col-=((track*(13+10*tread)+np.maximum(0,mid)*8)*approach)[:,:,None]
        ground=mask('slab','apron')
        contact=np.zeros_like(x)+2
        for cx,cy,w,d in ((-.64,-.54,1.89,1.48),(-.48,.826,2.38,1.00),(1.243,.604,.88,1.20),(1.1,-1.31,1.03,.60)):
            contact=np.minimum(contact,rectdist(x,y,cx,cy,w,d))
        col-=((np.exp(-contact*12)*19+np.exp(-contact*4)*6)*ground)[:,:,None]
        # Gabion textile, orthogonal galvanized mesh, dark contact line and fine glint.
        cloth=mask('fabric')
        hs=(x+y)/.066; vs=z/.061
        wireh=abs((hs+.5)%1-.5); wirev=abs((vs+.5)%1-.5)
        grid=np.minimum(wireh,wirev)
        col[cloth]-=np.clip(1-grid[cloth]/.12,0,1)[:,None]*45
        col[cloth]+=np.clip(1-np.minimum(abs(wireh[cloth]-.05),abs(wirev[cloth]-.05))/.036,0,1)[:,None]*15
        # Multiscale scrim blotches, including fine woven shadows in the cut cloth.
        cam=mask('camo'); pattern=noise(x*1.1,y*.80,z,12)+mid*.27
        col[cam]+=np.where(pattern[cam]>.065,14,np.where(pattern[cam]<-.095,-24,-2))[:,None]
        weave=np.minimum(abs(((x+y*.20)*56+.5)%1-.5),abs(((y-x*.14)*57+.5)%1-.5))
        col[cam]-=np.clip(1-weave[cam]/.12,0,1)[:,None]*20
        agg=mask('earth','wrecksoil')
        col[agg]+=(rand[agg]*22+fine[agg]*24+grain[agg]*16)[:,None]
        wreck=mask('wrecksheet','wrecksoil')
        col[wreck]-=np.maximum(0,.34+macro[wreck]+mid[wreck]*.72)[:,None]*27
        fleck=noise(x,y,z,49)
        col[cam]+=np.where(fleck[cam]>.14,9,-3)[:,None]
        col[mask('wood')]+=noise(x*.25,y*3,z,41)[mask('wood')][:,None]*19
        col[mask('glass')]+=((z[mask('glass')]% .145)/.145*13-6)[:,None]
        # Dusty frosted laminates have broad, quiet variations.
        dome=mask('radome')
        col[dome]+=np.maximum(0,nz[dome])[:,None]*6
        neutral=mask('team','team_lid')
        col[neutral]*=255/154
        color[s]=np.clip(col,0,255).astype(np.uint8)
        rough=.83+mid*.08+fine*.052
        rough-=mask('metal','mast','wire','steel')*.14+mask('glass')*.44+mask('lamp')*.22
        rm[s][...,0]=255
        rm[s][...,1]=np.clip(rough*255,0,255).astype(np.uint8)
        rm[s][...,2]=np.where(mask('metal','mast','wire','steel'),103,np.where(mask('glass','lamp'),29,3))
        height[s]=fine*.07+grain*.065+soil*(fine*.16+grain*.15+rand*.10)+cloth*np.clip(1-grid/.10,0,1)*.30+chip*.09
    def half(a):
        shp=(N//2,2,N//2,2)+a.shape[2:]
        return a.reshape(shp).mean(axis=(1,3))
    height=half(height)
    gy,gx=np.gradient(height)
    normal=np.stack((-gx,-gy,np.full_like(gx,.69)),axis=-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    for name,data in (('HQ base colour',color),('HQ roughness metallic',half(rm).astype(np.uint8)),
                      ('HQ surface normal',np.clip((normal*.5+.5)*255,0,255).astype(np.uint8))):
        png(folder/(name+'.png'),data)
    print('UV colour, packed roughness and tangent normal baked.',flush=True)

def create_materials(folder):
    imgs=[]
    for name in ('HQ base colour','HQ roughness metallic','HQ surface normal'):
        img=bpy.data.images.load(str(folder/(name+'.png')))
        img.name=name
        if imgs: img.colorspace_settings.name='Non-Color'
        img.pack(); imgs.append(img)
    for name,m in mats.items():
        nt=m.node_tree; bs=nt.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=(.323,.323,.323,1) if name=='TeamColor' else (.5,.5,.5,1)
        m.diffuse_color=bs.inputs['Base Color'].default_value
        textures=[]
        for i,img in enumerate(imgs):
            node=nt.nodes.new('ShaderNodeTexImage'); node.image=img
            node.location=(-640,280-i*290); textures.append(node)
        albedo=textures[0].outputs['Color']
        if name=='TeamColor':
            tint=nt.nodes.new('ShaderNodeMixRGB'); tint.blend_type='MULTIPLY'
            tint.inputs[0].default_value=1.0; tint.inputs[2].default_value=(.323143,.323143,.323143,1)
            nt.links.new(albedo,tint.inputs[1]); albedo=tint.outputs[0]
        nt.links.new(albedo,bs.inputs['Base Color'])
        split=nt.nodes.new('ShaderNodeSeparateColor'); split.location=(-345,0)
        nt.links.new(textures[1].outputs['Color'],split.inputs['Color'])
        nt.links.new(split.outputs['Green'],bs.inputs['Roughness'])
        nt.links.new(split.outputs['Blue'],bs.inputs['Metallic'])
        nm=nt.nodes.new('ShaderNodeNormalMap'); nm.location=(-312,-250)
        nt.links.new(textures[2].outputs['Color'],nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'],bs.inputs['Normal'])
        bs.location=(0,120)

def export(folder):
    bpy.ops.object.select_all(action='DESELECT'); root.select_set(True)
    for part,obj in objects.items():
        obj.select_set(True)
        if part in ('Scaffold','Rubble'): obj['state']=part.lower()
    bpy.context.view_layer.objects.active=root
    bpy.ops.export_scene.gltf(filepath=str(DEST),export_format='GLB',use_selection=True,
        export_yup=True,export_apply=True,export_animations=False,export_cameras=False,
        export_lights=False,export_texcoords=True,export_normals=True,export_tangents=False,
        export_image_format='JPEG',export_jpeg_quality=90,export_image_quality=90,
        export_materials='EXPORT',export_extras=True)

    # Canonicalize the standard glTF PBR factor explicitly. Blender 5.3's
    # exporter recognizes the multiply graph's image but elides its constant.
    # Keep the lossless tangent-normal pixels and share the three samplers.
    raw=DEST.read_bytes()
    jsz=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+jsz]); original=raw[28+jsz:]
    normal_image=next(i for i in doc['images'] if i['name']=='HQ surface normal')
    normal_image['mimeType']='image/png'; normal_view=normal_image['bufferView']
    payload=bytearray()
    for i,view in enumerate(doc['bufferViews']):
        off=view.get('byteOffset',0); size=view['byteLength']
        data=(folder/'HQ surface normal.png').read_bytes() if i==normal_view else original[off:off+size]
        view['byteOffset']=len(payload); view['byteLength']=len(data)
        payload.extend(data); payload.extend(bytes(-len(payload)%4))
    unique=[]; tex_map={}
    for idx,tex in enumerate(doc['textures']):
        if tex not in unique: unique.append(tex)
        tex_map[idx]=unique.index(tex)
    doc['textures']=unique
    for mat in doc['materials']:
        pbr=mat['pbrMetallicRoughness']
        if mat['name']=='TeamColor':
            pbr['baseColorFactor']=[.323143,.323143,.323143,1]
        for info in (pbr['baseColorTexture'],pbr['metallicRoughnessTexture'],mat['normalTexture']):
            info['index']=tex_map[info['index']]
    doc['buffers'][0]['byteLength']=len(payload)
    header=json.dumps(doc,separators=(',',':')).encode()
    header+=b' '*(-len(header)%4)
    DEST.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(header)+len(payload))+
                     struct.pack('<I4s',len(header),b'JSON')+header+
                     struct.pack('<I4s',len(payload),b'BIN\x00')+payload)

# The stage is only added after the GLB export. It uses world-scale noise
# fields so the sand grains maintain their scale in both preview images.
def make_stage():
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.004))
    ground=bpy.context.object; ground.name='Photographic ground'
    sand=bpy.data.materials.new('Preview sand'); sand.use_nodes=True
    ground.data.materials.append(sand)
    nt=sand.node_tree; bs=nt.nodes.get('Principled BSDF')
    geom=nt.nodes.new('ShaderNodeNewGeometry')
    def tex(scale,detail,rough=.65):
        t=nt.nodes.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value=scale
        t.inputs['Detail'].default_value=detail; t.inputs['Roughness'].default_value=rough
        nt.links.new(geom.outputs['Position'],t.inputs['Vector']); return t.outputs['Fac']
    def ramp(signal,stops):
        r=nt.nodes.new('ShaderNodeValToRGB'); pal=r.color_ramp
        for i,(pos,rgb) in enumerate(stops):
            el=pal.elements[i] if i<2 else pal.elements.new(pos)
            el.position=pos; el.color=(*rgb,1)
        nt.links.new(signal,r.inputs[0]); return r.outputs[0]
    coarse=tex(.87,6); grain=tex(92,2,.74); grit=tex(23,3,.79)
    dunes=ramp(coarse,[(.26,(.144,.107,.068)),(.73,(.372,.288,.192))])
    fine=ramp(grain,[(.19,(.40,.37,.32)),(.78,(1,1,1))])
    mix=nt.nodes.new('ShaderNodeMixRGB'); mix.blend_type='MULTIPLY'; mix.inputs[0].default_value=.65
    nt.links.new(dunes,mix.inputs[1]); nt.links.new(fine,mix.inputs[2])
    pebble=nt.nodes.new('ShaderNodeTexVoronoi'); pebble.voronoi_dimensions='2D'
    pebble.inputs['Scale'].default_value=28; nt.links.new(geom.outputs['Position'],pebble.inputs['Vector'])
    flecks=ramp(pebble.outputs['Distance'],[(.083,(.29,.26,.22)),(.23,(1,1,1))])
    gravel=nt.nodes.new('ShaderNodeMixRGB'); gravel.blend_type='MULTIPLY'; gravel.inputs[0].default_value=.29
    gravel_patches=ramp(tex(1.64,3),[(.33,(.02,.02,.02)),(.72,(.40,.40,.40))])
    nt.links.new(gravel_patches,gravel.inputs[0])
    nt.links.new(mix.outputs[0],gravel.inputs[1]); nt.links.new(flecks,gravel.inputs[2])
    nt.links.new(gravel.outputs[0],bs.inputs['Base Color']); bs.inputs['Roughness'].default_value=.94
    for noise_node,strength,dist in ((grit,.22,.017),(grain,.27,.007)):
        bump=nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=strength
        bump.inputs['Distance'].default_value=dist; nt.links.new(noise_node,bump.inputs['Height'])
        if bs.inputs['Normal'].is_linked: nt.links.new(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
        nt.links.new(bump.outputs[0],bs.inputs['Normal'])
    world=bpy.data.worlds.new('Arid sky'); scene.world=world; world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.71,.79,.96,1); bg.inputs[1].default_value=.54
    light=bpy.data.lights.new('Late-noon sun','SUN'); light.energy=3.45
    light.color=(1.0,.919,.803); light.angle=math.radians(1.8)
    ob=bpy.data.objects.new('Sun',light); scene.collection.objects.link(ob)
    ob.location=(-4.1,-3.45,8.33); ob.rotation_euler=(-ob.location).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.cameras.new('Camera'); camera=bpy.data.objects.new('Camera',cam)
    cam.type='ORTHO'; scene.collection.objects.link(camera); scene.camera=camera
    az=math.radians(27); el=math.radians(50)
    view=V((math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)))
    camera.rotation_euler=(-view).to_track_quat('-Z','Y').to_euler()
    scene.render.engine='CYCLES'; scene.cycles.samples=24; scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4; scene.cycles.diffuse_bounces=2; scene.cycles.glossy_bounces=2
    scene.render.resolution_percentage=100; scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'; scene.render.image_settings.color_depth='8'
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    return camera,view

def photos(folder):
    camera,view=make_stage()
    def frame(parts,w,h,margin=.11):
        scene.render.resolution_x=w; scene.render.resolution_y=h
        rot=camera.rotation_euler.to_quaternion()
        right=rot@V((1,0,0)); up=rot@V((0,1,0))
        coords=np.array([(p.dot(right),p.dot(up)) for a in islands if a.part in parts for p in a.points])
        lo=coords.min(axis=0); hi=coords.max(axis=0); mid=(lo+hi)/2
        camera.location=right*mid[0]+up*mid[1]+view*14
        camera.data.ortho_scale=max((hi[0]-lo[0]),(hi[1]-lo[1])*w/h)*(1+margin)
    for g,o in objects.items(): o.hide_render=g in ('Scaffold','Rubble')
    frame(PARTS[:6],1160,1000,.155)
    scene.render.filepath=str(ROOT/'preview.png')
    bpy.ops.render.render(write_still=True)
    frame(('Scaffold','Rubble'),760,676,.17)
    for part in ('Scaffold','Rubble'):
        for g,o in objects.items(): o.hide_render=g!=part
        scene.render.filepath=str(folder/(part+'.png')); bpy.ops.render.render(write_still=True)
    # Reuse the exact camera for both states, joining the colour-managed RGB
    # rows losslessly so a second display transform is never applied.
    import zlib
    def read_rgb(path):
        b=path.read_bytes(); i=8; blocks=[]
        while i<len(b):
            n=struct.unpack('>I',b[i:i+4])[0]; k=b[i+4:i+8]; v=b[i+8:i+8+n]; i+=n+12
            if k==b'IHDR':
                w,h,depth,typ,_,_,inter=struct.unpack('>IIBBBBB',v)
                assert (depth,typ,inter)==(8,2,0)
            if k==b'IDAT': blocks.append(v)
        raw=np.frombuffer(zlib.decompress(b''.join(blocks)),np.uint8).reshape(h,1+w*3)
        out=np.zeros((h,w*3),np.uint8)
        for y,line in enumerate(raw):
            method=int(line[0]); a=line[1:].copy()
            prev=out[y-1] if y else np.zeros_like(a)
            if method==1:
                a=np.cumsum(a.reshape(w,3),axis=0,dtype=np.uint32).astype(np.uint8).ravel()
            elif method==2: a+=prev
            elif method>=3:
                for j in range(len(a)):
                    l=int(a[j-3]) if j>=3 else 0; u=int(prev[j]); ul=int(prev[j-3]) if j>=3 else 0
                    if method==3: predict=(l+u)//2
                    else:
                        p=l+u-ul
                        dist=(abs(p-l),abs(p-u),abs(p-ul)); predict=(l,u,ul)[dist.index(min(dist))]
                    a[j]=(int(a[j])+predict)&255
            out[y]=a
        return out.reshape(h,w,3)[::-1]
    both=np.concatenate([read_rgb(folder/(g+'.png')) for g in ('Scaffold','Rubble')],axis=1)
    png(ROOT/'preview-states.png',both)

def main():
    with tempfile.TemporaryDirectory(prefix='.hq-bake-',dir=ROOT) as tmp:
        folder=Path(tmp); bake(folder); create_materials(folder)
        export(folder); photos(folder)
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(Path(__file__).resolve()),'--','--audit'],cwd=ROOT,check=True)

if __name__=='__main__':
    main()
