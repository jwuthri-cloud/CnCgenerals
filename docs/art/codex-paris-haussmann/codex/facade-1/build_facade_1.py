"""One Paris street bay. Run with blender -b --factory-startup --python build_facade_1.py
Append -- --verify for an independent audit of the existing binary.
All drafting uses (east, depth from street, height), including the profile checks.
"""
import bpy
from mathutils import Vector
from math import pi, cos, sin, exp, hypot, floor
from array import array
from pathlib import Path
import struct
import json
import sys
import random
import hashlib

HERE = Path(__file__).resolve().parent
GLB = HERE / 'facade-1.glb'
NOTES = HERE / 'NOTES.md'
PREVIEW = HERE / 'preview.png'
BAYS = (-.25, .25)
LEVELS = ((.08,.38),(.50,.75),(.84,1.07),(1.17,1.38),(1.48,1.66))
N = 1024
rng = random.Random(1875)

# Coordinates on the one RGB sheet, with origin at lower left. Five texels of
# edge dilation protect each chart. Repeated details share their charts.
FRONT = (6,6,368,700)
SLOPES = (386,6,384,896)
PARTY = (782,6,236,289)
PANES = [(782,307,108,140),(902,307,116,140),(782,459,108,140),(902,459,116,140)]
GRILLE = (782,611,116,180)
SHUTTER = (910,611,46,180)
ZINC = (968,611,50,180)
STACK = (782,803,236,130)
CLAY = (782,945,132,73)
IRON = (926,945,92,73)
FRIEZE = (6,718,368,48)
STONE = (6,778,368,68)
REED = (6,858,190,44)
PLANK = (208,858,166,44)
SCROLL = (6,914,764,68)
EDGE = (6,994,764,24)
LOW = hypot(.12,.46)
HIGH = hypot(.18,.14)
LENGTH = LOW+HIGH+1.62

def sat(t):
    return max(0.,min(1.,t))

def tint(rgb, k):
    return (rgb[0]+k, rgb[1]+k, rgb[2]+k)

def blend(a,b,t):
    t=sat(t)
    return tuple(x+(y-x)*t for x,y in zip(a,b))

def bell(t):
    return exp(-t*t) if abs(t)<3.1 else 0.

def dist(t):
    return abs(t-round(t))

def field(w,h,sx,sy=None):
    """Bilinear, anisotropic noise in pixel space."""
    if sy is None: sy=sx
    cols=int(w/sx)+2
    rows=int(h/sy)+2
    data=[[rng.uniform(-1,1) for x in range(cols)] for y in range(rows)]
    u=[(int(i/sx),i/sx-int(i/sx)) for i in range(w)]
    out=[]
    for j in range(h):
        r=int(j/sy)
        f=j/sy-r
        q=[a+(b-a)*f for a,b in zip(data[r],data[r+1])]
        out.extend(q[i]*(1-fx)+q[i+1]*fx for i,fx in u)
    return out

class Paint:
    def __init__(self,tile):
        self.tile=tile
        self.w,self.h=w,h=tile[2:]
        self.data=[(0,0,0)]*(w*h)
        self.cloud=field(w,h,37,45)
        self.smoke=field(w,h,10,16)
        self.grain=field(w,h,3.4,3.4)
        self.streak=field(w,h,2.8,39)
        self.fine=field(w,h,1.15,14)
        self.speck=[rng.random()-.5 for _ in self.data]

    def fill(self,fn):
        w,h=self.w,self.h
        for j in range(h):
            for i in range(w):
                k=j*w+i
                self.data[k]=fn((i+.5)/w,(j+.5)/h,k)

    def stroke(self,x1,y1,x2,y2,width,c,a=1):
        r=width*.5
        dx,dy=x2-x1,y2-y1
        m=max(1e-8,dx*dx+dy*dy)
        for y in range(max(0,int(min(y1,y2)-r-1)),min(self.h,int(max(y1,y2)+r+2))):
            for x in range(max(0,int(min(x1,x2)-r-1)),min(self.w,int(max(x1,x2)+r+2))):
                u=x+.5-x1
                v=y+.5-y1
                f=sat((u*dx+v*dy)/m)
                coverage=r+.5-hypot(u-dx*f,v-dy*f)
                if coverage>0:
                    k=y*self.w+x
                    self.data[k]=blend(self.data[k],c,min(1.,coverage)*a)

    def line(self,points,width,c,a=1):
        for p,q in zip(points,points[1:]):
            self.stroke(*p,*q,width,c,a)

    def oval(self,x,y,rx,ry,width,c,a=1):
        self.line([(x+rx*cos(i*pi/18),y+ry*sin(i*pi/18)) for i in range(37)],width,c,a)

    def polygon(self,points,c,a=1):
        for y in range(self.h):
            hits=[]
            for (x1,y1),(x2,y2) in zip(points,points[1:]+points[:1]):
                if min(y1,y2)<=y+.5<max(y1,y2):
                    hits.append(x1+(x2-x1)*(y+.5-y1)/(y2-y1))
            hits.sort()
            for l,r in zip(hits[::2],hits[1::2]):
                for i in range(max(0,round(l)),min(self.w,round(r))):
                    k=y*self.w+i
                    self.data[k]=blend(self.data[k],c,a)

    def finish(self,dust=3):
        x,y,w,h=self.tile
        for j in range(-5,h+5):
            row=min(h-1,max(0,j))*w
            for i in range(-5,w+5):
                k=row+min(w-1,max(0,i))
                t=4*((y+j)*N+x+i)
                noise=self.speck[k]*dust
                r,g,b=self.data[k]
                pixels[t]=sat((r+noise)/255)
                pixels[t+1]=sat((g+noise)/255)
                pixels[t+2]=sat((b+noise)/255)

