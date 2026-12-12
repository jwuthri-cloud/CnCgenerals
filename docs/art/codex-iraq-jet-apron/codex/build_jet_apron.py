"""IraqJetApron. Run from this directory in Blender 5.3.1, with --factory-startup.
All dimensions are in tiles. All generated art, including the two maps, is local.
"""
import bpy
from mathutils import Vector
import sys, os, random, math, struct, json, subprocess, zlib
from math import sin, cos, pi, sqrt, exp, atan2, hypot, floor
from pathlib import Path
from array import array
from collections import Counter

DIR = Path(__file__).resolve().parent
os.chdir(DIR)
ARGS = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
GLB = DIR/'jet-apron.glb'
ATLAS = DIR/'field-bake.jpg'
LACE = DIR/'scrim.png'
PADS = [(-1.245,-.8),(.225,-.8),(-1.245,.78),(.225,.78)]
SOCKETS = {'Pad'+str(i+1):(x,y,0) for i,(x,y) in enumerate(PADS)}
SOCKETS['DropOff']=(1.48,-1.47,0)
ROOT='IraqJetApron'
PARTS=['Base','Net','Scaffold','Rubble']
MATS=['Ground','Metal','Canvas','Paint','TeamColor','Net']
TAU=pi*2
def info(*a): print(*a, flush=True)
def clamp(x, a=0., b=1.): return min(b,max(a,x))
def byte(x): return min(255,max(0,int(x+.5)))

# Manual UV atlas. The two grounds have the same world projection. Modular
# panels, bags and planks reuse baked islands with consistent seam allowances.
swatches={
    'earth':(0,0,1024,1024),'steel':(1024,0,1024,1024),
    'ash':(0,1024,768,768)
}
colors = {
 'canvas':(178,157,115), 'olive':(103,100,71),'team':(143,143,143),
 'khaki':(189,171,132),'cloth':(144,128,94),
 'paint':(194,175,136),'cab':(181,160,118),'van':(185,166,128),
 'bag0':(186,170,136),'bag1':(200,184,150),'bag2':(172,158,125),
 'bag3':(193,177,141),'bag4':(181,163,128),
 'wood':(138,111,77),'brick':(163,133,97),
 'rubber':(79,75,57),'metal':(114,106,88),'vent':(80,75,64),'burn':(63,56,48),
 'tire':(52,47,40),'glass':(50,63,64),'iron':(74,69,57),'wire':(62,55,41),
 'pole':(145,133,102),'light':(212,204,167),'dark':(41,36,31),'strap':(122,112,79),
 'char':(53,47,41),'hub':(136,125,98),'lumber':(163,138,98),'grill':(81,76,68),
 'pack':(119,114,78),'straw':(174,156,119),'soot':(91,76,63),'edge':(90,79,62)
}
slots=[(x*256,y*256) for y in range(4,8) for x in range(8) if x>=3 or y==7]
for i,k in enumerate(colors):
    if i<19:
        swatches[k]=(*slots[i],256,256)
    else:
        j=i-19
        x,y=slots[19+j//4]
        swatches[k]=(x+j%2*128,y+j%4//2*128,128,128)
def uvkey(k,s,t):
    if k=='net': return (s,t)
    x,y,w,h=swatches[k]
    m=4.5
    return ((x+m+(w-m*2)*s)/2048,(y+m+(h-m*2)*t)/2048)

# CPU raster bake, in display-referred bytes. Derive stains and fabric wear
# in local panel coordinates and embankment/track masks in plan coordinates.
def noise_field(n, seed, scales):
    rng=random.Random(seed)
    data=[0.]*(n*n)
    for step,amp in scales:
        m=n//step+2
        p=[rng.uniform(-amp,amp) for _ in range(m*m)]
        ix=[(x//step,(x%step)/step) for x in range(n)]
        for y in range(n):
            j=y//step*m
            f=(y%step)/step
            row=[p[j+i]+(p[j+i+m]-p[j+i])*f for i in range(m)]
            off=y*n
            for x,(a,b) in enumerate(ix):
                data[off+x]+=row[a]+(row[a+1]-row[a])*b
    return data

def png(path,w,h,rgba):
    def chunk(t,d):
        return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d))
    dat=b''.join(b'\0'+rgba[i:i+w*4] for i in range(0,len(rgba),w*4))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0))+
                     chunk(b'IDAT',zlib.compress(dat,6))+chunk(b'IEND',b''))

def bake_meshcloth():
    # Continuous knotted warp and weft, carrying staggered cut strips of scrim.
    n=512
    rng=random.Random(2041)
    cloud=noise_field(n,16,[(96,1),(38,.54),(13,.34),(4,.15)])
    data=bytearray()
    palette=[(74,68,47),(95,86,58),(124,114,78),(152,134,98),(177,159,116)]
    keep=[[rng.random() for x in range(36)] for y in range(20)]
    for j in range(n):
        for i in range(n):
            u=(i+3.4*sin(j*.06)+2.0*sin(i*.105+j*.042)+.8*sin(i*.17-j*.22))/16
            v=(j+3.2*sin(i*.08)+1.6*sin(i*.074-j*.091)+.6*sin(j*.251+i*.17))/16
            a=u+v*.16
            b=v-u*.21
            dx=abs(a-round(a))
            dy=abs(b-round(b))
            c=cloud[j*n+i]
            fibre=dx<.042 or dy<.041
            r=keep[floor(b*.53)%20][floor(a)%36]
            # Broken lobes with trellis visible across their openings
            f=(a%1 + .17*sin(4.72*b+int(a)*1.2) +.12*sin(2*b))%1
            leaf = f<.36+.095*sin(5*b+a)+.04*c and r>.15
            leaf |= (dy<.16+.075*sin(a*5+b) and r<.68 and dx<.4)
            col=palette[int(clamp(2.43+2.45*c+.45*sin(a*4+b),0,4))]
            d=rng.uniform(-12,12)+6*sin(17*a+3*b) if leaf else -23
            data.extend((byte(col[0]+d),byte(col[1]+d),byte(col[2]+d),255 if fibre or leaf else 0))
    # PNG scanlines run downwards
    png(LACE,n,n,data)

