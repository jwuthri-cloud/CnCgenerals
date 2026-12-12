"""USA Training Ground. Run with Blender 5.3.1 -b --factory-startup --python build_training-ground.py.
All surfaces, including the material atlas and relief, are generated locally.
"""
import bpy, math, os, sys, struct, zlib, json, random
from pathlib import Path
from math import sin, cos, pi, sqrt, atan2
from mathutils import Vector, Euler
import numpy as np

HERE=Path(__file__).resolve().parent
os.chdir(HERE)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
rng=random.Random(516)
uniform=rng.uniform
tau=2*pi
FILE=HERE/'training-ground.glb'
DRAFT='--draft' in sys.argv
CHECK='--check' in sys.argv

# Material bake. Each rectangular patch has a physical application, local dirt
# masks, a relief function, and its own pixel gutter. Like parts share a patch.
N=2048
pad=8
patch={}
def swatch(key,w,h,hexcode,material="Paint",rough=.86):
    patch[key]=(w,h,bytes.fromhex(hexcode),material,rough)
swatch('yard',1024,1024,'927c60')
swatch('front',544,448,'b19f80')
swatch('end',448,416,'a6967a')
swatch('roof',496,432,'bfaf92')
swatch('sail',384,480,'9a9a9a','TeamColor')
swatch('stripe',96,416,'9a9a9a','TeamColor')
swatch('gravel',208,208,'948572')
swatch('gabion',192,256,'a7997c')
swatch('sand',128,72,'b5a380')
swatch('earth',416,288,'755f49')
swatch('mud',200,112,'907656')
swatch('hatch',288,256,'a39f95','Metal',.73)
swatch('panel',236,168,'c1ad8b')
swatch('tan',92,112,'ae9b7c')
swatch('rib',40,320,'a08c6b')
swatch('trim',48,256,'c1b290')
swatch('khaki',112,96,'887b61')
swatch('drab',80,88,'62634b','Olive')
swatch('kit',138,104,'5c6048','Olive')
swatch('jerry',80,116,'74735a','Olive')
swatch('timber',92,224,'806b52')
swatch('beam',76,128,'75624d')
swatch('tank',228,180,'858168','Olive')
swatch('door',136,224,'514f43','Dark',.81)
swatch('glass',132,96,'3c5561','Glass',.50)
swatch('ac',160,132,'b1a387')
swatch('fan',192,192,'635e50','Dark',.71)
swatch('vent',160,104,'57554b','Dark',.8)
swatch('iron',52,104,'404039','Dark',.68)
swatch('black',48,92,'272928','Dark',.75)
swatch('zinc',52,116,'817e70','Metal',.69)
swatch('metal',48,104,'5b5d56','Metal',.72)
swatch('rope',40,84,'54523c','Olive')
swatch('target',116,148,'ccc2a5')
swatch('lamp',80,52,'d1d3c6','Glass',.57)
swatch('brick',180,144,'85715a')
swatch('wreck',240,136,'95866e')
swatch('stone',112,108,'9e917d')

def packing():
    free=[(0,0,N,N)]
    pos={}
    for k,(w,h,*_) in sorted(patch.items(),key=lambda p:-max(p[1][:2])):
        a,b=w+2*pad,h+2*pad
        _,x,y=min((min(i-a,j-b)+.01*max(i-a,j-b),x,y)
                  for x,y,i,j in free if i>=a and j>=b)
        pos[k]=(x+pad,y+pad,w,h)
        space=[]
        for l,d,i,j in free:
            if l>=x+a or l+i<=x or d>=y+b or d+j<=y:
                space.append((l,d,i,j))
                continue
            if x>l: space.append((l,d,x-l,j))
            if x+a<l+i:space.append((x+a,d,l+i-x-a,j))
            if y>d:space.append((l,d,i,y-d))
            if y+b<d+j:space.append((l,y+b,i,d+j-y-b))
        free=[s for s in set(space) if not any(t!=s and t[0]<=s[0] and t[1]<=s[1]
            and t[0]+t[2]>=s[0]+s[2] and t[1]+t[3]>=s[1]+s[3] for t in space)]
    return pos
tiles=packing()