def masonry(p,party=False):
    def stone(u,v,k):
        x=u*(2 if party else 1)
        z=v*(2.5 if party else 1.9)
        m=p.cloud[k]
        s=p.smoke[k]
        g=p.grain[k]
        f=p.fine[k]
        t=p.streak[k]
        ground=sat(1-z/.325)
        base=blend((211,200,174),(129,124,112),ground**1.32)
        stain=8*m+6*s+5*g+3*t+2*f-10*max(0,-f-.45)
        stain-=9*bell((z-.042)/.023)
        if z<.04 and not party:
            return tint(base,stain*.7-13*bell(z/.016))
        # Cut stone, coursed more deeply at street level.
        rust=z<.45 and not party
        ht=.066 if rust else (.119 if party else .079)
        length=.25 if rust else (.39 if party else .238)
        course=(z-.044)/ht
        hx=(x+(.50 if floor(course)%2 else 0)*length)/length
        crack=min(dist(course)*ht,dist(hx)*length)
        stain+=(3.8 if party else 4.8)*sin(17*floor(course)+43*floor(hx))
        if party:
            stain-=13*bell(crack/.0052)
            stain-=17*bell(min(x,2-x)/.06)
            stain-=24*exp(-(2.5-z)/.065)*(.9+.35*t)
            stain-=15*ground+7*max(0,-t)*max(0,-s)
            return tint(base,stain-5)
        stain-=(48 if rust else 21)*bell(crack/(.0038 if rust else .0019))
        if rust: stain-=13*bell((course%1-.045)/.04)
        a=abs((u%.5)-.25)
        stain-=25*bell((min(u,1-u)-.04)/.013)
        stain-=11*bell(min(u,1-u)/.014)
        # Rain runs on individual stones beneath mouldings. The darkest trails
        # follow the two corners of each sill, with irregular lengths.
        running=.86+.43*t+.32*f+.21*s
        for h in (.44,.77,1.41,1.72,1.80):
            if 0<h-z<.24:
                stain-=running*(28*exp((z-h)/.044)+15*exp((z-h)/.012))
        for bottom,head in LEVELS:
            if bottom-.20<z<head+.125:
                gap=max(0,a-.125)
                rise=max(0,bottom-.023-z,z-head-.025)
                stain-=19*exp(-hypot(gap,rise)/.016)
                if head<z:
                    stain-=sat((.175-a)/.048)*20*exp((head-z+.016)/.065)*(.96+.26*t)
                drop=bottom-.02-z
                if drop>0:
                    stain-=(22*sat((.16-a)/.026)+35*bell((a-.123)/.012))*exp(-drop/.065)*running
        return tint(base,stain)
    p.fill(stone)
    if not party:
        for b in (.25,.75):
            for i in (-2,-1,0,1,2):
                p.stroke((b+i*.052)*p.w,.38*p.h/1.9,(b+i*.061)*p.w,.44*p.h/1.9,1,(95,87,72),.53)
        for plane in (.44,.77,1.41,1.717,1.8):
            for _ in range(54):
                x=rng.uniform(0,p.w)
                y=p.h*plane/1.9
                p.stroke(x,y,x+rng.uniform(-.8,.8),y-rng.uniform(3,37),rng.uniform(.5,2.5),(80,72,58),rng.uniform(.04,.23))
    p.finish(9)

def roof_paint():
    p=Paint(SLOPES)
    def zinc(u,v,k):
        y=v*LENGTH
        t=p.streak[k]
        f=p.fine[k]
        s=p.smoke[k]
        g=p.grain[k]
        m=p.cloud[k]
        val=8*m+5*s+4*g+3*t+1.6*f
        # The folded edge of each sheet has a tight dark seam, a rolled lip,
        # then a much softer line of rain on its downhill side.
        col=(u-.02)/.08
        dx=(col-round(col))*.08
        val+=5.5*cos(floor(col)*73+1)
        val+=13*bell((dx-.004)/.0022)-54*bell(dx/.00285)-16*bell((dx+.005)/.005)
        val-=12*bell((dx-.009)/.010)*(.75+.48*t+.34*f)
        if y<LOW:
            val-=22*exp(-y/.043)*(1+.4*t)
            val-=16*exp((y-LOW)/.038)
            a=abs(u%.5-.25)
            val-=32*exp(-hypot(max(0,a-.075),max(0,y-.379,.075-y))/.024)
            val-=12*bell((a-.085)/.012)*sat((.36-y)/.13)*(.9+.45*t)
            lap=y-.088
        elif y<LOW+HIGH:
            val-=15*exp((LOW-y)/.041)
            lap=y-LOW-.201
        else:
            d=y-LOW-HIGH+.38
            lap=(d-.38+(.144 if floor(col)%2 else 0))%.384
            lap=min(lap,.384-lap)
            val-=19*exp((d-2)/.03)
            val-=12*exp((.38-d)/.024)
            # Soot halo, softened towards the leeward edge.
            r=hypot(max(0,abs(u-.5)-.082),max(0,abs(d-1.2)-.055))
            val-=41*exp(-r/.065)*(.9+.22*s+.24*g)
            val-=bell((u-.545-.19*(d-1.2))/.128)*bell((d-1.36)/.26)*(27+11*s+12*m+5*t+8*g)
            val-=10*max(0,-s-.08)*(.8+.56*t+.32*g)
        val-=25*bell(lap/.0024)+9*bell(lap/.008)
        val+=6*bell((abs(lap)-.0045)/.0016)
        return tint((124,133,141),val)
    p.fill(zinc)
    for i in range(180):
        x=rng.uniform(0,p.w)
        y=rng.uniform(0,p.h)
        p.stroke(x,y,x+.25,y-rng.uniform(5,49),rng.uniform(.45,2.1),(56,63,66),rng.uniform(.035,.125))
    p.finish(8)

def fenestration(tile,broken=0,grille=False,variant=0):
    p=Paint(tile)
    w,h=p.w,p.h
    def glass(u,v,k):
        f=int(u*2)+int(v*3)*2+variant
        shade=5*p.cloud[k]+3*p.smoke[k]+1.5*p.grain[k]+5*sin(f*8.3)+7*v
        shade-=16*exp(-min(u,1-u,v,1-v)/.07)
        shade+=4*bell((u-.56*v-.11)/.14)
        return tint((42,49,53),shade-(8 if grille else 0))
    p.fill(glass)
    if broken:
        # A single missing light per damaged casement, with a rim of shards.
        x0=w*.5 if broken==1 else 0
        y0=h/3 if broken==1 else h*2/3
        pts=[(x0+w*.5*a,y0+h/3*b) for a,b in
             ((.10,.39),(.18,.45),(.13,.94),(.34,.87),(.46,.59),(.53,.98),(.91,.97),
              (.87,.7),(.74,.54),(.87,.39),(.75,.085),(.21,.09))]
        p.polygon(pts,(10,13,15))
        p.line(pts[2:7],1.5,(104,113,111),.85)
        p.line(pts[8:11],1,(90,102,105),.8)
        p.line([pts[8],(x0+w*.46,y0+h*.14),(x0+w*.5,y0+h*.12)],1,(112,124,126),.75)
    def bar(x1,y1,x2,y2,th):
        color=(70,73,64) if grille else (111,106,88)
        p.stroke(x1+1.6,y1-1.8,x2+1.6,y2-1.8,th+4,(20,24,24),.91)
        p.stroke(x1,y1,x2,y2,th+1.7,(33,36,32))
        p.stroke(x1,y1,x2,y2,th,color)
        p.stroke(x1-th*.3,y1+th*.3,x2-th*.3,y2+th*.3,1.3,(164,155,128),.86)
    for i in (1,2): bar(0,h*i/3,w,h*i/3,3)
    bar(w*.5,0,w*.5,h,6)
    p.stroke(w*.5+.5,0,w*.5+.5,h,1.35,(45,44,36))
    for i in (0.024,.976):
        bar(w*i,0,w*i,h,7)
        bar(0,h*i,w,h*i,8)
    p.stroke(w*.5+1,h*.48,w*.5+1,h*.55,2.8,(69,56,38))
    if grille:
        for i in range(9):
            x=w*(i+.5)/9
            p.stroke(x+2,0,x+2,h,4.5,(14,18,17),.8)
            p.stroke(x,0,x,h,3.5,(38,43,40))
            p.stroke(x-.85,0,x-.85,h,1,(90,96,83))
            for y in (26,h-26):
                p.stroke(x,y,x,y,7,(35,38,34))
                p.stroke(x-.65,y+1,x-.65,y+1,2.2,(115,113,90))
        for y in (22,30,h-22,h-30,h*.5):
            p.stroke(0,y,w,y,4,(28,32,30))
            p.stroke(0,y+1.5,w,y+1.5,1,(86,90,75))
    p.finish(5)

