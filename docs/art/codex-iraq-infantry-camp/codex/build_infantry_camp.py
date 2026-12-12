"""Original Iraqi mobile barracks. Run with Blender 5.3 in background mode.
All distances are tiles. The unrotated gate faces -Y. No external asset inputs.
"""
import bpy
from mathutils import Vector, Matrix, noise
from pathlib import Path
import struct, json, zlib, math, random, sys, subprocess
from math import sin, cos, pi, tau, atan2

HERE = Path.cwd()
GLB = HERE / 'infantry-camp.glb'
ATLAS = HERE / '.weave.jpg'
SCRATCH = HERE / '.bake.png'
SCREEN = HERE / '.mesh.png'
ARGS = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
def log(*a):
    print(*a, flush=True)
def clamp(x, lo=0., hi=1.):
    return lo if x<lo else hi if x>hi else x
def lerp(a,b,k):
    return a + (b-a)*k
def fade(x):
    return clamp(1-abs(x))
def color(c):
    return tuple(bytes.fromhex(c))

# Each physical panel has a mapping into one common atlas. Identical components
# instance the same islands. The CPU bake samples in panel space, which lets
# hems, piping, track imprints and dirt stay aligned with the geometry.
rects = {}
def swatch(key, x,y,w,h, c, kind='metal'):
    rects[key] = (x,y,w,h,color(c),kind)