def bake_patch(k):
    w,h,c,m,rough=patch[k]
    R=np.random.default_rng(II[k]*1234+824)
    Y,X=np.mgrid[:h,:w].astype('f')
    X+=.5; Y+=.5
    u=X/w; v=Y/h
    def noise(a,b=None):
        b=b or a
        x=X/a; y=Y/b
        G=R.standard_normal((int(h/b)+2,int(w/a)+2),dtype='f')
        i=x.astype(int); j=y.astype(int)
        x-=i;y-=j
        x=x*x*(3-2*x); y=y*y*(3-2*y)
        return ((1-y)*(G[j,i]*(1-x)+G[j,i+1]*x)+y*(G[j+1,i]*(1-x)+G[j+1,i+1]*x))
    clip=lambda a:np.clip(a,0,1)
    gauss=lambda a:np.exp(-a*a)
    def rect(cx,cy,rx,ry):
        return np.maximum(abs(u-cx)*w-rx*w,abs(v-cy)*h-ry*h)
    def dots(a,n):return abs((a*n+.5)%1-.5)/n
    def radial(x,y):return np.hypot((u-x)*w,(v-y)*h)
    dist=np.minimum(np.minimum(X,w-X),np.minimum(Y,h-Y))
    p=R.standard_normal((h,w),dtype='f')
    g=noise(2.3);f=noise(5);s=noise(15);b=noise(44)
    stain=3.3*f+4.3*g+4.3*s+4.7*b+4*p
    bright=np.zeros_like(u)
    relief=(g*.07+p*.045+f*.06)
    color=np.broadcast_to(np.frombuffer(c,dtype='u1').astype('f'),(h,w,3)).copy()
    def tint(mask,rgb):
        t=clip(mask)[...,None]
        color[:]=color*(1-t)+t*np.array(rgb,dtype='f')
    def groove(d,width=1,amt=40):
        line=gauss(d/width)
        bright[:]+=amt*(.36*gauss((d-1.8*width)/width)-line-.29*gauss(d/(3*width)))
        relief[:]-=.75*width*line
    def bolt(d,r=1.75):
        bright[:]+=54*gauss(d/r)-52*gauss((d-r)/(.47*r))-20*gauss(d/(r*1.9))
        relief[:]+=.93*gauss(d/r)
    if k in ('yard','earth','gravel','stone','mud','brick'):
        big=noise(117)
        stain=b*6+s*5+f*5+g*6+p*9+big*7
        tint(clip(.16*(s+b+big+g+p)),[147,128,101])
        clast=clip((g+.63*f+.46*s-1.42)*2.)
        bright+=clast*13-25*clip((np.roll(clast,1,axis=0)-clast))
        relief+=clast*.7+g*.13+f*.15+s*.22
        if k=='gravel':
            # Cellular stones with dusty mortar and individual chipped facets.
            dx=noise(3)*1.1;dy=noise(4)*1.1
            px=(X+dx)/9+1;py=(Y+dy)/9+1
            i=px.astype(int);j=py.astype(int)
            grid=R.random((30,30,3))
            mi=mi2=np.ones_like(X)*10
            lum=np.zeros_like(X)
            for di in (-1,0,1):
                for dj in (-1,0,1):
                    pt=grid[i+di,j+dj]
                    d=np.hypot(i+di+pt[:,:,0]-px,j+dj+pt[:,:,1]-py)
                    lum=np.where(d<mi,(pt[:,:,2]-.45)*46,lum)
                    mi2=np.minimum(mi2,np.maximum(mi,d));mi=np.minimum(mi,d)
            edge=gauss((mi-mi2)/.135)
            bright+=lum-41*edge
            relief+=1.7*(1-edge)-mi
        if k=='yard':
            xx=u*3-1.5;yy=v*3-1.5
            def footprint(x,y,sx,sy,r,depth):
                d=np.hypot(np.maximum(abs(xx-x)-sx/2,0),np.maximum(abs(yy-y)-sy/2,0))
                bright[:]-=depth*gauss(d/r)
            for x,y,a,d in [(-.465,.76,1.09,1.08),(.69,.905,1.12,.77),
                               (-1.03,-.167,.69,.67),(1.25,-.171,.25,1.4),
                               (.948,-.77,.689,.16),(-.74,-1.07,.68,.32)]:
                footprint(x,y,a,d,.098,32)
            path=xx+.18+np.sin(yy*3.45)*.15+b*.012+s*.01
            bright+=(gauss(path/.2)+.53*gauss((yy+.36)/.15))*(10+f*2+g)
            bright-=23*gauss((1.49-np.maximum(abs(xx),abs(yy)))/.085)
            for a in (-1,1):
                for d in (-1,1):
                    footprint(a*1.32,d*1.32,.28,.28,.1,33)
            for x,y in [(-.45,-.54),(-1.16,-.54),(-.46,-.78),(-1.16,-.78),
                         (.37,-.87),(.37,-.22),(-.12,-.41),(-.18,-.77)]:
                footprint(x,y,.14,.075,.057,32)
            for x,y,l,d in [(.863,.075,.62,.124),(.926,.302,.881,.28),(-.69,-.68,.62,.22),
                            (-.5,-.034,.231,.332),(-.154,.104,.325,.232),(.374,.412,.327,.219),
                            (.382,-.555,.15,.837),(.934,-1.209,.248,.165),(-1.185,.492,.33,.36)]:
                footprint(x,y,l,d,.075,26)
            # Scuffed twin tracks in the packed silt.
            for x in (-.038,.054):
                d=path+x
                bright+=gauss(d/.027)*(4+3*f-6*clip(np.cos(190*yy+32*d)))*(yy<0)
        if k=='brick':
            groove(dots(v,3)*h,1.8)
            groove(dots(u+np.floor(v*3)/6,3)*w,1.5)
            bright-=27*gauss(Y/40)
    elif k in ('front','end','wreck'):
        nx={'front':13,'end':10,'wreck':8}[k]
        d=dots(u,nx)*w
        groove(d,1.45,54)
        bright+=9*gauss((d-4)/2.7)-10*gauss((d-8)/3)
        relief+=1.4*gauss((d-3)/3)
        for a in [.08,.34,.93]:
            groove((v-a)*h,.88,25)
            bolt(np.hypot(d-6,(v-a)*h-4))
        streak=clip(noise(2.3,58)*.81+.32*noise(6,76)+p*.1)
        wash=clip(noise(7,74)*.62+noise(4,26)*.48+noise(1,4)*.24)
        bright-=streak*(38*gauss((v-1)/.34)+21*gauss((v-.47)/.29))+wash*13
        chips=clip((f*.65+g+.25*p+.22*s-1.68)*4)
        bright+=chips*41-clip((g+f*.86+p*.3-1.85)*5)*39
        bright-=27*gauss((v-.653)/.075)*gauss((u-.5)/.476)
        if k=='wreck':tint(clip(.34*s+.32*f+.4*b+.1*p),[94,85,74])
        bright-=21*gauss((1-v)/.075)+8*gauss(d/9)
        if k=='wreck':bright-=16*clip(b+f*.4)
    elif k in ('roof','stripe','panel','hatch','ac'):
        groove(dist-5,1.4)
        groove(dist-9,.88,25)
        bright-=10*gauss(dist/12)
        if k in ('roof','stripe'):
            groove(dots(v,4)*h,1.2,35)
            if k=='roof':
                groove(dots(u,5)*w,1.28)
                bolt(np.hypot(dots(u,5)*w-6,dots(v,4)*h-5))
                bright-=clip(noise(2.1,36)+.25*g)*23*gauss((u-.25)/.21)*gauss((v-.55)/.39)
                bright-=39*gauss(dist/21)
                bright-=20*clip((s*.33+f*.24+b*.45+g*.22))
                bright-=clip(noise(6,44)+.29*g)*19*gauss((v-.68)/.278)
                bright+=48*clip((g+.84*f+.23*s+.22*p-1.9)*3)
                bright-=41*clip((g+.73*s+.13*p-1.84)*2.4)
                bright-=19*gauss((v-.78)/.188)*gauss((u-.5)/.315)
        else:
            bolt(np.hypot(np.minimum(X,w-X)-14,np.minimum(Y,h-Y)-14),2.25)
        if k=='hatch':
            d=rect(.5,.5,.419,.40)
            groove(d,1.3);groove(d+5,1.2,24)
            bright+=5*(d<0)
            bright-=10*gauss((v-.09)/.08)
        if k=='ac':
            bright-=18*clip(noise(2,35))*gauss((v-.09)/.3)
    elif k=='gabion':
        weave=(np.sin(X*2.3)+np.cos(Y*2.3))
        bright+=weave*4-12*gauss(dist/10)
        a=dots(u+.002*s,8)*w;d=dots(v+.002*b,11)*h
        wire=np.minimum(a,d)
        bright-=45*gauss((wire-1.1)/2.1)
        tint(gauss(wire/1.15),[91,88,78])
        bright+=18*gauss(wire/.6)
        relief+=1.63*gauss(wire/1.6)+weave*.1
    elif k=='sail':
        crease=noise(4,65)
        bright+=9*crease+10*np.sin(u*37+1.9*b)+2*np.sin(Y*2)+1.8*np.sin(X*2)
        groove(dots(u,4)*w,1.65,28)
        groove(dots(v,2)*h,1.6,30)
        groove(dist-7,1.9,35)
        bright-=15*gauss(dist/14)
        bright+=12*gauss((dist-8)/1.8)*(np.sin(Y+X)>.3)
        bolt(np.hypot(dots(u,8)*w,np.minimum(Y,h-Y)-6),2.4)
        relief+=.48*crease
        bright-=21*clip(.64*noise(8)+.54*b+f*.62+.4*p)
    elif k=='sand':
        groove(dist-4,1.1,24)
        bright+=4*np.cos(X*2)+4*np.sin(Y*2)+7*noise(3,22)*gauss(dist/14)
    elif k in ('timber','beam'):
        bright+=10*noise(1.5,36)+4*noise(3.2,87)
        bright-=12*gauss(dist/5)
        relief+=.21*noise(2,56)
        bolt(np.hypot(X-w*.5,np.minimum(Y,h-Y)-9),2.8)
    elif k in ('kit','jerry'):
        d=rect(.5,.5,.412,.375)
        groove(d,1.45)
        bright-=14*(d<0)
        bright+=22*(abs(abs(u-.5)-.31)<.03)
        bolt(np.hypot(np.minimum(X,w-X)-6,np.minimum(Y,h-Y)-6))
        if k=='jerry':groove((abs(u-.5)-abs(v-.5))*w,1.95)
    elif k=='door':
        groove(dist-6,1.15,24)
        for y in [.235,.72]:
            d=rect(.5,y,.375,.191)
            groove(d,1.35,39);groove(d+4,1,24)
            bright-=9*(d<0)
        bright+=8*gauss(Y/18)
        bright-=23*gauss(dist/5)
    elif k=='tank':
        groove(dots(v,6)*h,1.4,31)
        bright-=14*clip(noise(2,46))
    elif k=='glass':
        stain*=.38
        bright+=v*15-12*gauss(dist/5)+8*(u+.4*v>.82)
        bright-=11*gauss((v-.99)/.16)
    elif k=='target':
        d=np.minimum(radial(.5,.746)-w*.116,np.maximum(rect(.5,.377,.283,.256),(abs(u-.5)+(v-.53)-.29)*w))
        tint((d<0)*.99,[52,50,45])
        groove(dist-4,.73,18)
        bolt(np.hypot(np.minimum(X,w-X)-9,np.minimum(Y,h-Y)-9))
        stain*=.7
    elif k=='vent':
        d=dots(v,10)*h
        bright-=50*gauss(d/3)
        bright+=19*gauss((d-4)/1.2)
        relief+=.58*np.sin(v*10*tau)
        groove(dist-3,1)
        bright-=23*gauss(dist/9)
    elif k=='fan':
        r=radial(.5,.5);t=np.arctan2(v-.5,u-.5)
        tint((r<87)*1.,[37,37,33])
        blade=(np.sin(7*t+.036*r)>-.21)&(r<74)
        bright+=35*blade+23*(r<16)
        rings=(r<82)&(r>15)
        bright+=32*gauss(dots(r/80,8)*80/1.1)*rings
        bright+=42*(abs(np.sin(4*t))*r<6)*rings
        relief+=.9*blade+gauss((r-83)/2)*1.8
        bright+=42*gauss((r-83)/2)
        bolt(np.hypot(np.minimum(X,w-X)-13,np.minimum(Y,h-Y)-13),3)
    elif k=='lamp':
        bright+=12*np.sin(X*.9)+10*np.sin(Y*.89)
    if k in ('end','front','rib','gabion','timber','beam','tank','door','wreck','kit','brick'):
        mud=clip((.25-v+.072*s+.049*f+.065*g+.043*p)*5)
        tint(mud*.78,[122,104,82])
        bright-=mud*18+19*gauss(v/.062)
        bright-=20*clip((f+g+p*.45-1.55)*2)*gauss(v/.32)
    if k not in ('yard','earth','stone','gravel','mud','glass','sail'):
        chip=clip((1.35+.93*g+.96*f+.6*p-dist*.54)*1.3)
        bright+=chip*25-clip(chip-.69)*135
        bright-=clip(1.3*(g+f+.54*p-2.66))*24
        relief-=chip*.46
    if m=='TeamColor':
        stain*=1.0
        bright-=np.mean(bright+stain)
    albedo=clip((color+(bright+stain)[:,:,None])/255)
    roughness=clip(rough+.033*g+.026*b+.017*p-.001*bright)
    return albedo,roughness,relief

II={s:i for i,s in enumerate(patch)}
def down(a):
    return a.reshape(1024,2,1024,2).mean(axis=(1,3))
