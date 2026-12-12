"""China Drone Bomber. Run with Blender 5.3.1 in background mode.
All coordinates in the drawing functions are thousandths of a tile. The
nose is station 0 and stations increase aft. No external input assets.
"""
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from math import (sin, cos, pi, radians, sqrt, floor, ceil, exp, hypot,
                  copysign, atan2, tau)
from pathlib import Path
from collections import defaultdict
from array import array
import json, struct, time, random, sys, os

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
GLB = HERE / 'drone-bomber.glb'
NOTES = HERE / 'NOTES.md'
PIVOT=540
BOOM=340
JET_Z=351
JET_END=812
GEAR_ORIGIN=(0,695,156)
START = time.time()
def log(*args):
    print('[%5.1fs]' % (time.time()-START), *args, flush=True)

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def point(v):
    return (v[0]*.001, (v[1]-PIVOT)*.001, v[2]*.001)

def clamp(t):
    return min(1., max(0., t))

def ease(t):
    t = clamp(t)
    return t*t*(3.-2.*t)

def mix(a,b,u):
    return a+(b-a)*u

def power(x,n):
    return copysign(abs(x)**n,x)

def link(name, data=None, parent=None, loc=(0,0,0)):
    o = bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(o)
    o.parent = parent
    o.location = loc
    return o

# The fifth surface is the small chin lens. All five sample the same atlas.
PAINT, TEAM, DARK, METAL, GLASS = range(5)
spec = [('Paint',.79,.045), ('TeamColor',.77,.04), ('Dark',.72,.18),
        ('Metal',.52,.72), ('Glass',.17,.32)]
V, F, info = [], [], []
def vertex(v):
    V.append(point(v))
    return len(V)-1

def face(verts, mat, tag, smooth=False, flip=False):
    F.append(tuple(reversed(verts)) if flip else tuple(verts))
    info.append((mat,tag,smooth))

def loft(sections,tag,mat=PAINT, *, reverse=False,smooth=True,caps=True,ends=None):
    """Connect a sequence of closed cross sections. Each strip can have its own finish."""
    rings = [[vertex(p) for p in row] for row in sections]
    n = len(rings[0])
    for k,(a,b) in enumerate(zip(rings,rings[1:])):
        for i in range(n):
            j = (i+1)%n
            m = mat(k,i) if callable(mat) else mat
            face((a[i],b[i],b[j],a[j]),m,tag,smooth,reverse)
    if caps:
        m1,m2 = ends if ends else (mat,mat)
        face(rings[0],m1,tag,False,reverse)
        face(rings[-1],m2,tag,False,not reverse)

def oval(x,y,z,rx,rz,n=12,p=1.0):
    return [(x+rx*power(cos(tau*i/n),p), y, z+rz*power(sin(tau*i/n),p)) for i in range(n)]

def vertical(x,y,z,rx,ry,n=12,p=1.0):
    return [(x+rx*power(cos(tau*i/n),p), y+ry*power(sin(tau*i/n),p), z) for i in range(n)]

def chamfer(x,y,z,w,l,c):
    return [(x+u,y+v,z) for u,v in [(-w+c,-l),(w-c,-l),(w,-l+c),(w,l-c),
                      (w-c,l),(-w+c,l),(-w,l-c),(-w,-l+c)]]

def prism(coords,offset,tag,mat=PAINT):
    d=Vector(offset)
    a,b,c=map(Vector,coords[:3])
    loft([coords,[tuple(Vector(t)+d) for t in coords]],tag,mat,
         reverse=(b-a).cross(c-a).dot(d)>0, smooth=False)

# The central shell has broad upper shoulders at the wing join, with a
# narrower, nearly flat keel. Station, half-width, fillet width, belt,
# height at the spine and height at the keel, in thousandths of a tile.
stations=[
 (  0,  9,  0,220,226,214), (  6, 36,  0,220,241,199),
 ( 22, 68,  0,218,264,178), ( 52, 97,  0,217,286,157),
 ( 94,120,  0,215,306,134), (151,136,  0,214,321,119),
 (211,146,  2,214,330,109), (276,154,  7,215,337,102),
 (329,159, 19,217,341,101), (372,163, 40,219,343,101),
 (402,166, 73,220,344,101), (417,167,112,220,344,101),
 (457,168,118,220,344,101), (532,168,119,219,343,101),
 (621,166,114,218,339,101), (696,162,102,216,332,101),
 (742,156, 81,215,326,102), (787,149, 45,214,316,107),
 (846,133, 17,214,301,122), (902,110,  6,216,281,146),
 (954, 80,  1,219,263,172), (997, 49,  0,222,247,202),
 (1022,25,  0,224,237,215), (1034,10,  0,225,231,221)]

def hull():
    sections=[]
    for y,w,flare,belt,crown,keel in stations:
        section=[]
        for i in range(24):
            a=i*tau/24
            c,s=cos(a),sin(a)
            q=ease((y-75)/191)*ease((947-y)/162)
            # A continuous shoulder line blends into the high wing.
            x=w*power(c,.93-.09*q)+flare*c*exp(-((s-.31)/.285)**2)
            z=(belt+(crown-belt)*power(s,.97) if s>0 else
               keel+(belt-keel)*(1.-abs(s)**(.96-.28*q))**(1.+q*.82))
            section.append((x,y,z))
        sections.append(section)
    loft(sections,'shell')
    # A pair of shallow, closed leaves flush with the plane of the keel.
    for s in (-1,1):
        loft([chamfer(s*39,520,z,w,l,c) for z,w,l,c in
              [(98.5,37.4,244,6),(100.5,38.4,246,6),(111,38.4,246,6)]],
              'bay',reverse=True,smooth=False)
    # Chin ball, collar and inset blue-green inspection glass.
    loft([vertical(0,61,z,rx,ry,12) for z,rx,ry in
          [(140,39,38),(154,51,48),(166,52,49),(193,47,45)]],
          'socket',lambda k,i: METAL if k==0 else PAINT,reverse=True,ends=(DARK,PAINT))
    def ball(t,r):
        # Local axis tilts towards the underside. The face is faceted.
        return [(r*cos(a),51+.9563*t-.2924*r*sin(a),136+.2924*t+.9563*r*sin(a))
                for a in (tau*j/12 for j in range(12))]
    loft([ball(*v) for v in [(-38,19),(-37,23),(-33,27),(-20,37),(-4,42),
                             (14,39),(29,29),(39,15)]],
         'eye',lambda k,i: METAL if k==1 else DARK,ends=(GLASS,DARK))
    # Wide and low fairing. The fine dark break at the base is a gasket.
    loft([[(x,v,z-c*(x/w)**2) for x,v,_ in vertical(0,y,z,w,l,24,.82)]
          for y,z,w,l,c in [
          (413,326,74,122,8),(413,342,72,119,9),(413,346,70,117,9),
          (414,354,66,111,6),(417,367,54,93,2),(420,372,39,68,1),(422,374,23,42,0)]],
          'link',lambda k,i: METAL if k==0 else DARK if k==1 else PAINT,
          reverse=True,ends=(DARK,PAINT))
    loft([vertical(0,y,z,w,l,10) for y,z,w,l in
          [(708,322,11,20),(708,334,10,19),(710,340,7,14),(711,344,4,7)]],
          'mast',METAL,reverse=True)
    loft([vertical(0,711,343,2.75,3.5,7),vertical(0,737,425,1,1.2,7)],
         'mast',DARK,reverse=True)
    # Low blade aerial on the rear deck.
    prism([(-3,807,306),(-3,826,347),(-3,837,347),(-3,837,298)],(6,0,0),'blade')
    # Recessed-looking paired grilles with raised slats, tangent to the spine.
    for s in (-1,1):
        for j in range(5):
            y=596+j*15
            h=336.8-(y-596)*.084
            row=[(s*(68+u),y+v,h-.265*u-.08*v) for u,v in
                 [(-18,-4),(17,-2),(17,5),(-18,4)]]
            prism(row,(s,0,-10),'gill',DARK)

