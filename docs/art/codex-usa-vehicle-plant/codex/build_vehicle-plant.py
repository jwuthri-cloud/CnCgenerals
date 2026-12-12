"""Expeditionary vehicle assembly shop. Run with Blender 5.3, background mode.
Geometry is authored in tiles, -Y out of the shop. All texture sources are
generated here. No input files, external Python packages or add-ons needed.
"""
import bpy, os, sys, math, random, struct, json, time
import numpy as np
from math import sin, cos, pi, sqrt, atan2, radians
from mathutils import Vector as V, Matrix, Euler
from pathlib import Path


OUT = Path(__file__).resolve().parent
os.chdir(OUT)
GLB = OUT/'vehicle-plant.glb'
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
t0=time.time()
def log(*a):
    print('%.1fs'%(time.time()-t0), *a, flush=True)

def audit():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB))
    root=bpy.data.objects['VehiclePlant']
    names={'VehiclePlant','Base','Masts','Door','Crane','Scaffold','Rubble'}
    assert set(o.name for o in bpy.context.scene.objects)==names
    assert root.type=='EMPTY' and root.location.length < 1e-6 and root.parent is None
    counts={}; bounds={}
    def fmt(v):
        return '('+', '.join('%.4f'%(f if abs(f)>1.e-6 else 0) for f in v)+')'
    print('Object / parent / triangles / Blender bounds / pivot / materials')
    print(root.name,root.parent)
    for o in sorted(root.children,key=lambda o:o.name):
        assert o.parent==root
        v=np.array([o.matrix_world@p.co for p in o.data.vertices])
        lo=v.min(0); hi=v.max(0)
        counts[o.name]=len(o.data.loop_triangles)
        bounds[o.name]=(lo,hi)
        print(o.name, o.parent.name, counts[o.name],fmt(lo),fmt(hi),fmt(o.location), [m.name for m in o.data.materials])
        assert lo[2]>=-1e-5 and max(abs(v[:,:2]).max(),0)<=1.50001
        assert len(o.data.uv_layers)==1
        for tri in o.data.loop_triangles:
            assert tri.area>1e-10
            n=tri.normal
            for i in tri.loops:
                assert n.dot(o.data.corner_normals[i].vector)>0
    lo=np.min([x[0] for x in bounds.values()],0)
    hi=np.max([x[1] for x in bounds.values()],0)
    total=sum(counts.values())
    size=GLB.stat().st_size
    print('Triangles',total,'AABB',fmt(lo),fmt(hi),'size',fmt(hi-lo),'GLB bytes',size)
    print('Materials', sorted(m.name for m in bpy.data.materials))
    raw=GLB.read_bytes()
    n=struct.unpack_from('<I',raw,12)[0]
    g=json.loads(raw[20:20+n])
    print('GLB images',[(i.get('name'),i['mimeType'],g['bufferViews'][i['bufferView']]['byteLength']) for i in g['images']])
    print('Image dimensions',[(i.name,tuple(i.size)) for i in bpy.data.images if i.type=='IMAGE'])
    assert np.allclose(hi[:2]-lo[:2],3,atol=.0199) and abs(lo[2])<1.e-5
    assert hi[2]<=2.40001 and 1.4<=bounds['Base'][1][2]<=2.00001
    assert bounds['Rubble'][1][2]<=.45001 and 1.25<bounds['Scaffold'][1][2]<1.36
    assert 8000<=total<=16000 and size<5000000 and len(g['materials'])<=6
    assert not any(k in g for k in ('cameras','animations')) and len(g['images'])==3
    assert 'TeamColor' in [m['name'] for m in g['materials']]
    assert len(counts)==6
    assert np.allclose(bpy.data.objects['Door'].location,[0,-.528,1.016],atol=1e-5)
    assert np.allclose(bpy.data.objects['Crane'].location,[0,-1.226,1.017],atol=1e-5)
    assert len(g['nodes'])==7 and len(g['meshes'])==6
    for im,side in [('VehiclePaint',2048),('VehicleRoughness',1024),('VehicleNormals',1024)]:
        image=bpy.data.images[im]
        assert tuple(image.size)==(side,side)
        samples=np.empty(side*side*4,'f')
        image.pixels.foreach_get(samples)
        samples=samples[1::4]
        print(im,'green mean',samples.mean(),'deviation',samples.std())
        assert samples.max()>.3 and samples.std()>.01
    # Orthographic coverage in the intact state. The square base catches
    # every ray. Looking up the foremost face excludes covered lid surfaces.
    from mathutils.bvhtree import BVHTree
    points=[]; polygons=[]; mask=[]
    for ob in root.children:
        if ob.name in ('Scaffold','Rubble'):continue
        start=len(points)
        points.extend(ob.matrix_world@v.co for v in ob.data.vertices)
        for p in ob.data.polygons:
            polygons.append([start+i for i in p.vertices])
            mask.append(ob.data.materials[p.material_index].name=='TeamColor')
    bvh=BVHTree.FromPolygons(points,polygons,all_triangles=True)
    samples=384
    count=0
    for j in range(samples):
        for i in range(samples):
            p=((i+.5)*3/samples-1.5,(j+.5)*3/samples-1.5,3)
            hit=bvh.ray_cast(p,(0,0,-1))[2]
            if hit is not None and mask[hit]:count+=1
    coverage=count*100/(samples*samples)
    print('Visible TeamColor from above %.2f%%'%coverage)
    assert 8.<=coverage<=12.
    for m in g['materials']:
        pbr=m['pbrMetallicRoughness']
        if m['name']=='TeamColor':
            assert abs(pbr['baseColorFactor'][0]-.323143)<.00002
        assert 'metallicRoughnessTexture' in pbr and 'baseColorTexture' in pbr and 'normalTexture' in m
        print(m['name'], 'base',pbr.get('baseColorFactor',[1]*4),'metallic',pbr.get('metallicFactor',1))
    return counts,bounds,g
if 'check' in args:
    audit()
    sys.exit(0)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
random.seed(13477)
R=random.uniform
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
origin=V((0,0,0))
def lin(rgb):
    c=np.array(list(bytes.fromhex(rgb)))/255
    return tuple(np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4))+(1.,)
# Swatches here are the dry paint beneath weathering, in sRGB.
slots=['Paint','Olive','Dark','Metal','Glass','TeamColor']
swatches=[]
def sw(mat,hexcode,finish=.83):
    swatches.append((slots.index(mat),hexcode,finish))
    return len(swatches)-1
tan=sw('Paint','B8A27F'); light=sw('Paint','CCBA99')
sand=sw('Paint','B09A77'); buff=sw('Paint','C4B18D')
clay=sw('Paint','917B5C'); dun=sw('Paint','A59070')
ivory=sw('Paint','D3C8AE'); gasket=sw('Dark','272725')
steel=sw('Metal','56574F',.68); zinc=sw('Metal','85847A',.62)
rim=sw('Metal','ABA697',.59); shadow=sw('Dark','383933',.8)
rubber=sw('Dark','343430',.91); black=sw('Dark','161917')
slat=sw('Dark','505048'); olive=sw('Olive','626349')
od2=sw('Olive','75735A'); glass=sw('Glass','425C66',.34)
team=sw('TeamColor','9A9A9A'); pad=sw('Paint','AA9D84',.91)
cement=sw('Paint','BFB198',.92); fabric=sw('Paint','A69B7C')
ballast=sw('Paint','867964',.95); pine=sw('Paint','AB9574')
ash=sw('Dark','58534B',.96); debris=sw('Paint','877964',.94)
topcoat=[sw('Paint',h) for h in ('C7B491','C1AD8C','CBB899','C4B296','C8B596')]
# Chart parametrization is shared by geometry and the procedural texture baker.
# Put small parts and underside faces at lower density than primary elevations.
class Chart:
    def __init__(self,w,h,material,kind='',scale=1.,z=1.,zu=0.,zv=0.):
        self.w=w; self.h=h; self.m=material; self.kind=kind
        self.scale=scale*density*(.81 if kind=='' else 1.); self.z=(z,zu,zv); self.idx=len(charts)
        charts.append(self)
    def uv(self,u,v):
        return ((self.x+self.pw*u)/2048,(self.y+self.ph*v)/2048)

class Part:
    def __init__(self,name,pos=(0,0,0)):
        global part,density
        part=self; self.name=name; self.pos=V(pos)
        self.faces=[]; parts.append(self)
        density=.62 if name in ('Rubble','Scaffold') else 1.
    def mesh(self):
        seen=set(); verts=[]; indices={}; polys=[]; uvs=[]; ids=[]
        for pts,c,uv in self.faces:
            f=[]
            for p in pts:
                key=tuple(round(a,7) for a in p)
                if key not in indices:
                    indices[key]=len(verts)
                    verts.append(V(p)-self.pos)
                f.append(indices[key])
            if len(set(f))!=len(f): continue
            key=tuple(sorted(f))
            assert key not in seen,(self.name,c.idx)
            seen.add(key)
            polys.append(f)
            uvs.extend(c.uv(*pair) for pair in uv)
            ids.append(swatches[c.m][0])
        m=bpy.data.meshes.new(self.name)
        m.from_pydata(verts,[],polys); m.update()
        order=sorted(set(ids))
        for i in order: m.materials.append(materials[i])
        m.polygons.foreach_set('material_index',[order.index(i) for i in ids])
        uv=m.uv_layers.new(name="UVMap")
        uv.data.foreach_set('uv',np.asarray(uvs,dtype=np.float32).ravel())
        assert not m.validate(verbose=True,clean_customdata=False)
        o=bpy.data.objects.new(self.name,m); scene.collection.objects.link(o)
        o.parent=root; o.location=self.pos
        self.obj=o
    @property
    def triangles(self):return sum(len(p)-2 for p,_,_ in self.faces)

