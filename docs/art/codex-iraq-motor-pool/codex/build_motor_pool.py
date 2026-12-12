"""Iraq Motor Pool | Run with blender -b --factory-startup --python build_motor_pool.py
All coordinates are in tiles. The surface atlas is baked in UV space by the
rasterizer below. Repeated parts share the same trim, cloth and hardware islands.
"""
import bpy, math, os, sys, random, struct, json, zlib, time
from math import sin, cos, pi, sqrt, exp, atan2
from mathutils import Vector as V, Matrix as M
from contextlib import contextmanager
from pathlib import Path
from array import array
D = Path(__file__).resolve().parent
os.chdir(D)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
start=time.time()
def log(*s):
    print('Motor Pool | %5.1fs'%(time.time()-start), *s, flush=True)

def png(path, w,h, data, nc=3):
    def chunk(key, buf):
        return struct.pack('>I',len(buf))+key+buf+struct.pack('>I',zlib.crc32(key+buf))
    header=struct.pack('>IIBBBBB', w,h,8,6 if nc==4 else 2,0,0,0)
    scan=b''.join(b'\0'+data[i*w*nc:(i+1)*w*nc] for i in reversed(range(h)))
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'IDAT',zlib.compress(scan,6))+chunk(b'IEND',b''))

# name, albedo, surface relief
surfaces = {
 'sand':('b7a379','plate'), 'light':('c3b08a','plate'), 'ochre':('948464','plate'), 'rod':('ad9972','metal'),
 'frame':('736855','metal'), 'wire':('4a4231','metal'), 'steel':('706857','plate'), 'black':('302c24','plate'),
 'canvas':('b09d75','cloth'), 'od':('686345','cloth'), 'team':('929292','cloth'), 'ties':('756649','cloth'),
 'bag':('b8aa87','sack'), 'bag2':('c4b796','sack'), 'bag3':('a59b78','sack'), 'brick':('9e815c','mud'),
 'crate':('99835e','crate'), 'crate2':('766e51','crate'), 'plank':('877658','wood'), 'burnt':('443a2d','burn'),
 'box':('afa17d','flute'), 'box2':('787458','flute'), 'door':('af9c73','door'), 'door2':('787353','door'),
 'rubber':('302c26','tire'), 'tread':('36322e','tread'), 'hub':('867859','hub'), 'glass':('354348','glass'),
 'hood':('bcaa86','hood'), 'grill':('4b473e','grate'), 'vent':('85765b','vent'), 'head':('afa68b','lamp'),
 'drab':('706e50','drum'), 'barrel':('897051','drum'), 'lid':('867959','lid'), 'engine':('4b483d','engine'),
 'ramp':('847964','ramp'), 'grate':('635d50','grate'), 'pit':('241f19','pit'), 'earth':('987d58','mud'),
 'pad':('a58e6a','pad'), 'stone':('b19770','dirt'), 'scorch':('594b3c','ash'), 'road':('8c7657','dirt'),
 'boom':('b7a078','boom'), 'cab':('bcaa82','cab'), 'winch':('655846','winch'), 'mat':('938a73','mat')
}
rects={'ground':(0,0,1024)}
slots=[(x,y,256) for y in range(0,2048,256) for x in range(0,2048,256) if x>=1024 or y>=1024]
rects.update(zip(surfaces,slots))
def saturate(n):
    return 0 if n<0 else 255 if n>255 else int(n)
def rgb(h):
    return tuple(bytes.fromhex(h))
