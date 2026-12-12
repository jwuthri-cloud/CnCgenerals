"""Quarry | original two-tile expeditionary defence for Blender 5.3.
Run with Blender -b --factory-startup --python build_missile-battery.py
Use -- --check for a standalone, clean glTF import report.
"""
import bpy, math, os, json, sys, random, struct, zlib, tempfile
from pathlib import Path
import numpy as np
from mathutils import Vector as V, Matrix, Euler
from math import cos, sin, pi, radians as deg, sqrt, ceil

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
GLB = HERE / 'missile-battery.glb'
TAU=pi*2
rng = random.Random(637)
U=rng.uniform
def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def top_coverage(n=768):
    # Measure visible tint pixels, counting only the first hit from above.
    from mathutils.bvhtree import BVHTree
    verts=[];faces=[];styles=[]
    for name in ('Base','Gun','Turret','Masts'):
        ob=bpy.data.objects[name]
        me=ob.data;offset=len(verts)
        verts.extend([ob.matrix_world@v.co for v in me.vertices])
        for p in me.polygons:
            faces.append([offset+i for i in p.vertices])
            styles.append(me.materials[p.material_index].name)
    tree=BVHTree.FromPolygons(verts,faces)
    occupied=team=0
    for j in range(n):
        for i in range(n):
            index=tree.ray_cast(((i+.5)*2/n-1,(j+.5)*2/n-1,2),(0,0,-1))[2]
            if index is not None:
                occupied+=1
                team+=styles[index]=='TeamColor'
    print('TeamColor top coverage %.3f%%'%(100*team/occupied))
    return team/occupied

def report():
    clear()
    bpy.ops.import_scene.gltf(filepath=str(GLB))
    bpy.context.view_layer.update()
    print('\n--- fresh GLB import, coordinates in Blender space ---')
    totals={}; allpts=[]; expected={'MissileBattery':None,'Base':'MissileBattery',
        'Masts':'MissileBattery','Turret':'MissileBattery','Gun':'Turret',
        'Scaffold':'MissileBattery','Rubble':'MissileBattery'}
    for o in sorted(bpy.context.scene.objects,key=lambda o:o.name):
        n=0
        if o.type=='MESH':
            o.data.calc_loop_triangles()
            n=len(o.data.loop_triangles)
            points=np.array([tuple(o.matrix_world@v.co) for v in o.data.vertices])
            print(' ',o.name,'world bounds',points.min(axis=0),points.max(axis=0))
            allpts.extend(points)
            assert len(o.data.uv_layers)==1
            if o.name in ('Base','Scaffold','Rubble'):
                assert np.allclose(np.ptp(points,axis=0)[:2], (2,2))
                assert points[:,2].min()==0
            if o.name=='Rubble':assert points[:,2].max()<=.35
            if o.name=='Scaffold':assert .85<=points[:,2].max()<=.95
            if o.name=='Gun':assert .8<=points[:,2].max()<=1.4
        totals[o.name]=n
        print(o.name,'<',o.parent.name if o.parent else '-',n,'tris', 'pivot',tuple(round(c,5) for c in o.matrix_world.translation), 'materials', [s.material.name for s in o.material_slots])
        assert (o.parent.name if o.parent else None)==expected[o.name]
    fraction=top_coverage()
    assert .08 <= fraction <= .12
    pts=np.array(allpts)
    print('min',pts.min(0),'max',pts.max(0),'size',np.ptp(pts,axis=0))
    print(sum(totals.values()),'triangles',GLB.stat().st_size,'bytes')
    print('materials',sorted(m.name for m in bpy.data.materials))
    assert set(totals)==set(expected)
    assert 6000<=sum(totals.values())<=12000
    assert GLB.stat().st_size<5000000
    assert np.max(abs(pts[:,:2]))<=1
    assert pts[:,2].min()>=0
    assert np.allclose(np.ptp(pts,axis=0)[:2],(2,2),atol=.001)
    assert pts[:,2].max()<=1.8 and abs(pts[:,2].min())<1e-6
    assert {m.name for m in bpy.data.materials}=={'Paint','Olive','Dark','Metal','TeamColor'}
    blob=GLB.read_bytes()
    size,=struct.unpack_from('<I',blob,12)
    gltf=json.loads(blob[20:20+size])
    assert len(gltf['images'])==len(gltf['textures'])==3
    assert not any(k in gltf for k in ('animations','cameras'))
    assert 'KHR_lights_punctual' not in gltf.get('extensionsUsed',[])
    nodes={n['name']:n for n in gltf['nodes']}
    assert len(nodes)==7 and set(nodes)==set(expected)
    assert np.allclose(nodes['Turret']['translation'],(0,0,.024))
    assert np.allclose(nodes['Gun']['translation'],(0,.73,0))
    assert np.allclose(nodes['Gun']['rotation'],(-sin(deg(10)),0,0,cos(deg(10))))
    assert np.allclose(bpy.data.objects['MissileBattery'].matrix_world, np.eye(4))
    for img in gltf['images']:
        assert 'bufferView' in img and 'uri' not in img
        name=img['name']
        assert img['mimeType']==('image/png' if name.endswith('Normal') else 'image/jpeg')
        texture=next(im for im in bpy.data.images if im.name.startswith(name))
        dimension=2048 if name.endswith('Albedo') else 1024
        assert tuple(texture.size)==(dimension,dimension)
        print(name,tuple(texture.size),img['mimeType'])
    for m in gltf['materials']:
        pbr=m['pbrMetallicRoughness']
        for slot,role in ((pbr['baseColorTexture'],'Albedo'), (pbr['metallicRoughnessTexture'],'Roughness'), (m['normalTexture'],'Normal')):
            assert gltf['images'][gltf['textures'][slot['index']]['source']]['name']=='Quarry_'+role
    for mesh in gltf['meshes']:
        for prim in mesh['primitives']:
            assert {'TANGENT','NORMAL','TEXCOORD_0'} <= prim['attributes'].keys()
            assert 'TEXCOORD_1' not in prim['attributes']
    print('All geometry, hierarchy, map count and file budget checks passed.')
    sys.stdout.flush()
    return totals,fraction
if '--check' in sys.argv:
    report()
    sys.exit(0)
clear()
scene=bpy.context.scene
# One shared UV sheet. The painter bakes related surfaces into the same swatches,
# with independent seeds for the conspicuous repeated elements.
pigments={
'khaki':('Paint','B5A07F'), 'sand':('Paint','BEAE92'), 'clay':('Paint','A39175'),
'umber':('Paint','89775C'), 'light':('Paint','CCBFA5'), 'linen':('Paint','AC9F86'),
'sensor':('Paint','858477'),'tan':('Paint','B09D7E'),'dust':('Paint','978D75'),'stone':('Paint','A69A85'),'dirt':('Paint','756854'),
'ash':('Paint','574F42'),'wood':('Paint','887457'),
'green':('Olive','66684E'),'sage':('Olive','797B61'),'army':('Olive','53553F'),
'coal':('Dark','2B2C29'),'rubber':('Dark','202220'),'slate':('Dark','404239'),
'steel':('Metal','65675F'),'zinc':('Metal','87867B'),'alloy':('Metal','A49F8F'),
'team':('TeamColor','9A9A9A')}
MATN=['Paint','Olive','Dark','Metal','TeamColor']
P='khaki'; S='sand'; C='clay'; B='umber'; D='coal'; K='rubber'; M='steel'; Z='zinc'; T='team'; O='green'
swatches={}
class Model:
    def __init__(self,name):
        self.name=name; self.v=[]; self.faces=[]; self.info=[]; self.tri=0
        self.xf=Matrix.Identity(4)
    def add(self,verts):
        ids=list(range(len(self.v),len(self.v)+len(verts)))
        self.v.extend([self.xf@V(pt) for pt in verts]);return ids
    def face(self,indices,style,uv=None):
        if not style:return
        if uv is None:
            pts=[self.v[i] for i in indices]
            a=(pts[1]-pts[0]).normalized()
            n=a.cross(pts[-1]-pts[0]).normalized()
            b=n.cross(a)
            uv=[(p.dot(a),p.dot(b)) for p in pts]
        u0,v0=map(min, zip(*uv));u1,v1=map(max,zip(*uv))
        w=max(u1-u0,.001); h=max(v1-v0,.001)
        tex=[((x-u0)/w,(y-v0)/h) for x,y in uv]
        parts=(style+'...').split('.')
        base,kind,seed=parts[:3]
        if kind:
            key=(base,kind,seed,round(w*40),round(h*40))
        else:
            if h>w:
                tex=[(v,1-u) for u,v in tex];w,h=h,w
            key=(base,'','',min(6,round(math.log2(w/h))),min(5,int(h*19)))
        if key not in swatches:swatches[key]=[w,h]
        self.info.append((key,tex))
        self.tri+=len(indices)-2
        self.faces.append(indices)
    def output(self,layout,materials,parent,loc=(0,0,0),rot=(0,0,0)):
        me=bpy.data.meshes.new(self.name+' mesh')
        me.from_pydata(self.v,[],self.faces)
        ob=bpy.data.objects.new(self.name,me)
        scene.collection.objects.link(ob)
        ob.parent=parent;ob.location=loc;ob.rotation_euler=rot
        used=[m for m in MATN if any(pigments[k[0]][0]==m for k,t in self.info)]
        for m in used:me.materials.append(materials[m])
        uv=me.uv_layers.new(name='Field')
        for f,(key,coords) in zip(me.polygons,self.info):
            x,y,w,h=layout[key]
            f.material_index=used.index(pigments[key[0]][0])
            for i,(u,v) in zip(f.loop_indices,coords):
                uv.data[i].uv=((x+.5+(w-1)*u)/2048,(y+.5+(h-1)*v)/2048)
        me.update()
        # The exporter requires evaluated triangles for MikkTSpace.
        ob.modifiers.new('Tangent triangulation','TRIANGULATE')
        return ob

