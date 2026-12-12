"""Expeditionary pump station. Run with Blender 5.3.1 --background --factory-startup.
Geometry, atlas, PBR bake, export and photographs are made here without source assets.
"""
import bpy, numpy as np
from mathutils import Vector as V, Matrix
from math import pi, sin, cos, atan2, radians, ceil
import os, sys, random, struct, json, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
draft = '--draft' in args
start_time = time.monotonic()
def report(*s):
    print('%5.1fs' % (time.monotonic()-start_time), *s, flush=True)

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene

def glb_info():
    data = Path('oil-well.glb').read_bytes()
    length = struct.unpack_from('<I',data,12)[0]
    return json.loads(data[20:20+length]), len(data)

def coverage(sc):
    from mathutils.bvhtree import BVHTree
    vertices,polys,flags=[],[],[]
    for key in ('Base','Beam','Crank','Masts'):
        o=sc.objects[key]
        first=len(vertices)
        vertices.extend(o.matrix_world@v.co for v in o.data.vertices)
        for p in o.data.polygons:
            polys.append(tuple(i+first for i in p.vertices))
            flags.append(o.data.materials[p.material_index].name=='TeamColor')
    tree=BVHTree.FromPolygons(vertices,polys,all_triangles=True)
    total=tint=0
    for i in range(480):
        for j in range(480):
            k=tree.ray_cast(((i+.5)/240-1,(j+.5)/240-1,2),(0,0,-1))[2]
            if k is not None:
                total+=1
                tint+=flags[k]
    return tint/total

def sweep(sc):
    # Solve the side-view four-bar geometry at quarter-degree intervals.
    # Check bounds of the complete rigid Beam, including the two pitmans.
    b=sc.objects['Beam']
    c=sc.objects['Crank']
    a0=radians(3)
    crank_start=radians(5)
    px=c.location.x-b.location.x
    pz=c.location.z-b.location.z
    def joint(angle):
        return px-.147*np.cos(angle),pz+.147*np.sin(angle)
    cx,cz=joint(crank_start)
    length=np.hypot(.618*cos(a0)+.014*sin(a0)-cx,.014*cos(a0)-.618*sin(a0)-cz)
    x,z=joint(np.arange(1440)*pi/720)
    r=np.hypot(.618,.014)
    d=np.hypot(x,z)
    phi=np.arctan2(z,x)+np.arccos((r*r+d*d-length*length)/(2*r*d))
    angles=atan2(.014,.618)-phi
    high=0
    verts=np.array([(v.co.x,v.co.z) for v in b.data.vertices])
    for a in angles-a0:
        rot=verts@np.array([[cos(a),-sin(a)],[sin(a),cos(a)]])
        high=max(high,b.location.z+rot[:,1].max())
        assert np.min(rot[:,1])+b.location.z>0 and np.max(abs(rot[:,0]+b.location.x))<1
    radius=max(np.hypot(v.co.x,v.co.z) for v in c.data.vertices)
    assert radius+abs(c.location.x)<1 and radius<c.location.z and c.location.z+radius<1.6
    print('Beam pitch bounds in degrees',np.degrees([angles.min(),angles.max()]),'max height',high)
    assert high<=1.6

