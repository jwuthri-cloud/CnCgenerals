"""SovietCryptoFarm | run with blender -b --factory-startup --python build.py

All dimensions below are tiles. Meshes are built directly in Z-up coordinates.
The texture baker uses repeatable, hand-mapped trim sheets and panel islands.
It needs no input files, external libraries, GPU, or Blender operator context.
"""
import os, sys, math, random, json, struct, zlib, subprocess
from math import sin, cos, pi, sqrt, atan2, tau
from pathlib import Path
from array import array
import bpy
from mathutils import Vector, Matrix, Quaternion

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
F = HERE / "crypto-farm.glb"
def log(*args):
    print(*args, flush=True)

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'NONE'

# ---------------------------------------------------------------------------
# Albedo and roughness baker. UVs are given 5px of extruded padding. Repeated
# manufactured parts share charts. Different finishes use different islands.
# ---------------------------------------------------------------------------
N = 2048
tiles = {}
def tile(key,x,y,w,h,col,kind='Steel',rough=.81):
    tiles[key] = (x,y,w,h,bytes.fromhex(col),kind,rough)

tile('wall',0,0,640,448,'928d7e','Concrete',.89)
tile('hall',640,0,768,448,'8a8678','Concrete',.88)
tile('pier',1408,0,224,448,'999282','Concrete',.88)
tile('stack',1632,0,416,448,'535942')
tile('roof',0,448,1024,384,'9c9688','Concrete',.865)
tile('slab',1024,448,384,384,'908a7d','Concrete',.865)
tile('soil',1408,448,320,384,'937450','Earth',.92)
tile('fire',1728,448,320,384,'544538','Earth',.935)
colors = ['51573f','774c39','737569','464d36']
for i,c in enumerate(colors):
    tile('rib'+str(i),512*i,832,512,224,c)
    tile('lid'+str(i),512*i,1056,512,224,c)
    tile('door'+str(i),224*i,1280,224,256,c)
tile('screen',896,1280,240,256,'232522','Dark',.84)
tile('shutter',1136,1280,352,256,'51573e')
tile('team',1488,1280,256,256,'898987','TeamColor')
tile('hatch',1744,1280,304,256,'555c43')
tile('olive',0,1536,320,256,'50563d')
tile('pale',320,1536,320,256,'62664d')
tile('iron',640,1536,320,256,'3d3e36','Dark',.76)
tile('band',960,1536,320,256,'858583','TeamColor')
tile('cement',1280,1536,320,256,'827d70','Concrete',.9)
tile('sack',1600,1536,256,256,'95805d','Earth',.91)
tile('wood',1856,1536,192,256,'846845','Earth',.87)
tile('black',0,1792,224,256,'1b1b19','Dark',.84)
tile('cable',224,1792,224,256,'282724','Dark',.8)
tile('oxide',448,1792,256,256,'744831')
tile('rim',704,1792,224,256,'767464')
tile('soot',928,1792,224,256,'2b2926','Dark',.92)
tile('burn',1152,1792,256,256,'504c43','Concrete',.92)
tile('pad',1408,1792,384,256,'746e60','Concrete',.875)
tile('blade',1792,1792,160,256,'898971')
tile('light',1952,1792,96,128,'e2bc7e','Glass',.54)
tile('strip',1952,1920,96,128,'a0987e')

def clamp(x):
    return max(0,min(255,int(x+.5)))

def field(w,h,sx,sy,r):
    # Bilinearly filtered lattice noise, with a random fractional origin
    nx = int(w/sx)+4
    grid = [r.uniform(-1,1) for _ in range(nx*(int(h/sy)+4))]
    startx,starty = r.random(),r.random()
    xs = [(int(f),f-int(f)) for f in (i/sx+startx for i in range(w))]
    result = []
    for y in range(h):
        fy = y/sy+starty
        j = int(fy)*nx
        a = fy-int(fy)
        row = [p+(q-p)*a for p,q in zip(grid[j:j+nx],grid[j+nx:j+2*nx])]
        result.extend(row[k]+b*(row[k+1]-row[k]) for k,b in xs)
    return result

