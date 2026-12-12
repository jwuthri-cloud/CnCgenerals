"""USA Flight Line | Blender 5.3.1
Run from this directory with blender -b --factory-startup --python build_flight-line.py
No dependencies outside Blender. All distances are in tiles, +Z is up here.
"""
import bpy, bmesh
import numpy as np
import os, math, struct, zlib, json, random, sys, tempfile, subprocess
from mathutils import Vector, Matrix
from math import sin, cos, pi, sqrt, atan2, radians, exp
from pathlib import Path

OUT=Path(__file__).resolve().parent
os.chdir(OUT)
GLB=OUT/'flight-line.glb'
SCRIPT=Path(__file__).resolve()
PADS=[(-1.22,-.90,.04),(0,-.90,.04),(1.22,-.90,.04)]
CEN=(1.302,1.226,1.944)
PARTS=['Base','Radar','Scaffold','Rubble']
MATS=['Paint','TeamColor','Dark','Metal','Olive','Glass']
S=2048
rand=np.random.default_rng(418)
rng=random.Random(2085)
def report(*a): print(*a,flush=True)
def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)

# One UV atlas. Each entry has a six-pixel gutter. Repeated prefab components
# share charts. Large surfaces get dedicated parametric charts in tile space.
charts={}
def chart(name,rect,hue,style='plain',mat='Paint'):
    charts[name]=(rect,np.array(bytes_to_rgb(hue),dtype=np.float32),style,mat)
def bytes_to_rgb(hue): return list(bytes.fromhex(hue))
chart('deck',(0,0,1152,1152),'918877','deck')
chart('works',(1152,0,448,448),'968c79','works')
chart('blast',(1600,0,448,448),'887f70','blast')
for i,c in enumerate(['bca984','9a9a9a','af9b77','c1af90']):
    chart('skin'+str(i),(1152+224*i,448,224,576),c,'skin','TeamColor' if i==1 else 'Paint')
for i,(n,h,m) in enumerate([('wire','988a70','Paint'),('stone','847661','Paint'),('door','908166','Paint'),('louver','43433e','Dark')]):
    chart(n,(1152+i*224,1024,224,256),h,n,m)
