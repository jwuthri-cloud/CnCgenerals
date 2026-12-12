"""Expeditionary fuel cell array. Run with Blender 5.3 from this directory."""
import os, sys, math, random, json, struct
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector, Euler
from math import pi, sin, cos, sqrt, atan2, ceil

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
GLB = HERE / "fuel-cell-array.glb"
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
def import_and_check():
    """Read the binary from disk with Blender's glTF importer, then inspect it."""
    bpy.ops.import_scene.gltf(filepath=str(GLB),merge_vertices=False)
    bpy.context.view_layer.update()
    objects={o.name:o for o in bpy.context.scene.objects}
    expected={'FuelCellArray':None,'Fans':'FuelCellArray'}
    expected.update({n:'FuelCellArray' for n in ['Base','Scaffold','Rubble','Masts']})
    expected.update({f'Fan{i}':'Fans' for i in range(1,5)})
    assert set(objects)==set(expected),list(objects)
    low,high=np.ones(3)*100,np.ones(3)*-100
    total=0
    print('Reimported object / parent / triangles / world pivot / world bounds in Blender')
    for n,parent in expected.items():
        ob=objects[n]
        assert (ob.parent.name if ob.parent else None)==parent
        loc=tuple(round(f,6) for f in ob.matrix_world.translation)
        if ob.type=='EMPTY':
            print(n,parent,0,loc)
            assert loc==(0,0,0)
            continue
        me=ob.data
        assert len(me.uv_layers)==1
        me.calc_loop_triangles()
        tris=len(me.loop_triangles)
        total+=tris
        pts=np.array([(ob.matrix_world@v.co)[:] for v in me.vertices])
        a,b=pts.min(axis=0),pts.max(axis=0)
        print(n,parent,tris,loc,a.round(6),b.round(6))
        low=np.minimum(low,a)
        high=np.maximum(high,b)
        assert a[2]>=-1e-6
        if n in ('Rubble','Scaffold','Base'):
            assert np.allclose(a,[-1,-1,0]) and np.allclose(b[:2],[1,1])
        if n=='Rubble': assert b[2]<=.35
        if n=='Scaffold': assert .82<=b[2]<=1.
        if n=='Base':
            area=sum(f.area*f.normal.z for f in me.polygons if me.materials[f.material_index].name=='TeamColor' and f.normal.z>.98)
            print('TeamColor upward area',round(area,5),'tiles squared,',round(25*area,2),'percent of footprint')
            assert .31<=area<=.48
        if parent=='Fans':
            for v in me.vertices:
                assert v.co.x**2+v.co.y**2 < .19**2
    materials=sorted(m.name for m in bpy.data.materials if m.users>0)
    print('Materials',materials)
    assert materials==['Dark','Metal','Olive','Paint','TeamColor']
    print('Total triangles',total,'bounds',low,high,'size',high-low)
    assert 6000<=total<=12000 and high[2]<=2.0
    print('Packed images')
    sizes=[]
    for im in bpy.data.images:
        if im.type=='IMAGE' and im.users:
            print(im.name,im.size[:],im.colorspace_settings.name)
            sizes.append(im.size[:])
    assert sorted(sizes)==[(1024,1024),(2048,2048),(2048,2048)],sizes
    blob=GLB.read_bytes()
    length=struct.unpack_from('<I',blob,12)[0]
    data=json.loads(blob[20:20+length])
    print('GLB size',len(blob),'bytes')
    assert len(blob)<5000000 and not data.get('animations') and not data.get('cameras')
    assert len(data['images'])==3 and all('bufferView' in im for im in data['images'])
    for mesh in data['meshes']:
        for pr in mesh['primitives']:
            assert {'NORMAL','TANGENT','TEXCOORD_0'}<=set(pr['attributes'])
    for mat in data['materials']:
        pbr=mat['pbrMetallicRoughness']
        assert 'normalTexture' in mat and 'baseColorTexture' in pbr and 'metallicRoughnessTexture' in pbr
        if mat['name']=='TeamColor':
            print('TeamColor linear factor',pbr.get('baseColorFactor'))
            assert np.allclose(pbr['baseColorFactor'][:3],((154/255+.055)/1.055)**2.4)
    print('Verification passed',flush=True)
    return objects

if '--verify' in sys.argv:
    import_and_check()
    sys.exit(0)

rnd = random.Random(330)
V = Vector
Z, X, Y = V((0,0,1)), V((1,0,0)), V((0,1,0))
TAU = 2*pi
# Different batches of powder coat share a single material and texture.
colors = {
 'sand': ('Paint','b6a381'), 'trim': ('Paint','c6b697'), 'khaki': ('Paint','968362'),
 'rib': ('Paint','a08c6d'), 'roof': ('Paint','c0af91'), 'shade': ('Paint','75644e'),
 'china': ('Paint','cdc5af'), 'tank': ('Paint','c3baa2'), 'sack': ('Paint','a09577'),
 'cement': ('Paint','a99e88'), 'rock': ('Paint','877961'), 'stone': ('Paint','716552'),
 'grit': ('Paint','897b63'), 'ply': ('Paint','a49376'), 'cab': ('Paint','843f38'),
 'army': ('Olive','636447'), 'sage': ('Olive','7f7f60'), 'canvas': ('Olive','56583e'),
 'coal': ('Dark','32332f'), 'hole': ('Dark','1a1b19'), 'lead': ('Dark','3f403a'),
 'rubber': ('Dark','222322'), 'grill': ('Dark','474741'),
 'iron': ('Metal','595952'), 'bar': ('Metal','77776b'), 'zinc': ('Metal','a09d90'),
 'wire': ('Metal','736f62'), 'team': ('TeamColor','f9f9f9'),
}
def linear(code):
    def lin(x):
        s = x/255.
        return s/12.92 if s<=.04045 else ((s+.055)/1.055)**2.4
    return tuple(lin(i) for i in bytes.fromhex(code))+(1.,)
names = list(dict.fromkeys(m for m,c in colors.values()))
mats = {}
for name in names:
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    mats[name]=mat
def empty(name,parent=None):
    o=bpy.data.objects.new(name,None)
    scene.collection.objects.link(o)
    o.parent=parent
    o.empty_display_size=.07
    return o
root=empty('FuelCellArray')
fans=empty('Fans',root)
islands=[]
class Tile:
    # The painter and packer use physical dimensions in local face space.
    def __init__(self,w,h,k,style='',z=.5,dz=0,nz=0,wrap=False):
        self.w,self.h,self.k,self.style = max(w,.0001),max(h,.0001),k,style
        self.z,self.dz,self.nz,self.wrap = z,dz,nz,wrap
        islands.append(self)

