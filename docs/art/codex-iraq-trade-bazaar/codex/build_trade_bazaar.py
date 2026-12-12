"""Trade Bazaar | Blender 5.3.1 | run with --background --factory-startup --python
All distances in tiles. The mesh builder uses Z up, frontage facing -Y.
The surface functions rasterise directly in the atlas so matching hardware,
cargo and alternate states can share texels without a high-poly bake scene.
"""
import bpy
from mathutils import Vector
import math, random, os, sys, struct, zlib, json, subprocess, tempfile
from pathlib import Path
from math import sin, cos, pi, atan2, floor, hypot, tau

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
GLB = ROOT / 'trade-bazaar.glb'
scene = bpy.context.scene

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    global scene
    scene=bpy.context.scene

def say(*args): print(*args,flush=True)
def clamp(x): return min(1.,max(0.,x))
def smooth(x):
    t=clamp(x)
    return t*t*(3-2*t)
def mix(a,b,f): return a+(b-a)*f

# Tiny PNG writer. Rows run from the bottom of the image upward in UV space.
def png(file,w,h,pixels,n):
    def chunk(name,b):
        return struct.pack('>I',len(b))+name+b+struct.pack('>I',zlib.crc32(name+b))
    dat=b''.join(b'\0'+pixels[y*w*n:(y+1)*w*n] for y in reversed(range(h)))
    file.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',w,h,8,6 if n==4 else 2,0,0,0))+
                     chunk(b'IDAT',zlib.compress(dat,3))+chunk(b'IEND',b''))

# Deterministic periodic value noise fields, from flecks of grit to large stains.
def field(w,h,fx,fy,seed):
    rng=random.Random(seed)
    vals=[[rng.uniform(-1,1) for i in range(fx)] for j in range(fy)]
    xy=[(int(i*fx/w),smooth((i*fx/w)%1)) for i in range(w)]
    data=[]
    for j in range(h):
        y=j*fy/h
        a,b=vals[int(y)],vals[(int(y)+1)%fy]
        t=smooth(y%1)
        row=[mix(v,vv,t) for v,vv in zip(a,b)]
        row.append(row[0])
        data.extend(mix(row[i],row[i+1],f) for i,f in xy)
    return data

def net_map():
    w=h=512
    base=field(w,h,6,7,14)
    mid=field(w,h,19,14,11)
    small=field(w,h,78,66,13)
    warp=field(w,h,24,24,5)
    warp2=field(w,h,21,17,1)
    rng=random.Random(9042)
    pix=bytearray()
    for j in range(h):
        for i in range(w):
            k=j*w+i
            a,b,c=base[k],mid[k],small[k]
            x=(i+6.1*warp[k]+3*b+1.6*c)/16
            y=(j+5*warp2[k]+2*c+6*a)/16
            # A loose knotted backing with interrupted strips of camouflage cloth.
            dx,dy=abs(x%1-.5),abs(y%1-.5)
            d=max(dx,dy)
            leaf=(d>.35 and (dx<.452 or dy<.452) and (b+.45*a+.57*c>-.62))
            chord=min(abs((x+y)%1-.5),abs((x-y)%1-.5))<.041
            hole=(sin(3*x+1.4*cos(y*2))+.6*c+.7*a)>1.18
            alpha=255 if chord or (leaf and not hole) or (d<.39 and c+.5*b>.87) else 0
            tone= a*.58+b*.53+.3*c
            r,g,bl=((83,75,52) if tone<-.20 else (131,122,86) if tone<.24 else (174,155,116))
            if chord and not leaf: r,g,bl=93,84,61
            s=round(11*c+rng.uniform(-13,13))
            pix.extend((r+s,g+s,bl+s,alpha))
    png(LACE,w,h,pix,4)

# Atlas coordinates are in 128 px squares. Bake a four-pixel gutter around
# every patch. Material assignment changes only on grey fabric and the scrim.
tiles={}
def tile(name,x,y,w,h,colour,style='plain',arg=0):
    tiles[name]=(x*128,y*128,w*128,h*128,bytes.fromhex(colour),style,arg)
