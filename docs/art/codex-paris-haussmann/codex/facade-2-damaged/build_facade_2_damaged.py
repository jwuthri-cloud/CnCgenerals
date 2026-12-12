"""Original Paris street kit, damaged four-bay module. Run in Blender 5.3.1.
Geometry is authored as (x, depth from the street boundary, height).
The second, factory-clean process measures and renders the actual delivery file.
"""
import bpy
import mathutils
from mathutils import Vector, Matrix
from math import sin, cos, pi, exp, floor, sqrt, hypot, atan2, radians
from array import array
from pathlib import Path
import json
import random
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
GLB = HERE / 'facade-2-damaged.glb'
ROOT = 'Paris_Facade2Damaged'
MATS = ['Stone', 'Zinc', 'Iron', 'Dark', 'Trim']
BAYS = [-.75, -.25, .25, .75]
WIN = [(.50, .75), (.84, 1.07), (1.17, 1.38), (1.48, 1.66)]
GROUND = [(-.625, .40, .082, .374), (0, .236, .04, .398), (.625, .40, .082, .374)]
BURNT = {(2,0), (2,2), (2,3), (3,0), (3,1), (3,2)}
# The old left jamb still defines one edge of the breach.
BIG = [(.15,.84),(.207,.84),(.24,.814),(.263,.823),(.286,.787),
       (.325,.797),(.356,.752),(.384,.763),(.402,.724),(.435,.766),
       (.491,.749),(.484,.78),(.54,.783),(.547,.823),(.6,.827),
       (.581,.871),(.624,.901),(.612,.926),(.653,.948),(.624,.987),
       (.641,1.022),(.597,1.038),(.611,1.083),(.558,1.084),(.568,1.14),
       (.519,1.131),(.49,1.19),(.466,1.163),(.412,1.181),(.397,1.138),
       (.356,1.15),(.358,1.12),(.303,1.109),(.281,1.07),(.15,1.07)]
SMALL = [(-.559 + cos(i*pi/11)*r, .638 + sin(i*pi/11)*r*1.05)
         for i,r in enumerate([.092,.072,.098,.075,.091,.079,.1,.074,.09,.065,.088,
                                .081,.068,.093,.07,.097,.084,.072,.095,.065,.08,.072])]
# Independent tear lines on the left and right edges of the opening.
LEFT = [-.32,-.385,-.33,-.416,-.36,-.39,-.302,-.382,-.345,-.394,-.308,-.222,-.30,-.157]
RIGHT = [.535,.618,.485,.56,.483,.588,.532,.618,.466,.39,.406,.515,.453,.362]
DS = [.08,.132,.2,.27,.38,.55,.67,.85,1.01,1.115,1.31,1.46,1.585,1.71]
END = [(-.157,1.71),(-.07,1.64),(.003,1.74),(.115,1.63),(.213,1.69),(.28,1.60),(.362,1.71)]

def sat(v):
    return min(1.0, max(0.0, v))

def mix(c, other, t):
    t = sat(t)
    return (c[0]+(other[0]-c[0])*t, c[1]+(other[1]-c[1])*t, c[2]+(other[2]-c[2])*t)

def plus(c, a):
    return (c[0]+a, c[1]+a, c[2]+a)

def smooth(a, b, t):
    t = sat((t-a)/(b-a))
    return t*t*(3-2*t)

def fold(x):
    return abs(x-round(x))

def ramp(x, xs, ys):
    for j in range(1,len(xs)):
        if x < xs[j]:
            return ys[j-1]+(ys[j]-ys[j-1])*sat((x-xs[j-1])/(xs[j]-xs[j-1]))
    return ys[-1]