def bake_atlas():
    col=np.full((N,N,3),.5,'f');r=np.full((N,N),.85,'f');z=np.zeros((N,N),'f')
    for k,(x,y,w,h) in tiles.items():
        for buf,t in zip((col,r,z),bake_patch(k)):
            edges=((pad,pad),(pad,pad))+(((0,0),) if t.ndim==3 else ())
            buf[y-pad:y+h+pad,x-pad:x+w+pad]=np.pad(t,edges,mode='edge')
    rough=down(r)
    dy,dx=np.gradient(down(z))
    normal=np.dstack((-dx*.91,-dy*.91,np.ones_like(dx)))
    normal=.5+.5*normal/np.linalg.norm(normal,axis=2,keepdims=True)
    return col,np.dstack((np.ones_like(rough),rough,np.zeros_like(rough))),normal


# Geometry is assembled directly into batches, with coordinates in tiles.
V=Vector
UV=((0,0),(1,0),(1,1),(0,1))
class Batch:
    def __init__(self,name,pivot=(0,0,0)):
        self.name=name;self.pivot=V(pivot)
        self.vertices=[];self.faces=[];self.sk=[];self.uv=[];self.smooth=[]
    def count(self):
        return sum(len(f)-2 for f in self.faces)
    def make(self,root,mats):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata([v-self.pivot for v in self.vertices],[],self.faces)
        me.update()
        colors=list(dict.fromkeys(self.sk))
        for k in colors: me.materials.append(mats[k])
        uv=me.uv_layers.new(name='UVMap')
        for i,p in enumerate(me.polygons):
            p.material_index=colors.index(self.sk[i])
            p.use_smooth=self.smooth[i]
        uv.data.foreach_set('uv',np.asarray(self.uv,dtype='f').ravel())
        obj=bpy.data.objects.new(self.name,me)
        sc.collection.objects.link(obj)
        obj.location=self.pivot
        obj.parent=root
        return obj
base=Batch('Base')
leaves=[Batch('Door',(-.275,-1.415,0)),Batch('Door.R',(.275,-1.415,0))]
mast=Batch('Masts')
build=Batch('Scaffold')
ruin=Batch('Rubble')
batches=[base,*leaves,mast,build,ruin]
B=base
def poly(v,k,uv=None,smooth=False):
    if uv is None:uv=UV if len(v)==4 else ((0,0),(1,0),(.5,1))
    l=len(B.vertices)
    B.vertices.extend(map(V,v))
    B.faces.append(tuple(range(l,l+len(v))))
    B.sk.append(patch[k][3])
    x,y,w,h=tiles[k]
    B.uv.extend(((x+.5+a*(w-1))/N,(y+.5+b*(h-1))/N) for a,b in uv)
    B.smooth.append(smooth)
def quadbox(x,y,z,w,d,h,k,top=None,front=None,side=None,rot=None,omit=''):
    a=w/2;b=d/2;c=h/2
    vs=[(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)]
    if rot is not None:
        mat=Euler(rot).to_matrix()
        vs=[mat@V(v) for v in vs]
    vs=[(x+i,y+j,z+l) for i,j,l in vs]
    for face,skin,tag in [((0,1,5,4),front,'f'),((1,2,6,5),side,'r'),((2,3,7,6),None,'b'),
                          ((3,0,4,7),side,'l'),((4,5,6,7),top,'t'),((3,2,1,0),None,'d')]:
        if tag not in omit:poly([vs[i] for i in face],skin or k)
q=quadbox
def rod(a,b,r,k='iron',n=4,r2=None,caps=False,wrap=False):
    a=V(a);b=V(b);direction=(b-a).normalized()
    h=V((0,0,1)) if abs(direction.z)<.95 else V((0,1,0))
    e=h.cross(direction).normalized()
    f=direction.cross(e)
    angle=[(i+.5)*tau/n for i in range(n)]
    ring=[cos(t)*e+sin(t)*f for t in angle]
    l=[a+r*v for v in ring];u=[b+(r2 if r2!=None else r)*v for v in ring]
    for i in range(n):
        j=(i+1)%n
        poly([l[i],l[j],u[j],u[i]],k,[(i/n,0),((i+1)/n,0),((i+1)/n,1),(i/n,1)] if wrap else None)
    if caps:
        for pts,skin in [(u,caps if type(caps)==str else k),(l[::-1],k)]:
            poly(pts,skin,[(.5+.5*cos(t),.5+.5*sin(t)) for t in angle])
def cylinder(x,y,z,r,h,k,n=10,top=True,wrap=False):
    rod((x,y,z-h/2),(x,y,z+h/2),r,k,n,caps=top,wrap=wrap)
def strip(a,b,delta,k):
    a,b,c=map(V,(a,b,delta))
    poly([a-c,b-c,b+c,a+c],k)
def route(pts,r,k,n=4):
    for a,b in zip(pts,pts[1:]):rod(a,b,r,k,n)
def log(section):
    print(section,B.name,B.count(),flush=True)

F=.034
q(0,0,F/2,3,3,F,'mud','yard')
# Field quarters. The deep sill, extrusion and corner castings extend
# beyond the insulated end panels. Staggered portals open onto one path.
def window(x,y,z,w):
    q(x,y-.017,z,w+.034,.049,.237,'khaki',omit='b')
    q(x,y-.045,z,w,.019,.194,'metal',front='glass',omit='b')
    for i in (-1,0,1):
        q(x+i*(w-.016)/2,y-.057,z,.014,.013,.199,'trim',omit='b')
    q(x,y-.059,z+.132,w+.064,.119,.021,'tan','panel',rot=(.16,0,0))
    q(x,y-.059,z-.104,w+.038,.048,.018,'trim',omit='b')
    for i in (-1,1):
        rx=x+i*(w/2+.018)
        rod((rx,y-.04,z+.018),(rx,y-.129,z+.113),.006,'metal',3)
def door(x,y):
    q(x,y-.025,.374,.283,.064,.543,'trim',omit='b')
    q(x,y-.060,.369,.228,.018,.503,'black',omit='b')
    q(x,y-.070,.369,.205,.012,.48,'iron',front='door',omit='b')
    q(x,y-.083,.514,.146,.022,.111,'khaki',omit='b')
    q(x,y-.097,.514,.121,.011,.086,'glass',omit='b')
    for a in (.201,.552):
        q(x-.105,y-.086,a,.015,.016,.056,'zinc',omit='b')
    q(x+.078,y-.092,.35,.026,.019,.081,'metal',omit='b')
    rod((x+.036,y-.108,.36),(x+.081,y-.108,.36),.009,'zinc',4)
    q(x,y-.062,.661,.34,.141,.022,'khaki','tan',rot=(.135,0,0))
    q(x,y-.033,.756,.112,.054,.04,'iron',front='lamp',omit='b')
    for i in range(3):
        st=.099-i*.031
        q(x,y-.09-.065*i,F+st*.5,.315-.006*i,.144,st,'khaki','stone',omit='bd')
    # Grab rail and landing posts.
    for i in (-1,1):
        a=x+i*.149
        for b,h in [(.073,.282),(.24,.209)]:
            rod((a,y-b,F+.02),(a,y-b,h),.0075,'metal')
        rod((a,y-.073,.282),(a,y-.24,.209),.009,'metal')
def compressor(x,y,z):
    for a in (-.109,.109):
        q(x+a,y,z+.022,.032,.29,.044,'metal',omit='d')
    q(x,y,z+.103,.31,.254,.139,'ac',front='vent',side='vent')
    q(x,y,z+.171,.327,.269,.024,'tan','ac',omit='d')
    q(x-.021,y,z+.186,.216,.218,.008,'khaki','fan',omit='d')
    cylinder(x-.021,y,z+.195,.019,.011,'zinc',8)
    for dx in [-.074,.074]:
        for dy in [-.048,0,.048]:
            q(x+dx-.021,y+dy,z+.192,.035,.006,.008,'metal',omit='d')
    q(x+.19,y+.029,z+.087,.071,.16,.121,'khaki',top='ac',front='vent',omit='ld')
    route([(x+.19,y-.035,z+.084),(x+.19,y-.131,z+.081),(x+.19,y-.163,z+.022),(x+.19,y-.263,z+.022)],.011,'iron')