base,tur,gun,mast,scaf,rub=models=[Model(k) for k in ['Base','Turret','Gun','Masts','Scaffold','Rubble']]
class frame:
    def __init__(self,p,r=(0,0,0)):
        self.T=Matrix.Translation(p)@Euler(r).to_matrix().to_4x4()
    def __enter__(self):
        self.old=g.xf;g.xf=self.old@self.T
    def __exit__(self,*args):
        g.xf=self.old
def box(p,d,style,top=None,side=None,front=None,bottom=True):
    a,b,c=[i*.5 for i in d]
    x,y,z=p
    i=g.add([(x+dx,y+dy,z+dz) for dz in (-c,c) for dx,dy in [(-a,-b),(a,-b),(a,b),(-a,b)]])
    def panel(ix,s,w,h):
        g.face([i[j] for j in ix],s,[(0,0),(w,0),(w,h),(0,h)])
    if bottom:panel([3,2,1,0],style,2*a,2*b)
    panel([4,5,6,7],top if top!=None else style,2*a,2*b)
    for j in range(4):
        s=side if j%2 else front
        k=(j+1)%4
        panel([j,k,k+4,j+4],style if s==None else s,2*(b if j%2 else a),2*c)
def rect(w,h,c=0):
    a,b=w*.5,h*.5
    if c==0:return [(-a,-b),(a,-b),(a,b),(-a,b)]
    return [(-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]
def circle(r,n,angle=0):
    return [(r*cos(i*TAU/n+angle),r*sin(i*TAU/n+angle)) for i in range(n)]
def profile(p,sections,cap=None,back=None,axis='z'):
    # Each section specifies a plane, outline and the finish leading to it.
    def place(u,v,t):
        x,y,z=p
        if axis=='f':return (x+u,y-t,z+v)
        if axis=='x':return (x+t,y+u,z+v)
        return (x+u,y+v,z+t)
    prev=None
    for t,outline,style in sections:
        cur=g.add([place(u,v,t) for u,v in outline])
        if prev is None:
            if back:g.face(cur[::-1],back,outline[::-1])
        else:
            for j in range(len(cur)):
                k=(j+1)%len(cur)
                s=style[j%len(style)] if isinstance(style,(list,tuple)) else style
                g.face([prev[j],prev[k],cur[k],cur[j]],s)
        prev=cur
    if cap:g.face(cur,cap,outline)
def solid(p,poly,t0,t1,color,cap=None,axis='z',back=True):
    profile(p,[(t0,poly,None),(t1,poly,color)],cap or color,color if back else None,axis)
def plate(p,d,c,color,cap=None,axis='z',back=True):
    w,h,th=d
    solid(p,rect(w,h,c),-th/2,th/2,color,cap,axis,back)
def disc(p,r,h,s,n=12,axis='z',cap=None,back=True):
    solid(p,circle(r,n,pi/n),-h/2,h/2,s,cap,axis,back)
def lathe(p,steps,n=24,cap=None,back=None,axis='z'):
    profile(p,[(z,circle(r,n,pi/n),s) for z,r,s in steps],cap,back,axis)
def line(pts,r,s,n=5,close=False):
    pts=list(map(V,pts))
    prev=None; side=None
    for i,p in enumerate(pts):
        v=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        if side is None:
            side=v.cross(V((0,0,1)) if abs(v.z)<.95 else V((0,1,0))).normalized()
        perp=v.cross(side).normalized()
        side=perp.cross(v).normalized()
        cur=g.add([p+r*(side*u+perp*w) for u,w in circle(1,n)])
        if not i and close:g.face(cur[::-1],s)
        if prev:
            for j in range(n):
                k=(j+1)%n
                g.face([prev[j],prev[k],cur[k],cur[j]],s)
        prev=cur
    if close:g.face(cur,s)
def rod(a,b,r,s,n=5,close=False):
    line([a,b],r,s,n,close)
def slat(a,b,w,h,s):
    v=V(b)-V(a)
    old=g.xf
    g.xf=old@Matrix.Translation((V(a)+V(b))*.5)@v.to_track_quat('Z','Y').to_matrix().to_4x4()
    box((0,0,0),(w,h,v.length),s)
    g.xf=old
def chip(x,y,z,r,mat=None,flat=.57):
    t=U(0,TAU)
    if mat==None:mat=rng.choice(['dirt','stone',B,'ash','zinc'])
    ids=g.add([(x+cos(t+i*TAU/3)*r*U(.7,1.3),y+sin(t+i*TAU/3)*r*U(.65,1.35),z) for i in range(3)]+[(x+U(-.3,.3)*r,y+U(-.3,.3)*r,z+U(.65,1.3)*r*flat)])
    for i in range(3):g.face([ids[i],ids[(i+1)%3],ids[3]],mat)
def count(label): print(label,g.tri,flush=True)

# Level hardstand with control joints and a rear crew entrance.
g=base
plate((0,0,.014),(1.992,1.992,.028),.324,B,'stone.floor')
def basket(x,y,ang,w,d,h,j,damaged=False):
    with frame((x,y,.024 if not damaged else .008),(0,0,ang)):
        outline=rect(w,d,.007)
        top=[(u*.991,v*.985) for u,v in outline]
        gab='linen.mesh.'+str(j%4)
        if damaged:gab='umber.mesh.0'
        profile((0,0,0),[(0,outline,None),(h,top,[gab,M,gab,M])])
        inner=rect(w-.016,d-.016,.004)
        profile((0,0,0),[(h,top,None),(h-.002,inner,Z),(h-.011,inner,B)],('ash' if damaged else 'dirt')+'.gravel.'+str(j%3))
        for i in range(5 if not damaged else 2):
            r=U(.011,.033)
            chip(U(-w/2+1.35*r,w/2-1.35*r),U(-d/2+1.35*r,d/2-1.35*r),h-.012,r,flat=.48)
        if not damaged:
            # Paired faces share one coiled closure at each seam.
            rod((w/2-.004,-d/2+.007,.002),(w/2-.006,-d/2+.008,h+.003),.005,'steel',4)
cut=.667
for k in range(4):
    a=k*pi/2
    for j in range(4):
        w=cut/2
        local=(j-1.5)*w
        if k==2:
            w=(cut-.18)/2
            local=math.copysign(.18+(abs(j-1.5))*w,j-1.5)
        d=.17
        radius=1-d*.5
        basket(cos(a)*local+sin(a)*radius,sin(a)*local-cos(a)*radius,a,w-.002,d,U(.386,.403) if k==0 else U(.425,.459),k*4+j)
    a+=pi/4
    with frame((sin(a)*(1+cut)/sqrt(2),-cos(a)*(1+cut)/sqrt(2),.024),(0,0,a)):
        h=U(.405,.445); b=(1-cut)/sqrt(2)-.001
        poly=[(-b,0),(b,0),(b-.121,.121),(-b+.121,.121)]
        inner=[(-b+.019,.008),(b-.019,.008),(b-.119,.112),(-b+.119,.112)]
        profile((0,0,0),[(0,poly,None),(h,poly,['linen.mesh.1','linen.mesh.0','linen.mesh.2','linen.mesh.0']),
             (h-.004,inner,Z),(h-.012,inner,B)],'dirt.gravel.2')
        for s in [-1,1]:
            rod(((b-.005)*s,.006,0),((b-.005)*s,.006,h),.005,M,4)
        for j in range(6):chip(U(-.11,.11),U(.02,.1),h-.013,U(.012,.029))
for j in range(36):
    a=U(0,TAU)
    r=U(.65,.809)
    chip(r*cos(a),r*sin(a),.028,U(.006,.021))
count('Perimeter')

# Shallow fixed curb with a recessed bearing race and an exposed anchor flange.
X,Y,H=0,-.024,.73
with frame((X,Y,0)):
    lathe((0,0,0),[(.026,.52,B),(.069,.52,'clay.skirt'),(.082,.51,'sand'),
                    (.082,.445,'slate'),(.101,.438,B),(.132,.427,K)],28,M)
    for j in range(14):
        a=j*TAU/14
        with frame((0,0,0),(0,0,a)):
            sector=[(r*cos(t),r*sin(t)) for r,t in [(.446,-.219),(.507,-.219),(.507,.219),(.446,.219)]]
            solid((0,0,0),sector,.081,.091,B,S if j%4==1 else P,back=False)
            disc((.482,0,.098),.013,.017,M,6,cap=Z,back=False)
# Conduit tray into the rear. Twin flexible leads cross the concrete.
box((-.021,.664,.033),(.215,.28,.012),M,'steel.tread',bottom=False)
for j in range(2):
    line([(.47,.59+j*.029,.113),(.39,.566+j*.029,.049),(.286,.519+j*.027,.044),
          (.115,.48+j*.029,.044),(.08,.421,.047)],.012,D if j==0 else 'slate',5)
line([(.556,-.481,.093),(.474,-.467,.046),(.391,-.438,.043),
       (.336,-.372,.047),(.318,-.313,.056)],.014,K,6)
count('Foundation')

# Spares lie in a strapped double stack, low on timber skids.
with frame((-.689,.108,.029)):
    for x in (-.083,.083):box((x,0,.023),(.04,1.046,.046),'wood')
    for y in (-.465,-.225,0,.225,.465):box((0,y,.052),(.232,.094,.016),'wood')
    for i in range(2):
        z=.152+i*.19
        box((0,0,z),(.182,.998,.18),B if i else 'sage',C,side='clay.long',front='dust.cap')
        for s in (-1,1):
            box((s*.09,0,z+.079),(.012,1,.018),B,S)
            box((0,s*.452,z),(.198,.044,.187),B,P,side='clay.catch')
            box((0,s*.496,z),(.188,.014,.182),M,P,front='clay.cap')
            box((s*.093,0,z-.072),(.012,.988,.012),M,Z)
    box((0,0,.438),(.189,.989,.012),M,'team.hatch')
    for y in (-.207,.207):
        line([(-.04,y,.439),(-.04,y,.463),(.04,y,.463),(.04,y,.439)],.005,M,4)
    for y in (-.346,.346):
        box((0,y,.246),(.206,.024,.412),'army')
        box((.05,y,.459),(.047,.035,.014),M,'zinc.catch')
# Skid generator with perforated intake, service doors and exhaust.
with frame((.611,-.575,.028)):
    for x in (-.107,.107):box((x,0,.032),(.035,.285,.064),D)
    box((0,0,.211),(.32,.257,.315),'army',O,'green.vent','green.hatch')
    box((0,0,.377),(.343,.279,.029),'army','sage.hatch')
    disc((-.047,0,.395),.102,.014,M,16,cap='slate.fan',back=False)
    # Raised guard bars span the cooling grille.
    for i in range(-2,3):
        dx=.032*i
        reach=sqrt(.096**2-dx**2)
        rod((dx-.047,-reach,.405),(dx-.047,reach,.405),.0038,M,4,True)
    disc((-.047,0,.406),.021,.012,'slate',8,cap=Z,back=False)
    box((.112,0,.397),(.085,.252,.015),Z,'team.rail')
    for x in (-.153,.153):
        for y in (-.126,.126): box((x,y,.218),(.023,.023,.318),'sage')
    for y in (-.109,.109):box((0,y,.361),(.32,.013,.026),O)
    line([(.077,.103,.296),(.09,.162,.307),(.09,.162,.436),(.091,.173,.476)],.017,D,7,True)
    disc((.09,.162,.359),.025,.119,'slate',8)
# Folding workshop steps on the service side.
with frame((.668,.036,.029),(0,0,deg(171))):
    for x in (-.099,.099):
        slat((x,.195,0),(x,-.047,.383),.014,.02,Z)
        slat((x,-.167,0),(x,-.047,.383),.013,.016,M)
    for j in range(4):
        box((0,.134-.061*j,.094*(j+1)),(.206,.061 if j!=3 else .106,.018),M,'alloy.tread')
    line([(-.099,-.046,.355),(-.099,-.063,.507),(.099,-.063,.507),(.099,-.046,.355)],.009,M,5)
count('Fixed equipment')

# Yaw node. Splayed cheek plates carry the trunnions above an open bay.
g=tur
lathe((0,0,0),[(.117,.423,D),(.131,.475,M),(.176,.475,'clay.skirt'),(.181,.466,K),
      (.191,.466,D),(.212,.436,P),(.227,.424,C)],28,'khaki.deck')
disc((0,0,.234),.31,.022,B,24,cap='clay.deck',back=False)
for j in (0,3,4,7):
    a=TAU*(j+.5)/8
    with frame((0,0,0),(0,0,a)):
        box((0,-.391,.231),(.067,.043,.013),B,'steel.catch',bottom=False)
box((0,.023,.284),(.488,.214,.089),B,'sand.hatch','umber.vent','clay.vent')
# Inner clearance of the bearing cheeks follows the width of the cradle.
COLS=2
half=.099*COLS
inset=.386-half
for sign in (-1,1):
    # Chamfered deck access covers sit outside the yoke feet.
    plate((sign*.338,0,.247),(.123,.264,.018),.024,M,'team.hatch',back=False)
    for y in (-.103,.103):
        box((sign*.382,y,.262),(.023,.049,.013),D,'steel.catch')
    # Identical frames on the left and right of the bank. Each has a triangular window.
    with frame((-sign*inset,0,0),(0,0,0 if sign==1 else pi)):
        box((.39,0,.261),(.131,.405,.085),B,'khaki.hatch')
        for side in (-1,1):
            slat((.43,side*.169,.302),(.43,side*.039,H),.06,.066,B)
            slat((.461,side*.169,.302),(.461,side*.039,H),.018,.08,P)
            slat((.408,side*.196,.286),(.408,side*.068,H-.025),.054,.018,M)
        poly=[(-.192,.296),(.192,.296),(.156,.418),(-.156,.418)]
        solid((0,0,0),poly,.401,.464,C,'khaki.hatch','x',False)
        for n in (-1,1):
            box((.468,.113*n,.371),(.022,.036,.087),M,Z,'clay.catch')
        box((.438,0,.548),(.038,.166,.03),B,M,'steel.rail')
        poly=[(-.105,H-.157),(.105,H-.157),(.078,H+.034),(.043,H+.068),(-.043,H+.068),(-.078,H+.034)]
        solid((0,0,0),poly,.397,.463,B,P,'x')
        lathe((0,0,H),[(.34,.078,D),(.467,.078,D),(.467,.094,Z),(.482,.094,B),
                      (.484,.088,S),(.484,.057,'clay.hub'),(.496,.053,M)],16,'khaki.hub',axis='x')
        for i in range(6):
            a=i*TAU/6
            disc((.489,.072*cos(a),H+.072*sin(a)),.008,.012,M,5,'x',Z,False)
# Control cabinet and a recessed drum with coiled leads.
box((-.15,-.285,.314),(.224,.133,.166),B,'sand.hatch','umber.vent','khaki.hatch')
box((-.15,-.285,.401),(.23,.141,.014),M,'team.hatch')
for x in [.095,.253]:
    disc((x,-.285,.335),.094,.016,M,12,'x','umber.hub')
    box((x+.014,-.285,.284),(.021,.047,.11),M,Z,side='steel.catch')
disc((.279,-.285,.335),.028,.023,D,10,'x',Z)
disc((.294,-.285,.335),.012,.013,'slate',6,'x',M)
disc((.174,-.285,.335),.072,.146,K,10,'x')
for i in range(4):
    disc((.117+i*.038,-.285,.335),.079,.024,D,9,'x',back=False)
for i in range(2):
    line([(.152+i*.037,-.329,.391),(.165+i*.035,-.385,.371),(.267+i*.017,-.388,.305),
       (.327+i*.015,-.33,.294),(.326+i*.013,-.243,.306),(.282,-.163,.356+i*.027),
       (.288,-.102,.556+i*.021),(.292,-.072,.697+i*.023)],.011,K if not i else 'slate',5)
count('Rotating platform')

# Elevation axle along local X. A two-by-two bank bridges the crossmembers.
g=gun
def eyelet(x,y,z):
    # Flat stamped lug with an open centre.
    outer=[(-.028,-.005),(.028,-.005),(.023,.024),(.012,.036),(-.012,.036),(-.023,.024)]
    hole=[(-.006,.009),(.006,.009),(.011,.018),(.006,.027),(-.006,.027),(-.011,.018)]
    profile((x,y,z),[(-.005,outer,None),(.005,outer,M),(.005,hole,Z),(-.005,hole,D),(-.005,outer,M)],axis='x')
for i in range(COLS):
    x=(i-(COLS-1)/2)*.198
    for j in range(2):
        z=.098 if j else -.098
        skin=[P,'tan'][i]
        # Square sheared edges, narrow end flange and shallow flat closures.
        profile((x,0,z),[(-.444,rect(.17,.17),None),(.54,rect(.17,.17),
                [B,'clay.long',skin+'.long.'+str(i),'clay.long']),
                (.54,rect(.176,.176),M),(.553,rect(.176,.176),B),
                (.553,rect(.156,.156),S),(.548,rect(.156,.156),K),
                (.548,rect(.138,.138),D)],('dust' if i==1 else 'linen')+'.cap.'+str(j),'umber.cap','f')
        for y in [-.47,.407]:
            box((x,y,z),(.179,.031,.18),M,'clay.rail',side='steel.catch')
        if j:
            # Two slim corner rails per canister.
            for sign in (-1,1):
                box((x+sign*.08,-.039,.183),(.012,.99,.012),C,S)
            box((x,.232,.189),(.17,.222,.012),B,'team.hatch.'+str(i))
# Splitters visible between the flat closures.
box((0,-.513,0),(.022,.065,.377),D,M,front='steel.rail')
box((0,-.515,0),(.392,.066,.02),D,M,front='steel.rail')
for i in range(COLS-1):
    x=(i-(COLS-2)/2)*.198
    box((x,-.032,0),(.017,.921,.294),K,'steel.rail')
    box((x,-.032,.149),(.024,.921,.01),M,D)
    for y in [-.325,.118,.362]:
        box((x,y,.169),(.022,.046,.041),D,Z)
# Under-slung channels, tie rails at the ends, paired cheek trusses.
for x in [-half+.053,half-.053]:
    box((x,-.042,-.192),(.036,.914,.023),M)
for y,width in [(-.405,.042),(.11,.03),(.359,.034)]:
    for s in (-1,1):
        box((0,y,s*.2),(half*2+.036,width,.019),M,'clay.rail')
        box((s*(half+.003),y,0),(.022,width,.415),D,Z,'steel.rail')
for s in (-1,1):
    with frame((s*half,0,0)):
        for z in (-.175,0,.175):
            box((0,-.033,z),(.021,.929,.024),D,'sand.rail',side='khaki.rail' if z else 'steel.rail')
        for y in [-.4,.354]:
            eyelet(-s*.042,y,.207)
            for z in (-.155,.155):
                box((s*.017,y,z),(.012,.045,.059),B,Z,side='khaki.catch')
        p=[(-.159,-.135),(.109,-.135),(.106,.125),(.062,.149),(-.095,.149)]
        solid((0,0,0),p,-.015,.015,'slate',M,'x')
        for i in (0,1):
            x=s*(.013+.004*i);z=.115-i*.026
            line([(-s*.02,-.483,z-.03),(x,-.453,z),(x,-.333,z),(x,-.145,z),
                  (x,-.096,z-.036),(x,-.07,.013)],.008,K if i==0 else 'slate',6)
        for y in [-.314,-.167]:
            box((s*.018,y,.094),(.014,.018,.064),M,Z)
        slat((0,.113,-.165),(0,.348,.015),.022,.02,M)
        slat((0,.113,.165),(0,.348,-.015),.022,.02,M)
        line([(0,.122,-.032),(s*.014,.166,-.037),(s*.014,.371,.02),(-s*.022,.437,.024)],.009,D,5)
count('Elevation assembly')

# Stationary sensor. A slim open lattice, two whip aerials and a shallow,
# dust-coloured array under a brow. Leave a clear silhouette above the bank.
g=mast
with frame((.538,.594,.027),(0,0,deg(15))):
    plate((0,0,.037),(.322,.303,.074),.026,B,P,back=False)
    box((0,0,.211),(.253,.219,.283),C,'sand.hatch','khaki.vent','khaki.hatch')
    box((0,0,.358),(.274,.245,.022),M,'team.hatch')
    for x in [-1,1]:
        for y in [-1,1]:
            rod((x*.105,y*.105,.365),(x*.045,y*.045,1.079),.012,M,5)
    for i in range(4):
        z=.367+i*.175
        a=.105-i*.0147;b=a-.0147
        for j in range(4):
            with frame((0,0,z),(0,0,j*pi/2)):
                sign=1 if i%2 else -1
                rod((sign*a,-a,0),(-sign*b,-b,.175),.008,M,4)
                if i%2==0:rod((a,-a,0),(-a,-a,0),.007,Z,4)
    line([(.039,.01,.35),(.025,.038,.68),(.014,.025,1.053),(.001,.026,1.188)],.019,D,6)
    box((0,0,1.07),(.136,.133,.045),M,Z)
    disc((0,0,1.121),.056,.086,D,10)
    box((.103,.008,.596),(.075,.119,.157),B,P,'khaki.hatch')
    for j in [0,1]:
        line([(.126,-.029+j*.04,.564),(.126,-.025+j*.038,.486),(.099,.011+j*.03,.46),(.055,.018+j*.04,.36)],.008,D,4)
    line([(.126,0,.638),(.116,.04,.722),(.064,.055,1.054),(.085,.053,1.142),(.141,.056,1.245)],.009,D)
    box((.115,.034,1.038),(.344,.035,.021),M)
    rod((-.11,.088,1.235),(-.11,.088,1.627),.005,M,6,True)
    rod((-.11,.088,1.527),(-.11,.088,1.595),.009,D,6)
    for z in [1.543,1.588]:
        rod((-.181,.088,z),(-.039,.088,z),.004,M,4)
    rod((.277,.034,1.032),(.277,.034,1.166),.012,D,6)
    rod((.277,.034,1.162),(.277,.034,1.685),.0045,M,5,True)
    box((-.108,.092,1.285),(.038,.038,.167),M)
    for x in (-.079,.079):
        slat((x*.58,.021,1.074),(x,.053,1.226),.025,.023,M)
    with frame((0,0,1.249),(deg(-19),0,deg(5))):
        profile((0,0,0),[(-.079,rect(.38,.19,.008),None),(-.033,rect(.487,.258,.015),C),
                (.018,rect(.487,.258,.015),S),(.023,rect(.48,.25,.011),'light'),
                (.023,rect(.455,.228,.006),P),(.017,rect(.455,.228,.006),D),
                (.017,rect(.441,.215,.004),'slate')],'sensor.array','clay.hatch','f')
        box((0,-.014,.13),(.449,.062,.009),B,S)
        for x in [-.164,.164]:
            box((x,-.004,.136),(.034,.044,.012),Z,M)
        for x in [-.14,0,.14]:
            box((x,.078,0),(.029,.037,.196),M,Z)
        box((0,.096,0),(.352,.044,.047),B,S)
        for s in [-1,1]:
            box((s*.175,-.002,-.129),(.044,.045,.019),M)
count('Antenna')


# Independent under-construction state: braced access runs, plank landings,
# starter wall sections, shuttering and a partly installed central pad.
g=scaf
plate((0,0,.012),(2,2,.024),.222,B,'stone.floor')
lathe((X,Y,0),[(.021,.52,C),(.075,.52,'clay.skirt'),(.089,.508,S)],20,'stone.deck')
disc((X,Y,.108),.337,.041,'slate',20,cap='steel.hub',back=False)
disc((X,Y,.128),.25,.012,M,18,cap='stone.hatch',back=False)
for j in range(8):
    a=j*pi/4;disc((X+.466*cos(a),Y+.466*sin(a),.111),.017,.055,M,5,cap=Z,back=False)
for j in range(3):
    box((-.58+j*.297,-.812,.206),(.288,.103,.365),C,S,front='clay.ribs')
for i in range(2):
    box((-.72,.36*i+.044,.218),(.098,.352,.388),B,P,side='linen.mesh.1')
for a in range(4):
    with frame((0,0,.024),(0,0,a*pi/2)):
        for x in [-.813,0]:
            for y in [-.813,-.626]:
                if x and y>-.7:continue
                box((x,y,.018),(.088,.088,.036),D,M)
                rod((x,y,.032),(x,y,.886),.014,M,6,True)
                box((x,y,.526),(.04,.04,.054),Z)
            rod((x,-.813,.075),(x+.813,-.813,.529),.01,M,4)
            if a%2==0:rod((x,-.813,.526),(x+.813,-.813,.07),.009,Z,4)
        for z in [.109,.511,.822]:
            if a==0 and z>.8: # keep the ladder landing open
                for start,end in ((-.813,.329),(.565,.813)):
                    rod((start,-.813,z),(end,-.813,z),.013,M,5)
                    rod((end if start<0 else start,-.813,.55),
                        (end if start<0 else start,-.813,z),.012,Z,5)
            else:
                rod((-.813,-.813,z),(.813,-.813,z),.013,M,5)
        if a in (1,3):
            rod((0,-.626,.859),(0,-.813,.859),.011,M,5)
            rod((-.813,-.813,.677),(.813,-.813,.677),.009,Z,5,True)
        else:
            rod((0,-.626,.858),(0,-.813,.858),.012,M,5)
        for x in [-.813,0,.813]:
            rod((x,-.847,.511),(x,-.582,.511),.013,M,5)
        if a!=2:
            for j in range(3):
                box((0,-.817+.093*j,.549),(1.179 if a%2 else 1.676,.088,.034),'wood','clay.wood.'+str(j))
for j in range(4):
    box((.228,.334,.155+j*.041),(.627,.288,.04),B,'khaki.ribs')
# Short ladder onto the front working deck.
for x in (.352,.539):
    slat((x,-.97,.023),(x,-.832,.595),.021,.022,M)
    rod((x,-.832,.584),(x,-.832,.757),.012,Z,6,True)
for i in range(6):
    box((.446,-.953+.022*i,.096+.09*i),(.184,.03,.014),Z)
for x in [-.154,.154]:
    box((x+.228,.334,.219),(.018,.297,.181),'army')
    box((x+.228,.334,.11),(.059,.299,.047),'wood')
for x in [-.121,.548]:
    box((x,.324,.078),(.04,.279,.114),B,'wood')
count('Construction')

# Destroyed state: split corrugations, broken slabs, spilled rock and a
# buckled, partly buried lattice. No element relies on the intact Base.
g=rub
plate((0,0,.009),(2,2,.018),.315,'ash','dirt.floor')
for j in range(4):
    with frame((0,0,0),(0,0,j*pi/2)):
        for i in (-1,0,1):
            if (j+i)%3==0:continue
            basket(i*.428,-.839,0,.424,.198,U(.084,.209),i,True)
        for k in range(4):
            x=-.605+k*.404+U(-.06,.06)
            y=U(-.689,-.493)
            with frame((x,y,.016),(0,0,U(-.25,.25))):
                profile((0,0,0),[(0,[(u*.236,v*.282) for u,v in circle(1,6)],None),
                    (U(.068,.121),[(u*.129,v*.116) for u,v in circle(1,6)],'dirt.gravel.2')],'ash.gravel.1')
for i in range(5):
    with frame((U(-.272,.272),U(-.25,.25),.022+i*.012),(0,0,U(0,TAU))):
        poly=[(u*U(.299,.478),v*U(.21,.352)) for u,v in circle(1,7)]
        solid((0,0,0),poly,0,.067+i*.018,'ash','umber.deck',back=False)
def surface():
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons(g.v,g.faces)
def on_ground(tree,p):
    pt,*_=tree.ray_cast((p.x,p.y,.69),(0,0,-1))
    return pt.z if pt else .018
def land(start,floor,embed=.008):
    pieces=g.v[start:]
    zoff=max(on_ground(floor,v)-v.z for v in pieces)-embed
    zoff=min(zoff,.326-max(v.z for v in pieces))
    zoff=max(zoff,.014-min(v.z for v in pieces))
    for v in pieces:v.z+=zoff
for j in range(10):
    start=len(g.v);terrain=surface()
    a=j*TAU/10
    with frame((cos(a)*U(.276,.566),sin(a)*U(.294,.534),U(.125,.191)),(U(-.23,.23),U(-.18,.18),a+U(-.9,.9))):
        shade=rng.choice(['clay','khaki','umber','slate','sage'])
        w=U(.22,.366); le=U(.161,.282)
        prev=None
        for k in range(4):
            y=(k/3-.5)*le
            z=[0,.027+.008*(j%4),.059-.014*(j%5),-.026 if j%2 else .022][k]
            tip=w/2+U(-.066,.06)
            fold=U(-.022,.022)
            cur=g.add([(-w/2,y,z),(tip,y,z+fold),(tip,y,z+fold-.013),(-w/2,y,z-.013)])
            if prev:
                for m in range(4):
                    l=(m+1)%4
                    g.face([prev[m],prev[l],cur[l],cur[m]],(shade+'.ribs' if m==0 else 'ash'))
            prev=cur
        slat((-w*.5,-le/2,0),(-w*.5,-le/6,.027+.008*(j%4)),.015,.022,B)
        slat((-w*.5,-le/6,.027+.008*(j%4)),(-w*.5,le/2,z),.015,.022,M)
    land(start,terrain,.012)
for j in range(9):
    start=len(g.v);terrain=surface()
    a=U(0,TAU)
    with frame((U(-.564,.564),U(-.612,.612),U(.144,.206)),(U(-.32,.34),U(-.23,.23),a)):
        box((0,0,0),(U(.114,.337),U(.046,.123),U(.019,.049)),D,rng.choice([C,P,M,'ash',O]))
    land(start,terrain)
# Bent tie rails, ripped cabling and the broken outer bearing of the platform.
for i in range(6):
    a=i*1.03+.21
    start=len(g.v);terrain=surface()
    with frame((.364*cos(a),.372*sin(a),.142),(0,U(-.23,.23),a+1.82)):
        box((0,0,0),(.293,.028,.034),'slate',M)
        slat((.144,0,0),(.238,.074,.023),.026,.027,B)
    land(start,terrain,.017)
with frame((.258,-.42,.138),(0,0,deg(29))):
    line([(-.106,0,0),(-.062,-.125,-.024),(.072,-.235,-.081),(.19,-.267,-.06),
          (.266,-.218,-.013),(.312,-.11,.03),(.242,.015,.043),(.28,.134,.039)],.011,K,5,True)
    with frame((.074,-.328,.004),(.25,-.25,-.26)):
        box((0,0,0),(.19,.173,.075),D,'dust.cap',side='clay.rail')
        box((0,.082,.044),(.201,.015,.02),M,Z)
# Mast collapsed across the pile
with frame((-.027,.027,.23),(0,0,deg(27))):
    for x0,x1,z0,z1 in [(-.751,-.156,-.072,.018),(-.156,.551,.018,.007)]:
        for y,z in [(-.061,0),(.061,0),(0,.079)]:
            rod((x0,y,z0+z),(x1,y,z1+z),.015,M,5)
        for j in range(4):
            t=j/4
            def post(f,v):return (x0+(x1-x0)*f, -.061+.061*v,z0+(z1-z0)*f+.079*v)
            rod(post(t,j%2),post(t+.25,1-j%2),.01,Z,4)
            rod((x0+(x1-x0)*t,.061,z0+(z1-z0)*t),post(t,1),.009,M,4)
    with frame((.43,-.171,.01),(.13,.04,-.38)):
        plate((0,0,0),(.381,.196,.045),.008,B,'sensor.array')
        box((-.084,0,.024),(.031,.229,.021),D)
terrain=surface()
for i in range(169):
    a=U(0,TAU);r=U(.385,.921);x=cos(a)*r;y=sin(a)*r
    # Keep loose stone on the remaining slabs.
    z=on_ground(terrain,V((x,y,0)))
    chip(x,y,max(.015,min(.248,z-.005)),U(.018,.059),flat=U(.55,1.08))
count('Debris')
print('Geometry',sum(m.tri for m in models),len(swatches),'swatches',flush=True)

# ---------- shared atlas bake ----------
# Deterministic texel-space painter. Recesses, stamps, wire, seams and flaking
# affect both albedo and microrelief. Heights differentiate in tangent space.
def arrange(scale):
    pad=6; out={}; dims=[]
    for key,(aw,ah) in swatches.items():
        b,kind,seed,_,_=key
        if not kind:
            w=min(162,max(16,aw*285));h=min(124,max(14,ah*285))
            if b in ('coal','rubber','steel','ash'):w*=.62;h*=.62
        else:
            density={'mesh':480 if b=='linen' else 238,'floor':218,'gravel':550 if b=='dirt' else 282,
                'cap':1020,'long':659,'array':877,'deck':228,'ribs':267,'fan':930,'vent':680,'wood':221,'hatch':527}.get(kind,596)
            w=max(30,aw*density);h=max(30,ah*density)
        dims.append((int(ceil(h*scale/2))*2+2*pad,int(ceil(w*scale/2))*2+2*pad,key))
    skyline=np.zeros(1024,dtype=int)
    for h,w,key in sorted(dims,reverse=True):
        levels=np.lib.stride_tricks.sliding_window_view(skyline,w//2).max(1)
        i=levels.argmin();y=int(levels[i])
        if y+h>2048:return None
        skyline[i:i+w//2]=y+h
        out[key]=(2*i+pad,y+pad,w-2*pad,h-2*pad)
    return out
for factor in np.arange(1.5,.2,-.025):
    layout=arrange(factor)
    if layout:break
print('Atlas density',round(factor,3),flush=True)

npgen=np.random.default_rng(142)
sat=lambda v:np.clip(v,0.,1.)
def noise(w,h,s,sy=None):
    y,x=np.mgrid[:h,:w]
    u=x/s;v=y/(sy or s)
    a=u.astype(int);b=v.astype(int)
    fu=u-a;fv=v-b
    z=npgen.standard_normal((b.max()+2,a.max()+2))
    return (z[b,a]*(1-fu)+z[b,a+1]*fu)*(1-fv)+(z[b+1,a]*(1-fu)+z[b+1,a+1]*fu)*fv
def gravel(w,h,pitch):
    y,x=np.mgrid[:h,:w]/pitch
    x+=noise(w,h,2.8)*.062;y+=noise(w,h,2.6)*.062
    a=np.floor(x).astype(int)+1;b=np.floor(y).astype(int)+1
    tx,ty,col=npgen.random((3,b.max()+3,a.max()+3))
    best=np.full((h,w),20.);other=best.copy();value=best*0
    for i in range(-1,2):
        for j in range(-1,2):
            dx=a+i;dy=b+j
            d=(x+1-dx-tx[dy,dx])**2+(y+1-dy-ty[dy,dx])**2
            other=np.minimum(other,np.maximum(d,best))
            value=np.where(d<best,col[dy,dx],value)
            best=np.minimum(best,d)
    return sat((np.sqrt(other)-np.sqrt(best))*3.4),value

def paint(key,w,h):
    name,kind,seed,_,_=key
    mat,hexcol=pigments[name]
    color=np.array(list(bytes.fromhex(hexcol)),float)
    aw,ah=swatches[key]
    y,x=np.mgrid[:h,:w]+.5
    u=x/w;v=y/h
    ex=np.minimum(x,w-x);ey=np.minimum(y,h-y);e=np.minimum(ex,ey)
    a=u-.5;b=v-.5;rad=np.hypot(a,b)
    tmin=min(w,h)
    grain=npgen.standard_normal((h,w))
    speck=noise(w,h,2.25)
    stain=noise(w,h,8.7)
    mottle=noise(w,h,28)
    runoff=noise(w,h,2.4,23)
    gritty=kind in ['gravel','mesh','floor']
    value=(grain*4.4+speck*4.8+stain*4.6+mottle*4.2+runoff*2.4)*(1.53 if gritty else 1.08)
    height=grain*(.096 if gritty else .021)+speck*.037
    rough=(.89 if gritty else .71 if mat=='Metal' else .79)+stain*.033+speck*.024+grain*.023
    def stroke(d,r=1):return sat(r+.55-np.abs(d))
    def printline(d,width,dark,depth=0.6):
        nonlocal value,height
        m=stroke(d,width)
        value-=dark*m; height-=depth*m
    def stud(cx,cy,r=2.3):
        nonlocal value,height
        dist=np.hypot(cx,cy)
        value+=-56*sat(r+1.4-dist)+68*sat(r-.13-dist)-26*sat(.46*r-dist)
        height+=sat(r+.4-dist)*1.2
    if kind=='mesh':
        # Tensioned fabric, shadow of the wire, sand deposits at grade
        nx=max(2,round(aw/.048));ny=max(2,round(ah/.049))
        ux=u*nx+.018*stain+.062*np.sin(2*pi*v)
        vy=v*ny+.011*stain-.066*np.cos(2*pi*u)
        dx=abs((ux+.5)%1-.5)*w/nx;dy=abs((vy+.5)%1-.5)*h/ny
        frac=np.minimum(dx,dy);grid=stroke(frac,.89)
        value+=5*np.cos(ux*TAU)+3*np.cos(vy*TAU)+runoff*3
        value-=sat(1-v*3.6+stain*.196+grain*.069)*56
        value+=4*(int(seed)-1.5)+7*noise(w,h,14,42)
        value-=sat((runoff+stain*.63-1.2)*.85)*sat(v*3-1.9)*27
        value-=sat(1-ex/11)*20+sat(1-ey/6)*14
        value-=30*stroke(frac,1.44)+11*grid
        value+=stroke(np.minimum(abs((ux+.5+.034)%1-.5)*w/nx,abs((vy+.53)%1-.5)*h/ny),.51)*20
        height+=1.15*grid+.15*np.sin(ux*TAU)
        rough-=grid*.135
        printline(ex-2,1,30)
    elif kind=='gravel':
        relief,tone=gravel(w,h,max(3.7,w/aw*.018))
        value+=relief*40+tone*56-50+grain*8
        value-=27*sat(1-e/6)
        height+=1.55*relief+tone*.52
    elif kind=='floor':
        u1=abs((u*5+.5)%1-.5)*w/5;v1=abs((v*5+.5)%1-.5)*h/5
        printline(np.minimum(u1,v1),.85,36)
        value+=npgen.uniform(-7,7,(5,5))[(v*5).astype(int),(u*5).astype(int)]
        value-=sat((.165-e/w)*18+.152*stain)*47
        value-=sat(1.-abs(rad-.261)*18)*40
        if name=='stone':
            value-=sat((np.abs(a)+np.abs(b)-.67)*13+.12*stain)*21
        else:
            value+=19*stain+grain*4+12
            value-=sat(1-rad*2.2+.21*mottle)*45
        value-=sat(.8*runoff+.6*stain-1.3)*23
        value-=sat(3*stain+speck-3.4)*23
    elif kind=='cap':
        # Shallow stamp on the flat sheet and countersunk corner screws.
        printline(e-.051*tmin,1.06,28,.62)
        value+=stroke(e-.066*tmin,.82)*16
        value-=sat(1-e/(.118*tmin))*25
        stud(ex-.112*w,ey-.112*h,tmin*.016)
        for fr in [.29,.50]:
            band=stroke(ex-fr*w,.033*tmin)*sat(ey-.245*h)
            value+=band*10
            height+=band*.32
        value-=stroke(ey-.097*h,.018*h)*stroke(ex-.5*w,.061*w)*63
    elif kind=='long':
        if h>w:
            x,y=y,x
            w,h=h,w
            u,v=v,u
            ex,ey=ey,ex
        # Shallow longitudinal folds, access seams and studs in the casing.
        val=abs((u*4+.5)%1-.5)*w/4
        printline(ey-5,1.1,34,.62)
        mask=sat((ex-.04*w)*.5)
        for k in (.19,.29):
            d=ey-h*k
            value+=(stroke(d,1)*(-23 if k<.23 else 14))*mask
            height+=sat(1-abs(d)/4)*.55*mask
        inset=np.maximum(.39*h-ey,val-.09*w)
        printline(inset,.77,24,.38)
        printline(val,.97,34,.53)
        stud(val-.014*w,ey-9,2.1)
        value-=sat(1-ey/15)*29
        value-=sat((runoff*.65+stain*.68-.95)*1.25)*sat((v-.42)*4.2)*25
        value+=sat(1-abs(b)*3)*6
        value-=sat(1-val/(.025*w))*18
        value-=stroke(val-w*.041,1.4)*stroke(ey-h*.152,h*.062)*68

    elif kind=='hatch':
        border=np.minimum(e,(ex+ey-.126*tmin)*.707)
        printline(border-4.1,1.08,48,1.1)
        value+=stroke(border-6,1)*17
        value-=sat(1-border/13)*14
        value-=sat((runoff*.57+stain*.62-.75)*2)*sat((v-.51)*3.2)*32
        stud(ex-9,ey-8,2)
        if max(w,h)>tmin*2:
            xx,yy=(x,y) if h>w else (y,x)
            d=np.minimum(xx,tmin-xx)
            span=max(w,h)
            val=abs((yy/span*4+.5)%1-.5)*span/4
            for index in [0,1]:
                ridge=np.minimum(yy-.081*span,span*.919-yy)
                bar=stroke(d-(.265+index*.065)*tmin,2.6)*sat(ridge)
                value+=bar*(10 if index==0 else -8)
                height+=bar*.59
            printline(val+.0,.93,27,.44)
            stud(d-10,val-6,1.7)
    elif kind=='rail':
        xx,yy=(x,y) if h>w else (y,x)
        d=np.minimum(xx,tmin-xx)
        pitch=max(w,h)/(4 if h>w else 6)
        val=abs(yy%pitch-pitch*.5)
        printline(d-3,.8,26)
        stud(d-tmin*.28,val,1.85)
        if name==T:
            value-=stroke(d-.39*tmin,1)*14
    elif kind=='ribs':
        r=x/w*max(3,round(aw/.051))
        relief=sat((abs((r+.5)%1-.5)-.205)*9)
        value+=relief*31-18
        printline(ey-2,1,30)
        height+=relief*1.32
    elif kind=='array':
        nx,ny=(8,4) if name=='sensor' else (4,3)
        cells=npgen.uniform(-6,4,(ny,nx))
        value+=cells[(v*ny).astype(int),(u*nx).astype(int)]
        for m,wide,dk in [(1,1.05,65),(6,.51,22)]:
            dx=abs((u*nx*m+.5)%1-.5)*w/(nx*m);dy=abs((v*ny*m+.5)%1-.5)*h/(ny*m)
            printline(np.minimum(dx,dy),wide,dk,.65/m)
        value-=sat(1-e/12)*39
    elif kind in ['deck','hub']:
        for r in [.21,.356,.46]:
            printline((rad-r)*tmin,.95,35,.65)
        printline(np.sin(np.arctan2(b,a)*6)*rad*tmin/6,.71,19)
        if kind=='hub':value-=sat((.247-rad)*tmin)*31
    elif kind=='fan':
        r=rad*tmin
        blade=(np.arctan2(b,a)*9/TAU+rad)%1
        value+=sat((blade-.45)*3)*32-17
        for rr in [.105,.41,.452]:
            printline((rad-rr)*tmin,1.88,45,.8)
        grid=stroke(np.minimum(abs((x+3)%6-3),abs((y+3)%6-3)),.66)
        value+=28*grid+36*sat((.098-rad)*tmin)
        height+=grid*.62
    elif kind=='vent':
        pitch=h/12
        blades=(y/pitch)%1
        mask=sat(e-9)
        value+=mask*(-71+49*sat((blades-.47)*4));height+=mask*(blades*1.9-1)
        stud(ex-5,ey-6)
    elif kind=='catch':
        printline(e-3,1,29)
        stud(x-w/2,ey-8)
    elif kind=='wood':
        value+=noise(w,h,33,1.15)*11
        stud(ex-6,ey-5,1.4)
    elif kind=='tread':
        value+=stroke(abs((x+y)%7-3.5),.9)*22
    elif kind=='skirt':
        value-=sat(1-v*1.82+stain*.33)*32
        stud(ex-5,y-h/2,1.97)
    if not gritty:
        # Ragged chips expose primer, with a faint light-catching lip.
        worn=sat(.82*grain+1.21*speck+stain*.84+.6*mottle+1.2-e*.48)
        value+=sat(1-e/2.5)*26-worn*47
        height-=worn*.36
        rough+=worn*.102
        value-=sat((speck+stain*.74+grain*.53-2.53)*1.4)*31
        if mat=='Dark':value*=.65
    color=sat((color+value[:,:,None])/255)*255
    if kind=='mesh':
        color=color*(1-grid[:,:,None]*.49)+np.array([97,98,92])*grid[:,:,None]*.49
    return color,height,rough

def png(path,arr):
    def chunk(k,b):return struct.pack('>I',len(b))+k+b+struct.pack('>I',zlib.crc32(k+b))
    h,w,_=arr.shape
    raw=b''.join(b'\0'+row.tobytes() for row in arr[::-1])
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw,5))+chunk(b'IEND',b''))
def bake(folder):
    albedo=np.full((2048,2048,3),105,dtype=np.uint8)
    rough=np.full((2048,2048),.79,dtype=np.float32);relief=np.zeros_like(rough)
    for key,(x,y,w,h) in layout.items():
        color,hei,rou=paint(key,w,h)
        for dest,src in zip([albedo,relief,rough],[color,hei,rou]):
            dest[y-6:y+h+6,x-6:x+w+6]=np.pad(src,((6,6),(6,6))+((0,0),)*(src.ndim-2),mode='edge')
    shrink=lambda a:a.reshape((1024,2,1024,2)).mean(axis=(1,3))
    orm=np.zeros((1024,1024,3),dtype=np.uint8)
    orm[:,:,1]=255*np.clip(shrink(rough),.52,.96)
    orm[:,:,0]=255
    h=shrink(relief)
    dy,dx=np.gradient(h)
    norm=np.stack([-dx,-dy,np.full_like(h,1.42)],axis=-1)
    norm/=np.linalg.norm(norm,axis=2,keepdims=True)
    norm=np.minimum(255,np.round(63.75*(norm+1))*2).astype(np.uint8)
    images=[]
    for name,arr in [('Quarry_Albedo',albedo),('Quarry_Roughness',orm),('Quarry_Normal',norm)]:
        path=folder/(name+'.png')
        png(path,arr)
        im=bpy.data.images.load(str(path))
        if name!='Quarry_Albedo':im.colorspace_settings.name='Non-Color'
        images.append(im)
    return images

