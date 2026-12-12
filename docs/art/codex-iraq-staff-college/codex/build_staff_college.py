"""Iraq Staff College. Run with Blender 5.3.1 -b --factory-startup --python build_staff_college.py
Use -- --check to audit the binary alone in a new Blender process.
Only the preview rig uses extra scene objects. All coordinates below use Blender Z up.
"""
import bpy
from mathutils import Vector, Matrix
from math import pi, sin, cos, floor, tau
from array import array
import random, sys, struct, json
from pathlib import Path

HERE = Path.cwd()
GLB = HERE / 'staff-college.glb'
atlas_file = HERE / '_camp.jpg'
net_file = HERE / '_screen.png'
ARGS = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
def log(*a): print(*a,flush=True)
def empty_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.engine='CYCLES'

# A small CPU texture baker. A shared atlas is assembled from reusable parametric
# UV islands. For example bag islands wrap the pillow from seam to seam, and the
# tent gores run from hem to ridge. All wear, relief shading and dirt are baked.
def sat(x): return min(1.,max(0.,x))
def byte(x): return 0 if x<0 else 255 if x>255 else int(x)
class Noise:
    def __init__(self,w,h,seed):
        self.w=w; self.h=h
        gen=random.Random(seed)
        self.t=[gen.uniform(-1,1) for i in range(w*h)]
    def __call__(self,u,v):
        x=u*self.w; y=v*self.h; i=floor(x); j=floor(y); a=x-i; b=y-j
        a=a*a*(3-2*a); b=b*b*(3-2*b)
        l=i%self.w; r=(i+1)%self.w; t=(j%self.h)*self.w; s=((j+1)%self.h)*self.w
        p=self.t
        return ((1-a)*p[t+l]+a*p[t+r])*(1-b)+((1-a)*p[s+l]+a*p[s+r])*b

class Surface:
    def __init__(self,w,h):
        self.w=w; self.h=h; self.buf=bytearray([255])*(w*h*4)
    def dab(self,x,y,c,a=1.):
        if x<0 or y<0 or x>=self.w or y>=self.h or a<=0:return
        i=(y*self.w+x)*4; b=self.buf
        if a>=1: b[i]=byte(c[0]); b[i+1]=byte(c[1]); b[i+2]=byte(c[2])
        else:
            b[i]=byte(b[i]+(c[0]-b[i])*a)
            b[i+1]=byte(b[i+1]+(c[1]-b[i+1])*a)
            b[i+2]=byte(b[i+2]+(c[2]-b[i+2])*a)
    def rect(self,l,b,r,t,c,a=1.):
        for j in range(int(b),int(t)+1):
            for i in range(int(l),int(r)+1): self.dab(i,j,c,a)
    def ellipse(self,x,y,w,h,c,a=1.,soft=0):
        if w<=0 or h<=0:return
        for j in range(max(0,int(y-h)),min(self.h,int(y+h)+1)):
            d=((j-y)/h)**2
            for i in range(max(0,int(x-w)),min(self.w,int(x+w)+1)):
                q=d+((i-x)/w)**2
                if q<=1:self.dab(i,j,c,a*min(1,(1-q)/soft) if soft else a)
    def line(self,x,y,X,Y,w,c,a=1):
        n=int(max(abs(x-X),abs(y-Y)))+1
        for k in range(n+1):
            i=int(x+(X-x)*k/n); j=int(y+(Y-y)*k/n)
            if w>1:self.ellipse(i,j,w/2,w/2,c,a)
            else:self.dab(i,j,c,a)
    def save(self,path,quality=88):
        sc=bpy.context.scene
        sc.view_settings.view_transform='Standard'
        sc.render.image_settings.file_format='JPEG' if path.suffix=='.jpg' else 'PNG'
        sc.render.image_settings.quality=quality
        sc.render.image_settings.color_mode='RGB' if path.suffix=='.jpg' else 'RGBA'
        im=bpy.data.images.new('Bake',width=self.w,height=self.h,alpha=True,float_buffer=True)
        lut=[(v/255/12.92) if v<=10 else ((v/255+.055)/1.055)**2.4 for v in range(256)]
        pix=array('f',map(lut.__getitem__,self.buf))
        im.pixels.foreach_set(pix)
        im.save_render(str(path),scene=sc)
        bpy.data.images.remove(im)

TILES={}
def tile(name,x,y,w,h,color,kind='trim'):
    TILES[name]=(x,y,w,h,color,kind)
tile('lot',0,0,1024,1024,(162,136,100),'earth')
tile('bay',1024,0,512,512,(158,135,102),'earth')
tile('ash',1536,0,512,512,(97,80,61),'earth')
for j,(n,c) in enumerate([('tan',(184,163,120)),('buff',(198,179,141)),('olive',(112,111,78)),('team',(145,145,144))]):
    tile(n,1024+j*256,512,256,512,c,'roof')
for j,(n,c) in enumerate([('wall',(160,143,107)),('fly',(178,161,126)),('drab',(100,98,70)),('torn',(84,73,53))]):
    tile(n,j*256,1024,256,384,c,'cloth')