def iron_lace():
    p=Paint(SCROLL)
    w,h=p.w,p.h
    def ground(u,v,k):
        x=min(u%.5,.5-u%.5)
        t=sat((x-.128)/.037)*sat((v-.30)*3.9)
        return tint(blend((149,139,116),(63,67,66),t),
                    7*p.smoke[k]+6*p.grain[k]+6*p.streak[k]-22*bell(v/.12)-17*bell((1-v)/.16))
    p.fill(ground)
    base=(34,40,37)
    def rod(x,y,x2,y2,size):
        p.stroke(x+1,y-1,x2+1,y2-1,size+1,(23,27,24),.38)
        p.stroke(x,y,x2,y2,size,base)
        p.stroke(x-.6,y+.7,x2-.6,y2+.7,.85,(82,88,77),.85)
    for y in (4,12,h-11,h-3): rod(0,y,w,y,4 if y in (4,h-3) else 2.8)
    for i in range(16):
        left=i*w/16
        x=left+w/32
        mid=h*.5
        rod(left,4,left,h-3,5 if i%4==0 else 3)
        for y in (8,h-7):
            p.oval(x,y,4,3,2.6,base)
        p.oval(x,mid,6,7,3,base)
        for dx in (-1,1):
            for dy in (-1,1):
                pts=[]
                for j in range(36):
                    a=j/35*1.73*pi
                    r=11-j/4
                    pts.append((x+dx*(10-r*cos(a)),mid+dy*(11+r*sin(a))))
                p.line(pts,2.95,base)
                p.stroke(*pts[-1],*pts[-1],4.3,base)
                p.stroke(x+dx*22,mid,x+dx*19,mid+dy*5,2.7,base)
        p.stroke(left,mid-3,left,mid+3,6,base)
        if i%4==0:
            rod(left,1,left,h,6)
            for y in (15,h-15): rod(left-4,y,left+4,y,3)
    rod(w-1,0,w-1,h,4)
    p.finish(5)

def finish_charts():
    for tile in (SHUTTER,ZINC,STACK,CLAY,IRON,FRIEZE,STONE,REED,PLANK,EDGE):
        p=Paint(tile)
        def paint(u,v,k):
            tone=7*p.cloud[k]+4*p.smoke[k]+4*p.grain[k]+3*p.streak[k]+2*p.fine[k]
            edge=min(u,v,1-u,1-v)
            if tile==ZINC:
                return tint((116,125,132),tone-28*bell(u/.084)+13*bell((u-.87)/.045)-17*bell((1-u)/.064))
            if tile==IRON:
                return tint((43,48,45),tone*.54+10*v-21*bell(v/.24))
            if tile==SHUTTER:
                a=min(u,1-u)
                if a<.135 or min(v,1-v,abs(v-.48))<.046:
                    return tint((93,105,99),tone-23*bell(edge/.03))
                f=(v*25)%1
                return tint((90,102,96),tone+22*(f-.56)-30*bell(f/.25)-18*bell((a-.135)/.045))
            if tile==PLANK:
                y=floor(v*42+sin(6*u)*1.2+.62*p.grain[k])
                return tint((120,106,86),tone+7*sin(y*24)-20*bell(edge/.045)+8*bell((v-.93)/.028))
            if tile==STACK:
                q=floor(v*10)
                seam=min(.10*dist(v*10),.205*dist(u/.205+.5*(q%2)))
                tone+=6*sin(q*11+floor(u/.205+.5*(q%2))*33)
                return tint((184,164,134),tone-24*bell(seam/.004)-30*bell((v-.92)/.14)-24*bell(v/.125)-15*v)
            if tile==CLAY:
                return tint((107,65,48),tone-34*bell((1-v)/.25)-29*bell(v/.12)-17*bell((v-.735)/.041)+13*bell((v-.89)/.08))
            if tile==FRIEZE:
                a=dist(28*u+.5)
                f=dist(u*6)
                tone-=16*bell(f/.012)+16*bell(v/.055)+22*bell((v-1)/.22)
                tone-=24*bell((v-.54)/.036)+14*bell((v-.115)/.041)
                if v>.56: tone-=43*sat((a-.305)*12)+15*bell((v-.60)/.075)
                else: tone-=11*bell((v-.325)/.095)*sat((f-.09)*14)
                return tint((201,190,164),tone)
            if tile==REED:
                tone-=38*bell((v-.14)/.06)+29*bell((v-.81)/.055)+18*bell(v/.17)
                tone+=6*bell((v-.69)/.11)
                return tint((210,198,171),tone)
            if tile==EDGE:
                tone-=15*bell(dist(u*6)/.011)+28*bell(v/.17)+17*bell((v-.79)/.062)
                tone-=17*max(0,-p.streak[k]-.17)
                if abs(u-.67)<.021 and .48-v>abs(u-.67)*19+.24*p.grain[k]:
                    tone-=39
                return tint((203,191,165),tone)
            return tint((209,197,169),tone-37*bell(v/.18)-20*bell((1-v)/.077)-12*max(0,-p.fine[k]))
        p.fill(paint)
        if tile==PLANK:
            for x in (12,154):
                for y in (10,34):
                    p.stroke(x,y,x,y,4,(65,54,41))
                    p.stroke(x-1,y+1,x-1,y+1,1.75,(156,139,111))
            for j in range(40):
                x=rng.uniform(0,p.w)
                y=rng.uniform(0,p.h)
                p.stroke(x,y,x+rng.uniform(8,43),y+rng.uniform(-1,1),1,(68,59,46),.38)
        if tile==SHUTTER:
            for y in (11,86,169):
                p.stroke(1,y,33,y,3,(46,55,52))
                p.stroke(27,y,27,y,2,(130,127,102))
        p.finish(8)