class Part:
    def __init__(self,name,parent=root,origin=(0,0,0)):
        self.name,self.parent,self.origin=name,parent,V(origin)
        self.faces=[]; self.tris=0
    def face(self,ps,k,style='',tile=None,uv=None,smooth=False,flip=False):
        ps=list(map(V,ps))
        if flip: ps.reverse()
        if tile is None:
            u=(ps[1]-ps[0]).normalized()
            n=u.cross(ps[-1]-ps[0]).normalized()
            v=n.cross(u)
            if abs(n.z)<.18:
                u=Z.cross(n).normalized()
                v=n.cross(u)
            elif abs(n.z)>.9999:
                u=X; v=Y
            a=[u.dot(p) for p in ps]; b=[v.dot(p) for p in ps]
            w=max(1e-6,max(a)-min(a)); h=max(1e-6,max(b)-min(b))
            uv=[((i-min(a))/w,(j-min(b))/h) for i,j in zip(a,b)]
            z=ps[0].z+(h*.5+min(b)-b[0])*v.z
            tile=Tile(w,h,k,style,z,h*v.z,n.z)
        self.faces.append((ps,k,tile,uv,smooth))
        self.tris += len(ps)-2
    def finish(self):
        me=bpy.data.meshes.new(self.name)
        verts=[]; ids={}; faces=[]
        for ps,k,tile,uv,smooth in self.faces:
            idx=[]
            for p in ps:
                co=tuple(p-self.origin)
                if co not in ids:
                    ids[co]=len(verts)
                    verts.append(co)
                idx.append(ids[co])
            faces.append(idx)
        me.from_pydata(verts,[],faces)
        used=[m for m in names if any(colors[f[1]][0]==m for f in self.faces)]
        for m in used: me.materials.append(mats[m])
        layer=me.uv_layers.new(name='UVMap')
        for poly,(ps,k,t,uv,sm) in zip(me.polygons,self.faces):
            poly.material_index=used.index(colors[k][0])
            poly.use_smooth=sm
            for idx,(u,v) in zip(poly.loop_indices,uv):
                if t.rot: u,v=v,1-u
                layer.data[idx].uv=((t.x+u*t.px)/2048,(t.y+v*t.py)/2048)
        me.update()
        o=bpy.data.objects.new(self.name,me)
        scene.collection.objects.link(o)
        o.parent=self.parent
        o.location=self.origin
        self.obj=o
        print(self.name,self.tris,'triangles',flush=True)
        return o
base=Part('Base')
mast=Part('Masts')
scaf=Part('Scaffold')
wreck=Part('Rubble')
rotors=[]
A=base

def box(c,size,k='sand',s='',r=None,omit='',axes=None):
    # Faces named left, right, front, back, bottom, top.
    p=V(c)
    if axes is None:
        mat=Euler(r).to_matrix() if r else None
        axes=(mat@X,mat@Y,mat@Z) if r else (X,Y,Z)
    x,y,z=(d*.5*v for v,d in zip(axes,size))
    a,b,d,e=p-x-y-z,p+x-y-z,p+x+y-z,p-x+y-z
    f,g,h,i=a+2*z,b+2*z,d+2*z,e+2*z
    for label,vs in zip('lrfbut',[(e,a,f,i),(b,d,h,g),(a,b,g,f),(d,e,i,h),(e,d,b,a),(f,g,h,i)]):
        if label not in omit:
            A.face(vs,k,s.get(label,'') if isinstance(s,dict) else s)

def chamfer(c,size,cut,k='sand',s='',bottom=False):
    x,y,z=c
    w,d,h=(a*.5 for a in size)
    ring=[(x+i,y+j) for i,j in [(-w+cut,-d),(w-cut,-d),(w,-d+cut),(w,d-cut),(w-cut,d),(-w+cut,d),(-w,d-cut),(-w,-d+cut)]]
    lo=[(i,j,z-h) for i,j in ring]; hi=[(i,j,z+h) for i,j in ring]
    A.face(hi,k,s)
    if bottom: A.face(lo[::-1],k)
    for j in range(8): A.face((lo[j-1],lo[j],hi[j],hi[j-1]),k)

def frame(axis):
    w=V(axis).normalized()
    u=w.cross(Z).normalized() if abs(w.z)<.999 else X.copy()
    v=w.cross(u).normalized()
    return u,v,w
def beam(a,b,width,k='iron',d=None,s='',openends=False):
    a,b=V(a),V(b)
    box((a+b)/2,(width,d or width,(b-a).length),k,s,axes=frame(b-a),omit='tu' if openends else '')

def turn(c,profile,n,k,axis=Z,caps='',phase=0):
    """Lathe a series of (axial coordinate, radius) stations, with a strip UV per course."""
    u,v,w=frame(axis)
    c=V(c)
    basis=[u*cos(phase+i*TAU/n)+v*sin(phase+i*TAU/n) for i in range(n)]
    rings=[[c+a*w+b*r for b in basis] for a,r in profile]
    ks=[k]*(len(profile)-1) if isinstance(k,str) else k
    if 'a' in caps: A.face(rings[0][::-1],ks[0].split('/')[0])
    if 'b' in caps: A.face(rings[-1],ks[-1].split('/')[0])
    for j,shade in enumerate(ks):
        paint,_,style=shade.partition('/')
        a,r=profile[j]; b,t=profile[j+1]
        L=math.hypot(b-a,t-r)
        nz=(r-t)/L*w.z
        tile=Tile(pi*(r+t),L,paint,style,c.z+w.z*(a+b)*.5,w.z*(b-a),nz,True)
        for i in range(n):
            ii=(i+1)%n
            vs=[rings[j][i],rings[j][ii],rings[j+1][ii],rings[j+1][i]]
            A.face(vs,paint,tile=tile,uv=[(i/n,0),((i+1)/n,0),((i+1)/n,1),(i/n,1)],smooth=n>=10 and abs(nz)<.85 and abs(b-a)>0.0001)
def rod(a,b,r,k='iron',n=8,caps=''):
    a,b=V(a),V(b)
    turn(a,[(0,r),((b-a).length,r)],n,k,b-a,caps)
def disk(x,y,z,r,h,k,n=12):
    turn((x,y,z),[(0,r),(h,r)],n,k,caps='b')
def loop(c,r,w,k,n=20,axis=Z):
    turn(c,[(0,r),(0,r-w)],n,k,axis)
def pipe(path,r,k='iron',n=7):
    # Mitred pipe with clipped corners, no caps between elbows
    path=list(map(V,path))
    dirs=[(b-a).normalized() for a,b in zip(path,path[1:])]
    cross=dirs[0].cross(dirs[-1])
    if cross.length < .01: cross=dirs[0].cross(dirs[1])
    u=cross.normalized() if cross.length>.01 else frame(dirs[0])[0]
    rings=[]
    for i,p in enumerate(path):
        a=dirs[max(0,i-1)]; b=dirs[min(i,len(dirs)-1)]
        w=(a+b).normalized()
        v=w.cross(u).normalized()/max(.5,w.dot(a))
        rings.append([p+r*(u*cos(j*TAU/n)+v*sin(j*TAU/n)) for j in range(n)])
    for a,b in zip(rings,rings[1:]):
        for j in range(n): A.face((a[j-1],a[j],b[j],b[j-1]),k,smooth=n>=8)
def stone(x,y,z,rad,k='stone',flat=.58):
    angle=rnd.random()*TAU
    pts=[(x+cos(angle+i*TAU/4)*rad*rnd.uniform(.7,1.3),y+sin(angle+i*TAU/4)*rad*rnd.uniform(.65,1.25),z) for i in range(4)]
    peak=(x+rad*.28,y-rad*.25,z+flat*rad)
    for j in range(4): A.face((pts[j-1],pts[j],peak),k)

def fan(x,y,z):
    global A
    # Intake throat, raised lip and a fixed wire guard above the blade tips.
    n=24
    turn((x,y,z),[(0,.222),(.042,.222),(.052,.211),(.052,.192),(.013,.192)],n,
         ['khaki','trim','sand/rim','lead'])
    disk(x,y,z+.003,.196,.010,'hole',n)
    for r in [.082,.136,.176]:
        loop((x,y,z+.061),r,.004,'iron',24)
    for i in range(4):
        d=V((cos(i*pi/4),sin(i*pi/4),0))
        p=V((x,y,z+.064))
        beam(p-d*.203,p+d*.203,.006,'lead',.005,openends=True)
    disk(x,y,z+.064,.025,.006,'iron',8)
    obj=Part('Fan%d'%(len(rotors)+1),fans,(x,y,z+.028))
    rotors.append(obj); A=obj
    phase=rnd.random()
    for i in range(8):
        a=TAU*i/8+phase
        def blade(r,t,h): return (x+r*cos(a+t),y+r*sin(a+t),z+h)
        # Swept impeller, pitched around the radial axis
        p=[blade(.031,0,.023),blade(.102,-.03,.018),blade(.179,.16,.023),
           blade(.18,.49,.045),blade(.10,.53,.04),blade(.032,.47,.037)]
        A.face([p[0],p[1],p[4],p[5]],'bar')
        A.face([p[1],p[2],p[3],p[4]],'wire')
    turn((x,y,z),[(.015,.046),(.045,.046),(.052,.035)],12,['lead','iron'],caps='b')
    A=base

