"""Build and verify an original deployable field headquarters. Blender 5.3.1."""
import bpy
from mathutils import Vector
from mathutils.noise import noise
import math
from math import sin, cos, pi, exp, sqrt, floor
import os
import sys
import json
import struct
import zlib
import random
import tempfile
import subprocess
from array import array
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
R = random.Random(2041)
TAU = 2*pi
MATERIALS = ['Canvas','Ground','Paint','Net','Metal','Dark','TeamColor']
SLOTS = {'ground': (0,0,1024), 'canvas':(1024,0,512), 'olive':(1536,0,512),
         'team':(1024,512,512), 'bag':(1536,512,512), 'brick':(0,1024,512),
         'paint':(512,1024,512), 'metal':(1024,1024,512), 'dark':(1536,1024,512),
         'wood':(0,1536,256),'glass':(256,1536,256),'rground':(512,1536,512),'char':(1024,1536,512),
         'pale':(1536,1536,512),'ashcloth':(0,1792,256),'asholive':(256,1792,256)}
RGB = {'canvas':(166,147,108),'olive':(107,104,75),'team':(141,140,135),
       'bag':(158,141,107),'brick':(151,124,91),'paint':(185,166,131),
       'metal':(111,105,88),'dark':(65,63,55),'wood':(133,114,83),
       'glass':(69,82,82),'char':(61,54,47),'ashcloth':(145,124,90),'asholive':(101,101,73), 'pale':(188,169,131)}
ASSIGN = {k:'Canvas' for k in ['canvas','olive','pale','bag','ashcloth','asholive']}
ASSIGN.update(rground='Ground',ground='Ground',brick='Ground',paint='Paint',metal='Metal',dark='Dark',
              wood='Canvas',glass='Dark',char='Dark',team='TeamColor',net='Net')
CORNERS = [(0,0),(1,0),(1,1),(0,1)]

def clamp(x,a=0,b=1):
    return max(a,min(b,x))

def chunk(typ,data):
    return struct.pack('>I',len(data))+typ+data+struct.pack('>I',zlib.crc32(typ+data)&0xffffffff)

def write_png(path,w,h,channels,raw):
    # Input rows are in normal image file order.
    span=w*channels
    rows=b''.join(b'\0'+raw[i:i+span] for i in range(0,len(raw),span))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,
                     2 if channels==3 else 6,0,0,0))+chunk(b'IDAT',zlib.compress(rows,6))+chunk(b'IEND',b''))

def atlas_textures(tmp):
    """Bake analytic surface layers into a shared, hand-parameterized UV atlas."""
    rng=random.Random(72)
    size=2048
    buf=bytearray(size*size*3)
    grain=[rng.gauss(0,1) for _ in range(32768)]
    # Coherent noise fields shared by the material layers.
    field=array('f',(noise((x*.028,y*.028,1.7))+.45*noise((x*.109,y*.109,4.1)) for y in range(512) for x in range(512)))
    def n(x,y):
        return field[(int(y)&511)*512+(int(x)&511)]
    def col(v):
        return int(max(0,min(255,v)))
    def put(x,y,c):
        i=((size-1-y)*size+x)*3
        buf[i:i+3]=bytes(c)
    for kind,(ox,oy,w) in SLOTS.items():
        if kind=='ground':
            for j in range(w):
                wy=4*j/(w-1)-2
                for i in range(w):
                    wx=4*i/(w-1)-2
                    cloud=n(i*.31,j*.31)*23+n(i,j)*16+n(i*2.6,j*2.6)*8
                    grit=grain[(i*109+j*373)&32767]*6.2
                    approach=clamp((.1-wy)*3)
                    # Twin sunken tracks curving gently through the entrance.
                    middle=.23+.10*sin(wy*1.7)
                    dist=abs(abs(wx-middle)-.257)
                    rut=clamp(1-dist/.092)*approach
                    tread=clamp(1-abs(((wy*19+abs(wx-middle)*6)%1)-.50)*4.5)
                    stain=clamp(1-(((wx-.95)/.32)**2+((wy+.42)/.18)**2)+n(i*.8,j*.8)*.65)
                    stain+=.66*clamp(1-(((wx+.49)/.20)**2+((wy+.98)/.15)**2)+n(i,j)*.5)
                    boundary=clamp((max(abs(wx),abs(wy))-1.90)*11)
                    v=cloud+grit-rut*(19+28*tread)-stain*48+boundary*3
                    put(i,j,(col(158+v),col(132+v*.94),col(94+v*.81)))
            # Paired light and shadow on small gravel, with occasional clusters.
            for _ in range(26700):
                x=rng.randrange(3,1021); y=rng.randrange(3,1021)
                shade=rng.choice([-34,-21,22,30])
                for dx,dy,d in [(0,0,shade),(1,0,shade*.52),(0,1,-shade*.56),(1,1,shade*.40)]:
                    k=((size-1-y-dy)*size+x+dx)*3
                    for c in range(3):
                        buf[k+c]=col(buf[k+c]+d)
            continue
        if kind=='rground':
            for j in range(w):
                for i in range(w):
                    wx=4*i/(w-1)-2; wy=4*j/(w-1)-2
                    scar=0
                    for cx,cy,sx,sy,strength in [(-.60,1.00,1.24,.72,.89),(1.03,.50,.53,1.01,1.0),
                                                  (-1.09,-.43,.56,.81,.66),(-.13,.07,.92,.54,.63)]:
                        radius=((wx-cx)/sx)**2+((wy-cy)/sy)**2
                        scar=max(scar,clamp(1.30-radius+.26*n(i*.66,j*.66))*strength)
                    k=((size-1-2*j)*size+2*i)*3
                    darken=1-.65*scar
                    put(ox+i,oy+j,[col(buf[k+c]*darken+scar*(4+n(i*2,j*2)*9)) for c in range(3)])
            continue
        base=RGB[kind]
        fabric=kind in ('canvas','olive','team','pale','bag','char','ashcloth','asholive')
        single=kind in ('ashcloth','asholive')
        cell=w if single else w//2
        for j in range(w):
            v=(j%cell)/(cell-1)
            for i in range(w):
                u=(i%cell)/(cell-1)
                variant=i//cell+2*(j//cell)
                edge=min(u,1-u,v,1-v)
                edge_soil=max(0,1-edge/.074)
                g=grain[(i*47+j*373)&32767]
                m=n(i,j); fine=n(i*3,j*3)
                tint=[0,5,-7,2][variant]
                fade=(m*9+fine*3+g*2.1+tint)
                if fabric:
                    # Sunlight fade, warp and weft, runoff, a reinforced double-stitched hem.
                    fade+=2.2*sin(i*pi*.5)+1.4*cos(j*pi*.66)+2.2*sin(u*17+v*4+m)
                    fade+=8*v-15*(1-v)**4-16*edge_soil+n(i*.55,j*.11)*15
                    # Folding and tension leave paired dark/light diagonal creases from the hems.
                    t=min(u,1-u)
                    reach=clamp(1-t/.41)
                    creasephase=v*11.5+1.95*t+4.9*t*t+.37*n(i*.09,j*.13)
                    narrow=cos(creasephase*TAU)
                    fade+=reach*reach*(max(0,narrow)**7*11-max(0,cos(creasephase*TAU-.62))**8*19)
                    fade-=8*clamp((n(i*.81,j*.14)-.19)*2.9)*(1-.45*v)
                    if single:
                        browned=clamp((.19-u)*4.5+.58*m)+clamp((u*.95+v*.60-.93)*2.5+.43*m)
                        fade-=min(1,browned)*62
                        fade-=clamp(1-abs(u-(.46+.032*sin(8*v)))/.075)*clamp(1-abs(v-.44)/.32)*53
                    if min(abs(edge-.019),abs(edge-.036))<.0028:
                        fade-=10 if int((u+v)*180)%5 else 2
                    if kind=='bag':
                        fade+=[-8,-3,13,6][variant]+4*sin(u*pi)-5*abs(u-.5)
                        seam=min(abs(u-.074),abs(u-.926))
                        fade-=max(0,1-seam/.017)*25
                        fade+=5*cos(v*pi*52)*cos(u*pi*77)
                        fade-=11*clamp(1-min(v,1-v)/.17)
                elif kind=='paint':
                    fade+=9*v-24*edge_soil-16*(1-v)**5+13*n(i*.72,j*.11)
                    scratch=abs(v-.11-.055*u-.017*sin(u*6+variant))
                    if scratch<.006 and .17<u<.49 and fine>-.3: fade-=23
                    fade-=clamp((n(i*.49,j*.07)-.20)*5)*10*(1-v)
                    if edge<.038 and fine+.31*g>.40:
                        fade-=34
                    if .043<edge<.048:
                        fade-=10
                elif kind=='metal':
                    fade+=7*n(i*.07,j*1.3)-11*edge_soil+g*1.6
                elif kind=='brick':
                    fade+=m*13+fine*9+g*3.4-29*edge_soil
                elif kind=='wood':
                    fade+=n(i*.19,j*2.7)*15+4*cos(j*.8+m)-10*edge_soil
                elif kind=='glass':
                    fade+=20*v-10-18*edge_soil+3*sin((v+u*.3)*12)
                else:
                    fade+=4*fine+5*(1-v)-6*edge_soil
                    if kind=='dark' and variant==3:
                        chevron=(u*19+abs(v-.5)*1.38)%1
                        fade-=22*clamp((.30-chevron)*12)*clamp(1-abs(v-.5)*2.0)
                dust=(1-v)**4*(6 if kind in ('dark','paint','char') else 1)
                put(ox+i,oy+j,(col(base[0]+fade+dust),col(base[1]+fade*.98+dust*.6),
                               col(base[2]+fade*.88)))
    source=tmp/'surface-source.png'
    write_png(source,size,size,3,buf)
    im=bpy.data.images.load(str(source)); im.file_format='JPEG'
    jpg=tmp/'Field surfaces.jpg'
    im.save(filepath=str(jpg),quality=88)
    bpy.data.images.remove(im)
    atlas=bpy.data.images.load(str(jpg)); atlas.pack()

    # Bake knotted diamond mesh and slit-cut scrim into the net's small RGBA map.
    # Its broad dyed fields and its fine open lattice have independent scales.
    w=512; raw=bytearray(w*w*4)
    dyes=[(72,68,49),(105,92,67),(135,125,88),(166,143,102)]
    for j in range(w):
        for i in range(w):
            x=i/511; y=1-j/511
            broad=noise((x*7.1,y*4.8,.2))+.30*noise((x*17,y*12,1.1))
            dye=dyes[0 if broad<-.34 else 1 if broad<.03 else 2 if broad<.40 else 3]
            warp=noise((x*13,y*10,5))
            a=x*45+1.3*warp+.36*sin(17*y)
            b=y*25+1.05*noise((x*12,y*9,8))
            # Linked, alternating lobes of cloth anchored to an underlying net.
            band=floor(b)
            tooth=(a+.49*(band%2))%1
            ridge=.46+.26*cos(TAU*tooth)
            modulation=noise((x*23,y*15,6))
            leaf=abs((b%1)-ridge)<.218+.115*modulation
            slit=abs(tooth-.51)<.053 and (b%1)>.51
            strand=min(abs(((a+b)%1)-.5),abs(((a-b)%1)-.5))<.047
            alpha=255 if (leaf and not slit) or strand else 0
            delta=n(i,j)*12+grain[(i*7+j*373)&32767]*2
            if not leaf: delta-=22
            k=(j*w+i)*4
            raw[k:k+4]=bytes([col(v+delta) for v in dye]+[alpha])
    netfile=tmp/'Knotted scrim.png'; write_png(netfile,w,w,4,raw)
    netimage=bpy.data.images.load(str(netfile)); netimage.pack()
    return atlas,netimage