# The two plain outer panels start at |x| = 940. Almost straight quarter
# chord line, moderate taper, a slight rise toward the outer caps.
foil=[(0,0),(.018,.55),(.071,.84),(.182,.981),(.33,1),(.57,.815),(.79,.465),
      (1,.085),(1,-.085),(.76,-.38),(.41,-.706),(.18,-.79),(.063,-.59),(.016,-.32)]
def wing_bounds(x):
    return (402+.063*x+max(0,x-977)*.52-max(0,272-x)*.36,
            767-.106*x-max(0,x-987)*.88+max(0,272-x)*.27)

def wing_level(x):
    return 253+.038*max(0,x-320)

def tail_bounds(x):
    return 1284-.042*x,1400+.012*x

def planes():
    for s in (-1,1):
        rows=[]
        for x,h in [(93,64),(142,55),(213,43),(272,35),(360,31),(481,27),
                    (669,22),(845,17.6),(940,15.4),(977,14.4),(995,13.3),(1000,10.6)]:
            le,te=wing_bounds(x)
            rows.append([(s*x,mix(le,te,t),wing_level(x)+h*f) for t,f in foil])
        loft(rows,'wing',lambda k,i: TEAM if k>=8 else PAINT,reverse=s<0,ends=(PAINT,TEAM))
        for x in (456,638,836):
            te=wing_bounds(x)[1]
            level=wing_level(x)
            loft([oval(s*x,te+v,level+dz,w,h,8) for v,dz,w,h in
                  [(-84,-7,5,6),(-42,-12,10,9),(-6,-10,8,8),(22,-6,2,3)]],'hinge')
        # Twin aft spars taper independently under the nacelles. The kicked-up
        # rear end leaves the centre opening clear all the way to the tailplane.
        rows=[oval(s*BOOM,y,z,w,h,12,.84) for y,z,w,h in [
            (376,244,12,10),(392,242,43,32),(432,236,64,53),
            (513,233,72,62),(625,230,71,63),(729,225,67,59),
            (800,222,60,53),(889,219,54,48),(1032,221,47,42),
            (1170,226,41,36),(1265,230,39,35),(1350,232,37,34),
            (1401,234,32,29),(1436,236,19,17),(1450,237,7,6)]]
        loft(rows,'boom')
        # Canted fins with a long root fillet and a clipped, swept top.
        rows=[]
        for z,le,te,h in [(224,1075,1431,27),(259,1118,1430,22),
                          (285,1175,1429,17),(313,1209,1427,14),
                          (429,1290,1418,8),(450,1309,1413,6.8)]:
            x=BOOM+(z-236)*.202
            rows.append([(s*(x-h*f),mix(le,te,t),z) for t,f in foil])
        loft(rows,'fin',reverse=s<0)
    rows=[]
    for x in (-340,-300,0,300,340):
        le,te=tail_bounds(abs(x))
        rows.append([(x,mix(le,te,t),243+(13+.014*abs(x))*f) for t,f in foil])
    loft(rows,'bridge',TEAM)

def nacelles():
    for s in (-1,1):
        x=BOOM*s
        # Sloped lips expose the dark mouths even at the game camera angle.
        def ring(y,w,h,rake=0):
            return [(a,y+rake*(z-JET_Z)/h,z) for a,_,z in oval(x,y,JET_Z,w,h,20)]
        rows=[ring(*q) for q in [
            (389,55,54,0),(362,61,60,10),(337,68,66,22),
            (319,70,68,26),(315,72,70,26),(315,78,76,26),
            (321,85,82,25),(343,91,87,21),(390,95,91,11),
            (484,96,92,0),(573,92,89,0),(633,84,81,0),(695,70,68,0),
            (723,63,62,0),(733,61,60,0)]]
        loft(rows,'pod',lambda k,i: DARK if k<4 else METAL if k==4 else PAINT,
             ends=(DARK,METAL))
        # Smooth painted saddles down into the high wing.
        loft([oval(x,y,z,w,h,10,.7) for y,z,w,h in [
             (394,289,23,9),(424,282,46,30),(515,278,61,41),
             (633,277,54,40),(698,277,36,37),(746,275,21,22)]],'saddle')
        # Dark recessed outlet and fluted wear band with a rolled rim.
        rows=[ring(y,r,r) for y,r in [(716,63),(727,65),(739,64),(744,59),
              (751,60),(761,59),(801,52),(812,50),(812,45),(803,44),(758,37)]]
        def finish(k,i):
            return METAL if k in (1,3,7) or (k in (5,6) and i%2==0) else DARK
        loft(rows,'jet',finish,smooth=False,ends=(DARK,DARK))
        loft([ring(y,r,r) for y,r in [(355,3),(363,10),(380,16),(395,18)]],
             'hub',METAL)

def rod(a,b,r,t,mat=METAL,n=8):
    a,b=Vector(a),Vector(b)
    d=(b-a).normalized()
    u=d.orthogonal().normalized()
    v=u.cross(d)
    loft([[tuple(p+w*(u*cos(i*tau/n)+v*sin(i*tau/n))) for i in range(n)]
          for p,w in [(a,r),(b,t)]],'strut',mat)

def wheel(x,y,r,w):
    # Broad tread, inset sidewalls and concentric wheel hubs.
    profile=[(-1.02,.29),(-.86,.51),(-1,.62),(-.97,.83),(-.66,1),
             (.66,1),(.97,.83),(1,.62),(.86,.51),(1.02,.29)]
    rows=[[(x+w*dx,y+r*f*cos(i*pi/8),r*(1+f*sin(i*pi/8))) for i in range(16)]
          for dx,f in profile]
    loft(rows,'tyre',lambda k,i: DARK if 1<=k<=7 else METAL,
         reverse=True,ends=(METAL,METAL))