def noise(n,step,r):
    # Periodic interpolated value noise
    m=n//step
    rows=[[r.uniform(-1,1) for _ in range(m)] for j in range(m)]
    ix=[(i//step,(i//step+1)%m, (i%step)/step) for i in range(n)]
    spans=[[a[j]+(a[k]-a[j])*t for j,k,t in ix] for a in rows]
    return array('f',(v+(w-v)*t for j,k,t in ix for v,w in zip(spans[j],spans[k])))
def texel(c,d):
    return bytes((saturate(c[0]*.901+c[1]*.099+d),saturate(c[1]+d),saturate(c[2]*.856+c[1]*.144+d*.90)))
def relief(a,b,w):
    t=abs(a-b)/w
    return -30*(1-t) if t<1 else 12*(2-t) if t<2 else 0
def bake_sheet():
    log('Baking painted steel, canvas, tyres and hardware')
    rng=random.Random(154)
    atlas=bytearray(2048*2048*3)
    for key,(h,kind) in surfaces.items():
        first,second,n=rects[key]
        c=rgb(h)
        a,b,s,f=[noise(n,k,rng) for k in (32,8,4,2)]
        cloth=kind=='cloth'
        for j in range(n):
            y=(j-6)/244
            v=min(y,1-y)
            for i in range(n):
                x=(i-6)/244
                u=min(x,1-x)
                edge=min(u,v)
                k=j*n+i
                g,m,gr,speck=a[k],b[k],s[k],f[k]
                rand=rng.random()-.5
                wear=gr*5+m*6+rand*10+speck*4
                d=g*10+wear
                # Dirt catches on rebates. Sun-facing lips and abraded canvas get lighter.
                dist=max(0,edge+.012*gr+.007*speck)
                d+=min(0,dist*430-29)+max(0,8-abs(dist-.052)*270)
                d+=6*y-18*max(0,1-y*5)
                if kind in ('plate','metal','boom','cab','hood','door','door2','flute'):
                    d+=min(0,(gr+speck+m*.4+.96)*47)+max(0,(m+speck-1)*13)
                    if kind=='metal': d+=8*sin(y*pi)
                    if kind=='boom':
                        d+=relief(v,.137,.013)+relief(u,.048,.012)
                        if x<.085 or x>.935: d-=21
                    if kind=='hood':
                        d+=relief(u,.1,.014)+relief(v,.1,.014)
                        if .56<y<.84 and u>.22: d+=(-64 if x*16%1<.56 else 9)
                    if kind=='cab':
                        d+=relief(u,.065,.013)+relief(v,.08,.014)
                        if .12<x<.32 and .72<y<.82:d-=75
                        if u<.13 and min(abs(y-.22),abs(y-.74))<.064:d+=17
                    if kind=='flute':
                        if u>.04 and v>.1:
                            z=x*9%1
                            d+=-37 if z<.12 else -13 if z<.53 else 16 if z<.67 else 1
                        d+=relief(v,.093,.016)+relief(u,.04,.012)
                    if kind=='door':
                        d+=relief(u,.065,.012)+relief(v,.063,.012)+relief(x,.5,.016)
                        if v>.09:
                            d+=relief(u,.17,.032)+relief(u,.35,.024)
                            if abs(u-.35)<.013:d+=32
                            if abs(u-.35)<.05 and .32<y<.36:d-=59
                        if u<.125 and (v<.20 and v>.14 or abs(y-.5)<.029):d-=45
                elif cloth:
                    q=x+.017*sin(y*6+g)+.02*m
                    d+=g*4+5*sin(42*q)+3*sin(99*q)+9*sin(x*pi)*sin(y*pi)
                    d+=relief(u,.024,.009)+relief(v,.034,.009)+relief(v,.057,.005)
                    d+=min(0,(m-.16)*14)*(.6+.4*sin(x*100))
                    if u<.016 or v<.028:d-=14
                    if key=='team':d*=.74
                    if key=='canvas' or key=='od':d+=relief(x,.5,.008)
                elif kind=='sack':
                    d+=g*5+rand*10+8*sin(pi*x)*sin(pi*y)-13*(1-2*v)**4
                    d+=relief(u,.07,.01)+relief(v,.063,.01)+8*sin(53*y+6*x+2*m)*max(0,1-u*5)
                elif kind=='mud':
                    d+=wear*.9+8*g+min(0,(dist-.12)*110)
                elif kind in ('wood','crate'):
                    d+=4*sin(y*110+m)+3*sin(140*y+g)+relief(y*4%1,.5,.054)
                    if kind=='crate':
                        d+=relief(u,.113,.014)+relief(v,.111,.016)
                        if min(u,v)>.11:d-=15
                        if abs(u-.16)<.032:d-=28
                        if v<.115 and u<.11:d-=34
                elif kind in ('ash','burn'):
                    d+=g*19+wear+min(0,m*15)
                elif kind in ('tire','hub','lid'):
                    R=sqrt((x-.5)**2+(y-.5)**2)
                    t=atan2(y-.5,x-.5)
                    if kind=='tire':
                        d=.51*d+relief(R,.278,.023)+relief(R,.426,.016)+6*sin(R*195)
                        if R>.445:d+=9*cos(24*t)
                    elif kind=='lid':
                        d+=relief(R,.44,.024)+relief(R,.334,.009)
                        if (x-.74)**2+(y-.5)**2<.006:d-=55
                    else:
                        d+=relief(R,.445,.021)+relief(R,.261,.021)+relief(R,.193,.027)
                        if .24<R<.421: d-=34
                        if .27<R<.36 and cos(t*8)>.61:d+=53
                        if R<.156:d-=21
                elif kind=='tread':
                    d=.56*d+(-25 if (y*5+abs(x-.5)*1.51)%1<.28 or abs(u-.31)<.05 else 7)
                elif kind=='glass':
                    d=.35*d+24*y-17+9*sin(x*5+2*y)+min(0,(v-.11)*210)
                    if u<.052 or v<.063:d=-32+wear*.6
                    if y>.37 and .46<x-.52*y<.55:d+=9
                elif kind in ('vent','grate','engine','winch'):
                    d*=.75
                    if edge>.063:
                        if kind=='winch':d+=16*cos(2*pi*x*24)
                        elif kind=='engine':d+=(-31 if x*8%1<.2 or y*3%1<.15 else 10)
                        elif kind=='vent':d+=(-67 if y*8%1<.62 else 8)
                        else:d+=(-48 if y*13%1<.61 and (x*5)%1>.11 else 12)
                    else:d+=13
                elif kind=='lamp':
                    d+=7*cos(x*50)+16*sin(pi*y)
                    if edge<.09:d-=83
                elif kind=='drum':
                    d+=relief(v,.264,.018)+relief(v,.068,.026)+7*cos(x*16)+g*7
                    if abs(v-.236)<.016:d+=14
                elif kind in ('ramp','mat','pit'):
                    if kind=='pit':d=.29*d+(-11 if edge>.085 else 4)
                    else:
                        t=y*(12 if kind=='ramp' else 7)%1
                        d+=relief(t,.26,.125)
                        if u<.086: d=d*.6-23
                        if u<.046:d+=36
                        if kind=='ramp':d+=-32*max(0,sin(pi*x))+m*13+g*5
                elif kind in ('dirt','pad'):
                    d+=wear+6*g
                    if kind=='pad':
                        d-=23*max(0,1-abs(u-.255)*8)+17*max(0,1-v*8)
                        if abs(u-.26)<.092 and (22*y+.9*x)%1<.29:d-=13
                idx=((second+j)*2048+first+i)*3
                if kind=='ash':
                    # Soot, broken up near the perimeter of the burn.
                    v1=min(1,max(0,(.487-math.hypot(x-.51,y-.506)+.072*g+.053*m+.034*gr)*5.6))
                    base=tuple(aa+v1*(bb-aa) for aa,bb in zip((168,142,106),c))
                    atlas[idx:idx+3]=texel(base,d*.64+wear*.73)
                else:atlas[idx:idx+3]=texel(c,d)
    log('Baking yard, gravel, compressed wheel paths, grease and contact shadows')
    n=1024
    a,b,c,d,e,f=[noise(n,k,rng) for k in (128,64,32,16,4,2)]
    dirt=array('f',[0.0])*(n*n)
    def daub(x,y,rx,ry,amount,sharp=1):
        X,Y=(x+1.5)*n/3,(y+1.5)*n/3
        rx*=n/3
        ry*=n/3
        for row in range(max(0,int(Y-ry)),min(n,int(Y+ry)+1)):
            t=1-((row-Y)/ry)**2
            for col in range(max(0,int(X-rx)),min(n,int(X+rx)+1)):
                v=t-((col-X)/rx)**2
                if v>0:dirt[row*n+col]+=amount*v**sharp
    for x,y,rx,ry in [(-.312,.19,.89,1.35),(.97,.21,.52,1.02),(-1.15,-.79,.29,.69),(.98,-.98,.67,.49)]:
        daub(x,y,rx,ry,-28,.7)
    for x in [-1.19,.565]:
        for y in [-.355,.42,1.195]:
            daub(x,y,.168,.133,-51)
    for x,y in [(-.308,-1.258),(.84,-.41),(-.94,-.78),(.07,-.932),(-.27,.27),(.44,-.49),(-1.035,-1.32),(.26,.91)]:
        for _ in range(46):
            w=rng.uniform(.007,.074)*rng.random()+.002
            daub(x+rng.gauss(0,.08),y+rng.gauss(0,.085),w,w*.75,-rng.uniform(8,39),.32)
    for _ in range(8400):
        x,y=rng.uniform(-1.5,1.5),rng.uniform(-1.5,1.5)
        r=rng.uniform(.002,.011)
        daub(x+.003,y+.003,r,r*.68,-39,.54)
        daub(x,y,r*.86,r*.59,28,.34)
    for j in range(n):
        y=j*3/n-1.5
        for i in range(n):
            k=j*n+i
            x=i*3/n-1.5
            g=a[k]*12+b[k]*7+c[k]*7+d[k]*8+e[k]*9+f[k]*9+(rng.random()-.5)*27+dirt[k]
            g+=min(0,(1.41-max(abs(x),abs(y)))*140)
            for cx,ofs,w in ((-.312,.332,.167),(.963,.176,.093)):
                t=abs(x-cx-.028*sin(5*y+cx)) - ofs
                if abs(t)<w:
                    g-= (18+6*b[k])*(1-abs(t)/w)
                    if abs(t)<w*.54 and (y*21+abs(t)*5)%1<.38:g-=21+6*e[k]
            if y>1.19 or abs(x)>1.29:g-=12
            idx=(2048*j+i)*3
            atlas[idx:idx+3]=texel((177,150,111),g)
    png('_bake.png',2048,2048,atlas)
    baked=bpy.data.images.load(str(D/'_bake.png'))
    scene.view_settings.view_transform='Standard'
    scene.render.image_settings.file_format='JPEG'
    scene.render.image_settings.quality=88
    baked.save_render(str(D/'_yard.jpg'),scene=scene)
    bpy.data.images.remove(baked)
    Path('_bake.png').unlink()

def bake_scrim():
    log('Baking two-sided camouflage scrim')
    n=512
    r=random.Random(935)
    a,b,c,d,e,f,g,h=[noise(n,k,r) for k in (64,32,16,8,4,2,16,16)]
    buf=bytearray()
    for j in range(n):
        for i in range(n):
            k=j*n+i
            # Jute webbing, twisted ties, irregular strips of cut leaf fabric.
            x=i+2.5*g[k]+1.9*b[k]+.8*e[k]
            y=j+2.8*h[k]+2*a[k]+.6*f[k]
            u=abs((x+8)%16-8)
            v=abs((y+8)%16-8)
            strand=min(u,v)<.92 or u+v<3.0
            lattice=(sin(.392699*x+.9*d[k])+sin(.392699*y+.64*g[k]))
            leaf=1.03*d[k]+.75*c[k]+.58*e[k]+.30*f[k]+.44*b[k]-.85*lattice
            group=a[k]+.79*b[k]+.5*c[k]+.24*h[k]
            col=(94,87,62) if group<-.56 else (128,122,82) if group<.04 else (154,136,97) if group<.64 else (177,158,119)
            shade=12*g[k]+10*e[k]+r.uniform(-9,9)
            if leaf<.17:shade-=21
            if strand and leaf<.17:col=(144,124,84)
            buf.extend(texel(col,shade))
            buf.append(255 if strand or leaf>.34 else 0)
    png('_net.png',n,n,buf,4)

# Mesh builder. Keep the main components as single indexed meshes.
materials={}
def material(label,image):
    m=bpy.data.materials.new(label)
    if m.node_tree is None:m.use_nodes=True
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Roughness'].default_value=.9 if label!='Paint' else .81
    p.inputs['Specular IOR Level'].default_value=.24
    im=nt.nodes.new('ShaderNodeTexImage')
    im.image=image
    im.location=(-450,180)
    nt.links.new(im.outputs[0],p.inputs['Base Color'])
    if label=='Net':
        m.blend_method='CLIP'
        m.alpha_threshold=.5
        nt.links.new(im.outputs[1],p.inputs['Alpha'])
    m.use_backface_culling=False
    materials[label]=m

def setup():
    sheet=bpy.data.images.load(str(D/'_yard.jpg'))
    cut=bpy.data.images.load(str(D/'_net.png'))
    for label in ('Paint','Canvas','Ground','TeamColor','Net'):
        material(label,cut if label=='Net' else sheet)
def mat_for(key):
    if key=='net':return 'Net'
    if key=='team':return 'TeamColor'
    if key in ('bag','bag2','bag3','canvas','od','ties'):return 'Canvas'
    if key in ('ground','stone','road','earth','pad','scorch','brick'):return 'Ground'
    return 'Paint'
def uv(key,x,y):
    if key=='net':return (x,y)
    u,v,w=rects[key]
    return ((u+6+x*(w-12))/2048,(v+6+y*(w-12))/2048)

I=M.Identity(4)
T=I
def rotation(a,axis='Z'):
    return M.Rotation(a,4,axis)
@contextmanager
def placement(pos,angle=0):
    global T
    old=T
    T=T@M.Translation(pos)@(angle if isinstance(angle,M) else rotation(angle))
    try: yield
    finally:T=old

class Part:
    def __init__(self,name,pivot=(0,0,0)):
        self.name=name
        self.pivot=V(pivot)
        self.v=[]
        self.f=[]
        self.uv=[]
        self.m=[]
        self.sm=[]
        self.tris=0
    def vert(self,p):
        self.v.append(tuple(T@V(p)-self.pivot))
        return len(self.v)-1
    def face(self,face,key,coords=None,smooth=False):
        if not key:return
        self.f.append(tuple(face))
        self.tris+=len(face)-2
        self.m.append(mat_for(key))
        self.sm.append(smooth)
        if coords is None:coords=((0,0),(1,0),(1,1),(0,1))[:len(face)]
        self.uv.extend(uv(key,x,y) for x,y in coords)
    def done(self):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.f)
        mats=sorted(set(self.m))
        for m in mats:mesh.materials.append(materials[m])
        tex=mesh.uv_layers.new(name='Atlas')
        tex.data.foreach_set('uv',array('f',(v for pt in self.uv for v in pt)))
        mesh.polygons.foreach_set('material_index',array('i',(mats.index(a) for a in self.m)))
        mesh.polygons.foreach_set('use_smooth',self.sm)
        mesh.update()
        ob=bpy.data.objects.new(self.name,mesh)
        scene.collection.objects.link(ob)
        ob.parent=root
        ob.location=self.pivot
        log(self.name, self.tris, 'triangles')
        return ob

def empty(name,pos):
    ob=bpy.data.objects.new(name,None)
    scene.collection.objects.link(ob)
    ob.location=pos
    ob.empty_display_type='PLAIN_AXES'
    ob.empty_display_size=.10
    return ob

def loft(lower,upper,skin,top=None,base=None,wrap=False,smooth=False,shift=0):
    n=len(lower)
    a=[o.vert(p) for p in lower]
    b=[o.vert(p) for p in upper]
    if top or base:
        def project(loop):
            xx,yy,zz=zip(*loop)
            x0,y0=min(xx),min(yy)
            return [((x-x0)/max(.00001,max(xx)-x0),(y-y0)/max(.00001,max(yy)-y0)) for x,y,z in loop]
        if top:o.face(b,top,project(upper))
        if base:o.face(a[::-1],base,project(lower)[::-1])
    for i in range(n):
        j=(i+1)%n
        l,r=(i/n,j/n if j else 1) if wrap else (0,1)
        k=skin[i] if isinstance(skin,(tuple,list)) else skin
        coords=[(l,0),(r,0),(r,1),(l,1)]
        o.face([a[i],a[j],b[j],b[i]],k,coords[shift:]+coords[:shift],smooth)

def rect(x,y,z,w,l,clip=0):
    a,b=w/2,l/2
    if clip:
        c=min(clip,a*.85,b*.85)
        return [(x+u,y+v,z) for u,v in ((-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c))]
    return [(x-a,y-b,z),(x+a,y-b,z),(x+a,y+b,z),(x-a,y+b,z)]

def box(x,y,z,w,l,h,k='sand',top=None,front=None,side=None,bot=True,cut=0):
    sk=k if not (front or side) else [front or k,side or k,k,side or k]
    loft(rect(x,y,z-h/2,w,l,cut),rect(x,y,z+h/2,w,l,cut),sk,k if top==None else top,k if bot else None)

def plane(x,y,z,w,l,key):
    o.face([o.vert(p) for p in rect(x,y,z,w,l)],key)

def tube(p,q,r,k='rod',n=6,cap=None,end=None,taper=1,smooth=True,wrap=False):
    p,q=V(p),V(q)
    r1,r2=r if isinstance(r,tuple) else (r,r)
    d=(q-p).normalized()
    a=d.cross(V((0,0,1)) if abs(d.z)<.9 else V((0,1,0))).normalized()
    b=d.cross(a)
    low,high,uvs=[],[],[]
    for i in range(n):
        t=(i+.5)*2*pi/n
        x,y=cos(t),sin(t)
        v=r1*x*a+r2*y*b
        low.append(o.vert(p+v))
        high.append(o.vert(q+taper*v))
        uvs.append((.5+x*.5,.5+y*.5))
    if cap:o.face(low[::-1],cap,uvs[::-1])
    if end:o.face(high,end,uvs)
    for i in range(n):
        j=(i+1)%n
        l,h=(i/n,(i+1)/n) if wrap else (0,1)
        o.face([low[i],low[j],high[j],high[i]],k,[(l,0),(h,0),(h,1),(l,1)],smooth)

def wire(p,q,r=.004,k='wire'):
    tube(p,q,r,k,3)
def girder(a,b,w,k='rod',h=None,caps=False):
    # Solid rectangular steel members, with open ends for welded joints.
    start,end=V(a),V(b)
    axis=(end-start).normalized()
    X=axis.cross(V((0,0,1)) if abs(axis.z)<.95 else V((0,1,0))).normalized()
    Y=axis.cross(X)
    sides=[X*(w*u*.5)+Y*((h or w)*v*.5) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
    a=[o.vert(start+v) for v in sides]
    b=[o.vert(end+v) for v in sides]
    if caps:o.face(a[::-1],k);o.face(b,k)
    for i in range(4):
        j=(i+1)%4
        o.face([a[i],a[j],b[j],b[i]],k)
def patch(nx,ny,field,k,u1=1,v1=1,smooth=True,flip=False):
    idx=[]
    for j in range(ny+1):
        idx.append([o.vert(field(i/nx,j/ny)) for i in range(nx+1)])
    for j in range(ny):
        for i in range(nx):
            seq=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            if flip:seq.reverse()
            o.face([idx[b][a] for a,b in seq],k,[(u1*a/nx,v1*b/ny) for a,b in seq],smooth)

# Yard and revetments
Z=.014
X0=-.3125
xs=(-1.19,.565)
ys=(-.355,.42,1.195)
PX,PY=.966,-.996
def yard():
    lo=[(-1.42,-1.5,0),(1.39,-1.5,0),(1.5,-1.41,0),(1.5,1.425,0),(1.409,1.5,0),(-1.43,1.5,0),(-1.5,1.39,0),(-1.5,-1.38,0)]
    loft(lo,[(x*.997,y*.997,Z) for x,y,z in lo],'earth','ground','road')

def bag(x,y,z,length,width,h,ang=0):
    # Pinched ends on a rounded, slightly overstuffed midsection.
    with placement((x,y,z),ang+rng.uniform(-.041,.041)):
        k=rng.choice(('bag','bag','bag2','bag3'))
        w,l=length/2,width/2
        def row(size,height):
            return [o.vert((a*w*size,b*l*size,h*(height+rng.uniform(-.055,.055)))) for a,b in ((-.77,-.71),(.77,-.71),(1,.12),(.74,.79),(-.77,.75),(-1,-.08))]
        waist=row(1.17,.48)
        low=[o.vert((a*w,b*l,.017*h)) for a,b in ((-.77,-.69),(.74,-.69),(.73,.7),(-.72,.67))]
        high=[o.vert((a*w,b*l,h*rng.uniform(.92,1.095))) for a,b in ((-.69,-.67),(.72,-.71),(.69,.71),(-.73,.69))]
        o.face(high,k,None,True)
        for ring,reverse in ((low,False),(high,True)):
            for i,(p,q) in enumerate(((0,1),(1,2),(2,2),(2,3),(3,0),(0,0))):
                face=[ring[p],ring[q],waist[(i+1)%6],waist[i]] if p!=q else [ring[p],waist[(i+1)%6],waist[i]]
                o.face(face[::-1] if reverse else face,k,None,True)
def wall(x,y,angle,length,num,levels=3,ruin=False):
    with placement((x,y,0),angle):
        for row in range(levels):
            step=length/num
            ends=([0]+[(i+.5)*step for i in range(num)]+[length]) if row%2 else [step*i for i in range(num+1)]
            for a,b in zip(ends,ends[1:]):
                if ruin and ((row>0 and rng.random()<.42) or (levels==1 and rng.random()<.23)):continue
                bag((a+b-length)/2,rng.uniform(-.013,.013),Z+row*.084,(b-a)*.98,.153,.099)
def walls():
    wall(0,1.398,0,2.86,9)
    wall(1.394,.49,pi/2,1.62,5)
    wall(-1.389,.32,pi/2,1.97,6)
    # Mud brick returns leave the front open.
    for level in range(3):
        for i in range(3):
            box(-1.417,-.762-i*.212,Z+.037+level*.074,.129,.209,.075,'brick',bot=False)
        box(1.401,-.395,Z+.036+level*.072,.138,.155,.072,'brick',bot=False)

def pad():
    with placement((PX,PY,0)):
        box(0,0,.022,.80,.80,.018,'road','pad',bot=False,cut=.036)
        for s in [-1,1]:
            box(.388*s,0,.038,.028,.734,.037,'steel','frame',bot=False)
            for t in [-1,1]:
                box(.368*s,.363*t,.052,.078,.077,.021,'rod','ochre',bot=False)
                box(.363*s,.365*t,.064,.035,.019,.006,'frame',bot=False)
            box(.262*s,-.391,.033,.195,.026,.021,'frame',bot=False)
        box(0,.38,.044,.71,.045,.054,'frame','rod',bot=False)
        box(0,.32,.034,.53,.071,.013,'black','grate',bot=False)
        for x in [-.22,.22]:
            box(x,.37,.062,.041,.085,.063,'frame',bot=False)
        for s in [-1,1]:
            plane(s*.294,-.249,.032,.081,.20,'mat')

def ramp():
    # A true recessed trench between two separate wheel banks.
    with placement((X0,0,0)):
        box(0,.359,.026,.39,1.112,.023,'black','pit',bot=False)
        box(0,.916,.145,.86,.069,.246,'frame','steel',front='vent',bot=False)
        for x in [-.165,.165]:
            box(x,.356,.133,.035,1.082,.216,'black','frame',side='vent',bot=False)
        for i in range(5):
            box(0,.591+.066*i,.105+i*.033,.3,.074,.041,'frame','mat',bot=False)
        for s in [-1,1]:
            x=.327*s
            # Flared, packed-earth banks. Central ramp is lower at the mouth of the pit.
            with placement((x,0,0)):
                lo=[(-.175,-1.012,Z),(.175,-1.012,Z),(.175,.91,Z),(-.175,.91,Z)]
                if s==1:lo[1]=(.252,-1.012,Z);lo[2]=(.252,.91,Z)
                else:lo[0]=(-.252,-1.012,Z);lo[3]=(-.252,.91,Z)
                hi=[(-.165,-.196,.267),(.165,-.196,.267),(.165,.91,.267),(-.165,.91,.267)]
                loft(lo,hi,['road','earth','earth','earth'],'road')
                box(0,.355,.277,.335,1.135,.035,'frame','ramp',bot=False)
                girder((0,-1.013,.034),(0,-.199,.277),.334,'steel',.033,True)
                # Trackway panels on the incline with transverse traction cleats.
                p=lambda t: -.995+.793*t
                z=lambda t: .058+.236*t
                o.face([o.vert((u,p(v),z(v))) for u,v in ((-.152,0),(.152,0),(.152,1),(-.152,1))],'ramp')
                for i in range(9):
                    t=(i+.37)/9
                    box(0,p(t),z(t)+.001,.279,.022,.019,'frame','rod',bot=False)
                for u in [-.154,.154]:
                    girder((u,-1.02,.056),(u,-.196,.305),.021,'frame',.026,True)
                    box(u,.356,.303,.021,1.121,.026,'frame',bot=False)
                for y in [-.15,.358,.854]:
                    box(0,y,.298,.295,.035,.012,'frame',bot=False)
                box(0,.884,.327,.236,.07,.077,'steel',bot=False)

def truss(y,z,light=False):
    # Triangular Warren web on the two inclined upper chords
    x0,x1=xs
    def upper(x):
        return z+.127*(1-abs((x-X0)/.8775))
    girder((x0,y,z-.094),(x1,y,z-.094),.022,'frame')
    for end in xs:
        girder((end,y,z),(X0,y,z+.127),.03,'rod',.031,True)
    for i in range(8 if light else 12):
        n=8 if light else 12
        a,b=(x0+(x1-x0)*(i+k)/n for k in (0,1))
        if i%2:a,b=b,a
        wire((a,y,z-.092),(b,y,upper(b)),.014,'rod')
    if not light:
        for i in (2,4,6,8,10):
            x=x0+1.755*i/12
            girder((x,y,z-.094),(x,y,upper(x)),.012,'rod')

def post(x,y,height=1.105,detail=True):
    box(x,y,Z+.036,.096,.103,.074,'frame','ochre',bot=False)
    girder((x,y,.079),(x,y,height),.047,'rod',.048,True)
    if detail:
        for z in (.145,.732,1.02):
            box(x,y,z,.056,.057,.053,'frame',bot=False)
        box(x,y,1.127,.057,.061,.071,'ochre',bot=False)
def shelter():
    for x in xs:
        for y in ys:
            post(x,y)
            girder((x,y,.735),(x+(.204 if x<0 else -.204),y,.983),.022,'rod')
        for z in (1.064,.981):
            girder((x,ys[0]-.032,z),(x,ys[-1]+.027,z),.026,'rod',.021,True)
        for y,sg in zip(ys[::2],(1,-1)):
            girder((x,y,.662),(x,y+.249*sg,.982),.024,'rod')
        for y in [ys[0],ys[2]]:
            p=x+(-.093 if x<0 else .093)
            q=y+.096
            if y<0:
                # Anchor inside the wall, outside the stores and tipping frame.
                p,q=(-1.308,-.446) if x<0 else (.638,-.552)
            wire((x,y,1.112),(p,q,.044),.006)
            if y<0:
                wire((x,y,1.114),(p+.012,q+.009,.044),.004,'ties')
            tube((p,q,Z),(p,q,.088),.016,'frame',5,end='steel')
    for y in ys:truss(y,1.074)
    for x,z in ((X0,1.186),(X0-.447,1.119),(X0+.447,1.119)):
        girder((x,ys[0],z),(x,ys[-1],z),.018,'frame')
    # Packable shade curtains. Sides stay open below the valances.
    for x,s in zip(xs,(-1,1)):
        for j in (0,1):
            y=ys[j]
            depth=.29 if j else .20
            def cloth(u,v):
                return (x+s*(.034+.039*sin(u*pi)*(1-v)+.014*sin(u*7*pi+v)),
                        y+.024+.726*u,1.002-(1-v)*(depth+.054*sin(pi*u)+.01*sin(6*pi*u))-.04*sin(pi*u))
            patch(10,3,cloth,'team' if (j==0 and s==1 or j==1 and s==-1) else 'od' if j else 'canvas',flip=(s==-1))
            for u in (.09,.91):
                wire(cloth(u,0),(x,y+(.03 if u<.5 else .74),.41),.0045)
    for j in (0,1):
        x=xs[0]+.04+.839*j
        def flap(u,v):
            return (x+.837*u,1.193+.032*cos(u*6*pi+v),.321+.658*v-.053*sin(pi*u))
        patch(10,3,flap,'od' if j==1 else 'canvas')

def roof(u,v):
    # Crown along the centre purlin, hollows between ribs, flutter on free edges.
    x=X0+1.927*(u-.5)
    y=.42+1.755*(v-.5)
    rx=(x-X0)/.8775
    ry=(y-ys[0])/.775
    sag=abs(sin(pi*ry))
    side=max(0,(abs(rx)-1)*12)
    end=max(0,(abs(ry-1)-1)*8)
    z=1.128+.13*(1-abs(rx))-.087*sag*(.23+.77*abs(sin(2*pi*rx))) - .012*abs(sin(pi*rx*2))
    z+=.006*sin(u*43+v*6)*cos(v*32)+.004*sin(v*65-u*11)
    z-=side*(.079+.022*sin(v*37)+.035*sag)+end*(.078+.051*abs(sin(u*5*pi))+.014*sin(76*u))
    return x+.022*sin(34*v+u)*side,y+.024*sin(u*27+v)*end,z
def netting():
    patch(32,22,roof,'net',1.32,1.20)
    for i in [0,1]:
        for j in range(32):
            wire(roof(j/32,i),roof((j+1)/32,i),.005,'ties')
        for j in range(11):
            wire(roof(i,j/11),roof(i,(j+1)/11),.005,'ties')
    # Plain grey identification cloth stitched to the upper near bay.
    def cloth(u,v):
        x,y,z=roof(.533+u*.348,.178+v*.289)
        return x,y,z+.025+.005*sin(u*pi*5+v*3)*sin(v*pi)
    patch(14,10,cloth,'team')
    for side in (0,1):
        for u in (.018,.5,.982):
            a=V(cloth(u,side))
            b=V(roof(.533+u*.348,.164+.318*side))
            wire(a,b,.006,'ties')
            tube(a-V((0,0,.005)),a+V((0,0,.002)),.011,'frame',5,end='wire')

# The maintenance lorry is local to the centre of the slew ring.
TX,TY,TZ=.974,.363,.354
def wheel(x,y,z,sign,detail=True,burn=False):
    r=.106 if not burn else .082
    p=V((x,y,z))
    axis=V((sign,0,0))
    outer=p+axis*.047
    def point(s):return p+axis*s
    wall='burnt' if burn else 'rubber'
    if detail:
        tube(point(-.046),point(.037),r,'tread',12,wall,None,smooth=False)
        tube(point(.037),point(.052),r,wall,12,None,wall,.86)
        tube(point(.052),point(.057),r*.563,'black',10,None,'hub')
        tube(point(.057),point(.064),r*.222,'frame',8,None,'ochre')
    else:
        tube(point(-.042),outer,r,'burnt' if burn else 'tread',9,wall,wall)
        tube(outer,point(.054),r*.535,'black',7,None,'steel' if burn else 'hub')

def truck(detail=True):
    with placement((TX,TY,0)):
        box(0,-.129,.183,.293,1.218,.102,'black','frame')
        for y in [-.55,.103,.36]:
            tube((-.182,y,.126),(.182,y,.126),.038,'black',6)
            for s in [-1,1]:
                wheel(s*.19,y,.119,s,detail)
        box(0,.096,.292,.503,.852,.091,'ochre','sand',side='cab')
        box(0,.095,.345,.525,.863,.021,'steel','mat',bot=False)
        for s in [-1,1]:
            box(s*.196,.233,.237,.121,.515,.021,'frame','rod',bot=False)
            box(s*.19,-.565,.231,.141,.299,.029,'frame','ochre',bot=False)
            box(s*.2,-.188,.201,.094,.219,.146,'frame','ochre',side='vent')
            box(s*.216,-.407,.144,.086,.074,.07,'frame','mat')
            if detail:
                for t in [-1,1]:
                    girder((s*.233,-.56+t*.135,.242),(s*.233,-.56+t*.159,.162),.030,'frame',.023)
                    box(s*.256,.232+t*.238,.184,.022,.036,.116,'rubber')
                # Retractable stabilisers and jack feet.
                for y in (-.046,.495):
                    box(s*.228,y,.233,.177,.064,.067,'ochre')
                    tube((s*.305,y,.105),(s*.305,y,.338),.035,'rod',7,None,'frame')
                    tube((s*.305,y,.038),(s*.305,y,.119),.021,'steel',6)
                    box(s*.305,y,.031,.108,.097,.034,'frame',bot=False)
            else:
                box(s*.233,-.03,.198,.112,.083,.124,'ochre')
        # Set-back, bevelled cab and two separate windscreens.
        box(0,-.524,.316,.49,.376,.155,'sand','light',side='cab',cut=0)
        loft(rect(0,-.524,.387,.478,.363),rect(0,-.502,.568,.443,.303),
             ['glass','glass','ochre','glass'],'sand')
        for s in [-1,1]:
            girder((s*.235,-.705,.387),(s*.22,-.652,.571),.022,'sand',.02)
            girder((s*.236,-.347,.376),(s*.22,-.355,.573),.032,'rod',.031)
            if detail:
                girder((s*.235,-.441,.381),(s*.22,-.431,.566),.021,'rod',.016)
                box(s*.246,-.493,.35,.011,.074,.019,'frame')
                wire((s*.217,-.647,.52),(s*.287,-.637,.513),.009,'frame')
                box(s*.282,-.633,.477,.029,.037,.079,'frame',front='black')
                box(s*.177,-.336,.376,.064,.065,.225,'ochre',side='vent')
        girder((0,-.706,.388),(0,-.654,.572),.016,'sand',.02)
        box(0,-.51,.58,.477,.357,.031,'ochre','hood',cut=.022)
        box(0,-.728,.303,.443,.062,.153,'ochre','sand',front='grill')
        box(0,-.761,.311,.264,.015,.125,'frame',front='vent')
        box(0,-.767,.188,.516,.062,.069,'rod','light',front='ochre')
        for s in [-1,1]:
            box(.179*s,-.768,.26,.077,.024,.055,'frame',front='head')
            if detail:
                wire((.195*s,-.699,.406),(.042*s,-.686,.455),.005,'black')
                box(s*.112,-.808,.173,.039,.03,.045,'frame')
                box(s*.11,-.421,.604,.034,.142,.017,'rod')
                box(s*.107,.53,.257,.08,.03,.049,'frame',front='black')
        if detail:
            tube((-.17,-.286,.276),(-.17,-.286,.632),.024,'frame',8,None,'black')
            tube((-.17,-.286,.322),(-.17,-.286,.526),.032,'ochre',8)
            tube((-.17,-.286,.627),(-.186,-.244,.65),.02,'steel',8,None,'black')
            box(0,-.525,.598,.244,.136,.021,'frame','vent',bot=False)
            box(.04,-.239,.412,.274,.136,.124,'ochre','vent',side='grill')
        tube((0,0,.344),(0,0,TZ),.207,'frame',12,None,'steel')

def crane(fold=False):
    # Straight boom on a slew ring. Local Y is the direction of extension.
    with placement((TX,TY,TZ),pi if fold else -.366):
        tube((0,0,0),(0,0,.069),.175,'frame',12,None,'ochre')
        tube((0,0,.055),(0,0,.081),.184,'rod',12,None,'mat')
        box(0,-.095,.146,.326,.274,.136,'sand','hood',side='vent',cut=0)
        box(0,-.24,.142,.362,.116,.147,'ochre','sand',cut=.028)
        for s in (-1,1):
            girder((.093*s,-.137,.15),(.093*s,-.037,.307),.043,'rod',.105,True)
            girder((.093*s,.09,.11),(.093*s,-.037,.305),.042,'sand',.09,True)
        tube((-.135,-.04,.29),(.135,-.04,.29),.046,'frame',9,'hub','hub')
        tube((-.13,-.156,.252),(.13,-.156,.252),.056,'winch',9,'steel','hub',wrap=True)
        if not fold:
            box(-.157,-.063,.184,.097,.151,.176,'frame','rod',side='engine')
        start=V((0,-.046,.292))
        ang=.123 if fold else .704
        axis=V((0,cos(ang),sin(ang)))
        norm=V((0,-sin(ang),cos(ang)))
        length=.786 if fold else 1.154
        def pt(t,dz=0,x=0):return start+t*length*axis+dz*norm+V((x,0,0))
        for a,b,w,key in [(0,.571,.147,'boom'),(.56,.806,.109,'ochre'),(.802,.99,.077,'sand')]:
            girder(pt(a),pt(b),w,key,w*.935,True)
            girder(pt(b-.046),pt(b),w+.017,'frame',w+.017,True)
        girder(pt(.13),pt(.185),.157,'rod',.146,True)
        for s in [-1,1]:
            wire((.051*s,-.139,.278),pt(.935,.071,.041*s),.005,'wire')
            if not fold:
                a=V((.087*s,.112,.095))
                b=pt(.445,-.058,.085*s)
                tube(a,b,.017,'steel',7)
                tube(a,a.lerp(b,.71),.031,'rod',7,None,'frame')
                tube(pt(.444,-.056,s*.065),pt(.444,-.056,.116*s),.034,'frame',7,None,'hub')
                girder(pt(.221,.079,s*.039),pt(.531,.079,s*.039),.011,'frame')
        tip=pt(1)
        tube(tip-V((.084,0,0)),tip+V((.084,0,0)),.058,'frame',9,'hub','hub')
        for s in [-1,1]:
            girder(pt(.911,.015,.057*s),pt(1.018,0,.057*s),.029,'sand',.101,True)
        fall=.104 if fold else .535
        lower=tip-V((0,0,fall))
        for s in [-1,1]:
            wire(tip+V((s*.031,0,0)),lower+V((s*.018,0,0)),.006)
        box(*lower,.065,.081,.083,'frame','steel',side='hub',cut=0)
        if not fold:
            tube(lower-V((0,0,.086)),lower,.017,'steel',6)
            arc=[lower+V((0,.039*cos(t),-.098+.038*sin(t))) for t in (1.57,2.63,3.55,4.51,5.49,6.38)]
            for a,b in zip(arc,arc[1:]):tube(a,b,.013,'black',5)

# Workshop stores
def locker(x,y,z,w,l,h,k=0,detail=True):
    body,wallkey,doors=('rod','box','door') if not k else ('frame','box2','door2')
    box(x,y,z+h/2,w,l,h,wallkey,wallkey,front=doors,bot=False)
    if detail:
        for s in [-1,1]:
            for t in [-1,1]:
                box(x+s*(w/2-.009),y+t*(l/2-.009),z+h/2,.028,.029,h+.017,body,bot=False)
            box(x+s*w*.116,y-l/2-.009,z+h*.49,.012,.013,h*.84,body,bot=False)
            box(x,y-l/2-.005,z+h*.5+s*h*.479,w,.022,.026,body,bot=False)
            box(x+s*(w/2-.013),y,z+h,.024,l,.023,body,bot=False)
        box(x,y,z+h+.008,w*.58,l*.65,.022,body,'vent',bot=False)

def oil(x,y,z,k='drab',detail=True):
    tube((x,y,z),(x,y,z+.192),.069,k,10 if detail else 7,None,'lid')
    if detail:
        tube((x+.027,y+.017,z+.191),(x+.027,y+.017,z+.201),.011,'frame',6,end='steel')
        for h in (.055,.141):
            tube((x,y,z+h-.005),(x,y,z+h+.005),.072,'frame',10)

def tyre_rack(x,y,z):
    with placement((x,y,z)):
        for s in [-1,1]:
            box(0,s*.068,.06,.443,.022,.031,'frame')
            box(s*.214,0,.099,.022,.184,.198,'frame',bot=False)
        for s in [-1,1]:
            box(0,s*.102,.108,.457,.019,.031,'rod')
        for x in [-.154,-.051,.052,.155]:
            # Hollow spare tyres
            tube((x-.037,0,.129),(x+.037,0,.129),.114,'tread',10)
            tube((x-.037,0,.129),(x+.037,0,.129),.058,'black',10)
            for t in (-1,1):
                p=(x+t*.037,0,.129)
                tube(p,(p[0]+t*.005,0,.129),.114,'rubber',10,taper=.512)
def equipment():
    # A narrow line of tool chests and stores keeps the wheel paths free.
    locker(-1.185,-.72,Z,.318,.469,.261,1)
    locker(-1.165,-1.088,Z,.349,.231,.276,0)

    # Freestanding motor on a wheeled support, accessories and twin cylinder heads.
    with placement((-1.167,-1.347,Z),-.102):
        for s in [-1,1]:
            box(.065*s,0,.029,.034,.239,.033,'frame',bot=False)
            for yy in [-.102,.102]:
                tube((s*.068,yy,.015),(s*.087,yy,.015),.015,'rubber',6,end='hub')
            box(.063*s,.033,.084,.021,.048,.134,'rod')
            box(.037*s,-.009,.186,.059,.146,.075,'engine','vent')
            tube((s*.043,-.098,.171),(s*.043,-.121,.171),.031,'black',7,None,'hub')
        for j in range(4):
            pipe=.066-.038*j
            tube((.053,pipe,.179),(.093,pipe,.136),.013,'steel',5)
        tube((.092,-.089,.135),(.092,.079,.135),.016,'frame',6,'black','black')
        box(0,0,.119,.135,.177,.078,'black',front='engine')
        tube((0,-.089,.127),(0,-.122,.127),.048,'steel',8,None,'hub')
        tube((-.068,.041,.203),(.081,.041,.203),.023,'steel',7,'black','black')
        tube((.078,.041,.196),(.078,.041,.256),.028,'frame',7,None,'vent')
    with placement((-1.179,-.721,.296),pi/2):tyre_rack(0,0,0)
    # Workbench beside the pit and two small parts bins.
    with placement((-.967,.105,Z),pi/2):
        for s in [-1,1]:
            box(s*.197,0,.138,.054,.184,.274,'frame','rod',front='vent',bot=False)
        box(0,0,.279,.521,.227,.041,'frame','plank')
        box(.071,0,.327,.143,.089,.071,'frame','crate',bot=False)
        box(-.119,-.077,.334,.089,.088,.072,'steel','engine',bot=False)
        box(-.126,-.096,.382,.054,.109,.032,'black')
    for x,y,k in ((.388,-.711,'barrel'),(.464,-.581,'drab'),(.327,-.484,'drab'),(.429,-.34,'barrel')):
        oil(x,y,Z,k)
    oil(.395,-.557,Z+.193,'drab')
    for i in range(3):
        oil(.797+.173*i,1.129,Z,'drab' if i%2 else 'barrel',False)
    box(.207,1.11,.146,.319,.233,.267,'crate',bot=False)

def scaffold():
    yard()
    pad()
    truck(False)
    crane(True)
    wall(-.19,1.398,0,2.439,8,2)
    wall(-1.397,.615,pi/2,1.338,4,2)
    wall(1.397,.706,pi/2,1.148,4,1)
    for x,y in [(xs[0],ys[2]),(xs[1],ys[2]),(xs[0],ys[1]),(xs[1],ys[0])]:
        post(x,y,1.09,False)
        p=(x+(.114 if x<0 else -.162),y-.397,.047)
        wire((x,y,.964),p,.007)
        box(*p,.044,.051,.071,'frame',bot=False)
    truss(ys[2],1.058,True)
    girder((xs[0],ys[1],1.057),(xs[0],ys[2],1.057),.038,'rod')
    # Two unmounted trusses are lying flat across timber sleepers.
    for x in (-.969,.22):
        box(x,.235,.047,.099,.91,.069,'plank',bot=False)
        box(x,-.596,.053,.115,.506,.079,'plank',bot=False)
    for y in [-.045,.295]:
        with placement((0,y,.108),rotation(-pi/2,'X')):
            truss(0,0,True)
    for j in range(2):
        for i in range(5-j):
            y=-.784+.09*i+.035*j
            girder((-1.202,y,.136+.068*j),(.339,y,.136+.068*j),.061,'frame' if j==0 else 'rod',.061,True)
    for x in [-1.04,.093]:
        box(x,-.607,.245,.04,.377,.026,'ties',bot=False)
    with placement((-.348,-1.073,.144),-.083):
        tube((-.625,0,0),(.625,0,0),.111,'od',10,'ties','ties',wrap=True)
        def roll(u,v):
            r=.122+.009*sin(u*17+v*3)
            return (-.629+u*1.259,r*sin(v*pi*2),r*cos(v*pi*2))
        patch(10,9,roll,'net',1.29,.7)
        for x in (-.556,-.1,.436):
            tube((x-.025,0,0),(x+.025,0,0),.137,'ties',9)
    for x,y,z,w,l,h in [(-1.187,-1.113,Z,.343,.43,.306),(-1.192,-1.192,.321,.309,.218,.187),
                       (-.953,.886,Z,.316,.297,.264),(-.62,.87,Z,.299,.318,.246),
                       (-.814,.841,.28,.291,.271,.205),(-.202,.873,Z,.454,.355,.194)]:
        box(x,y,z+h/2,w,l,h,'crate2' if z>.1 else 'crate',bot=False)
        for t in [-1,1]:box(x+t*w*.356,y,z+h,.027,l,.019,'frame',bot=False)
    for i in (0,1):oil(.191+i*.163,.95,.014,'drab',False)
    box(-1.143,-.31,.055,.145,.156,.081,'frame',bot=False)

def hulk():
    with placement((TX,TY,0),-.044):
        box(0,-.133,.128,.397,1.167,.129,'burnt','engine')
        for y in (-.561,.107,.363):
            for s in (-1,1):
                wheel(.194*s,y,.095,s,False,True)
        box(0,.098,.195,.486,.855,.061,'burnt','vent')
        box(0,-.514,.212,.474,.414,.089,'burnt','black',front='grill')
        for s in [-1,1]:
            box(.202*s,-.164,.175,.084,.216,.115,'burnt',side='grill')
            girder((s*.247,-.722,.214),(s*.193,-.638,.338),.024,'burnt')
            girder((s*.238,-.302,.221),(s*.186,-.36,.364),.027,'steel')
            girder((s*.234,-.336,.216),(s*.171,-.289,.247),.034,'burnt')
            girder((s*.224,-.751,.225),(s*.233,-.475,.215),.048,'steel',.021,True)
        box(0,-.487,.278,.169,.19,.062,'black','engine')
        with placement((.011,-.5,.337),rotation(.108,'Y')@rotation(.096,'X')):
            box(0,0,0,.426,.297,.022,'burnt','burnt')
        with placement((.018,-.775,.098),-.168):
            box(0,0,0,.52,.061,.083,'frame',front='burnt')
        tube((0,0,.211),(0,0,.285),.172,'burnt',10,None,'engine')
        girder((0,.109,.288),(-.284,.361,.214),.121,'burnt',.112,True)
        girder((-.281,.351,.221),(-.647,.583,.045),.086,'frame',.075,True)
        tube((-.56,.605,.071),(-.687,.581,.071),.061,'black',8,'burnt','hub')

def rubble():
    # Low folded beams, a torn canopy and remains of the motor lorry.
    yard()
    plane(.121,.104,.015,2.68,2.53,'scorch')
    plane(.968,-.995,.018,.79,.784,'road')
    for i in [-1,1]:
        girder((.977+i*.38,-1.34,.034),(.966+i*.37,-.615,.042),.041,'burnt',.024,True)
    hulk()
    wall(-.202,1.39,0,2.375,8,2,True)
    wall(-1.389,.087,pi/2,2.255,7,2,True)
    wall(1.383,.34,pi/2,1.73,5,1,True)
    for x in (-.659,.008):
        with placement((x,-.466,.023),rng.uniform(-.122,.122)):
            girder((0,-.512,.011),(0,.22,.048),.295,'mat',.031,True)
            girder((0,.22,.055),(0,.804,.047),.298,'burnt',.044,True)
            for dx in (-.15,.15):girder((dx,-.52,.01),(dx,.236,.061),.025,'frame')
    for x in xs:
        for y in ys:
            box(x,y,.06,.105,.11,.09,'burnt',bot=False)
            girder((x,y,.073),(x+rng.uniform(-.075,.044),y+.028,rng.uniform(.151,.327)),.046,'frame',.047,True)
    for y,ang in [(-.356,.152),(.338,-.226),(.882,.078)]:
        with placement((X0,y,0),ang):
            curve=[(-.872,-.071,.084),(-.542,.047,.235),(-.124,.103,.116),(.207,-.022,.174),(.582,-.12,.065),(.88,-.077,.171)]
            for i,(p,q) in enumerate(zip(curve,curve[1:])):
                a=V(p)+V((0,.109,.063));b=V(q)+V((0,.109,.063))
                girder(p,q,.029,'frame',.026)
                girder(a,b,.024,'rod')
                wire(p,b,.016,'burnt');wire(a,q,.013,'rod')
    for p,q,r in [((-1.2,-.41,.116),(-.707,-.055,.249),(-.8,.967,.157)),
                  ((.39,-.783,.044),(.479,-.116,.228),(.227,1.222,.096)),
                  ((-.844,-.813,.117),(-.455,-.397,.226),(.339,.124,.232))]:
        girder(p,q,.044,'burnt',.052,True)
        girder(q,r,.044,'rod',.048,True)
    def heap(u,v):
        x=-1.04+1.277*u+.092*sin(4*pi*v+u)
        y=-.315+1.13*v+.093*cos(4*pi*u+v)
        t=sin(pi*u)*sin(pi*v)
        z=.074+.185*t+.058*sin(18*u+8*v)+.035*cos(22*v+4*u)+.039*sin(56*u+8*v)
        return x,y,min(.371,max(.035,z))
    patch(18,14,heap,'net',1.75,1.55)
    for x,y,k,angle in [(-1.124,-.872,0,.29),(.263,-.816,1,-.29)]:
        with placement((x,y,.055),rotation(angle)@rotation(-.201,'X')):
            locker(0,0,0,.33,.357,.202,k,False)
            girder((-.159,-.176,.019),(-.154,-.176,.235),.022,'burnt')
            girder((-.171,-.176,.211),(.17,-.172,.191),.027,'frame',.024,True)
    for x,y,angle in [(-.893,-1.21,.437),(.41,-1.12,-.92),(-1.003,.91,1.5),(.818,-.564,.3)]:
        with placement((x,y,.091),angle):
            tube((-.11,0,0),(.098,0,0),.072,rng.choice(['burnt','drab','barrel']),8,'lid','burnt')
    for i in range(51):
        x,y=rng.uniform(-1.237,1.246),rng.uniform(-1.298,1.265)
        k=rng.choice(['burnt','black','earth','frame','ochre'])
        with placement((x,y,.022),rng.uniform(-pi,pi)):
            if i%4==0:
                girder((-.106,0,.015),(.11,.054,.058),.038,k,.024,True)
            else:
                w=rng.uniform(.031,.121)
                loft(rect(0,0,0,w,w*.694),rect(.011,0,w*.53,w*.528,w*.405),k,k)

# Export, glTF image audit and fresh-process verification.
def assemble():
    global root,o,rng
    setup()
    rng=random.Random(791)
    root=empty('IraqMotorPool',(0,0,0))
    drop=empty('DropOff',(PX,PY,0))
    drop.parent=root
    parts={}
    for name,builders in [('Base',[yard,walls,pad,ramp,shelter,truck,equipment]),
                          ('Net',[netting]),('Crane',[crane]),('Scaffold',[scaffold]),('Rubble',[rubble])]:
        o=Part(name,(TX,TY,TZ) if name=='Crane' else (0,0,0))
        for build in builders:build()
        parts[name]=o.done()
    bpy.context.view_layer.update()
    return parts

target=D/'motor-pool.glb'
def read_glb():
    data=target.read_bytes()
    magic,ver,size,length,fmt=struct.unpack_from('<4sIIII',data)
    assert magic==b'glTF' and ver==2 and size==len(data)
    return json.loads(data[20:20+length]),data[20+length:]
def export():
    bpy.ops.export_scene.gltf(filepath=str(target),export_format='GLB',
        export_yup=True,export_apply=True,export_materials='EXPORT',
        export_animations=False,export_lights=False,export_cameras=False,
        export_image_format='AUTO',export_keep_originals=False,export_jpeg_quality=88)
    doc,tail=read_glb()
    # The exporter can map Blender's dithered alpha to BLEND. The game needs
    # hard cutouts with depth writes, including on the two alternate states.
    for m in doc['materials']:
        m['doubleSided']=True
        if m['name']=='Net':
            m['alphaMode']='MASK'
            m['alphaCutoff']=.5
    # Materials share the same sampler and texture, as well as image bytes.
    old=doc['textures']
    doc['textures']=[]
    for m in doc['materials']:
        ref=m['pbrMetallicRoughness']['baseColorTexture']
        item=old[ref['index']]
        if item not in doc['textures']:doc['textures'].append(item)
        ref['index']=doc['textures'].index(item)
    data=json.dumps(doc,separators=(',',':')).encode()
    data+=b' '*(-len(data)%4)
    target.write_bytes(struct.pack('<4sIIII',b'glTF',2,20+len(data)+len(tail),len(data),0x4E4F534A)+data+tail)
    log('Packed',target.stat().st_size,'bytes',doc['images'])

def bounds(objects):
    coords=[ob.matrix_world@v.co for ob in objects if ob.type=='MESH' for v in ob.data.vertices]
    low=V(map(min,zip(*coords)))
    high=V(map(max,zip(*coords)))
    return low,high,high-low

def verify():
    bpy.ops.import_scene.gltf(filepath=str(target))
    bpy.context.view_layer.update()
    obs=list(scene.objects)
    names={a.name for a in obs}
    count={}
    fmt=lambda p:', '.join('%.4f'%v for v in p)
    rows=[]
    for ob in sorted(obs,key=lambda a:a.name):
        par=ob.parent.name if ob.parent else '—'
        n=sum(len(f.vertices)-2 for f in ob.data.polygons) if ob.type=='MESH' else 0
        count[ob.name]=n
        print(ob.name,par,n,'triangles, origin',fmt(ob.matrix_world.translation))
        rows.append(f'| {ob.name} | {par} | {n:,} |')
    total=sum(count.values())
    print('Total',total)
    boxes={}
    for label,active in [('All nodes',names),('Finished',{'Base','Net','Crane'}),('Scaffold',{'Scaffold'}),('Rubble',{'Rubble'})]:
        boxes[label]=bounds([a for a in obs if a.name in active])
        print(label,'min, max, dimensions',*[fmt(p) for p in boxes[label]])
    doc,tail=read_glb()
    mats=sorted({m.name for ob in obs if ob.type=='MESH' for m in ob.data.materials})
    print('Materials',mats)
    print('File size',target.stat().st_size,'bytes')
    images=[]
    for im in doc['images']:
        print('Image',im)
        assert 'bufferView' in im and 'uri' not in im
        view=doc['bufferViews'][im['bufferView']]
        i=view.get('byteOffset',0)+8
        assert tail[i:i+2] in (b'\xff\xd8',b'\x89P')
        images.append(im['mimeType'])
    print('Image dimensions', [(im.name,tuple(im.size)) for im in bpy.data.images])
    assert len(doc['textures'])==2
    assert sorted(images)==['image/jpeg','image/png']
    for ob in obs:
        if ob.type=='MESH':
            assert len(ob.data.uv_layers)==1
            assert all(face.area>0 for face in ob.data.polygons)
    top_areas={}
    canopy=scene.objects['Net'].data
    for face in canopy.polygons:
        key=canopy.materials[face.material_index].name
        top_areas[key]=top_areas.get(key,0)+abs(face.normal.z)*face.area
    ratio=top_areas['TeamColor']/top_areas['Net']
    print('Roof panel coverage',ratio)
    assert .08 <= ratio <= .12
    assert (2048,2048) in [tuple(im.size) for im in bpy.data.images]
    assert (512,512) in [tuple(im.size) for im in bpy.data.images]
    assert len(mats)<=6 and 'TeamColor' in mats
    assert next(m for m in doc['materials'] if m['name']=='Net')['alphaMode']=='MASK'
    assert names=={'IraqMotorPool','Base','Crane','Net','DropOff','Scaffold','Rubble'}
    for ob in obs:
        if ob.name=='IraqMotorPool':
            assert not ob.parent and ob.location.length<.0001
        else:assert ob.parent.name=='IraqMotorPool'
    assert (scene.objects['DropOff'].matrix_world.translation-V((PX,PY,0))).length<.0001
    assert (scene.objects['Crane'].matrix_world.translation-V((TX,TY,TZ))).length<.0001
    for label,(lo,hi,dim) in boxes.items():
        assert max(abs(dim.x-3),abs(dim.y-3))<.03
        assert min(lo.x,lo.y)>=-1.5001 and max(hi.x,hi.y)<=1.5001
        assert lo.z>=-.0001 and hi.z<=(.4 if label=='Rubble' else 1.6001)
    assert not any(doc.get(key) for key in ('animations','cameras','lights'))
    assert 8000<=total<=16000 and target.stat().st_size<5000000
    notes=['# Iraq Motor Pool','',f'`motor-pool.glb` weighs **{target.stat().st_size:,} bytes** and contains **{total:,} triangles** across all three states. These measurements come from a fresh Blender {bpy.app.version_string} import.',
           '','| Object | Parent | Triangles |','| --- | --- | ---: |',*rows,'',
           'Show Base, Net and Crane together. During construction show only Scaffold. After destruction show only Rubble. All three versions occupy the same space. A viewer that displays all nodes at once will show overlapping geometry.',
           '', '## Dimensions in tiles','',
           'The table uses Blender coordinates with Z up. The exit faces Blender −Y, exported as glTF +Z. The root is at ground centre.','',
           '| State | Minimum XYZ | Maximum XYZ | Size XYZ |','| --- | --- | --- | --- |']
    notes += [f'| {label} | {fmt(lo)} | {fmt(hi)} | {fmt(dim)} |' for label,(lo,hi,dim) in boxes.items()]
    notes += ['',f'The glTF DropOff origin is ({PX}, 0, {-PY}). The glTF Crane origin is ({TX}, {TZ}, {-TY}). Rotate Crane around local Y in glTF.','',
              '## Surfaces and verification','',
              'Materials are '+', '.join(mats)+f'. TeamColor uses weathered grey fabric on the roof and side valances. The recognition cloth covers {100*ratio:.1f}% of the net in plan.',
              '', 'One UV channel uses a 2048 × 2048 JPEG colour atlas baked procedurally at quality 88. Repeated details share UV islands. The net uses a repeating 512 × 512 RGBA PNG with alpha masking. Both images have a bufferView and neither has a URI. No lighting, cameras or animation are exported.',
              '', '## Rebuild','',
              '`/opt/homebrew/bin/blender -b --factory-startup --python build_motor_pool.py`','',
              'To repeat the independent import checks and regenerate these notes, append `-- --check` to that command.',
              '', 'The model is a low-poly game asset. The pit is recessed into the raised service banks and stops at ground level. Small fasteners, grille slots and tread details are baked into the atlas. The preview desert outside the square is render scenery only.']
    (D/'NOTES.md').write_text('\n'.join(notes)+'\n')
    log('All import checks passed')

def lighting():
    # Sun and sky plus procedural desert, all added after export.
    scene.render.engine='CYCLES'
    scene.cycles.samples=6 if draft else 8
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_min_samples=4
    scene.cycles.adaptive_threshold=.082
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.cycles.diffuse_bounces=2
    scene.cycles.transparent_max_bounces=8
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='Khronos PBR Neutral'
    scene.world=bpy.data.worlds.new('Open sky')
    if scene.world.node_tree is None:scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes['Background']
    bg.inputs[0].default_value=(.80,.872,1,1)
    bg.inputs[1].default_value=.53
    sun=bpy.data.lights.new('Noon','SUN')
    sun.energy=3.48
    sun.angle=.043
    sun.color=(1,.961,.874)
    ob=bpy.data.objects.new('Noon',sun)
    scene.collection.objects.link(ob)
    ob.rotation_euler=V((-.445,-.458,1)).to_track_quat('Z','Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,-.001))
    sand=bpy.data.materials.new('Preview desert')
    bpy.context.object.data.materials.append(sand)
    if sand.node_tree is None:sand.use_nodes=True
    tree=sand.node_tree
    nodes=tree.nodes
    link=tree.links.new
    bs=nodes['Principled BSDF']
    bs.inputs['Roughness'].default_value=.97
    co=nodes.new('ShaderNodeTexCoord').outputs['Object']
    def pattern(scale,detail):
        node=nodes.new('ShaderNodeTexNoise')
        link(co,node.inputs[0])
        node.inputs['Scale'].default_value=scale
        node.inputs['Detail'].default_value=detail
        node.inputs['Roughness'].default_value=.74
        return node.outputs['Fac']
    mix=nodes.new('ShaderNodeMixRGB')
    mix.inputs[0].default_value=.39
    link(pattern(2.2,7),mix.inputs[1])
    small=pattern(129,3)
    link(small,mix.inputs[2])
    r=nodes.new('ShaderNodeValToRGB')
    link(mix.outputs[0],r.inputs[0])
    r.color_ramp.elements[0].position=.23
    r.color_ramp.elements[0].color=(.179,.125,.071,1)
    r.color_ramp.elements[1].position=.751
    r.color_ramp.elements[1].color=(.542,.404,.281,1)
    link(r.outputs[0],bs.inputs[0])
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.49
    bump.inputs['Distance'].default_value=.0038
    link(small,bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    cam=bpy.data.cameras.new('Inspection')
    scene.camera=bpy.data.objects.new('Inspection',cam)
    scene.collection.objects.link(scene.camera)
    elev=math.radians(50)
    az=math.radians(29)
    axis=V((sin(az)*cos(elev),-cos(az)*cos(elev),sin(elev)))
    scene.camera.location=axis*8+V((0,0,.327))
    scene.camera.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    cam.type='ORTHO'
    cam.ortho_scale=4.69

def previews(parts):
    lighting()
    def shot(filename,show,w,h):
        for k,ob in parts.items():
            ob.hide_render=k not in show
        scene.render.resolution_x=w
        scene.render.resolution_y=h
        scene.render.filepath=str(D/filename)
        log('Rendering',filename)
        bpy.ops.render.render(write_still=True)
    shot('preview.png',['Base','Net','Crane'],*([(1000,844),(1360,1148)][not draft]))
    scene.cycles.samples=6
    w,h=(728,612) if draft else (960,810)
    buf=bytearray(2*w*h*3)
    for k,name in enumerate(('Scaffold','Rubble')):
        shot('_state.png',[name],w,h)
        pic=bpy.data.images.load(str(D/'_state.png'),check_existing=False)
        pixels=array('f',[0])*(4*w*h)
        pic.pixels.foreach_get(pixels)
        bpy.data.images.remove(pic)
        for j in range(h):
            a=j*w*4
            strip=pixels[a:a+w*4]
            b=(j*2+k)*w*3
            buf[b:b+w*3]=bytes(int(p*255+.5) for i,p in enumerate(strip) if i%4!=3)
    png('preview-states.png',2*w,h,buf)
    Path('_state.png').unlink()
    log('Previews complete')

# BUILD START
draft='--draft' in sys.argv
if '--check' in sys.argv:
    verify()
else:
    if not draft or not (D/'_yard.jpg').exists():
        bake_scrim()
        bake_sheet()
    parts=assemble()
    export()
    previews(parts)
    if not draft:
        for name in ('_yard.jpg','_net.png'):
            (D/name).unlink()
