"""China Strike Drone. Run with Blender 5.3.1 in background mode.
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
GLB = HERE / 'strike-drone.glb'
NOTES = HERE / 'NOTES.md'
START = time.time()
def log(*args):
    print('[%5.1fs]' % (time.time()-START), *args, flush=True)

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def point(v):
    return (v[0]*.001, (v[1]-625)*.001, v[2]*.001)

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

# Body profiles: longitudinal station, core half-width, shoulder extension,
# waterline, crown and keel. The widening shoulders fade into the wing roots.
stations = [
 (0,1.5,0,103,105,101),(16,12,0,104,114,94),(51,27,0,106,130,84),
 (97,42,0,108,146,72),(154,56,1,110,157,62),(212,67,2,112,161,55),
 (264,73,5,114,161,51),(307,78,10,116,159,48),(353,83,19,118,163,46),
 (401,88,43,120,174,44),(454,93,61,122,185,44),(536,97,68,123,197,45),
 (624,98,64,124,202,46),(692,97,54,124,203,47),(738,95,38,124,201,49),
 (786,92,24,124,199,51),(850,88,16,125,197,53),(906,85,14,125,196,54),
 (965,81,14,125,195,55),(1018,78,13,125,194,56),(1073,74,9,125,193,57),
 (1110,71,4,125,192,58),(1140,68,0,125,191,59),(1160,66,0,125,190,60)]
def hull():
    rows=[]
    for y,r,extra,zc,zt,zb in stations:
        row=[]
        for i in range(24):
            a=tau*i/24
            c,s=cos(a),sin(a)
            section = .89+.11*ease((y-1020)/120)
            x=r*power(c,section)+extra*c**9
            z=zc+(zt-zc if s>0 else zc-zb)*power(s,1.02)
            row.append((x,y,z))
        rows.append(row)
    loft(rows,'shell')
    # Hollow intake with a rolled forelip. The opening leans back so that
    # the dark inside of the scoop can also be read from directly overhead.
    def scoop(y,z,w,h,rake):
        return [(x, y+rake*(zz-z)/h, zz) for x,_,zz in oval(0,y,z,w,h,20,.69)]
    rows=[scoop(*row) for row in [
        (408,184,40,13,8),(360,184,50,19,20),(326,183,54,21.5,24),
        (319,183,55,22,25),(319,183,59,25,25),(324,183,63,28.5,25),
        (338,183,67,32,23),(371,183,71,36,18),(421,180,75,43,10),
        (478,174,77,47,4),(539,167,77,48,0),(588,162,75,46,0),
        (628,159,70,43,0),(652,154,64,41,0)]]
    loft(rows,'inlet',lambda k,i: DARK if k<3 else METAL if k==3 else PAINT,
         ends=(DARK,PAINT))
    # Narrow, tilted chin aperture and a dark inset surround.
    def bezel(xr,rad,y,z):
        return [(xr*xx,y-.65*rad*zz,z+.76*rad*zz)
                for xx,zz in [(1,0),(.54,.82),(0,1),(-.54,.82),(-1,0),
                              (-.56,-.84),(0,-1),(.56,-.84)]]
    # As the rings progress aft and upward the window faces down and forward.
    loft([bezel(*r) for r in [(20,17,53,77),(22,19,54,78),(26,23,55,79),
                              (28,24,62,84),(28,20,83,87)]],
         'eye',lambda k,i: METAL if k==1 else DARK, smooth=False,ends=(GLASS,DARK))
    # Low data-link blister with a close-fitting metal foot.
    loft([vertical(0,y,z,a,b,16,.78) for y,z,a,b in [
        (662,193,35,61),(662,203,34,60),(662,204,31,57),
        (663,210,28,51),(664,214,19,39),(665,215,11,23)]],
         'link',lambda k,i: METAL if k==0 else PAINT, reverse=True,ends=(METAL,PAINT))
    loft([vertical(0,y,z,r,w,10) for y,z,r,w in [
         (822,193,9,17),(822,201,8,15),(824,205,5,10),(825,209,3,5)]],
         'mast',METAL,reverse=True)
    loft([vertical(0,825,207,2.2,3,7),vertical(0,846,266,.98,1.2,7)],'mast',DARK,reverse=True)
    # Nacelle shoulder louvers, just above the tail root.
    for s in (-1,1):
        for j in range(5):
            y=771+j*12
            x=49
            # Sink the louver skirt into the curve of the shoulder. Leave
            # the bevel at its original height above the painted surface.
            z=182.5-j*.51
            coords=[(s*(x+u),y+v,z-.45*u+.035*v)
                    for u,v in [(-11,-3),(10,-1),(10,5),(-11,4)]]
            prism(coords,(s*1,0,11),'gill',DARK)

# Cross-section runs over the upper surface then returns along the underside.
foil=[(0,0),(.019,.53),(.069,.82),(.19,.987),(.34,1),(.60,.76),(.8,.45),
      (1,.084),(1,-.084),(.77,-.36),(.43,-.67),(.18,-.73),(.058,-.55),(.016,-.31)]
def wing_bounds(x):
    return 294+.7*x,720+.174*x

def tail_bounds(u):
    return 825+1.51*u,1128+.606*u

def planes():
    for s in (-1,1):
        rows=[]
        for x,h in [(78,39),(110,33),(154,24),(216,18),(330,13.7),
                    (470,10.2),(520,8.7),(525,7.2)]:
            le,te=wing_bounds(x)
            rows.append([(s*x,mix(le,te,t),122+.034*(x-78)+h*f) for t,f in foil])
        loft(rows,'wing',lambda k,i: TEAM if k>=5 else PAINT,reverse=s<0,ends=(PAINT,TEAM))
        # Outboard ruddervators are one solid team-colour panel per fin.
        rows=[]
        for u,h in [(47,15),(72,12),(105,9.4),(129,7.5),(186,5.7),(189,4.7)]:
            le,te=tail_bounds(u)
            rows.append([(s*(u-h*f*.7071),mix(le,te,t),98+u+h*f*.7071) for t,f in foil])
        loft(rows,'tail',lambda k,i: TEAM if k>=2 else PAINT,reverse=s<0,ends=(PAINT,TEAM))
        # Short swept root saddles and pairs of fairings at the wing trailing edge.
        loft([oval(s*x,y,z,rx,rz,10) for x,y,z,rx,rz in [
             (68,876,148,4,5),(73,931,151,18,19),(78,992,154,22,22),
             (80,1075,155,21,17),(80,1140,154,12,9),(80,1163,153,3,3)]],'saddle')
        for x in (192,397):
            te=wing_bounds(x)[1]
            z=122+.034*(x-78)
            loft([oval(x*s,te+dy,z+dz,w,h,8) for dy,dz,w,h in [
                (-104,-8,3,4),(-71,-9,9,9),(-26,-7,8,8),(5,-5,6,6),(23,-3,2,3)]],'hinge')

def nozzle():
    # Thin drawn rim, fluted sleeve, recessed dark end. Nozzle centre stays on z=125.
    outline=[(1142,64),(1151,67),(1161,67),(1164,63),(1171,63),(1173,64),
             (1186,63),(1190,61),(1194,60),(1235,54),(1248,52),(1250,51),
             (1250,47),(1245,46),(1213,44),(1184,39)]
    rows=[oval(0,y,125,r,r,24) for y,r in outline]
    def finish(k,i):
        return (METAL if k in (1,2,5,7,11) or (k in (8,9) and i%2==0) else DARK)
    loft(rows,'jet',finish,smooth=False,ends=(DARK,DARK))

def runners():
    # Three small skid pads share the z=0 plane.
    for x,y,h in [(0,164,74),(-109,593,117),(109,593,117)]:
        loft([chamfer(x,y+dy,z,w,l,c) for z,dy,w,l,c in [
            (0,3,10,34,4),(6,1,12,41,6),(11,0,12,42,6),(13,0,10,39,5),
            (28,0,9,26,4),(h-14,-4,12,41,8),(h,-7,16,58,9)]],
            'shoe',lambda k,i: DARK if k<2 else METAL if k in (2,3) else PAINT,
            reverse=True,ends=(DARK,PAINT),smooth=False)

def stores():
    # Fixed, low-poly game pieces, part of the same static mesh as the wing.
    for x in (-271,0,271):
        root = (x==0)
        y=347 if not root else 381
        z=65 if not root else 25.5
        loft([chamfer(x,y+dy,zz,w,l,c) for zz,dy,w,l,c in [
           (z+13,259,11,89,5),(z+23,257,12,92,5),(z+26,257,10,91,5),
           (68 if root else 125,278,15,108,8)]],
           'rail',lambda k,i: METAL if k<2 else PAINT,reverse=True,smooth=False,
           ends=(METAL,PAINT))
        profile=[(0,3),(9,8),(31,14),(51,17.5),(63,18),(69,18),(91,18),
                 (302,18),(309,18),(362,17.8),(375,15.5),(377,12)]
        loft([oval(x,y+dy,z,r,r,10) for dy,r in profile],
             'store',lambda k,i: DARK if k<2 else METAL if k in (4,8,10) else PAINT,
             ends=(DARK,DARK))
        for k in range(4):
            a=pi*.5*k+pi*.25
            d=(cos(a),sin(a))
            h=31 if root else 40
            p=[(x+u*d[0]-1.35*d[1],y+t,z+u*d[1]+1.35*d[0]) for u,t in
               [(14,297),(h,339),(h,370),(14,363)]]
            prism(p,(2.7*d[1],0,-2.7*d[0]),'vane',METAL)
        if not root:
            for s in (-1,1):
                p=[(x+d*s,y+t,z-1.1) for d,t in [(14,89),(31,117),(31,129),(14,127)]]
                prism(p,(0,0,2.2),'vane',PAINT)

def model():
    for fun in (hull,planes,nozzle,runners,stores):
        fun()
        log(fun.__name__,sum(len(f)-2 for f in F),'triangles so far')
    root=link('ChinaStrikeDrone')
    body=link('Body',bpy.data.meshes.new('Body'),root)
    exhaust=link('Exhaust',None,body,point((0,1250,125)))
    root.empty_display_size=.05
    exhaust.empty_display_size=.028
    me=body.data
    me.from_pydata(V,[],F)
    me.update()
    assert not me.validate()
    for name,rough,metal in spec:
        m=bpy.data.materials.new(name)
        m.use_nodes=True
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
    return body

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

def coverage(obj, measure_paint=False, scale=1000):
    """Z-buffer the imported geometry from above. Only the nearest material counts."""
    w,h=int(1.08*scale),int(1.28*scale)
    depth=array('f',[-2.])* (w*h)
    ids=bytearray(w*h)
    names=[m.name for m in obj.data.materials]
    me=obj.data
    me.calc_loop_triangles()
    pos=[(v.co.x*scale+w/2,v.co.y*scale+h/2,v.co.z) for v in me.vertices]
    for tri in me.loop_triangles:
        a,b,c=[pos[k] for k in tri.vertices]
        ma=tri.material_index+1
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
        cov=sum(camo(((i%w+.5-w/2)*1000/scale),((i//w+.5-h/2)*1000/scale+625),depth[i]*1000)[1]
                for i,a in enumerate(ids) if a==code)
        log('Camo / silhouette',cov/total,'camo / paint',cov/ids.count(code))
    return counts['TeamColor']

def setup_ground(scene):
    # Render-only ground and sparse chips, all created after GLB export.
    bpy.ops.mesh.primitive_plane_add(size=20,location=(0,0,-.00005))
    plane=bpy.context.object
    mat=bpy.data.materials.new('Desert')
    mat.use_nodes=True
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
    for i in range(200):
        x,y=rng.uniform(-1.,1.),rng.uniform(-1.,1.)
        if abs(x)<.16 and abs(y)<.65: continue
        r=.0006+.0055*rng.random()**3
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
    world.use_nodes=True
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
            cam.location=(0,0,3)
            cam.rotation_euler=(0,0,pi)
            cam.data.ortho_scale=1.46
            scene.render.resolution_x,scene.render.resolution_y=1248,1352
        else:
            bearing=radians(49)
            elevation=radians(50)
            rel=Vector((cos(elevation)*sin(bearing),-cos(elevation)*cos(bearing),sin(elevation)))
            cam.location=Vector((0,.05,.107))+rel*3.
            cam.rotation_euler=(-rel).to_track_quat('-Z','Y').to_euler()
            cam.data.ortho_scale=1.49
            scene.render.resolution_x,scene.render.resolution_y=1352,1092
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
    bpy.ops.uv.smart_project(angle_limit=radians(64),island_margin=.0025,
                             margin_method='ADD',area_weight=.22,scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    me.calc_loop_triangles()
    log('UV layout',me.uv_layers.active.name,len(me.loop_triangles))

# Hand-drawn masks in aircraft space. Displacing the sample point before
# measuring distance to the polygon gives a softly sprayed angular border.
masks=[
 (0,[(-112,195),(-37,174),(1,126),(81,108),(28,200),(-8,212),(-36,281),(-90,267)]),
 (1,[(15,259),(98,212),(141,339),(201,397),(120,467),(73,422),(51,357),(-6,346)]),
 (0,[(-189,318),(-111,379),(-95,426),(-14,493),(-50,561),(-143,531),
     (-201,562),(-302,537),(-270,433)]),
 (1,[(-536,601),(-394,526),(-380,573),(-317,623),(-205,630),(-243,691),
     (-357,714),(-384,763),(-492,721)]),
 (0,[(202,390),(309,490),(307,559),(233,641),(201,711),(111,667),(127,584),
     (178,535)]),
 (1,[(517,527),(523,699),(432,680),(410,708),(302,713),(339,621),(391,608),(409,548)]),
 (0,[(-258,806),(-183,702),(-102,690),(-37,628),(3,650),(16,735),(-42,784),
     (-130,797),(-157,851)]),
 (1,[(-93,888),(-28,813),(66,795),(114,729),(167,779),(93,881),(17,897),(-21,929),(-77,934)]),
 (0,[(67,914),(126,980),(170,1130),(92,1100),(51,1060),(-26,1048),(-62,1002),(18,982)]),
 (1,[(-197,1113),(-122,1047),(-75,1057),(-26,1138),(-84,1190),(-190,1181)])]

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
    x+=.169*(z-140)+4*noise(x*.028,y*.028)+1.9*noise(x*.12,y*.12)
    y+=.092*(z-140)+3.5*noise(x*.041+18,y*.041)+1.8*noise(x*.102,y*.092)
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
    def line(self,points,width=1.22,depth=.48):
        for i,j,a,b,m in segments(points):
            pad=6+width
            for x in range(floor((i+min(a,0)-pad)/24),floor((i+max(a,0)+pad)/24)+1):
                for y in range(floor((j+min(b,0)-pad)/24),floor((j+max(b,0)+pad)/24)+1):
                    self.grid[x,y].append((i,j,a,b,m,width,depth))
    def dot(self,x,y,r=1.5):
        self.line([(x-.28,y),(x+.28,y)],r*2,.71)
    def hatch(self,x,y,w,h,c=5,depth=.58,pins=True):
        corners=[v[:2] for v in chamfer(x,y,0,w*.5,h*.5,c)]
        self.line(corners+[corners[0]],1.42,depth)
        if pins:
            for sx in (-1,1):
                for sy in (-1,1):
                    self.dot(x+sx*(w*.5-5),y+sy*(h*.5-5),1.18)
    def circle(self,x,y,r,w=1.4):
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

skin,wing,fin,duct = Scribe(),Scribe(),Scribe(),Scribe()
def draw_panels():
    for y in (95,236,310,459,599,744,868,963,1080,1131):
        k=5 if y in (236,744,963) else 0
        skin.line([(-166,y-k),(-66,y-k),(-51,y+k),(51,y+k),(66,y-k),(166,y-k)],1.6 if y in (95,1131) else 1.2)
    for s in (-1,1):
        skin.line([(s*x,y) for x,y in [(22,95),(38,211),(45,236),(45,293),(60,315),
                (78,459),(92,599),(84,744),(70,800),(68,868),(67,963),(54,1080),(51,1131)]])
        skin.line([(s*x,y) for x,y in [(88,353),(106,438),(117,484),(116,682),(96,741),(85,754)]])
        skin.hatch(s*46,794,33,86,4,.52,False)
        skin.hatch(s*36,916,41,62,5)
        skin.hatch(s*102,551,25,70,4,.38,False)
        skin.line([(s*25,963),(s*25,1060),(s*32,1080)])
        duct.line([(s*44,355),(s*54,405),(s*56,497),(s*45,596)])
        for t in range(5):
            skin.dot(s*45,1091+t*8,1.1)
    skin.hatch(0,174,40,66,8,.475)
    skin.hatch(0,775,38,38,5,.44,False)
    skin.circle(-14,1016,16)
    skin.circle(-14,1016,11,.94)
    for y in (404,487,568):
        duct.line([(-85,y-8),(-50,y-8),(-38,y),(38,y),(50,y-8),(85,y-8)],1.05,.41)
    duct.hatch(0,445,51,56,7,.42)
    duct.hatch(23,524,29,41,4,.38,False)
    # Real silhouettes of the control surfaces are resolved with darker, wider seams.
    for x in (163,309,470):
        le,te=wing_bounds(x)
        wing.line([(x,le),(x,te)],1.45)
    for x0,x1 in [(164,307),(311,464)]:
        a,b=wing_bounds(x0)[1],wing_bounds(x1)[1]
        wing.line([(x0,a),(x0,a-50),(x0+7,a-56),(x1-5,b-41),(x1,b-36),(x1,b)],2.75,.79)
        for x in (x0+25,x1-24):
            y=wing_bounds(x)[1]-56+15*(x-x0)/(x1-x0)
            wing.line([(x-5,y),(x-5,y+6),(x+5,y+8),(x+5,y+2)],1.7,.65)
    wing.line([(98,294+.7*98+37),(311,294+.7*311+28),(525,294+.7*525+17)],1.46)
    wing.line([(114,523),(168,564),(272,615),(309,619),(470,707),(525,738)],1.04,.41)
    wing.line([(113,679),(163,692)],2.15)
    wing.line([(508,651),(508,807)],1.1,.31)
    wing.hatch(200,513,43,46,6)
    wing.hatch(274,668,37,23,4,.48,False)
    wing.hatch(353,697,46,24,4,.44,False)
    wing.circle(241,574,12)
    wing.circle(241,574,7,1.)
    for x in (181,197,221,247,264,285,332,351,376,397,417,438,455,488):
        wing.dot(x,wing_bounds(x)[0]+45-.047*x,1.06)
    fin.line([(57,933),(105,1003),(190,1125)])
    fin.line([(105,983),(105,1194)],1.7)
    fin.line([(90,1184),(90,1126),(96,1122),(172,1186),(177,1193),(177,1237)],2.42,.76)
    fin.hatch(124,1095,21,34,4,.42,False)
    for x in range(115,176,16):
        fin.dot(x,tail_bounds(x)[1]-16,1.3)

def shade(tag,m,x,y,z,nz):
    """Bake albedo only. The sun and its shadows belong to the scene."""
    u=abs(x)
    broad=noise(x*.018+z*.011,y*.018)
    fleck=noise(x*.266,y*.266+z*.13)
    dry=noise(.083*x+z*.034,.078*y)
    drag=noise(.14*x+.05*z,.013*y)
    mottling=broad*.045+dry*.035+fleck*.039+drag*.018
    lower=clamp(.38-.5*nz+.003*(120-z))
    dust=.022+.071*lower+.018*dry+.013*fleck
    shade=1.+mottling-.09*lower
    edge=0.
    ink=0.
    if m==TEAM:
        rgb=(154,154,154)
    elif m==GLASS:
        rgb=(15,48,52)
        shade+=.24*(z-77)/15.
        dust=0.
    elif m==METAL:
        rgb=(81,78,71) if tag!='jet' else (70,66,60)
        shade+=.09*drag
    elif m==DARK:
        rgb=(42,43,42)
        if tag=='inlet':
            shade*=.38+.62*clamp((360-y+(z-183)*1.1)/41.)
            dust*=.1
        if tag=='gill':
            shade*=.62
        if tag=='jet' and hypot(x,z-125)<46.5:
            shade*=.31
            dust*=.1
    elif tag in ('store','rail','vane'):
        rgb=(174,167,150)
    else:
        kind,f=camo(x,y,z)
        target=((78,81,56),(90,70,50))[kind]
        rgb=tuple(mix(a,b,f) for a,b in zip((168,160,140),target))
    if tag=='shell':
        ink=skin.get(x,y)
        edge=.13*clamp(1-y/60.)
        # Slightly different paint along the curved nose cap and engine cowling.
        if y<95: shade*=.94
        if y>1080:
            edge+=.26*ease((y-1080+13*drag)/86)
        if y>1131: shade*=.89
        if 768<y<930 and z>150:
            streak=clamp(1.-abs(u-49.)/18)*clamp((y-768)/49)*clamp((930-y)/103)
            edge+=streak*(.29+.135*drag)
        if 596<y<726 and z>180:
            q=hypot(x/34,(y-662)/60)
            edge+=.26*clamp(1.-abs(q-1)*4.)
        if 237<y<351 and u<64:
            edge+=.31*ease((y-239)/90)*clamp((65-u)/14)*clamp((z-129)/14)
        if 362<y<740:
            edge+=.12*clamp(1.-abs(u-83)/32)
    elif tag=='inlet':
        ink=duct.get(x,y)
        v=y-319-.98*(z-183)
        edge=.29*clamp(1-v/22)
        if 404<y<487 and u<39: shade*=.97
    elif tag in ('wing','tail'):
        if tag=='wing':
            le,te=wing_bounds(u)
            ink=wing.get(u,y)
            edge=.18*clamp((u-518)/7)
            if u<158: edge+=.17*clamp((158-u)/35)
            if 163<u<464 and y>te-56+(u%155)*.096: shade*=.946
        else:
            f=(u+z-98)*.5
            le,te=tail_bounds(f)
            ink=fin.get(f,y)
            edge=.13*clamp((f-184)/5)
            if f<90: edge+=.22*clamp((90-f)/20)
            if 90<f<177 and y>1125+(f-90)*.74: shade*=.93
        edge+=.24*exp(-max(y-le,0)/8.)+.14*exp(-max(te-y,0)/5.)
    elif tag=='jet':
        edge=.31*ease((y-1184)/65)+.08*drag
        if 1193<y<1248:
            a=abs((atan2(z-125,x)*24/tau+.5)%1-.5)
            ink=.55*clamp(1.-a*7.)
    elif tag=='store':
        f=y-(381 if u<100 else 347)
        ink=.47*clamp(1.-min(abs(f-k) for k in (51,93,240,296,358))/2.6)
        shade*=.95 if f>297 else 1.
    elif tag=='link':
        shade*=1.024
        edge=.12*clamp((208-z)/5.)
    elif tag=='shoe':
        edge=.31*clamp(1.-z/77)
        dust*=1.5
    shade*= (1-edge*(.90+.16*dry+.16*fleck))*(1-ink)
    return tuple(clamp(mix(channel*shade,d,dust)/255.) for channel,d in zip(rgb,(163,141,116)))

def bake(body):
    """Software texture bake in Blender. Evaluate the brushwork in 3D, sample
    short-range ambient dirt, and bleed texels out into the UV gutters."""
    from collections import deque
    draw_panels()
    me=body.data
    size=1024
    count=size*size
    pixels=array('f',[.39,.37,.32,1.])*count
    filled=bytearray(count)
    uv=[tuple(c*size for c in t.uv) for t in me.uv_layers.active.data]
    coords=[Vector((p.co.x*1000,p.co.y*1000+625,p.co.z*1000)) for p in me.vertices]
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
    image=bpy.data.images.new('StrikeDrone_Albedo',width=size,height=size,alpha=False,float_buffer=False)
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
    body=model()
    unwrap(body)
    bake(body)
    export()

def verify():
    """Inspect the file, then reload it with the stock importer in an empty scene."""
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
        log('Image',i, image['mimeType'],'bufferView',image['bufferView'],'no uri')
    assert not doc.get('animations') and not doc.get('cameras')
    assert 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    assert len(doc['nodes'])==3 and len(doc['meshes'])==1
    raw={n['name']:n for n in doc['nodes']}
    assert len(doc['materials'])<=5
    for m in doc['materials']:
        idx=m['pbrMetallicRoughness']['baseColorTexture']['index']
        assert doc['textures'][idx]['source']==0
    primitives=doc['meshes'][0]['primitives']
    assert all(p.get('mode',4)==4 and 'TEXCOORD_0' in p['attributes'] and
               'TEXCOORD_1' not in p['attributes'] for p in primitives)
    stored=sum(doc['accessors'][p['indices']]['count']//3 for p in primitives)
    log('Indexed triangles in file',stored)
    assert 3000<=stored<=6000
    def near(a,b,tol=.00001):
        return len(a)==len(b) and all(abs(u-v)<tol for u,v in zip(a,b))
    assert near(raw['Exhaust']['translation'],(0,.125,-.625))
    for n in raw.values():
        assert near(n.get('rotation',(0,0,0,1)),(0,0,0,1))
    clear()
    bpy.ops.import_scene.gltf(filepath=str(GLB),merge_vertices=False)
    bpy.context.view_layer.update()
    hierarchy={'ChinaStrikeDrone':None,'Body':'ChinaStrikeDrone','Exhaust':'Body'}
    objects=bpy.context.scene.objects
    assert set(objects.keys())==set(hierarchy.keys())
    pos=[]
    rows=[]
    def xyz(p):
        return '('+', '.join(f'{v:.5f}' for v in p)+')'
    total=0
    for name,parent in hierarchy.items():
        ob=objects[name]
        actual=ob.parent.name if ob.parent else None
        assert actual==parent
        assert ob.type==('MESH' if name=='Body' else 'EMPTY')
        loc=ob.matrix_world.translation
        assert near(loc,(0,.625,.125) if name=='Exhaust' else (0,0,0))
        assert near(ob.matrix_world.to_euler(),(0,0,0))
        nt=0
        if ob.type=='MESH':
            me=ob.data
            me.calc_loop_triangles()
            nt=len(me.loop_triangles)
            pos.extend(ob.matrix_world@v.co for v in me.vertices)
            assert len(me.uv_layers)==1
        total+=nt
        log(ob.name,ob.type,'parent',actual,nt,'triangles, origin',xyz(loc),'rotation',xyz(ob.matrix_world.to_euler()))
        rows.append(f'| `{name}` | {ob.type.lower()} | {parent or "—"} | {nt:,} | {xyz(loc)} |')
    assert total==stored
    low=tuple(map(min,zip(*pos)))
    high=tuple(map(max,zip(*pos)))
    dim=tuple(v-u for u,v in zip(low,high))
    log('Bounds in Blender',xyz(low),'to',xyz(high),'XYZ dimensions',xyz(dim))
    assert near(dim,(1.05,1.25,.28),.03)
    assert abs(max(dim)-1.25)<.0001 and abs(low[2])<1.e-6
    contact=[p for p in pos if abs(p.z)<1.e-6]
    assert {round(p.x/.109) for p in contact}=={-1,0,1}
    body=objects['Body']
    names=[m.name for m in body.data.materials]
    assert set(names)=={s[0] for s in spec}
    log('Materials',names)
    images={n.image for m in body.data.materials for n in m.node_tree.nodes if n.type=='TEX_IMAGE'}
    assert len(images)==1 and tuple(next(iter(images)).size)==(1024,1024)
    share=coverage(body)
    assert .08<=share<=.12
    log('Verified',total,'triangles. TeamColor share',f'{share:.2%}')
    notes=f"""# China Strike Drone