def module(x,index):
    # Two box frames with folded side sheets, cast corners and a separate roof cap.
    y=.289
    box((x,y,.064),(.542,1.279,.095),'shade',omit='ut')
    box((x,y,.438),(.547,1.266,.688),'sand',{'f':'front','b':'service'},omit='tulr')
    for sign in [-1,1]:
        # Trapezoidal corrugation profile
        edges=[]
        length=1.22
        for i in range(14):
            for frac,xoff in [(0,.276),(.17,.276),(.27,.263),(.68,.263),(.78,.276)]:
                edges.append((x+sign*xoff,y+length*((i+frac)/14-.5)))
        edges.append((x+sign*.276,y+.61))
        for j,((a,b),(d,e)) in enumerate(zip(edges,edges[1:])):
            A.face([(a,b,.102),(d,e,.102),(d,e,.784),(a,b,.784)],
                   'rib' if j%5==2 else 'sand','flute',flip=sign<0)
        for end in [-1,1]:
            xx=x+sign*.264; yy=y+end*.631
            box((xx,yy,.443),(.053,.052,.706),'trim','stud',omit='tu')
            for z in [.102,.785]:
                box((xx,yy,z),(.064,.066,.058),'khaki','casting',omit='u')
        for z in [.111,.765]:
            box((x+sign*.277,y,z),(.022,1.243,.047),'sand','stud',omit='fb')
    box((x,y,.802),(.574,1.298,.049),'khaki','stud',omit='u')
    chamfer((x,y,.84),(.584,1.308,.041),.024,'roof','deck')
    for yy in [.104,.638]:
        # Rear intake is inset slightly to clear safety rail
        cy=yy+.014 if yy>.5 else yy+.001
        fan(x,cy,.86)
    # Field-replaceable team colour covers and narrow top service strip
    chamfer((x,-.228,.867),(.537,.232,.017),.015,'shade')
    chamfer((x,-.228,.879),(.519,.222,.017),.013,'team','lid')
    for dx in [-.192,.192]:
        box((x+dx,-.134,.889),(.044,.018,.012),'iron',omit='u')
    box((x,.375,.867),(.534,.093,.014),'team','stud',omit='u')
    for dx in [-.045,.045]:
        beam((x+dx,-.26,.886),(x+dx,-.26,.909),.012,'iron',openends=True)
    beam((x-.05,-.26,.909),(x+.05,-.26,.909),.012,'bar')
    # Louvre bank over the switchgear doors
    face=-.35
    box((x,face,.466),(.452,.026,.584),'shade',omit='b')
    box((x,-.373,.64),(.428,.033,.208),'coal','slat',omit='b')
    for j in range(6):
        box((x,-.397,.56+.032*j),(.413,.036,.012),'iron',r=(.36,0,0),omit='lr')
    for dx in [-.214,0,.214]:
        box((x+dx,-.405,.643),(.012,.014,.222),'khaki',omit='b')
    box((x,-.386,.76),(.465,.079,.02),'trim',omit='b')
    for dx in [-.108,.108]:
        box((x+dx,-.372,.353),(.207,.03,.347),'sand',{'f':'hatch'},omit='b')
        box((x+dx*.35,-.394,.36),(.014,.023,.06),'iron',omit='b')
        for z in [.245,.469]:
            box((x+dx*1.88,-.39,z),(.022,.017,.045),'khaki',omit='b')
    # Rear removable panels, far side radiator and grille.
    box((x,.93,.418),(.425,.03,.48),'khaki',{'b':'service'},omit='f')
    box((x,.951,.545),(.35,.024,.164),'grill','slat',omit='f')
    dx=(-1 if index==0 else 1)
    xx=x+dx*.284
    for yy in [.002,.586]:
        box((xx,yy,.464),(.03,.407,.425),'khaki','service')
        box((xx+dx*.017,yy,.524),(.018,.366,.237),'grill','slat')
        for off in [-.095,.095]:
            box((xx+dx*.023,yy+off,.523),(.009,.013,.24),'sand',omit='tu')
    # Guardrail along the outboard edge and rear walkway
    xx=x+dx*.269
    for yy in [-.304,.284,.866]:
        beam((xx,yy,.854),(xx,yy,.966),.012,'iron',openends=True)
    for z in [.914,.966]:
        beam((xx,-.307,z),(xx,.872,z),.011,'bar')
    beam((x-dx*.18,.881,.853),(x-dx*.18,.881,.964),.012,'iron',openends=True)
    beam((xx,.878,.964),(x-dx*.18,.878,.964),.011,'bar')

def ladder():
    x=-.38
    for dx in [-.06,.06]:
        beam((x+dx,-.442,.113),(x+dx,-.442,.95),.016,'bar')
        for z in [.171,.708,.947]:
            beam((x+dx,-.442,z),(x+dx,-.35,z),.013,'iron',openends=True)
        beam((x+dx,-.35,.947),(x+dx,-.35,.848),.014,'bar',openends=True)
    for i in range(9):
        beam((x-.06,-.442,.159+i*.083),(x+.06,-.442,.159+i*.083),.012,'zinc',openends=True)

def aerial():
    global A
    A=mast
    x,y=-.922,.857
    box((x,y,.912),(.089,.109,.118),'army','stud')
    turn((x,y,.965),[(0,.033),(.044,.033),(.055,.019),(.31,.013),(.315,.009),
        (.657,.007),(.668,.0048),(.964,.0027)],8,['iron','bar','iron','lead','bar','coal','lead'],caps='b')
    for z,r in [(1.06,.024),(1.273,.019),(1.603,.014)]:
        disk(x,y,z,r,.022,'coal',8)
    for bx,by in [(-.957,.008),(-.424,.899),(-.902,.615)]:
        beam((x,y,1.269),(bx,by,.875),.0036,'iron',openends=True)
    box((x+.032,y,1.133),(.038,.062,.14),'trim','stud')
    for a,z in [(.058,1.46),(.04,1.53)]:
        beam((x-a,y,z),(x+a,y,z),.006,'iron')
    A=base