def barracks(x1,x2,y1,y2,z,mirror):
    w=x2-x1;d=y2-y1;x=(x1+x2)/2;y=(y1+y2)/2
    q(x,y,F+.034,w+.04,d+.043,.083,'khaki','tan',omit='d')
    q(x,y,(.1+z)/2,w,d,z-.1,'front',side='end',omit='td')
    for a in (x1,x2):
        for b in (y1,y2):
            q(a,b,(z+.095)/2,.057,.06,z-.085,'tan',omit='td')
            for h in (.116,z-.036):
                q(a,b,h,.069,.072,.066,'khaki','trim',omit='d')
                q(a,b-.037,h,.03,.006,.013,'iron',omit='blrdt')
    for b in (y1,y2):
        for i in range(1,13):
            a=x1+w*i/13
            q(a,b,(z+.11)/2,.018,.027,z-.11,'rib',omit='dt'+('b' if b==y1 else 'f'))
        for h in (.115,z-.039):
            q(x,b,h,w,.044,.037,'khaki',omit='blrd' if b==y1 else 'flrd')
    for a in (x1,x2):
        for i in range(1,10):
            q(a,y1+d*i/10,(z+.105)/2,.029,.017,z-.113,'rib',omit='dt'+('l' if a==x2 else 'r'))
    # Upper and lower armour, flat equipment deck.
    q(x,y,z-.006,w+.052,d+.054,.038,'khaki',omit='d')
    q(x,y,z+.017,w+.074,d+.074,.029,'tan','roof',omit='d')
    deck=z+.032
    for b in (y1+.004,y2-.004):q(x,b,deck+.015,w+.027,.026,.036,'trim',omit='d')
    for a in (x1+.002,x2-.002):q(a,y,deck+.015,.024,d-.017,.036,'trim',omit='d')
    entry=x+.281*mirror
    door(entry,y1)
    window(x-.178*mirror,y1,.519,.481)
    for a in (x1,x2):
        q(a,y+.119,.632,.061,.42,.195,'tan',omit='d')
        q(a+(.034 if a==x2 else -.034),y+.119,.63,.012,.38,.143,'glass',omit='lr'.replace('r' if a==x2 else 'l',''))
        q(a+(.054 if a==x2 else -.054),y+.119,.754,.119,.465,.023,'tan','panel')
        for p in (-.067,.067):q(a+(.044 if a==x2 else -.044),y+.119+p,.63,.016,.013,.145,'trim',omit='td')
    # Sun-faded inspection panel with a raised lip, strap hinges and handle
    a=x-.135*mirror;b=y1+.248 if mirror==1 else y1+.212
    q(a,b,deck+.009,.478,.324,.019,'metal',omit='d')
    q(a,b,deck+.022,.471,.32,.016,'zinc','hatch',omit='d')
    for i in [-1,1]:q(a+.12*i,b+.144,deck+.036,.053,.022,.019,'metal',omit='d')
    route([(a-.035,b-.115,deck+.028),(a-.035,b-.115,deck+.06),(a+.035,b-.115,deck+.06),(a+.035,b-.115,deck+.028)],.007,'metal')
    q(x+.352*mirror,y,deck+.004,.19,d-.046,.01,'khaki','stripe',omit='d')
    # Perforated cable tray and split service runs.
    tx=x+.145*mirror
    q(tx,y,deck+.018,.079,d-.032,.03,'zinc','vent',omit='d')
    for sgn in (-1,1):
        q(tx+sgn*.037,y,deck+.034,.009,d-.028,.018,'trim',omit='d')
    for i in range(4):
        q(tx,y1+.083+i*(d-.167)/3,deck+.046,.088,.016,.013,'metal',omit='d')
    compressor(x-.133*mirror,y2-.200,deck)
    # Routed power and refrigerant conduits in saddles, with a utility box
    # on the deeper module. The other equipment pad is kept open.
    for i in [0,1]:
        a=x-.451*mirror+.029*i*mirror
        route([(x-.226*mirror,y2-.165-.061*i,deck+.078),
               (a,y2-.165-.061*i,deck+.078),(a,y2-.227-.06*i,deck+.022),
               (a,y1+.069+i*.028,deck+.022),
               (x-.124*mirror,y1+.069+i*.028,deck+.022)],.0095,'metal' if i else 'zinc')
    for h in (.172,.411):
        q(x-.435*mirror,y1+h,deck+.036,.083,.02,.018,'khaki',omit='d')
    if mirror==1:
        q(x-.195,y1+.528,deck+.05,.326,.138,.105,'tan','ac',front='vent',omit='d')
        for dx in [-.117,.117]:q(x-.195+dx,y1+.528,deck+.11,.017,.144,.017,'zinc',omit='d')
        route([(x-.04,y1+.522,deck+.06),(x+.091,y1+.522,deck+.06),(x+.091,y1+.78,deck+.06)],.013,'metal')
    # Bolt caps set along both front corner extrusions.
    for end in (x1,x2):
        for dz in [.204,.815]:
            rod((end,y1-.029,dz),(end,y1-.039,dz),.013,'iron',5,caps='zinc')
    route([(tx,y2-.09,deck+.054),(tx,y2+.069,deck+.054),(tx,y2+.069,deck-.21),(tx,y2+.02,deck-.21)],.015,'metal')
    for b in [y2-.014]:
        for a in [x1+.055,x,x2-.055]:rod((a,b,deck+.02),(a,b,deck+.156),.009,'metal')
        for dz in (.089,.155):
            rod((x1+.045,b,deck+dz),(x2-.045,b,deck+dz),.009,'metal')
    a=x1 if mirror==1 else x2
    for b in (y2-.04,y2-.35):rod((a,b,deck+.01),(a,b,deck+.154),.009,'metal')
    for dz in (.089,.154):rod((a,y2-.014,deck+dz),(a,y2-.36,deck+dz),.009,'metal')
    if mirror<0:
        b=y1+.197
        for s in [-1,1]:
            t=b+s*.093
            route([(a,t,.135),(a+.067,t,.135),(a+.067,t,deck+.089),(a+.049,t,deck+.129),(a-.02,t,deck+.13),(a-.034,t,deck+.045)],.011,'metal')
            rod((a,t,.80),(a+.068,t,.80),.01,'iron')
        for i in range(10):
            rod((a+.067,b-.093,.15+.095*i),(a+.067,b+.093,.15+.095*i),.011,'zinc')
barracks(-1.01,.08,.22,1.296,1.016,1)
barracks(.144,1.231,.519,1.29,.98,-1)
log('quarters')

# Stretched canopy. The warp of the cloth changes across both spans.
ax=-1.024;ay=-.167
aw=.735;ad=.652
def cloth(u,v):
    x=ax+(u-.5)*aw
    y=ay+(v-.5)*ad
    z=1.042+.074*(1-abs(u-.5)*2)-.054*sin(v*pi)-.032*sin(u*tau)**2
    z+=.007*cos(6*pi*u+v*2)+.005*sin(7*pi*v+2*u)
    return V((x+.022*(1-2*u)*sin(v*pi),y+.021*(1-2*v)*sin(u*pi),z))
for i in range(10):
    for j in range(10):
        corners=[((i+a)/10,(j+b)/10) for a,b in UV]
        poly([cloth(u,v) for u,v in corners],'sail',corners)
for i in [0,1]:
    for j in range(10):
        for ends in [[(i,j/10),(i,(j+1)/10)],[(j/10,i),((j+1)/10,i)]]:
            p,t=[cloth(*e) for e in ends];offset=V((0,0,.033))
            poly([p-offset,t-offset,t,p],'khaki')
    x=ax+aw*(i-.5)
    for j in [0,1]:
        y=ay+ad*(j-.5)
        
        q(x,y,.532,.029,.029,.996,'metal')
        q(x,y,.080,.057,.057,.097,'khaki',omit='d')
        rod((x,y,.847),(x+(.14 if i==0 else -.14),y,1.014),.012,'metal')
    rod((x,ay-ad*.5,.976),(x,ay+ad*.5,.976),.012,'metal')
    for tie in (.19,.5,.81):
        pt=cloth(i,tie)
        rod(pt,(x,pt.y,.965),.0065,'rope',3)
        rod((x,pt.y-.012,.976),(x,pt.y+.012,.976),.016,'khaki',4)
for y in [ay-ad*.5,.16]:
    rod((ax-aw/2,y,1.018),(ax+aw/2,y,1.018),.015,'metal')
    route([(ax-aw/2,y,1.019),(ax,y,1.073),(ax+aw/2,y,1.019)],.011,'metal')
route([cloth(.5,j/8)-V((0,0,.022)) for j in range(9)],.012,'metal')
# Dining benches and a two-level equipment rack under cover.
def bench(x,y,z,l):
    q(x,y,z,l,.102,.03,'timber',omit='d')
    for i in [-1,1]:
        q(x+i*l*.37,y,(F+z)/2,.03,.082,z-F,'metal',omit='td')
bench(-1.037,-.396,.177,.495)
bench(-1.034,-.19,.173,.486)
for z in [.127,.31]:
    q(-1.026,.057,z,.596,.176,.026,'metal')
    for i in range(3):
        q(-1.222+i*.197,.055,z+.087,.155,.153,.152,'kit','drab',omit='d')
for x in [-1.318,-.738]:
    for y in [-.026,.139]:q(x,y,.233,.018,.017,.39,'iron',omit='d')
log('shade')


# Dirt lane. A return on the earth bank closes its far end.
def bank(x1,y1,x2,y2,width,height,rows):
    axis=V((x2-x1,y2-y1,0));across=V((-axis.y,axis.x,0)).normalized()
    grid=[]
    for j in range(rows+1):
        t=j/rows
        row=[]
        for i,(a,h) in enumerate([(-.5,0),(-.34,.43),(-.126,.94),(.064,1.0),(.311,.57),(.5,0)]):
            u=uniform(-.025,.025) if 0<j<rows else 0
            v=uniform(-.054,.054)
            hi=h*min(1,j*.52,(rows-j)*.54)
            row.append(V((x1,y1,.026))+axis*(t+u)+across*((a+v)*width)+V((0,0,hi*height*uniform(.9,1.1))))
        grid.append(row)
    for j in range(rows):
        for i in range(5):
            p=[grid[j+a][i+b] for a,b in UV]
            poly(p,'earth',[((j+a)/rows,(i+b)/5) for a,b in UV])