tile('van',1024,1024,512,384,(189,168,130),'siding')
tile('burn',1536,1024,512,384,(80,68,55),'siding')
tile('lid',0,1408,512,256,(198,178,142),'lid')
tile('brick',512,1408,512,256,(158,129,93),'brick')
for i,c in enumerate([(188,171,132),(161,145,107),(201,186,148),(123,112,83)]):
    tile('bag'+str(i),1024+256*(i%2),1408+128*(i//2),256,128,c,'bag')
tile('hub',1536,1408,256,256,(56,51,43),'wheel')
tile('chart',1792,1408,256,256,(179,166,125),'map')
for i,n in enumerate(['pane','louver','door','fan']):
    tile(n,(i%2)*256,1664+(i//2)*192,256,192,[(65,75,70),(65,60,50),(174,155,121),(90,83,66)][i],'detail')
for i,(n,c) in enumerate([('sand',(189,170,131)),('light',(209,192,156)),('rim',(134,122,95)),('steel',(96,91,76)),('coal',(51,47,41)),('tread',(61,57,49)),('wood',(137,111,76)),('strap',(103,93,68)),('rope',(91,84,64)),('pale',(196,182,147)),('green',(89,89,66)),('black',(37,35,31)),('dish',(201,188,156)),('rust',(104,76,55)),('sheet',(118,114,91)),('glass',(51,60,59)),('case',(109,105,78)),('char',(60,52,45))]):
    tile(n,512+(i%6)*256,1664+(i//6)*128,256,128,c)

def ground_art(s,name,g):
    w=s.w; h=s.h; line=s.line; spot=s.ellipse
    # tyre paths and parallel chevron tread impressions
    def track(x,y,dx,dy,sep,tw,count):
        for k in range(count):
            for sign in (-1,1):
                a=x+k*dx+sign*sep+sin(k*.16)*2
                b=y+k*dy
                spot(a,b,tw*.81,dy*2,(78,58,40),.085,1)
                for e in [-1,1]:
                    line(a+e*1,b,a+e*tw*.49,b-dy*.33,dy*.37,(68,56,43),g.uniform(.05,.19))
                line(a+tw*.54,b,a+tw*.54+dx,b+dy,2,(222,200,149),.17)
    if name=='lot':
        track(540,0,-.75,7,60,28,117)
        track(806,0,0,7,71,29,62)
        track(158,0,1,7,63,29,88)
        for x,y,rx,ry in [(306,747,283,224),(599,766,137,230),(763,791,122,215),(743,480,291,175),(202,203,229,136),(146,400,102,183)]:
            spot(x,y,rx,ry,(54,42,29),.58,1)
    if name=='bay':
        track(248,-4,.12,9,123,51,56)
        track(244,-4,-.21,9,113,47,33)
    if name=='ash':
        for j in range(60):
            spot(g.randrange(60,452),g.randrange(60,452),g.randrange(40,139),g.randrange(32,120),(40,34,30),.38,1)
    # Spilled oil, gravel and scrape marks
    points=[(.29,.69),(.71,.32),(.78,.27)] if name=='bay' else [(.18,.39),(.22,.22),(.49,.36),(.76,.76)]
    for x,y in points:
        for j in range(57):
            r=g.uniform(.7,11); dx=g.gauss(0,16); dy=g.gauss(0,13)
            spot(x*w+dx,y*h+dy,r,r*.8,(48,40,31),g.uniform(.05,.23),.57)
    for k in range(w*h//87):
        x=g.randrange(w); y=g.randrange(h); r=g.uniform(.5,2.4)
        spot(x,y-1,r,r*.67,(60,47,32),.56)
        spot(x,y,r*.89,r*.62,(149,129,96) if name=='ash' else (211,185,141),.32 if name=='ash' else .47)
    for k in range(w//5):
        x=g.randrange(w); y=g.randrange(h)
        line(x,y,x+g.uniform(-7,7),y+g.uniform(8,50),1,(79,61,40),.13)

def details(s,n,kind,g):
    w=s.w; h=s.h; line=s.line; E=s.ellipse; R=s.rect
    dk=(57,48,36); hi=(220,205,167)
    def bolt(x,y):
        E(x,y-1,3,3,dk,.79); E(x,y,2,2,hi,.8)
    if kind=='earth': ground_art(s,n,g)
    if kind=='roof' or kind=='cloth':
        # Pinched pleats radiating from each tied corner
        for x,k in [(5,1),(w-5,-1)]:
            for y,d in [(5,1),(h-5,-1)]:
                for j in range(8):
                    dx=g.uniform(8,100)*k; dy=g.uniform(10,149)*d
                    for i in range(70):
                        t=i/70; xx=x+dx*t+sin(t*5+j)*2; yy=y+dy*t
                        E(xx,yy,3,4,(49,47,41),.046*(1-t),.98)
                        E(xx+5,yy,3,4,(227,223,213),.04*(1-t),.91)
        for x in [6,12,w-13,w-7]:
            R(x,1,x+1,h-2,(48,46,42),.36)
            R(x+2,1,x+3,h-2,(226,221,210),.29)
            for j in range(0,h,9): R(x,j,x,j+3,(213,211,205),.42)
        for y in (7,h-9):
            R(0,y,w,y+2,dk,.51); R(0,y+3,w,y+4,hi,.4)
        if n!='team':
            for x in (9,w-11):
                for y in (11,h-12): E(x,y,5,5,hi); E(x,y,4,4,dk);E(x,y,2,2,(24,21,16))
    if kind in ['siding','lid']:
        for x in range(15,w,121):
            R(x,0,x+2,h,dk,.6); R(x+3,0,x+5,h,hi,.48)
            for y in range(12,h,46): bolt(x+7,y)
        for y in [9,18,h-16]:
            R(0,y,w,y+3,dk,.47);R(0,y+4,w,y+6,hi,.6)
        if kind=='lid':
            for x in range(42,w-10,40):
                R(x-2,33,x+1,h-29,dk,.32); R(x+2,33,x+6,h-29,hi,.65)
    if n=='brick':
        for x in (165,342):
            a=x
            for y in range(h):
                a+=g.uniform(-.32,.32)
                R(a-7,y,a+9,y,dk,.23); R(a-3,y,a+3,y,dk,.65);R(a+4,y,a+7,y,hi,.47)
    if kind=='bag':
        for y in (6,h-7):
            R(0,y,w,y+1,dk,.51)
        for x,k in [(10,1),(w-11,-1)]:
            for j in range(17):
                y=g.randrange(h); length=g.randrange(15,69)
                for i in range(length):
                    t=i/length; pos=y+(59-y)*t*.4+3*sin(i*.17+j)
                    E(x+i*k,pos,2,3,dk,.16*(1-t),1)
                    E(x+i*k,pos+4,2,3,hi,.19*(1-t),1)
    if n=='hub':
        for r,c in [(123,(33,31,28)),(114,(74,68,57)),(110,(47,44,38)),(85,(71,66,55)),(80,(30,27,24)),(73,(174,154,120)),(66,(94,83,66)),(57,(143,125,95)),(35,(64,55,43)),(29,(180,157,120)),(23,(131,113,82))]:
            E(128,128,r,r,c,.94)
        for i in range(10):
            a=i*tau/10; E(128+52*cos(a),128+52*sin(a),7,8,dk);bolt(128+40*cos(a+.31),128+40*sin(a+.31))
    if n=='chart':
        for j in range(40):
            x,y=g.randrange(w),g.randrange(h)
            E(x,y,g.randrange(10,65),g.randrange(8,47),g.choice([(122,133,91),(224,206,163)]),.46,.68)
        for j in range(8):
            a=g.randrange(w); b=g.randrange(h)
            for i in range(9):
                x=a+g.randrange(-35,42); y=b+g.randrange(7,34)
                line(a,b,x,y,2,(130,97,65),.75); a=x;b=y
        for j in range(0,256,21):
            R(j,0,j,h,dk,.3);R(0,j,w,j,dk,.3)
        for y in range(h):
            x=152+28*sin(.053*y)+15*sin(.095*y)
            R(x,y,x+6,y,(89,114,110),.84)
        for x in [63,127,191]:
            R(x,0,x+1,h,dk,.37);R(x+2,0,x+4,h,hi,.6)
    if kind=='detail':
        for margin,col in [(2,dk),(6,(172,157,122)),(12,(42,39,34))]:
            for x in [margin,w-4-margin]: R(x,0,x+3,h,col)
            for y in [margin,h-4-margin]: R(0,y,w,y+3,col)
        if n=='pane':
            for x in range(16,w-16):
                R(x,17,x,170,(25,32,31),.25)
                y=139-abs(x-74)*.25
                R(x,116,x,y,(120,126,107),.21)
            for y in range(24,171,6):R(16,y,239,y+1,(23,25,23),.57)
            R(122,11,132,182,dk);R(126,14,131,179,(171,156,122))
        if n=='louver':
            for y in range(20,170,12):
                R(17,y,238,y+7,(32,30,26),.92)
                R(17,y+8,238,y+10,(152,139,107),.84)
            for x in (51,128,205):R(x,13,x+3,180,dk)
        if n=='door':
            R(37,96,215,163,dk);R(42,101,210,159,(55,63,61));R(42,148,210,159,(83,87,76))
            R(188,70,218,76,dk); R(184,75,215,77,hi)
            for y in [31,55,78]:R(38,y,157,y+2,(110,94,69),.48)
        if n=='fan':
            E(128,96,86,81,(41,38,33))
            for y in range(18,176,6):
                for x in range(24,234,6):E(x,y,1.5,1.5,(166,151,122),.4)
            for i in range(8):
                a=i*pi/4;line(128,96,128+82*cos(a),96+79*sin(a),3,(118,107,82))
            E(128,96,22,22,dk);E(128,96,14,14,(137,125,101))
        for x in [9,w-9]:
            for y in [8,h-9]:bolt(x,y)
    if n=='tread':
        for x in range(-8,w,21):
            for j in (-1,1):line(x,64,x+17,64+j*65,5,(26,24,22),.74)
    if n in ('burn','torn','char'):
        for i in range(55):E(g.randrange(w),g.randrange(h),g.uniform(5,80),g.uniform(6,91),(22,21,20),g.uniform(.1,.8),1)

def bake_atlas():
    result=Surface(2048,2048)
    for idx,(name,(left,bottom,W,H,c,kind)) in enumerate(TILES.items()):
        if idx%6==0:log('Baking',name)
        w=W-10;h=H-10;s=Surface(w,h)
        g=random.Random(idx+5422)
        a,b,f,vn,fine=[Noise(max(2,w//k),max(2,h//k),idx*20+k) for k in (85,27,9,4,2)]
        streak=Noise(w//6,4,500+idx)
        cloth=kind in ('roof','cloth','bag')
        isground=kind=='earth'
        wear=1.63 if kind in ('earth','brick') else 1.
        for j in range(h):
            v=j/(h-1)
            for i in range(w):
                u=i/(w-1)
                A=a(u,v); B=b(u,v); F=f(u,v); N=vn(u,v); G=fine(u,v)
                value=wear*(11*A+9*B+7*F+7*N+7*G+g.uniform(-6,6))
                edge=min(i,j,w-i-1,h-j-1)
                fray=sat(1-edge/(7+4*F+3*G))
                value-=fray*(31+17*N)
                if kind not in ('earth','wheel','detail','map'):
                    value-=17*sat(1-edge/(min(w,h)*.15))
                    value-=max(0,streak(u,v))**2*(20 if cloth else 16)
                    if kind in ('roof','cloth','siding'):
                        value+=10*v-22*(1-v)**4
                        value+=6*sin(48*u+1.9*A+v*2)+4*sin(115*u+B*3)
                    if kind=='bag':value+=9*sin(u*pi)-12*abs(2*v-1)**3+4*sin(j*2)
                    if kind=='trim':value=value*.8+7*sin(v*pi)
                if isground:value-=19*sat(1-edge/(w*.11))
                if kind=='brick':value+=6*sin(v*pi)+6*sin(41*v+4*A)
                dust=0
                if kind in ('cloth','siding','roof','trim'):
                    dust=.46*sat(1-4*v+.4*B+.35*F+.35*G)
                if kind=='wheel':value*=.54
                if name=='team':dust*=.19
                s.dab(i,j,tuple(C+(D-C)*dust+value for C,D in zip(c,(156,134,101))))
        details(s,name,kind,g)
        for y in range(H):
            k=min(max(0,y-5),h-1)*w*4
            row=s.buf[k:k+4*w]
            start=((bottom+y)*2048+left)*4
            result.buf[start:start+W*4]=row[:4]*5+row+row[-4:]*5
    result.save(atlas_file)

def bake_net():
    # Periodic, distorted diamond weave. Irregular tabs of dyed scrim span
    # the cords. The cutouts and the fine web between them cast real shadows.
    img=Surface(512,512)
    warp=Noise(5,5,12);warp2=Noise(9,8,23); blot=Noise(5,7,8); rag=Noise(26,26,88); nick=Noise(92,75,55)
    g=random.Random(934)
    for j in range(512):
        v=j/512
        for i in range(512):
            u=i/512
            x=18*u+3*v+.36*warp(u,v)+.12*warp2(v,u)
            y=18*v-3*u+.4*warp(v,u)+.12*warp2(u,v)
            dx=abs(x-round(x));dy=abs(y-round(y))
            shade=blot(u,v)+.32*warp2(u,v); r=rag(u,v); z=nick(u,v)
            t=min(dx,dy)
            cord=t<.037
            hole=(dx**3+dy**3)**.33333 < .403+.153*r+.079*z+.048*shade
            cut=hole and not cord
            c=(99,94,64) if shade<-.35 else ((135,122,86) if shade<.06 else ((170,150,106) if shade<.44 else (191,174,132)))
            lum=-5+14*r+14*z+g.uniform(-13,13)+(-11 if cord else 6)
            img.dab(i,j,[q+lum for q in c])
            if cut:img.buf[(j*512+i)*4+3]=0
    img.save(net_file)

# Geometry writers. Index shared points, keep discontinuities only in the
# UV and normal streams. The radial and strip helpers accept arbitrary axes.
V=Vector
X=V((1,0,0));Y=V((0,1,0));Z=V((0,0,1))
quad=[(0,0),(1,0),(1,1),(0,1)]
def region(n,uv):
    if n=='net':return uv
    x,y,w,h,_,_=TILES[n]
    return [((x+5.5+u*(w-11))/2048,(y+5.5+v*(h-11))/2048) for u,v in uv]
def node_for(n):
    if n=='net':return 'Net'
    if n=='team':return 'TeamColor'
    if n in ('lot','ash','bay','brick'):return 'Ground'
    if n in ('tan','buff','olive','wall','fly','torn','drab','rope','strap') or n.startswith('bag'):return 'Canvas'
    if n in ('black','steel','coal','hub','tread','char','glass','louver'):return 'Dark'
    return 'Paint'
class Batch:
    def __init__(self,name,origin=(0,0,0)):
        self.name=name;self.origin=V(origin);self.v=[];self.ind={};self.faces=[];self.count=0
    def point(self,p):
        k=tuple(round(t,6) for t in p)
        if k not in self.ind:
            self.ind[k]=len(self.v)
            self.v.append(tuple(V(p)-self.origin))
        return self.ind[k]
    def add(self,pts,n,uv,smooth):
        p=[self.point(x) for x in pts]
        if len(set(p))!=len(p): raise ValueError((n,pts))
        self.faces.append((p,node_for(n),region(n,uv),smooth))
        self.count+=len(p)-2
    def finish(self,root,mats):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],[f[0] for f in self.faces])
        uv=mesh.uv_layers.new(name='UVMap')
        names=sorted(set(row[1] for row in self.faces))
        for n in names:mesh.materials.append(mats[n])
        for poly,(inds,mat,st,smooth) in zip(mesh.polygons,self.faces):
            poly.material_index=names.index(mat);poly.use_smooth=smooth
            for idx,q in zip(poly.loop_indices,st):uv.data[idx].uv=q
        assert not mesh.validate(verbose=True),self.name
        mesh.update()
        ob=bpy.data.objects.new(self.name,mesh);bpy.context.collection.objects.link(ob)
        ob.location=self.origin;ob.parent=root
        return ob
def face(p,n,uv=None,sm=False):
    if uv is None:uv=quad if len(p)==4 else [(0,0),(1,0),(.5,1)]
    current.add(p,n,uv,sm)
def box(c,dim,n='sand',a=0,top=None,side=None,bottom=False,rot=None):
    e,f,h=[v*.5 for v in dim]; c=V(c)
    d=rot if rot is not None else Matrix.Rotation(a,3,'Z')
    u=d@X*e; v=d@Y*f; z=d@Z*h
    b=[c-u-v-z,c+u-v-z,c+u+v-z,c-u+v-z];t=[q+2*z for q in b]
    face(t,top or n)
    if bottom: face(b[::-1],n)
    for i in range(4):
        j=(i+1)%4
        face([b[i],b[j],t[j],t[i]],(side or {}).get(i,n))
def strip(r,s,n,sm=False,closed=False,v0=0.,v1=1.,repeat=1):
    m=len(r) if closed else len(r)-1
    for i in range(m):
        j=(i+1)%len(r)
        u=repeat*i/m; w=repeat*(i+1)/m
        face([r[i],r[j],s[j],s[i]],n,[(u,v0),(w,v0),(w,v1),(u,v1)],sm)
def basis(axis):
    d=V(axis).normalized();u=d.cross(Y if abs(d.y)<.85 else Z).normalized()
    return u,d.cross(u)
def ring(o,u,v,r,k,ang=0):
    return [V(o)+r*(u*cos(tau*i/k+ang)+v*sin(tau*i/k+ang)) for i in range(k)]
def cap(p,n,rev=False):
    m=len(p)
    uv=[(.5+.5*cos(i*tau/m),.5+.5*sin(i*tau/m)) for i in range(m)]
    if rev:face(p[::-1],n,uv[::-1])
    else:face(p,n,uv)
def rod(a,b,r,n='rim',k=5,end=None,capmat=None):
    a=V(a);b=V(b);u,v=basis(b-a)
    R=ring(a,u,v,r,k);S=ring(b,u,v,r if end is None else end,k)
    strip(R,S,n,k>5,True)
    if capmat:cap(S,capmat)
def cord(points,r=.005,n='coal',k=3):
    old=None; old_u=None; points=list(map(V,points))
    for i,p in enumerate(points):
        d=(points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
        if old_u is None:u,v=basis(d)
        else:v=d.cross(old_u).normalized();u=v.cross(d)
        new=ring(p,u,v,r,k)
        if old:strip(old,new,n,True,True)
        old=new;old_u=u
def panel(c,x,y,n):
    c=V(c);u=V(x)*.5;v=V(y)*.5
    face([c-u-v,c+u-v,c+u+v,c-u+v],n)
def frame(a,b,w,n='rim',depth=None):
    a=V(a);b=V(b)
    box((a+b)*.5,(w,depth or w,(a-b).length),n,rot=(b-a).to_track_quat('Z','Y').to_matrix(),bottom=True)
def checkpoint(label):log(current.name,label,current.count)

floor_z=.026
bay=(.873,-.888,0)
def terrain(burnt=False):
    corners=[(-1.415,-1.5),(1.435,-1.5),(1.50,-1.407),(1.50,1.437),(1.409,1.50),(-1.406,1.50),(-1.5,1.43),(-1.5,-1.406)]
    r=[V((x,y,0)) for x,y in corners];s=[V((x*.987,y*.987,floor_z)) for x,y in corners]
    strip(r,s,'wood',False,True)
    face(s,'ash' if burnt else 'lot',[(x/3+.5,y/3+.5) for x,y in corners])
    face(r[::-1],'wood',[(x/3+.5,y/3+.5) for x,y in corners[::-1]])
def unloading(simple=False):
    x,y,_=bay
    panel((x,y,.029),(.788,0,0),(0,.788,0),'bay')
    for k in (-1,1):
        box((x+.392*k,y,.042),(.025,.807,.033),'steel',top='rim')
        if simple:continue
        for i in (-1,0,1):
            box((x+.392*k,y+i*.328,.061),(.041,.064,.01),'rim')
            rod((x+.392*k,y+i*.328,.064),(x+.392*k,y+i*.328,.072),.009,'steel',5,capmat='coal')
    box((x,y+.391,.046),(.768,.025,.041),'steel',top='rim')
    if not simple:
        for k in (-1,1):
            box((x+k*.341,y+.379,.073),(.096,.042,.051),'rim',top='sand')
        panel((x,y-.392,.031),(.76,0,0),(0,.026,0),'steel')
def bag(p,size,ang=0,n=None,simple=False,tilt=0):
    # Pinched, overfilled ends, with a sagging waist. Half-wrap UVs on
    # opposite sides leave the stitched seam on the bag's long edge.
    n=n or random.choice(['bag0','bag0','bag1','bag2'])
    rot=Matrix.Rotation(ang,3,'Z')@Matrix.Rotation(tilt,3,'Y')
    x,y,z=[t*.5 for t in size]; c=V(p);rf=random.uniform
    sections=[(-1,.546,.26),(-.625,.99,.966),(.62,.953,.987),(1,.53,.22)]
    if simple:sections=[(-1,.78,.57),(0,1.1,1.14),(1,.76,.58)]
    rings=[]
    for u,w,h in sections:
        cross=[(-1,0),(-.66,-.93),(.62,-.97),(1,0),(.65,.91),(-.57,.99)] if not simple else [(-1,-.73),(1,-.82),(.92,.82),(-.91,.86)]
        off=rf(-.11,.11)
        rings.append([c+rot@V(((u+rf(-.035,.035))*x,(v*w+rf(-.065,.065))*y,(l*h+off)*z)) for v,l in cross])
    m=len(cross)
    for i,(A,B) in enumerate(zip(rings,rings[1:])):
        u=sections[i][0]*.5+.5; v=sections[i+1][0]*.5+.5
        for j in range(m):
            k=(j+1)%m
            face([A[j],A[k],B[k],B[j]],n,[(u,abs(1-2*j/m)),(u,abs(1-2*(j+1)/m)),(v,abs(1-2*(j+1)/m)),(v,abs(1-2*j/m))],True)
    cap(rings[0],n,True);cap(rings[-1],n)
def perimeter():
    # Each run is local X, with the return wall placed slightly inside it.
    for angle,start,stop,cross,stone in [
        (0,-1.41,-.12,-1.374,(.324,.763)),(pi/2,-1.29,1.29,1.38,(.25,.97)),
        (pi/2,-1.32,1.32,-1.38,(1.58,2.31)),(0,-1.43,1.43,1.38,(.96,1.86))]:
        D=V((cos(angle),sin(angle),0));B=V((-D.y,D.x,0))*cross
        l,r=stone
        for row in range(3):
            z=.069+row*.084
            left=start+l+(.045 if row==1 else 0); right=start+r-(.048 if row==1 else 0)
            box(B+D*((left+right)/2)+Z*z,(right-left,.156,.083),'brick',angle,top='wood')
            for a,b in [(start,left),(right,stop)]:
                count=max(1,round((b-a)/.34))
                step=(b-a)/count
                for i in range(count):
                    jitter=.047*(-1 if row==1 else .4) if count>1 else 0
                    s=a+step*i+(jitter if i else 0)
                    t=a+step*(i+1)+(jitter if i+1<count else 0)
                    bag(B+D*((s+t)*.5)+V((-D.y,D.x,0))*random.uniform(-.009,.009)+Z*(z+random.uniform(-.006,.006)),(t-s+.028,.185,.115),angle+random.uniform(-.035,.035))
    bag((1.372,-1.341,.081),(.234,.167,.109),pi/2)
    bag((1.379,-1.334,.167),(.222,.163,.108),pi/2)

# A tent is described by the centre, ridge direction and length, span, eaves
# and ridge height. This same frame is exposed in the construction state.
tents=[((-.625,.708,0),X,1.18,.818,.66,1.002),((.367,-.118,0),Y,.616,.493,.54,.831),((.977,-.031,0),Y,.602,.494,.559,.843)]
def tent(idx,scaffold=False):
    center,d,L,W,e,h=tents[idx]; c=V(center); f=Z.cross(d); l=L/2; b=W/2
    big=idx==0; cloth=['wall','drab','fly'][idx]
    def p(x,y,z):return c+d*x+f*y+Z*z
    for a in (-1,1):
        x=l*a
        for sign in (-1,1):
            rod(p(x,b*sign,.028),p(x,b*sign,e+.015),.013,'rim',5)
            rod(p(x,b*sign,e),p(x,0,h),.012,'rim',4)
        if scaffold:
            rod(p(x,0,.026),p(x,0,h),.012,'steel',5)
            rod(p(x,-b,e*.93),p(x,b,e*.93),.01,'rim',4)
            continue
        face([p(x,-a*b,e),p(x,a*b,e),p(x,0,h)],'fly' if big else cloth)
        # Split flaps at the front, small mesh opening in the gable.
        if not big and a==-1:
            panel(p(x+.041,0,e*.52),-f*W,.99*e*Z,'black')
            for s in (-1,1):
                face([p(x,s*b,.035),p(x-.024,s*.101,.038),p(x-.016,s*.033,e),p(x,s*b,e)],cloth)
                rod(p(x-.02,s*.09,.048),p(x-.021,s*.029,e),.007,'strap',4)
            panel(p(x-.006,0,e+.071),-f*.145,Z*.057,'louver')
            rod(p(x-.034,-b-.016,e),p(x-.034,b+.016,e),.021,'strap',7)
        else:
            panel(p(x,0,(e+.03)/2),f*W*a,Z*(e-.03),cloth)
            if big:
                panel(p(x+.002*a,0,.425),f*.479*a,Z*.147,'pane')
                face([p(x,-.263,.535),p(x,.263,.535),p(x+.073*a,.273,.466),p(x+.073*a,-.273,.466)],'olive')
    if scaffold:
        for y,z in [(-b,e),(b,e),(0,h)]:rod(p(-l,y,z),p(l,y,z),.012,'sand',4)
        rod(p(0,-b,.03),p(0,-b,e),.011,'rim',5)
        rod(p(0,b,.03),p(0,b,e),.011,'rim',5)
        for s in [-1,1]:rod(p(0,s*b,e),p(0,0,h),.012,'rim',5)
        return
    for sign in (-1,1):
        if big and sign<0:
            for s in [-1,1]:
                face([p(s*l,-b,.028),p(s*(l-.195),-b-.015,.032),p(s*(l-.138),-b,e),p(s*l,-b,e)],'wall')
                rod(p(s*.405,-b-.017,.042),p(s*.45,-b,e),.009,'strap',5)
            rod(p(-.5,-b-.018,e-.015),p(.5,-b-.018,e-.015),.044,'tan',9,capmat='wall')
            for t in (-.41,-.249,.249,.41):
                rod(p(t-.012,-b-.018,e-.015),p(t+.012,-b-.018,e-.015),.047,'strap',7)
        else:
            for i in range(2):
                x1=(-1+i)*l;x2=x1+l
                face([p(x1,b*sign,.03),p(x2,b*sign,.03),p(x2,b*sign,e),p(x1,b*sign,e)],cloth)
            panel(p(0,(b+.002)*sign,.073),-d*L*sign,Z*.086,'green')
            if not big:
                panel(p(0,(b+.006)*sign,.351),-d*.335*sign,Z*.144,'pane')
                face([p(-.181,b*sign,.45),p(.181,b*sign,.45),p(.191,(b+.056)*sign,.412),p(-.191,(b+.056)*sign,.412)],'wall')
        # Tensioned gores with catenary-like droop across both directions.
        N=4 if big else 3
        for i in range(N):
            tex=(['tan','buff','buff','tan'][i] if big else ('olive' if idx==1 else 'tan'))
            if not big and i in (0,1):tex='team'
            last=None
            for j in range(4):
                v=j/3
                row=[]
                for k in range(3):
                    a=(i+k*.5)/N
                    x=(2*a-1)*(l+.034)
                    y=sign*(1-v)*(b+.038)
                    z=e-.024+(h-e+.038)*v-.034*sin(v*pi)-.028*sin(pi*k/2)*(.51+.49*sin(v*pi))
                    row.append(p(x,y,z))
                if sign>0:row=row[::-1]
                if last:strip(last,row,tex,True,False,(j-1)/3,v)
                last=row
        rod(p(-l-.034,sign*(b+.038),e-.026),p(l+.034,sign*(b+.038),e-.026),.009,'strap',4)
    rod(p(-l-.044,0,h+.011),p(l+.044,0,h+.011),.014,'strap',6,capmat='rim')
    if big:
        ties=[(-l,-b,-.664,-.608),(l,-b,.674,-.699),(-l,b,-.687,.592),(l,b,.624,.592)]
    else:
        ties=[(-l,-b,-l-.032,-b-.071),(-l,b,-l-.04,b+.079),(l,-b,l+.074,-b-.055)]
    for a,b1,t,m in ties:
        rod(p(a,b1,e-.015),p(t,m,.061),.0047,'rope',3)
        rod(p(t,m,.024),p(t+.009,m,.097),.008,'steel',4)
def table():
    x,y=-.606,.14
    box((x,y,.295),(.704,.352,.041),'wood',top='rim',bottom=True)
    for a in (-1,1):
        for b in (-1,1):
            rod((x+.32*a,y+.136*b,.028),(x+.275*a,y-.087*b,.286),.014,'steel',4)
    # Unlettered relief map, tracing paper, rolled sheets and field cases.
    box((x,y,.32),(.512,.318,.009),'pale',.056,top='chart')
    for a in [-1,1]:rod((x+a*.245,y-.158,.335),(x+a*.245,y+.161,.335),.016,'pale',7,capmat='rim')
    box((x+.257,y+.079,.331),(.141,.103,.013),'green',-.155)
    for i in range(2):
        box((-.185,.047,.086+i*.117),(.131,.168,.112),'case',top='green',side={0:'louver'})
    box((-.741,.437,.162),(.275,.183,.117),'green',side={0:'louver'})
    box((-.741,.437,.086),(.29,.19,.114),'case')
    rod((-.63,.423,.165),(-.633,.438,.535),.005,'steel',4)
def walkway():
    # A short roof between the command tents with a fly continuing back to the offices.
    for x in (.59,.75):
        for y in (-.258,.245):rod((x,y,.026),(x,y,.553),.011,'rim')
    for i in range(2):
        y=-.28+i*.315
        face([(.53,y,.575),(.821,y,.575),(.821,y+.315,.579),(.53,y+.315,.579)],'olive')
    for y in (-.284,.346):rod((.544,y,.575),(.807,y,.575),.014,'strap',5)
    panel((.672,.013,.037),X*.142,Y*.642,'wood')

van_locations=[(.216,.827,.785),(.688,.845,.754)]
def wheel(c,axis,r=.098,w=.069,low=False):
    a=V(axis);c=V(c);u,v=basis(a)
    k=9 if low else 12
    A=ring(c-a*w*.52,u,v,r,k); B=ring(c+a*w*.42,u,v,r,k)
    strip(A,B,'tread',True,True,repeat=1)
    if not low:
        C=ring(c+a*w*.59,u,v,r*.91,k)
        strip(B,C,'coal',True,True);B=C
    cap(B,'hub')
    if not low:cap(A,'coal',True)
def office(i,parked=False):
    x,y,L=van_locations[i]; w=.396; y0=y-L*.5; T=.779 if i else .808
    if parked:x+=.012; y-=.059; y0-=.059
    box((x,y,.219),(w+.018,L+.02,.062),'steel',bottom=True)
    box((x,y,(.244+T)/2),(w,L,T-.244),'van',top='lid')
    box((x,y,T+.008),(w+.029,L+.026,.029),'rim',top='lid')
    for s in (-1,1):
        wheel((x+s*.183,y+.071,.13),X*s,.104,.068,parked)
        if not parked:
            for m in (-1,1):
                a=x+s*.17;b=y+m*(L*.5-.056)
                rod((a,b,.038),(a,b,.202),.014,'steel',4)
                box((a,b,.035),(.068,.058,.016),'rim')
                box((x+s*.196,y+m*(L*.5-.014),(.245+T)/2),(.022,.028,T-.244),'rim')
        for a in (-.22,.209):
            panel((x+s*.199,y+L*a,.565),s*Y*.255,Z*.152,'pane')
            if not parked:box((x+s*.218,y+L*a,.641),(.059,.294,.024),'rim',top='light')
    panel((x,y0-.003,.461),X*.24,Z*.433,'door')
    box((x,y+.13,T+.047),(.263,.262,.066),'sand',top='fan',side={1:'louver',0:'louver'})
    if parked:
        rod((x,y0,.208),(x,y0-.145,.165),.013,'steel',4)
        return
    for a in range(3):
        box((x,y0-.169+.068*a,.078+.067*a),(.249,.07,.027),'steel',top='sheet')
    for s in (-1,1):
        rod((x+s*.106,y0-.193,.05),(x+s*.106,y0,.227),.014,'steel',4)
        rod((x+s*.142,y0-.009,.526),(x+s*.142,y0-.166,.655),.009,'steel',4)
    face([(x-.166,y0-.186,.646),(x+.166,y0-.186,.646),(x+.166,y0,.723),(x-.166,y0,.723)],'olive' if i else 'tan')
    panel((x,y0-.185,.622),X*.335,Z*.053,'wall')

def generator():
    x=-1.078;y=-.251
    box((x,y,.204),(.321,.528,.065),'steel',bottom=True)
    box((x,y,.357),(.313,.484,.254),'sand',side={0:'louver',1:'van',3:'van'})
    for s in (-1,1):
        wheel((x+s*.167,y+.02,.126),X*s,.099)
        box((x+s*.17,y+.016,.24),(.109,.273,.029),'rim',top='sand')
        panel((x+s*.158,y+.062,.367),Y*s*.27,Z*.166,'louver')
    box((x,y,.496),(.343,.506,.038),'rim',top='lid')
    box((x-.015,y-.056,.538),(.232,.213,.052),'sand',top='fan')
    rod((x-.075,y+.171,.506),(x-.075,y+.171,.669),.026,'steel',7,end=.021,capmat='black')
    rod((x-.075,y+.171,.634),(x-.075,y+.171,.684),.032,'coal',7,capmat='black')
    for a in (-1,1):rod((x+a*.129,y+.229,.194),(x,y+.409,.154),.018,'rim',4)
    rod((x,y+.374,.026),(x,y+.374,.16),.019,'steel',4)
    for j in range(2):
        t=.037*j
        cord([(-.955,-.164,.295),(-.849,-.188,.152),(-.815,-.211+t,.043),(-.704,-.223+t,.041),(-.556,-.183+t,.041),(-.345,-.128+t,.04),(-.129+t,-.185,.041),(-.046+t,-.134,.042),(-.08+t,.033,.042),(-.109+t,.285,.112)],.011,'coal',4)
    cord([(-1.122,-.096,.205),(-1.156,.031,.039),(-1.118,.172,.04),(-.975,.221,.042),(-.858,.405,.13)],.012,'black',4)

dish_x=-.805; dish_y=-.919; turn=(dish_x,dish_y,.378)
def dish_cart(parked=False):
    x=dish_x;y=dish_y
    box((x,y,.228),(.808,.408,.081),'steel',top='lid',bottom=True)
    box((x,y,.28),(.774,.398,.035),'rim',top='sand')
    for s in (-1,1):
        for i in (-1,1):
            wheel((x+i*.132,y+.214*s,.142),Y*s,.115,.077,parked)
            if not parked:
                t=x+i*.35; a=y+s*.162
                rod((t,a,.034),(t,a,.313),.018,'rim',5)
                box((t,a,.037),(.076,.076,.019),'steel')
        box((x,y+s*.221,.276),(.56,.108,.029),'rim',top='sand')
        rod((x+.339,y+s*.16,.219),(x+.598,y,.17),.021,'rim',5)
    box((x+.598,y,.17),(.086,.059,.047),'steel')
    rod((x,y,.284),(x,y,.376),.148,'steel',12,end=.119,capmat='rim')
    if parked:
        box((x,y,.414),(.501,.294,.107),'drab',top='olive')
        for i in [-1,1]:panel((x+i*.158,y,.469),X*.028,Y*.3,'strap')
    else:
        box((x-.294,y,.371),(.153,.365,.138),'sand',top='lid',side={0:'louver',3:'louver'})
        box((x+.293,y,.339),(.12,.314,.085),'green',top='case')
        cord([(x+.19,y-.109,.323),(x+.147,y-.144,.311),(x+.074,y-.148,.311),(x+.051,y-.115,.362)],.009,'black')
def reflector():
    p=V(turn);axis=V((.293,.391,.873)).normalized(); u,v=basis(axis)
    C=p+Z*.269
    rod(p-Z*.004,p+Z*.083,.118,'rim',12,.097,'sand')
    rod(p+Z*.081,p+Z*.16,.057,'steel',9)
    bracket=C-axis*.056
    for s in (-1,1):
        rod(p+Z*.062+u*s*.077,bracket+u*s*.098,.031,'sand',6)
    rod(bracket-.113*u,bracket+.113*u,.045,'rim',8,capmat='steel')
    rod(C-.077*axis,C+.016*axis,.079,'rim',10,capmat='pale')
    # Parabolic reflector with separately formed rim and back braces.
    def dishpt(r):return C+axis*(.84*r*r)
    k=28; prev=ring(dishpt(.039),u,v,.039,k)
    cap(prev,'dish')
    for radius in [.145,.25,.336]:
        nxt=ring(dishpt(radius),u,v,radius,k)
        strip(nxt,prev,'dish',True,True)
        prev=nxt
    for height,r,n in [(0,.349,'light'),(-.017,.35,'rim'),(-.024,.332,'sand')]:
        nxt=ring(dishpt(.336)+axis*height,u,v,r,k)
        strip(nxt,prev,n,True,True)
        prev=nxt
    for j in range(12):
        D=u*cos(tau*j/12)+v*sin(tau*j/12)
        a=C-.043*axis+D*.074; b=dishpt(.336)-axis*.014+D*.334
        face([a,b,b+axis*.013,a+axis*.051],'sand')
    for j in range(3):
        a=j*tau/3+.44;d=u*cos(a)+v*sin(a)
        rod(dishpt(.287)+d*.287,C+axis*.306+d*.025,.007,'steel',5)
    rod(C+axis*.261,C+axis*.308,.049,'coal',8,.028,'rim')
    rod(C+axis*.301,C+axis*.342,.032,'rim',8,.024,'coal')

mast_pos=(1.128,1.101,0)
def truss(start,axis,L,r,bays,reduced=False):
    a=V(start); d=V(axis).normalized();u,v=basis(d)
    fins=[u*cos(tau*i/3)+v*sin(tau*i/3) for i in range(3)]
    for i,b in enumerate(fins):
        rod(a+r*b,a+d*L+r*b,r*.151,'sand',4)
        for j in range(bays):
            A=a+L*d*(j/bays);B=A+L/bays*d
            m=fins[(i+1)%3]
            if not reduced:rod(A+b*r,A+m*r,r*.078,'sand',3)
            if j%2:A,B=B,A
            rod(A+b*r,B+m*r,r*.092,'rim',3)
    for p in (a,a+d*L):
        rod(p-d*.012,p+d*.012,r*1.28,'steel',6,capmat='rim')
def mast():
    P=V(mast_pos);d=V((.912,.410,0)).normalized();q=Z.cross(d)
    box(P+Z*.072,(.265,.293,.085),'steel',top='rim')
    truss(P+Z*.126,Z,1.08,.099,7)
    for z,h,r,t in [(.121,1.28,.041,'rim'),(1.256,1.651,.036,'sand'),(1.65,1.939,.027,'rim'),(1.929,2.197,.021,'sand'),(2.184,2.378,.009,'steel')]:
        rod(P+z*Z,P+h*Z,r,t,8,r*.92,'rim')
        rod(P+(h-.044)*Z,P+(h-.011)*Z,r*1.39,'steel',7,capmat='rim')
    for ht,span in [(1.827,.312),(2.125,.202)]:
        a=P+Z*ht
        rod(a-d*span,a+d*span,.017,'rim',6,capmat='steel')
        for s in (-1,1):
            b=a+d*span*s
            rod(a-.119*Z,b-d*.063*s,.009,'steel',4)
            if ht<2 and s<0:
                box(b,(.074,.059,.282),'sand',.422,top='rim',side={0:'pale'})
                for t in [-1,1]:box(b+Z*(t*.107),(.078,.062,.013),'steel',.422)
            else:
                rod(b-.076*Z,b+.063*Z,.021,'steel',7,capmat='rim')
                rod(b+.056*Z,b+Z*(.209 if s>0 else .17),.01,'pale',6,.006,'rim')
                rod(b-Z*.154,b-Z*.058,.008,'sand',4)
    cord([P+d*.21+2.104*Z,P+d*.148+2.041*Z,P-q*.041+2.008*Z,P-q*.048+1.699*Z,P-q*.057+1.292*Z,P-q*.089+1.066*Z,P-q*.052+.796*Z,P-q*.057+.371*Z,P-q*.097+.123*Z],.008,'coal',4)
    for x,y,h in [(.317,1.306,1.605),(1.308,.003,1.57),(1.332,1.332,1.274)]:
        p=V((x,y,.099))
        rod(P+Z*h,p,.005,'rope',3)
        rod(p-Z*.073,p+.05*Z,.013,'steel',5)
        b=(P+Z*h-p).normalized()
        rod(p+b*.083,p+b*.199,.011,'rim',5)
    box(P-Y*.119+Z*.266,(.175,.103,.224),'rim',top='sand',side={0:'louver'})

def net_pole(p):
    x,y,z=p
    foot=.569 if .66<x<.69 else .029
    rod((x,y,foot),(x,y,z+.03),.013,'pale',6,.0105,'rim')
    for h,r in [(foot+(z-foot)*.519,.017),(z,.019)]:
        rod((x,y,h-.027),(x,y,h+.026),r,'steel',5,capmat='rim')
def screen(second):
    # Piecewise bilinear support points. Each bay sags independently, with
    # scalloping along the unsupported edges and a few loose hanging tabs.
    if not second:
        pts=[[(-1.285,.205,1.21),(-.625,.131,1.058),(.029,.206,1.208)],
             [(-1.292,.726,1.316),(-.647,.736,1.222),(-.015,.742,1.263)],
             [(-1.255,1.225,1.168),(-.639,1.229,1.19),(.039,1.247,1.188)]]
    else:
        pts=[[(.067,.019,1.063),(.673,.034,.991),(1.279,.032,1.126)],
             [(.041,.618,1.117),(.474,.596,1.054),(.979,.588,1.114)],
             [(.059,1.248,1.118),(.479,1.275,1.025),(.933,1.268,1.122)]]
    for j,row in enumerate(pts):
        for i,v in enumerate(row):
            if (j==1 and i==1) or (second and i==0 and j==1):continue
            if not second and j==0 and i==1:
                # Keep the map table completely free under the ridge line.
                continue
            net_pole(v)
    def drape(u,v):
        i=min(1,int(u*2));j=min(1,int(v*2))
        a=2*u-i; b=2*v-j
        p=V(pts[j][i]).lerp(V(pts[j][i+1]),a).lerp(V(pts[j+1][i]).lerp(V(pts[j+1][i+1]),a),b)
        sx=sin(pi*a); sy=sin(pi*b)
        p.z-=.095*sx+.069*sy-.028*sx*sy+.013*sin(u*23+v*13)*sx*sy
        p.x+=.068*(1-2*u)**3*sy;p.y+=.059*(1-2*v)**3*sx
        return p
    # Suspended ridgelines and short stand-offs over each roof.
    for v in [0,.5,1]:
        cord([drape(i/8,v)-Z*.007 for i in range(9)],.0052,'rope')
    if second:
        rod(pts[1][0],(-.015,.742,1.263),.006,'rope',3)
    else:
        rod((-.647,.736,1.005),pts[1][1],.016,'rim',6)
    m=14 if not second else 12
    old=[];lastuv=[]
    for j in range(13):
        new=[];uv=[]
        for i in range(m+1):
            u=i/m;v=j/12
            p=drape(u,v)
            if i%(m//2) or j%6:
                edge=i in [0,m] or j in [0,12]
                p+=V((random.uniform(-.017,.017),random.uniform(-.019,.019),random.uniform(-.026,.009) if edge else random.uniform(-.01,.011)))
                if edge and random.random()>.61:p.z-=.047
            new.append(p)
            uv.append((u*(1.894 if not second else 1.701)+.09*sin(v*pi*2)+.24*v,v*1.537-.14*u))
        if old:
            for i in range(m):
                face([old[i],old[i+1],new[i+1],new[i]],'net',[lastuv[i],lastuv[i+1],uv[i+1],uv[i]],True)
        old=new;lastuv=uv
    if not second:
        # A single plain air recognition cloth, tied down across the net.
        old=None
        for j in range(7):
            v=.269+.077*j
            row=[drape(.188+.078*i,v)+Z*.024 for i in range(9)]
            if old:strip(old,row,'team',True,False,(j-1)/6,j/6)
            old=row
        for u in [.188,.812]:
            for v in [.269,.731]:
                rod(drape(u,v)+Z*.024,drape(u+.095*(1 if u>.5 else -1),v)+Z*.006,.005,'rope',3)

# The two substitute meshes are built in the same local frame as Base.
def folded(x,y,z,L,w,a,cloth):
    d=V((cos(a),sin(a),0));f=Z.cross(d);c=V((x,y,z))
    rod(c-d*L*.5,c+d*L*.5,w,cloth,8,w*.93,'wall')
    cap(ring(c-d*L*.5,*basis(d),w,8),'drab',True)
    for s in [-1,1]:
        rod(c+d*(s*.31*L-.018),c+d*(s*.31*L+.018),w*1.027,'strap',8)
def chest(x,y,z,L,w,h,angle=0,n='case'):
    A=V((x,y,z));D=V((cos(angle),sin(angle),0));F=Z.cross(D)
    box(A+Z*h*.5,(L,w,h),n,angle,top='green')
    for i in (-1,1):
        p=A+D*L*.326*i
        panel(p+Z*(h+.002),D*.018,F*w,'steel')
        for s in (-1,1):panel(p+s*F*(w*.5+.001)+Z*h*.5,D*.019,Z*h,'steel')
    for s in [-1,1]:
        panel(A+s*F*(w*.5+.001)+Z*h*.57,D*.061,Z*.028,'coal')
def scaffold():
    terrain();unloading(True)
    for i in range(3):tent(i,True)
    for i in range(2):office(i,True)
    dish_cart(True)
    # Disassembled reflector still strapped flat to its transport bed.
    a=V((dish_x,dish_y,.478))
    rr=ring(a+Z*.077,X,Y,.295,18)
    strip(rr,ring(a,X,Y,.069,18),'pale',True,True)
    strip(ring(a+Z*.059,X,Y,.298,18),rr,'rim',True,True)
    cap(ring(a,X,Y,.069,18),'steel')
    for s in (-1,1):
        cord([a+X*s*.164-Y*.218-Z*.178,a+X*s*.164-Y*.259+Z*.085,a+X*s*.164+Y*.256+Z*.085,a+X*s*.164+Y*.213-Z*.172],.014,'strap',4)
    checkpoint('frames and trailers')
    for i in range(2):
        truss((.99+i*.226,.304,.139),Y,.912,.092,5,True)
    for i in range(6):
        h=.066+.066*(i//3)
        rod((-.984+i%3*.069,-.447,h),(-.847+i%3*.069,.177,h),.032,'rim' if i%2 else 'light',7,capmat='coal')
    for i in range(3):
        x=-1.112+i*.344
        box((x,.672,.061),(.051,.741,.064),'wood')
    for k in range(6):
        box((-.766,.396+.115*k,.108),(.977,.094,.041),'wood')
    for j in range(5):
        folded(-.762,.441+(j%3)*.201+(j//3)*.104,.238+.181*(j//3),.883-j*.037,.106,(j-2)*.014,['tan','buff','drab','olive','wall'][j])
    for i in range(3):
        folded(.297+i*.117,-.084,.094,.46,.064,pi/2,'olive' if i==0 else 'tan')
    chest(.936,-.072,.03,.335,.312,.215,-.074)
    chest(.918,-.067,.246,.292,.266,.159,.06,'wood')
    chest(-.29,-.21,.03,.41,.314,.237,.04)
    chest(-.257,-.204,.268,.325,.216,.156,-.067,'wood')
    chest(-1.161,-.257,.03,.341,.199,.186,pi/2,'wood')
    # Reels of bundled cable by the entrance.
    for i in range(2):
        o=V((-.167+i*.221,-.741+i*.09,.047))
        rod(o,o+Z*.131,.082,'coal',10)
        for z in (0,.136):rod(o+Z*(z-.016),o+Z*z,.104,'wood',10,capmat='wood')
        rod(o+Z*.135,o+Z*.15,.027,'steel',6,capmat='coal')
    for x,y,a,count,levels in [(-.832,-1.346,0,3,3),(-1.366,.559,pi/2,4,2),(.608,1.385,0,4,2),(1.376,-.807,pi/2,3,3)]:
        D=V((cos(a),sin(a),0))
        for i in range(levels):
            for j in range(count):
                P=V((x,y,.08+.084*i))+D*(.294*(j-(count-1)*.5)+i%2*.039)
                bag(P,(.302,.168,.112),a+random.uniform(-.047,.047),simple=True)
    for i in range(3):
        rod((-.115+i*.064,.969,.029),(-.193+i*.061,1.158,.84-i*.085),.017,'pale',5,capmat='rim')
    checkpoint('packed stores')

def collapsed(x,y,L,w,a,h,cloth):
    # Irregularly folded canopy, with V-shaped bites torn out of each hem.
    d=V((cos(a),sin(a),0));f=Z.cross(d);c=V((x,y,.04));g=random.uniform
    for sign in [-1,1]:
        last=None
        for j in range(4):
            t=j/3; row=[]
            for i in range(10):
                u=i/9
                pinch=(.39 if j==3 and i in [2,6,9] else 0)
                z=(1-t)*h*(.51+.39*sin(pi*u)+g(-.16,.19)) + g(0,.062)
                if j==0:z=h*(.65+.26*sin(8*u))+.041
                row.append(c+d*((u-.5)*L+sin(i*1.31)*.031*t)+f*(sign*w*.5*(t-pinch)+.064*sin(7*u))+Z*z)
            if last:
                for i in range(9):
                    n='torn' if (i<2 and sign>0) or (i>6 and sign<0 and j>1) else cloth
                    if j==3 and i in (1,6):
                        face([last[i],last[i+1],row[i]],'torn')
                    else:
                        u=i/9; v=(i+1)/9
                        face([last[i],last[i+1],row[i+1],row[i]],n,[(u,1-t+.333),(v,1-t+.333),(v,1-t),(u,1-t)])
            last=row
    rod(c-d*L*.51+Z*(h*.48),c+d*L*.534+Z*(h*.98),.017,'char',5)
    rod(c-d*L*.404+Z*.13,c-d*L*.33+f*w*.61,.013,'rim',4)
def wreck(x,y,L,w,a):
    c=V((x,y,0));d=V((cos(a),sin(a),0));f=Z.cross(d)
    box(c+Z*.10,(w,L,.093),'char',a,top='burn')
    for k in [-1,1]:
        wheel(c+d*k*(w*.5-.014)+f*.11+Z*.121,d*k,.093,.068,True)
        C=c+k*w*.5*d
        lo=[];hi=[]
        for i in range(7):
            p=C+f*L*(i/6-.5)
            lo.append(p+Z*.123)
            hi.append(p+d*random.uniform(-.068,.068)+Z*random.uniform(.215,.333))
        strip(lo,hi,'burn')
        for i in [0,2,4]:
            face([lo[i].lerp(hi[i],.26)+d*k*.003,lo[i+1].lerp(hi[i+1],.26)+d*k*.003,hi[i+1]+d*k*.004,hi[i]+d*k*.004],'char')
        cap1=c+f*L*.5*k
        panel(cap1+Z*.197,d*w,Z*.182,'burn')
        face([hi[0],hi[1],hi[2]-d*.16*k-Z*.07,hi[0]-d*.315*k-Z*.062],'burn')
        rod(hi[3],hi[6],.019,'char',4)
        rod(hi[2],lo[4]-d*k*w,.013,'rust',4)
    box(c+Z*.153,(w*.59,L*.49,.024),'black',a+.073,top='louver')
def heap(x,y,a,r):
    c=V((x,y,.046));D=V((cos(a),sin(a),0));F=Z.cross(D)
    for layer in range(2):
        old=None
        for j in range(5):
            row=[]
            for i in range(7):
                z=random.uniform(0,.117)+.044*layer+.052*sin(pi*i/6)
                row.append(c+D*(r*(i/6-.5)+random.uniform(-.041,.041))+F*(.32*(j/4-.5)+random.uniform(-.046,.046))+Z*z)
            if old:strip(old,row,'net',True,False,(j-1)/4,j/4,1.27)
            old=row
def rubble():
    terrain(True);unloading(True)
    wreck(.153,.735,.837,.388,-.177)
    wreck(.748,.718,.747,.374,.164)
    wreck(-1.091,-.22,.452,.269,-.112)
    collapsed(-.641,.688,1.153,.837,.048,.18,'wall')
    collapsed(.376,-.115,.681,.582,1.55,.16,'drab')
    collapsed(.963,-.056,.7,.598,1.37,.15,'fly')
    box((-.942,-.966,.129),(.634,.418,.093),'char',-.131,top='burn')
    for t in [-1,1]:
        for s in [-1,1]:wheel((-.944+.128*s,-.966+.197*t,.13),Y*t,.102,.068,True)
    rod((-.914,-.941,.161),(-.865,-.938,.283),.108,'steel',9,.067,'char')
    # Dented dish on the ground with a collapsed feed support.
    c=V((-.18,-.943,.059));d=V((-.123,.15,1)).normalized();u,v=basis(d)
    rr=ring(c+Z*.125,u,v,.343,23)
    for i,p in enumerate(rr):p.z+=random.uniform(-.052,.029);p.x+=random.uniform(-.027,.024)
    strip(rr,ring(c,u,v,.061,23),'rim',True,True)
    cap(ring(c,u,v,.061,23),'char')
    strip([p-Z*.018 for p in rr],rr,'char',True,True)
    for k in (1,8,15):rod(rr[k],c+V((.143,.058,.145)),.009,'coal',4)
    rod(c+V((.143,.058,.119)),c+V((.197,.051,.144)),.032,'char',6,capmat='steel')
    heap(-.924,.282,.113,.731);heap(.879,.306,.44,.667)
    heap(-.37,1.023,-.059,.622)
    A=V((1.179,1.15,.267));B=V((.097,-.232,.16));D=(B-A).normalized()
    truss(A,D,(B-A).length,.084,9,True)
    E=B+V((-.661,-.236,-.079))
    rod(B,E,.041,'steel',7,.021,'char')
    rod(E+V((-.066,.176,-.047)),E+V((.108,-.21,.097)),.017,'rim',5)
    rod(E+V((.092,-.203,.09)),E+V((-.112,-.27,.083)),.011,'char',5)
    for x,y,ang,count in [(-1.32,.056,pi/2,8),(.061,1.298,0,9),(1.323,.041,pi/2,8),(-.776,-1.333,0,4)]:
        d=V((cos(ang),sin(ang),0))
        for i in range(count):
            p=V((x,y,.08))+d*(i-(count-1)/2)*.315
            p+=Z.cross(d)*random.uniform(-.036,.084)
            bag(p,(.304,.163,.115),ang+random.uniform(-.261,.268),random.choice(['bag0','bag3','bag1']),True,.045)
            if i%4==1:bag(p+Z*.08,(.289,.164,.111),ang-.056,'bag1',True)
    for i in range(10):
        x,y=random.uniform(-1.17,1.19),random.uniform(-1.2,1.24)
        bag((x,y,.086),(.213,.152,.129),random.random()*pi,'bag3' if i%2 else 'bag0',True)
    for i in range(42):
        P=V((random.uniform(-1.25,1.25),random.uniform(-1.24,1.214),.043))
        box(P,(random.uniform(.041,.195),random.uniform(.033,.083),.033),random.choice(['char','rim','wood','rust','coal']),random.random()*pi)
    for i in range(12):
        P=V((random.uniform(.505,1.17),random.uniform(-1.14,-.604),.04))
        a=random.uniform(0,6)
        face([P,P+V((.092*cos(a),.095*sin(a),.027)),P+V((-.082*sin(a),.082*cos(a),.008))],'burn')
    checkpoint('debris')

def furnishings():
    # Folding stool at the field table and hard cases beside the generator.
    for a in (-1,1):
        for k in (-1,1):
            rod((-.426+.064*a,-.115+.053*k,.028),(-.426+.064*a,-.115-.051*k,.168),.008,'steel',4)
    box((-.426,-.115,.172),(.147,.117,.024),'strap',top='olive')
    chest(-.711,-.421,.03,.242,.214,.132,.137)
    chest(-.716,-.42,.163,.211,.183,.118,.027,'wood')
    chest(-.439,-.461,.03,.236,.152,.152,-.123)
    # Auxiliary lead coiled beside the generator. Keep the delivery route clear.
    for j in range(2):
        cord([(-.716+.101*cos(tau*k/13),-.418+.065*sin(tau*k/13),.295+.011*j) for k in range(14)],.008,'coal')
    for i in (1,2):
        loc,d,L,W,e,h=tents[i]
        P=V(loc)-Y*(L*.5+.035)
        # Storm straps follow the ridges, with clips and valances.
        for sign in [-1,1]:
            A=P+X*(W*.5+.035)*sign+Z*(e-.019)
            cord([A,P+X*.123*sign+Z*(h-.176),P+Z*(h+.014)],.009,'strap',4)
            line=P+X*sign*.119+Z*e
            rod(line-Y*.003,line+Y*.026,.027,'rim',5,capmat='steel')
            B=P+X*sign*.081+Z*.119+Y*.006
            rod(B-X*.015,B+X*.016,.015,'strap',5)
        # Short rain visor with a turned hem, over the open seam.
        depth=.058 if i==2 else .044
        a=P+Z*(e+.03);b=P-Y*depth+Z*(e-.027)
        face([b-X*.211,b+X*.211,a+X*.202,a-X*.202],'wall' if i==2 else 'olive')
        panel(b-Z*.018,X*.42,Z*.038,'strap')
def lashings():
    for c,z in [((1.279,.032,0),1.119),((-1.285,.205,0),1.178),((.029,.206,0),1.195)]:
        p=V(c); t=p+V((.044 if c[0]>0 else -.034,-.247,.062))
        rod(p+Z*z,t,.004,'rope',3)
        rod(t-Z*.035,t+Z*.044,.008,'steel',4)

def geometry():
    global current
    random.seed(813133)
    result=[]
    current=Batch('Base')
    terrain();unloading();perimeter();checkpoint('perimeter')
    for i in range(3):tent(i)
    table();walkway();office(0);office(1);generator();dish_cart();mast();furnishings()
    checkpoint('complete');result.append(current)
    current=Batch('Net');screen(False);screen(True);lashings();result.append(current)
    current=Batch('Dish',turn);reflector();result.append(current)
    current=Batch('Scaffold');scaffold();result.append(current)
    current=Batch('Rubble');rubble();result.append(current)
    for b in result:
        log(b.name,b.count,'bounds',[(round(min(p[i] for p in b.v)+b.origin[i],5),round(max(p[i] for p in b.v)+b.origin[i],5)) for i in range(3)])
    log('Total',sum(b.count for b in result))
    return result

def materials():
    mats={}
    atlas=bpy.data.images.load(str(atlas_file))
    net=bpy.data.images.load(str(net_file))
    for n in ['Canvas','TeamColor','Ground','Paint','Dark','Net']:
        m=bpy.data.materials.new(n);m.use_nodes=True
        tree=m.node_tree; bs=tree.nodes.get('Principled BSDF')
        tex=tree.nodes.new('ShaderNodeTexImage');tex.location=(-530,300)
        tex.image=net if n=='Net' else atlas
        tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value={'Paint':.83,'Dark':.819}.get(n,.953)
        if n=='Net':
            cut=tree.nodes.new('ShaderNodeMath');cut.operation='GREATER_THAN'
            cut.location=(-239,0);cut.inputs[1].default_value=.46
            tree.links.new(tex.outputs['Alpha'],cut.inputs[0]);tree.links.new(cut.outputs[0],bs.inputs['Alpha'])
        m.use_backface_culling=False
        mats[n]=m
    return mats
def empty(name,location,parent=None):
    o=bpy.data.objects.new(name,None);o.location=location;o.empty_display_size=.075;o.parent=parent
    bpy.context.collection.objects.link(o);return o
def binary():
    blob=GLB.read_bytes()
    head,version,length,jsize,kind=struct.unpack_from('<4sIII4s',blob)
    assert head==b'glTF' and version==2 and length==len(blob) and kind==b'JSON'
    j=json.loads(blob[20:20+jsize])
    return j,blob[20+jsize:]
def export():
    bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',export_yup=True,export_apply=True,
        export_cameras=False,export_lights=False,export_animations=False,export_materials='EXPORT',
        export_keep_originals=False,export_image_format='AUTO',export_jpeg_quality=88,export_image_quality=88)
    j,tail=binary()
    net=next(m for m in j['materials'] if m['name']=='Net')
    log('Net alpha mode',net.get('alphaMode'),net.get('alphaCutoff'))
    # Keep explicit alpha-test semantics even when a Blender build only
    # recognises a direct alpha socket and exports it as BLEND.
    if net.get('alphaMode')!='MASK':
        net.update(alphaMode='MASK',alphaCutoff=.46)
    # Blender can emit many glTF texture records for a single image and
    # sampler pair. Share the record as well as sharing its packed bytes.
    records=[]
    for m in j['materials']:
        slot=m['pbrMetallicRoughness']['baseColorTexture']
        record=j['textures'][slot['index']]
        if record not in records: records.append(record)
        slot['index']=records.index(record)
    j['textures']=records
    def write_binary():
        s=json.dumps(j,separators=(',',':')).encode()
        s+=b' '*(-len(s)%4)
        GLB.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(s)+len(tail),len(s),b'JSON')+s+tail)
    write_binary()
    log('Images',j['images'],'bytes',GLB.stat().st_size)

def desert():
    bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,-.001))
    plane=bpy.context.object;plane.name='Preview desert'
    mat=bpy.data.materials.new('Desert backdrop');mat.use_nodes=True
    plane.data.materials.append(mat)
    tree=mat.node_tree;link=tree.links.new;nodes=tree.nodes
    coords=nodes.new('ShaderNodeTexCoord')
    def noise(k,rough):
        a=nodes.new('ShaderNodeTexNoise')
        a.inputs['Scale'].default_value=k;a.inputs['Detail'].default_value=5;a.inputs['Roughness'].default_value=rough
        link(coords.outputs['Object'],a.inputs['Vector'])
        return a.outputs[0]
    lo=noise(2.6,.779);hi=noise(85,.618)
    b=nodes.new('ShaderNodeMixRGB');b.inputs[0].default_value=.465
    link(lo,b.inputs[1]);link(hi,b.inputs[2])
    color=nodes.new('ShaderNodeValToRGB');r=color.color_ramp
    r.elements[0].position=.306;r.elements[0].color=(.18,.124,.077,1)
    r.elements[1].position=.705;r.elements[1].color=(.556,.405,.245,1)
    link(b.outputs[0],color.inputs[0])
    bs=nodes.get('Principled BSDF')
    link(color.outputs['Color'],bs.inputs['Base Color']);bs.inputs['Roughness'].default_value=1
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.39;bump.inputs['Distance'].default_value=.0053
    link(hi,bump.inputs['Height']);link(bump.outputs[0],bs.inputs['Normal'])

def preview(objects):
    sc=bpy.context.scene
    sc.render.engine='CYCLES';sc.cycles.device='CPU'
    sc.cycles.samples=6 if '--quick' in ARGS else 16
    sc.cycles.use_adaptive_sampling=True;sc.cycles.adaptive_threshold=.055
    sc.cycles.adaptive_min_samples=4
    sc.cycles.use_denoising=True;sc.cycles.max_bounces=5
    sc.cycles.diffuse_bounces=2;sc.cycles.glossy_bounces=1
    sc.cycles.transparent_max_bounces=12
    sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB'
    sc.render.resolution_percentage=55 if '--quick' in ARGS else 100
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-.15
    sc.world=bpy.data.worlds.new('Skylight');sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes['Background']
    bg.inputs[0].default_value=(.763,.852,1,1)
    bg.inputs[1].default_value=.715
    sun=bpy.data.lights.new('Noon','SUN');sun.energy=4.25;sun.color=(1,.913,.774);sun.angle=.045
    lamp=bpy.data.objects.new('Noon',sun);sc.collection.objects.link(lamp)
    lamp.rotation_euler=V((.48,.318,-1)).to_track_quat('-Z','Y').to_euler()
    desert()
    az=22*pi/180;el=50*pi/180
    D=V((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    right=V((cos(az),sin(az),0));up=D.cross(right)
    cam=bpy.data.cameras.new('Camera');cam.type='ORTHO'
    co=bpy.data.objects.new('Camera',cam);sc.collection.objects.link(co)
    co.rotation_euler=(-D).to_track_quat('-Z','Y').to_euler();sc.camera=co
    def render(name,scale,w,h,height):
        cam.ortho_scale=scale;co.location=D*9+up*height
        sc.render.resolution_x=w;sc.render.resolution_y=h
        sc.render.filepath=str(HERE/name)
        bpy.ops.render.render(write_still=True)
    for n,o in objects.items():o.hide_render=n in ('Scaffold','Rubble')
    render('preview.png',4.79,1620,1400,.295)
    if '--single' in ARGS:return
    for n,o in objects.items():o.hide_render=n not in ('Scaffold','Rubble')
    objects['Scaffold'].location=-right*2.304
    objects['Rubble'].location=right*2.304
    render('preview-states.png',9.216,2304,976,.126)
    for n,o in objects.items():
        if n in ('Scaffold','Rubble'):o.location=(0,0,0)
        o.hide_render=n in ('Scaffold','Rubble')

def run():
    empty_scene()
    batches=geometry()
    if '--cache' not in ARGS or not atlas_file.exists():bake_atlas()
    if '--cache' not in ARGS or not net_file.exists():bake_net()
    root=empty('IraqStaffCollege',(0,0,0));empty('DropOff',bay,root)
    mats=materials()
    obs={b.name:b.finish(root,mats) for b in batches}
    bpy.context.view_layer.update()
    export()
    preview(obs)
    if '--cache' not in ARGS:
        atlas_file.unlink(missing_ok=True);net_file.unlink(missing_ok=True)

def visible_team(objects,res=384):
    """Plan-view sample of the imported meshes, including occlusion and cutouts."""
    from mathutils.bvhtree import BVHTree
    from mathutils.geometry import barycentric_transform
    vs=[];tris=[];mats=[];cutouts={}
    screen=next(im for im in bpy.data.images if tuple(im.size)==(512,512))
    alpha=screen.pixels[:][3::4]
    for name in ('Base','Dish','Net'):
        ob=objects[name];m=ob.data;start=len(vs)
        vs.extend(ob.matrix_world @ v.co for v in m.vertices)
        for t in m.loop_triangles:
            mat=m.materials[t.material_index].name
            if mat=='Net':
                cutouts[len(tris)]=tuple(V((*m.uv_layers.active.data[i].uv,0)) for i in t.loops)
            tris.append(tuple(start+i for i in t.vertices));mats.append(mat)
    tree=BVHTree.FromPolygons(vs,tris,all_triangles=True)
    hits=0
    for y in range(res):
        for x in range(res):
            p=V((3*(x+.5)/res-1.5,3*(y+.5)/res-1.5,3))
            while True:
                q,normal,i,d=tree.ray_cast(p,-Z)
                if i is None:break
                if mats[i]!='Net':
                    if mats[i]=='TeamColor':hits+=1
                    break
                uv=barycentric_transform(q,*(vs[k] for k in tris[i]),*cutouts[i])
                if alpha[(floor(uv.y*512)%512)*512+floor(uv.x*512)%512]>.46:break
                p=q-Z*.00001
    return hits/(res*res)

def audit():
    """Audit the actual GLB using both the Blender importer and the binary tables."""
    empty_scene()
    bpy.ops.import_scene.gltf(filepath=str(GLB))
    sc=bpy.context.scene
    bpy.context.view_layer.update()
    j,tail=binary()
    nodes={n['name']:n for n in j['nodes']}
    objects={o.name:o for o in sc.objects}
    root=objects['IraqStaffCollege']
    expected=['Base','Net','Dish','Scaffold','Rubble']
    names=set(expected+['IraqStaffCollege','DropOff'])
    assert len(j['nodes'])==7 and names==set(nodes)==set(objects)
    assert root.parent is None and root.type=='EMPTY' and root.matrix_world.translation.length<1e-6
    assert objects['DropOff'].type=='EMPTY'
    assert not any(j.get(k) for k in ('cameras','lights','animations','skins'))
    assert not j.get('extensions',{}).get('KHR_lights_punctual')
    assert all(objects[n].parent==root for n in names-{root.name})
    assert (V(nodes['DropOff']['translation'])-V((bay[0],0,-bay[1]))).length<.00001
    assert (objects['Dish'].matrix_world.translation-V(turn)).length<.00001
    log('\nReimport and binary inspection of',GLB.name)
    log('glTF +Z is the front. Blender +Z is up.')
    log('File size',GLB.stat().st_size,'bytes')
    assert GLB.stat().st_size<5_000_000
    counts={};points={};team=0.
    for n in [root.name]+expected+['DropOff']:
        ob=objects[n];count=0
        if ob.type=='MESH':
            mesh=ob.data
            mesh.calc_loop_triangles();count=len(mesh.loop_triangles)
            points[n]=[ob.matrix_world @ v.co for v in mesh.vertices]
            prims=j['meshes'][nodes[n]['mesh']]['primitives']
            assert count==sum(j['accessors'][p['indices']]['count']//3 for p in prims)
            assert all(p.get('mode',4)==4 and 'TEXCOORD_0' in p['attributes'] for p in prims)
            assert len(mesh.uv_layers)==1
            for f in mesh.loop_triangles:
                if mesh.materials[f.material_index].name=='TeamColor':
                    team+=abs(f.normal.z)*f.area
        counts[n]=count
        log(n,'parent',ob.parent.name if ob.parent else None,'triangles',count,'glTF origin',nodes[n].get('translation',[0,0,0]))
    total=sum(counts.values());log('Triangle total',total)
    assert 8000<=total<=16000
    def bounds(group,label):
        p=[v for n in group for v in points[n]]
        lo=V([min(v[i] for v in p) for i in range(3)])
        hi=V([max(v[i] for v in p) for i in range(3)])
        nice=lambda v:tuple(round(q,6) for q in v)
        log(label,'Blender bounds',nice(lo),nice(hi),'dimensions',nice(hi-lo))
        assert max(abs(lo.x+1.5),abs(lo.y+1.5),abs(hi.x-1.5),abs(hi.y-1.5))<.0001
        assert lo.z>=-.00001 and hi.z<=2.4
        return hi.z
    H=bounds(expected,'All nodes')
    assert H==bounds(expected[:3],'Without Scaffold and Rubble')
    S=bounds(['Scaffold'],'Scaffold')
    R=bounds(['Rubble'],'Rubble')
    assert R<.4
    mats={m.name for ob in objects.values() if ob.type=='MESH' for m in ob.data.materials}
    log('Materials',sorted(mats))
    assert len(j['materials'])==6 and mats=={'TeamColor','Canvas','Net','Dark','Paint','Ground'}
    log('TeamColor projected cloth area',round(team,4),'tiles squared,',round(100*team/9,2),'% of site')
    assert next(m for m in j['materials'] if m['name']=='Net')['alphaMode']=='MASK'
    assert len(j['images'])==len(j['textures'])==2
    assert {i['mimeType'] for i in j['images']}=={'image/jpeg','image/png'}
    for i in j['images']:
        assert 'bufferView' in i and 'uri' not in i
        view=j['bufferViews'][i['bufferView']]
        a=view.get('byteOffset',0)+8; image=tail[a:a+view['byteLength']]
        assert image.startswith(b'\x89PNG') if 'png' in i['mimeType'] else image.startswith(b'\xff\xd8')
        log(i['name'],i['mimeType'],'bufferView',i['bufferView'],'no uri',len(image),'bytes')
    dims={tuple(im.size) for im in bpy.data.images if im.type=='IMAGE' and im.size[0]}
    log('Image dimensions',sorted(dims))
    assert (2048,2048) in dims and (512,512) in dims
    visible=visible_team(objects,512)
    log('Estimated overhead visible TeamColor',round(visible*100,2),'%')
    assert .08<=visible<=.12
    # Full azimuth sweep. The furthest horizontal vertex gives a conservative
    # circle around the bearing throughout its rotation.
    radius=max((v.co.x**2+v.co.y**2)**.5 for v in objects['Dish'].data.vertices)
    assert max(abs(turn[0]),abs(turn[1]))+radius<1.5
    log('Dish sweep radius',round(radius,4))
    log('All checks passed.')
    note=f"""# Iraq Staff College

A deployable command and signals camp for a 3 × 3 tile site. The GLB is {GLB.stat().st_size:,} bytes. A fresh Blender {bpy.app.version_string} import and a check of the binary both gave **{total:,} triangles**.

## Geometry and use

| Node | Parent | Triangles | Use |
| --- | --- | ---: | --- |
| IraqStaffCollege | None | 0 | Ground-centred root |
| Base | IraqStaffCollege | {counts['Base']:,} | Finished camp, fixed equipment and mast |
| Net | IraqStaffCollege | {counts['Net']:,} | Camouflage screens, poles and recognition cloth |
| Dish | IraqStaffCollege | {counts['Dish']:,} | Rotate about local glTF Y at the trailer bearing |
| DropOff | IraqStaffCollege | 0 | Unloading target |
| Scaffold | IraqStaffCollege | {counts['Scaffold']:,} | Under construction |
| Rubble | IraqStaffCollege | {counts['Rubble']:,} | Destroyed |

Use Base, Net and Dish together for the completed camp ({sum(counts[n] for n in expected[:3]):,} triangles). Hide those three meshes when displaying either alternate mesh. The previews show the completed camp and the two alternate states, with construction on the left.

One Blender unit equals one tile. The front faces glTF +Z and Blender −Y. The root is at (0, 0, 0). In glTF coordinates DropOff is at (0.873, 0, 0.888), and the dish bearing is at (−0.805, 0.378, 0.919).

| Selection | Width × depth × height in tiles |
| --- | --- |
| All nodes | 3 × 3 × {H:.3f} |
| Completed camp | 3 × 3 × {H:.3f} |
| Scaffold | 3 × 3 × {S:.3f} |
| Rubble | 3 × 3 × {R:.5f} |

Both the complete file and the finished camp span (−1.5, −1.5, 0) through (1.5, 1.5, {H:.3f}) in Blender. All geometry stays on or above the ground.

## Materials and textures

Canvas, Ground, Paint, Dark and TeamColor share a 2048 × 2048 quality-88 JPEG atlas. The script bakes it procedurally and reuses UV islands across matching parts and states. Net uses a 512 × 512 RGBA PNG with alpha masking. Both images are embedded using buffer views without URIs. The grey TeamColor tent panels and plain cloth project onto approximately {team/9:.1%} of the site before occlusion. Sampling the imported meshes from directly above gives {visible:.1%} visible coverage, including net cutouts.

The GLB contains no cameras, lights or animations. The preview rig and surrounding desert are render-only. No texture fallback was needed. The game controls state visibility, faction tint and dish rotation. Those behaviours have not been tested in the game engine.

## Rebuild and verify

Run both commands from this directory in order. The second starts a new process and updates this report.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_staff_college.py
/opt/homebrew/bin/blender -b --factory-startup --python build_staff_college.py -- --check
```
"""
    (HERE/'NOTES.md').write_text(note,encoding='utf-8')

if __name__=='__main__':
    if '--check' in ARGS:audit()
    else:run()