def storage():
    # Two independent receiver racks, raised above the compressors.
    box((.617,.318,.066),(.717,1.205,.09),'cement','slab',omit='u')
    for i,(x,z) in enumerate([(.436,.724),(.808,.638)]):
        y=.328
        box((x,.35,.245),(.312,1.045,.273),'army',{'r':'service','b':'hatch','f':'service','t':'lid'},omit='u')
        box((x,.352,.396),(.333,1.086,.039),'khaki','stud',omit='u')
        if i:
            for yy in [.05,.64]:
                box((.97,yy,.254),(.021,.35,.163),'lead','slat',omit='l')
        for yy in [.016,.636]:
            # Pairs of steel webs carry a shaped saddle and tension strap
            for side in [-1,1]:
                xx=x+side*.131
                box((xx,yy,(z+.018)/2),(.041,.095,z-.196),'khaki','stud',omit='ut')
            box((x,yy,z-.178),(.348,.121,.072),'sand','stud',omit='u')
            for side in [-1,1]:
                beam((x+.094*side,yy,z-.16),(x+.163*side,yy,z-.067),.112,'sand',.038)
            turn((x,yy,z),[(-.029,.175),(-.029,.182),(.029,.182),(.029,.175)],16,
                 ['coal','khaki/belt','coal'],Y)
            for side in [-1,1]:
                box((x+side*.164,yy,z-.06),(.036,.073,.031),'iron')
            box((x,yy,z+.184),(.086,.051,.015),'khaki','stud',omit='u')
        # Bolted receiver inspection port, aft of the rear strap.
        turn((x,.779,z+.165),[(0,.046),(.019,.046),(.019,.036),(.027,.036)],10,
             ['iron','khaki','bar'],caps='b')
        # Elliptical end domes. Rings at the girth welds are in the paint bake.
        turn((x,y,z),[(-.617,.039),(-.608,.083),(-.58,.126),(-.533,.16),(-.478,.175),
                    (.478,.175),(.533,.16),(.58,.126),(.608,.083),(.617,.039)],16,
             ['tank','tank','tank','tank','tank/vessel','tank','tank','tank','tank'],Y,'ab',pi/16)
        turn((x,-.286,z),[(0,.036),(.04,.036),(.045,.058),(.068,.058),(.068,.025),(.128,.025)],
             10,['iron','bar','bar','iron','iron'],-Y,'b')
        box((x,-.381,z),(.071,.061,.063),'army','stud')
        rod((x,-.38,z+.017),(x,-.38,z+.092),.013,'iron',6)
        disk(x,-.38,z+.041,.026,.023,'bar',8)
        turn((x,-.38,z+.094),[(-.008,.058),(.007,.058),(.007,.046),(-.008,.046)],
             10,'canvas')
        for a in [0,pi/2]:
            d=V((cos(a),sin(a),0))*.05
            p=V((x,-.38,z+.093))
            beam(p-d,p+d,.009,'lead',openends=True)
        disk(x,-.38,z+.092,.014,.015,'zinc',6)
        pipe([(x,-.381,z-.022),(x,-.381,.468),(x,-.34,.422),(x,-.14,.422)],.023,'bar',8)
        disk(x,-.381,.52,.036,.034,'iron',8)
    # Service header and capped vent, with a dogleg back to the enclosures.
    rod((.183,-.329,.338),(.829,-.329,.338),.026,'iron',8,'b')
    for x in [.436,.808]:
        rod((x,-.329,.338),(x,-.329,.429),.017,'iron',7)
        rod((x-.023,-.329,.338),(x+.023,-.329,.338),.043,'bar')
    x,y=.617,-.334
    turn((x,y,.329),[(0,.028),(.166,.028),(.18,.021),(.656,.021),(.674,.029),(.698,.029)],
          9,['lead','iron','bar','iron','lead'],caps='b')
    disk(x,y,1.041,.043,.014,'khaki',9)
    rod((x,y,1.014),(x,y,1.044),.012,'iron',7)
    for z in [.574,.86]:
        disk(x,y,z,.028,.022,'iron',8)
    beam((x,y,.581),(.808,-.366,.581),.022,'bar',openends=True)
    # Compact fire station, inset viewing slot and external clasp
    box((.887,-.207,.246),(.154,.076,.25),'cab','hatch',omit='b')
    box((.887,-.25,.265),(.074,.014,.135),'coal',omit='b')
    box((.887,-.258,.258),(.042,.009,.101),'cab',omit='b')
    box((.951,-.256,.25),(.01,.019,.057),'zinc',omit='b')

def mesh_screen(a,b,z,h,count):
    # Open, double-sided expanded metal. Clip the wires at the perimeter rails.
    a,b=V(a),V(b)
    u=(b-a).normalized()
    length=(b-a).length
    for elevation in [z,z+h]: beam(a+Z*elevation,b+Z*elevation,.014,'iron',openends=True)
    for slope in [-1,1]:
        step=length/count
        for i in range(-ceil(h/step),count):
            l=max(0,i*step); r=min(length,i*step+h)
            if r-l<.004: continue
            def point(t):
                f=t-i*step
                return a+t*u+Z*(z+(f if slope>0 else h-f))
            p,q=point(l),point(r); w=.00265*u
            A.face((p-w,p+w,q+w,q-w),'wire')
def switchyard():
    x,y=.007,-.67
    box((x,-.691,.086),(.859,.411,.122),'cement','slab',omit='u')
    for i in range(2):
        box((x,-.97+.052*i,.039+.023*i),(.318,.054,.068+i*.046),'cement','slab',omit='u')
    for sign in [-1,1]:
        box((x+sign*.136,y,.17),(.05,.276,.06),'lead',omit='u')
    box((x,y,.318),(.36,.209,.274),'army','service',omit='tu')
    for z in [.197,.455]:
        box((x,y,z),(.421,.257,.031),'sage','stud')
    # Fluted oil coolers on either end and the control cabinet
    for sign in [-1,1]:
        for j in range(6):
            box((x+sign*(.198+.022*j),y,.321),(.011,.219,.217),'sage' if j%2 else 'army')
        for z in [.242,.402]:
            box((x+sign*.242,y,z),(.171,.085,.029),'canvas',omit='lr')
    box((x,-.79,.313),(.222,.062,.204),'sage','hatch',omit='b')
    box((x+.074,-.828,.33),(.012,.018,.039),'iron',omit='b')
    box((x,-.8,.429),(.266,.081,.019),'khaki',omit='b')
    for j in [-1,0,1]:
        xx=x+j*.136
        # Three ceramic feed-throughs with dark skirts and metal terminals
        disk(xx,y,.464,.045,.025,'iron',8)
        prof=[(0,.019)]
        for i in range(4): prof.extend([(.011+.031*i,.039),(.025+.031*i,.018)])
        turn((xx,y,.484),prof,8,'coal')
        disk(xx,y,.605,.014,.027,'zinc',7)
    # Cable ladders connect both generator cabinets to the distribution skid
    for xx in [-.67,-.505,-.355]:
        box((xx,-.616,.148),(.037,.039,.216),'iron',omit='ut')
        box((xx,-.616,.249),(.049,.144,.024),'bar',omit='t')
    for sign in [-1,1]:
        box((-.465,-.616+sign*.065,.282),(.543,.014,.054),'khaki',omit='lr')
        box((-.67+sign*.059,-.493,.282),(.014,.254,.054),'khaki',omit='fb')
        box((-.071+sign*.056,-.471,.292),(.014,.183,.052),'khaki',omit='fb')
    for off in [-.034,0,.034]:
        pipe([(-.67+off,-.374,.286),(-.67+off,-.55+off,.286),(-.605+off,-.616+off,.286),(-.264,-.616+off,.286)],.016,'rubber',6)
        rod((-.071+off,-.374,.29),(-.071+off,-.58,.29),.015,'coal',6)
    for xx in [-.524,-.413]:
        box((xx,-.616,.305),(.024,.139,.014),'bar',omit='u')
    posts=[-.46,-.158,.172,.474]
    for xx in posts:
        box((xx,-.889,.23),(.026,.026,.33),'iron',omit='u')
    for i in range(3):
        mesh_screen((posts[i],-.889,0),(posts[i+1],-.889,0),.154,.211,6)
    box((.148,-.906,.29),(.048,.02,.028),'bar',omit='b')
    for xx in [posts[0],posts[-1]]:
        box((xx,-.707,.151),(.023,.023,.219),'iron',omit='u')
        mesh_screen((xx,-.889,0),(xx,-.707,0),.064,.175,3)