bank(1.266,-.797,1.266,.48,.357,.278,18)
bank(1.432,.319,.518,.319,.323,.348,13)
def rock(x,y,z,l,w,h,k):
    a=uniform(0,tau)
    pts=[V((x+l*cos(a+t*tau/5),y+w*sin(a+t*tau/5),z+uniform(-.012,.005))) for t in range(5)]
    tip=V((x+l*uniform(-.51,.51),y+w*uniform(-.51,.51),z+h))
    for i in range(5):
        poly([pts[i],pts[(i+1)%5],tip],k)
for i in range(21):
    a=uniform(.012,.04)
    rock(uniform(1.039,1.16),uniform(-.796,.044),F,a,a*.7,a*.6,rng.choice(['stone','earth','mud']))
for x in [.659,.871,1.083]:
    y=.091
    q(x,y,F+.018,.183,.105,.036,'beam',omit='d')
    for a in (-.058,.058):q(x+a,y,.199,.015,.02,.322,'beam',omit='d')
    q(x,y-.018,.267,.156,.018,.198,'beam',front='target',omit='b')
def sandbag(x,y,z,a=0):
    # Pinched ends, flat compressed top and bottom
    outline=[(-.41,-.5),(.41,-.5),(.5,-.27),(.5,.27),(.41,.5),(-.41,.5),(-.5,.27),(-.5,-.27)]
    rings=[]
    for dz,p in [(-.036,.86),(.008,1),(.041,.81)]:
        rings.append([(x+(.174*i*cos(a)-.105*j*sin(a))*p,y+(.174*i*sin(a)+.105*j*cos(a))*p,z+dz+uniform(-.005,.005)) for i,j in outline])
    for i in range(8):
        j=(i+1)%8
        for m in range(2):
            poly([rings[m][i],rings[m][j],rings[m+1][j],rings[m+1][i]],'sand')
    poly(rings[-1],'sand',[(u+.5,v+.5) for u,v in outline])
for j in range(3):
    n=4-j%2
    for i in range(n):
        sandbag(.924+(i-(n-1)*.5)*.173,-.79+(.056 if i in (0,n-1) else 0),.063+.059*j,uniform(-.12,.12))
    if j<2:
        sandbag(1.21,-.618,.063+.059*j,pi/2)
        sandbag(.641,-.621,.063+.059*j,pi/2)
log('lane')

# Hurdles, traverse ladder, low knotted crawl net and plank.
for x,y in [(-.157,-.351),(-.204,-.69)]:
    for dx in (-.157,.157):
        q(x+dx,y,.151,.041,.045,.234,'beam',omit='d')
        q(x+dx,y,.053,.064,.138,.038,'khaki',omit='d')
    for z in [.107,.21]:
        q(x,y-.028,z,.366,.021,.10,'timber',omit='b')
        for sign in [-1,1]:
            rod((x+.152*sign,y-.038,z),(x+.152*sign,y-.047,z),.01,'metal',4,caps=True)
for y in [-.212,-.896]:
    q(.384,y,.065,.229,.094,.062,'beam',omit='d')
    q(.384,y,.134,.082,.079,.137,'timber',omit='td')
    q(.384,y,.191,.097,.107,.031,'metal',omit='td')
q(.384,-.555,.238,.089,.916,.067,'timber')
for x in (-1.186,-.511):
    for y in (-.798,-.55):
        q(x,y,.343,.045,.045,.618,'timber',top='beam',omit='d')
        q(x,y,.087,.062,.062,.106,'metal',omit='d')
        rod((x,y,.442),(x+(.146 if x<-1 else -.146),y,.607),.019,'beam')
        q(x,y,.606,.056,.056,.08,'metal')
    for i in range(1,6):
        z=.047+i*.092
        rod((x,-.798,z),(x,-.55,z),.013,'metal',5)
for y in (-.798,-.55):
    q(-.849,y,.626,.749,.043,.06,'timber')
for i in range(8):
    x=-1.168+i*.091
    rod((x,-.822,.605),(x,-.527,.605),.015,'metal',5,caps=True)
def netpoint(u,v):
    return (-1.084+.723*u,-1.246+.342*v,.190-.037*sin(pi*u)-.024*sin(pi*v)+.007*sin(11*u+4*v))
for u in (0,.5,1):
    for v in (0,1):
        x,y,z=netpoint(u,v)
        rod((x,y,F),(x,y,z+.041),.022,'timber',5,caps='beam')
for i in range(14):
    route([netpoint(i/13,j/3) for j in range(4)],.0048 if i in [0,13] else .0035,'rope',3)
for j in range(7):
    route([netpoint(i/4,j/6) for i in range(5)],.005 if j in [0,6] else .0036,'rope',3)
log('obstacles')

# Foldable welded basket revetments. Each cell gets a stitched UV perimeter.
def cell(x,y,w,d,h):
    top=F+h
    q(x,y,F+h*.5,w,d,h,'gabion','gravel',omit='d')
    for s in [-1,1]:
        q(x,y+s*d*.493,top,.999*w,.008,.018,'zinc',omit='bd')
        q(x+s*w*.493,y,top,.008,.999*d,.018,'zinc',omit='ld')
        for a in [-1,1]:
            rod((x+s*w*.491,y+a*d*.49,F),(x+s*w*.491,y+a*d*.49,top+.013),.0067,'metal',3)
for a in [-1,1]:
    for b in [-1,1]:
        for i,j in ([(0,0),(1,0),(0,1)] if b<0 else [(0,0),(1,0)]):
            # The rear row is shallow enough to clear the service lane.
            cell((1.357-i*.268)*a,((1.355-j*.272) if b<0 else 1.399)*b,.267,.27 if b<0 else .172,.354+uniform(-.014,.014))

def meshfill(p1,p2,z1,z2,step,diam,k):
    start=V((*p1,z1));end=V((*p2,z1))
    span=end-start;l=span.length;axis=span/l
    up=V((0,0,1));h=z2-z1
    for slope in [-1,1]:
        for i in range(-math.ceil(h/step),math.ceil(l/step)+1):
            a=i*step
            y0=max(0,-a);y1=min(h,l-a)
            if y1-y0<.003:continue
            def at(t):return start+(a+t)*axis+up*(t if slope==1 else h-t)
            strip(at(y0),at(y1),(axis-up*slope)*diam*.7071,k)
def fence(p1,p2,n):
    z=F+.349
    axis=V(p2)-V(p1)
    for i in range(n+1):
        x,y=V(p1)+axis*(i/n)
        q(x,y,.218,.026,.026,.365,'metal',top='zinc',omit='d')
    for a in (F+.045,z-.021):
        rod((*p1,a),(*p2,a),.0092,'metal')
    meshfill(p1,p2,F+.045,z-.021,.038,.00196,'metal')
for sgn in [-1,1]:
    fence((sgn*1.421,-.961),(sgn*1.421,1.323),6)
    fence((sgn*.293,-1.415),(sgn*.964,-1.415),2)
fence((-.962,1.443),(.962,1.443),5)
for sign in [-1,1]:
    x=.305*sign
    q(x,-1.415,.271,.062,.062,.474,'tan',omit='d')
    q(x,-1.415,.50,.073,.073,.046,'metal','zinc')
    q(x,-1.415,.084,.09,.09,.10,'stone',omit='d')
    for z in [.181,.442]:
        q(x,-1.415,z,.073,.073,.025,'metal',omit='lr')
    rod((x,-1.447,.344),(x,-1.462,.344),.014,'iron',5,caps='metal')
log('perimeter')
for sign,B in zip([-1,1],leaves):
    x=sign*.14;y=-1.415
    for i in [-1,1]:
        q(x+.122*i,y,.247,.022,.032,.4,'metal')
    for z in [.061,.421]:
        q(x,y,z,.257,.037,.038,'metal')
    meshfill((x-.117,y),(x+.117,y),.078,.409,.031,.00242,'zinc')
    rod((x+.113*sign,y-.014,.076),(x-.113*sign,y-.014,.41),.009,'metal')
    q(x,y-.013,.106,.237,.019,.053,'khaki')
    for z in (.117,.369):cylinder(sign*.275,y,z,.021,.061,'iron',6)
    q(.033*sign,y-.023,.251,.061,.032,.046,'iron')
    for a in [-1,1]:
        rod((x+a*.083,y-.022,.106),(x+a*.083,y-.03,.106),.009,'iron',5,caps='zinc')
    q(.032*sign,y-.045,.25,.041,.015,.017,'zinc')
    log('gate')
B=base