# All coordinates in the atlas below are in texels, starting at the lower left.
FAC = (4,4,604,574)
PITCH = (4,584,604,795)
CROWN = (4,804,604,834)
FENCE = (4,842,604,899)
DECK = (614,4,1018,328)
GABLE = (614,338,902,698)
LOFT = (912,338,1018,698)
PANES = [(615+81*i,708,687+81*i,798) for i in range(5)]
SHOP = [(614,808,731,910),(741,808,858,910),(868,808,944,910)]
SHUTTER = (954,808,1018,910)
BANDS = [(4,908+23*i,604,924+23*i) for i in range(5)]
SWATCH = {s:(614+51*(i%8),920+52*(i//8),657+51*(i%8),963+52*(i//8))
          for i,s in enumerate(['pale','warm','grey','cut','slate','lead','wood','oak',
                                'coal','black','iron','cap','rust','brick','shade','dust'])}
def uv(box,u,v):
    a,b,c,d = box
    return (a+(c-a)*u, b+(d-b)*v)

def fac(x,z):
    return (304+300*x,4+300*z)

def party(d,z):
    return uv(GABLE, d*.5, z/2.5)

# A small periodic noise table for stains at multiple scales. No external images.
S = 1024
pixels = []
rng = random.Random(1873)
field = [rng.uniform(-1,1) for _ in range(65536)]
def n(x,y):
    a,b = floor(x),floor(y)
    u,v = x-a,y-b
    u,v = u*u*(3-2*u), v*v*(3-2*v)
    k,l = (a&255), ((a+1)&255)
    i,j = (b&255)*256, ((b+1)&255)*256
    return ((1-u)*field[k+i]+u*field[l+i])*(1-v)+((1-u)*field[k+j]+u*field[l+j])*v

def patina(x,y):
    return n(x*.027,y*.027)*7+n(x*.115,y*.115)*5+n(x*.39,y*.39)*3+rng.uniform(-3,2)

def dot(x,y,r,c,opacity=1):
    for k in range(max(0,int(y-r-1)), min(S,int(y+r+2))):
        for j in range(max(0,int(x-r-1)),min(S,int(x+r+2))):
            w = sat(r+.5-hypot(x-j-.5,y-k-.5))*opacity
            if w:
                pixels[k*S+j] = mix(pixels[k*S+j],c,w)

def line(a,b,r,c,opacity=1):
    count=max(1,int(hypot(b[0]-a[0],b[1]-a[1])*1.3))
    for k in range(count+1):
        t=k/count
        dot(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,r,c,opacity)

def fill(box, func):
    a,b,c,d = box
    for y in range(b,d):
        for x in range(a,c):
            pixels[y*S+x] = func((x+.5-a)/(c-a),(y+.5-b)/(d-b),x,y)

def bleed(box, margin=3):
    a,b,c,d=box
    for y in range(b-margin,d+margin):
        for x in range(a-margin,c+margin):
            if a<=x<c and b<=y<d:
                continue
            pixels[y*S+x] = pixels[min(d-1,max(b,y))*S+min(c-1,max(a,x))]

def courses(x,z,h,w,depth):
    row = floor(z/h)
    off = x/w+row*.5
    dist = min(fold(off)*w,fold(z/h)*h)
    return (field[(int(off+500)*51+row*241)&65535]*4 -
            depth*(1-smooth(.0005,.0038,dist)) + 4*(1-smooth(.0038,.006,dist)))

def wall(u,v,i,j):
    x,z = u*2-1,v*1.9
    b = min(3,int(u*4))
    dx = abs(x-BAYS[b])
    dirt = patina(i,j)
    drip = n(i*.30,j*.013)*.44+n(i*.09,j*.009)*.56
    drip2 = n(i*.65,j*.021)
    # Vertical washes of rainwater and a tide line at street level.
    q = 8*drip + 4*drip2 + dirt - 12*(1-smooth(0,.047,1-abs(x)))
    q -= (1-smooth(0,.37+.10*drip,z))*(68-19*drip+7*drip2)
    if z<.45:
        row = (z-.04)/.065
        t = row%1
        q += courses(x,z-.04,.065,.27,18)
        if z>=.04:
            q += -35*(1-smooth(.02,.105,fold(row)))+7*(.08<t<.18)-10*(t>.91)
        for mid,w,lo,hi in GROUND:
            a = abs(x-mid)
            if a < w*.5+.055 and z<hi+.048:
                edge = max(a-w*.5,z-hi,lo-z)
                q += -23*exp(-max(0,edge)*85)+8*(.008<edge<.031)-17*(.029<edge<.034)
                if z>hi:
                    q -= 28*(1-smooth(hi,hi+.065,z))*(1+drip*.45)
                q -= 30*(1-smooth(0,.055,max(0,edge)))
    else:
        q += courses(x,z-.47,.084,.252,19)
    for level,strength in ((.439,27),(.77,38),(1.41,37),(1.719,23),(1.80,34)):
        delta=level-z
        if 0<=delta<.24:
            q -= strength*(exp(-delta*43)+.44*exp(-delta*12)*(1+drip*1.7+drip2*.44))
    smoke=0
    for f,(lo,hi) in enumerate(WIN):
        edge = max(dx-.10,z-hi,lo-z)
        if -.006<edge<.036:
            q += 6*(.006<edge<.021)-22*(edge<.006)-18*(.0205<edge<.024)
            if hi<z<hi+.028 and .011<dx<.016:
                q-=16
        if lo-.14 < z < lo and dx<.15:
            q-=(13+19*(.083<dx<.12)+6*drip2)*(1.1+drip*.85)*exp((z-lo)*19)
        if hi<z<hi+.09 and dx<.145:
            q-=(25+16*drip)*exp((hi-z)*22)
        if (f,b) in BURNT:
            t = z-hi
            wobble = .013*n(i*.098,j*.053)+.009*n(i*.32,j*.21)+.014*drip
            if t<0:
                smoke=max(smoke, (1-smooth(.087,.166,dx+wobble))*smooth(lo-.045,hi,z)**.5)
            else:
                centre = BAYS[b]+t*(.15+.105*sin(b*2))+.018*sin(28*t+b)
                breadth = .124 + .035*sin(19*t+1)-.083*t
                burn = 1-smooth(breadth*.35,breadth*1.52,abs(x-centre)+wobble*1.8)
                smoke=max(smoke,burn*(1-smooth(.015,.41+drip*.11,t)))
    # Carved frieze of inset square flowers, between two horizontal fillets.
    if 1.72<z<1.8:
        dx2 = ((x+.03125)%.0625)-.03125
        dz2 = z-1.755
        r = hypot(dx2,dz2)
        petal = .015+.004*cos(atan2(dz2,dx2)*6)
        q += -8-14*(max(abs(dx2),abs(dz2))>.026)-26*(r<petal+.004)+24*(r<petal)-13*(r<.006)
    # The dust halo follows the two impacts and dark cracks are overpainted later.
    for cx,cz,r in ((.445,.96,.19),(-.559,.638,.081)):
        a = hypot(x-cx,z-cz)/r + .09*n(i*.13,j*.107)+.06*drip
        q -= 70*(1-smooth(.85,1.58,a))
        smoke = max(smoke,.72*(1-smooth(.75,1.28,a)))
    c=plus((212,201,176),min(q,9))
    return mix(c,plus((27,25,23),dirt*.55),smoke*(.94+.09*drip))

def gable(u,v,i,j):
    x,z = u*2,v*2.5
    a = n(i*.111,j*.008)*.7+n(i*.38,j*.03)*.3
    q = courses(x,z,.133,.337,14)+patina(i,j)+a*9
    q -= (1-smooth(0,.47+a*.22,z))*(66-17*a)
    q -= (1-smooth(0,.48,2.5-z))*(30+a*30)
    q -= 12*(1-smooth(0,.085,min(u,1-u)))+14*exp(-abs(z-.055)*340)
    return plus((198,188,166), min(q,10))

def fissure(a,ang,r,w,branch=True):
    start = a
    for k in range(9):
        phi=ang+rng.uniform(-.65,.65)
        b = (start[0]+cos(phi)*r/9,start[1]+sin(phi)*r/9)
        if b[1] < .473 or abs(b[0])>.992:
            return
        line(fac(*start),fac(*b),w*1.7,(80,68,55),.23)
        line(fac(*start),fac(*b),w*.66,(51,43,34),.88)
        if branch and k in (3,6):
            fissure(b,ang+rng.choice((-1,1))*.84,r*.44,w*.59,False)
        w*=.885
        start = b

def zinc(u,v,i,j,flat=False):
    x = 2*u-1
    d = .38+1.62*v if flat else ramp(v,[0,.675,1],[.08,.2,.38])
    piece = floor((x+1)/.08)
    rain = n(i*.29,j*.016)
    grime = patina(i,j)
    q = (field[piece+72]*7+rain*6+grime*.72+n(i*.64,j*.006)*4)
    # Folded zinc with narrow dark standing seams and staggered end laps.
    seam = (x+1)/.08%1
    q -= 41*(1-smooth(.015,.081,fold(seam))) + 6*exp(-seam*9)
    q += 10*(.071<seam<.129)
    lap = ((d + .18*(piece%3))/.55)%1 if flat else (v-.32-.12*(piece%3))%1
    q -= 26*(lap<.014)+6*(lap<.055)
    q += 7*(.014<lap<.024)
    if flat:
        q -= 30*(1-smooth(0,.042,1-v))
        for h in [-.5,.5]:
            dist=hypot(max(0,abs(x-h)-.08),max(0,abs(d-1.2)-.05))
            q -= 58*exp(-dist*17)
    else:
        q-=22*exp(-min(v,abs(v-.675))*26)
        dist = max(0,min(abs(x-x0) for x0 in [-.75,-.25,.75])-.07)
        q-=32*exp(-dist*33)*(1-smooth(.54,.77,v))
    if d>1.65:
        edge = hypot((x-.082)*.71,(d-1.60)*1.18)-.20
    else:
        edge = max(ramp(d,DS,LEFT)-x,x-ramp(d,DS,RIGHT))
    edge += n(i*.034,j*.034)*.071+n(i*.161,j*.161)*.038+rain*.024
    scorch = .96*(1-smooth(-.02,.24,edge))
    if not flat:
        scorch=max(scorch, .8*(1-smooth(.04,.2,abs(x+.735)+.045*rain))*(1-smooth(.04,.51,v)))
    return mix(plus((124,133,141),q),plus((32,30,29),grime*.65),scorch)

def loft(u,v,i,j):
    plank = floor(13*u)
    q = patina(i,j)+8*n(i*.42,j*.026)+field[80+plank]*9
    q -= 21*(fold(13*u)<.089)+12*(fold(v*3+plank*.76)<.012)
    q -= 26*(1-smooth(0,.32,min(u,1-u,v,1-v)))
    return plus((53,43,36),q)

def crown(u,v,i,j):
    x=2*u-1
    a=n(i*.055,31)+.52*n(i*.26,4)
    q = patina(i,j)+6*a + 5*n(i*.35,j*.038) - 28*(1-smooth(.03,.28,v))
    q -= 22*(fold(u*16)<.012)
    soot = 0
    for centre in [-.71,-.205,.27]:
        soot=max(soot,(1-smooth(.04,.175,abs(x-centre)+.041*a)))
    return mix(plus((208,197,173),min(q,9)), plus((45,41,36),q*.64),soot*(.85-.4*v))

def balustrade():
    # The apparent gaps have opaque, shaded stone and glass behind the scrolls.
    def backing(u,v,i,j):
        q = patina(i,j)*.74 - 18*cos(v*pi*2)
        return plus(mix((131,123,106),(58,59,56),1-smooth(.15,.23,fold(u*4))),q)
    fill(FENCE,backing)
    ink=(28,33,31)
    glint=(63,69,62)
    def stroke(x,y,x1,y1,r=1,c=ink):
        line((4+x,842+y),(4+x1,842+y1),r,c)
    for y,h in [(3,2.6),(10,1.25),(47,1.25),(54,2.2)]:
        stroke(0,y,600,y,h)
        stroke(0,y+1,600,y+1,.55,glint)
    for k in range(12):
        cx=25+50*k
        for s in (-1,1):
            xx=cx+s*23
            stroke(xx,1,xx,56,1.5)
            for y in (7,28,50):
                dot(4+xx,842+y,2.7,ink)
            for t in (-1,1):
                # Paired C-scrolls flanking the central lozenge.
                last=(cx+s*3,28)
                for l in range(29):
                    th=l*1.5*pi/28
                    rad=10.8-l*.253
                    pos=(cx+s*(11-sin(th)*rad*.85),28+t*(9-cos(th)*rad*.88))
                    stroke(*last,*pos,1.14)
                    last=pos
                dot(last[0]+4,last[1]+842,2,ink)
                stroke(cx+s*9,28,cx,28+18*t,1.05)
        dot(4+cx,870,4.2,ink)
        dot(4+cx,870,1.85,glint)
        for y in (6.7,50.5):
            for l in range(-2,3):
                dot(4+cx+l*8,842+y,2,ink)

def pane(u,v,i,j,k):
    # The first three are glazed, the last two look into a burnt-out room.
    x,y=abs(u-.5),fold(v*3)
    rim=min(.5-x,v,1-v)
    q = patina(i,j)*.53 + n(i*.5,j*.036)*3
    if k==3:
        return plus((16,14,13),q-9*exp(-rim*14))
    col = plus((43,52,59),q+v*9+x*5+5*sin(floor(v*3)+floor(2*u)*2))
    if k==1 or k==2:
        s = u if k==1 else 1-u
        if ((s<.5 and v>.666 and v>.71+.073*n(i*.3,45)) or
            (s>.5 and .333<v<.666 and (v<.61+.026*sin(15*u))) or
            (k==2 and s<.5 and v<.31+.08*n(i*.37,13))):
            col = (13,14,14)
    if k==4:
        col = (12,12,12)
    if rim<.055 or x<.023 or y<.036:
        col=plus((41,45,41) if k!=4 else (33,28,23),q)
        if k!=4 and (.014<x<.023 or .011<y<.031 or .042<rim<.055):
            col=plus((101,100,84),q)
    return plus(col,-20*exp(-rim*24))

def storefront(u,v,i,j,k):
    edge = min(u,1-u,v,1-v)
    q=patina(i,j)*.85+n(i*.55,j*.04)*4-20*exp(-edge*28)
    if k==2:
        rim = min(fold(u*2)*.5,fold((v-.05)*2.28)/2.28)
        col = (63,60,49) if rim<.047 else (45,45,38)
        if .041<rim<.056 or .07<rim<.084:
            col=(89,80,64)
        if abs(u-.5)<.014 or v>.923:
            col=(29,28,24)
    else:
        col = (45,51,52) if v>.761 else (21,21,19)
        if fold(u*5)<.043 or abs(v-.755)<.021:
            col=(46,51,44)
        if .775<v<.98 and int(u*5) in [1,4]:
            col=(17,18,17)
    if edge<.055:
        col=(57,59,48)
    return plus(col,q)

def shutter(u,v,i,j):
    rim=min(u,1-u,v*1.4,(1-v)*1.4,abs(v-.47))
    q = patina(i,j)*.85+n(i*.42,j*.02)*4
    if rim<.072:
        q+=5-25*(rim<.012)
    else:
        q+= ((v*17)%1)*29 - 26
    if .082<min(v,1-v)<.112 and u<.46:
        q-=34
    return plus((92,96,81),q)

def paint():
    global pixels
    pixels=[(64,60,54)]*(S*S)
    fill(FAC,wall)
    for loop,step in [(BIG,3),(SMALL,3)]:
        for a in loop[1::step]:
            x,z,r=(.446,.96,.197) if loop==BIG else (-.559,.638,.11)
            fissure(a,atan2(a[1]-z,a[0]-x),rng.uniform(.38,1.4)*r,rng.uniform(.95,1.65))
    fill(GABLE,gable)
    fill(PITCH,zinc)
    fill(DECK,lambda u,v,i,j:zinc(u,v,i,j,True))
    fill(LOFT,loft)
    fill(CROWN,crown)
    balustrade()
    for k,box in enumerate(PANES):
        fill(box,lambda u,v,i,j:pane(u,v,i,j,k))
    for k,box in enumerate(SHOP):
        fill(box,lambda u,v,i,j:storefront(u,v,i,j,k))
    fill(SHUTTER,shutter)
    for k,col in enumerate([(201,190,166),(163,152,131),(128,120,103),(85,78,68),(62,55,47)]):
        def band(u,v,i,j):
            q = patina(i,j)+n(i*.2,j*.06)*7-17*exp(-v*6)-17*(fold(u*12)<.014)
            return plus(col,min(12,q))
        fill(BANDS[k],band)
    for k,col in zip(SWATCH,[(204,194,171),(179,165,141),(144,135,118),(123,108,89),
                             (101,109,116),(79,85,91),(114,98,76),(82,69,54),
                             (49,40,33),(19,17,16),(40,46,43),(65,70,66),
                             (76,51,40),(136,95,72),(74,65,53),(99,89,76)]):
        def tile(u,v,i,j):
            q=patina(i,j)
            if k in ('coal','wood','oak'):
                q+=10*n(i*.032,j*.49)+6*n(i*.03,j*.145)-18*(v<.055)
                if k!='coal' and min(hypot(u-t,v-.49) for t in (.08,.92))<.046:
                    q-=46
            else:
                q-=17*exp(-min(u,v,1-u,1-v)*24)
            return plus(col,min(q,12))
        fill(SWATCH[k],tile)
    for r in [FAC,PITCH,CROWN,FENCE,DECK,GABLE,LOFT,SHUTTER,*BANDS,*PANES,*SHOP,*SWATCH.values()]:
        bleed(r)
    img=bpy.data.images.new('Rue des Cendres',width=S,height=S,alpha=False)
    data=array('f',(max(0,min(223,v))/255 if k<3 else 1.0 for col in pixels for k,v in enumerate((*col,255))))
    img.pixels.foreach_set(data)
    img.update()
    pixels.clear()
    return img

def materials(img):
    mats=[]
    for i,name in enumerate(MATS):
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        m.use_backface_culling=False
        graph=m.node_tree
        bs=graph.nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value=[.94,.87,.89,.91,.93][i]
        bs.inputs['Metallic'].default_value=0
        tex=graph.nodes.new('ShaderNodeTexImage')
        tex.image=img
        tex.location=(-400,235)
        graph.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
        mats.append(m)
    return mats

# A face has its own per-corner mapping. Vertex positions are shared within each mesh.
class Part:
    def __init__(self,name):
        self.name=name
        self.index={}
        self.polys=[]
    def face(self,points,mat,tex='warm',normal=None):
        points=[tuple(p) for p in points]
        if normal is not None and mathutils.geometry.normal(points).dot(Vector(normal))<0:
            points.reverse()
            if isinstance(tex,list):
                tex=tex[::-1]
        if isinstance(tex,str):
            tex=SWATCH[tex]
        if isinstance(tex,tuple):
            if len(points)==4:
                tex=[uv(tex,u,v) for u,v in [(0,0),(1,0),(1,1),(0,1)]]
            else:
                tex=[uv(tex,.5+.47*cos(i*2*pi/len(points)),.5+.47*sin(i*2*pi/len(points))) for i in range(len(points))]
        keys=[self.index.setdefault(tuple(round(t,7) for t in p),len(self.index)) for p in points]
        assert len(set(keys))==len(keys), (self.name,points)
        self.polys.append((keys,MATS.index(mat),tex))
    def count(self):
        return sum(len(p[0])-2 for p in self.polys)
    def emit(self,parent,mats):
        m=bpy.data.meshes.new(self.name)
        m.from_pydata([(x,d-1,z) for x,d,z in self.index],[],[p[0] for p in self.polys])
        for i in mats:
            m.materials.append(i)
        layer=m.uv_layers.new(name='Atlas')
        for poly,(_,material,uvs) in zip(m.polygons,self.polys):
            poly.material_index=material
            for i,p in zip(poly.loop_indices,uvs):
                layer.data[i].uv=(p[0]/S,p[1]/S)
        m.update()
        ob=bpy.data.objects.new(self.name,m)
        bpy.context.collection.objects.link(ob)
        ob.parent=parent
        return ob

W=Part('Walls')
R=Part('Roof')
I=Part('Ironwork')
D=Part('Debris')
FR=(0,-1,0)
UP=(0,0,1)
def panel(part,x0,x1,d,z0,z1,mat,tex):
    part.face([(x0,d,z0),(x1,d,z0),(x1,d,z1),(x0,d,z1)],mat,tex,FR)

def wrap(part,p,q,mat,tex,omit=''):
    # p and q outline the nearest and farthest faces, p wound outwards.
    if 'f' not in omit:
        part.face(p,mat,tex)
    if 'b' not in omit:
        part.face(q[::-1],mat,tex)
    for i in range(len(p)):
        if str(i) not in omit:
            j=(i+1)%len(p)
            part.face([p[j],p[i],q[i],q[j]],mat,tex)

def block(part,x0,x1,d0,d1,z0,z1,mat='Stone',tex='warm',omit=''):
    def rect(d):
        return [(x0,d,z0),(x1,d,z0),(x1,d,z1),(x0,d,z1)]
    wrap(part,rect(d0),rect(d1),mat,tex,omit)

def beam(part,p,q,w,h,mat,tex,twist=0,ends=True):
    # w runs in the horizontal cross direction for floor beams. Ends are square cut.
    p,q=Vector(p),Vector(q)
    t=(q-p).normalized()
    a=t.cross(Vector(UP) if abs(t.z)<.985 else Vector(FR)).normalized()
    a=Matrix.Rotation(twist,3,t) @ a
    b=t.cross(a)
    cross=[a*w/2+b*h/2,a*w/2-b*h/2,-a*w/2-b*h/2,-a*w/2+b*h/2]
    for i in range(4):
        v,y=cross[i-1],cross[i]
        part.face([p+v,q+v,q+y,p+y],mat,tex)
    if ends:
        part.face([p+v for v in cross],mat,tex)
        part.face([q+v for v in reversed(cross)],mat,tex)

def profile(part,a,b,section,mat,tex,ends=True):
    # Extrude a depth/height moulding across the street front, from bottom to top.
    for i,((d,z),(d1,z1)) in enumerate(zip(section,section[1:])):
        t=tex[i] if isinstance(tex,list) else tex
        if t is not None:
            part.face([(a,d,z),(b,d,z),(b,d1,z1),(a,d1,z1)],mat,t)
    if ends:
        for x,s in [(a,-1),(b,1)]:
            part.face([(x,d,z) for d,z in section],mat,'grey' if mat=='Stone' else 'lead',(s,0,0))

def triangulate(outer,cutouts=()):
    coords=[]
    rings=[]
    for path in [outer,*cutouts]:
        rings.append(list(range(len(coords),len(coords)+len(path))))
        coords.extend(Vector(v) for v in path)
    verts,_,faces,_,_,ids=mathutils.geometry.delaunay_2d_cdt(coords,[],rings,1,1e-7,True)
    for inds,tags in zip(faces,ids):
        if tags==[0]:
            yield [tuple(verts[i]) for i in inds]

def rect(a,b,lo,hi):
    return [(a,lo),(b,lo),(b,hi),(a,hi)]

def stonefront(pts,depth):
    W.face([(x,depth,z) for x,z in pts],'Stone',[fac(x,z) for x,z in pts],FR)

def cavity(loop,cx,cz):
    # Chipped external arris, full-depth masonry, then a recessed, sealed void.
    lip=[]
    inside=[]
    for i,(x,z) in enumerate(loop):
        v=Vector((cx-x,cz-z)).normalized()
        t=rng.uniform(.003,.020) if loop==BIG else rng.uniform(.003,.012)
        if loop==BIG and i in [0,1,33,34]:
            t=0
        lip.append((x+v.x*t,.08+rng.uniform(.009,.035),z+v.y*t))
        inside.append((x+v.x*t,.16,z+v.y*t))
    for i in range(len(loop)):
        j=i-1
        a,b=loop[j],loop[i]
        aim=(cx-a[0],-.22,cz-a[1])
        W.face([(a[0],.08,a[1]),(b[0],.08,b[1]),lip[i],lip[j]],'Stone',
               rng.choice(['cut','grey','grey','warm','dust']),aim)
        W.face([lip[j],lip[i],inside[i],inside[j]],'Stone',rng.choice(['shade','dust','cut']),
               (aim[0],0,aim[2]))
    # The backplane and the box around it extend beyond the fracture outline.
    x0=min(x for x,z in loop)-.015
    x1=max(x for x,z in loop)+.015
    z0=min(z for x,z in loop)-.02
    z1=max(z for x,z in loop)+.02
    block(W,x0,x1,.158,.254,z0,z1,'Dark','black','f')
    # Mask the rear of the thick wall at oblique angles.
    for tri in triangulate(rect(x0,x1,z0,z1),[[(x,z) for x,d,z in inside]]):
        W.face([(x,.16,z) for x,z in tri],'Dark','coal',(0,1,0))

def envelope():
    # Window holes and both blast paths are removed before triangulation.
    holes=[rect(x-w/2,x+w/2,a,b) for x,w,a,b in GROUND]
    for k,(lo,hi) in enumerate(WIN):
        for x in BAYS:
            if not (k==1 and x==.25):
                holes.append(rect(x-.1,x+.1,lo,hi))
    for tri in triangulate(rect(-1,1,0,1.80),holes+[BIG,SMALL]):
        stonefront(tri,.08)
    cavity(BIG,.445,.96)
    cavity(SMALL,-.559,.638)
    # Exterior shell, including its underside and rear parapet.
    side=[(.08,0),(2,0),(2,2.5),(.38,2.5),(.2,2.36),(.08,1.90)]
    for x in [-1,1]:
        W.face([(x,d,z) for d,z in side],'Stone',[party(d,z) for d,z in side],(x,0,0))
    W.face([(-1,2,0),(1,2,0),(1,2,2.5),(-1,2,2.5)],'Stone',GABLE,(0,1,0))
    W.face([(-1,.08,0),(1,.08,0),(1,2,0),(-1,2,0)],'Stone','grey',(0,0,-1))
    # Stone corner strips, interrupted by the full-width courses and balcony slabs.
    for x in (-1,1):
        a,b=(-1,-.96) if x<0 else (.96,1)
        for lo,hi in [(.04,.44),(.47,.77),(.80,1.41),(1.44,1.716)]:
            stonefront(rect(a,b,lo,hi),.061)
            for s in (a,b):
                W.face([(s,.061,lo),(s,.08,lo),(s,.08,hi),(s,.061,hi)],'Stone',
                       [fac(s,lo),fac(s-x*.012,lo),fac(s-x*.012,hi),fac(s,hi)],(x if s==x else -x,0,0))
    profile(W,-1,1,[(.08,0),(.052,0),(.052,.032),(.061,.04),(.08,.04)],'Stone',
            ['dust',BANDS[3],'grey','dust'])
    profile(W,-1,1,[(.08,.44),(.055,.44),(.05,.448),(.05,.463),(.06,.47),(.08,.47)],
            'Stone',['dust',BANDS[1],BANDS[0],BANDS[1],'grey'])
    profile(W,-1,1,[(.08,1.716),(.059,1.716),(.059,1.727),(.08,1.73)],'Stone',
            [BANDS[2],BANDS[1],'grey'])
    # Multiple shadow lines on the principal cornice. Uppermost edge at z = 1.900.
    section=[(.08,1.80),(.055,1.80),(.05,1.811),(.05,1.824),(.031,1.837),
             (.028,1.847),(.009,1.85),(.009,1.865),(.0,1.876),(.0,1.90),(.08,1.90)]
    ts=[]
    for (d,z),(e,h) in zip(section,section[1:]):
        a=(z-1.8)*9
        b=(h-1.8)*9
        if h==z:
            b=min(1,a+.1)
        ts.append([uv(CROWN,t,v) for t,v in ((0,a),(1,a),(1,b),(0,b))])
    profile(W,-1,1,section,'Stone',ts)

def surround(x,w,lo,hi,kind,black=False,store=False,chip=False):
    a,b=x-w*.5,x+w*.5
    s=.029 if store else .025
    d=.061 if store else .067
    cut=.128 if store else .11
    mat='Trim' if store else 'Dark'
    panel(W,a,b,cut,lo,hi,mat,SHOP[kind] if store else PANES[kind])
    # Recesses, jambs, lintel, and the lower return of the sill.
    shade='shade' if black else ('dust' if store else 'grey')
    for i,t in enumerate([a,b]):
        sign=2*i-1
        edge=t+sign*s
        W.face([(t,d,lo),(t,cut,lo),(t,cut,hi),(t,d,hi)],'Stone',shade,(-sign,0,0))
        spans=[(lo,hi)] if not chip or i==0 else [(lo,.58),(.71,hi)]
        for z0,z1 in spans:
            stonefront(rect(t,edge,z0,z1),d)
            W.face([(edge,d,z0),(edge,.08,z0),(edge,.08,z1),(edge,d,z1)],'Stone',
                   shade,(sign,0,0))
    for z,norm in [(lo,UP),(hi,(0,0,-1))]:
        start=.08 if z==lo else d
        W.face([(a,start,z),(b,start,z),(b,cut,z),(a,cut,z)],'Stone',shade,norm)
    stonefront(rect(a-s,b+s,hi,hi+s),d)
    if not store and hi!=1.07:
        W.face([(a-s,d,hi+s),(b+s,d,hi+s),(b+s,.08,hi+s),(a-s,.08,hi+s)],
               'Stone',[fac(t,z) for t,z in rect(a-s,b+s,hi+.011,hi+s)],UP)
    for t in [a-s,b+s]:
        W.face([(t,d,hi),(t,.08,hi),(t,.08,hi+s),(t,d,hi+s)],'Stone',shade,(t-x,0,0))
    if not (store and kind==2):
        block(W,a-s-.006,b+s+.006,.047,.08,lo-.016,lo,'Stone',
              'dust' if black else ('grey' if store else 'warm'),'b')
    if not store and hi==1.07:
        profile(W,a-.046,b+.046,[(.08,1.095),(.055,1.095),(.042,1.108),(.034,1.108),
                                  (.034,1.119),(.08,1.119)],'Stone',
                ['grey','warm','dust','pale','warm'])
    if store:
        profile(W,a-.046,b+.046,[(.08,hi+s),(.049,hi+s),(.038,hi+s+.012),(.08,hi+s+.012)],
                'Stone',['dust','grey','warm'])

def openings():
    for i,(x,w,a,b) in enumerate(GROUND):
        surround(x,w,a,b,[0,2,1][i],store=True)
        # Splintered shutters across the shop lights. The narrower door is barred shut.
        boards=[(.127,.156),(.196,.188),(.231,.27),(.257,.24)] if i==0 else (
                [(.162,.18),(.251,.232)] if i==1 else [(.105,.143),(.182,.169),(.255,.2)])
        for l,(z0,z1) in enumerate(boards):
            d=.067-.012*l
            beam(W,(x-w*.55,d,z0),(x+w*.55,d,z1),.011,.033,'Trim',['oak','wood','oak','coal'][l])
    for f,(lo,hi) in enumerate(WIN):
        for b,x in enumerate(BAYS):
            if (f,b)==(1,2):
                continue
            black=(f,b) in BURNT
            k=[[2,0,1,0],[1,0,-1,2],[4,2,3,3],[3,4,3,1]][f][b]
            surround(x,.20,lo,hi,k,black,chip=(f,b)==(0,0))
            if (f,b) in [(0,1),(0,3),(1,0),(1,3),(2,1),(3,3)]:
                for sign in (-1,1):
                    if (f,b,sign) in [(1,3,-1),(0,1,-1)]:
                        continue
                    p=x+sign*.13
                    q=x+sign*.203
                    depth=.047 if (b+f+sign)%3==0 else .061
                    W.face([(p,.067,lo),(q,depth,lo),(q,depth,hi),(p,.067,hi)],'Trim',SHUTTER,FR)
                    W.face([(q,depth,lo),(q,.079,lo),(q,.079,hi),(q,depth,hi)],'Trim','shade',(sign,0,0))
                    W.face([(p,.067,hi),(q,depth,hi),(q,.079,hi),(p,.079,hi)],'Trim','shade',UP)
    beam(W,(.117,.058,.557),(.372,.058,.68),.012,.028,'Trim','oak')
    beam(W,(.126,.045,.64),(.377,.045,.616),.013,.025,'Trim','wood')

def railing(points):
    # x, depth, elevation of the bottom and the displaced top of each panel section
    for p,q in zip(points,points[1:]):
        def at(p,j):
            x,d,z,off,drop=p
            dd,hh=[(0,0),(off,.09-drop),(off+.006,.09-drop),(.006,0)][j]
            return (x,d+dd,z+hh)
        a,b=p[0],q[0]
        tex=[uv(FENCE,(x+1)*.5,v) for x,v in [(a,0),(b,0),(b,1),(a,1)]]
        for f,g in ([(0,1),(2,3)] if p[2]==q[2] else [(0,1),(2,3),(3,0)]):
            I.face([at(p,f),at(q,f),at(q,g),at(p,g)],'Iron',
                   tex if f==0 else (tex[::-1] if f==2 else 'iron'))
        beam(I,Vector(at(p,1))+Vector((0,.003,-.004)),Vector(at(q,1))+Vector((0,.003,-.004)),
             .012,.008,'Iron','iron',ends=False)
    for p in [points[0],points[-1]]:
        I.face([at(p,j) for j in range(4)],'Iron','iron')

def balconies():
    for z,runs in [(.8,[(-1,.275),(.563,1)]),(1.44,[(-1,1)])]:
        for a,b in runs:
            block(W,a,b,.01,.08,z-.03,z,'Stone',tuple([4+300*(a+1),908,4+300*(b+1),924]),'b')
        for x in [-.886,-.615,-.386,-.115,.115,.386,.615,.886]:
            if z==.8 and x==.386:
                continue
            profile(W,x-.023,x+.023,[(.08,z-.078),(.058,z-.063),(.029,z-.048),
                                     (.026,z-.03),(.08,z-.03)],'Stone',['grey','warm','warm',None])
    railing([(-1,.01,1.44,0,0),(1,.01,1.44,0,0)])
    railing([(-1,.01,.8,0,0),(.242,.01,.8,0,0),(.308,.009,.78,.004,.004),
             (.372,.016,.696,-.009,.038),(.419,.019,.656,-.011,.022)])
    railing([(.508,.028,.766,-.017,.008),(.585,.01,.8,0,0),(1,.01,.8,0,0)])

def roofz(d):
    return ramp(d,[.08,.20,.38],[1.90,2.36,2.50])

def mansard():
    # Cut two real openings for the two still-enclosed dormers. The third now
    # stands in isolation above the eaves. All of the original outside edges stay.
    for side,xs in [(-1,LEFT),(1,RIGHT)]:
        mid=side*.75
        for i,j in ((0,2),(2,4)):
            outer=[(side,DS[i])]+[(xs[k],DS[k]) for k in range(i,j+1)]+[(side,DS[j])]
            if side==1:
                outer.reverse()
            cuts=[] if i else [rect(mid-.067,mid+.067,.102,.17)]
            for tri in triangulate(outer,cuts):
                R.face([(x,d,roofz(d)) for x,d in tri],'Zinc',
                       [uv(PITCH,(x+1)*.5,ramp(d,[.08,.2,.38],[0,.675,1])) for x,d in tri],UP)
        x=xs[2]
        profile(R,min(x,side),max(x,side),[(.196,2.3447),(.190,2.359),(.199,2.368),(.216,2.37244)],
                'Zinc',['lead','slate','lead'])
    outer=[(-1,.38),*zip(LEFT[4:],DS[4:]),*END[1:-1],
           *zip(RIGHT[:3:-1],DS[:3:-1]),(1,.38),(1,1.976),(-1,1.976)]
    for tri in triangulate(outer):
        R.face([(x,d,2.5) for x,d in tri],'Zinc',[uv(DECK,(x+1)*.5,(d-.38)/1.62) for x,d in tri],UP)
    R.face([(-1,1.976,2.5),(1,1.976,2.5),(1,2,2.5),(-1,2,2.5)],'Stone',BANDS[1])
    # Exposed cut edges with a burnt fascia and smoke-black inside walls.
    outline=[*zip(LEFT,DS),*END[1:-1],*zip(RIGHT[::-1],DS[::-1])]
    for i in range(len(outline)-1):
        x,d=outline[i]
        y,e=outline[i+1]
        a,b=roofz(d),roofz(e)
        normal=(e-d,x-y,0)
        R.face([(x,d,a),(y,e,b),(y,e,b-.031),(x,d,a-.031)],'Trim',
               rng.choice(['coal','shade','coal','dust']),normal)
        R.face([(x,d,a-.031),(y,e,b-.031),(y,e,1.85),(x,d,1.85)],'Dark',
               rng.choice(['coal','black','coal']),normal)
    # The floor passes below the intact parts to seal the whole breach.
    R.face([(-.48,.08,1.95),(.65,.08,1.95),(.65,1.76,1.95),(-.48,1.76,1.95)],'Dark',LOFT)
    panel(R,-.48,.65,.08,1.90,1.95,'Trim','coal')
    # The inner lip of the surviving eaves and its scorched wooden wall plate.
    block(R,-.355,.553,.083,.128,1.946,1.98,'Trim','coal','0')

def dormer(x,ruined=False):
    # Deep cheek pieces terminate inside the zinc. The exposed one has a back.
    t=.104
    back=.183
    col='dust' if ruined else 'warm'
    body='shade' if ruined else 'grey'
    a,b=x-.05,x+.05
    left,right=x-.073,x+.073
    panel(R,a,b,.12,2,2.24,'Dark',PANES[4 if ruined else (1 if x>0 else 0)])
    for s,y,h in [(-1,a,left),(1,b,right)]:
        panel(R,min(y,h),max(y,h),t,2,2.24,'Stone',col)
        R.face([(y,t,2),(y,.12,2),(y,.12,2.24),(y,t,2.24)],'Stone',body,(-s,0,0))
        R.face([(h,t,1.979),(h,back,1.979),(h,back,2.251),(h,t,2.251)],'Zinc',
               'lead' if not ruined else 'shade',(s,0,0))
    block(R,x-.084,x+.084,.087,back,1.978,2,'Stone',col,'b0' if not ruined else '')
    if ruined:
        panel(R,left,right,back,2,2.25,'Dark','coal')
        block(R,left,right,.113,.168,1.947,1.98,'Trim','coal','02')
    block(R,x-.082,x+.082,.094,back,2.24,2.261,'Stone',col,'b')
    # Projecting triangular zinc hood and inset stone tympanum.
    for s in (-1,1):
        xe=x+s*.101
        R.face([(xe,.081,2.264),(x,.081,2.333),(x,.203,2.333),(xe,.203,2.264)],
               'Zinc','slate' if not ruined else 'lead',UP)
        R.face([(xe,.081,2.264),(x,.081,2.333),(x,.081,2.315),(xe,.081,2.246)],
               'Zinc','lead',FR)
        R.face([(xe,.081,2.264),(xe,.203,2.264),(xe,.203,2.246),(xe,.081,2.246)],
               'Zinc','lead',(s,0,0))
    R.face([(x-.089,.091,2.26),(x+.089,.091,2.26),(x,.091,2.321)],'Stone',body,FR)
    if ruined:
        R.face([(x-.101,.203,2.253),(x+.101,.203,2.253),(x,.203,2.333)],'Zinc','lead',(0,1,0))

def chimneys():
    # Roof flashing, banded render, projecting stone cap and hollow clay flues.
    x=-.50
    block(R,x-.092,x+.092,1.136,1.264,2.5,2.518,'Zinc','lead','0')
    block(R,x-.08,x+.08,1.15,1.25,2.518,2.665,'Stone',(690,462,754,524),'02')
    block(R,x-.08,x+.08,1.15,1.25,2.665,2.695,'Stone','warm','02')
    block(R,x-.086,x+.086,1.144,1.256,2.695,2.72,'Stone','grey')
    for x in [-.55,-.5,-.45]:
        def ring(r,z):
            return [(x+cos(i*pi/3)*r,1.2+sin(i*pi/3)*r,z) for i in range(6)]
        p,q,j=ring(.019,2.72),ring(.022,2.8),ring(.013,2.8)
        for i in range(6):
            R.face([p[i-1],p[i],q[i],q[i-1]],'Trim','rust')
            R.face([q[i-1],q[i],j[i],j[i-1]],'Trim','brick')
        R.face(j,'Dark','black')
    # The right stack has sheared just above the lead flashing.
    block(R,.41,.59,1.14,1.26,2.497,2.513,'Zinc','lead','0')
    rim=[(.42,1.15,.037),(.468,1.15,.061),(.51,1.15,.042),(.58,1.15,.046),
         (.58,1.25,.076),(.526,1.25,.056),(.47,1.25,.069),(.42,1.25,.048)]
    flue=[(.5+(x-.5)*.38,1.2+(y-1.2)*.42,2.53) for x,y,z in rim]
    R.face(flue,'Dark','black',UP)
    for i in range(8):
        a,b,c=rim[i-1]
        x,d,z=rim[i]
        R.face([(a,b,2.51),(x,d,2.51),(x,d,2.5+z),(a,b,2.5+c)],'Stone','dust')
        R.face([(a,b,2.5+c),(x,d,2.5+z),flue[i],flue[i-1]],'Stone',
               'cut' if i%3==0 else 'shade',UP)

def sheet(part,p,q,offsets,colors):
    a,b=Vector(p),Vector(q)
    for i,(u,v) in enumerate(zip(offsets,offsets[1:])):
        part.face([a+Vector(u),b+Vector(u),b+Vector(v),a+Vector(v)],'Zinc',colors[i],UP)

def attic():
    # Some joists are still in their sockets. Other timbers have been dragged
    # down with the torn sheets and rest on the attic boards.
    sticks=[
        ((-.4,.19,2.29),(.185,.315,1.977),.036,.043),
        ((-.17,.095,1.967),(-.136,.231,2.38),.024,.032),
        ((.027,.118,1.96),(-.051,.18,2.179),.019,.027),
        ((.46,.118,1.97),(.414,.191,2.33),.025,.033),
        ((.423,.185,2.316),(.542,.443,2.481),.025,.033),
        ((-.378,.41,2.459),(-.066,.444,2.404),.031,.037),
        ((-.396,.66,2.463),(.61,.61,2.41),.034,.045),
        ((-.409,1.035,2.456),(.217,.93,2.158),.035,.05),
        ((.532,.78,2.466),(.183,.91,2.146),.03,.041),
        ((.165,.917,2.147),(.226,1.37,1.971),.023,.033),
        ((-.418,1.24,2.439),(.435,1.297,2.467),.033,.044),
        ((-.36,1.35,2.47),(-.116,1.614,2.366),.021,.029),
        ((-.157,1.709,2.442),(.48,1.376,2.442),.031,.041),
        ((-.267,.974,1.977),(.43,.513,1.981),.034,.04),
        ((-.231,.27,1.981),(.287,.665,2.022),.022,.034),
        ((-.19,1.451,1.976),(.045,.718,1.977),.027,.038)]
    for i,(p,q,w,h) in enumerate(sticks):
        beam(R,p,q,w,h,'Trim','coal' if i%4 else 'shade',rng.uniform(-.26,.26))
    for p,q in [((-.354,.609,2.485),(-.108,.738,2.259)),((.526,1.427,2.487),(.241,1.35,2.315)),
                ((.017,.64,1.975),(-.18,.275,1.969)),((.373,.827,1.985),(.058,1.236,1.984))]:
        sheet(R,p,q,[(0,-.062,.002),(.008,-.018,.028),(0,.022,-.012),(-.034,.088,.027)],
              ['lead','slate','lead'])

def debris():
    # Broken limestone with fractured, non-parallel ends on the front apron.
    def fragment(x,y,z,l,w,h,pitch,color):
        front=[]
        back=[]
        for dx,dz in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]:
            u,v=dx*l*rng.uniform(.72,1.07),dz*h*rng.uniform(.79,1.06)
            a,b=u*cos(pitch)-v*sin(pitch),u*sin(pitch)+v*cos(pitch)
            front.append((x+a,y-w*.5,max(0,z+b)))
            back.append((x+a*.87,y+w*.5,max(0,z+b*.83)))
        if z < .04:
            # Rest each loose block on the ground, including the tilted ones.
            gap=min(p[2] for p in front+back)
            front=[(x,y,z-gap) for x,y,z in front]
            back=[(x,y,z-gap) for x,y,z in back]
        wrap(D,front,back,'Stone',color)
    stones=[
        (-.876,.031,.022,.105,.056,.047,.13),(-.745,.047,.023,.106,.054,.054,-.19),
        (-.655,.033,.032,.126,.061,.071,-.31),(-.541,.047,.031,.133,.055,.069,.29),
        (-.461,.027,.016,.079,.049,.035,.19),(-.57,.044,.079,.133,.048,.051,-.25),
        (-.683,.033,.085,.073,.045,.049,.28),(-.242,.044,.016,.114,.05,.04,-.25),
        (-.13,.019,.014,.063,.033,.033,.22),(.138,.035,.012,.063,.037,.028,0),
        (.241,.036,.027,.15,.061,.064,.11),(.368,.038,.036,.128,.066,.079,-.32),
        (.491,.035,.033,.172,.056,.083,.07),(.636,.039,.032,.152,.062,.077,-.09),
        (.759,.038,.022,.114,.044,.05,.17),(.332,.042,.087,.107,.056,.047,.47),
        (.443,.035,.095,.118,.059,.081,.26),(.576,.042,.084,.119,.051,.076,-.21),
        (.67,.046,.075,.088,.051,.037,-.29),(.511,.042,.137,.111,.059,.043,.21),
        (.897,.034,.019,.079,.038,.044,.05)]
    for p in stones:
        fragment(*p,rng.choice(['grey','cut','warm','dust','warm']))
    profile(D,-.418,-.233,[(.072,0),(.041,0),(.017,.024),(.015,.047),(.034,.049),
                            (.049,.072),(.069,.069),(.072,0)],'Stone',
            ['grey','warm','pale','dust','warm','grey','dust'],False)
    for x in [-.418,-.233]:
        D.face([(x,y,z) for y,z in [(.072,0),(.041,0),(.017,.024),(.015,.047),
                                    (.034,.049),(.049,.072),(.069,.069)]],'Stone','cut',(x+.326,0,0))
    beam(D,(.087,.033,.019),(.465,.036,.15),.026,.026,'Trim','coal',.24)
    beam(D,(.54,.024,.136),(.84,.027,.023),.027,.026,'Trim','oak',.46)
    beam(D,(-.823,.022,.027),(-.556,.024,.112),.021,.018,'Trim','coal',-.13)
    for p,q in [((-.474,.008,.084),(-.632,.013,.119)),((.617,.009,.119),(.784,.007,.042)),
                ((.272,.007,.066),(.366,.01,.094))]:
        sheet(D,p,q,[(0,0,-.036),(.009,.01,.002),(-.008,.035,.024),(0,.064,-.007)],
              ['lead','slate','lead'])

def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    root=bpy.data.objects.new(ROOT,None)
    bpy.context.collection.objects.link(root)
    envelope()
    openings()
    balconies()
    mansard()
    for x in [-.75,-.25,.75]:
        dormer(x,x==-.25)
    chimneys()
    attic()
    debris()
    for part in (W,R,I,D):
        print('Source mesh',part.name,part.count(),flush=True)
    print('Painting shared atlas',flush=True)
    mats=materials(paint())
    for part in (W,R,I,D):
        part.emit(root,mats)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',export_yup=True,
              export_apply=True,export_keep_originals=False,export_image_format='JPEG',
              export_jpeg_quality=88,export_image_quality=88,export_materials='EXPORT',
              export_cameras=False,export_lights=False,export_animations=False)
    unify_texture()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(Path(__file__).resolve()),'--','--inspect'],check=True)

