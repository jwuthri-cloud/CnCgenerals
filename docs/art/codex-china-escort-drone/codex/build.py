"""China Escort Drone. Run with Blender 5.3.1 in background mode.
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
GLB = HERE / 'escort-drone.glb'
NOTES = HERE / 'NOTES.md'
START = time.time()
def log(*args):
    print('[%5.1fs]' % (time.time()-START), *args, flush=True)

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def point(v):
    return (v[0]*.001, (v[1]-525)*.001, v[2]*.001)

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

# The entire delta is a single continuous skin, from tip to tip. Shared
# vertices run down the centreline and along both wing roots. Cross sections
# close at a knife edge. Coordinates are in thousandths of a game tile.
def wing_bounds(x):
    return 316+1.426*(x-103), 917-.27*(x-103)

# Fractions of root chord, section camber and root crown / keel thickness.
# The long, low fairing swells behind the nose and tapers into a circular cuff.
foil=[(0,0,58,43),(.012,.365,59,44),(.036,.625,61,45),(.082,.802,64,48),
      (.154,.935,66,50),(.255,1,68,52),(.37,.982,69,55),(.497,.893,69,57),
      (.623,.738,67,58),(.735,.565,65,58),(.836,.375,62,58),
      (.928,.194,59,57),(1,0,56,55)]
# y, width, waterline, thickness above and below, outer half depth, blend
front=[(0,.90,82,.83,.83,0,0),(21,7,84,8,8,0,0),
       (58,18.8,87,18,17,0,0),(104,31,90,29,26,0,0),
       (159,43,93,39,33,0,.04),(213,55,95,47,37,0,.14),
       (254,68,96,52,39,0,.3),(286,83,97,55,41,0,.48)]
roots=[(316+601*t,103,97,a,b,24*f,min(.65+4*t,1.,.62+(1-t)*4))
       for t,f,a,b in foil]
aft=[(931,88,97,55,54,0,.48),(945,72,97,54,53,0,.26),
     (961,58,97,53,53,0,.07),(978,52,97,52,52,0,0)]
stations=front+roots+aft

def section(row,r,side):
    y,w,zc,hi,lo,e,blend=row
    amp=hi if side==1 else lo
    edge=e if side==1 else e*.73
    f=max(0,1.-r*r)
    depth=edge+(amp-edge)*mix(sqrt(f),f**1.72,blend)
    return zc+side*depth

def crown(x,y):
    # Height on the dorsal surface, for fitting vents and the spine fittings.
    for a,b in zip(stations,stations[1:]):
        if a[0]<=y<=b[0]:
            return mix(section(a,x/a[1],1),section(b,x/b[1],1),(y-a[0])/(b[0]-a[0]))
    raise ValueError(y)

skinverts={}
def common(v):
    k=tuple(round(a,5) for a in v)
    if k not in skinverts:
        skinverts[k]=vertex(v)
    return skinverts[k]

def patch(coords,tag,mat=PAINT,flip=False):
    idx=list(dict.fromkeys(common(p) for p in coords))
    if len(idx)>=3:
        face(idx,mat,tag,True,flip)

# This diagonal cuts one solid grey triangle from each outer wing.
TIP_START=275.
TIP_END=364.
def seam_y(x):
    return mix(wing_bounds(TIP_START)[1],wing_bounds(TIP_END)[0],
               (x-TIP_START)/(TIP_END-TIP_START))

def tip_patch(poly,flip):
    def test(p): return p[1]-seam_y(abs(p[0]))
    for sign,material in ((1,TEAM),(-1,PAINT)):
        clipped=[]
        for a,b in zip(poly,poly[1:]+poly[:1]):
            u,v=sign*test(a),sign*test(b)
            if u>=-1.e-6:
                clipped.append(a)
            if (u>1.e-6 and v< -1.e-6) or (v>1.e-6 and u< -1.e-6):
                clipped.append(tuple(mix(p,q,u/(u-v)) for p,q in zip(a,b)))
        patch(clipped,'wing',material,flip)

def delta():
    # Chordwise and spanwise grids have identical knots at their junction.
    rr=[0,.259,.50,.7071,.866,.9659258,1.]
    spans=[(103,24),(126,20.4),(163,16.5),(212,14),
           (TIP_START,11.55),(320,9.8),(TIP_END,7.45)]
    for s in (-1,1):
        for side in (-1,1):
            flip=s!=side
            grid=[[(s*r*row[1],row[0],section(row,r,side)) for r in rr] for row in stations]
            for a,b in zip(grid,grid[1:]):
                for j in range(len(rr)-1):
                    patch([a[j],a[j+1],b[j+1],b[j]],'shell',flip=flip)
            for row,sign in ((grid[0],1),(grid[-1],-1)):
                centre=(0,row[0][1],82 if sign==1 else 97)
                for a,b in zip(row,row[1:]):
                    patch([centre,a,b],'cap',flip=(s*side==sign))
            wing=[]
            for x,h in spans:
                le,te=wing_bounds(x)
                z=97+.012*(x-103)
                wing.append([(s*x,mix(le,te,t),z+h*f*(1 if side==1 else -.73))
                             for t,f,_,_ in foil])
            for a,b in zip(wing,wing[1:]):
                for j in range(len(foil)-1):
                    p=[a[j],b[j],b[j+1],a[j+1]]
                    if abs(a[0][0])>=TIP_START:
                        tip_patch(p,flip)
                    else:
                        patch(p,'wing',flip=flip)
            # The narrow tip edge is seated inside a short dark launch rail.
            edge=wing[-1]
            for a,b in zip(edge,edge[1:]):
                z=97+.012*(TIP_END-103)
                patch([a,(a[0],a[1],z),(b[0],b[1],z),b],'rail',METAL,flip)

def fittings():
    # Faceted chin mouth. The rolled lip turns back inside the dark recess.
    outline=[(1,.52),(.82,1),(-.82,1),(-1,.52),(-.80,-.65),(-.54,-1),
             (.54,-1),(.80,-.65)]
    def chin(y,z,w,h,rake):
        return [(a*w,y-rake*b,z+b*h) for a,b in outline]
    loft([chin(*row) for row in [
       (289,38,33,13,5),(243,36,40,16,11),(229,36,41.5,17,13),
       (229,36,44,19,13),(233,36,47,22,13),(247,40,50,26,12),
       (298,43,55,29,9),(368,50,57,31,6),(453,56,51,26,0),(526,59,38,19,0)]],
       'inlet',lambda k,i: DARK if k<2 else METAL if k==2 else PAINT,ends=(DARK,PAINT))
    # Small faceted ball and a single dark blue-green face under the nose.
    def eye(d,r):
        return [(r*cos(tau*i/10),74+.8*d-.6*r*sin(tau*i/10),
                64+.6*d+.8*r*sin(tau*i/10)) for i in range(10)]
    loft([eye(d,r) for d,r in [(-16,9),(-13,13),(-12,14.2),(-8,16.5),
                               (0,18),(13,16),(22,11)]],
         'eye',lambda k,i: GLASS if k==0 else METAL if k==1 else DARK,ends=(GLASS,DARK))
    # A shallow oval radome inset into the upper skin. It has a narrow gasket.
    def inset(a,b,d):
        return [(x,y,crown(x,y)+d) for x,y,z in vertical(0,449,0,a,b,14,.83)]
    loft([inset(31,51,-5),inset(30.5,50,1.),inset(28,48,2.4),
          vertical(0,449,169.5,23,41,14,.83),vertical(0,449,172,14,28,14,.83)],
        'link',lambda k,i: METAL if k==0 else PAINT,reverse=True,ends=(METAL,PAINT))
    loft([vertical(0,y,z,r,l,8) for y,z,r,l in [
        (684,157,8,15),(684,166,8,13),(685,171,4,8)]],'mast',METAL,reverse=True)
    loft([vertical(0,685,168,2,2.5,6),vertical(0,704,214,.85,1.,6)],
          'mast',DARK,reverse=True)
    # Paired rows of raked, low-profile shoulder vents.
    for s in (-1,1):
        for j in range(5):
            y=593+11*j
            p=[(s*x,v,crown(x,v)-4.4) for x,v in
               [(32,y),(53,y+5),(53,y+10),(32,y+6)]]
            prism(p,(0,0,6.2),'gill',DARK)

def fin_bounds(u):
    return 702+153*u, 943+24*u

def fins():
    for s in (-1,1):
        # Short, swept root fillets carry the fin over the rear shoulder.
        loft([oval(s*x,y,z,r,h,8) for x,y,z,r,h in [
              (85,654,111,3,4),(88,716,111,13,12),(89,779,108,16,16),
              (89,876,103,15,13),(89,929,101,11,9),(89,953,101,2,3)]],'saddle')
        cross=[(0,0),(.046,.71),(.19,1.),(.48,.81),(.78,.39),(1,.075),
               (1,-.075),(.78,-.39),(.48,-.81),(.19,-1),(.046,-.71)]
        rows=[]
        for u,h in [(0,10.2),(.16,9.3),(.56,6.8),(1,4.3)]:
            le,te=fin_bounds(u)
            rows.append([(s*(87+64*u-.88*h*f),mix(le,te,t),101+117*u+.48*h*f)
                         for t,f in cross])
        loft(rows,'tail',TEAM,reverse=s<0)

def nozzle():
    # Broad soot-stained collar with alternating flutes and a recessed dark face.
    rows=[]
    for y,r,flute in [(972,49,0),(973,54,0),(981,54,0),(984,50,0),(993,50,0),
                      (997,48,0),(1002,48,.9),(1046,43,1.1),(1050,42,0),
                      (1050,38,0),(1040,37,0),(998,32,0)]:
        rows.append([((r+flute*(i%2))*cos(tau*i/24),y,97+(r+flute*(i%2))*sin(tau*i/24))
                      for i in range(24)])
    def finish(k,i):
        return METAL if k in (1,2,4,8) or (k in (6,7) and i%2==0) else DARK
    loft(rows,'jet',finish,smooth=False,ends=(DARK,DARK))

def runners():
    for x,y,h in [(0,140,70),(-73,639,83),(73,639,83)]:
        scale=.84 if x==0 else 1.
        loft([chamfer(x,y+dy,z,w*scale,l*scale,c) for z,dy,w,l,c in [
              (0,2,8,26,3),(7,0,10,33,5),(11,0,9.5,33,5),
              (18,0,7,24,4),(h,-4,12,42,6)]],
             'shoe',lambda k,i: DARK if k<1 else METAL if k<3 else PAINT,
             reverse=True,ends=(DARK,PAINT),smooth=False)

# Six static game pieces, with short fins and distinct dark points.
pods=[(162,315,50),(263,458,54),(381,557,100)]
def stores():
    for s in (-1,1):
        for u,y,z in pods:
            x=s*u
            if u<300:
                loft([[(x+a*w,y+dy+b*l,h) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
                      for h,dy,w,l in [(z+8,177,8,56),(z+16,177,8,57),(95,174,11,65)]],
                    'rail',lambda k,i: METAL if not k else PAINT,reverse=True,
                    smooth=False,ends=(METAL,PAINT))
            else:
                loft([chamfer(s*366,766,h,w,l,3) for h,w,l in [
                    (92.8,6,76),(95,8,83),(105,8,83),(107.2,6,76)]],
                    'rail',lambda k,i: METAL if k==1 else PAINT,reverse=True,
                    smooth=False,ends=(METAL,PAINT))
            profile=[(0,1.35),(18,7.8),(34,11),(46,11.7),(51,11.7),
                     (202,11.7),(246,11.6),(253,9.2)]
            loft([oval(x,y+dy,z,r,r,8) for dy,r in profile],
                 'store',lambda k,i: DARK if k<1 else METAL if k in (3,6) else PAINT,
                 ends=(DARK,DARK))
            for k in range(4):
                a=tau*(k+.5)/4
                dx,dz=cos(a),sin(a)
                p=[(x+r*dx-.93*dz,y+t,z+r*dz+.93*dx) for r,t in
                   [(9,201),(26,231),(26,250),(9,245)]]
                prism(p,(1.86*dz,0,-1.86*dx),'vane',METAL if u<300 else PAINT)
def model():
    for fun in (delta,fittings,fins,nozzle,runners,stores):
        fun()
        log(fun.__name__,sum(len(f)-2 for f in F),'triangles so far')
    root=link('ChinaEscortDrone')
    body=link('Body',bpy.data.meshes.new('Body'),root)
    exhaust=link('Exhaust',None,body,point((0,1050,97)))
    root.empty_display_size=.05
    exhaust.empty_display_size=.028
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
    """Z-buffer looking straight down. Count only the nearest surface.
    Before unwrapping we can also measure the hand-drawn camouflage masks.
    """
    w,h=int(.84*scale),int(1.10*scale)
    depth=array('f',[-2.])* (w*h)
    ids=bytearray(w*h)
    if measure_paint:
        painted=bytearray(w*h)
    names=[m.name for m in obj.data.materials]
    me=obj.data
    me.calc_loop_triangles()
    pos=[(v.co.x*scale+w/2,v.co.y*scale+h/2,v.co.z) for v in me.vertices]
    for tri in me.loop_triangles:
        a,b,c=[pos[k] for k in tri.vertices]
        ma=tri.material_index+1
        if measure_paint:
            mat,tag,_=info[tri.polygon_index]
            patterned=mat==PAINT and tag not in ('store','rail','vane')
        for i,u,v in scan(a[:2],b[:2],c[:2],w,h):
            z=a[2]+u*(b[2]-a[2])+v*(c[2]-a[2])
            if z>depth[i]:
                depth[i]=z
                ids[i]=ma
                if measure_paint:
                    painted[i]=patterned
    total=len(ids)-ids.count(0)
    counts={key:ids.count(idx+1)/total for idx,key in enumerate(names)}
    log('Top projected fractions',counts)
    if measure_paint:
        cov=sum(camo(((i%w+.5-w/2)*1000/scale),((i//w+.5-h/2)*1000/scale+525),depth[i]*1000)[1]
                for i,a in enumerate(painted) if a)
        log('Camo / silhouette',cov/total,'camo / patterned skin',cov/sum(painted))
        return cov/total
    return counts['TeamColor']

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
            cam.data.ortho_scale=1.25
            scene.render.resolution_x,scene.render.resolution_y=1248,1352
        else:
            bearing=radians(49)
            elevation=radians(50)
            rel=Vector((cos(elevation)*sin(bearing),-cos(elevation)*cos(bearing),sin(elevation)))
            cam.location=Vector((-.021,.082,.089))+rel*3.
            cam.rotation_euler=(-rel).to_track_quat('-Z','Y').to_euler()
            cam.data.ortho_scale=1.26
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

# Dappled, angular field masks laid out for this delta. As on the Strike,
# these are sprayed through a slightly distorted distance field in 3D.
masks=[
 (0,[(-80,145),(-22,132),(-2,95),(57,76),(41,149),(6,165),(-15,215),(-69,228)]),
 (1,[(5,264),(41,186),(98,210),(130,344),(66,358),(50,306),(-10,300)]),
 (0,[(-180,300),(-93,286),(-73,332),(-10,358),(-32,431),(-106,416),(-158,454),(-206,395)]),
 (1,[(-263,444),(-180,421),(-143,495),(-91,507),(-71,567),(-159,590),
     (-171,650),(-240,621),(-290,553)]),
 (0,[(122,387),(225,423),(218,525),(168,534),(123,597),(75,568),(97,491),(140,455)]),
 (1,[(315,512),(389,611),(351,681),(285,684),(246,731),(190,701),
     (206,635),(268,607),(271,555)]),
 (0,[(-447,644),(-342,629),(-296,674),(-238,682),(-213,755),
     (-274,772),(-298,835),(-373,792)]),
 (0,[(-140,722),(-119,627),(-63,606),(-26,531),(37,551),(19,651),(-29,673),(-75,755)]),
 (1,[(-238,820),(-154,775),(-113,800),(-35,751),(21,786),(-21,864),
     (-107,871),(-125,938),(-210,925)]),
 (0,[(84,657),(148,704),(147,748),(221,772),(256,879),(177,909),(143,835),(70,790)]),
 (0,[(-55,970),(-47,902),(29,872),(51,833),(90,842),(104,974),(52,1011),(10,947)])]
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

skin,wing,fin,duct=Scribe(),Scribe(),Scribe(),Scribe()
def draw_panels():
    # Breaks stagger either side of the longitudinal shoulder seams.
    for y,k in [(87,0),(206,0),(314,8),(391,0),(515,-8),(569,3),
                (711,-7),(821,7),(913,0),(962,0)]:
        extent=103 if y in (314,515,711,913,962) else 62
        skin.line([(-extent,y),(-46,y),(-35,y+k),(35,y+k),(46,y),(extent,y)],
                  1.65 if y in (87,962) else 1.23,.54)
    for s in (-1,1):
        skin.line([(s*x,y) for x,y in [(15,87),(36,206),(45,271),(45,314),
                   (62,391),(62,515),(62,711),(53,780),(53,821),(41,913),(35,962)]])
        skin.line([(s*x,y) for x,y in [(68,316),(80,380),(84,467),(84,557),
                   (75,615),(76,711),(70,754)]],1.15,.40)
        skin.line([(s*25,569),(s*25,639),(s*32,651),(s*62,657)])
        skin.hatch(s*42.5,618,29,67,4,.57,False)
        skin.hatch(s*27,759,36,55,5,.5)
        for j in range(5): skin.dot(s*31,922+j*8,1.12)
        duct.line([(s*38,243),(s*42,319),(s*41,378),(s*34,439)])
    skin.hatch(0,157,33,57,6,.48)
    skin.hatch(0,258,45,58,7,.43)
    skin.hatch(0,539,34,33,5,.45,False)
    skin.circle(-11,869,15)
    skin.circle(-11,869,10,.94)
    for y in (281,364,422):
        duct.line([(-64,y-6),(-38,y-6),(-29,y),(29,y),(38,y-6),(64,y-6)])
    duct.hatch(0,319,41,52,5,.4)
    # Panel seams follow the sweep, then turn into two inset elevons.
    for x in (123,216,288,350):
        le,te=wing_bounds(x)
        wing.line([(x,le),(x,te)],1.24,.45)
    wing.line([(103,356),(216,510),(364,708)],1.42,.51)
    wing.line([(103,515),(168,609),(216,655),(288,752),(350,794)],1.1,.42)
    wing.line([(103,711),(161,761),(216,764),(288,783)],1.18,.40)
    wing.line([(TIP_START,wing_bounds(TIP_START)[1]),(364,wing_bounds(364)[0])],1.48,.49)
    for x0,x1 in [(113,214),(218,343)]:
        a,b=wing_bounds(x0)[1],wing_bounds(x1)[1]
        wing.line([(x0,a),(x0,a-51),(x0+6,a-58),(x1-6,b-43),(x1,b-36),(x1,b)],2.56,.79)
        for x in (x0+19,x1-19):
            y=wing_bounds(x)[1]-56+11*(x-x0)/(x1-x0)
            wing.line([(x-5,y+2),(x-5,y+7),(x+5,y+5),(x+5,y)],1.65,.61)
    for x in range(133,336,19):
        y=356+(x-103)*1.362 if x<216 else 510+(x-216)*1.338
        wing.dot(x,y+4,1.06)
    wing.hatch(158,528,38,49,6,.53)
    wing.hatch(180,709,42,27,4,.48,False)
    wing.hatch(251,748,33,24,4,.47,False)
    wing.circle(248,627,11.5)
    wing.circle(248,627,6.5,1.)
    # Fin coordinates use true distance up the canted panel, not its projection.
    fin.line([(0,728),(133,873)],1.4)
    fin.line([(32,739),(32,948)],1.34,.45)
    fin.line([(29,949),(29,900),(36,894),(116,924),(121,931),(121,969)],2.26,.73)
    fin.hatch(61,852,25,31,4,.49,False)
    for x in range(44,116,15): fin.dot(x,923+x*.19,1.15)

def shade(tag,m,x,y,z,nz):
    """Bake albedo only. The sun and its shadows belong to the scene."""
    u=abs(x)
    broad=noise(x*.018+z*.011,y*.018)
    fleck=noise(x*.266,y*.266+z*.13)
    dry=noise(.083*x+z*.034,.078*y)
    drag=noise(.14*x+.05*z,.013*y)
    mottling=broad*.045+dry*.035+fleck*.039+drag*.018
    lower=clamp(.38-.5*nz+.003*(100-z))
    dust=.022+.071*lower+.018*dry+.013*fleck
    shade=1.+mottling-.09*lower
    edge=0.
    ink=0.
    if m==TEAM:
        rgb=(154,154,154)
    elif m==GLASS:
        rgb=(15,48,52)
        shade+=.24*(z-54)/15.
        dust=0.
    elif m==METAL:
        rgb=(81,78,71) if tag!='jet' else (70,66,60)
        shade+=.09*drag
    elif m==DARK:
        rgb=(42,43,42)
        if tag=='inlet':
            shade*=.38+.62*clamp((270-y-(z-36)*.6)/41.)
            dust*=.1
        if tag=='gill':
            shade*=.62
        if tag=='jet' and hypot(x,z-97)<38:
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
        edge=.15*clamp(1-y/55.)
        if y<87: shade*=.94
        if y>913:
            edge+=.28*ease((y-913+13*drag)/67)
        if y>962: shade*=.86
        if 583<y<757 and z>121:
            streak=clamp(1.-abs(u-43.)/17)*clamp((y-583)/50)*clamp((757-y)/108)
            edge+=streak*(.33+.153*drag)
        if 385<y<516 and z>142:
            q=hypot(x/31,(y-449)/51)
            edge+=.24*clamp(1.-abs(q-1)*5.)
        if 164<y<257 and z<85:
            edge+=.30*ease((y-164)/72)*clamp((57-u)/13)
        if 634<y<932:
            edge+=.155*clamp(1.-abs(u-89)/24)
        if y<363:
            edge+=.205*clamp(1-abs(z-95)/12.)*clamp((u-31)/32)
        if y>900 and u>60: edge+=.14*clamp((y-909)/9)
    elif tag=='inlet':
        ink=duct.get(x,y)
        v=y-229+.625*(z-36)
        edge=.3*clamp(1-v/24)
        if 281<y<364 and u<31: shade*=.97
    elif tag=='wing':
        le,te=wing_bounds(u)
        ink=wing.get(u,y)
        edge=.17*clamp((u-352)/12)
        if 113<u<343 and y>te-56+((u-113)%106)*.10: shade*=.936
        edge+=.25*exp(-max(y-le,0)/10.)+.16*exp(-max(te-y,0)/5.)
        if nz<0 and 410<y<735:
            edge+=.13*clamp(1-min(abs(u-162),abs(u-263))/20)
    elif tag=='tail':
        d=((u-87)*64+(z-101)*117)/hypot(64,117)
        le,te=fin_bounds(d/hypot(64,117))
        ink=fin.get(d,y)
        edge=.21*clamp(1.-d/32.)+.15*clamp((d-127)/6)
        if 30<d<121 and y>894+(d-35)*.38: shade*=.933
        edge+=.25*exp(-max(y-le,0)/7.)+.18*exp(-max(te-y,0)/5.)
    elif tag=='jet':
        edge=.33*ease((y-990)/60)+.08*drag
        if 999<y<1050:
            a=abs((atan2(z-97,x)*24/tau+.5)%1-.5)
            ink=.57*clamp(1.-a*6.7)
    elif tag=='store':
        f=y-(315 if u<200 else 458 if u<320 else 557)
        ink=.45*clamp(1.-min(abs(f-k) for k in (35,68,161,202,244))/2.25)
        shade*=.94 if f>202 else 1.
    elif tag=='link':
        shade*=1.024
        edge=.13*clamp((168-z)/6.)
    elif tag=='shoe':
        edge=.31*clamp(1.-z/56)
        dust*=1.5
    shade*=(1-edge*(.90+.16*dry+.16*fleck))*(1-ink)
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
    coords=[Vector((p.co.x*1000,p.co.y*1000+525,p.co.z*1000)) for p in me.vertices]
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
    image=bpy.data.images.new('EscortDrone_Albedo',width=size,height=size,alpha=False,float_buffer=False)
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
    mask_share=coverage(body,True,600)
    unwrap(body)
    bake(body)
    export()
    return mask_share

def verify(mask_share=None):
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
    assert 2000<=stored<=5000
    def near(a,b,tol=.00001):
        return len(a)==len(b) and all(abs(u-v)<tol for u,v in zip(a,b))
    assert near(raw['Exhaust']['translation'],(0,.097,-.525))
    for n in raw.values():
        assert near(n.get('rotation',(0,0,0,1)),(0,0,0,1))
    clear()
    bpy.ops.import_scene.gltf(filepath=str(GLB),merge_vertices=False)
    bpy.context.view_layer.update()
    hierarchy={'ChinaEscortDrone':None,'Body':'ChinaEscortDrone','Exhaust':'Body'}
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
        assert near(loc,(0,.525,.097) if name=='Exhaust' else (0,0,0))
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
    assert near(dim,(.8,1.05,.22),.03)
    assert abs(max(dim)-1.05)<.0001 and abs(low[2])<1.e-6
    contact=[p for p in pos if abs(p.z)<1.e-6]
    assert {round(p.x/.073) for p in contact}=={-1,0,1}
    body=objects['Body']
    names=[m.name for m in body.data.materials]
    assert set(names)=={s[0] for s in spec}
    log('Materials',names)
    images={n.image for m in body.data.materials for n in m.node_tree.nodes if n.type=='TEX_IMAGE'}
    assert len(images)==1 and tuple(next(iter(images)).size)==(1024,1024)
    share=coverage(body,scale=1800)
    assert .08<=share<=.12
    log('Verified',total,'triangles. TeamColor share',f'{share:.2%}')
    if mask_share is None:
        return
    notes=f"""# China Escort Drone