def bake_tile(key, atlas, roughness):
    ox,oy,W,H,col,mat,rough = tiles[key]
    w,h = W-10,H-10
    r = random.Random('Karatau/'+key)
    top = key in ('roof','slab','pad')
    vertical = key in ('wall','hall','pier')
    concrete = mat=='Concrete'
    ground = key in ('soil','fire','burn')
    cloth = key=='sack'
    steel = mat in ('Steel','TeamColor')
    wood = key=='wood'
    metalpanel = key[:3] in ('rib','lid') or key.startswith('door') or key in ('shutter','team','hatch')
    weather = 1.54 if concrete or ground else 1.05 if steel else .76
    # Multiple frequencies for cast grain, aggregate, paint fade and drips.
    n1,n2,n3,n4 = [field(w,h,s,s,r) for s in (3,9,29,85)]
    drip = field(w,h,5 if not wood else 2,63,r)
    grain = field(w,h,1.2,23,r)
    base = list(col)
    p = bytearray(w*h*3)
    rough_pixels = bytearray(w*h)
    for y in range(h):
        v = y/(h-1)
        vd = min(y,h-1-y)
        for x in range(w):
            u = x/(w-1)
            i = y*w+x
            d = min(vd,x,w-x-1)
            fine = r.uniform(-1,1)
            m = n3[i]*.6+n4[i]*.7
            micro = 5*n1[i]+6*n2[i]+7*m+8*fine
            shade = micro*weather
            warm = 0
            if concrete:
                if vertical:
                    wet = .5+drip[i]*.76+grain[i]*.34-.36*n2[i]
                    shade -= max(0,wet)*max(0,(v**2*36-6+m*16))
                    shade += 4*grain[i]+drip[i]*7-21*(1-v)**3
                    warm += max(0,.32-v+m*.06)*48
                if top:
                    shade += n2[i]*5-4-max(.0,drip[i]+.83*n2[i]+.4*fine)*7
                shade -= max(0,n1[i]*.5-fine*.6-.69)*89
                shade -= max(0,(18-d)/18)*26
                if d < 1.2 + 3*m + 3*n1[i]+fine*2:
                    shade -= 12 + 15*n2[i]
            if ground:
                shade += micro*.56 + 16*m
                if key=='fire':
                    shade += min(1,max(0,((u-.5)**2+(v-.5)**2)*3+.29*m))*76-43
            if cloth:
                shade += 4*((x%2)+(y%2)-1)-20*max(0,1-d/14)
            if wood:
                shade += 7*drip[i]+grain[i]*18
            if steel:
                if key.startswith('lid') or key=='team':
                    shade += 6
                shade += 2.8*grain[i]+2*drip[i]
                if key=='shutter': shade-=.5*(1-v)**2*32
                if key=='stack':
                    shade -= 54*max(0,(v-.64)*3+drip[i]*.12 + m*.22)**1.4
                    shade += 4*drip[i]
                if metalpanel:
                    shade -= max(0,drip[i]+.4*m+.3*grain[i])*v*v*23
                    warm += max(0,.24-v+m*.09)*52
                # Broken, dark paint edges, with occasional exposed primer
                q = max(0,1-d/(5+4*n2[i]))
                shade -= 24*q
                if d < max(0,.6+2*n1[i]+2*m+fine*1.7):
                    shade -= 19
                    warm += 6
                if m+.45*n2[i]+.26*n1[i] > 1.19:
                    shade -= 15
                    warm += 10
            if key.startswith('rib') or key.startswith('lid'):
                # Stamped ribs with a bevel on each side
                s = (u-.045)/.91
                k = (s*(16 if key.startswith('rib') else 20))%1
                if 0<s<1 and .067<v<.933:
                    f = min(1, (min(v,1-v)-.067)*37)
                    shade += f*(-25 if k<.1 else -12 if k<.49 else 12 if k<.61 else 2)
                    if key.startswith('lid'): shade += 2
                elif .043 < min(v,1-v) < .055: shade -= 25
            if key=='screen':
                if x%7<2 or y%7<2: shade+=34 if (x+y)%7 else 23
                else: shade -= 12
                if (y+1)%32<4: shade -= 10
            if key=='sack':
                shade-= 8 if 3<=d<=4 else 0
            if key=='soot': shade += 10*m - v*14
            if key=='light': shade+=30*(1-d/45)
            b = i*3
            p[b]=clamp(base[0]+shade+warm)
            p[b+1]=clamp(base[1]+shade+warm*.47)
            p[b+2]=clamp(base[2]+shade-warm*.22)
            rough_pixels[i] = clamp(rough*255+(micro*.8+7*m)+warm*.38)
    # The paint layer is composited in byte space to match the sRGB palette.
    def dab(x,y,ink,a):
        if 0<=x<w and 0<=y<h:
            j=3*(y*w+x)
            for q in range(3):
                p[j+q]=int(p[j+q]*(1-a)+ink[q]*a+.5)
    dark=(22,19,15)
    lite=(202,189,158)
    rust=(95,46,19)
    def rect(x0,y0,x1,y1,c=dark,a=.5):
        for yy in range(max(0,y0),min(y1,h)):
            for xx in range(max(0,x0),min(x1,w)):
                dab(xx,yy,c,a)
    def dot(x,y,rad,c=dark,a=.5):
        for yy in range(y-rad,y+rad+1):
            for xx in range(x-rad,x+rad+1):
                if (yy-y)**2+(xx-x)**2<=rad*rad: dab(xx,yy,c,a)
    def streak(x,y,size,c=rust,af=.6):
        for j in range(size):
            a=af*(1-j/size)**1.4*r.uniform(.6,1)
            for i in range(-4,5):
                dab(x+i,y-j,c,a*(1-abs(i)/5)**1.7)
            if r.random()<.08: x+=r.choice([-1,1])
    def bolt(x,y,rad=3):
        if r.random()<.62: streak(x,y,r.randint(25,119))
        dot(x,y-1,rad+1,dark,.7)
        dot(x,y,rad,lite,.37)
        dot(x,y-1,max(1,rad-2),dark,.85)
    def bevel(x,y,X,Y,depth=1):
        rect(x-2,y-2,X+2,y+1,dark,.6)
        rect(x,Y,X,Y+2,lite,.32)
        rect(x-2,y,x+1,Y,dark,.55)
        rect(X,y,X+2,Y,lite,.22)
        rect(x+2,y+2,X-1,Y-1,dark,.12*depth)
    if vertical or top or key=='cement':
        step = h//(5 if vertical else 3)
        for y in range(step,h-5,step):
            rect(0,y-1,w,y,dark,.33)
            rect(0,y,w,y+1,lite,.39)
            rect(0,y,w,min(y+step,h),dark,r.random()*.05)
            for x in range(r.randint(30,220),w,233):
                rect(x-1,y,x,y+step,dark,.29)
                rect(x,y,x+1,y+step,lite,.21)
        if vertical:
            for x in range(25,w,136):
                for y in range(35,h,step*2):
                    dot(x,y-1,4,lite,.38)
                    dot(x,y,3,dark,.64)
                    streak(x,y,r.randint(35,100),dark,.22)
            for _ in range(w//16):
                streak(r.randrange(w),h-1,r.randint(45,277),dark,.3)
            rect(0,h-11,w,h,dark,.23)
        if key=='roof':
            for x in (31,w//3,w*2//3,w-31):
                rect(x,0,x+2,h,dark,.58)
                rect(x+2,0,x+4,h,lite,.38)
                for y in range(19,h,75): bolt(x+9,y)
            for y in (30,h-30):
                rect(0,y,w,y+2,dark,.49)
                rect(0,y+2,w,y+4,lite,.4)
        if key=='pad':
            for x in range(30,w,90): rect(x,0,x+2,h,dark,.45)
        def fracture(x,y,L,dx,dy,branch=False):
            for k in range(L):
                if k%10==0: a,b=r.uniform(-1,1),r.uniform(-.42,.42)
                x+=dx+a+r.uniform(-.9,.9)
                y+=dy+b+r.uniform(-.7,.7)
                xx,yy=int(x),int(y)
                if not (0<=xx<w and 0<=yy<h): break
                f=(1-k/L)**.47
                dab(xx-1,yy,lite,.36*f)
                dab(xx,yy,dark,.85*f)
                dab(xx+1,yy,dark,.37*f)
                if r.random()<.026 and not branch:
                    fracture(x,y,r.randint(11,51),dx+r.choice([-1,1]),dy*.46,True)
        for _ in range(w//162+1):
            dx,dy=r.uniform(-.7,.7),r.choice([-1,1])
            fracture(r.randrange(w),0 if dy>0 else h-1,r.randint(59,201),dx,dy)
        for _ in range(w//4):
            x=r.randrange(w)
            dot(x,r.choice([0,h-1])+r.randint(-2,2),r.randint(1,5),dark,r.random()*.45)
    if metalpanel:
        for y in (8,h-8):
            for x in (9,w-9): bolt(x,y)
        for _ in range(w//16):
            x = r.randrange(w)
            streak(x,h-1,r.randint(5,55),rust,.38)
    if key.startswith('door') or key=='shutter':
        rect(w//2-3,0,w//2+3,h,dark,.83)
        for x in (0,w//2):
            for j in range(4):
                y=17+j*54
                bevel(x+11,y,x+w//2-11,y+30)
                rect(x+12,y+27,x+w//2-11,y+31,dark,.35)
                rect(x+12,y+1,x+w//2-11,y+4,lite,.2)
            for y in (25,h//2,h-25):
                k=6 if not x else w-7
                streak(k,y,70)
                rect(k-4,y-6,k+5,y+6,dark,.75)
                bolt(k,y)
    if key in ('team','hatch'):
        bevel(13,13,w-13,h-13)
        for y in (23,h-23):
            for x in (24,w//2,w-24): bolt(x,y,4)
    if key=='wood':
        for x in range(11,w,33):
            rect(x,0,x+2,h,dark,.63)
            rect(x+2,0,x+3,h,lite,.45)
            for y in (9,h-10):dot(x+7,y,2,dark,.7)
    if key=='stack':
        for x in range(10,w,101):
            rect(x,0,x+1,h,dark,.6)
            rect(x+1,0,x+3,h,lite,.17)
            for y in range(40,h,75): bolt(x+6,y)
    if key in ('rib0','rib1','rib2','rib3','lid0','lid1','lid2','lid3'):
        for x in range(20,w,59):
            for y in (6,h-6): bolt(x,y,2)
    # Copy gutters, and downsample the microsurface layer 2:1
    for y in range(H):
        sy=max(0,min(h-1,y-5))
        a=3*((oy+y)*N+ox)
        row=p[sy*w*3:(sy+1)*w*3]
        atlas[a:a+W*3]=row[:3]*5+row+row[-3:]*5
        if not y%2:
            a=((oy+y)//2)*(N//2)+ox//2
            line=rough_pixels[sy*w:(sy+1)*w]
            roughness[a:a+W//2]=(line[:1]*5+line+line[-1:]*5)[::2]

def write_png(file,n,data,channels):
    def chunk(t,d):
        return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d))
    block=n*channels
    rows=b''.join(b'\0'+data[j*block:(j+1)*block] for j in reversed(range(n)))
    file.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',n,n,8,2 if channels==3 else 0,0,0,0))+
                     chunk(b'IDAT',zlib.compress(rows,3))+chunk(b'IEND',b''))

maps = [HERE/'.farm-color.png', HERE/'.farm-rough.png']
def bake():
    log('Baking surface finishes...')
    atlas=bytearray(N*N*3)
    roughness=bytearray(N*N//4)
    for key in tiles: bake_tile(key,atlas,roughness)
    write_png(maps[0],N,atlas,3)
    write_png(maps[1],N//2,roughness,1)
    log('Atlases baked')

materials={}
def prepare_materials():
    base,rough = [bpy.data.images.load(str(file)) for file in maps]
    base.name='Karatau - Albedo'
    rough.name='Karatau - Microsurface'
    rough.colorspace_settings.name='Non-Color'
    for name in ('Concrete','Steel','Dark','Earth','TeamColor','Glass'):
        m=bpy.data.materials.new(name)
        materials[name]=m
        nodes=m.node_tree.nodes
        bs=nodes.get('Principled BSDF')
        bs.inputs['Metallic'].default_value=.08 if name in ('Steel','TeamColor','Dark') else 0
        a=nodes.new('ShaderNodeTexImage')
        a.image=base
        a.location=(-635,280)
        b=nodes.new('ShaderNodeTexImage')
        b.image=rough
        b.location=(-650,-120)
        sep=nodes.new('ShaderNodeSeparateColor')
        sep.location=(-305,-160)
        link=m.node_tree.links.new
        link(a.outputs['Color'],bs.inputs['Base Color'])
        link(b.outputs['Color'],sep.inputs[0])
        link(sep.outputs[1],bs.inputs['Roughness'])

# ---------------------------------------------------------------------------
# Indexed mesh writer. Coordinates on the surface are in the [0,1] chart.
# ---------------------------------------------------------------------------
def empty(name,parent=None,at=(0,0,0)):
    ob=bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent=parent
    ob.location=at
    ob.empty_display_size=.07
    return ob

class Part:
    def __init__(self,name):
        self.name=name
        self.v=[]
        self.f=[]
        self.tex=[]
        self.smooth=[]
        self.uv=array('f')
        self.n=0
    def ring(self,points):
        start=len(self.v)
        self.v.extend(tuple(p) for p in points)
        return list(range(start,len(self.v)))
    def face(self,indices,finish,uv=None,smooth=False):
        if not finish: return
        if uv is None:
            uv=[(0,0),(1,0),(1,1),(0,1)][:len(indices)]
        x,y,w,h,col,mat,rough=tiles[finish]
        self.f.append(indices)
        self.tex.append(mat)
        self.smooth.append(smooth)
        self.n+=len(indices)-2
        assert len(indices)==len(uv), (indices,uv)
        for u,v in uv:
            self.uv.extend(((x+5.5+(w-11)*u)/N,(y+5.5+(h-11)*v)/N))
    def link(self,lower,upper,finish):
        for i in range(len(lower)):
            j=(i+1)%len(lower)
            t=finish if isinstance(finish,str) else finish[i]
            self.face([lower[i],lower[j],upper[j],upper[i]],t)
    def cap(self,loop,finish,invert=False):
        if not finish: return
        ring=loop[::-1] if invert else loop
        xs,ys,_=zip(*(self.v[i] for i in ring))
        a,b=min(xs),min(ys)
        dx,dy=max(xs)-a,max(ys)-b
        self.face(ring,finish,[((x-a)/dx,(y-b)/dy) for x,y in zip(xs,ys)])
    def output(self,parent,origin=(0,0,0)):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.f)
        mesh.update()
        subset=list(dict.fromkeys(self.tex))
        for mat in subset: mesh.materials.append(materials[mat])
        mesh.polygons.foreach_set('material_index',[subset.index(m) for m in self.tex])
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        layer=mesh.uv_layers.new(name='Atlas')
        layer.uv.foreach_set('vector',self.uv)
        mesh.update()
        obj=bpy.data.objects.new(self.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent=parent
        obj.location=origin
        log('Mesh',obj.name,self.n)
        return obj

def rect(x,y,z,w,d,c=0,rot=0):
    a,b=w/2,d/2
    pts= [(-a,-b),(a,-b),(a,b),(-a,b)] if not c else [
        (-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]
    C,S=cos(rot),sin(rot)
    return part.ring([(x+C*u-S*v,y+S*u+C*v,z) for u,v in pts])

def box(x,y,z,w,d,h,t,top=None,*,cut=0,rot=0,bottom=False,taper=0,sides=None,shift=(0,0)):
    lo=rect(x,y,z-h/2,w,d,cut,rot)
    hi=rect(x+shift[0],y+shift[1],z+h/2,w-2*taper,d-2*taper,cut,rot)
    part.link(lo,hi,sides or t)
    part.cap(hi,t if top is None else top)
    if bottom: part.cap(lo,t,True)

def rod(a,b,width,t,depth=None,ends=False):
    # Box-section beams, including tilted and raked members
    a,b=Vector(a),Vector(b)
    q=(b-a).to_track_quat('Z','Y')
    u=q@Vector((width/2,0,0))
    v=q@Vector((0,(depth or width)/2,0))
    A,B=[part.ring([p-u-v,p+u-v,p+u+v,p-u+v]) for p in (a,b)]
    part.link(A,B,t)
    if ends:
        part.face(A[::-1],t)
        part.face(B,t)

def profile(x,y,steps,n=16,cap=None,base=None,transform=None,phase=0):
    # Radial profile: local height, radius, material from previous ring
    directions=[(cos(phase+tau*i/n),sin(phase+tau*i/n)) for i in range(n)]
    for k,entry in enumerate(steps):
        z,r=entry[:2]
        points=[(x+r*c,y+r*s,z) for c,s in directions]
        current=part.ring([transform(p) for p in points] if transform else points)
        if k:
            t=entry[2]
            v0,v1=entry[3:] or (0,1)
            for i in range(n):
                j=(i+1)%n
                part.face([prev[i],prev[j],current[j],current[i]],t,
                        [(i/n,v0),((i+1)/n,v0),((i+1)/n,v1),(i/n,v1)],z!=prevz)
        elif base:
            part.face(current[::-1],base,[(.5+.5*c,.5+.5*s) for c,s in directions[::-1]])
        prev=current
        prevz=z
    if cap: part.face(current,cap,[(.5+.5*c,.5+.5*s) for c,s in directions])

def pipe(points,r,t,n=6,ends=False):
    v=list(map(Vector,points))
    axes=[(b-a).normalized() for a,b in zip(v,v[1:])]
    tangent=axes[0]
    for k,p in enumerate(v):
        T=(axes[max(0,k-1)]+axes[min(k,len(axes)-1)]).normalized()
        if not k: U=T.orthogonal().normalized()
        else: U=tangent.rotation_difference(T)@U
        tangent=T
        V=T.cross(U)
        ring=part.ring([p+r*(cos(i*tau/n)*U+sin(i*tau/n)*V) for i in range(n)])
        if k:
            for i in range(n):
                j=(i+1)%n
                part.face([old[i],old[j],ring[j],ring[i]],t,
                          [(i/n,0),((i+1)/n,0),((i+1)/n,1),(i/n,1)],True)
        if ends and k in (0,len(v)-1):
            uv=[(.5+.5*cos(i*tau/n),.5+.5*sin(i*tau/n)) for i in range(n)]
            part.face(ring if k else ring[::-1],t,uv)
        old=ring

def panel(points,finish):
    part.face(part.ring(points),finish)

def railing(a,b,z,num,h=.113,bar=.015):
    x,y=a
    dx,dy=b[0]-x,b[1]-y
    for i in range(num+1):
        box(x+dx*i/num,y+dy*i/num,z+h/2,bar,bar,h,'olive',False)
    for e in (h*.47,h):
        rod((*a,z+e),(*b,z+e),bar,'olive',ends=True)

def ladder(x,y,z0,z1,n,axis='X',w=.164):
    def railpoint(dx,z):
        return (x+dx,y,z) if axis=='X' else (x,y+dx,z)
    for dx in (-w/2,w/2):
        box(*railpoint(dx,(z0+z1)/2),.018,.018,z1-z0,'olive')
    for i in range(n):
        z=z0+.04+(z1-z0-.08)*i/(n-1)
        rod(railpoint(-w/2,z),railpoint(w/2,z),.013,'rim')

def grab(x,y,z,w=.115,t='iron'):
    for d in (-1,1):
        box(x+d*w/2,y,z+.012,.012,.012,.027,t,False)
    box(x,y,z+.027,w+.012,.013,.012,t,bottom=True)

def lamp(x,y,z):
    box(x,y+.011,z,.132,.05,.076,'iron',bottom=True)
    box(x,y-.018,z,.106,.028,.05,'light',bottom=True)
    for i in (-1,0,1):
        box(x+.032*i,y-.034,z,.006,.007,.056,'iron',False)
    box(x,y-.014,z+.036,.148,.079,.012,'olive',bottom=True)


# ---------------------------------------------------------------------------
# Refrigerated container banks. Cowl, finger guard and mounting flange stay
# fixed. Each swept impeller is built at zero in its own coordinate system.
# ---------------------------------------------------------------------------
rotors=[]
def fan(x,y,z,hidden):
    n=12 if hidden else 18
    profile(x,y,[(z-.002,.18),(z+.052,.18,'iron'),(z+.061,.17,'pale'),
                 (z+.061,.148,'rim'),(z+.004,.148,'black')],n,'black')
    spin=Part('Rotor_%02d'%(1+len(rotors)))
    rotors.append((spin,(x,y,z+.027)))
    for k in range(7):
        a=tau*k/7
        def p(r,phi,h):
            return (r*cos(a+phi),r*sin(a+phi),h)
        blade=spin.ring([p(.022,0,-.004),p(.112,.14,-.009),p(.139,.32,-.007),
                         p(.133,.65,.008),p(.099,.665,.011),p(.022,.51,.004)])
        spin.face(blade,'blade',[(0,0),(.72,0),(1,.2),(1,.86),(.72,1),(0,1)])
    vertices=[(.037*cos(a*tau/10),.037*sin(a*tau/10)) for a in range(10)]
    rings=[spin.ring([(u,v,h) for u,v in vertices]) for h in (-.012,.016)]
    spin.link(*rings,'iron')
    spin.cap(rings[1],'olive')
    if not hidden:
        for i in range(-3,4):
            d=i*.04
            a=sqrt(.153**2-d*d)
            rod((x-a,y+d,z+.059),(x+a,y+d,z+.059),.008,'iron')
        for d in (-.056,.056):
            rod((x+d,y-.144,z+.066),(x+d,y+.144,z+.066),.008,'rim')

def corrugated(x,y,z,t):
    # Fold the actual exposed sheets to the same pitch as the decal-free bake.
    a=[]
    for k in range(16):
        for f,depth in [(0,0),(.1,-.011),(.49,-.011),(.61,0)]:
            a.append((.045+.91*(k+f)/16,depth))
    a=[(0,0),*a,(1,0)]
    lo=part.ring([(x+1.035*(u-.5),y-d,z-.21) for u,d in a])
    hi=part.ring([(x+1.035*(u-.5),y-d,z+.21) for u,d in a])
    for i in range(len(a)-1):
        u,v=a[i][0],a[i+1][0]
        part.face([lo[i],lo[i+1],hi[i+1],hi[i]],t,[(u,0),(v,0),(v,1),(u,1)])

def container(side,row,z,c,hidden=False):
    x,y=side*.762,(-.742,-.267,.208)[row]
    roof=z+.45
    num=str(c)
    metal=('olive','oxide','rim','olive')[c]
    # The door end faces the outer service walk. Mesh intake at the bus end.
    ends=['rib'+num,'door'+num if side==1 else 'screen','rib'+num,'screen' if side==1 else 'door'+num]
    folded=row==0 or z>.8
    if folded: ends[0]=None
    box(x,y,z+.225,1.035,.426,.45,metal,'lid'+num,sides=ends)
    if folded: corrugated(x,y-.213,z+.225,'rib'+num)
    for s in (-1,1):
        box(x,y+s*.207,roof-.007,1.044,.023,.031,metal)
        if folded or s==1: box(x,y+s*.207,z+.013,1.044,.023,.028,metal)
        for end in (-1,1):
            box(x+end*.502,y+s*.202,z+.225,.039,.035,.451,metal)
            if not hidden:
                box(x+end*.497,y+s*.194,roof+.008,.058,.05,.02,'iron','iron')
    end=side*1.284
    for s in (-1,1):
        box(end,y+s*.092,z+.227,.019,.016,.424,'rim')
        box(end+side*.01,y+s*.119,z+.178,.022,.074,.019,'iron')
        for dz in (.046,.402):
            box(end,y+s*.092,z+dz,.031,.046,.024,'iron')
    # Fan, replaceable filter cassette and reinforcing frame
    fan(x+side*.182,y,roof,hidden)
    if not hidden:
        X=x-side*.243
        box(X,y,roof+.012,.362,.37,.033,'iron','team')
        box(X,y,roof+.035,.231,.263,.018,'iron','screen')
        for s in (-1,1):
            box(X,y+s*.128,roof+.051,.24,.016,.024,'band')
        for i in range(-3,4):
            # open-bottom triangular steel louvres
            u=X+.031*i
            panel([(u-.009,y-.123,roof+.063),(u+.009,y-.123,roof+.05),
                   (u+.009,y+.123,roof+.05),(u-.009,y+.123,roof+.063)],'pale')
            panel([(u-.009,y+.123,roof+.063),(u-.009,y-.123,roof+.063),
                   (u-.009,y-.123,roof+.044),(u-.009,y+.123,roof+.044)],'iron')
        if folded:
            box(x-side*.269,y-.22,z+.244,.298,.024,.215,metal,sides=['screen',metal,metal,metal])
            for i in (-1,0,1):
                box(x-side*.269,y-.237,z+.242+i*.059,.306,.023,.016,'iron')
    else:
        for s in (-1,1):
            box(x+s*.485,y,roof+.038,.057,.423,.076,'iron')
            box(x+s*.485,y,roof+.04,.06,.427,.024,'rim')

def banks():
    for s,cs in [(-1,[0,2,3,1]),(1,[1,3,0,0])]:
        box(s*.765,-.266,.178,1.085,1.456,.338,'hall','slab',cut=.041,taper=.016)
        box(s*.765,-.266,.32,1.066,1.441,.06,'iron','olive')
        for x in (-.277,.277):
            box(s*.765+x,-.988,.229,.345,.027,.097,'iron',sides=['screen','iron','iron','iron'])
        for row in range(3):
            container(s,row,.35,cs[row],row==2)
        container(s,2,.875,cs[3])


# ---------------------------------------------------------------------------
# Rear powerhouse and exhaust system
# ---------------------------------------------------------------------------
SMOKE=(-.756,.945,2.14)
def chimney():
    x,y,_=SMOKE
    box(x,y,1.233,.64,.609,.12,'cement','slab',cut=.093,taper=.016)
    profile(x,y,[(1.288,.273),(1.343,.273,'iron'),(1.343,.246,'olive'),
                 (1.464,.196,'olive'),(1.512,.184,'stack',.12,.23),
                 (2.009,.178,'stack',.23,.92),(2.022,.202,'iron'),(2.107,.202,'soot'),
                 (2.107,.215,'soot'),(2.14,.215,'soot'),(2.14,.161,'iron'),
                 (2.112,.154,'soot'),(1.839,.154,'black')],20,'black')
    for z,r in [(1.485,.208),(1.707,.201),(1.926,.199)]:
        profile(x,y,[(z-.023,.17),(z-.023,r,'iron'),(z+.022,r,'band'),
                     (z+.022,.173,'band')],20)
        for a in (0,pi):
            box(x+cos(a)*r,y,z,.039,.062,.052,'band','team')
            pipe([(x+cos(a)*r,y-.041,z),(x+cos(a)*r,y+.041,z)],.012,'iron',5,True)
    # Twin exhaust elbows
    for i in (-1,1):
        Y=y+i*.092
        pipe([(x+.379,Y,1.171),(x+.379,Y,1.351),(x+.361,Y,1.397),
              (x+.31,Y,1.425),(x+.166,Y,1.425)],.058,'pale',9)
        pipe([(x+.285,Y,1.425),(x+.249,Y,1.425)],.065,'iron',10,True)

def generator():
    # Sloping walls and two deep, overhanging cap courses
    box(0,.934,.552,2.653,.878,1.092,'hall','cement',taper=.076,cut=.085)
    box(0,.939,1.062,2.605,.838,.092,'iron','cement',cut=.087,bottom=True)
    box(0,.939,1.132,2.687,.877,.128,'wall','roof',cut=.091,taper=.014,bottom=True)
    box(0,.568,.673,.492,.093,.74,'olive',sides=['shutter','olive','olive','olive'])
    for x in (-.217,.217): box(x,.521,.68,.044,.052,.73,'iron')
    for s in (-1,1):
        # Louvered air inlets on the end walls
        box(s*1.282,.94,.894,.047,.509,.306,'iron',
            sides=['iron','screen','iron','screen'])
        for i in range(6):
            box(s*1.305,.94,.783+i*.046,.074,.524,.019,'olive','pale',bottom=True)
        X=s*.799
        box(X,.565,.965,.806,.054,.169,'iron',sides=['screen','iron','iron','iron'])
        for i in range(3):
            box(X,.525,.9+i*.05,.811,.049,.019,'olive','pale')
    # Service hatch and rooftop intake gallery
    box(.035,.947,1.214,.525,.484,.046,'iron','iron',cut=.043)
    box(.035,.947,1.252,.502,.463,.054,'olive','team',cut=.044,taper=.011)
    grab(.048,.942,1.279,.132)
    for y in (.839,1.055): box(-.217,y,1.256,.055,.088,.031,'iron')
    box(.816,.928,1.24,.8,.545,.092,'cement','slab',cut=.045,taper=.021)
    box(.816,.928,1.294,.722,.482,.037,'iron','screen')
    for k in range(13):
        X=.816+(k-6)*.053
        box(X,.928,1.333,.029,.48,.046,'olive','pale',shift=(.018,0))
    for y in (.72,.928,1.137):
        box(.816,y,1.354,.744,.018,.025,'iron','olive')
    railing((-.501,1.313),(1.14,1.313),1.19,5,.129)
    railing((-1.267,.71),(-1.267,1.219),1.19,2,.124)
    ladder(1.36,.933,.799,1.32,6,'Y',.21)
    for s in (-1,1): box(1.311,.933+s*.105,1.31,.108,.018,.02,'olive',bottom=True)
    for s in (-1,1): box(1.265,.933+s*.105,1.244,.018,.018,.129,'olive')
    lamp(0,.498,1.096)
    chimney()

def distribution():
    # A trunk that steps up to the rear pair, with branch feeds and saddles.
    for s in (-1,1):
        box(s*.104,-.213,.682,.022,1.424,.122,'olive')
        for y in (-.84,-.385,.065,.423):
            box(s*.097,y,.374,.032,.04,.639,'iron')
        for y in (-.752,-.275,.19):
            box(s*.202,y,.646,.156,.226,.165,'iron','olive')
            for k in (-1,1):
                pipe([(s*.056,y+.041*k,.713),(s*.127,y+.041*k,.75),
                    (s*.171,y+.041*k,.75),(s*.208,y+.041*k,.714)],.023,'cable',5)
    box(0,-.919,.174,.201,.102,.193,'iron','olive')
    box(0,-.201,.65,.208,1.44,.063,'iron')
    for i in range(4):
        x=(i-1.5)*.045
        pipe([(x,-.923,.103),(x,-.923,.634),(x,-.895,.693),(x,-.841,.715),
              (x,.179,.715),(x,.29,.753),(x,.49,1.008),(x,.617,1.056)],
             .021,('cable','black','oxide','cable')[i],7)
    for y in (-.816,-.539,-.214,.071):
        box(0,y,.74,.236,.028,.024,'rim')
    for s in (-1,1):
        box(.184*s,.299,1.032,.131,.124,.186,'olive','rim')
        pipe([(.042*s,.372,.886),(.11*s,.339,1.045),(.227*s,.31,1.051)],.039,'black')
    # The return run is on the floor and continues into the two foundations.
    for i in range(3):
        d=.054*i
        pipe([(-.535,-.939,.109),(-.535-d,-1.024-d,.096),(-.426,-1.085-d,.079),
              (.398,-1.085-d,.079),(.501+d,-1.021-d,.091),(.502,-.928,.109)],
             .025,'cable' if i!=1 else 'oxide')
    for i in (-1,1):
        pipe([(i*.043,-.956,.151),(i*.043,-1.038,.119),(i*.133,-1.087,.078)],.027,'black',5)
    for x in (-.346,.322):
        box(x,-1.141,.08,.036,.175,.082,'iron','rim')


# ---------------------------------------------------------------------------
# Security perimeter. Local -Y is outward in each of the four wall frames.
# ---------------------------------------------------------------------------
def local(u,v,angle):
    return (u*cos(angle)-v*sin(angle),u*sin(angle)+v*cos(angle))

def wallbay(a,b,angle,z=.806):
    w=b-a
    x,y=local((a+b)/2,-1.354,angle)
    box(x,y,z*.47,w,.106,z*.94,'wall','cement',taper=.008,rot=angle)
    box(x,y,z-.057,w-.018,.115,.043,'iron',False,rot=angle)
    box(x,y,z-.025,w-.01,.133,.062,'cement','slab',rot=angle,taper=.008,bottom=True)

def pier(u,angle,z=.844):
    x,y=local(u,-1.39,angle)
    box(x,y,z/2,.185,.219,z,'pier','slab',taper=.031,rot=angle)
    box(x,y,z-.025,.167,.206,.064,'cement','slab',taper=.007,rot=angle)
    x,y=local(u,-1.475,angle)
    box(x,y,.613,.074,.023,.273,'olive','iron',rot=angle,shift=local(0,.009,angle))
    for z in (.509,.694):
        px,py=local(u,-1.485+(z-.509)*.04,angle)
        box(px,py,z,.031,.018,.026,'iron','rim',rot=angle)

def perimeter():
    for s in (-1,1):
        wallbay(s*.531 if s>0 else -1.41,1.41 if s>0 else -.531,0)
        pier(s*.531,0,.863)
    for a in (pi/2,pi,-pi/2):
        for u in (-.945,0,.945): wallbay(u-.473,u+.473,a)
        for u in (-.47,.47): pier(u,a)
    for s in (-1,1):
        for t in (-1,1):
            box(1.371*s,1.371*t,.422,.258,.258,.844,'pier','slab',cut=.041,taper=.032)
            box(1.371*s,1.371*t,.825,.23,.23,.071,'cement','slab',cut=.037,taper=.009)
            box(1.371*s,1.371*t,.867,.157,.157,.022,'iron','team',cut=.025)

def gate():
    # Paired retracting armoured leaves with a recessed header and a deep sill
    box(0,-1.371,.39,.974,.084,.698,'olive','olive',sides=['shutter','olive','shutter','olive'])
    for s in (-1,1):
        box(s*.449,-1.375,.419,.085,.167,.787,'band','team')
        box(s*.229,-1.427,.128,.411,.042,.122,'olive','pale')
        box(s*.021,-1.423,.402,.031,.032,.645,'iron')
        box(s*.074,-1.445,.425,.11,.035,.081,'olive','rim')
        box(s*.32,-1.427,.318,.031,.032,.213,'iron')
        lamp(s*.532,-1.444,.79)
        for dz in (.246,.612):
            box(s*.385,-1.437,dz,.144,.046,.059,'iron','pale')
            box(s*.325,-1.465,dz,.038,.023,.067,'rim')
        box(s*.381,-1.431,.732,.072,.029,.043,'iron')
        box(s*.47,-1.467,.379,.054,.023,.406,'iron','olive')
    box(0,-1.368,.767,.985,.155,.084,'olive','band',bottom=True)
    box(0,-1.461,.425,.077,.047,.177,'iron','olive')
    box(0,-1.372,.058,1,.216,.067,'cement','slab')

def dirtbank(u,angle,w,height,seed):
    r=random.Random(seed)
    course=[]
    for i in range(10):
        f=i/9
        x=u+(f-.5)*w
        h=height*min(1,.15+f*4,.13+(1-f)*4)*r.uniform(.68,1.14)
        pts=[(x,-1.491-r.random()*.009,.001),(x,-1.441,h*.65),(x,-1.407,h),(x,-1.371,h*.76)]
        course.append(part.ring([(*local(a,b,angle),z) for a,b,z in pts]))
    for i in range(9):
        for j in range(3):
            part.face([course[i][j],course[i+1][j],course[i+1][j+1],course[i][j+1]],'soil',
                      [(i/9,j/3),((i+1)/9,j/3),((i+1)/9,(j+1)/3),(i/9,(j+1)/3)])
    part.face(course[0],'soil')
    part.face(course[-1][::-1],'soil')

def sandbag(x,y,z,rot,r):
    # A slack six-sided sack, with flattened ends and a tucked underside
    w,d=r.uniform(.184,.209),r.uniform(.099,.11)
    c,s=cos(rot),sin(rot)
    P=[(-.51,-.29),(-.18,-.515),(.49,-.397),(.52,.31),(.074,.527),(-.49,.412)]
    for k,(scale,h) in enumerate([(.76,-.041),(1.06,.001),(.69,.045)]):
        pts=[]
        for a,b in P:
            u,v=a*w*scale,b*d*scale
            pts.append((x+c*u-s*v,y+c*v+s*u,z+h+r.uniform(-.007,.007)))
        loop=part.ring(pts)
        if k: part.link(old,loop,'sack')
        if k: part.smooth[-6:]=[True]*6
        old=loop
    part.cap(loop,'sack')

def berms():
    for i,a in enumerate((pi*.5,pi,-pi*.5)):
        for j,u in enumerate((-.903,.016,.925)):
            dirtbank(u,a,.87,.248,20*i+j)
    r=random.Random(820)
    for s in (-1,1):
        dirtbank(s*.923,0,.77,.155,37+s)
        for k in range(3):
            for j in range(3-k):
                sandbag(s*(.727+j*.193+k*.098),-1.431+k*.004,.128+k*.07,r.uniform(-.097,.097),r)
        for i in range(3):
            sandbag(1.374*s,-1.07+i*.192,.841,pi/2+r.uniform(-.092,.092),r)

def full():
    global part
    part=Part('Building')
    box(0,0,.024,2.84,2.84,.048,'cement','pad',cut=.081,bottom=True)
    for func in (banks,generator,distribution,perimeter,gate,berms):
        before=part.n
        func()
        log(func.__name__,part.n-before)
    building=part.output(root)
    fans=empty('Fans',building)
    for obj,pos in rotors: obj.output(fans,pos)
    empty('Smoke',building,SMOKE)
    return building


# ---------------------------------------------------------------------------
# Preview stage, added AFTER the GLB is written.
# ---------------------------------------------------------------------------
def stage():
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=24
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.072
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=-.05
    world=bpy.data.worlds.new('Noon')
    scene.world=world
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.81,.879,1.0,1)
    bg.inputs[1].default_value=.84
    light=bpy.data.lights.new('Sun','SUN')
    light.energy=3.83
    light.angle=math.radians(3)
    light.color=(1,.928,.815)
    sun=bpy.data.objects.new('Sun',light)
    scene.collection.objects.link(sun)
    sun.rotation_euler=Vector((.476,.413,-1)).to_track_quat('-Z','Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,-.002))
    sand=bpy.data.materials.new('Desert | preview only')
    tree=sand.node_tree
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=1
    def feed(node,slot,src):
        if isinstance(src,(int,float,tuple)): node.inputs[slot].default_value=src
        else: tree.links.new(src,node.inputs[slot])
    def node(kind,args,output=0):
        a=tree.nodes.new('ShaderNode'+kind)
        for name,s in args.items(): feed(a,name,s)
        return a.outputs[output]
    loc=node('TexCoord',{},'Object')
    def noise(k,detail):
        return node('TexNoise',{'Vector':loc,'Scale':k,'Detail':detail,'Roughness':.715})
    n0=noise(1.8,7)
    n1=noise(110,3)
    mix=node('MixRGB',{0:.47,1:n0,2:n1})
    tone=tree.nodes.new('ShaderNodeValToRGB')
    feed(tone,0,mix)
    for e,val,col in zip(tone.color_ramp.elements,(.305,.675),[( .196,.133,.078,1),(.534,.407,.26,1)]):
        e.position=val
        e.color=col
    # Irregular, locally eroded hairline cracks on the preview ground
    warp=node('TexNoise',{'Vector':loc,'Scale':8.8,'Detail':4.0},'Color')
    def vector(op,p,q):
        m=tree.nodes.new('ShaderNodeVectorMath')
        m.operation=op
        feed(m,0,p)
        feed(m,1,q)
        return m.outputs[0]
    cell=tree.nodes.new('ShaderNodeTexVoronoi')
    cell.voronoi_dimensions='2D'
    cell.feature='DISTANCE_TO_EDGE'
    feed(cell,'Vector',vector('ADD',loc,vector('MULTIPLY',warp,(.062,.062,.062))))
    feed(cell,'Scale',5.35)
    def remap(src,a,b):
        return node('MapRange',{'Value':src,'From Min':a,'From Max':b})
    hairline=remap(cell.outputs[0],.013,.002)
    strength=remap(n0,.405,.647)
    shadow=node('MixRGB',{0:strength,1:(0,0,0,1),2:hairline})
    feed(bs,'Base Color',node('MixRGB',{0:shadow,1:tone.outputs[0],2:(.208,.136,.078,1)}))
    feed(bs,'Normal',node('Bump',{'Height':n1,'Strength':.57,'Distance':.006}))
    bpy.context.object.data.materials.append(sand)
    cd=bpy.data.cameras.new('Ortho')
    camera=bpy.data.objects.new('Camera',cd)
    scene.collection.objects.link(camera)
    cd.type='ORTHO'
    scene.camera=camera
    elev=math.radians(50)
    az=math.radians(32)
    to_camera=Vector((sin(az)*cos(elev),-cos(az)*cos(elev),sin(elev)))
    camera.location=to_camera*12+Vector((0,0,.64))
    camera.rotation_euler=(-to_camera).to_track_quat('-Z','Y').to_euler()
    return Vector((cos(az),sin(az),0))

def render(file,w,h,span,samples=24):
    scene=bpy.context.scene
    scene.render.resolution_x=w
    scene.render.resolution_y=h
    scene.cycles.samples=samples
    scene.camera.data.ortho_scale=span
    scene.render.filepath=str(HERE/file)
    bpy.ops.render.render(write_still=True)


def export():
    bpy.ops.export_scene.gltf(filepath=str(F),export_format='GLB',export_yup=True,
        export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
        export_materials='EXPORT',export_texcoords=True,export_normals=True,
        export_apply=True,export_cameras=False,export_lights=False,
        export_animations=False,export_skins=False,export_morph=False,
        export_vertex_color='NONE', export_unused_images=False,check_existing=False)
    log('Exported',F.name,F.stat().st_size,'bytes')


# ---------------------------------------------------------------------------
# Replacement states. The construction crew has stripped the first forms and
# is working along the front face of the powerhouse on two staging levels.
# ---------------------------------------------------------------------------
def scaffold():
    global part
    part=Part('Scaffold')
    box(0,0,.032,2.94,2.94,.064,'cement','pad',bottom=True,cut=.063)
    for a,hs in zip([pi/2,pi,-pi/2],[(.235,.319,.532),(.511,.59,.664),(.43,.374,.228)]):
        for i,h in enumerate(hs):
            x,y=local((i-1)*.941,-1.373,a)
            box(x,y,(h+.057)/2,.928,.157,h-.057,'wall','slab',rot=a,taper=.011)
        for u in (-.471,.471):
            x,y=local(u,-1.374,a)
            box(x,y,.25,.162,.201,.492,'pier','slab',rot=a)
    for s in (-1,1):
        for t in (-1,1):
            h=.468+t*.17
            box(s*1.366,t*1.366,h/2,.22,.22,h,'pier','slab',taper=.016)
        box(s*.928,-1.373,.112,.796,.16,.162,'wall','slab')
        box(s*.526,-1.363,.203,.173,.185,.391,'pier','slab')
        for k in range(4):
            box(s*(.612+k*.173),-1.373,.231,.014,.014,.315,'oxide')
        box(s*.756,-.273,.14,1.082,1.435,.181,'hall','slab',cut=.042)
    # Partly cast hall shell, stop end on the right
    box(0,.916,.171,2.545,.794,.264,'hall','slab',taper=.019,cut=.07)
    box(-.308,1.225,.642,1.942,.135,.696,'wall','cement')
    box(.933,1.225,.428,.536,.135,.285,'wall','cement')
    for x,h in [(-1.195,.98),(1.193,.708)]:
        box(x,.923,(h+.3)/2,.134,.63,h-.3,'pier','slab')
    box(-.641,.618,.605,1.219,.147,.638,'wall','slab')
    box(-.185,.628,.748,.887,.211,.763,'wood','cement')
    for k in range(5):
        box(-.592+k*.198,.491,.741,.038,.053,.826,'wood')
    for z in (.536,.987):
        box(-.185,.46,z,.945,.046,.059,'iron')
    r=random.Random(79)
    for k in range(10):
        x=-1.167+.199*k
        box(x,1.222,1.052,.015,.018,r.uniform(.249,.537),'oxide')
    for k in range(4):
        x=.43+.212*k
        for y in (.565,.676):
            box(x,y,.678,.016,.016,r.uniform(.69,.959),'iron')
    for z in (.493,.734,.949):
        box(.747,.556,z,.848,.013,.013,'oxide')
    # Cross braces, guard rails and walk boards
    for y in (.074,.401):
        for x in (-1.231,-.431,.392,1.20):
            box(x,y,.751,.027,.027,1.403,'iron','rim')
            for h in (.567,1.096):
                box(x,y,h,.049,.052,.054,'olive')
        for z in (.545,1.077,1.418):
            box(-.012,y,z,2.502,.022,.025,'rim',bottom=True)
    for h in (.579,1.10):
        for x in (-1.231,-.431,.392,1.20):
            box(x,.237,h-.032,.04,.415,.04,'iron',bottom=True)
        for j in range(3):
            box(-.012,.125+.11*j,h,2.541,.101,.034,'wood',bottom=True)
        for x in (-1.22,.389):
            for i in (-1,1):
                rod((x,.06,h-.254-i*.239),(x+.791,.06,h-.254+i*.239),.019,'rim')
    ladder(.165,.065,.055,1.289,12,'X',.246)
    # Welded skids and a partly erected rack
    for x in (-1.206,-.32):
        for y in (-.861,-.463):
            box(x,y,.562,.047,.047,.661,'olive')
        box(x,-.661,.886,.048,.454,.045,'olive',bottom=True)
    for y in (-.861,-.463):
        for z in (.296,.875):
            box(-.761,y,z,.948,.058,.067,'olive','pale',bottom=True)
    rod((-1.18,-.842,.323),(-.341,-.842,.858),.025,'rim')
    # Palletised shutters and spare steel sections
    for x in (.489,1.062):
        box(x,-.312,.266,.065,.478,.07,'wood')
    for j in range(4):
        box(.765,-.321,.324+j*.054,.862,.429,.047,'wood',rot=.022*(j%3))
    for x in (.493,1.045):
        box(x,-.322,.441,.031,.452,.229,'iron')
    for j in range(5):
        box(.781,-.891+.054*j,.27,.872,.046,.073,'iron','rim')
    for x in (.572,.99): box(x,-.784,.281,.027,.279,.094,'olive')
    # Temporary diagonal props on the shutter
    for x in (-.544,-.214,.146):
        rod((x,.463,.862),(x,.155,.072),.024,'wood')
    for y in (-.861,-.463):
        for x in (-1.206,-.32):
            box(x,y,.263,.098,.094,.057,'iron','rim')
            box(x,y,.847,.066,.065,.092,'iron','rim')
    # Braced shuttering on the east return
    box(1.372,-.545,.322,.069,1.188,.438,'wood','rim')
    for i in range(5):
        y=-1.038+i*.242
        box(1.318,y,.31,.048,.041,.55,'iron')
        rod((1.304,y,.463),(1.13,y,.203),.032,'wood')
    return part.output(root)


def broken_bay(a,b,angle,h,r):
    n=6
    for k in range(n):
        u=a+(b-a)*k/(n-1)
        v=-1.362+r.uniform(-.014,.014)
        z=.055+h*r.uniform(.52,1.0)*(.24 if k in (2,3) else 1.)
        coords=[(u,v-.076,.01),(u,v-.069,z),(u,v+.072,z*r.uniform(.65,1.1)),(u,v+.079,.01)]
        seq=part.ring([(*local(i,j,angle),e) for i,j,e in coords])
        if k:
            for j in range(3):
                m,l=(k-1)/(n-1),k/(n-1)
                part.face([old[j],seq[j],seq[j+1],old[j+1]],('wall','cement','burn')[j],
                          [(m,0),(l,0),(l,1),(m,1)])
        else: part.face(seq,'cement')
        old=seq
    part.face(seq[::-1],'cement')
    x=(a+b)/2
    for s in (-1,1):
        pts=[(x+s*.315,.067),(x+s*.271,h*.7),(x+s*.153,h*.685+r.uniform(-.1,.133))]
        pipe([(*local(u,-1.365+r.uniform(-.04,.04),angle),max(z,.06)) for u,z in pts],.011,'oxide',4,True)

def fragment(r,x,y,z,w,d,h,rot,t,n=5):
    a,b=cos(rot),sin(rot)
    rise=r.uniform(-.49,.49)
    foot,top=[],[]
    for k in range(n):
        angle=(k+.25+r.uniform(-.214,.214))*tau/n
        u=w*.5*cos(angle)*r.uniform(.78,1.19)
        v=d*.5*sin(angle)*r.uniform(.8,1.17)
        dx,dy=a*u-b*v,b*u+a*v
        foot.append((x+dx,y+dy,max(.008,z+rise*h*cos(angle))))
        s=r.uniform(.68,1.14)
        top.append((x+s*dx,y+s*dy,z+h*(r.uniform(.72,1.18)+rise*cos(angle))))
    lo,hi=part.ring(foot),part.ring(top)
    part.link(lo,hi,'burn' if t=='burn' else 'cement')
    part.cap(hi,t)
    part.cap(lo,'burn',True)

def wreck(x,y,z,rot,finish):
    a,b=cos(rot),sin(rot)
    def P(u,v,k): return (x+u*a-v*b,y+v*a+u*b,k)
    points=[(-.491,.21),(-.317,.347),(-.106,.192),(.055,.234),(.281,.119),(.445,.163)]
    if finish=='rib1':
        points=[(-.491,.089),(-.317,.207),(-.106,.293),(.055,.145),(.281,.131),(.445,.083)]
    if finish=='rib2':
        points=[(-.491,.142),(-.317,.109),(-.106,.231),(.055,.27),(.281,.313),(.445,.157)]
    for k,(u,h) in enumerate(points):
        p=[P(u,-.221,z),P(u,-.187,z+h),P(u,.21,z+h*.721),P(u,.199,z)]
        current=part.ring(p)
        if k:
            for j in range(3):
                part.face([old[j],current[j],current[j+1],old[j+1]],finish if j!=2 else 'iron',
                        [((k-1)/5,0),(k/5,0),(k/5,1),((k-1)/5,1)])
            for j in (1,2): rod(prev[j],p[j],.029,'iron')
        else: part.face(current,'shutter')
        prev,old=p,current
    part.face(current[::-1],'door1')
    rod(p[1],p[2],.028,'oxide')

def rubble():
    global part
    part=Part('Rubble')
    r=random.Random(802)
    box(0,0,.026,2.933,2.919,.052,'burn','fire',cut=.139,bottom=True)
    for a,H in zip((pi/2,pi,-pi/2),[(.161,.27,.48),(.33,.24,.612),(.533,.18,.42)]):
        for u,h in zip((-.913,0,.913),H): broken_bay(u-.449,u+.449,a,h,r)
    broken_bay(-1.352,-.51,0,.32,r)
    broken_bay(.54,1.334,0,.225,r)
    # Shattered concrete deck and ruptured container chassis
    box(-.57,.919,.137,1.416,.758,.24,'wall','burn',cut=.077,taper=.046)
    fragment(r,-.771,.992,.219,.853,.618,.215,-.38,'slab')
    fragment(r,.282,.853,.076,.947,.724,.217,-.44,'burn')
    fragment(r,.864,.787,.102,.668,.911,.312,.22,'roof')
    wreck(.723,-.561,.046,-.215,'rib1')
    wreck(-.742,-.529,.049,.17,'rib3')
    wreck(.735,.068,.047,.122,'rib2')
    # The broken stack leans off the remains of its plinth into the aisle.
    point=Vector((-.615,.824,.575))
    axis=Vector((.625,-.725,-.291)).normalized()
    tilt=axis.to_track_quat('Z','Y')
    def transform(p): return point+tilt@Vector(p)
    profile(0,0,[(0,.253),(.113,.227,'burn'),(.22,.191,'olive'),(.79,.181,'stack'),
                (.804,.206,'soot'),(.93,.206,'soot'),(.934,.156,'soot'),
                (.542,.151,'black')],14,'black','iron',transform)
    for z in (.214,.648):
        profile(0,0,[(z-.032,.172),(z-.032,.212,'iron'),(z+.027,.212,'rim'),
                      (z+.027,.173,'iron')],14,transform=transform)
    for k in range(6):
        x,y=r.uniform(.23,1.12),r.uniform(.543,1.06)
        pipe([(x,y,.17),(x+.029,y,.441),(x+r.uniform(-.158,.135),y-.142,.541),
            (x-.022,y-.236,r.uniform(.42,.612))],.012,'iron',4,True)
    # Dislodged cooler and torn tray
    profile(-.857,-.51,[(.288,.199),(.403,.199,'iron'),(.403,.15,'rim'),
                        (.348,.148,'soot')],12,'black')
    for k in range(-2,3):
        u=-.857+.052*k
        rod((u,-.666,.404),(u+.039,-.38,.404+r.uniform(-.016,.049)),.014,'iron')
    for i in range(4):
        x=-.1+i*.055
        pipe([(x,.308,.151),(x,-.344,.16),(x+.094,-.552,.093),
            (x+r.uniform(-.165,.11),-.948,r.uniform(.073,.219))],.021,'cable',5,True)
    for i in range(5):
        fragment(r,-.966+i*.483,-1.048,.057,.542,.427,r.uniform(.096,.225),r.uniform(-.65,.46),'slab')
    for i in range(54):
        x,y=r.uniform(-1.233,1.233),r.uniform(-1.229,1.233)
        size=r.uniform(.096,.367)
        z=.081 if y<.43 else .222
        if -.75<y<-.404 and abs(x)>.35: z=.165
        if (x>-.07 and y>.43) or y<-.76: z=.076
        if y>.43 and x<-.07: z=.198
        fragment(r,x,y,z-.042,size,size*r.uniform(.55,.95),size*r.uniform(.38,.87),
                 r.random()*pi,r.choice(['cement','burn','burn','slab']),4)
    # A spill of fine spalls at the break in the south wall
    for i in range(20):
        x,y=r.uniform(-.581,.616),r.uniform(-1.381,-.903)
        fragment(r,x,y,.039,.143,.129,r.uniform(.049,.118),r.random()*pi,'burn',4)
    return part.output(root)


# ---------------------------------------------------------------------------
# Round-trip QA. BVH visibility accounts for overlapping panels, steel bars,
# the open stack and the upper row occluding the two lower fan assemblies.
# ---------------------------------------------------------------------------
def team_share(objects,side=512):
    from mathutils.bvhtree import BVHTree
    verts,faces,team=[],[],[]
    for obj in objects:
        if obj.type!='MESH': continue
        off=len(verts)
        verts.extend(obj.matrix_world@v.co for v in obj.data.vertices)
        for poly in obj.data.polygons:
            faces.append(tuple(i+off for i in poly.vertices))
            team.append(obj.data.materials[poly.material_index].name=='TeamColor')
    tree=BVHTree.FromPolygons(verts,faces,all_triangles=True)
    count=total=0
    down=Vector((0,0,-1))
    coordinates=[3*((i+.5)/side-.5) for i in range(side)]
    for x in coordinates:
        for y in coordinates:
            idx=tree.ray_cast(Vector((x,y,3)),down)[2]
            if idx is None: continue
            count+=team[idx]
            total+=1
    return count*100/total

def fmt(values):
    return '('+', '.join('0.000' if abs(v)<.0005 else '%.3f'%v for v in values)+')'

def bounds(objects):
    points=[o.matrix_world@v.co for o in objects if o.type=='MESH' for v in o.data.vertices]
    return tuple(tuple(fn(c) for c in zip(*points)) for fn in (min,max))

def inspect_glb():
    reset()
    log('Independent GLB import in Blender',bpy.app.version_string)
    bpy.ops.import_scene.gltf(filepath=str(F))
    bpy.context.view_layer.update()
    objects=bpy.context.scene.objects
    original=objects['Building']
    finished=[original,*original.children_recursive]
    size=F.stat().st_size
    tree=[]
    total=0
    for obj in sorted(objects,key=lambda o:o.name):
        n=len(obj.data.loop_triangles) if obj.type=='MESH' else 0
        parent=obj.parent.name if obj.parent else '—'
        loc=obj.matrix_world.translation
        assert n==0 or len(obj.data.uv_layers)==1
        record=(obj.name,parent,n,fmt(loc),fmt((loc.x,loc.z,-loc.y)))
        tree.append(record)
        total+=n
        log(*record)
    mats=sorted({m.name for o in objects if o.type=='MESH' for m in o.data.materials})
    log('Materials',mats)
    log('Triangles',total,'File bytes',size)
    boxes={}
    for name,group in [('All nodes',objects),('Building + Fans',finished),
                        ('Scaffold',[objects['Scaffold']]),('Rubble',[objects['Rubble']])]:
        boxes[name]=bounds(group)
        log(name,'min',fmt(boxes[name][0]),'max',fmt(boxes[name][1]))
    share=team_share(finished)
    log('Visible top TeamColor %.3f%%'%share)
    raw=F.read_bytes()
    doc=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
    nfile=sum(doc['accessors'][p['indices']]['count']//3 for m in doc['meshes'] for p in m['primitives'])
    log('Raw glTF triangle count',nfile)
    log('Packed JPEGs',[(im.name,tuple(im.size)) for im in bpy.data.images])
    return (tree,mats,total,size,share,boxes,doc,nfile)


def verify_and_document():
    tree,mats,total,size,share,boxes,doc,nfile=inspect_glb()
    objs=bpy.context.scene.objects
    expected={'SovietCryptoFarm':'—','Building':'SovietCryptoFarm','Rubble':'SovietCryptoFarm',
              'Scaffold':'SovietCryptoFarm','Fans':'Building','Smoke':'Building'}
    for i in range(1,9): expected['Rotor_%02d'%i]='Fans'
    assert {n:p for n,p,*_ in tree}==expected
    assert 8000<=total<=16000 and total==nfile and size<5_000_000
    assert set(mats)=={'TeamColor','Concrete','Steel','Dark','Glass','Earth'}
    assert 8<=share<=12
    assert len(doc['images'])==2 and all(i['mimeType']=='image/jpeg' and 'bufferView' in i for i in doc['images'])
    assert sorted(tuple(im.size) for im in bpy.data.images)==[(1024,1024),(2048,2048)]
    assert not any(doc.get(k) for k in ('cameras','lights','animations','skins'))
    assert len(doc['materials'])==6
    assert len({doc['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
                for m in doc['materials']})==1
    assert len({doc['textures'][m['pbrMetallicRoughness']['metallicRoughnessTexture']['index']]['source']
                for m in doc['materials']})==1
    for state in ['All nodes','Building + Fans']:
        lo,hi=boxes[state]
        assert (Vector(lo)-Vector((-1.5,-1.5,0))).length<1e-5
        assert (Vector(hi)-Vector((1.5,1.5,2.14))).length<1e-5
    for state in ['Scaffold','Rubble']:
        lo,hi=boxes[state]
        assert max(map(abs,lo[:2]+hi[:2]))<=1.5 and lo[2]==0 and hi[2]<2.14
    for obj in objs:
        if obj.name.startswith('Rotor'):
            # Check the swept volume against the bore and the grille height.
            for v in obj.data.vertices:
                assert math.hypot(v.co.x,v.co.y)<.148*cos(pi/12)
                assert -.023<v.co.z<.028
            assert obj.matrix_world.to_quaternion().angle<1e-5
        elif obj.name!='Smoke': assert obj.matrix_world.translation.length<1e-6
    mouth=objs['Smoke'].matrix_world.translation
    assert (mouth-Vector(SMOKE)).length<1e-5
    lip=[v.co for v in objs['Building'].data.vertices if abs(v.co.z-mouth.z)<1e-5]
    # Export splits vertices at material boundaries, sharp edges and UV seams.
    # Count each physical rim location once when finding the opening center.
    lip=[Vector(p) for p in sorted(set(map(tuple,lip)))]
    center=sum(lip,Vector())/len(lip)
    log('Unique rim vertices',len(lip),'measured center',fmt(center))
    assert len(lip)==40 and (center-mouth).length<1e-5
    assert abs(min((v-mouth).length for v in lip)-.161)<1e-5
    log('All import and clearance checks passed.')
    nbuilding=sum(n for name,_,n,*_ in tree if name=='Building' or name.startswith('Rotor'))
    lines=[
        '# Soviet Crypto Farm','',
        'An original 3 × 3 tile diesel-powered server compound. The armored gate faces Blender −Y and glTF +Z. '
        'The root pivot is at ground center. One Blender unit equals one game tile.','',
        '## Export and verification','',
        f'Blender {bpy.app.version_string} wrote `crypto-farm.glb` and re-imported it in a fresh process. '
        f'The file is **{size:,} bytes** ({size/1e6:.3f} MB). The glTF index buffers and imported meshes both give '
        f'**{total:,} triangles** including all states. The finished state uses {nbuilding:,}.','',
        'The finished dimensions are **3.000 × 3.000 × 2.140** in Blender XYZ, or **3.000 × 2.140 × 3.000** in glTF XYZ.','',
        '| State | Blender minimum | Blender maximum |','|---|---|---|']
    for name,(lo,hi) in boxes.items():
        lines.append(f'| {name} | {fmt(lo)} | {fmt(hi)} |')
    lines.extend(['','## Nodes and pivots','',
        'Show one of the three root children at a time. The GLB includes all three at the origin. '
        'The counts below are for each node’s own geometry. All pivots are in tiles relative to the root.','',
        '| Node | Parent | Triangles | Blender XYZ | glTF XYZ |','|---|---|---:|---|---|'])
    rows={row[0]:row for row in tree}
    for name in ('SovietCryptoFarm','Building','Smoke','Fans',*sorted(n for n in rows if n.startswith('Rotor')),'Scaffold','Rubble'):
        name,parent,count,xyz,xyz2=rows[name]
        lines.append(f'| `{name}` | {parent} | {count:,} | {xyz} | {xyz2} |')
    lines.extend(['',
        'Rotate each impeller about local +Y in glTF (+Z in Blender). Its shroud and grille stay fixed. '
        'Rotors 03 and 07 sit below the stacked rear containers, leaving six directly visible. '
        'The swept impeller radii clear the housings. The smoke origin matches the center of the open chimney lip.','',
        '## Surface treatment','',
        'The six materials are '+', '.join('`'+m+'`' for m in mats)+'. '
        'They share UV0, a 2048 × 2048 sRGB base color and a 1024 × 1024 linear roughness map (green channel). '
        'Both JPEGs are embedded at quality 88. The script bakes weathering directly into the atlas. '
        'Repeated parts reuse islands. The base color includes form lines, tie holes, staining, fractures, paint wear, rust and dust.','',
        f'`TeamColor` covers **{share:.2f}%** of the visible top projection. '
        'This is the share of first surface hits on a 512 × 512 orthographic ray grid above the finished model. '
        'The neutral gray parts include the filter cassettes, service hatch, gate frame, corner pads and chimney bands.','',
        '## Rebuild','',
        '`/opt/homebrew/bin/blender -b --factory-startup --python build.py`','',
        'The build regenerates both maps locally, exports the GLB and launches a second factory-startup Blender process '
        'to check it and render both 50° views. The comparison runs from finished to construction to rubble, left to right. '
        'The desert surface, lights and camera exist only on the preview stage.','',
        'No requested deliverables were omitted. State switching, spinning the impellers, applying the team tint and emitting smoke '
        'are left to the game. The GLB has no animation tracks.',''])
    (HERE/'NOTES.md').write_text('\n'.join(lines),encoding='utf-8')

def previews():
    objs=bpy.context.scene.objects
    building,construction,ruin=(objs[n] for n in ('Building','Scaffold','Rubble'))
    construction.hide_render=ruin.hide_render=True
    right=stage()
    log('Rendering the finished state from the imported GLB')
    render('preview.png',1650,1500,5.05,16)
    construction.hide_render=ruin.hide_render=False
    building.location=-right*4.77
    ruin.location=right*4.77
    log('Rendering the three states')
    render('preview-states.png',2700,870,14.5,14)

def build():
    global root
    reset()
    bake()
    try:
        prepare_materials()
        root=empty('SovietCryptoFarm')
        full()
        scaffold()
        rubble()
        export()
    finally:
        for file in maps: file.unlink(missing_ok=True)
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(HERE/'build.py'),'--','--verify-import'],check=True,cwd=HERE)

# ENTRY
if __name__=='__main__':
    if '--verify-import' in sys.argv:
        verify_and_document()
        previews()
    else:
        build()