def unify_texture():
    # Blender may export a separate (and identical) sampler binding per material.
    # Intern these references in the JSON. The binary chunk is kept byte for byte.
    buf=GLB.read_bytes()
    end=20+struct.unpack_from('<I',buf,12)[0]
    doc=json.loads(buf[20:end])
    entries=doc['textures']
    assert all(t==entries[0] for t in entries)
    if len(entries)==1:
        return
    doc['textures']=entries[:1]
    for m in doc['materials']:
        m['pbrMetallicRoughness']['baseColorTexture']['index']=0
    raw=json.dumps(doc,separators=(',',':')).encode()
    raw+=b' '*(-len(raw)%4)
    header=struct.pack('<4sIII4s',b'glTF',2,20+len(raw)+len(buf)-end,len(raw),b'JSON')
    GLB.write_bytes(header+raw+buf[end:])

def inspect():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    buf=GLB.read_bytes()
    length=struct.unpack_from('<I',buf,12)[0]
    doc=json.loads(buf[20:20+length])
    imgs=doc['images']
    print('Image records',imgs)
    assert len(imgs)==1 and all('bufferView' in i and 'uri' not in i and i['mimeType']=='image/jpeg' for i in imgs)
    assert not any(k in doc for k in ['cameras','animations','lights'])
    assert len(doc['textures'])==1 and all(m['pbrMetallicRoughness']['baseColorTexture']['index']==0 for m in doc['materials'])
    assert len(buf)<1500000
    bpy.ops.import_scene.gltf(filepath=str(GLB))
    bpy.context.view_layer.update()
    objects=sorted(bpy.context.scene.objects,key=lambda o:o.name)
    root=bpy.data.objects[ROOT]
    assert root.type=='EMPTY' and root.parent is None and root.matrix_world==Matrix.Identity(4)
    assert set(o.name for o in objects)=={ROOT,'Walls','Ironwork','Debris','Roof'}
    coords={}
    counts={}
    names=[]
    for ob in objects:
        print('Object',ob.name,'parent',ob.parent.name if ob.parent else 'none')
        if ob.type=='MESH':
            assert ob.parent==root
            coords[ob.name]=[ob.matrix_world@v.co for v in ob.data.vertices]
            counts[ob.name]=len(ob.data.loop_triangles)
            print('Triangles',ob.name,counts[ob.name])
            names.extend(m.name for m in ob.data.materials)
    names=sorted(set(names))
    pts=sum(coords.values(),[])
    lo=[min(v[i] for v in pts) for i in range(3)]
    hi=[max(v[i] for v in pts) for i in range(3)]
    total=sum(counts.values())
    print('TOTAL triangles',total,'Bounds',lo,hi,'Materials',names,'File size',len(buf),flush=True)
    assert names==sorted(MATS)
    assert total<=3000
    assert all(abs(v-t)<.00001 for v,t in zip(lo+hi,[-1,-1,0,1,1,2.8]))
    assert max(v.z for v in coords['Debris'])<=.18
    dim=[tuple(i.size) for i in bpy.data.images if i.type=='IMAGE']
    assert (1024,1024) in dim,dim
    # Require edges in the imported triangles to span the complete specified
    # section. Collinear subdivisions are allowed. Verify the balcony joins too.
    def edge_present(name,a,b):
        obj=bpy.data.objects[name]
        pos=coords[name]
        start=Vector(a)
        segment=Vector(b)-start
        intervals=[]
        for edge in obj.data.edges:
            u,v=(pos[i]-start for i in edge.vertices)
            if max(u.cross(segment).length,v.cross(segment).length)<segment.length*.00001:
                intervals.append(sorted([p.dot(segment)/segment.length_squared for p in (u,v)]))
        end=0
        for p,q in sorted(intervals):
            if p>end+.0001:
                break
            end=max(end,q)
        assert end>.9999,(name,a,b,intervals)
    for x in [-1,1]:
        section=[(x,d-1,z) for d,z in [(.08,1.9),(.2,2.36),(.38,2.5),(2,2.5)]]
        for a,b in zip(section,section[1:]):
            edge_present('Roof',a,b)
        edge_present('Walls',(x,-1,1.90),(x,-.92,1.9))
        for z in (.8,1.44):
            edge_present('Walls',(x,-.99,z),(x,-.92,z))
        print('Party wall at',x,'section and eaves verified',flush=True)
    edge_present('Walls',(-1,-1,1.9),(1,-1,1.9))
    notes=['# Paris_Facade2Damaged','',
           'Original 2 × 2 Paris street module. Built with Blender '+bpy.app.version_string+
           ' and measured after importing the GLB in a clean Blender process.','',
           'Run `/opt/homebrew/bin/blender -b --factory-startup --python build_facade_2_damaged.py` in this folder to rebuild the GLB, verify it and render the preview.','',
           '## Export checks','',f'**{total:,} triangles** in `facade-2-damaged.glb`, **{len(buf):,} bytes**.','',
           '| Object | Parent | Triangles |','|---|---|---:|',f'| {ROOT} | None | 0 |']
    notes.extend(f'| {k} | {ROOT} | {v:,} |' for k,v in counts.items())
    notes+=['','The root is an identity transform at the street-level footprint centre. Blender bounds are (−1, −1, 0) to (1, 1, 2.80). The street faces −Y in Blender and +Z in the Y-up GLB.','',
            'Materials are '+', '.join(names)+'. They share one opaque 1024 × 1024 base-colour JPEG at quality 88. Verified one embedded image with a `bufferView` and no `uri`.','',
            'Both party-wall edges were checked on the re-imported geometry. The mansard runs through (depth, height) points (0.08, 1.90), (0.20, 2.36), (0.38, 2.50) and (2.00, 2.50). The main cornice reaches depth 0 at height 1.90 across the full width. Both slab tops reach each party wall at 0.80 and 1.44.','',
            '## Design and limits','',
            'The +0.25 dormer is gone. The −0.25 dormer stands exposed on a burnt wall plate. The right stack is a stump. The breached lower railing is split and folded downward. The attic and both impact cavities have closed dark backings.','',
            'The iron scrolls, window muntins, standing seams and masonry courses are painted into the atlas. Repeated details reuse texture patches. All geometry is static. The ground, camera and lights appear only in the preview.','']
    (HERE/'NOTES.md').write_text('\n'.join(notes),encoding='utf8')