def bake():
    info('Baking surface atlas')
    n=2048
    out=bytearray((125,110,85,255))*(n*n)
    rng=random.Random(250)
    def put(i,r,g,b):
        out[i]=byte(r)
        out[i+1]=byte(g)
        out[i+2]=byte(b)
    def stain(field,n,x,y,rx,ry,value,rough=.0):
        for j in range(max(0,int(y-ry)),min(n,int(y+ry+1))):
            f=1-((j-y)/ry)**2
            for i in range(max(0,int(x-rx)),min(n,int(x+rx+1))):
                q=f-((i-x)/rx)**2
                if q>0: field[j*n+i]+=value*(q**.78)*(1+rng.uniform(-rough,rough))
    s=1024
    cloud=noise_field(s,1,[(178,12),(78,13),(29,10),(11,7),(4,8),(2,6)])
    fine=noise_field(s,57,[(10,1),(4,.8),(2,.56)])
    # Low, irregular aprons of dirt along each sandbag course, oily vehicle bays.
    for cx,cy in [*PADS,(1.48,-1.47),(1.55,.42),(1.5,1.43),(1.44,-.41)]:
        for i in range(13):
            stain(cloud,s,(cx+ rng.uniform(-.31,.31)+2)*256,(cy+rng.uniform(-.4,.4)+2)*256,
                  rng.randint(14,60),rng.randint(10,42),-rng.uniform(8,27),.19)
    for j in range(s):
        y=(j-511.5)/256
        lines=[]
        for cx in [-1.245,.225,1.48]:
            for side in [-1,1]:
                lines.append(cx+side*(.193 if cx>1 else .154)+.031*sin(4*y+cx)+.023*y)
                if y<-1.15: lines.append(cx+.19*side-.064+.38*(y+1.34)**2)
        for i in range(s):
            k=j*s+i
            x=(i-511.5)/256
            q=cloud[k]
            r=fine[k]
            dust=0
            for l in lines:
                dx=abs(l-x+r*.0023)
                if dx<.057:
                    q-=(1-dx/.057)*(15+4*r)
                    if dx<.03:
                        q-= 10 if (j+dx*97)%6<3.6 else 2
            if x<.99:
                a=abs(x-(-1.245 if x<-.51 else .225))
                b=y-(-.8 if y<-.01 else .78)
                v=min(abs(a-.632) if -.64<b<.67 else 9,abs(b-.643) if a<.686 else 9)
                q-=max(0,1-v/.16)*35
                dust=clamp((.609-max(a,abs(b)))*19)
                q+=dust*9
            if x>.965 and -1.96<y<-.98:
                d=max(abs(x-1.48),abs(y+1.47))
                q-=max(0,1-abs(d-.456)/.07)*29
                dust=clamp((.45-d)*25)
                q+=dust*7
            q+=rng.gauss(0,7)+r*6
            q-=clamp((max(abs(x),abs(y))-1.92)*13)*13
            # Pebbles with an adjacent crescent of occlusion
            put((j*n+i)*4,169+q-4*dust,142+.92*q,106+.77*q+6*dust)
    for _ in range(29000):
        i=rng.randrange(4,s-4)
        j=rng.randrange(4,s-4)
        w=rng.choice([1,1,1,1,1,2,2,3])
        k=(j*n+i)*4
        d=rng.randint(-32,20)
        for a in range(w):
            for b in range(w):
                if w>1 and a==b==0: continue
                l=k+(a*n+b)*4
                tone=d+(7 if a else -18)
                put(l,out[l]+tone,out[l+1]+tone,out[l+2]+tone)
    info('Baking pierced planks')
    # Twelve runs of pierced steel planking, three rows of flanged holes
    # per run. Split joints, retaining clips and dust packed in the recesses.
    pat=noise_field(s,42,[(240,14),(86,11),(21,8),(6,6),(2,5)])
    for l in range(38):
        x,y=rng.randint(100,935),rng.randint(60,945)
        stain(pat,s,x,y,rng.uniform(20,100),rng.uniform(12,42),-rng.uniform(15,42),.17)
        for _ in range(6):
            stain(pat,s,x+rng.uniform(-48,48),y+rng.uniform(-37,37),rng.uniform(3,13),rng.uniform(3,11),-25,.2)
    plank=[rng.uniform(-15,15) for _ in range(12)]
    for j in range(s):
        v=clamp((j-4)/1015)
        p=min(11,int(v*12))
        b=v*12-p
        ey=min(b,1-b)*84
        hy=((b*3)%1-.5)*28
        grain=rng.uniform(-5,5)
        for i in range(s):
            u=clamp((i-4)/1015)
            k=j*s+i
            a=u*32
            hx=((a+.18*(int(3*b)%2))%1-.5)*30
            ex=min(u,1-u)*1015
            joint=abs(u-[.322,.717,.51,.865,.423][p%5])*1015
            e=min(ex,ey,joint)
            r=fine[k]
            o=pat[k]+r*4
            q=plank[p]+o+grain+rng.gauss(0,6)
            # compressed wheel paths and fretting
            q-=max(0,1-abs(abs(u-.5)-.146)/.059)*12
            q-=max(0,1-min(ey,ex)/9)*16
            q+=6*sin(b*6*pi)
            rad=hypot(hx,hy)+.32*r
            if rad<9.8 and min(joint,ex)>6:
                if rad<6.65: q=q*.4-77+hy*1.7
                else: q+= (13 if hy<0 else -29)*(9.8-rad)*.36
            if e<2.52: q=q*.33-76
            elif e<4.7: q+=13
            if abs(ey-4)<2 and abs((a*2)%2-1)<.16: q-=36
            if min(joint,ex)<7 and abs(hy)<3: q-=35
            put((j*n+i+s)*4,134+q,125+.96*q,105+.85*q)
    # Independent scorched version of the site for the destroyed state
    s=768
    burn=noise_field(s,72,[(80,.34),(32,.22),(13,.15),(6,.18),(2,.16)])
    for cx,cy in [*PADS,(1.55,.47),(1.4,-.45),(1.45,1.49),(-.44,.05)]:
        x,y=(2+cx)*192,(2+cy)*192
        stain(burn,s,x,y,159,162,.63,.18)
        for _ in range(11):
            stain(burn,s,x+rng.randint(-100,100),y+rng.randint(-100,100),rng.randint(17,89),rng.randint(22,81),.59,.24)
    for j in range(s):
        for i in range(s):
            k=(int(j*4/3)*n+int(i*4/3))*4
            q=clamp(burn[j*s+i],0,1.14)
            put(((1024+j)*n+i)*4, out[k]*(1-.71*q),out[k+1]*(1-.68*q),out[k+2]*(1-.65*q))
    info('Baking wear and panel seams')
    for tag,(R,G,B) in colors.items():
        x,y,w,h=swatches[tag]
        a=noise_field(w,rng.randrange(90000),[(76,9),(29,8),(11,6),(4,5),(2,4)])
        streak=noise_field(w,rng.randrange(90000),[(26,12),(5,9),(2,6)])
        for j in range(h):
            v=clamp((j-4)/(h-9))
            for i in range(w):
                u=clamp((i-4)/(w-9))
                k=j*w+i
                r=a[k]
                d=min(u,v,1-u,1-v)
                g=streak[(j//7)*w+i]
                grit=rng.gauss(0,4)
                q=r+grit
                dust=0
                if tag.startswith('bag'):
                    q+=2-39*max(0,1-d*6)-14*max(0,1-d*17)+3*sin(u*65+g*.17)
                    q+= 5*sin(v*45+r*.12)*abs(u-.5)
                    if .047<d<.061: q-=14
                elif tag in ('canvas','olive','team','cloth','khaki','straw','pack'):
                    q+=g*.77+6*cos(28*u+3*sin(5*v))+5*sin(39*u+3*v)
                    q+=9*v-29*max(0,1-d*10)-19*(1-v)**4
                    if min(abs(u-.038),abs(u-.962),abs(v-.047),abs(v-.953))<.006: q-=32
                    if abs(u-.07)<.009 and int(v*55)%2: q-=16
                    dust=.13*(1-v)**3
                elif tag=='brick':
                    row=v*3
                    f=(u*2.4+(int(row)%2)*.5)%1
                    ed=min(row%1,1-row%1,f,1-f)+r*.0018
                    q+=grit*1.3+(-41 if ed<.022 else 7 if ed<.055 else 0)
                elif tag in ('wood','lumber'):
                    f=(u*5)%1
                    q+=g+(-45 if f<.052 else 0)
                    q-=25*max(0,1-d*20)
                    if min(abs(u-.07),abs(u-.93))<.029: q-=34
                elif tag in ('grill','vent'):
                    f=(v*14)%1
                    q+=-35 if f<.39 else 27*f
                    if d<.063 or abs(u-.52)<.018: q=16+r
                elif tag=='glass':
                    q=q*.24+v*18-10+4*sin(14*(u-v*.29))
                    if d<.049: q-=27
                    if .053<d<.063: q+=18
                elif tag=='tire':
                    q=q*.45+(9 if ((u+abs(v-.5)*.14)*5)%1<.28 else -3)
                    dust=.09*(1-v)
                elif tag=='rubber':
                    q=q*.73+7*sin(u*32+v*6)+7*cos(v*26+u)+4*sin(51*u-v*8)
                    q-=22*max(0,1-d*12)
                    if abs(d-.055)<.008: q-=20
                else:
                    q+=g*.35+v*12-8-max(0,1-d*15)*30
                    if tag in ('burn','soot','char'): q+=r*1.3+g*.45
                    if tag in ('paint','van','cab'):
                        q-=16*(1-v)**2
                        if abs(d-.052)<.005: q-=30
                        if tag=='van' and (u*4)%1<.02: q-=34
                        if (u*9)%1<.069 and abs(min(v,1-v)-.076)<.01: q-=48
                        if d<.026+r*.00085: q-=max(0,16-r*1.35)
                    dust=.18*(1-v)**3
                if tag=='team': dust=0
                put(((y+j)*n+x+i)*4,(R+q)*(1-dust)+dust*166,(G+q)*(1-dust)+dust*141,(B+q)*(1-dust)+dust*105)
    # Encode once, via Blender's JPEG writer. PNG is just the lossless staging buffer.
    stage=DIR/'bake-stage.png'
    png(stage,n,n,b''.join(out[i:i+n*4] for i in range((n-1)*n*4,-1,-n*4)))
    img=bpy.data.images.load(str(stage))
    sc=bpy.context.scene
    sc.view_settings.view_transform='Standard'
    sc.render.image_settings.file_format='JPEG'
    sc.render.image_settings.quality=88
    sc.render.image_settings.color_mode='RGB'
    img.save_render(str(ATLAS),scene=sc)
    bpy.data.images.remove(img)
    stage.unlink()
    bake_meshcloth()
    info('Texture sizes',ATLAS.stat().st_size,LACE.stat().st_size)

rng=random.Random(7011)
rnd=rng.uniform
V=Vector
materials={}
def build_materials():
    atlas=bpy.data.images.load(str(ATLAS))
    net=bpy.data.images.load(str(LACE))
    for name in MATS:
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        m.use_backface_culling=False
        node=m.node_tree.nodes
        p=node.get('Principled BSDF')
        p.inputs['Roughness'].default_value={'Ground':.97,'Metal':.86,'Paint':.83}.get(name,.94)
        t=node.new('ShaderNodeTexImage')
        t.location=(-460,300)
        t.image=net if name=='Net' else atlas
        m.node_tree.links.new(t.outputs['Color'],p.inputs['Base Color'])
        if name=='Net':
            m.node_tree.links.new(t.outputs['Alpha'],p.inputs['Alpha'])
            m.alpha_threshold=.48
            m.surface_render_method='DITHERED'
            m.use_transparent_shadow=True
        materials[name]=m

def surface(k):
    if k in ('earth','ash','brick'): return 'Ground'
    if k=='team': return 'TeamColor'
    if k=='net': return 'Net'
    if k in ('metal','steel','pole','iron','wire','vent','grill','edge','light','hub'): return 'Metal'
    if k in ('paint','cab','van','glass','burn','tire','char','soot'): return 'Paint'
    return 'Canvas'

class Batch:
    def __init__(self,name):
        self.name=name
        self.points=[]
        self.faces=[]
        self.uv=[]
        self.slots=[]
        self.sm=[]
        self.indices={}
        self.tris=0
    def emit(self,pts,k,uv=None,smooth=False):
        if uv is None: uv=[(0,0),(1,0),(1,1),(0,1)] if len(pts)==4 else [(.5+.5*cos(i*TAU/len(pts)),.5+.5*sin(i*TAU/len(pts))) for i in range(len(pts))]
        ids=[]
        for p in pts:
            pt=tuple(p)
            if pt not in self.indices:
                self.indices[pt]=len(self.points)
                self.points.append(pt)
            ids.append(self.indices[pt])
        assert len(set(ids))==len(ids), (pts,k)
        self.faces.append(ids)
        self.uv.extend(uvkey(k,*coords) for coords in uv)
        self.slots.append(surface(k))
        self.sm.append(smooth)
        self.tris+=len(pts)-2
    def finish(self,root):
        d=bpy.data.meshes.new(self.name)
        d.from_pydata(self.points,[],self.faces)
        d.update()
        ob=bpy.data.objects.new(self.name,d)
        bpy.context.collection.objects.link(ob)
        ob.parent=root
        names=sorted(set(self.slots))
        for name in names: d.materials.append(materials[name])
        for f,m,s in zip(d.polygons,self.slots,self.sm):
            f.material_index=names.index(m)
            f.use_smooth=s
        layer=d.uv_layers.new(name='UVMap')
        layer.data.foreach_set('uv',array('f',(v for pair in self.uv for v in pair)))
        assert not d.validate(verbose=True)
        info(self.name,self.tris,'triangles',len(self.points),'vertices')
        return ob
def face(*a,**kw): group.emit(*a,**kw)

def P(x,y,z,a,u,v,h):
    return (x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),z+h)

def rect(w,d,b=0):
    u,v=w/2,d/2
    if b:
        return [(-u+b,-v),(u-b,-v),(u,-v+b),(u,v-b),(u-b,v),(-u+b,v),(-u,v-b),(-u,-v+b)]
    return [(-u,-v),(u,-v),(u,v),(-u,v)]
def box(x,y,z,w,d,h,k,a=0,b=0,top=None,base=False,taper=1):
    # z is the bottom of the part
    r=rect(w,d,b)
    lo=[P(x,y,z,a,u,v,0) for u,v in r]
    hi=[P(x,y,z,a,u*taper,v*taper,h) for u,v in r]
    uv=[(.5+u/w,.5+v/d) for u,v in r]
    if base: face(lo[::-1],k,uv[::-1])
    for j in range(len(r)):
        i=j-1
        face([lo[i],lo[j],hi[j],hi[i]],k)
    face(hi,top or k,uv)
    return hi

def rod(p1,p2,r,k='pole',n=6,r2=None,cap=1,smooth=True):
    a,b=V(p1),V(p2)
    t=(b-a).normalized()
    e=t.cross(V((0,0,1) if abs(t.z)<.95 else (0,1,0))).normalized()
    f=t.cross(e)
    vs=[cos(i*TAU/n)*e+sin(i*TAU/n)*f for i in range(n)]
    lo=[a+r*d for d in vs]
    hi=[b+(r2 if r2 is not None else r)*d for d in vs]
    for i in range(n):
        face([lo[i-1],lo[i],hi[i],hi[i-1]],k,smooth=smooth)
    if cap: face(hi,k)
    if cap>1: face(lo[::-1],k)

def path(pts,r,k='wire',n=4):
    # Continuous mitred hose or guy wire along an open polyline
    last=None
    vs=[V(p) for p in pts]
    for j,v in enumerate(vs):
        t=(vs[min(j+1,len(vs)-1)]-vs[max(0,j-1)]).normalized()
        if last is None:
            e=t.cross(V((0,0,1) if abs(t.z)<.95 else (1,0,0))).normalized()
        f=t.cross(e).normalized()
        e=f.cross(t)
        ring=[v+r*(cos(TAU*i/n)*e+sin(TAU*i/n)*f) for i in range(n)]
        if last is not None:
            for i in range(n):
                face([last[i-1],last[i],ring[i],ring[i-1]],k,smooth=True)
        last=ring

def sheet(x,y,z,w,d,a,k,uv=(0,0,1,1)):
    u,v,s,t=uv
    face([P(x,y,z,a,m,n,0) for m,n in rect(w,d)],k,[(u,v),(s,v),(s,t),(u,t)])

def earth(dead=False):
    # Low chamfered berm with a few uneven cuts at the perimeter
    poly=[(-2,-1.88),(-1.94,-1.97),(-1.75,-2),(-.73,-1.99),(-.38,-2),(.86,-1.99),(1.26,-2),
          (1.92,-2),(2,-1.86),(1.989,-.87),(2,.12),(2,1.92),(1.91,2),(1.09,1.996),(.75,2),
          (-.89,1.99),(-1.88,2),(-2,1.86),(-1.993,.98),(-2,.03),(-1.996,-.54)]
    lo=[(x,y,0) for x,y in poly]
    hi=[(x*.988,y*.988,.013) for x,y in poly]
    k='ash' if dead else 'earth'
    face(hi,k,[(x/4+.5,y/4+.5) for x,y,z in hi])
    for j in range(len(poly)): face([lo[j-1],lo[j],hi[j],hi[j-1]],'soot' if dead else 'edge')

def sack(x,y,z,a,w=.242,d=.156,h=.107,k=None,simple=False):
    # Pinched corners, fuller waist, compressed contact faces. Each bag is
    # slightly different even within a single course.
    k=k or 'bag'+str(rng.randrange(5))
    a+=rnd(-.058,.058)
    w*=rnd(.972,1.027)
    h*=rnd(.96,1.04)
    d*=rnd(.94,1.045)
    def pt(u,v,t):
        return P(x,y,z,a,u*w*.5,v*d*.5,h*t)
    def capring(t):
        return [pt(i*rnd(.716,.89),j*rnd(.58,.78),t+rnd(-.027,.027)) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    lo=capring(.04)
    hi=capring(.97)
    if simple:
        mid=[pt(i*rnd(.98,1.1),j*rnd(.94,1),rnd(.37,.6)) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        for l,u in ((lo,mid),(mid,hi)):
            for i in range(4): face([l[i-1],l[i],u[i],u[i-1]],k,smooth=True)
    else:
        mid=[pt(u,v,rnd(.39,.62)) for u,v in [(-.82,-1),(.82,-1),(1,-.68),(1,.68),(.82,1),(-.82,1),(-1,.68),(-1,-.68)]]
        for i in range(4):
            a0,a1,a2=mid[2*i],mid[2*i+1],mid[(2*i+2)%8]
            j=(i+1)%4
            face([lo[i],lo[j],a1,a0],k,[(0,0),(1,0),(1,.52),(0,.52)],True)
            face([a0,a1,hi[j],hi[i]],k,[(0,.52),(1,.52),(1,1),(0,1)],True)
            face([a1,lo[j],a2,hi[j]],k,smooth=True)
    face(hi,k,smooth=True)
    face(lo[::-1],k,smooth=True)
def wallrun(x,y,angle,length,num,levels=3,small=1):
    for layer in range(levels):
        count=num+layer%2
        cell=length/count
        for j in range(count):
            X,Y,Z=P(x,y,.014,angle,(j+.5-count/2)*cell,rnd(-.009,.009),layer*.088*small)
            sack(X,Y,Z,angle,cell*1.02,.157*small,.105*small)
def walls(x,y):
    for sign in (-1,1):
        wallrun(x+sign*.63,y-.036,pi*.5,1.2,5)
    wallrun(x,y+.637,0,1.39,6)
def psp(x,y,count=12,start=0,z=.014,flip=False):
    size=1.102
    step=size/12
    cy=y+size*((start+count/2)/12-.5)
    box(x,cy,z,size,count*step,.006,'iron')
    u,v=(1,0) if flip else (0,1)
    sheet(x,cy,z+.0067,size,count*step,0,'steel',(u,start/12,v,(start+count)/12))
def crate(x,y,z=.014,a=0,w=.209,d=.146,h=.137,simple=False):
    box(x,y,z,w,d,h,'wood',a,top='lumber')
    if not simple:
        for t in (-.34,.34):
            X,Y,Z=P(x,y,z,a,t*w,0,0)
            box(X,Y,Z,.014,d+.007,h+.006,'strap',a)
def lamp(x,y,h=.426):
    rod((x,y,.014),(x,y,h),.009,'pole',5,r2=.0065)
    box(x,y,.015,.056,.054,.066,'iron')
    box(x,y,h-.02,.09,.047,.046,'metal')
    box(x,y-.026,h-.012,.071,.01,.029,'light')

def fly(x,y,id):
    # Four independent flys. Support lines run along the side revetments,
    # leaving all taxi entries free. Cut the front hem with shallow scallops.
    nx,ny=14,7
    phase=1.97*id+.56
    height=[.723,.672,.70,.756][id]
    def sag(u,v):
        s,t=sin(pi*u),sin(pi*v)
        a=height+.032*(u-.5)+.022*cos(phase)*v
        a-=s*(.114+.019*sin(phase+u*6))+.069*t
        a+=s*.037*cos(4*pi*u+phase+v)*(.82+.18*cos(3*pi*v))
        a+=t*.018*sin(13*u+7*v+phase)
        return a
    poles=[]
    for a in (0,1):
        for b in (0,1):
            xx=x+(a-.5)*1.27
            yy=y-.021+b*.676
            z=sag(a,b)
            poles.append((xx,yy,z))
            rod((xx,yy,.253),(xx,yy,z+.033),.0115,'pole',6)
            rod((xx,yy,z-.034),(xx,yy,z+.021),.017,'strap',6)
            rod((xx,yy,.39),(xx,yy,.428),.0135,'iron',5,cap=0)
            if b==0:
                tie=(xx+.029*(2*a-1),y-.69,.041)
                path([(xx,yy,z-.018),(xx,y-.33,z*.53),tie],.0041,'wire',3)
                rod((tie[0],tie[1],.012),(tie[0],tie[1]-.019,.084),.009,'metal',4)
            else:
                path([(xx,yy,z-.016),(xx,y+.745,.038)],.0039,'wire',3)
    rows=[]
    for j in range(ny+1):
        row=[]
        v=j/ny
        for i in range(nx+1):
            u=i/nx
            loose=0<i<nx and j==0
            corner=i in (0,nx) and j in (0,ny)
            X=x+(u-.5)*1.27
            Y=y-.021+v*.676
            Z=sag(u,v)
            if not corner:
                X+=rnd(-.014,.014)+(.024 if i==0 else -.024 if i==nx else 0)*sin(pi*v)
                Y+=rnd(-.019,.019) + (rnd(-.072,.011) if loose else 0)
                Z+=rnd(-.016,.011)-(.035 if loose and i%3==1 else 0)
            row.append((X,Y,Z))
        rows.append(row)
    def tex(i,j):
        u,v=i/nx,j/ny
        return (u if id%2==0 else 1-u,.46*v+.023+id*.158)
    for j in range(ny):
        for i in range(nx):
            uv=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            face([rows[b][a] for a,b in uv],'net',[tex(a,b) for a,b in uv],True)
            if id==2 and 2<=i<12 and 1<=j<7:
                face([(X,Y,Z+.008) for X,Y,Z in [rows[b][a] for a,b in uv]],'team',
                     [((a-2)/10,(b-1)/6) for a,b in uv],True)
    for side in (0,-1):
        path([row[side] for row in rows[::2]+[rows[-1]]],.005,'strap',3)
        path(rows[side][::2],.005,'strap',3)

def shelter():
    x,y=1.474,1.455
    # A tensioned, shallow polygonal arch. Stitched panels dip between
    # five bows. Both the inside lining and the open throat are visible.
    arch=[(-.434,.018),(-.443,.297),(-.403,.43),(-.288,.551),(-.116,.625),(0,.641),
          (.116,.625),(.288,.551),(.403,.43),(.443,.297),(.434,.018)]
    def pos(i,t):
        X,Z=arch[i]
        slack=sin(t*4*pi)**2
        return (x+X*(1-.031*slack),y-.49+t*.98,Z-slack*(.018+.008*cos(i*2))*(Z/.641))
    for j in range(8):
        for i in range(10):
            k='team' if 2<=i<8 else ('khaki' if i in (1,8) else 'canvas')
            def tex(a,b):
                u=(a-2)/6 if k=='team' else (a-i)
                return (u,b/2-j//2)
            ij=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            face([pos(a,b/8) for a,b in ij],k,[tex(a,b) for a,b in ij],True)
    face([pos(i,1) for i in range(11)],'cloth',[(.5+u/.9,z/.66) for u,z in arch])
    for j in range(5):
        t=j/4
        for i in range(10):
            # Raised sleeves covering the bow frames
            a,b=pos(i,t),pos(i+1,t)
            def tab(p,dy):
                return (x+(p[0]-x)*1.009,p[1]+dy,p[2]+.005)
            k='straw' if j in (0,4) else 'strap'
            face([tab(a,-.009),tab(b,-.009),tab(b,.009),tab(a,.009)],k)
    path([pos(i,0) for i in range(11)],.017,'khaki',6)
    path([pos(i,1) for i in range(11)],.013,'straw',4)
    # Dark floor, rolled-up door, tied-open curtains and front lintel
    box(x,y,.014,.863,.972,.015,'edge')
    for i in range(2,8):
        X,Z=arch[i]
        U,H=arch[i+1]
        face([(x+X,.961,.405),(x+U,.961,.405),(x+U,.961,H),(x+X,.961,Z)],'canvas')
    rod((x-.402,.947,.421),(x+.402,.947,.421),.033,'olive',9,cap=2)
    for dx in (-.316,-.136,.136,.316):
        rod((x+dx-.011,.947,.421),(x+dx+.011,.947,.421),.035,'straw',7,cap=0)
    for sg in (-1,1):
        front=[(.427,.025),(.269,.023),(.342,.222),(.245,.426),(.41,.426)]
        face([(x+sg*u,.946,z) for u,z in front],'khaki',[(1,0),(0,0),(.34,.5),(0,1),(1,1)])
        rod((x+sg*.39,.957,.02),(x+sg*.39,.957,.421),.012,'pole',6)
        box(x+sg*.386,.943,.191,.105,.035,.028,'strap')
        box(x+sg*.431,y,.018,.022,.974,.087,'olive')
        for j in (0,2,4):
            end=(x+sg*.508,y+(.437 if j==4 else -.56 if j==0 else .035),.026)
            path([(x+sg*.413,y-.49+.245*j,.396),end],.004,'wire',3)
            rod(end,(end[0],end[1]-.01,.067),.008,'iron',4)
    crate(1.26,1.77,.029,.09)
    crate(1.535,1.79,.029,-.05)
    crate(1.31,1.77,.174,-.035,simple=True)

def wheel(x,y,z,r,w,side,old=False):
    X=x+side*w/2
    rod((x-side*w/2,y,z),(X,y,z),r,'char' if old else 'tire',9 if old else 12,cap=2)
    rod((X,y,z),(X+side*.01,y,z),r*.579,'soot' if old else 'hub',7 if old else 9)
    if not old:
        rod((X+side*.011,y,z),(X+side*.019,y,z),r*.269,'metal',7)

def truck():
    x=1.58
    # Chassis, axles and three pairs of tyres
    box(x,.423,.091,.318,.799,.067,'iron')
    for y in (.14,.54,.727):
        rod((x-.167,y,.1),(x+.167,y,.1),.032,'iron',6,cap=0)
        for side in (-1,1): wheel(x+side*.181,y,.1,.087,.073,side)
    # Command van with roof rails, equipment pods, door, vents and steps
    box(x,.572,.18,.436,.556,.245,'van',b=.019,base=True)
    box(x,.572,.421,.449,.572,.023,'paint',b=.022)
    box(x,.568,.444,.331,.448,.009,'cab')
    box(x,.706,.453,.197,.143,.039,'paint',b=.011,top='vent')
    box(x,.452,.453,.149,.12,.022,'paint',top='grill')
    for s in (-1,1):
        X=x+s*.223
        box(X,.603,.16,.038,.434,.029,'pole')
        box(X,.483,.203,.018,.162,.193,'cab')
        box(X+s*.01,.483,.311,.009,.11,.061,'glass')
        box(X+s*.01,.537,.273,.009,.031,.012,'iron')
        box(X,.716,.254,.018,.159,.102,'vent')
        box(X-s*.047,.58,.453,.016,.506,.021,'pole')
        box(X,.343,.135,.067,.188,.023,'metal')
    # Cabover with chamfered nose, framed split screen, wheel flares
    box(x,.131,.15,.408,.248,.106,'cab',b=.026,base=True)
    box(x,.133,.249,.394,.23,.111,'glass',b=.027,taper=.904)
    box(x,.133,.357,.395,.23,.025,'paint',b=.028)
    box(x,.129,.382,.19,.125,.013,'cab',b=.014)
    box(x,-.001,.179,.207,.021,.074,'grill')
    box(x,-.012,.115,.442,.04,.05,'pole',b=.009)
    box(x,.018,.248,.012,.026,.118,'paint')
    for s in (-1,1):
        X=x+s*.186
        for y in (.044,.188,.232):
            box(X,y,.246,.023,.016,.119,'paint')
        rod((x+s*.174,.025,.244),(x+s*.158,.036,.36),.012,'paint',4)
        box(x+s*.158,.002,.187,.051,.018,.039,'light')
        box(x+s*.215,.141,.189,.052,.198,.019,'paint')
        box(x+s*.219,.239,.104,.056,.063,.019,'metal')
        rod((X,.06,.304),(x+s*.25,.046,.306),.006,'pole',4)
        box(x+s*.247,.045,.275,.021,.016,.059,'iron')
    # Telescoping communications mast on an outrigger. No rotating meshes.
    x,y=1.305,.773
    box(x+.04,y,.038,.174,.118,.082,'pole')
    rod((x,y,.03),(x,y,.462),.037,'cab',8)
    for j,(z,end,r) in enumerate([(.452,.908,.024),(.902,1.346,.019),(1.337,1.809,.014)]):
        rod((x,y,z),(x,y,end),r,'pole' if j==0 else 'iron',7)
        rod((x,y,z),(x,y,z+.038),r+.006,'iron',7)
    rod((x-.167,y,1.697),(x+.167,y,1.697),.012,'metal',5,cap=2)
    for dx in (-.145,0,.145):
        rod((x+dx,y,1.67),(x+dx,y,1.892 if dx else 2.056),.007,'iron',5,r2=.0038)
        rod((x+dx,y,1.665),(x+dx,y,1.752),.013,'paint',6)
    box(x,y-.025,1.264,.078,.039,.141,'paint')
    for anchor in [(1.045,.878,.027),(1.949,.883,.027),(1.084,.387,.024)]:
        path([(x,y,.937),anchor],.0029,'wire',3)
    path([(x,y,.338),(x-.022,y-.021,.248),(x+.023,y-.097,.169),(x+.117,y-.122,.247)],.006,'wire')

def fuel():
    # Two flexible, restrained tanks in an earthen bag bund
    for i,Y in enumerate((-.305,-.551)):
        X=1.487
        rings=[]
        for j,(w,d,b,h) in enumerate([(.685,.214,.056,.018),(.71,.242,.052,.058),(.613,.182,.042,.121),(.443,.109,.03,.142)]):
            ring=[(X+a,Y+b1,h+rnd(-.005,.006)) for a,b1 in rect(w,d,b)]
            if rings:
                for a in range(8):
                    face([rings[-1][a-1],rings[-1][a],ring[a],ring[a-1]],'rubber' if i==0 else 'olive',smooth=True)
            rings.append(ring)
        face(ring,'rubber' if i==0 else 'olive',[(.5+(x-X)/.45,.5+(y-Y)/.123) for x,y,z in ring],True)
        for dx in (-.199,.199):
            seam=[(-.118,.039),(-.123,.071),(-.091,.13),(-.05,.151),(.05,.151),(.091,.13),(.123,.071),(.118,.039)]
            for a,b in zip(seam,seam[1:]):
                face([(X+dx+t,Y+v,z) for t,(v,z) in [(-.011,a),(.011,a),(.011,b),(-.011,b)]],'strap')
        rod((1.392,Y,.133),(1.392,Y,.173),.026,'iron',8)
        rod((1.392,Y,.17),(1.392,Y,.184),.03,'pole',8)
        path([(1.39,Y,.168),(1.239,Y+.012,.143),(1.115,Y-.008,.061),(1.119,-.163,.105),(1.152,.054,.104)],.009,'wire',5)
    for x in (1.062,1.916): wallrun(x,-.428,pi/2,.52,3,1,.72)
    for y in (-.12,-.74): wallrun(1.492,y,0,.93,5,1,.73)
    # Pump trailer, two road wheels, louvers and towbar
    box(1.143,.172,.083,.201,.253,.032,'iron')
    for s in (-1,1):
        wheel(1.143+s*.112,.181,.068,.053,.038,s,True)
        rod((1.143+s*.079,.289,.09),(1.143,.415,.081),.011,'metal',4)
    box(1.143,.178,.112,.183,.217,.123,'cab',b=.014,top='paint')
    box(1.143,.063,.142,.138,.014,.063,'vent')
    box(1.143,.168,.23,.114,.083,.017,'olive')
    rod((1.115,.262,.216),(1.115,.262,.301),.011,'iron',6)

def drop():
    # An open earth drive-in with two guide rails and a recessed receiver
    for s in (-1,1):
        x=1.48+s*.462
        box(x,-1.47,.014,.038,.945,.039,'metal',b=.007,top='pole')
        box(x,-1.135,.052,.043,.211,.049,'cab',b=.006)
        for y in (-1.74,-1.43,-1.18):
            box(x,y,.049,.05,.044,.014,'iron')
    box(1.48,-1.016,.015,.931,.054,.064,'metal')
    box(1.48,-1.104,.014,.762,.129,.011,'grill')
    for i in range(13):
        box(1.48+(i-6)*.058,-1.104,.025,.012,.12,.008,'pole')
    box(1.48,-1.93,.014,.887,.025,.007,'metal')
    lamp(1.933,-.93,.39)

def finished():
    earth()
    for id,(x,y) in enumerate(PADS):
        psp(x,y,flip=id%2)
        walls(x,y)
        for s in (-1,1):
            # Chocks gathered just past the open end of the wall
            box(x+s*.612,y-.715,.014,.083,.06,.037,'strap',.08*s,taper=.68)
    info('Ground and revetments',group.tris)
    # Rear service pockets behind a low mud-brick curb
    for x in (-1.26,.204):
        box(x,1.911,.012,1.344,.12,.155,'brick',b=.02,taper=.969)
    for x,y,a in [(-1.739,1.645,-.09),(-1.512,1.627,-.04),(-1.711,1.65,.034),(.54,1.68,.07),(.77,1.707,.035)]:
        crate(x,y,.16 if x==-1.711 else .014,a)
    for i in range(4):
        x=-.292+i*.156
        rod((x,1.611,.015),(x,1.611,.198),.068,'olive' if i%3==0 else 'pole',9)
        rod((x,1.611,.132),(x,1.611,.146),.071,'strap',8,cap=0)
    lamp(-.51,-1.532)
    lamp(-1.932,1.72,.51)
    shelter()
    info('Through tent',group.tris)
    truck()
    info('Through truck',group.tris)
    fuel()
    drop()

def nets():
    for i,(x,y) in enumerate(PADS): fly(x,y,i)

def empty(name,loc=(0,0,0),par=None):
    ob=bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(ob)
    ob.empty_display_size=.086
    ob.location=loc
    ob.parent=par
    return ob

def generate(dev=False):
    global group
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng.seed(7011)
    if '--reuse' not in ARGS or not (ATLAS.exists() and LACE.exists()): bake()
    build_materials()
    root=empty(ROOT)
    for name,loc in SOCKETS.items(): empty(name,loc,root)
    parts={}
    funcs=[finished,nets] if dev else [finished,nets,scaffold,rubble]
    for k,proc in zip(PARTS,funcs):
        group=Batch(k)
        proc()
        parts[k]=group.finish(root)
    return parts

def preview(parts,dev=False):
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=5 if dev else 14
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=4
    sc.cycles.transparent_max_bounces=6
    sc.cycles.diffuse_bounces=2
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.035
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.resolution_percentage=100
    sc.render.film_transparent=False
    sc.render.dither_intensity=.7
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=.026
    # Neutral skylight, a hard high sun from the front left, dusty ambient bounce
    world=bpy.data.worlds.new('Sky')
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.88,.918,1,1)
    bg.inputs[1].default_value=.64
    sc.world=world
    bpy.ops.object.light_add(type='SUN',location=(-4,-3,8))
    sun=bpy.context.object
    sun.rotation_euler=V((.61,.37,-1.26)).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=4.45
    sun.data.color=(1.,.918,.786)
    sun.data.angle=math.radians(2.35)
    # The desert surround is render scenery only, created after GLB export.
    bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,-.001))
    soil=bpy.data.materials.new('Surround')
    soil.use_nodes=True
    bpy.context.object.data.materials.append(soil)
    graph=soil.node_tree
    mk=graph.nodes.new
    link=graph.links.new
    geo=mk('ShaderNodeNewGeometry')
    def sand(scale,detail,c1,c2):
        a=mk('ShaderNodeTexNoise')
        a.inputs['Scale'].default_value=scale
        a.inputs['Detail'].default_value=detail
        a.inputs['Roughness'].default_value=.71
        link(geo.outputs['Position'],a.inputs['Vector'])
        ramp=mk('ShaderNodeValToRGB')
        for e,t,c in zip(ramp.color_ramp.elements,(.235,.771),(c1,c2)):
            e.position=t
            e.color=(*c,1)
        link(a.outputs[0],ramp.inputs[0])
        return ramp.outputs[0]
    broad=sand(1.85,7,(.275,.175,.089),(.576,.421,.26))
    grains=sand(109,3,(.39,.353,.301),(1.21,1.208,1.195))
    mix=mk('ShaderNodeMixRGB')
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=.81
    link(broad,mix.inputs[1])
    link(grains,mix.inputs[2])
    p=graph.nodes.get('Principled BSDF')
    link(mix.outputs[0],p.inputs[0])
    p.inputs['Roughness'].default_value=1
    bump=mk('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.28
    bump.inputs['Distance'].default_value=.002
    link(grains,bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    bpy.ops.object.camera_add()
    cam=sc.camera=bpy.context.object
    cam.data.type='ORTHO'
    pitch=math.radians(50)
    yaw=math.radians(24)
    direction=V((sin(yaw)*cos(pitch),-cos(yaw)*cos(pitch),sin(pitch)))
    centre=V((0,0,.202))
    cam.location=centre+direction*12
    cam.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
    def shoot(file,scale,w,h):
        sc.render.resolution_x=w
        sc.render.resolution_y=h
        cam.data.ortho_scale=scale
        sc.render.filepath=str(DIR/file)
        bpy.ops.render.render(write_still=True)
    for name,ob in parts.items(): ob.hide_render=name in ('Scaffold','Rubble')
    if '--states' not in ARGS:
        shoot('study.png' if dev else 'preview.png',5.88,1080 if dev else 1800,936 if dev else 1560)
    if 'Scaffold' in parts:
        right=V((cos(yaw),sin(yaw),0))
        for name,ob in parts.items():
            ob.hide_render=name in ('Base','Net')
            if not ob.hide_render: ob.location=right*(2.88 if name=='Rubble' else -2.88)
        shoot('preview-states.png',11.52,2400,1036)
        for name,ob in parts.items():
            ob.location=(0,0,0)
            ob.hide_render=name in ('Scaffold','Rubble')

def stack(x,y,angle,length=.867,width=.28,count=6):
    for u in (-.3,.3):
        A,B,C=P(x,y,.014,angle,length*u,0,0)
        box(A,B,C,.052,width+.043,.046,'wood',angle)
    for i in range(count):
        a=angle+rnd(-.017,.017)
        X=x+rnd(-.014,.014)
        Y=y+rnd(-.007,.007)
        z=.06+i*.019
        box(X,Y,z,length,width,.015,'iron' if i%2 else 'metal',a)
        sheet(X,Y,z+.0157,length,width,a,'steel',(0,.333,length/1.102,.583))
    for u in (-.325,.325):
        X,Y,Z=P(x,y,.055,angle,u*length,0,0)
        box(X,Y,Z,.024,width+.029,count*.019+.013,'strap',angle)

def scaffold():
    earth()
    for id,(x,y) in enumerate(PADS):
        laid=[7,3,11,8][id]
        psp(x,y,laid,12-laid,flip=id%2)
        # Start the corners first. Loose bags go into small on-site heaps.
        wallrun(x,y+.638,0,1.383,6,[1,1,2,1][id])
        for s in (-1,1):
            n=[(3,1),(0,2),(5,4),(3,2)][id][s>0]
            if n: wallrun(x+.63*s,y+.57-n*.118,pi/2,n*.236,n,1)
            if id in (2,3) or s<0:
                xx=x+.632*s
                h=.69 if id>1 else .434
                rod((xx,y+.64,.017),(xx,y+.64,h),.012,'pole',6)
                rod((xx,y+.64,h-.05),(xx,y+.64,h+.013),.018,'strap',6)
                if id==2 or (id==3 and s==1):
                    rod((xx,y,.014),(xx,y,.69),.012,'pole',6)
                    rod((xx,y,.68),(xx,y+.64,.68),.009,'pole',6)
                    path([(xx,y,.668),(xx,y-.514,.017)],.004,'wire',3)
        if id==2:
            rod((x-.64,y+.64,.674),(x+.64,y+.64,.674),.009,'pole',5)
    stack(-1.235,-1.137,.053,count=5)
    stack(.214,-.736,-.067,count=8)
    stack(.191,-1.17,.01,count=4)
    stack(.266,.378,.043,count=4)
    stack(1.495,-1.435,pi*.492,.72,.33,6)
    for x,y in [(-1.64,-1.683),(-.327,-1.519),(1.558,-.488),(1.517,.443),(-1.575,1.707)]:
        for j in range(2):
            for i in range(3-j):
                sack(x+(i-1+j*.5)*.149+rnd(-.024,.024),y+rnd(-.02,.02),.014+j*.078,pi*.5+rnd(-.23,.23),.261,.156,.1)
    # Folded canvas on sleepers, tied rolls alongside the bundled tent poles
    for i in range(4):
        yy=1.177+i*.169
        rod((1.144,yy,.106),(1.801,yy,.106),.093,'khaki' if i%2 else 'olive',8,cap=2)
    for x in (1.273,1.676):
        box(x,1.435,.021,.032,.691,.181,'strap')
    for j in range(5):
        rod((1.127+j*.035,.046,.037),(1.127+j*.035,.871,.037),.018,'pole',6,cap=2)
    # Bundled rails on the clear verge, in front of the pallet.
    for i in range(4):
        y=-1.379-i*.039
        rod((-1.773,y,.033),(-.693,y+.014,.033),.017,'metal',5,cap=2)
    for x in (-1.596,-.866):
        box(x,-1.431,.014,.023,.16,.041,'strap')
    for x,y,a in [(1.68,.135,.025),(.706,1.69,.15),(-.036,1.66,.037),(1.276,-.893,-.12),
                  (-.86,-1.755,.046),(1.653,-.859,.027),(1.672,.84,-.044),(-.837,1.692,.06)]:
        crate(x,y,.014,a)
    crate(1.682,.133,.158,-.078)
    lamp(1.897,-.769)

def wrecked_mat(x,y):
    # Torn sheets. Tear lines jump between plank joints. Bent strips
    # continue the UVs of the original mat across each crease.
    j=0
    while j<12:
        count=min(12-j,rng.choice([1,1,2,2,3]))
        mid=(j+count/2-6)*.092
        j+=count
        if rng.random()<.126: continue
        turn=rnd(-.153,.153)
        shift=rnd(-.086,.086)
        if rng.random()<.49:
            span=rnd(.19,.68)
            strips=[(0,span),(span+rnd(.024,.14),1)]
        else: strips=[(0,1)]
        for l,r in strips:
            first=None
            h=rnd(.043,.143)
            peak=rng.choice([0,1,2,3])
            off=rnd(-.04,.04)
            for i,f in enumerate((0,.314,.728,1)):
                current=[]
                for sign in (-1,1):
                    u=clamp(l+(r-l)*f+rnd(-.034,.034))
                    X=(u-.5)*1.101
                    Y=mid+sign*count*.045+off
                    z=rnd(.024,.048)+(h*rnd(.55,1.1) if i==peak else 0)
                    current.append((P(x+shift,y,0,turn,X,Y,z),(u,(j-count if sign<0 else j)/12)))
                if first:
                    q=[*first[:1],*current,first[1]]
                    face([p for p,uv in q],'steel',[uv for p,uv in q])
                first=current
    # Jagged black fragments of the subgrade among the torn planks
    for i in range(7):
        xx,yy=x+rnd(-.503,.503),y+rnd(-.53,.53)
        box(xx,yy,.017,rnd(.052,.223),rnd(.044,.089),rnd(.024,.073),rng.choice(('soot','burn','char')),rnd(-pi,pi),taper=rnd(.31,.76))

def torn_canvas(x,y,w,d,height,k,cols,rows):
    pts=[]
    for j in range(rows+1):
        row=[]
        for i in range(cols+1):
            u,v=i/cols,j/rows
            z=.019+height*(.76*sin(u*pi)*sin(v*pi)+.52*rng.random())
            row.append((x+w*(u-.5+rnd(-.066,.066)),y+d*(v-.5+rnd(-.082,.082)),z))
        pts.append(row)
    for j in range(rows):
        for i in range(cols):
            if rng.random()<.144: continue
            q=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            tag=k if k=='net' or rng.random()>.24 else 'burn'
            face([pts[b][a] for a,b in q],tag,[(a/cols,b/rows) for a,b in q])
    return pts

def hulk():
    x=1.566
    box(x,.432,.073,.361,.863,.073,'char')
    for y in (.158,.55,.743):
        for sign in (-1,1):
            wheel(x+sign*.193,y,.083,.069,.066,sign,True)
    # Cab shell with the windscreen blown out
    box(x,.139,.116,.406,.278,.086,'soot',b=.022,top='char')
    box(x,.0,.131,.237,.024,.053,'grill')
    for s in (-1,1):
        rod((x+s*.173,.035,.192),(x+s*.148,.056,.276),.012,'burn',4)
        rod((x+s*.175,.224,.192),(x+s*.153,.256,.301),.015,'soot',4)
    face([(x-.185,.039,.269),(x+.203,.025,.273),(x+.201,.273,.304),(x-.185,.29,.311)],'burn')
    box(x,.568,.129,.419,.547,.068,'burn',top='dark')
    for s in (-1,1):
        xx=x+.204*s
        for i in range(6):
            y=.308+i*.087
            face([(xx,y,.165),(xx,y+.088,.165),(xx+rnd(-.068,.068),y+.086,rnd(.211,.332)),
                  (xx+rnd(-.03,.03),y,rnd(.229,.347))],'soot')
    box(x,.826,.154,.407,.021,.151,'char')
    box(x+.037,.623,.225,.289,.32,.03,'burn',-.381,top='vent')
    path([(1.249,.64,.021),(1.197,.629,.198),(1.078,.341,.241),(.941,-.275,.056),(.719,-.663,.025)],.014,'iron',5)
    rod((.961,-.25,.069),(1.203,-.313,.03),.008,'soot',4)

def rubble():
    earth(True)
    for x,y in PADS:
        wrecked_mat(x,y)
        # The short surviving pieces of the blast wall stay two bags high
        for i in range(5):
            sack(x+(i-2)*.258+rnd(-.056,.034),y+.633+rnd(-.1,.073),.014,rnd(-.412,.392),.255,.16,rnd(.067,.102),
                 'bag2' if i%3 else 'cloth')
        for sign in (-1,1):
            for i in range(4):
                X=x+sign*rnd(.51,.645)
                Y=y-.472+i*.305+rnd(-.081,.081)
                sack(X,Y,.014,pi/2+rnd(-.48,.48),.224,.156,rnd(.052,.116),rng.choice(('bag0','bag4','cloth','soot')))
            sack(x+sign*.196,y+.65,.086,rnd(-.65,.65),.262,.164,.09,'bag2')
            X=x+sign*.629
            rod((X,y+.624,.021),(X-sign*.108,y+.663,rnd(.16,.314)),.013,'burn',5)
            path([(X,y+.398,.047),(X-sign*.211,y+.077,.15),(X-sign*.531,y-.315,.072)],.011,'metal',4)
        torn_canvas(x-.103,y+.333,.73,.361,.128,'net',5,3)
        for j in range(3):
            sack(x+rnd(-.48,.48),y-.702+rnd(-.162,.152),.015,rnd(-pi,pi),.217,.139,.072,'cloth',True)
    hulk()
    torn_canvas(1.47,1.457,.839,.868,.17,'cloth',9,7)
    for i in range(4):
        y=1.103+.217*i
        path([(1.05,y,.029),(1.196,y-.094,.115),(1.501,y+.074,.165),(1.647,y-.027,.098),(1.858,y+.056,.017)],.014,'soot',4)
    for y in (-.292,-.57):
        torn_canvas(1.464,y,.757,.242,.056,'char',6,3)
        path([(1.543,y,.074),(1.346,y+.067,.088),(1.217,y,.034),(1.058,y-.12,.032)],.011,'wire',4)
    for x,y in [(1.039,-1.489),(1.86,-1.443)]:
        box(x,y,.014,.041,.732,.028,'burn',rnd(-.21,.163))
    for i in range(7):
        box(rnd(1.119,1.78),rnd(-1.351,-.906),.014,rnd(.099,.218),.068,rnd(.036,.074),'burn',rnd(-1,1),taper=.57)

def glb_data():
    raw=GLB.read_bytes()
    magic,v,size,l,tag=struct.unpack_from('<4sIII4s',raw)
    assert (magic,v,size,tag)==(b'glTF',2,len(raw),b'JSON')
    return json.loads(raw[20:20+l]),raw[20+l:]

def export():
    bpy.ops.export_scene.gltf(
        filepath=str(GLB),export_format='GLB',export_yup=True,
        export_apply=True,export_keep_originals=False,export_materials='EXPORT',
        export_image_format='AUTO',export_jpeg_quality=88,export_image_quality=88,
        export_texcoords=True,export_normals=True,export_cameras=False,
        export_lights=False,export_animations=False,export_skins=False,
        export_morph=False,export_extras=False,check_existing=False)
    doc,buf=glb_data()
    # Blender 5.x uses dithered transparency for renders. Explicitly set
    # the corresponding glTF cutout so the game writes depth through the net.
    mat=next(m for m in doc['materials'] if m['name']=='Net')
    mat.update(alphaMode='MASK',alphaCutoff=.48,doubleSided=True)
    # Consolidate identical glTF texture handles generated for separate materials.
    textures=[]
    for material in doc['materials']:
        ref=material['pbrMetallicRoughness']['baseColorTexture']
        tex=doc['textures'][ref['index']]
        if tex not in textures: textures.append(tex)
        ref['index']=textures.index(tex)
    doc['textures']=textures
    data=json.dumps(doc,separators=(',',':')).encode()
    data+=b' '*(-len(data)%4)
    GLB.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(data)+len(buf),len(data),b'JSON')+data+buf)

def bounds(obs):
    points=[o.matrix_world@v.co for o in obs for v in o.data.vertices]
    a=tuple(round(min(p[i] for p in points),6) for i in range(3))
    b=tuple(round(max(p[i] for p in points),6) for i in range(3))
    return a,b,tuple(round(y-x,6) for x,y in zip(a,b))

def verify():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB),merge_vertices=False,import_pack_images=True)
    bpy.context.view_layer.update()
    objects={ob.name:ob for ob in bpy.context.scene.objects}
    info('Re-imported in Blender',bpy.app.version_string)
    for name,o in objects.items():
        info('  ',name,o.type,'parent',o.parent.name if o.parent else None,'at',tuple(round(v,5) for v in o.location))
    assert set(objects)=={ROOT,*PARTS,*SOCKETS}
    root=objects[ROOT]
    assert root.type=='EMPTY' and root.parent is None and root.location.length<1e-6
    for name,o in objects.items():
        assert o==root or o.parent==root
        assert o.matrix_basis.to_quaternion().angle<1e-5
        assert (o.scale-V((1,1,1))).length<1e-6
        if name in SOCKETS:
            assert o.type=='EMPTY' and (o.location-V(SOCKETS[name])).length<1e-5
        else: assert o.location.length<1e-6
    objs=[objects[k] for k in PARTS]
    counts={}
    limits={}
    for ob in objs:
        assert ob.type=='MESH'
        ob.data.calc_loop_triangles()
        counts[ob.name]=len(ob.data.loop_triangles)
        limits[ob.name]=bounds([ob])
        info(ob.name,counts[ob.name],'triangles, bounds',limits[ob.name])
        assert len(ob.data.uv_layers)==1
    total=sum(counts.values())
    allbounds=bounds(objs)
    donebounds=bounds(objs[:2])
    info('Total triangles',total)
    info('All meshes min, max, size',allbounds)
    info('Finished min, max, size',donebounds)
    info('GLB bytes',GLB.stat().st_size)
    materials=sorted(m.name for m in bpy.data.materials if m.users)
    info('Materials',materials)
    doc,buf=glb_data()
    assert sorted(m['name'] for m in doc['materials'])==sorted(MATS)==materials
    assert len(doc['nodes'])==10 and len(doc['meshes'])==4
    assert all(k not in doc for k in ('cameras','animations','skins'))
    assert buf[4:8]==b'BIN\x00'
    for img in doc['images']:
        info('Embedded image',img,'uri present?', 'uri' in img)
        assert 'uri' not in img and isinstance(img.get('bufferView'),int)
        bv=doc['bufferViews'][img['bufferView']]
        assert bv['buffer']==0 and bv['byteLength']>0
        i=bv.get('byteOffset',0)+8
        assert buf[i:i+2]==(b'\xff\xd8' if img['mimeType']=='image/jpeg' else b'\x89P')
    assert sorted(i['mimeType'] for i in doc['images'])==['image/jpeg','image/png']
    sizes=[tuple(i.size) for i in bpy.data.images if i.source=='FILE' and i.users]
    info('Imported image dimensions',sizes)
    assert sorted(sizes)==[(512,512),(2048,2048)]
    for mat in doc['materials']:
        index=mat['pbrMetallicRoughness']['baseColorTexture']['index']
        image=doc['images'][doc['textures'][index]['source']]
        if mat['name']=='Net':
            assert mat['alphaMode']=='MASK' and image['mimeType']=='image/png'
        else: assert image['mimeType']=='image/jpeg'
    for node in doc['nodes']:
        if 'mesh' in node:
            n=0
            for p in doc['meshes'][node['mesh']]['primitives']:
                assert p.get('mode',4)==4 and 'TEXCOORD_0' in p['attributes']
                n+=doc['accessors'][p['indices']]['count']//3
            assert n==counts[node['name']]
        if node['name'] in SOCKETS:
            x,y,z=SOCKETS[node['name']]
            assert (V(node['translation'])-V((x,z,-y))).length<1e-5
    # Top-down projected fabric coverage, excluding cutouts and support trim.
    area=0.
    for ob in objs[:2]:
        for tri in ob.data.loop_triangles:
            if ob.data.materials[tri.material_index].name=='TeamColor':
                area+=abs(tri.normal.z)*tri.area
    info('TeamColor in plan',round(area,4),'square tiles,',round(area/16*100,2),'%')
    assert 12000<=total<=20000 and GLB.stat().st_size<5000000
    assert limits['Rubble'][1][2]<.4
    for low,high,dims in (allbounds,donebounds,limits['Scaffold'],limits['Rubble']):
        assert all(abs(x+2)<.00001 for x in low[:2]) and all(abs(x-2)<.00001 for x in high[:2])
        assert low[2]>=-.00001 and high[2]<=2.2
    write_notes(counts,limits,donebounds,allbounds,area)
    info('Fresh GLB verification passed')