def finishes(images):
    output={}
    for name in MATN:
        m=bpy.data.materials.new(name);m.use_nodes=True
        graph=m.node_tree;n=graph.nodes
        p=n.get('Principled BSDF')
        link=graph.links.new
        def add(typ,x,y,image=None):
            a=n.new('ShaderNode'+typ);a.location=(x,y)
            if image:a.image=image
            return a
        c=add('TexImage',-760,270,images[0])
        r=add('TexImage',-760,-70,images[1])
        normal=add('TexImage',-760,-410,images[2])
        nn=add('NormalMap',-343,-444)
        channels=add('SeparateColor',-342,-106)
        link(c.outputs['Color'],p.inputs['Base Color'])
        link(r.outputs['Color'],channels.inputs[0])
        link(channels.outputs[1],p.inputs['Roughness'])
        link(channels.outputs[2],p.inputs['Metallic'])
        link(normal.outputs['Color'],nn.inputs['Color'])
        link(nn.outputs['Normal'],p.inputs['Normal'])
        output[name]=m
    return output

def export(folder):
    out=bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',
        export_apply=True,export_yup=True,export_materials='EXPORT',
        export_texcoords=True,export_normals=True,export_tangents=True,
        export_animations=False,export_cameras=False,export_lights=False,
        export_image_format='JPEG',export_jpeg_quality=91,export_image_quality=91,
        use_selection=False,use_visible=False,use_renderable=False)
    assert 'FINISHED' in out
    data=GLB.read_bytes()
    nj,=struct.unpack_from('<I',data,12)
    info=json.loads(data[20:20+nj])
    # Exporter creates a texture reference per material even when all five
    # shaders share one sampler and UV set. Merge identical references.
    textures=[]
    for mat in info['materials']:
        pbr=mat['pbrMetallicRoughness']
        for slot in (mat['normalTexture'],pbr['baseColorTexture'],pbr['metallicRoughnessTexture']):
            tex=info['textures'][slot['index']]
            if tex not in textures:textures.append(tex)
            slot['index']=textures.index(tex)
    info['textures']=textures
    # Blender's JPEG override also transcodes normals. Reinsert the lossless
    # tangent map, preserving all view indices and their four-byte alignment.
    normal=next(t for t in info['images'] if t['name']=='Quarry_Normal')
    normal['mimeType']='image/png'
    raw=data[28+nj:]
    binary=bytearray()
    for i,view in enumerate(info['bufferViews']):
        begin=view.get('byteOffset',0)
        span=raw[begin:begin+view['byteLength']]
        if i==normal['bufferView']:span=(folder/'Quarry_Normal.png').read_bytes()
        view['byteOffset']=len(binary);view['byteLength']=len(span)
        binary.extend(span);binary.extend(bytes((-len(span))%4))
    info['buffers'][0]['byteLength']=len(binary)
    js=json.dumps(info,separators=(',',':')).encode()
    js+=b' '*((-len(js))%4)
    size=28+len(js)+len(binary)
    GLB.write_bytes(struct.pack('<4sIII4s',b'glTF',2,size,len(js),b'JSON')+js+struct.pack('<I4s',len(binary),b'BIN\0')+binary)
    print('GLB',size,'bytes')
    for im in info.get('images',[]):print(im,info['bufferViews'][im['bufferView']]['byteLength'])
    print('Shared samplers and texture slots',info['textures'],flush=True)
    return info