def paint_atlas():
    global pixels
    pixels=array('f',[.48,.44,.39,1.])*(N*N)
    masonry(Paint(FRONT))
    masonry(Paint(PARTY),True)
    roof_paint()
    for n,t in enumerate(PANES):
        fenestration(t,n if n in (1,2) else 0,variant=n)
    fenestration(GRILLE,grille=True)
    iron_lace()
    finish_charts()
    im=bpy.data.images.new('Lutetia',width=N,height=N,alpha=False,float_buffer=False)
    im.colorspace_settings.name='sRGB'
    im.pixels.foreach_set(pixels)
    im.update()
    del pixels
    # Write an sRGB JPEG once. Loading the encoded bytes also makes the sampler
    # used in Blender identical to the one consumed by the glTF exporter.
    temp=HERE/'_facade_colour.jpg'
    scene=bpy.context.scene
    scene.view_settings.view_transform='Standard'
    scene.render.image_settings.file_format='JPEG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.quality=88
    scene.render.dither_intensity=0.
    im.save_render(str(temp),scene=scene)
    bpy.data.images.remove(im)
    img=bpy.data.images.load(str(temp),check_existing=False)
    img.name='Paris patina'
    img.pack()
    temp.unlink()
    return img

MATS={'Stone':.92,'Zinc':.88,'Iron':.9,'Dark':.86,'Trim':.93}
def materials(img):
    for name,r in MATS.items():
        mat=bpy.data.materials.new(name)
        mat.use_nodes=True
        mat.use_backface_culling=True
        tree=mat.node_tree
        bs=tree.nodes.get('Principled BSDF')
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.image=img
        tex.location=(-420,300)
        tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value=r
        bs.inputs['Metallic'].default_value=0

# Mesh construction. Polygon coordinates remain in street depth until assembly.
def rect(u0=0,v0=0,u1=1,v1=1):
    return [(u0,v0),(u1,v0),(u1,v1),(u0,v1)]

def projected(points,i,j):
    def axis(k):
        a=[p[k] for p in points]
        return [(v-min(a))/max(1e-9,max(a)-min(a)) for v in a]
    return list(zip(axis(i),axis(j)))

class Part:
    def __init__(self,name):
        self.name=name
        self.ids={}
        self.faces=[]
        self.slots=[]
        self.assign=[]
        self.uvs=[]

    def face(self,points,mat='Stone',tile=STONE,uv=None):
        if mat not in self.slots: self.slots.append(mat)
        self.assign.append(self.slots.index(mat))
        if uv is None: uv=rect()
        assert len(points)==len(uv)
        face=[]
        for (x,d,z),(u,v) in zip(points,uv):
            pos=tuple(round(c,8) for c in (x,d-1,z))
            face.append(self.ids.setdefault(pos,len(self.ids)))
            assert -.0001<=u<=1.0001 and -.0001<=v<=1.0001,(tile,u,v)
            self.uvs.append(((tile[0]+.5+u*(tile[2]-1))/N,(tile[1]+.5+v*(tile[3]-1))/N))
        assert len(set(face))==len(face)
        self.faces.append(face)

    def front(self,l,r,d,z,t,mat='Stone',tile=STONE,uv=None):
        self.face([(l,d,z),(r,d,z),(r,d,t),(l,d,t)],mat,tile,uv)

    def count(self):
        return sum(len(q)-2 for q in self.faces)

    def build(self,parent):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(list(self.ids),[],self.faces)
        for s in self.slots: mesh.materials.append(bpy.data.materials[s])
        for p,i in zip(mesh.polygons,self.assign):
            p.material_index=i
            p.use_smooth=False
        layout=mesh.uv_layers.new(name='Patina')
        for loop,uv in zip(layout.data,self.uvs): loop.uv=uv
        assert not mesh.validate(verbose=True),self.name
        mesh.update()
        obj=bpy.data.objects.new(self.name,mesh)
        obj.parent=parent
        bpy.context.collection.objects.link(obj)
        print(self.name,self.count(),'triangles',flush=True)

# A clockwise string of (depth, height), viewed from the right. Only the
# exposed return surfaces are generated on applied masonry, not buried backs.
def run(o,l,r,profile,mat='Stone',tile=STONE,faces=None,back=False,cap=True):
    path=profile+[profile[0]] if back else profile
    for i,(a,b) in enumerate(zip(path,path[1:])):
        chart,uv=(faces or {}).get(i,(tile,None))
        o.face([(l,*a),(r,*a),(r,*b),(l,*b)],mat,chart,uv)
    if cap:
        for x,ps in ((l,profile),(r,profile[::-1])):
            pts=[(x,*p) for p in ps]
            o.face(pts,mat,tile,projected(pts,1,2))

def block(o,l,r,d,e,z,t,mat='Stone',tile=STONE,front=None,back=False):
    run(o,l,r,[(e,z),(d,z),(d,t),(e,t)],mat,tile,{1:front} if front else None,back)

# Profiles used in construction. Coordinates are never inset at a party line.
CROWN=[(.08,1.80),(.059,1.80),(.059,1.809),(.045,1.817),(.045,1.833),
       (.023,1.853),(.012,1.853),(.012,1.869),(0,1.875),(0,1.90),(.08,1.90)]
STRING=[(.08,.44),(.062,.44),(.05,.451),(.05,.47),(.08,.47)]
PLINTH=[(.08,0),(.056,0),(.056,.034),(.065,.04),(.08,.04)]

def wall_field(l,r,z,t):
    walls.front(l,r,.08,z,t,'Stone',FRONT,rect(l+.5,z/1.9,r+.5,t/1.9))

def shell():
    o=walls
    h=0
    for a,b in LEVELS:
        wall_field(-.5,.5,h,a)
        for x,y in [(-.5,-.35),(-.15,.15),(.35,.5)]:
            wall_field(x,y,a,b)
        h=b
    wall_field(-.5,.5,h,1.9)
    o.face([(-.5,.08,0),(-.5,2,0),(.5,2,0),(.5,.08,0)],'Stone',PARTY)
    section=[(.08,0),(2,0),(2,2.5),(.38,2.50),(.20,2.36),(.08,1.9)]
    for x,ps in ((.5,section),(-.5,section[::-1])):
        o.face([(x,d,z) for d,z in ps],'Stone',PARTY,[(d/2,z/2.5) for d,z in ps])
    # Back coping is flush so the flat zinc plane runs to the full depth.
    o.face([(.5,2,0),(-.5,2,0),(-.5,2,2.473),(.5,2,2.473)],'Stone',PARTY,rect(.25,0,.75,.9892))
    o.face([(.5,2,2.473),(-.5,2,2.473),(-.5,2,2.50),(.5,2,2.50)],'Stone',REED)
    for l,r in ((-.5,-.46),(.46,.5)):
        for a,b in ((.04,.44),(.47,.77),(.80,1.41),(1.44,1.72)):
            o.front(l,r,.071,a,b,'Stone',FRONT,rect(l+.5,a/1.9,r+.5,b/1.9))
            for x in (l,r):
                pts=[(x,.071,a),(x,.08,a),(x,.08,b),(x,.071,b)]
                o.face(pts if x==r else pts[::-1])
    run(o,-.5,.5,PLINTH,faces={1:(FRONT,rect(.16,0,.84,.017))})
    run(o,-.5,.5,STRING,faces={2:(REED,None)})
    run(o,-.5,.5,[(.08,1.72),(.059,1.72),(.059,1.73),(.067,1.734),(.067,1.8),(.08,1.8)],
        faces={3:(FRIEZE,None)})
    run(o,-.5,.5,CROWN,faces={3:(REED,None),6:(REED,None),8:(STONE,rect(0,.08,1,.86))})