parts=[]; charts=[]; density=1.
def face(pts,chart,uv):
    part.faces.append((pts,chart,uv))
def quad(p,a,b,m,k='',d=1.):
    p,a,b=V(p),V(a),V(b)
    c=Chart(a.length,b.length,m,k,d,p.z,a.z,b.z)
    face([p,p+a,p+a+b,p+b],c,[(0,0),(1,0),(1,1),(0,1)])
def poly(points,m,k='',d=1.):
    pts=[V(p) for p in points]
    u=(pts[1]-pts[0]).normalized()
    normal=u.cross(pts[-1]-pts[0]).normalized()
    if k=='gable': u=X if normal.y<0 else -X
    v=normal.cross(u)
    uv=[(p.dot(u),p.dot(v)) for p in pts]
    l,b=map(min,zip(*uv)); r,t=map(max,zip(*uv))
    w=max(r-l,.00001); h=max(t-b,.00001)
    face(pts,Chart(w,h,m,k,d,pts[0].z-(uv[0][0]-l)*u.z-(uv[0][1]-b)*v.z,w*u.z,h*v.z),
         [((x-l)/w,(y-b)/h) for x,y in uv])
def box(center,sizes,m,k='',d=1.,axes=None,skip='',top=None):
    a,b,c=[v*s for v,s in zip(axes or (X,Y,Z),sizes)]
    p=V(center)-(a+b+c)*.5
    if 'f' not in skip: quad(p,a,c,m,k,d)
    if 'r' not in skip: quad(p+a,b,c,m,k,d)
    if 'b' not in skip: quad(p+a+b,-a,c,m,k,d)
    if 'l' not in skip: quad(p+b,-b,c,m,k,d)
    if 't' not in skip: quad(p+c,a,b,top if top!=None else m,k,d)
    if 'u' not in skip: quad(p+b,a,-b,m,k,d*.57)
def beam(a,b,w,h,m,k='',d=1.,up=Z,caps=True):
    a=V(a); b=V(b); v=b-a; u=v.normalized()
    if abs(u.dot(up))>.999: up=Y
    s=up.cross(u).normalized()
    box((a+b)*.5,(v.length,w,h),m,k,d,(u,s,u.cross(s)),'' if caps else 'lr')
def basis(axis):
    u=axis.normalized()
    x=u.cross(Z if abs(u.z)<.97 else Y).normalized()
    return x,u.cross(x)
def strip(edge1,edge2,m,k='',d=1.,flip=False):
    # Developed, continuous coordinates across a curved or folded sheet.
    length=[0.]
    for p,q in zip(edge1,edge1[1:]): length.append(length[-1]+(q-p).length)
    c=Chart(length[-1],(edge2[0]-edge1[0]).length,m,k,d,edge1[0].z,
            edge1[-1].z-edge1[0].z,edge2[0].z-edge1[0].z)
    for i in range(len(edge1)-1):
        u,v=length[i]/length[-1],length[i+1]/length[-1]
        pp=[edge1[i],edge1[i+1],edge2[i+1],edge2[i]]
        uv=[(u,0),(v,0),(v,1),(u,1)]
        if flip: pp.reverse(); uv=[(a,1-b) for a,b in reversed(uv)]
        face(pp,c,uv)
def pipe(a,b,r,m,n=8,r2=None,caps=True,k='',d=.85,phase=0):
    p=V(a); q=V(b); x,y=basis(q-p)
    circ=[x*cos(i*2*pi/n+phase)+y*sin(i*2*pi/n+phase) for i in range(n)]
    lo=[p+s*r for s in circ]; hi=[q+s*(r2 if r2!=None else r) for s in circ]
    strip(lo+[lo[0]],hi+[hi[0]],m,k,d)
    if caps:
        poly(lo[::-1],m,k,d); poly(hi,m,k,d)
def wire(a,b,r=.003,m=steel,n=3):
    pipe(a,b,r,m,n,caps=False,d=.48)
def path(points,r,m,n=5):
    for a,b in zip(points,points[1:]):wire(a,b,r,m,n)
def ring(p,axis,profile,m,n=12,d=.9):
    p=V(p); axis=V(axis).normalized(); x,y=basis(axis)
    def circle(z,r):
        return [p+axis*z+(x*cos(i*2*pi/n)+y*sin(i*2*pi/n))*r for i in range(n+1)]
    for (a,b),(c,e) in zip(profile,profile[1:]):
        strip(circle(a,b),circle(c,e),m,'',d)
def disk(p,axis,r,mat,n=12,k='',d=1.):
    p=V(p); x,y=basis(axis)
    poly([p+r*(x*cos(i*2*pi/n)+y*sin(i*2*pi/n)) for i in range(n)],mat,k,d)

F=.037
bay=-.515
cy=-1.226
rail=1.017
roller=1.016
def foundation(destroyed=False):
    box((0,0,F*.5),(3,3,F),debris if destroyed else pad,'',.68,skip='t')
    quad((-1.5,-1.5,F),3*X,3*Y,ash if destroyed else cement,'ruins' if destroyed else 'apron',1.34 if not destroyed else 1.)
def hangar():
    # Arc centre is below the spring line. The interior is hollow up to the eaves.
    a=1.365; radius=.935; zc=.865
    def arc(y,dr=0,n=20):
        return [V((sin(t)*(radius+dr),y,zc+cos(t)*(radius+dr))) for t in
                [-a+i*2*a/n for i in range(n+1)]]
    x=radius*sin(a); z=zc+radius*cos(a); back=1.43
    for s in (-1,1):
        box((s*(x-.041),.46,(z+F)*.5),(.083,1.94,z-F),dun,'wall',.65,skip='tu')
        box((s*.785,bay+.033,.556),(.259,.088,1.038),buff,'flatwall',1.4,skip='tu')
        box((s*.814,bay-.023,.552),(.132,.075,1.028),sand,'',1.05,skip='bu')
        box((s*.817,bay-.073,.97),(.183,.091,.168),light,'',1.25)
        box((s*.816,bay-.055,.166),(.172,.123,.258),clay,'stone',1.)
        box((s*.682,bay-.006,.53),(.082,.14,.998),steel,skip='tu')
        box((s*.679,bay-.084,.518),(.058,.024,.964),light,'bolts',1.3,skip='bu')
        box((s*.626,bay+.045,.517),(.026,.102,.96),black,skip='tu')
        box((s*.685,bay-.107,.24),(.079,.035,.397),slat,skip='bu')
        # internal columns, visible with the door raised
        for y in (-.18,.53,1.24):
            box((s*.819,y,.55),(.056,.063,1.02),steel,d=.46,skip='tu')
    box((0,1.392,.548),(1.77,.078,1.022),sand,'wall',.85,skip='tu')
    box((0,1.34,.53),(1.64,.016,.97),slat,'wall',.58,skip='btu')
    box((0,.46,1.042),(1.79,1.881,.046),shadow,d=.4,skip='t')
    for y,s in ((bay,-1),(back,1)):
        points=arc(y,-.016)
        poly(points if s>0 else points[::-1],buff,'gable',1.6 if s<0 else .94)
        box((0,y,1.05),(1.78,.045,.075),tan,d=.75)
    # Five curved cassettes, lock seams and six projecting steel bows.
    y0=-.566; step=.403
    for i in range(5):
        y=y0+step*i
        strip(arc(y),arc(y+step),topcoat[i],'roof',1.91)
    for i in range(6):
        y=y0+step*i
        w=.062 if i in (0,5) else .046
        for side in (-1,1):
            edge=y+side*w*.5
            strip(arc(edge,-.016 if i in (0,5) else -.004),arc(edge,.04),
                  steel,'',1.15,flip=side>0)
        strip(arc(y-w/2,.04),arc(y+w/2,.04),light if i in (0,5) else tan,'rib',1.44)
        if i in (0,5):
            strip(arc(y-w/2,-.016),arc(y+w/2,-.016),gasket,'',.75,flip=True)
    # Recessed crescent at each end and a broad outer bolted flange.
    strip(arc(y0-.034,-.084),arc(y0-.034,.038),light,'arch',1.55)
    strip(arc(y0-.034,-.084),arc(bay,-.084),shadow,'',.94,flip=True)
    strip(arc(1.481,-.055),arc(1.481,.039),buff,'arch',.95,flip=True)
    for s in (-1,1):
        box((s*.914,.44,1.06),(.064,2.057,.074),steel,skip='u')
        box((s*.914,.44,1.106),(.08,2.062,.027),light,skip='u')
    # Low, capped ridge exhaust and angled bands of roof glazing.
    for i in (1,2,3):
        y=y0+step*(i+.5)
        box((0,y,1.817),(.208,.349,.055),shadow,'slats',1.42,skip='u')
        box((0,y,1.856),(.241,.357,.033),light,'hatch',1.48,skip='u')
    for s in (-1,1):
        t=.615*s; u=V((cos(t),0,-sin(t))); n=V((sin(t),0,cos(t)))
        for i in (1,2,3):
            c=V((0,y0+(i+.5)*step,zc))+n*radius
            box(c+n*.012,(.234,.332,.043),dun,'',1.15,(u,Y,n),skip='u',top=light)
            quad(c-u*.094-Y*.145+n*.035,u*.188,Y*.29,glass,'skylight',1.98)
            box(c+n*.039,(.204,.013,.014),rim,'',1.2,(u,Y,n),skip='u')
    box((0,bay-.04,1.269),(1.027,.042,.205),light,'',1.12,skip='b')
    for s in (-1,1):
        quad((.334*s-.158,bay-.064,1.19),X*.316,Z*.154,shadow,'louver',1.9)
        # Bridge light housings
        box((s*.536,bay-.054,1.187),(.139,.082,.07),steel,skip='b')
        box((s*.536,bay-.098,1.184),(.115,.012,.037),ivory,skip='b')
    box((0,bay-.017,1.046),(1.45,.114,.149),clay,skip='b')
    box((0,bay-.054,1.064),(1.382,.116,.116),light,'bolts',1.55,skip='bu')
    box((0,bay-.053,.988),(1.26,.071,.028),gasket)
    for s in (-1,1):
        box((s*.585,bay-.114,1.058),(.041,.018,.134),steel,skip='b')
    log('Hangar and slab',part.triangles)