# Wire-tied tensioners and the keep plate at each gate jamb.
for sign in [-1,1]:
    for z in [.139,.386]:
        rod((.305*sign,-1.448,z),(.276*sign,-1.44,z),.012,'metal')
# Water reservoir, hose and skid. Service gear sits outside the walking path.
tx,ty=-1.225,.431
q(tx,ty,.083,.321,.355,.098,'khaki','metal',omit='d')
cylinder(tx,ty,.374,.155,.498,'tank',14,'drab',True)
for z in (.167,.546):cylinder(tx,ty,z,.159,.026,'metal',14)
cylinder(tx,ty,.636,.061,.024,'zinc',10)
cylinder(tx,ty,.65,.045,.011,'iron',10)
route([(tx,ty-.14,.435),(tx,ty-.182,.435),(tx,ty-.187,.118),(-1.001,ty-.187,.118)],.013,'metal')
def case(x,y,z,w,d,h,a=0,k='kit'):
    q(x,y,z+h*.48,w,d,h*.96,k,rot=(0,0,a),omit='d')
    q(x,y,z+.965*h,w+.009,d+.009,h*.14,'drab' if k=='kit' else 'khaki',k,rot=(0,0,a),omit='d')
    for side in [-1,1]:
        xx=x+side*w*.302*cos(a);yy=y+side*w*.302*sin(a)
        q(xx,yy,z+.522*h,.018,d+.014,h*1.06,'khaki' if k=='kit' else 'metal',rot=(0,0,a),omit='d')
case(-.527,.054,F,.195,.229,.148)
case(-.527,.065,F+.154,.187,.203,.14,-.08)
case(-.541,-.134,F,.183,.136,.141,.045,'tan')

case(1.115,-1.088,F,.18,.171,.133,-.15)
case(.899,-1.099,F,.194,.141,.129,.11,'tan')
case(.901,-1.098,.167,.173,.133,.121,.042)
# Junction cabinet at the inside elbow, a conduit to the quarters.
q(.037,.162,.178,.18,.106,.284,'drab',front='jerry',omit='d')
q(.037,.162,.322,.205,.117,.027,'khaki','drab',omit='d')
route([(-.009,.136,.335),(-.009,.136,.39),(.101,.136,.39),(.101,.161,.118),(.101,.408,.118),(.22,.408,.118),(.22,.516,.18)],.012,'metal')
# Double floodlight on a telescoping stem
fx,fy=1.341,-.89
q(fx,fy,.106,.124,.125,.144,'stone','metal',omit='d')
cylinder(fx,fy,.355,.028,.453,'metal',6)
cylinder(fx,fy,.746,.019,.638,'metal',6)
for z in [.246,.544,.985]:cylinder(fx,fy,z,.032,.035,'iron',6)
rod((fx-.105,fy,1.006),(fx+.079,fy,1.006),.016,'metal')
for i in (-1,1):
    x=fx-.017+i*.072
    q(x,fy,1.08,.129,.076,.103,'iron',rot=(-.34,0,-.21))
    q(x-.008,fy-.039,1.066,.109,.017,.072,'zinc',front='lamp',rot=(-.34,0,-.21))
    q(x-.009,fy-.047,1.122,.129,.056,.014,'metal',rot=(-.34,0,-.21))
log('equipment')

# Tapered radio tower and its service harness.
B=mast
mx,my=-1.231,1.066
q(mx,my,.092,.31,.326,.116,'stone','khaki',omit='d')
def leg(i,z):
    r=.108-.047*z
    return V((mx+[-1,1,1,-1][i%4]*r,my+[-1,-1,1,1][i%4]*r,z))
levels=[.142,.447,.751,1.02,1.251,1.448,1.61,1.749]
for i in range(4):
    p=leg(i,.14)
    q(p.x,p.y,.188,.056,.058,.095,'iron')
    rod(p,leg(i,1.75),.015,'metal',5,.009)
    for j,z in enumerate(levels):
        rod(leg(i,z),leg(i+1,z),.008,'metal')
        if j:
            rod(leg(i,levels[j-1]),leg(i+1,z),.0077,'metal',3)
            if j<6:rod(leg(i+1,levels[j-1]),leg(i,z),.0062,'metal',3)
cylinder(mx,my,1.745,.058,.037,'iron',8)
for z,r,h in [(1.827,.019,.163),(2.03,.0067,.31),(1.912,.027,.043)]:cylinder(mx,my,z,r,h,'metal',6)
for z in [1.62,1.681]:
    rod((mx-.178,my,z),(mx+.148,my,z),.0078,'metal')
    for a in [-.14,-.075,.08,.133]:rod((mx+a,my-.052,z),(mx+a,my+.06,z),.006,'zinc',3)
q(mx-.082,my-.078,1.382,.098,.055,.311,'khaki',front='panel')
q(mx+.102,my+.014,1.32,.055,.126,.236,'tan',side='panel')
route([(mx-.089,my-.067,1.341),(mx-.07,my-.107,1.241),(mx-.042,my-.074,1.039),(mx-.051,my-.058,.14)],.0063,'black')
# Guys terminate on mounting pads and stay inside the plot.
for p in [(-1.382,.198,F),(-1.392,1.4,.402),(-.287,1.23,1.053),(-.759,.268,1.053)]:
    anchor=V(p);hook=V((mx,my,1.731))
    q(*anchor.xy,anchor.z+.025,.056,.056,.055,'metal')
    middle=anchor.lerp(hook,.52)-V((0,0,.026))
    route([anchor,middle,hook],.00355,'iron',3)
    rod(anchor.lerp(middle,.08),anchor.lerp(middle,.212),.009,'zinc')
log('radio')

# Construction state. Bolted scaffold towers, cross braces, toe boards,
# unfinished end sheets, loose insulation panels and the raised floor.
B=build
q(0,0,.017,3,3,.034,'mud','yard')
for x,y,w,d in [(-.468,.762,1.108,1.091),(.68,.89,1.095,.789)]:
    q(x,y,.071,w,d,.075,'khaki','roof',omit='d')
    for i in [-1,1]:
        for j in [-1,1]:
            q(x+i*w*.487,y+j*d*.484,.516,.044,.044,.851,'metal','zinc',omit='d')
        q(x,y+i*d*.482,.933,w,.041,.048,'zinc')
        q(x+i*w*.487,y,.933,.046,d,.048,'zinc')
    for i in range(3 if x<0 else 2):
        q(x+(i-1)*.347,y+d*.49,.509,.343,.034,.81,'front',omit='d')
    q(x-w*.487,y+.106,.511,.036,d*.662,.809,'end',omit='d')
    if x<0:
        q(x-.295,y-d*.481,.495,.461,.033,.78,'front',omit='d')
        for offset in [-.303,0,.303]:q(x+offset,y,.925,.036,d,.038,'metal')
def staging(x,y,l,ex,ey,n):
    def pos(a,b,z):return (x+ex*a-ey*b,y+ex*b+ey*a,z)
    for i in range(n+1):
        a=l*i/n
        for b in [0,.208]:
            rod(pos(a,b,F),pos(a,b,1.196),.0144,'metal',5,caps=True)
            q(*pos(a,b,.057),.077,.073,.046,'khaki',omit='d')
        for z in [.423,.862,1.12]:
            rod(pos(a,-.026,z),pos(a,.226,z),.014,'zinc')
        if i:
            for z in [.12,.528]:
                for s in [0,1]:
                    rod(pos(a-l/n,0,z+s*.365),pos(a,0,z+(1-s)*.365),.0094,'metal',3)
    for z in [.152,.51,1.021,1.166]:
        rod(pos(0,0,z),pos(l,0,z),.0125,'zinc')
    for z in [.458,.891]:
        for b in [.052,.157]:
            q(*pos(l/2,b,z),l+.067,.098,.034,'beam','timber',rot=(0,0,atan2(ey,ex)))
staging(-1.092,-.113,1.267,1,0,3)
staging(.138,.188,1.218,1,0,3)
staging(-1.391,1.285,1.313,0,-1,3)
for x in [.367,.54]:
    rod((x,-.347,F),(x,.177,1.07),.014,'metal')
for i in range(10):
    f=(i+.38)/10
    rod((.356,-.347+.524*f,F+1.036*f),(.552,-.347+.524*f,F+1.036*f),.011,'zinc')
for i in range(4):
    q(-.702,-.793,.06+.05*i,.575,.791,.047,'khaki','panel',rot=(0,0,uniform(-.15,.15)),omit='d')
for i in range(6):
    q(.849,-.932+i*.077,.066,.887,.067,.057,'metal','zinc',rot=(0,0,.03))
case(.067,-.932,F,.244,.221,.232)
case(1.043,-.189,F,.23,.193,.172,.14)
log('frame')