for i,(n,h,m) in enumerate([('ribs','ac9876','Paint'),('drips','b39f7d','Paint'),('side','a08d6e','Paint'),('bent','77705f','Paint'),('hatch','baa98b','Paint'),('cap','ad9a7c','Paint'),('pane','3c5865','Glass'),('geo','d2cfc2','Paint')]):
    chart(n,(i%4*288,1152+i//4*288,288,288),h,n,m)
for i,(n,h,m) in enumerate([('fan','988c77','Metal'),('plank','8a785f','Paint'),('crate','62634e','Olive'),('bag','696a50','Olive'),('visor','9a9a9a','TeamColor'),('vents','96876c','Paint'),('tread','302e28','Dark'),('boards','827258','Paint')]):
    chart(n,(1152+i%4*224,1280+i//4*224,224,224),h,n,m)
# Small trims, running gear and fittings
for i,(n,h,m) in enumerate([
 ('tan','b29d79',0),('bone','c7b491',0),('khaki','978265',0),('sand','a38f70',0),
 ('rim','a59882',3),('steel','686960',3),('tin','858578',3),('iron','454643',2),
 ('black','222320',2),('gun','343530',2),('rubber','292720',2),('olive','60634c',4),
 ('web','474936',4),('dust','948572',0),('concrete','817969',0),('team','9a9a9a',1),
 ('darktan','796a52',0),('silver','aea995',3),('lamp','dad5c1',3),('linen','d0c9b3',0),
 ('grit','80735d',0),('pebble','635b4f',0),('cinder','49453a',2),('dirt','675541',0),
 ('char','35342f',2),('chalk','c0b9a8',0),('panel','a8977b',0),('ash','696455',0),
 ('foil','6e6c5f',3),('strap','877354',0),('tint','283d44',5),('tray','574e40',2)]):
    chart(n,(i%16*128,1728+i//16*160,128,160),h,'plain',MATS[m])

def clip(x): return np.clip(x,0,1)
def mix(a,b,t): return a+(b-a)*t
def band(d,w,b): return clip(.5+(w-np.abs(d))/b)
def fract(t): return t-np.floor(t)
def rep(t): return np.abs(fract(t+.5)-.5)
def noise(shape,n,m=None):
    h,w=shape
    nx=max(1,round(n))
    ny=max(1,round(m if m is not None else n*h/w))
    table=rand.standard_normal((ny+2,nx+2),dtype=np.float32)
    u=np.linspace(0,nx,w,dtype='f')[None,:]
    v=np.linspace(0,ny,h,dtype='f')[:,None]
    a=u.astype(np.int32); b=v.astype(np.int32)
    s=fract(u); t=fract(v)
    s=s*s*(3-2*s); t=t*t*(3-2*t)
    return mix(mix(table[b,a],table[b,a+1],s),mix(table[b+1,a],table[b+1,a+1],s),t)

def apron(style,x,y,c,f,n,b):
    # Bake in plan coordinates so track width and grain stay consistent across slabs.
    X=x*4-2; Y=y*4-2; dim=x.shape[1]; px=4/dim
    tone=f*6+n*4.2+b*5+noise(x.shape,6)*4
    height=f*.09+n*.09
    rough=.82+.024*f
    def stain(cx,cy,rx,ry):
        return clip(1-((X-cx)/rx)**2-((Y-cy)/ry)**2)
    def seam(d,limit=1,w=.004):
        nonlocal tone,height
        j=d+.0018*n+.001*f
        line=band(j,w,px)*limit
        chips=band(j,w+.004,px)*limit*clip(1.5*f+.65*n-1.1)
        tone+=(-49+f*9)*line-30*chips+12*band(j-w-.003,.002,px)*limit
        height-=line*.92+chips*.6
    if style=='deck':
        # Fine construction joints terminate at the pad boundaries.
        dy=Y+.9
        for i,(cx,cy,z) in enumerate(PADS):
            dx=X-cx
            dist=np.maximum(abs(dx),abs(dy))-.536
            inside=clip(.5-dist/px)
            tone+=inside*(-36+i*2.5+1.4*f+1.5*n+1.6*b)
            tone+=inside*clip(1-abs(dist)/.048)*(6+3*n)
            tone-=clip(1-abs(dist)/.068)*(4+n)
            seam(dist,w=.006)
            tone-=stain(cx+.07*i-.09,cy-.06,.41,.46)*8
            # rubber deposits on the stopping surface
            for j in [-1,1]:
                center=cx+.247*j+(i-1)*.034
                lane=X-center+.015*dy+.02*dy**2
                for offset in [0,.031]:
                    tone-=band(lane+offset,.011,.012)*clip(.65+.2*n+.14*b+.05*f)*clip((.38-abs(dy+.07))/.20)*23
            # hydraulic fluid wicking into the grain, with irregular spatter
            rnd=random.Random(800+i)
            for k in range(7):
                xc=cx+rnd.uniform(-.32,.32); yc=cy+rnd.uniform(-.39,.36)
                r=rnd.uniform(.029,.089)
                patch=clip(stain(xc,yc,r,r*.77)*1.8-.36+n*.2+f*.17)
                tone-=patch*rnd.uniform(12,32)
                rough-=patch*.27
                for q in range(7):
                    u=xc+rnd.uniform(-r,r); v=yc+rnd.uniform(-r,r)
                    radius=rnd.uniform(.003,.015)
                    splat=stain(u,v,radius,radius*.78)
                    tone-=splat*48
                    rough-=splat*.24
        for k in [-1.83,-.61,.61,1.83]:seam(X-k)
        for k in [-1.515,-.288,.32,1.048,1.755]:seam(Y-k)
        seam(dy,(np.abs(fract((X+.61)/1.22)-.5)>.44))
        # Broken, double tyre tracks, some curving from the hangar to the apron.
        for cx,cy,r,a in [(-2.09,.36,1.14,1),(-.39,-1.61,1.77,.42),(1.53,.46,1.11,.63),(.36,-1.83,1.47,.34)]:
            d=np.sqrt((X-cx)**2+(Y-cy)**2)
            strength=clip(.42+.22*b+.16*n+.12*f+noise(x.shape,14)*.14)*a
            for j in (-.084,.084):
                lane=d-r+j
                tone-=strength*(band(lane,.023,px)*22+band(lane,.015,px)*7+band(abs(lane)-.010,.002,px)*9)
        for i in range(3):
            u=X-PADS[i][0]; v=Y+1.99
            for k in [-1,1]:
                drift=u+k*.22+(i-1)*.07*v**2
                tone-=band(drift,.019,.008)*clip(.48+.25*n+.22*b+.11*f)*clip(1.23-v)*26
        # Shelter, parked equipment, barrier contact shadows
        tone-=clip((Y-.20+b*.03)*2.2)*(16+b*4)
        tone-=stain(1.302,1.26,.91,1.05)*28+stain(-1.1,.57,.59,.82)*28
        for k,l,rx,ry in [(-1.79,.60,.21,.21),(.53,.60,.24,.21),(1.55,.13,.52,.48),(-.03,.87,.38,.32),(-1.72,.06,.33,.41),(1.01,.49,.46,.19)]:
            tone-=stain(k,l,rx,ry)*28
    else:
        for i in range(1,8):
            seam(X+2-.5*i,w=.005)
            seam(Y+2-.5*i,w=.005)
        if style=='blast':
            burn=clip((Y+.42+noise(x.shape,7)*.23+n*.07)*1.5)
            tone-=burn*(46+8*n+f*4)
            tone-=stain(.6,.2,1.39,1)*24
            for j in range(11):
                u=(j*.79)%3.65-1.73
                v=.3+cos(6.6*j)
                seam(X-u-.21*(Y-v)+.05*b+.014*n,clip((.82-abs(Y-v))/.38),.006)
        else:
            tone-=stain(-.3,1.24,2,1.01)*21
            tone-=band(X+.57+.33*Y**2,.04,.02)*clip(b*.25+n*.2+.4)*18
    # Sand accumulates along the slab, partly filling joints.
    edge=2-np.maximum(abs(X),abs(Y))
    sand=clip(1-edge/.182+.12*b+.13*n+.04*f)
    col=c+tone[:,:,None]
    col=mix(col,np.array([167,141,105],dtype='f')+(n*6+f*8+b*5)[:,:,None],sand[:,:,None]*.81)
    col-=clip(1-edge/.023)[:,:,None]*15
    return col,height,rough

def paint_region(key,chart):
    (ox,oy,W,H),c,style,mat=chart
    w=W-12; h=H-12; shape=(h,w)
    x,y=np.meshgrid(np.linspace(0,1,w,dtype='f'),np.linspace(0,1,h,dtype='f'))
    f=rand.standard_normal(shape,dtype='f')
    n=noise(shape,w/4.1); b=noise(shape,w/21)
    if style in ('deck','works','blast'):
        return apron(style,x,y,c,f,n,b)
    e=np.minimum(x,1-x); g=np.minimum(y,1-y)
    d=np.minimum(e*w,g*h)
    wear=clip(1-d/6)
    chip=clip(wear*1.6+f*.24+n*.31+b*.12-1.04)
    t=f*3+n*3.4+b*3+noise(shape,4)*2.8
    t+=-wear*9+band(d-1,1.1,1)*10+chip*54
    ht=.035*f+.045*n+clip(d/2)*.4-chip*.34
    rough=.795+.02*n+.021*f
    if mat=='Dark': t*=.49
    if mat=='Metal':rough-=.16
    if mat=='Glass':rough-=.50
    def line(u,width=.006,shade=38,bevel=.47):
        nonlocal t,ht
        a=band(u,width,.004)
        t+=-shade*a+band(u-width-.005,.003,.004)*.42*shade
        ht-=a*bevel
    def bolts(u,v,r=.009):
        nonlocal t,ht
        a=np.sqrt(u*u+v*v)
        t+=-band(a,1.55*r,.004)*43+band(a,.92*r,.004)*72
        ht+=band(a,r,.004)*.89
    if style=='plain':
        t+=clip(1-y/.22+b*.12+n*.09)*(-12+5*n)
        if mat=='Paint':
            # Flecked primer, edge scuffs and windblown earth.
            t+=n*2+b*1.8+clip(1-d/19)*(clip((n+f*.67+b*.35-1.2)*2)*36-clip((-n-f*.67-b*.35-1.4)*2)*31)
    if style in ('ribs','drips','side','bent'):
        xx=x+.026*sin(4.1)*y**2 if style=='bent' else x
        a=rep(xx*(12 if style=='side' else 9))
        t+=-band(a,.117,.04)*18+band(a-.151,.025,.03)*12
        ht-=band(a,.126,.07)*.92
        line(g-.064,.008); line(e-.033,.006)
        bolts(rep(xx*9-.5)/9,g-.095,.007)
        mud=clip(1.1-y*5+.26*b+.18*n+.09*f)
        t+=(-34+n*8+f*7)*mud+noise(shape,84,4)*4
        t+=clip((b+n+f*.56-1.61)*2)*26*clip(1-y*1.1)
        t-=clip((b+f*.41-1.01)*2)*clip(1-y*1.4)*19
        if style=='drips':
            t-=clip(.8+.38*noise(shape,64,4))*clip(1-(.76-y)*1.75)*clip((.78-y)*60)*clip(1-abs(x-.5)*3)*46
        if style=='bent': t-=clip((.66-y)*2+n*.19+b*.29)*38
    if style in ('skin','visor'):
        # Raised roof seams, panel laps, washers and run-off streaks
        t+=noise(shape,94,5)*2.5+noise(shape,6,3)*3.2
        t+=-clip(1-g/.065)*19-clip(1-e/.09)*12
        a=rep(x*9)
        t+=-band(a,.11,.05)*8+band(a-.16,.04,.05)*7
        ht-=band(a,.12,.09)*.42
        line(e-.037,.007); line(g-.023,.0035)
        line(rep(y*3)/3,.0028,25)
        bolts(e-.063,rep(y*15-.5)/5,.011)
        bolts(rep(x*9-.47)/9,(g-.04)*h/w,.009)
        stain=clip(.79+.4*noise(shape,65,5)+.27*b)*clip(1-10*g)*clip(1-6*e)
        t-=stain*34
        t+=b*2.4+f*1.6+noise(shape,52,8)*2.7
        fasten=clip(1-e/.31)*clip(.7+n*.43+b*.3+f*.37)
        t-=fasten*14
        t+=clip((b+n+.47*f-1.63)*2.9)*clip(1-e/.25)*29
        t+=clip((.9*n+f*.51+b*.2-1.04)*2.6)*clip(1-g/.16)*23
        t-=clip((.59*n+b*.56+f*.37-1.03)*2.4)*clip(1-g/.16)*26
    if style=='geo':
        # Equilateral UV chart with a recessed triangular perimeter
        dd=np.minimum(y-.068,np.minimum((x-.04)*1.73-y+.068,(.96-x)*1.73-y+.068)*.5)
        t=t*.54-clip(1-dd/.048)*7-band(dd,.006,.003)*53+band(dd-.014,.003,.003)*11-clip(1-y/.28)*7
        ht=clip(dd/.009)*.33
    if style=='pane':
        t=t*.23+25*y-13+noise(shape,5,1)*3+clip(1-abs(y-.67+.22*x)*15)*7-clip(1-d/20)*17
        t+=clip(1-y*9)*n*3
        ht*=.08
    if style in ('hatch','cap','crate','door','vents'):
        line(e-.056);line(g-.042)
        line(e-.081,.004,16);line(g-.068,.004,15)
        bolts(e-.100,rep(y*5-.5)/5)
        bolts(rep(x*5-.5)/5,g-.093)
        if style in ('door','vents'):
            a=clip((e-.16)*160)*clip((y-.61)*250)*clip((.84-y)*200)
            t-=a*(16+43*band(rep(y*30),.31,.07))
            ht-=a*band(rep(y*30),.25,.1)
            t-=clip((.28-y)*3+b*.13+n*.13)*32
            line(g-.24,.007,22)
        if style=='crate':
            line(y-.79,.012)
            for z in [.21,.79]:t-=band(x-z,.037,.012)*18
        if style=='cap':
            line(x-.50,.005,23)
            t-=clip(1-d/36)*16
    if style=='fan':
        a=np.sqrt((x-.5)**2+(y-.5)**2)
        theta=np.arctan2(y-.5,x-.5)
        inner=clip((.436-a)*200)
        blade=band(rep((theta+1.8*a)*9/(2*pi)),.28,.06)
        grille=np.maximum(band(rep(a*21),.084,.08),band(rep(theta*4/pi),.021,.01))
        t+=inner*(-111+blade*29+grille*34)+band(a,.092,.009)*47
        ht-=inner*(.9-.45*grille)
        line(a-.45,.009);bolts(e-.09,g-.09,.02)
    if style=='louver':
        t+=-band(rep(y*15),.24,.05)*28+band(fract(y*15)-.39,.07,.08)*50-clip(1-d/20)*15
        ht+=fract(y*15)*1.5
        line(e-.028,.012)
    if style=='wire':
        t-=clip(.85-y*3+.23*n+.14*b)*33
        t+=noise(shape,33,4)*3
        grid=np.minimum(rep(x*7),rep(y*9))
        t-=band(grid,.055,.016)*49
        t+=band(np.minimum(rep(x*7+.023),rep(y*9+.032)),.023,.018)*57
        ht+=band(grid,.05,.02)*.89
    if style=='stone':
        t+=f*9+noise(shape,43)*16+noise(shape,76)*15
        t-=clip(1-d/16)*34
        ht+=t/55
    if style=='bag':
        for k in [.28,.72]:
            line(x-k,.012,16)
        t+=np.sin(114*(e+g)+b*2)*clip(1-g*7)*8
        t-=clip(1-d/47)*19
        line(d/w-.04,.009)
    if style in ('boards','plank'):
        t+=noise(shape,63,3)*7
        line(rep(x*4)/4,.012,36)
        bolts(rep(x*4-.21)/4,g-.08,.012)
    if style=='tread':
        t-=band(rep(y*10+.38*abs(x-.5)),.17,.12)*17
        ht-=band(rep(y*10+.38*abs(x-.5)),.17,.12)*.68
    return c+t[:,:,None],ht,rough

def savepng(path,data):
    h,w,_=data.shape
    def chunk(t,a):return struct.pack('>I',len(a))+t+a+struct.pack('>I',zlib.crc32(t+a))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(b'\x00'+row.tobytes() for row in data[::-1]),7))+chunk(b'IEND',b''))

def bake(folder):
    color=np.zeros((S,S,3),dtype=np.uint8)
    height=np.zeros((S,S),dtype='f')
    rough=np.zeros_like(height)
    for name,ch in charts.items():
        (x,y,w,h),_,_,_=ch
        c,a,r=paint_region(name,ch)
        color[y:y+h,x:x+w]=np.pad(np.clip(c,0,255).astype('B'),((6,6),(6,6),(0,0)),'edge')
        height[y:y+h,x:x+w]=np.pad(a,6,'edge')
        rough[y:y+h,x:x+w]=np.pad(r,6,'edge')
    def half(data):return data.reshape(1024,2,1024,2).mean(axis=(1,3))
    gy,gx=np.gradient(half(height))
    # OpenGL tangent convention. Quantisation suppresses noise in flat paint.
    normal=np.stack((-gx,-gy,np.full_like(gx,.85)),axis=2)
    normal/=np.linalg.norm(normal,axis=2,keepdims=True)
    normal=np.clip(np.rint(normal*63)*2+128,0,255).astype('B')
    savepng(folder/'Surface.png',color)
    savepng(folder/'Relief.png',normal)
    savepng(folder/'Roughness.png',np.repeat((clip(half(rough))*255).astype('B')[:,:,None],3,axis=2))
    imgs=[bpy.data.images.load(str(folder/(k+'.png'))) for k in ('Surface','Roughness','Relief')]
    for im in imgs[1:]: im.colorspace_settings.name='Non-Color'
    for im in imgs: im.pack()
    for mat in MATS:
        m=bpy.data.materials.new(mat)
        m.use_nodes=True
        tree=m.node_tree
        p=tree.nodes.get('Principled BSDF')
        p.inputs['Metallic'].default_value=0
        p.inputs['Specular IOR Level'].default_value=.35 if mat!='Glass' else .52
        al,roughness,norm=[tree.nodes.new('ShaderNodeTexImage') for _ in imgs]
        for i,(node,im) in enumerate(zip([al,roughness,norm],imgs)):
            node.image=im;node.location=(-800,440-345*i)
        separate=tree.nodes.new('ShaderNodeSeparateColor')
        separate.location=(-490,45)
        n=tree.nodes.new('ShaderNodeNormalMap');n.location=(-490,-260)
        tree.links.new(al.outputs[0],p.inputs['Base Color'])
        tree.links.new(roughness.outputs[0],separate.inputs[0])
        tree.links.new(separate.outputs['Green'],p.inputs['Roughness'])
        tree.links.new(norm.outputs[0],n.inputs['Color'])
        tree.links.new(n.outputs['Normal'],p.inputs['Normal'])

# Mesh drafting tools. The corner order for side charts is left-to-right,
# bottom-to-top looking at the outside. Cross sections run counterclockwise.
V=Vector
Z=V((0,0,1))
X=V((1,0,0))
Y=V((0,1,0))
parts={key:[] for key in PARTS}
part='Base'
tr=Matrix.Identity(4)
def place(pos=(0,0,0),angle=0,rx=0,ry=0):
    global tr
    tr=Matrix.Translation(pos)@Matrix.Rotation(angle,4,'Z')@Matrix.Rotation(ry,4,'Y')@Matrix.Rotation(rx,4,'X')
def count(name=None):
    return sum(len(f[0])-2 for f in parts[name or part])
def face(points,tex,uv=None):
    if not tex:return
    if uv is None:
        uv=[(0,0),(1,0),(1,1),(0,1)][:len(points)]
    parts[part].append(([tr@V(p) for p in points],tex,uv))
def side(a,b,tx):
    n=len(a)
    for i in range(n):
        j=(i+1)%n
        t=tx[i] if isinstance(tx,(list,tuple)) else tx
        face([a[i],a[j],b[j],b[i]],t)
def rect(x,y,z,w,d,b=0):
    l=x-w/2;r=x+w/2;f=y-d/2;a=y+d/2
    if b:return [(l+b,f,z),(r-b,f,z),(r,f+b,z),(r,a-b,z),(r-b,a,z),(l+b,a,z),(l,a-b,z),(l,f+b,z)]
    return [(l,f,z),(r,f,z),(r,a,z),(l,a,z)]
def cap(p,t,reverse=False):
    if not t:return
    if reverse:p=p[::-1]
    x,y,_=zip(*p)
    uv=[((u-min(x))/(max(x)-min(x)),(v-min(y))/(max(y)-min(y))) for u,v,k in p]
    face(p,t,uv)
def box(x,y,z,w,d,h,tx='tan',top='',front='',right='',b=0,bot=True):
    a=rect(x,y,z-h*.5,w,d,b);k=rect(x,y,z+h*.5,w,d,b)
    walls=[tx]*len(a)
    if front:walls[0]=front
    if right:walls[len(a)//4]=right
    side(a,k,walls)
    cap(k,top or tx)
    if bot:cap(a,tx,True)
def beam(a,b,w,t='steel',depth=None,ends=True):
    a,b=V(a),V(b);l=(b-a).normalized()
    u=(Z if abs(l.z)<.98 else Y).cross(l).normalized()
    v=l.cross(u)*(depth or w)*.5;u*=w*.5
    p=[a-u-v,a+u-v,a+u+v,a-u+v]
    q=[i+b-a for i in p]
    side(p,q,t)
    if ends:face(q,t);face(p[::-1],t)
def rod(a,b,r,tex='steel',n=8,caps=2,r2=None,top=None):
    a=V(a);b=V(b);l=(b-a).normalized()
    u=(Z if abs(l.z)<.98 else Y).cross(l).normalized()
    v=l.cross(u)
    basis=[u*cos(2*pi*i/n)+v*sin(2*pi*i/n) for i in range(n)]
    p=[a+i*r for i in basis];q=[b+i*(r2 or r) for i in basis]
    side(p,q,tex)
    uv=[(.5+.5*i.dot(u),.5+.5*i.dot(v)) for i in basis]
    if caps>=1:face(q,top or tex,uv)
    if caps>=2:face(p[::-1],tex,uv[::-1])
def cyl(x,y,z,r,h,tx='steel',n=8,caps=1,top=None,r2=None):
    rod((x,y,z-h/2),(x,y,z+h/2),r,tx,n,caps,r2,top)
def pipe(seq,r,tx='gun',n=5):
    # joined elbows with common rings, no overlapping end caps
    pts=list(map(V,seq));u=None
    for i,p in enumerate(pts):
        v=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        if u is None:u=Z if abs(v.z)<.98 else Y
        u=(u-v*u.dot(v)).normalized()
        w=v.cross(u)
        q=[p+r*(u*cos(2*pi*j/n)+w*sin(2*pi*j/n)) for j in range(n)]
        if i:side(last,q,tx)
        last=q
def mesh_object(name,parent,origin):
    data=bpy.data.meshes.new(name)
    obj=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(obj)
    obj.parent=parent;obj.location=origin
    v=[];fs=[];uv=[];mids=[];used=[];ids={}
    for pts,tx,mapping in parts[name]:
        (x,y,w,h),_,_,m=charts[tx]
        if m not in used:
            data.materials.append(bpy.data.materials[m]);used.append(m)
        mids.append(used.index(m))
        poly=[]
        for p,(a,b) in zip(pts,mapping):
            i=ids.setdefault(tuple(p),len(v))
            if i==len(v):v.append(p-V(origin))
            poly.append(i)
            uv.extend(((x+6.5+a*(w-13))/S,(y+6.5+b*(h-13))/S))
        fs.append(poly)
    data.from_pydata(v,[],fs)
    data.polygons.foreach_set('material_index',mids)
    lay=data.uv_layers.new(name='Atlas')
    lay.uv.foreach_set('vector',uv)
    data.update()
    assert not data.validate(verbose=True), name
    return obj
def empty(name,pos,parent=None):
    e=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(e)
    e.parent=parent;e.location=pos;e.empty_display_size=.09
    return e

def platform(chart):
    a=rect(0,0,0,4,4)
    b=rect(0,0,.032,4,4)
    top=rect(0,0,.04,3.984,3.984)
    side(a,b,'concrete');side(b,top,'dust')
    cap(top,chart);cap(a,'concrete',True)

def tie_points():
    for i,(cx,cy,z) in enumerate(PADS):
        for u in [-.442,.442]:
            for v in [-.419,0,.419]:
                x=cx+u;y=cy+v
                cyl(x,y,.0406,.031,.0015,'iron',6,0)
                # dark recessed well, short steel bar across the opening
                r=[(x+.031*cos(j*pi/3),y+.031*sin(j*pi/3),.0414) for j in range(6)]
                q=[(x+.019*cos(j*pi/3),y+.019*sin(j*pi/3),.0418) for j in range(6)]
                side(r,q,'rim');cap(q,'black')
                box(x,y,.044,.011,.047,.006,'tin',bot=False)
        x=cx+.298;y=cy+.438
        box(x,y,.042,.157,.093,.005,'iron',top='gun',bot=False)
        box(x+.032,y,.047,.082,.079,.007,'steel',top='hatch',bot=False)
        cyl(x-.041,y,.047,.029,.009,'steel',8,1,'black')
        cyl(x-.041,y,.052,.019,.008,'rim',6,1,'darktan')
def ladder(x,y,z0,z1,wide,axis,qty,t='steel'):
    a=V((x,y,z0));b=V((x,y,z1));d=V(axis)*wide/2
    for s in (-1,1):beam(a+d*s,b+d*s,.016,t)
    for j in range(qty):
        p=a.lerp(b,(j+.45)/qty)
        beam(p-d,p+d,.011,t,ends=False)
def fanbox(x,y,z,w,d,h):
    box(x,y,z,w,d,h,'khaki','hatch','louver','vents',.009)
    box(x,y,z+h*.5+.008,w+.012,d+.012,.016,'bone','fan',b=.007)
    for u in (-1,1):
        box(x+u*w*.33,y,z-h*.5-.011,.023,d,.024,'iron')
def fieldcase(x,y,z,w=.205,d=.142,h=.119,tx='olive'):
    box(x,y,z+h*.49,w,d,h*.98,tx,'crate','crate','crate',bot=False)
    box(x,y,z+h*.90,w+.008,d+.006,h*.13,'web','crate')
    for u in (-1,1):box(x+u*w*.32,y-d*.5-.004,z+h*.75,.017,.011,.025,'tin')
def hesco(x,y,w,d,h=.291,stones=True):
    z=.04
    # woven liners bulge between the steel corner stays
    a=rect(x,y,z,w-.008,d-.008,.014)
    b=rect(x,y,z+h,w,d,.014)
    q=rect(x,y,z+h-.012,w-.025,d-.025,.011)
    side(a,b,'wire');side(b,q,'dust');cap(q,'stone')
    for v in (b[0],b[1]):
        box(v[0],v[1]-.002,z+h*.51,.007,.007,h,'steel',bot=False)
    if stones:
        for i in range(3):
            u=x+(rng.random()-.5)*.63*w;v=y+(rng.random()-.5)*.53*d
            rock(u,v,z+h-.013,rng.uniform(.014,.033))
def rock(x,y,z,r,tx=None):
    a=rng.random()*6.283
    p=[(x+cos(a+j*1.57)*r,y+sin(a+j*1.57)*r*.76,z) for j in range(4)]
    for j in range(4):face([p[j],p[(j+1)%4],(x+.19*r,y-.18*r,z+.71*r)],tx or rng.choice(['pebble','dust','grit','ash']))
def baskets():
    for i in range(4):
        hesco(-1.828+i*.314,1.891,.31,.205)
    for i in range(3):hesco(1.857-i*.283,1.892,.28,.205)
    for i in range(2):
        hesco(-1.898,1.646-.281*i,.19,.278)
        hesco(1.896,1.646-.281*i,.19,.278)

# The tower can be assembled from two stackable airlift modules.
def tower():
    place((CEN[0],CEN[1],0))
    for level in (0,1):
        z=.045+.495*level
        box(0,0,z+.247,.818,.93,.47,'side','sand','ribs','drips',.019)
        for h in (.024,.477):
            box(0,0,z+h,.868,.964,.044,'khaki',top='tan',b=.019)
        for u in [-1,1]:
            for v in [-1,1]:
                box(.405*u,.46*v,z+.249,.061,.068,.491,'tan')
                for h in (.042,.448):box(.405*u,.46*v,z+h,.07,.075,.056,'sand','rim')
        for u in (-.278,-.18,-.082,.016,.114,.212,.31):
            box(u,-.468,z+.253,.014,.015,.403,'tan')
    # Service entry and rain canopy
    box(-.096,-.487,.291,.334,.042,.451,'rim',front='gun')
    box(-.096,-.513,.288,.282,.032,.415,'khaki',front='door')
    box(.013,-.535,.269,.016,.016,.059,'gun')
    for i in range(2):box(-.096,-.645+i*.062,.057+i*.034,.423,.193-i*.063,.034,'concrete',top='rim',bot=False)
    for x in [-.387,.213]:beam((x,-.487,.361),(x,-.752,.57),.016,'iron')
    box(-.086,-.643,.570,.737,.352,.034,'tan','visor',b=.014)
    box(-.086,-.81,.555,.725,.024,.055,'team')
    for x in [-.19,.15]:
        box(x,-.488,.848,.29,.046,.197,'rim',front='khaki')
        box(x,-.518,.854,.263,.024,.144,'iron',front='pane')
        box(x,-.538,.854,.012,.015,.149,'tan')
    # Connector cabinet and a pair of conduits below the gallery
    box(-.447,.146,.642,.089,.364,.227,'khaki','tin','louver')
    box(-.496,.146,.642,.017,.311,.176,'vents')
    for j in [-1,1]:
        pipe([(-.469,.14+j*.079,.537),(-.481,.14+j*.079,.423),(-.478,.177+j*.079,.209),(-.419,.177+j*.079,.153)],.012,'steel')
    box(.424,.106,.851,.053,.447,.201,'sand',right='louver')
    box(.489,.106,.785,.142,.37,.164,'tan','fan','vents','louver',.009)
    pipe([(.493,.25,.735),(.493,.304,.68),(.471,.327,.35),(.467,.326,.16),(.421,.326,.114)],.014,'iron')
    box(.425,.09,.338,.041,.341,.149,'khaki',right='vents')
    # Maintenance catwalk, stanchions, kickplate
    box(0,0,1.061,1.108,1.147,.065,'darktan','cap',b=.036)
    box(0,0,1.024,1.001,1.037,.041,'iron',b=.035)
    for a,b,k in [((-.531,-.549),(.531,-.549),5),((-.531,.549),(.531,.549),5),((-.531,-.549),(-.531,.549),5),((.531,-.267),(.531,.549),4)]:
        A=V((*a,1.094));B=V((*b,1.094))
        for dz in (.082,.164):beam(A+Z*dz,B+Z*dz,.011,'steel',ends=False)
        for i in range(k+1):
            if a[0]==b[0] and ((i==0 and k==5) or i==k):continue
            p=A.lerp(B,i/k)
            beam(p,p+.17*Z,.013,'steel')
    ladder(.576,-.416,.056,1.268,.179,Y,16)
    for dz in (.108,.515,1.062):
        for y in [-.505,-.327]:box(.5,y,dz,.163,.015,.022,'iron')
    # Angled observation cab. Planar narrow glazing bars follow the rake.
    box(0,.017,1.171,.709,.73,.16,'tan','khaki','hatch','vents',.103)
    box(0,.017,1.25,.748,.77,.036,'darktan','iron',b=.105)
    p=rect(0,.017,1.267,.704,.734,.105)
    q=rect(0,.017,1.566,.843,.873,.134)
    for i in range(8):
        j=(i+1)%8;A=V(p[i]);B=V(p[j]);C=V(q[j]);D=V(q[i])
        beam(A,D,.029,'khaki')
        num=1 if i%2 else 3
        for k in range(num):
            a=A.lerp(B,k/num);b=D.lerp(C,k/num)
            face([a,A.lerp(B,(k+1)/num),D.lerp(C,(k+1)/num),b],'pane')
            if k:beam(a,b,.014,'rim',ends=False)
    box(0,.017,1.564,.88,.906,.029,'iron',b=.138)
    box(0,.017,1.603,.952,.968,.062,'tan','cap',b=.145)
    box(0,.017,1.635,.899,.909,.016,'bone','hatch',b=.134)
    # Dome collar with segmented mounting blocks, whip and cable gland
    cyl(0,0,1.686,.317,.091,'sand',24)
    cyl(0,0,1.658,.334,.026,'rim',24)
    cyl(0,0,1.739,.324,.029,'iron',24)
    for j in range(16):
        a=j*pi/8
        beam((.317*cos(a),.317*sin(a),1.665),(.317*cos(a),.317*sin(a),1.732),.023,'tan',ends=False)
    cyl(-.302,.298,1.684,.038,.081,'iron',8)
    cyl(-.302,.298,1.762,.018,.091,'steel',7)
    cyl(-.302,.298,2.088,.008,.588,'gun',6,r2=.0024)
    place()
def radar():
    global part
    part='Radar'
    bm=bmesh.new()
    bmesh.ops.create_icosphere(bm,subdivisions=3,radius=.355)
    # Truncate the geodesic shell where it disappears into its base ring.
    for f in bm.faces:
        if max(p.co.z for p in f.verts)<-.21:continue
        uv=[(.040,.068),(.960,.068),(.5,.864)]
        face([p.co+V(CEN) for p in f.verts],'geo',uv)
    bm.free()
    part='Base'

HX=-.616
SLOPE=[(0,1.258),(.323,1.23),(.808,1.14),(1.087,1.038),(1.273,.926)]
def profile(x):
    x=abs(x)
    for (u,h),(v,k) in zip(SLOPE,SLOPE[1:]):
        if x<=v:return mix(h,k,(x-u)/(v-u))
    return .926

def truss(y,secondary=False):
    beam((-1.184,y,.887),(1.184,y,.887),.047,'iron',.053)
    for s in (-1,1):
        for (x,z),(a,b) in zip(SLOPE,SLOPE[1:]):
            beam((s*x,y,z-.051),(s*a,y,b-.051),.038,'khaki',.041,False)
        for j in range(5):
            x=.228*j;u=x+.228
            apex=((x+u)/2*s,y,profile((x+u)/2)-.052)
            for xx in (x,u):beam((xx*s,y,.902),apex,.023,'steel' if secondary else 'sand',.027,False)
        beam((.808*s,y,.889),(.808*s,y,1.095),.027,'darktan',ends=False)
        if not secondary:
            for j in range(5):
                box((j+1)*.228*s,y-.027,.896,.072,.014,.068,'khaki','tan','hatch')
                rod(((j+1)*.228*s,y-.036,.902),((j+1)*.228*s,y-.042,.902),.011,'tin',6,1)
    beam((0,y,.90),(0,y,1.209),.035,'sand',ends=False)

def hangar():
    place((HX,0,0))
    # Shallow broken-pitch roof, clipped-on ridge extractor and metal drip edges
    f=.487;r=1.849
    for s in (-1,1):
        for i,((x,z),(a,b)) in enumerate(zip(SLOPE,SLOPE[1:])):
            p,q=((s*x,z),(s*a,b)) if s==1 else ((s*a,b),(s*x,z))
            up=[(p[0],f,p[1]),(q[0],f,q[1]),(q[0],r,q[1]),(p[0],r,p[1])]
            lower=[V(i)-Z*.033 for i in up]
            face(up,'skin'+str(i))
            face(lower[::-1],'khaki')
            side(lower,up,['bone',None,'bone',None])
            for y in [f-.005,r+.005]:
                beam((p[0],y,p[1]-.016),(q[0],y,q[1]-.016),.027,'tan',.045)
            beam((s*a,f,b+.002),(s*a,r,b+.002),.021,'rim',.016)
            for y in (.544,.955,1.40,1.791):
                beam((s*x,y,z+.008),(s*a,y,b+.008),.013,'rim',.012,False)
                box(s*a,y,b+.015,.032,.033,.021,'khaki','rim',bot=False)
        # Stiffeners and roof drain
        box(s*1.265,1.169,.908,.055,1.391,.062,'khaki','darktan')
        box(s*1.279,1.169,.941,.021,1.395,.017,'bone')
        pipe([(1.25*s,.665,.911),(1.25*s,.665,.856),(1.20*s,.665,.779),(1.20*s,.665,.129),(1.22*s,.633,.074)],.018,'steel',6)
    box(0,1.167,1.27,.204,1.307,.060,'iron',front='louver',right='louver')
    for j in range(3):
        y=.731+.436*j
        box(0,y,1.309,.259,.431,.035,'khaki','hatch',b=.019)
        for u in [-1,1]:box(u*.107,y,1.275,.022,.033,.084,'tan')
    # Open vents between the cap and roof, hold-down clips and ridge rails
    for u in [-1,1]:
        for j in range(12):
            box(u*.106,.587+j*.106,1.27,.013,.017,.056,'steel',bot=False)
        for k in [.678,1.102,1.54]:
            box(u*.086,k,1.335,.015,.049,.018,'tin')
    for j in range(3):
        box(.0,.729+.436*j,1.332,.148,.286,.018,'rim','vents',b=.011)
    truss(.544);truss(1.147,True)
    # Prefabricated rear wall, two open front corners
    for j in range(4):
        x=-.861+j*.574
        box(x,1.742,.465,.575,.076,.839,'side','sand','ribs')
        box(x,1.690,.675,.471,.041,.202,'darktan',front='louver' if j in (0,3) else 'vents')
    box(0,1.734,.863,2.35,.095,.076,'khaki')
    for k in [-1,1]:
        for j,y in enumerate([.59,1.139,1.733]):
            x=k*1.157
            for a,d in [(x-.034,.025),(x+.034,.025)]:
                box(a,y,.486,d,.108,.854,'khaki')
            box(x,y,.486,.058,.056,.832,'iron')
            box(x,y,.137,.144,.155,.186,'concrete','rim',b=.016)
            box(x,y,.239,.107,.122,.032,'darktan')
            box(x,y,.858,.137,.146,.099,'sand',front='hatch')
            beam((x,y,.643),(x*.832,y,.869),.048,'iron',.052)
            if j:
                box(x,y-.281,.412,.06,.551,.722,'side',right='ribs')
                box(x,y-.281,.758,.097,.58,.061,'khaki','bone')
                box(x,y-.281,.129,.088,.563,.155,'darktan')
                box(x,y-.281,.808,.033,.533,.073,'louver')
        # industrial lamps and cable loops under eave
        box(.78*k,.496,.845,.288,.077,.068,'iron','steel','lamp')
        for u in [-.08,0,.08]:box(.78*k+u,.454,.845,.012,.009,.068,'steel')
        box(k*1.157,.513,.491,.109,.065,.163,'tan',front='vents')
        pipe([(k*1.121,.509,.687),(k*1.074,.472,.606),(k*1.073,.452,.432),(k*1.097,.451,.366),(k*1.142,.457,.359),(k*1.159,.488,.434)],.009,'black')
    for j in [-1,0,1]:
        box(j*.576,1.69,.488,.056,.091,.879,'khaki')
    place()
def shop():
    # Open steel work benches, shelves, tool drawers on casters
    for x,y,w in [(-.439,1.36,.862),(.176,.999,.417)]:
        box(x,y,.34,w,.26,.044,'darktan','boards')
        box(x,y,.124,w,.211,.021,'steel')
        for i in [-1,1]:
            for j in [-1,1]:box(x+i*(w*.5-.034),y+j*.093,.188,.025,.026,.296,'iron')
        fieldcase(x+.033,y+.026,.363,.182,.128,.119)
        box(x-.101,y-.076,.39,.097,.084,.057,'iron','steel')
        box(x+.001,y,.202,w*.69,.13,.129,'olive','crate','crate')
    for x,y in [(-.375,.602),(.247,.496)]:
        for u in [-1,1]:
            rod((x+u*.083,y+.054,.076),(x+u*.083,y-.078,.076),.036,'rubber',7,2,top='steel')
        box(x,y,.212,.214,.144,.234,'darktan','tin','iron')
        for i in range(4):
            box(x,y-.076,.138+.051*i,.192,.014,.044,'sand','rim')
            box(x,y-.088,.145+.051*i,.126,.011,.009,'tin',bot=False)
        box(x,y,.337,.24,.161,.019,'steel','tray')
        pipe([(x-.084,y+.054,.32),(x-.084,y+.07,.404),(x+.084,y+.07,.404),(x+.084,y+.054,.32)],.009,'iron',5)
    # Tool tray, service jack and hose reel
    box(.251,.493,.379,.139,.078,.069,'olive','crate','crate')
    box(-.399,.615,.356,.114,.096,.023,'steel','gun')
    for i in range(4):
        box(-.418+.024*i,.603,.373,.012,.067,.012,'tin')
    box(-.671,.709,.111,.129,.281,.066,'darktan','hatch')
    for j in [-1,1]:
        rod((-.751,.709+j*.115,.081),(-.591,.709+j*.115,.081),.041,'rubber',7,2,top='iron')
    beam((-.67,.663,.139),(-.69,.565,.423),.022,'iron')
    box(-.69,.565,.429,.134,.029,.025,'rubber')
    # Portable compressor on a low skid
    box(-1.501,.428,.081,.226,.211,.071,'steel')
    box(-1.501,.428,.175,.214,.213,.153,'khaki','fan','louver','vents',.023)
    pipe([(-1.543,.313,.139),(-1.543,.269,.101),(-1.51,.203,.061),(-1.383,.119,.051),(-1.396,.059,.051),(-1.48,.072,.051),(-1.508,.168,.052),(-1.48,.254,.063),(-1.474,.326,.143)],.011,'black')
    # spare tyres
    for z in [.086,.178,.27]:
        cyl(-1.543,.971,z,.125,.09,'rubber',10,1,'tread')
        cyl(-1.543,.971,z+.042,.069,.009,'steel',8,1,'black')
    for x in [-1.53,-1.19]:fieldcase(x,1.428,.04,.319,.27,.29)

def tire(x,y,z,r,w):
    s=1 if x>0 else -1
    p=V((x,y,z));end=p+X*s*w*.5
    rod(p-X*s*w*.5,end,r,'rubber',12,2,top='tread')
    rod(end,end+X*s*.008,r*.61,'iron',10,1,top='khaki')
    rod(end+X*s*.008,end+X*s*.016,r*.32,'tin',7,1,top='darktan')

def tractor():
    place((-1.042,.407,.04),.207)
    box(0,0,.124,.36,.59,.107,'gun','darktan',b=.049)
    box(0,.034,.20,.418,.652,.096,'khaki','sand','louver','vents',b=.032)
    for u in (-1,1):
        for y in [-.194,.21]:
            tire(.196*u,y,.106,.106,.087)
            box(u*.185,y,.219,.116,.231,.033,'sand','hatch')
        box(.196*u,.018,.128,.092,.125,.03,'iron','tread')
        box(.146*u,-.303,.21,.069,.027,.048,'gun',front='lamp')
    box(0,-.197,.284,.339,.217,.088,'tan','hatch','louver','vents',b=.014)
    box(0,-.194,.332,.188,.102,.014,'khaki','vents')
    box(-.035,-.119,.39,.012,.012,.151,'rim')
    beam((-.154,-.126,.325),(-.07,-.126,.391),.008,'gun')
    box(-.036,.063,.504,.191,.119,.013,'sand','door',b=.012)
    for u in [-1,1]:
        beam((u*.163,-.098,.407),(u*.216,-.107,.415),.012,'iron')
        box(u*.218,-.103,.411,.022,.027,.057,'iron',front='tin')
        box(u*.201,.014,.085,.056,.13,.023,'steel','tread')
        box(u*.155,-.348,.132,.05,.044,.043,'darktan',front='iron')
    rod((-.211,-.035,.257),(-.211,-.035,.322),.01,'steel',6)
    rod((-.211,.127,.255),(-.211,.127,.322),.01,'steel',6)
    beam((-.211,-.04,.323),(-.211,.136,.323),.015,'steel')
    box(-.203,.225,.293,.081,.117,.118,'olive','crate','crate')
    box(0,-.329,.127,.424,.067,.06,'iron','steel')
    box(0,-.38,.108,.093,.056,.041,'tin')
    cyl(0,-.388,.129,.018,.053,'gun',7)
    box(0,.254,.304,.36,.205,.119,'tan','vents',b=.018)
    box(0,.382,.165,.177,.074,.068,'iron')
    # offset glazed driving station with flat sunshade and grab rail
    box(-.043,.026,.357,.251,.269,.232,'iron',front='tint')
    box(-.043,.026,.386,.266,.277,.147,'pane')
    for u in [-1,1]:
        for v in (-1,1):
            box(-.043+u*.131,.026+v*.133,.385,.023,.023,.172,'khaki')
    box(-.043,.026,.479,.314,.328,.041,'tan','hatch',b=.026)
    box(.132,.111,.294,.089,.111,.092,'olive','crate')
    pipe([(.214,-.068,.244),(.214,-.068,.376),(.214,.117,.376),(.214,.117,.249)],.009,'tin')
    cyl(.147,.257,.421,.017,.191,'gun',7)
    cyl(.147,.257,.517,.026,.016,'iron',8)
    place()

def bladder(x,y,w,d):
    # flexible pillow tank in its spill tray, with crimped edge, fittings and straps
    box(x,y,.057,w+.057,d+.069,.032,'tray','web',b=.027)
    def ring(scale,h): return rect(x,y,.04+h,w*scale,d*scale,.059*scale)
    p=ring(.85,.032)
    for scale,h,tx in [(1,.064,'web'),(1,.076,'sand'),(.946,.086,'olive'),(.752,.16,'olive'),(.616,.176,'bag')]:
        q=ring(scale,h);side(p,q,tx);p=q
    cap(p,'bag')
    for s in [-1,1]:
        xx=x+s*w*.224
        path=[(xx,y+a*d,.04+h) for a,h in [(-.495,.08),(-.38,.162),(-.309,.18),(.309,.18),(.38,.162),(.495,.08)]]
        for u,v in zip(path,path[1:]):beam(u,v,.018,'web',.008,False)
    cyl(x,y-.029,.223,.043,.02,'iron',10)
    cyl(x,y-.029,.239,.026,.02,'rim',8)
    cyl(x-w*.22,y+.083,.218,.018,.016,'gun')
def fuel():
    bladder(1.369,.122,.303,.428)
    bladder(1.725,.122,.303,.428)
    pipe([(1.725,.093,.246),(1.703,.042,.248),(1.657,-.074,.179),(1.571,-.133,.062),(1.36,-.142,.061),(1.204,-.111,.089)],.013,'rubber',6)
    box(1.018,.132,.139,.237,.299,.189,'olive','fan','vents','louver',.024)
    for k in (-1,1):
        box(1.018+k*.112,.132,.14,.018,.343,.196,'web',top='steel')
    pipe([(1.369,.094,.249),(1.319,.043,.259),(1.285,-.031,.221),(1.204,-.111,.089),(1.108,-.122,.063),(.962,-.103,.056),(.91,-.056,.089),(.957,-.015,.149)],.015,'gun',6)
    for i in range(2):
        fieldcase(-1.711,.096+i*.184,.04,.229,.164,.163)
    fieldcase(-1.698,.229,.206,.188,.126,.137,'khaki')
def firecart():
    place((.566,.069,.04),-.24)
    box(0,0,.081,.197,.314,.049,'steel','iron')
    for s in [-1,1]:
        tire(s*.101,.065,.059,.059,.033)
        cyl(.052*s,.065,.218,.046,.245,'linen',9)
        cyl(.052*s,.065,.353,.046,.031,'rim',9,r2=.021)
        cyl(.052*s,.065,.383,.017,.036,'gun',6)
        box(.052*s,.065,.407,.069,.019,.013,'iron')
        cyl(.052*s,.065,.261,.048,.026,'steel',9,0)
        box(s*.077,-.107,.059,.019,.029,.097,'iron')
    pipe([(-.085,.128,.09),(-.085,.192,.421),(.085,.192,.421),(.085,.128,.09)],.011,'iron')
    rod((-.091,-.083,.192),(.096,-.083,.192),.077,'black',10,2,top='khaki')
    for u in [-.078,0,.077]:
        rod((u,-.083,.192),(u+.009,-.083,.192),.086,'iron',10,1,top='steel')
    pipe([(.042,.061,.377),(.109,.019,.335),(.126,-.033,.197),(.077,-.091,.166)],.009,'rubber')
    place()
def flood(x,y,angle,h):
    place((x,y,0),angle)
    box(0,0,.101,.108,.121,.121,'concrete','rim',b=.015,bot=False)
    cyl(0,0,.18,.039,.048,'iron')
    cyl(0,0,(h+.191)/2,.019,h-.189,'steel',8,1,r2=.012)
    box(0,.017,.264,.063,.059,.102,'khaki',front='door')
    box(0,0,h-.037,.244,.032,.025,'iron')
    for s in [-1,1]:
        x=.074*s
        box(x,0,h+.012,.021,.033,.104,'steel')
        box(x,-.023,h+.05,.13,.083,.093,'iron',top='vents')
        beam((x-.055,-.069,h+.048),(x+.055,-.069,h+.048),.009,'lamp',.065)
        box(x,-.058,h+.098,.138,.066,.013,'tin')
        box(x,0,h+.004,.045,.048,.025,'gun')
    place()
def base():
    global part
    part='Base'
    platform('deck');tie_points();baskets();tower();radar()
    report('Airfield and tower',count())
    hangar();report('With hangar',count())
    shop();tractor();report('With workshop',count())
    fuel();firecart()
    flood(-1.86,-.809,1.82,.896)
    flood(1.873,-.712,-1.85,1.014)
    report('Furnished',count())

# Render-only look development. Added after GLB export.
def ground():
    bpy.ops.mesh.primitive_plane_add(size=110,location=(0,0,-.001))
    obj=bpy.context.object
    obj.name='Sand | render only'
    m=bpy.data.materials.new('Desert | render only');m.use_nodes=True
    T=m.node_tree
    p=T.nodes.get('Principled BSDF')
    p.inputs['Roughness'].default_value=.98
    p.inputs['Specular IOR Level'].default_value=.19
    coord=T.nodes.new('ShaderNodeTexCoord').outputs['Object']
    def noise_node(size,detail):
        a=T.nodes.new('ShaderNodeTexNoise')
        a.inputs['Scale'].default_value=size
        a.inputs['Detail'].default_value=detail
        a.inputs['Roughness'].default_value=.72
        T.links.new(coord,a.inputs['Vector'])
        return a.outputs[0]
    def mathnode(op,x,y):
        t=T.nodes.new('ShaderNodeMath');t.operation=op
        for i,v in enumerate((x,y)):
            if isinstance(v,float):t.inputs[i].default_value=v
            else:T.links.new(v,t.inputs[i])
        return t.outputs[0]
    fine=noise_node(177,2);mid=noise_node(29,4);large=noise_node(1.73,6)
    comb=mathnode('ADD',mathnode('MULTIPLY',fine,.37),mathnode('ADD',mathnode('MULTIPLY',mid,.29),mathnode('MULTIPLY',large,.34)))
    ramp=T.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.359
    ramp.color_ramp.elements[0].color=(.092,.061,.038,1)
    ramp.color_ramp.elements[1].position=.66
    ramp.color_ramp.elements[1].color=(.422,.305,.177,1)
    T.links.new(comb,ramp.inputs[0]);T.links.new(ramp.outputs[0],p.inputs['Base Color'])
    bump=T.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.55;bump.inputs['Distance'].default_value=.022
    T.links.new(comb,bump.inputs['Height']);T.links.new(bump.outputs['Normal'],p.inputs['Normal'])
    obj.data.materials.append(m)
def stage(az=-30):
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=18;sc.cycles.use_denoising=True
    sc.cycles.max_bounces=3;sc.cycles.diffuse_bounces=2
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.resolution_percentage=100
    sc.render.film_transparent=False
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-.48
    world=bpy.data.worlds.new('Sky')
    world.use_nodes=True;sc.world=world
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.755,.84,1.0,1)
    bg.inputs[1].default_value=.76
    ground()
    bpy.ops.object.light_add(type='SUN',location=(-4,-4,7))
    light=bpy.context.object
    light.rotation_euler=V((4.3,2.95,-6.7)).to_track_quat('-Z','Y').to_euler()
    light.data.energy=5.18;light.data.color=(1,.915,.80);light.data.angle=.046
    bpy.ops.object.camera_add()
    camera=bpy.context.object
    sc.camera=camera;camera.data.type='ORTHO'
    aim(camera,az)
    return sc
def aim(camera,az,center=.66,scale=6.43):
    a=radians(az);el=radians(50)
    direction=V((sin(a)*cos(el),-cos(a)*cos(el),sin(el)))
    camera.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
    camera.location=V((0,0,center))+direction*14
    camera.data.ortho_scale=scale
def render(sc,path,visible,w,h):
    for name in PARTS:
        if name in bpy.data.objects:bpy.data.objects[name].hide_render=name not in visible
    sc.render.resolution_x=w;sc.render.resolution_y=h
    sc.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)

# Alternate meshes are self-contained for games that switch whole nodes.
def scaffold():
    global part
    part='Scaffold'
    platform('works')
    # Scaffold bays with ledgers, alternating braces and timber staging
    def run(x1,y1,x2,y2,n,h,levels):
        A=V((x1,y1,0));B=V((x2,y2,0))
        step=(B-A)/n
        forward=step.normalized()
        across=Z.cross(forward)*.131
        for i in range(n+1):
            p=A+i*step
            for sign in [-1,1]:
                q=p+across*sign
                beam(q+Z*.055,q+Z*h,.024,'steel')
                box(q.x,q.y,.057,.079,.079,.032,'iron','rim',bot=False)
                if i<n:
                    beam(q+Z*.127,q+step+Z*.127,.017,'iron',ends=False)
                    beam(q+Z*(h-.041),q+step+Z*(h-.041),.016,'steel',ends=False)
            for j,k in enumerate(levels):
                beam(p-across*1.17+Z*(k-.02),p+across*1.17+Z*(k-.02),.027,'tin')
                if i==n:continue
                q=p+across
                low=levels[j-1]+.032 if j else .128
                beam(q+Z*low,q+step+Z*k,.018,'steel',ends=False)
                if (i+j)%2==0:beam(q+step+Z*low,q+Z*k,.018,'tin',ends=False)
                if i!=(n-1-j) or n<3:
                    c=p+step*.5+Z*k
                    box(c.x,c.y,c.z,abs(step.x)*.991+abs(across.x)*1.63,abs(step.y)*.991+abs(across.y)*1.63,.033,'darktan','boards' if step.y else 'plank')
                else:
                    beam(q+Z*k,q+step+Z*k,.02,'tin',ends=False)
    run(.547,.336,-1.784,.336,4,1.202,[.475,.907])
    run(-1.741,1.797,.544,1.797,4,1.305,[.705,1.079])
    run(1.78,.491,1.78,1.771,2,1.409,[.516,1.135])
    # Framed tower bay with two partly installed panels
    for z in [.066,.543,1.025]:
        for x in [.845,1.642]:box(x,1.18,z,.075,1.052,.059,'khaki','rim')
        for y in [.693,1.672]:box(1.24,y,z,.78,.067,.059,'tan')
    for x in [.845,1.642]:
        for y in [.693,1.672]:
            box(x,y,.585,.062,.067,1.089,'sand')
    box(.85,1.197,.311,.049,.933,.452,'ribs')
    box(1.247,1.649,.545,.751,.055,.9,'ribs')
    box(1.083,.709,.306,.408,.055,.412,'ribs',front='door')
    box(1.22,1.16,1.039,.702,.864,.024,'darktan','cap')
    for x in [-1.773,.543]:
        for y in [.603,1.55]:
            box(x,y,.507,.066,.075,.934,'khaki')
            box(x,y,.119,.141,.152,.157,'concrete')
        box(x,1.08,.923,.097,1.097,.076,'sand')
    box(-1.762,1.274,.431,.047,.472,.725,'side')
    box(-1.727,.787,.429,.047,.436,.725,'side')
    for i in range(3):box(-1.419+.62*i,1.539,.464,.602,.054,.806,'ribs')
    # First pair of bare roof trusses
    place((HX,0,0));truss(1.544,True);truss(.61,True)
    for x in [-.808,0,.808]:beam((x,.576,profile(x)-.022),(x,1.601,profile(x)-.022),.036,'steel')
    place()
    ladder(-1.191,.17,.046,1.11,.19,X,12,'iron')
    ladder(1.937,1.262,.06,1.41,.182,Y,15,'khaki')
    # Bundled roofing, stacks of planks and steel stock waiting for the crane
    for x,y,a,length,tx in [(-1.153,-.623,-.12,1.196,'skin2'),(.411,-1.136,.13,1.289,'ribs'),(1.296,-.28,-.24,.808,'boards')]:
        place((x,y,.04),a)
        for s in [-1,1]:
            box(s*length*.31,0,.03,.085,.514,.06,'darktan')
        for i in range(4):box(0,.012*sin(i*3.6),.08+i*.047,length,.436,.042,'sand',tx)
        for u in [-1,1]:
            box(u*length*.323,0,.242,.028,.441,.009,'iron')
            box(u*length*.323,-.219,.147,.028,.017,.191,'iron')
    place()
    for j in range(7):
        x=-1.821+.044*j
        beam((x,-1.786+.036*cos(j),.063),(x+.931,-1.061,.064),.041,'steel')
    fieldcase(.25,-.205,.04,.481,.306,.305)
    fieldcase(-.185,-.256,.04,.341,.299,.267)
    fieldcase(.248,-.197,.351,.301,.205,.192,'khaki')
    report('Scaffold',count())

def wreck():
    global part
    part='Rubble'
    platform('blast')
    rr=random.Random(94)
    for x,y,rx,ry,h in [(-1.147,1.074,.815,.786,.307),(-.25,.95,.976,.754,.341),(.536,.629,.782,.807,.223),(1.196,1.166,.663,.792,.415),(-.861,.029,.567,.5,.154),(1.42,-.016,.504,.366,.111)]:
        p=[]
        for k in range(3):
            ring=[]
            for j in range(11):
                a=2*pi*(j+.28*k)/11
                s=(1-.336*k)*rr.uniform(.77,1.)
                ring.append((x+rx*s*cos(a),y+ry*s*sin(a),.04+h*k*.5*rr.uniform(.62,1)))
            if k:side(p,ring,[rr.choice(['stone','ash','pebble','stone','cinder']) for _ in p])
            p=ring
        for j in range(11):face([p[j-1],p[j],(x,y,.04+h)],'stone')
        for i in range(52):
            a=rr.random()*2*pi;s=rr.uniform(.12,1.16)
            u=x+s*rx*cos(a);v=y+s*ry*sin(a)
            z=.04+h*max(0,1-s)*.919
            if max(abs(u),abs(v))<1.876:
                rock(u,v,z,rr.uniform(.032,.13),rr.choice(['grit','ash','pebble','concrete','cinder','stone']))
    for j in range(3):hesco(-1.79+.288*j,1.804,.281,.258,[.239,.15,.103][j])
    hesco(1.777,1.738,.29,.314,.17)
    # buckle each panel twice along its long dimension, torn return lips
    def bent(x,y,z,ang,L,W,h1,h2,h3,tx='bent'):
        place((x,y,z),radians(ang))
        edges=[]
        for i,(u,h) in enumerate([(-L*.5,0),(-L*.19,h1),(.207*L,h2),(.5*L,h3)]):
            a=(u+rr.uniform(-.038,.033),-W*.5,h)
            b=(u,W*.5,h+rr.uniform(-.021,.043))
            if edges:
                A,B=edges[-1];f=[A,a,b,B]
                face(f,tx)
                back=[V(p)-.012*Z for p in f]
                face(back[::-1],'cinder')
                face([back[0],back[1],a,A],'ash')
                face([B,b,back[2],back[3]],'iron')
                beam(A,a,.018,'foil',ends=False)
            edges.append((a,b))
        beam(*edges[0],.023,'iron')
        beam(*edges[-1],.021,'darktan')
        place()
    bent(-1.221,.944,.148,59,1.28,.491,.204,.139,.187)
    bent(-.592,1.256,.22,13,1.40,.63,.128,.166,-.035,'skin2')
    bent(-.125,.514,.102,117,1.17,.433,.139,.268,.218)
    bent(.461,.74,.107,-77,1.147,.584,.146,.104,-.038,'side')
    bent(1.181,1.101,.242,-23,1.083,.459,.135,.184,-.021)
    bent(1.445,.421,.084,62,.904,.361,.083,.139,.199,'louver')
    bent(-1.231,-.266,.072,-23,.707,.304,.124,.093,.015)
    bent(-.464,-.619,.091,17,.867,.432,.038,.185,-.017,'bent')
    bent(.941,-.447,.068,-17,.739,.305,.079,.01,.011,'cap')
    # Crushed tower cab, spalled dome shards and snapped wall studs
    place((1.234,1.29,.324),.52,.14,-.094)
    box(0,0,0,.807,.617,.105,'iron','bent','pane','louver',.095)
    box(0,0,.053,.754,.574,.034,'ash','cap',b=.088)
    for j in range(3):box(j*.154-.172,-.315,.004,.021,.022,.113,'khaki')
    place()
    for x,y,a in [(.743,.32,-.5),(.62,1.295,.1),(1.353,-.73,1.94),(.255,.232,1.12)]:
        place((x,y,.043 if y<0 else .118),a)
        p=[(-.14,-.048,.014),(-.042,-.144,.062),(.089,-.103,.028),(.178,.01,.007),(.041,.11,.057),(-.091,.10,.033)]
        for j in range(6):face([p[j-1],p[j],(0,0,.135)],'chalk' if j!=3 else 'dust')
    place()
    for i in range(14):
        x=rr.uniform(-1.48,1.48);y=rr.uniform(.381,1.613)
        beam((x,y,.064),(x+rr.uniform(-.29,.29),y-.24,rr.uniform(.283,.466)),.037,'iron',.062)
    # A detached buckled light mast and twisted head frame on the apron
    pipe([(-1.762,-.536,.078),(-1.384,-.943,.116),(-.933,-1.059,.074),(-.045,-1.479,.095)],.025,'iron',7)
    rod((-1.785,-.498,.078),(-1.653,-.658,.084),.058,'steel',7,2)
    beam((-.154,-1.689,.089),(.049,-1.249,.083),.03,'steel')
    for j in [-1,1]:
        place((-.048+j*.066,-1.488+j*.129,.119),-.47,.6,.23*j)
        box(0,0,0,.153,.179,.079,'iron','vents','lamp')
    place()
    # short collapsed lattice
    p=V((-.073,-1.233,.068));q=V((1.562,-.804,.056))
    for z in [0,.177]:beam(p+Z*z,q+Z*z,.021,'foil')
    for i in range(9):
        beam(p.lerp(q,i/9)+Z*(i%2)*.177,p.lerp(q,(i+1)/9)+Z*((i+1)%2)*.177,.018,'iron',ends=False)
    for j in range(6):
        x=-1.804+.666*j
        beam((x,1.73,.04),(x-.087,1.773,rr.uniform(.25,.447)),.079,'khaki')
    # chips and scree scattered across the parking surface
    for i in range(117):
        x=rr.uniform(-1.875,1.868);y=rr.uniform(-1.896,.446)
        rock(x,y,.04,.012+rr.random()**2*.076)
    for i in range(19):
        place((rr.uniform(-1.76,1.76),rr.uniform(-1.81,.13),.051),rr.random()*pi)
        box(0,0,0,rr.uniform(.09,.344),rr.uniform(.02,.099),.021,rr.choice(['iron','ash','darktan','khaki','dust']),bot=False)
    place()
    report('Rubble',count())

def read_binary():
    blob=GLB.read_bytes()
    assert blob[:4]==b'glTF'
    l=struct.unpack_from('<I',blob,12)[0]
    return json.loads(blob[20:20+l]),blob[28+l:]
def keep_lossless_normal(folder):
    # Blender's JPEG switch is global. Restore only the normal texture to its
    # original lossless data. Repack the bufferViews with glTF's 4-byte alignment.
    gl,data=read_binary()
    def img(i):return gl['textures'][i]['source']
    ids=set()
    for m in gl['materials']:
        p=m['pbrMetallicRoughness']
        ids.add((img(p['baseColorTexture']['index']),img(p['metallicRoughnessTexture']['index']),img(m['normalTexture']['index'])))
    assert len(ids)==1 and len(gl['images'])==3, (ids,gl['images'])
    al,rough,nrm=ids.pop()
    for i in [al,rough]:assert gl['images'][i]['mimeType']=='image/jpeg'
    normal=gl['images'][nrm]
    normal['mimeType']='image/png'
    aligned=bytearray()
    for i,v in enumerate(gl['bufferViews']):
        pos=v.get('byteOffset',0)
        payload=data[pos:pos+v['byteLength']]
        if i==normal['bufferView']:payload=(folder/'Relief.png').read_bytes()
        v['byteOffset']=len(aligned);v['byteLength']=len(payload)
        aligned.extend(payload)
        aligned.extend(bytes(-len(aligned)%4))
    gl['buffers'][0]['byteLength']=len(aligned)
    for im in gl['images']:report(im['name'],im['mimeType'],gl['bufferViews'][im['bufferView']]['byteLength'])
    desc=json.dumps(gl,separators=(',',':')).encode()
    desc+=b' '*(-len(desc)%4)
    header=struct.pack('<4sIII4s',b'glTF',2,28+len(desc)+len(aligned),len(desc),b'JSON')
    GLB.write_bytes(header+desc+struct.pack('<I4s',len(aligned),b'BIN\0')+aligned)

def build():
    clean()
    base();scaffold();wreck()
    with tempfile.TemporaryDirectory(dir=OUT) as t:
        folder=Path(t)
        bake(folder)
        root=empty('FlightLine',(0,0,0))
        for i,p in enumerate(PADS,1):empty('Pad'+str(i),p,root)
        for k in PARTS:mesh_object(k,root,CEN if k=='Radar' else (0,0,0))
        bpy.context.view_layer.update()
        bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',export_yup=True,
            export_image_format='JPEG',export_jpeg_quality=91,export_image_quality=91,
            export_apply=True,export_animations=False,export_materials='EXPORT',export_cameras=False,
            export_lights=False,export_normals=True,export_texcoords=True,export_tangents=False)
        keep_lossless_normal(folder)
        report('Exported',GLB.name,GLB.stat().st_size,'bytes')

def coverage(scene,n=1024):
    # Orthographic z-buffer. Counts only the uppermost material at each point,
    # so covered edges and walls cannot inflate the team-tint percentage.
    zbuf=np.full((n,n),-1.,dtype='f')
    team=np.zeros((n,n),dtype=bool)
    for name in ['Base','Radar']:
        ob=scene.objects[name]
        mesh=ob.data
        mesh.calc_loop_triangles()
        points=np.array([ob.matrix_world@v.co for v in mesh.vertices],dtype=np.float64)
        points[:,:2]=(points[:,:2]+2)*(n/4)-.5
        for tri in mesh.loop_triangles:
            (x,y,z),(u,v,w),(a,b,c)=points[list(tri.vertices)]
            den=(u-x)*(b-y)-(v-y)*(a-x)
            if abs(den)<1e-8:continue
            i,j=math.ceil(min(x,u,a)),math.ceil(min(y,v,b))
            k,l=math.floor(max(x,u,a))+1,math.floor(max(y,v,b))+1
            if i>=k or j>=l:continue
            dx=np.arange(i,k)[None,:]-x;dy=np.arange(j,l)[:,None]-y
            s=(dx*(b-y)-dy*(a-x))/den
            t=(dy*(u-x)-dx*(v-y))/den
            heights=z+s*(w-z)+t*(c-z)
            old=zbuf[j:l,i:k]
            mask=(s>=0)&(t>=0)&(s+t<=1)&(heights>old)
            old[mask]=heights[mask]
            team[j:l,i:k][mask]=mesh.materials[tri.material_index].name=='TeamColor'
    return team.mean()*100

def vec(p):
    return '('+', '.join(f'{v:.4f}'.rstrip('0').rstrip('.') if abs(v)>.00005 else '0' for v in p)+')'
def to_gltf(v):return (v[0],v[2],-v[1])

def audit():
    clean()
    report('\nChecking exported asset in a fresh Blender process')
    bpy.ops.import_scene.gltf(filepath=str(GLB))
    sc=bpy.context.scene
    bpy.context.view_layer.update()
    assert set(sc.objects.keys())==set(PARTS+['FlightLine','Pad1','Pad2','Pad3'])
    assert not sc.objects['FlightLine'].parent
    rows=[]; low=[]; high=[]; counts={};used=set()
    for k in ['FlightLine']+PARTS+['Pad1','Pad2','Pad3']:
        ob=sc.objects[k];par=ob.parent.name if ob.parent else '—'
        if k!='FlightLine':assert par=='FlightLine'
        origin=ob.matrix_world.translation
        expected=CEN if k=='Radar' else PADS[int(k[-1])-1] if k.startswith('Pad') else (0,0,0)
        assert (origin-V(expected)).length<.00001
        assert ob.matrix_local.to_quaternion().angle<1e-5
        assert (ob.scale-V((1,1,1))).length<1e-5
        matlist='—'
        report(k,ob.type,'parent',par,'origin',vec(origin))
        if k in PARTS:
            assert ob.type=='MESH'
            mesh=ob.data;mesh.calc_loop_triangles()
            counts[k]=len(mesh.loop_triangles)
            assert len(mesh.uv_layers)==1
            pts=np.array([ob.matrix_world@v.co for v in mesh.vertices])
            lo=pts.min(axis=0);hi=pts.max(axis=0)
            low.append(lo);high.append(hi)
            assert lo[2]>=-1e-6 and hi[2]<=2.4
            assert max(abs(pts[:,:2].ravel()))<=2.000001
            if k=='Rubble':assert hi[2]<=.5
            if k=='Scaffold':assert 1.32<=hi[2]<=1.49
            if k!='Radar':assert np.allclose(hi[:2]-lo[:2],[4,4],atol=.02)
            names=sorted(m.name for m in mesh.materials)
            used.update(names);matlist=', '.join(names)
            report('   ',counts[k],'triangles, bounds',vec(lo),'to',vec(hi),'materials',matlist)
        else:assert ob.type=='EMPTY' and ob.data is None
        rows.append(f'| `{k}` | {par} | {ob.type.lower()} | {vec(to_gltf(origin))} | {counts.get(k,0):,} | {matlist} |')
    total=sum(counts.values())
    bottom=np.min(low,axis=0);top=np.max(high,axis=0)
    size=GLB.stat().st_size
    report('TOTAL',total,'triangles, bounds',vec(bottom),'to',vec(top),'size',vec(top-bottom),'tiles')
    report('Materials',sorted(used))
    assert np.allclose(bottom,[-2,-2,0]) and np.allclose(top,[2,2,2.382])
    assert 12000<=total<=20000 and size<5000000
    assert used==set(MATS) and len(bpy.data.materials)==6
    gl,raw=read_binary()
    assert not any(gl.get(k) for k in ('cameras','animations','skins'))
    assert 'KHR_lights_punctual' not in gl.get('extensionsUsed',[])
    assert len(gl['images'])==3 and all('bufferView' in im for im in gl['images'])
    assert len(bpy.data.images)==3 and sorted(im.size[0] for im in bpy.data.images)==[1024,1024,2048]
    for im in bpy.data.images:report('Image',im.name,im.size[:])
    pct=coverage(sc)
    assert 8 <= pct <= 12
    report('Visible TeamColor %.2f%%'%pct)
    report('Size',size,'bytes')
    notes=f"""# USA Flight Line

The fresh Blender {bpy.app.version_string} import of `flight-line.glb` contains **{total:,} triangles** across all four meshes. The standing model uses {counts['Base']+counts['Radar']:,}. The file is **{size:,} bytes** ({size/1e6:.3f} MB).

## Placement

One unit equals one tile. The footprint measures 4 × 4 tiles. Height is 2.382 including the whip, with the dome at 2.299 and hangar at 1.344. The flat slab starts at zero and the pad sockets sit at 0.04.

- glTF bounds run from (−2, 0, −2) to (2, 2.382, 2). The front faces +Z and up is +Y.
- Blender bounds run from {vec(bottom)} to {vec(top)}. The front faces −Y and up is +Z.
- `Radar` turns around its local glTF Y axis through {vec(to_gltf(CEN))}, corresponding to Blender Z through {vec(CEN)}. No animation clips are included.
- Pad sockets are unrotated and numbered from the viewer’s left looking in from the apron.

## Hierarchy and material assignments

Positions use glTF coordinates. The root sits at ground centre. Materials are shared by the mesh nodes listed below.

| Node | Parent | Kind | Local pivot (X, Y, Z) | Triangles | Materials |
| --- | --- | --- | --- | ---: | --- |
{chr(10).join(rows)}

## State switching

Show `Base` and `Radar` for the standing building. Show only `Scaffold` during construction (1.41 tiles high) or only `Rubble` after destruction (0.466 tiles high). Each alternate mesh includes its own slab. The GLB contains all states so a generic viewer may display them together until the game applies visibility. The states preview shows construction on the left and destruction on the right.

## Textures and verification

All materials use one UV channel and the same embedded texture set. The script bakes surface colour at 2048 × 2048 (JPEG), roughness in the green channel at 1024 × 1024 (JPEG), and tangent-space normals at 1024 × 1024 (PNG). Matching components reuse UV regions. The grey #9A9A9A roof bays and entry canopy carry the team tint. A top-down depth test measured {pct:.2f}% visible team colour on the standing model.

Rebuild with `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_flight-line.py`. The script starts a second factory session, re-imports the GLB, checks geometry, hierarchy, pivots, materials and images, then renders the imported meshes at 50° elevation. Sand, camera and lighting exist only during rendering.

No requested deliverables were omitted. No flat-colour fallback was needed.
"""
    (OUT/'NOTES.md').write_text(notes)

def previews():
    sc=stage()
    sc.cycles.samples=10
    render(sc,OUT/'preview.png',['Base','Radar'],1536,1408)
    sc.cycles.samples=8
    # Two identical orthographic views. Join the rendered, display-referred
    # pixels without a second view transform or depending on any image library.
    w,h=1008,924
    panels=[]
    with tempfile.TemporaryDirectory(dir=OUT) as t:
        for k in ['Scaffold','Rubble']:
            path=Path(t)/(k+'.png')
            render(sc,path,[k],w,h)
            im=bpy.data.images.load(str(path))
            im.colorspace_settings.name='Non-Color'
            pixels=np.empty(w*h*4,dtype='f')
            im.pixels.foreach_get(pixels)
            panels.append(np.rint(clip(pixels.reshape(h,w,4)[:,:,:3])*255).astype('B'))
            bpy.data.images.remove(im)
    savepng(OUT/'preview-states.png',np.concatenate(panels,axis=1))
    report('Finished both previews.')

if __name__=='__main__':
    if '--check-flight-line' in sys.argv:
        audit()
        previews()
    else:
        build()
        # Validate in a clean process with no access to the generated scene.
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(SCRIPT),'--','--check-flight-line'],cwd=str(OUT),check=True)