def door():
    Part('Door',(0,bay-.013,roller))
    box((0,bay+.005,(roller+F+.004)*.5),(1.276,.044,roller-F-.004),slat,'roll',1.95)
    for i in range(1,13):
        z=.045+.075*i
        box((0,bay-.022,z),(1.235,.014,.011),steel,'',.83,skip='blr')
    for x in (-.433,-.144,.144,.433):
        box((x,bay-.024,.68),(.229,.018,.108),zinc,d=1.24,skip='b')
        quad((x-.101,bay-.035,.639),X*.202,Z*.081,glass,'window',1.85)
    box((0,bay-.028,.071),(1.246,.047,.058),shadow,'bolts',1.3,skip='b')
def gantry():
    # Fixed runway beams and four knee-braced legs. Only the travelling beam,
    # end carriages and lifting gear belong to the Crane mesh.
    first=len(part.faces)
    for s in (-1,1):
        x=s*.79
        for y,v in ((-1.371,1),(-.734,-1)):
            box((x,y,.089),(.175,.179,.105),pad,'stone',1.15,skip='u')
            box((x,y,.157),(.143,.14,.038),steel,skip='u')
            box((x,y,.547),(.084,.085,.758),dun,'',1.,skip='tu')
            for j in (-1,1):
                box((x,y+j*.042,.547),(.107,.018,.759),buff,skip='tu')
            box((x,y,.247),(.118,.12,.154),steel,'bolts',1.1,skip='u')
            box((x,y,.897),(.133,.124,.062),steel,skip='tu')
            beam((x,y,.712),(x,y+v*.206,.948),.061,.056,tan,caps=False)
            beam((x,y,.33),(x,y+v*.113,.16),.037,.04,steel,caps=False)
            for z in (.28,.895):
                disk((x,y-.064,z),-Y,.018,rim,6)
        box((x,-1.026,.983),(.081,.887,.114),clay,skip='tu')
        for z in (.935,1.036):
            box((x,-1.026,z),(.145,.897,.029),light)
        box((x,-1.026,1.058),(.066,.887,.018),steel,skip='u',top=zinc)
        for y in (-1.455,-.683):
            box((x,y,1.087),(.107,.063,.098),shadow,skip='u')
    # The upper portions of the posts and knee braces follow the rail.
    for pts,c,uv in part.faces[first:]:
        for point in pts:
            if point.z>.53:point.z+=rail-1.067
    log('Base with runway',part.triangles)
def bridge():
    Part('Crane',(0,cy,rail))
    for s in (-1,1):
        box((s*.791,cy,1.127),(.15,.378,.095),steel,'bolts',1.05)
        for y in (cy-.125,cy+.125):
            pipe((s*.705,y,1.118),(s*.873,y,1.118),.052,shadow,8)
            disk((s*.876,y,1.118),s*X,.029,zinc,8)
        box((s*.791,cy,1.206),(.19,.343,.112),tan,'bolts',1.18,top=light)
    # Deep web with top cover and end stiffeners
    box((0,cy,1.201),(1.439,.152,.146),steel,'girder',1.5,skip='tulr')
    box((0,cy,1.119),(1.532,.19,.032),steel)
    box((0,cy,1.29),(1.539,.206,.043),buff,'',1.1,top=team)
    for x in (-.669,-.537,.537,.669):
        box((x,cy,1.201),(.026,.193,.14),light,skip='tu')
    for v in (-1,1):
        box((0,cy+v*.086,1.321),(1.35,.023,.021),steel,skip='u')
    # Trolley, motor, running rope and forged open hook
    x=-.343
    box((x,cy,1.344),(.284,.277,.046),shadow)
    box((x-.035,cy,1.406),(.19,.228,.091),od2,'bolts',1.18)
    pipe((x+.084,cy-.126,1.404),(x+.084,cy+.12,1.404),.057,shadow,10,k='drum')
    for s in (-1,1):
        box((x,cy+s*.117,1.241),(.215,.035,.228),buff,'bolts',1.15)
        disk((x,cy+s*.136,1.228),s*Y,.055,steel,10)
        disk((x,cy+s*.138,1.228),s*Y,.026,zinc,8)
        wire((x+s*.064,cy,1.12),(x+s*.048,cy,.895),.009,gasket,5)
    box((x,cy,1.093),(.207,.188,.075),shadow)
    pipe((x,cy-.055,.894),(x,cy+.055,.894),.079,steel,8,phase=pi/8)
    for s in (-1,1):
        disk((x,cy+s*.057,.894),s*Y,.061,light,8)
        disk((x,cy+s*.059,.894),s*Y,.022,gasket,6)
    pipe((x,cy,.785),(x,cy,.842),.033,shadow,7)
    # Tapered, swept polygonal hook
    guide=[(0,.798,.022),(-.008,.767,.021),(-.044,.737,.021),(-.045,.703,.019),
           (-.021,.673,.018),(.018,.671,.016),(.048,.693,.013),(.052,.731,.004)]
    rings=[]
    for i,(dx,z,r) in enumerate(guide):
        l=guide[max(0,i-1)]; q=guide[min(i+1,len(guide)-1)]
        u=V((q[1]-l[1],0,l[0]-q[0])).normalized()
        rings.append([V((x+dx,cy,z))+1.26*r*(u*cos(j*pi/3)+Y*sin(j*pi/3)) for j in range(7)])
    for j in range(6):
        strip([g[j] for g in rings],[g[j+1] for g in rings],steel if j in (3,4) else shadow,flip=True)

    for dx in (-.087,-.033,.021):
        box((x+dx,cy-.002,1.458),(.016,.185,.014),zinc,skip='u')
    for pts,c,uv in part.faces:
        # Many curved faces share point objects, so translate copies.
        pts[:]=[p+(rail-1.067)*Z for p in pts]
    for c in {f[1] for f in part.faces}:c.z=(c.z[0]+rail-1.067,c.z[1],c.z[2])

roofz=1.168
def condenser(x,y,height=roofz,sz=1.):
    def unit(z,w,l,h,m,k=''):
        box((x,y,height+z*sz),(w*sz,l*sz,h*sz),m,k,1.45,skip='u')
    for i in (-1,1):
        box((x+.124*sz*i,y,height+.024*sz),(.039*sz,.386*sz,.048*sz),shadow,skip='u')
    unit(.119,.364,.39,.164,tan,'ac')
    unit(.205,.38,.405,.027,light)
    quad((x-.151*sz,y-.196*sz,height+.065*sz),X*.302*sz,Z*.109*sz,steel,'louver',1.72)
    for s in (-1,1):
        quad((x+s*.183*sz,y-s*.153*sz,height+.066*sz),Y*.306*sz*s,Z*.11*sz,steel,'louver',1.7)
    c=V((x,y,height+.221*sz))
    disk(c,Z,.148*sz,gasket,16,'fan',2.)
    ring(c,Z,[(0,.148*sz),(.013,.143*sz),(.013,.131*sz)],zinc,16)
    for i in range(3):
        v=V((cos(i*pi/3),sin(i*pi/3),0))*.142*sz
        beam(c-v+.012*Z,c+v+.012*Z,.008,.009,steel,caps=False)
    pipe(c+.002*Z,c+.023*Z,.032*sz,zinc,8)
def access(x,y,s,base,w):
    # outward normal s*X, person-size steel door, transom glass
    def detail(delta,z,width,ht,depth,m,k=''):
        box((x+s*delta,y,base+z),(depth,width,ht),m,k,1.47,skip='l' if s==1 else 'r')
    detail(.019,.242,w+.04,.484,.046,light)
    detail(.046,.232,w,.459,.015,shadow)
    detail(.054,.231,w-.02,.44,.009,dun,'personnel')
    detail(.063,.339,w-.067,.114,.018,steel)
    detail(.074,.34,w-.089,.089,.006,glass,'window')
    box((x+s*.077,y-.078,base+.201),(.021,.063,.016),gasket)