def ground():
    chamfer((0,0,.023),(2,2,.046),.05,'grit','gravel',True)
    for sign in [-1,1]:
        box((0,sign*.987,.035),(1.91,.019,.038),'rock','stud',omit='u')
        box((sign*.987,0,.035),(.019,1.91,.038),'rock','stud',omit='u')
    # Individually packed gabions around the two outer entry corners
    for sign in [-1,1]:
        for cx,cy in [(.875,-.872),(.642,-.872),(.875,-.635)]:
            x=cx*sign; y=cy
            h=rnd.uniform(.213,.244)
            chamfer((x,y,.042+.5*h),(.228,.229,h),.013,'sack')
            for t in islands[-8:]:
                if t.w>.08: t.style='cage'
            box((x,y,.043+h),(.209,.209,.011),'rock',{'t':'fill'},omit='u')
            for j in [-1,1]:
                for m in [-1,1]:
                    beam((x+j*.107,y+m*.107,.044),(x+j*.107,y+m*.107,h+.058),.007,'wire',openends=True)
            for nn in range(7):
                stone(x+rnd.uniform(-.076,.076),y+rnd.uniform(-.076,.076),h+.047,rnd.uniform(.018,.036),rnd.choice(['stone','rock','grit','shade']))
    for j in range(28):
        stone(rnd.choice([-1,1])*rnd.uniform(.496,.776),rnd.uniform(-.705,-.439),.045,rnd.uniform(.009,.021),rnd.choice(['stone','rock','grit']))

def construction():
    global A
    A=scaf
    chamfer((0,0,.018),(2,2,.036),.069,'grit','gravel',True)
    for xx in [-.68,-.07,.62]:
        box((xx,.24,.075),(.537 if xx<0 else .656,1.202,.095),'cement',{'t':'slab'},omit='u')
    xs=[-.946,-.375,.237,.923]
    ys=[-.486,.217,.926]
    for xx in xs:
        for yy in ys:
            box((xx,yy,.061),(.084,.086,.068),'shade',omit='u')
            rod((xx,yy,.073),(xx,yy,.939),.017,'iron',6,'b')
            for z in [.429,.809]:
                box((xx,yy,z),(.048,.049,.042),'bar',omit='lr')
    for z in [.157,.426,.806]:
        for xx in xs:
            beam((xx,ys[0],z),(xx,ys[-1],z),.022,'bar',openends=True)
        for yy in ys:
            beam((xs[0],yy,z),(xs[-1],yy,z),.024,'bar',openends=True)
    for xx in [xs[0],xs[-1]]:
        for a,b in zip(ys,ys[1:]):
            for u,v in [(a,b),(b,a)]:
                beam((xx,u,.155),(xx,v,.807),.017,'iron',openends=True)
    for yy in [ys[0],ys[-1]]:
        for j in [0,2]:
            for u,v in [(xs[j],xs[j+1]),(xs[j+1],xs[j])]:
                beam((u,yy,.152),(v,yy,.807),.015,'iron',openends=True)
    for j in range(3):
        box((-.653+j*.094,.215,.831),(.089,1.54,.031),'ply','board')
        box((.241,-.423+j*.096,.453),(1.238,.091,.032),'ply','board')
        box((.774+j*.078,.26,.827),(.073,1.418,.024),'ply','board')
    # Incomplete sheet runs expose the skids and studs.
    for x,y,w,h in [(-.892,.201,1.12,.619),(-.422,.468,.654,.599),(.191,.421,.683,.353),(.872,.413,.701,.351)]:
        box((x,y,.129+h/2),(.033,w,h),'sand',{'r':'corr','l':'corr'},omit='u')
        box((x,y,.13+h),(.043,w+.012,.029),'trim','stud',omit='u')
    box((-.657,-.381,.393),(.459,.036,.511),'khaki','hatch',omit='u')
    box((-.35,.79,.421),(1.09,.034,.582),'sand','corr',omit='u')
    for cx in [-.876,-.713]:
        beam((cx,-.753,.039),(cx,-.414,.887),.021,'zinc')
    for i in range(9):
        y=-.724+.035*i; z=.111+.087*i
        beam((-.872,y,z),(-.715,y,z),.016,'bar',openends=True)
    for i in range(3):
        box((.343,-.75,.066+i*.041),(.875,.303,.034),'sand' if i!=1 else 'khaki','corr',r=(0,0,-.052*i))
    for x in [.019,.645]:
        box((x,-.774,.175),(.036,.37,.02),'iron',omit='u')
    for x,y in [(-.426,-.749),(-.449,-.555)]:
        box((x,y,.135),(.236,.173,.179),'army','lid',omit='u')
        box((x,y,.226),(.248,.188,.024),'sage','stud',omit='u')
    A=base

def broken_panel(x,y,z,w,d,theta,heights):
    # Buckled plate, edges of the tear left irregular
    u=V((cos(theta),sin(theta),0)); v=Z.cross(u)
    pairs=[]
    for i,h in enumerate(heights):
        c=V((x,y,z+h))+u*(w*(i/(len(heights)-1)-.5))
        a=c-v*d*rnd.uniform(.37,.57)
        b=c+v*d*rnd.uniform(.43,.58)+Z*.032
        pairs.append((a,b))
    for (a,b),(c,d) in zip(pairs,pairs[1:]):
        # Torn sheet along one folded edge
        if (a.x>.33 and b.y>.27) or (-.63<a.x<-.44 and a.y<.17):
            tip=(a+b+c+d)/4-Z*.05
            A.face((a,c,tip),'shade','corr')
            A.face((b,tip,d),'khaki','corr')
            A.face((a,tip,b),'rib','corr')
        else: A.face((a,c,d,b),'rib','corr')
        beam(a,c,.019,'khaki',openends=True)
        beam(b,d,.019,'shade',openends=True)
    for a,b in pairs:
        beam(a,b,.021,'sand',openends=True)