# Destruction state. Torn concertina sheets, fallen mast, spill from the
# baskets and several subdued mineral piles instead of a second building.
B=ruin
q(0,0,.017,3,3,.034,'mud','yard')
def heap(x,y,sx,sy,h):
    bands=[]
    for r,z in [(1,.025),(.637,h*.68),(.26,h)]:
        bands.append([(x+sx*r*cos(i*tau/13)*uniform(.86,1.08),
                       y+sy*r*sin(i*tau/13)*uniform(.88,1.03),z*uniform(.72,1.09)) for i in range(13)])
    for j in range(2):
        for i in range(13):
            a=(i+1)%13
            poly([bands[j][i],bands[j][a],bands[j+1][a],bands[j+1][i]],'gravel')
    poly(bands[-1],'gravel',[(.5+.5*cos(tau*i/13),.5+.5*sin(tau*i/13)) for i in range(13)])
heap(-.386,.51,.95,.801,.271)
heap(.791,.725,.633,.553,.211)
heap(-.725,-.595,.612,.741,.17)
heap(.624,-.606,.641,.705,.134)
def crushed(x,y,z,l,w,a,h):
    def pt(i,b):
        s=i/16
        ax=l*(s-.5)+b*.053*sin(s*4);ay=w*(b-.5)
        return (x+ax*cos(a)-ay*sin(a),y+ax*sin(a)+ay*cos(a),
                z+h*sin(pi*s)+.029*sin(6*s+2*b)+.019*(i%2)+.041*b)
    for i in range(16):
        poly([pt(i+r,b) for r,b in UV],'wreck',[((i+r)/16,b) for r,b in UV])
        if i%4==0:
            rod(pt(i,0),pt(i,1),.014,'rib')
    for b in [0,1]:
        route([pt(i,b) for i in range(0,17,4)],.014,'khaki')
crushed(-.433,.542,.166,1.119,.625,.237,.118)
crushed(.796,.671,.142,.935,.439,-.39,.101)
crushed(.471,-.445,.076,.874,.377,.638,.089)
crushed(-.864,-.428,.115,.656,.353,-1.29,.068)
for x,y,z,w,d,a in [(-.876,.987,.158,.726,.381,.22),(.088,.751,.209,.623,.482,-.39),
                    (.862,.156,.155,.461,.365,.624),(.767,-.979,.131,.523,.319,-.553),
                    (-.358,.154,.181,.863,.281,-.236),(-.889,-.978,.121,.427,.229,.728)]:
    q(x,y,z,w,d,.057,'khaki',rng.choice(['hatch','wreck','vent']),rot=(.198,.223,a))
q(.067,.616,.29,.303,.257,.115,'vent','fan',rot=(.133,-.115,.271))
# The fallen radio lattice buckles in two places.
def fall(i,j):
    a=i/7;t=j*tau/3
    return (-1.267+a*1.452+.049*cos(t),.519-1.547*a+.194*sin(a*5)+.072*cos(t),.227+.048*cos(3*a)+(.098-.047*a)*sin(t))
for i in range(7):
    for j in range(3):
        rod(fall(i,j),fall(i+1,j),.012,'metal')
        rod(fall(i,j),fall(i+1,j+1),.009,'metal',3)
        rod(fall(i,j),fall(i,j+1),.007,'metal',3)
rod(fall(7,1),(.746,-1.36,.045),.007,'metal')
for i in range(76):
    x,y=uniform(-1.347,1.347),uniform(-1.338,1.338)
    a=uniform(.027,.111)
    rock(x,y,.034,a*1.19,a*.744,a*.74,rng.choice(['mud','stone','gravel','khaki']))
for i in range(15):
    x,y=uniform(-1.205,1.206),uniform(-1.23,1.21)
    q(x,y,.068,uniform(.109,.422),uniform(.042,.105),.052,rng.choice(['tan','khaki','iron','beam']),rot=(0,.154,uniform(-2,2)))
# Snapped rails, separated shutters and dislodged earth baskets.
for x,y,z,l,a in [(-.78,.086,.172,.96,.365),(-.362,-.151,.141,.725,-.568),
                  (.429,.783,.223,.837,-.54),(.823,.013,.14,.959,1.931),
                  (-.374,-.62,.108,.504,.447)]:
    q(x,y,z,l,.054,.059,'iron','metal',rot=(.232,-.21,a))
    q(x+.05,y+.05,z+.01,l,.026,.04,'khaki','trim',rot=(0,-.199,a+.122))
for x,y,z,a in [(-1.219,-1.116,.116,-.433),(1.146,.979,.136,-.331),
                (.213,-.708,.111,.622),(-1.162,.672,.104,.512)]:
    q(x,y,z,.275,.236,.126,'gabion','gravel',rot=(-.182,.144,a))
    for i in range(12):
        t=uniform(0,tau);r=uniform(.124,.208)
        rock(x+r*cos(t),y+r*sin(t),.055,.055,.054,uniform(.044,.109),'stone')
for i in range(20):
    x,y=uniform(-1.28,1.28),uniform(-1.151,1.181)
    q(x,y,.083,uniform(.09,.246),uniform(.035,.111),.046,rng.choice(['wreck','beam','iron','stone']),rot=(.173,.284,uniform(0,pi)))
log('destruction')
print('Triangle budget',sum(b.count() for b in batches),flush=True)
for b in batches:
    verts=np.array(b.vertices)
    print(b.name,verts.min(axis=0),verts.max(axis=0),flush=True)


assert 8000<=sum(b.count() for b in batches)<=16000
for batch in batches:
    a=np.array(batch.vertices)
    assert np.abs(a[:,:2]).max()<=1.5 and a[:,2].min()>=0
    assert a[:,2].max()<={ruin:.4,build:1.22,mast:2.2}.get(batch,1.8)

# Raw data are serialized in atlas coordinates. Encode the relief without a
# lossy colour transform to preserve tangent space vectors on narrow ribs.
def png(arr):
    raw=(np.clip(arr[::-1]*255+.5,0,255)).astype('uint8')
    def chunk(key,data):
        return struct.pack('>I',len(data))+key+data+struct.pack('>I',zlib.crc32(key+data))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',arr.shape[1],arr.shape[0],8,2,0,0,0))+
            chunk(b'IDAT',zlib.compress(b''.join(b'\0'+a.tobytes() for a in raw),6))+chunk(b'IEND',b''))
def materials():
    imgs=[];normal_data=None
    for key,data in zip(['Groundwork','Dryness','Relief'],bake_atlas()):
        path=HERE/('.tg_'+key+'.png')
        buffer=png(data)
        if key=='Relief':normal_data=buffer
        path.write_bytes(buffer)
        try:
            im=bpy.data.images.load(str(path),check_existing=False)
            im.name=key;im.colorspace_settings.name='sRGB' if key=='Groundwork' else 'Non-Color'
            im.pack();imgs.append(im)
        finally:
            path.unlink(missing_ok=True)
    mats={}
    for key in dict.fromkeys(item[3] for item in patch.values()):
        m=bpy.data.materials.new(key)
        mats[key]=m
        m.use_nodes=True;m.use_backface_culling=False
        nodes=m.node_tree.nodes;connect=m.node_tree.links.new
        bs=nodes.get('Principled BSDF')
        tex=[]
        for i,img in enumerate(imgs):
            t=nodes.new('ShaderNodeTexImage')
            t.image=img;t.location=(-900,390-i*340)
            tex.append(t.outputs['Color'])
        connect(tex[0],bs.inputs['Base Color'])
        separate=nodes.new('ShaderNodeSeparateColor');separate.location=(-520,20)
        connect(tex[1],separate.inputs[0])
        connect(separate.outputs['Green'],bs.inputs['Roughness'])
        connect(separate.outputs['Blue'],bs.inputs['Metallic'])
        normal=nodes.new('ShaderNodeNormalMap')
        normal.location=(-490,-330)
        connect(tex[2],normal.inputs['Color'])
        connect(normal.outputs[0],bs.inputs['Normal'])
    return mats,normal_data
def readfile():
    data=FILE.read_bytes()
    assert data[:4]==b'glTF' and len(data)==struct.unpack_from('<I',data,8)[0]
    n=struct.unpack_from('<I',data,12)[0]
    return json.loads(data[20:20+n]),data[28+n:]
def pack_relief(normal_data):
    doc,blob=readfile()
    ids={doc['textures'][m['normalTexture']['index']]['source'] for m in doc['materials']}
    assert len(ids)==1 and len(doc['images'])==3
    # All six materials sample the same packed atlas. Collapse duplicate
    # sampler/source references emitted by the stock exporter.
    unique=[]
    for m in doc['materials']:
        pbr=m['pbrMetallicRoughness']
        for tex,key in [(m['normalTexture'],'Normal'),(pbr['baseColorTexture'],'BaseColor'),
                        (pbr['metallicRoughnessTexture'],'Roughness')]:
            t=doc['textures'][tex['index']]
            if t not in unique:unique.append(t)
            tex['index']=unique.index(t)
            doc['images'][t['source']]['name']='TrainingGround_'+key
    doc['textures']=unique
    assert len(unique)==3
    img=doc['images'][ids.pop()]
    img['mimeType']='image/png'
    view=doc['bufferViews'][img['bufferView']]
    start=view['byteOffset'];end=start+view['byteLength']
    def padded(data,fill=b'\x00'):return data+fill*((-len(data))%4)
    buf=padded(normal_data)
    end=(end+3)//4*4
    delta=len(buf)-(end-start)
    blob=blob[:start]+buf+blob[end:]
    for v in doc['bufferViews']:
        if v['byteOffset']>=end:v['byteOffset']+=delta
    view['byteLength']=len(normal_data)
    doc['buffers'][0]['byteLength']=len(blob)
    meta=padded(json.dumps(doc,separators=(',',':')).encode(),b' ')
    data=struct.pack('<4sIII4s',b'glTF',2,28+len(meta)+len(blob),len(meta),b'JSON')+meta+struct.pack('<I4s',len(blob),b'BIN\x00')+blob
    FILE.write_bytes(data)
    print('Packed GLB bytes',len(data),flush=True)
    assert len(data)<5_000_000