def module(s):
    # The side workshops are two stacked prefabs on a concrete toe.
    y0,y1=(-.385,1.292) if s==1 else (-.119,1.43)
    x=1.16*s; y=(y0+y1)*.5; l=y1-y0; outside=1.427*s
    box((x,y,.081),(.577,l+.045,.089),pad,'stone',1.,skip='u')
    for tier in range(2):
        z=.372+.516*tier
        box((x,y,z),(.534,l,.51),sand if tier==0 else tan,'wall',1.45,
            skip='tul' if s==1 else 'tur')
        # Solid corner castings, top and bottom chords
        for end in (y0,y1):
            for a in (-1,1):
                box((x+.258*a,end,z),(.061,.057,.469),buff,'bolts',1.1,skip='tu')
                for j in (-1,1):
                    box((x+.258*a,end,z+.223*j),(.073,.069,.067),dun,skip='u')
            for i in range(4):
                if end==y0: continue
                box((x-.153+i*.102,end+.01,z),(.031,.023,.443),buff,skip='tuf')
        for h in (-.232,.232):
            box((x,y,z+h),(.589,l+.056,.047),buff,'bolts',1.05,skip='u')
        for i in range(1,16):
            yy=y0+l*i/16
            if tier==0 and s==1 and .16<yy<.54: continue
            box((outside+s*.013,yy,z),(.029,.031,.431),tan if i%4 else buff,
                '',1.,skip='tu'+('l' if s>0 else 'r'))
    box((x,y,.629),(.576,l+.02,.021),shadow,skip='tu')
    box((x,y,1.15),(.601,l+.07,.036),light,'',1.1,skip='u')
    # Clerestory ribbon. Broad metal shades give the upper floor a shadow line.
    for j in range(2):
        yy=y0+.28+l*.32*j
        w=l*.288
        box((s*1.452,yy,.916),(.04,w+.022,.214),buff,skip='l' if s==1 else 'r')
        quad((s*1.474,yy-s*w*.5,.83),s*Y*w,Z*.17,glass,'window',1.81)
        for v in (-1,1):
            box((s*1.478,yy+w*v/6,.916),(.015,.014,.181),zinc)
        box((s*1.452,yy,1.027),(.096,w+.052,.025),light)
    if s>0:
        access(1.409,.353,1,.109,.252)
        # End personnel door with rain cap and recessed service vent above
        box((x,y0-.028,.362),(.335,.074,.496),buff,skip='bu')
        quad((x-.145,y0-.067,.126),X*.29,Z*.455,steel,'personnel',1.72)
        box((x+.086,y0-.079,.342),(.056,.017,.014),rim)
        box((x,y0-.059,.62),(.411,.155,.041),dun,skip='b',top=team)
        box((x,y0-.033,.89),(.399,.062,.273),light,'ac',1.13,skip='b')
        quad((x-.174,y0-.066,.785),X*.348,Z*.215,steel,'louver',1.66)
        # Caged service box with cable trays
        box((s*1.463,.788,.384),(.073,.266,.31),od2,'box',1.25,skip='l')
        for j in (0,1):
            z=.209-.032*j; yy=1.134+.042*j; start=.803-j*.043
            path([(1.469,start,.345),(1.469,start,z),(1.469,yy,z),(1.469,yy,1.143),
                  (1.469,yy,1.2),(1.258,yy,1.2)],.009,steel,5)
    else:
        for i in (-1,1):
            box((x+.109*i,y0-.029,.359),(.214,.045,.442),dun,'wall',1.38,skip='bu')
            box((x+.109*i,y0-.056,.36),(.019,.015,.429),steel,skip='b')
            box((x+.082*i,y0-.071,.34),(.078,.022,.017),rim,skip='b')
        box((x,y0-.038,.903),(.446,.054,.202),light,skip='b')
        quad((x-.206,y0-.067,.825),.412*X,.154*Z,glass,'window',1.63)
        for delta in (-.07,.07):box((x+delta,y0-.074,.903),(.014,.017,.177),zinc)
        box((x,y0-.063,1.022),(.489,.154,.027),light,skip='b')
        for yy in (.41,1.02):
            box((-1.459,yy,.339),(.068,.402,.256),sand,'ac',1.02,skip='r')
            quad((-1.495,yy+.185,.24),-Y*.37,Z*.2,steel,'louver',1.33)
    # Removable team-painted lids. Side runners protect the corrugations.
    ylid=y0+.482
    box((x,ylid,roofz+.014),(.488,.84,.03),clay,skip='u')
    box((x,ylid,roofz+.031),(.461,.807,.016),team,'lid',1.68,skip='u')
    for sign in (-1,1):
        yy=ylid+.266*sign
        for dx in (-.054,.054):
            box((x+dx,yy,roofz+.054),(.01,.016,.036),steel,skip='u')
        box((x,yy,roofz+.073),(.119,.016,.012),zinc)
    # Low safety rails on the service side of each roof, returns at rear.
    xe=s*1.427
    for yy in (y0+.04,y0+l*.34,y0+l*.66,y1-.03):
        box((xe,yy,1.284),(.015,.017,.244),steel,skip='tu')
    for z in (1.288,1.401):
        beam((xe,y0+.032,z),(xe,y1-.03,z),.016,.015,zinc)
    if s>0:
        condenser(1.151,.878,sz=1.06)
        for x0 in (1.009,1.053):
            path([(x0,.831,1.263),(x0,.603,1.263),(x0,.573,1.201),
                  (x0,.475,1.201)],.014,zinc,6)
        # Fixed access ladder on the short rear face
        for xx in (1.053,1.255):
            beam((xx,1.373,.132),(xx,1.373,1.386),.021,.022,steel)
            beam((xx,1.373,1.374),(xx,1.263,1.374),.021,.022,steel)
            beam((xx,1.263,1.374),(xx,1.263,1.161),.021,.022,steel)
        for i in range(10):
            beam((1.053,1.37,.178+i*.109),(1.255,1.37,.178+i*.109),.019,.017,zinc,caps=False)
    else:
        box((x,1.143,1.19),(.426,.392,.043),clay,'hatch',1.33,skip='u')
        # Packaged cooler in front of mast
        condenser(-1.18,.906,sz=.673)
    log('With module',s,part.triangles)