def studio(draft=False):
    scene.render.engine='CYCLES'
    scene.cycles.samples=6 if draft else 16
    scene.cycles.max_bounces=3
    scene.cycles.diffuse_bounces=2
    scene.cycles.use_denoising=True
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.028
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.color_depth='8'
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=-.42
    world=bpy.data.worlds.new('Dry sky');scene.world=world
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.795,.888,1.,1);bg.inputs[1].default_value=.74
    def aim(o,target):
        o.rotation_euler=(V(target)-o.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.light_add(type='SUN',location=(5.7,.45,8.15))
    sun=bpy.context.object;aim(sun,(0,0,0))
    sun.data.color=(1,.932,.827);sun.data.energy=3.8;sun.data.angle=deg(1.35)
    bpy.ops.mesh.primitive_plane_add(size=50,location=(0,0,-.001))
    ground=bpy.context.object
    mat=bpy.data.materials.new('Render ground');mat.use_nodes=True
    ground.data.materials.append(mat)
    nt=mat.node_tree;new=nt.nodes.new;link=nt.links.new
    tex=new('ShaderNodeTexCoord')
    def noise_node(size,detail,rough):
        n=new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=size;n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        link(tex.outputs['Object'],n.inputs['Vector'])
        return n.outputs[0]
    def mix(a,b,fac):
        n=new('ShaderNodeMixRGB');n.inputs[0].default_value=fac
        link(a,n.inputs[1]);link(b,n.inputs[2])
        return n.outputs[0]
    grain=noise_node(114,4,.61);soil=noise_node(15.3,7,.72)
    patch=noise_node(2.82,6,.68)
    # Fine grains, larger mottled patches, and scattered sunken pebbles.
    gravel=new('ShaderNodeTexVoronoi')
    gravel.voronoi_dimensions='2D'
    gravel.inputs['Scale'].default_value=69
    link(tex.outputs['Object'],gravel.inputs['Vector'])
    small=new('ShaderNodeMapRange')
    small.inputs['From Min'].default_value=.095
    small.inputs['From Max'].default_value=.246
    link(gravel.outputs['Distance'],small.inputs['Value'])
    combined=mix(mix(mix(patch,soil,.53),grain,.455),small.outputs['Result'],.097)
    ramp=new('ShaderNodeValToRGB')
    stops=ramp.color_ramp.elements
    stops[0].position=.346;stops[0].color=(.052,.032,.022,1)
    stops[1].position=.714;stops[1].color=(.474,.359,.207,1)
    stops.new(.540).color=(.186,.127,.072,1)
    link(combined,ramp.inputs[0])
    p=nt.nodes.get('Principled BSDF')
    link(ramp.outputs[0],p.inputs['Base Color'])
    p.inputs['Roughness'].default_value=.96
    bump=new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.74;bump.inputs['Distance'].default_value=.016
    link(mix(mix(soil,grain,.68),small.outputs['Result'],.127),bump.inputs['Height']);link(bump.outputs[0],p.inputs['Normal'])
    bpy.ops.object.camera_add()
    cam=bpy.context.object;cam.data.type='ORTHO';cam.data.ortho_scale=3.02
    scene.camera=cam
    def position(z):
        a=deg(52);e=deg(50);t=V((0,0,z))
        cam.location=t+V((sin(a)*cos(e),-cos(a)*cos(e),sin(e)))*7.7
        aim(cam,t)
    return position

def render(folder,objects):
    draft='--draft' in sys.argv
    pos=studio(draft)
    def shot(name,res,vis,z):
        pos(z)
        for k,o in objects.items():o.hide_render=k not in vis
        scene.render.resolution_x=res;scene.render.resolution_y=res
        scene.render.filepath=str(HERE/name)
        bpy.ops.render.render(write_still=True)
    shot('preview.png',898 if draft else 1280,['Base','Turret','Gun','Masts'],.155)
    if '--one' in sys.argv:return
    scene.cycles.samples=6 if draft else 10
    n=616 if draft else 896
    imgs=[]
    for state in ('Scaffold','Rubble'):
        file=folder/(state+'.png')
        shot(file,n,[state],.155)
        im=bpy.data.images.load(str(file)); im.colorspace_settings.name='Non-Color'
        pixels=np.empty(n*n*4,dtype='f')
        im.pixels.foreach_get(pixels)
        imgs.append(pixels.reshape((n,n,4))[:,:,:3])
    png(HERE/'preview-states.png',np.round(np.concatenate(imgs,axis=1)*255).astype('uint8'))

def write_notes(totals, fraction):
    """Document the actual re-import, including state-specific material bindings."""
    rows=[]
    heights={}
    for name in ('MissileBattery','Base','Turret','Gun','Masts','Scaffold','Rubble'):
        obj=scene.objects[name]
        parent=obj.parent.name if obj.parent else '—'
        slots=', '.join(m.name for m in obj.data.materials) if obj.type=='MESH' else '—'
        if obj.type=='MESH':
            heights[name]=max((obj.matrix_world@v.co).z for v in obj.data.vertices)
        rows.append(f'| {name} | {parent} | {totals[name]:,} | {slots} |')
    total=sum(totals.values())
    intact=total-totals['Scaffold']-totals['Rubble']
    size=GLB.stat().st_size
    (HERE/'NOTES.md').write_text(f"""# USA Missile Battery

The intact model uses **{intact:,} triangles**. The GLB includes {totals['Scaffold']:,} for construction and {totals['Rubble']:,} for destruction, bringing the total to **{total:,} triangles**. The file is **{size:,} bytes** ({size/1e6:.3f} MB).

## Dimensions and orientation

One Blender unit equals one game tile. All three states occupy 2.000 × 2.000 tiles, centred at the ground origin. In Blender, X and Y each span −1 to +1 and Z spans 0 to {heights['Masts']:.3f}. The intact launcher reaches {heights['Gun']:.3f} tiles. The barrier baskets stand about 0.41 to 0.48 tiles high. Scaffold reaches {heights['Scaffold']:.3f} and Rubble reaches {heights['Rubble']:.4f} tiles.

The front is −Y in Blender and +Z in the Y-up GLB. Four 0.170 × 0.170 × 0.997 canisters sit in two rows, with thin end flanges and flat inset closures. The stationary base ring is 1.040 tiles across. Its rotating deck spans 0.950 tiles.

| Pivot | Blender world XYZ | glTF world XYZ | Axis |
| --- | --- | --- | --- |
| MissileBattery | (0, 0, 0) | (0, 0, 0) | Ground centre |
| Turret | (0, −0.024, 0) | (0, 0, 0.024) | Yaw around Blender Z or glTF Y |
| Gun | (0, −0.024, 0.730) | (0, 0.730, 0.024) | Pitch around local X |

Gun has a local glTF translation of (0, 0.730, 0) under Turret. Its rest rotation is −20° around X, placing the front 20° above horizontal. The file has no animation, cameras or lights.

## Re-imported nodes

| Object | Parent | Triangles | Materials |
| --- | --- | ---: | --- |
{chr(10).join(rows)}

Show Base, Turret, Gun and Masts together for the finished building. Show Scaffold alone during construction or Rubble alone after destruction. Generic glTF viewers can display all three states together until the application sets visibility.

## Surface and previews

One UV set uses a shared atlas. Related surfaces reuse texture regions. The script bakes the panel seams, wire mesh, gravel, wear and dust directly in texture space. It packs a 2048 × 2048 JPEG base colour, a 1024 × 1024 JPEG with roughness in green and metallic in blue, and a 1024 × 1024 tangent-space PNG normal map. TeamColor uses #9A9A9A before wear. Its exposed area is approximately {fraction*100:.2f}% of the intact model in a 768 × 768 vertical ray sample.

Both previews use the imported GLB and a 50° downward orthographic camera with a warm sun. The sandy ground is render-only. The left side of preview-states.png shows construction and the right shows destruction.

## Rebuild and verify

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_missile-battery.py
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_missile-battery.py -- --check
```

The first command rebuilds all outputs. The second imports the saved GLB in a clean session and checks its hierarchy, pivots, bounds, triangle budget, UVs, materials, texture sizes and file size. The texture bake succeeded. No requested deliverable was omitted. In-game tinting and visibility switching remain untested in the game engine.
""",encoding='utf-8')


def main():
    global scene
    with tempfile.TemporaryDirectory(prefix='.quarry-',dir=HERE) as td:
        folder=Path(td)
        mats=finishes(bake(folder))
        root=bpy.data.objects.new('MissileBattery',None);scene.collection.objects.link(root)
        objects={}
        for model in models:
            parent=root;offset=(0,0,0);r=(0,0,0)
            if model==tur:offset=(X,Y,0)
            if model==gun:
                parent=objects['Turret'];offset=(0,0,H);r=(deg(-20),0,0)
            objects[model.name]=model.output(layout,mats,parent,offset,r)
        bpy.context.view_layer.update()
        export(folder)
        # Preview the imported asset so that the image compression, tangents
        # and rest transform are exactly the ones supplied to the game.
        totals,fraction=report()
        scene=bpy.context.scene
        objects={name:scene.objects[name] for name in objects}
        if '--no-render' not in sys.argv:render(folder,objects)
        if '--draft' not in sys.argv:write_notes(totals,fraction)

if __name__=='__main__':main()