`escort-drone.glb` is a static game asset. The figures below come from the exported file and Blender's glTF importer.

## Geometry

- **{total:,} triangles** in total. The indexed GLB count matches the imported mesh.
- **{dim[1]:.3f} tiles long × {dim[0]:.3f} wide × {dim[2]:.3f} high**. One Blender unit equals one game tile.
- Blender XYZ bounds run from {xyz(low)} to {xyz(high)}.
- **{size:,} bytes** ({size/1000000:.3f} MB).

| Node | Type | Parent | Triangles | Blender origin XYZ in tiles |
|---|---|---|---:|---|
{chr(10).join(rows)}

All node rotations are zero. The nose points along Blender −Y and glTF +Z. The ground pivot is below the fuselage midpoint. The three skid pads touch Z = 0. The nozzle exit empty is at glTF (0, 0.097, −0.525), facing aft along the model's −Z direction with no local rotation.

The six missile models, skids, fins and all remaining visible parts are fixed in `Body`. There are no moving pivots, animation tracks, cameras or lights in the GLB.

## Surface

- Materials are {", ".join("`"+m+"`" for m in names)}.
- The olive and brown paint masks cover approximately {mask_share:.1%} of the overhead silhouette before weathering. This measurement excludes the plain finish on the six missiles and their rails.
- **TeamColor covers {share:.2%}** of the visible overhead silhouette. A depth buffer counts only the frontmost material at each occupied pixel, excluding shadows and ground. Two triangular wingtip panels and the two canted fins carry the tint.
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

The chin intake, the sensor ball, the skid pads and part of the four underwing missiles are obscured from above. The optional roughness map is omitted. No required deliverable was skipped.
"""
    NOTES.write_text(notes,encoding='utf-8')

if __name__=='__main__':
    flags=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    mask_share=None
    if '--verify' not in flags and '--preview' not in flags:
        mask_share=build()
    verify(mask_share)
    if '--verify' not in flags:
        preview()