def mast():
    Part('Masts')
    c=V((-1.146,1.206,1.207))
    def corners(z):
        w=.102-z*.085
        return [c+V((u*w,v*w,z)) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
    for a,b in zip(corners(0),corners(.878)):
        beam(a,b,.019,.019,steel)
        box(a+.016*Z,(.072,.072,.033),zinc,skip='u')
    for i in range(5):
        lo=corners(.175*i); hi=corners(.175*i+.175)
        for j in range(4):
            wire(hi[j-1],hi[j],.009,steel,4)
            wire(lo[j] if i%2 else lo[j-1],hi[j-1] if i%2 else hi[j],.007,steel,4)
    pipe(c+Z*.842,c+Z*1.03,.029,steel,8,.016)
    pipe(c+Z,c+Z*1.185,.012,shadow,6,.004)
    for i in (0,1):
        z=.924+.052*i
        p=c+Z*z
        beam(p-X*(.156-.05*i),p+X*(.156-.05*i),.013,.012,zinc)
        for s in (-1,1):
            wire(p+X*s*(.133-.05*i)-Y*.046,p+X*s*(.133-.05*i)+Y*.046,.006,steel,5)
    for x,y,z in ((-1.415,.06,1.393),(-.89,.547,1.177),(-.231,1.474,1.761),(-1.407,1.414,1.176)):
        wire(c+Z*.793,(x,y,z),.004,steel,4)
    # Offset reflector with LNB and feed arm, facing the apron
    n=V((.19,-.83,.552)).normalized()
    v=c+V((.04,-.179,.622))
    beam(c+Z*.557,v,.029,.029,zinc)
    pipe(v-n*.055,v,.048,shadow,8)
    ring(v,n,[(0,.008),(.013,.074),(.059,.142),(.067,.142)],steel,14)
    ring(v,n,[(.067,.142),(.023,.074),(.01,.004)],ivory,14)
    pipe(v+n*.159,v+n*.194,.022,shadow,6)
    a,b=basis(n)
    for j in range(3):
        wire(v+.066*n+.138*(a*cos(j*2*pi/3)+b*sin(j*2*pi/3)),v+.171*n,.004,steel)
    # Whip relay panel on the outside of the tower
    box(c+V((-.085,.003,.467)),(.041,.112,.31),light,'bolts',1.4)
def stones(x,y,z,w,l,count,scale=.032):
    for i in range(count):
        xx=x+R(-w,w)*.5; yy=y+R(-l,l)*.5; r=R(.45,1.15)*scale
        ob=V((xx,yy,z))
        points=[ob+V((cos(a)*r,sin(a)*r*.8,R(-.21,.22)*r)) for a in (0,1.15,2.97,4.7)]
        top=ob+V((.12,.22,R(.51,1.23)))*r
        m=random.choice([debris,dun,pad,ash,ballast])
        for j in range(4):poly([points[j-1],points[j],top],m,'stone',.65)
def barrier(x,y,n=3,w=.222,l=.306,h=.345,spill=False):
    for i in range(n):
        yy=y+i*l; height=h*R(.96,1.033)
        box((x,yy,F+height*.5),(w,l-.004,height),fabric,'mesh',1.49,skip='u',top=ballast)
        z=F+height+.003
        quad((x-w*.5+.008,yy-l*.5+.01,z),(w-.016)*X,(l-.02)*Y,ballast,'rubble',1.8)
        stones(x,yy,z,w-.06,l-.05,6)
        for j in (-1,1):
            xx=x+j*(w*.5+.001)
            beam((xx,yy-l*.5,z),(xx,yy+l*.5,z),.009,.012,zinc,caps=False)
            beam((xx,yy-l*.5,F),(xx,yy-l*.5,z),.013,.014,steel,caps=False)
        beam((x-w/2,yy-l*.5,z),(x+w/2,yy-l*.5,z),.009,.009,zinc,caps=False)
def tyre(x,y,z,r=.121):
    p=V((x,y,z)); h=.083
    ring(p,Z,[(0,r*.85),(.012,r),(.071,r),(h,r*.85),(h,r*.55),(0,r*.55)],rubber,12)
    ring(p,Z,[(h,r*.79),(h+.003,r*.716)],shadow,12)
def crate(x,y,z,w,l,h,m=olive,ang=0):
    a=V((cos(ang),sin(ang),0)); b=Z.cross(a)
    p=V((x,y,z))
    box(p+Z*(h*.5),(w,l,h),m,'box',1.35,(a,b,Z),skip='u')
    box(p+Z*(h-.017),(w+.014,l+.014,.039),od2 if m==olive else dun,'bolts',1.,(a,b,Z))
    for s in (-1,1):
        box(p+a*(w*.358*s)+Z*(h*.527),(.023,l+.021,h*1.05),dun if m==olive else steel,'',1.,(a,b,Z),skip='lru')
    return z+h*1.06
def fuel():
    x=-1.115; z=.29
    for y in (-.855,-.456):
        box((x,y,.112),(.311,.086,.15),steel,skip='u')
        box((x,y,.057),(.382,.126,.044),dun,skip='u')
        ring((x,y,z),Y,[(-.022,.17),(-.022,.19),(.022,.19),(.022,.17)],steel,12)
    pipe((x,-.977,z),(x,-.329,z),.179,light,16,caps=False)
    for y,s in ((-.977,-1),(-.329,1)):
        pipe((x,y,z),(x,y+.028*s,z),.179,buff,16,.148)
    pipe((x,-.704,z+.17),(x,-.704,z+.209),.047,steel)
    pipe((x,-.704,z+.207),(x,-.704,z+.237),.057,olive)
    pipe((x,-1.004,z),(x,-1.048,z),.035,steel)
    path([(x,-1.044,z),(-1.111,-1.065,.175),(-1.055,-1.07,.09),(-.985,-.97,.083),
          (-.963,-.813,.139),(-.96,-.618,.327),(-.995,-.48,.401)],.015,gasket,6)
def dressing():
    barrier(-1.366,-1.309,2,l=.278,h=.341)
    barrier(1.379,-1.292,2,l=.315,w=.213,h=.303)
    fuel()
    crate(-1.082,-1.268,F,.271,.299,.24,olive,.067)
    h=crate(1.092,-1.247,F,.279,.31,.206,olive,-.077)
    crate(1.095,-1.249,h,.217,.223,.148,sand,.046)
    for x,y,n,r in ((1.105,-.917,3,.121),(-1.397,-.67,2,.088)):
        for i in range(n):tyre(x+R(-.008,.008),y,F+i*.084,r)
    # Mobile drawer chest and small roller wheels
    for x in (1.301,1.445):
        for y in (-.747,-.565):
            pipe((x,y-.021,.078),(x,y+.021,.078),.038,rubber,7)
    box((1.373,-.656,.226),(.19,.245,.25),olive,'box',1.3)
    for i in range(4):
        box((1.27,-.656,.153+i*.053),(.021,.206,.013),rim,skip='r')
    box((1.373,-.656,.363),(.219,.281,.031),steel,top=dun)
    # Twin floodlights over the service court
    x=-1.392; y=-.394
    pipe((x,y,F),(x,y,.216),.065,steel)
    pipe((x,y,.216),(x,y,1.34),.026,zinc,8,.014)
    box((x,y,1.337),(.05,.32,.031),steel)
    for delta in (-1,1):
        c=V((x,y+delta*.092,1.409))
        n=V((.741,-.402,-.4)).normalized(); u=Z.cross(n).normalized(); v=n.cross(u)
        box(c,(.149,.087,.097),steel,'',1.,(u,v,n))
        quad(c+n*.05-u*.061-v*.033,u*.122,v*.066,ivory,'window',1.26)
    log('Detailed base',part.triangles)

def scaffold():
    Part('Scaffold')
    foundation()
    ys=[-.563,-.074,.411,.912,1.405]
    # Concrete strip footings, partially fixed side walls and exposed bents
    for s in (-1,1):
        box((.919*s,.433,.101),(.164,2.12,.128),pad,'stone',1.,skip='u')
        for i,y in enumerate(ys):
            box((s*.908,y,.469),(.066,.081,.68),steel,skip='u')
            box((s*.908,y,.191),(.122,.117,.105),zinc,skip='u')
            if i<4 and (i>1 or (i==1 and s<0)):
                box((s*.92,y+.237,.474),(.038,.445,.642),tan if i!=3 else buff,'wall',1.33,skip='u')
            beam((s*.908,y,.559),(s*.707,y,.929),.049,.043,zinc,caps=False)
        box((s*.908,.415,.788),(.097,2.061,.081),dun)
        box((s*1.209,.408,.071),(.462,2.076,.069),pad,'stone',.82,skip='u')
        # Tube and coupler scaffold: two lift levels, inside and outside standards
        for x in (s*1.416,s*1.082):
            for i,y in enumerate(ys):
                box((x,y,.132),(.094,.092,.055),steel,skip='u')
                wire((x,y,.149),(x,y,1.31),.021,zinc,5)
                for z in (.482,.928):
                    box((x,y,z),(.061,.061,.053),steel,skip='tu')
                wire((x,y,.931),(s*1.071 if abs(x)>1.2 else s*.928,y,.931),.019,steel,4)
                if i<4 and abs(x)>1.2:
                    for z0,z1 in [(.181,.907),(.907,.181)]:
                        wire((x+s*.026,y,z0),(x+s*.026,ys[i+1],z1),.012,steel,4)
            for z in (.488,.927,1.105,1.27):
                wire((x,ys[0]-.041,z),(x,ys[-1]+.04,z),.018,zinc,4)
        for z in (.517,.963):
            for j in range(3):
                x=s*(1.127+j*.108)
                for i in (0,1):
                    if z>.9 and i==0 and s<0 and j==1: continue
                    box((x,-.085+i*.997,z),(.1,.988,.034),pine if j!=1 else dun,'wood',1.26)
        # Temporary handrails on the end of the run
        for y in (ys[0],ys[-1]):
            for z in (1.104,1.267):
                wire((s*1.414,y,z),(s*1.068,y,z),.016,steel,4)
    for i,y in enumerate(ys):
        if i==1:continue
        def bow(dr,y):
            return [V((.91*sin(a)*(1+dr),y,.783+(.498+dr)*cos(a))) for a in
                    [-pi/2+j*pi/12 for j in range(13)]]
        for v in (-1,1):
            strip(bow(-.024,y+.029*v),bow(.024,y+.029*v),steel,flip=v==1)
            strip(bow(.024*v,y-.029),bow(.024*v,y+.029),buff,flip=v==-1)
        if i>0:
            beam((-.918,y,.786),(.918,y,.786),.047,.043,steel)
            beam((0,y,.786),(0,y,1.281),.036,.038,zinc)
        if i==3:
            strip(bow(0,y+.023)[:6],bow(0,ys[-1])[:6],buff,'roof',1.6)
    for j in (-1,0,1):
        beam((j*.638,ys[0],1.236-abs(j)*.14),(j*.638,ys[-1],1.236-abs(j)*.14),.04,.038,zinc)
    for i in range(4):
        box((-.68+i*.451,1.419,.441),(.431,.036,.698 if i<3 else .478),sand,'wall',1.55)
    # Ladder, loose rails, stacked panel bundle and stores
    for x in (1.139,1.362): beam((x,-.917,F),(x,-.567,1.223),.024,.026,steel)
    for i in range(10):
        v=.059+.097*i
        beam((1.137,-.917+.35*v,F+1.186*v),(1.364,-.917+.35*v,F+1.186*v),.021,.019,zinc,caps=False)
    for i in range(4):
        box((-.512,-1.104,F+.027+i*.052),(.936,.487,.047),buff if i%2 else dun,'hatch',1.36)
    for x in (-.808,-.206):box((x,-1.104,.15),(.037,.507,.211),steel,skip='lru')
    for j in range(5):
        pipe((.413+j*.089,-1.384,.079),(.413+j*.089,-.209+.057*j,.079),.041,zinc,6)
    crate(-1.212,-.989,F,.337,.516,.282,olive,-.084)
    log('Scaffold',part.triangles)
def rubble():
    Part('Rubble'); foundation(True)
    # Irregular ash bank. Flat-shaded triangles are individually unwrapped.
    def heap(x,y,rx,ry,ht,n=14):
        rings=[]
        for r in [1,.65,.287]:
            pts=[]
            for i in range(n):
                a=(i+R(-.18,.18))*pi*2/n
                pts.append(V((x+rx*r*R(.88,1.08)*cos(a),y+ry*r*R(.86,1.09)*sin(a),
                              F+.002+ht*(1.-r)*R(.76,1.25))))
            rings.append(pts)
        for i in range(n):
            for a,b in zip(rings,rings[1:]):
                poly([a[i-1],a[i],b[i]],random.choice([debris,ash,ballast]),'rubble',1.06)
                poly([b[i-1],a[i-1],b[i]],random.choice([debris,ash]),'rubble',1.18)
            poly([rings[2][i-1],rings[2][i],(x,y,F+ht)],ash,'rubble',1.25)
    heap(0,.153,1.337,1.176,.308,22)
    heap(1.055,-.546,.391,.662,.178)
    heap(-.965,.532,.466,.802,.203)
    # Broken, folded ribbed siding and crumpled roof panels.
    def folded(x,y,angle,length,width,zs,m,kind='wall'):
        u=V((cos(angle),sin(angle),0)); v=Z.cross(u)
        def fold(t):
            return [V((x,y,z))+u*(length*(i/(len(zs)-1)-.5))+v*(width*t) for i,z in enumerate(zs)]
        for t in (-.5,.5):
            b=fold(t)
            strip([p-Z*.019 for p in b],b,clay,flip=t>0)
            for p,q in zip(b,b[1:]):beam(p,q,.023,.03,steel,caps=False)
        strip(fold(-.5),fold(.5),m,kind,1.69)
        strip([p-Z*.018 for p in fold(.5)],[p-Z*.018 for p in fold(-.5)],ash)
        for t in (-.27,.19):
            for p,q in zip(fold(t),fold(t)[1:]):beam(p,q,.021,.019,dun,caps=False)
    folded(-.998,.544,1.49,1.45,.513,[.073,.183,.36,.159,.089],sand)
    folded(.183,.863,.44,1.365,.622,[.143,.327,.383,.288,.075],buff,'roof')
    folded(.955,.123,1.15,1.282,.464,[.089,.222,.192,.376,.116],tan)
    folded(-.35,-.274,-.514,.973,.501,[.141,.367,.249,.185],slat,'roll')
    folded(1.066,-.974,-.453,.684,.438,[.193,.141,.23,.067],clay,'wall')
    # Large snapped arch sections
    for x,y,a in [(-.31,.144,-.76),(-.059,.49,.16),(.841,.311,1.686)]:
        u=V((cos(a),sin(a),0)); v=Z.cross(u)
        p=[V((x,y,.164+.206*cos(t)))+u*(.781*sin(t))+v*(.191*cos(t)) for t in
           [-1.26+.263*i for i in range(10)]]
        for l,h in zip(p,p[1:]):
            beam(l,h,.077,.062,dun,caps=False)
            beam(l+Z*.027,h+Z*.027,.089,.022,light,caps=False)
    # Bent and scorched girders
    for j in range(18):
        x=R(-.99,.99); y=R(-.635,1.024); a=R(.21,3.1)
        v=V((cos(a),sin(a),0))*R(.19,.431)
        h=.109+.261*max(0,1.-math.hypot(x,y-.15))
        p=V((x,y,h))
        beam(p-v+Z*R(-.059,.05),p+v+Z*R(-.052,.062),R(.026,.089),R(.034,.056),random.choice((zinc,steel,dun)))
    # Fallen tower on the apron, still attached to its footing
    p=V((-.866,-.841,.168)); u=V((1,-.19,-.046)).normalized()
    v=Z.cross(u).normalized(); w=u.cross(v)
    def corner(i,j):
        return p+u*i*.205+(v*cos(j*pi*.5+.764)+w*sin(j*pi*.5+.764))*(.131-i*.016)
    for j in range(4):
        beam(corner(0,j),corner(6,j),.02,.02,steel)
        for i in range(6):
            wire(corner(i,j-1),corner(i,j),.012,zinc)
            wire(corner(i,j),corner(i+1,j-1),.009,steel)
    beam(p+u*1.23,p+u*1.641,.031,.028,zinc)
    box(p-u*.019,(.06,.297,.304),clay,'bolts',1.2, (u,v,w))
    ring((-.421,-1.172,.053),V((.426,.063,.912)),[(0,.01),(.049,.152),(.069,.151),(.016,.01)],dun)
    barrier(-1.294,-.945,1,w=.247,h=.181)
    tyre(.624,-.762,F)
    # Spilled aggregate, fragmented siding and concrete
    stones(1.19,-.663,.058,.49,.89,53,.049)
    stones(-1.192,-1.09,.05,.416,.59,40,.041)
    for i in range(119):
        x=R(-1.298,1.293); y=R(-1.273,1.321)
        h=max(.047,.321-.271*math.hypot(x,y-.132))
        if y<-.86 and abs(x)<.74: continue
        m=random.choice((steel,ash,dun,debris,sand,ballast))
        rot=Euler((R(-.33,.33),R(-.39,.39),R(0,pi))).to_matrix()
        size=R(.04,.184)
        box((x,y,h+size*.253),(size,size*R(.39,.901),size*.397),m,'stone',.96,
            [rot@a for a in (X,Y,Z)],skip='u')
    log('Rubble',part.triangles)

Part('Base')
foundation(); hangar(); gantry(); module(1); module(-1); dressing()
door(); bridge(); mast(); scaffold(); rubble()
log('All geometry',sum(p.triangles for p in parts),len(charts),'charts')
for p in parts:
    a=np.asarray([v for pp,c,uv in p.faces for v in pp])
    log(p.name,a.min(0),a.max(0))
    assert abs(a[:,:2]).max()<1.50001 and a[:,2].min()>=0

def pack():
    # Descending-height shelves with a three-texel gutter on each side.
    # Thin components remain separate, so contact dirt can vary by face.
    def attempt(texels):
        for c in charts:
            c.pw=max(2,round(c.w*c.scale*texels))
            c.ph=max(2,round(c.h*c.scale*texels))
        x=y=h=0
        for c in sorted(charts,key=lambda c:-c.ph):
            if x+c.pw+6>2048:
                x=0; y+=h; h=0
            h=max(h,c.ph+6)
            c.x=x+3; c.y=y+3; x+=c.pw+6
        return y+h<=2048
    lo,hi=5,401
    while hi-lo>1:
        mid=(hi+lo)//2
        if attempt(mid):lo=mid
        else:hi=mid
    assert attempt(lo)
    log('Atlas',lo,'texels/tile at unit density',sum(c.pw*c.ph for c in charts)/2048**2)
pack()
root=bpy.data.objects.new('VehiclePlant',None)
scene.collection.objects.link(root)
materials=[]
for name in slots:
    mat=bpy.data.materials.new(name)
    if mat.node_tree is None:mat.use_nodes=True
    materials.append(mat)
for p in parts:p.mesh()
log('Mesh data ready')

def environment():
    render=scene.render
    render.engine='CYCLES'
    scene.cycles.samples=7
    scene.cycles.max_bounces=3; scene.cycles.diffuse_bounces=2
    scene.cycles.use_denoising=True
    render.film_transparent=False
    render.image_settings.file_format='PNG'
    render.image_settings.color_mode='RGB'
    render.image_settings.color_depth='8'
    render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=-.53
    world=bpy.data.worlds.new('High desert')
    scene.world=world
    if world.node_tree is None:world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.75,.839,.98,1)
    bg.inputs['Strength'].default_value=.865
    sun=bpy.data.lights.new('Noon','SUN')
    sun.energy=5.15; sun.color=(1,.933,.846); sun.angle=radians(2.3)
    sunob=bpy.data.objects.new('Sun',sun);scene.collection.objects.link(sunob)
    sunob.rotation_euler=V((-.84,-.62,1.46)).to_track_quat('Z','Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.001))
    ground=bpy.context.object
    m=bpy.data.materials.new('Preview sand')
    if m.node_tree is None:m.use_nodes=True
    ground.data.materials.append(m)
    links=m.node_tree.links
    def node(name,**kw):
        p=m.node_tree.nodes.new('ShaderNode'+name)
        for k,v in kw.items():
            if hasattr(v,'node'): links.new(v,p.inputs[k])
            else:p.inputs[k].default_value=v
        return p
    obj=node('TexCoord').outputs['Object']
    def noise(f,rough):
        return node('TexNoise',Vector=obj,Scale=f,Detail=4.,Roughness=rough).outputs[0]
    def blend(mode,a,b,fac):
        t=node('MixRGB',Fac=fac,Color1=a,Color2=b)
        t.blend_type=mode
        return t.outputs[0]
    large=noise(1.21,.78); grit=noise(91.,.72)
    mix=blend('MIX',large,grit,.557)
    rc=node('ValToRGB',Fac=mix)
    ramp=rc.color_ramp
    ramp.elements[0].position=.309; ramp.elements[0].color=lin('54402E')
    ramp.elements[1].position=.664; ramp.elements[1].color=lin('B8996F')
    ramp.elements.new(.477).color=lin('826B4F')
    bump=node('Bump',Strength=.64,Distance=.018,Height=blend('MIX',noise(21,.732),grit,.566))
    bs=m.node_tree.nodes.get('Principled BSDF')
    links.new(rc.outputs[0],bs.inputs['Base Color'])
    links.new(bump.outputs[0],bs.inputs['Normal'])
    bs.inputs['Roughness'].default_value=.96
    cam=bpy.data.cameras.new('Inspection')
    camera=bpy.data.objects.new('Inspection',cam);scene.collection.objects.link(camera)
    scene.camera=camera;cam.type='ORTHO'
    return camera

def previews():
    cam=environment()
    az=radians(29.5); el=radians(50)
    f=V((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    right=V((cos(az),sin(az),0))
    cam.rotation_euler=f.to_track_quat('Z','Y').to_euler()
    for states in (False,True):
        width,height=(1792,854) if states else (1320,1280)
        if states:scene.cycles.samples=5
        for p in parts:
            p.obj.hide_render=(p.name in ('Scaffold','Rubble'))!=states
            if states and p.name in ('Scaffold','Rubble'):
                p.obj.location=right*(-2.216 if p.name=='Scaffold' else 2.216)
        cam.data.ortho_scale=9.32 if states else 5.03
        cam.location=f*12+Z*(.49 if states else .92)
        scene.render.resolution_x=width; scene.render.resolution_y=height
        out='preview'+('-states' if states else '')+'.png'
        scene.render.filepath=str(OUT/out)
        bpy.ops.render.render(write_still=True)
        log('Rendered',out)
    for p in parts:p.obj.location=p.pos

# An analytic surface bake. Every face has an independent parameter chart or
# shares a developed strip with adjacent faces. Evaluate cavity shading by
# tracing a cosine-weighted hemisphere in the appropriate assembly only.
def occlusion():
    from mathutils.bvhtree import BVHTree
    tau=2*pi
    def directions(normal):
        a,b=basis(normal)
        return [(a*cos(t)+b*sin(t))*sqrt(r)+normal*sqrt(1.-r)
                for i in range(16) for r,t in [((i+.5)/16,i*2.3999632)]]
    lut={}
    # Each chart stores a small lattice of visibility samples in atlas order.
    for c in charts:
        c.ow=max(1,(c.pw+3)//4); c.oh=max(1,(c.ph+3)//4)
        c.occ=np.zeros((c.oh,c.ow),np.float32)
    for group in (parts[:4],[parts[4]],[parts[5]]):
        faces=[f for p in group for f in p.faces]
        points=[]; polygons=[]
        for pp,_,_ in faces:
            i=len(points); points.extend(pp); polygons.append(range(i,i+len(pp)))
        bvh=BVHTree.FromPolygons(points,polygons)
        for pp,c,uv in faces:
            if len(pp)!=4 or uv[0][1]!=0 or uv[1][1]!=0 or uv[-1][1]!=1: continue
            ul=uv[0][0]; ur=uv[1][0]
            if ur-ul<.00001:continue
            a,b,e,d=pp; h=b-a; j=e-d
            n=h.cross(d-a).normalized()
            if n.length<.6:continue
            key=tuple(round(x,3) for x in n)
            if key not in lut:lut[key]=directions(n)
            rays=lut[key]
            for y in range(c.oh):
                v=(y+.5)/c.oh
                p0=a.lerp(d,v)+n*.003
                du=h.lerp(j,v)
                for x in range(round(ul*c.ow),round(ur*c.ow)):
                    u=((x+.5)/c.ow-ul)/(ur-ul)
                    p=p0+u*du
                    amount=0
                    for ray in rays:
                        distance=bvh.ray_cast(p,ray,.286)[3]
                        if distance is not None:amount+=1.-distance/.286
                    c.occ[y,x]=amount/16.
        log('Baked cavities',group[0].name)

# Bake in horizontal strips so even a high resolution atlas has a small
# working set. Bands and grooves are specified in tiles, independent of atlas
# packing. Deliberately extend colour beyond UV borders before JPEG encoding.
def sat(x):
    return np.minimum(np.maximum(x,0.),1.)
def noise(x,y,seed):
    i=x.astype(np.int32); j=y.astype(np.int32)
    a=(x-i).astype('f'); b=(y-j).astype('f')
    a=a*a*(3.-2.*a); b=b*b*(3.-2.*b)
    q=(i*12763+j*15731+seed*15823).astype(np.int32)
    def hash32(k):
        k=((k>>16)^k)*0x45d9f3b
        k=((k>>16)^k)*0x45d9f3b
        return (((k>>16)^k)&65535).astype('f')/32768.-1.
    return ((1.-b)*((1.-a)*hash32(q)+a*hash32(q+12763))
          + b*((1.-a)*hash32(q+15731)+a*hash32(q+28494)))
def line(x,w,f):
    return sat((w+.5*f-abs(x))/f)
def repeat(x,step):
    return abs((x+step*.5)%step-step*.5)
def bake_atlas():
    occlusion()
    idx=np.zeros((2048,2048),np.int32)
    kinds=list(dict.fromkeys(c.kind for c in charts))
    fields=[]; occ=[]; off=0
    for c in charts:
        idx[c.y-3:c.y+c.ph+3,c.x-3:c.x+c.pw+3]=c.idx
        ma,col,rough=swatches[c.m]
        fields.append([c.x,c.y,c.pw,c.ph,c.w,c.h,*c.z,ma,*bytes.fromhex(col),rough,
                       kinds.index(c.kind),off,c.ow,c.oh])
        occ.append(c.occ.ravel());off+=c.ow*c.oh
    occ=np.concatenate(occ)
    fields=np.array(fields,dtype='f').T.copy()
    base=np.empty((2048,2048,3),'f')
    roughness=np.empty((2048,2048),'f')
    relief=np.empty_like(roughness)
    for start in range(0,2048,128):
        sl=slice(start,start+128)
        t=idx[sl]
        x0,y0,pw,ph,w,h,z0,zu,zv,material,cr,cg,cb,finish,k,o,ow,oh=fields[:,t]
        xx=np.arange(2048,dtype='f')[None,:]+.5
        yy=np.arange(start,start+128,dtype='f')[:,None]+.5
        u=(sat((xx-x0-.5)/(pw-1))*(pw-1)+.5)/pw
        v=(sat((yy-y0-.5)/(ph-1))*(ph-1)+.5)/ph
        x=u*w; y=v*h; z=z0+u*zu+v*zv
        def kind(s):return k==kinds.index(s)
        def mix(a,b,q):return a+(b-a)*q
        def interp(uu,vv):
            uu=np.clip(uu,0,ow-1); vv=np.clip(vv,0,oh-1)
            i=uu.astype('i'); j=vv.astype('i')
            p=o.astype('i')+i+j*ow.astype('i')
            dx=(i<ow-1).astype('i');dy=(j<oh-1).astype('i')*ow.astype('i')
            return mix(mix(occ[p],occ[p+dx],uu-i),mix(occ[p+dy],occ[p+dy+dx],uu-i),vv-j).astype('f')
        ao=interp(u*ow-.5,v*oh-.5)
        # Multi-scale mottling, sun bleaching, white chips and accumulated soil
        grain=noise(xx*1.03,yy*1.03,57)
        fine=noise(xx*.43,yy*.43,33)
        mid=noise(xx*.153,yy*.153,78)
        cloud=noise(xx*.043,yy*.043,18)
        stain=noise(xx*.09,yy*.021,99)
        drips=noise(xx*.423,yy*.013,125)
        dx=np.minimum(x,w-x); dy=np.minimum(y,h-y)
        edge=np.minimum(dx,dy)
        f=np.maximum(w/pw,h/ph)
        tint=(t*2711%37).astype('f')/37.-.5
        ispaint=(material==0)|(material==5)|(material==1)
        matte=(material!=4)
        side=sat(abs(zv)/(h+.00001)+abs(zu)/(w+.00001))
        dirt=sat((.288-z+mid*.043+cloud*.108+fine*.031)*4.5)*side
        worn=sat((.008+fine*.0065+mid*.004-edge)*182)*matte
        chipped=worn*sat((grain+fine*.72+.47)*2.8)
        chips=sat((mid*.64+fine*.61+grain*.75-1.025)*3)
        marks=(sat((.106-edge)*10)*.78+.23)*chips
        stainline=side*sat(stain*.87+drips*.74+fine*.23+.19)*sat(.91-v+.26*cloud)
        shade=(.982+.039*tint+.039*grain+.052*fine+.064*mid+.076*cloud+.042*stain
               -.157*dirt-.138*stainline-.155*marks-.16*worn+.267*chipped-.36*ao)
        shade+=side*(.018-.058*sat((1.-v)*7.)*sat((v-.8)*7.))
        gloss=finish+.045*grain+.075*mid+.049*cloud+.071*ao-.2*chipped+.08*dirt
        bump=grain*.021+mid*.034+fine*.033-.164*marks-.149*worn
        # Groove shadow and tangent space relief share the same mask.
        def groove(mask,depth=.39,lift=.65):
            nonlocal shade,bump,gloss
            shade-=depth*mask; bump-=lift*mask; gloss+=mask*.046
        def highlight(mask,luma=.127,lift=.45):
            nonlocal shade,bump
            shade+=luma*mask; bump+=lift*mask
        def seam(dist,mask,width=.004,depth=.33):
            groove(line(dist,width,f)*mask,depth,.66)
            highlight(line(dist-width-.005,.003,f)*mask,.103,.27)
        def bolt(dist,mask,r=.007):
            groove(mask*line(dist,r+.003,f),.47,.26)
            highlight(mask*line(dist,r-.001,f),.55,.39)
        wall=kind('wall')|kind('flatwall')|kind('gable')
        interval=w/np.maximum(1.,np.round(w/.104))
        dd=repeat(x,interval)
        seam(dd,wall,.004,.305)
        highlight(line(dd-.017,.006,f)*wall,.092,.45)
        groove(wall*line(dd,.021,f),.072,.133)
        bolt(np.hypot(dd-.027,dy-.034),wall)
        panel=kind('hatch')|kind('personnel')|kind('box')|kind('lid')
        seam(edge-.019,panel,.0045)
        bolt(np.hypot(dx-.034,dy-.034),panel|kind('bolts'),.008)
        seam(dx-.011,kind('bolts')&(w>.175),.0035,.2)
        groove(line(repeat(y,.051),.006,f)*kind('lid')*(dx>.042)*(dy>.081),.089,.162)
        highlight(line(repeat(y+.009,.051),.004,f)*kind('lid')*(dx>.042)*(dy>.081),.057,.117)
        # Narrow standing seams run over the curved roof between the steel bows.
        roof=kind('roof')
        groove(roof*sat(1.-dy/.068),.343,.14)
        groove(roof*line(repeat(y,h/12),.0029,f),.093,.143)
        highlight(roof*line(repeat(y+.006,h/12),.0026,f),.077,.126)
        seam(repeat(x,w/12),roof,.004,.36)
        seam(y-h*.5,roof,.0044,.32)
        bolt(np.hypot(repeat(x+.012,w/24),dy-.043),roof,.0068)
        shade+=roof*(.038*np.sin(np.floor(x*12/w)*7.6+t*.13)-.206*sat(drips+mid*.57)*sat((.123-dy)*8))
        rib=kind('rib')|kind('arch')
        bolt(np.hypot(repeat(x+.024,w/22),dy-.017),rib,.0074)
        seam(repeat(x,w/10),kind('arch'),.0035,.23)
        groove(line(dy,.006,f)*rib,.19,.1)
        # Extrusions, insulated shutter and vents
        shutter=kind('roll')
        dd=repeat(y+.01,.075)
        groove(line(dd,.008,f)*shutter,.306,.739)
        highlight(line(repeat(y-.005,.075),.006,f)*shutter,.222,.312)
        seam(repeat(y,.025),shutter,.0026,.175)
        groove(line(dx,.023,f)*shutter,.286,.241)
        louver=kind('louver')|kind('slats')|kind('drum')
        dd=repeat(y,h/np.maximum(2.,np.round(h/.026)))
        groove(line(dd,.007,f)*louver,.46,.693)
        highlight(line(dd-.009,.004,f)*louver,.267,.132)
        groove(line(edge,.009,f)*louver,.326,.261)
        glassmask=(material==4)
        groove(line(edge,.009,f)*glassmask,.396,.463)
        highlight(line(edge-.012,.0027,f)*glassmask,.239,.124)
        shade+=glassmask*(.149-.25*v+.083*stain+.082*line(v-.25*u-.308,.06,.16))
        highlight(line(repeat(x,w/4),.0028,f)*kind('skylight'),.166,.118)
        # Roof fan blades and perforated screen
        radius=np.hypot(u-.5,v-.5)
        theta=np.arctan2(u-.5,v-.5)
        fan=kind('fan')
        fanblade=fan*(radius<.449)*(np.sin(7*theta+radius*8.)>.04)
        highlight(fanblade,1.163,.49)
        highlight(line(repeat(radius,.072),.011,.018)*fan,.362,.229)
        # Wire cage, geotextile and aggregate
        mesh=kind('mesh')
        a=repeat(x,w/np.maximum(1,np.round(w/.061)))
        b=repeat(y,h/np.maximum(1,np.round(h/.06)))
        groove(mesh*line(np.minimum(a,b),.0046,f),.481,.091)
        highlight(mesh*line(np.minimum(a,b)-.005,.0028,f),.115,.668)
        gravel=kind('rubble')
        shade+=gravel*(grain*.23+fine*.25+mid*.152-.045)
        bump+=gravel*(grain*.222+fine*.213)
        shade+=kind('wood')*drips*.14
        shade-=kind('ac')*sat(.64-v)*sat(drips+mid*.5+.35)*.36
        shade-=wall*side*sat(.88-z)*sat(drips*1.6+.26)*sat((stain+.37)*1.9)*.17
        tread=(cr==52.) & (w>.56) & (h>.051)
        groove(tread*line(repeat(x+dy*.49,.038),.006,f),.269,.348)
        seam(dx-.036,kind('girder'),.005,.27)
        bolt(np.hypot(repeat(x,.157),dy-.032),kind('girder'),.009)
        # Expansion cuts, drain covers and dark rubber tracks on the apron
        slab=kind('apron')|kind('ruins')
        xxp=x-1.5; yyp=y-1.5
        joint=np.minimum(repeat(x,.75),repeat(y,.498))
        seam(joint,slab,.005,.43)
        groove(line(joint,.017,f)*slab,.076,.121)
        track=abs(abs(xxp)-.409-yyp*yyp*.019)
        lane=sat((-yyp+.53+mid*.072)*2.17)
        marks=slab*lane*sat((.133-track+stain*.019+fine*.01)*16.)
        groove(marks,.186,.061)
        groove(line(repeat(y+abs(xxp)*.27,.042),.011,f)*marks,.071,.036)
        shade+=slab*(.058*fine+.101*cloud-.258*sat((stain+mid+fine*.42-.721)*1.36))
        drain=slab*(abs(yyp+.846)<.202)*(abs(abs(xxp)-.642)<.047)
        groove(drain,.59,.57)
        highlight(drain*line(repeat(y,.027),.005,f),.221,.384)
        shade-=kind('ruins')*(.087+.226*sat(1.2-np.hypot(xxp,yyp)))
        # The team image is a neutral wear mask; its PBR factor is #9A9A9A.
        soil=(.162*dirt+.175*chipped+.124*sat(.42+mid+stain*.43)*side)*matte
        for channel,col,dust in zip(range(3),(cr,cg,cb),(167.,147.,113.)):
            rgb=mix(col*shade,dust+.28*(col-120.)+grain*17.,soil)
            base[sl,:,channel]=sat(np.where(material==5,shade,rgb/255.))
        roughness[sl]=np.clip(gloss,.235,.992)
        relief[sl]=bump
    log('Baked paint, dust, surface relief')
    def half(x):
        return (x[0::2,0::2]+x[0::2,1::2]+x[1::2,0::2]+x[1::2,1::2])*.25
    # Central differences within UV islands, averaged for the half-size map
    grad=[]
    for axis in (1,0):
        a,b=np.roll(relief,1,axis),np.roll(relief,-1,axis)
        grad.append(half((a-b)*.842*(idx==np.roll(idx,1,axis))*(idx==np.roll(idx,-1,axis))))
    normal=np.stack([grad[0],grad[1],np.ones_like(grad[0])],axis=-1)
    normal=normal/np.linalg.norm(normal,axis=2,keepdims=True)*.5+.5
    return base,half(roughness),normal
def baked_image(name,pixels,color=False):
    # Byte images receive already encoded RGB samples, not radiance.
    n=len(pixels)
    im=bpy.data.images.new(name,width=n,height=n,alpha=False,float_buffer=False)
    im.colorspace_settings.name='sRGB' if color else 'Non-Color'
    array=np.ones((n,n,4),dtype='f')
    if pixels.ndim==2:
        array[:,:,1]=pixels
    else:array[:,:,:3]=pixels
    im.pixels.foreach_set(array.ravel())
    im.update()

    return im
def connect(maps):
    base=baked_image('VehiclePaint',maps[0],True)
    rough=baked_image('VehicleRoughness',maps[1])
    normal=baked_image('VehicleNormals',maps[2])
    for m in materials:
        nodes=m.node_tree.nodes; link=m.node_tree.links.new
        bs=nodes.get('Principled BSDF')
        bs.inputs['Metallic'].default_value=.36 if m.name=='Metal' else 0.
        def image_node(im,y):
            n=nodes.new('ShaderNodeTexImage'); n.image=im; n.location=(-890,y)
            return n.outputs['Color']
        color=image_node(base,430)
        if m.name=='TeamColor':
            tint=nodes.new('ShaderNodeMixRGB'); tint.location=(-477,430)
            tint.blend_type='MULTIPLY'; tint.inputs[0].default_value=1.
            tint.inputs[2].default_value=lin('9A9A9A')
            link(color,tint.inputs[1]); color=tint.outputs[0]
        link(color,bs.inputs['Base Color'])
        split=nodes.new('ShaderNodeSeparateColor');split.location=(-477,60)
        link(image_node(rough,60),split.inputs[0])
        link(split.outputs[1],bs.inputs['Roughness'])
        norm=nodes.new('ShaderNodeNormalMap'); norm.location=(-477,-240)
        link(image_node(normal,-240),norm.inputs['Color'])
        link(norm.outputs['Normal'],bs.inputs['Normal'])
def lossless_normals(pixels):
    # Blender's JPEG option affects all slots. Restore the normal data as
    # lossless RGB PNG to avoid chroma subsampling on steel ribs and rivets.
    import zlib
    raw=GLB.read_bytes()
    n=struct.unpack_from('<I',raw,12)[0]
    g=json.loads(raw[20:20+n])
    # Some versions of the exporter omit a constant multiply factor.
    # Keep the six materials on the same three texture bindings.
    for m in g['materials']:
        if m['name']=='TeamColor':
            m['pbrMetallicRoughness']['baseColorFactor']=list(lin('9A9A9A'))
        for d,key in [(m,'normalTexture'),(m['pbrMetallicRoughness'],'baseColorTexture'),
                      (m['pbrMetallicRoughness'],'metallicRoughnessTexture')]:
            d[key]['index']=g['textures'].index(g['textures'][d[key]['index']])
    if max(m['normalTexture']['index'] for m in g['materials'])<3 and len(set(map(str,g['textures'])))==3:
        g['textures']=g['textures'][:3]
    b=raw[28+n:]
    normals=g['textures'][g['materials'][0]['normalTexture']['index']]['source']
    im=g['images'][normals]; view=g['bufferViews'][im['bufferView']]
    w=len(pixels)
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    scan=b''.join(b'\0'+row.tobytes() for row in np.rint(pixels[::-1]*255).astype('u1'))
    png=(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,w,8,2,0,0,0))+
         chunk(b'IDAT',zlib.compress(scan,6))+chunk(b'IEND',b''))
    def align(s,pad):
        return s+pad*((-len(s))%4)
    start=view.get('byteOffset',0)
    oldsize=(view['byteLength']+3)&~3
    change=len(align(png,b'\0'))-oldsize
    if len(raw)+change>=4999800:
        log('Retaining JPEG normals for size budget')
        return
    b=b[:start]+align(png,b'\0')+b[start+oldsize:]
    for v in g['bufferViews']:
        if v.get('byteOffset',0)>start:v['byteOffset']+=change
    im['mimeType']='image/png';view['byteLength']=len(png)
    g['buffers'][0]['byteLength']=len(b)
    j=align(json.dumps(g,separators=(',',':')).encode(),b' ')
    data=struct.pack('<4sIIII',b'glTF',2,28+len(j)+len(b),len(j),0x4e4f534a)+j
    GLB.write_bytes(data+struct.pack('<II',len(b),0x004e4942)+b)

def export(maps):
    connect(maps)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',export_yup=True,
        export_apply=True,export_texcoords=True,export_normals=True,export_materials='EXPORT',
        export_animations=False,export_cameras=False,export_lights=False,
        export_image_format='JPEG',export_jpeg_quality=89,export_image_quality=89,
        export_extras=False,export_skins=False,export_morph=False)
    lossless_normals(maps[2])
    log('Exported GLB',GLB.stat().st_size)

maps=bake_atlas()
export(maps)
del maps
audit()
if 'export' not in args:
    scene=bpy.context.scene
    for p in parts:p.obj=bpy.data.objects[p.name]
    previews()
