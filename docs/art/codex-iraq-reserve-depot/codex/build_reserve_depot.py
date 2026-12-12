"""Iraq Reserve Depot | Blender 5.3.1
blender -b --factory-startup --python build_reserve_depot.py
Append -- --check to perform only the clean GLB import and inventory.
"""
import bpy
from mathutils import Vector
import os, sys, math, random, struct, json, zlib, subprocess
from math import pi, sin, cos, sqrt
from pathlib import Path
from array import array

here = Path(__file__).resolve().parent
os.chdir(here)
glb = here / "reserve-depot.glb"
atlas = here / ".depot-bake.jpg"
lace = here / ".depot-lace.png"
draft = '--draft' in sys.argv
lanes = (-1.058, -.09, .878)
front = -1.04
pitch = .585
top = 1.148
drop = (1.49,-1.51,0)
R = random.Random(2041)
uni, pick = R.uniform, R.choice
def sat(x):
    return max(0,min(1,x))
def byte(x):
    return int(max(0,min(255,x)))

# Pixel-space UV charts, bottom left origin. Primitives with the same finish
# reuse the same trim sheets. Terrain, pad and bank charts have site-specific UVs.
charts = dict(soil=(0,0,1024,1024), bank=(1024,0,1024,512),
              ash=(1024,512,512,512), pad=(1536,512,512,512),
              duck=(0,1024,512,512), drab=(512,1024,512,512),
              team=(1024,1024,512,512))