def destruction():
    global A
    A=wreck
    chamfer((0,0,.012),(2,2,.024),.076,'stone','gravel',True)
    # Spill, rim of crumbled fill and buckled enclosures
    rings=[]
    for r,z in [(.903,.024),(.611,.101),(.337,.164)]:
        rings.append([V((r*cos(i*TAU/18)*rnd.uniform(.81,1.04),r*sin(i*TAU/18)*rnd.uniform(.78,1.04),z*rnd.uniform(.71,1.09))) for i in range(18)])
    for f,g in zip(rings,rings[1:]):
        for j in range(18):
            A.face((f[j-1],f[j],g[j],g[j-1]),rnd.choice(['rock','stone','shade']),'fill')
    A.face(rings[-1],'rock','fill')
    for i in range(88):
        a=rnd.random()*TAU; r=rnd.uniform(.28,.917)
        x,y=r*cos(a),r*sin(a)
        z=max(.024,.153-.152*r)
        stone(x,y,z,rnd.uniform(.056,min(.151,(.99-max(abs(x),abs(y)))/1.3)),rnd.choice(['rock','stone','grit','shade','khaki']),rnd.uniform(.53,1.02))
    broken_panel(-.473,.19,.135,1.06,.419,1.31,[.015,.097,.049,.153,.091,.114,.026])
    broken_panel(.272,.436,.115,.915,.406,-.324,[.034,.122,.081,.143,.012])
    broken_panel(.33,-.228,.139,.793,.401,.226,[.022,.089,.059,.143,.077,.064])
    for i in range(16):
        a=rnd.random()*TAU; r=rnd.uniform(.19,.771)
        x,y=r*cos(a),r*sin(a)
        box((x,y,.244-.183*r),(rnd.uniform(.09,.35),rnd.uniform(.046,.171),rnd.uniform(.019,.071)),rnd.choice(['army','shade','iron','sand','rock','khaki']),'stud',r=(rnd.uniform(-.6,.49),rnd.uniform(-.42,.41),a+1.12))
    # Bent straps, folded shutters and a spread of small sharp fragments
    for a,b in [((.48,-.405,.082),(.867,.116,.072)),
                ((-.83,.363,.088),(-.096,.861,.162)),((-.09,.861,.162),(.198,.882,.053)),
                ((.825,.216,.048),(.65,.485,.176))]:
        beam(a,b,.044,'iron',.024)
    for i in range(36):
        a=rnd.random()*TAU; r=rnd.uniform(.44,.884)
        x,y=r*cos(a),r*sin(a)
        stone(x,y,.024,rnd.uniform(.039,.089),rnd.choice(['rock','stone','grit','khaki','shade']),rnd.uniform(.52,1.45))
    for x,y,z,theta in [(.181,-.31,.214,-.53),(-.444,.579,.203,1.273),(.441,.45,.216,.537),(-.268,-.33,.108,1.65),(.027,.327,.199,-.364)]:
        box((x,y,z),(.397,.059,.023),'iron' if x>0 else 'khaki','stud',r=(.18,.411,theta))
    # A wrecked fan bezel and a half buried switchboard.
    turn((-.138,-.105,.228),[(0,.217),(.046,.212),(.046,.173),(.002,.173)],14,
         ['shade','sand','coal'],(.12,-.16,1))
    disk(-.133,-.106,.221,.178,.009,'coal',14)
    for i in range(3):
        beam((-.324,-.21+i*.071,.247),(.028,-.21+i*.071,.215),.012,'iron',openends=True)
    box((.353,-.594,.13),(.303,.186,.156),'army','hatch',r=(.24,-.12,-.17))
    for j in range(5):
        box((.435+.028*j,-.626,.192),(.013,.153,.107),'sage',r=(.22,.1,-.17))
    p=V((-.86,-.495,.119)); q=V((.203,-.763,.068))
    rod(p,q,.022,'iron',7,'ab')
    rod(q,(.821,-.848,.034),.009,'bar',6,'b')
    for t in [.12,.44,.76]:
        rod(p.lerp(q,t),p.lerp(q,t+.028),.033,'lead',7)
    beam((-.598,-.68,.055),(-.529,-.44,.161),.013,'bar')
    A=base

module(-.688,0)
module(-.072,1)
ladder()
aerial()
storage()
switchyard()
ground()
construction()
destruction()
parts=[base,mast,*rotors,scaf,wreck]
for p in parts:
    points=np.array([v[:] for vs,*_ in p.faces for v in vs])
    print(p.name,p.tris,points.min(axis=0),points.max(axis=0))
print('TOTAL',sum(p.tris for p in parts),'tiles',len(islands),flush=True)
# Pack each part into the same 2048 UV set. Favor the visible painted surfaces.
def pack(density):
    pad=3
    for t in islands:
        t.rot=t.h>t.w
        scale=density
        if t.k in ['rock','grit','stone','cement'] and max(t.w,t.h)>1.55: scale*=.66
        elif t.style in ('hatch','cage','lid','slat','front','service','deck','fill','corr'): scale*=1.32
        elif t.style in ('vessel','belt'): scale*=1.2
        elif t.wrap and t.k in ['tank','bar']: scale*=1.22
        elif min(t.w,t.h)<.021: scale*=.79
        t.px=max(2,round(max(t.w,t.h)*scale))
        t.py=max(2,round(min(t.w,t.h)*scale))
    shelves=[]
    y=0
    for t in sorted(islands,key=lambda e:(-e.py,-e.px)):
        w,h=t.px+pad*2,t.py+pad*2
        if w>2048: return False
        row=next((row for row in shelves if row[0]+w<=2048),None)
        if row is None:
            if y+h>2048: return False
            row=[0,y]
            shelves.append(row)
            y+=h
        t.x,t.y=row[0]+pad,row[1]+pad
        row[0]+=w
    return True
res=320
while not pack(res):
    res-=3
print('Texture density:',res,flush=True)
for p in parts:
    ob=p.finish()
    # Explicitly triangulate n-gons for MikkTSpace tangent export.
    ob.modifiers.new('Triangulate','TRIANGULATE').min_vertices=5