def render():
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=14
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=5
    scene.cycles.diffuse_bounces=3
    scene.render.resolution_x=1200
    scene.render.resolution_y=1320
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.filepath=str(HERE/'preview.png')
    scene.view_settings.view_transform='Standard'
    scene.view_settings.exposure=-.25
    world=bpy.data.worlds.new('Cloud cover')
    scene.world=world
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.78,.85,1,1)
    bg.inputs[1].default_value=.56
    bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,-.001))
    g=bpy.context.object
    mat=bpy.data.materials.new('Asphalt for preview')
    g.data.materials.append(mat)
    mat.use_nodes=True
    graph=mat.node_tree
    shader=graph.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=1
    nodes=graph.nodes
    tex=nodes.new('ShaderNodeTexCoord')
    noise=nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=85
    noise.inputs['Detail'].default_value=3
    graph.links.new(tex.outputs['Object'],noise.inputs['Vector'])
    rampnode=nodes.new('ShaderNodeValToRGB')
    rampnode.color_ramp.elements[0].color=(.078,.085,.091,1)
    rampnode.color_ramp.elements[1].color=(.173,.184,.19,1)
    graph.links.new(noise.outputs['Fac'],rampnode.inputs[0])
    graph.links.new(rampnode.outputs[0],shader.inputs['Base Color'])
    target=Vector((0,0,1.245))
    def look(obj,pos):
        obj.location=pos
        obj.rotation_euler=(target-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    for pos,power,width,color in [((3,-4.6,6.4),570,4.6,(1,.921,.805)),((-3,1.5,5),190,4,(.84,.91,1))]:
        bpy.ops.object.light_add(type='AREA')
        l=bpy.context.object
        l.data.energy=power
        l.data.shape='DISK'
        l.data.size=width
        l.data.color=color
        look(l,pos)
    bpy.ops.object.camera_add()
    cam=bpy.context.object
    scene.camera=cam
    cam.data.type='ORTHO'
    cam.data.ortho_scale=4.07
    az,el=radians(-22),radians(50)
    look(cam,target+Vector((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))*8)
    bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    if '--inspect' in sys.argv:
        inspect()
        render()
    else:
        build()