def write_notes(counts,limits,done,allstates,area):
    lines=['# Iraq Jet Apron','',
           'Original mobile field camp for the 2041 setting. Built and re-imported with Blender '+bpy.app.version_string+'.','',
           f'**{sum(counts.values()):,} triangles** across all states. The finished building uses {counts["Base"]+counts["Net"]:,}. The GLB is {GLB.stat().st_size:,} bytes ({GLB.stat().st_size/1000000:.3f} MB).','',
           '## Geometry and visibility','',
           'The root empty `IraqJetApron` sits at the centre of the ground plane. All nine other nodes are direct children. Show only the pair `Base` and `Net`, only `Scaffold`, or only `Rubble`. A generic viewer may initially show all overlapping states.','',
           '| Mesh | Triangles | Height of highest point (tiles) |','| --- | ---: | ---: |']
    for k,n in counts.items():
        lines.append(f'| `{k}` | {n:,} | {limits[k][1][2]:.4f} |')
    lines.extend(['','One Blender unit equals one tile. The taxi entries face Blender −Y and glTF +Z. Bounds below use Blender X, Y, Z after a fresh import.','',
                  '| Set | Minimum | Maximum | Dimensions |','| --- | --- | --- | --- |'])
    for name,(a,b,d) in [('All states',allstates),('Finished',done)]:
        lines.append(f'| {name} | {a} | {b} | {" × ".join(str(v) for v in d)} |')
    lines.extend(['','## Attachment points','','All five sockets are unrotated empties at ground level. Aircraft are supplied by the game.','',
                  '| Node | glTF X | glTF Y | glTF Z |','| --- | ---: | ---: | ---: |'])
    for k,(x,y,z) in SOCKETS.items(): lines.append(f'| `{k}` | {x} | 0 | {-y} |')
    lines.extend(['','## Finish and export','',
      'Materials are '+', '.join('`'+m+'`' for m in MATS)+'.',
      f'The neutral `TeamColor` cloth covers about {area/16*100:.1f}% of the footprint in plan, across the hangar roof and the recognition panel on the rear-left net.','',
      'A single UV channel uses a shared 2048 × 2048 JPEG atlas baked by the script at quality 88. Repeated elements reuse islands. Steel perforations, oil, gravel, tyre wear and panel seams are texture detail. The 512 × 512 RGBA PNG supplies only the net with alpha masking. Both images have embedded buffer views and no URI.','',
      'The desert surround, sun and orthographic camera are preview-only. Both previews use a 50° downward view. In the states preview the construction model is on the left and the wreck is on the right.','',
      '## Rebuild and verify','',
      'Run in this folder with `/opt/homebrew/bin/blender -b --factory-startup --python build_jet_apron.py`. The script launches a fresh background Blender for the import checks. To repeat just those checks, append ` -- --verify`.','',
      'The import checks passed for bounds, hierarchy, socket transforms, mesh counts, material names, packed images and file size. No flat-colour fallback was used. In-game placement and team tinting have not been tested in the engine.',''])
    (DIR/'NOTES.md').write_text('\n'.join(lines),encoding='utf8')

def main():
    if '--verify' in ARGS:
        verify()
        return
    parts=generate()
    export()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1','--python',str(Path(__file__).resolve()),'--','--verify'],cwd=str(DIR),check=True)
    if '--norender' not in ARGS: preview(parts)
    if '--reuse' not in ARGS:
        for p in (ATLAS,LACE): p.unlink(missing_ok=True)

if __name__=='__main__':
    main()