def photo_setup():
    # Render-only sand, sunlight and orthographic observer
    world=bpy.data.worlds.new('Desert sky')
    scene.world=world
    world.use_nodes=True
    sky=world.node_tree.nodes['Background']
    sky.inputs[0].default_value=(.71,.795,.94,1)
    sky.inputs[1].default_value=.64
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.002))
    sand=bpy.context.object
    sand.name='Preview sand'
    floor=bpy.data.materials.new('Dry wash')
    floor.use_nodes=True
    nodes=floor.node_tree.nodes
    link=floor.node_tree.links.new
    bs=nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.96
    sand.data.materials.append(floor)
    uv=nodes.new('ShaderNodeTexCoord')
    def noise(scale,detail):
        n=nodes.new('ShaderNodeTexNoise')
        link(uv.outputs['Object'],n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.71
        return n.outputs[0]
    def mix(a,b,f,mode='MIX'):
        n=nodes.new('ShaderNodeMixRGB')
        n.blend_type=mode
        for i,v in enumerate([f,a,b]):
            if isinstance(v,bpy.types.NodeSocket): link(v,n.inputs[i])
            else: n.inputs[i].default_value=v
        return n.outputs[0]
    grit=noise(152,3)
    basecolor=mix(linear('66513c'),linear('c0a57c'),noise(2.9,7))
    gravel=nodes.new('ShaderNodeValToRGB')
    link(mix(grit,noise(36,4),.37),gravel.inputs[0])
    lo,hi=gravel.color_ramp.elements
    lo.position=.312
    lo.color=(.18,.15,.12,1)
    hi.position=.69
    hi.color=(1.35,1.32,1.1,1)
    link(mix(basecolor,gravel.outputs[0],.82,'MULTIPLY'),bs.inputs['Base Color'])
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.57
    bump.inputs['Distance'].default_value=.008
    link(mix(grit,noise(37,3),.31),bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    bpy.ops.object.light_add(type='SUN',location=(-3.8,-4.5,7.5))
    sun=bpy.context.object
    sun.rotation_euler=(-sun.location).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=3.65
    sun.data.angle=math.radians(2.1)
    sun.data.color=(1.,.912,.795)
    bpy.ops.object.camera_add()
    cam=bpy.context.object
    scene.camera=cam
    cam.data.type='ORTHO'
    scene.render.engine='CYCLES'
    scene.cycles.samples=12
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.07
    scene.cycles.adaptive_min_samples=4
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.cycles.diffuse_bounces=2
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    return cam

def observer(cam,az=27,mid=.856,span=3.55):
    a,e=math.radians(az),math.radians(50)
    sight=V((sin(a)*cos(e),-cos(a)*cos(e),sin(e)))
    cam.location=V((0,0,mid))+sight*9
    cam.rotation_euler=(-sight).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=span
    return V((cos(a),sin(a),0))
def shoot(name,w,h):
    scene.render.resolution_x=w
    scene.render.resolution_y=h
    scene.render.filepath=str(HERE/name)
    bpy.ops.render.render(write_still=True)
def photos():
    cam=photo_setup()
    for p in parts: p.obj.hide_render=p in (scaf,wreck)
    observer(cam)
    shoot('preview.png',1280,1280)
    for p in parts: p.obj.hide_render=p not in (scaf,wreck)
    axis=observer(cam,mid=.335,span=6.08)
    scaf.obj.location=-1.49*axis
    wreck.obj.location=1.49*axis
    shoot('preview-states.png',1920,936)
    scaf.obj.location=wreck.obj.location=(0,0,0)
    for p in parts: p.obj.hide_render=p in (scaf,wreck)
def occlusion():
    # Short-range contact shading. Each state is baked in isolation.
    # Fans are absent while baking the deck, to leave it free of blade shadows.
    scene.render.engine='CYCLES'
    scene.cycles.samples=1
    scene.cycles.bake_type='EMIT'
    scene.render.bake.margin_type='EXTEND'
    scene.render.bake.margin=3
    im=bpy.data.images.new('AO bake',2048,2048,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    for mat in mats.values():
        tree=mat.node_tree
        nodes=tree.nodes
        output=nodes['Material Output']
        ao=nodes.new('ShaderNodeAmbientOcclusion')
        ao.inputs['Distance'].default_value=.19
        ao.samples=20
        emit=nodes.new('ShaderNodeEmission')
        tree.links.new(ao.outputs['AO'],emit.inputs[0])
        tree.links.new(emit.outputs[0],output.inputs[0])
        target=nodes.new('ShaderNodeTexImage')
        target.image=im
        nodes.active=target
    for group in [[base,mast],[scaf],[wreck]]:
        for p in parts:
            p.obj.hide_render=p not in group
            p.obj.select_set(p in group)
        bpy.context.view_layer.objects.active=group[0].obj
        bpy.ops.object.bake(type='EMIT',use_clear=False,margin=3)
    for p in parts: p.obj.hide_render=False
    data=np.empty(2048*2048*4,np.float32)
    im.pixels.foreach_get(data)
    ao=data[::4].reshape(2048,2048).copy()
    print('AO',ao.min(),ao.max(),ao.mean(),flush=True)
    bpy.data.images.remove(im)
    for m in mats.values(): m.node_tree.nodes.clear()
    return ao
# UV-space procedural bake. Coordinate lengths are in tiles so that seam widths,
# bolt heads and weathering scale consistently across islands of different sizes.
def texture_set(contact):
    size=2048
    rng=np.random.default_rng(851)
    def field(scale):
        # Seeded value noise with bilinear reconstruction.
        cell=ceil(size/scale)
        grid=rng.normal(0,1,(cell+1,cell+1)).astype('f')
        t=np.arange(size,dtype='f')/scale
        k=t.astype('i'); f=t-k
        a=grid[:,k]*(1-f)+grid[:,k+1]*f
        return a[k,:]*(1-f[:,None])+a[k+1,:]*f[:,None]
    coarse=field(23)
    mid=field(7)
    fine=field(2)
    grain=field(1)
    raw=.61*mid+.78*fine+.65*grain
    atlas=np.full((size,size,3),123.,np.float32)
    rough=np.full((size,size),.82,np.float32)
    height=np.zeros_like(rough)
    def clip(x): return np.clip(x,0.,1.)
    # Gently filter Monte Carlo noise on the baked short range occlusion.
    def blur(a):
        for ax in [0,1]:
            a=.5*a+.25*(np.roll(a,-1,ax)+np.roll(a,1,ax))
        return a
    contact=blur(contact)
    fan_tiles=set(t for rotor in rotors for _,_,t,_,_ in rotor.faces)
    def aggregate(h,w,scale):
        # Cellular aggregate with differently shaded stones and broken edges
        yy,xx=np.indices((h,w),dtype='f')/scale
        ix=xx.astype('i'); iy=yy.astype('i')
        points=rng.uniform(.045,.955,(iy[-1,0]+3,ix[0,-1]+3,3))
        first=np.full_like(xx,100)
        nextbest=first.copy()
        albedo=np.zeros_like(first)
        for j in range(3):
            for i in range(3):
                px,py,value=points[iy+j,ix+i].transpose(2,0,1)
                dist=(ix+i-1+px-xx)**2+(iy+j-1+py-yy)**2
                pick=dist<first
                albedo=np.where(pick,value,albedo)
                nextbest=np.minimum(nextbest,np.maximum(dist,first))
                first=np.minimum(first,dist)
        borders=clip((np.sqrt(nextbest)-np.sqrt(first))*4)
        return (albedo-.5)*.49+(borders-.59)*.4, borders*(.53+.35*albedo)-.16
    for t in islands:
        x0,y0=t.x,t.y
        reg=np.s_[y0:y0+t.py,x0:x0+t.px]
        w,h=(t.py,t.px) if t.rot else (t.px,t.py)
        sy,sx=np.indices((t.py,t.px),dtype='f')+.5
        if t.rot: sx,sy=w-sy,sx
        u=sx/w; v=sy/h
        a,b=t.w,t.h
        x=u*a; y=v*b
        ex=np.minimum(x,a-x)
        ey=np.minimum(y,b-y)
        d=ey if t.wrap else np.minimum(ex,ey)
        resx=w/a; resy=h/b
        unit=min(.018,1/min(resx,resy))
        big=coarse[reg]; m=mid[reg]; g=grain[reg]; f=fine[reg]
        value=raw[reg]
        style=t.style
        material,col=colors[t.k]
        key=t.k
        metal=material in ('Dark','Metal')
        z=t.z+t.dz*(v-.5)
        wall=abs(t.dz)>.034 and abs(t.nz)<.4
        if style=='vessel':
            # Local circumference of a horizontal receiver, beginning on its right.
            z=t.z-.175*np.sin(TAU*u+pi/16)
        weather= .047*big+.067*value+.022*g
        if t.wrap and key=='tank': weather=.029*big+.051*value+.015*g
        # Pale sun bloom on the upper faces, dark material exposed at paint chips.
        colscale=.984+weather+.033*max(0,t.nz)
        cloud=.69*value+.24*big+.34*g
        edge=clip(1.36-d*121)
        chipped=clip((cloud+edge*1.62-1.69)*2.85)*clip(1.52-d*44)
        worn=clip((cloud+.34*big+.4*m-1.45)*2.7)
        colscale+=.122*edge-.25*chipped-.071*worn
        depth=-.083*chipped-.053*worn+.017*g
        if wall:
            # Mud spatter near the skids and long streaks under vents and sills
            scratches=np.interp(sx,np.arange(w),rng.normal(0,.78,w))
            streak=clip((scratches+.2*big+.26*f-.25)*1.4)*clip(v*1.7-.73+.24*m)
            rain=clip((.309-z)*3.37+.275*cloud+.09*big)
            colscale-=.154*streak+.097*rain+.123*clip((rain-.69)*6)
            colscale-=.069*clip((.158-z)*6.4)
            depth+=.07*rain
        if t in fan_tiles: shade=.955
        else: shade=.62+.38*contact[reg]
        if metal: shade=.79+.21*contact[reg] if t not in fan_tiles else 1.0
        def line(dist,r=.0036):
            return clip(.5+(r-np.abs(dist))/unit)
        def repeat(q,pitch):
            return abs((q+pitch/2)%pitch-pitch/2)
        def fasteners(offset,dx=.17,dy=.19,r=.006):
            nx=max(1,round((a-2*offset)/dx))
            ny=max(1,round((b-2*offset)/dy))
            ox=repeat(x-offset,max(.004,(a-2*offset)/nx))
            oy=repeat(y-offset,max(.004,(b-2*offset)/ny))
            return np.minimum(np.hypot(ox,ey-offset),np.hypot(oy,ex-offset))
        if style in ['stud','lid','service','hatch','deck','slab','front','casting','board'] and min(a,b)>.022:
            inset=min(.019,min(a,b)*.153)
            riv=fasteners(inset,.158,.193,.006)
            if style!='slab':
                colscale+=.31*line(riv,.003)-.47*line(riv,.008)
                depth+=.37*line(riv,.005)-.16*line(riv,.009)
            if style in ['lid','service','hatch','front','deck']:
                q=min(.033,min(a,b)*.152)
                cut=np.minimum(d,(ex+ey-.011)/1.4142)
                edge1=line(cut-q,.0038)
                edge2=line(cut-q-.007,.0025)
                colscale+=.11*edge2-.355*edge1-.052*clip((q-cut)*160)
                depth+=.11*edge2-.38*edge1
                if style=='service' and a>.24:
                    split=line(x-a*.5,.0034)*clip((ey-q)*180)
                    colscale-=.34*split
                    depth-=.38*split
                if style=='hatch' and b>.18:
                    insetplate=clip((.25*a-abs(x-.5*a))*220)*clip((.026-abs(y-.73*b))*210)
                    colscale-=insetplate*(.41+.25*line(repeat(y,.012),.004))
                    depth-=.31*insetplate
            elif style=='slab':
                colscale-=.19*line(repeat(x,.392))
                depth-=.3*line(repeat(x,.392))
            elif style=='board':
                colscale+=.11*np.interp((x if b>a else y)*177,np.arange(340),rng.normal(0,.65,340))
            elif style=='casting':
                slot=clip((.014-abs(x-.5*a))*165)*clip((.008-abs(y-.5*b))*162)
                colscale-=.7*slot; depth-=.62*slot
        elif style in ['cage','slat','corr','flute']:
            if style=='slat':
                period=b/max(2,round(b/.022))
                lou=(y%period)/period
                colscale+=.596*(lou-.5)-.133+.19*line(ex-.013)
                depth+=.72*(lou-.5)
            if style=='corr':
                pitch=a/max(2,round(a/.057))
                flange=clip((repeat(x,pitch)/pitch-.199)*7.8)
                colscale+=.185*(flange-.653)-.119*line(repeat(x,pitch)-.012)
                depth+=.54*flange
            if style=='flute':
                colscale-=.13*(line(ey-.045)+line(ey-.052,.002))+.072*clip((v-.759)*6)
            if style=='cage':
                pitch_x=a/max(2,round(a/.043))
                pitch_y=b/max(2,round(b/.041))
                wire=np.minimum(repeat(x,pitch_x),repeat(y,pitch_y))
                hem=clip(1.42-ey*114)
                colscale-=.42*line(wire,.0038)+.11*hem+.092*line(ex-.011)
                depth+=.37*line(wire,.0039)+.194*hem
        elif style=='rim':
            stud=np.hypot(repeat(x,a/12),y-b/2)
            colscale-=.53*line(stud,.0067)
            depth-=.21*line(stud,.006)
        elif style=='belt':
            colscale-=.45*line(ey-.004,.0036)
            depth+=.07*line(ey-.011)
            stud=np.hypot(repeat(x,a/12),y-b/2)
            colscale-=.36*line(stud,.008)
            depth+=.42*line(stud,.006)
        elif style=='vessel':
            seam=line(ey-.038,.0035)
            highlight=line(ey-.044,.0027)
            edgewear=clip(1.37-abs(ey-.167)*31+.26*value)
            streak=clip(.54*np.interp(sy,np.arange(h),rng.normal(0,.81,h))+.15*g+.25*f-.16)
            colscale+=.105*highlight-.253*seam-.07*edgewear-.13*streak
            depth+=.153*highlight-.095*seam
        if style in ('gravel','fill'):
            crush,texture=aggregate(t.py,t.px,4.7 if style=='fill' else 2.42)
            colscale+=.86*crush+.061*value+.035*g
            depth+=.84*texture+.07*g
        rgb=np.array(tuple(bytes.fromhex(col)),dtype='f')
        diffuse=rgb*(colscale*shade)[...,None]
        # Fine windblown khaki dust collects on exposed black equipment, too.
        if metal:
            cover=clip((value+.56*big-1.06)*.46+.112*edge+.14*clip(1-z*4.6))*.42
            diffuse+=cover[...,None]*(np.array([152,138,113])-diffuse)
        elif material!='TeamColor':
            diffuse+=((.7*m+.4*big)[...,None])*np.array([1.,2.1,3.7])
        r0={'Dark':.73,'Metal':.615,'Paint':.855,'Olive':.812,'TeamColor':.852}[material]
        rr=np.clip(r0+.052*value+.034*big+.051*worn-.093*edge,.47,.98)
        patch=np.s_[y0-3:y0+t.py+3,x0-3:x0+t.px+3]
        atlas[patch]=np.pad(diffuse,((3,3),(3,3),(0,0)),mode='edge')
        rough[patch]=np.pad(rr,3,mode='edge')
        height[patch]=np.pad(depth,3,mode='edge')
    # Tangent-space relief, generated from the very same lines and gravel cells.
    dy,dx=np.gradient(height)
    nrm=np.stack([-dx*1.66,-dy*1.66,np.ones_like(dx)],axis=-1)
    nrm=.5+.5*nrm/np.linalg.norm(nrm,axis=-1,keepdims=True)
    rough=rough.reshape(1024,2,1024,2).mean(axis=(1,3))
    def image(name,rgb,srgb=False):
        n=rgb.shape[0]
        im=bpy.data.images.new(name,n,n,alpha=False,float_buffer=False)
        im.colorspace_settings.name='sRGB' if srgb else 'Non-Color'
        buf=np.ones((n,n,4),np.float32)
        if rgb.ndim==2: rgb=rgb[...,None]
        buf[:,:,:3]=clip(rgb)
        im.pixels.foreach_set(buf.reshape(-1))
        im.update()
        im.pack()
        return im
    return image('Array_Albedo',atlas/255,True),image('Array_Roughness',rough),image('Array_Normal',nrm)

def apply_images(images):
    for name,mat in mats.items():
        nodes=mat.node_tree.nodes
        link=mat.node_tree.links.new
        nodes.clear()
        out=nodes.new('ShaderNodeOutputMaterial')
        bs=nodes.new('ShaderNodeBsdfPrincipled')
        link(bs.outputs[0],out.inputs[0])
        bs.inputs['Metallic'].default_value=.31 if name=='Metal' else .0
        def sampler(im):
            texture=nodes.new('ShaderNodeTexImage')
            texture.image=im
            return texture.outputs[0]
        col,rough,norm=map(sampler,images)
        if name=='TeamColor':
            mix=nodes.new('ShaderNodeMix')
            mix.data_type='RGBA'
            mix.blend_type='MULTIPLY'
            mix.inputs[0].default_value=1
            mix.inputs[7].default_value=linear('9a9a9a')
            link(col,mix.inputs[6])
            col=mix.outputs[2]
        link(col,bs.inputs['Base Color'])
        sep=nodes.new('ShaderNodeSeparateColor')
        link(rough,sep.inputs[0])
        link(sep.outputs[1],bs.inputs['Roughness'])
        mapping=nodes.new('ShaderNodeNormalMap')
        link(norm,mapping.inputs['Color'])
        link(mapping.outputs[0],bs.inputs['Normal'])

def export():
    bpy.ops.object.select_all(action='DESELECT')
    for obj in [root,fans]+[p.obj for p in parts]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=root
    bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',export_yup=True,export_apply=True,
        use_selection=True,export_image_format='JPEG',export_jpeg_quality=91,export_image_quality=91,
        export_texcoords=True,export_normals=True,export_cameras=False,export_lights=False,
        export_materials='EXPORT',export_animations=False,export_tangents=True)
    print('GLB bytes',GLB.stat().st_size,flush=True)

# Use the exported geometry and textures for both previews.
apply_images(texture_set(occlusion()))
export()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
loaded=import_and_check()
for part in parts:
    part.obj=loaded[part.name]
photos()