def gear():
    for x,y,r,w in [(0,187,31,13),(-141,691,43,18),(141,691,43,18)]:
        s=1 if x>=0 else -1
        wheel(x,y,r,w)
        a=x-s*(w+5)
        b=x-s*15
        rod((x+s*5,y,r),(a-s*3,y,r),8,8)
        rod((a,y,r),(a,y-11,r+40),7,8)
        rod((a,y-11,r+39),(b,y-5,r+61),6,7)
        rod((b,y-6,r+59),(b,y+4,156),10,13,PAINT)
        rod((a,y-7,r+49),(b-s*13,y+63,147),5,6)
        # The wheel covers and all bay trim for the landing gear hide with it.
        for side in (-1,1):
            deep=60 if x else 31
            high=153 if x else 129
            inner=(x-s*14 if x else 0)+side*(28 if x else 24)
            outer=(x+side*45 if x else inner+side*13)
            length=61 if x else 48
            row=[(inner,y-length,high),(inner,y+length,high),
                 (outer,y+length-8,high-deep-27),(outer,y-length+10,high-deep-27)]
            prism(row,(side*4,0,1),'cover')
        loft([chamfer(b,y,z,32 if x else 24,64 if x else 52,6) for z in
              ((110,143) if x else (108,134))],'well',DARK,reverse=True,smooth=False)

def model():
    for fun in (hull,planes,nacelles,gear):
        if fun==gear: first_gear=len(F)
        fun()
        log(fun.__name__,sum(len(f)-2 for f in F),'triangles so far')
    root=link('ChinaDroneBomber')
    body=link('Body',bpy.data.meshes.new('Body'),root)
    # Looking forward along Blender -Y with Z up, the aircraft's left is +X.
    for s,name in [(1,'Exhaust'),(-1,'Exhaust2')]:
        marker=link(name,None,body,point((s*BOOM,JET_END,JET_Z)))
        marker.empty_display_size=.024
    root.empty_display_size=.05
    me=body.data
    me.from_pydata(V,[],F)
    me.update()
    assert not me.validate()
    for name,rough,metal in spec:
        m=bpy.data.materials.new(name)
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Roughness'].default_value=rough
        p.inputs['Metallic'].default_value=metal
        me.materials.append(m)
    for poly,(m,t,sm) in zip(me.polygons,info):
        poly.material_index=m
        poly.use_smooth=sm
    me.set_sharp_from_angle(angle=radians(49))
    bpy.context.view_layer.objects.active=body
    body.select_set(True)
    bpy.context.view_layer.update()
    return body,first_gear

