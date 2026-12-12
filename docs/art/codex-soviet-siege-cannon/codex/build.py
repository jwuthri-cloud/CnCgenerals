"""SovietSiegeCannon • offline Blender 5.3 build. Run with blender -b --factory-startup --python build.py"""
import bpy, os, sys, random, json, struct, time
from math import sin,cos,pi,radians
from mathutils import Vector as V, Matrix as M
from collections import Counter
from pathlib import Path
HOME=Path(__file__).resolve().parent
os.chdir(HOME)
START=time.monotonic()
# World pivots shared by the model and the round-trip tests (Blender tiles).
DECK=V((0,.385,.355))
PITCH=V((0,.475,1.21))
STACK=V((-1.425,1.618,1.49))
LENGTH=2.90
ELEVATION=radians(35)
def log(*args):print('[%6.2fs]'%(time.monotonic()-START),*args,flush=True)
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
reset()
# Measure the first surface seen by an orthographic overhead ray, including overlap.
def coverage(obs,n=384):
    from mathutils.bvhtree import BVHTree
    v=[];faces=[];ids=[]
    for o in obs:
        b=len(v)
        v.extend(o.matrix_world@pt.co for pt in o.data.vertices)
        for f in o.data.polygons:
            faces.append(tuple(b+i for i in f.vertices))
            ids.append(o.material_slots[f.material_index].material.name)
    bvh=BVHTree.FromPolygons(v,faces)
    hit=Counter()
    for j in range(n):
        for i in range(n):
            idx=bvh.ray_cast(((i+.5)*4/n-2,(j+.5)*4/n-2,3.2),(0,0,-1))[2]
            if idx is not None:hit[ids[idx]]+=1
    return round(hit['TeamColor']/sum(hit.values())*100,3)