def verify():
    sc=clear()
    bpy.ops.import_scene.gltf(filepath=str(HERE/'oil-well.glb'))
    sc.view_layers[0].update()
    gl, size=glb_info()
    counts={}
    limits={}
    slots={}
    def extents(objs):
        a=np.array([tuple(o.matrix_world@p.co) for o in objs if o.type=='MESH' for p in o.data.vertices])
        return np.round([a.min(0),a.max(0)],6)
    for o in sc.objects:
        print(o.name,'parent',o.parent and o.parent.name,'pivot',tuple(round(f,6) for f in o.location))
        if o.type=='MESH':
            counts[o.name]=sum(len(p.vertices)-2 for p in o.data.polygons)
            limits[o.name]=extents([o]).tolist()
            slots[o.name]=[m.name for m in o.data.materials]
            print('   ',counts[o.name],'triangles, min/max',limits[o.name], 'materials',slots[o.name])
            assert len(o.data.uv_layers)==1
    lo,hi=extents(sc.objects)
    n=sum(counts.values())
    print('TOTAL',n,'bounds',lo,hi,'size',hi-lo,'bytes',size)
    print('Materials',list(bpy.data.materials.keys()),'textures',[(i.name,list(i.size)) for i in bpy.data.images if i.type=='IMAGE'])
    print('GLB images',[(i.get('name'),i['mimeType']) for i in gl['images']])
    assert {o.name for o in sc.objects}=={'OilWell','Base','Beam','Crank','Masts','Scaffold','Rubble'}
    root=sc.objects['OilWell']
    assert root.type=='EMPTY' and root.location.length<1e-5 and len(root.children)==6
    assert all(o.parent==root for o in sc.objects if o!=root)
    assert np.max(np.abs(lo-[-1,-1,0]))<1e-5 and np.max(abs(hi[:2]-1))<1e-5 and hi[2]<=1.6
    assert limits['Rubble'][1][2]<=.3 and 6000<=n<=12000 and size<5000000
    assert 'animations' not in gl and 'cameras' not in gl and len(gl['images'])==3
    assert 'TeamColor' in bpy.data.materials and set(bpy.data.materials.keys())<=set(('Paint','TeamColor','Olive','Dark','Metal','Glass'))
    assert n==sum(gl['accessors'][p['indices']]['count']//3 for m in gl['meshes'] for p in m['primitives'])
    assert len(gl['textures'])==3 and len(gl['materials'])==6
    assert all(mat['normalTexture'] for mat in gl['materials'])
    assert all('bufferView' in img for img in gl['images'])
    for image in gl['images']:
        color=image['name']=='Station_Albedo'
        assert list(bpy.data.images[image['name']].size)==[2048 if color else 1024]*2
        assert image['mimeType']==('image/png' if image['name']=='Station_Normal' else 'image/jpeg')
    assert all(abs(a-b)<1e-6 for a,b in zip(sc.objects['Beam'].location,(-.115,-.26,1.128)))
    assert all(abs(a-b)<1e-6 for a,b in zip(sc.objects['Crank'].location,(.447,-.26,.495)))
    team=next(m for m in gl['materials'] if m['name']=='TeamColor')
    assert np.allclose(team['pbrMetallicRoughness']['baseColorFactor'],[.32314321]*3+[1])
    pct=coverage(sc)
    print('TeamColor overhead visibility %.2f%%' % (pct*100))
    assert .08<=pct<=.12
    sweep(sc)
    print('PASS')
if '--verify' in args:
    verify()
    sys.exit(0)

scene=clear()
rng=random.Random(7809)
Z=V((0,0,1))
Y=V((0,1,0))
X=V((1,0,0))
I=Matrix.Identity(3)
def rot(t,axis='Z'):
    return Matrix.Rotation(radians(t),3,axis)
def basis(d):
    w=V(d).normalized()
    u=(Y if abs(w.y)<.98 else Z).cross(w).normalized()
    return Matrix([u,w.cross(u),w]).transposed()

# Surface recipes. Values are dry, unlit sRGB paint, perceptual roughness and metalness.
swatches={
    'tan':('Paint','b49f7c',.79,.04),'bone':('Paint','c6b597',.76,.04),
    'dune':('Paint','a18c69',.82,.07),'brown':('Paint','867457',.78,.08),
    'canvas':('Paint','b3a484',.9,0),'fill':('Paint','8d8068',.91,0),
    'slab':('Paint','a29580',.92,0),'dust':('Paint','796c55',.95,0),
    'od':('Olive','626347',.79,.05),'sage':('Olive','747458',.85,.04),
    'night':('Dark','292b2a',.58,.29),'iron':('Dark','42433e',.61,.34),
    'rubber':('Dark','232420',.86,0),'oil':('Dark','201c18',.32,.02),
    'steel':('Metal','676861',.55,.46),'zinc':('Metal','88877d',.56,.47),
    'rod':('Metal','b8bab2',.32,.72),'wire':('Metal','55554e',.72,.31),
    'milk':('Glass','d6d4c1',.42,.05),'lens':('Glass','314549',.29,.2),
    'team':('TeamColor','fafafa',.8,.035)
}
materials={}
for name,_,_,_ in swatches.values():
    if name not in materials:
        mat=bpy.data.materials.new(name)
        mat.use_nodes=True
        mat.use_backface_culling=False
        materials[name]=mat
root=bpy.data.objects.new('OilWell',None)
scene.collection.objects.link(root)
root.empty_display_size=.14
class Part:
    def __init__(self,name,pivot=(0,0,0)):
        self.name=name
        self.pivot=V(pivot)
        self.verts=[]
        self.polys=[]
        self.surface=[]
    def face(self,ids,sw,tag='',smooth=False):
        self.polys.append(ids)
        self.surface.append((sw,tag,smooth))
    def add(self,vs):
        k=len(self.verts)
        self.verts.extend([M@V(p)+off for p in vs])
        return k
    def create(self):
        mesh=bpy.data.meshes.new(self.name+' geometry')
        mesh.from_pydata([v-self.pivot for v in self.verts],[],self.polys)
        mesh.update()
        self.obj=o=bpy.data.objects.new(self.name,mesh)
        scene.collection.objects.link(o)
        o.parent=root
        o.location=self.pivot
        names=list(dict.fromkeys(swatches[s][0] for s,t,sm in self.surface))
        for name in names: mesh.materials.append(materials[name])
        for p,(s,t,sm) in zip(mesh.polygons,self.surface):
            p.material_index=names.index(swatches[s][0])
            p.use_smooth=sm
        self.tris=sum(len(f)-2 for f in self.polys)
        self.uv=mesh.uv_layers.new(name='Station')
        report(self.name,self.tris,'triangles',names)
        return o

M,off=I,V((0,0,0))
def local(p=(0,0,0),matrix=I):
    global M,off
    M,off=matrix,V(p)
def solid(ring0,ring1,sw,tag='',caps=True,smooth=False,top=None,top_tag=''):
    n=len(ring0)
    k=part.add(ring0+ring1)
    for i in range(n):
        j=(i+1)%n
        part.face((k+i,k+j,k+n+j,k+n+i),sw,tag,smooth)
    if caps:
        part.face(tuple(range(k+n-1,k-1,-1)),sw,'base' if tag=='floor' else tag)
        part.face(tuple(range(k+n,k+n+n)),top or sw,top_tag or tag)
def outline(w,d,b=0):
    x=w/2;y=d/2
    if not b: return [(-x,-y),(x,-y),(x,y),(-x,y)]
    b=min(b,x*.97,y*.97)
    return [(-x+b,-y),(x-b,-y),(x,-y+b),(x,y-b),(x-b,y),(-x+b,y),(-x,y-b),(-x,-y+b)]
def box(p,size,sw='tan',mat=I,b=0,tag='',top=None,top_tag=''):
    w,d,h=size
    shape=outline(w,d,b)
    def ring(z): return [V(p)+mat@V((x,y,z)) for x,y in shape]
    solid(ring(-h/2),ring(h/2),sw,tag,top=top,top_tag=top_tag)
def beam(a,b,w,sw='tan',d=None,tag='',angle=0):
    e=V(b)-V(a)
    box(V(a)+e*.5,(w,d or w,e.length),sw,basis(e)@rot(angle),tag=tag)
def pipe(a,b,r,sw='iron',n=8,r2=None,caps=True,tag='round',smooth=True):
    e=V(b)-V(a); R=basis(e)
    uv=[R@V((cos(2*pi*j/n),sin(2*pi*j/n),0)) for j in range(n)]
    solid([V(a)+p*r for p in uv],[V(b)+p*(r2 or r) for p in uv],sw,tag,caps,smooth,top_tag='disc')
def cyl(p,r,h,sw='tan',n=10,axis=Z,**kw):
    v=V(axis)*(h/2)
    pipe(V(p)-v,V(p)+v,r,sw,n,**kw)
def plate(shape,y,d,sw,tag=''):
    # Extruded plate cut in the XZ plane. Positive winding looks toward -Y.
    if sum(x*z1-x1*z for (x,z),(x1,z1) in zip(shape,shape[1:]+shape[:1]))<0:
        shape=shape[::-1]
    def ring(at): return [(x,at,z) for x,z in shape]
    solid(ring(y+d*.5),ring(y-d*.5),sw,tag)
def line(pts,r,sw='iron',n=6):
    # Continuous, open ended tube with mitred bends.
    t=[(V(b)-V(a)).normalized() for a,b in zip(pts,pts[1:])]
    u=basis(t[0])@X
    k=len(part.verts)
    for i,p in enumerate(pts):
        v=(t[max(0,i-1)]+t[min(i,len(t)-1)]).normalized()
        d=v.cross(u).normalized()
        u=d.cross(v)
        part.add([V(p)+r*(u*cos(2*pi*j/n)+d*sin(2*pi*j/n)) for j in range(n)])
        if i:
            for j in range(n):
                a=k+(i-1)*n+j; b=k+(i-1)*n+(j+1)%n
                part.face((a,b,b+n,a+n),sw,'round',True)
def strip(a,b,w,sw='wire',u=Z):
    # A single double-sided ribbon for wire and expanded mesh.
    d=V(u)*w*.5
    k=part.add([V(a)-d,V(b)-d,V(b)+d,V(a)+d])
    part.face((k,k+1,k+2,k+3),sw,'round')
def ring(p,r,w,sw='iron',axis=Z,n=10,seg=4,t0=0,t1=360):
    R=basis(axis)
    pts=[V(p)+R@V((r*cos(radians(t)),r*sin(radians(t)),0)) for t in np.linspace(t0,t1,n+1)]
    line(pts,w,sw,seg)

post=(-.115,-.26,1.128)
shaft=(.447,-.26,.495)
base=Part('Base')
rocker=Part('Beam',post)
crank=Part('Crank',shaft)
mast=Part('Masts')
scaffold=Part('Scaffold')
rubble=Part('Rubble')
parts=[base,rocker,crank,mast,scaffold,rubble]
part=base
# Shallow chamfered precast foundation, cast plinth and twin skid channels.
box((0,0,.021),(2,2,.042),'slab',b=.042,tag='floor',top_tag='yard')
box((.152,-.26,.065),(1.58,.553,.046),'slab',b=.024,tag='curb')
for y in (-.452,-.068):
    box((.155,y,.116),(1.515,.064,.061),'iron')
    box((.155,y,.147),(1.535,.083,.017),'dune')
    for x in (-.517,.148,.819):
        box((x,y,.103),(.111,.136,.026),'brown')
        cyl((x,y,.163),.018,.018,'steel',6)
for x in (-.536,.106,.39,.802):
    box((x,-.26,.131),(.055,.399,.047),'brown')

# Splayed samson post. Ribbed flanges run up the outside faces of the columns.
local(post)
for side in [-1,1]:
    a,b=-.384,.269
    for foot,top in [(a,-.051),(b,.05)]:
        p=V((foot,side*.19,-.972)); q=V((top,side*.101,-.083))
        beam(p,q,.069,'dune',.052)
        beam(p+Y*(side*.03),q+Y*(side*.03),.086,'tan',.017)
        beam(p+Y*(side*.041),q+Y*(side*.041),.019,'bone',.008)
        box((foot,side*.19,-.953),(.139,.116,.038),'brown')
        for j in [-1,1]:
            cyl((foot+j*.05,side*.19,-.928),.012,.02,'steel',6)
    beam((-.283,.163*side,-.677),(.201,.163*side,-.677),.038,'dune')
    beam((-.27,side*.162,-.673),(.127,side*.129,-.384),.025,'brown')
    beam((.197,side*.162,-.673),(-.172,side*.129,-.384),.025,'brown')
    plate([(-.144,-.267),(.109,-.267),(.078,-.1),(-.094,-.1)],side*.139,.02,'tan','panel')
for x in (-.033,.033):
    beam((x,-.123,-.096),(x,.123,-.096),.052,'iron')
box((0,0,-.077),(.231,.329,.04),'dune')
for j in [-1,1]:
    y=j*.138
    box((0,y,-.05),(.196,.062,.039),'iron')
    cyl((0,y,0),.069,.058,'iron',12,Y)
    cyl((0,y*1.24,0),.05,.019,'steel',12,Y)
    cyl((0,y*1.33,0),.027,.018,'night',8,Y)
cyl((0,0,0),.036,.327,'steel',10,Y)
local()
# Offset reduction drive and guarded belt. The shaft goes through both eccentric hubs.
box((.45,-.26,.204),(.374,.278,.097),'dune',b=.025)
plate([(.274,.232),(.62,.232),(.62,.433),(.536,.56),(.378,.56),(.274,.396)],-.26,.23,'dune','panel')
box((.45,-.26,.564),(.176,.253,.026),'tan',b=.012)
box((.45,-.26,.583),(.123,.126,.015),'iron')
cyl(shaft,.05,.404,'night',12,Y)
for j in [-1,1]:
    cyl((.447,-.26+j*.13,.495),.097,.035,'iron',12,Y)
    for x in [.324,.382,.44,.498,.556]:
        box((x,-.26+j*.119,.331),(.017,.015,.145),'tan')
# Finned horizontal motor and a narrow sheet-metal belt enclosure.
box((.819,-.26,.172),(.24,.37,.041),'brown')
cyl((.827,-.257,.287),.102,.25,'od',12,Y)
for y,r,h,s in [(-.404,.106,.06,'sage'),(-.438,.087,.01,'iron'),(-.448,.064,.013,'night'),(-.137,.113,.035,'sage')]:
    cyl((.827,y,.287),r,h,s,12,Y,tag='grate' if s=='night' else 'round')
for a in range(0,181,30):
    q=rot(a,'Y')@X
    box(V((.827,-.257,.287))+V((q.x,0,-q.z))*.103,(.016,.198,.017),'sage',rot(-a,'Y'))
box((.919,-.252,.325),(.076,.106,.082),'od',tag='panel')
plate([(.509,.31),(.853,.208),(.91,.238),(.916,.32),(.86,.372),(.55,.438),(.507,.411)],-.081,.06,'brown','grate')
# Beam, cap plates, nose arc, replaceable arc shoes and bridle attachment.
beam_angle=3.0
local(post,rot(beam_angle,'Y'))
part=rocker
box((.051,0,.027),(1.207,.087,.12),'dune',tag='beam')
for z in (-.04,.098):
    box((.048,0,z),(1.24,.157,.023),'tan')
for x in (-.49,-.256,-.086,.08,.324,.568):
    for j in [-1,1]:
        box((x,.055*j,.03),(.019,.031,.117),'bone')
for x,w in [(-.301,.393),(.307,.427)]:
    box((x,0,.114),(w,.155,.013),'team',tag='panel')
for x in (-.52,-.063,.063,.571):
    box((x,0,.116),(.052,.158,.022),'bone')
    for j in [-1,1]: cyl((x,j*.052,.133),.011,.014,'iron',6)
box((.626,0,.029),(.079,.191,.168),'brown')
cyl((.618,0,.014),.04,.42,'iron',10,Y)
for j in [-1,1]:
    cyl((.618,j*.118,.014),.062,.049,'dune',10,Y)
    cyl((.618,j*.217,.014),.029,.02,'steel',8,Y)

radius=.737
def arc(a,r=radius):
    return (-r*cos(radians(a)),r*sin(radians(a)))
angles=[-31,-25,-18,-11,-4,3,10,17,21]
# Curved outer skin with two rolled rails and webbed cheek plates.
outer=[arc(a) for a in angles]
plate(outer+[arc(a,.711) for a in angles[::-1]],0,.194,'iron')
for j in [-1,1]:
    y=j*.099
    cheek=[arc(a,.73) for a in angles]+[(-.523,.229),(-.45,.108),(-.45,-.046),(-.573,-.336)]
    plate(cheek,y,.024,'dune','cheek')
    plate([arc(a,.742) for a in angles]+[arc(a,.702) for a in angles[::-1]],j*.116,.019,'bone')
    for a,b in zip(cheek[-4:],cheek[-3:]):
        beam((a[0],y*1.18,a[1]),(b[0],y*1.18,b[1]),.026,'tan')
    # Recessed stiffener bays picked out with contrasting dark liners.
    plate([(-.654,.163),(-.55,.175),(-.487,.078),(-.661,.001)],j*.112,.006,'brown')
    plate([(-.67,-.032),(-.497,.018),(-.582,-.259),(-.638,-.27)],j*.112,.006,'brown')
    beam((-.707,y*1.18,-.075),(-.452,y*1.18,.057),.032,'tan')
    for a in (-24,-4,15):
        x,z=arc(a,.678)
        cyl((x,j*.124,z),.014,.022,'steel',6,Y)
    for x,z in [(-.498,.09),(-.498,-.016)]:
        cyl((x,j*.122,z),.017,.024,'iron',6,Y)
box((-.593,0,.225),(.146,.178,.021),'tan',rot(-3,'Y'))
cyl((-.628,0,.246),.026,.221,'iron',8,Y)
# The bridle follows the guide surface to its vertical tangent in the exported rest pose.
for j in [-1,1]:
    pts=[(-.619,j*.063,.268)]
    pts.extend((arc(a,.748)[0],j*.063,arc(a,.748)[1]) for a in (20,14,7,0,-3))
    line(pts,.008,'night',5)
local()
# Fan-shaped iron balance weights on the two cranks. Pin opposite the weights.
part=crank
local(shaft,rot(5,'Y'))
for j in [-1,1]:
    y=j*.173
    plate([(-.18,-.035),(.21,-.064),(.21,.064),(-.18,.035)],y,.048,'brown')
    rim=[(.292*cos(radians(t)),.292*sin(radians(t))) for t in range(-44,45,11)]
    shape=rim+[(.116,.102),(.151,.008),(.116,-.102)]
    plate(shape,y,.074,'iron')
    plate([(u*.949,v*.929) for u,v in shape],y+j*.04,.014,'dune','panel')
    cyl((0,y+j*.021,0),.067,.061,'tan',12,Y)
    cyl((0,y+j*.059,0),.04,.022,'iron',10,Y)
    cyl((0,y+j*.074,0),.026,.016,'zinc',6,Y)
    for s in (-1,1):
        cyl((.204,y+j*.055,s*.09),.014,.014,'night',6,Y)
    cyl((-.147,y,0),.046,.105,'iron',10,Y)
    cyl((-.147,j*.251,0),.027,.025,'zinc',8,Y)
pin=off+M@V((-.147,0,0))
tail=V(post)+rot(beam_angle,'Y')@V((.618,0,.014))
local()
part=rocker
for j in [-1,1]:
    a=pin+j*.22*Y
    b=tail+j*.189*Y
    beam(a,b,.039,'tan',.028)
    for p in (a,b):
        cyl(p,.047,.044,'brown',10,Y)
        cyl(p+Y*(.027*j),.022,.019,'steel',8,Y)
    pipe(a.lerp(b,.36),a.lerp(b,.55),.028,'iron',6)
report('drive and frame',sum(sum(len(f)-2 for f in obj.polys) for obj in parts))


# Wellhead, polished rod and the pair of taut wire ropes.
part=base
wx,wy=-.863,-.26
for j in [-1,1]:
    pipe((wx,wy+j*.063,1.129),(wx,wy+j*.064,.523),.0075,'night',5,caps=False)
box((wx,wy,.523),(.039,.146,.033),'steel')
for z,r,h,s in [(.072,.113,.06,'iron'),(.108,.081,.023,'brown'),(.239,.043,.25,'steel'),
                (.154,.071,.026,'night'),(.27,.068,.031,'dune'),(.34,.057,.034,'night'),
                (.396,.034,.088,'iron'),(.469,.016,.146,'rod'),(.545,.023,.029,'iron')]:
    cyl((wx,wy,z),r,h,s,8)
def wheel(p,axis,r=.049):
    ring(p,r,.0075,'brown',axis,8,3)
    v=basis(axis)@X*r
    beam(V(p)-v,V(p)+v,.011,'iron')
def gauge(x,y,z):
    pipe((x,y,z-.175 if z>.39 else z-.084),(x,y,z),.009,'steel',5,caps=False)
    cyl((x,y,z),.041,.03,'iron',9,Y)
    cyl((x,y-.017,z),.033,.007,'milk',9,Y)
    strip((x-.012,y-.022,z-.011),(x+.016,y-.022,z+.019),.007,'night',X)
pipe((wx,-.389,.217),(wx,.586,.217),.031,'iron',8,caps=False)
for y in [-.36,-.192,.014,.28]:
    cyl((wx,y,.217),.052,.028,'dune',8,Y)
cyl((wx,-.41,.217),.018,.075,'steel',6,Y)
wheel((wx,-.451,.217),Y,.066)
pipe((wx,wy,.307),(-.681,wy,.307),.021,'iron',6)
cyl((-.765,wy,.307),.04,.035,'dune',6,X)
gauge(-.703,wy,.376)
box((wx,.121,.121),(.064,.043,.154),'brown')
box((wx,.121,.062),(.135,.092,.04),'slab')
# Field storage tank, double chime, shallow conical cap, access hatch and breather.
tx,ty=.599,.565
def tc(z,r,h,s,n=24,**kw): cyl((tx,ty,z),r,h,s,n,**kw)
tc(.061,.334,.037,'slab')
tc(.104,.305,.059,'iron')
tc(.352,.294,.47,'tan',tag='tank')
tc(.158,.298,.027,'brown')
tc(.361,.298,.012,'dune')
tc(.556,.297,.039,'team')
tc(.589,.308,.028,'brown')
pipe((tx,ty,.601),(tx,ty,.637),.305,'team',24,r2=.212,caps=False,tag='roof')
tc(.637,.213,.01,'team',tag='roof')
cyl((tx-.08,ty-.035,.65),.092,.018,'iron',14)
cyl((tx-.08,ty-.035,.666),.083,.017,'bone',14,tag='panel')
box((tx-.081,ty-.035,.683),(.074,.015,.022),'steel')
# Two thin courses of tubular handrail protect the hatch side of the roof.
for hh in (.713,.776):
    ring((tx,ty,hh),.269,.007,'steel',Z,14,4,-20,190)
for theta in range(-20,191,35):
    x=tx+.269*cos(radians(theta)); y=ty+.269*sin(radians(theta))
    box((x,y,.69),(.014,.014,.187),'steel')
    box((x,y,.62),(.032,.032,.02),'brown')
for z,r,h,s in [(.655,.022,.103,'steel'),(.714,.041,.023,'night'),(.731,.048,.014,'dune')]:
    cyl((tx+.105,ty+.123,z),r,h,s,8)
# Ladder with rolled hand holds and standoffs at two elevations.
for j in [-1,1]:
    x=tx+.062*j
    line([(x,ty-.338,.052),(x,ty-.338,.689),(x,ty-.32,.715),(x,ty-.286,.715),
          (x,ty-.263,.691),(x,ty-.263,.601)],.011,'steel',5)
    for z in [.152,.511]:
        beam((x,ty-.338,z),(x,ty-.277,z),.016,'brown')
for z in np.arange(.112,.642,.081):
    beam((tx-.059,ty-.338,z),(tx+.059,ty-.338,z),.012,'zinc')
# Return and take-off, drain and twin supported headers with local metering.
line([(tx+.125,ty-.272,.52),(tx+.125,.179,.52),(tx+.125,.15,.49),
      (tx+.125,.15,.16),(tx+.087,.15,.128),(-.347,.15,.128),(-.393,.196,.128),(-.393,.525,.128),(-.393,.565,.204)],.024,'dune',7)
for x in [.002,.389]:
    box((x,.15,.078),(.053,.099,.072),'iron')
    cyl((x,.15,.128),.031,.038,'steel',7,X)
for x in (.181,.658): cyl((x,.15,.128),.04,.023,'iron',7,X)
pipe((wx,.565,.217),(.328,.565,.217),.032,'steel',7)
for x in (-.768,-.627,-.393,-.164,.173):
    cyl((x,.565,.217),.052,.03,'brown',7,X)
for x in [-.63,-.393,-.164]:
    box((x,.565,.219),(.081,.084,.084),'iron')
    pipe((x,.565,.245),(x,.565,.373),.015,'steel',6,caps=False)
    wheel((x,.565,.373),Z,.054)
    beam((x,.565,.056),(x,.565,.186),.029,'dune')
for x in [-.517,-.28]: gauge(x,.565,.402)
# Wire mesh compound with framed access gate. Explicit double sided strands save polygons.
xl,xr,ya,yb=-.783,.044,.293,.818
for x in (xl,xr):
    for y in (ya,yb):
        box((x,y,.264),(.022,.022,.442),'steel')
        box((x,y,.066),(.064,.064,.048),'slab')
def fence(a,b,gate=False):
    a=V(a); b=V(b)
    d=(b-a).normalized()
    for z in [.077,.459]:
        beam(a+z*Z,b+z*Z,.015,'wire')
    for t in np.linspace(0,1,round((b-a).length/.04)+1)[1:-1]:
        p=a.lerp(b,t)
        strip(p+.08*Z,p+.455*Z,.0045,'wire',d)
    for z in np.arange(.12,.45,.04):
        strip(a+float(z)*Z,b+float(z)*Z,.0045,'wire')
    if gate:
        for t in (.05,.53,.56):
            p=a.lerp(b,t)
            beam(p+.071*Z,p+.463*Z,.013,'steel')
        box(a.lerp(b,.548)+.28*Z,(.048,.026,.035),'night')
fence((xl,ya,0),(xr,ya,0),True)
fence((xr,yb,0),(xl,yb,0))
for x in (xl,xr): fence((x,ya,0),(x,yb,0))
# Field radio and power cabinet. A single stepped, tapered whip.
part=mast
px,py=-.117,.711
for x in (px-.091,px+.091):
    box((x,py,.166),(.028,.098,.244),'iron')
box((px,py,.386),(.244,.152,.314),'dune',b=.009,tag='ribs')
box((px,py-.08,.387),(.221,.016,.273),'tan',tag='panel')
box((px,py-.094,.45),(.136,.016,.068),'night')
box((px,py-.105,.45),(.114,.009,.05),'lens')
for z in [.295,.317,.339]:
    box((px-.036,py-.093,z),(.099,.014,.009),'iron')
box((px+.08,py-.094,.345),(.015,.012,.075),'steel')
box((px,py,.556),(.27,.179,.029),'team')
cyl((px+.035,py,.581),.038,.04,'iron',8)
cyl((px+.035,py,.651),.022,.107,'steel',8)
pipe((px+.035,py,.692),(px+.035,py,1.268),.0125,'iron',7,r2=.0075)
pipe((px+.035,py,1.265),(px+.035,py,1.566),.0066,'night',6,r2=.0039)
for z in (.699,1.259): cyl((px+.035,py,z),.015,.027,'night',7)
line([(px+.064,py-.018,.244),(px+.064,py-.018,.15),(px+.035,py-.018,.109),(px-.104,py-.018,.111)],.009,'night',5)
report('with well and storage',sum(sum(len(f)-2 for f in obj.polys) for obj in parts))


part=base
# Gravel baskets with a tensioned fabric liner. Wire grid and fill are baked into the atlas.
def basket(x,y,w,d,h):
    box((x,y,.042+h*.5),(w,d,h),'canvas',b=.014,tag='gabion',top='fill',top_tag='gravel')
    stones=random.Random(int(x*1000))
    for i in range(13):
        p=V((x+stones.uniform(-.117,.117),y+stones.uniform(-.101,.101),.042+h))
        r=stones.uniform(.011,.024)
        k=part.add([p-X*r,p-Y*r*.82,p+X*r*.61,p+Y*r,p+Z*r*.66])
        s=stones.choice(['fill','slab','brown'])
        for j in range(4):
            part.face((k+j,k+(j+1)%4,k+4),s,'rock')
    for t in (-1,1):
        box((x,y+t*(d/2-.003),h+.049),(w,.012,.016),'wire')
        box((x+t*(w/2-.004),y,h+.049),(.011,d,.016),'steel')
        for s in (-1,1):
            beam((x+t*(w/2-.009),y+s*(d/2-.009),.05),
                 (x+t*(w/2-.009),y+s*(d/2-.009),h+.057),.009,'wire')
for i in range(3):
    basket(.196+i*.303,-.787,.297,.262,[.259,.273,.266][i])
# Transport cradle and two capped lubricant drums.
for y in (-.894,-.689):
    box((-.363,y,.074),(.544,.035,.059),'brown')
    for t in [-1,1]: box((-.363+t*.261,y,.156),(.023,.036,.224),'iron')
    box((-.363,y,.272),(.542,.022,.018),'brown')
for x in (-.487,-.24):
    cyl((x,-.79,.203),.102,.29,'od' if x<-.3 else 'dune',12,Y)
    for y in (-.874,-.711):
        cyl((x,y,.203),.108,.018,'iron',12,Y,caps=False)
    cyl((x,-.938,.203),.091,.009,'sage' if x<-.3 else 'tan',10,Y)
    cyl((x+.041,-.947,.241),.014,.013,'night',6,Y)
# Demountable twin floodlights.
fx,fy=-.909,.786
box((fx,fy,.069),(.129,.13,.052),'slab')
cyl((fx,fy,.176),.032,.171,'brown',7)
pipe((fx,fy,.231),(fx,fy,.95),.018,'steel',7,r2=.012)
box((fx,fy,.929),(.038,.248,.025),'iron')
for j in (-1,1):
    p=V((fx,fy+.067*j,.99))
    mat=rot(-18+j*12)@rot(27,'Y')
    box(p,(.064,.118,.088),'iron',mat)
    box(p+mat@X*.034,(.01,.096,.062),'milk',mat)
    box(p+mat@Z*.05,(.091,.128,.014),'dune',mat)
report('assembled',sum(sum(len(f)-2 for f in obj.polys) for obj in parts))

# Construction state. Partial tank shell, pump footings, loose wall panels and staging.
part=scaffold
box((0,0,.021),(2,2,.042),'slab',b=.042,tag='floor',top_tag='buildpad')
for y in (-.451,-.071):
    box((.106,y,.084),(1.501,.11,.084),'slab')
    box((.106,y,.152),(1.429,.062,.052),'iron')
for x in (-.48,.06):
    for y in (-.442,-.077):
        beam((x,y,.177),(x+(.155 if x<0 else -.086),y*.79-.045,.655),.054,'dune')
        box((x,y,.181),(.12,.094,.025),'tan')
# Scaffold tubes are almost square section at this distance. Retain feet, cross-braces
# and two board levels so it reads from the oblique camera.
for x in (-.75,-.024,.722):
    for y in (-.649,.134):
        box((x,y,.542),(.024,.024,1),'steel')
        box((x,y,.056),(.082,.082,.028),'iron')
        for z in (.424,.792):
            box((x,y,z),(.043,.043,.038),'brown')
    for z in (.42,.784,1.014):
        box((x,-.257,z),(.019,.8,.019),'steel')
for y in (-.649,.134):
    for z in (.16,.425,.785,1.014):
        box((-.012,y,z),(1.493,.018,.018),'steel')
    for a,b in [(-.75,-.024),(-.024,.722)]:
        for za,zb in ((.164,.79),(.79,.164)):
            beam((a,y,za),(b,y,zb),.013,'zinc')
for x in [-.75,.722]:
    beam((x,-.649,.16),(x,.134,.787),.016,'steel')
    beam((x,-.649,.787),(x,.134,.16),.016,'steel')
for i in range(3):
    box((-.009,-.577+.076*i,.818),(1.613,.073,.036),'tan' if i!=1 else 'dune',tag='plank')
    box((-.023,.084-.076*i,.451),(1.559,.071,.038),'dune',tag='plank')
    box((.64-.087*i,-.131,.814),(.079,.629,.031),'brown',tag='plank')
for x in (-.576,-.431):
    beam((x,-.923,.045),(x,-.592,.918),.021,'steel')
for i in range(8):
    box((-.504,-.896+i*.041,.124+i*.109),(.171,.018,.019),'zinc')
for j in range(3):
    a=-.569+j*.339
    box((a,.681,.308),(.333,.053,.534 if j!=2 else .39),'tan',tag='ribs')
    box((a-.157,.641,.31),(.023,.038,.537),'dune')
    box((a,.645,.58 if j!=2 else .512),(.34,.035,.028),'bone')
box((-.207,.68,.078),(1.142,.117,.072),'iron')
for i in range(3):
    box((-.273,.381,.072+.049*i),(.86,.316,.047),'dune' if i<2 else 'team',rot(i*4),tag='ribs')
tc(.07,.31,.056,'slab',16)
tc(.192,.296,.216,'tan',16,caps=False,tag='tank')
tc(.103,.286,.011,'iron',16)
tc(.293,.302,.018,'brown',16,caps=False)
for j in range(3):
    box((.306,-.85,.066+j*.05),(.685,.104,.045),'dune',rot(j*3),tag='plank')

# Destroyed state. Collapsed frame, folded sheet, split storage shell, gravel and downed radio.
part=rubble
box((0,0,.018),(2,2,.036),'slab',b=.063,tag='floor',top_tag='burnpad')
def heap(x,y,r,d,h,n,sw):
    pts=[];tops=[]
    for i in range(n):
        t=2*pi*i/n
        w=rng.uniform(.75,1)
        pts.append((x+cos(t)*r*w,y+sin(t)*d*w,.037))
        tops.append((x+cos(t)*r*.53*w,y+sin(t)*d*.5*w,h*rng.uniform(.58,.96)))
    solid(pts,tops,sw,'gravel')
heap(-.094,-.05,.844,.716,.201,13,'dust')
heap(.501,-.658,.433,.295,.138,10,'fill')
heap(-.501,.49,.441,.348,.139,11,'fill')
# Folded corrugated casing, twisted in three sections.
for x,y,z,a,w,d in [(-.215,.34,.111,-32,.967,.26),(.215,-.262,.147,21,.991,.285),(-.45,-.434,.104,-19,.651,.23)]:
    local((x,y,z),rot(a))
    start=V((-.48*w,0,-.056*w))
    for i,ang in enumerate([-19,6,14]):
        R=rot(ang,'Y')
        pivot=start+R@X*(.17*w)
        start+=R@X*(.34*w)
        box(pivot,(.352*w,d,.021),'brown' if i==1 else 'dune',R,tag='ribs')
        for t in [-1,1]:
            box(pivot+Y*(d*t*.485)+Z*.014,(.352*w,.018,.021),'iron',R)
local()
for a,b,s in [((-.803,-.52,.064),(.323,.455,.192),'iron'),((-.87,-.421,.052),(-.089,.471,.157),'tan'),
              ((-.317,.06,.231),(.669,-.564,.071),'brown'),((-.584,-.257,.159),(.627,.072,.175),'iron'),
              ((-.182,-.651,.049),(.317,.398,.232),'tan')]:
    beam(a,b,.058,s,.041)
tc(.069,.302,.061,'iron',14)
for i in range(9):
    a=i*2*pi/14
    b=(i+1)*2*pi/14
    u=V((cos(a),sin(a),0))
    v=V((cos(b),sin(b),0))
    p=V((tx,ty,.086))
    h=rng.uniform(.042,.153)
    k=part.add([p+u*.288,p+v*.288,p+v*.31+h*Z,p+u*.323+(h+.029)*Z])
    part.face((k,k+1,k+2,k+3),'brown','tank')
cyl((.576,.431,.144),.228,.029,'dune',16,rot(16,'Y')@Z)
cyl((.501,.47,.185),.07,.038,'iron',9,rot(16,'Y')@Z)
box((-.545,.623,.162),(.246,.295,.143),'dune',rot(-26)@rot(11,'X'),tag='ribs')
line([(-.464,.596,.186),(-.134,.414,.254),(.19,.01,.206),(.742,-.507,.073)],.014,'steel',6)
cyl((-.459,.592,.185),.031,.106,'night',7,X)
for i in range(56):
    x,y=(.53,-.732) if i%2 else (-.562,.527)
    x+=rng.uniform(-.381,.381); y+=rng.uniform(-.172,.172)
    r=rng.uniform(.016,.061)
    p=V((x,y,.037))
    s=rng.choice(['fill','slab','dust','brown'])
    k=part.add([p-X*r,p-Y*r*.65,p+X*r*.89,p+Y*r,p+Z*r*1.02])
    for j in range(4): part.face((k+j,k+(j+1)%4,k+4),s,'rock')
# The torn-off nose and one of the original drums lie in the spill.
local((-.604,-.203,.138),rot(26)@rot(83,'X'))
plate([(x+.594,z) for x,z in outer]+[(.068,.199),(.122,.064),(.103,-.008),(.003,-.31)],0,.087,'brown','cheek')
plate([(x+.594,z) for x,z in outer]+[(arc(a,.701)[0]+.594,arc(a,.701)[1]) for a in angles[::-1]],0,.124,'iron')
beam((-.116,-.061,-.123),(.127,-.061,.065),.031,'dune')
local((-.416,-.758,.128),rot(-39))
cyl((0,0,0),.096,.271,'od',10,Y)
for y in (-.092,.074): cyl((0,y,0),.101,.018,'iron',10,Y,caps=False)
local()
for i in range(14):
    a=rng.choice([.2,1.69,2.89,3.67,4.9,5.71])+rng.uniform(-.237,.237)
    l=rng.uniform(.721,.859)
    w=rng.uniform(.064,.198)
    box((l*cos(a),l*sin(a),.056),(w,rng.uniform(.026,.077),.03),rng.choice(['dune','brown','iron']),rot(360*rng.random())@rot(7,'Y'))
for obj in parts: obj.create()
report('TOTAL',sum(obj.tris for obj in parts))


def render_previews():
    # Stage and illumination are created after export, and exist only for the two plates.
    scene.render.engine='CYCLES'
    scene.cycles.samples=5 if draft else 32
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.cycles.diffuse_bounces=2
    scene.cycles.glossy_bounces=2
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.04
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.color_depth='8'
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=-.42
    world=bpy.data.worlds.new('Open air')
    scene.world=world
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.71,.81,1,1)
    bg.inputs[1].default_value=.58
    light=bpy.data.lights.new('Sun','SUN')
    light.energy=3.85
    light.angle=radians(3.1)
    light.color=(1,.879,.72)
    sun=bpy.data.objects.new('Sun',light)
    scene.collection.objects.link(sun)
    sun.rotation_euler=V((.66,.365,-1.14)).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.cameras.new('View')
    camera=bpy.data.objects.new('View',cam)
    scene.collection.objects.link(camera)
    scene.camera=camera
    cam.type='ORTHO'
    elev,az=radians(50),radians(26)
    direction=V((sin(az)*cos(elev),-cos(az)*cos(elev),sin(elev)))
    q=(-direction).to_track_quat('-Z','Y')
    camera.rotation_euler=q.to_euler()
    camera.location=direction*8+V((0,0,.391))
    bpy.ops.mesh.primitive_plane_add(size=60,location=(0,0,-.0004))
    sand=bpy.data.materials.new('Photo ground')
    bpy.context.object.data.materials.append(sand)
    sand.use_nodes=True
    nod=sand.node_tree.nodes
    link=sand.node_tree.links.new
    bs=nod.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.98
    pos=nod.new('ShaderNodeNewGeometry').outputs['Position']
    def noise(scale,detail,rough):
        tex=nod.new('ShaderNodeTexNoise')
        link(pos,tex.inputs['Vector'])
        tex.inputs['Scale'].default_value=scale
        tex.inputs['Detail'].default_value=detail
        tex.inputs['Roughness'].default_value=rough
        return tex.outputs['Fac']
    def mix(a,b,x):
        node=nod.new('ShaderNodeMixRGB')
        node.inputs[0].default_value=x
        link(a,node.inputs[1])
        link(b,node.inputs[2])
        return node.outputs[0]
    broad=noise(1.6,6,.65)
    grain=noise(105,3,.72)
    pebble=noise(24,5,.65)
    ramp=nod.new('ShaderNodeValToRGB')
    link(mix(mix(broad,pebble,.33),grain,.39),ramp.inputs[0])
    ramp.color_ramp.elements[0].position=.31
    ramp.color_ramp.elements[0].color=(.082,.052,.032,1)
    ramp.color_ramp.elements[1].position=.68
    ramp.color_ramp.elements[1].color=(.44,.315,.184,1)
    ramp.color_ramp.elements.new(.51).color=(.244,.156,.087,1)
    link(ramp.outputs[0],bs.inputs['Base Color'])
    bump=nod.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.012
    bump.inputs['Strength'].default_value=.56
    link(mix(pebble,grain,.56),bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    for obj in parts: obj.obj.hide_render=obj in (scaffold,rubble)
    scene.render.resolution_x=980 if draft else 1600
    scene.render.resolution_y=840 if draft else 1376
    cam.ortho_scale=3.53
    scene.render.filepath=str(HERE/'preview.png')
    bpy.ops.render.render(write_still=True)
    # Two states on a common ground plane, along camera right. Orthographic projection
    # keeps both views at precisely the same pitch, heading and scale.
    for obj in parts: obj.obj.hide_render=obj not in (scaffold,rubble)
    scaffold.obj.location=-(q@X)*1.485
    rubble.obj.location=(q@X)*1.485
    camera.location=direction*8+V((0,0,.121))
    scene.render.resolution_x=1260 if draft else 2240
    scene.render.resolution_y=540 if draft else 960
    cam.ortho_scale=6.23
    scene.render.filepath=str(HERE/'preview-states.png')
    bpy.ops.render.render(write_still=True)
    report('Previews complete')

# ---------------------------------------------------------------------------
# Bake. Every polygon has a non-overlapping planar chart. A gutter continues
# the material outside its chart. Use the same parameterization in all 3 maps.
N=2048
def layout():
    charts=[]
    for obj in parts:
        for poly,idx,(s,tag,smooth) in zip(obj.obj.data.polygons,obj.polys,obj.surface):
            vs=[obj.verts[i] for i in idx]
            n=poly.normal.copy()
            edge=max([b-a for a,b in zip(vs,vs[1:]+vs[:1])],key=lambda p:p.length_squared)
            # Axial projections keep circular caps and the slab aligned.
            if len(vs)>=7 and abs(n.z)>.98: edge=X
            if len(vs)>=7 and abs(n.y)>.98: edge=X
            v=n.cross(edge).normalized()
            u=v.cross(n).normalized()
            assert u.length>.9,(obj.name,idx)
            def dims(vec):
                p=[vec.dot(a) for a in vs]
                return min(p),max(p)-min(p)
            x0,w=dims(u);y0,h=dims(v)
            if h>w:
                u,v=v,-u
                x0,w=dims(u);y0,h=dims(v)
            origin=n*n.dot(vs[0])+u*x0+v*y0
            density=1.
            if obj in (scaffold,rubble): density=.66
            if tag in ('gabion','gravel','beam','cheek','panel','ribs','tank','roof'): density*=1.47
            if tag=='round': density*=.86
            if n.z<-.6: density*=.52
            if tag=='yard': density=1.97
            if tag=='burnpad': density=.91
            if tag=='buildpad': density=.7
            if tag=='base': density=.05
            if tag=='disc' and w>.29 and s not in ('team','fill'): density*=.49
            # Most caps on flanges are hidden inside their neighbouring parts.
            if s=='team' and n.z>.8: density=1.43
            charts.append((obj,poly.index,origin,u,v,n,w,h,density,s,tag))
    def pack(scale):
        rects=[]
        for i,(_,_,_,_,_,_,w,h,density,s,tag) in enumerate(charts):
            a=max(3,ceil(w*scale*density))
            b=max(3,ceil(h*scale*density))
            rects.append((b+6,a+6,i))
        shelves=[]
        result={}
        top=0
        for dy,dx,i in sorted(rects,reverse=True):
            for line in shelves:
                if line[0]+dx<=N: break
            else:
                if top+dy>N or dx>N: return None
                line=[0,top]
                top+=dy
                shelves.append(line)
            result[i]=(line[0]+3,line[1]+3,dx-6,dy-6)
            line[0]+=dx
        return result
    lo=10;hi=700
    while hi-lo>1:
        s=(lo+hi)//2
        if pack(s):lo=s
        else:hi=s
    rects=pack(lo)
    report('Atlas',len(charts),'charts at',lo,'texels/unit before weighting. Pad',round(2*lo*1.97),'px.')
    lookup=np.zeros((N,N),np.int32)
    props=[(0,0,1,1,1,1,*Z,*X,*Y,*Z,0,0,0)]
    labels=['unused']
    keys=list(swatches)
    for i,(obj,fi,p,u,v,n,w,h,density,s,tag) in enumerate(charts):
        x,y,a,b=rects[i]
        lookup[y-3:y+b+3,x-3:x+a+3]=i+1
        poly=obj.obj.data.polygons[fi]
        for loop,j in zip(poly.loop_indices,obj.polys[fi]):
            q=obj.verts[j]-p
            obj.uv.data[loop].uv=((x+min(a,max(0,u.dot(q)*a/w)))/N,(y+min(b,max(0,v.dot(q)*b/h)))/N)
        if tag not in labels: labels.append(tag)
        props.append((x,y,a,b,w,h,*p,*u,*v,*n,keys.index(s),labels.index(tag),parts.index(obj)))
    return lookup,np.array(props,dtype=np.float32),labels,keys

def rgb(h): return np.array(list(bytes.fromhex(h)),np.float32)
def sat(v): return np.clip(v,0,1)
def interp(a,b,t):return a+(b-a)*t
def ramp(x,a,b): return sat((x-a)/(b-a))
def fade(x):
    x=sat(x)
    return x*x*(3-2*x)
def dist_line(x):return abs((x+.5)%1-.5)
def lerp_color(a,b,t):
    return interp(a,b,t[...,None])
noise_table=np.random.default_rng(73451).random(65536,dtype=np.float32)*2-1
def noise2(x,y,freq=1):
    x=x*freq;y=y*freq
    i=np.floor(x); j=np.floor(y)
    t=fade(x-i);u=fade(y-j)
    p=i.astype(np.int32)+317*j.astype(np.int32)
    return interp(interp(noise_table[p&65535],noise_table[(p+1)&65535],t),
                  interp(noise_table[(p+317)&65535],noise_table[(p+318)&65535],t),u)

def yard(x,y,tag,grain,small,patch,wind,raw):
    # Saw cuts, fine aggregates, dried earth and a seep broken into
    # overlapping menisci, splash marks and older, matte wicking marks.
    c=rgb('a59883')+(grain*12+small*14+patch*13+wind*11+raw*15)[:,None]
    rough=.88+grain*.05
    h=grain*.036+raw*.035+patch*.026
    def drect(x0,y0,rx,ry):return np.maximum(abs(x-x0)-rx,abs(y-y0)-ry)
    rim=np.minimum(1-abs(x),1-abs(y))
    track=np.minimum(dist_line((x+.37)/.72)*.72,dist_line((y+.584)/.821)*.821)
    line=ramp(track,.007,.002)+ramp(rim,.024,.009)*.64
    broken=ramp(grain*.56+small*.55+raw*.37,.52,.92)
    hue=1-.34*line-.08*ramp(track,.025,.007)+.105*ramp(abs(track-.009),.005,.001)-broken*.29
    hue-=.19*ramp(rim+.02*patch,.101,.003)
    h-=.19*line+broken*.23
    rad=np.hypot(x-tx,y-ty)
    if tag!='burnpad':
        skid=drect(.152,-.26,.79,.277)
        foot=np.minimum(skid,rad-.325)
        if tag=='yard':
            for a,b,rx,ry in [(.501,-.79,.445,.132),(-.363,-.79,.267,.113),(-.117,.711,.107,.059),(-.909,.786,.054,.053)]:
                foot=np.minimum(foot,drect(a,b,rx,ry))
            near=np.minimum(abs(y-.15)+ramp(-x,.39,.51)+ramp(x,.72,.86),
                            drect(-.346,.538,.396,.038))
            hue-=.21*ramp(near+.031*patch,.119,.002)
        hue-=.27*ramp(foot+patch*.027+grain*.009,.12,-.004)
        hue-=.12*ramp(foot,.025,.002)
    else:
        hue-=ramp(np.hypot(x,y)+.14*patch+.08*small,.97,.4)*.51
        hue-=.43*ramp(rad+grain*.041,.343,.199)
    c*=hue[:,None]
    edge=patch*.037+small*.018+grain*.009+raw*.006
    rain=noise2(x,y,10)*.05+noise2(x,y,62)*.01
    if tag!='buildpad':
        def pool(x0,y0,a,b):
            return (np.hypot((x-x0)/a,(y-y0)/b)-1)*min(a,b)
        pooldist=np.minimum.reduce([pool(-.849,-.274,.163,.243),pool(-.776,-.493,.122,.175),
                 pool(-.799,-.65,.094,.084),pool(-.864,-.058,.082,.18),
                 pool(-.664,-.311,.104,.097),pool(-.702,-.737,.045,.034),
                 pool(.422,-.533,.125,.047),pool(.755,.193,.111,.073)])
        if tag=='burnpad':pooldist=np.minimum(pooldist,pool(.525,.481,.427,.375))
        # No hard edge along the outer sides of the foundation.
        d=np.maximum(pooldist+edge*.87+rain*.39,.023-rim+.009*small)
        broad=sat(1.1-d*6+patch*.21+grain*.11)*ramp(rim,.002,.027)
        c=lerp_color(c,c*np.array([.46,.388,.338],np.float32),broad*.82)
        specks=ramp(noise2(x,y,69)+small*.29+raw*.18,.684,.99)*ramp(pooldist,.16,.012)
        wet=np.maximum(fade((.008-d)*86),specks)
        dry=ramp(d,.055,.001)*(.72+.13*grain)
        c=lerp_color(c,rgb('372a20'),dry)
        c=lerp_color(c,rgb('191714')+(small*6+raw*4+wind*5)[:,None],wet)
        rough=interp(rough,.30+grain*.034+patch*.055,wet)
        h=h*(1-wet*.86)+wet*.036
    return c,rough,h


def gravel(x,y,a,b,f):
    # Nearest and second-nearest irregular pebbles.
    x=x*61+.25*a;y=y*61+.27*b
    i=np.floor(x);j=np.floor(y)
    d=np.full_like(i,4.);second=d.copy();value=d.copy()
    for u in (-1,0,1):
        for v in (-1,0,1):
            ix=i+u;iy=j+v
            k=ix.astype(np.int32)+123*iy.astype(np.int32)
            dx=ix+.5+.46*noise_table[k&65535]-x
            dy=iy+.5+.46*noise_table[(k+2109)&65535]-y
            g=dx*dx+dy*dy
            second=np.minimum(second,np.maximum(g,d))
            value=np.where(g<d,noise_table[(k+38118)&65535]+dx*.55-dy*.49,value)
            d=np.minimum(d,g)
    line=ramp(second-d,.16,.003)
    return rgb('8a7e69')+(value*34-line*42+f*19+a*14)[:,None],.32*(1-line)+.12*value+f*.08

def bake():
    indices,props,labels,keys=layout()
    colors=np.array([rgb(swatches[s][1]) for s in keys])
    finishes=np.array([swatches[s][2:] for s in keys],np.float32)
    albedo=np.empty((N,N,3),np.float32)
    rm=np.empty((N,N,2),np.float32)
    depth=np.empty((N,N),np.float32)
    rand=np.random.default_rng(92148)
    for ystart in range(0,N,128):
        sl=slice(ystart,ystart+128)
        ids=indices[sl].ravel()
        q=props[ids]
        cx,cy,cw,ch,w,h,ox,oy,oz,ux,uy,uz,vx,vy,vz,nx,ny,nz,sw,tag,part_id=q.T
        sw=sw.astype(np.int32)
        def sel(name):return tag==labels.index(name)
        def paint(name):return sw==keys.index(name)
        i,j=np.indices((128,N),np.float32)
        u=(j.ravel()+.5-cx)/cw*w
        v=(i.ravel()+ystart+.5-cy)/ch*h
        x=ox+ux*u+vx*v
        y=oy+uy*u+vy*v
        z=oz+uz*u+vz*v
        # Keep all surface mottling registered in world space, across seams.
        p=x+.437*y+.21*z;t=y-.43*x+.89*z
        wind=noise2(p,t,3.8)
        patch=noise2(p,t,14)
        small=noise2(p,t,47)
        grain=noise2(p,t,136)
        raw=rand.random(x.shape,dtype=np.float32)*2-1
        streak=noise2((x+.79*y)*121,z*7)
        du=np.minimum(u,w-u);dv=np.minimum(v,h-v)
        d=np.minimum(du,dv)
        c=colors[sw].copy()
        rough=finishes[sw,0]+.031*grain+.019*small
        metal=finishes[sw,1].copy()
        is_sheet=~(sel('round')|sel('disc')|sel('roof')|sel('tank')|sel('grate'))
        broad=is_sheet&ramp(np.minimum(w,h),.012,.044).astype(bool)
        border=ramp(d,.006,0)*broad
        narrow=ramp(d,.0034,.0002)*broad
        shade=1+wind*.048+patch*.049+grain*.046+small*.046+raw*.04
        shade+=.047*np.maximum(nz,0)
        # Fine exposed primer, broken at the edges by sand abrasion.
        fleck=small*.59+grain*.56+raw*.31
        chips=ramp(fleck,.717,1.05)
        darkchip=ramp(fleck+border*.58,.62,.97)
        shade+=.12*border-.09*ramp(abs(d-.009),.004,.0002)*broad
        shade-=.12*chips
        height=raw*.022+grain*.017+small*.015-.088*border
        # Raised lips and pressed-in seams; dark recesses keep their value at game scale.
        inset=sel('panel')|sel('cheek')|sel('beam')
        flange=inset*ramp(abs(d-.016),.005,.001)*ramp(np.minimum(w,h),.041,.078)
        shade-=flange*.205
        height-=.11*flange
        # Directional drying streaks from the raised rim of the vessel.
        r=np.hypot(x-tx,y-ty)
        hoop=sel('tank')|((r>.288)&(r<.299)&(z>.1)&(z<.595)&(abs(nz)<.18)&(part_id==0))
        roll=dist_line(np.arctan2(y-ty,x-tx)*(6/pi))
        seam=ramp(roll,.034,.008)*hoop
        shade-=(seam*.295+hoop*ramp(roll,.191,.013)*.072)
        shade+=hoop*ramp(abs(roll-.051),.024,.001)*.079
        height-=seam*.121
        under=ramp(z,.31,.575)
        stain=(.45*streak+.25*small+.3*patch)
        shade-=hoop*(ramp(stain,.15,.67)*under*.30+.075*ramp(z,.493,.575))
        # Radial laps on the storage tank roof.
        lid=(paint('team')&(z>.59)&(r<.315)&(part_id==0))
        score=lid*ramp(dist_line(np.arctan2(y-ty,x-tx)*4/pi),.02,.003)*ramp(r,.105,.176)
        shade-=score*.236+lid*.115*ramp(r,.27,.301)
        height-=score*.11
        # Corrugations, cooling slots and pallet-board grains.
        rib=sel('ribs')|sel('plank')
        pitch=np.where(sel('plank'),.011,.038)
        key=dist_line(np.where(abs(nz)>.62,u,x+.641*y)/pitch)
        lift=ramp(key,.219,.054)*rib
        shade-=lift*np.where(sel('plank'),.075,.211)
        height-=lift*.187
        grate=(sel('grate')|((abs(y+.455)<.003)&(abs(ny)>.9)&(x>.75)))
        grille=ramp(dist_line(z*62),.323,.132)*grate
        shade-=.31*grille
        height-=.126*grille
        # Darkened contact bands and sun-bleached horizontal surfaces.
        dirt=ramp(z+.027*grain+.049*patch+.029*streak,.244,.071)
        shade-=.17*dirt+.073*streak*dirt
        shade-=.07*(.5+.5*streak)*sat(1-abs(nz))
        shade-=.16*ramp(z,.147,.054)
        shade-=.12*(part_id==5)
        c*=shade[:,None]
        c=lerp_color(c,rgb('6e5f49'),dirt*sat(.262+.21*small+.18*grain))
        c=lerp_color(c,rgb('494640'),darkchip*(.30+.49*border))
        c+=np.maximum(nz,0)[:,None]*np.array([2,2.7,3],np.float32)
        rough+=.065*dirt-.1*darkchip
        height-=.089*darkchip
        # Cloth behind the welded wire, with dust caked in the lower courses.
        m=sel('gabion')
        if m.any():
            a=(x[m]*ny[m]-y[m]*nx[m])/.041+.008*small[m]
            b=(z[m]-.043)/.039+patch[m]*.012
            gap=np.minimum(dist_line(a),dist_line(b))
            wire=ramp(gap,.096,.021)
            shadow=ramp(gap,.186,.051)
            c[m]*=(1-.23*shadow+.02*streak[m])[:,None]
            c[m]=lerp_color(c[m],rgb('484846')+(grain[m]*21+raw[m]*11)[:,None],wire)
            height[m]+=.36*wire-.08*shadow
            rough[m]-=wire*.21
        m=sel('gravel')
        if m.any():
            c[m],height[m]=gravel(x[m]+z[m]*.34,y[m]+z[m]*.61,small[m],patch[m],raw[m])
        for label in ('yard','buildpad','burnpad'):
            m=sel(label)
            if m.any():
                c[m],rough[m],height[m]=yard(x[m],y[m],label,grain[m],small[m],patch[m],wind[m],raw[m])
        # The TeamColor texture carries the same weathering as the enamel.
        # Its tint is a separate linear glTF baseColorFactor, so it is replaceable.
        m=paint('team')
        c[m]=np.minimum(c[m],255)
        c[ids==0]=rgb('827760')
        height[ids==0]=0
        rough[ids==0]=.77
        albedo[sl]=c.reshape(128,N,3)
        rm[sl,:,0]=rough.reshape(128,N)
        rm[sl,:,1]=metal.reshape(128,N)
        depth[sl]=height.reshape(128,N)
    def half(a):
        return (a[::2,::2]+a[1::2,::2]+a[::2,1::2]+a[1::2,1::2])*.25
    rm_small=np.ones((1024,1024,3),np.float32)
    rm_small[:,:,1:]=half(rm)
    dy,dx=np.gradient(half(depth))
    normal=np.stack([-dx*1.76,-dy*1.76,np.ones_like(dx)],axis=2)
    normal*=.5/np.sqrt(np.sum(normal**2,axis=2,keepdims=True))
    normal+=.5
    report('Baked base color, roughness / metalness and relief')
    return sat(albedo/255),sat(rm_small),normal

def linear(v):
    return np.where(v<.04045,v/12.92,((v+.055)/1.055)**2.4)

def make_image(name,data,srgb):
    h,w=data.shape[:2]
    img=bpy.data.images.new(name,width=w,height=h,alpha=False,float_buffer=False)
    img.colorspace_settings.name='sRGB' if srgb else 'Non-Color'
    rgba=np.ones((h,w,4),np.float32)
    # Image.pixels on a byte image stores encoded values.
    rgba[:,:,:3]=data
    img.pixels.foreach_set(rgba.reshape(-1))
    img.update()
    img.pack()
    return img
def install():
    c,r,n=bake()
    maps=[make_image(name,ch,i==0) for i,(name,ch) in enumerate(zip(
        ('Station_Albedo','Station_RoughnessMetallic','Station_Normal'),(c,r,n)))]
    for key,mat in materials.items():
        tree=mat.node_tree
        add=tree.nodes.new
        link=tree.links.new
        bs=tree.nodes.get('Principled BSDF')
        textures=[]
        for i,m in enumerate(maps):
            tex=add('ShaderNodeTexImage')
            tex.location=(-920,355-350*i)
            tex.image=m
            textures.append(tex.outputs['Color'])
        albedo=textures[0]
        if key=='TeamColor':
            mul=add('ShaderNodeMix')
            mul.data_type='RGBA'
            mul.location=(-497,410)
            mul.blend_type='MULTIPLY'
            mul.inputs[0].default_value=1
            factor=float(linear(154/255))
            mul.inputs[7].default_value=(factor,factor,factor,1)
            link(albedo,mul.inputs[6])
            albedo=mul.outputs[2]
        link(albedo,bs.inputs['Base Color'])
        sep=add('ShaderNodeSeparateColor')
        sep.location=(-495,48)
        link(textures[1],sep.inputs[0])
        link(sep.outputs[1],bs.inputs['Roughness'])
        link(sep.outputs[2],bs.inputs['Metallic'])
        norm=add('ShaderNodeNormalMap')
        norm.location=(-492,-268)
        link(textures[2],norm.inputs['Color'])
        link(norm.outputs[0],bs.inputs['Normal'])

def finalize_images():
    """Keep one sampler/source pair per image and the lossless baked tangent map.

    Blender's JPEG setting acts on all the images, including vector data.
    Restore just the packed PNG normals, preserving offsets and 4-byte alignment.
    """
    path=HERE/'oil-well.glb'
    src=path.read_bytes()
    header,_=glb_info()
    unique=[]
    slots=[]
    for t in header['textures']:
        if t not in unique: unique.append(t)
        slots.append(unique.index(t))
    header['textures']=unique
    assert len(unique)==3
    for mat in header['materials']:
        pbr=mat['pbrMetallicRoughness']
        for ref in (mat['normalTexture'],pbr['baseColorTexture'],pbr['metallicRoughnessTexture']):
            ref['index']=slots[ref['index']]
    image=next(i for i in header['images'] if i['name']=='Station_Normal')
    png=bpy.data.images['Station_Normal'].packed_file.data
    assert png.startswith(b'\x89PNG')
    image['mimeType']='image/png'
    views=header['bufferViews']
    i=image['bufferView']
    offset=28+struct.unpack_from('<I',src,12)[0]
    body=bytearray()
    for j,v in enumerate(views):
        old_start=offset+v.get('byteOffset',0)
        old_data=src[old_start:old_start+v['byteLength']]
        block=png if i==j else old_data
        v['byteOffset']=len(body)
        v['byteLength']=len(block)
        body.extend(block)
        body.extend(b'\0'*(-len(body)%4))
    header['buffers'][0]['byteLength']=len(body)
    meta=json.dumps(header,separators=(',',':')).encode()
    meta+=b' '*(-len(meta)%4)
    size=28+len(meta)+len(body)
    assert size<5000000
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,size,len(meta),b'JSON')+meta+
                     struct.pack('<I4s',len(body),b'BIN\0')+body)

install()
scene.view_layers[0].update()
bpy.ops.export_scene.gltf(filepath=str(HERE/'oil-well.glb'),export_format='GLB',
    export_yup=True,export_apply=True,export_animations=False,export_cameras=False,
    export_lights=False,export_materials='EXPORT',export_image_format='JPEG',
    export_jpeg_quality=92,export_image_quality=92,export_texcoords=True,export_normals=True,
    export_tangents=False,export_skins=False,export_morph=False)
finalize_images()
gl,byte_count=glb_info()
report('Export',byte_count,'bytes.',[(i['name'],i['mimeType']) for i in gl['images']])
if '--skip-render' not in args:
    scene=clear()
    bpy.ops.import_scene.gltf(filepath=str(HERE/'oil-well.glb'))
    for item in parts: item.obj=scene.objects[item.name]
    render_previews()