tile('soil',0,0,8,8,'a68a63','dirt')
for i,col in enumerate(['bda77a','a38b61','736e4e','92918d','c3ae85','6c694d','a79a79','56493a']):
    tile(('wheat','ochre','drab','grey','linen','moss','burlap','cinder')[i],
         8+i%4*2,i//4*3,2,3,col,'cloth',i)
for i,col in enumerate(['b19a72','767353','57493b','c6b18b','898465']):
    tile(('rib','orib','brib','lid','olid')[i],8+i%2*4 if i<2 else 4+(i-2)*4,
         6 if i<2 else 8,4,2,col,'rib',i)
tile('apron',0,8,4,4,'958264','dirt',1)
for i,(name,c,sty) in enumerate([
    ('box','96754c','crate'),('pbox','ae9167','crate'),('door','b09a79','door'),
    ('odoor','767555','door'),('nose','baa47e','grill'),('glass','324044','glass'),
    ('burn','40352b','scorch'),('coal','3a322b','scorch'),('sand','bca67e','panel'),
    ('green','716c4f','panel'),('deck','856c4b','deck'),('plate','706553','plate'),
    ('tyre','302c29','tyre'),('ash','837159','scorch')]):
    tile(name,4+i*2 if i<6 else (i-6)*2,10 if i<6 else 12,2,2,c,sty,i)
for i,(name,c,sty) in enumerate([
    ('sack','c0ae86','bag'),('sack2','a69571','bag'),('sack3','b4a179','bag'),('flour','cabb99','bag'),
    ('timber','836446','wood'),('slat','b19164','wood'),('bak','745639','weave'),('pot','a48b5b','weave'),
    ('rug','8c624b','rug'),('rug2','686044','rug'),('rug3','b09568','rug'),('end','ab8b65','end'),
    ('post','928365','plain'),('hemp','887659','plain'),('trim','574f3e','plain'),('black','25221f','plain'),
    ('steel','635e52','plain'),('hub','a78e67','panel'),('tread','3b352c','tread'),('mud','866c50','dirtwall'),
    ('rust','634a37','plain'),('straw','d0ae72','grain'),('seed','906a3b','grain'),('jerry','706d4e','can'),
    ('faded','b7a27c','can'),('clay','9e805e','dirtwall'),('rope','a59475','plain'),('beam','41372b','wood'),
    ('lamp','d8c79b','plain'),('char','292421','plain'),('iron','443e35','plain'),('mat','7c644a','weave')]):
    tile(name,i%16,14+i//16,1,1,c,sty,i)

# Separate burned earth island. Repack the smaller items around it.
for name,src in [('box','coal'),('pbox','orib'),('brib','ash')]:
    tiles[name]=(*tiles[src][:2],256,256,*tiles[name][4:])
tiles['orib']=(14*128,6*128,256,256,*tiles['orib'][4:])
del tiles['coal'],tiles['ash']
tile('ruin',4,8,4,4,'a08361','scorched soil')

def line(t,w):
    return max(0.,1.-abs(t)/w)
def groove(d):
    return -38*line(d,.008)+13*line(d-.01,.007)-14*line(d,.028)
def pin(u,v):
    d=u*u+v*v
    return -65 if d<.000115 else 13 if d<.00032 else 0

def bake_patch(name,buf):
    x,y,w,h,col,style,opt=tiles[name]
    seed=x+y*3+1
    rng=random.Random(seed+17)
    rand=rng.random
    A=field(w,h,round(w/40),round(h/40),seed+3)
    B=field(w,h,w//12,h//12,seed+5)
    C=field(w,h,w//4,h//4,seed+7)
    D=field(w,h,w//3,max(2,h//55),seed+9)
    dust=style in ('door','rib','panel','crate','can','weave','dirtwall','scorch')
    for j in range(4,h-4):
        v=(j-4)/(h-9)
        sy=min(v,1-v)
        for i in range(4,w-4):
            u=(i-4)/(w-9)
            sx=min(u,1-u)
            d=min(sx,sy)
            k=j*w+i
            a,b,c,f=A[k],B[k],C[k],D[k]
            r,g,l=col
            q=rand()-.5
            val=10*a+7*b+6*c+q*16
            val-=19*max(0,1-d*14)+8*max(0,1-d*40)
            if dust:
                t=max(0,.34-v+.14*b+.06*f)*.95
                r=mix(r,173,t)
                g=mix(g,146,t)
                l=mix(l,113,t)
                val+=12*v-11-9*max(0,1-v*6)+f*6
            if style=='dirt':
                # Main lane and the delivery apron use the same earth, with
                # pressed paired wheel tracks, tread blocks, pebbles and oil.
                val=18*a+12*b+10*c+q*30
                if not opt:
                    road=(u-.511-.012*sin(v*11))/.31
                    val+=10*max(0,1-abs(road)*2.8)
                    val-=25*max(0,1-d*42)+6
                    for X,Y,S,T in ((.145,.18,.077,.195),(.83,.23,.088,.081),(.36,.55,.08,.30),(.688,.53,.085,.30),(.93,.7,.14,.35),(.23,.86,.23,.14)):
                        t=((u-X)/S)**2+((v-Y)/T)**2
                        val-=38*max(0,1-.58*t)
                    oil=((u-.197)/.042)**2+((v-.135)/.065)**2
                else:
                    road=u-.5+.014*sin(v*4)
                    val-=24*max(0,1-d*10)
                    oil=min(((u-.58)/.096)**2+((v-.623)/.083)**2,((u-.435)/.028)**2+((v-.58)/.04)**2, ((u-.35)/.06)**2+((v-.75)/.037)**2)
                if opt or v<.91:
                    t=abs(abs(road)-.24)
                    val-=(48+12*b)*max(0,1-t*11)
                    if t<.048 and (v*(18 if opt else 59)+abs(t)*6)%1<.51: val+=19+5*c
                if not opt and v<.26 and abs(abs(u-.842)-.064)<.017: val-=22
                if oil+b*.42+c*.27<1: val-=69*(1.25-.58*oil)
                if c>.56 and q>.04: val+=23
                if q<-.477: val-=34
            elif style=='scorched soil':
                # Singed sand, hot spots in the vehicle bays, scattered embers
                # already cold. The scorch feathering is baked, with no decals.
                t=0
                for X,Y,S,T in ((.151,.243,.119,.183),(.81,.621,.166,.273),(.32,.735,.238,.218),(.691,.428,.146,.201),(.333,.322,.113,.176),(.28,.561,.163,.139)):
                    t=max(t,1-((u-X)/S)**2-((v-Y)/T)**2)
                t=smooth(.16*a+.18*b+.14*c+.073*f+1.83*t)
                val=17*a+12*b+11*c+q*42
                r-=111*t
                g-=91*t
                l-=64*t
                if q<-.422: val-=31
                if t>.3 and c>.63:val+=30
            elif style=='cloth':
                val+=14*f+7*sin(29*u+4*v+b)+3*sin(64*u+3*v)+4*q
                val+=11*sin(v*pi)-12+6*b+4*c
                val-=25*max(0,1-sy*5)*(1+.74*f)
                val+=groove(sx-.035)*.83+groove(sy-.042)*.72
                if opt!=3:
                    val+=groove(u-.5)*.49
                if abs(sx-.052)<.004 and (v*73)%1<.5: val+=18
                if sy<.09 and (sx<.09 or abs(u-.5)<.08):
                    val-=14*(.5+.5*sin(32*atan2(sy,sx if sx<.09 else abs(u-.5))))
                if sy<.067 and sx<.083:
                    val+=pin((sx-.054)*.78,sy-.048)
                if opt==3:
                    val*=.76
                    r+=max(0,1-7*sy)*10
                    l-=max(0,1-7*sy)*6
            elif style=='rib':
                t=((u-.025)/.95*(16 if opt<3 else 18))%1
                if sx>.024 and sy>.062:
                    val+=-33 if .06<t<.385 else (19 if .4<t<.51 else -51 if t<.06 else 1)
                    val+=f*6
                val+=groove(sy-.055)+groove((sx-.022)*2)
                if opt==2:
                    val-=22*a+9*b
                    if b>.35: r+=21
                if opt>2: val+=2
                val-=16*max(0,1-sy*6)*(1+f*1.1)
                val+=6*a+4*c
            elif style=='crate':
                # Recessed boards, cleats, nail heads, dark saw marks.
                val+=9*f+4*sin(176*u+b*4+v*3)
                if sx<.112 or sy<.115:
                    val+=11+pin(sx-.058,sy-.052)+pin(sx-.057,sy-.146)
                    val+=groove(sy-.103)
                else:
                    val-=19+14*max(0,1-(min(sx,sy)-.11)*9)
                    val+=groove((u+.096)%.2-.096)*.7
                    if opt==0: val+=18*line(u-v,.089)+groove(abs(u-v)-.064)
                val+=groove(sx-.111)+groove(sy-.116)
                if abs(sx-.188)<.029:
                    val-=45 if opt==1 else 11
                    val+=groove(sx-.167)
            elif style=='door':
                val+=groove(sx-.081)+groove(sy-.067)
                if sx>.08 and sy>.085:
                    val+=groove((v-.09)%.205-.103)*.58
                    val-=11
                if abs(sx-.25)<.029: val+=20
                if .275<sx<.309: val-=41
                if .09<sy<.142 and sx<.34: val+=13
                val+=pin(sx-.075,sy-.119)
            elif style=='grill':
                if .16<u<.84 and .28<v<.74:
                    val-=119 if (v*22)%1<.66 else 75
                elif sy<.115: val-=34
                elif .23<v<.46 and sx<.12: val+=24
                else: val+=groove(v-.79)
            elif style=='glass':
                val=14*v+5*a+7*f+q*6
                if .14<v<.85 and .1<u<.86: val-=8
                if abs(v-.18-.19*u)<.013 and u<.68: val-=24
                if d<.064: r,g,l=52,48,41
                if d<.027: r,g,l=145,128,96
                val+=30*max(0,1-sy*5)
            elif style in ('panel','plate','can'):
                val+=groove(d-.057)*.82
                if style=='can':
                    val+=groove(abs(u-.5)-.66*abs(v-.51))*.64
                    val+=groove(d-.12)*.6
                else:
                    val+=pin(sx-.082,sy-.084)
                    if style=='plate' and sx>.09 and sy>.12: val+=groove((u*12)%1-.5)*1.1+6*f
                if d<.093 and c+b*.51>.46: val-=42
                val+=4*a+3*q+3*c-4
            elif style in ('scorch','dirtwall'):
                val+=19*a+11*c+q*16+6*f
                if style=='scorch': val+=b*21
            elif style in ('wood','deck'):
                val+=12*f+5*sin(u*195+v*2+3*b)
                if style=='deck':
                    val+=groove((u+.05)%.1-.05)
            elif style=='bag':
                val+=9*f+q*16+8*sin(pi*v)-5
                val+=groove(sy-.08)*.51-19*max(0,1-sx*6)*(1+f)
                val-=22*max(0,1-sy*6)+19*line(sx-.087,.018)
            elif style=='weave':
                val+=11*sin(v*119)+8*sin(122*u+sin(60*v)*2)+5*f
                if .81<v<.9: val-=18
            elif style=='rug':
                val+=q*10+7*f+4*cos(u*45)+groove(sy-.084)
                if .145<sy<.203 or .23<sy<.242: val-=35
            elif style in ('end','tyre'):
                t=hypot(u-.5,v-.5)
                if style=='end': val+=14*sin(117*t+atan2(v-.5,u-.5))+q*23
                else:
                    val=-11+19*sin(6*t)+q*7+6*a
                    if t<.255: r,g,l=131,110,83
                    if t<.176: r,g,l=80,68,51
                    if t<.097: r,g,l=177,151,111
                    val+=groove(t-.266)+groove(t-.475)
                    if .112<t<.154 and sin(8*atan2(v-.5,u-.5))>.4: val+=82
            elif style=='grain':
                val+=38*c+q*40
            elif style=='tread': val+=15 if (v*6+sx)%1<.5 else -9
            pos=((j+y)*2048+i+x)*3
            buf[pos]=max(0,min(255,int(r+val)))
            buf[pos+1]=max(0,min(255,int(g+val)))
            buf[pos+2]=max(0,min(255,int(l+val)))
    for j in range(4,h-4):
        start=((j+y)*2048+x)*3
        end=start+w*3
        buf[start:start+12]=buf[start+12:start+15]*4
        buf[end-12:end]=buf[end-15:end-12]*4
    stride=2048*3
    for j in list(range(4))+list(range(h-4,h)):
        start=((j+y)*2048+x)*3
        src=start+(4-j if j<4 else h-5-j)*stride
        buf[start:start+w*3]=buf[src:src+w*3]

def maps():
    say('Baking colour and netting')
    buf=bytearray(2048*2048*3)
    for name in tiles: bake_patch(name,buf)
    tmp=JPEG.parent/'_colour.png'
    png(tmp,2048,2048,buf,3)
    src=bpy.data.images.load(str(tmp))
    assert src.size[0]==2048
    src.filepath_raw=str(JPEG)
    src.file_format='JPEG'
    scene.render.image_settings.quality=88
    src.save(quality=88)
    bpy.data.images.remove(src)
    tmp.unlink()
    net_map()
    say('Textures',JPEG.stat().st_size,LACE.stat().st_size)


def surface(name,img,cut=False):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    mat.use_backface_culling=False
    tree=mat.node_tree
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.96
    bs.inputs['Specular IOR Level'].default_value=.16
    tex=tree.nodes.new('ShaderNodeTexImage')
    tex.image=img
    tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    if cut:
        tree.links.new(tex.outputs['Alpha'],bs.inputs['Alpha'])
        mat.surface_render_method='DITHERED'
        mat.alpha_threshold=.46
    return mat

def prepare():
    global mats,parent
    atlas=bpy.data.images.load(str(JPEG)); atlas.name="Bazaar"
    net=bpy.data.images.load(str(LACE)); net.name="Scrim"
    mats=[surface('Canvas',atlas),surface('TeamColor',atlas),surface('Net',net,True)]
    parent=empty('IraqTradeBazaar')
    empty('DropOff',DROP,parent)

def empty(name,loc=(0,0,0),par=None):
    obj=bpy.data.objects.new(name,None)
    scene.collection.objects.link(obj)
    obj.parent=par
    obj.location=loc
    obj.empty_display_size=.08
    return obj

quad=((0,0),(1,0),(1,1),(0,1))
class Mesh:
    def __init__(self,name):
        self.name=name
        self.ps=[]
        self.indices={}
        self.faces=[]
        self.uv=[]
        self.groups=[]
        self.smooth=[]
        self.tris=0
    def vertex(self,p):
        p=tuple(p)
        if p not in self.indices:
            self.indices[p]=len(self.ps)
            self.ps.append(p)
        return self.indices[p]
    def face(self,ps,key,uv=None,sm=False):
        if not key:return
        f=tuple(self.vertex(p) for p in ps)
        self.faces.append(f)
        self.tris+=len(f)-2
        if uv is None:uv=quad[:len(f)]
        assert len(uv)==len(f),key
        if key=='net':
            self.uv.extend(uv)
        else:
            x,y,w,h=tiles[key][:4]
            self.uv.extend(((x+5+(w-10)*a)/2048,(y+5+(h-10)*b)/2048) for a,b in uv)
        self.groups.append(2 if key=='net' else 1 if key=='grey' else 0)
        self.smooth.append(sm)
    def obj(self):
        data=bpy.data.meshes.new(self.name)
        data.from_pydata(self.ps,[],self.faces)
        data.update()
        obj=bpy.data.objects.new(self.name,data)
        scene.collection.objects.link(obj)
        obj.parent=parent
        used=sorted(set(self.groups))
        for idx in used:data.materials.append(mats[idx])
        for p,m,s in zip(data.polygons,self.groups,self.smooth):
            p.material_index=used.index(m)
            p.use_smooth=s
        layer=data.uv_layers.new(name='Atlas')
        layer.uv.foreach_set('vector',[v for ab in self.uv for v in ab])
        data.update()
        say(self.name,self.tris,'triangles')
        return obj

def offsets(x,y,dx,dy,ang):
    return (x+dx*cos(ang)-dy*sin(ang),y+dy*cos(ang)+dx*sin(ang))

def rect(x,y,z,w,d,a=0):
    return [(*offsets(x,y,s*w*.5,t*d*.5,a),z) for s,t in ((-1,-1),(1,-1),(1,1),(-1,1))]

def box(x,y,z,w,d,h,key,a=0,top='',front='',base=False,side='',back='',shrink=1,skew=(0,0)):
    lo=rect(x,y,z,w,d,a)
    hi=rect(x+skew[0],y+skew[1],z+h,w*shrink,d*shrink,a)
    sides=[front if front!='' else key,side or key,back if back!='' else key,side or key]
    for i in range(4):
        j=(i+1)%4
        G.face([lo[i],lo[j],hi[j],hi[i]],sides[i])
    if top!=None:
        G.face(hi,top or key)
    if base:G.face(lo[::-1],key)

def rod(p,q,r,key='post',n=4,r2=None,cap=False,capkey=None):
    p,q=Vector(p),Vector(q)
    axis=(q-p).normalized()
    u=axis.cross(Vector((0,0,1)) if abs(axis.z)<.85 else Vector((1,0,0))).normalized()
    v=axis.cross(u)
    ds=[u*cos(tau*i/n+pi/n)+v*sin(tau*i/n+pi/n) for i in range(n)]
    lo=[p+r*d for d in ds]
    hi=[q+(r2 if r2!=None else r)*d for d in ds]
    for i in range(n):
        j=(i+1)%n
        G.face([lo[i],lo[j],hi[j],hi[i]],key,sm=n>5)
    if cap:
        uv=[(.5+.49*cos(i*tau/n+pi/n),.5+.49*sin(i*tau/n+pi/n)) for i in range(n)]
        G.face(hi,capkey or key,uv)
        if cap==2:G.face(lo[::-1],capkey or key,uv[::-1])

def ringbody(levels,n,key,top=None,sm=True,angle=0):
    # level tuples are centre, z and radii. Share normals over sack shoulders.
    uv=[(.5+.5*cos(tau*i/n),.5+.5*sin(tau*i/n)) for i in range(n)]
    prev=None
    for k,(x,y,z,w,d) in enumerate(levels):
        ring=[(*offsets(x,y,w*(u*2-1),d*(v*2-1),angle),z) for u,v in uv]
        if prev:
            for i in range(n):
                j=(i+1)%n
                v0=(k-1)/(len(levels)-1)
                v1=k/(len(levels)-1)
                s=i/n
                t=(i+1)/n
                G.face([prev[i],prev[j],ring[j],ring[i]],key,
                       [(s,v0),(t,v0),(t,v1),(s,v1)],sm)
        prev=ring
    if top:G.face(ring,top,uv,sm)

def grid(fn,n,m,key,mapuv=lambda u,v:(u,v),smooth=True):
    pts=[[fn(i/n,j/m) for i in range(n+1)] for j in range(m+1)]
    for j in range(m):
        for i in range(n):
            ij=((i,j),(i+1,j),(i+1,j+1),(i,j+1))
            G.face([pts[b][a] for a,b in ij],key,[mapuv(a/n,b/m) for a,b in ij],smooth)
    return pts

rnd=random.Random(21041)
rr=rnd.uniform
pick=rnd.choice
F=.026
DROP=(.904,-.871,0)
def ground(burn=False):
    # An earth plinth, with a broken taper into the surrounding desert.
    hull=[(-1.5,-1.415),(-1.452,-1.5),(1.43,-1.5),(1.5,-1.451),
          (1.5,1.436),(1.447,1.5),(-1.414,1.5),(-1.5,1.436)]
    upper=[(x*.995,y*.995,F) for x,y in hull]
    G.face(upper,'ruin' if burn else 'soil',[(x/3+.5,y/3+.5) for x,y,z in upper])
    for i,(x,y) in enumerate(hull):
        j=(i+1)%8
        G.face([(x,y,0),(*hull[j],0),upper[j],upper[i]],'mud')
    if not burn: pad()

def pad():
    x,y,_=DROP
    box(x,y,F,.812,.78,.007,'mud',top='apron')
    # Bolted-down corner plate ends recessed into the approach.
    for s in (-1,1):
        for t in (-1,1):
            for xx in (.34,.381):
                rod((x+s*xx,y+t*.36,F+.029),(x+s*xx,y+t*.36,F+.034),.009,'iron',5,cap=True)
        for i in range(3):
            box(x+s*.38,y+(i-1)*.246,F+.024,.041,.037,.008,'iron',top='steel')
    for s in [-1,1]:
        xx=x+s*.386
        box(xx,y,F,.037,.785,.021,'iron',top='plate')
        box(xx,y,F+.02,.016,.73,.005,'steel')
        for t in [-1,1]:
            box(xx-s*.025,y+.36*t,F+.02,.085,.063,.009,'steel',top='plate')
    box(x,y+.364,F+.006,.74,.058,.02,'iron',top='steel')
    box(x,y-.38,F+.005,.744,.028,.009,'steel')
    box(x,y+.271,F+.007,.53,.123,.003,'black')
    for i in range(14):
        box(x+(i-6.5)*.037,y+.271,F+.009,.018,.116,.007,'steel')
    for t in [-1,1]:
        box(x,y+.271+t*.057,F+.009,.55,.016,.009,'steel')

def bag(x,y,z,a,w=.186,d=.128,h=.095,cheap=False,key=None):
    key=key or pick(['sack','sack2','sack3','sack3'])
    a+=rr(-.064,.064)
    sx,sy=rr(-.008,.008),rr(-.005,.005)
    # Rounded-rectangle sections with slightly pinched ends and slumped crowns.
    shape=((-1,-.51),(-.63,-1),(.68,-1),(1,-.41),(.94,.61),(.6,1),(-.71,.97),(-1,.51))
    if cheap:shape=((-1,-.56),(.5,-1),(1,-.38),(.87,.87),(-.65,.93))
    for k,(f,t) in enumerate([(.83,0),(1,.48),(.75,.95)]):
        ring=[(*offsets(x+sx*t,y+sy*t,u*w*.5*f,v*d*.5*f,a),z+h*(t+rr(-.039,.039))) for u,v in shape]
        if k:
            for i in range(len(ring)):
                j=(i+1)%len(ring)
                G.face((prev[i],prev[j],ring[j],ring[i]),key,[(0,(k-1)*.5),(1,(k-1)*.5),(1,.5*k),(0,.5*k)],True)
        prev=ring
    G.face(ring,key,[(.5+.48*u,.5+.48*v) for u,v in shape],True)

def corners(state):
    for sx in [-1,1]:
        for sy in [-1,1]:
            levels=3 if state==0 else 1
            for k in range(levels):
                for j in range(3 if not k%2 else 2):
                    t=(j+.5+.5*(k%2))*pi/6
                    r=.333-k*.006
                    x=sx*(1.083+r*cos(t))
                    y=sy*(1.083+r*sin(t))
                    if state==2 and j==2:continue
                    bag(x,y,F+k*.084,atan2(sy*cos(t),-sx*sin(t)),.194,.116,.105,state!=0)

def crate(x,y,z,w=.177,h=.157,d=None,a=0,key=None,detail=False):
    key=key or pick(('pbox','box'))
    d=d or w*.93
    box(x,y,z,w,d,h,key,a)
    if detail:
        for s in [-1,1]:
            box(*offsets(x,y,s*w*.39,0,a),z+h-.002,w*.107,d,.011,'slat' if key=='pbox' else 'timber',a)
    return z+h

def grain(x,y,z,s=1,cheap=False):
    k=pick(['flour','sack','sack3'])
    dx=rr(-.018,.018)*s
    levels=[(0,.051),(.065,.079),(.145,.062),(.184,.022),(.201,.034)]
    if cheap:levels=[(0,.059),(.093,.074),(.17,.032)]
    ringbody([(x+dx*t*5,y,z+t*s,r*s,r*s*.86) for t,r in levels],
             5 if cheap else 7,k,k,True,rr(0,pi))
    if not cheap:rod((x+dx,y,z+s*.172),(x+dx,y,z+s*.185),s*.031,'hemp',5)

def basket(x,y,z,s=1):
    a=pick(['pot','bak'])
    ringbody([(x,y,z,.05*s,.05*s),(x,y,z+.1*s,.079*s,.079*s),(x,y,z+.115*s,.074*s,.074*s)],
             9,a,pick(['seed','straw']),False)
    rod((x,y,z+.095*s),(x,y,z+.107*s),.082*s,'timber',9)

def can(x,y,z,a=0):
    box(x,y,z,.087,.057,.13,pick(['jerry','faded']),a,shrink=.94)
    box(x,y,z+.127,.054,.021,.018,'trim',a)

def carpets(x,y,z,count=3,rot=0):
    for j in range(count):
        dx=(j%2-.5)*.083
        start=(*offsets(x,y,dx,-.133,rot),z+.041+(j//2)*.075)
        end=(*offsets(x,y,dx,.126,rot),start[2])
        rod(end,start,.043,['rug','rug2','rug3'][j%3],8,cap=True,capkey='end')


def shipping(state):
    # Standard portable stores. One full-width side opening faces the market.
    for k,(x,y,w,d,h) in enumerate([(-1.17,.32,.472,1.106,.603),
                                    (1.102,.60,.473,1.084,.63),
                                    (-.354,1.158,1.185,.484,.614)]):
        olive=k==2
        panel,door,rib,lid=('green','odoor','orib','olid') if olive else ('sand','door','rib','lid')
        yf=y-d/2
        left=x-w/2
        right=x+w/2
        open_=state==0 and k>0
        box(x,y,F,w,d,.034,'trim',top='deck')
        box(x,y+d/2-.014,F+.032,w,.024,h-.048,rib if olive else panel)
        for s in (-1,1):
            xx=x+s*(w/2-.009)
            box(xx,y,F+.029,.018,d,h-.037,panel if olive else rib)
            if not state:
                for yy in (yf+.012,y+d/2-.012):
                    box(xx,yy,F,.035,.038,h+.012,panel,top='steel')
                box(xx,y,F+h-.038,.027,d,.034,panel)
                if not olive:
                    # Proud structural ribs over the shallow corrugation.
                    for i in range(8):
                        box(xx+.012*s,yf+d*(.053+i*.125),F+.077,.014,.028,h-.13,panel,top=None)
        box(x,y,F+h-.022,w,d,.022,panel,top=lid)
        if not olive:
            # Rotate the long ribbed roof UV island into the local axis.
            G.uv[-4:]=G.uv[-3:]+G.uv[-4:-3]
        if open_ and olive:
            for s in [-1,1]:
                box(x+s*w*.392,yf+.004,F+.03,w*.216,.028,h-.053,rib)
            for i in range(3):
                for j in range([2,1,3][i]):
                    crate(x+(i-1)*.205,yf+.204,F+.034+j*.162,.196,.162)
        else:
            for s in (-1,1):
                a=s*1.91 if open_ else 0
                cx=x+s*w*.48
                xx,yy=offsets(cx,yf,-s*w*.238,0,a)
                box(xx,yy,F+.036,w*.474,.022,h-.061,door,a,top='trim')
                if not state:
                    for t in (.103,h-.088):
                        box(*offsets(xx,yy,0,-.015,a),F+t,w*.444,.012,.017,'hub',a)
                    for t in [-1,1]:
                        xp,yp=offsets(xx,yy,t*w*.103,-.019,a)
                        rod((xp,yp,F+.056),(xp,yp,F+h-.034),.008,'steel')
                    for t in (.112,h-.106):
                        box(cx,yf-.013,F+t,.036,.036,.028,'steel')
            if open_:
                for ix in [-1,1]:
                    for row in range(2):
                        for j in range(2+(ix==1 and row==1)):
                            crate(x+ix*.101,yf+.155+.19*row,F+.034+.15*j,.191,.15)
                crate(x-.05,yf-.043,F,.172,.133,a=-.15,detail=True)
        if not state:box(x,yf,F+h-.045,w,.037,.045,panel)
    if not state:
        for x,y,z,w in ((1.102,.60,F+.63,.473),(-1.17,.32,F+.603,.472)):
            for side in [-1,1]:
                box(x+side*(w*.5-.021),y,z,.024,1.073,.012,'hub')
                for t in [-1,1]:
                    box(x+side*(w*.5-.021),y+.515*t,z+.011,.042,.049,.009,'trim',top='steel')
        # Short earth-brick bins in the gap behind the left store.
        for j in range(3):
            for i in range(3):
                box(-1.311+.125*i+.018*(j%2),.926,F+.067*j,.121,.115,.066,pick(['clay','mud']),rr(-.018,.018))

def truck(state):
    burnt=state==2
    full=state==0
    x=-1.083
    y=-1.181
    paint='burn' if burnt else 'sand'
    rim='rust' if burnt else 'hub'
    iron='char' if burnt else 'iron'
    # Chassis, axles and six tyres.
    box(x,y+.474,F+.109,.30,.884,.087,iron)
    for t in (.163,.627,.806):
        for s in (-1,1):
            p=(x+s*.139,y+t,F+.103)
            q=(x+s*.222,y+t,F+.103)
            rod(p,q,.107,'char' if burnt else 'tread',10 if full else 8,cap=True,capkey='burn' if burnt else 'tyre')
            if full:
                rod(q,(x+s*.235,q[1],q[2]),.04,'steel',7,r2=.032,cap=True,capkey=rim)
    b=F+(.211 if burnt else .239)
    box(x,y+.623,b-.036,.417,.579,.047,paint,top='deck' if not burnt else 'burn')
    for s in [-1,1]:
        xx=x+s*.204
        box(xx,y+.626,b+.009,.02,.564,.093 if not burnt else .04,paint)
        if full:
            box(xx,y+.625,b+.096,.024,.574,.016,'trim')
            for j in range(5):
                box(xx+s*.011,y+.37+.128*j,b-.01,.015,.021,.122,rim)
        box(x+s*.175,y+.414,F+.101,.068,.144,.102,iron if burnt else 'plate')
    box(x,y+.902,b,.406,.025,.098 if not burnt else .03,paint)
    # Angular forward-control cab. Dark empty window reveals remain on the wreck.
    box(x,y+.154,F+.161,.402,.305,.152 if not burnt else .075,paint,front='burn' if burnt else 'nose')
    box(x,y+.003,F+.115,.431,.048,.052,rim,front=iron)
    if burnt:
        box(x,y+.168,F+.235,.347,.207,.012,'char')
        for s in [-1,1]:
            rod((x+s*.182,y+.067,F+.207),(x+s*.155,y+.125,F+.332),.014,'burn')
        for side in [-1,1]:
            rod((x+side*.18,y+.284,F+.194),(x+side*.194,y+.282,F+.308),.013,'char')
            rod((x+side*.188,y+.306,F+.317),(x+side*.147,y+.093,F+.312),.013,'char')
            rod((x+side*.198,y+.4,b+.033),(x+side*.214,y+.84,b+.109),.012,'char')
        box(x,y+.224,F+.306,.336,.155,.018,'burn',.126,skew=(.022,0))
        box(x,y-.005,F+.169,.257,.024,.072,'char')
        for k in range(3):
            box(x,y-.023,F+.17+k*.026,.242,.012,.009,'rust')
        rod((x-.18,y+.284,b),(x-.116,y+.365,F+.349),.015,'rust',5)
        rod((-.718,-1.119,F),(-.718,-1.119,F+.071),.104,'char',9,cap=True,capkey='tyre')
        return
    box(x,y+.158,F+.312,.397,.30,.16,paint,front='glass',side='glass',skew=(0,.023),shrink=.92)
    box(x,y+.175,F+.468,.399,.305,.036,paint,shrink=.96)
    box(x,y+.063,F+.468,.412,.097,.016,'hub')
    rod((x,y+.006,F+.315),(x,y+.042,F+.472),.01,paint)
    for s in [-1,1]:
        box(x+s*.159,y-.002,F+.211,.055,.015,.037,'trim',front='lamp')
        box(x+s*.20,y+.174,F+.209,.045,.236,.023,rim)
        box(x+s*.198,y+.195,F+.277,.018,.145,.035,paint)
        if full:
            box(x+s*.194,y+.244,F+.397,.017,.025,.137,rim)
            box(x+s*.204,y+.247,F+.292,.014,.042,.011,'trim')
            rod((x+s*.184,y+.074,F+.38),(x+s*.257,y+.058,F+.405),.007,iron)
            box(x+s*.248,y+.056,F+.376,.031,.026,.066,'steel')
            box(x+s*.19,y+.306,F+.099,.056,.043,.021,iron)
    if full:
        # Recessed radiator, cap visor, rain channels and canvas lashings.
        box(x,y-.009,F+.178,.242,.016,.108,'iron',front='black')
        for j in range(5):
            box(x,y-.021,F+.184+j*.021,.239,.009,.009,'steel')
        for s in [-1,1]:
            box(x+.168*s,y-.013,F+.216,.056,.018,.043,'iron',front='lamp')
            box(x+.174*s,y-.028,F+.126,.032,.023,.025,'steel')
            box(x+.185*s,y+.18,F+.506,.008,.272,.007,'hub')
            rod((x+s*.168,y+.008,F+.321),(x+s*.064,y+.012,F+.35),.0045,'iron',3)
            rod((x+s*.146,y+.003,F+.325),(x+s*.069,y+.041,F+.441),.004,'iron',3)
            box(x+s*.196,y+.661,b+.11,.015,.26,.012,rim)
        box(x+.068,y+.195,F+.503,.161,.138,.012,'trim',top='hub')
        box(x+.068,y+.194,F+.514,.139,.117,.009,'sand')
        rod((x-.164,y+.328,b),(x-.164,y+.328,F+.563),.017,'iron',6,cap=True)
        box(x,y+.33,b,.394,.015,.207,paint)
        for s in [-1,1]:
            crate(x+s*.092,y+.448,b+.011,.176,.126)
            crate(x+s*.089,y+.449,b+.137,.167,.108)
        crate(x-.086,y+.635,b+.011,.168,.14)
        # Tied load cover over the forward part of the bed. Leave deck visible aft.
        arch=[(-.223,.133),(-.208,.247),(-.18,.292),(-.069,.305),(.068,.301),(.174,.286),(.208,.248),(.219,.129)]
        def canvas(i,t):
            dx,dz=arch[i]
            return x+dx,y+.348+t*.291,b+dz-.026*sin(pi*t)*(.65+.35*cos(6.28*i/3))
        for i in range(7):
            grid(lambda u,v:canvas(i+round(u),v),1,3,'grey',lambda u,v:((i+u)/7,v))
        for t in (.12,.83):
            for i in range(7):
                p,q=[(xx,yy,zz+.004) for xx,yy,zz in (canvas(i,t),canvas(i+1,t))]
                rod(p,q,.0045,'hemp',3)
            for s in [-1,1]:
                rod(canvas(7 if s==1 else 0,t),(x+s*.216,y+.364+t*.273,b+.02),.004,'hemp',3)

# x, y, width, depth, eave height, ridge rise, fabric strips
rows=[
    (-.489,-.888,.523,.519,.594,.108,('wheat','grey','wheat')),
    (-.523,-.337,.54,.524,.658,.042,('grey','drab')),
    (-.528,.232,.568,.54,.612,.092,('linen','grey')),
    (.523,-.196,.509,.531,.583,.121,('grey','grey','ochre')),
    (.548,.384,.548,.543,.631,.078,('linen','grey')),
    (.537,.977,.542,.557,.568,.06,('moss','grey')),
]
def frame(i,state):
    x,y,w,d,h,rise,palette=rows[i]
    z=F+h
    for s in [-1,1]:
        for t in [-1,1]:
            xx,yy=x+s*w*.471,y+t*d*.471
            rod((xx,yy,F),(xx,yy,z+.012),.013,'post')
            if not state:
                rod((xx,yy,z-.048),(xx,yy,z+.009),.017,'trim',4,cap=True)
            rod((xx,yy,z),(x,yy,z+rise),.011,'timber',3)
        rod((x+s*w*.47,y-d*.48,z),(x+s*w*.47,y+d*.48,z),.009,'post',3)
    rod((x,y-d*.48,z+rise),(x,y+d*.48,z+rise),.012,'slat')
    if not state:
        # Trading trestles, slatted storage and low woven mat.
        xx=x+(.066 if i<3 else -.066)
        box(xx,y,F,.349,.416,.193,'deck',top='mat')
        box(xx,y,F+.189,.376,.451,.027,'timber',top='deck')
        for s in [-1,1]:
            box(xx+s*.164,y-.212,F,.023,.025,.196,'slat')
        for j in [-1,1]:
            for k in [-1,1]:
                X=xx+j*.089
                Y=y+k*.104
                what=(i*3+(j+1)+k)%7
                if what==0: grain(X,Y,F+.216,.85)
                elif what in (2,4):basket(X,Y,F+.216,.97)
                elif what==5: can(X,Y,F+.216,.09)
                else:crate(X,Y,F+.216,.164,.114,a=rr(-.09,.09))

def tie(p,q):
    rod(p,q,.0038,'hemp',3)
    x,y,z=q
    rod((x,y,F),(x+.008,y-.006,z+.033),.009,'iron',4,cap=True)

def awning(i):
    x,y,w,d,h,r,palette=rows[i]
    count=len(palette)
    def cloth(u,v):
        a=abs(2*u-1)
        z=F+h+.017+r*(1-a)-.042*sin(pi*v)-.027*sin(pi*a)
        z+=.008*cos(29*u+v)*sin(pi*v)+.006*sin(17*v)*sin(a*pi)
        return (x+w*(u-.5),y+d*(v-.5),z)
    for j,name in enumerate(palette):
        # Wider centre panel on the approach. The narrower selvages retain
        # uncoloured canvas at the outside edges.
        split={0:(0,.227,.773,1),1:(0,.601,1),4:(0,.36,1)}.get(i)
        lo,hi=(split[j:j+2] if split else (j/count,(j+1)/count))
        fn=lambda u,v:cloth(mix(lo,hi,u),v)
        n=6 if i==0 and j==1 else 4 if count==3 else 5
        grid(fn,n,5,name)
        # Hanging fabric lip with an uneven hem.
        for t in ([0,1] if i in (0,3) else [0]):
            def hem(u,v):
                xx,yy,zz=fn(u,t)
                return (xx,yy+(.01+sin(xx*44)*.006)*(1-v)*(t*2-1),zz-(1-v)*(.066+.014*sin(xx*32+i)))
            grid(hem,n,1,name,lambda u,v:(u,.16*v))
    if i in (0,3):
        # Central ridge tensioning tabs, reinforced edge and corner lashings.
        for t in (0,1):
            xx,yy,zz=cloth(.5,t)
            rod((xx,yy,zz-.054),(xx,yy,zz+.017),.014,'trim',5,cap=True)
        for s in [-1,1]:
            xx,yy,zz=cloth((1+s)/2,0)
            rod((xx,yy,zz-.061),(xx,yy,zz+.011),.017,'hemp',5,cap=True)
            for j in range(4):
                rod(cloth((1+s)/2,j/4),cloth((1+s)/2,(j+1)/4),.005,'trim',3)
    if i in (0,2,3,5):
        vy=0 if i in (0,3) else 1
        for s in (-1,1):
            xx,yy,zz=cloth((1+s)/2,vy)
            dx=s*.075
            if i==0 and s==-1:dx=.028
            anchor_y=yy+(.159 if vy else -.207)
            if i==3 and s==1:
                # Run to a stake at the end of the steel rim, clear of cargo.
                dx=.083
                anchor_y=-.465
            tie((xx,yy,zz),(xx+dx,anchor_y,F+.042))

def shop_cover():
    y=.932
    for s in [-1,1]:
        x=-.354+s*.489
        rod((x,y,F+.583),(x,.513,F+.519),.012,'trim')
        rod((x,.513,F),(x,.513,F+.533),.014,'post',cap=True)
    for i,key in enumerate(['burlap','ochre','linen','burlap']):
        def cloth(u,v):
            t=(i+u)/4
            return (-.354+(t-.5)*1.002,.50+.419*v,F+.531+.079*v-.045*sin(pi*v)-.042*sin(pi*t)+.006*cos(46*t))
        grid(cloth,3,4,key)
        grid(lambda u,v:(cloth(u,0)[0],.50,cloth(u,0)[2]-.059*(1-v)),3,1,key,lambda u,v:(u,.13*v))

def stores(state):
    if not state:
        # Grain bins sit on short racks at the edge of the sales aisle.
        # Leave an unbroken central path between the displays.
        for x,y,key in [(-.202,-.326,'timber'),(-.201,.225,'slat')]:
            box(x,y,F,.147,.348,.119,key,top='mat')
            for t in [-1,1]:
                basket(x,y+.085*t,F+.119,.94)
        box(.241,.318,F,.137,.338,.142,'timber',top='mat')
        for i in range(4):
            can(.241,.201+.078*i,F+.142,.08)
        for i in range(3):
            rod((-.198,-.635+i*.082,F+.036),(-.231,-.651+i*.073,F+.326+i*.023),.034,
                ('rug','rug3','rug2')[i],7,cap=True,capkey='end')
        # Bundled carpets and dry goods face the open end of both lanes.
        crate(-.56,-1.221,F,.209,.162,d=.252,detail=True)
        carpets(-.56,-1.226,F+.172,4,.042)
        grain(-.342,-1.223,F,1.18)
        grain(-.254,-1.347,F,.94)
        basket(-.399,-1.37,F,1.02)
        can(-.704,-1.272,F,-.078)
        can(-.708,-1.183,F,.082)
        crate(.379,-.568,F,.213,.165,detail=True)
        basket(.391,-.564,F+.178,1.15)
        grain(.266,-.742,F,1.08)
        grain(.414,-.792,F,.91)
        for j in range(2):
            for i in range(2-j):
                crate(1.045+.188*i,-.283,F+.15*j,.182,.15,a=rr(-.05,.05))
        can(1.276,-.338,F,-.24)
        can(1.377,-.356,F,.045)
        for j in range(3):
            crate(-1.15+j*.21,1.107,F,.199,.164)
        crate(-.944,1.102,F+.164,.181,.159,a=.12)
        for i in range(2):
            bag(-.529+.174*i,.631,F,pi/2,.19,.164,.141,True,'flour')
        carpets(-.531,.623,F+.129,3,-.056)
        crate(-.176,.679,F,.209,.15)
        can(-.192,.659,F+.15,.138)
        basket(.682,1.352,F)
        # Packed stores at the far end and along the face of the eastern store.
        bag(.701,-.352,F,.066,.171,.12,.097,False,'sack3')
        bag(.706,-.207,F,-.13,.184,.13,.108,False,'flour')
        bag(.708,-.291,F+.09,-.28,.18,.106,.096,False,'sack')
        for j in range(2):
            crate(.429+j*.18,1.342,F,.169,.153,a=.035)
        crate(.447,1.342,F+.153,.155,.129,a=-.053)
        for j in range(2):
            can(-1.363,-.469-.132*j,F,-.06)
        # A small stand of rolled woven mats in their packing basket.
        ringbody([(-.709,-.796,F,.061,.052),(-.709,-.796,.156,.066,.060)],8,'bak','mat',False)
        for j in range(3):
            u=tau*j/3
            rod((-.709+.032*cos(u),-.796+.03*sin(u),.128),
                (-.709+.064*cos(u),-.796+.058*sin(u),.414+j*.036),
                .032,('rug','rug2','rug3')[j],7,cap=True,capkey='end')
        for x,y in ((-.137,.855),(.76,.209)):
            grain(x,y,F,.95)
            basket(x,y-.155,F,.89)
    else:
        for x,y,wid,n in [(-.534,-1.05,2,3),(.542,.46,2,2),(-.517,.41,2,2),(.92,-.247,3,2)]:
            for h in range(n):
                for j in range(wid-(h==n-1)):
                    crate(x+(j-.5)*.202,y,F+h*.163,.194,.163,a=rr(-.044,.044))
        for x,y in ((-.65,-.556),(.404,-.36),(.55,.852)):
            for j in range(3):
                grain(x+.14*(j%2),y+.146*(j//2),F,rr(.87,1.12),True)
        for j in range(5):
            xx=-.508+j*.058
            rod((xx,-.288,F+.028),(xx,.219,F+.028),.028,'wheat' if j%2 else 'drab',5,cap=2,capkey='end')
        for j in range(7):
            xx=.342+j*.041
            rod((xx,-.073,F+.016),(xx,.261,F+.016),.017,'post',4)

def shade():
    # Two independently rigged scrims. Nodes at the pole heads are fixed,
    # with catenary-like droop in each span and puckering between ties.
    for idx,(front,back) in enumerate([
        ([(-1.393,-.213,.979),(-.819,-.35,1.173),(-.115,.025,1.02)],
         [(-1.27,1.245,1.048),(-.658,1.435,1.217),(.25,1.366,.993)]),
        ([(.31,.183,1.086),(1.386,.241,.969)],
         [(.255,1.345,1.114),(1.322,1.18,1.047)])]):
        for i,p in enumerate(front+back):
            x,y,z=p
            low=F
            if -1.4<x<-.94 and -.235<y<.88:low=F+.605
            rod((x,y,low),(x,y,z+.024),.013,'post')
            rod((x,y,z-.036),(x,y,z+.028),.019,'trim',cap=True)
            if low==F:
                rod((x,y,z*.47),(x,y,z*.47+.042),.015,'steel')
            if i in (0,len(front)-1,len(front),len(front)*2-1):
                dx=.164 if x>0 else -.146
                dy=.224 if y>.8 else -.285
                tie(p,(max(-1.456,min(x+dx,1.46)),min(1.455,y+dy),F+.045))
        for k in range(len(front)-1):
            def scrim(u,v):
                a,b,c,d=map(Vector,(front[k],front[k+1],back[k],back[k+1]))
                pos=a.lerp(b,u).lerp(c.lerp(d,u),v)
                fu=sin(pi*u)
                fv=sin(pi*v)
                pos.y+=(1-2*v)*fu*(.094+.018*sin(u*20+v))
                if k==0:pos.x+=.057*(1-u)*fv
                if k==len(front)-2:pos.x-=.078*u*fv
                pos.z-=fu*.128+fv*.154-.059*fu*fv
                pos.z+=.026*sin(pos.x*23+pos.y*7)*fv+.017*cos(pos.y*26-6*u)*fu
                pos.z+=rr(-.011,.011)*(fu+fv)
                return tuple(pos)
            cloth=grid(scrim,8 if not idx else 10,12,'net',lambda u,v:((u+k)*(.73 if not idx else 1.04),v*1.31))
            # Roped selvedge along the near edge.
            for a,b in zip(cloth[0],cloth[0][1:]):
                rod(a,b,.004,'hemp',3)

def destroyed():
    # A sheared freight store on its side with a broken, heat-warped lid.
    x,y=1.068,.549
    box(x,y,F,.505,1.061,.235,'brib',top=None)
    box(x,.016,F,.494,.033,.253,'burn',front='burn')
    for s in [-1,1]:
        box(x+s*.231,y,F,.036,1.103,.268,'burn')
    def shell(u,v):
        return (x+(u-.5)*.47,y+(v-.5)*1.087,F+.271-.142*sin(pi*u)*sin(v*pi)+.024*cos(17*v+u*4))
    grid(shell,4,6,'brib',lambda u,v:(v,1-u),False)
    box(1.117,-.223,F+.01,.245,.416,.032,'burn',.32,top='brib')
    # Twisted wall panels and toppled door leaves at the former storerooms.
    for x,y,t in [(-1.105,.403,-.18),(-.364,1.164,1.35)]:
        def buckled(u,v):
            xx,yy=offsets(x,y,(u-.5)*.425,(v-.5)*.98,t)
            return (xx,yy,F+.086+.039*sin(u*8)+.034*sin(v*9)+rr(-.017,.017))
        ends=grid(buckled,4,6,'brib',lambda u,v:(v,u),False)
        for k in [0,4]:
            for m in range(0,6,2):
                rod(ends[m][k],ends[m+2][k],.017,'char',4)
    for s in (-1,1):
        x,y,_=DROP
        box(x+.382*s,y,F,.029,.77,.019,'rust',s*.063)
        box(x+s*.19,y+.364,F,.378,.046,.018,'iron',s*.093)
        for j in range(5):
            box(x+s*(.034+.045*j),y+.275,F,.017,.101,.009,'burn',rr(-.19,.19))
    for i,(x,y,w,d,h,r,p) in enumerate(rows):
        z=F+.022
        for j in range(4):
            a=rr(-1.24,1.24)
            L=rr(.22,.36)
            xx=x+rr(-.093,.093)
            yy=y+rr(-.09,.09)
            rod((xx-L*cos(a),yy-L*sin(a),z),(xx+L*cos(a),yy+L*sin(a),z+rr(.019,.19)),.014,pick(['char','timber','rust']),4)
        # Shredded sheets with an irregular perimeter and gaps between strips.
        if i==5:continue
        a=rr(-1.27,1.27)
        xx=x+rr(-.117,.117)
        yy=y+rr(-.093,.082)
        phase=rr(0,pi)
        kk=pick(['cinder','moss','ochre','cinder'])
        uv={}
        for j in range(6):
            for k in range(6):
                u,v=j/5,k/5
                xx1,yy1=offsets(xx,yy,((u-.5)*.434+.049*sin(v*7+phase))*rr(.7,1.24),
                                   ((v-.5)*.656+.049*cos(u*6+phase))*rr(.7,1.14),a)
                uv[j,k]=(xx1,yy1,z+rr(-.014,.039)+.119*sin(pi*u)*sin(pi*v)+.019*sin(u*14+v*9))
        for j in range(5):
            for k in range(5):
                if (k in (0,4) or j in (0,4)) and rr(0,1)<.27:continue
                ids=((j,k),(j+1,k),(j+1,k+1),(j,k+1))
                G.face([uv[m] for m in ids],kk,[(u/5,v/5) for u,v in ids],True)
        for t in range(3):
            rod((xx+.09*t,yy-.19,z),(xx-.17+t*.09,yy+.162,z+.13+t*.024),.011,'char',3)
    for x,y in ((-.913,.972),(-.667,.035),(.413,.299)):
        grid(lambda u,v:(x+.682*(u-.5)+rr(-.05,.05),y+.611*(v-.5)+rr(-.045,.045),
                         .072+.16*sin(pi*u)*sin(pi*v)+rr(-.043,.043)),7,6,'net',lambda u,v:(u*.67,v*.71))
    for x,y in ((-.458,-1.24),(.245,-.725),(.069,.454),(-1.245,.355),(.416,1.17),(-.582,.898)):
        crate(x,y,F,.166,.148,a=rr(-1.4,1.4),key=pick(['box','burn','pbox']))
        bag(x+.165,y-.102,F,rr(-.8,.8),cheap=True)
    for x,y in ((-.56,.36),(-.97,.612),(-.12,.97),(.45,-.36),(-.51,-.792),(.385,.87)):
        for k in range(6):
            a=rr(-pi,pi)
            L=rr(.081,.395)
            xx=x+rr(-.126,.126)
            yy=y+rr(-.126,.126)
            rod((xx,yy,F+.019),(xx+L*cos(a),yy+L*sin(a),rr(.089,.247)),rr(.012,.031),pick(['char','burn','timber','rust']),3,cap=True)
    for j in range(42):
        x=rr(-1.2,1.2)
        y=rr(-1.2,1.2)
        box(x,y,F+.014,rr(.05,.278),rr(.05,.149),rr(.009,.054),pick(['char','burn','rust']),rr(-pi,pi))

def construct():
    global G
    for state,key in enumerate(('Base','Scaffold','Rubble')):
        G=Mesh(key)
        ground(state==2)
        corners(state)
        say('ground and corners',G.tris)
        truck(state)
        say('after truck',G.tris)
        if state==2:
            destroyed()
        else:
            shipping(state)
            say('after freight',G.tris)
            for i in range(len(rows)):frame(i,state)
            say('after frames',G.tris)
            stores(state)
        G.obj()
    G=Mesh('Net')
    for i in range(len(rows)):awning(i)
    shop_cover()
    say('awnings',G.tris)
    shade()
    G.obj()
    sizes=[(o.name,len(o.data.loop_triangles)) for o in scene.objects if o.type=='MESH']
    say('Total',sum(t for _,t in sizes))
    for ob in scene.objects:
        if ob.type=='MESH':say(ob.name,'bounds',[(round(min(v.co[i] for v in ob.data.vertices),4),round(max(v.co[i] for v in ob.data.vertices),4)) for i in range(3)])

def read_binary():
    data=GLB.read_bytes()
    assert data[:4]==b'glTF' and len(data)==struct.unpack_from('<I',data,8)[0]
    size=struct.unpack_from('<I',data,12)[0]
    return json.loads(data[20:20+size]),data[20+size:]

def export():
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',export_yup=True,
        export_apply=True,export_animations=False,export_cameras=False,export_lights=False,
        export_materials='EXPORT',export_keep_originals=False,export_image_format='AUTO',
        export_jpeg_quality=88,export_image_quality=88,export_texcoords=True,export_normals=True)
    # Blender 5 uses dithered alpha. Specify the equivalent binary cutout at
    # runtime and keep both sides of the fabric visible in the glTF.
    doc,tail=read_binary()
    for m in doc['materials']:
        if m['name']=='Net':
            m.update(alphaMode='MASK',alphaCutoff=.45,doubleSided=True)
    js=json.dumps(doc,separators=(',',':')).encode('utf8')
    js+=b' '*(-len(js)%4)
    GLB.write_bytes(struct.pack('<4s4I',b'glTF',2,20+len(tail)+len(js),len(js),0x4e4f534a)+js+tail)
    say('File',GLB.stat().st_size)
    say('Images',doc['images'])
    say('Materials',doc['materials'])

def desert():
    # Render-only terrain. No lighting or backdrop is exported.
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.002))
    plane=bpy.context.object
    mat=bpy.data.materials.new('Preview ground')
    mat.use_nodes=True
    plane.data.materials.append(mat)
    nt=mat.node_tree
    nod=nt.nodes.new
    link=nt.links.new
    geo=nod('ShaderNodeTexCoord')
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=1
    def noise(scale,detail):
        n=nod('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.71
        link(geo.outputs['Object'],n.inputs['Vector'])
        return n.outputs['Fac']
    broad=noise(2.3,8)
    fine=noise(117,4)
    mix=nod('ShaderNodeMixRGB')
    link(broad,mix.inputs[1]);link(fine,mix.inputs[2])
    mix.inputs[0].default_value=.52
    ramp=nod('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.255
    ramp.color_ramp.elements[0].color=(.168,.107,.066,1)
    ramp.color_ramp.elements[1].position=.76
    ramp.color_ramp.elements[1].color=(.493,.361,.222,1)
    link(mix.outputs[0],ramp.inputs[0])
    link(ramp.outputs[0],bs.inputs['Base Color'])
    bump=nod('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.48
    bump.inputs['Distance'].default_value=.009
    link(fine,bump.inputs['Height'])
    link(bump.outputs['Normal'],bs.inputs['Normal'])

def previews():
    desert()
    world=bpy.data.worlds.new('Dry sky')
    scene.world=world
    world.use_nodes=True
    sky=world.node_tree.nodes['Background']
    sky.inputs['Color'].default_value=(.69,.785,1,1)
    sky.inputs['Strength'].default_value=.64
    bpy.ops.object.light_add(type='SUN')
    sun=bpy.context.object
    sun.data.energy=3.52
    sun.data.angle=math.radians(2.7)
    sun.data.color=(1,.928,.813)
    sun.rotation_euler=Vector((.47,.32,-1)).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add()
    camera=bpy.context.object
    scene.camera=camera
    azim=math.radians(26)
    dip=math.radians(50)
    vec=Vector((sin(azim)*cos(dip),-cos(azim)*cos(dip),sin(dip)))
    camera.location=Vector((0,0,.311))+vec*12
    camera.rotation_euler=(-vec).to_track_quat('-Z','Y').to_euler()
    camera.data.type='ORTHO'
    camera.data.ortho_scale=4.72
    scene.render.engine='CYCLES'
    scene.cycles.samples=16
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.cycles.transparent_max_bounces=8
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=.16
    R=scene.render
    R.image_settings.file_format='PNG'
    R.image_settings.color_mode='RGB'
    R.image_settings.color_depth='8'
    R.resolution_percentage=100
    def render(names,file,w,h):
        for name in ('Base','Net','Scaffold','Rubble'):
            bpy.data.objects[name].hide_render=name not in names
        R.filepath=str(file)
        R.resolution_x=w
        R.resolution_y=h
        bpy.ops.render.render(write_still=True)
    render(('Base','Net'),ROOT/'preview.png',1536,1320)
    # Place the two isolated camera views in a single contact sheet.
    from array import array
    w,h=1088,940
    sheet=bpy.data.images.new('States',width=w*2,height=h,alpha=False)
    buf=array('f',[0])*(w*h*8)
    for i,key in enumerate(('Scaffold','Rubble')):
        file=JPEG.parent/('_'+key+'.png')
        render([key],file,w,h)
        img=bpy.data.images.load(str(file),check_existing=False)
        source=array('f',[0])*(w*h*4)
        img.pixels.foreach_get(source)
        for y in range(h):
            at=(y*2+i)*w*4
            buf[at:at+w*4]=source[y*w*4:(y+1)*w*4]
        bpy.data.images.remove(img)
        file.unlink()
    sheet.pixels.foreach_set(buf)
    sheet.filepath_raw=str(ROOT/'preview-states.png')
    sheet.file_format='PNG'
    sheet.save()

def top_coverage(objects,net_image):
    """Orthographic overhead z-buffer with alpha-tested netting. Returns percent
    of the 3 x 3 plan showing the grey fabric, including through the holes."""
    from array import array
    n=300
    width,height=net_image.size
    rgba=array('f',[0])*(width*height*4)
    net_image.pixels.foreach_get(rgba)
    depth=[-99.]*(n*n)
    team=bytearray(n*n)
    for ob in objects:
        mesh=ob.data
        uv=mesh.uv_layers.active.data
        pts=[ob.matrix_world@v.co for v in mesh.vertices]
        for face in mesh.loop_triangles:
            kind=mesh.materials[face.material_index].name
            a,b,c=[pts[i] for i in face.vertices]
            dx,dy=b.x-a.x,b.y-a.y
            ex,ey=c.x-a.x,c.y-a.y
            det=dx*ey-dy*ex
            if abs(det)<1e-10:continue
            x0=max(0,int((min(a.x,b.x,c.x)+1.5)*n/3))
            x1=min(n,int((max(a.x,b.x,c.x)+1.5)*n/3)+1)
            y0=max(0,int((min(a.y,b.y,c.y)+1.5)*n/3))
            y1=min(n,int((max(a.y,b.y,c.y)+1.5)*n/3)+1)
            if kind=='Net':
                ta,tb,tc=[uv[j].uv for j in face.loops]
            for i in range(x0,x1):
                x=(i+.5)*3/n-1.5-a.x
                for j in range(y0,y1):
                    y=(j+.5)*3/n-1.5-a.y
                    s=(x*ey-y*ex)/det
                    t=(dx*y-dy*x)/det
                    f=1-s-t
                    if min(f,s,t)<-1e-6: continue
                    z=f*a.z+s*b.z+t*c.z
                    pid=j*n+i
                    if z<depth[pid]:continue
                    if kind=='Net':
                        tex=ta*f+tb*s+tc*t
                        p=(floor(tex.y*height)%height)*width+floor(tex.x*width)%width
                        if rgba[p*4+3]<.45:continue
                    depth[pid]=z
                    team[pid]=int(kind=='TeamColor')
    return 100*sum(team)/sum(t>-20 for t in depth)

def verify():
    clear()
    doc,_=read_binary()
    say('Fresh Blender import',bpy.app.version_string)
    bpy.ops.import_scene.gltf(filepath=str(GLB))
    bpy.context.view_layer.update()
    obs={o.name:o for o in scene.objects}
    parts=['Base','Net','Scaffold','Rubble']
    meshes=[obs[k] for k in parts]
    counts={}
    for ob in scene.objects:
        if ob.type=='MESH':
            ob.data.calc_loop_triangles()
            counts[ob.name]=len(ob.data.loop_triangles)
        say(ob.name,'parent',ob.parent.name if ob.parent else None,'triangles',counts.get(ob.name,0))
    total=sum(counts.values())
    say('Total triangles',total)
    def bounds(what):
        points=[ob.matrix_world@v.co for ob in what for v in ob.data.vertices]
        lo=tuple(round(min(p[k] for p in points),6) for k in range(3))
        hi=tuple(round(max(p[k] for p in points),6) for k in range(3))
        say('Bounding box',[o.name for o in what],lo,hi)
        return lo,hi
    allbox=bounds(meshes)
    basebox=bounds(meshes[:2])
    scafbox=bounds(meshes[2:3])
    wreckbox=bounds(meshes[3:])
    materials=sorted(m.name for m in bpy.data.materials if m.users)
    say('Materials',materials)
    size=GLB.stat().st_size
    say('File size',size,'bytes')
    say('DropOff',tuple(obs['DropOff'].matrix_world.translation))
    for img in doc['images']:
        say('Image',img)
        assert 'bufferView' in img and 'uri' not in img
        assert doc['bufferViews'][img['bufferView']]['byteLength']>0
    pictures={tuple(im.size):im for im in bpy.data.images if im.type=='IMAGE'}
    say('Image sizes',list(pictures))
    assert len(doc['images'])==2 and {'image/jpeg','image/png'}=={im['mimeType'] for im in doc['images']}
    assert (2048,2048) in pictures and (512,512) in pictures
    assert not any(doc.get(key) for key in ('animations','cameras','skins','lights'))
    assert not doc.get('extensions',{}).get('KHR_lights_punctual')
    assert not any('uri' in b for b in doc['buffers'])
    assert not any('uri' in img for img in doc['images'])
    assert len(materials)<=6 and 'TeamColor' in materials
    assert set(materials)=={'TeamColor','Canvas','Net'}
    assert set(obs)==set(parts+['IraqTradeBazaar','DropOff'])
    root=obs['IraqTradeBazaar']
    assert root.parent is None and root.type=='EMPTY' and root.matrix_world.translation.length<.0001
    assert all(o.parent==root for o in scene.objects if o!=root)
    assert obs['DropOff'].type=='EMPTY' and (obs['DropOff'].matrix_world.translation-Vector(DROP)).length<.0001
    assert set(counts)==set(parts) and 8000<=total<=16000 and size<5000000
    for lo,hi in (allbox,basebox,scafbox,wreckbox):
        assert min(lo[:2])>=-1.5001 and max(hi[:2])<=1.5001 and lo[2]>=-.0001 and hi[2]<=1.30001
        assert all(abs(hi[k]-lo[k]-3)<.03 for k in (0,1))
    assert wreckbox[1][2]<.4
    coverage=top_coverage(meshes[:2],pictures[512,512])
    say('TeamColor top coverage',round(coverage,2),'%')
    assert 8 <= coverage <= 12
    for ob in meshes[:2]:
        inside=[v for v in (ob.matrix_world@pt.co for pt in ob.data.vertices)
                if abs(v.x-DROP[0])<.365 and abs(v.y-DROP[1])<.363 and v.z>.065]
        say(ob.name,'vertices above pad interior',len(inside),[tuple(round(c,3) for c in p) for p in inside[:5]])
        assert not inside
    notes=f"""# Iraq Trade Bazaar

The finished camp uses `Base` and `Net`. For setup, show only `Scaffold`. For destruction, show only `Rubble`. The alternate meshes occupy the same site, so a general glTF viewer with every node enabled will show them superimposed.

## Verified GLB

Blender {bpy.app.version_string} re-imported the binary in a fresh process. The file is **{size:,} bytes** ({size/1000000:.3f} MB). All geometry uses one Blender unit per tile.

| Node | Parent | Triangles |
|---|---|---:|
| IraqTradeBazaar | none | 0 |
| Base | IraqTradeBazaar | {counts['Base']:,} |
| Net | IraqTradeBazaar | {counts['Net']:,} |
| DropOff | IraqTradeBazaar | 0 |
| Scaffold | IraqTradeBazaar | {counts['Scaffold']:,} |
| Rubble | IraqTradeBazaar | {counts['Rubble']:,} |
| **Total** | | **{total:,}** |

The playable pair totals {counts['Base']+counts['Net']:,} triangles. The root is an empty at ground centre (0, 0, 0). The front faces Blender −Y and glTF +Z. The empty `DropOff` is at Blender {DROP}, or glTF ({DROP[0]}, 0, {-DROP[1]}), at ground height in the middle of the unloading pad.

| State | Width × depth × height in tiles | Blender bounds (min to max) |
|---|---|---|
| All nodes | 3 × 3 × {allbox[1][2]:.4f} | {allbox[0]} to {allbox[1]} |
| Finished | 3 × 3 × {basebox[1][2]:.4f} | {basebox[0]} to {basebox[1]} |
| Setup | 3 × 3 × {scafbox[1][2]:.4f} | {scafbox[0]} to {scafbox[1]} |
| Destroyed | 3 × 3 × {wreckbox[1][2]:.4f} | {wreckbox[0]} to {wreckbox[1]} |

## Surfaces

`Canvas` and `TeamColor` share one 2048 × 2048 JPEG atlas baked in Python at quality 88. Matching cargo, panels and alternate states reuse UV islands. `Net` uses a 512 × 512 PNG with alpha masking. Both images have a bufferView and neither has a URI. All three materials have matte roughness. No cameras, lights or animation are included in the GLB.

The mid-grey awning and truck fabric covers approximately {coverage:.1f}% of the finished plan at a 300 × 300 overhead sample resolution, including visibility through the open net. The previews show the untinted fabric. The game supplies the team tint and switches states. No texture fallback was needed.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_trade_bazaar.py` in this folder. The script generates the atlas and meshes, exports the binary, renders both PNGs with the same 50° camera and launches the re-import check. The extra desert terrain and sun appear only in the previews. The left view in `preview-states.png` shows setup and the right view shows destruction.
"""
    (ROOT/'NOTES.md').write_text(notes)
    say('GLB checks passed')

def build():
    global JPEG,LACE
    clear()
    with tempfile.TemporaryDirectory(prefix='bazaar_',dir=ROOT) as work:
        JPEG=Path(work)/'Bazaar.jpg'
        LACE=Path(work)/'Scrim.png'
        maps()
        prepare()
        construct()
        export()
        # Re-import in a separate factory session, with no source images loaded.
        # Do this before the render so the report survives a render interruption.
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--verify-bazaar'],
                       cwd=str(ROOT),check=True)
        previews()
    say('Trade Bazaar complete')

if __name__=='__main__':
    if '--verify-bazaar' in sys.argv:
        verify()
    else:
        build()