def frame(c,z,t,chart):
    o=walls
    l,r=c-.10,c+.10
    a,b=l-.025,r+.025
    d=.068
    e=.11
    top=t+.025
    o.front(l,r,e,z,t,'Dark',chart)
    # Deep jambs and head return all the way to the glass. The wall between
    # openings is independent of this U-shaped raised lining.
    o.face([(l,d,z),(l,e,z),(l,e,t),(l,d,t)],'Stone',STONE,rect(.15,.12,.45,.82))
    o.face([(r,e,z),(r,d,z),(r,d,t),(r,e,t)],'Stone',STONE,rect(.45,.12,.15,.82))
    o.face([(l,d,t),(l,e,t),(r,e,t),(r,d,t)])
    o.face([(l,.08,z),(r,.08,z),(r,e,z),(l,e,z)])
    o.front(a,l,d,z,t,'Stone',REED,[(0,1),(0,0),(1,0),(1,1)])
    o.front(r,b,d,z,t,'Stone',REED,[(0,0),(0,1),(1,1),(1,0)])
    o.front(a,b,d,t,top,'Stone',REED)
    o.face([(a,.08,z),(a,d,z),(a,d,top),(a,.08,top)])
    o.face([(b,d,z),(b,.08,z),(b,.08,top),(b,d,top)])
    o.face([(a,d,top),(b,d,top),(b,.08,top),(a,.08,top)])
    run(o,c-.139,c+.139,[(.08,z-.025),(.061,z-.025),(.047,z-.015),(.047,z),(.08,z)],
        faces={2:(STONE,rect(.08,.10,.92,.75))})

def pediment(c):
    # A low triangular cornice over the principal-storey opening.
    z=1.095
    run(walls,c-.15,c+.15,[(.08,z),(.048,z),(.038,z+.009),(.038,z+.014),(.08,z+.014)])
    x=.144
    h=z+.014
    tri=[(c-x,.062,h),(c+x,.062,h),(c,.062,1.134)]
    walls.face(tri,'Stone',STONE,[(0,0),(1,0),(.5,.40)])
    for s in (-1,1):
        a,b=sorted([c,c+s*.148])
        za=1.134 if a==c else h-.001
        zb=1.134 if b==c else h-.001
        # Folded rake, top and soffit. Both slopes share the apex.
        walls.face([(a,.035,za),(b,.035,zb),(b,.035,zb+.009),(a,.035,za+.009)],'Stone',REED)
        walls.face([(a,.035,za+.009),(b,.035,zb+.009),(b,.08,zb+.009),(a,.08,za+.009)])
        walls.face([(a,.08,za),(b,.08,zb),(b,.035,zb),(a,.035,za)])
        x0=c+s*.148
        f=[(x0,.035,h-.001),(x0,.08,h-.001),(x0,.08,h+.008),(x0,.035,h+.008)]
        walls.face(f if s==1 else f[::-1])

def shutter(c,z,t):
    for s in (-1,1):
        l,r=sorted([c+s*.128,c+s*.181])
        block(walls,l,r,.062,.08,z,t,'Trim',SHUTTER,(SHUTTER,rect(0,0,1,1) if s>0 else rect(1,0,0,1)))

def boards(c):
    for i,(z,slope) in enumerate([(.12,.006),(.173,-.005),(.226,-.003),(.277,.004),(.332,-.009)]):
        l,r=c-.098,c+.098
        d=.081 if i!=1 else .079
        # Narrow gaps show the existing iron grille inside.
        def pt(x,y,v): return (x,y,z+v+slope*(x-c)/.098)
        front=[pt(l,d,-.021),pt(r,d,-.021),pt(r,d,.021),pt(l,d,.021)]
        rear=[(x,.103,h) for x,y,h in front]
        walls.face(front,'Trim',PLANK,rect(0,0,1,1) if i%2 else rect(1,0,0,1))
        walls.face(rear[::-1],'Trim',PLANK)
        for j in range(4):
            k=(j+1)%4
            walls.face([front[j],rear[j],rear[k],front[k]],'Trim',PLANK,rect(.04,.07,.95,.22))

def openings():
    for i,(z,t) in enumerate(LEVELS):
        for b,c in enumerate(BAYS):
            tile=GRILLE if not i else PANES[((0,1),(3,0),(2,3),(0,3))[i-1][b]]
            frame(c,z,t,tile)
            if not i:
                key=[(c-.017,.056,t),(c+.017,.056,t),(c+.026,.056,.432),(c-.026,.056,.432)]
                rear=[(x,.08,z0) for x,d,z0 in key]
                walls.face(key,'Stone',STONE)
                for j in range(4):
                    k=(j+1)%4
                    walls.face([key[j],rear[j],rear[k],key[k]])
            if i==2: pediment(c)
            if (i,b) in ((1,0),(3,1),(4,0)): shutter(c,z,t)
    boards(-.25)

def balconies():
    for h in (.80,1.44):
        base=h-.03
        if h==1.44:
            block(walls,-.5,.5,.01,.08,base,h,front=(EDGE,None))
        else:
            # Break out a small piece of the lower outer arris. Rejoin both
            # exposed planes to the angled fracture with no open triangles.
            l,m,r=.145,.169,.189
            p=(l,.01,base)
            q=(m,.01,base+.016)
            s=(r,.01,base)
            t=(m,.029,base)
            walls.face([(-.5,.01,h),(.5,.01,h),(.5,.08,h),(-.5,.08,h)])
            pts=[(-.5,.01,base),p,q,s,(.5,.01,base),(.5,.01,h),(-.5,.01,h)]
            walls.face(pts,'Stone',EDGE,[(x+.5,(z-base)/.03) for x,d,z in pts])
            pts=[(-.5,.08,base),(.5,.08,base),(.5,.01,base),s,t,p,(-.5,.01,base)]
            walls.face(pts,'Stone',STONE,projected(pts,0,1))
            walls.face([p,t,q],'Stone',STONE,[(.1,.01),(.65,.08),(.3,.24)])
            walls.face([q,t,s],'Stone',STONE,[(.3,.24),(.65,.08),(.7,.02)])
            for x in (-.5,.5):
                side=[(x,.01,base),(x,.08,base),(x,.08,h),(x,.01,h)]
                walls.face(side if x>0 else side[::-1])
        for c in (-.445,-.055,.055,.445):
            run(walls,c-.014,c+.014,[(.08,base-.057),(.061,base-.057),(.053,base-.034),
                                      (.025,base-.016),(.025,base),(.08,base)])
        # The opaque 0.006 panel and projecting handrail reach both tile edges.
        run(iron,-.5,.5,[(.016,h),(.010,h),(.010,h+.081),(.016,h+.081)],
            'Iron',IRON,{1:(SCROLL,None),3:(SCROLL,rect(1,1,0,0))},True)
        block(iron,-.5,.5,.007,.019,h+.081,h+.09,'Iron',IRON,back=True)

