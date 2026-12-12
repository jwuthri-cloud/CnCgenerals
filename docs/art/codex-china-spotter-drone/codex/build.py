"""Original China Spotter Drone for Blender 5.3.1.
Run with -b --factory-startup --python build.py. Add -- --verify to inspect
the existing GLB, or -- --preview to re-import and relight it. All design
coordinates are thousandths of a tile, nose towards negative Y.

This file includes the supplied air arm's loft, rasterization, albedo bake,
material and lighting helpers, adapted here for a multi-part rotorcraft.
"""
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from math import (sin, cos, pi, radians, sqrt, floor, ceil, hypot,
                  copysign, atan2, tau)
from pathlib import Path
from collections import defaultdict
from array import array
import json, struct, time, random, sys, os

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
GLB = HERE / 'spotter-drone.glb'
NOTES = HERE / 'NOTES.md'
START = time.time()
def log(*args):
    print('[%5.1fs]' % (time.time()-START), *args, flush=True)

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def point(v):
    return (v[0]*.001, v[1]*.001, v[2]*.001)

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
        if m1 is not None: face(rings[0],m1,tag,False,reverse)
        if m2 is not None: face(rings[-1],m2,tag,False,not reverse)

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


HUB = 244
RADIUS = 400 - HUB
RIM = 3.22
SIDES = 40
ZPROP = 134
BALL = (0,-170,49)
# Viewed from the aircraft, left is negative X. The starting angles live
# in the mesh coordinates so all four local transforms are identities in rotation.
CORNERS = [(-1,-1, 16),(1,-1, -73),(-1,1, 54),(1,1, 78)]
ORIGINS = dict(ChinaSpotterDrone=(0,0,0),Body=(0,0,0),Props=(0,0,0),
               **{'Prop'+str(i):(sx*HUB,sy*HUB,ZPROP)
                  for i,(sx,sy,a) in enumerate(CORNERS,1)},Turret=BALL)
PARENTS = dict(ChinaSpotterDrone=None,Body='ChinaSpotterDrone',Props='Body',
               **{'Prop'+str(i):'Props' for i in range(1,5)},Turret='Body')
ROOT2=sqrt(2)

def drum(x,y,profile,n,tag,mat=PAINT,ends=None,sm=True):
    loft([vertical(x,y,z,r,r,n) for z,r in profile],tag,mat,
         reverse=True,ends=ends,smooth=sm)

def fuselage():
    # Longitudinal stations. A shallow crown, flared shoulders, a narrow
    # service joint below the waist and a more deeply bevelled lower pan.
    sections=[]
    for y,w,keel,chine,top in [
        (-159,31,92,99,110),(-146,56,85,99,121),(-115,77,70,94,130),
        (-68,94,58,91,134),(-22,92,54,90,135),(37,91,54,90,134),
        (96,84,61,91,129),(135,68,70,92,120),(151,47,78,94,112)]:
        pts=[(1,0),(.965,.44),(.79,.83),(.57,.974),(0,1),
             (-.57,.974),(-.79,.83),(-.965,.44),(-1,0),(-.98,-.28),
             (-.79,-.83),(-.45,-1),(.45,-1),(.79,-.83),(.98,-.28)]
        sections.append([(x*w,y,chine+t*(top-chine if t>0 else chine-keel))
                         for x,t in pts])
    loft(sections,'shell')
    # Battery case with an inset lid, undercut dark seal and steel fasteners.
    loft([chamfer(0,0,z,w,l,c) for z,w,l,c in
          [(123,55,63,13),(138,54,61,12),(148,46,53,10)]],
          'pack',lambda k,i: PAINT,reverse=True,ends=(DARK,PAINT),smooth=False)
    loft([chamfer(0,0,z,w,l,7) for z,w,l in
          [(147,30,37),(150,30,37),(152,27,34)]],'cover',
          lambda k,i: DARK if k==0 else TEAM,reverse=True,
          ends=(DARK,TEAM),smooth=False)
    for s in (-1,1):
        for y in (-31,31):
            # Fold-over buckles on the sloping sides of the case.
            coords=[(s*44,y-5,149),(s*48,y-5,149),(s*56,y-5,139),(s*52,y-5,136)]
            if s<0: coords.reverse()
            prism(coords,(0,10,0),'clip',METAL)
    # Low ceramic satcom/GPS fairing. Flush, painted, with a fine gasket.
    loft([vertical(0,-92,z,w,l,12,.83) for z,w,l in
          [(125,27,29),(133.5,27,29),(138,24,26),(140,19,21)]],
         'gps',lambda k,i: DARK if k==0 else PAINT,
         reverse=True,ends=(None,PAINT))
    # Double bank of cooling ports on the sloping rear deck.
    for s in (-1,1):
        for k in range(5):
            y=74+k*8
            z=133.9-.087*(y-37)-max(0,y-96)*.167
            pts=[(s*29+x,y+d,z-.12*d-1.) for x,d in
                 [(-13,-2.25),(13,-2.25),(13,2.25),(-13,2.25)]]
            prism(pts,(0,.55,2.3),'gill',DARK)
        # Inclined whip, lower boot and steel ferrule.
        x=s*49
        drum(x,106,[(118,8),(131,7),(136,4)],7,'boot',DARK,(None,METAL))
        loft([vertical(x,106,134,2.4,2.4,5),
              vertical(x+s*13,139,202,1.06,1.06,5)],'whip',DARK,reverse=True)
    # Suspended front bearing. All of this stays on the airframe.
    drum(0,-163,[(84,18),(91,24),(101,21)],12,'bearing',
         lambda k,i: METAL if k==0 else PAINT,(DARK,PAINT))