def materials(atlas,netimage):
    out=[]
    for name in MATERIALS:
        m=bpy.data.materials.new(name); m.use_nodes=True
        nt=m.node_tree; bs=nt.nodes.get('Principled BSDF')
        tex=nt.nodes.new('ShaderNodeTexImage')
        tex.image=netimage if name=='Net' else atlas
        nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value=.88 if name!='Metal' else .78
        bs.inputs['Specular IOR Level'].default_value=.22
        if name=='Net':
            # The threshold is also recognized by the glTF exporter as alpha MASK.
            cut=nt.nodes.new('ShaderNodeMath'); cut.operation='GREATER_THAN'
            cut.inputs[1].default_value=.45
            nt.links.new(tex.outputs['Alpha'],cut.inputs[0]); nt.links.new(cut.outputs[0],bs.inputs['Alpha'])
            m.surface_render_method='DITHERED'
        m.use_backface_culling=False
        out.append(m)
    return out

# Mesh fragments use world coordinates during composition. Local coordinates are
# restored on commit so the engine can operate each articulated node at its pivot.
class Part:
    def __init__(self,name,origin=(0,0,0)):
        self.name=name; self.origin=Vector(origin); self.v=[]; self.f=[]; self.uv=[]; self.mat=[]; self.smooth=[]
    def verts(self,pts):
        first=len(self.v); self.v.extend(pts)
        return first
    def face(self,idx,kind,uv=None,variant=0,smooth=False):
        idx=tuple(idx); self.f.append(idx); self.mat.append(MATERIALS.index(ASSIGN[kind]))
        self.smooth.append(smooth)
        if uv is None:
            if len(idx)==4: uv=CORNERS
            elif len(idx)==3: uv=((0,0),(1,0),(.5,1))
            else: uv=[(.5+.48*cos(TAU*i/len(idx)),.5+.48*sin(TAU*i/len(idx))) for i in range(len(idx))]
        if kind=='net': self.uv.extend(uv); return
        ox,oy,w=SLOTS[kind]
        if kind not in ('ground','rground','ashcloth','asholive'):
            w//=2; ox+=(variant%2)*w; oy+=((variant//2)%2)*w
        self.uv.extend([((ox+2+u*(w-4))/2048,(oy+2+v*(w-4))/2048) for u,v in uv])
    def panel(self,pts,kind,uv=None,variant=0):
        a=self.verts(pts); self.face(range(a,a+len(pts)),kind,uv,variant)
    def finish(self,mats,parent):
        me=bpy.data.meshes.new(self.name+' geometry')
        me.from_pydata([Vector(p)-self.origin for p in self.v],[],self.f); me.update()
        for mat in mats: me.materials.append(mat)
        me.polygons.foreach_set('material_index',self.mat); me.polygons.foreach_set('use_smooth',self.smooth)
        uv=me.uv_layers.new(name='Field UV'); uv.uv.foreach_set('vector',array('f',(e for pair in self.uv for e in pair)))
        obj=bpy.data.objects.new(self.name,me); bpy.context.collection.objects.link(obj)
        obj.parent=parent
        obj.location=self.origin-parent.matrix_world.translation
        bpy.context.view_layer.update()
        return obj

def rotate2(x,y,a):
    return x*cos(a)-y*sin(a),x*sin(a)+y*cos(a)