def export():
    mats,norm=materials()
    root=bpy.data.objects.new('TrainingGround',None)
    sc.collection.objects.link(root)
    for b in batches:b.make(root,mats)
    bpy.ops.export_scene.gltf(filepath=str(FILE),export_format='GLB',export_image_format='JPEG',
        export_image_quality=93,export_jpeg_quality=93,export_yup=True,export_apply=True,
        export_cameras=False,export_lights=False,export_animations=False,export_materials='EXPORT',
        export_texcoords=True,export_normals=True,export_tangents=False,use_selection=False,
        use_visible=False,use_renderable=False,export_unused_images=False)
    pack_relief(norm)
def verify():
    global sc
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=str(FILE))
    bpy.context.view_layer.update()
    doc,bin_data=readfile()
    print('FRESH IMPORT',FILE.name)
    assert not any(doc.get(k) for k in ['animations','cameras','skins','lights'])
    assert all('uri' not in im for im in doc['images'])
    print([(im['name'],im['mimeType'],doc['bufferViews'][im['bufferView']]['byteLength']) for im in doc['images']])
    assert len(sc.objects)==7
    names={m.name for m in bpy.data.materials if m.users}
    print('Materials',sorted(names))
    assert names=={p[3] for p in patch.values()}
    assert len(names)<=6
    for im in bpy.data.images:
        if im.type=='IMAGE' and im.users:print('Image',im.name,tuple(im.size))
    total=0;coords=[]
    for obj in sc.objects:
        parent=obj.parent.name if obj.parent else None
        print(obj.name,'parent',parent,'origin',tuple(round(v,5) for v in obj.location))
        if obj.type=='EMPTY':
            assert obj.name=='TrainingGround' and not parent and obj.location.length<1e-6
            continue
        assert parent=='TrainingGround' and len(obj.data.uv_layers)==1
        tc=len(obj.data.loop_triangles)
        total+=tc
        c=np.asarray([obj.matrix_world@v.co for v in obj.data.vertices])
        coords.append(c)
        print(' ',tc,'triangles, bounds',c.min(axis=0).round(6),c.max(axis=0).round(6))
        assert tc==next(b.count() for b in batches if b.name==obj.name)
        assert (np.abs(c[:,:2])<=1.500001).all() and c[:,2].min()>=-1.e-6
        if obj.name=='Rubble':assert c[:,2].max()<=.4
        if obj.name.startswith('Door'):assert abs(abs(obj.location.x)-.275)<1e-6 and abs(obj.location.y+1.415)<1e-6
    coords=np.concatenate(coords)
    print('TOTAL',total,'bounds',coords.min(0),coords.max(0),'dimensions',np.ptp(coords,axis=0))
    assert 8000<=total<=16000 and np.allclose(np.ptp(coords,axis=0)[:2],3)
    # Visibility, including occlusion by rails, from a vertical orthographic view.
    from mathutils.bvhtree import BVHTree
    points=[];faces=[];team=[]
    for obj in sc.objects:
        if obj.type!='MESH' or obj.name in ('Scaffold','Rubble'):continue
        first=len(points)
        points.extend([obj.matrix_world@v.co for v in obj.data.vertices])
        for p in obj.data.polygons:
            faces.append(tuple(first+i for i in p.vertices))
            team.append(obj.data.materials[p.material_index].name=='TeamColor')
    tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
    n=400;hits=0
    for j in range(n):
        for i in range(n):
            idx=tree.ray_cast(((i+.5)*3/n-1.5,(j+.5)*3/n-1.5,3),(0,0,-1))[2]
            if idx!=None:hits+=team[idx]
    print('Visible TeamColor coverage %.3f%%'%(100*hits/(n*n)))
    assert .08<hits/(n*n)<.12
    print('Import verified.',flush=True)

if not CHECK: export()
verify()


# The review renders use the actual imported GLB. The review environment is
# created only after the asset has been written and checked.
def studio():
    sc.render.engine='CYCLES'
    sc.cycles.device='CPU'
    sc.cycles.samples=5 if DRAFT else 16
    sc.cycles.max_bounces=3
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=1
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.048
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.resolution_percentage=100
    sc.render.film_transparent=False
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sky=bpy.data.worlds.new('Dry sky');sky.use_nodes=True;sc.world=sky
    env=sky.node_tree.nodes.get('Background')
    env.inputs[0].default_value=(.675,.785,.95,1)
    env.inputs[1].default_value=.57
    sun=bpy.data.lights.new('Desert noon','SUN')
    sun.energy=3.94
    sun.angle=math.radians(2.1)
    sun.color=(1,.929,.818)
    ob=bpy.data.objects.new('Sun',sun)
    sc.collection.objects.link(ob)
    ob.location=(-4.4,-4.98,7.66)
    ob.rotation_euler=(-ob.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=90,location=(0,0,-.001))
    soil=bpy.context.object;soil.name='Preview ground'
    mat=bpy.data.materials.new('Review sand')
    mat.use_nodes=True;soil.data.materials.append(mat)
    n=mat.node_tree.nodes;c=mat.node_tree.links.new
    bs=n.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.97
    coord=n.new('ShaderNodeTexCoord')
    def noise(scale,detail):
        t=n.new('ShaderNodeTexNoise')
        t.inputs['Scale'].default_value=scale
        t.inputs['Detail'].default_value=detail
        t.inputs['Roughness'].default_value=.69
        c(coord.outputs['Object'],t.inputs['Vector'])
        return t.outputs['Fac']
    def mix(a,b,f):
        node=n.new('ShaderNodeMixRGB')
        node.inputs[0].default_value=f
        c(a,node.inputs[1]);c(b,node.inputs[2])
        return node.outputs[0]
    gr=noise(164,3)
    n1=mix(noise(1.15,8),noise(24,4),.38)
    value=mix(n1,gr,.362)
    colors=n.new('ShaderNodeValToRGB')
    e=colors.color_ramp.elements
    e[0].position=.342;e[0].color=(.082,.052,.035,1)
    e[1].position=.663;e[1].color=(.395,.28,.166,1)
    c(value,colors.inputs[0]);c(colors.outputs[0],bs.inputs['Base Color'])
    bump=n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.56
    bump.inputs['Distance'].default_value=.014
    c(value,bump.inputs['Height']);c(bump.outputs[0],bs.inputs['Normal'])
    camdata=bpy.data.cameras.new('Review')
    camdata.type='ORTHO'
    camdata.clip_start=.05;camdata.clip_end=100.
    cam=bpy.data.objects.new('Review',camdata);sc.collection.objects.link(cam)
    sc.camera=cam
    return cam

def photo(cam,stage,name):
    for b in batches:
        sc.objects[b.name].hide_render=(b!=stage) if stage else b in [build,ruin]
    elev=math.radians(50);az=math.radians(29)
    view=V((sin(az)*cos(elev),-cos(az)*cos(elev),sin(elev)))
    up=V((-sin(az)*sin(elev),cos(az)*sin(elev),cos(elev)))
    cam.location=view*12+up*(.302 if stage else .461)
    cam.rotation_euler=(-view).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=4.66 if not stage else 4.69
    res=(736 if DRAFT else 1536) if not stage else (544 if DRAFT else 1056)
    sc.render.resolution_x=res;sc.render.resolution_y=round(res*(.875 if stage else 1))
    sc.render.filepath=str(HERE/name)
    bpy.ops.render.render(write_still=True)

def render():
    cam=studio()
    if '--states' not in sys.argv:photo(cam,None,'preview.png')
    if '--main' in sys.argv:return
    halves=[]
    for stage in [build,ruin]:
        name='.state-'+stage.name+'.png'
        photo(cam,stage,name)
        file=HERE/name
        im=bpy.data.images.load(str(file),check_existing=False)
        w,h=im.size
        data=np.empty(w*h*4,dtype='f')
        im.pixels.foreach_get(data)
        halves.append(data.reshape(h,w,4))
        bpy.data.images.remove(im)
        file.unlink()
    spread=bpy.data.images.new('Construction and destruction',w*2,h,alpha=False)
    spread.pixels.foreach_set(np.concatenate(halves,axis=1).ravel())
    spread.filepath_raw=str(HERE/'preview-states.png')
    spread.file_format='PNG'
    spread.save()
if '--verify-only' not in sys.argv:render()