def depth(z):
    return .08+.12*(z-1.90)/.46

def pitch(l,r,z0,z1):
    slope(l,r,depth(z0),depth(z1),z0,z1,LOW*(z0-1.9)/.46,LOW*(z1-1.9)/.46)

def slope(l,r,d1,d2,z1,z2,s,t):
    roof.face([(l,d1,z1),(r,d1,z1),(r,d2,z2),(l,d2,z2)],'Zinc',SLOPES,rect(l+.5,s/LENGTH,r+.5,t/LENGTH))

def mansard():
    pitch(-.5,.5,1.90,2.)
    for a,b in ((-.5,-.32),(-.18,.18),(.32,.5)):
        pitch(a,b,2.,2.26)
    pitch(-.5,.5,2.26,2.36)
    slope(-.5,.5,.20,.38,2.36,2.5,LOW,LOW+HIGH)
    slope(-.5,.5,.38,2.,2.5,2.5,LOW+HIGH,LENGTH)
    # Folded zinc bead at the change in pitch.
    run(roof,-.5,.5,[(.20+.009*cos(-i*pi/4),2.36+.009*sin(-i*pi/4)) for i in range(8)],
        'Zinc',ZINC,back=True)
    for c in BAYS: dormer(c)

def dormer(c):
    o=roof
    l,r=c-.05,c+.05
    a,b=c-.07,c+.07
    d=.116
    e=.138
    z,t=2.,2.24
    o.front(l,r,e,z,t,'Dark',PANES[3])
    for x,y,side in ((l,a,-1),(r,b,1)):
        o.front(min(x,y),max(x,y),d,z,t,'Stone',REED,[(0,0),(0,1),(1,1),(1,0)])
        pts=[(x,d,z),(x,e,z),(x,e,t),(x,d,t)]
        o.face(pts if side<0 else pts[::-1])
        # At the foot of the dormer the roof is slightly forward of its
        # jambs. Reverse the short return here to close that inside corner.
        meet=(y,d,1.9+(d-.08)*.46/.12)
        cheek=[meet,(y,depth(2.26),2.26),(y,d,2.26)]
        toe=[(y,d,z),(y,depth(z),z),meet]
        for pts in (cheek,toe):
            if side<0: pts=pts[::-1]
            o.face(pts,'Zinc',ZINC,projected(pts,1,2))
    o.front(a,b,d,t,2.26,'Stone',REED)
    o.face([(l,d,t),(l,e,t),(r,e,t),(r,d,t)])
    run(o,c-.081,c+.081,[(.151,1.968),(.101,1.968),(.086,1.982),(.086,2.),(.151,2.)],
        faces={2:(REED,None)})
    # Segmental lucarne with a stone tympanum. The two curved returns extend
    # into the zinc pitch. The slope itself is cut out under the opening.
    n=8
    def arch(d,r,h):
        return [(c-r*cos(pi*i/n),d,2.26+h*sin(pi*i/n)) for i in range(n+1)]
    f=arch(.083,.094,.065)
    rear=arch(.20,.094,.065)
    lip=arch(.083,.084,.049)
    inner=arch(.111,.084,.049)
    o.face(inner[::-1],'Stone',STONE,projected(inner[::-1],0,2))
    for i in range(n):
        j=i+1
        uv=rect(.04,.08,.96,.89)
        o.face([f[i],f[j],rear[j],rear[i]],'Zinc',ZINC,uv)
        o.face([lip[i],lip[j],f[j],f[i]],'Zinc',ZINC,[(0,0),(0,1),(1,1),(1,0)])
        o.face([lip[i],inner[i],inner[j],lip[j]],'Zinc',ZINC)
    o.face([f[0],rear[0],rear[-1],f[-1]],'Zinc',ZINC)
    # Narrow projecting impost, and a central stone key on the curved hood.
    block(o,c-.092,c+.092,.093,.184,2.251,2.261,'Stone',STONE,(REED,None),True)
    block(o,c-.010,c+.010,.099,.13,2.261,2.300,'Stone',STONE,back=True)

def ring(xrad,yrad,z):
    return [(-xrad,1.20-yrad,z),(xrad,1.20-yrad,z),(xrad,1.20+yrad,z),(-xrad,1.20+yrad,z)]

def bridge(a,b,mat,tile,uv=None,continuous=False):
    n=len(a)
    for i in range(n):
        j=(i+1)%n
        coords=uv
        if continuous:
            coords=rect(i/n,uv[0],(i+1)/n,uv[1])
        roof.face([a[i],a[j],b[j],b[i]],mat,tile,coords)

def chimney():
    # Lead flashing, four masonry faces, narrow shadow recess and coping.
    bridge(ring(.098,.068,2.50),ring(.080,.05,2.517),'Zinc',ZINC)
    bridge(ring(.080,.05,2.517),ring(.08,.05,2.677),'Stone',STACK)
    bridge(ring(.08,.05,2.677),ring(.074,.044,2.685),'Stone',STONE,rect(.1,.04,.9,.23))
    bridge(ring(.074,.044,2.685),ring(.074,.044,2.697),'Stone',STACK,rect(0,.9,1,.99))
    bridge(ring(.074,.044,2.697),ring(.08,.05,2.697),'Stone',STONE)
    bridge(ring(.08,.05,2.697),ring(.08,.05,2.72),'Stone',REED)
    roof.face(ring(.08,.05,2.72),'Stone',STONE,rect(0,.025,1,.28))
    for x in (-.051,0,.051):
        def circle(r,h):
            return [(x+r*cos(2*pi*i/8),1.2+r*sin(2*pi*i/8),h) for i in range(8)]
        a=circle(.019,2.72)
        b=circle(.0165,2.781)
        c=circle(.0215,2.784)
        d=circle(.0215,2.80)
        e=circle(.013,2.80)
        f=circle(.013,2.768)
        bridge(a,b,'Stone',CLAY,(.0,.73),True)
        bridge(b,c,'Stone',CLAY,(.73,.80),True)
        bridge(c,d,'Stone',CLAY,(.80,.97),True)
        bridge(d,e,'Stone',CLAY,(.9,1.),True)
        bridge(e,f,'Dark',IRON,(.09,.01),True)
        roof.face(f,'Dark',IRON,[(.2+.1*cos(i*pi/4),.04+.03*sin(i*pi/4)) for i in range(8)])