def split_gear(body,start):
    # Separate only after unwrapping both meshes in the same UV space.
    me=body.data
    for v in me.vertices: v.select=False
    for e in me.edges: e.select=False
    for p in me.polygons: p.select=False
    labels=me.attributes['part'].data
    for p in me.polygons:
        if labels[p.index].value>=start:
            p.select=True
            for k in p.vertices: me.vertices[k].select=True
    bpy.context.tool_settings.mesh_select_mode=(False,False,True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.separate(type='SELECTED')
    bpy.ops.object.mode_set(mode='OBJECT')
    legs=next(o for o in bpy.context.scene.objects if o.type=='MESH' and o!=body)
    legs.name=legs.data.name='Gear'
    legs.parent=body
    offset=Vector(point(GEAR_ORIGIN))
    for v in legs.data.vertices:
        v.co-=offset
    legs.location=offset
    for ob in [body,legs]:
        me=ob.data
        me.attributes.remove(me.attributes['part'])
        me.update()
        log(ob.name,'faces',len(me.polygons))
    bpy.context.view_layer.update()

def scan(p,q,r,w,h):
    """Triangle coverage at pixel centres, returning two barycentric weights."""
    ax,ay=p
    bx,by=q[0]-ax,q[1]-ay
    cx,cy=r[0]-ax,r[1]-ay
    area=bx*cy-cx*by
    if abs(area)<1.e-9:
        return
    du,dv=cy/area,-by/area
    x0=max(0,ceil(min(ax,q[0],r[0])-.5))
    x1=min(w,floor(max(ax,q[0],r[0])-.5)+1)
    for y in range(max(0,ceil(min(ay,q[1],r[1])-.5)),min(h,floor(max(ay,q[1],r[1])-.5)+1)):
        u=((x0+.5-ax)*cy-(y+.5-ay)*cx)/area
        v=((y+.5-ay)*bx-(x0+.5-ax)*by)/area
        for x in range(x0,x1):
            if u>=-1.e-8 and v>=-1.e-8 and u+v<=1.00000001:
                yield y*w+x,u,v
            u+=du
            v+=dv

def coverage(objects, measure_paint=False, scale=1000):
    """Z-buffer the imported geometry from above. Only the nearest material counts."""
    w,h=int(2.04*scale),int(1.90*scale)
    depth=array('f',[-2.])* (w*h)
    ids=bytearray(w*h)
    names=[m[0] for m in spec]
    for obj in objects:
        me=obj.data
        table=[names.index(m.name)+1 for m in me.materials]
        me.calc_loop_triangles()
        pos=[(p.x*scale+w/2,p.y*scale+h/2,p.z) for p in
             (obj.matrix_world@v.co for v in me.vertices)]
        for tri in me.loop_triangles:
            a,b,c=[pos[k] for k in tri.vertices]
            ma=table[tri.material_index]
            for i,u,v in scan(a[:2],b[:2],c[:2],w,h):
                z=a[2]+u*(b[2]-a[2])+v*(c[2]-a[2])
                if z>depth[i]:
                    depth[i]=z
                    ids[i]=ma
    total=len(ids)-ids.count(0)
    counts={key:ids.count(idx+1)/total for idx,key in enumerate(names)}
    log('Top projected fractions',counts)
    if measure_paint:
        code=names.index('Paint')+1
        cov=sum(camo(((i%w+.5-w/2)*1000/scale),((i//w+.5-h/2)*1000/scale+PIVOT),depth[i]*1000)[1]
                for i,a in enumerate(ids) if a==code)
        log('Camo / silhouette',cov/total,'camo / paint',cov/ids.count(code))
    return counts['TeamColor'],cov/total if measure_paint else None

def setup_ground(scene):
    # Render-only ground and sparse chips, all created after GLB export.
    bpy.ops.mesh.primitive_plane_add(size=20,location=(0,0,-.00005))
    plane=bpy.context.object
    mat=bpy.data.materials.new('Desert')
    plane.data.materials.append(mat)
    nodes=mat.node_tree.nodes
    wire=mat.node_tree.links.new
    shader=nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=.95
    uv=nodes.new('ShaderNodeTexCoord').outputs['Object']
    def noise(freq,detail):
        n=nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=freq
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.66
        wire(uv,n.inputs['Vector'])
        return n.outputs['Fac']
    def blend(a,b,f):
        n=nodes.new('ShaderNodeMixRGB')
        n.inputs[0].default_value=f
        wire(a,n.inputs[1])
        wire(b,n.inputs[2])
        return n.outputs[0]
    tint=nodes.new('ShaderNodeValToRGB')
    ramp=tint.color_ramp
    ramp.elements[0].color=(.278,.211,.151,1)
    ramp.elements[1].color=(.556,.452,.345,1)
    grain=noise(470,2)
    wire(blend(blend(noise(4.,5),noise(44,4),.32),grain,.24),tint.inputs[0])
    wire(tint.outputs[0],shader.inputs['Base Color'])
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.36
    bump.inputs['Distance'].default_value=.00033
    wire(grain,bump.inputs['Height'])
    wire(bump.outputs[0],shader.inputs['Normal'])
    rng=random.Random(920)
    vs,fs=[],[]
    for i in range(320):
        x,y=rng.uniform(-1.6,1.6),rng.uniform(-1.3,1.7)
        if abs(x)<.16 and abs(y)<.65: continue
        r=.0009+.007*rng.random()**3
        d=len(vs)
        for j in range(5):
            a=j*tau/5.
            vs.append((x+cos(a)*rng.uniform(.5,1.3)*r,y+sin(a)*r,-.00008))
        vs.append((x+r*.23,y+r*.08,r*rng.uniform(.22,.88)))
        fs.extend([(d+j,d+(j+1)%5,d+5) for j in range(5)])
    me=bpy.data.meshes.new('Gravel')
    me.from_pydata(vs,[],fs)
    link('Gravel',me)
    me.materials.append(mat)
    world=bpy.data.worlds.new('Sky')
    scene.world=world
    env=world.node_tree.nodes.get('Background')
    env.inputs['Color'].default_value=(.78,.848,1,1)
    env.inputs['Strength'].default_value=.465
    sun=link('Noon',bpy.data.lights.new('Noon','SUN'))
    sun.data.energy=3.35
    sun.data.color=(1,.941,.848)
    sun.data.angle=radians(2.6)
    sun.rotation_euler=Vector((-.52,-.22,1)).to_track_quat('Z','Y').to_euler()

def preview():
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=6
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.075
    scene.cycles.adaptive_min_samples=3
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=2
    scene.cycles.diffuse_bounces=2
    scene.cycles.glossy_bounces=1
    scene.view_settings.view_transform='Standard'
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.resolution_percentage=100
    scene.render.film_transparent=False
    setup_ground(scene)
    cam=link('Review',bpy.data.cameras.new('Review'))
    scene.camera=cam
    cam.data.type='ORTHO'
    for top in (True,False):
        if top:
            cam.location=(.055,.205,3)
            cam.rotation_euler=(0,0,pi)
            cam.data.ortho_scale=2.31
            scene.render.resolution_x,scene.render.resolution_y=1760,1400
        else:
            bearing=radians(34)
            elevation=radians(50)
            rel=Vector((cos(elevation)*sin(bearing),-cos(elevation)*cos(bearing),sin(elevation)))
            cam.location=Vector((-.060,.155,.227))+rel*3.
            cam.rotation_euler=(-rel).to_track_quat('-Z','Y').to_euler()
            cam.data.ortho_scale=2.15
            scene.render.resolution_x,scene.render.resolution_y=1760,1440
        title='preview'+('-top' if top else '')+'.png'
        scene.render.filepath=str(HERE/title)
        bpy.ops.render.render(write_still=True)
        log('Rendered',title)

def unwrap(body):
    me=body.data
    # Preserve the section ID across edit-mode conversion.
    labels=me.attributes.new('part','INT','FACE')
    labels.data.foreach_set('value',list(range(len(info))))
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=radians(64),island_margin=.00185,
                             margin_method='ADD',area_weight=.22,scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    me.calc_loop_triangles()
    log('UV layout',me.uv_layers.active.name,len(me.loop_triangles))

# Hand-drawn masks in aircraft space. Displacing the sample point before
# measuring distance to the polygon gives a softly sprayed angular border.
masks=[
 # Nose and shoulders
 (0,[(-179,142),(-96,126),(-62,83),(-5,79),(59,26),(79,54),(39,137),
     (-10,159),(-55,230),(-128,207),(-158,229)]),
 (1,[(10,204),(98,179),(166,126),(211,277),(131,357),(51,333),(60,270)]),
 (0,[(-312,276),(-207,352),(-128,314),(-47,367),(-52,431),(-155,463),
     (-199,522),(-261,493),(-266,393),(-324,353)]),
 # Negative X wing and cowling
 (1,[(-1005,373),(-930,378),(-844,441),(-842,483),(-758,549),(-793,617),
     (-868,558),(-943,566),(-988,522)]),
 (0,[(-778,669),(-687,575),(-701,530),(-620,431),(-561,470),(-596,544),
     (-551,584),(-599,661),(-686,674),(-723,729)]),
 (1,[(-541,355),(-438,396),(-395,456),(-317,467),(-269,565),(-365,532),
     (-408,582),(-487,516),(-455,473)]),
 (0,[(-505,711),(-446,627),(-392,634),(-352,595),(-277,619),(-194,577),
     (-174,648),(-223,677),(-252,751),(-377,726),(-443,766)]),
 # Positive X wing and cowling
 (0,[(216,450),(297,406),(342,307),(443,302),(409,397),(451,440),(426,492),
     (327,467),(310,529),(235,517)]),
 (1,[(344,573),(443,550),(489,489),(574,514),(535,599),(475,639),(466,692),
     (382,666),(357,643),(289,656)]),
 (0,[(540,330),(648,440),(711,437),(773,527),(723,598),(671,530),
     (599,512),(574,442),(520,407)]),
 (1,[(679,710),(755,567),(822,584),(877,503),(995,466),(972,563),
     (907,597),(873,653),(803,637),(762,720)]),
 # Rear deck
 (1,[(-161,564),(-96,541),(-43,472),(27,482),(12,553),(67,591),(22,653),
     (-50,605),(-135,630)]),
 (0,[(27,707),(93,600),(168,583),(201,638),(271,696),(164,743),(149,803),
     (76,841),(84,762)]),
 (1,[(-237,735),(-99,689),(-79,757),(-9,799),(-48,874),(-111,811),(-189,850)]),
 (0,[(-91,954),(-10,895),(100,876),(125,936),(44,951),(18,1011),(-47,1004)]),
 # Twin booms and fin tops
 (1,[(-423,901),(-381,856),(-333,900),(-246,870),(-237,972),(-327,960),(-381,1004)]),
 (0,[(-422,1017),(-352,1067),(-295,1051),(-239,1067),(-344,1176),(-422,1162)]),
 (1,[(-479,1330),(-360,1217),(-252,1260),(-313,1315),(-350,1301),(-443,1391)]),
 (0,[(285,784),(405,840),(417,961),(331,903),(249,934)]),
 (1,[(258,1034),(315,1013),(388,955),(460,1082),(397,1060),(326,1120),(264,1109)]),
 (0,[(258,1171),(346,1199),(413,1150),(477,1246),(409,1280),(373,1269),
     (301,1328),(255,1306)]),
 (1,[(329,1407),(392,1335),(438,1355),(464,1465),(369,1482)])]
def segments(coords):
    for (x,y),(u,v) in zip(coords,coords[1:]):
        a,b=u-x,v-y
        if a or b:
            yield x,y,a,b,1./(a*a+b*b)

mask_grid=defaultdict(list)
for tone,poly in masks:
    xx,yy=zip(*poly)
    segs=list(segments(poly+[poly[0]]))
    for i in range((min(xx)-8)//64,(max(xx)+8)//64+1):
        for j in range((min(yy)-8)//64,(max(yy)+8)//64+1):
            mask_grid[i,j].append((tone,segs))

random_field=[random.Random(61)]
field=[random_field[0].uniform(-1,1) for _ in range(65536)]
def noise(x,y):
    i,j=floor(x),floor(y)
    u,v=x-i,y-j
    k=(i+373*j)&65535
    return mix(mix(field[k],field[(k+1)&65535],u),
               mix(field[(k+373)&65535],field[(k+374)&65535],u),v)

def camo(x,y,z):
    x+=.169*(z-275)+4*noise(x*.028,y*.028)+1.9*noise(x*.12,y*.12)
    y+=.092*(z-275)+3.5*noise(x*.041+18,y*.041)+1.8*noise(x*.102,y*.092)
    for kind,segs in mask_grid.get((floor(x/64),floor(y/64)),()):
        inside=False
        d2=81.
        for i,j,a,b,m in segs:
            u,v=x-i,y-j
            if (v<0)!=(v<b) and u<v*a/b:
                inside=not inside
            k=clamp((u*a+v*b)*m)
            dx,dy=u-k*a,v-k*b
            d2=min(d2,dx*dx+dy*dy)
        if d2<80 or inside:
            return kind,ease(.5+(.068 if inside else -.068)*sqrt(d2))
    return 0,0.

class Scribe:
    """Vector seams, hinges, inset fasteners, and thin grime along panel edges."""
    def __init__(self):
        self.grid=defaultdict(list)
    def line(self,points,width=1.56,depth=.48):
        for i,j,a,b,m in segments(points):
            pad=6+width
            for x in range(floor((i+min(a,0)-pad)/24),floor((i+max(a,0)+pad)/24)+1):
                for y in range(floor((j+min(b,0)-pad)/24),floor((j+max(b,0)+pad)/24)+1):
                    self.grid[x,y].append((i,j,a,b,m,width,depth))
    def dot(self,x,y,r=1.5):
        self.line([(x-.28,y),(x+.28,y)],r*2,.71)
    def hatch(self,x,y,w,h,c=5,depth=.58,pins=True):
        corners=[v[:2] for v in chamfer(x,y,0,w*.5,h*.5,c)]
        self.line(corners+[corners[0]],1.73,depth)
        if pins:
            for sx in (-1,1):
                for sy in (-1,1):
                    self.dot(x+sx*(w*.5-5),y+sy*(h*.5-5),1.18)
    def circle(self,x,y,r,w=1.7):
        self.line([(x+r*cos(k*pi/9),y+r*sin(k*pi/9)) for k in range(19)],w,.58)
    def get(self,x,y):
        ink=0.
        for i,j,a,b,m,w,d in self.grid.get((floor(x/24),floor(y/24)),()):
            u,v=x-i,y-j
            k=clamp((u*a+v*b)*m)
            dx,dy=u-k*a,v-k*b
            dd=dx*dx+dy*dy
            if dd<64:
                dist=sqrt(dd)
                ink=max(ink,d*(.80*clamp(.52+(w*.5-dist)/2.25)+.2*clamp(1.-dist/6)))
        return ink

skin,wing,fin,duct,spar,tail,belly=[Scribe() for _ in range(7)]
def draw_panels():
    # Transverse shell breaks jog around the large service hatches.
    for y,d in [(81,0),(213,0),(284,-7),(385,8),(537,6),(691,-8),
                (779,7),(872,0),(959,0),(1000,0)]:
        skin.line([(-270,y),(-94,y),(-79,y+d),(79,y+d),(94,y),(270,y)],
                  2.05 if y in (81,872) else 1.5,.55)
    for s in (-1,1):
        skin.line([(s*x,y) for x,y in [(47,81),(65,117),(80,213),(81,283),
                  (98,304),(105,391),(105,537),(97,601),(97,691),(89,779),
                  (69,872),(49,930),(29,959)]])
        skin.line([(s*x,y) for x,y in [(128,220),(128,283),(144,326),
                  (160,373),(194,406),(228,423),(249,423)]],1.41,.44)
        skin.line([(s*x,y) for x,y in [(216,738),(169,748),(141,784),(113,835),
                  (95,872),(68,917)]],1.6,.42)
        skin.hatch(s*67,625,51,96,7,.6,True)
        skin.hatch(s*56,744,39,44,6,.53,False)
        skin.hatch(s*31,909,32,42,5,.42,False)
        skin.hatch(s*147,489,46,59,6,.5,True)
        skin.hatch(s*175,594,57,39,6,.42,False)
        skin.line([(s*188,406),(s*188,502),(s*202,516),(s*231,516)],1.55,.45)
        skin.line([(s*24,552),(s*24,683)],1.35,.38)
        for i in range(5):
            skin.dot(s*(88+i*2),302+18*i,1.18)
        for i in range(5):
            skin.dot(s*(81-i*3),797+15*i,1.25)
        belly.hatch(s*38,520,69,481,7,.58,False)
        for y in (345,523,695):
            belly.hatch(s*66,y,10,30,2,.65,False)
        for y in (399,616):
            belly.line([(s*4,y),(s*73,y)],1.4,.4)
    skin.hatch(0,150,85,84,11,.48)
    skin.hatch(-18,245,84,37,6,.51)
    skin.circle(46,245,13)
    skin.circle(46,245,8,1.2)
    skin.hatch(0,602,34,66,5,.42,False)
    skin.hatch(-34,830,46,54,6,.45)
    skin.circle(40,823,15)
    skin.circle(40,823,9,1.2)
    # Wing stations, overlapping control surface lips and small inset hinges.
    for x in (231,452,652,809,940,982):
        le,te=wing_bounds(x)
        wing.line([(x,le),(x,te)],1.74 if x!=982 else 1.22,.55 if x!=982 else .38)
    wing.line([(256,461),(451,475),(655,480),(940,490),(1002,493)],1.95,.54)
    wing.line([(381,571),(451,576),(652,573),(809,570),(940,570)],1.44,.39)
    wing.line([(425,684),(451,669),(651,650),(811,640),(938,630)],1.24,.32)
    for a,b,H in [(426,649,63),(656,806,56),(812,937,50)]:
        t0,t1=wing_bounds(a)[1],wing_bounds(b)[1]
        wing.line([(a,t0+3),(a,t0-H+8),(a+7,t0-H),(b-6,t1-H+9),
                   (b,t1-H+16),(b,t1+4)],3.4,.82)
        for x in (a+20,b-20):
            y=wing_bounds(x)[1]-H+9*(x-a)/(b-a)
            wing.line([(x-6,y),(x-6,y+9),(x+6,y+8),(x+6,y-1)],1.96,.7)
    for x in range(465,935,23):
        wing.dot(x,481+(x-451)*.032,1.25)
    wing.hatch(503,526,61,52,7,.54)
    wing.circle(585,530,16)
    wing.circle(585,530,10,1.18)
    wing.hatch(610,609,49,31,5,.41,False)
    wing.hatch(707,533,47,38,6,.41,False)
    wing.hatch(760,599,49,26,4,.48,False)
    wing.hatch(859,603,43,24,4,.46,False)
    # Cowls are drawn in local coordinates about each centreline.
    for y in (366,418,565,634,696,716):
        d=0 if y in (366,696,716) else 9
        duct.line([(-101,y),(-57,y),(-47,y+d),(47,y+d),(57,y),(101,y)],
                  2 if y in (366,696) else 1.58,.52)
    for s in (-1,1):
        duct.line([(s*x,y) for x,y in [(63,336),(66,368),(70,424),(71,565),
                   (62,634),(54,666),(49,696)]])
        for i in range(5):
            duct.dot(s*46,647+10*i,1.4)
    duct.hatch(0,490,71,83,9,.49)
    duct.hatch(-12,605,42,33,5,.5,False)
    duct.circle(24,605,10)
    # Tapered booms, fin rudders and tailplane/elevator break.
    for y in (837,927,1051,1166,1254,1381,1423):
        spar.line([(-90,y),(90,y)],1.77,.55)
    for s in (-1,1):
        spar.line([(s*x,y) for x,y in [(46,745),(35,926),(29,1051),(26,1166),
                  (21,1381),(10,1434)]],1.55,.46)
    spar.hatch(0,986,43,64,7,.53)
    spar.circle(0,1091,12)
    spar.circle(0,1091,7)
    fin.line([(1146,272),(1441,272)])
    fin.line([(1206,280),(1243,316),(1324,450)],1.76,.47)
    fin.line([(1170,364),(1431,364)],1.38,.42)
    fin.line([(1432,286),(1363,286),(1356,294),(1372,429),(1378,436),(1425,436)],3.1,.78)
    fin.line([(1282,438),(1368,438)])
    fin.hatch(1300,323,44,46,5,.49)
    for z in range(301,424,18): fin.dot(1397,z,1.35)
    tail.line([(0,1283),(0,1401)],1.9,.54)
    tail.line([(0,1306),(316,1295)],1.5,.41)
    tail.line([(135,1274),(135,1405)],1.42,.42)
    tail.line([(267,1271),(267,1406)],1.6,.46)
    tail.line([(10,1402),(10,1368),(16,1362),(242,1361),(249,1367),(249,1408)],3.1,.73)
    for x in (43,215):
        tail.line([(x,1362),(x,1369),(x+12,1369),(x+12,1362)],1.68,.65)
    tail.hatch(185,1331,34,24,4,.44,False)

def shade(tag,m,x,y,z,nz):
    """Bake albedo only. The sun and its shadows belong to the scene."""
    u=abs(x)
    broad=noise(x*.018+z*.011,y*.018)
    fleck=noise(x*.266,y*.266+z*.13)
    dry=noise(.083*x+z*.034,.078*y)
    drag=noise(.14*x+.05*z,.013*y)
    mottling=broad*.045+dry*.035+fleck*.039+drag*.018
    lower=clamp(.38-.5*nz+.003*(234-z))
    dust=.022+.071*lower+.018*dry+.013*fleck
    shade=1.+mottling-.09*lower
    edge=0.
    ink=0.
    if m==TEAM:
        rgb=(154,154,154)
    elif m==GLASS:
        rgb=(15,48,52)
        shade+=.24*(z-125)/22.
        dust=0.
    elif m==METAL:
        rgb=(81,78,71) if tag!='jet' else (70,66,60)
        shade+=.09*drag
    elif m==DARK:
        rgb=(42,43,42)
        if tag=='pod':
            depth=y-315.-.374*(z-JET_Z)
            shade*=.30+.70*clamp(1-depth/62)
            dust*=.1
            if y>388:
                a=atan2(z-JET_Z,u-BOOM)
                shade=1.05+.52*sin(20*a+.041*hypot(u-BOOM,z-JET_Z))
        if tag=='gill': shade*=.54
        if tag=='jet' and hypot(u-BOOM,z-JET_Z)<45.1:
            shade*=.28
            dust*=.1
    elif tag in ('strut','cover'):
        rgb=(158,151,134)
    else:
        kind,f=camo(x,y,z)
        target=((78,81,56),(90,70,50))[kind]
        rgb=tuple(mix(a,b,f) for a,b in zip((168,160,140),target))
    if tag=='shell':
        ink=skin.get(x,y)
        edge=.18*clamp(1-y/45.)
        if y<81: shade*=.942
        if y>959: shade*=.935
        if 567<y<844 and z>250:
            streak=clamp(1.-abs(u-69.)/23)*clamp((y-581)/45)*clamp((832-y)/155)
            edge+=streak*(.29+.15*drag)
        if 262<y<562 and z>285:
            q=(abs(x/73)**2.45+abs((y-413)/120)**2.45)**(1/2.45)
            edge+=.28*clamp(1.-abs(q-1)*6.)
        if 325<y<838:
            edge+=.14*clamp(1.-abs(u-171)/44)
        if 266<y<782 and z<135:
            edge+=.35*clamp(1.-abs(u-76)/11)
    elif tag=='bay':
        ink=belly.get(x,y)
        edge=.52*clamp(1-min(u-1,77-u,y-274,766-y)/7.)
        shade*=.94
    elif tag=='pod':
        v=u-BOOM
        if m==PAINT:
            ink=duct.get(v,y)
            edge=.25*exp(-max(0,y-315.-.34*(z-JET_Z))/13.)
            if 366<y<418: shade*=.95
            if y>634: edge+=.41*ease((y-633+8*drag)/122)
            if y>696: shade*=.88
        elif m==METAL: shade*=.86
    elif tag=='hub':
        shade*=.73
    elif tag=='saddle':
        edge=.21
    elif tag=='boom':
        v=u-BOOM
        ink=spar.get(v,y)
        # Wind-drawn carbon stain feathered out over each boom.
        if 720<y<1088 and z>220:
            f=clamp((y-720)/80)*clamp((1084-y)/254)*clamp((z-220)/40)
            edge+=f*(.32+.18*clamp(1.-abs(v)/43)+.12*drag+.07*dry)
        if y>1400: edge+=.14
    elif tag in ('wing','bridge'):
        if tag=='wing':
            le,te=wing_bounds(u)
            ink=wing.get(u,y)
            edge=.17*clamp((u-992)/8)
            if u<232: ink=max(ink,skin.get(x,y))
            if u<254: edge+=.14*clamp(1.-abs(u-171)/44)
            if 426<u<937 and y>te-63+.038*(u-426): shade*=.935
        else:
            le,te=tail_bounds(u)
            ink=tail.get(u,y)
            if 10<u<249 and y>1362: shade*=.935
            edge=.22*clamp((u-280)/30)
        edge+=.25*exp(-max(y-le,0)/9.)+.16*exp(-max(te-y,0)/6.)
    elif tag=='fin':
        ink=fin.get(y,z)
        edge=.19*clamp((z-440)/10)
        edge+=.18*exp(-max(y-(1210+.70*(z-313)),0)/9.)
        if z<289: edge+=.18*clamp((289-z)/26)
        if y>1361 and 286<z<436: shade*=.91
    elif tag=='jet':
        edge=.34*ease((y-749)/62)+.08*drag
        if 759<y<806:
            a=abs((atan2(z-JET_Z,u-BOOM)*20/tau+.5)%1-.5)
            ink=.51*clamp(1.-a*7.)
    elif tag=='link':
        shade*=1.022
        edge=.16*clamp((355-z)/11.)
    elif tag in ('tyre','strut','cover'):
        edge=.20*clamp(1.-z/85)
        dust*=1.38
    shade*= (1-edge*(.90+.16*dry+.16*fleck))*(1-ink)
    return tuple(clamp(mix(channel*shade,d,dust)/255.) for channel,d in zip(rgb,(163,141,116)))

def bake(body):
    """Software texture bake in Blender. Evaluate the brushwork in 3D, sample
    short-range ambient dirt, and bleed texels out into the UV gutters."""
    from collections import deque
    draw_panels()
    me=body.data
    size=2048
    count=size*size
    pixels=array('f',[.39,.37,.32,1.])*count
    filled=bytearray(count)
    uv=[tuple(c*size for c in t.uv) for t in me.uv_layers.active.data]
    coords=[Vector((p.co.x*1000,p.co.y*1000+PIVOT,p.co.z*1000)) for p in me.vertices]
    meshfaces=[tuple(t.vertices) for t in me.loop_triangles]
    tree=BVHTree.FromPolygons(coords,meshfaces,all_triangles=True)
    labels=me.attributes['part'].data
    samples=[Vector((cos(a),sin(a),.75)).normalized() for a in (0,pi*.5,pi,pi*1.5)]
    for ind,tri in enumerate(me.loop_triangles):
        mat,tag,_=info[labels[tri.polygon_index].value]
        if ind%1200==0: log('Baking triangle',ind)
        a,b,c=[coords[k] for k in tri.vertices]
        b,c=b-a,c-a
        normal=tri.normal.copy()
        bias=normal*.32
        rot=normal.to_track_quat('Z','Y')
        rays=[rot@d for d in samples]
        for i,u,v in scan(*(uv[k] for k in tri.loops),size,size):
            p=a+b*u+c*v
            col=shade(tag,mat,*p,normal.z)
            occlusion=0.
            if mat in (PAINT,TEAM):
                start=p+bias
                for ray in rays:
                    dist=tree.ray_cast(start,ray,32.)[3]
                    if dist is not None:
                        occlusion+=.071*(1.-dist/32.)
            for k in range(3):
                pixels[i*4+k]=col[k]*(1.-occlusion)
            filled[i]=1
    log('Baked UV coverage',round(filled.count(1)/count,3))
    # Flood nearest edge colours into the empty parts of the atlas. Padding
    # prevents eroded dark seams around UV islands at RTS mip levels.
    q=deque()
    for i,taken in enumerate(filled):
        if taken and (i%size==0 or i%size==size-1 or i<size or i>=count-size or
             not (filled[i-1] and filled[i+1] and filled[i-size] and filled[i+size])):
            q.append(i)
    while q:
        i=q.popleft()
        for j in (i-1,i+1,i-size,i+size):
            if 0<=j<count and not filled[j] and (abs(i-j)>1 or i//size==j//size):
                pixels[4*j:4*j+3]=pixels[4*i:4*i+3]
                filled[j]=1
                q.append(j)
    image=bpy.data.images.new('DroneBomber_Albedo',width=size,height=size,alpha=False,float_buffer=False)
    image.colorspace_settings.name='sRGB'
    image.pixels.foreach_set(pixels)
    image.update()
    image.pack()
    for m in me.materials:
        tree=m.node_tree
        node=tree.nodes.new('ShaderNodeTexImage')
        node.image=image
        node.location=(-470,260)
        tree.links.new(node.outputs['Color'],tree.nodes['Principled BSDF'].inputs['Base Color'])
    log('Finished shared atlas')

def export():
    bpy.ops.export_scene.gltf(filepath=str(GLB),check_existing=False,
        export_format='GLB',export_yup=True,export_apply=True,export_materials='EXPORT',
        export_cameras=False,export_lights=False,export_animations=False,
        export_texcoords=True,export_normals=True,export_image_format='JPEG',
        export_jpeg_quality=88,export_keep_originals=False)
    share_atlas()
    log('Wrote',GLB.name,GLB.stat().st_size,'bytes')
    doc=read_glb()
    log('Textures',doc.get('images'))

def read_glb():
    with GLB.open('rb') as f:
        magic,version,length,n,kind=struct.unpack('<4sIII4s',f.read(20))
        assert magic==b'glTF' and version==2 and length==GLB.stat().st_size and kind==b'JSON'
        return json.loads(f.read(n))

def share_atlas():
    """Collapse duplicate glTF sampler/image pairs from separate material nodes.
    Only the JSON changes. Mesh data and the JPEG stay byte-for-byte intact.
    """
    doc=read_glb()
    textures=doc['textures']
    if len(textures)==1:
        return
    assert all(t==textures[0] for t in textures)
    doc['textures']=textures[:1]
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
    raw=GLB.read_bytes()
    binary=raw[20+struct.unpack_from('<I',raw,12)[0]:]
    data=json.dumps(doc,separators=(',',':')).encode('utf-8')
    data+=b' '*(-len(data)%4)
    head=struct.pack('<4sIII4s',b'glTF',2,20+len(data)+len(binary),len(data),b'JSON')
    GLB.write_bytes(head+data+binary)
    log('Shared one texture binding across all materials')

def build():
    clear()
    body,first_gear=model()
    unwrap(body)
    bake(body)
    split_gear(body,first_gear)
    export()

def verify():
    """Read the binary container, then independently inspect the imported objects."""
    doc=read_glb()
    size=GLB.stat().st_size
    log(GLB.name, size,'bytes')
    assert size<4000000
    assert len(doc['images'])==len(doc['textures'])==len(doc['buffers'])==1
    assert 'uri' not in doc['buffers'][0]
    for i,image in enumerate(doc['images']):
        assert image['mimeType']=='image/jpeg'
        assert 'bufferView' in image and 'uri' not in image
        view=doc['bufferViews'][image['bufferView']]
        assert view['byteLength']>0 and view['buffer']==0
        log('Image',i,image['mimeType'],'bufferView',image['bufferView'],'no uri')
    assert not doc.get('animations') and not doc.get('cameras')
    assert 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    assert len(doc['nodes'])==5 and len(doc['meshes'])==2
    raw={n['name']:n for n in doc['nodes']}
    assert len(doc['materials'])==5
    for m in doc['materials']:
        idx=m['pbrMetallicRoughness']['baseColorTexture']['index']
        assert doc['textures'][idx]['source']==0
    stored={}
    for name in ('Body','Gear'):
        primitives=doc['meshes'][raw[name]['mesh']]['primitives']
        assert all(p.get('mode',4)==4 and 'TEXCOORD_0' in p['attributes'] and
                   'TEXCOORD_1' not in p['attributes'] for p in primitives)
        stored[name]=sum(doc['accessors'][p['indices']]['count']//3 for p in primitives)
    log('Indexed triangles in file',stored,sum(stored.values()))
    assert 5000<=sum(stored.values())<=9000
    def near(a,b,tol=.00001):
        return len(a)==len(b) and all(abs(u-v)<tol for u,v in zip(a,b))
    def xyz(p):
        return '('+', '.join(f'{v:.5f}' if abs(v)>.000001 else '0' for v in p)+')'
    hierarchy={'ChinaDroneBomber':None,'Body':'ChinaDroneBomber',
               'Gear':'Body','Exhaust':'Body','Exhaust2':'Body'}
    origins={'ChinaDroneBomber':(0,0,0),'Body':(0,0,0),'Gear':point(GEAR_ORIGIN),
             'Exhaust':point((BOOM,JET_END,JET_Z)),'Exhaust2':point((-BOOM,JET_END,JET_Z))}
    for name,n in raw.items():
        x,y,z=origins[name]
        assert near(n.get('translation',(0,0,0)),(x,z,-y))
        assert near(n.get('rotation',(0,0,0,1)),(0,0,0,1))
        assert near(n.get('scale',(1,1,1)),(1,1,1))
    clear()
    bpy.ops.import_scene.gltf(filepath=str(GLB),merge_vertices=False)
    bpy.context.view_layer.update()
    objects=bpy.context.scene.objects
    assert set(objects.keys())==set(hierarchy.keys())
    pos=[]
    rows=[]
    total=0
    names=set()
    images=set()
    for name,parent in hierarchy.items():
        ob=objects[name]
        actual=ob.parent.name if ob.parent else None
        assert actual==parent
        assert ob.type==('MESH' if name in stored else 'EMPTY')
        loc=ob.matrix_world.translation
        assert near(loc,origins[name])
        assert near(ob.matrix_world.to_euler(),(0,0,0))
        nt=0
        if ob.type=='MESH':
            me=ob.data
            me.calc_loop_triangles()
            nt=len(me.loop_triangles)
            assert nt==stored[name]
            pos.extend(ob.matrix_world@v.co for v in me.vertices)
            assert len(me.uv_layers)==1
            names.update(m.name for m in me.materials)
            images.update(n.image for m in me.materials for n in m.node_tree.nodes if n.type=='TEX_IMAGE')
            log(name,'materials',[m.name for m in me.materials])
        total+=nt
        log(ob.name,ob.type,'parent',actual,nt,'triangles, Blender origin',xyz(loc),
            'glTF origin',xyz(raw[name].get('translation',(0,0,0))),'rotation',xyz(ob.matrix_world.to_euler()))
        rows.append(f'| `{name}` | {ob.type.lower()} | {parent or "—"} | {nt:,} | {xyz(loc)} | {xyz(raw[name].get("translation",(0,0,0)))} |')
    assert total==sum(stored.values())
    low=tuple(map(min,zip(*pos)))
    high=tuple(map(max,zip(*pos)))
    dim=tuple(v-u for u,v in zip(low,high))
    log('Bounds in Blender',xyz(low),'to',xyz(high),'XYZ dimensions',xyz(dim))
    assert near(dim,(2.,1.45,.45),.03)
    assert abs(max(dim)-2.)<.0001 and abs(low[2])<1.e-6
    contact=[p for p in pos if abs(p.z)<1.e-6]
    assert {round(p.x/.141) for p in contact}=={-1,0,1}
    # Check nozzle markers against the two circular outlet rims in the
    # imported mesh, allowing for split vertices along material boundaries.
    for name in ('Exhaust','Exhaust2'):
        center=objects[name].matrix_world.translation
        rim={(round(p.x,6),round(p.z,6)) for p in pos
             if abs(p.y-center.y)<1e-6 and abs((p-center).length-.05)<1e-6}
        assert len(rim)==20
        log(name,'centred in the outlet ring')
    assert set(names)=={s[0] for s in spec}
    log('Materials',sorted(names))
    assert len(images)==1 and tuple(next(iter(images)).size)==(2048,2048)
    log('Shared baked atlas',tuple(next(iter(images)).size))
    share,camo_share=coverage([objects['Body'],objects['Gear']],True)
    log('Verified',total,'triangles. TeamColor share',f'{share:.2%}')
    assert .08<=share<=.12
    assert .35<=camo_share<=.45
    notes=f"""# China Drone Bomber

`drone-bomber.glb` is a static game asset. Blender {bpy.app.version_string} re-imported the file and checked its geometry against the indexed triangles in the GLB.

## Dimensions and hierarchy

- **{total:,} triangles** in total and **{size:,} bytes** ({size/1000000:.3f} MB).
- The wingspan is **{dim[0]:.3f} tiles**, the nose-to-tail length is **{dim[1]:.3f}** and the landed height is **{dim[2]:.3f}**. Set `lengthTiles` to 2.0.
- Blender XYZ bounds run from {xyz(low)} to {xyz(high)}. One Blender unit equals one tile.

| Node | Type | Parent | Triangles | Blender origin XYZ | glTF origin XYZ |
|---|---|---|---:|---|---|
{chr(10).join(rows)}

All transforms have zero rotation and unit scale. The nose faces Blender −Y and glTF +Z. The ground pivot lies under the middle of the central body. All three tires touch Blender Z = 0.

Hide `Gear` as one unit during flight. Its origin is on the transverse line through the main gear mounts. It includes the legs, wheels, trim and open gear doors. The pair of long, closed belly doors is fixed to `Body`. The two unrotated exhaust empties sit at the nozzle exits, left (+X) then right (−X) as viewed facing forward. Both marker positions were checked against the circular rims of the imported mesh. Aft is glTF −Z. No animation, lights or cameras are included.

## Surfaces

- Materials are {", ".join("`"+m[0]+"`" for m in spec)}. The tinted areas are the outer wing panels and the connecting horizontal tailplane.
- **TeamColor covers {share:.2%}** of the visible top silhouette. The olive and brown paint masks cover approximately **{camo_share:.1%}**. A depth buffer samples the imported meshes at 1,000 pixels per tile, counting only the uppermost surface and excluding ground and shadows.
- One UV set and one embedded 2048 × 2048 base-colour JPEG at quality 88. The image occupies {view['byteLength']:,} bytes in bufferView {doc["images"][0]["bufferView"]} and has no URI. All five materials share it.
- The bake includes the angular camouflage, panel seams, dark edge wear, intake shading, exhaust deposits, faint vent streaks and underside dust. Roughness and metalness are material constants.

## Reproduction

Run the first command to build from an empty scene, bake, export, re-import, validate and render. The second command independently checks the saved asset in a fresh Blender process.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python-exit-code 1 --python build.py -- --verify
```

Both orthographic previews use the imported game asset with a temporary sunlit desert floor. The front three-quarter camera looks down 50°. The second camera looks straight down.

## Limitations

The overhead views largely conceal the chin sensor, wheels and closed underside doors. The optional roughness texture is omitted. The colour bake succeeded and no required part was skipped.
"""
    NOTES.write_text(notes,encoding='utf-8')

if __name__=='__main__':
    flags=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if '--verify' not in flags and '--preview' not in flags:
        build()
    verify()
    if '--verify' not in flags:
        preview()