swatch('soil',0,0,1024,1024,'a58c68','soil')
swatch('pad',1024,0,320,320,'957e60','pad')
swatch('soot',1344,0,192,192,'a58c68','scar')
swatch('torn',1344,192,192,320,'908060','rag')
swatch('remnant',1024,320,320,192,'6a634a','rag')
for i,c in enumerate(('b7a780','ab9a77','bfb08c','a49675','a1987a','b9a984','b09e7c','968c6a')):
    swatch('bag'+str(i),1536+256*(i%2),128*(i//2),256,128,c,'sack')
for i,c in enumerate(('a38865','997e5d','ac8d6e','9e8061','ae926c','937859','886d51','a58561')):
    swatch('mud'+str(i),1024+256*(i%2),512+128*(i//2),256,128,c,'mud')
for i,(key,c) in enumerate((
    ('iron','544e40'),('rust','695844'),('cord','776a4c'),('binding','897858'),
    ('rubber','302e2a'),('shade','201f1c'),('sand','bba67e'),('lamp','eadcb2'),
    ('strap','625941'),('lip','746959'),('wood','806545'),('beam','aa8d62'),
    ('olive','666246'),('drab','45432e'),('pipe','938665'),('rim','99876a'))):
    swatch(key,1536+i%4*128,512+i//4*128,128,128,c, 'grain' if key in ('wood','beam') else 'metal')
for i,(key,c) in enumerate((('dune','b49f75'),('honey','beaa80'),('sage','797454'),('team','939292'))):
    swatch(key,i*512,1024,512,512,c,'fly')
for i,(key,c) in enumerate((('tent','ad986f'),('khaki','b9a57d'),('green','676444'),('awning','ae9d77'))):
    swatch(key,i*512,1536,512,256,c,'side' if i!=3 else 'fly')
for i,(key,c,kind) in enumerate((('door','aa956d','side'),('screen','453f30','screen'),('crate','8d7654','crate'),
                    ('tank','c1ad86','tank'),('slat','998058','slat'),('tread','3c3832','tread'),
                    ('mat','746859','mat'),('bale','898363','side'))):
    swatch(key,i*256,1792,256,256,c,kind)

def write_png(path, n, rows, alpha=False):
    def chunk(tag,body):
        return struct.pack('>I',len(body))+tag+body+struct.pack('>I',zlib.crc32(tag+body))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',n,n,8,6 if alpha else 2,0,0,0))
        +chunk(b'IDAT',zlib.compress(b''.join(b'\x00'+bytes(row) for row in reversed(rows)),2))+chunk(b'IEND',b''))

N = noise.noise
def baked_rgb(rows, ox,oy,w,h,base,kind,rng):
    seed = rng.uniform(1,200)
    soil = kind in ('soil','pad')
    cloth = kind in ('fly','side','rag')
    # UV margins are filled with clamped texels to suppress bleeding.
    for j in range(h):
        row = rows[oy+j]
        v = clamp((j-4)/(h-9))
        for i in range(w):
            u = clamp((i-4)/(w-9))
            X,Y = i+seed*21,j+seed*9
            grain = rng.random()-.5
            a=N((X*.017,Y*.017,seed))
            b=N((X*.064,Y*.064,1.2))
            c=N((X*.28,Y*.28,seed))
            d=min(u,1-u,v,1-v)
            dust=0.
            k = 15*a + 10*b + 7*c + grain*10
            if soil:
                # Gravel, compacted ruts and an irregular wind-scoured apron.
                cloud=N((X*.005,Y*.005,4.1))
                k=k*1.9+cloud*22+grain*19
                chips=N((X*.22,Y*.22,1.4))
                if chips>.31:
                    k+=30*fade((chips-.47)*6)-22*fade((chips-.32)*18)
                if kind=='pad':
                    k-=32*fade(d*15)+9*fade(d*4)
                    patch=(u-.73)**2+(v-.62)**2*.68-.010-a*.035-b*.008
                    k-=40*clamp(-patch*150)
                    k-=32*fade(((u-.31)**2+(v-.85)**2)*390+2*b)
                    px,py=u,v
                else:
                    # Contact soil and the worn central footpath.
                    k-=24*fade((d-.035)*20)+14*fade(d*8)
                    k+=12*fade((u-.5)*11)*(1-v)
                    if v>.52:
                        k-=22*clamp((v-.52)*29)*fade(((u-.5+.14)%.28-.14)*6)
                    k-=15*fade((u-.225)*5)*fade((v-.365)*6)
                    px,py=(u-.68)*3.75,(v-.01)*3.75
                if kind=='pad' or py<.1:
                    for s in (.224,.766):
                        q=(px-s+.035*(py-.33)**2+.005*b)
                        rr=fade(q*13)*clamp(2.7-py*2.6+a*.3)
                        k-=rr*(29+17*fade((((py+abs(q)*.42)*23)%1-.5)*3.9))
                        k+=6*fade((abs(q)-.075)*55)
                if kind=='soil':
                    rut=u-.57-.26*sin(v*3.7+.86)-.003*b
                    k-=fade((abs(rut)-.066)*37)*clamp((.51-v)*6)*(13+6*sin(v*152))
            elif cloth:
                # Lifted ridge, tension folds, sun fading and rain streaks.
                wave=N((u*24,v*2.7,seed))
                streak=N((u*91,v*4,seed))
                k+=wave*24+streak*18+grain*11+(v-.52)*23
                k-=clamp((.4-v)+streak*.3)*20
                k-=17*fade((u-.02)*33)*clamp(1.2-v*1.6)
                k+=11*a+7*b
                k-=24*fade(d*15)+26*fade((d-.027)*190)
                k+=11*fade((d-.038)*250)
                k-=11*fade((d-.046)*400)*(i%7<4 or j%8<3)
                if kind=='rag':
                    k-=clamp(.79-v+a*.7)*66+clamp(.13+sin(u*22+v*9)*.19+b)*38
                    k-=clamp(.3-d)*93
                    k+=grain*27+16*sin(u*25+v*8+a)
                elif kind=='fly':
                    m = min(u,1-u)
                    f = min(v,1-v)
                    k+=15*sin(atan2(f,m)*22+3*a+2*f)*clamp(1.1-2.9*(m+f))
                    k-=10*fade((v-.08)*120)
                    k+=6*fade((v-.09)*140)
                    k-=9*fade((u-.51)*45)*fade((v-.27)*3)
                else:
                    k-=26*clamp(1-v*4+a*.4)
                    k-=20*fade((v-.106)*130)
                    k+=13*fade((v-.12)*140)
                    k-=12*fade((u-.51)*160)
                    k+=10*sin((u+wave*.012)*67)*(.9-v)
                dust=clamp(.16-v*.53+a*.05)
            elif kind=='scar':
                radial=math.hypot(u-.5,v-.5)
                k=k*2.4+25*grain-91*clamp((.435-radial+.19*a+.094*b)*6)
            elif kind=='sack':
                m=min(u,1-u)
                f=min(v,1-v)
                k+=10*sin(atan2(f,m)*19+a*4)*clamp(1-2.8*(f+m))+6*grain
                k+=2-40*fade(m*8)-31*fade(f*5)-17*fade((f-.09)*55)+8*b+10*grain
                k-=21*fade((m+.009*b-.112)*56)*fade((v-.5)*3)
                k+=10*sin(v*16+2*a)*fade(m*4.9)
                k-=14*fade((m-.044)*88)
                k+=6*fade((f-.122)*85)
            elif kind=='mud':
                k=k*1.85+14*grain-21*fade((d+.019*b)*12)-18*fade((d+.012*c)*47)+6*(v-.45)
            elif kind=='screen':
                k=k*.55-13*fade(d*9)+6*sin(v*119)+5*sin(u*131)-17*fade((v-.85)*8)
            elif kind in ('crate','grain','slat'):
                k+=N((u*6,v*64,seed))*24+N((u*3,v*22,seed))*16
                if kind!='grain':
                    q=(v*(4 if kind=='crate' else 6))%1
                    k-=35*fade(min(q,1-q)*18)
                    k+=13*fade((q-.087)*17)
                    k-=17*fade(d*17)
                    if kind=='crate':
                        m=min(u,1-u)
                        if m<.11:
                            k+=11-36*fade((m-.098)*48)-36*fade((m-.05)*78)*fade((min(v,1-v)-.13)*41)
            elif kind=='tread':
                k=k*.65+10-19*fade((abs(((u+.12*abs(v-.5))*7)%1-.5))*7)-17*fade((abs(v-.5)-.27)*26)
            elif kind=='mat':
                k-=24*fade(d*14)+16*fade((d-.055)*85)
                k+=12*fade((d-.075)*85)
                if d>.09:
                    k-=16*fade(((v*14) % 1-.5)*6)
            else:
                k+=N((u*42,v*4,seed))*17+grain*8-8*fade(d*11)
                k-=16*fade((d+.009*c)*22)+13*fade((d+.01*b)*103)
                k+=7*fade((d-.059)*70)
                dust=clamp(.26-.57*v+a*.15)
                if kind=='tank':
                    k+=15*sin(tau*v)-5+12*b-24*fade((v-.907)*12)
                    k-=22*fade((min(u,1-u)-.105)*67)
                    k-=19*fade((v-.53)*137)
                    k+=10*fade((v-.54)*144)
            if base[0]<80:
                k*=.6
            ii=(ox+i)*3
            for ch,cc in enumerate(base):
                row[ii+ch]=int(clamp(lerp(cc,(157,134,100)[ch],dust)+k,6,244))

def bake_net():
    # Distort a knotted diamond mesh, then add irregular leaf-cut fabric.
    # Periodic fields allow arbitrary repeats across both live and fallen nets.
    n=512
    rng=random.Random(603)
    rows=[bytearray(n*4) for y in range(n)]
    for j,row in enumerate(rows):
        for i in range(n):
            u,v=i/n,j/n
            def field(f,s):
                return N((cos(tau*u)*f+sin(tau*v)*f*.35,sin(tau*u)*f+cos(tau*v)*f*.35,s+sin(tau*v+.6)*f))
            a=field(2.8,.63)
            b=field(9.2,5.4)
            c=field(22,2.57)
            l=field(1.1,3.28)
            x,y=u*15+.4*a+.14*b+.55*sin(v*12.566),v*15+.25*b+.53*l+.33*sin(u*tau*2)
            r,t=abs((x+.12*sin(tau*y))%1-.5)*2,abs((y+.13*sin(tau*x))%1-.5)*2
            hole=max(r,t) < clamp(.657+.18*l+.26*b+.165*c,.32,1.15)
            if a+.62*b<-.39:
                hole=True
            strand=min(abs(x%1-.5),abs(y%1-.5))>.461
            rgb=(98,91,62) if l+a*.8>.18 else (65,57,39) if l+a*.8<-.19 else (144,126,83)
            shade=c*18+b*19+rng.uniform(-9,9)-(13 if strand else 0)
            ix=i*4
            for m in range(3):
                row[ix+m]=int(clamp(rgb[m]+shade,12,230))
            row[ix+3]=255 if strand or not hole else 0
    write_png(SCREEN,n,rows,True)

def bake():
    log('Baking folded canvas, masonry, gravel and equipment...')
    rng=random.Random(1073)
    rows=[bytearray(6144) for y in range(2048)]
    for key,params in rects.items():
        baked_rgb(rows,*params,rng)
    write_png(SCRATCH,2048,rows)
    img=bpy.data.images.load(str(SCRATCH))
    scene=bpy.context.scene
    scene.view_settings.view_transform='Standard'
    fmt=scene.render.image_settings
    fmt.file_format='JPEG'
    fmt.color_mode='RGB'
    fmt.quality=88
    img.save_render(str(ATLAS),scene=scene)
    bpy.data.images.remove(img)
    SCRATCH.unlink()
    bake_net()
    log('Baked base colour and cut-out mesh.', ATLAS.stat().st_size, SCREEN.stat().st_size)

# Geometry library. All moving or alternative pieces retain a common pivot.
V=Vector
Z=V((0,0,1))
X=V((1,0,0))
Y=V((0,1,0))
rng=random.Random(2041)
J=rng.uniform
G=.018
Q=[(0,0),(1,0),(1,1),(0,1)]
mats={}
def materials():
    linen=bpy.data.images.load(str(ATLAS))
    linen.name='Dust and twill'
    holes=bpy.data.images.load(str(SCREEN))
    holes.name='Cut scrim'
    for name,rough in [('Canvas',.95),('Ground',.98),('Paint',.82),('TeamColor',.93),('Net',.98)]:
        mat=bpy.data.materials.new(name)
        mats[name]=mat
        mat.use_nodes=True
        mat.roughness=rough
        tree=mat.node_tree
        shader=tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=rough
        shader.inputs['Specular IOR Level'].default_value=.22
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.location=(-420,230)
        tex.image=holes if name=='Net' else linen
        tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
        if name=='Net':
            tree.links.new(tex.outputs['Alpha'],shader.inputs['Alpha'])
            mat.surface_render_method='DITHERED'
            mat.use_transparent_shadow=True

class Builder:
    def __init__(self,name):
        self.name=name
        self.vertices=[]
        self.lookup={}
        self.faces=[]
        self.uvs=[]
        self.slots=[]
        self.soft=[]
        self.n=0
        self.frame=Matrix.Identity(4)
    def vertex(self,x):
        xyz=tuple(round(c,6) for c in self.frame@V(x))
        idx=self.lookup.get(xyz)
        if idx is None:
            idx=len(self.vertices)
            self.lookup[xyz]=idx
            self.vertices.append(xyz)
        return idx
    def add(self,points,key,uv=None,soft=False,rev=False):
        ids=[self.vertex(p) for p in points]
        if len(set(ids))!=len(ids):
            raise ValueError((key,points))
        uv=uv if uv is not None else Q[:len(ids)]
        if key=='web':
            slot='Net'
        else:
            slot=('TeamColor' if key=='team' else 'Ground' if key in ('soil','pad') or key.startswith('mud')
                  else 'Canvas' if key.startswith('bag') or key in ('dune','honey','sage','tent','khaki','green','awning','door','bale','screen','binding') else 'Paint')
            x,y,w,h,_,_=rects[key]
            uv=[((x+4.5+u*(w-9))/2048,(y+4.5+v*(h-9))/2048) for u,v in uv]
        assert len(ids)==len(uv)
        self.faces.append(ids[::-1] if rev else ids)
        self.uvs.extend(uv[::-1] if rev else uv)
        self.slots.append(slot)
        self.soft.append(soft)
        self.n+=len(ids)-2
    def finish(self,root):
        me=bpy.data.meshes.new(self.name+' surfaces')
        me.from_pydata(self.vertices,[],self.faces)
        keys=sorted(set(self.slots))
        for key in keys:
            me.materials.append(mats[key])
        uv=me.uv_layers.new(name='Atlas')
        uv.uv.foreach_set('vector',[q for v in self.uvs for q in v])
        for p,slot,smooth in zip(me.polygons,self.slots,self.soft):
            p.material_index=keys.index(slot)
            p.use_smooth=smooth
        me.update()
        me.calc_loop_triangles()
        assert len(me.loop_triangles)==self.n
        ob=bpy.data.objects.new(self.name,me)
        bpy.context.collection.objects.link(ob)
        ob.parent=root
        log(self.name,self.n,'tris')
        return ob

def box(p,size,key,angle=0,top=None,bottom=True):
    x,y,z=p
    a,b,c=(q/2 for q in size)
    points=[V((x+dx*cos(angle)-dy*sin(angle),y+dy*cos(angle)+dx*sin(angle),z+dz))
            for dz in (-c,c) for dx,dy in ((-a,-b),(a,-b),(a,b),(-a,b))]
    for i in range(4):
        j=(i+1)%4
        F([points[i],points[j],points[j+4],points[i+4]],key)
    if bottom:
        F(points[:4],key,rev=True)
    F(points[4:],top or key)
def tube(p,q,r,key,n=5,cap=True,soft=False,second=None,roll=0):
    p,q=V(p),V(q)
    w=(q-p).normalized()
    a=w.cross(Z if abs(w.z)<.98 else X).normalized()
    b=w.cross(a)
    vec=[cos(roll+tau*i/n)*a+sin(roll+tau*i/n)*b for i in range(n)]
    l=[p+v*r for v in vec]
    h=[q+v*(second if second is not None else r) for v in vec]
    for i in range(n):
        j=(i+1)%n
        F([l[i],l[j],h[j],h[i]],key,soft=soft)
    if cap:
        uv=[(.5+.5*cos(tau*i/n),.5+.5*sin(tau*i/n)) for i in range(n)]
        F(l,key,uv,rev=True)
        F(h,key,uv)
def cord(a,b,r=.004,key='cord'):
    tube(a,b,r,key,3,False)
def pole(x,y,h,r=.011,key='pipe',detail=False):
    tube((x,y,G),(x,y,h),r,key,5,True)
    if detail:
        tube((x,y,h-.056),(x,y,h+.004),r*1.45,'strap',5)
        tube((x,y,h*.49),(x,y,h*.49+.026),r*1.15,'iron',5,False)
def quad(x,y,w,d,z,key):
    F([(x-w/2,y-d/2,z),(x+w/2,y-d/2,z),(x+w/2,y+d/2,z),(x-w/2,y+d/2,z)],key)
def ground():
    # Flush underside with a chipped, tapered lip.
    ring=[(-1.5,-1.423),(-1.448,-1.483),(-1.03,-1.5),(-.29,-1.492),(.694,-1.5),(1.422,-1.493),
          (1.5,-1.433),(1.493,-.38),(1.5,.96),(1.481,1.446),(1.406,1.496),(.303,1.5),
          (-.465,1.49),(-1.419,1.5),(-1.49,1.45),(-1.5,.8),(-1.49,-.65)]
    upper=[(x*.993,y*.993,G) for x,y in ring]
    for i in range(len(ring)):
        F([(*ring[i-1],0),(*ring[i],0),upper[i],upper[i-1]],'mud3')
    F(upper,'soil',[(x/3+.5,y/3+.5) for x,y,z in upper])
    F([(*p,0) for p in ring],'soil',[(x/3+.5,y/3+.5) for x,y in ring],rev=True)

def sack(x,y,z,yaw=0,length=.276,width=.155,thick=.094):
    # Taut corners, a wider centre seam and compressed, staggered courses.
    ang=yaw+J(-.089,.089)
    a,b=length*.5,width*J(.47,.513)
    key='bag'+str(rng.randrange(8))
    def shape(u,v,h):
        u,v=u*a,v*b
        return (x+u*cos(ang)-v*sin(ang),y+u*sin(ang)+v*cos(ang),z+h*thick)
    equator=[shape(u,v,J(.35,.57)) for u,v in ((-.78,-1),(.78,-1),(1,-.6),(1,.62),(.78,1),(-.78,1),(-1,.6),(-1,-.6))]
    for top in range(2):
        lid=[shape(u*J(.69,.85),v*J(.56,.73),J(.78,.98) if top else 0) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
        if top:
            crown=shape(J(-.25,.25),J(-.18,.18),J(1.025,1.13))
            mids=[shape(J(-.25,.25),s*J(.68,.83),J(.89,.99)) for s in (-1,1)]
            rim=[lid[0],mids[0],lid[1],lid[2],mids[1],lid[3]]
            uv=[(0,0),(.5,0),(1,0),(1,1),(.5,1),(0,1)]
            for j in range(6):
                F([rim[j-1],rim[j],crown],key,[uv[j-1],uv[j],(.5,.5)],True)
        else:
            F(lid,key,soft=True,rev=True)
        for i in range(4):
            j=(i+1)%4
            if top and i%2==0:
                F([equator[2*i],equator[2*i+1],lid[j],mids[i//2],lid[i]],key,[(0,0),(1,0),(1,1),(.5,1),(0,1)],True)
            else:
                F([equator[2*i],equator[2*i+1],lid[j],lid[i]],key,soft=True,rev=not top)
            F([equator[2*i+1],equator[(2*i+2)%8],lid[j]],key,[(0,0),(1,0),(.5,1)],True,not top)
def course(x,y,x2,y2,count,rows=3,brick=False):
    theta=atan2(y2-y,x2-x)
    for row in range(rows):
        lengths=[1]*count if row%2==0 else [.55]+[1]*(count-1)+[.45]
        t=0
        for l in lengths:
            k=(t+l*.5)/count
            px=lerp(x,x2,k)+J(-.006,.006)
            py=lerp(y,y2,k)+J(-.006,.006)
            length=math.hypot(x2-x,y2-y)*l/count
            if brick:
                box((px,py,G+.042+row*.083),(length-.003,.147,.082),'mud'+str(rng.randrange(8)),theta+J(-.017,.017),bottom=False)
            else:
                sack(px,py,G+row*.081,theta,length*1.036)
            t+=l
def walls():
    for x,lo,hi in [(-1.394,-.69,.12),(1.394,-1.32,-.51)]:
        if lo> -1.32:
            course(x,-1.32,x,lo,2)
        course(x,lo,x,hi,3,brick=True)
        course(x,hi,x,1.32,round((1.32-hi)/.277))
    course(-1.46,1.393,-.43,1.393,4)
    course(-.43,1.393,.43,1.393,3,brick=True)
    course(.43,1.393,1.46,1.393,4)
    course(-1.46,-1.393,-.515,-1.393,3)
    course(1.25,-1.393,1.455,-1.393,1)
    for s in [-1,1]:
        for k in range(4):
            sack(s*.418,-1.347,G+.08*k,pi*.5 if k%2 else 0,.252 if k%2 else .236,.213,.102)

def yard_pad():
    x,y=.91,-.962
    box((x,y,.028),(.80,.8,.020),'mud4',top='pad',bottom=False)
    for s in (-1,1):
        box((x+s*.388,y,.044),(.025,.80,.037),'lip',top='rim')
        for a in (-.31,.30):
            box((x+s*.388,y+a,.06),(.046,.055,.03),'iron')
    box((x,y+.389,.049),(.78,.026,.04),'lip')
    box((x,y-.39,.037),(.765,.026,.013),'lip')
    # Two short hinged tipping stops on the rear edge.
    for xx in (.64,1.18):
        box((xx,y+.37,.08),(.127,.056,.075),'rim',top='iron')
        tube((xx-.081,y+.35,.117),(xx+.081,y+.35,.117),.017,'iron',6)

RIDGES=[(-.846,.119,1.297,.349,.389,.705),(.0,.169,1.298,.363,.415,.739),(.846,.112,1.288,.346,.381,.714)]
def tether(a,x,y):
    cord(a,(x,y,.048),.004,'cord')
    tube((x,y,G),(x+.008,y-.006,.073),.008,'wood',4)
def tent(index):
    x,sy,ey,w,eave,peak=RIDGES[index]
    fly=['dune','honey','dune'][index]
    side=['green','tent','khaki'][index]
    start,end=sy-.038,ey+.014
    width=w+.025
    def roof(s,t,f):
        # t follows the ridge, f runs from ridge to gutter.
        pull=sin(pi*(t*3%1))
        drop=.029*pull+.027*sin(f*pi)+.006*sin(t*8*pi)*sin(f*pi)
        return (x+s*(width*f-.009*pull*f),lerp(start,end,t),lerp(peak,eave,f)-drop)
    for s in [-1,1]:
        for bay in range(3):
            key='team' if bay==0 else (fly if bay==2 or index!=2 else 'honey')
            for j in range(2):
                for k in range(3):
                    uv=[((j+u)/2,1-(k+v)/3) for u,v in Q]
                    pts=[roof(s,(bay+u)/3,1-v) for u,v in uv]
                    F(pts,key,uv,True,s>0)
            for j in range(2):
                t=(2*bay+j)/6
                l,r=V(roof(s,t,1)),V(roof(s,t+1/6,1))
                F([l,r,r-Z*.033,l-Z*.033],fly,rev=s>0)
                if s==1:
                    cord(V(roof(1,t,0))+Z*.003,V(roof(1,t+1/6,0))+Z*.003,.012,'binding')
                p,q=(lerp(sy,ey,i/6) for i in (bay*2+j,bay*2+j+1))
                u=x+s*(w-.014)
                v=x+s*(w-.022)
                a,b=(u,v) if j==0 else (v,u)
                F([(a,p,G),(b,q,G),(b,q,eave-.014),(a,p,eave-.014)],side,[(.5*(j+l),m) for l,m in Q],rev=s<0)
            # Mesh ventilators with rolled upper covers.
            cx=x+s*(w-.009)
            mid=lerp(sy,ey,(bay+.5)/3)
            lo,hi=eave-.217,eave-.090
            F([(cx,mid-.106,lo),(cx,mid+.106,lo),(cx,mid+.106,hi),(cx,mid-.106,hi)],'screen',rev=s<0)
            tube((cx,mid-.12,hi),(cx,mid+.12,hi),.016,'binding',4,False)
        for j in range(4):
            t=j/3
            a=V(roof(s,t,1))
            tube((a.x-s*.031,lerp(sy,ey,t),G),(a.x-s*.031,lerp(sy,ey,t),eave),.012,'strap',4,False)
            if j<3 or x*s>0:
                tether(a,x+s*(w+.111 if x*s>0 else w+.075),lerp(sy-.105,ey-.05,t)+s*.024)
    for front,yy in ((True,sy),(False,ey)):
        # Stitched end panels inset under the fly.
        F([(x-w,yy,eave-.024),(x+w,yy,eave-.024),(x,yy,peak-.014)],side,[(0,0),(1,0),(.5,1)],rev=not front)
        if not front:
            F([(x-w,yy,G),(x+w,yy,G),(x+w,yy,eave-.024),(x-w,yy,eave-.024)],side,rev=True)
            continue
        door=.127
        # An inset, deep shadow under separate pulled-back cloth leaves.
        F([(x-door-.035,yy+.015,G),(x+door+.035,yy+.015,G),(x+door+.035,yy+.015,eave),(x-door-.035,yy+.015,eave)],'shade')
        for s in (-1,1):
            F([(x+s*door,yy,G),(x+s*w,yy,G),(x+s*w,yy,eave-.024),(x+s*door,yy,eave-.024)],side,rev=s<0)
            for j in range(2):
                p=[(x+s*(door+.001),yy-.017,.033),(x+s*(door-.018),yy-.027,.156),(x+s*.044,yy-.022,eave-.038)]
                q=[(x+s*(door+.082),yy-.023,.024),(x+s*(door+.034),yy-.032,.155),(x+s*(door+.037),yy-.015,eave-.026)]
                F([p[j],q[j],q[j+1],p[j+1]],'door',[(u,(j+v)/2) for u,v in Q],rev=s<0)
            cord((x+s*.101,yy-.035,.15),(x+s*.165,yy-.037,.15),.009,'strap')
            tube((x+s*(w-.012),yy-.013,G),(x+s*w,yy-.014,eave),.012,'pipe',4,False)
            cord((x,yy-.014,peak-.026),(x+s*w,yy-.018,eave-.014),.008,'binding')
        tube((x-w-.006,yy-.022,eave-.024),(x+w+.006,yy-.022,eave-.024),.017,'binding',6)
        tube((x-.15,yy-.037,eave-.056),(x+.15,yy-.037,eave-.056),.026,'door',6)
        for dx in (-.107,.107):
            tube((x+dx-.009,yy-.037,eave-.056),(x+dx+.009,yy-.037,eave-.056),.028,'strap',6,False)
        F([(x-.061,yy-.004,eave+.061),(x+.061,yy-.004,eave+.061),(x,yy-.004,eave+.161)],'screen',[(0,0),(1,0),(.5,1)])
        # Small horizontal vent hood, no markings.
        F([(x-.086,yy-.046,eave+.111),(x+.086,yy-.046,eave+.111),(x+.048,yy-.004,eave+.134),(x-.048,yy-.004,eave+.134)],'binding')
        quad(x,yy-.074,.216,.141,.021,'mat')

def netting():
    # Four lines of supports and two catenary spans from front to back.
    xs=[-1.309,-.43,.432,1.307]
    ys=[[.279,.480,.576,.424],[.821,.904,.976,.85],[1.316,1.333,1.315,1.323]]
    heights=[[.965,1.057,1.004,.947],[1.053,1.113,1.107,1.058],[.957,1.03,1.001,.942]]
    nx,ny=18,8
    def point(i,j):
        a=min(i//6,2)
        b=min(j//4,1)
        f,g=i/6-a,j/4-b
        def bilinear(table):
            return lerp(lerp(table[b][a],table[b][a+1],f),lerp(table[b+1][a],table[b+1][a+1],f),g)
        k,l=sin(f*pi),sin(g*pi)
        ex,ey=lerp(xs[a],xs[a+1],f),bilinear(ys)
        h=bilinear(heights)-.123*k-.066*l
        if i==0 or i==nx:
            ex+=l*(.065 if i==0 else -.065)
        if j==0 or j==ny:
            ey+=k*(.078 if j==0 else -.056)
        if (i%6 or j%4):
            ex+=J(-.021,.021)
            ey+=J(-.021,.021)
            h+=J(-.02,.016)
        return V((ex,ey,max(h,.766)))
    mesh={(i,j):point(i,j) for i in range(nx+1) for j in range(ny+1)}
    for i in range(nx):
        for j in range(ny):
            p=[mesh[i+u,j+v] for u,v in Q]
            F(p,'web',[(x*1.62+.28*y,y*1.82-.16*x) for x,y,z in p],True)
            for condition,a,b in [(i==0,0,3),(i==nx,1,2),(j==0,0,1),(j==ny,3,2)]:
                if condition:
                    cord(p[a],p[b],.0045,'strap')
                    # Descending, damaged edge tabs.
                    if rng.random()<.72:
                        mid=lerp(p[a],p[b],J(.15,.85))-Z*J(.019,.074)
                        F([p[a],p[b],mid],'web',[(.08,.2),(.28,.19),(.22,.04)])
    for i in range(4):
        for j in range(3):
            x,y,z=mesh[i*6,j*4]
            pole(x,y,z+.023,.012,'pipe',j==0 or (i in (0,3) and j==1))
            if j==0:
                tether((x,y,z-.014),x+(.074 if i%2 else -.074),y-.229)
            if j==2 and i in (0,3):
                cord((x,y,z),(x,y+.134,.208))

def mess():
    # Open serving bay. Shorter ridge runs parallel to the sleeping quarters.
    x=-1.073
    y1,y2=-.735,-.076
    w=.245
    e=.352
    h=.565
    for s in (-1,1):
        for j in range(4):
            a,b=lerp(y1,y2,j/4),lerp(y1,y2,(j+1)/4)
            for k in range(2):
                pts=[]
                uv=[]
                for u,v in Q:
                    f=(k+v)/2
                    yy=lerp(a,b,u)
                    z=lerp(h,e,f)-.022*((j+u)%2)-.022*sin(f*pi)
                    pts.append((x+s*(w+.014)*f,yy,z))
                    uv.append(((j%2+u)/2,1-f))
                F(pts,'sage',uv,True,s>0)
            if s<0 or j in (0,3):
                F([(x+s*w,a,G),(x+s*w,b,G),(x+s*w,b,e),(x+s*w,a,e)],'green',rev=s<0)
            else:
                F([(x+s*w,a,G),(x+s*w,b,G),(x+s*w,b,.137),(x+s*w,a,.137)],'green')
        for j in (0,2,4):
            pole(x+s*w,lerp(y1,y2,j/4),e+.013,.011,'strap')
    for y in (y1,y2):
        F([(x-w,y,G),(x+w,y,G),(x+w,y,e),(x,y,h),(x-w,y,e)],'khaki',[(0,0),(1,0),(1,.61),(.5,1),(0,.61)],rev=y==y2)
    F([(x-.157,y1-.005,.14),(x+.157,y1-.005,.14),(x+.157,y1-.005,.298),(x-.157,y1-.005,.298)],'screen')
    tube((x-.167,y1-.012,.301),(x+.167,y1-.012,.301),.023,'binding',5)
    cord((x,y1,h),(x,y2,h),.009,'strap')
    box((-.81,-.40,.147),(.102,.35,.023),'wood',top='slat')
    # Shade fly and short scalloped valance over the tables.
    for j in range(4):
        for k in range(3):
            pts=[]
            for u,v in Q:
                i,t=(k+u)/3,(j+v)/4
                z=.37+.011*i-.038*sin(i*pi)-.039*sin(t*pi)
                pts.append((lerp(-.836,-.291,i),lerp(y1,y2,t),z))
            F(pts,'team' if j==2 else 'awning',[((k+u)/3,v) for u,v in Q],True)
            if k==2:
                a,b=V(pts[1]),V(pts[2])
                F([a-Z*.04,b-Z*.04,b,a],'binding')
    for y in (y1,y2):
        pole(-.297,y,.408,.011,'pipe')
        cord((-.297,y,.379),(-.83,y,.366),.006)
    for y in (-.577,-.243):
        for xx,w,z in [(-.553,.135,.141),(-.407,.058,.087),(-.697,.058,.087)]:
            box((xx,y,z),(w,.294,.016),'beam',top='slat')
            for s in (-1,1):
                box((xx,y+s*.109,(z+G)/2),(w*.68,.017,z-G),'wood',bottom=False)

def bowser(fallen=False):
    # Work in the trailer frame so both states share the same silhouette.
    old=B.frame
    if fallen:
        B.frame=Matrix.Translation((-.914,-.737,.198))@Matrix.Rotation(.13,4,'Z')@Matrix.Rotation(pi/2,4,'X')
    else:
        B.frame=Matrix.Translation((-.946,-.992,G))@Matrix.Rotation(-.136,4,'Z')
    z=.269
    # Rolled steel barrel. Rings and end caps are bevelled by profile.
    def lathe(profile,key,axis=0,cy=0,cz=0,n=12,end=None,soft=True):
        def vertex(t,r,j):
            a=tau*j/n
            if axis==0:
                return (t,cy+cos(a)*r,cz+sin(a)*r)
            return (cos(a)*r,t,cz-sin(a)*r)
        for k in range(len(profile)-1):
            for j in range(n):
                uv=[(k+u)/(len(profile)-1) for u,v in Q]
                F([vertex(*profile[k+u],j+v) for u,v in Q],key,[(s,(j+v)/n) for s,(u,v) in zip(uv,Q)],soft,True)
        if end:
            for idx in (0,-1):
                F([vertex(*profile[idx],j) for j in range(n)],end,[(.5+.5*cos(tau*j/n),.5+.5*sin(tau*j/n)) for j in range(n)],rev=idx==0)
    lathe([(-.258,.085),(-.237,.125),(-.209,.135),(.209,.135),(.237,.125),(.258,.085)],'tank',cz=z,end='sand')
    for s in [-1,1]:
        t=s*.154
        tube((t-.012,0,z),(t+.012,0,z),.14,'strap',12,False)
        box((0,s*.09,.132),(.546,.036,.049),'rim')
        cord((.213,s*.093,.132),(.477,0,.077),.023,'sand')
        # Balloons with recessed wheels, pressed hubs and separate fenders.
        ty=.152*s
        lathe([(ty-.036,.072),(ty-.025,.097),(ty+.025,.097),(ty+.036,.072)],'tread',1,0,.098,10,'rubber')
        tube((0,s*.187,.098),(0,s*.191,.098),.056,'rim',10)
        tube((0,s*.19,.098),(0,s*.197,.098),.03,'sand',8)
        box((0,ty,.213),(.226,.082,.016),'sand')
        for sign in (-1,1):
            F([(sign*.113,ty-.04,.219),(sign*.151,ty-.04,.158),(sign*.151,ty+.04,.158),(sign*.113,ty+.04,.219)],'rim',rev=sign<0)
    tube((0,-.15,.098),(0,.15,.098),.023,'iron',6)
    tube((.43,0,.077),(.51,0,.077),.018,'iron',6)
    if not fallen:
        tube((.415,0,0),(.415,0,.126),.009,'iron',5)
        box((.415,0,.008),(.049,.04,.015),'lip')
    tube((-.036,0,.389),(-.036,0,.424),.075,'rim',10)
    tube((-.036,0,.425),(-.036,0,.437),.078,'sand',10)
    box((-.036,0,.446),(.074,.017,.018),'iron')
    tube((.244,0,z),(.275,0,z),.036,'iron',8)
    tube((-.286,0,.149),(-.286,0,.275),.017,'pipe',6)
    if not fallen:
        for xx in (-.193,.175):
            tube((xx,-.095,.351),(xx,-.095,.409),.009,'iron',5)
        tube((-.198,-.095,.408),(.19,-.095,.408),.008,'pipe',6)
        tube((.136,0,.39),(.136,0,.427),.021,'pipe',7)
        tube((.136,0,.426),(.136,0,.437),.029,'iron',7)
    B.frame=old

def yard():
    # Three bare plank target frames on timber trestles.
    for i,x in enumerate((.465,.772,1.084)):
        y=-.203+(.031 if i==1 else 0)
        a=(.065,-.041,-.117)[i]
        old=B.frame
        B.frame=Matrix.Translation((x,y,0))@Matrix.Rotation(a,4,'Z')
        for s in (-1,1):
            box((.091*s,0,.199),(.019,.031,.359),'wood')
            cord((.091*s,.119,G),(.091*s,0,.243),.015,'wood')
            box((.091*s,.031,.028),(.033,.216,.023),'wood',bottom=False)
        for h in (.142,.365):
            box((0,-.018,h),(.222,.02,.024),'beam')
        box((0,-.017,.252),(.166,.015,.20),'slat')
        F([(-.064,-.026,.17),(.064,-.026,.17),(.064,-.026,.328),(-.064,-.026,.328)],'crate')
        B.frame=old
    # Low log hurdle leaves the entrance lane free.
    for x in (.41,.912):
        tube((x,-.461,G),(x,-.461,.165),.022,'wood',6)
    tube((.353,-.462,.115),(.964,-.462,.115),.034,'wood',8)
    # Laundry clipped to a slack line just inboard of the right-hand wall.
    for x,y in ((1.122,-.502),(1.291,.029)):
        pole(x,y,.538,.009,'wood')
    def line(t):
        return V((1.122+.169*t,-.502+.531*t,.521-.04*sin(t*pi)))
    for j in range(6):
        p,q=line(j/6),line((j+1)/6)
        cord(p,q,.0034)
        if j in (0,2,3,5):
            F([p+V((-.012,.015,-.11)),q+V((-.011,-.007,-.126)),q,p],('sage','tent','door','green','tent','honey')[j])
def crate(x,y,z,w=.19,a=0):
    box((x,y,z+.322*w),(w,w*.814,w*.644),'crate',a,top='crate')
    for s in (-1,1):
        t=w*.369*s
        box((x+t*cos(a),y+t*sin(a),z+.652*w),(.017,w*.831,.014),'lip',a)
def light(x,y,h):
    pole(x,y,h,.011,'pipe')
    box((x,y,h),(.105,.064,.061),'iron')
    box((x,y-.033,h),(.084,.007,.039),'lamp')
    box((x,y-.012,h+.035),(.129,.098,.011),'strap')
    tube((x,y,G),(x,y,.155),.02,'iron',5,False)
    for dx in (-.045,.045):
        cord((x,y,h-.103),(x+dx,y,h-.03),.006,'iron')
    tube((x,y,h-.179),(x,y,h-.154),.016,'strap',5)
    tube((x,y,.128),(x,y,.174),.024,'rim',5)
def props():
    light(-.332,-1.229,.616)
    light(.34,-1.232,.616)
    crate(-1.19,-.851,G,.143,.1)
    crate(.342,-.91,G,.154,.16)
    crate(.35,-1.075,G,.13,-.09)
    # Rack of olive water cans with recessed handles.
    for i in range(4):
        yy=-.858+i*.066
        box((.316,yy,.091),(.099,.052,.14),'olive' if i%2 else 'drab')
        box((.32,yy,.17),(.055,.018,.018),'strap')
        tube((.284,yy,.16),(.284,yy,.174),.011,'iron',5)
    for x in (.253,.379):
        box((x,-.76,.103),(.013,.301,.02),'wood')
    for y in (-.90,-.617):
        box((.314,y,.072),(.144,.018,.114),'wood')

def frame(x,sy,ey,w,eave,peak,n=4):
    for i in range(n):
        y=lerp(sy,ey,i/(n-1))
        for s in [-1,1]:
            p=(x+s*w,y,eave)
            tube((x+s*w,y,G),p,.012,'pipe',5,False)
            tube(p,(x,y,peak),.013,'pipe',5,False)
            if i==0 or i==n-1:
                cord((x+s*w,y,eave-.115),(x+s*w*.744,y,eave+.07),.008,'strap')
        tube((x-.026,y,peak),(x+.026,y,peak),.017,'iron',4,False)
    for a,h in ((-w,eave),(w,eave),(0,peak)):
        tube((x+a,sy-.017,h),(x+a,ey+.017,h),.011,'pipe',5)
    for s in [-1,1]:
        cord((x+s*w,sy,eave),(x+s*(w+.056),sy-.145,G))
        cord((x+s*w,ey,eave),(x+s*w,ey-.366,.04),.006,'strap')
def bundle(x,y,z,length=.46,r=.074,angle=0):
    axis=V((cos(angle),sin(angle),0))
    p=V((x,y,z+r))
    tube(p-axis*(length*.5),p+axis*(length*.5),r,'bale',8)
    for s in [-1,1]:
        t=s*length*.296
        tube(p+axis*(t-.014),p+axis*(t+.014),r*1.075,'strap',8,False)
def scaffold():
    ground()
    course(-1.389,-1.172,-1.389,-.073,4,2)
    course(-1.389,-.073,-1.389,1.32,5,1)
    course(-1.461,1.391,-.304,1.391,4,2,True)
    course(-.304,1.391,1.393,1.391,6,1)
    course(1.39,-.278,1.39,.872,4,1)
    course(-1.257,-1.39,-.39,-1.39,3,1)
    for i in range(2):
        frame(*RIDGES[i])
    frame(.847,.50,1.276,.342,.39,.706,3)
    for x in (-1.285,-.428,.428,1.276):
        pole(x,1.305,1.022,.012,'pipe',True)
        cord((x,1.305,.974),(x-.164,1.414,.05))
    for x,y,z,l,theta in [(-.82,.322,G,.52,.055),(-.858,.501,G,.49,.012),(-.844,.414,.157,.485,.08),
                           (-.046,.593,G,.46,-.23),(.802,.271,G,.54,.18),(-.761,-.934,G,.5,-.14),
                           (.75,.063,G,.51,.183)]:
        bundle(x,y,z,l,.082,theta)
    for x,y,angle in [(-1.123,-.52,-.04),(-.875,-.542,-.066),(-1.102,-.54,.047),(-.885,-.311,.13),(-.62,-.459,.11),(.341,-1.035,-.09)]:
        crate(x,y,.174 if x==-1.102 else G,.24,angle)
    for i in range(3):
        for j in range(3-i):
            sack(.49+j*.287+i*.133,-.364,G+i*.084)
    quad(.914,-.957,.806,.795,.021,'pad')
    for i in range(8):
        y=-1.167+i*.049
        tube((J(.51,.584),y,.046), (J(1.21,1.297),y+J(-.025,.025),.046),.019,'pipe' if i%2 else 'iron',5)
    for j in range(4):
        box((-.677+j*.071,-.43,.045),(.06,.7,.036),'beam',-.18)
def wreck_fly(x,sy,ey,w,i):
    # Fallen A frames have alternating left and right lean and ripped edges.
    key=['remnant','torn','remnant'][i]
    nx,ny=6,7
    folds={}
    for j in range(ny+1):
        cy=lerp(sy,ey,j/ny)
        shift=.10*sin(i*3+j*.74)
        for k in range(nx+1):
            f=2*k/nx-1
            tilt=1-abs(f)
            height=.036+(.084+.052*cos(j*1.47+i))*tilt+(.051 if k%2 else 0)
            if j==4 and i!=1:
                height+=.115*tilt
            folds[k,j]=V((x+f*w+shift*tilt+J(-.036,.036),cy+J(-.034,.034),height+J(-.014,.015)))
    for k in range(nx):
        for j in range(ny):
            pts=[folds[k+u,j+v] for u,v in Q]
            uv=[((k+u)/nx,(j+v)/ny) for u,v in Q]
            col=key if j>=2 else ('torn' if i!=1 else 'remnant')
            if rng.random()<.146:
                F(pts[:3],col,uv[:3])
            else:
                F(pts,col,uv)
            if k in (0,nx-1) or j in (0,ny):
                p,q=pts[0],pts[1]
                if j==ny-1:
                    p,q=pts[2],pts[3]
                if k==0:
                    p,q=pts[3],pts[0]
                if k==nx-1:
                    p,q=pts[1],pts[2]
                if rng.random()>.24:
                    F([p,q,(q.x,q.y,G),(p.x,p.y,G)],'green' if i!=1 else 'door')
    for j in (0,3,6):
        a=folds[0,j]
        b=folds[3,j+1]+Z*.022
        c=folds[6,j]
        tube(a,b,.011,'iron',4)
        tube(b,c,.012,'pipe',4)
    tube(folds[3,0]+Z*.02,folds[4,5],.013,'iron',4)
    # Scrim caught over broken spars, well below the standing roof line.
    nodes={}
    for a in range(7):
        for b in range(5):
            p=folds[a,b+3]+Z*J(.028,.072)
            if a==0 or b==4:
                p.z*=.65
            nodes[a,b]=p
    for a in range(6):
        for b in range(4):
            if rng.random()>.12:
                F([nodes[a+u,b+v] for u,v in Q],'web',[((a+u)*.32,(b+v)*.36) for u,v in Q])
def rubble():
    ground()
    yard_pad()
    for i,(x,y,r) in enumerate([(-.64,.323,.724),(.64,.681,.674),(.12,-.159,.386),(-.789,-.628,.557),(.839,-.266,.298)]):
        # A feathered patch of blackened earth below each debris field.
        z=G+.00034*(i+1)
        quad(x,y,r*2,r*2,z,'soot')
    # Interrupted courses, pitched steel and a debris fan around the yard.
    course(-1.388,-.477,-1.388,.267,3,2,True)
    course(1.391,-1.246,1.391,-.648,2,1,True)
    course(-1.34,1.391,-.539,1.391,3,1)
    course(.55,1.391,1.39,1.391,3,2)
    course(-1.435,-1.376,-.606,-1.376,3,1)
    course(1.378,.17,1.378,1.264,4,1)
    for x,y in [(-1.33,.39),(-1.238,.829),(-1.199,1.22),(-.295,1.315),(-.006,1.30),(.167,1.03),
                (1.30,-.187),(1.048,-.264),(-.447,-1.316),(-.312,-1.111),(.391,-1.24),(.455,-.903),
                (-.221,-.43),(-1.278,-1.17),(.918,-.134),(1.268,-.427),(-.368,-.755)]:
        sack(x,y,G,J(-pi,pi),.248)
    for i,(x,sy,ey,w,eave,h) in enumerate(RIDGES):
        wreck_fly(x,sy,ey-.053,w+.029,i)
    bowser(True)
    for i in range(11):
        x=J(-1.16,-.396)
        y=J(-.626,-.152)
        a=J(-pi,pi)
        lift=J(.02,.085)
        old=B.frame
        B.frame=Matrix.Translation((x,y,G+.018+lift*.5))@Matrix.Rotation(a,4,'Z')@Matrix.Rotation(lift/.28,4,'Y')
        box((0,0,0),(.28,.104,.036),'slat' if i%2 else 'beam')
        B.frame=old
    for x,y in [(.454,-.168),(.776,-.146),(1.107,-.217)]:
        box((x,y,.047),(.195,.196,.035),'slat',J(-.48,.48))
        for i in range(2):
            box((x+J(-.084,.083),y,.078),(.031,.34,.027),'wood',J(-.8,.8))
    for j in range(19):
        x,y=J(-1.12,1.11),J(-.914,1.124)
        a=J(-pi,pi)
        tube((x,y,.032),(x+.315*cos(a),y+.296*sin(a),J(.047,.306)),.012,'iron' if j%2 else 'wood',5)
    for x,y in [(-.684,-1.211),(.279,-.534),(.542,-.608),(-.398,-.198)]:
        crate(x,y,G,.148,J(-1,1))
    # Shattered masonry and crushed wood in the gaps.
    for x,y in [(-1.12,-.331),(.474,-.277),(-.294,.079),(-.268,-.977),(1.23,.513),(-.531,-.621)]:
        for i in range(6):
            dx,dy=J(-.16,.16),J(-.13,.13)
            w=J(.028,.084)
            z=.021
            pts=[(x+dx+w*cos(a),y+dy+w*.61*sin(a),z) for a in (0,1.27,3.48,4.61)]
            for u in range(4):
                F([pts[u-1],pts[u],(x+dx+w*.23,y+dy,z+.67*w)],('mud7','iron','rust','mud3','wood','lip')[i])

# GLB I/O and previews. Render-only objects are added after writing the file.
def parse_glb():
    data=GLB.read_bytes()
    magic,version,length,size,tag=struct.unpack_from('<4s4I',data)
    assert magic==b'glTF' and version==2 and length==len(data) and tag==0x4e4f534a
    return json.loads(data[20:20+size]),data[20+size:]
def export():
    bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',export_yup=True,export_apply=True,
        export_materials='EXPORT',export_keep_originals=False,export_image_format='AUTO',
        export_jpeg_quality=88,export_animations=False,export_cameras=False,export_lights=False,
        export_extras=False,export_texcoords=True,export_normals=True,export_unused_images=False)
    doc,payload=parse_glb()
    # Blender 5's dithered display mode exports alpha blending. Use actual
    # glTF cutout semantics for depth-writing cloth and punched holes.
    textures=[]
    for mat in doc['materials']:
        if mat['name']=='Net':
            mat.update(alphaMode='MASK',alphaCutoff=.47,doubleSided=True)
        slot=mat['pbrMetallicRoughness']['baseColorTexture']
        tex=doc['textures'][slot['index']]
        if tex not in textures:
            textures.append(tex)
        slot['index']=textures.index(tex)
    doc['textures']=textures
    for entry in doc['images']:
        entry['name']='Barracks atlas' if entry['mimeType']=='image/jpeg' else 'Knotted scrim'
    encoded=json.dumps(doc,separators=(',',':')).encode()
    encoded+=b' '*(-len(encoded)%4)
    GLB.write_bytes(struct.pack('<4s4I',b'glTF',2,20+len(encoded)+len(payload),len(encoded),0x4e4f534a)+encoded+payload)
    log('File size',GLB.stat().st_size,'Images',doc['images'])

def empty(name,parent=None,pos=(0,0,0)):
    ob=bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(ob)
    ob.parent=parent
    ob.location=pos
    ob.empty_display_size=.14
    return ob
def build():
    global B,F
    root=empty('IraqInfantryCamp')
    empty('DropOff',root,(.91,-.962,0))
    parts={}
    for name in ['Base','Net','Scaffold','Rubble']:
        B=Builder(name)
        F=B.add
        if name=='Base':
            ground()
            walls()
            yard_pad()
            for i in range(3):
                tent(i)
            mess()
            bowser()
            yard()
            props()
        if name=='Net':
            netting()
        if name=='Scaffold':
            scaffold()
        if name=='Rubble':
            rubble()
        parts[name]=B.finish(root)
    return parts

def desert():
    bpy.ops.mesh.primitive_plane_add(size=40,location=(0,0,-.001))
    sand=bpy.context.object
    mat=bpy.data.materials.new('Preview desert')
    mat.use_nodes=True
    sand.data.materials.append(mat)
    nodes,link=mat.node_tree.nodes,mat.node_tree.links.new
    bs=nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.98
    coords=nodes.new('ShaderNodeTexCoord')
    def fbm(scale,detail,rough):
        n=nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        link(coords.outputs['Object'],n.inputs['Vector'])
        return n.outputs[0]
    mix=nodes.new('ShaderNodeMixRGB')
    mix.inputs[0].default_value=.4
    link(fbm(2.4,9,.72),mix.inputs[1])
    link(fbm(80,4,.69),mix.inputs[2])
    ramp=nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.29
    ramp.color_ramp.elements[0].color=(.216,.139,.073,1)
    ramp.color_ramp.elements[1].position=.73
    ramp.color_ramp.elements[1].color=(.65,.493,.289,1)
    link(mix.outputs[0],ramp.inputs[0])
    link(ramp.outputs[0],bs.inputs['Base Color'])
    bump=nodes.new('ShaderNodeBump')
    link(mix.outputs[0],bump.inputs['Height'])
    bump.inputs['Strength'].default_value=.39
    bump.inputs['Distance'].default_value=.009
    link(bump.outputs[0],bs.inputs['Normal'])
def preview(parts):
    scene=bpy.context.scene
    sc=scene.render
    sc.engine='CYCLES'
    scene.cycles.device='CPU'
    fast='quick' in ARGS
    scene.cycles.samples=4 if fast else 7
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=3
    scene.cycles.diffuse_bounces=2
    scene.cycles.transparent_max_bounces=8
    scene.cycles.sample_clamp_indirect=3
    sc.image_settings.file_format='PNG'
    sc.image_settings.color_mode='RGB'
    sc.resolution_percentage=65 if fast else 100
    sc.film_transparent=False
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=-.78
    scene.world=bpy.data.worlds.new('Clear sky')
    scene.world.use_nodes=True
    sky=scene.world.node_tree.nodes.get('Background')
    sky.inputs['Color'].default_value=(.78,.86,1,1)
    sky.inputs['Strength'].default_value=.83
    desert()
    bpy.ops.object.light_add(type='SUN')
    sun=bpy.context.object
    sun.data.energy=6.1
    sun.data.angle=math.radians(2.45)
    sun.data.color=(1,.955,.867)
    sun.rotation_euler=V((.58,.37,-1.12)).to_track_quat('-Z','Y').to_euler()
    az,down=math.radians(26),math.radians(50)
    direction=V((sin(az)*cos(down),-cos(az)*cos(down),sin(down)))
    bpy.ops.object.camera_add()
    cam=scene.camera=bpy.context.object
    cam.data.type='ORTHO'
    cam.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
    cam.location=direction*9+Z*.386
    cam.data.ortho_scale=4.51
    parts['Scaffold'].hide_render=parts['Rubble'].hide_render=True
    sc.resolution_x,sc.resolution_y=1440,1230
    sc.filepath=str(HERE/'preview.png')
    bpy.ops.render.render(write_still=True)
    parts['Base'].hide_render=parts['Net'].hide_render=True
    parts['Scaffold'].hide_render=parts['Rubble'].hide_render=False
    right=V((cos(az),sin(az),0))
    parts['Scaffold'].location=-right*2.107
    parts['Rubble'].location=right*2.107
    cam.data.ortho_scale=8.70
    cam.location=direction*9+Z*.319
    sc.resolution_x,sc.resolution_y=1992,884
    sc.filepath=str(HERE/'preview-states.png')
    bpy.ops.render.render(write_still=True)


def verify():
    """Executed in a new Blender process, reading the GLB from disk."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    doc,payload=parse_glb()
    assert not any(doc.get(k) for k in ('animations','cameras','lights','skins'))
    assert not doc.get('extensions',{}).get('KHR_lights_punctual')
    assert len(doc['buffers'])==1 and 'uri' not in doc['buffers'][0]
    assert len(doc['images'])==len(doc['textures'])==2
    images=[]
    for image in doc['images']:
        log('Packed image',image,'URI present', 'uri' in image)
        assert 'bufferView' in image and 'uri' not in image
        view=doc['bufferViews'][image['bufferView']]
        offset=view.get('byteOffset',0)+8
        raw=payload[offset:offset+view['byteLength']]
        assert view['buffer']==0 and len(raw)==view['byteLength']
        if image['mimeType']=='image/png':
            assert raw.startswith(b'\x89PNG') and raw[25]==6
            width,height=struct.unpack_from('>2I',raw,16)
            assert width==height==512
        else:
            assert image['mimeType']=='image/jpeg' and raw[:2]==b'\xff\xd8'
            sof=raw.find(b'\xff\xc0')
            if sof<0:
                sof=raw.find(b'\xff\xc2')
            assert sof>0
            height,width=struct.unpack_from('>HH',raw,sof+5)
            assert width==height==2048
        images.append((image['mimeType'],width,height,image['bufferView']))
    log('Embedded textures',images)
    for mat in doc['materials']:
        idx=mat['pbrMetallicRoughness']['baseColorTexture']['index']
        image=doc['images'][doc['textures'][idx]['source']]
        if mat['name']=='Net':
            assert image['mimeType']=='image/png' and mat['alphaMode']=='MASK'
        else:
            assert image['mimeType']=='image/jpeg'
    bpy.ops.import_scene.gltf(filepath=str(GLB))
    bpy.context.view_layer.update()
    obs={o.name:o for o in bpy.context.scene.objects}
    assert set(obs)=={'Base','Net','Rubble','Scaffold','DropOff','IraqInfantryCamp'}
    root=obs['IraqInfantryCamp']
    assert not root.parent and root.type=='EMPTY' and root.matrix_world.translation.length<.0001
    assert obs['DropOff'].type=='EMPTY' and (obs['DropOff'].matrix_world.translation-V((.91,-.962,0))).length<.0001
    counts={}
    rows=[]
    for name in ['IraqInfantryCamp','Base','Net','DropOff','Scaffold','Rubble']:
        ob=obs[name]
        parent=ob.parent.name if ob.parent else '—'
        if ob!=root:
            assert ob.parent==root
        if ob.type=='MESH':
            assert ob.data.uv_layers and len(ob.data.uv_layers)==1
            ob.data.calc_loop_triangles()
            counts[name]=len(ob.data.loop_triangles)
            node=next(n for n in doc['nodes'] if n['name']==name)
            ps=doc['meshes'][node['mesh']]['primitives']
            assert all(p.get('mode',4)==4 for p in ps)
            assert counts[name]*3==sum(doc['accessors'][p['indices']]['count'] for p in ps)
        else:
            counts[name]=0
        log(name, 'parent',parent,'triangles', counts[name])
        rows.append(f'| {name} | {parent} | {counts[name]:,} |')
    total=sum(counts.values())
    size=GLB.stat().st_size
    materials=sorted(m.name for m in bpy.data.materials if m.users and m.name!='Dots Stroke')
    log('Materials',materials)
    log('Total triangles',total,'GLB bytes',size)
    assert set(materials)=={'Ground','Paint','Canvas','TeamColor','Net'}
    assert 8000<=total<=16000 and size<5_000_000
    bounds={}
    for key,names in [('All',counts.keys()),('Finished',['Base','Net']),('Construction',['Scaffold']),('Destroyed',['Rubble'])]:
        points=[obs[name].matrix_world@v.co for name in names if obs[name].type=='MESH' for v in obs[name].data.vertices]
        lo,hi=[tuple(round(fun(axis),6) for axis in zip(*points)) for fun in (min,max)]
        ext=tuple(round(b-a,6) for a,b in zip(lo,hi))
        log(key,'min',lo,'max',hi,'size',ext)
        assert all(abs(q-3)<.03 for q in ext[:2])
        assert max(abs(q) for q in lo[:2]+hi[:2])<=1.5001 and lo[2]>=-.0001
        assert hi[2]<(.4 if key=='Destroyed' else 1.2)
        bounds[key]=ext
    team=0.
    me=obs['Base'].data
    for tri in me.loop_triangles:
        if me.materials[tri.material_index].name=='TeamColor':
            team+=abs(tri.normal.z)*tri.area
    log('TeamColor projected area',round(team,4))
    assert .08<=team/9<=.12
    table='\n'.join(rows)
    material_list=', '.join(materials)
    notes=f"""# Iraq Infantry Camp

Blender {bpy.app.version_string} re-imported `infantry-camp.glb` in a fresh background process. The file is **{size:,} bytes** ({size/1e6:.3f} MB) and contains **{total:,} triangles** across all states. The finished camp draws {counts['Base']+counts['Net']:,} triangles.

| Node | Parent | Triangles |
| --- | --- | ---: |
{table}

## Dimensions and placement

One Blender unit is one tile. Both the complete file and the finished camp span **3.000 × 3.000 × {bounds['Finished'][2]:.3f}** tiles in Blender XYZ. Both bounds run from (−1.500, −1.500, 0) to (1.500, 1.500, {bounds['Finished'][2]:.3f}). Scaffold reaches {bounds['Construction'][2]:.3f} tiles and Rubble reaches {bounds['Destroyed'][2]:.3f}. Each has the same square footprint.

The root pivot is at (0, 0, 0). The entrance faces Blender −Y and glTF +Z. DropOff is at glTF (0.910, 0, 0.962), on the ground at the centre of the 0.800 × 0.800 unloading pad. The low approach edge faces the road. The personnel gap is about 0.60 tiles wide.

## Display states

Show Base and Net together when complete. Show Scaffold alone during construction or Rubble alone after destruction. The meshes overlap intentionally. The GLB stores all states, so a general viewer can show them simultaneously. The state preview shows construction on the left and destruction on the right.

## Materials and textures

The five materials are {material_list}. TeamColor uses neutral grey on the forward roof bays and one awning panel. These faces project to {team:.3f} square tiles ({100*team/9:.1f}% of the footprint before occlusion).

The procedural bake uses a single UV channel with shared islands for repeated parts. A 2048 × 2048 JPEG at quality 88 stores the base colour, seams, dust, streaking, tyre tracks and wear. A 512 × 512 RGBA PNG supplies the cutout net with glTF MASK alpha. Both images have embedded buffer views and neither has a URI. The file contains no cameras, lights or animations.

## Rebuild and limitations

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_infantry_camp.py` in this folder. The script builds the textures and geometry, exports, checks the result in another Blender process and renders both previews. No external assets or add-ons are needed.

The weathering is baked into base colour. The ground beyond the footprint and the noon lighting are preview-only. The game controls state visibility and team tint. Those behaviours have been checked through the asset data and previews only, without running the game.
"""
    (HERE/'NOTES.md').write_text(notes,encoding='utf8')
    log('Fresh-import checks passed.')

def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if 'cached' not in ARGS:
        bake()
    materials()
    parts=build()
    export()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1','--python',
                    str(HERE/'build_infantry_camp.py'),'--','verify'],check=True)
    preview(parts)
    if 'cached' not in ARGS:
        for image in (ATLAS,SCREEN):
            image.unlink(missing_ok=True)
if __name__=='__main__':
    if 'verify' in ARGS:
        verify()
    else:
        run()