def verify():
    """Run in an empty file, solely on exported glTF data."""
    path=HOME/'siege-cannon.glb'
    data=path.read_bytes()
    assert data[:4]==b'glTF' and len(data)==struct.unpack_from('<I',data,8)[0]
    size=struct.unpack_from('<I',data,12)[0]
    gltf=json.loads(data[20:20+size])
    log('GLB bytes',len(data))
    log('images',[(m['name'],m['mimeType'],gltf['bufferViews'][m['bufferView']]['byteLength']) for m in gltf['images']])
    log('glTF materials',[(m['name'],m['pbrMetallicRoughness'].get('baseColorTexture'),m['pbrMetallicRoughness'].get('metallicRoughnessTexture')) for m in gltf['materials']])
    actual={}
    for node in gltf['nodes']:
        actual[node['name']]=sum(gltf['accessors'][p['indices']]['count']//3 for p in gltf['meshes'][node['mesh']]['primitives']) if 'mesh' in node else 0
    log('glTF triangle count',actual,sum(actual.values()))
    bpy.ops.import_scene.gltf(filepath=str(path),merge_vertices=False)
    bpy.context.view_layer.update()
    obs={o.name:o for o in bpy.context.scene.objects}
    root='SovietSiegeCannon'
    parents={root:None,'Building':root,'Turret':'Building','Gun':'Turret','Hoist':'Building','Smoke':'Building','Scaffold':root,'Rubble':root}
    def xyz(v):return tuple(round(e,6)+0. for e in v)
    def point(v):return '('+', '.join(f'{q:.6f}'.rstrip('0').rstrip('.') for q in xyz(v))+')'
    def glpoint(v):return point((v.x,v.z,-v.y))
    def ntri(o):return len(o.data.loop_triangles) if o.type=='MESH' else 0
    lines=[]
    for name,o in obs.items():
        par=o.parent.name if o.parent else None
        loc=o.matrix_world.translation
        mats=[m.material.name for m in o.material_slots] if o.type=='MESH' else []
        log(o.name,'parent',par,'triangles',ntri(o),'origin world',point(loc),'local',point(o.location),'materials',mats)
        assert ntri(o)==actual[name]
        if o.type=='MESH':assert len(o.data.uv_layers)==1
        lines.append((name,par,ntri(o),point(loc),glpoint(loc)))
    allparts=[o for o in obs.values() if o.type=='MESH']
    finished=[o for o in allparts if o.name not in ['Scaffold','Rubble']]
    def bbox(meshes):
        v=[o.matrix_world@e.co for o in meshes for e in o.data.vertices]
        return [V([fn(p[i] for p in v) for i in range(3)]) for fn in (min,max)]
    lo,hi=bbox(finished)
    all_lo,all_hi=bbox(allparts)
    total=sum(ntri(o) for o in allparts)
    count=sum(ntri(o) for o in finished)
    dims=hi-lo
    share=coverage(finished,640)
    log('all nodes',total,point(all_lo),point(all_hi))
    log('finished',count,point(lo),point(hi),'size',point(dims))
    log('TeamColor overhead %',share)
    imgs={tuple(i.size) for i in bpy.data.images if i.type=='IMAGE'}
    log('embedded image sizes',imgs)
    checkmats={m['name'] for m in gltf['materials']}
    assert all(o.parent.name==parents[k] if o.parent else not parents[k] for k,o in obs.items())
    assert set(obs)==set(parents)==set(actual)
    assert not any(gltf.get(k) for k in ['animations','cameras','skins','lights'])
    assert 12000<=total<=20000 and len(data)<5000000
    assert checkmats=={'TeamColor','Concrete','Steel','Dark','Earth','Glass'}
    assert len(gltf['images'])==2 and all(i['mimeType']=='image/jpeg' for i in gltf['images'])
    assert {(2048,2048),(1024,1024)}<=imgs
    assert all('TEXCOORD_0' in prim['attributes'] for mesh in gltf['meshes'] for prim in mesh['primitives'])
    assert (all_lo-lo).length<1e-5 and (all_hi-hi).length<1e-5
    assert (lo-V((-2,-2,0))).length<1e-5 and abs(hi.x-2)+abs(hi.y-2)<1e-5 and hi.z<=3
    assert 8<=share<=12
    assert obs['Smoke'].type=='EMPTY' and obs[root].type=='EMPTY'
    pivots={'Turret':DECK,'Gun':PITCH,'Smoke':STACK,'Hoist':V((1.137,.395,.133))}
    for name,obj in obs.items():
        assert (obj.matrix_world.translation-pivots.get(name,V((0,0,0)))).length<1e-5, name
    # Independently find the top of the chimney in the re-imported annex.
    building=obs['Building']
    stack_pts=[building.matrix_world@v.co for v in building.data.vertices if v.co.x<-1 and v.co.y>1]
    roof=max(p.z for p in stack_pts)
    rim=[p for p in stack_pts if abs(p.z-roof)<1e-5]
    opening=V([(max(p[i] for p in rim)+min(p[i] for p in rim))*.5 for i in range(3)])
    assert len(rim)>=12 and (opening-obs['Smoke'].matrix_world.translation).length<1e-5
    log('chimney opening centre',point(opening))
    gun=obs['Gun']
    forward=gun.matrix_world.to_3x3()@V((0,-1,0))
    assert (forward-V((0,-cos(radians(35)),sin(radians(35))))).length<1e-5
    assert (gun.matrix_world.to_3x3()@V((1,0,0))-V((1,0,0))).length<1e-5
    log('pitch and front verified, direction',point(forward))
    # The end plane differs from the forwardmost edge of the inclined brake.
    verts=[v.co for v in gun.data.vertices]
    length=max(-v.y for v in verts)
    end=gun.matrix_world@V((0,-length,0))
    neck=[v.x for v in verts if abs(v.y+2.484)<1e-5]
    brake=[v.x for v in verts if -v.y>length-.38]
    diameter=max(neck)-min(neck)
    width=max(brake)-min(brake)
    gmin,gmax=bbox([gun])
    assert 2.7-1e-5<=length<=2.9+1e-5 and abs(length-LENGTH)<1e-5
    assert .16<=diameter<=.2 and width>diameter
    assert -2<=gmin.y<-1.90 and abs(gmax.z-hi.z)<1e-5
    log('Gun bounds',point(gmin),point(gmax),'muzzle centre',point(end))
    log('length, chase diameter, brake width',xyz((length,diameter,width)))
    variants=[]
    for state in ('Scaffold','Rubble'):
        vmin,vmax=bbox([obs[state]])
        log(state,'bounds',point(vmin),point(vmax))
        assert all(lo[i]-1e-5<=vmin[i]<=vmax[i]<=hi[i]+1e-5 for i in range(3))
        variants.append(f'| `{state}` | {point(vmin)} | {point(vmax)} |')
    lines.sort(key=lambda v:list(parents).index(v[0]))
    report=['# Soviet Siege Cannon','',
        f'Blender {bpy.app.version_string} • glTF 2.0 • {len(data):,} bytes ({len(data)/1e6:.2f} MB)  ',
        f'**{total:,} triangles** across all states, including {count:,} in the finished building.','',
        f'The finished model measures **{dims.x:.3f} × {dims.y:.3f} × {dims.z:.5f} tiles** in Blender. One unit equals one tile. The all-state and finished bounds both run from {point(lo)} to {point(hi)}. The root is at ground centre. Front is Blender −Y and glTF +Z.','',
        '## Silhouette at rest','',
        f'The barrel extends **{length:.2f} tiles** from the trunnion to the front face at **35°** elevation. The chase tapers to {diameter:.2f} tiles across before the {width:.3f}-tile-wide slotted brake. The muzzle centre is at {point(end)} in Blender. The forward edge reaches Y {gmin.y:.5f}, leaving {gmin.y+2:.5f} tiles to the front boundary. The highest edge is {3-gmax.z:.5f} tiles below the height limit.','',
        f'The turntable and trunnion sit farther back in the pit. The heavy side plates frame the paired cylinders and rear counterweight. The smaller generator stack reaches Z {opening.z:.2f} at the rear left. The check matched `Smoke` to the centre of the upper rim.','',
        '## Nodes and world-space origins','',
        '| Node | Parent | Triangles | Blender (X, Y, Z) | glTF (X, Y, Z) |',
        '|---|---|---:|---|---|']
    for name,parent,tris,pb,pg in lines:
        report.append(f'| `{name}` | {parent or "—"} | {tris:,} | {pb} | {pg} |')
    report.extend(['',
        '`Turret` turns about its vertical axis. `Gun` has a −35° local X rotation around the trunnion. `Hoist` sits partway up the frame with its pivot at the bottom of travel. `Smoke` is an empty.','',
        '## States','',
        'Show one root child and its descendants at a time. An unfiltered viewer overlays all three. `Scaffold` includes the relocated turntable foundation. In `Rubble`, the broken chase and brake lie across the collapsed front rim, separated from the jagged stump on the fallen mount.','',
        '| State | Minimum in Blender | Maximum in Blender |','|---|---|---|',*variants,'',
        '## Surfaces','',
        'The six materials are '+', '.join('`'+k+'`' for k in sorted(checkmats))+'. They share a single UV layout with embedded JPEG maps for base colour (2048 × 2048) and roughness (1024 × 1024, green channel). The bake includes surface wear, dust, streaks, concrete forms and light ambient occlusion.','',
        f'`TeamColor` occupies **{share:.2f}%** of the visible finished model in a top-down orthographic projection. The estimate uses the first mesh hit in each cell of a 640 × 640 grid, excluding misses. The neutral panels are ready for runtime tinting.','',
        '## Reproduction and checks','',
        'Run these commands in this directory. The second starts a fresh Blender process, checks the GLB and rewrites these notes.','',
        '```sh','/opt/homebrew/bin/blender -b --factory-startup --python build.py','/opt/homebrew/bin/blender -b --factory-startup --python build.py -- --check','```','',
        'Both previews use the same orthographic camera at 50° elevation and 68° from the front. The sun, desert plane and camera exist only for the renders.','',
        'The fresh Blender import passed the geometry, hierarchy, origin, texture, material and file size checks at rest. The game supplies state visibility, movement and smoke. In-game behaviour and clearance through animated poses remain untested.',''])
    (HOME/'NOTES.md').write_text('\n'.join(report),encoding='utf-8')
    log('all checks passed')

if '--check' in sys.argv:
    verify()
    sys.exit(0)

scene=bpy.context.scene
rng=random.Random(2041)
rand=rng.uniform
tau=pi*2
Z=V((0,0,1))
X=V((1,0,0))
Y=V((0,1,0))
I=M.Identity(3)
def rx(a):return M.Rotation(a,3,'X')
def ry(a):return M.Rotation(a,3,'Y')
def rz(a):return M.Rotation(a,3,'Z')
def lin(c):
    if isinstance(c,str):c=tuple(int(c[i:i+2],16)/255 for i in (0,2,4))
    return tuple(x/12.92 if x<=0.04045 else ((x+.055)/1.055)**2.4 for x in c)
# Surface swatches become part of the single colour bake.
C,S,D,E,T,G='Concrete Steel Dark Earth TeamColor Glass'.split()
colors={C:'999383',S:'565c43',D:'34342e',E:'ae8d60',T:'90908c',G:'ecaf55'}
def swatch(m,hex):return (m,lin(hex))
ash=swatch(D,'23221f')
iron=swatch(D,'514f45')
rust=swatch(D,'694938')
olive=swatch(S,'454a35')
khaki=swatch(S,'66684b')
stone=swatch(C,'837e70')
tan=swatch(E,'baa275')
dirt=swatch(E,'987951')
brass=swatch(D,'977143')
wood=swatch(E,'8d724f')
black=swatch(D,'161614')
materials={}
for m in (C,S,D,E,T,G):
    mat=bpy.data.materials.new(m)
    mat.use_nodes=True
    mat.diffuse_color=(*lin(colors[m]),1)
    materials[m]=mat
root='SovietSiegeCannon'
nodes={}
class Part:
    def __init__(self,name,parent=None,p=(0,0,0),angle=0,local=False):
        self.name=name
        self.parent=parent
        self.p=V(p)
        self.angle=angle
        self.offset=V((0,0,0)) if local else self.p
        self.v=[];self.faces=[];self.sw=[];self.smooth=[]
        nodes[name]=self
    def add(self,verts,faces,mats,smooth=None):
        off=len(self.v)
        self.v.extend(V(q)-self.offset for q in verts)
        self.faces.extend(tuple(i+off for i in f) for f in faces)
        value=rand(.93,1.065)
        for mat in mats:
            m,col=(mat,lin(colors[mat])) if isinstance(mat,str) else mat
            self.sw.append((m,tuple(v*value for v in col)))
        self.smooth.extend(smooth or [False]*len(faces))
    def make(self):
        me=None
        if self.v:
            me=bpy.data.meshes.new(self.name)
            # Trim a few outlying soil facets and buried debris to the tile boundary.
            if self in (B,F,L):
                for v in self.v:
                    v.x=min(2,max(-2,v.x))
                    v.y=min(2,max(-2,v.y))
                    v.z=max(v.z,0)
            me.from_pydata(self.v,[],self.faces)
            me.update()
            used=list(dict.fromkeys(m for m,col in self.sw))
            for m in used:me.materials.append(materials[m])
            attr=me.attributes.new('wash','FLOAT_VECTOR','FACE')
            for poly,(mat,col),sm,a in zip(me.polygons,self.sw,self.smooth,attr.data):
                poly.material_index=used.index(mat)
                poly.use_smooth=sm
                a.vector=col
        ob=bpy.data.objects.new(self.name,me)
        scene.collection.objects.link(ob)
        if self.parent:ob.parent=self.parent.ob
        ob.location=self.p-(self.parent.p if self.parent else V((0,0,0)))
        ob.rotation_euler.x=self.angle
        self.ob=ob
    @property
    def tris(self):return sum(len(f)-2 for f in self.faces)
R=Part(root)
B=Part('Building',R)
center=V((DECK.x,DECK.y,0))
U=Part('Turret',B,DECK)
A=Part('Gun',U,PITCH,-ELEVATION,True)
H=Part('Hoist',B,(1.137,.395,.133))
smoke=Part('Smoke',B,STACK)
F=Part('Scaffold',R)
L=Part('Rubble',R)
part=B
origin=V((0,0,0));basis=I
def frame(p=(0,0,0),rot=I):
    global origin,basis
    origin=V(p);basis=rot
def place(v):return origin+basis@V(v)
def shade(m,w):
    k,c=(m,lin(colors[m])) if isinstance(m,str) else m
    return k,tuple(x*w for x in c)
# Each section is a counterclockwise loop viewed down the local Z axis.
def stack(rings,m,rot=I,p=(0,0,0),sides=None,top=None,bottom=True,smooth=(),close=False):
    n=len(rings[0])
    fs=[];ms=[];sm=[]
    for j in range(len(rings)-1+int(close)):
        a=j*n;b=(j+1)%len(rings)*n
        mat=sides[j] if sides else m
        for i in range(n):
            k=(i+1)%n
            fs.append((a+i,a+k,b+k,b+i));ms.append(mat);sm.append(j in smooth)
    if bottom and not close:
        fs.append(tuple(reversed(range(n))));ms.append(m);sm.append(False)
    if top is not False and not close:
        fs.append(tuple(range(n*(len(rings)-1),n*len(rings))));ms.append(top or m);sm.append(False)
    part.add([place(V(p)+rot@V(v)) for ring in rings for v in ring],fs,ms,sm)
def rect(x,y,c=0):
    x*=.5;y*=.5
    if not c:return [(-x,-y),(x,-y),(x,y),(-x,y)]
    c=min(c,x*.96,y*.96)
    return [(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),(x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)]
def prism(poly,z0,z1,m,p=(0,0,0),rot=I,top=None,bottom=True):
    stack([[(x,y,z) for x,y in poly] for z in (z0,z1)],m,rot,p,top=top,bottom=bottom)
def box(p,size,m,cut=0,rot=I,bevel=0,taper=0,top=None,bottom=True):
    w,d,h=size
    prof=[(-h*.5,0)]
    if bevel:prof.append((h*.5-bevel,taper))
    prof.append((h*.5,taper+bevel))
    stack([[(x,y,z) for x,y in rect(w-2*t,d-2*t,cut)] for z,t in prof],m,rot,p,
          [m,shade(m,.78)] if bevel else None,top,bottom)
def lathe(p,profile,m,n=12,rot=I,sides=None,top=None,bottom=True,smooth=True,phase=0,close=False):
    rings=[[(r*cos(phase+tau*i/n),r*sin(phase+tau*i/n),z) for i in range(n)] for z,r in profile]
    sm=[i for i,((z,r),(z2,r2)) in enumerate(zip(profile,profile[1:])) if smooth and abs(z-z2)>1.5*abs(r-r2)]
    stack(rings,m,rot,p,sides,top,bottom,sm,close)
def cyl(p,r,h,m,n=12,rot=I,top=None,bottom=True,smooth=True):
    lathe(p,[(-h/2,r),(h/2,r)],m,n,rot,top=top,bottom=bottom,smooth=smooth)
def orient(d):
    d=V(d).normalized()
    u=(X if abs(d.x)<.92 else Y)
    u=(u-d*u.dot(d)).normalized()
    return M((u,d.cross(u),d)).transposed()
def beam(a,b,w,m,depth=None):
    a,b=V(a),V(b)
    box((a+b)/2,(w,depth or w,(b-a).length),m,rot=orient(b-a))
def rod(a,b,r,m,n=7,ends=False):
    a,b=V(a),V(b)
    cyl((a+b)/2,r,(b-a).length,m,n,orient(b-a),None if ends else False,ends)
def pipe(points,r,m,n=7,ends=False):
    pts=list(map(V,points))
    rings=[]
    old=None
    for i,p in enumerate(pts):
        d=((pts[min(len(pts)-1,i+1)]-p).normalized()+(p-pts[max(i-1,0)]).normalized()).normalized()
        if old is None:old=orient(d)@X
        u=(old-d*old.dot(d)).normalized();old=u
        v=d.cross(u)
        rings.append([p+r*(u*cos(tau*j/n)+v*sin(tau*j/n)) for j in range(n)])
    stack(rings,m,smooth=range(len(pts)-1),top=None if ends else False,bottom=ends)
def handle(x,y,z,w=.135,rot=I):
    pts=[(x1,0,q) for x1,q in ((-w/2,0),(-w/2,.026),(-w/2+.012,.038),(w/2-.012,.038),(w/2,.026),(w/2,0))]
    pipe([V((x,y,z))+rot@V(a) for a in (pts[0],pts[1],pts[4],pts[5])],.009,D,4)
def hatch(x,y,z,w,d):
    box((x,y,z+.015),(w,d,.034),D,.03)
    box((x,y,z+.046),(w-.008,d-.008,.052),S,.028,bevel=.012)
    for i in [-1,1]:box((x+i*w*.33,y+d*.46,z+.065),(.051,.038,.026),iron)
    handle(x,y,z+.068,min(.154,w*.44))
def grill(x,y,z,w,d,k,rot=I):
    for a,b,h,ww,dd,t,m in [(0,0,.009,w,d,.022,olive),(0,0,.022,w-.032,d-.032,.015,ash)]:
        box(V((x,y,z))+rot@V((a,b,h)),(ww,dd,t),m,rot=rot)
    gap=(d-.038)/k
    for i in range(k):
        box(V((x,y,z))+rot@V((0,(i+.5-k/2)*gap,.041)),(w-.048,gap*.62,.024),S,rot=rot@rx(.23))
    for s in [-1,1]:
        box(V((x,y,z))+rot@V((s*w*.39,0,.055)),(.014,d-.01,.016),iron,rot=rot)
def lamp(p,rot=I):
    for a,b,h,ww,dd,t,m in [(0,0,.012,.176,.087,.042,olive),(0,0,.039,.132,.05,.022,G),(0,.045,.037,.182,.018,.068,S)]:
        box(V(p)+rot@V((a,b,h)),(ww,dd,t),m,rot=rot)
    for s in [-1,0,1]:
        box(V(p)+rot@V((s*.048,0,.052)),(.008,.069,.012),D,rot=rot)
def ladder(x,y,z,h,w,n):
    for sign in [-1,1]:
        box((x+sign*w/2,y,z+h*.5),(.025,.025,h),S)
        for q in (.15,.87):box((x+sign*w/2,y+.04,z+q*h),(.025,.096,.029),D)
    for i in range(n):
        box((x,y,z+h*(.5+i)/n),(w,.024,.022),iron)

# Recessed fighting well. The two service bays interrupt the back of the ring.
CY=-.155
def arc(a,r,z):return (r*sin(a),CY-r*cos(a),z)
def wall(i,low,high,r1,r2,m,bevel=.0,gap=.0035,sub=2):
    a=(i-.5)*tau/16+gap;b=(i+.5)*tau/16-gap
    def loop(z,k):
        return [arc(a+(b-a)*j/sub,r2-k,z) for j in range(sub+1)]+[arc(a+(b-a)*j/sub,r1+k,z) for j in reversed(range(sub+1))]
    rings=[loop(low,0)]
    if bevel:rings.append(loop(high-bevel,0))
    rings.append(loop(high,bevel))
    stack(rings,m,sides=[m,shade(m,.87)] if bevel else None,bottom=False)
def pit(finished=True):
    cyl((0,CY,.035),1.496,.07,stone,32,top=shade(stone,.69))
    for i in range(-7,9):
        # The low rear passage replaces the last wall panel behind the deck.
        if abs(i) in [6,7,8] or i==5:continue
        z=.632 if finished else rand(.22,.61)
        wall(i,.006,z,1.327,1.65,C if finished else stone,sub=2 if finished else 1)
        if finished:
            wall(i,.621,.765,1.293,1.696,C,.024)
            # Recessed expansion pads between coping and stem
            wall(i,.593,.628,1.319,1.66,stone,sub=1)
    if finished:
        # inset track and shadow along inside floor
        for radius,wid,z,m in [(1.267,.073,.085,D),(1.245,.021,.102,iron),(1.158,.036,.079,stone)]:
            lathe((0,CY,0),[(.069,radius),(z,radius),(z,radius-wid),(.068,radius-wid)],m,40,top=False,bottom=False)
def berm(full=True):
    n=80 if full else 48
    rows=[]
    for k in range(5 if full else 4):rows.append([])
    for j in range(n):
        a=tau*j/n
        ct=cos(a);st=sin(a)
        end=min(2/max(abs(st),.001),(2+CY*(1 if ct>0 else -1))/max(abs(ct),.001))
        maxr=min(end,1.995+rand(-.057,.102)+.05*cos(a*7))
        if j in [0,n//4,3*n//4]:maxr=end
        ridge=(.34+.06*sin(a*5)+rand(-.05,.045)) if full else .15+rand(-.04,.045)
        if ct<-.56:ridge*=.51
        if full:
            profile=[(maxr,0),(maxr-.048,rand(.024,.082)),(1.62+.52*(maxr-1.62)+rand(-.028,.028),ridge*.64),(1.635+rand(-.026,.017),ridge),(1.529,.012)]
        else:profile=[(maxr,0),(1.735+rand(-.065,.06),ridge*.7),(1.59,ridge),(1.44,.015)]
        for k,(r,z) in enumerate(profile):
            rows[k].append(arc(a,r,z))
    # irregular diagonal facets in packed soil
    vs=sum(rows,[]);faces=[];mats=[]
    for k in range(len(rows)-1):
        for j in range(n):
            x=k*n+j;y=k*n+(j+1)%n
            fs=[(x,y,y+n),(x,y+n,x+n)] if j%2 else [(x,y,x+n),(y,y+n,x+n)]
            faces.extend(fs);mats.extend([shade(E,rand(.89,1.09))]*2)
    part.add(vs,faces,mats,[True]*len(faces))
def bag(p,angle,w=.285,d=.164,h=.119):
    rot=rz(angle)@rx(rand(-.09,.09))@ry(rand(-.06,.06))
    rings=[]
    for z,f in [(-.47,.84),(.02,1),(.45,.82)]:
        rings.append([(x*rand(.965,1.04),y*rand(.94,1.05),z*h+rand(-.008,.008)) for x,y in [(-w*f*.49,-.28*d*f),(-.032*w,-.54*d*f),(.5*w*f,-.35*d*f),(.5*w*f,.32*d*f),(.015*w,.52*d*f),(-.5*w*f,.31*d*f)]])
    mat=shade(tan,rand(.78,1.08))
    stack(rings,mat,rot,p,[shade(mat,.82),mat],bottom=False,smooth=[0,1])
def bags(start,num,z):
    for row in range(2):
        for i in range(num-row):
            a=start+(i+.5*row)*.159
            bag(arc(a,1.775-row*.026,z+row*.097+rand(-.012,.012)),a+rand(-.065,.065))
def rock(x,y,z,s,m=stone):
    loop=[(cos(tau*i/5)*rand(.76,1.17),sin(tau*i/5)*rand(.77,1.25)) for i in range(5)]
    stack([[(x1*s,y1*s,0) for x1,y1 in loop],[(x1*s*.64,y1*s*.61,s*rand(.53,.92)) for x1,y1 in loop]],m,rz(rand(0,tau)),(x,y,z),bottom=False)
berm()
pit()
for start,count,z in [(-1.33,5,.296),(-.37,5,.326),(.89,5,.279),(1.79,3,.299)]:bags(start,count,z)
for i in range(24):
    a=rand(-1.86,1.86);x,y,_=arc(a,rand(1.79,1.975),0)
    s=rand(.026,.077)
    if max(abs(x),abs(y))<1.99-s*1.32:rock(x,y,0,s,dirt if i%4 else stone)
# recessed access, wall boxes, a pipe following the inside of the well
for i in [-3,-1,1,3,-4]:
    a=i*tau/16
    frame(arc(a,1.299,0),rz(a+pi))
    if i in [-1,3]:
        ladder(0,-.05,.105,.734,.224,6)
    else:
        grill(0,0,.351,.344,.252,5,rx(pi/2))
    lamp((.159,0,.546),rx(pi/2))
frame()
for z in [.183,.243]:
    pipe([arc(t*.204,1.289,z) for t in range(-8,6)],.021,olive if z>.2 else D,5)
for i in range(-4,3):
    frame(arc(i*.408,1.296,.211),rz(i*.408))
    box((0,0,0),(.05,.081,.143),iron)
frame()
# Access plates and utility covers on the inside of the annular service path.
for a in [-.84,-.41,0,.41,.84]:
    frame(arc(a,.969,.069),rz(a))
    box((0,0,0),(.327,.264,.021),iron,.028)
    box((0,0,.013),(.303,.238,.018),olive,.024)
    for i in [-1,1]:box((i*.095,0,.023),(.022,.121,.009),ash)
for i in [-4,-2,0,2,4]:
    a=tau*i/16
    frame(arc(a,1.493,.763),rz(a))
    # low, dark recessed sockets in the coping
    for u in [-.149,.149]:
        cyl((u,0,0),.029,.009,iron,7,bottom=False,top=ash)
frame()
log('well',B.tris)
# Generator annex, set into the left shoulder of the well
def annex(x,w,d,h):
    y=1.96-d/2
    box((x,y,(h-.115)/2),(w,d,h-.115),C,.083,taper=.072)
    box((x,y,h-.139),(w-.072,d-.073,.049),stone,.06)
    box((x,y,h-.063),(w+.014,d+.014,.126),C,.083,bevel=.023)
annex(-1.386,1.139,1.014,.854)
grill(-1.375,1.00,.475,.741,.367,7,rx(pi/2))
grill(-1.914,1.485,.442,.626,.369,7,rz(-pi/2)@rx(pi/2))
grill(-1.075,1.417,.854,.237,.658,10)
hatch(-1.745,1.624,.854,.263,.405)
# stack flares at the cast base and terminates in an open, soot-dark rim
frame((STACK.x,STACK.y,0))
lathe((0,0,0),[(.846,.181),(.901,.181),(.922,.163),(.922,.127),(.982,.099),
                (1.067,.079),(1.343,.075),(1.392,.084),(1.461,.084),(1.465,.091),
                (STACK.z,.091),(STACK.z,.065),(1.464,.061),(1.354,.06)],
      S,12,sides=[stone,C,D,olive,S,S,olive,iron,ash,ash,D,black,black],bottom=False,top=black)
for z,r,h,m in [(1.03,.102,.041,iron),(1.166,.088,.033,T),(1.33,.088,.033,T),(1.411,.092,.022,ash)]:
    lathe((0,0,0),[(z-h/2,r-.016),(z-h/2,r),(z+h/2,r),(z+h/2,r-.016)],m,12,bottom=False,top=False)
for s in [-1,1]:
    pipe([(s*.085,-.307,.837),(s*.085,-.307,.969),(s*.076,-.268,1.012),(s*.044,-.064,1.016)],.032,S,6)
    cyl((s*.085,-.307,.875),.045,.04,iron,8,bottom=False)
frame()
ladder(-1.799,.908,.264,.689,.171,5)
lamp((-1.23,.955,.738),rx(pi/2))
# Sunken access passage between the two blocks
box((0,1.671,.22),(1.792,.614,.44),stone,.088,taper=.06)
box((0,1.304,.032),(1.68,.353,.064),stone,bottom=False)
box((0,1.719,.457),(1.731,.562,.104),C,.065,bevel=.015)
for s in [-1,1]:
    grill(.437*s,1.757,.509,.531,.264,5)
for z in [.603,.72]:
    beam((-.879,1.922,z),(.803,1.922,z),.024,S)
for x in [-.82,-.38,.06,.5,.787]:
    box((x,1.92,.612),(.026,.026,.236),S)
log('generator',B.tris)
# Low magazine. Pierced-looking front with two stepped, recessed blast leaves.
annex(1.329,1.242,.977,.874)
box((1.306,1.001,.404),(.951,.142,.799),stone,.024)
box((1.306,.925,.371),(.801,.057,.702),ash)
for s in [-1,1]:
    x=1.306+s*.189
    box((x,.88,.37),(.365,.658,.092),olive,.024,rx(pi/2),bevel=.012)
    for h in [.21,.51]:
        box((x,.824,h),(.314,.222,.041),S,.022,rx(pi/2))
        box((x+s*.169,.811,h),(.083,.055,.079),iron)
    box((1.306+s*.472,.908,.365),(.151,.224,.73),C,.021)
box((1.306,.868,.782),(1.146,.266,.139),C,.035,bevel=.014)
lamp((1.306,.73,.786),rx(pi/2))
ladder(1.848,.89,.14,.784,.161,6)
# Faceted packed-earth cap bounded by exposed concrete curb
for x in [.792,1.865]:
    box((x,1.47,.91),(.071,.848,.093),stone,.019)
stack([[(x,y,.866) for x,y in rect(1.054,.847,.096)],[(x,y,rand(.946,.993)) for x,y in rect(.884,.697,.111)],
       [(x+.031,y+.025,rand(.979,.999)) for x,y in rect(.586,.416,.123)]],E,p=(1.33,1.487,0),bottom=False)
hatch(1.50,1.59,.971,.402,.328)
grill(1.921,1.512,.418,.507,.279,6,rz(pi/2)@rx(pi/2))
# Continuous spur descending into the well, flanged cart, two vaulted shell shapes
box((1.32,.555,.079),(.758,1.005,.158),stone,.026)
for y in [.112,.263,.414,.565,.716,.867]:
    box((1.332,y,.165),(.624,.06,.051),olive)
for x in [1.16,1.508]:
    box((x,.481,.213),(.04,.853,.062),iron)
for x in [1.181,1.523]:
    for y in [.342,.65]:cyl((x,y,.273),.071,.069,D,8,ry(pi/2))
box((1.352,.506,.359),(.594,.508,.105),olive,.033,bevel=.013)
def shell(x,y,z,r=1.0):
    lathe((x,y,z),[(a*r,b*r) for a,b in [(0,.107),(.043,.107),(.054,.102),(.278,.102),(.353,.092),(.452,.061),(.512,.023),(.527,.018)]],
          S,12,sides=[brass,iron,khaki,S,olive,olive,iron],top=D,bottom=False)
    cyl((x,y,z+.095*r),.105*r,.026*r,brass,12,bottom=False)
for x in [1.22,1.49]:shell(x,.502,.408,1.055)
for y in [.321,.684]:
    for x in [1.117,1.587]:box((x,y,.479),(.031,.031,.182),D)
    box((1.352,y,.57),(.511,.032,.04),S)
# Hoist frame, standing beside the breech. The carriage can rise as a single node.
for y in [.205,.697]:
    box((.972,y,.717),(.096,.079,1.293),olive)
    box((1.018,y,.735),(.022,.039,1.24),iron)
    box((.972,y,.227),(.164,.149,.253),S)
box((.974,.448,1.382),(.149,.623,.116),S,.025)
for y in [.245,.638]:
    cyl((.986,y,1.445),.075,.118,D,10,ry(pi/2))
    rod((1.056,y,.256),(1.056,y,1.42),.012,iron,5)
part=H
box((1.127,.433,1.137),(.325,.548,.087),olive,.028)
for y in [.241,.638]:
    box((1.121,y,1.206),(.365,.082,.134),S,.02)
    box((1.145,y,1.274),(.171,.084,.025),D)
for x in [1.031,1.256]:box((x,.434,1.235),(.033,.529,.04),iron)
log('building',B.tris,'hoist',H.tris)

# Rotating platform. Stepped steel rim and cut-back deck over the dark race.
part=U
frame(center)
lathe((0,0,0),[(.067,.822),(.197,.871),(.228,.929),(.268,.929),(.268,.88),(.351,.88),(.351,.959),(.444,.959),(.473,.919)],
      olive,24,sides=[D,iron,olive,D,D,ash,olive,S],bottom=False,top=T)
for i in range(16):
    a=tau*i/16
    frame(center,rz(a))
    box((0,-.916,.352),(.079,.029,.119),iron)
    cyl((0,-.867,.482),.026,.023,D,5,smooth=False,bottom=False)
frame(center)
box((0,.013,.521),(1.496,1.245,.131),olive,.208,bevel=.026)
box((0,-.271,.616),(1.176,.75,.134),S,.115,bevel=.024)
grill(0,-.492,.683,.675,.223,5)
# Angular cast cheek shields. Polygon profile in local YZ.
yz=M(((0,0,1),(1,0,0),(0,1,0)))
cheek=[(-.665,.541),(.606,.541),(.606,.91),(.397,1.27),(.198,1.443),(-.127,1.443),(-.348,1.292),(-.665,.777)]
for s in [-1,1]:
    frame(center)
    prism(cheek,-.135,.135,olive,(s*.574,0,0),yz)
    # Inclined shoulders in front and stepped protective bolsters
    box((s*.608,-.475,1.021),(.351,.688,.164),T,.043,rx(1.031),.023,bottom=False)
    box((s*.612,-.145,1.387),(.352,.334,.166),T,.041,rx(.513),.023,bottom=False)
    box((s*.611,.177,1.448),(.348,.349,.142),T,.04,bevel=.021,bottom=False)
    box((s*.603,.456,1.29),(.329,.344,.152),T,.036,rx(-.776),.02,bottom=False)
    # apron and side armour
    cheekplate=[(-.546,.605),(.492,.605),(.492,.824),(.281,1.122),(-.211,1.122),(-.546,.85)]
    prism(cheekplate,-.048,.048,T,(s*.731,0,0),yz)
    for y in [-.365,-.081,.217]:
        box((s*.79,y,.755),(.239,.222,.057),S,.018,yz,bevel=.012)
    # trunnion boss, shallow annular recess and hex bolts
    frame((s*.701,PITCH.y,PITCH.z),ry(s*pi/2))
    lathe((0,0,0),[(0,.266),(.096,.266),(.118,.247),(.118,.204),(.147,.204),(.165,.183)],D,16,
          sides=[olive,iron,D,S,S],top=olive,bottom=False)
    cyl((0,0,.176),.105,.039,iron,10,bottom=False)
    for j in range(6):
        a=tau*j/6
        cyl((.148*sin(a),.148*cos(a),.174),.019,.023,D,6,bottom=False,smooth=False)
    frame(center)
    for y,z in [(-.666,.873),(-.445,1.243)]:
        for dx in [-.092,.092]:
            cyl((s*.612+dx,y,z),.019,.031,iron,6,rx(1.031),bottom=False,smooth=False)
    pipe([(s*.762,-.316,.497),(s*.85,-.375,.661),(s*.854,-.317,.932),(s*.821,-.223,1.094),(s*.768,-.09,1.155)],.032,D,7)
    box((s*.478,-.65,.672),(.298,.179,.241),olive,.036,bevel=.019)
    lamp((s*.478,-.74,.697),rx(pi/2))
frame()
log('turret',U.tris)
# Elevating assembly made in pitch-local coordinates, forward is -Y.
part=A
forward=rx(pi/2)
# A broad casting between the trunnions, with a dropped, armoured tail.
box((0,.151,.014),(.846,.716,.698),olive,.098,forward,bevel=.039)
box((0,.015,.024),(.87,.733,.318),T,.084,forward,bevel=.026,bottom=False)
# The lower edge sweeps up over the deck at the back.
tail=[(.395,-.276),(.655,-.276),(.987,-.102),(1.031,.264),(.943,.408),(.513,.408),(.395,.296)]
prism(tail,-.428,.428,D,rot=yz)
for s in [-1,1]:
    prism([(.527,-.154),(.699,-.184),(.984,-.05),(1.05,.286),(.945,.444),(.57,.444)],
          -.088,.088,S,(s*.424,0,0),yz)
    box((s*.441,.739,.454),(.146,.369,.06),iron,.018,bevel=.011,bottom=False)
    for y in (.681,.864):
        box((s*.508,y,.166),(.043,.067,.536),olive,rot=rx(-.145))
    cyl((s*.435,0,0),.183,.169,iron,12,ry(pi/2),top=False,bottom=False)
box((0,.786,.28),(.792,.534,.414),S,.067,bevel=.033,bottom=False)
box((0,.534,.402),(.818,.113,.176),T,.025,bevel=.015,bottom=False)
grill(0,.814,.486,.582,.294,5)
hatch(0,.285,.368,.434,.273)

# A compact, stepped jacket leaves most of the silhouette to the tapered chase.
profile=[(.129,.289),(.198,.252),(.564,.236),(.607,.197),(.81,.187),
         (.858,.145),(.948,.135),(.987,.119),(1.736,.104),(2.484,.09),(2.504,.105),(2.547,.105)]
lathe((0,0,0),profile,S,16,forward,[iron,S,olive,khaki,iron,S,olive,S,S,iron,D],top=False,bottom=False)
def collar(y,w,r,m,n=12,lip=.023):
    lathe((0,-y,0),[(-w*.5,r-lip),(-w*.5+.012,r),(w*.5-.012,r),(w*.5,r-lip)],m,n,forward,bottom=False,top=False)
for y,w,r,m in [(.232,.105,.273,T),(.536,.086,.255,iron),(.779,.113,.206,T),(.945,.056,.15,iron)]:
    collar(y,w,r,m)
collar(1.718,.048,.115,iron,lip=.014)
collar(2.457,.063,.103,iron,lip=.015)

# Stout parallel housings, with short exposed rams above the slide rails.
for s in [-1,1]:
    x=s*.291
    lathe((x,0,.293),[(-.151,.144),(.398,.144),(.419,.123),(.493,.123),(.493,.09),
                       (.703,.09),(.703,.12),(.791,.12),(.82,.098),(.82,.07),(.807,.065)],S,12,forward,
          sides=[S,olive,iron,D,swatch(D,'797667'),ash,olive,S,iron,D],top=ash,bottom=False)
    cyl((x,-.82,.293),.043,.03,iron,6,forward,bottom=False,smooth=False)
    lathe((x,0,.293),[(.03,.137),(.03,.156),(.134,.156),(.134,.137)],iron,12,forward,bottom=False,top=False)
    box((s*.256,-.743,.154),(.242,.318,.135),olive,.035,forward,bevel=.014)
    box((s*.307,-.314,-.068),(.173,.939,.208),olive,.026,bevel=.014)
    box((s*.314,-.294,-.17),(.094,.873,.069),iron)
    box((s*.304,-.263,.43),(.084,.229,.041),khaki,.012)
box((0,-.224,.27),(.24,.67,.129),T,.034,bevel=.018,bottom=False)
for y in [-.312,-.49]:
    box((0,y,.343),(.154,.042,.032),iron)

# Broad chamfered brake with two open side slots. The same silhouette survives
# on the loose end in Rubble. Local +Z runs from the neck to the front face.
def brake():
    def octagon(z,w,h,c):
        x,y=w/2,h/2
        return [(a,b,z) for a,b in [(-x+c,-y),(0,-y),(x-c,-y),(x,-y+c),(x,0),(x,y-c),
                                     (x-c,y),(0,y),(-x+c,y),(-x,y-c),(-x,0),(-x,-y+c)]]
    def bore(z,r):
        return [(r*cos(i*tau/12),r*sin(i*tau/12),z) for i in range(-4,8)]
    def rim(z):return octagon(z,.356,.28,.052)
    stack([octagon(-.388,.194,.189,.053),rim(-.338),rim(-.307)],D,
          sides=[iron,D],top=black,bottom=False)
    stack([rim(-.197),rim(-.152)],ash,sides=[iron])
    # Roof and sole bridge the two openings. Soot darkens the inner returns.
    for sign in (-1,1):
        lip=[(-.178,.088),(.178,.088),(.126,.14),(-.126,.14)]
        if sign<0:lip.reverse()
        for ends in [(-.307,-.197),(-.152,-.056)]:
            stack([[(x,y*sign,z) for x,y in lip] for z in ends],D,bottom=False,top=False)
    stack([rim(-.056),rim(-.016),octagon(0,.324,.25,.05),bore(0,.084),bore(-.012,.072),bore(-.054,.072)],
          black,sides=[iron,D,iron,ash,black],bottom=True,top=black)
frame((0,-LENGTH,0),forward)
brake()
frame()
log('gun',A.tris)
# Alternate construction mesh: concrete pour, open forms and scaffold walks
part=F
berm(False)
pit(False)
box((0,DECK.y,.184),(1.459,1.442,.296),stone,.321,taper=.053)
cyl((0,DECK.y,.325),.632,.097,iron,16)
cyl((0,DECK.y,.381),.514,.053,C,16)
for j in range(12):
    a=j*tau/12
    box((.476*cos(a),DECK.y+.476*sin(a),.516),(.025,.025,rand(.28,.403)),rust,rot=rz(a))
# Timber-faced forms and scaffold poles enclosing portions of the curved pour
for i in [-4,-3,-2,-1,0,1,2,3,4,8]:
    a=i*tau/16
    frame(arc(a,1.659,0),rz(a))
    if i not in [0,1,4]:
        box((0,0,.39),(.644,.065,.752),wood)
        for x in [-.247,.247]:
            box((x,-.045,.434),(.048,.051,.868),khaki)
        box((0,-.074,.581),(.662,.025,.046),iron)
    for x in [-.273,.263]:
        height=rand(.57,.959)+.158
        box((x,.191,.109+height*.5),(.019,.022,height),rust)
frame()
def stage(a,b,h,rows):
    a,b=V(a),V(b)
    out=(b-a).normalized().cross(Z)
    for j in range(rows+1):
        p=a.lerp(b,j/rows)
        for side in [0,.248]:
            t=p+out*side
            beam(t,t+Z*(h+.36),.032,iron)
        beam(p+Z*(h-.034),p+out*.255+Z*(h-.034),.043,iron)
        if j:
            t=p-(b-a)/rows
            beam(p+out*.24+Z*.12,t+out*.24+Z*(h-.04),.023,S)
            beam(t+out*.24+Z*.12,p+out*.24+Z*(h-.04),.023,S)
    for z in [h-.041,h+.17,h+.349]:
        beam(a+out*.25+Z*z,b+out*.25+Z*z,.025,olive)
    for f in [.074,.192]:
        beam(a+out*f+Z*h,b+out*f+Z*h,.109,wood,.037)
stage((-1.697,.847,0),(-1.697,-.932,0),.856,3)
stage((1.69,-.86,0),(1.69,.861,0),.814,3)
stage((-.776,-1.73,0),(.776,-1.73,0),.884,3)
for x in [-1.328,1.337]:
    box((x,1.454,.241),(1.171,1.01,.482),C,.074,taper=.055)
    for dx in [-.437,.447]:
        for dy in [-.328,.345]:
            box((x+dx,1.454+dy,.675),(.031,.031,.568),rust)
frame()
ladder(1.764,.883,.041,.847,.163,6)
log('scaffold',F.tris)
# Destroyed state. Sagged well, crushed foundation and broken radial pieces.
part=L
rng.seed(2042)
cyl((0,-.028,.021),1.819,.042,shade(dirt,.6),28)
for i in range(-7,9):
    a=i*tau/16
    h=.103+.367*(.5+.5*sin(a*3+1))**2+rand(0,.079)
    # Leave a low saddle where the end of the wreck lies.
    if i in (-1,0):h=.206 if i==-1 else .138
    wall(i,.001,h,1.325,1.653,stone,sub=1)
    if h>.308:
        frame(arc(a,1.491,h),rz(a)@rx(rand(-.26,.26))@ry(rand(-.18,.18)))
        box((0,0,.042),(.542,.402,.145),C,.062)
        frame()
    if i%2 and i!=-7:
        for u in [-.074,.069]:
            frame(arc(a+u,1.52,h-.03),rz(a))
            pipe([(0,0,0),(.003,.021,.145),(.078,.07,.23),(.143,.067,.235)],.014,rust,4,False)
            frame()
for i in range(25):
    a=rand(0,tau);r=rand(.32,1.735)
    s=rand(.084,.254)
    rock(r*cos(a),r*sin(a)-.031,.026,s,rng.choice([stone,dirt,shade(stone,.61)]))
for i in range(16):
    a=tau*i/16
    r=rand(.69,1.395);w=rand(.243,.625)
    k=len(L.v)
    box((r*cos(a),r*sin(a),.209), (w,rand(.182,.452),.19),rng.choice([stone,shade(C,.71),olive]),.068,rz(a+rand(-.7,.69))@rx(rand(-.68,.61))@ry(rand(-.354,.369)))
    # Seat each loose slab at the top of the scorched base.
    drop=min(q.z for q in L.v[k:])-.036
    for q in L.v[k:]:
        q.z-=drop
        if 11<=i<=13:q.z*=.46
lathe((0,DECK.y,0),[(.037,.915),(.203,.879),(.238,.793),(.238,.632),(.094,.596)],D,20,sides=[ash,iron,D,ash],top=black,bottom=False)
# A torn section on the collapsed block and a separate chase lying askew
# over the rim. Both breaks have a jagged, recessed black centre.
def torn(z,r,sign):
    def ring(d,rad,jag):
        return [(rad*cos(a*tau/10),rad*sin(a*tau/10),z+sign*d+t*jag)
                for a,t in zip(range(10),(.035,-.046,.003,.052,-.036,.02,-.045,.053,.02,-.029))]
    loops=[ring(-.101,r,0),ring(0,r,1),ring(0,r*.66,1),ring(-.098,r*.61,0)]
    if sign<0:
        for row in loops:row.reverse()
    stack(loops,D,sides=[olive,iron,black],bottom=False,top=black)
box((-.28,.817,.418),(.86,.812,.478),olive,.108,rz(.32)@ry(.21))
box((-.281,.939,.608),(.736,.478,.208),iron,.076,rz(.32)@ry(.21))
frame((-.26,.805,.51),rz(.32)@rx(1.691))
lathe((0,0,0),[(.241,.264),(.551,.253),(.612,.196),(.736,.187),(.736,.211),(.835,.211),
               (.855,.146),(.969,.118),(1.144,.115)],olive,10,
      sides=[S,iron,olive,D,iron,ash,S,S],bottom=False,top=False)
torn(1.24,.115,1)
fallen=rz(-.634)@rx(1.466)@rz(.36)
frame((.46,-.445,.218),fallen)
torn(0,.115,-1)
lathe((0,0,0),[(.096,.115),(.462,.104),(.462,.117),(.51,.117),(.51,.104),
               (1.184,.091),(1.222,.104),(1.298,.104)],olive,10,
      sides=[S,D,iron,D,S,iron,D],bottom=False,top=False)
frame(place((0,0,LENGTH-1.24)),fallen)
brake()
frame()
# The little banded stack lies on its broken roof.
box((-1.365,1.48,.082),(.97,.866,.164),stone,.126,rz(.064))
frame((-1.685,1.626,.297),rz(-.446)@ry(1.64))
lathe((0,0,0),[(0,.134),(.093,.106),(.143,.081),(.475,.077),(.526,.09),(.62,.09),(.62,.063),(.541,.063)],
      olive,10,sides=[D,olive,S,iron,ash,D,black],top=black)
for z in [.213,.415]:cyl((0,0,z),.091,.04,iron,8,bottom=False)
frame()
box((1.407,1.439,.168),(1.028,.96,.336),stone,.118,taper=.072)
grill(1.35,1.398,.334,.548,.416,6,rz(.34))
log('rubble',L.tris,'TOTAL',sum(p.tris for p in nodes.values()))
for part in nodes.values():part.make()
bpy.context.view_layer.update()
def bounds(parts):
    pts=[p.ob.matrix_world@v.co for p in parts if p.v for v in p.ob.data.vertices]
    return [[round(f(v[i] for v in pts),6) for i in range(3)] for f in (min,max)]
for p in nodes.values():
    if p.v:log(p.name,bounds([p]))
log('overhead TeamColor',coverage([p.ob for p in (B,A,U,H)]))
# Shader node helpers used for both the flat illumination bake and the render ground
def node(kind,**kw):
    n=nt.nodes.new('ShaderNode'+kind)
    for k,v in kw.items():setattr(n,k,v)
    return n
def put(n,s,v):
    if isinstance(v,bpy.types.NodeSocket):nt.links.new(v,n.inputs[s])
    else:n.inputs[s].default_value=v
def calc(op,a,b=0):
    k=node('Math',operation=op);put(k,0,a);put(k,1,b)
    return k.outputs[0]
def mul(a,b):return calc('MULTIPLY',a,b)
def plus(a,b):return calc('ADD',a,b)
def sub(a,b):return calc('SUBTRACT',a,b)
def ab(a):return calc('ABSOLUTE',a)
def remap(a,x,y,u=0,v=1):
    k=node('MapRange',clamp=True)
    for i,z in enumerate([a,x,y,u,v]):put(k,i,z)
    return k.outputs[0]
def vop(op,a,b):
    k=node('VectorMath',operation=op);put(k,0,a);put(k,1,b)
    return k.outputs[0]
def tint(c,s):return vop('MULTIPLY',c,s if isinstance(s,bpy.types.NodeSocket) else (s,s,s))
def mix(t,a,b):
    k=node('MixRGB')
    put(k,0,t);put(k,1,a);put(k,2,b)
    return k.outputs[0]
def stretch(coord,x,y,z):return vop('MULTIPLY',coord,(x,y,z))
def noise(coord,scale,detail=3,rough=.63):
    k=node('TexNoise')
    for s,v in [('Vector',coord),('Scale',scale),('Detail',detail),('Roughness',rough)]:put(k,s,v)
    return k.outputs['Fac']
def split(v):
    k=node('SeparateXYZ');put(k,0,v)
    return k.outputs
def attr():
    return node('Attribute',attribute_name='wash').outputs['Vector']
def surface(m):
    global nt
    nt=m.node_tree;nt.nodes.clear()
    pr=node('BsdfPrincipled')
    out=node('OutputMaterial')
    put(out,'Surface',pr.outputs[0])
    return pr
def lighting():
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.max_bounces=3
    scene.cycles.diffuse_bounces=2
    scene.cycles.use_denoising=True
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.resolution_percentage=100
    scene.render.film_transparent=False
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=.12
    world=bpy.data.worlds.new('Daylight')
    scene.world=world
    world.use_nodes=True
    sky=world.node_tree.nodes.get('Background')
    sky.inputs[0].default_value=(.74,.825,1,1)
    sky.inputs[1].default_value=.625
    sun=bpy.data.lights.new('Desert sun','SUN')
    sun.energy=4.1
    sun.angle=.074
    sun.color=(1,.889,.723)
    ob=bpy.data.objects.new('Sun',sun)
    scene.collection.objects.link(ob)
    ob.rotation_euler=V((.36,.51,-1.04)).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.cameras.new('Observer')
    view=bpy.data.objects.new('View',cam)
    scene.collection.objects.link(view)
    scene.camera=view;cam.type='ORTHO'
    az=radians(68);el=radians(50)
    view.location=V((cos(el)*sin(az),-cos(el)*cos(az),sin(el)))*18
    view.rotation_euler=(-view.location).to_track_quat('-Z','Y').to_euler()
    bpy.context.view_layer.update()
    # Project geometry to frame the exact silhouette, even after modifying the gun.
    q=view.rotation_euler.to_matrix()
    pts=[q.transposed()@(p.ob.matrix_world@v.co) for p in (B,U,A,H) for v in p.ob.data.vertices]
    cx,cy=[(min(a[j] for a in pts)+max(a[j] for a in pts))/2 for j in range(2)]
    view.location+=q@V((cx,cy,0))
    return q
def cracks(coord,fine,scale,width):
    warp=node('TexNoise');put(warp,'Vector',coord);put(warp,'Scale',scale*4);put(warp,'Detail',3.5)
    displaced=vop('ADD',coord,tint(warp.outputs['Color'],.28/scale))
    k=node('TexVoronoi',feature='DISTANCE_TO_EDGE')
    put(k,'Vector',displaced);put(k,'Scale',scale)
    return mul(remap(k.outputs['Distance'],width,.001),remap(fine,.47,.628))
def desert():
    bpy.ops.mesh.primitive_plane_add(size=72,location=(0,0,-.006))
    floor=bpy.context.object
    m=bpy.data.materials.new('Preview sand');m.use_nodes=True
    floor.data.materials.append(m)
    pr=surface(m)
    coord=node('NewGeometry').outputs['Position']
    broad=noise(coord,1.68,6)
    fine=noise(coord,108,2)
    breakup=noise(coord,9.4,4)
    color=mix(remap(broad,.264,.773),(*lin('a98a64'),1),(*lin('d4bc96'),1))
    color=tint(color,remap(fine,.2,.8,.76,1.24))
    c=cracks(coord,breakup,3.2,.011)
    color=tint(color,remap(c,0,1,1,.47))
    put(pr,'Base Color',color);put(pr,'Roughness',.93)
    normal=node('Bump')
    put(normal,'Strength',.23);put(normal,'Distance',.006)
    put(normal,'Height',sub(plus(fine,breakup),c));put(pr,'Normal',normal.outputs[0])
def render(test=False):
    q=lighting()
    desert()
    scene.cycles.samples=6 if test else 20
    scene.cycles.adaptive_threshold=.033
    scene.render.resolution_x=920 if test else 1600
    scene.render.resolution_y=780 if test else 1350
    scene.camera.data.ortho_scale=6.12
    F.ob.hide_render=L.ob.hide_render=True
    if test and '--wreck' in sys.argv:
        for p in (B,U,A,H):p.ob.hide_render=True
        L.ob.hide_render=False
    scene.render.filepath=str(HOME/('test.png' if test else 'preview.png'))
    bpy.ops.render.render(write_still=True)
    if test:return
    F.ob.hide_render=L.ob.hide_render=False
    # Same orthographic direction for all three models, evenly spaced on the ground.
    step=5.19
    delta=q@V((step,0,0))
    B.ob.location-=delta
    L.ob.location+=delta
    scene.render.resolution_x=3000;scene.render.resolution_y=969
    scene.camera.data.ortho_scale=step*3+.345
    scene.render.filepath=str(HOME/'preview-states.png')
    bpy.ops.render.render(write_still=True)
if '--draft' in sys.argv:
    for m in materials.values():
        pr=surface(m)
        put(pr,'Base Color',attr());put(pr,'Roughness',.84)
    render(True)

solid=[p for p in nodes.values() if p.v]
def atlas():
    # Smart projection on individual rigid meshes keeps unrelated surfaces apart.
    for p in solid:
        bpy.ops.object.select_all(action='DESELECT')
        ob=p.ob
        ob.select_set(True)
        bpy.context.view_layer.objects.active=ob
        ob.data.uv_layers.new(name='UVMap')
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=radians(57),island_margin=.0002,area_weight=.18,
                                 correct_aspect=False,scale_to_bounds=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        # Reserve more texels for the intact model, especially the rotating group.
        uv=ob.data.uv_layers.active.data
        size={B:1.,A:.555,U:.569,H:.184,F:.471,L:.414}[p]
        for loop in uv:loop.uv*=size
    for p in solid:p.ob.select_set(True)
    bpy.context.view_layer.objects.active=B.ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    log('packing shared atlas')
    bpy.ops.uv.pack_islands(rotate=True,rotate_method='CARDINAL',scale=True,margin_method='FRACTION',
                            margin=.00131,shape_method='AABB')
    bpy.ops.object.mode_set(mode='OBJECT')
    for p in solid:
        uv=p.ob.data.uv_layers.active.data
        area=0
        for t in p.ob.data.loop_triangles:
            a,b,c=[uv[i].uv for i in t.loops]
            area+=abs((b-a).cross(c-a))*.5
        log('atlas coverage',p.name,round(area*100,2))
def stripe(a,period,width):
    t=calc('FRACT',mul(a,1/period))
    return remap(ab(sub(t,.5)),width/period,0)
def patina(m,rough=False):
    geo=node('NewGeometry')
    coord=geo.outputs['Position']
    x,y,z=split(coord)
    normal=geo.outputs['Normal']
    nx,ny,nz=split(normal)
    side=remap(ab(nz),.77,.17)
    top=remap(nz,.22,.95)
    broad=noise(coord,3.2,5,.684)
    grit=noise(coord,84,2,.673)
    medium=noise(coord,22,4,.681)
    if rough:
        base={S:.799,T:.807,C:.857,E:.901,D:.754,G:.49}[m]
        return plus(base,plus(remap(medium,.19,.81,-.086,.069),remap(broad,.24,.76,-.039,.045)))
    c=attr()
    if m==G:return c
    varied=plus(remap(grit,.2,.8,-.226,.22),remap(medium,.24,.76,-.163,.146))
    varied=plus(varied,remap(broad,.26,.74,-.159,.131))
    if m in (S,T,D):varied=mul(varied,.731)
    c=tint(c,plus(1,varied))
    c=tint(c,plus(1,mul(top,.095 if m==S else .045)))
    streak=noise(stretch(coord,1,1,.095),15,4,.623)
    seam=noise(stretch(coord,1,1,.062),41,3)
    runoff=mul(side,mul(remap(streak,.444,.69),remap(seam,.23,.64)))
    flecks=remap(plus(mul(medium,.6),mul(grit,.4)),.568,.712)
    if m==C:
        # Board courses, interrupted form seams and plug impressions in vertical concrete.
        along=mix(ab(nx),x,y)
        along=split(along)[0]
        uneven=plus(z,remap(medium,.24,.76,-.004,.004))
        vertical=stripe(plus(along,mul(calc('FLOOR',mul(z,3.64)),.28)),.633,.008)
        lines=plus(stripe(uneven,.137,.009),vertical)
        c=tint(c,sub(1,mul(mul(side,lines),.39)))
        plugs=mul(stripe(z,.274,.016),stripe(along,.3165,.016))
        c=tint(c,sub(1,mul(side,mul(plugs,.72))))
        # irregular runoff is strongest beneath coping and vent sills
        leaks=mul(runoff,remap(plus(z,mul(broad,.49)),.26,.79))
        c=tint(c,sub(1,mul(leaks,.538)))
        c=tint(c,sub(1,mul(cracks(coord,broad,2.84,.026),.679)))
        c=mix(mul(flecks,.32),c,(*lin('695d4c'),1))
    elif m in (S,T,D):
        rustmask=mul(runoff,remap(broad,.431,.66))
        rustmask=plus(mul(rustmask,.89),mul(flecks,.355))
        c=mix(rustmask,c,(*lin('754329' if m!=T else '665b50'),1))
        c=tint(c,sub(1,mul(runoff,.275)))
    elif m==E:
        c=tint(c,sub(1,mul(.335,cracks(coord,medium,6,.029))))
    # Soft, broken dark wear on exposed arrises. No bright metal flecks.
    if m!=E:
        edge=node('Bevel',samples=5)
        put(edge,'Radius',.023 if m==C else .012)
        dots=node('VectorMath',operation='DOT_PRODUCT')
        put(dots,0,edge.outputs['Normal']);put(dots,1,normal)
        worn=mul(remap(dots.outputs['Value'],.9998,.917),remap(grit,.182,.735,.253,.925))
        c=tint(c,sub(1,mul(worn,.614)))
        if m==C:
            c=mix(mul(worn,remap(medium,.48,.629)),c,(*lin('595247'),1))
    dust=remap(plus(z,mul(sub(broad,.5),.327)),.43,.013,0,.56 if m in (S,C,E) else .278)
    c=mix(dust,c,(*lin('aa8d66'),1))
    # The wreck is temporarily east of the rest of the asset during the bake.
    burned=mul(remap(x,4,5),remap(plus(mul(medium,.43),broad),.39,.915,.14,.84))
    c=mix(burned,c,(*lin('302922'),1))
    ao=node('AmbientOcclusion',samples=8)
    put(ao,'Distance',.237)
    c=tint(c,remap(ao.outputs['AO'],.04,1,.452,1.03))
    return c
def bake_image(rough=False):
    global nt
    name='Siege_roughness' if rough else 'Siege_albedo'
    size=1024 if rough else 2048
    img=bpy.data.images.new(name,width=size,height=size,alpha=False,float_buffer=False)
    img.colorspace_settings.name='Non-Color' if rough else 'sRGB'
    for key,m in materials.items():
        nt=m.node_tree;nt.nodes.clear()
        result=patina(key,rough)
        out=node('OutputMaterial');emit=node('Emission')
        put(emit,'Color',result);put(out,'Surface',emit.outputs[0])
        target=node('TexImage',image=img)
        target.select=True
        nt.nodes.active=target
    scene.cycles.samples=1 if rough else 3
    scene.render.bake.use_selected_to_active=False
    log('bake',name)
    result=bpy.ops.object.bake(type='EMIT',margin=3 if rough else 5,margin_type='EXTEND',use_clear=True)
    if 'FINISHED' not in result:raise RuntimeError('Bake failed')
    # Use Blender's image buffer to hand the packed texture to the glTF exporter.
    img.pack()
    log('baked',img.name,tuple(img.size))
    return img
def textured():
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.use_denoising=False
    atlas()
    # The variants need separate AO, but share the bake, UV atlas and final PBR maps.
    L.ob.location.x=8;F.ob.location.x=-8
    bpy.context.view_layer.update()
    color=bake_image()
    rough=bake_image(True)
    L.ob.location.x=0;F.ob.location.x=0
    bpy.context.view_layer.update()
    for k,m in materials.items():
        pr=surface(m)
        albedo=node('TexImage',image=color)
        put(pr,'Base Color',albedo.outputs['Color'])
        sep=node('SeparateColor',mode='RGB')
        put(sep,'Color',node('TexImage',image=rough).outputs['Color'])
        put(pr,'Roughness',sep.outputs['Green'])
        put(pr,'Metallic',{S:.105,T:.103,D:.245}.get(k,0.))
        m.use_backface_culling=False
    for p in solid:p.ob.data.attributes.remove(p.ob.data.attributes['wash'])
def export():
    log('export')
    bpy.ops.export_scene.gltf(filepath=str(HOME/'siege-cannon.glb'),export_format='GLB',
        export_yup=True,export_texcoords=True,export_normals=True,export_apply=True,
        export_animations=False,export_cameras=False,export_lights=False,export_materials='EXPORT',
        export_image_format='JPEG',export_jpeg_quality=85,export_image_quality=85,
        export_attributes=False,export_vertex_color='NONE')
    log('exported bytes',(HOME/'siege-cannon.glb').stat().st_size)
if '--draft' not in sys.argv:
    textured()
    export()
    render()
    log('done')