for i,k in enumerate(('sack','mud','roll','timber')):
    charts[k] = (1536+(i%2)*256,1024+i//2*256,256,256)
for i,k in enumerate(('enamel','steel','iron','rubber','black','glass','vent','box',
                      'deck','tread','olive','door','sheet','panel','coal','edge')):
    charts[k]=((i%8)*256,1536+i//8*256,256,256)

def png_rgba(path,n,data):
    def chunk(typ,body):
        return struct.pack('>I',len(body))+typ+body+struct.pack('>I',zlib.crc32(typ+body))
    stream=b''.join(b'\0'+data[y*4*n:(y+1)*4*n] for y in reversed(range(n)))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',n,n,8,6,0,0,0))+
                     chunk(b'IDAT',zlib.compress(stream,4))+chunk(b'IEND',b''))

def field(r,n,steps):
    """Tileable octave noise, calculated once for the surface baker."""
    out=[0.0]*(n*n)
    for k,w in steps:
        noise=[r.uniform(-w,w) for _ in range(k*k)]
        coords=[]
        for i in range(n):
            t=i*k/n; j=int(t); f=t-j
            coords.append((j,(j+1)%k,f*f*(3-2*f)))
        idx=0
        for a,b,t in coords:
            line=[noise[a*k+x]*(1-t)+noise[b*k+x]*t for x in range(k)]
            for c,d,u in coords:
                out[idx]+=line[c]+(line[d]-line[c])*u
                idx+=1
    return out

def bake_scrim():
    # A thin knotted carrier with randomly cut, curling pieces of woven scrim.
    # Color and opacity share an RGBA sample so the mask survives glTF and mips.
    r=random.Random(389)
    n=512
    warp=field(r,n,[(5,6),(14,3.5),(34,1.6),(70,.55)])
    dye=field(r,n,[(4,1),(9,.66),(21,.57),(52,.25)])
    cuts=field(r,n,[(9,.27),(21,.45),(51,.54),(105,.29),(192,.21)])
    result=bytearray()
    for y in range(n):
        for x in range(n):
            i=y*n+x; a=warp[i]; b=warp[(i+43837)%262144]
            u=(x+y+a*1.05)*25/n
            v=(x-y+b*1.1)*25/n
            m=min(abs(u-round(u)),abs(v-round(v)))
            q=cuts[i]+.11*sin(v*5)-.12*sin(u*6)+.12*dye[i]
            web=m<.047+.018*q
            # Warped open lozenges bordered by rough patches of scrim.
            patch=m<.139+.179*q and q>-.125 or q>.688
            t=dye[i]+.21*cuts[i]
            c=((87,78,54) if t<-.5 else (129,123,83) if t<-.03 else
               (171,154,111) if t<.55 else (152,136,98))
            shade=(r.random()-.5)*24+q*11+sin(4*v)*5
            if web: shade-=7
            if abs(q-.14)<.10: shade+=9
            result.extend((byte(c[0]+shade),byte(c[1]+shade),byte(c[2]+shade),
                           255 if web or patch else 0))
    png_rgba(lace,n,result)

def bake_atlas():
    """Bake surface pigments and wear analytically into a shared sRGB atlas.
    Work on unlit albedo, independent of the preview's sun or render device.
    """
    print('Baking 2048 surfaces...',flush=True)
    r=random.Random(4751)
    N=512
    lo=field(r,N,[(5,.8),(10,.57),(19,.42),(37,.28),(68,.16)])
    hi=field(r,N,[(42,.64),(94,.46),(172,.42),(282,.36),(512,.48)])
    rgba=bytearray([255])*(2048*2048*4)
    colors=dict(soil=(172,142,101),bank=(159,127,84),ash=(83,70,56),pad=(170,146,110),
      duck=(187,165,120),drab=(108,105,73),team=(140,139,135),sack=(200,183,142),
      roll=(145,132,88),timber=(132,107,77),mud=(163,134,97),enamel=(191,169,129),
      steel=(117,110,93),iron=(81,75,64),rubber=(54,50,44),black=(41,39,34),
      glass=(55,67,70),vent=(85,80,70),box=(118,107,74),deck=(133,123,101),
      tread=(88,81,68),olive=(106,101,68),door=(180,161,125),sheet=(162,146,114),
      panel=(178,158,117),coal=(60,53,46),edge=(155,139,108))
    spots=[(-1.01,-1.62,.14,.068),(-.73,-1.77,.048,.045),(.13,-1.85,.12,.054),
           (1.63,-1.32,.123,.155),(.70,-1.46,.16,.07),(-.15,1.44,.12,.08)]
    for num,(k,(x0,y0,w,h)) in enumerate(charts.items()):
        base=colors[k]
        earth=k in ('soil','bank','ash','pad','mud')
        cloth=k in ('duck','drab','team','roll','sack')
        for j in range(h):
            y=sat((j-5)/(h-11)); dy=min(y,1-y)
            Y=(y*4-2 if k=='soil' else y*.93-1.975)
            ii=((j+51*num)&511)*512
            for i in range(w):
                x=sat((i-5)/(w-11)); dx=min(x,1-x)
                idx=ii+((i+num*91)&511)
                a=lo[idx]; b=hi[idx]; c=lo[(idx*1+151133)&262143]
                grain=(r.random()-.5)
                d=min(dx,dy)
                red=0; desert=0
                if earth:
                    v=a*14+b*19+c*6+grain*24
                    if b>1.02: v+=13
                    if b<-.94: v-=15
                    if k in ('soil','pad'):
                        X=(x*4-2 if k=='soil' else x*.96+1.01)
                        if k=='soil':
                            offset=min(abs(X-xx) for xx in lanes)
                            # Well travelled paired trackways, uneven pressed links
                            if Y<.1:
                                off=abs(offset-.303+.008*a+.018*sin(4*Y))
                                if off<.114:
                                    v-=18
                                    if (Y*18+off*5+.08*b)%1<.42: v-=18
                                    if off>.097: v-=9
                                if offset<.45: v-=4
                            v-=25*sat((Y+1.25)*5)*sat((1.56-abs(X))*9)
                            v-=18*sat((abs(X)-1.39)*9)
                        else:
                            off=abs(abs(X-1.49+.018*sin(6*Y))-.276)
                            v-=30*sat((off-.35)*9)+30*sat(1-d*15)
                            if off<.09:
                                v-=15
                                if (Y*22+off*5+.09*a)%1<.43: v-=21
                            v+=8
                        if Y<-1.1 or Y>1.2:
                            for sx,sy,rx,ry in spots:
                                if abs(sx-X)<rx*1.65 and abs(sy-Y)<ry*1.65:
                                    f=((X-sx)/rx)**2+((Y-sy)/ry)**2-.29*a-.19*b
                                    v-=sat(1-f*.68)*45+sat(1-f*2)*18
                    elif k=='bank':
                        v+=16*y-25*(1-y)**3+lo[((j//3)*512+i*2)&262143]*11
                    elif k=='ash':
                        v+=10*b+22*c+28*sat(1-6*d)-14
                    else:
                        v-=34*sat(1-d*21)
                        v+=6*sin(y*18+a*1.9)
                    red=a*2+c*3
                elif cloth:
                    streak=lo[(((j//4)*512)+i*3)&262143]
                    v=a*11+b*8+streak*(3+9*(1-y))+grain*12
                    v+=sin(i*pi*.74)*1.7+sin(j*pi*.79)*2
                    v+=9*y-19*(1-y)**5
                    v-=28*sat(1-20*d)
                    if k=='sack':
                        v+=7-26*sat(1-d*5)+5*cos(x*47+a*2)*(1-2*dy)
                        if .031<dy<.054: v-=18
                        if .056<dy<.063: v+=9
                    else:
                        v+=sin(28*x+a*.58)*5+sin(51*x+1.5*c)*2.6
                        # Folded hems, double seams and fastener holes
                        if .016<d<.023 or .033<d<.038: v-=27
                        if .024<d<.031: v+=13
                        if k!='team':
                            seam=abs((3*x+.5)%1-.5)
                            if seam<.013:v-=31
                            elif seam<.029:v+=8
                            if (dy-.048)**2+(((x*9)%1-.5)/9)**2<.000073:v-=57
                    desert=sat(.45-y)*10
                else:
                    v=8*a+6*b+grain*10+4*c
                    v+=6*y-16*(1-y)**6
                    v-=24*sat(1-d*16)+26*sat(1-d*57+.48*b)
                    desert=(1-y)**3*10
                    if k=='glass':
                        v+=32*y+6*c+8*(.48<(x-.4*y)%1<.57)-13
                    if k=='vent':
                        p=(y*13)%1
                        if d<.069:v+=38
                        elif p<.38:v-=42
                        elif p<.56:v+=33
                        if abs(x-.5)<.018:v+=22
                    elif k in ('door','panel','box','sheet','deck','edge'):
                        if .032<d<.047:v-=34
                        if .048<d<.059:v+=13
                        if (dx-.084)**2+(dy-.09)**2<.00058:v-=42
                        if k=='box':
                            if (y*5)%1<.039:v-=22
                            if .13<dx<.208:v-=29
                            if .197<dx<.216:v+=16
                            if .39<x<.61 and .73<y<.84:v-=44
                        if k=='panel':
                            if .16<y<.88 and .18<x<.82:
                                dd=min(y-.16,.88-y,x-.18,.82-x)
                                if dd<.018:v-=45
                                elif dd<.03:v+=13
                                else:v-=8
                            if .27<x<.40 and (.22<dy<.28):v-=41
                        if k=='door':
                            if .27<x<.42 and .52<y<.562:v-=70
                            if .09<dx<.153 and .185<dy<.25:v-=37
                        if k=='deck':
                            rib=(y*14)%1
                            if dx>.097 and dy>.029:
                                if rib<.26:v-=54
                                if .28<rib<.42:v+=24
                            if dx<.067:v-=16
                        if k=='sheet' and (x*12)%1<.17:v-=25
                    elif k in ('tread','rubber'):
                        if (y*13+dx*.6)%1<.20:v-=23
                        if k=='tread':
                            if .15<dx<.255:v+=26
                            elif dx<.08:v-=23
                    elif k=='coal':v+=b*11+c*12
                    elif k=='timber':v+=lo[((j*4)*512+i//4)&262143]*14
                p=4*((j+y0)*2048+i+x0)
                rgba[p]=byte(base[0]+v+red+desert)
                rgba[p+1]=byte(base[1]+v+desert*.63)
                rgba[p+2]=byte(base[2]+v*.94-red)
    tmp=here/'.albedo.png'
    png_rgba(tmp,2048,rgba)
    sc=bpy.context.scene
    sc.view_settings.view_transform='Standard'
    sc.render.image_settings.file_format='JPEG'
    sc.render.image_settings.quality=88
    im=bpy.data.images.load(str(tmp))
    im.save_render(str(atlas),scene=sc)
    bpy.data.images.remove(im)
    tmp.unlink()
    bake_scrim()
    print('Baked albedo and cutout scrim',flush=True)

# ------------------- Batched mesh and parametric primitives ------------------
V=Vector
def material(k):
    if k=='net':return 'Net'
    if k=='team':return 'TeamColor'
    if k in ('soil','bank','ash','pad','mud'):return 'Ground'
    if k in ('sack','duck','drab','roll'):return 'Canvas'
    if k in ('steel','iron','rubber','black','vent','tread','coal','deck','glass'):return 'Metal'
    return 'Paint'

def uv(k,u,v):
    if k=='net':return u,v
    x,y,w,h=charts[k]
    return (x+5.5+(w-11)*u)/2048,(y+5.5+(h-11)*v)/2048

square=[(0,0),(1,0),(1,1),(0,1)]
class Batch:
    def __init__(self,name,origin=(0,0,0)):
        self.name=name; self.origin=V(origin)
        self.verts=[]; self.lookup={}; self.faces=[]; self.uvs=[]
        self.cols=[]; self.mats=[]; self.soft=[]; self.tris=0
    def index(self,p):
        key=tuple(round(t,6) for t in p)
        if key not in self.lookup:
            self.lookup[key]=len(self.verts)
            self.verts.append(V(p))
        return self.lookup[key]
    def face(self,pts,k,coords=None,tone=1.,smooth=False):
        idx=[self.index(p) for p in pts]
        n=len(pts)
        if len(set(idx))<n:raise ValueError((pts,k))
        if coords is None:
            coords=square if n==4 else [(.5+.49*cos(i*2*pi/n),.5+.49*sin(i*2*pi/n)) for i in range(n)]
        self.uvs.extend(uv(k,*c) for c in coords)
        self.faces.append(idx); self.mats.append(material(k)); self.soft.append(smooth)
        self.tris+=n-2
        for i,p in enumerate(pts):
            mult=tone[i] if isinstance(tone,list) else tone
            self.cols.append(mult)
    def build(self,root,mats):
        from mathutils.bvhtree import BVHTree
        me=bpy.data.meshes.new(self.name)
        me.from_pydata([p-self.origin for p in self.verts],[],self.faces)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        bpy.context.collection.objects.link(ob); ob.parent=root; ob.location=self.origin
        used=list(dict.fromkeys(self.mats))
        for name in used:me.materials.append(mats[name])
        for f,ma,soft in zip(me.polygons,self.mats,self.soft):
            f.material_index=used.index(ma); f.use_smooth=soft
        me.uv_layers.new(name='UVMap').data.foreach_set('uv',array('f',(z for t in self.uvs for z in t)))
        # Low-frequency contact dirt. Bake a short hemisphere occlusion integral
        # to COLOR_0. Keep the open scrim out of the occluder set.
        solid=[f for f,k in zip(self.faces,self.mats) if k!='Net']
        tree=BVHTree.FromPolygons(self.verts,solid) if solid else None
        rays=[V((cos(i*2.4)*sqrt(1-z*z),sin(i*2.4)*sqrt(1-z*z),z)) for i in range(26) for z in [(i+.5)/13-1]]
        cache={}; values=array('f')
        for f,k in zip(me.polygons,self.mats):
            normal=f.normal.copy()
            for li in f.loop_indices:
                vi=me.loops[li].vertex_index; p=self.verts[vi]
                key=(vi,tuple(round(c,1) for c in normal))
                ao=1
                if tree and k!='Net':
                    if key not in cache:
                        pos=p+normal*.0028
                        occ=0; weight=0
                        for ray in rays:
                            dot=ray.dot(normal)
                            if dot<=0:continue
                            weight+=dot
                            dist=tree.ray_cast(pos,ray,.29)[3]
                            if dist is not None: occ+=dot*(1-sqrt(dist/.29))
                        cache[key]=1-.66*occ/max(.1,weight)
                    ao=cache[key]
                val=ao*self.cols[li]
                dust=(1-sat((p.z-.04)/.34))**2 if k not in ('Ground','Net') else 0
                val*=1-.11*dust
                values.extend((min(1,val),min(1,val*(1-.029*dust)),min(1,val*(1-.065*dust)),1))
        col=me.color_attributes.new(name='Patina',type='BYTE_COLOR',domain='CORNER')
        col.data.foreach_set('color',values)
        me.color_attributes.active_color=col
        me.update()
        print(self.name,self.tris,'triangles',flush=True)
        return ob

def box(c,size,k='enamel',angle=0,tone=1,roof=None,bottom=False):
    x,y,z=c; w,l,h=[v*.5 for v in size]; cs=cos(angle); sn=sin(angle)
    ring=[(x+u*cs-v*sn,y+v*cs+u*sn) for u,v in [(-w,-l),(w,-l),(w,l),(-w,l)]]
    lo=[(u,v,z-h) for u,v in ring]; hi=[(u,v,z+h) for u,v in ring]
    for i in range(4):
        j=(i+1)%4
        K=k[i] if isinstance(k,tuple) else k
        B.face([lo[i],lo[j],hi[j],hi[i]],K,tone=tone)
    B.face(hi,roof or (k[0] if isinstance(k,tuple) else k),tone=tone)
    if bottom:B.face(lo[::-1],'iron',tone=tone)

def beam(a,b,r,k='steel',n=4,cap=False,tone=1,smooth=False,uvrep=1):
    a=V(a); b=V(b); axis=(b-a).normalized()
    side=V((0,0,1)) if abs(axis.z)<.92 else V((0,1,0))
    u=axis.cross(side).normalized(); v=axis.cross(u)
    r1,r2=r if isinstance(r,tuple) else (r,r)
    offsets=[u*cos(2*pi*(i+.5)/n)+v*sin(2*pi*(i+.5)/n) for i in range(n)]
    lo=[a+off*r1 for off in offsets]; hi=[b+off*r2 for off in offsets]
    for i in range(n):
        j=(i+1)%n
        B.face([lo[i],lo[j],hi[j],hi[i]],k,[(i/n,0),((i+1)/n,0),((i+1)/n,uvrep),(i/n,uvrep)],tone,smooth)
    if cap:
        B.face(hi,k,tone=tone);B.face(lo[::-1],k,tone=tone)

def wire(a,b,r=.006,k='iron',tone=1):
    beam(a,b,r,k,3,tone=tone)
def grid(n,m,fn,k,tone=1,smooth=True,reverse=False):
    rows=[[fn(i/n,j/m) for i in range(n+1)] for j in range(m+1)]
    for j in range(m):
        for i in range(n):
            corners=[rows[j][i],rows[j][i+1],rows[j+1][i+1],rows[j+1][i]]
            if reverse:corners.reverse()
            B.face([c[0] for c in corners],k,[c[1] for c in corners],
                   [tone*(c[2] if len(c)>2 else 1) for c in corners],smooth)

def mark(s):print(B.name,s,B.tris,flush=True)

# -------------------------- Earthworks and hardstand -------------------------
def terrain(state):
    # Flush underside with crumbled bevel and chamfered corners.
    border=[]
    for t in range(4):
        for i in range(12):
            x=-1.91+3.82*i/11; y=-2+(uni(0,.031) if i%3 else 0)
            for _ in range(t):x,y=-y,x
            border.append((x,y,0.))
    inner=[(x*.96,y*.96,.036) for x,y,z in border]
    n=len(border)
    def soilface(pts,vals):
        B.face(pts,'soil',[(.5+x/4,.5+y/4) for x,y,z in pts],vals)
    center=(0,0,.036)
    for i in range(n):
        j=(i+1)%n
        soilface([border[i],border[j],inner[j],inner[i]],[.60,.60,.94,.94])
        if state==2:
            a=inner[i];b=inner[j]
            d=(a[0]*.68,a[1]*.68,.036);e=(b[0]*.68,b[1]*.68,.036)
            soilface([a,b,e,d],[.78,.78,.48,.48])
            soilface([d,e,center],[.48,.48,.26])
        else:soilface([inner[i],inner[j],center],[1,1,.87])
    B.face([(x,y,z) for x,y,z in border[::-1]],'soil',[(.5+x/4,.5+y/4) for x,y,z in border[::-1]],.48)

def sack(pos,angle,tone,size=1):
    # Pinched seams at the ends, broad shoulders, flattened loaded belly.
    x,y,z=pos; A=angle+uni(-.085,.085); ca,sa=cos(A),sin(A)
    half=uni(.135,.154)*size; w=uni(.082,.094); h=uni(.048,.058)
    def pt(u,v,t):
        return (x+u*half*ca-v*w*sa,y+v*w*ca+u*half*sa,z+h*t)
    ring=[]
    for a,b in [(-.83,-.82),(0,-1),(.85,-.85),(1,.0),(.81,.86),(0,1),(-.81,.83),(-1,0)]:
        ring.append((pt(a,b,uni(-.13,.15)),(.50+a*.5,.50+b*.5)))
    for s in (-1,1):
        lid=[(pt(a,b,s*uni(.81,1.05)),(.5+a*.5,.5+b*.5)) for a,b in
            [(-.64,-.58),(.66,-.56),(.64,.56),(-.65,.57)]]
        def f(cs):
            if s<0:cs=cs[::-1]
            B.face([q[0] for q in cs],'sack',[q[1] for q in cs],tone,True)
        f(lid)
        for i in range(4):
            j=(i+1)%4
            f([ring[2*i],ring[2*i+1],lid[i]])
            f([ring[2*i+1],ring[(2*i+2)%8],lid[j],lid[i]])

def earthworks(state):
    for side in (-1,0,1):
        start= -1.72 if side==-1 else (-.965 if side==1 else -1.72)
        end=1.68 if side else 1.72
        n=20 if state==0 else 14
        def site(a,b,z):
            return (b*side,a,z) if side else (a,b,z)
        sections=[]
        for i in range(n+1):
            t=i/n; a=start+t*(end-start)
            height=.322+.016*cos(t*pi*6)+uni(-.018,.018)
            if state==1: height*=.56+.21*sin(10*t+side)+.1*side
            if state==2:
                height*=.79-.78*max(0,cos(12*t+3*side))**2
            if i in (0,n) and state:height*=.44
            # Slumped cross section, broad flat parapet
            profile=[(1.482,0),(1.604,.61),(1.674,.96),(1.84,1),(1.964,.38),(1.991,0)]
            if state:profile=[(1.47,0),(1.66,.94),(1.82,1),(1.988,0)]
            sec=[]
            for j,(u,f) in enumerate(profile):
                A=a
                if i==0:A-=(.138 if side==-1 else .045)*(1-f)
                elif i==n:A+=.177*(1-f)
                else:A+=uni(-.045,.045)
                p=site(A,min(1.997,u+uni(-.032,.024)),.026+f*height)
                sec.append((p,(t,.045+.9*f),(.64+.36*f)*(.76 if state==2 else 1)))
            sections.append(sec)
        for i in range(n):
            for j in range(len(sec)-1):
                q=[sections[i][j],sections[i+1][j],sections[i+1][j+1],sections[i][j+1]]
                if side==1:q=q[::-1]
                B.face([s[0] for s in q],'bank',[s[1] for s in q],[s[2] for s in q])
        for idx in (0,-1):
            ps=[q[0] for q in sections[idx]]
            if (idx==0)==(side==1):ps.reverse()
            B.face(ps,'bank',tone=.72)
        if state:continue
        count=round((end-start)/.271)
        for row in range(2):
            for i in range(count-row):
                a=start+(i+.5+row*.5)*(end-start)/count
                z=.382+row*.084+uni(-.007,.009)+.012*cos((a-start)/(end-start)*6*pi)
                sack(site(a,1.753+uni(-.021,.021),z+uni(-.011,.007)),pi/2 if side else 0,uni(.64,.96))
    if not state:
        for side in [-1,1]:
            box((1.741*side,1.717,.172),(.306,.327,.333),'mud',roof='bank')
            for row in (0,1):
                sack((1.733*side,1.71,.378+row*.083),-side*.75,.76)
        for side,sy in [(-1,-1.813),(1,-1.016)]:
            for row in range(3):
                wid=.213-.019*row
                for n in (-1,1):
                    xx=side*(1.754+n*wid*.51+.013*sin(row*3.8))
                    box((xx,sy+row*.014,.087+row*.1),(wid,.098,.098),'mud',tone=.79+.065*row)
        for row in range(3):
            for i in range(2):
                box((-1.757,-1.57+i*.27+row*.022,.095+row*.096),(.41-row*.042,.267,.098),'mud',uni(-.015,.015),uni(.77,1))
        for row in range(2):
            for i in range(3):
                box((1.75,-.94+.206*i,.096+row*.101),(.365,.202,.10),'mud',tone=uni(.77,.96))

def gravel(n,state):
    for i in range(n):
        x=pick([-1,1])*uni(1.32,1.78); y=uni(-1.85,1.78)
        if i%3==0:x=uni(-1.75,1.74); y=uni(-1.91,-1.33)
        if x>.98 and y<-1.04:continue
        if abs(x)>1.50 and y>(-1.7 if x<0 else -1.0):z=.037+(abs(x)-1.5)*(.9 if not state else .42)
        else:z=.034
        w=uni(.014,.058); h=w*uni(.31,.91)
        tri=[(x-w,y-.55*w,z),(x+w,y-.38*w,z),(x+.25*w,y+.97*w,z)]
        for j in range(3):
            B.face([tri[j],tri[(j+1)%3],(x-.18*w,y,z+h)],'mud',tone=uni(.62,1))

def pad(damage=False):
    x,y,_=drop
    box((x,y,.042),(.949,.93,.018),'bank',roof='pad',tone=.62 if damage else 1)
    # Recessed sills are interrupted where the right-hand lane merges.
    for X,Y,w,l in [(1.959,y,.029,.94),(1.014,-1.838,.028,.269),(x,-1.973,.965,.031),
                     (1.668,-1.046,.59,.032)]:
        box((X,Y,.054),(w,l,.025),'iron',roof='steel')
    for Y in (-1.84,-1.21):
        box((1.919,Y,.067),(.066,.168,.031),'steel',roof='deck')
    for j in range(3):
        box((1.829,-1.158-.153*j,.055),(.085,.143,.012),'iron',roof='vent')
    for X in (1.059,1.93):
        box((X,-1.932,.056),(.078,.073,.017),'steel',roof='edge')

def ramp(cx,right):
    # Packed wedge, with two parallel steel traction mats.
    y1=-.791 if right else front+.012
    y0=-1.725
    # The pad is level. Move the incline into the last bay and set its outer
    # track into the pad at grade, with a shallow steel runout along the edge.
    toe=-1.04 if right else y0
    w=.426
    def z(y):return .052+.076*sat((y-toe)/(y1-toe))
    pts=[(cx-w,y0,z(y0)),(cx+w,y0,z(y0)),(cx+w,y1,z(y1)),(cx-w,y1,z(y1))]
    if right:
        runout=pts[:2]+[(cx+w,toe,.052),(cx-w,toe,.052)]
        B.face(runout,'bank',tone=.78)
        for i in (0,1,3):
            a,b=runout[i],runout[(i+1)%4]
            B.face([(a[0],a[1],.032),(b[0],b[1],.032),b,a],'bank',tone=.71)
        pts=[(cx-w,toe,.052),(cx+w,toe,.052)]+pts[2:]
    B.face(pts,'bank',tone=.78)
    for i in (0,1,3):
        a,b=pts[i],pts[(i+1)%4]
        B.face([(a[0],a[1],.032),(b[0],b[1],.032),b,a],'bank',tone=.71)
    for s in (-1,1):
        x=cx+.293*s
        for off,half,th,k in [(0,.102,.007,'deck'),(-.103,.011,.012,'steel'),(.103,.011,.012,'steel')]:
            X=x+off
            for a,b in ([(y0,toe),(toe,y1)] if right else [(y0,y1)]):
                ta=(a-y0)/(y1-y0);tb=(b-y0)/(y1-y0)
                rise=.43*th if right else th
                B.face([(X-half,a,z(a)+rise),(X+half,a,z(a)+rise),(X+half,b,z(b)+rise),(X-half,b,z(b)+rise)],
                       k,[(0,ta),(1,ta),(1,tb),(0,tb)])
        for f in (0,.27,.54,.81,1):
            y=y0+(y1-y0)*f
            box((x,y,z(y)+(.005 if right else .013)),(.207,.022,.007 if right else .015),'iron',roof='edge')
    box((cx,y1+.63,.079),(.864,1.26,.096),'bank',roof='bank',tone=.61)

# ------------------- Sectional sheds, tie downs and drapery ------------------
def profile(t):
    a=abs(t)
    return top-.078*a-.184*a**2.3

def frame(x,y,detail=0):
    points=[(x+.451*t,y,profile(t)-.027) for t in (-1,-.65,0,.65,1)]
    for s in (-1,1):
        X=x+s*.451
        beam((X,y,.04),(X,y,.891),.024,'enamel')
        if detail:
            box((X,y,.119),(.063,.063,.156),'steel',roof='edge')
            beam((X,y,.656),(x+s*.272,y,1.014),.014,'steel')
            box((X,y,.856),(.06,.058,.071),'steel')
    for a,b in zip(points,points[1:]):beam(a,b,.025,'enamel')
    if detail:
        beam((x-.45,y,.848),(x+.45,y,.848),.019,'edge')
        for sign in (-1,1):
            wire((x,y,1.111),(x+sign*.219,y,.848),.011,'steel')
            wire((x+sign*.219,y,.848),(x+sign*.293,y,1.004),.011,'steel')
        beam((x,y,.849),(x,y,1.11),.011,'enamel')

def roof(x,j,t,f):
    sag=sin(pi*f)
    y=front+pitch*(j+f)
    z=profile(t)-sag*(.078+.039*sin(pi*abs(t))+.019*cos(x*16+9*t+f*2))
    return (x+.466*t,y,z)

def sheds():
    for no,x in enumerate(lanes):
        for i in range(5):
            frame(x,front+i*pitch,i==0)
        for s in (-1,1):
            X=x+s*.451
            beam((X,front-.027,.864),(X,front+4*pitch+.03,.864),.022,'steel')
            beam((X,front,.345),(X,front+4*pitch,.345),.012,'edge')
            wire((X,front,.837),(X,front+pitch,.17),.008,'steel')
            wire((X,front+pitch*3,.17),(X,front+pitch*4,.845),.009,'steel')
        # Canvas liner and separate laced fabric saddle over the third bay.
        for j in (1,2,3):
            def lining(u,v):
                f=.097+.766*v+.039*cos(5*u+x)+.02*sin(9*u+4*v) if j==2 else v
                X,Y,Z=roof(x,j,(2*u-1)*.973,f)
                return (X,Y,Z+(.022 if j==2 else -.041)),(u,v)
            grid(8,4,lining,('drab','team','duck')[j-1])
            if j==2:
                for s in (-1,1):
                    for v in (0,1):
                        X,Y,Z=lining(0 if s<0 else 1,v)[0]
                        wire((X,Y,Z),(X,Y,.815),.009,'iron')
                        wire((X,Y,.816),(X,Y+(.059 if v else -.057),.842),.007,'edge')
        for s in (-1,1):
            # Lower windbreak. Olive end panels, exposed outer sand canvas.
            def wall(u,v):
                f=u*4; q=sin(pi*f)**2
                X=x+s*(.426-.025*q+.008*sin(u*37))
                Y=front+pitch*f
                return (X,Y,.137+.603*v-.049*q*v),(u,v),.67+.33*v
            grid(12,2,wall,'duck' if (s==1 and no==2 or s==-1 and no==0) else 'drab',reverse=s<0)
        # Back wall stops above grade to ventilate the bay.
        def wallend(u,v):
            return (x+(u-.5)*.883,front+4*pitch-.019+.033*sin(pi*u),.127+.692*v),(u,v),.7+.3*v
        grid(4,2,wallend,'drab',reverse=True)
        # Rolled canvas above the opening, clipped to the truss.
        beam((x-.444,front-.033,.841),(x+.444,front-.033,.841),.043,'roll',7,True,smooth=True)
        for d in (-.334,.327):
            beam((x+d-.016,front-.033,.841),(x+d+.016,front-.033,.841),.046,'iron',6)
        # Two plain recognition cloths follow the slope of the outer roofs.
        if no!=1:
            def patch(u,v):
                t=(.19+.647*u)*(1 if no==2 else -1)
                X,Y,Z=roof(x,0,t,.148+v*.7+.055*u-.019*sin(6*u))
                return (X,Y,Z+.024),(u,v)
            grid(4,4,patch,'team',reverse=no==0)
            for U in (0,1):
                for W in (0,1):
                    A=patch(U,W)[0]
                    wire(A,(A[0],A[1]+(.068 if W else -.067),A[2]+.006),.006,'iron')
        for j in (0,1,4):
            # Edge ropes stitched to the net over the hoops.
            ps=[(x+t*.468,front+pitch*j,profile(t)+.007) for t in (-1,-.65,0,.65,1)]
            for a,b in zip(ps,ps[1:]):
                wire(a,b,.009,'edge')
    for side,x in [(-1,lanes[0]),(1,lanes[2])]:
        for i in range(5):
            y=front+pitch*i
            anchor=(side*1.666,y+(.179 if i!=4 else -.189),.341)
            wire((x+.451*side,y,.872),anchor,.006,'iron')
            wire((anchor[0],anchor[1],.285),(anchor[0],anchor[1],.398),.016,'timber')
            if i<4:
                wire((x+.446*side,y,.847),(side*1.536,y+.072,.087),.006,'edge')
    for a in range(2):
        X=(lanes[a]+lanes[a+1])*.5
        wire((X,front,.84),(X,front-.428,.055),.005,'iron')
        beam((X,front-.436,.04),(X,front-.452,.115),.014,'steel')

def roofnets():
    for no,x in enumerate(lanes):
        for j in range(4):
            def cloth(u,v):
                t=2*u-1
                X,Y,Z=roof(x,j,t,v)
                if abs(t)>.999:
                    X+=.01*t*sin(pi*v)
                if j==0:Y-=.082*(1-v)*(.6+.38*cos(t*11)+.31*sin(t*29))
                if j==3:Y+=.066*v*(1-.43*sin(t*19))
                return (X,Y,Z),(x*.8+u*.915,(j+v)*.433+.1*no),.91+.09*cos(t*3)
            grid(10,4,cloth,'net')
        for s in (-1,1):
            outer=(s==1 and no==2 or s==-1 and no==0)
            def skirt(u,v):
                f=4*u
                q=sin(f*pi)**2
                X,Y,Z=roof(x,min(3,int(f)),s,f-min(3,int(f)))
                low=.28+.091*sin(f*4+x)+.066*cos(f*16)+.027*cos(71*u)
                if not outer:low=.526+.11*q
                a=(.11 if outer else .006)
                return (X+s*a*(1-v)*(.97-.57*q),Y+(1-v)*.021*sin(f*14),Z*v+low*(1-v)),(u*1.95+.4*no,v*.49+.3*u),.71+.26*v
            grid(16,3,skirt,'net',reverse=s<0)
        def rear(u,v):
            Z=profile(2*u-1)
            return (x+(u-.5)*.947,front+4*pitch+.048+.045*sin(4*u+2*v),Z*v+(.366+.066*cos(24*u))*(1-v)),(u*.8,v*.65)
        grid(8,3,rear,'net',reverse=True)

def curtains():
    for no,x in enumerate(lanes):
        def hanging(u,v):
            t=2*u-1
            low=.283+.039*cos(2*pi*t+x*8)+(.324-.043*no)*(1-t*t)+.035*cos(34*u+no)
            z=low*(1-v)+(profile(t)-.008)*v
            y=front-.048+(.027*sin(27*u+no)+.017*sin(54*u+.8*v))*(1-.81*v)-.029*sin(v*pi)
            return (x+.451*t*(1-.05*(1-v)),y,z),(u*.781+.21*no,z*.697),.86+.12*v
        grid(16,5,hanging,'net')
        for s in (-1,1):
            wire(hanging((s+1)/2,0)[0],hanging((s+1)/2,1)[0],.006,'net')

# ------------------------- Low silhouetted vehicles -------------------------
def hull(x,y,burn=False,angle=0):
    cs,sn=cos(angle),sin(angle)
    def p(a,b,z):return (x+a*cs-b*sn,y+a*sn+b*cs,z)
    z=.042 if burn else .128
    kt='coal' if burn else 'enamel'
    kd='coal' if burn else 'steel'
    for s in (-1,1):
        a=s*.294
        box(p(a,0,z+.086),(.152,.918,.166),('tread','rubber','rubber','rubber'),angle,.84,'tread')
        box(p(a,-.003,z+.186),(.166,.947,.031),kd,angle,.9,kt)
        if not burn:
            for yy in (-.362,.34):
                beam(p(s*.34,yy,z+.085),p(s*.375,yy,z+.085),.078,'rubber',8,True)
            box(p(s*.228,-.458,z+.206),(.071,.027,.033),'iron',angle)
    box(p(0,.019,z+.124),(.45,.833,.13),kd,angle,.65,kt)
    def octagon(w,l,ch,dy,Z):
        return [p(u,v+dy,Z) for u,v in [(-w+ch,-l),(w-ch,-l),(w,-l+ch),(w,l-ch),(w-ch,l),(-w+ch,l),(-w,l-ch),(-w,-l+ch)]]
    for layer in range(2):
        if layer==0:
            lo=octagon(.314,.481,.086,0,z+.142)
            hi=octagon(.291,.376,.077,.042,z+.251)
        else:
            lo=octagon(.261,.268,.098,.025,z+(.207 if burn else .253))
            hi=octagon(.217,.209,.07,.046,z+(.311 if burn else .379))
            if burn:
                a=1.45*angle
                def twist(point):
                    X,Y,Z=point
                    return (x+(X-x)*cos(a)-(Y-y)*sin(a),y+(Y-y)*cos(a)+(X-x)*sin(a),Z-.032*(1+sin(a*9))*(.5+Y-y))
                lo=list(map(twist,lo));hi=list(map(twist,hi))
        for i in range(8):
            j=(i+1)%8
            B.face([lo[i],lo[j],hi[j],hi[i]],kt,tone=.82 if layer else .73)
        B.face(hi,'coal' if burn else 'panel')
    if not burn:
        beam(p(.084,.059,z+.38),p(.084,.059,z+.414),.078,'steel',8,True)
        box(p(-.09,.021,z+.394),(.093,.088,.026),'iron',angle)
        box(p(0,-.238,z+.312),(.123,.081,.086),kd,angle)
        beam(p(0,-.24,z+.316),p(0,-.723,z+.331),.028,kt,7,True)
        beam(p(0,-.707,z+.33),p(0,-.731,z+.331),.031,'black',6,True)
    else:
        beam(twist(p(0,.05,.346)),twist(p(0,.05,.361)),.11,'black',7,True)
        beam(twist(p(.028,-.196,.309)),twist(p(.096,-.723,.147)),.028,'coal',5,True)

# ---------------------- Communications and camp services ---------------------
mx,my=-1.377,1.443
def lattice(a,b,r0,r1,levels,burn=False):
    axis=(V(b)-V(a)).normalized()
    u=axis.cross(V((0,1,0))).normalized();v=axis.cross(u).normalized()
    metal='iron' if burn else 'steel'
    light='edge' if burn else 'enamel'
    def joint(i,j):
        t=i/levels; theta=(j/3)*2*pi+.18
        return V(a).lerp(V(b),t)+(u*cos(theta)+v*sin(theta))*(r0*(1-t)+r1*t)
    for j in range(3):
        beam(joint(0,j),joint(levels,j),.016 if not burn else .012,light)
        for i in range(levels):
            wire(joint(i,j),joint(i,j+1),.01,metal)
            wire(joint(i,j),joint(i+1,j+1),.011,light)
            if not burn and levels>6:
                wire(joint(i,j+1),joint(i+1,j),.007,metal)

def reflector(c,axis,r,k):
    axis=V(axis).normalized();u=axis.cross(V((0,0,1))).normalized();v=axis.cross(u)
    c=V(c); segments=14
    def rim(i,t=1):
        a=2*pi*i/segments
        return c+axis*(.34*r*t*t)+(u*cos(a)+v*sin(a))*r*t
    for i in range(segments):
        B.face([c,rim(i,.55),rim(i+1,.55)],k,smooth=True)
        B.face([rim(i,.55),rim(i),rim(i+1),rim(i+1,.55)],k,smooth=True)
        wire(rim(i),rim(i+1),.006,'edge')
    for i in (1,6,11):wire(rim(i,.9),c+axis*(.83*r),.004,'iron')
    beam(c+axis*(.78*r),c+axis*r,.024,'iron',6,True)
    beam(c-axis*.076,c,.046,'steel',6)

def mast():
    def m(a,b,z):return (mx+a,my+b,z)
    box(m(0,0,.102),(.301,.29,.137),'steel',roof='panel')
    lattice(m(0,0,.155),m(0,0,2.328),.146,.066,10)
    beam(m(0,0,.15),m(0,0,2.386),.014,'iron')
    for z,r in [(.333,.145),(1.23,.116),(2.269,.086),(2.337,.079)]:
        beam(m(0,0,z),m(0,0,z+.042),r,'steel',6,True)
    for tx,ty,tz in [(-1.858,.137,.304),(.014,1.877,.298),(-1.928,1.925,.178)]:
        wire(m(0,0,1.902),(tx,ty,tz),.005,'iron')
        if ty<1:
            wire(m(0,0,1.215),(tx,ty,tz),.005,'edge')
        beam((tx,ty,tz-.081),(tx,ty,tz+.082),.013,'iron')
    # Cantilever arms, whip aerials and a small parabolic receiver.
    beam(m(-.337,0,2.236),m(.324,0,2.236),.019,'edge')
    for s in (-1,1):
        wire(m(0,0,2.06),m(.253*s,0,2.234),.01,'iron')
        beam(m(.298*s,0,2.172),m(.298*s,0,2.469),.014,'steel')
        beam(m(.298*s,0,2.262),m(.298*s,0,2.41),.026,'enamel',6,True)
        wire(m(.298*s,0,2.439),m(.298*s,0,2.59-.058*s),.006,'iron')
    beam(m(0,0,2.32),m(0,0,2.55),.026,'enamel',6,True)
    beam(m(0,0,2.53),m(0,0,2.785),(.012,.006),'iron')
    beam(m(0,-.037,1.972),m(.124,-.176,1.981),.024,'steel')
    reflector(m(.128,-.173,1.981),(.56,-.68,.53),.194,'enamel')
    box(m(-.084,-.064,1.669),(.086,.111,.197),'panel',roof='edge')

def wheels(x,y,w,r):
    for s in (-1,1):
        beam((x,y+s*(w-.057),r+.04),(x,y+s*w,r+.04),r,'rubber',9,True)
        beam((x,y+s*w,r+.04),(x,y+s*(w+.008),r+.04),r*.51,'steel',7,True)

def services():
    # Mobile command office, generator skid, and the horizontal fuel bowser.
    x=-.731;y=1.444
    wheels(x-.13,y,.194,.097)
    box((x,y,.195),(.838,.358,.067),'iron')
    box((x,y,.368),(.794,.343,.31),('sheet','door','panel','door'),roof='edge')
    box((x,y,.534),(.841,.374,.041),'edge',roof='enamel')
    for a in (-.219,.024,.219):
        box((x+a,y-.177,.404),(.144,.013,.089),'glass')
    for a in (-.291,.29):
        beam((x+a,y-.144,.04),(x+a,y-.144,.243),.015,'steel')
        beam((x+a,y-.144,.037),(x+a,y-.144,.055),.043,'iron',6)
    box((x+.191,y,.594),(.219,.198,.08),'vent',roof='vent')
    box((x-.147,y,.569),(.179,.184,.033),'steel',roof='panel')
    wire((x-.27,y+.09,.549),(x-.277,y+.09,.993),.007)
    box((.005,y,.085),(.472,.261,.079),'steel',roof='iron')
    box((.005,y,.224),(.424,.226,.211),('vent','vent','door','panel'),roof='olive')
    beam((-.142,y-.058,.314),(-.142,y-.058,.421),.017,'iron',6,True)
    box((.087,y,.336),(.131,.113,.015),'edge',roof='vent')
    y=1.448
    wheels(.81,y,.191,.101)
    box((.886,y,.168),(.861,.246,.06),'iron',roof='steel')
    beam((.517,y,.327),(1.206,y,.327),.156,'enamel',12,True,smooth=True)
    for a in (.61,1.092):
        beam((a,y,.327),(a+.034,y,.327),.162,'steel',12)
    beam((.839,y,.472),(.839,y,.506),.063,'iron',8,True)
    for s in (-1,1):beam((.54,y+s*.12,.153),(.277,y,.15),.017,'edge')
    box((1.261,y,.264),(.11,.229,.158),'olive',roof='panel')

def drum(x,y,z=.042,k='olive',full=True):
    beam((x,y,z),(x,y,z+.199),.069,k,9,True,smooth=True)
    if full:
        for h in (.048,.145):
            beam((x,y,z+h),(x,y,z+h+.009),.074,'steel',9)
        beam((x+.026,y+.012,z+.199),(x+.026,y+.012,z+.207),.011,'iron',5,True)

def case(x,y,z=.041,a=0,scale=1):
    box((x,y,z+.067*scale),(.258*scale,.156*scale,.132*scale),'box',a,uni(.74,1),'box')
    for s in (-1,1):
        box((x+s*.086*scale*cos(a),y+s*.086*scale*sin(a),z+.14*scale),
           (.016*scale,.16*scale,.015*scale),'iron',a,.85,'steel')
def lamp(x,y):
    box((x,y,.152),(.069,.069,.219),'steel',roof='iron')
    beam((x,y,.161),(x,y,1.052),.015,'edge',6)
    beam((x-.11,y,1.031),(x+.11,y,1.031),.013,'steel')
    for s in (-1,1):
        X=x+.065*s
        box((X,y,1.084),(.098,.062,.082),'iron',roof='steel')
        box((X,y-.033,1.084),(.08,.006,.057),'sack',roof='edge')
    wire((x,y-.011,.234),(x+.039,y,.673),.003)
    wire((x+.039,y,.673),(x,y,1.026),.003)

def stores():
    for x,y in [(1.423,-.85),(1.436,-.70),(1.416,-.55),(-1.534,-1.26),(-1.54,-1.412)]:
        drum(x,y,k=pick(['olive','edge','olive','steel']))
    for i in (0,1):
        case(1.44,-.24+.252*i,a=pi/2+.023)
    case(1.437,-.161,.192,pi/2-.045,.85)
    case(-1.526,-1.703,a=pi/2+.013,scale=.81)
    case(-1.527,-1.701,.167,pi/2+.056,.77)
    lamp(1.428,-1.008);lamp(-1.491,-1.12)

# ----------------------------- Replacement states --------------------------
def scaffold():
    terrain(1);earthworks(1);pad();gravel(57,1)
    for i,x in enumerate(lanes):
        for j in range(5):
            y=front+pitch*j
            if j>=(0,2,5)[i]:
                frame(x,y, j==(0,2,5)[i])
            for s in (-1,1):
                X=x+s*.451
                box((X,y,.08),(.078,.081,.091),'steel',roof='iron')
                if i==2 and j>0 or i==1 and j<2:
                    beam((X,y,.11),(X,y,uni(.23,.66)),.024,'edge')
        if i<2:
            Y=front+pitch*2*i
            for s in (-1,1):
                X=x+s*.451
                beam((X,Y,.86),(X,1.32,.86),.023,'steel')
                wire((X,Y,.86),(X,Y-.511,.054),.008)
                wire((X,1.3,.86),(X,.719,.149),.009)
        # Bare temporary decking in the lanes.
        for s in (-1,1):
            box((x+.287*s,-.151,.053),(.17,2.27,.039),'steel',roof='deck',tone=.83)
    # Net partially unrolled across the first two hoops.
    x=lanes[0]
    for j in (2,3):
        def hanging(u,v):
            X,Y,Z=roof(x,j,2*u-1,v)
            if j==2:
                Y+=(.32+.2*cos(pi*u))*(1-v)
                Z-=(.19+.085*sin(6*pi*u))*(1-v)
            return (X,Y,Z),(u*.94,(v+j)*.461)
        grid(8,3,hanging,'net')
    for i in range(3):
        # Stacked prefabricated bent trusses
        x=lanes[2]; y=.064+i*.337
        ps=[(x+t*.442,y+profile(t)-.85,.102) for t in (-1,-.66,0,.66,1)]
        for a,b in zip(ps,ps[1:]):beam(a,b,.027,'enamel')
        beam(ps[0],ps[-1],.016,'edge')
        for j in (-1,1):beam(ps[2],(x+.28*j,y+.037,.095),.016,'steel')
        for s in (-1,1):box((x+.25*s,y+.109,.056),(.065,.316,.039),'timber')
    for x,y in [(-.128,-.774),(-.115,-.552),(-.14,-.662),(.859,-.426)]:
        z=.294 if y==-.662 else .137
        beam((x-.365,y,z),(x+.365,y,z),.1,'roll',8,True,smooth=True)
        beam((x-.355,y,z),(x+.357,y,z),.106,'net',8,smooth=True)
        for s in (-1,1):
            X=x+s*.211
            beam((X-.014,y,z),(X+.014,y,z),.11,'iron',6)
    box((mx,my,.114),(.262,.236,.148),'steel',roof='panel')
    lattice((mx,my,.168),(mx,my,.868),.141,.108,3)
    lattice((-.946,1.449,.154),(-.073,1.449,.154),.106,.085,4)
    lattice((.011,1.453,.126),(.97,1.453,.126),.085,.061,4)
    for y in (-1.769,-1.56,-1.36):
        case(1.336,y,a=.05)
    case(1.336,-1.536,.19,-.16)
    for x,y in [(1.72,-1.79),(1.728,-1.63),(1.572,-1.73),(1.723,-1.462),(-1.25,-1.4),(-1.081,-1.42)]:
        drum(x,y,full=False)
    for j in range(4):
        sack((-1.728,-1.367+j*.277,.241),pi/2,uni(.75,1))
    for j in range(4):
        case(.041,.425+j*.184,a=uni(-.056,.056))

def ruin():
    terrain(2);earthworks(2);pad(True);gravel(65,2)
    for i,x in enumerate(lanes):
        # Soot-dark hardstanding spills out through breached entrances.
        def scorch(u,v):
            return (x+(u-.5)*(.893+.067*sin(v*16+i)), -1.46+2.59*v+.11*cos(8*u+i),.038+i*.0006), (u,v),.48+.46*abs(2*u-1)
        grid(6,7,scorch,'ash')
        hull(x,(-.322,-.547,-.143)[i],True,(.155,-.208,.09)[i])
        for s in (-1,1):
            pts=[]
            for j in range(6):
                Y=front+.45*j
                X=x+.43*s+uni(-.08,.08)
                z=uni(.059,.28)
                pts.append((X,Y,z))
                beam((x+.449*s,Y,.037),(X,Y,z),.019,'coal')
            for a,b in zip(pts,pts[1:]):
                beam(a,b,.021,pick(['coal','iron','steel']),tone=.73)
            for j in range(2):
                box((x+.289*s+uni(-.035,.035),-1.222-.339*j,.052),(.179,.33,.033),'iron',uni(-.11,.11),.46,'deck')
        for y in (.379,.79,1.206):
            pts=[(x+.46*t,y+uni(-.167,.167),uni(.066,.266)) for t in (-1,-.56,0,.451,1)]
            for a,b in zip(pts,pts[1:]):
                beam(a,b,.023,pick(['coal','iron','edge']),tone=.61)
            wire(pts[0],pts[3],.011)
            wire(pts[3],pts[4],.012)
        for cnt in range(2):
            X=x+uni(-.156,.147);Y=.441+cnt*.517
            def heap(u,v):
                a=(u-.5)*2;b=(v-.5)*2
                h=(1-a*a)*(1-b*b)
                return (X+a*.413+.051*cos(b*7),Y+b*.407+.081*sin(a*7),
                        .052+h*(.14+.055*cos(11*a)+.043*sin(14*b))+.044*sin(6*a+5*b)**2),(u*.72,v*.7),uni(.31,.64)
            grid(6,5,heap,'net')
        # Exposed pieces of scorched tent fabric.
        for j in range(4):
            X=x+uni(-.31,.31); Y=uni(.35,1.25)
            box((X,Y,.061),(uni(.143,.407),uni(.154,.49),.04),pick(['coal','drab']),uni(-1,1),.53)
    lattice((-1.476,1.493,.207),(.568,.339,.26),.143,.077,9,True)
    beam((.557,.342,.257),(1.025,.124,.087),.018,'iron')
    beam((.548,.11,.115),(.648,.562,.277),.015,'steel')
    reflector((.752,.423,.1),(.08,.56,.91),.17,'coal')
    for i in range(52):
        x=uni(-1.77,1.77);y=uni(-1.82,1.72)
        if abs(x)<1.38 and -.944<y<.3:continue
        box((x,y,uni(.047,.076)),(uni(.04,.116),uni(.078,.304),uni(.027,.069)),pick(['iron','coal','mud','timber']),uni(-pi,pi),uni(.45,.92))
    for x,y in [(-1.41,-1.47),(-.65,-1.59),(1.54,-1.395),(-.427,1.43)]:
        sack((x,y,.094),uni(-1,1),.48)
    for j in range(3):
        x=-.859+.369*j
        box((x,1.479,.123),(.35,.29,uni(.116,.173)),'coal',uni(-.111,.111),.91,'vent')

def make_geometry():
    global B
    parts={}
    for name in ('Base','Net','Nets','Scaffold','Rubble'):
        B=parts[name]=Batch(name,(lanes[1],front-.048,top) if name=='Nets' else (0,0,0))
        if name=='Base':
            terrain(0);earthworks(0);gravel(70,0)
            pad()
            for x in lanes:ramp(x,x==lanes[-1])
            sheds()
            for x in lanes:hull(x,-.536)
            mast();services();stores()
        elif name=='Net':roofnets()
        elif name=='Nets':curtains()
        elif name=='Scaffold':scaffold()
        else:ruin()
        print(name,B.tris,[(round(min(p[i] for p in B.verts),4),round(max(p[i] for p in B.verts),4)) for i in range(3)],flush=True)
    print('total',sum(b.tris for b in parts.values()),flush=True)
    return parts

# --------------------------- glTF shading and export ------------------------
def make_materials():
    maps={n:bpy.data.images.load(str(file)) for n,file in [('bake',atlas),('net',lace)]}
    mats={}
    for key in ['Canvas','Ground','Paint','Metal','Net','TeamColor']:
        m=mats[key]=bpy.data.materials.new(key)
        m.use_nodes=True
        nodes=m.node_tree.nodes
        links=m.node_tree.links
        bs=nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value=.86 if key in ('Metal','Paint') else .98
        tex=nodes.new('ShaderNodeTexImage');tex.image=maps['net' if key=='Net' else 'bake']
        tex.location=(-680,230)
        links.new(tex.outputs['Color'],bs.inputs['Base Color'])
        if key=='Net':
            m.use_transparent_shadow=True
            clip=nodes.new('ShaderNodeMath');clip.operation='GREATER_THAN'
            clip.inputs[1].default_value=.419;clip.location=(-330,-160)
            links.new(tex.outputs['Alpha'],clip.inputs[0]);links.new(clip.outputs[0],bs.inputs['Alpha'])
    return mats

def preview_materials(mats):
    # Blender doesn't implicitly multiply by glTF's COLOR_0.
    for key,m in mats.items():
        nodes=m.node_tree.nodes
        links=m.node_tree.links
        bs=nodes.get('Principled BSDF')
        tex=next(n for n in nodes if n.type=='TEX_IMAGE')
        col=nodes.new('ShaderNodeVertexColor'); col.layer_name='Patina'
        mix=nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1
        links.new(tex.outputs[0],mix.inputs[1]);links.new(col.outputs[0],mix.inputs[2])
        links.new(mix.outputs[0],bs.inputs['Base Color'])
        

def obj(name,dat=None):
    o=bpy.data.objects.new(name,dat)
    bpy.context.collection.objects.link(o)
    return o

def export():
    parts=make_geometry()
    root=obj('IraqReserveDepot');root.empty_display_size=.13
    sock=obj('DropOff');sock.empty_display_size=.066;sock.parent=root;sock.location=drop
    mats=make_materials()
    objects={k:p.build(root,mats) for k,p in parts.items()}
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',export_yup=True,export_apply=True,
        export_keep_originals=False,export_image_format='AUTO',export_jpeg_quality=88,export_materials='EXPORT',
        export_cameras=False,export_lights=False,export_animations=False,export_vertex_color='ACTIVE',
        export_texcoords=True,export_normals=True)
    print('Exported bytes',glb.stat().st_size,flush=True)
    preview_materials(mats)
    return objects

def park_desert():
    # Preview-only desert plane. All model images were baked before this stage.
    bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,-.0015))
    plane=bpy.context.object
    sand=bpy.data.materials.new('Preview desert')
    plane.data.materials.append(sand);sand.use_nodes=True
    nodes=sand.node_tree.nodes; links=sand.node_tree.links
    shader=nodes.get('Principled BSDF');shader.inputs['Roughness'].default_value=1
    pos=nodes.new('ShaderNodeTexCoord')
    def noise(scale,detail,rough):
        n=nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        links.new(pos.outputs['Object'],n.inputs['Vector'])
        return n.outputs[0]
    grit=noise(105,3,.66);dune=noise(1.64,7,.79)
    mix=nodes.new('ShaderNodeMixRGB');mix.inputs[0].default_value=.48
    links.new(grit,mix.inputs[1]);links.new(dune,mix.inputs[2])
    ramp=nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.25;ramp.color_ramp.elements[0].color=(.192,.12,.066,1)
    ramp.color_ramp.elements[1].position=.77;ramp.color_ramp.elements[1].color=(.54,.402,.244,1)
    links.new(mix.outputs[0],ramp.inputs[0]);links.new(ramp.outputs[0],shader.inputs[0])
    bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.49
    bump.inputs['Distance'].default_value=.008
    links.new(grit,bump.inputs['Height']);links.new(bump.outputs[0],shader.inputs['Normal'])

def render(objects):
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=4 if draft else 10
    scene.cycles.max_bounces=4;scene.cycles.diffuse_bounces=2
    scene.cycles.transparent_max_bounces=12
    scene.cycles.use_denoising=True
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=-.24
    world=scene.world=bpy.data.worlds.new('Desert sky');world.use_nodes=True
    sky=world.node_tree.nodes.get('Background')
    sky.inputs[0].default_value=(.73,.817,1.,1);sky.inputs[1].default_value=.754
    sun=obj('Noon sun',bpy.data.lights.new('Noon sun','SUN'))
    sun.data.energy=4.89;sun.data.color=(1.,.93,.83)
    sun.data.angle=.028
    sun.rotation_euler=V((-.995,.316,-1.62)).to_track_quat('-Z','Y').to_euler()
    park_desert()
    cam=scene.camera=obj('View',bpy.data.cameras.new('View'))
    cam.data.type='ORTHO'
    az=math.radians(28);el=math.radians(50)
    direction=V((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    q=(-direction).to_track_quat('-Z','Y')
    cam.rotation_euler=q.to_euler()
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.color_depth='8'
    scene.render.use_file_extension=True
    def view(names,out,w,h,scale,lift):
        for name,o in objects.items():o.hide_render=name not in names
        cam.location=direction*12+q@V((0,lift,0))
        cam.data.ortho_scale=scale
        scene.render.resolution_x=w;scene.render.resolution_y=h
        scene.render.filepath=str(here/out)
        bpy.ops.render.render(write_still=True)
    n=920 if draft else 1680
    view(('Base','Net','Nets'),'preview.png',n,n,5.84,.595)
    w,h=(680,576) if draft else (1320,1122)
    paths=['.stage0.png','.stage1.png']
    for name,path in zip(['Scaffold','Rubble'],paths):
        view([name],path,w,h,5.87,.038)
    # Join the two sRGB views in a single contact sheet.
    imgs=[bpy.data.images.load(str(here/p)) for p in paths]
    canvas=bpy.data.images.new('State comparison',w*2,h,alpha=False,float_buffer=False)
    pixels=array('f',[0])*(8*w*h)
    for j,img in enumerate(imgs):
        data=array('f',[0])*(4*w*h);img.pixels.foreach_get(data)
        for row in range(h):
            i=(row*2+j)*4*w
            pixels[i:i+4*w]=data[row*4*w:(row+1)*4*w]
    canvas.pixels.foreach_set(pixels)
    canvas.file_format='PNG';canvas.filepath_raw=str(here/'preview-states.png');canvas.save()
    for path in paths:(here/path).unlink(missing_ok=True)


# ----------------------- Independent post-export inventory ------------------
def verify():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    binary=glb.read_bytes()
    magic,version,size,chunk,kind=struct.unpack_from('<4sIII4s',binary)
    assert (magic,version,size,kind)==(b'glTF',2,len(binary),b'JSON')
    data=json.loads(binary[20:20+chunk])
    assert size<5000000
    assert not data.get('animations') and not data.get('cameras') and not data.get('lights')
    assert not data.get('extensions',{}).get('KHR_lights_punctual')
    assert len(data['images'])==2
    assert set(i['mimeType'] for i in data['images'])=={'image/jpeg','image/png'}
    print('\nGLB',glb.name,size,'bytes')
    for im in data['images']:
        print('Image',im['name'],im['mimeType'],'bufferView',im.get('bufferView'),'has URI', 'uri' in im)
        assert 'bufferView' in im and 'uri' not in im
        v=data['bufferViews'][im['bufferView']]
        assert v['byteLength']>0 and 'uri' not in data['buffers'][v['buffer']]
    assert next(m for m in data['materials'] if m['name']=='Net')['alphaMode']=='MASK'
    for mesh in data['meshes']:
        for prim in mesh['primitives']:
            assert prim.get('mode',4)==4
            assert {'TEXCOORD_0','COLOR_0','NORMAL','POSITION'}<=prim['attributes'].keys()
            assert 'TEXCOORD_1' not in prim['attributes']
    rootname='IraqReserveDepot'
    names=('Base','Net','Nets','Scaffold','Rubble')
    nodes={n['name']:n for n in data['nodes']}
    assert set(nodes)=={rootname,'DropOff',*names}
    assert (V(nodes['DropOff']['translation'])-V((drop[0],0,-drop[1]))).length<.001
    bpy.ops.import_scene.gltf(filepath=str(glb))
    objects=bpy.data.objects
    assert set(objects.keys())==set(nodes)
    root=objects[rootname]
    assert root.parent is None and root.type=='EMPTY' and root.location.length<.001
    assert objects['DropOff'].type=='EMPTY' and (objects['DropOff'].location-V(drop)).length<.001
    assert (objects['Nets'].location-V((lanes[1],front-.048,top))).length<.001
    counts={};points={};team=0
    for ob in objects:
        print(ob.name,'parent',ob.parent.name if ob.parent else None,'pivot',tuple(round(a,4) for a in ob.location))
        if ob!=root: assert ob.parent==root
        if ob.type!='MESH':continue
        me=ob.data
        me.calc_loop_triangles()
        counts[ob.name]=len(me.loop_triangles)
        print(' ',counts[ob.name],'triangles')
        assert len(me.uv_layers)==1
        count_glb=sum(data['accessors'][p['indices']]['count']//3 for p in data['meshes'][nodes[ob.name]['mesh']]['primitives'])
        assert counts[ob.name]==count_glb
        points[ob.name]=[ob.matrix_world@v.co for v in me.vertices]
        for p in me.polygons:
            if me.materials[p.material_index].name=='TeamColor':
                team+=p.area*abs(p.normal.z)
    total=sum(counts.values())
    print('All triangles',total,'| TeamColor plan area',round(team,3))
    assert 12000<=total<=20000
    assert .08<=team/16<=.12
    def bounds(keys):
        cloud=[p for name in keys for p in points[name]]
        lo=V([min(p[i] for p in cloud) for i in range(3)])
        hi=V([max(p[i] for p in cloud) for i in range(3)])
        print('Bounding box',keys,'in Blender',lo,hi,'dimensions',hi-lo)
        for i in (0,1):assert abs(lo[i]+2)<.001 and abs(hi[i]-2)<.001
        assert -.0001<=lo.z<.001 and hi.z<=2.80001
        return hi.z
    all_z=bounds(names);height=bounds(names[:3])
    scaff_z=bounds(('Scaffold',));ruin_z=bounds(('Rubble',))
    assert ruin_z<.4 and abs(height-all_z)<.001
    mats=sorted(m.name for m in bpy.data.materials)
    print('Materials',mats)
    assert mats==['Canvas','Ground','Metal','Net','Paint','TeamColor']
    print('Texture dimensions',[(im.name,tuple(im.size)) for im in bpy.data.images])
    assert sorted(tuple(im.size) for im in bpy.data.images)==[(512,512),(2048,2048)]
    rows='\n'.join(f'| `{name}` | {counts[name]:,} |' for name in names)
    (here/'NOTES.md').write_text(f"""# Iraq Reserve Depot

`reserve-depot.glb` contains **{total:,} triangles** in **{size:,} bytes** ({size/1000000:.2f} MB). The complete building uses {sum(counts[n] for n in names[:3]):,} triangles.

| Mesh | Triangles |
| --- | ---: |
{rows}

## Placement and visibility

One Blender unit equals one tile. The empty `IraqReserveDepot` is the only root, centred at ground level. All five meshes and the empty `DropOff` are its direct children. The front faces Blender −Y and glTF +Z.

| Visible meshes | Width × depth × height in tiles |
| --- | --- |
| Base, Net and Nets | 4.000 × 4.000 × {height:.3f} |
| Scaffold alone | 4.000 × 4.000 × {scaff_z:.3f} |
| Rubble alone | 4.000 × 4.000 × {ruin_z:.3f} |
| All meshes combined | 4.000 × 4.000 × {all_z:.3f} |

Both the complete and combined Blender bounds run from (−2, −2, 0) to (2, 2, {height:.3f}). The GLB intentionally contains overlapping states. The game should select one state before drawing. The comparison image shows construction on the left and destruction on the right.

`Nets` carries all three hanging curtains with one pivot at glTF (−0.090, 1.148, 1.088), centred across the slightly left-offset shed row. Scale local Y in glTF to raise them. The static `Net` mesh carries the roofs and sides. The unloading socket is at glTF (1.490, 0, 1.510). The last ramp levels off at the rear edge of the pad. Its recessed steel runout crosses the left margin of the pad. The socket remains at ground height under the thin pad surface.

## Surfaces

The six materials are {', '.join('`'+m+'`' for m in mats)}. The grey `TeamColor` cloth occupies {team:.2f} square tiles in plan ({team/16:.1%} of the footprint) across three saddle panels and two small recognition cloths.

A procedural surface bake supplies one 2048 × 2048 sRGB JPEG at quality 88. Repeated parts share UV charts. Vertex colours add contact grime and dust. The 512 × 512 RGBA PNG carries both scrim colour and the cutout mask for the double-sided net. Both images have embedded buffer views and no URI. There is one UV set, with no external files, cameras, lights or animation in the export.

## Reproduction and checks

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_reserve_depot.py` from this directory. Append ` -- --check` for the import audit alone. The normal build also launches this audit in a fresh Blender process.

Checked the GLB structure and re-imported in Blender {bpy.app.version_string}. Mesh counts match the binary index buffers. Bounds, pivots, hierarchy, materials, UVs, image sizes and embedding passed. The bake succeeded. The asset has not been tested in the game engine.
""",encoding='utf-8')
    print('Verified and wrote NOTES.md',flush=True)

# MAIN
if __name__=='__main__':
    if '--check' in sys.argv:
        verify()
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if not (draft and atlas.exists() and lace.exists()):
            bake_atlas()
        objects=export()
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--check'],check=True)
        render(objects)
        if not draft:
            atlas.unlink(missing_ok=True)
            lace.unlink(missing_ok=True)
        print('Finished Reserve Depot.',flush=True)