def box(p,x,y,z,w,d,h,k,ang=0,var=0,bevel=0):
    # z denotes the bottom. Bevelled pieces have clipped plan corners and a worn upper lip.
    if bevel:
        a=w/2; b=d/2; c=min(bevel,a*.4,b*.4)
        ring=[(-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]
        levels=[(0,1,1),(h-min(c*.55,h*.22),1,1),(h,1-c*.6/a,1-c*.6/b)]
    else:
        ring=[(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]; levels=[(0,1,1),(h,1,1)]
    pts=[]
    for zz,sx,sy in levels:
        for xx,yy in ring:
            rx,ry=rotate2(xx*sx,yy*sy,ang); pts.append((x+rx,y+ry,z+zz))
    a=p.verts(pts); n=len(ring)
    for row in range(len(levels)-1):
        for i in range(n):
            j=(i+1)%n; t=a+row*n
            p.face((t+i,t+j,t+j+n,t+i+n),k,variant=var)
    p.face([a+i for i in reversed(range(n))],k,variant=var)
    t=a+(len(levels)-1)*n
    p.face([t+i for i in range(n)],k,[(.5+xx/w,.5+yy/d) for xx,yy in ring],var)

def tube(p,a,b,r,k='metal',sides=7,r2=None,var=0,smooth=False,caps=True):
    a,b=Vector(a),Vector(b); axis=(b-a).normalized()
    u=axis.cross(Vector((0,0,1)) if abs(axis.z)<.9 else Vector((0,1,0))).normalized()
    v=axis.cross(u); r2=r if r2 is None else r2
    rim=[u*cos(i*TAU/sides)+v*sin(i*TAU/sides) for i in range(sides)]
    s=p.verts([a+r*vec for vec in rim]+[b+r2*vec for vec in rim])
    for i in range(sides):
        j=(i+1)%sides
        p.face((s+i,s+j,s+sides+j,s+sides+i),k,[(i/sides,0),((i+1)/sides,0),((i+1)/sides,1),(i/sides,1)],var,smooth)
    if caps:
        p.face([s+i for i in reversed(range(sides))],k,variant=var)
        p.face([s+sides+i for i in range(sides)],k,variant=var)

def cable(p,pts,r=.009,k='dark',sides=4):
    for a,b in zip(pts,pts[1:]):
        tube(p,a,b,r,k,sides,caps=False)

FLOOR=.035

def pad(p,ruin=False):
    # Bevelled earth shoulders, with exact cardinal extents.
    outline=[(-1.91,-2),(-1.27,-1.99),(-.60,-1.984),(.21,-2),(1.04,-1.991),(1.91,-2),
             (2,-1.91),(1.986,-1.11),(2,-.28),(1.991,.45),(2,1.38),(1.985,1.917),
             (1.90,1.994),(1.03,1.985),(.18,2),(-.71,1.99),(-1.89,2),(-1.992,1.9),
             (-2,.98),(-1.986,.28),(-2,-.64),(-1.993,-1.89)]
    a=p.verts([(x,y,0) for x,y in outline]+[(x*.982,y*.982,FLOOR) for x,y in outline])
    n=len(outline)
    for i in range(n):
        j=(i+1)%n
        x,y=outline[i]; xx,yy=outline[j]
        uv=[(.5+x/4,.5+y/4),(.5+xx/4,.5+yy/4),(.5+xx*.982/4,.5+yy*.982/4),(.5+x*.982/4,.5+y*.982/4)]
        p.face((a+i,a+j,a+n+j,a+n+i),'ground',uv)
    p.face([a+n+i for i in range(n)],'rground' if ruin else 'ground',[(.5+x*.982/4,.5+y*.982/4) for x,y in outline])
    p.face([a+i for i in reversed(range(n))],'ground',[(.5+x/4,.5+y/4) for x,y in reversed(outline)])

def bag(p,x,y,z,length=.31,width=.162,height=.092,ang=0,kind='bag'):
    # Sewn ears, compressed belly, a shallow asymmetric dent in the crown.
    var=R.randrange(4); yaw=ang+R.uniform(-.084,.084); lean=R.uniform(-.018,.018)
    sections=[(-.50,.61,.46),(-.30,1,.99),(.31,.995,.98),(.5,.60,.48)]
    cross=[(-.50,.20),(-.42,-.41),(.42,-.41),(.50,.20),(.25,.47),(-.27,.48)]
    a=p.verts([])
    for t,b,h in sections:
        for yy,zz in cross:
            dx,dy=rotate2(t*length,yy*width*b+lean*sin((t+.5)*pi),yaw)
            p.v.append((x+dx,y+dy,z+height*(.5+zz*h+.044*sin(6*t+yy))))
    n=len(cross)
    for j in range(len(sections)-1):
        for i in range(n):
            ii=(i+1)%n; s=a+j*n
            p.face((s+i,s+ii,s+n+ii,s+n+i),kind,[(j/3,i/n),(j/3,(i+1)/n),((j+1)/3,(i+1)/n),((j+1)/3,i/n)],var,True)
    p.face([a+i for i in reversed(range(n))],kind,variant=var)
    p.face([a+3*n+i for i in range(n)],kind,variant=var)

def bagwall(p,a,b,n,courses=2):
    dx,dy=b[0]-a[0],b[1]-a[1]; dist=math.hypot(dx,dy); ang=math.atan2(dy,dx)
    for row in range(courses):
        count=n if row%2==0 else n-1
        for i in range(count):
            t=(i+.5+(row%2)*.5)/n
            bag(p,a[0]+dx*t+R.uniform(-.009,.009),a[1]+dy*t+R.uniform(-.009,.009),
                FLOOR+row*.085,dist/n*1.015,.187-row*.007,.106,ang)

def bricks(p,a,b,count):
    dx,dy=b[0]-a[0],b[1]-a[1]; angle=math.atan2(dy,dx); length=math.hypot(dx,dy)
    for row in range(3):
        cuts=([0]+[(i+.5)/count for i in range(count)]+[1]) if row%2 else [i/count for i in range(count+1)]
        for f,g in zip(cuts,cuts[1:]):
            t=(f+g)*.5
            box(p,a[0]+dx*t,a[1]+dy*t,FLOOR+row*.089,(g-f)*length-.005,.149+R.uniform(-.012,.012),
                .087+R.uniform(-.004,.004),'brick',angle,R.randrange(4))

def crate(p,x,y,z,w=.26,d=.20,h=.18,ang=0):
    box(p,x,y,z,w,d,h,'wood',ang,R.randrange(4))
    for u in (-w*.34,w*.34):
        dx,dy=rotate2(u,0,ang)
        box(p,x+dx,y+dy,z+.007,.027,d+.008,h+.003,'metal',ang)
    for v in (-.255,.255):
        dx,dy=rotate2(0,v*d,ang)
        box(p,x+dx,y+dy,z+h+.001,w*.94,.004,.003,'dark',ang)

def jerry(p,x,y,z):
    box(p,x,y,z,.085,.052,.122,'olive',bevel=.014)
    for dx in (-.025,.025):
        box(p,x+dx,y,z+.119,.009,.014,.020,'metal')
    box(p,x,y,z+.137,.058,.015,.009,'olive')
    tube(p,(x-.029,y-.012,z+.121),(x-.029,y-.012,z+.13),.011,'dark',7)

def tent(p,cx,cy,width,length,eave,peak,ang,bays,service=False):
    """Tensioned canvas bays, a laced ridge, pinned end flaps and screened side vents."""
    half=width/2; end=length/2
    def P(x,y,z):
        a,b=rotate2(x,y,ang); return (cx+a,cy+b,z)
    def cloth(coords,k,var=0):
        p.panel([P(*v) for v in coords],k,variant=var)
    def rod(a,b,r,k='metal',n=5):
        tube(p,P(*a),P(*b),r,k,n)
    for side in (-1,1):
        for bay in range(bays):
            yf=-end+length*bay/bays; pitch=length/bays
            kind=('pale' if bay%3==0 else 'canvas')
            if (service and bay==1) or (not service and bay==bays-2): kind='team'
            # Strain propagates diagonally from the lacing at each frame.
            def roof(u,v):
                wave=sin(pi*clamp(v))
                return P(side*(.008+(half+.047)*u),yf+pitch*v,
                         peak+(eave-peak)*u-.071*wave*(.19+.81*sin(.78*pi*u))
                         -.034*sin(pi*u)+.014*sin(v*TAU+u*5)*sin(pi*u))
            nr=3; nv=4
            start=p.verts([roof(i/nr,j/nv) for j in range(nv+1) for i in range(nr+1)])
            for j in range(nv):
                for i in range(nr):
                    a=start+j*(nr+1)+i; inds=(a,a+1,a+nr+2,a+nr+1)
                    uv=[(i/nr,j/nv),((i+1)/nr,j/nv),((i+1)/nr,(j+1)/nv),(i/nr,(j+1)/nv)]
                    p.face(inds if side==1 else inds[::-1],kind,uv if side==1 else uv[::-1],bay%4,True)
            for i in range(3):
                tube(p,roof(i/3,0),roof((i+1)/3,0),.008,'olive',4,caps=False)
            # Walls have a dusty hem and a loose rain fly extending below the eave.
            for j in range(3):
                v0=j/3; v1=(j+1)/3
                a=yf+pitch*v0; b=yf+pitch*v1
                bulge=lambda v: half-.023*sin(pi*v)
                cloth([(side*half,a,FLOOR+.016),(side*half,b,FLOOR+.016),
                       (side*bulge(v1),b,eave-.02),(side*bulge(v0),a,eave-.02)],'olive' if service else 'canvas',bay%4)
                lip=[roof(1,v0),roof(1,v1)]
                p.panel([lip[0],lip[1],(lip[1][0],lip[1][1],lip[1][2]-.052),
                         (lip[0][0],lip[0][1],lip[0][2]-.052)],kind,variant=bay%4)
            if bay%2==0 or not service:
                ymid=yf+.5*pitch; zmid=eave*.60; vw=pitch*.59; vh=eave*.24
                for off,mul,k in [(.003,1.16,'olive'),(.006,1,'dark')]:
                    cloth([(side*(half+off),ymid-vw*mul/2,zmid-vh*mul/2),
                           (side*(half+off),ymid+vw*mul/2,zmid-vh*mul/2),
                           (side*(half+off),ymid+vw*mul/2,zmid+vh*mul/2),
                           (side*(half+off),ymid-vw*mul/2,zmid+vh*mul/2)],k)
                rod((side*(half+.012),ymid-vw*.58,zmid+vh*.57),
                    (side*(half+.012),ymid+vw*.58,zmid+vh*.57),.023,'canvas',7)
            # Rectangular recognition cloth is secured at its corners.
            if (service and bay==0) or (not service and side==-1 and bay==1):
                for jj in range(3):
                    uv=[(.20,.13+.74*jj/3),(.83,.13+.74*jj/3),(.83,.13+.74*(jj+1)/3),(.20,.13+.74*(jj+1)/3)]
                    coords=[Vector(roof(u,v))+Vector((0,0,.009)) for u,v in uv]
                    p.panel(coords,'team',[(0,jj/3),(1,jj/3),(1,(jj+1)/3),(0,(jj+1)/3)],1)
            if bay==0 or bay==bays-1:
                ypeg=yf+(.17 if bay==0 else .83)*pitch
                peg=P(side*(half+.19),ypeg+(.04 if bay else -.04),FLOOR+.045)
                cable(p,[P(side*(half+.03),ypeg,eave-.03),P(side*(half+.11),ypeg,eave*.48),peg],.006,'olive',4)
                tube(p,(peg[0]+.009,peg[1],FLOOR),peg,.011,'metal',5)
    rod((0,-end-.028,peak),(0,end+.028,peak),.017,'pale',7)
    for side in (-1,1):
        y=side*end
        cloth([(-half,y,eave),(half,y,eave),(0,y,peak-.009)],'pale')
        opening=width*.23; doorh=eave*.90
        for j in range(4):
            xx=-half+j*width/4; xx2=xx+width/4
            cloth([(xx,y+side*.015,eave-.044),(xx2,y+side*.015,eave-.044),
                   (xx2,y+side*.013,eave+.004),(xx,y+side*.013,eave+.004)],'canvas',2)
        for ss in (-1,1):
            cloth([(ss*(half-.026),y+side*.010,eave-.039),(ss*(half-.148),y+side*.010,eave-.039),
                   (ss*(half-.044),y+side*.010,eave-.142)],'olive',3)
        for s in (-1,1):
            cloth([(s*half,y,FLOOR),(s*opening,y,FLOOR),(s*opening,y,doorh),(s*half,y,eave)],'canvas',1)
            # A tied-back canvas door leaf exposes the shadowed entrance.
            cloth([(s*opening,y+side*.012,FLOOR+.04),(s*(opening-.055),y+side*.030,doorh*.40),
                   (s*.045,y+side*.012,doorh),(s*opening,y+side*.011,doorh)],'pale',2)
            rod((s*opening,y+side*.013,doorh*.4),(s*(opening-.043),y+side*.030,doorh*.39),.009,'olive',5)
        cloth([(-opening,y-side*.065,FLOOR),(opening,y-side*.065,FLOOR),
               (opening,y-side*.065,eave),(-opening,y-side*.065,eave)],'dark')
        rod((-opening-.02,y+side*.015,doorh),(opening+.02,y+side*.015,doorh),.032,'canvas',8)
        rod((0,y,peak-.015),(0,y,eave+.012),.008,'olive')
        for s in (-1,1):
            rod((s*half,y,FLOOR),(s*half,y,eave),.013)
    # Scuff-resistant skirt at the base of each long wall.
    for s in (-1,1):
        cloth([(s*(half+.004),-end,FLOOR),(s*(half+.004),end,FLOOR),
               (s*(half+.004),end,.13),(s*(half+.004),-end,.13)],'olive',2)

def awning(p,x,y,width,depth,height,kind):
    # One side is tied to the shelter, with free-standing front posts.
    for side in (-1,1):
        tube(p,(x+side*width/2,y-depth/2,FLOOR),(x+side*width/2,y-depth/2,height),.013,'metal',6)
    for i in range(6):
        u=i/6; v=(i+1)/6
        def P(t,back):
            return (x+(t-.5)*width,y+(.5 if back else -.5)*depth,height+(.085 if back else 0)-.048*sin(pi*t))
        p.panel([P(u,False),P(v,False),P(v,True),P(u,True)],kind,[(u,0),(v,0),(v,1),(u,1)])
    tube(p,(x-width/2,y-depth/2,height),(x+width/2,y-depth/2,height),.013,'olive',6)

def receiver(p):
    x,y=-.01,-.50; w,d=1.00,.77
    # Shallow sunken throat, four sloped hopper cheeks and replaceable grate sections.
    box(p,x,y,FLOOR,w,d,.028,'dark')
    levels=[(w,d,.066),(.89,.65,.084),(.77,.53,.042)]
    for (a,b,z),(c,e,h) in zip(levels,levels[1:]):
        pts=lambda ww,dd,zz:[(x+u*ww/2,y+v*dd/2,zz) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        t=pts(a,b,z); s=pts(c,e,h)
        for j in range(4):
            k=(j+1)%4;p.panel([t[j],t[k],s[k],s[j]],'metal')
    for i in range(17):
        box(p,x-.415+i*.052,y,.066,.012,.60,.018,'metal',var=i%4)
    for j in (-1,0,1):
        box(p,x,y+j*.228,.058,.873,.017,.015,'metal')
    for s in (-1,1):
        box(p,x+s*.507,y,.038,.031,.78,.065,'paint')
    # Two heavy steel landing mats, with a stamped transverse grip along the sides.
    for i in (-1,1):
        xx=x+i*.245
        box(p,xx,y-.61,FLOOR+.001,.48,.435,.010,'metal',var=2)
        for j in range(6):
            for k in (-1,1):
                box(p,xx+k*.154,y-.79+j*.061,.047,.126,.008,.004,'metal',-.24*k)

def wheel(p,x,y,z,r,thick,outer,rim='paint'):
    # Revolved tyre with broad shoulders and an inset hub, all on one axle.
    prof=[(-.50,.75),(-.49,.88),(-.33,1),(.32,1),(.5,.89),(.5,.67)]
    seg=14; a=p.verts([])
    for xx,rr in prof:
        for i in range(seg):
            t=TAU*i/seg
            p.v.append((x+outer*thick*xx,y+r*rr*cos(t),z+r*rr*sin(t)))
    for j in range(len(prof)-1):
        for i in range(seg):
            ii=(i+1)%seg; k=a+j*seg
            face=(k+i,k+ii,k+seg+ii,k+seg+i)
            p.face(face if outer==1 else face[::-1],'dark',[(i/seg,j/5),((i+1)/seg,j/5),((i+1)/seg,(j+1)/5),(i/seg,(j+1)/5)],3 if j in (1,2,3) else 0,True)
    p.face([a+i for i in range(seg)],'dark')
    tube(p,(x+outer*thick*.40,y,z),(x+outer*thick*.52,y,z),r*.69,rim,12)
    tube(p,(x+outer*thick*.51,y,z),(x+outer*thick*.63,y,z),r*.34,'metal',9)

def truck(p):
    x=1.06; front=-.375
    # Ladder chassis, axles and double-stepped wheel hubs.
    box(p,x,.495,.229,.45,1.70,.135,'dark',bevel=.025)
    for y in (-.055,1.025):
        tube(p,(x-.31,y,.222),(x+.31,y,.222),.042,'dark',8)
        for s in (-1,1):
            wheel(p,x+s*.292,y,.221,.185,.126,s)
    # Box body with deep rub rails, top drip lip, access doors and service lockers.
    box(p,x,.82,.366,.675,1.16,.533,'paint',bevel=.026)
    box(p,x,.82,.889,.711,1.188,.038,'pale',bevel=.014)
    for s in (-1,1):
        xx=x+s*.339
        box(p,xx,.82,.411,.020,1.136,.029,'metal')
        for y in (.43,.79,1.17):
            box(p,xx+s*.003,y,.488,.011,.016,.383,'metal')
        for y in (.605,.964):
            box(p,xx+s*.008,y,.548,.018,.283,.245,'paint')
            box(p,xx+s*.020,y+.083,.637,.012,.041,.013,'dark')
        for y in (1.12,1.22,1.32):
            box(p,xx+s*.009,y,.708,.016,.060,.079,'dark')
            for h in (.723,.749,.775):
                box(p,xx+s*.019,y,h,.015,.061,.007,'metal')
        box(p,x+s*.306,.50,.258,.13,.30,.091,'metal',bevel=.014)
        box(p,x+s*.306,1.025,.394,.159,.485,.031,'paint',bevel=.017)
    # Forward control cab, with an inclined windscreen and divided glazing.
    y0=front; y1=.211
    lower=.363; belt=.546; top=.778
    box(p,x,(y0+y1)/2,lower,.611,y1-y0, .186,'paint',bevel=.023)
    def cabpt(s,y,z,w):
        return (x+s*w/2,y,z)
    ring0=[cabpt(-1,y0,belt,.593),cabpt(1,y0,belt,.593),cabpt(1,y1,belt,.593),cabpt(-1,y1,belt,.593)]
    ring1=[cabpt(-1,y0+.085,top,.569),cabpt(1,y0+.085,top,.569),cabpt(1,y1-.011,top,.569),cabpt(-1,y1-.011,top,.569)]
    for i in range(4):
        j=(i+1)%4;p.panel([ring0[i],ring0[j],ring1[j],ring1[i]],'paint')
    for s in (-1,1):
        p.panel([(x+s*.013,y0+.009,belt+.024),(x+s*.266,y0+.009,belt+.024),
                 (x+s*.258,y0+.077,top-.018),(x+s*.013,y0+.077,top-.018)],'glass',variant=1)
        # Door glass follows the cab taper.
        p.panel([(x+s*.297,y0+.060,belt+.030),(x+s*.297,y1-.050,belt+.030),
                 (x+s*.289,y1-.050,top-.032),(x+s*.289,y0+.123,top-.032)],'glass')
        box(p,x+s*.307,-.078,.398,.012,.406,.132,'paint')
        box(p,x+s*.315,.073,.506,.018,.056,.012,'dark')
        box(p,x+s*.322,.096,.302,.095,.176,.028,'metal')
        cable(p,[(x+s*.287,y0+.140,.595),(x+s*.374,y0+.080,.629),(x+s*.374,y0+.082,.674)],.009,'metal',5)
        box(p,x+s*.373,y0+.080,.65,.035,.027,.078,'metal',bevel=.007)
        tube(p,(x+s*.268,y0+.001,.565),(x+s*.076,y0+.022,.634),.007,'dark',4)
        box(p,x+s*.262,y0-.010,.458,.062,.026,.054,'metal')
        box(p,x+s*.262,y0-.025,.467,.046,.008,.032,'pale')
        box(p,x+s*.294,-.053,.388,.15,.438,.037,'paint',bevel=.014)
    box(p,x,-.046,top-.001,.622,.538,.033,'paint',bevel=.018)
    box(p,x,-.050,.810,.293,.242,.020,'paint',bevel=.018)
    box(p,x,y0-.015,.406,.323,.022,.101,'dark')
    for i in range(4):
        box(p,x,y0-.031,.421+i*.020,.306,.014,.007,'metal')
    box(p,x,y0-.047,.307,.695,.091,.063,'paint',bevel=.014)
    # Black window seals, door hinges, two recovery eyes and hinged roof hatch.
    for side in (-1,1):
        tube(p,(x+side*.267,y0+.004,.564),(x+side*.259,y0+.072,.757),.008,'dark',4)
        tube(p,(x+side*.267,y0+.004,.564),(x+side*.013,y0+.004,.564),.007,'dark',4)
        for zz in (.419,.503):
            box(p,x+side*.318,y0+.101,zz,.016,.039,.011,'metal')
        xx=x+side*.212
        cable(p,[(xx-.025,y0-.074,.319),(xx-.022,y0-.088,.283),
                 (xx+.022,y0-.088,.283),(xx+.025,y0-.074,.319)],.009,'dark',5)
        box(p,x+side*.091,.060,.829,.042,.019,.012,'metal')
    box(p,x-.015,-.136,.83,.085,.015,.014,'dark')
    # Thermal vent, a roof stowage case, cable raceway and short access ladder.
    box(p,x-.135,.859,.927,.250,.40,.040,'metal',bevel=.015)
    for i in range(8):
        box(p,x-.135,.697+.045*i,.966,.221,.015,.010,'dark')
    box(p,x+.13,1.149,.926,.198,.33,.077,'paint',bevel=.015)
    for y in (1.05,1.25):
        box(p,x+.13,y,.999,.199,.018,.009,'olive')
    for xx in (x-.235,x-.079):
        tube(p,(xx,1.433,.355),(xx,1.433,.931),.012,'metal',6)
    for i in range(6):
        tube(p,(x-.235,1.435,.397+i*.097),(x-.079,1.435,.397+i*.097),.009,'metal',5)
    cable(p,[(x+.28,.37,.926),(x+.28,.68,.935),(x+.23,.74,.935),(x+.23,.91,.931)],.010)

def radio_parts(ant,dish):
    x,y,z=ant.origin
    tube(ant,(x,y,z),(x,y,z+.049),.043,'metal',10,r2=.032)
    for j in range(5):
        tube(ant,(x,y,z+.045+j*.015),(x,y,z+.056+j*.015),.022,'dark',8)
    path=[(x,y,z+.102),(x-.008,y+.009,1.51),(x-.035,y+.030,1.96),(x-.083,y+.047,2.30)]
    for j,(a,b) in enumerate(zip(path,path[1:])):
        tube(ant,a,b,.014-j*.0028,'dark',7,r2=.012-j*.0028)
        if j<2:
            end=Vector(b); direction=(end-Vector(a)).normalized()
            tube(ant,end-direction*.022,end,.015-j*.002,'metal',7)
    x,y,z=dish.origin
    tube(dish,(x,y,z),(x,y,z+.041),.069,'metal',12,r2=.053)
    tube(dish,(x,y,z+.04),(x,y,z+.137),.026,'paint',8)
    center=Vector((x,y,z+.142))
    axis=Vector((.25,-.68,.625)).normalized()
    u=axis.cross(Vector((0,0,1))).normalized(); v=axis.cross(u)
    seg=18; a=dish.verts([])
    for rr,advance in [(.0,0),(.51,.013),(.97,.049),(1,.058),(.97,.036),(.49,-.002),(.0,-.011)]:
        for i in range(seg):
            dish.v.append(center+axis*advance+.182*rr*(u*cos(i*TAU/seg)+v*sin(i*TAU/seg)))
    for row in range(6):
        for i in range(seg):
            j=(i+1)%seg; b=a+row*seg
            inds=(b+i,b+seg+i,b+seg+j,b+j)
            if row==0: inds=inds[:3]
            if row==5: inds=(b+i,b+seg+i,b+j)
            dish.face(inds,'pale' if row<3 else 'paint',variant=1,smooth=True)
    focus=center+axis*.147
    for i in range(3):
        t=i*TAU/3
        tube(dish,center+axis*.040+.16*(u*cos(t)+v*sin(t)),focus,.005,'metal',4)
    tube(dish,focus-axis*.017,focus+axis*.019,.018,'dark',8)

def trailer(p):
    x,y=1.54,-.925
    for s in (-1,1): wheel(p,x+s*.176,y+.05,.16,.122,.079,s,'olive')
    box(p,x,y,.206,.398,.635,.063,'metal')
    box(p,x,y,.267,.352,.557,.249,'paint',bevel=.027)
    box(p,x,y-.015,.503,.384,.579,.032,'olive',bevel=.014)
    for s in (-1,1):
        box(p,x+s*.178,y-.064,.307,.018,.30,.151,'dark')
        for j in range(7):
            box(p,x+s*.19,y-.19+j*.044,.315,.014,.014,.133,'metal')
        tube(p,(x+s*.163,y-.29,.24),(x,y-.522,.177),.018,'metal',6)
    tube(p,(x,y-.511,.185),(x,y-.564,.176),.030,'dark',8)
    tube(p,(x+.085,y-.403,FLOOR),(x+.085,y-.403,.206),.014,'metal',6)
    box(p,x+.085,y-.403,FLOOR,.080,.070,.012,'metal')
    box(p,x,y-.282,.306,.279,.016,.157,'olive')
    box(p,x,y-.292,.320,.243,.013,.116,'dark')
    for j in range(5):
        box(p,x,y-.302,.331+j*.023,.245,.015,.009,'metal')
    for side in (-1,1):
        cable(p,[(x+side*.116,y-.121,.531),(x+side*.116,y-.121,.559),
                 (x+side*.116,y+.005,.559),(x+side*.116,y+.005,.531)],.0075,'metal',5)
    tube(p,(x+.105,y+.18,.518),(x+.105,y+.18,.623),.017,'dark',7)
    tube(p,(x+.105,y+.18,.622),(x+.105,y+.22,.641),.020,'metal',7)

def camp_net(p):
    # Eight masts. The scalloped selvage follows a different curve in each bay.
    front=[(-1.73,-.72,1.22),(-.62,-.40,1.43),(.54,-.16,1.37),(1.66,-.30,1.29)]
    back=[(-1.70,1.75,1.39),(-.61,1.84,1.53),(.53,1.79,1.47),(1.66,1.73,1.39)]
    for row,anchors in enumerate((front,back)):
        for i,(x,y,z) in enumerate(anchors):
            tube(p,(x,y,FLOOR),(x,y,z+.034),.020,'paint',7,r2=.015)
            tube(p,(x,y,.65),(x,y,.682),.025,'metal',7)
            tube(p,(x,y,z-.05),(x,y,z+.026),.024,'olive',7)
            # Side stays are well inside the outer wall, with an iron ground stake.
            sign=(1 if row else -1)
            anchor=(x+(-.115 if i<2 else .115),y+sign*(.088 if row else .25),.063)
            mid=((x+anchor[0])/2,(y+anchor[1])/2,(z+.063)*.5-.028)
            cable(p,[(x,y,z-.024),mid,anchor],.0062,'olive')
            tube(p,(anchor[0],anchor[1],FLOOR),(anchor[0]+.014,anchor[1],.098),.010,'metal',5)
    nx,ny=30,11
    def surface(u,v):
        bay=min(2,int(u*3)); t=u*3-bay
        f=Vector(front[bay]).lerp(Vector(front[bay+1]),t)
        b=Vector(back[bay]).lerp(Vector(back[bay+1]),t)
        pos=f.lerp(b,v); arch=sin(pi*t); cross=sin(pi*v)
        # The cut edge draws inward in suspension. Tiny irregularities break its outline.
        pos.y+=arch*((1-v)*(.12+.04*sin(8*t+bay))-v*.065)
        pos.x+=(.085*(1-u)**9-.069*u**9)*cross
        pos.z-=.125*arch+.128*cross-.027*arch*cross
        pos.z+=.020*sin(19*u+7*v)*cross+.012*sin(46*u-4*v)*arch
        if v<.001 or v>.999:
            pos.y+=.022*sin(158*u+3*v)*arch
            pos.z-=.025*(.5+.5*sin(89*u+4*v))*arch
        return pos
    start=p.verts([surface(i/nx,j/ny) for j in range(ny+1) for i in range(nx+1)])
    for j in range(ny):
        for i in range(nx):
            a=start+j*(nx+1)+i
            # The roof whip passes through an opening in the rear starboard bay.
            center=(p.v[a]+p.v[a+nx+2])*.5
            if abs(center.x-1.277)<.072 and abs(center.y-1.308)<.103: continue
            p.face((a,a+1,a+nx+2,a+nx+1),'net',[(i/nx,j/ny),((i+1)/nx,j/ny),((i+1)/nx,(j+1)/ny),(i/nx,(j+1)/ny)],smooth=True)
    for v in (0,1):
        for i in range(18):
            tube(p,surface(i/18,v),surface((i+1)/18,v),.0075,'olive',5,caps=False)
    for u in (0,1):
        for j in range(6):
            tube(p,surface(u,j/6),surface(u,(j+1)/6),.007,'olive',5,caps=False)
    # A handful of tied, loose scrim ends below the stretched perimeter cord.
    for u in (.045,.195,.26,.38,.54,.60,.74,.89,.956):
        a=surface(u,0); b=surface(u+.019,0)
        p.panel([a,b,b+Vector((.012,.005,-.053)),a+Vector((-.008,-.003,-.079))],'olive',variant=2)

def gate_and_lights(p,arm):
    x,y,z=arm.origin
    box(p,x,y,FLOOR,.17,.17,.075,'brick',bevel=.02)
    for s in (-1,1):
        box(p,x,y+s*.048,.09,.076,.028,z-.061,'metal')
    tube(p,(x,y-.074,z),(x,y+.074,z),.043,'dark',10)
    # Plain counterbalanced boom, partially raised above the clear lane.
    direction=Vector((.61,0,.792)).normalized(); origin=Vector((x,y,z))
    tip=origin+direction*1.20
    tube(arm,origin-direction*.161,tip,.026,'paint',8,r2=.018)
    tube(arm,origin-direction*.194,origin-direction*.068,.051,'metal',8)
    tube(arm,origin+direction*.038,origin+direction*.071,.034,'metal',8)
    tube(arm,(x,y-.073,z),(x,y+.073,z),.031,'metal',8)
    box(p,x+1.17,y,FLOOR,.095,.104,.27,'metal',bevel=.009)
    for s in (-1,1):
        box(p,x+1.17,y+s*.038,.30,.087,.018,.095,'paint')
    for xx,yy,h in [(-1.72,-1.40,.73),(1.78,-.23,.79)]:
        tube(p,(xx,yy,FLOOR),(xx,yy,h),.015,'metal',7)
        tube(p,(xx,yy,h),(xx-.087,yy,h+.028),.013,'metal',6)
        box(p,xx-.091,yy,h+.016,.11,.086,.033,'olive',bevel=.01)
        box(p,xx-.091,yy,h+.003,.081,.061,.014,'pale')

def table(p):
    x,y=-.53,.065
    box(p,x,y,.295,.372,.183,.022,'wood')
    for s in (-1,1):
        for t in (-1,1):
            tube(p,(x+s*.151,y+t*.072,FLOOR),(x+s*.135,y+t*.066,.295),.010,'metal',5)
    box(p,x+.086,y,.317,.119,.077,.049,'olive',bevel=.008)
    box(p,x-.079,y-.005,.318,.105,.089,.008,'pale',ang=.12)

def gravel(p):
    # Embedded chips gather against the fencing and beside the tipping lip.
    rng=random.Random(151)
    clusters=[(-.60,-.51,6),(.56,-.66,6),(-1.66,-1.18,5),(.97,-1.65,4),
              (1.69,-.48,5),(-.79,1.70,3),(.41,-.05,4),(-.24,-.53,7)]
    for cx,cy,count in clusters:
        for i in range(count):
            x=cx+rng.uniform(-.053,.069); y=cy+rng.uniform(-.122,.120)
            z=.059 if cx==-.24 else FLOOR+.001
            r=rng.uniform(.012,.028); ang=rng.random()*TAU; n=5
            rim=[(x+cos(ang+j*TAU/n)*r*rng.uniform(.7,1.2),
                  y+sin(ang+j*TAU/n)*r*rng.uniform(.61,1.04),z) for j in range(n)]
            a=p.verts(rim+[(x+r*.15,y+r*.20,z+r*rng.uniform(.37,.80))])
            for j in range(n):
                p.face((a+j,a+(j+1)%n,a+n),'char' if cx==-.24 and i%3!=0 else 'brick',variant=i%4)

def build_base(p,arm):
    pad(p)
    # Broken-up runs of basket-weave sandbags alternate with short earth-brick walls.
    bagwall(p,(-1.82,-1.81),(-.46,-1.81),5,3)
    bagwall(p,(.78,-1.81),(1.83,-1.81),4,3)
    bagwall(p,(-1.85,-1.75),(-1.85,-.75),3)
    bricks(p,(-1.85,-.74),(-1.85,.30),4)
    bagwall(p,(-1.85,.31),(-1.85,1.78),5)
    bricks(p,(-1.83,1.83),(-.49,1.83),5)
    bagwall(p,(-.48,1.86),(.70,1.86),4)
    bricks(p,(.70,1.85),(1.84,1.85),4)
    bagwall(p,(1.85,.44),(1.85,1.80),5)
    bricks(p,(1.85,-.44),(1.85,.42),3)
    bagwall(p,(1.85,-1.75),(1.85,-.47),4)
    tent(p,-.62,1.065,1.03,1.73,.656,1.045,pi/2,4)
    tent(p,-1.10,-.45,.875,1.105,.525,.819,-.028,3,True)
    awning(p,-1.055,.319,.64,.511,.57,'olive')
    awning(p,-.493,.222,.55,.606,.57,'pale')
    table(p); receiver(p); trailer(p); gate_and_lights(p,arm); gravel(p)
    crate(p,-1.48,-1.42,FLOOR,.332,.239,.206,.065)
    crate(p,-1.18,-1.46,FLOOR,.229,.233,.166,-.051)
    crate(p,-1.48,-1.42,.244,.238,.176,.131,.031)
    for i in range(3): jerry(p,-.920+i*.095,-1.49,FLOOR)
    # A squat auxiliary power unit on a skid.
    xx,yy=1.56,.065
    box(p,xx,yy,FLOOR,.266,.349,.034,'metal')
    box(p,xx,yy,.068,.22,.277,.158,'olive',bevel=.021)
    box(p,xx,yy,.226,.24,.302,.019,'metal')
    for i in range(5): box(p,xx+.112,yy-.092+i*.043,.094,.008,.018,.102,'dark')
    cable(p,[(1.57,-.726,.071),(1.69,-.57,.048),(1.70,-.33,.046),(1.61,-.16,.047),(1.57,.01,.070)],.010)
    cable(p,[(1.57,.11,.063),(1.53,.268,.049),(1.45,.344,.046),(1.409,.519,.046),(1.377,.560,.24)],.0085)
    cable(p,[(-.54,.148,.057),(-.65,.226,.045),(-.60,.365,.046),(-.31,.479,.042),(-.28,.60,.06)],.0085)

def bundle(p,x,y,z,w,d,h,angle,k):
    # Bundled tent skin, flattened by three webbing cinches.
    profiles=[(-.50,.74),(-.44,.97),(-.28,.99),(-.25,.84),(-.23,.87),(0,1),(.23,.87),(.25,.84),(.28,.99),(.44,.97),(.5,.74)]
    n=8; a=p.verts([])
    for t,r in profiles:
        for j in range(n):
            phi=j*TAU/n+pi/8
            xx,yy=rotate2(t*w,d*.50*r*cos(phi),angle)
            p.v.append((x+xx,y+yy,z+h*.5*(1+r*sin(phi))))
    for row in range(len(profiles)-1):
        for j in range(n):
            k2=(j+1)%n; q=a+row*n
            p.face((q+j,q+k2,q+n+k2,q+n+j),'dark' if row in (3,6) else k,
                   [(row/10,j/n),(row/10,(j+1)/n),((row+1)/10,(j+1)/n),((row+1)/10,j/n)],row%2,True)
    p.face([a+i for i in reversed(range(n))],k)
    p.face([a+(len(profiles)-1)*n+i for i in range(n)],k)

def scaffold(p):
    pad(p)
    # The main tent frame follows the finished structure's footprint exactly.
    for i in range(4):
        x=-1.48+i*.567
        for s in (-1,1):
            y=1.065+s*.515
            tube(p,(x,y,FLOOR),(x,y,.663),.018,'metal',7)
            tube(p,(x,y,.663),(x,1.065,1.045),.019,'paint',7)
            tube(p,(x,y,.61),(x,y,.677),.024,'paint',7)
    for y,z in [(1.065,1.045),(.55,.663),(1.58,.663)]:
        tube(p,(-1.50,y,z),(.245,y,z),.017,'metal',7)
    # First fly sheet, tied over just the rear bay; one corner is still loose.
    for s in (-1,1):
        for j in range(5):
            t=j/5; v=(j+1)/5
            def fly(u,r):
                return (-1.49+.582*u+.055*r*sin(pi*u),1.065+s*r*.531,
                        1.066-r*.386-.043*sin(pi*u)*(.32+.68*r)-(.17*r*u**3 if s==-1 else 0))
            p.panel([fly(t,0),fly(v,0),fly(v,1),fly(t,1)],'canvas',[(t,0),(v,0),(v,1),(t,1)],0)
    for xx,yy,h in [(-1.73,-.72,1.22),(-1.70,1.75,1.39),(1.66,1.73,1.39)]:
        tube(p,(xx,yy,FLOOR),(xx,yy,h),.021,'paint',7)
        cable(p,[(xx,yy,h-.034),(xx+.135,yy-.24,FLOOR+.015)],.0065,'olive')
    bagwall(p,(-1.82,-1.81),(-.57,-1.81),4,2)
    for i in range(3):
        for j in range(2):
            bag(p,1.14+i*.278,1.16+j*.156,FLOOR,.30,.17,.11)
    for i in range(2): bag(p,1.28+i*.28,1.23,.127,.295,.175,.108)
    for i in range(3):
        bundle(p,-1.09,-.75+i*.255,FLOOR,.81,.229,.196,-.038,'pale' if i==0 else 'canvas')
    bundle(p,-1.07,-.48,.19,.604,.22,.176,.045,'olive')
    for i in range(3):
        crate(p,.859+i*.315,.48,FLOOR,.298,.24,.214,.014*i)
    crate(p,1.136,.480,.25,.263,.216,.178,-.039)
    for j in range(5):
        tube(p,(.66,-.75+j*.050,.058),(1.62,-.62+j*.05,.058),.020,'metal' if j%2 else 'paint',6)
    for j in range(3): jerry(p,.993+j*.108,.079,FLOOR)
    box(p,-.014,-.51,FLOOR,1.00,.76,.032,'metal',bevel=.016)
    for xx in (-.32,0,.32): box(p,xx,-.51,.066,.012,.72,.005,'dark')

def collapsed(p,cx,cy,w,d,h,ang,k,tear):
    nx,ny=8,8; a=p.verts([]); jitter=random.Random(tear)
    for j in range(ny+1):
        for i in range(nx+1):
            u=i/nx; v=j/ny
            contour=.73+.19*sin(pi*v)+.095*cos(v*TAU*2.3+tear*.21)
            xx=(u-.5)*w*contour+.074*sin(v*7.4)+jitter.uniform(-.041,.041)
            yy=(v-.5)*d*(.71+.27*sin(pi*u)+.072*cos(u*TAU*2.7))+.040*cos(9*u)+jitter.uniform(-.032,.032)
            rx,ry=rotate2(xx,yy,ang)
            crest=(.5+.5*cos((u*4.5+v*.8)*pi))**2
            zz=.011+h*(.05+.95*crest)*(.10+.90*sin(v*pi))*(.22+.78*sin(pi*u))
            p.v.append((cx+rx,cy+ry,FLOOR+zz+jitter.uniform(-.006,.009)))
    for j in range(ny):
        for i in range(nx):
            if (i in (0,nx-1) and jitter.random()<.24) or (i==4 and j in (2,3)): continue
            q=a+j*(nx+1)+i
            inds=(q,q+1,q+nx+2,q+nx+1)
            uv=[(i/nx,j/ny),((i+1)/nx,j/ny),((i+1)/nx,(j+1)/ny),(i/nx,(j+1)/ny)]
            shade={'canvas':'ashcloth','olive':'asholive'}.get(k,k)
            if (i+j)%7==1 and i in (1,7): inds=inds[:3]; uv=uv[:3]
            p.face(inds,shade,uv,variant=2,smooth=True)

def ruin(p):
    pad(p,True)
    collapsed(p,-.67,1.02,1.83,1.02,.285,-.13,'canvas',8)
    collapsed(p,-1.10,-.405,1.02,1.34,.19,.12,'olive',162)
    collapsed(p,.02,.46,.99,.735,.245,-.50,'net',132)
    collapsed(p,-.21,.47,.86,.53,.22,-.73,'net',130)
    # The burned-out vehicle retains its ladder chassis and the outline of the box body.
    x,y=1.04,.50
    box(p,x,y,.094,.542,1.54,.096,'char',bevel=.028)
    for xx in (x-.27,x+.27):
        tube(p,(xx,y-.27,.183),(xx+.032,y-.23,.413),.019,'metal',6)
        tube(p,(xx,y+.73,.18),(xx+.083,y+.67,.328),.018,'char',6)
        tube(p,(xx+.032,y-.23,.413),(xx+.083,y+.67,.328),.019,'metal',6)
        for yy in (y-.51,y+.505):
            tube(p,(xx-.053,yy,.131),(xx+.055,yy,.131),.095,'char',10)
    tube(p,(x-.238,y-.23,.413),(x+.302,y-.23,.413),.017,'char',6)
    p.panel([(x-.267,y+.72,.171),(x+.278,y+.72,.167),(x+.353,y+.67,.327),
             (x-.184,y+.67,.326)],'char')
    p.panel([(x-.24,y-.22,.401),(x+.021,y-.16,.288),(x+.342,y+.28,.246),
             (x+.337,y+.65,.324),(x-.18,y+.66,.326)],'char')
    box(p,x,y-.586,.183,.576,.335,.084,'char',ang=.045,bevel=.018)
    for side in (-1,1):
        tube(p,(x+side*.248,y-.724,.236),(x+side*.232,y-.593,.365),.015,'char',5)
        tube(p,(x+side*.232,y-.593,.365),(x+side*.226,y-.344,.316),.015,'char',5)
        tube(p,(x+side*.226,y-.344,.316),(x+side*.25,y-.303,.184),.014,'char',5)
    tube(p,(x-.232,y-.593,.365),(x+.232,y-.593,.365),.014,'char',5)
    for i in range(6):
        xx=R.uniform(-1.63,.33); yy=R.uniform(.10,1.58)
        tube(p,(xx,yy,.055),(xx+R.uniform(.19,.47),yy+R.uniform(-.25,.31),R.uniform(.09,.25)),.012,'metal',5)
    for a,b,n in [((-1.78,-1.78),(-.56,-1.74),4),((.84,-1.78),(1.80,-1.77),3),
                  ((1.81,.72),(1.80,1.73),3)]:
        bagwall(p,a,b,n,1)
    for i in range(9):
        bag(p,R.uniform(-1.69,1.69),R.choice([R.uniform(-1.55,-1.11),R.uniform(1.58,1.75)]),
            FLOOR,.26,.147,.078,R.uniform(-1.2,1.2),'bag' if i%4 else 'char')
    for i in range(15):
        xx=R.uniform(-1.61,1.60)
        box(p,xx,R.choice([-1.02,1.64])+R.uniform(-.1,.1),FLOOR,.12+R.random()*.16,.091,.061,'brick',R.random()*3)
    box(p,-.01,-.50,FLOOR,1,.77,.021,'char')
    for i in range(11):
        box(p,-.43+i*.08,-.50,.061,.015,.60 if i%4 else .38,.011,'metal',ang=.03 if i%3 else -.11)
    box(p,-.005,-1.11,FLOOR,.96,.434,.013,'metal',ang=.028,var=2)

def set_camera(scene):
    data=bpy.data.cameras.new('Preview camera'); cam=bpy.data.objects.new('Preview camera',data)
    scene.collection.objects.link(cam)
    camera_dir=Vector((.55,-.835,0)).normalized()
    focus=Vector((0,0,.48))
    inclination=math.radians(50)
    cam.location=focus+camera_dir*9+Vector((0,0,9*math.tan(inclination)))
    cam.rotation_euler=(focus-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.type='ORTHO'; cam.data.ortho_scale=6.24; scene.camera=cam
    return cam

def preview_ground():
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.004))
    ground=bpy.context.object; ground.name='Preview desert'
    mat=bpy.data.materials.new('Preview earth'); mat.use_nodes=True
    nt=mat.node_tree; bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.99
    coord=nt.nodes.new('ShaderNodeTexCoord')
    def grain(scale,detail):
        node=nt.nodes.new('ShaderNodeTexNoise')
        node.inputs['Scale'].default_value=scale; node.inputs['Detail'].default_value=detail
        nt.links.new(coord.outputs['Object'],node.inputs['Vector']); return node
    macro=grain(3.1,7); fine=grain(162,3)
    mix=nt.nodes.new('ShaderNodeMixRGB'); mix.blend_type='MIX'; mix.inputs[0].default_value=.45
    nt.links.new(macro.outputs['Fac'],mix.inputs[1]); nt.links.new(fine.outputs['Fac'],mix.inputs[2])
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.24; ramp.color_ramp.elements[0].color=(.15,.107,.066,1)
    ramp.color_ramp.elements[1].position=.77; ramp.color_ramp.elements[1].color=(.477,.366,.218,1)
    nt.links.new(mix.outputs['Color'],ramp.inputs[0])
    pebbles=nt.nodes.new('ShaderNodeTexVoronoi'); pebbles.inputs['Scale'].default_value=46
    nt.links.new(coord.outputs['Object'],pebbles.inputs['Vector'])
    grains=nt.nodes.new('ShaderNodeValToRGB')
    grains.color_ramp.elements[0].position=.19; grains.color_ramp.elements[0].color=(.28,.25,.21,1)
    grains.color_ramp.elements[1].position=.39; grains.color_ramp.elements[1].color=(1,1,1,1)
    nt.links.new(pebbles.outputs['Distance'],grains.inputs[0])
    flecks=nt.nodes.new('ShaderNodeMixRGB'); flecks.blend_type='MULTIPLY'; flecks.inputs[0].default_value=.49
    nt.links.new(ramp.outputs[0],flecks.inputs[1]); nt.links.new(grains.outputs[0],flecks.inputs[2])
    nt.links.new(flecks.outputs[0],bs.inputs['Base Color'])
    bump=nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=.175
    bump.inputs['Distance'].default_value=.006
    nt.links.new(fine.outputs['Fac'],bump.inputs['Height']); nt.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
    ground.data.materials.append(mat)

def preview_stones(parent,mats):
    # Gravel outside the asset belongs only to the photographic ground plane.
    p=Part('Preview desert gravel'); rng=random.Random(411)
    for group in range(260):
        cx=rng.uniform(-5,5); cy=rng.uniform(-5,5)
        if abs(cx)<2.025 and abs(cy)<2.025: continue
        for item in range(rng.randrange(2,9)):
            x=cx+rng.gauss(0,.085); y=cy+rng.gauss(0,.085)
            if abs(x)<2.005 and abs(y)<2.005: continue
            r=rng.uniform(.012,.043)*(1.45 if item==0 else .70)
            n=rng.choice([5,6]); heading=rng.random()*TAU
            height=r*rng.uniform(.42,.78); points=[]
            for level in range(2):
                for i in range(n):
                    t=heading+TAU*i/n; rr=r*(1 if level==0 else .62)*rng.uniform(.83,1.09)
                    points.append((x+rr*cos(t),y+.69*rr*sin(t),-.003+height*level*rng.uniform(.58,.98)))
            a=p.verts(points); var=rng.randrange(4)
            for j in range(n):
                k=(j+1)%n
                p.face((a+j,a+k,a+n+k,a+n+j),'brick',variant=var)
            p.face([a+n+j for j in range(n)],'bag' if group%4==0 else 'brick',variant=var)
    return p.finish(mats,parent)

def previews(scene,objs):
    preview_ground()
    scree=preview_stones(objs['Base'].parent,list(objs['Base'].data.materials))
    cam=set_camera(scene)
    scene.render.engine='CYCLES'; scene.cycles.samples=32
    scene.cycles.use_denoising=True; scene.cycles.max_bounces=4; scene.cycles.transparent_max_bounces=6
    scene.world.use_nodes=True
    env=scene.world.node_tree.nodes.get('Background')
    env.inputs[0].default_value=(.80,.855,.93,1); env.inputs[1].default_value=.45
    sun=bpy.data.lights.new('Desert sun','SUN'); sun.energy=3.3; sun.angle=math.radians(2.6)
    lamp=bpy.data.objects.new('Desert sun',sun); scene.collection.objects.link(lamp)
    lamp.rotation_euler=Vector((.41,.48,-.89)).to_track_quat('-Z','Y').to_euler()
    sun.color=(1,.953,.859)
    scene.view_settings.view_transform='AgX'; scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.image_settings.file_format='PNG'; scene.render.image_settings.color_mode='RGB'
    scene.render.resolution_percentage=100
    scene.render.resolution_x=1440; scene.render.resolution_y=1190
    for name in ('Scaffold','Rubble'): objs[name].hide_render=True
    scene.render.filepath=str(HERE/'preview.png'); bpy.ops.render.render(write_still=True)
    scree.hide_render=True
    for name,obj in objs.items(): obj.hide_render=name not in ('Scaffold','Rubble')
    right=cam.rotation_euler.to_quaternion()@Vector((1,0,0))
    objs['Scaffold'].location-=right*2.90; objs['Rubble'].location+=right*2.90
    scene.render.resolution_x=2032; scene.render.resolution_y=880
    cam.data.ortho_scale=11.65
    scene.render.filepath=str(HERE/'preview-states.png'); bpy.ops.render.render(write_still=True)

def glb_json(path):
    data=path.read_bytes()
    assert data[:4]==b'glTF'
    n,typ=struct.unpack_from('<I4s',data,12)
    assert typ==b'JSON'
    return json.loads(data[20:20+n]),data

def vecstr(v):
    return '('+', '.join(f'{n:.4f}' for n in v)+')'

def verify():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=HERE/'hq.glb'; js,data=glb_json(path)
    bpy.ops.import_scene.gltf(filepath=str(path))
    objs={o.name:o for o in bpy.context.scene.objects}
    parents={'IraqHQ':None,'Base':'IraqHQ','Net':'IraqHQ','RadioTruck':'IraqHQ','Antenna':'RadioTruck',
             'Dish':'RadioTruck','Barrier':'IraqHQ','Scaffold':'IraqHQ','Rubble':'IraqHQ'}
    assert set(objs)==set(parents),(list(objs),parents)
    notes=['# Iraq Headquarters','',
           'Original deployable command camp. One Blender unit equals one tile. The front vehicle gate faces Blender −Y, exported as glTF +Z. The root sits at the centre of the pad at ground level.','',
           '## Fresh-import measurements','','| Node | Parent | Triangles |','|---|---|---:|']
    counts={}; points={}
    for name,parent in parents.items():
        obj=objs[name]; assert (obj.parent.name if obj.parent else None)==parent
        counts[name]=0; points[name]=[]
        if obj.type=='MESH':
            obj.data.calc_loop_triangles(); counts[name]=len(obj.data.loop_triangles)
            points[name]=[obj.matrix_world@v.co for v in obj.data.vertices]
        notes.append(f'| {name} | {parent or "—"} | {counts[name]:,} |')
    total=sum(counts.values())
    notes+=['',f'**Total triangles** {total:,} across all three states. The completed camp uses {total-counts["Scaffold"]-counts["Rubble"]:,}.',
            '',f'**GLB size** {len(data):,} bytes ({len(data)/1048576:.2f} MiB).','',
            '| Bounds in Blender coordinates | Minimum (X, Y, Z) | Maximum (X, Y, Z) | Size in tiles |','|---|---|---|---|']
    print('IMPORTED NODES AND PARENTS',[(name,parents[name],counts[name]) for name in parents])
    print('TRIANGLES',total,'FILE SIZE',len(data),flush=True)
    dims={}
    for label,group in [('All nodes',list(parents)),('Completed camp',[n for n in parents if n not in ('Scaffold','Rubble')]),('Scaffold',['Scaffold']),('Rubble',['Rubble'])]:
        pts=[v for name in group for v in points[name]]
        lo=Vector([min(p[i] for p in pts) for i in range(3)]); hi=Vector([max(p[i] for p in pts) for i in range(3)])
        dims[label]=hi-lo
        notes.append(f'| {label} | {vecstr(lo)} | {vecstr(hi)} | {vecstr(hi-lo)} |'); print(label,vecstr(lo),vecstr(hi),vecstr(hi-lo))
        assert lo.z>=-.02001
        assert max(abs(i-4) for i in (hi.x-lo.x,hi.y-lo.y))<=.03
    assert dims['Rubble'].z<.5 and abs(dims['Completed camp'].z-2.30)<.03
    material_names={m['name'] for m in js['materials']}
    netobj=objs['Net']; netobj.data.calc_loop_triangles()
    scrim_plan=0
    for tri in netobj.data.loop_triangles:
        if netobj.data.materials[tri.material_index].name=='Net':
            a,b,c=(netobj.matrix_world@netobj.data.vertices[i].co for i in tri.vertices)
            scrim_plan+=abs((b-a).cross(c-a).z)*.5
    print('NET PLAN FOOTPRINT',scrim_plan,'square tiles')
    print('MATERIALS',sorted(material_names))
    assert material_names==set(MATERIALS)
    assert not any(k in js for k in ('cameras','animations'))
    notes+=['','## Finish and rig','',
            'Materials are '+', '.join('`'+n+'`' for n in MATERIALS)+'. All use one UV layer. The 2048 × 2048 JPEG is procedurally baked by the script. It contains packed soil and tyre impressions, spilled oil, cloth hems and runoff, sun fade, worn paint, brick, dusty rubber and metal. The 512 × 512 RGBA PNG contains the knotted net and its cut scrim. Roughness is constant per material.','',
            f'The eight-mast scrim spans {scrim_plan:.2f} square tiles in plan ({scrim_plan/16:.0%} of the pad), including the openings in its fabric. Mid-grey TeamColor occupies roof bays and three recognition cloths. A top-down sample of the finished asset, accounting for the net mask, put TeamColor at about 10% of visible surfaces above 0.4 tile. The roof-mounted Antenna pivots at its socket, Dish turns about its pedestal and Barrier lifts about its hinge (local glTF Z).','',
            'Show Base, Net, RadioTruck, Antenna, Dish and Barrier for the completed building. Show Scaffold alone for construction or Rubble alone for destruction. All three states share a ground-centred footprint. The preview scene, lights and camera are created after export.','',
            '## Packed images','','| Image | MIME type | Buffer view | URI |','|---|---|---:|---|']
    assert len(js['images'])==2
    for im in js['images']:
        print('IMAGE',im)
        assert 'bufferView' in im and 'uri' not in im
        notes.append(f'| {im["name"]} | {im["mimeType"]} | {im["bufferView"]} | absent |')
    dimensions={tuple(im.size) for im in bpy.data.images if im.type=='IMAGE'}
    print('IMPORTED IMAGE SIZES',dimensions)
    assert (2048,2048) in dimensions and (512,512) in dimensions
    assert {im['mimeType'] for im in js['images']}=={'image/jpeg','image/png'}
    assert 12000<=total<=20000 and len(data)<4000000,(total,len(data))
    assert objs['IraqHQ'].matrix_world.translation.length<.0001
    print('ARTICULATION ORIGINS',[(n,vecstr(objs[n].matrix_world.translation)) for n in ('Antenna','Dish','Barrier')])
    netmat=next(m for m in js['materials'] if m['name']=='Net')
    print('NET ALPHA MODE',netmat.get('alphaMode'))
    assert netmat.get('alphaMode')=='MASK'
    notes+=['','Rebuild with `/opt/homebrew/bin/blender -b --factory-startup --python build_hq.py`. The build verifies the exported GLB in a second factory-startup Blender process. No flat-colour fallback was needed.','']
    (HERE/'NOTES.md').write_text('\n'.join(notes))

def compose():
    parts={n:Part(n) for n in ['Base','Net','RadioTruck','Scaffold','Rubble']}
    parts['Antenna']=Part('Antenna',(1.282,1.316,.927))
    parts['Dish']=Part('Dish',(.922,-.188,.812))
    parts['Barrier']=Part('Barrier',(-.444,-1.807,.366))
    build_base(parts['Base'],parts['Barrier']); camp_net(parts['Net']); truck(parts['RadioTruck'])
    radio_parts(parts['Antenna'],parts['Dish']); scaffold(parts['Scaffold']); ruin(parts['Rubble'])
    return parts

def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.world=bpy.data.worlds.new('Desert skylight')
    parts=compose()
    counts={name:sum(len(face)-2 for face in p.f) for name,p in parts.items()}
    print('DESIGN TRIANGLES',counts,sum(counts.values()),flush=True)
    if '--count' in sys.argv: return
    with tempfile.TemporaryDirectory(prefix='.hq-bake-',dir=HERE) as temp:
        mats=materials(*atlas_textures(Path(temp)))
        root=bpy.data.objects.new('IraqHQ',None); scene.collection.objects.link(root)
        objs={}
        for name,p in parts.items():
            parent=objs['RadioTruck'] if name in ('Antenna','Dish') else root
            objs[name]=p.finish(mats,parent)
        bpy.ops.export_scene.gltf(filepath=str(HERE/'hq.glb'),export_format='GLB',
            export_apply=True,export_yup=True,export_animations=False,export_cameras=False,
            export_lights=False,export_keep_originals=False,export_image_format='AUTO',
            export_image_quality=88,export_jpeg_quality=88)
        # The fresh Blender process checks the binary payload and reimports its meshes.
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--verify'],check=True,cwd=HERE)
        previews(scene,objs)

if __name__=='__main__':
    if '--verify' in sys.argv: verify()
    else: build()