def arm_frame(sx,sy):
    def at(u,t,z):
        return ((sx*t+sy*u)/ROOT2,(sy*t-sx*u)/ROOT2,z)
    return at

def arm(sx,sy):
    at=arm_frame(sx,sy)
    sections=[]
    # Wide roots taper into the motor socket. Flattened octagonal section.
    for t,w,bot,top in [(59,48,68,123),(149,34,77,115),
                        (209,26,82,110),(315,19,84,105),(345,17,83,105)]:
        a=w*.74
        sections.append([at(u,t,z) for u,z in
                         [(w,top-7),(a,top),(-a,top),(-w,top-7),
                          (-w,bot+6),(-a,bot),(a,bot),(w,bot+6)]])
    loft(sections,'arm',caps=False)
    # Socket between the boom and the inner lip of the ring.
    def block(a,b,u,v,lo,hi,tag,ma):
        prism([at(u,a,lo),at(v,a,lo),at(v,b,lo),at(u,b,lo)],
              (0,0,hi-lo),tag,ma)
    block(185,199,-16,16,108,122,'saddle',METAL)
    # Harness, with two keeper clips. Mirrored routing along the outside edge.
    side=sx*sy
    # A low, wedge-shaped cable gland at each shoulder.
    def socket(t,mid,hi):
        return [at(side*mid+u,t,z) for u,z in [(7,hi),(-7,hi),(-7,109),(7,109)]]
    loft([socket(106,18,118),socket(135,16,125)],'socket',PAINT,
         smooth=False,ends=(None,DARK))
    rail=[(117,17,115),(135,16,118.6),(217,12,111),(326,9,106)]
    loft([[at(side*u+3*cos(i*tau/5),t,z+3*sin(i*tau/5))
           for i in range(5)] for t,u,z in rail], 'cable',DARK,caps=False)
    for t,u,z in [(165,14.6,116.1),(266,10.7,108.7)]:
        block(t-3,t+3,side*u-4.5,side*u+4.5,z-3,z+4.1,'clip',METAL)

def guard(x,y):
    # Closed rectangle swept round the disc. UVs for this long thin part
    # are assigned as a continuous strip, preserving its edges at low mips.
    rows=[]
    for j in range(SIDES):
        a=j*tau/SIDES
        rows.append([vertex((x+r*cos(a),y+r*sin(a),z))
                     for r,z in [(RADIUS,120),(RADIUS,141),(RADIUS-RIM,141),(RADIUS-RIM,120)]])
    for j in range(SIDES):
        for k in range(4):
            a,b=rows[j],rows[(j+1)%SIDES]
            h=(k+1)%4
            face((a[k],b[k],b[h],a[h]),TEAM,'rim',k%2==0)
    # Two fine outboard ties and the main arm give three points of support.
    for delta in (-60,60):
        a=atan2(y,x)+radians(delta)
        def tie(t,w,z):
            return [(x+t*cos(a)+u*sin(a),y+t*sin(a)-u*cos(a),z+v)
                    for u,v in [(w,4),(-w,4),(-w,-4),(w,-4)]]
        loft([tie(28,5,97),tie(144,2.8,111),tie(RADIUS-1,3.6,123)],
             'tie',METAL,smooth=False,ends=(None,METAL))

def drive(sx,sy):
    x,y=HUB*sx,HUB*sy
    # Chamfered lower case, painted cowl and a dark upper motor bell.
    drum(x,y,[(68,22),(77,34),(104,36),(113,32),(114,24),(125,24),(129,14)],
         10,'motor',lambda k,i:(DARK,PAINT,PAINT,PAINT,DARK,METAL)[k],(DARK,None))
    guard(x,y)

def leg(sx,sy):
    # Raked upper sleeve and splayed leg with a low oblong rubber shoe.
    x,y=sx*135,sy*122
    loft([vertical(cx,cy,z,r,r,6) for cx,cy,z,r in
          [(x,y,6,5),(sx*104,sy*98,62,6.5),(sx*99,sy*94,66,10),
           (sx*88,sy*85,87,10)]],'leg',
         lambda k,i:(METAL,DARK,PAINT)[k],reverse=True,ends=(None,None),smooth=False)
    loft([chamfer(x,y,0,9,23,5),chamfer(x,y,9,8,20,5)],
         'shoe',DARK,reverse=True,smooth=False)