`strike-drone.glb` is a static game asset. The figures below come from the exported file and Blender's glTF importer.

## Geometry

- **{total:,} triangles** in total. The indexed GLB count matches the imported mesh.
- **{dim[1]:.3f} tiles long × {dim[0]:.3f} wide × {dim[2]:.3f} high**. One Blender unit equals one game tile.
- Blender XYZ bounds run from {xyz(low)} to {xyz(high)}.
- **{size:,} bytes** ({size/1000000:.3f} MB).

| Node | Type | Parent | Triangles | Blender origin XYZ in tiles |
|---|---|---|---:|---|
{chr(10).join(rows)}

All node rotations are zero. The nose points along Blender −Y and glTF +Z. The ground pivot is below the fuselage midpoint. The three skid pads touch Z = 0. The nozzle exit empty is at glTF (0, 0.125, −0.625), facing aft along the model's −Z direction with no local rotation.

The three missile models, skids, fins and all remaining visible parts are fixed in `Body`. There are no moving pivots, animation tracks, cameras or lights in the GLB.

## Surface

- Materials are {", ".join("`"+m+"`" for m in names)}.
- **TeamColor covers {share:.2%}** of the visible overhead silhouette. A depth buffer counts only the frontmost material at each occupied pixel, excluding shadows and ground. The grey panels run across the two wingtips and the outboard portions of both V-tail fins.
- One UV set and one embedded 1024 × 1024 base-colour JPEG, exported at quality 88. The image uses bufferView {doc["images"][0]["bufferView"]} and has no URI. All five materials sample the same atlas.
- Panel edges, angular camouflage, grime and soot are baked into the colour texture. Roughness and metalness use per-material constants. No flat-colour fallback was needed.

## Reproduction

Run these commands in this folder. The first builds, exports, reimports and renders both previews. The second checks the file independently in a fresh Blender process.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python-exit-code 1 --python build.py -- --verify
```

The 50° front three-quarter and overhead orthographic previews use the imported asset on a temporary sunlit desert surface. No external textures, add-ons or source models are needed.

## Limitations

The belly missile and chin window are mostly hidden from overhead by design. The optional roughness map is omitted. No required deliverable was skipped.
"""
    NOTES.write_text(notes,encoding='utf-8')

if __name__=='__main__':
    flags=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if '--verify' not in flags and '--preview' not in flags:
        build()
    verify()
    if '--verify' not in flags:
        preview()