def geometry():
    global walls,iron,roof
    walls=Part('Walls')
    iron=Part('Ironwork')
    roof=Part('Roof')
    shell()
    openings()
    balconies()
    mansard()
    chimney()
    count=sum(m.count() for m in (walls,iron,roof))
    print('Pre-export triangles',count,flush=True)
    root=bpy.data.objects.new('Paris_Facade1',None)
    bpy.context.collection.objects.link(root)
    for part in (walls,iron,roof): part.build(root)
    bpy.context.view_layer.update()
    assert count<=1600

def export_model():
    bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',export_yup=True,
        export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
        export_keep_originals=False,export_apply=True,export_texcoords=True,export_normals=True,
        export_materials='EXPORT',export_cameras=False,export_lights=False,
        export_animations=False,export_skins=False,export_morph=False,export_extras=False,
        export_unused_images=False,export_unused_textures=False)

def render_preview(test=False):
    # All presentation objects are created after export and round trip.
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.device='CPU'
    sc.cycles.samples=6 if test else 32
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.025
    sc.cycles.max_bounces=4
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=2
    sc.render.resolution_x=1184
    sc.render.resolution_y=2048
    sc.render.resolution_percentage=50 if test else 100
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.view_settings.view_transform='Standard'
    sc.view_settings.exposure=0.
    sc.render.film_transparent=False
    sc.render.filepath=str(PREVIEW)
    sc.world=bpy.data.worlds.new('Cloud cover')
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.77,.86,1,1)
    bg.inputs[1].default_value=.59
    def light(pos,power,size,color):
        data=bpy.data.lights.new('Overcast',type='AREA')
        data.shape='DISK'
        data.size=size
        data.energy=power
        data.color=color
        ob=bpy.data.objects.new(data.name,data)
        sc.collection.objects.link(ob)
        ob.location=pos
        ob.rotation_euler=(Vector((0,0,1.17))-ob.location).to_track_quat('-Z','Y').to_euler()
    light((-3.8,-5.2,6.8),445,5.5,(1.0,.938,.827))
    light((2.8,2.4,6.0),125,4.0,(.79,.86,1.0))
    bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,-.0005))
    ground=bpy.context.object
    asphalt=bpy.data.materials.new('Asphalt • preview only')
    asphalt.use_nodes=True
    ground.data.materials.append(asphalt)
    nt=asphalt.node_tree
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.97
    tc=nt.nodes.new('ShaderNodeTexCoord')
    def noise(scale,detail):
        n=nt.nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        nt.links.new(tc.outputs['Object'],n.inputs['Vector'])
        return n.outputs['Fac']
    grit=noise(174,2.)
    multi=nt.nodes.new('ShaderNodeMixRGB')
    multi.inputs[0].default_value=.58
    nt.links.new(noise(2.7,5.),multi.inputs[1])
    nt.links.new(grit,multi.inputs[2])
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color=(.053,.058,.063,1)
    ramp.color_ramp.elements[1].color=(.158,.166,.172,1)
    nt.links.new(multi.outputs[0],ramp.inputs[0])
    nt.links.new(ramp.outputs[0],bs.inputs['Base Color'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.27
    bump.inputs['Distance'].default_value=.0014
    nt.links.new(grit,bump.inputs['Height'])
    nt.links.new(bump.outputs[0],bs.inputs['Normal'])
    cd=bpy.data.cameras.new('Street study')
    cam=bpy.data.objects.new(cd.name,cd)
    sc.collection.objects.link(cam)
    sc.camera=cam
    cd.type='ORTHO'
    cd.ortho_scale=3.80
    az=21*pi/180
    el=50*pi/180
    direction=Vector((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    cam.location=Vector((0,0,1.25))+direction*9
    cam.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
    bpy.ops.render.render(write_still=True)

# Binary audit and in-engine dimensions
def read_glb():
    b=GLB.read_bytes()
    header=struct.unpack_from('<4sII',b,0)
    assert header==(b'glTF',2,len(b))
    n,tag=struct.unpack_from('<I4s',b,12)
    assert tag==b'JSON'
    doc=json.loads(b[20:20+n])
    size,tag=struct.unpack_from('<I4s',b,20+n)
    assert tag==b'BIN\0' and 28+n+size==len(b)
    return doc,b[28+n:]

def share_sampler():
    # Some Blender versions emit identical texture records per material even
    # when they address the same bytes. Give all five materials a single index.
    doc,blob=read_glb()
    textures=doc['textures']
    assert all(t==textures[0] for t in textures)
    if len(textures)>1:
        doc['textures']=textures[:1]
        for mat in doc['materials']:
            mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
        data=json.dumps(doc,separators=(',',':')).encode('utf8')
        data+=b' '*(-len(data)%4)
        GLB.write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(data)+len(blob),
                                    len(data),b'JSON')+data+struct.pack('<I4s',len(blob),b'BIN\0')+blob)

def check_container(doc,blob):
    assert GLB.stat().st_size<1500000
    assert len(doc['buffers'])==1 and 'uri' not in doc['buffers'][0]
    assert not doc.get('animations') and not doc.get('cameras')
    assert 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    assert len(doc['images'])==len(doc['textures'])==1
    im=doc['images'][0]
    assert 'bufferView' in im and 'uri' not in im and im['mimeType']=='image/jpeg'
    view=doc['bufferViews'][im['bufferView']]
    start=view.get('byteOffset',0)
    jpeg=blob[start:start+view['byteLength']]
    assert jpeg.startswith(b'\xff\xd8') and jpeg.endswith(b'\xff\xd9')
    assert doc['textures'][0]['source']==0
    print('Embedded JPEG, bufferView',im['bufferView'],'no URI,',len(jpeg),'bytes')
    assert {m['name'] for m in doc['materials']}==set(MATS)
    for mat in doc['materials']:
        p=mat['pbrMetallicRoughness']
        assert p['baseColorTexture']['index']==0
        assert abs(p['roughnessFactor']-MATS[mat['name']])<1e-5
        assert p['metallicFactor']==0 and mat.get('alphaMode','OPAQUE')=='OPAQUE'
        assert 'normalTexture' not in mat and 'metallicRoughnessTexture' not in p
    # Independently inspect the actual glTF positions in +Y up space.
    bb=[]
    counts={}
    for mesh in doc['meshes']:
        counts[mesh['name']]=0
        for prim in mesh['primitives']:
            assert prim.get('mode',4)==4 and 'TEXCOORD_0' in prim['attributes']
            counts[mesh['name']]+=doc['accessors'][prim['indices']]['count']//3
            a=doc['accessors'][prim['attributes']['POSITION']]
            bb.extend([a['min'],a['max']])
    assert bounds(bb)==[(-.5,0.,-1.),(.5,2.8,1.)]
    return counts

def bounds(points):
    return [tuple(round(fun(q[i] for q in points),5) for i in range(3)) for fun in (min,max)]

def check_sections(meshes):
    def pt(q):
        return (round(q[0],5),round(q[1]+1,5),round(q[2],5))
    def pair(a,b):
        return tuple(sorted((a,b)))
    edges={}
    for obj in meshes:
        positions=[pt(obj.matrix_world@v.co) for v in obj.data.vertices]
        edges[obj.name]={pair(positions[e.vertices[0]],positions[e.vertices[1]]) for e in obj.data.edges}
    def check(name,a,b):
        assert pair(a,b) in edges[name],(name,a,b)
    def trace(x,name,path):
        for (d1,z1),(d2,z2) in zip(path,path[1:]):
            check(name,(x,round(d1,5),round(z1,5)),(x,round(d2,5),round(z2,5)))
    for x in (-.5,.5):
        trace(x,'Roof',[(.08,1.90),(.106087,2.00),(.173913,2.26),(.20,2.36),(.38,2.50),(2.,2.50)])
        trace(x,'Walls',[(.08,1.90),(.20,2.36),(.38,2.50),(2.,2.50),(2.,0.),(.08,0.)])
        trace(x,'Walls',CROWN)
        trace(x,'Walls',STRING)
        for h in (.80,1.44):
            trace(x,'Walls',[(.08,h-.03),(.01,h-.03),(.01,h),(.08,h)])
            trace(x,'Ironwork',[(.01,h),(.01,h+.081)])
            trace(x,'Ironwork',[(.007,h+.081),(.007,h+.09)])
        print('PASS x =',x,'roof, party wall, cornice, string, slabs and handrails')
    for d,z in [(0,1.90),(.08,1.90),(.01,.80),(.01,1.44),(.05,.47)]:
        check('Walls',(-.5,d,z),(.5,d,z))
    for c in BAYS:
        for part,width,d,levels in [('Walls',.20,.11,LEVELS),('Roof',.10,.138,[(2.,2.24)])]:
            l,r=round(c-width/2,5),round(c+width/2,5)
            for bottom,top in levels:
                for x in (l,r):
                    check(part,(x,d,bottom),(x,d,top))
                for z in (bottom,top):
                    check(part,(l,d,z),(r,d,z))
    print('PASS 10 recessed openings, 2 dormers and full-width eaves')

def audit():
    doc,blob=read_glb()
    expected=check_container(doc,blob)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB),import_pack_images=True)
    bpy.context.view_layer.update()
    scene=bpy.context.scene
    assert {o.name for o in scene.objects}=={'Paris_Facade1','Walls','Ironwork','Roof'}
    root=scene.objects['Paris_Facade1']
    assert root.parent is None and root.type=='EMPTY'
    assert all(abs(root.matrix_world[i][j]-int(i==j))<1e-6 for i in range(4) for j in range(4))
    meshes=sorted([o for o in scene.objects if o.type=='MESH'],key=lambda o:o.name)
    objs=['| Object | Parent | Triangles |','| --- | --- | ---: |','| Paris_Facade1 | None | 0 |']
    total=0
    allverts=[]
    names=set()
    imgs=set()
    print('Paris_Facade1, root empty, identity transform')
    for o in meshes:
        assert o.parent==root
        me=o.data
        me.calc_loop_triangles()
        n=len(me.loop_triangles)
        assert n==expected[o.name]
        assert all(q.area>1e-11 for q in me.polygons)
        total+=n
        allverts.extend([o.matrix_world@v.co for v in me.vertices])
        for m in me.materials:
            names.add(m.name)
            imgs.update(node.image for node in m.node_tree.nodes if node.type=='TEX_IMAGE')
        print(o.name,'parent',o.parent.name,'triangles',n)
        objs.append(f'| {o.name} | {o.parent.name} | {n:,} |')
    assert len(imgs)==1 and tuple(next(iter(imgs)).size)==(N,N)
    assert names==set(MATS)
    assert total<=1600
    box=bounds(allverts)
    assert box==[(-.5,-1.,0.),(.5,1.,2.8)],box
    size=GLB.stat().st_size
    print('Total triangles',total,'Blender bounds',box,'GLB size',size,'bytes')
    print('Materials',sorted(names),'share one 1024 x 1024 JPEG')
    check_sections(meshes)
    objs.append(f'| **Total** | | **{total:,}** |')
    notes=f"""# Paris one-bay facade

This intact 1 × 2 tile filler has two street bays, two full-width balconies, two dormers and one chimney. The left ground opening is boarded. Two upper panes are broken and a small chip is cut into the lower balcony.

## Export audit

Blender {bpy.app.version_string} imported `facade-1.glb` into an empty scene. The triangle counts below come from the imported meshes and agree with the GLB index counts.

{chr(10).join(objs)}

- The binary is **{size:,} bytes**. Its SHA-256 digest is `{hashlib.sha256(GLB.read_bytes()).hexdigest()}`.
- Blender world bounds are `{box[0]}` to `{box[1]}` in tiles. The front faces −Y. The root empty has identity rotation and scale and is at (0, 0, 0).
- The glTF uses +Y up and faces +Z. Bounds are (−0.5, 0, −1) to (0.5, 2.8, 1).
- {', '.join(sorted(names))} are opaque and nonmetallic. All use the same UV set and one 1024 × 1024 base-colour JPEG at quality 88. The image uses bufferView {doc['images'][0]['bufferView']} with no URI. There are no other maps, cameras, lights or animations.
- Both x = ±0.5 edges passed profile checks. In (depth, height) the roof runs through (0.08, 1.90), (0.20, 2.36), (0.38, 2.50) and (2.00, 2.50). The eaves reach depth 0 at height 1.90. The string course, slabs at 0.80 and 1.44, and both railings run to the party lines.
- The ten 0.20-wide recessed window planes and two 0.10-wide dormer windows passed the bay and elevation checks.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_facade_1.py` from this folder. Append ` -- --verify` to audit the existing GLB independently. The 50° orthographic preview uses the re-imported asset on a temporary asphalt plane.

## Limitations

No known omissions. The iron scrolls, glazing bars, broken glass, rear coping and standing seams use painted detail. The balcony panel is solid and the window recesses are closed behind the glass. The model has no furnished interior.
"""
    NOTES.write_text(notes,encoding='utf8')
    print('Audit complete',flush=True)

def main():
    if '--verify' in sys.argv:
        audit()
        return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not NOTES.exists():
        NOTES.write_text('# Paris one-bay facade\n\nBuild started. GLB measurements pending.\n')
    materials(paint_atlas())
    geometry()
    export_model()
    share_sampler()
    audit()
    render_preview()

if __name__=='__main__':
    main()