def propeller(sx,sy,angle):
    x,y=HUB*sx,HUB*sy
    # Swept, clipped blade tips. Opposing airfoils are baked into one hub mesh.
    hand=sx*sy
    for a in (radians(angle),radians(angle)+pi):
        profile=[(10,-7),(37,-11),(73,-13),(126,-10),(144,-5),
                 (144,5),(132,10),(62,16),(30,11),(10,7)]
        def blade(t,u):
            return (x+t*cos(a)-hand*u*sin(a),y+t*sin(a)+hand*u*cos(a),
                    ZPROP-1.9-.11*u)
        pts=[blade(t,u) for t,u in profile]
        if hand<0: pts.reverse()
        prism(pts,(0,0,3.8),'blade',DARK)
    drum(x,y,[(127,16),(138,17),(142,12)],8,'boss',METAL,(DARK,DARK))
    drum(x,y,[(141,7.8),(145.5,7.8)],6,'nut',METAL,ends=(None,METAL),sm=False)

def camera_ball():
    x,y,z=BALL
    # Truncated sphere. The front axis of the bevels and the optical glass
    # is -Y. The mesh turns about Z at the actual centre of the sphere.
    loft([oval(x,y+d,z,r,r,14) for d,r in
          [(-30,26),(-18,35),(-5,39.6),(10,38.7),(24,32),(34,21),(39,9)]],
         'ball',lambda k,i: DARK if k<2 or k>=5 else PAINT,ends=(DARK,DARK))
    loft([oval(x,y+d,z,r,r,14) for d,r in
          [(-40,19),(-43,20),(-43,25),(-38,28),(-26,28)]],
         'lensring',lambda k,i:(DARK,METAL,DARK,DARK)[k],
         caps=False)
    loft([oval(x,y+d,z,r,r,14) for d,r in [(-42,12),(-40.5,19.6)]],
         'lens',GLASS,ends=(GLASS,DARK))


def model():
    materials=[]
    for name,rough,metal in spec:
        m=bpy.data.materials.new(name)
        if not m.node_tree: m.use_nodes=True
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Roughness'].default_value=rough
        p.inputs['Metallic'].default_value=metal
        materials.append(m)
    mesh_objects=[]
    tags={}
    def finish(name,parent):
        pivot=point(ORIGINS[name])
        ob=link(name,bpy.data.meshes.new(name),parent,pivot)
        me=ob.data
        me.from_pydata([tuple(a-b for a,b in zip(p,pivot)) for p in V],[],F)
        me.update()
        assert not me.validate()
        used=sorted({i[0] for i in info})
        for idx in used:
            me.materials.append(materials[idx])
        for poly,(mat,tag,sm) in zip(me.polygons,info):
            poly.material_index=used.index(mat)
            poly.use_smooth=sm
        me.set_sharp_from_angle(angle=radians(49))
        labels=me.attributes.new('section','INT','FACE')
        labels.data.foreach_set('value',list(range(len(info))))
        tags[name]=info.copy()
        mesh_objects.append(ob)
        log(name,sum(len(f)-2 for f in F),'triangles')
        V.clear()
        F.clear()
        info.clear()
        return ob
    root=link('ChinaSpotterDrone')
    fuselage()
    for sx,sy,_ in CORNERS:
        arm(sx,sy)
        drive(sx,sy)
        leg(sx,sy)
    body=finish('Body',root)
    props=link('Props',None,body)
    root.empty_display_size=props.empty_display_size=.05
    for i,(sx,sy,ang) in enumerate(CORNERS,1):
        propeller(sx,sy,ang)
        finish('Prop'+str(i),props)
    camera_ball()
    finish('Turret',body)
    bpy.context.view_layer.update()
    return mesh_objects,tags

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


def coverage(objects,scale=2000):
    """Top orthographic depth pass over all imported nodes. Holes are background."""
    w=h=int(.82*scale)
    depth=array('f',[-2.])*(w*h)
    ids=bytearray(w*h)
    names=[s[0] for s in spec]
    for obj in objects:
        if obj.type!='MESH': continue
        me=obj.data
        me.calc_loop_triangles()
        coords=[obj.matrix_world@v.co for v in me.vertices]
        pos=[(p.x*scale+w/2,p.y*scale+h/2,p.z) for p in coords]
        codes=[names.index(m.name)+1 for m in me.materials]
        for tri in me.loop_triangles:
            a,b,c=[pos[k] for k in tri.vertices]
            ma=codes[tri.material_index]
            for i,u,v in scan(a[:2],b[:2],c[:2],w,h):
                z=a[2]+u*(b[2]-a[2])+v*(c[2]-a[2])
                if z>depth[i]:
                    depth[i]=z
                    ids[i]=ma
    total=len(ids)-ids.count(0)
    counts={key:ids.count(idx+1)/total for idx,key in enumerate(names)}
    log('Top projected fractions',counts)
    f=1000/scale
    patches=sum(camo((i%w+.5-w/2)*f,(i//w+.5-h/2)*f,depth[i]*1000)[1]
                for i,mat in enumerate(ids) if mat==PAINT+1)
    density=patches/ids.count(PAINT+1)
    log('Camo / painted area',round(density,4),'Camo / silhouette',round(patches/total,4))
    return counts['TeamColor'],density

def unwrap(objects,tags):
    """One shared layout. Reserve straight strips for all four rim profiles.
    Give the shell extra texels for panel lines. Restore exact mesh coordinates
    immediately after smart projection."""
    original={}
    weights={'shell':1.56,'pack':1.32,'arm':1.35,'motor':1.13,'gps':1.15,
             'cover':1.1,'ball':1.1,'lens':1.45,'blade':.85,'tie':.60,
             'whip':.72,'cable':.68,'leg':.70,'shoe':.78,'saddle':.72}
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=objects[0]
    bpy.context.tool_settings.mesh_select_mode=(False,False,True)
    for ob in objects:
        ob.select_set(True)
        me=ob.data
        me.uv_layers.new(name='UVMap')
        original[ob.name]=[p.co.copy() for p in me.vertices]
        for v in me.vertices: v.select=False
        for e in me.edges: e.select=False
        for poly,(_,tag,sm) in zip(me.polygons,tags[ob.name]):
            poly.select=tag!='rim'
            for i in poly.vertices:
                me.vertices[i].co=original[ob.name][i]*weights.get(tag,.89)
        me.update()
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.uv.smart_project(angle_limit=radians(63),island_margin=.0020,
                             margin_method='ADD',area_weight=.24,scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    for ob in objects:
        me=ob.data
        for v,p in zip(me.vertices,original[ob.name]): v.co=p
        me.update()
        labels=me.attributes['section'].data
        uv=me.uv_layers.active.data
        ri=0
        for face in me.polygons:
            _,tag,_=tags[ob.name][labels[face.index].value]
            if tag=='rim':
                idx,rem=divmod(ri,4*SIDES)
                j,k=divmod(rem,4)
                for loop,(da,db) in zip(face.loop_indices,[(0,0),(1,0),(1,1),(0,1)]):
                    uv[loop].uv=((5+1014*(j+da)/SIDES)/1024,
                                 (900+31*idx+(0,10,14,24,28)[k+db])/1024)
                ri+=1
            else:
                for loop in face.loop_indices:
                    a,b=uv[loop].uv
                    uv[loop].uv=((4+a*1016)/1024,(4+b*890)/1024)
        assert ri==(16*SIDES if ob.name=='Body' else 0)
        me.calc_loop_triangles()
    bpy.context.view_layer.update()
    log('Shared UV projection complete')

# Hand-drawn masks in aircraft space. Displacing the sample point before
# measuring distance to the polygon gives a softly sprayed angular border.
masks=[
 (0,[(-119,-70),(-83,-58),(-55,-63),(-28,-39),(-37,-6),(-78,18),(-124,10)]),
 (1,[(-23,-175),(46,-162),(36,-137),(59,-113),(35,-82),(-4,-100),
     (3,-122),(-33,-139)]),
 (0,[(76,-137),(118,-127),(137,-83),(89,-60),(86,-36),(52,-41),(48,-70),(85,-92)]),
 (1,[(116,-12),(72,-19),(46,21),(4,34),(-6,68),(28,78),(42,56),(81,50),
     (95,21),(134,28)]),
 (0,[(-113,82),(-68,73),(-28,46),(-14,75),(-31,109),(-73,122),(-123,105)]),
 (0,[(-13,138),(20,122),(25,101),(72,88),(94,126),(54,138),(50,164),(2,175)]),
 (1,[(-68,-84),(-101,-113),(-113,-161),(-161,-179),(-199,-145),(-156,-121),
     (-140,-80),(-103,-71)]),
 (0,[(-204,-166),(-170,-204),(-211,-225),(-220,-269),(-261,-249),(-235,-224),(-241,-193)]),
 (1,[(110,-187),(158,-208),(175,-180),(217,-170),(180,-147),(167,-111),(139,-130),(140,-159)]),
 (0,[(244,-287),(265,-238),(224,-226),(210,-201),(186,-223),(215,-269)]),
 (1,[(-218,132),(-181,133),(-136,115),(-110,168),(-152,176),(-181,204),(-205,188),(-193,156)]),
 (0,[(-267,182),(-211,193),(-220,231),(-183,251),(-213,284),(-250,261)]),
 (1,[(117,48),(147,98),(153,162),(122,166),(115,136),(72,109),(95,77)]),
 (0,[(218,132),(254,154),(233,188),(244,225),(217,246),(206,219),(164,188),(175,166)])]

def segments(coords):
    for (x,y),(u,v) in zip(coords,coords[1:]):
        a,b=u-x,v-y
        if a or b:
            yield x,y,a,b,1./(a*a+b*b)

mask_grid=defaultdict(list)
for tone,poly in masks:
    # Allow a band of the sand base to show between the sprayed fields.
    cx,cy=(sum(d)/len(poly) for d in zip(*poly))
    poly=[(round(mix(cx,a,.864)),round(mix(cy,b,.864))) for a,b in poly]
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
    x+=.21*(z-120)+2.2*noise(x*.028,y*.028)+1.15*noise(x*.12,y*.12)
    y+=.13*(z-120)+2.2*noise(x*.041+18,y*.041)+.95*noise(x*.102,y*.092)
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
            return kind,ease(.5+(.095 if inside else -.095)*sqrt(d2))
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


skin,boom,pack,flank=Scribe(),Scribe(),Scribe(),Scribe()
def draw_panels():
    skin.line([(-78,-129),(-38,-129),(-31,-134),(31,-134),(38,-129),(78,-129)],1.7)
    skin.line([(-92,127),(-50,127),(-42,134),(42,134),(50,127),(92,127)],1.6)
    skin.hatch(0,89,17,31,3,.53,False)
    for s in (-1,1):
        def seam(path,w=1.25,d=.5):
            skin.line([(s*a,b) for a,b in path],w,d)
        seam([(34,-131),(49,-112),(62,-79),(62,65),(51,89),(51,127)])
        seam([(98,-43),(75,-43),(69,-51),(62,-51)])
        seam([(94,41),(73,41),(67,49),(62,49)])
        seam([(94,69),(68,69),(62,65)])
        skin.hatch(s*41,-92,18,35,4,.52,False)
        skin.hatch(s*71,5,23,48,4,.56,True)
        skin.hatch(s*29,90,33,46,4,.54,False)
        skin.dot(s*21,-144,1.7)
        skin.dot(s*38,119,1.5)
        pack.line([(s*42,-53),(s*42,53)])
        for y in (-41,41):
            pack.dot(35*s,y,1.8)
    pack.hatch(0,0,67,80,9,.59,False)
    for t in (151,208,273,302):
        boom.line([(-42,t),(-7,t),(-3,t+3),(10,t+3),(14,t),(42,t)],1.55,.61)
        boom.dot(-10,t-4,1.3)
    boom.line([(-21,128),(-15,195),(-12,241),(-10,273)])
    boom.hatch(-2,237,15,34,3,.5,False)
    flank.line([(-160,89),(-76,89),(-63,83),(50,83),(86,89),(155,89)],2,.7)
    flank.hatch(1,102,58,25,4,.68,False)
    for j in range(-2,3):
        flank.line([(j*9-3,95),(j*9+2,109)],4.7,.92)
    for j in (-53,53):
        flank.dot(j,95,1.8)

def shade(tag,m,x,y,z,nz):
    """Same desert pigments as the approved aircraft. Distances use the
    local dimensions of each housing for edge wear and collecting dust."""
    u,v=abs(x),abs(y)
    broad=noise(.029*x+z*.019,.03*y)
    fleck=noise(.325*x,.325*y+z*.15)
    dry=noise(.105*x+z*.043,.093*y)
    drag=noise(.20*x+.05*z,.019*y)
    shade=1.+broad*.045+dry*.035+fleck*.039+drag*.018
    lower=clamp(.34-.48*nz+.006*(99-z))
    dust=.022+.080*lower+.018*dry+.013*fleck
    shade-=.095*lower
    edge=ink=0.
    d=hypot(u-HUB,v-HUB)
    if m==TEAM:
        rgb=(154,154,154)
    elif m==GLASS:
        rgb=(13,58,65)
        r=hypot(x,z-BALL[2])
        shade+=.48*(z-BALL[2])/19
        shade*=.46+.54*ease((r-5.)/4.)
        edge=.39*ease((r-15)/4)
        dust=0.
    elif m==METAL:
        rgb=(81,78,71)
        shade+=.09*drag
    elif m==DARK:
        rgb=(42,43,42)
        if tag=='gill': shade*=.58
    else:
        kind,f=camo(x,y,z)
        target=((78,81,56),(90,70,50))[kind]
        rgb=tuple(mix(a,b,f) for a,b in zip((168,160,140),target))
    if tag=='shell':
        ink=skin.get(x,y) if z>109 else 0.
        if 76<z<116 and u>70: ink=max(ink,flank.get(y,z))
        edge=.19*clamp((v-141)/18)
        if nz>0:
            edge+=.16*clamp((u-76)/17)
            edge+=.19*clamp(1.-abs(max(u-55,v-63))/7.)
            if y<-130: shade*=.958
            # Exhaust staining fades aft. Thin streaks trail the grille slots.
            if y>87:
                trail=clamp(1.-abs(u-29)/18)*ease((y-87)/21)*clamp((163-y)/55)
                edge+=trail*(.34+.18*drag+.04*fleck)
            if y>135: edge+=.09*clamp((y-135)/15)
        if z<82: dust+=.055
    elif tag=='arm':
        a,t=(u-v)/ROOT2,(u+v)/ROOT2
        ink=boom.get(a,t)
        w=34-.138*(t-149) if t<209 else 26-.066*(t-209)
        edge=.18*clamp((abs(a)-w+6)/6)
        edge+=.17*clamp((t-291)/26)+.10*clamp((142-t)/25)
        edge+=.15*clamp(1.-abs(t-191)/10.)
        if 273<t<302: shade*=.935
    elif tag=='pack':
        ink=pack.get(x,y)
        edge=.2*clamp((139.-z)/9)
        if z>147: edge+=.16*clamp(1-abs(max(u-30,v-37))/5)
    elif tag=='cover':
        edge=.2*clamp((151.-z)/3)
        edge+=.11*clamp(1-abs(max(u-26,v-33))/3.)
    elif tag=='gps':
        edge=.15*clamp((139-z)/6)
        shade*=1.024
    elif tag=='rim':
        edge=.17*clamp((124.-z)/4)+.21*clamp((z-138.)/3.)
        if nz>.9:
            edge+=.11*clamp(1.-abs(d-155.5)/1.15)
        shade+=.024*drag
    elif tag=='motor':
        edge=.18*clamp(1.-abs(z-111.)/6)
        edge+=.15*clamp((94.-z)/15)
        ink=.61*clamp(1.-abs(z-83.)/1.8)
        a=abs(atan2(v-HUB,u-HUB)*20/tau)
        if 92<z<102: ink=max(ink,.66*clamp(1-abs((a+.5)%1-.5)*3))
        if 112<z<115:
            ink=max(ink,.75*clamp(1.-hypot(d-27.5,(a*.5-round(a*.5))*16)/2.6))
    elif tag=='blade':
        # Worn graphite, scuffed along the leading edge and near the tip.
        idx=(2 if y>0 else 0)+(1 if x>0 else 0)
        sx,sy,ang=CORNERS[idx]
        a=radians(ang)
        offset=abs((y-sy*HUB)*cos(a)-(x-sx*HUB)*sin(a))
        shade+=.13+.16*clamp((d-105)/39)+.09*drag
        edge=.27*clamp((offset-9)/5)+.25*clamp((d-140)/4)
        if d<35: shade*=.73
    elif tag=='ball':
        edge=.26*clamp(1-abs(y+175)/4)
        ink=.53*clamp(1-abs(z-BALL[2])/1.8)
    elif tag=='lensring':
        edge=.20*clamp(1.-abs(y+212)/3)
    elif tag in ('leg','shoe'):
        edge=.26*clamp(1.-z/62)
        dust*=1.48
    shade*=(1.-edge*(.90+.16*dry+.16*fleck))*(1.-ink)
    return tuple(clamp(mix(channel*shade,d,dust)/255.) for channel,d in zip(rgb,(163,141,116)))

def bake(objects,tags):
    """Rasterize one layout in world coordinates. Use short occlusion rays for
    dust at fixed joints. Exclude moving parts from the occluder tree so
    the blades don't leave ghost shadows behind as they spin."""
    from collections import deque
    draw_panels()
    size=1024
    count=size*size
    pixels=array('f',[.39,.37,.32,1.])*count
    filled=bytearray(count)
    samples=[Vector((cos(a),sin(a),.75)).normalized() for a in (0,pi*.5,pi,pi*1.5)]
    overlap=0
    for ob in objects:
        me=ob.data
        uv=[tuple(c*size for c in t.uv) for t in me.uv_layers.active.data]
        coords=[(ob.matrix_world@p.co)*1000 for p in me.vertices]
        meshfaces=[tuple(t.vertices) for t in me.loop_triangles]
        tree=BVHTree.FromPolygons(coords,meshfaces,all_triangles=True)
        labels=me.attributes['section'].data
        log('Baking',ob.name)
        for tri in me.loop_triangles:
            mat,tag,_=tags[ob.name][labels[tri.polygon_index].value]
            a,b,c=[coords[k] for k in tri.vertices]
            b,c=b-a,c-a
            normal=tri.normal.copy()
            bias=normal*.18
            rot=normal.to_track_quat('Z','Y')
            rays=[rot@d for d in samples]
            for i,u,v in scan(*(uv[k] for k in tri.loops),size,size):
                p=a+b*u+c*v
                col=shade(tag,mat,*p,normal.z)
                occlusion=0.
                if mat in (PAINT,TEAM):
                    start=p+bias
                    for ray in rays:
                        dist=tree.ray_cast(start,ray,21.)[3]
                        if dist is not None: occlusion+=.071*(1.-dist/21.)
                for k in range(3):
                    pixels[i*4+k]=col[k]*(1.-occlusion)
                if filled[i] and min(u,v,1-u-v)>1.e-5: overlap+=1
                filled[i]=1
    log('Interior UV samples drawn more than once',overlap)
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
    image=bpy.data.images.new('SpotterDrone_Albedo',width=size,height=size,alpha=False,float_buffer=False)
    image.colorspace_settings.name='sRGB'
    image.pixels.foreach_set(pixels)
    image.update()
    image.pack()
    for m in {mat for ob in objects for mat in ob.data.materials}:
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

def setup_ground(scene):
    # Render-only ground and sparse chips, all created after GLB export.
    bpy.ops.mesh.primitive_plane_add(size=20,location=(0,0,-.00005))
    plane=bpy.context.object
    mat=bpy.data.materials.new('Desert')
    if not mat.node_tree: mat.use_nodes=True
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
    if not world.node_tree: world.use_nodes=True
    env=world.node_tree.nodes.get('Background')
    env.inputs['Color'].default_value=(.78,.848,1,1)
    env.inputs['Strength'].default_value=.465
    sun=link('Noon',bpy.data.lights.new('Noon','SUN'))
    sun.data.energy=3.08
    sun.data.color=(1,.941,.848)
    sun.data.angle=radians(2.6)
    sun.rotation_euler=Vector((-.213,-.114,1)).to_track_quat('Z','Y').to_euler()

def preview():
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=10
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
            cam.location=(.009,.005,3)
            cam.rotation_euler=(0,0,pi)
            cam.data.ortho_scale=.963
            scene.render.resolution_x,scene.render.resolution_y=1400,1400
        else:
            bearing=radians(32)
            elevation=radians(50)
            rel=Vector((cos(elevation)*sin(bearing),-cos(elevation)*cos(bearing),sin(elevation)))
            cam.location=Vector((.011,.007,.099))+rel*3.
            cam.rotation_euler=(-rel).to_track_quat('-Z','Y').to_euler()
            cam.data.ortho_scale=1.17
            scene.render.resolution_x,scene.render.resolution_y=1500,1220
        title='preview'+('-top' if top else '')+'.png'
        scene.render.filepath=str(HERE/title)
        bpy.ops.render.render(write_still=True)
        log('Rendered',title)

def build():
    clear()
    objects,tags=model()
    unwrap(objects,tags)
    bake(objects,tags)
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
    def near(a,b,tol=1.e-5):
        return len(a)==len(b) and all(abs(u-v)<tol for u,v in zip(a,b))
    def xyz(p):
        return '('+', '.join(f'{v:.4f}' if abs(v)>.000005 else '0' for v in p)+')'
    def y_up(p):
        return p[0],p[2],-p[1]
    assert len(doc['nodes'])==8 and len(doc['meshes'])==6
    raw={n['name']:n for n in doc['nodes']}
    assert set(raw)==set(PARENTS)
    assert {m['name'] for m in doc['materials']}=={s[0] for s in spec}
    assert len(doc['materials'])==5
    for m in doc['materials']:
        idx=m['pbrMetallicRoughness']['baseColorTexture']['index']
        assert doc['textures'][idx]['source']==0
    indexed={}
    for name,node in raw.items():
        assert near(node.get('rotation',(0,0,0,1)),(0,0,0,1))
        assert near(node.get('scale',(1,1,1)),(1,1,1))
        assert near(node.get('translation',(0,0,0)),y_up(point(ORIGINS[name])))
        assert 'matrix' not in node
        if 'mesh' not in node: continue
        prim=doc['meshes'][node['mesh']]['primitives']
        assert all(p.get('mode',4)==4 and 'TEXCOORD_0' in p['attributes'] and
                   'TEXCOORD_1' not in p['attributes'] for p in prim)
        indexed[name]=sum(doc['accessors'][p['indices']]['count']//3 for p in prim)
    stored=sum(indexed.values())
    log('Indexed triangles in file',stored)
    assert 2000<=stored<=4500
    clear()
    bpy.ops.import_scene.gltf(filepath=str(GLB),merge_vertices=False)
    bpy.context.view_layer.update()
    objects=bpy.context.scene.objects
    assert set(objects.keys())==set(PARENTS)
    pos=[]
    rows=[]
    total=0
    for name,parent in PARENTS.items():
        ob=objects[name]
        actual=ob.parent.name if ob.parent else None
        assert actual==parent
        assert ob.type==('EMPTY' if name in ('ChinaSpotterDrone','Props') else 'MESH')
        loc=ob.matrix_world.translation
        assert near(loc,point(ORIGINS[name]))
        assert near(ob.matrix_world.to_euler(),(0,0,0))
        nt=0
        if ob.type=='MESH':
            me=ob.data
            me.calc_loop_triangles()
            nt=len(me.loop_triangles)
            assert nt==indexed[name]
            pos.extend(ob.matrix_world@v.co for v in me.vertices)
            assert len(me.uv_layers)==1
            if name.startswith('Prop'):
                # A full turn clears even the inside of the polygonal guard.
                r=max(hypot(v.co.x,v.co.y) for v in me.vertices)
                assert r < .001*(RADIUS-RIM)*cos(pi/SIDES)
            if name=='Turret':
                glass=[t for t in me.loop_triangles if me.materials[t.material_index].name=='Glass']
                assert glass and all(me.vertices[k].co.y<-.039 for t in glass for k in t.vertices)
        total+=nt
        log(ob.name,ob.type,'parent',actual,nt,'triangles, origin',xyz(loc),'rotation',xyz(ob.matrix_world.to_euler()))
        rows.append(f'| `{name}` | {ob.type.lower()} | {parent or "—"} | {nt:,} | {xyz(loc)} | {xyz(y_up(loc))} |')
    assert total==stored
    low=tuple(map(min,zip(*pos)))
    high=tuple(map(max,zip(*pos)))
    dim=tuple(v-u for u,v in zip(low,high))
    log('Bounds in Blender',xyz(low),'to',xyz(high),'XYZ dimensions',xyz(dim))
    assert near(dim,(.8,.8,.20),.03) and near(dim[:2],(.8,.8))
    assert abs(low[2])<1.e-6
    contact=[p for p in pos if abs(p.z)<1.e-6]
    assert {(1 if p.x>0 else -1,1 if p.y>0 else -1) for p in contact}=={(x,y) for x,y,a in CORNERS}
    assert all(abs(abs(p.x)-.135)<.010 and abs(abs(p.y)-.122)<.024 for p in contact)
    names=sorted({m.name for o in objects if o.type=='MESH' for m in o.data.materials})
    assert set(names)=={s[0] for s in spec}
    log('Materials',names)
    images={n.image for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes if n.type=='TEX_IMAGE'}
    assert len(images)==1 and tuple(next(iter(images)).size)==(1024,1024)
    share,density=coverage(objects)
    assert .08<=share<=.12 and .35<=density<=.45
    log('Verified',total,'triangles. TeamColor share',f'{share:.2%}')
    notes=f"""# China Spotter Drone

The exported file `spotter-drone.glb` contains one unarmed, static game model. These measurements come from the GLB index buffers and the re-imported meshes in Blender {bpy.app.version_string}.

## Geometry

- **{total:,} triangles**, matching the GLB indices and the imported scene.
- **{dim[0]:.3f} × {dim[1]:.3f} × {dim[2]:.3f} tiles** in Blender XYZ. One unit is one tile. Use `lengthTiles = 0.8`.
- The Blender bounds run from {xyz(low)} to {xyz(high)}. The four feet touch Z = 0. The antennas are the highest points.
- **{size:,} bytes** ({size/1000000:.3f} MB).

| Node | Type | Parent | Triangles | Blender origin XYZ | glTF origin XYZ |
|---|---|---|---:|---|---|
{chr(10).join(rows)}

All origins are in tiles. Each parent is at the ground centre, so the local and world origins agree. All nodes have zero rotation and unit scale. The front points along Blender −Y and glTF +Z. In the overhead preview the nose points up.

`Body` includes the four fixed motor cases and guards, the arms, gear, battery and aerials. `Prop1` through `Prop4` are front left, front right, back left and back right as seen looking forward. The blade angles are in the mesh geometry. Each pair turns about its own hub on Blender Z or glTF Y. `Turret` swivels about the vertical axis through the camera ball, with the lens facing forward at rest.

## Surface

- The five materials are {", ".join("`"+m+"`" for m in names)}.
- **TeamColor covers {share:.2%}** of the overhead silhouette. A depth pass counts only the closest surface at each occupied pixel, including all moving parts and excluding the ground, shadows and empty space. The four rings and battery lid carry this material.
- The olive and brown spray masks cover **{density:.2%}** of the visible overhead `Paint` surface, weighted by the soft edges.
- All meshes share one UV layout and a single embedded 1024 × 1024 base-colour JPEG at quality 88. The image has `bufferView` {doc["images"][0]["bufferView"]} and no `uri`. The bake includes surface seams, hatch edges, wear, dust, grime and soot. Roughness and metalness use constants per material.

## Rebuild and verification

Run these commands from this folder. The first builds the model, bakes the atlas, exports, re-imports and renders both previews. The second independently re-imports and checks the saved file in a fresh Blender process.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python-exit-code 1 --python build.py -- --verify
```

The previews use orthographic cameras at 50° and 90° above the desert surface. The ground and lighting are created only after importing the exported asset. The GLB has no cameras, lights or animations.

## Limitations

The forward-facing lens sits below the nose and is hidden from directly above. The guard rims are thin enough to become subpixel in small overhead views. The optional roughness map is omitted. The base-colour bake succeeded and no required deliverable was skipped.
"""
    NOTES.write_text(notes,encoding='utf-8')

if __name__=='__main__':
    flags=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if '--verify' not in flags and '--preview' not in flags:
        build()
    verify()
    if '--verify' not in flags:
        preview()
