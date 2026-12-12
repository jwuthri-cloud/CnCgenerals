"""Run with Blender 5.3.1 in background mode. No external assets.
The last stage starts a clean Blender to inspect and photograph the actual GLB.
"""
import bpy
from mathutils import Vector, Euler, geometry
import pathlib
from array import array
import random
from math import floor, sqrt, pi, sin, cos, atan2, hypot, radians, exp
import struct
import sys
import json
import subprocess
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "facade-2-ruin.glb"
NOTES = HERE / "NOTES.md"
ROOT = "Paris_Facade2Ruin"
BAYS = [-.75, -.25, .25, .75]
MATS = ["Stone", "Zinc", "Iron", "Dark", "Trim"]
V = Vector
N = 1024

# Rectangles in the shared atlas (bottom left origin). Four pixels of bleed.
front = (4, 4, 644, 314)
outer = (4, 324, 444, 544)
inside = (4, 554, 444, 774)
heap = (454, 324, 1020, 890)
cap = (4, 784, 444, 832)
moulding = (4, 842, 444, 890)
grille = (4, 900, 444, 1020)
glass = (654, 4, 764, 140)
door = (774, 4, 906, 159)
shutter = (916, 4, 966, 140)
iron = (976, 4, 1020, 140)
black = (654, 150, 764, 161)
zinc = (654, 172, 880, 314)
wood = [(890, 172, 1020, 198), (890, 206, 1020, 232),
        (890, 240, 1020, 266), (890, 274, 1020, 314)]
ashlar = [(454, 900, 588, 1020), (598, 900, 732, 1020),
          (742, 900, 876, 1020), (886, 900, 1020, 1020)]

def crop(r, x=0., y=0., x1=1., y1=1.):
    a,b,c,d = r
    return (a+x*(c-a), b+y*(d-b), a+x1*(c-a), b+y1*(d-b))

def uv(r, x, y):
    a,b,c,d = r
    return (a+x*(c-a), b+y*(d-b))

def quad(r):
    a,b,c,d = r
    return [(a,b),(c,b),(c,d),(a,d)]

def clamp(t):
    return min(1., max(0.,t))

def mix(c, d, f):
    return (c[0]+(d[0]-c[0])*f,c[1]+(d[1]-c[1])*f,c[2]+(d[2]-c[2])*f)

def scale(c,k):
    return (c[0]*k,c[1]*k,c[2]*k)

# Raster painting. All values used by the brushes are in byte sRGB space.
P = random.Random(1869)
ink = (31,29,26)
silt = (134,124,107)
chalk = (210,196,166)
soot = (49,46,42)
green = (44,52,49)
def noise(w,h,sx,sy=None):
    """Interpolated, anisotropic dye fields."""
    sy = sy or sx
    cols,rows = int(w/sx)+2, int(h/sy)+2
    table = [[P.uniform(-1,1) for i in range(cols)] for j in range(rows)]
    X = [(int(x/sx),x/sx-int(x/sx)) for x in range(w)]
    data=[]
    for y in range(h):
        j = int(y/sy)
        f = y/sy-j
        row = [v+(u-v)*f for v,u in zip(table[j], table[j+1])]
        data.extend(row[i]+(row[i+1]-row[i])*t for i,t in X)
    return data

class Paint:
    def __init__(self,r,col):
        self.rect=r
        self.w = r[2]-r[0]
        self.h = r[3]-r[1]
        self.data=[col]*(self.w*self.h)
    def box(self,x,y,u,v,c,alpha=1.):
        for j in range(max(0,round(y)),min(self.h,round(v))):
            i = self.w*j
            for k in range(i+max(0,round(x)),i+min(self.w,round(u))):
                self.data[k] = c if alpha==1 else mix(self.data[k],c,alpha)
    def dab(self,x,y,rx,ry,c,alpha=1.,soft=.74):
        for j in range(max(0,int(y-ry)),min(self.h,int(y+ry)+1)):
            t = 1-((j-y)/ry)**2
            if t<=0: continue
            a=rx*sqrt(t)
            for i in range(max(0,int(x-a)),min(self.w,int(x+a)+1)):
                v = t-((i-x)/rx)**2
                if v>0:
                    k=j*self.w+i
                    self.data[k] = mix(self.data[k],c,alpha*min(1,v/soft))
    def line(self,x,y,u,v,r,c,alpha=1.):
        dx,dy=u-x,v-y
        ll=dx*dx+dy*dy or .001
        # capsule brush, traverse only the part visible on this scanline
        for j in range(max(0,int(min(y,v)-r-1)),min(self.h,int(max(y,v)+r+2))):
            if dy:
                a,b = sorted(((j-y-r-1)/dy,(j-y+r+1)/dy))
                a,b = sorted((x+clamp(a)*dx,x+clamp(b)*dx))
            else:
                a,b=sorted((x,u))
            for i in range(max(0,int(a-r-1)),min(self.w,int(b+r+2))):
                t=clamp(((i-x)*dx+(j-y)*dy)/ll)
                f = r+.5-hypot(x+t*dx-i,y+t*dy-j)
                if f>0:
                    k=j*self.w+i
                    self.data[k]=mix(self.data[k],c,alpha*min(1.,f))
    def path(self,pts,r,c,alpha=1.):
        for a,b in zip(pts,pts[1:]): self.line(*a,*b,r,c,alpha)
    def poly(self,pts,c,alpha=1.):
        ys=[p[1] for p in pts]
        for j in range(max(0,int(min(ys))),min(self.h,int(max(ys))+1)):
            xs=[]
            for (x,y),(a,b) in zip(pts,pts[1:]+pts[:1]):
                if min(y,b)<=j<max(y,b): xs.append(x+(a-x)*(j-y)/(b-y))
            xs.sort()
            for lo,hi in zip(xs[::2],xs[1::2]):
                self.box(lo,j,hi,j+1,c,alpha)
    def fault(self,x,y,l,d=0.,w=1.,branch=True):
        count=max(2,int(l/4))
        old=(x,y)
        for i in range(count):
            x+=P.uniform(-3.4,3.4)+d
            y-=P.uniform(1.4,5.9)
            t = w*(1-.65*i/count)
            self.line(old[0]+1,old[1],x+1,y,t+.4,chalk,.25)
            self.line(*old,x,y,t,ink,.8)
            if branch and P.random()<.10:
                self.fault(x,y,l*.38,-d+P.choice([-2,2]),t*.64,False)
            old=x,y
    def drips(self,x,y,span,l,alpha=.17):
        self.dab(x,y,span*.59,l*.34,ink,alpha)
        for i in range(round(span*.40)):
            a=P.uniform(x-span/2,x+span/2)
            self.dab(a,y,P.uniform(1.,4.2),P.uniform(.15,1.1)*l,ink,P.uniform(.03,alpha))
    def finish(self,bloom=12,fine=8,grit=4,stain=0,edge=0):
        w,h=self.w,self.h
        cloud=noise(w,h,28)
        chips=noise(w,h,5)
        specks=noise(w,h,1.7)
        runs=noise(w,h,2.5,45) if stain else None
        for k,(r,g,b) in enumerate(self.data):
            y,x = divmod(k,w)
            s = (bloom*cloud[k]+fine*chips[k]+grit*specks[k]+P.uniform(-grit,grit)*.52)
            if stain: s-=max(0,runs[k]+.26*cloud[k])*stain
            if edge:
                dist=min(x,w-1-x,y,h-1-y)
                s-=edge*max(0.,1.-dist/7.+chips[k]*.18)
            s*=min(1,(r+24)/102.)
            # Minimal high-frequency highlights. Dark pinholes and chipped pores.
            if specks[k]+chips[k]*.36<-.86: s-=grit*1.8
            self.data[k]=[max(9,min(218,r+s)),max(9,min(211,g+s)),max(9,min(193,b+s*.94))]
        a,b,c,d=self.rect
        for y in range(-4,h+4):
            j=min(h-1,max(0,y))*w
            line=self.data[j:j+w]
            ix=(b+y)*N+a
            atlas[ix-4:ix+w+4]=[line[0]]*4+line+[line[-1]]*4

# Profiles use local distance along each wall and absolute Z. Tops climb in
# uneven courses with interruptions where individual quoins have broken.
crest = [
 (-1,.87),(-.962,.88),(-.956,.922),(-.896,.918),(-.875,.94),(-.79,.926),
 (-.795,.88),(-.755,.865),(-.706,.871),(-.68,.831),(-.605,.835),
 (-.60,.783),(-.563,.772),(-.535,.709),(-.48,.69),(-.475,.635),
 (-.421,.642),(-.402,.607),(-.35,.604),(-.35,.50),(-.15,.50),
 (-.15,.566),(-.099,.572),(-.064,.622),(.004,.609),(.001,.681),
 (.059,.675),(.08,.703),(.15,.686),(.15,.50),(.35,.50),
 (.35,.586),(.396,.564),(.45,.57),(.48,.627),(.538,.63),(.53,.676),
 (.566,.714),(.65,.703),(.65,.50),(.85,.50),(.85,.73),(.88,.719),
 (.901,.797),(.918,.818),(.962,.815),(.965,.771),(1,.766)]
left = [
 (-.81,.87),(-.73,.874),(-.714,.815),(-.64,.802),(-.59,.728),
 (-.49,.719),(-.50,.668),(-.383,.655),(-.318,.662),(-.32,.612),
 (-.21,.606),(-.184,.642),(-.13,.625),(-.11,.708),(-.038,.734),
 (.08,.722),(.1,.813),(.198,.828),(.186,.857),(.29,.873),(.319,.945),
 (.412,.95),(.467,.987),(.534,.97),(.57,.903),(.635,.894),(.68,.824),
 (.745,.827),(.74,.762),(.83,.745),(.89,.783)]
right = [
 (-.81,.766),(-.727,.758),(-.717,.684),(-.62,.67),(-.605,.619),
 (-.535,.633),(-.485,.607),(-.392,.616),(-.398,.67),(-.324,.688),
 (-.247,.693),(-.239,.776),(-.153,.794),(-.16,.825),(-.041,.836),
 (-.032,.91),(.046,.897),(.098,.962),(.178,.954),(.166,.894),
 (.257,.898),(.269,.828),(.359,.811),(.39,.738),(.46,.753),(.497,.676),
 (.605,.684),(.684,.629),(.764,.653),(.78,.69),(.89,.69)]
back = [
 (-1,.783),(-.847,.778),(-.834,.725),(-.714,.73),(-.702,.687),
 (-.618,.665),(-.58,.607),(-.501,.623),(-.455,.681),(-.341,.69),
 (-.318,.645),(-.219,.642),(-.15,.605),(-.064,.616),(-.057,.69),
 (.021,.678),(.026,.74),(.117,.743),(.17,.792),(.295,.786),
 (.319,.716),(.391,.708),(.435,.672),(.518,.693),(.539,.615),
 (.61,.61),(.69,.658),(.755,.65),(.762,.719),(.83,.73),(.89,.688),(1,.69)]

def masonry():
    p=Paint(front,(202,189,162))
    w,h=p.w,p.h
    # Rusticated base and finer upper ashlar. Each bed has a shadow and return.
    for row,(lo,hi) in enumerate(zip([0,13,36,59,82,105,128,147,177,207,237,267,297],
                                    [13,36,59,82,105,128,147,177,207,237,267,297,320])):
        for x in range(-80 if row%2 else 0,641,80):
            p.box(x,lo,x+80,hi,P.choice([silt,(216,206,178),soot]),P.uniform(.01,.12))
            p.line(x,lo,x,hi,.54,soot,.42 if row>=6 else .57)
        if lo:
            p.box(0,lo-2,w,lo+1,soot,.20 if lo<145 else .08)
            p.line(0,lo,w,lo,1.25 if lo<145 else .56,ink,.71 if lo<145 else .44)
            p.line(0,lo-2,w,lo-2,.63,(217,203,175),.84)
    # Segmental arch frames, cut stone fans, keystones, and sooted soffits.
    for j,x in enumerate((80,240,400,560)):
        p.dab(x,122,77,36,ink,(.40,.62,.78,.46)[j])
        p.dab(x,129,55,16,ink,.56)
        for a in [-1,1]:
            for y in (14,37,60,83):
                q=x+a*55
                p.box(q-5,y,q+5,y+20,(185,172,145),.72)
                p.line(q+a*5,y,q+a*5,y+21,.66,ink,.55)
                p.line(q,y,q,y+22,1.45,soot,.76)
        def arch(t,d):
            return (x+(55+7*d)*t,99+28*(1-t*t)+d*(11-5*t*t))
        for i in range(11):
            a,b=(i-5.5)/5.5,(i-4.5)/5.5
            o=1.24 if i==5 else 1
            pts=[arch(a,-.36),arch(b,-.36),arch(b,o),arch(a,o)]
            p.poly(pts,scale((184,171,146),P.uniform(.82,1.08)))
            p.path(pts+[pts[0]],.76,soot,.96)
            p.line(*arch(a,.18),*arch(b,.18),.74,chalk,.9)
            p.line(*arch(a,.79),*arch(b,.79),.45,ink,.6)
        # Carved recessed window surrounds
        p.drips(x,157,83,41,.22)
        p.dab(x,241,57,31,ink,.6)
        for a in (-1,1):
            q=x+32*a
            p.box(q-11,160,q+11,243,(191,179,152),.93)
            for u,r,c in [(0,2,ink),(3,.8,chalk),(5,.65,soot),(8,1.,ink)]:
                p.line(q+u*a,160,q+u*a,240,r,c,.75)
            p.drips(q,154,15,44,.25)
        p.box(x-40,239,x+40,248,(185,172,146))
        for y in (239,242,248): p.line(x-40,y,x+40,y,.75,ink,.77)
        p.poly([(x-5,237),(x+5,237),(x+8,250),(x-8,250)],chalk)
        for s in [-1,1]: p.line(x+s*5,237,x+s*8,250,.8,soot)
        p.drips(x,239,68,42,.25)
        p.dab(x,127,67,8,ink,.33)
        if j in (1,2):
            p.dab(x-8,124,55,24,ink,.65 if j==2 else .49)
            p.dab(x+49,104,18,34,ink,.47)
            p.dab(x-48,99,19,42,ink,.51)
    for x in [0,160,320,480,640]:
        p.drips(x,141,138,45,.26)
        p.dab(x,138,94,8,ink,.56)
    # Long smoke plumes above the burnt ground-floor openings
    for x,y,s,t in [(78,266,52,78),(191,192,66,100),(278,158,54,94),
                    (387,193,78,132),(519,216,35,75),(606,245,44,95)]:
        p.dab(x,y,s,t,ink,.31)
    for x,z in crest:
        if z>.54 and P.random()<.86:
            p.dab((x+1)*320,z*320,23,19,ink,P.uniform(.2,.48))
            if P.random()<.67: p.fault((x+1)*320,z*320,P.uniform(25,95),P.uniform(-1.6,1.6),P.uniform(.64,1.35))
    for x in [8,176,294,491,617]:
        p.fault(x,140,104,P.uniform(-.7,.6),.92)
    for y in range(98):
        p.box(0,y,w,y+1,(62,58,51),.57*(1-y/98)**1.5)
    for x in [0,640]: p.dab(x,150,24,295,ink,.29)
    p.finish(15,11,6,21,14)

    p=Paint(outer,(188,176,152))
    w,h=p.w,p.h
    for y in range(3,h,18):
        for x in range(-int(33*(y//18%2)),w,66):
            p.box(x,y,x+66,y+18,soot,P.random()*.08)
            p.line(x,y,x,y+18,.53,ink,.23)
        p.line(0,y,w,y,.62,ink,.28)
        p.line(0,y-1,w,y-1,.54,chalk,.67)
    for i in range(13):
        x=P.randrange(w)
        p.dab(x,203,P.uniform(20,53),P.uniform(50,138),ink,P.uniform(.15,.46))
        p.drips(x,173,49,P.uniform(40,140),.16)
        p.fault(x,P.uniform(145,241),P.uniform(47,139),P.uniform(-2,2),P.uniform(.55,1.25))
    for i in range(73):
        p.box(0,i,w,i+1,soot,.62*(1-i/73)**1.45)
    p.finish(17,9,5,16,24)

    # Flayed plaster. Remnants of wallpaper and floor sockets above the dust.
    p=Paint(inside,(157,143,117))
    w,h=p.w,p.h
    for row in range(22):
        y=row*11
        for x in range(-16*(row%2),w,32):
            p.box(x,y,x+32,y+11,P.choice([(118,91,68),(174,152,124),(118,109,94)]),P.uniform(.4,1.))
            p.line(x,y,x,y+10,.7,soot,.8)
        p.line(0,y,w,y,.68,ink,.6)
    a,b,c=noise(w,h,38),noise(w,h,10),noise(w,h,2)
    for i in range(w*h):
        y,x=divmod(i,w)
        t=a[i]+b[i]*.5+c[i]*.26+.32-(max(0,y-140)/65)
        if t>0:
            k=(x%13)-6
            col=(140,144,124) if x<245 else (179,157,122)
            if abs(k)>=5 or (abs(k)<=2 and abs(y%18-9)<(3-abs(k))*1.4):
                col=scale(col,.81)
            if t<.14: col=(185,170,145)
            if t<.06: col=(96,87,68)
            p.data[i]=col
    for y in (99,176):
        p.box(0,y-3,w,y+2,ink,.75)
        p.box(0,y-1,w,y+1,silt,.74)
        p.box(0,y+3,w,y+5,ink,.77)
        for x in range(9,w,31):
            p.drips(x,y,19,31,.24)
            p.box(x-5,y-6,x+5,y+1,(26,23,20))
    for i in range(13):
        x=P.randrange(w)
        p.dab(x,190,P.uniform(20,54),P.uniform(60,149),ink,P.uniform(.18,.66))
        p.fault(x,188,100,P.uniform(-1,1),.93)
    for y in range(92): p.box(0,y,w,y+1,ink,.85*(1-y/92))
    p.finish(17,12,6,21,27)

def pattern():
    # Polychrome ironwork painted against the soiled limestone of a fallen slab.
    p=Paint(grille,(157,144,120))
    w,h=p.w,p.h
    for i in range(7):
        x=8+i*71
        p.drips(x,112,24,89,.19)
    for y,l in [(6,5),(16,2),(100,2),(110,6)]:
        p.box(0,y-l,w,y+l,green)
        p.line(0,y+l,w,y+l,1,(78,81,71))
    for i in range(6):
        x=7+i*71
        for a in (x,x+71):
            p.box(a-3,10,a+3,112,ink)
            p.box(a-6,53,a+6,61,green)
        for side in (-1,1):
            for direction in (-1,1):
                pts=[]
                for t in range(53):
                    f=t/52
                    angle=2.92+f*pi*2.4
                    r=14*(1-f*.77)
                    pts.append((x+35.5+side*(14+cos(angle)*r),58+direction*(24+sin(angle)*r*1.42)))
                p.path([(x+35.5,58)]+pts,2.27,(33,40,37))
                p.dab(*pts[-1],4,4,ink,1,.11)
        p.path([(x+5,58),(x+35,18),(x+66,58),(x+35,98),(x+5,58)],1.82,green)
        p.dab(x+35,58,7,7,green,1,.2)
    for x in [6,434]: p.box(x-4,0,x+4,h,green)
    p.finish(12,6,4,9,18)
    p=Paint(moulding,(199,187,158))
    for y,d,col in [(0,5,silt),(5,2,ink),(8,2,soot),(10,17,(94,85,70)),(28,2,soot),
                    (31,2,(164,151,126)),(35,4,(105,96,77)),(41,2,chalk)]:
        p.box(0,y,440,y+d,col)
    for x in range(2,440,20):
        p.box(x,12,x+13,27,(185,171,141))
        p.box(x+11,12,x+13,27,silt)
        p.box(x,25,x+13,27,chalk)
    for x in (27,181,245,401): p.fault(x,48,46,-.65,.96)
    p.finish(16,9,5,13,7)

    p=Paint(black,(24,24,22))
    p.finish(6,4,2)
    p=Paint(iron,(48,55,51))
    p.box(4,0,7,140,(83,84,72))
    p.box(11,0,14,140,ink)
    p.box(31,0,35,140,ink)
    p.finish(12,11,7,4,14)
    p=Paint(glass,(25,26,26))
    for y in range(4,133,43):
        for x in (5,58):
            p.box(x,y,x+47,y+42,P.choice([(55,64,69),(46,52,56),(51,59,60)]))
            p.poly([(x,y),(x+47,y+30),(x+47,y+42),(x+18,y+42),(x,y+26)],(89,98,100),.37)
            p.box(x,y,x+47,y+2,(83,88,79))
            p.box(x,y+39,x+47,y+41,ink)
            if P.random()<.89:
                p.poly([(x+2,y+2),(x+2,y+34),(x+12,y+25),(x+21,y+39),(x+29,y+16),
                        (x+44,y+31),(x+38,y+6),(x+27,y+2)],(15,15,14))
                p.line(x+21,y+39,x+37,y+6,.6,(111,118,116),.75)
    for x in [0,52,104]:
        p.box(x,0,x+6,136,(95,90,74))
        p.box(x,0,x+2,136,(63,60,52))
    for y in [0,45,88,132]: p.box(0,y,110,y+3,(96,91,74))
    p.finish(7,5,3,9,11)
    p=Paint(door,(35,42,41))
    for x in [5,69]:
        p.box(x,4,x+58,114,(58,68,62))
        for y in [8,28]:
            hi=25 if y==8 else 109
            p.box(x+4,y,x+53,hi,ink)
            p.box(x+7,y+2,x+50,hi-2,(47,53,55))
            p.box(x+6,y,x+51,y+1,(105,99,84))
        p.box(x+8,11,x+49,22,(67,76,68))
        for y in (54,81):
            p.box(x+6,y,x+52,y+3,(84,87,75))
        p.box(x+27,29,x+30,107,(84,87,75))
    for x in [13,77]:
        for y in [32,58,85]:
            if P.random()<.77:
                p.poly([(x,y),(x+40,y),(x+40,y+16),(x+27,y+6),(x+13,y+22),(x+9,y+11),(x,y+19)],(17,17,16))
    p.box(0,118,132,155,(26,30,31))
    p.box(0,113,132,117,(81,86,77))
    for x in range(-86,221,38):
        p.line(66,118,x,155,1.5,(84,85,73))
    p.finish(10,6,4,13,17)
    p=Paint(shutter,(72,87,80))
    p.box(3,4,47,132,ink)
    for y in range(6,130,6):
        p.box(6,y,44,y+4,(78,95,87))
        p.box(6,y+3,44,y+4,(118,124,104))
    for y in (6,61,121):
        p.box(2,y,48,y+9,(62,77,70))
        p.box(2,y,48,y+2,(47,52,45))
    p.finish(16,12,6,14,19)
    # Zinc with a folded standing seam every 0.08 tiles.
    p=Paint(zinc,(124,132,139))
    for x in range(1,228,32):
        p.box(x,0,x+32,142,ink,P.uniform(0,.19))
        p.drips(x,142,16,127,.16)
        p.box(x-3,0,x+1,142,(54,61,65))
        p.box(x+1,0,x+3,142,(151,155,150))
        p.box(x+3,0,x+5,142,(92,99,103))
    for x,y in [(35,129),(31,105),(50,126),(218,58),(207,22)]:
        p.dab(x,y,54,66,(28,27,26),.56)
    p.finish(11,6,4,18,21)
    for r,col in zip(wood,[(57,48,40),(92,73,55),(129,119,100),(45,43,39)]):
        p=Paint(r,col)
        for i in range(56):
            x,y=P.uniform(-50,130),P.uniform(0,p.h)
            p.line(x,y,x+P.uniform(12,104),y+P.uniform(-1.2,1.2),P.uniform(.24,1),
                   P.choice([(20,18,16),ink,(151,130,97)]),P.uniform(.1,.46))
        for x in (1,126):
            p.dab(x,13,26,36,ink,.41)
            p.dab(x,16,4,4,ink,.74)
        p.finish(11,6,5,0,18)

def fragments():
    for i,(r,col) in enumerate(zip(ashlar,[(192,179,153),(145,134,114),(120,104,83),(103,99,90)])):
        p=Paint(r,col)
        for j in range(65):
            x,y=P.uniform(0,134),P.uniform(0,120)
            p.dab(x,y,P.uniform(.5,6),P.uniform(.5,4),ink,P.uniform(.06,.33))
        p.dab(10,119,110,77,ink,.22)
        if i>0: p.fault(P.randint(5,118),125,P.randint(38,110),-.84,1.31)
        p.finish(21,11,10,6,31)
    for r,count in [(cap,253),(heap,3900)]:
        p=Paint(r,(96,85,69) if r==cap else (84,77,68))
        w,h=p.w,p.h
        if r==cap:
            p.box(0,2,w,11,(146,133,110))
            p.box(0,36,w,47,(170,156,132))
            for a in [0,37]:
                for i in range(0,440,39):
                    p.line(i,a,i+2,a+10,1.0,soot)
        # Paint a field of broken stone flakes. Two tone planes are separated
        # by a fracture ridge and dark occlusion along their lower margins.
        for i in range(count):
            x=P.uniform(0,w)
            y=P.uniform(9,38) if r==cap else P.uniform(0,h)
            l=P.uniform(3,16)*(1.05-i/count*.62)
            if r==cap: l*=.73
            a=P.uniform(-pi,pi)
            b=l*P.uniform(.27,.89)
            def at(u,v):
                return (x+cos(a)*l*u-sin(a)*b*v,y+sin(a)*l*u+cos(a)*b*v)
            pts=[at(-1,-.7),at(.74,-1),at(1,.54),at(.16,1),at(-.86,.61)]
            col=P.choice([(105,96,84),(139,127,108),(158,147,128),(128,116,93),
                          (80,76,66),(91,85,75),(124,104,84),(66,59,51)])
            p.dab(x+1,y-2,l*1.3,l*1.15,ink,.72)
            p.poly([(a+1,b-2) for a,b in pts],ink,.68)
            p.poly(pts,col)
            p.poly(pts[2:],scale(col,P.uniform(.58,.9)))
            if i%4==0: p.line(*pts[0],*pts[1],.53,silt,.83)
        if r==heap:
            # Soot pockets, shadowing at the foot of the wall and underneath
            # the raised pieces. World space projection matches the heap UVs.
            for x,y,l in ((-.62,.57,.3),(.55,.61,.44),(-.21,-.19,.25),(.2,-.73,.25)):
                p.dab((1+x)*283,(1+y)*283,l*283,l*220,ink,.57)
            for a in range(0,566,39):
                for x,y,rx,ry in [(a,529,94,49),(34,a,51,95),(532,a,55,95)]:
                    p.dab(x,y,rx,ry,ink,.37)
            for x,y,rx,ry,strength in contacts:
                p.dab((x+1)*283,(y+1)*283,rx*302,ry*302,ink,strength)
        p.finish(19,12,10,0,17)

def make_atlas():
    global atlas
    atlas=[(84,78,67)]*(N*N)
    masonry()
    pattern()
    fragments()
    im=bpy.data.images.new("Paris • limestone and ash",width=N,height=N,alpha=False,float_buffer=False)
    im.colorspace_settings.name="sRGB"
    buf=array('f')
    for r,g,b in atlas:
        buf.extend((r/255.,g/255.,b/255.,1.))
    im.pixels.foreach_set(buf)
    im.update()
    del atlas
    return im

# Mesh drafting. UVs are supplied per corner in atlas pixels. All stones,
# boards, flashings etc. are capped, including buried and rear faces.
G=random.Random(1914)
contacts=[]
class Part:
    def __init__(self,name):
        self.name=name
        self.faces=[]
        self.count=0
    def face(self,pts,tex,mat="Stone",reverse=False):
        pts = list(pts)
        st = quad(tex) if isinstance(tex,tuple) else list(tex)
        assert len(pts)==len(st)
        if reverse:
            pts.reverse()
            st.reverse()
        self.faces.append((pts,st,mat))
        self.count+=len(pts)-2
    def instantiate(self,parent,mats):
        xyz=[]
        polys=[]
        lookup={}
        for pts,st,m in self.faces:
            poly=[]
            for q in pts:
                k=tuple(round(v,7) for v in q)
                if k not in lookup:
                    lookup[k]=len(xyz)
                    xyz.append(k)
                poly.append(lookup[k])
            polys.append(poly)
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(xyz,[],polys)
        mesh.update()
        ob=bpy.data.objects.new(self.name,mesh)
        bpy.context.collection.objects.link(ob)
        ob.parent=parent
        for m in mats.values(): mesh.materials.append(m)
        layer=mesh.uv_layers.new(name="UVMap")
        for f,(_,st,m) in zip(mesh.polygons,self.faces):
            f.material_index=MATS.index(m)
            for i,(s,t) in zip(f.loop_indices,st):
                layer.data[i].uv=(s/N,t/N)
        mesh.update()
        assert not mesh.validate(verbose=True)
        return ob

W=Part("Walls")
D=Part("Debris")
def rot(a):
    return Euler(a,'XYZ').to_matrix()

def box(obj,pos,dims,tex,mat="Stone",angles=(0,0,0),edge=None,broad=None):
    c=V(pos)
    R=rot(angles) if isinstance(angles,tuple) else angles
    a,b,h=[R.col[i]*(d*.5) for i,d in enumerate(dims)]
    ring=[c-a-b,c+a-b,c+a+b,c-a+b]
    edge=edge or tex
    obj.face([p-h for p in ring],broad or tex,mat,True)
    obj.face([p+h for p in ring],broad or tex,mat)
    for j in range(4):
        p,q=ring[j],ring[(j+1)%4]
        obj.face([p-h,q-h,q+h,p+h],edge if j%2 else tex,mat)

def tess(rings):
    return geometry.tessellate_polygon([[V(p) for p in ring] for ring in rings])

def sign2(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

def shell(obj,rings,place,tex0,tex1,edge_uv,flip=False,mat="Stone"):
    """Extrusion of a boundary with any holes. Exterior is CCW in local 2D.
    flip means the placement transform reverses the coordinate orientation."""
    allpts=sum(rings,[])
    for i,j,k in tess(rings):
        pts=[allpts[n] for n in (i,j,k)]
        sign=sign2(*pts)
        if abs(sign)<1.e-10: continue
        for side,func in enumerate([tex0,tex1]):
            obj.face([place(a,b,side) for a,b in pts],
                     [func(a,b) for a,b in pts],mat,(sign<0)^(side==0)^flip)
    for ring in rings:
        for i,a in enumerate(ring):
            b=ring[(i+1)%len(ring)]
            obj.face([place(*a,0),place(*b,0),place(*b,1),place(*a,1)],
                     edge_uv(a,b,i),mat,flip)

def plate(obj,shape,pos,h,angles,tex,edge,mat="Stone"):
    c=V(pos)
    R=rot(angles)
    xmin,ymin=map(min,zip(*shape))
    xmax,ymax=map(max,zip(*shape))
    def project(x,y): return uv(tex,(x-xmin)/(xmax-xmin),(y-ymin)/(ymax-ymin))
    shell(obj,[shape],lambda x,y,s:c+R@V((x,y,h*(s-.5))),
          project,project,lambda a,b,i:edge,mat=mat)

def profile(obj,pts,x0,x1,tex,angles=(0,0,0),pos=(0,0,0),side=None):
    # Extrude the moulding section defined in depth and height along X.
    R=rot(angles)
    c=V(pos)
    lo=min(y for x,y in pts)
    hi=max(y for x,y in pts)
    def band(a,b,i):
        if abs(a[1]-b[1])<.00001: return side or ashlar[0]
        return [uv(tex,s,(p[1]-lo)/(hi-lo)) for p,s in ((a,0),(b,0),(b,1),(a,1))]
    def ends(a,b): return uv(ashlar[1],.5+a*.8,(b-lo)/(hi-lo))
    shell(obj,[pts],lambda a,b,s:c+R@V(((x0,x1)[s],a,b)),ends,ends,band)

def live_wall(line,kind):
    a=line[0][0]
    b=line[-1][0]
    inner=lambda x,z:uv(inside,(x+1)*.5,z)
    outerwall=lambda x,z:uv(outer,(x+1)*.5,z)
    flip=True
    holes=[]
    edge=[(a,0)]
    if kind=="street":
        def point(x,z,s): return (x,(-.92,-.81)[s],z)
        def uv0(x,z): return (4+(1+x)*320,4+z*320)
        uv1=inner
        for x in BAYS:
            edge.append((x-.17,0))
            for n in range(-4,5):
                edge.append((x+.17*n/4,.396-.086*(n/4)**2))
            edge.append((x+.17,0))
        holes=[[(-.85,.50),(-.85,.75),(-.65,.75),(-.65,.50)]]
    elif kind=="back":
        def point(x,z,s): return (x,(.89,1.)[s],z)
        uv0,uv1=inner,outerwall
    else:
        flip=False
        if kind=="left":
            def point(y,z,s): return ((-1.,-.895)[s],y,z)
            uv0,uv1=outerwall,inner
        else:
            def point(y,z,s): return ((.895,1.)[s],y,z)
            uv0=lambda x,z:inner(-x,z)
            uv1=lambda x,z:outerwall(-x,z)
    edge += [(b,0)] + line[::-1]
    def returned(p,q,i):
        x,z=p
        u,v=q
        if abs(x-u)<1.e-7 and abs(x)>.999:
            # Plain terminal quoins on the common party plane.
            return [outerwall(s,t) for s,t in ((-.985,z),(-.985,v),(-.875,v),(-.875,z))]
        if (kind=="street" and max(z,v)<=.5) or min(z,v)<.501 and abs(x)<.89:
            return crop(ashlar[2],.08,.08,.92,.94)
        if z==0 or v==0: return ashlar[2]
        delta=hypot(u-x,z-v)
        t=G.uniform(.01,.975-.48*delta)
        return crop(cap,t,.03,t+.48*delta,.97)
    shell(W,[edge]+holes,point,uv0,uv1,returned,flip)

def facade():
    for pts,tag in [(crest,"street"),(left,"left"),(right,"right"),(back,"back")]:
        live_wall(pts,tag)
    print("wall shells",W.count)
    # Continuous bed mould with two weathered steps at the shared datums.
    profile(W,[(-.938,.44),(-.919,.44),(-.919,.47),(-.95,.47),
               (-.95,.457),(-.943,.456)],-1,1,crop(moulding,0,.57,1,1))
    for x,l in [(-.96,.08),(-.5,.16),(0,.16),(.5,.16),(.96,.08)]:
        box(W,(x,-.93,.02),(l,.026,.04),ashlar[1])
    for x,z in ((-.98,.867),(.98,.766)):
        for a,b in [(.04,.44),(.47,z)]:
            box(W,(x,-.927,(a+b)*.5),(.04,.016,b-a),
                crop(front,(x+.98)*.5,a*320/310,(x+1.02)*.5,b*320/310),
                edge=ashlar[1],broad=ashlar[1])
    for x in BAYS:
        box(W,(x,-.93875,.49),(.266,.0375,.020),crop(moulding,0,.62,.46,1),
            edge=ashlar[1],broad=ashlar[0])
    # Surviving recessed French window and dislocated folding louvres.
    box(W,(-.75,-.884,.625),(.201,.012,.251),glass,"Dark",edge=black,broad=black)
    box(W,(-.75,-.934,.768),(.278,.041,.024),crop(moulding,0,.07,.46,1),
        edge=ashlar[1],broad=ashlar[0])
    box(W,(-.906,-.93,.621),(.091,.016,.244),shutter,"Trim",(0,0,.079),iron,iron)
    box(W,(-.59,-.945,.612),(.089,.014,.251),shutter,"Trim",(.078,-.084,-.24),iron,iron)
    # A pair of scorched casement stiles on the torn edges.
    for x,z,lean in [(-.341,.569,.07),(.162,.618,-.07),(.837,.66,.11)]:
        box(W,(x,-.881,(z+.50)*.5),(.013,.022,z-.488),wood[0],"Trim",(0,lean,0))
    box(W,(.75,-.883,.535),(.205,.018,.071),crop(glass,0,0,1,.295),"Dark",edge=black,broad=black)
    box(W,(.915,-.944,.622),(.093,.019,.245),shutter,"Trim",(-.127,.12,-.15),iron,iron)
    # A surviving shop door sits in the left arch. The other bays are open.
    box(W,(-.75,-.872,.199),(.342,.02,.398),door,"Trim",edge=iron,broad=iron)
    for j,(z,tilt) in enumerate(((.167,-.29),(.228,.221))):
        box(W,(-.75,-.89-.013*j,z),(.343,.014,.037),wood[2],"Trim",(0,tilt,0))
    for x in (-.25,.75):
        for s in (-1,1):
            box(W,(x+s*.162,-.897,.17),(.016,.023,.34),iron,"Iron")
        box(W,(x,-.898,.31),(.33,.025,.017),iron,"Iron")
    # Broken board crossing the right-hand opening
    box(W,(.742,-.927,.214),(.393,.022,.043),wood[1],"Trim",(0,-.374,0))
    print("walls with finishes",W.count)

# Irregular triangulated rubble fill. Sample the actual triangles underneath
# each loose piece rather than placing stones on an independent height field.
terrain=[]
def floorz(x,y):
    for a,b,c in terrain:
        if y<min(a.y,b.y,c.y)-1e-6 or y>max(a.y,b.y,c.y)+1e-6: continue
        k=sign2(a,b,c)
        t=sign2(a,b,(x,y))/k
        v=sign2(a,(x,y),c)/k
        if min(t,v,1-t-v)>-1.e-5: return a.z+(b.z-a.z)*v+(c.z-a.z)*t
    raise ValueError((x,y))
def fill():
    # From the four thresholds to a broad, asymmetrical crest.
    xs=[-.912,-.72,-.51,-.26,.0,.21,.46,.68,.912]
    rows=[
        (-.815,[.114,.141,.141,.163,.143,.195,.137,.104,.078]),
        (-.65,[.15,.19,.26,.297,.228,.282,.266,.194,.139]),
        (-.43,[.265,.308,.349,.416,.36,.384,.35,.299,.231]),
        (-.21,[.31,.425,.434,.501,.459,.489,.488,.4,.324]),
        (.026,[.359,.435,.539,.55,.489,.47,.467,.442,.39]),
        (.253,[.284,.419,.504,.498,.419,.487,.52,.407,.28]),
        (.49,[.212,.345,.382,.412,.38,.41,.431,.331,.237]),
        (.724,[.185,.242,.304,.295,.353,.266,.341,.304,.204]),
        (.907,[.169,.199,.208,.185,.246,.184,.203,.17,.155])]
    verts=[]
    for j,(y,zs) in enumerate(rows):
        verts.append([V((x+(G.uniform(-.04,.04) if 0<i<8 else 0),
                         y+(G.uniform(-.04,.04) if 0<j<8 else 0),z))
                      for i,(x,z) in enumerate(zip(xs,zs))])
    def upper(a,b,c):
        terrain.append((a,b,c))
        D.face([a,b,c],[uv(heap,(v.x+1)/2,(v.y+1)/2) for v in [a,b,c]])
    for j in range(8):
        for i in range(8):
            a,b,c,d=verts[j][i],verts[j][i+1],verts[j+1][i+1],verts[j+1][i]
            if G.random()<.5: upper(a,b,c); upper(a,c,d)
            else: upper(a,b,d); upper(b,c,d)
    outline=verts[0]+[r[-1] for r in verts[1:-1]]+verts[-1][::-1]+[r[0] for r in verts[1:-1][::-1]]
    def bottom(p):return V((p.x,p.y,0))
    # Each edge ends in just two vertices at ground level. Share these
    # edges with the bottom plate, even where they are hidden by stone.
    loop=outline+[outline[0]]
    for k in range(0,32,8):
        side=loop[k:k+9]
        pts=[bottom(side[0]),bottom(side[-1])]+side[::-1]
        axis=0 if k%16==0 else 1
        outline2d=[(p[axis],p.z) for p in pts]
        for i,j,l in tess([outline2d]):
            tri=[i,j,l]
            if sign2(*(outline2d[q] for q in tri))*(outline2d[1][0]-outline2d[0][0])<0:
                tri.reverse()
            D.face([pts[q] for q in tri],quad(black)[:3],"Dark")
    D.face([(-.912,-.815,0),(.912,-.815,0),(.912,.907,0),(-.912,.907,0)],black,"Dark",True)
    # Scree fans. A closed wedge through each arch, flush with the street.
    for j,x in enumerate(BAYS):
        fans=[
            [(-.163,-.953),(-.071,-.976),(.063,-1),(.169,-.967)],
            [(-.207,-.988),(-.084,-1),(.045,-.985),(.182,-.955)],
            [(-.18,-.967),(-.05,-.994),(.09,-1),(.211,-.985)],
            [(-.173,-.981),(-.075,-1),(.035,-.969),(.145,-.947)]]
        depths=[(.035,.095,.131,.079),(.178,.274,.212,.082),
                (.151,.193,.314,.172),(.112,.196,.115,.063)]
        lip=[V((x+q,y,0)) for q,y in fans[j]]
        ridge=[V((x+q,-.794,z)) for q,z in zip((-.173,-.06,.076,.173),depths[j])]
        for i in range(3):
            a,b,c,d=lip[i],lip[i+1],ridge[i+1],ridge[i]
            upper(a,b,d)
            upper(b,c,d)
            D.face([bottom(c),bottom(d),d,c],ashlar[3])
            D.face([a,b,bottom(c),bottom(d)],black,"Dark",True)
        for i in [0,-1]:
            D.face([lip[i],bottom(ridge[i]),ridge[i]],quad(ashlar[3])[:3],"Stone",i==0)
    print('fill',D.count)

def spot(x,y,l,w,strength=.68):
    contacts.append((x,y,l,w,strength))

def shadow(x,y,l,w,a):
    for i in range(-3,4):
        t=i*l/7.
        spot(x+cos(a)*t,y+sin(a)*t,w*.81,w*.88,.42)

def beam(x,y,z,l,w,h,az,pitch,roll,t=0,broken=True):
    # Exposed splintered tenons of charred oak joists
    if broken:
        shape=[(-l*.5,-w*.5),(l*.48,-w*.5),(l*.39,-w*.08),(l*.515,w*.16),
               (l*.465,w*.5),(-l*.49,w*.5)]
        plate(D,shape,(x,y,z),h,(roll,pitch,az),wood[t],wood[t],"Trim")
    else:
        box(D,(x,y,z),(l,w,h),wood[t],"Trim",(roll,pitch,az),wood[3],wood[t])
    shadow(x,y,l,w*1.45,az)

def flashing(x,y,z,length,width,angles,strip,tex):
    # A solid, folded ribbon of zinc, with a torn, skew edge to each fold.
    R=rot(angles)
    rings=[]
    for i,(dx,dy,dz,twist) in enumerate(strip):
        q=V((x,y,z))+R@V(((dx-.5)*length,dy*width,dz))
        a=R@V((G.uniform(-.014,.014),width*.5,twist))
        t=R.col[2]*.004
        rings.append([q-a-t,q+a-t,q+a+t,q-a+t])
    D.face(rings[0],ashlar[3],"Zinc",True)
    D.face(rings[-1],ashlar[3],"Zinc")
    for j,(one,two) in enumerate(zip(rings,rings[1:])):
        a,b=strip[j][0],strip[j+1][0]
        for i in range(4):
            k=(i+1)%4
            D.face([one[i],one[k],two[k],two[i]],
                   [uv(tex,s,t) for s,t in [(a,0),(a,1),(b,1),(b,0)]] if i%2==0 else iron,
                   "Zinc")
    shadow(x,y,length,width*.61,angles[-1])

def ironwork():
    # A bent balcony front crushed against part of its own balcony slab.
    # Each bend is a closed thin panel, carrying a different part of the scroll.
    pivot=V((.057,-.242,.519))
    def segment(pos,a,b,l,uv0,uv1):
        R=rot((a,b[0],b[1]))
        def piece(x,y,z,dims,tex,mat):
            box(D,pos+R@V((x,y,z)),dims,tex,mat,R,iron,iron)
        piece(l/2,0,0,(l,.007,.117),crop(grille,uv0,0,uv1,1),"Iron")
        piece(l/2,0,.059,(l+.011,.019,.015),iron,"Iron")
        piece(l/2,0,-.055,(l+.014,.016,.013),iron,"Iron")
        piece(.004,0,0,(.015,.016,.129),iron,"Iron")
        return pos+R.col[0]*l
    box(D,(.036,-.242,.466),(.622,.156,.059),ashlar[1],"Stone",(.23,-.095,.218))
    start=pivot-V((.309,.047,.011))
    end=segment(start,-.89,(-.134,.20),.382,0,.6666)
    end=segment(end,-.69,(.176,-.219),.189,.6666,1)
    box(D,end,(.017,.02,.136),iron,"Iron",(-.68,.176,-.22))
    box(D,end+V((.042,.029,.028)),(.109,.014,.013),iron,"Iron",(0,.32,-.28))
    shadow(.05,-.24,.56,.123,.21)

def wreckage():
    # Broad horizontal remains of floor slabs. Their fracture surfaces are
    # darker and coarser than the dressed sides of the limestone.
    slabs=[
        (-.533,-.248,.417,.48,.335,(.34,-.14,-.32),1),
        (.536,-.056,.425,.482,.329,(.28,.33,.68),0),
        (-.033,.474,.398,.564,.243,(-.32,.2,.15),1),
        (.39,.56,.365,.404,.314,(-.29,.35,.68),3),
        (-.52,.52,.345,.517,.246,(-.57,-.24,-.51),2),
        (-.055,-.548,.341,.363,.201,(.49,-.34,-.19),2)]
    for j,(x,y,z,w,h,r,t) in enumerate(slabs):
        border=[(-.49,-.48),(.29,-.5),(.49,-.24),(.33,-.01),(.464,.17),
                (.43,.46),(-.2,.5),(-.501,.23)]
        plate(D,[(u*w,v*h) for u,v in border],(x,y,z),.05 if j<3 else .042,r,
              ashlar[t],crop(cap,.17,.08,.77,.95))
        shadow(x,y,w,h*.68,r[2])
    # Broken beams, partly buried. The last three still have one end in the
    # joist holes at the rear wall.
    for args in [
        (-.095,.175,.534,1.13,.074,.062,-.90,.06,.18,0),
        (-.525,-.018,.481,.965,.062,.057,1.18,-.295,.03,3),
        (-.508,-.437,.365,.64,.053,.045,-.768,.275,.21,1),
        (.523,.087,.465,.937,.058,.061,1.317,.149,-.19,0),
        (.088,.492,.431,.778,.052,.057,-.63,-.152,.07,3),
        (.59,-.391,.339,.638,.068,.074,.94,-.51,-.14,0),
        (-.245,-.603,.31,.523,.029,.026,.59,-.38,-.45,2,False),
        (-.38,.659,.421,.555,.055,.065,-1.62,.161,.07,0),
        (-.246,.735,.44,.348,.05,.059,-1.59,.126,.08,3),
        (.587,.741,.386,.438,.06,.062,-1.89,.325,.09,1)]:
        beam(*args)
    flashing(.404,.327,.508,.55,.343,(-.36,.22,-.29),
             [(0,.06,-.031,.036),(.17,-.02,.016,.007),(.35,-.06,.037,-.016),(.54,-.07,-.02,.006),
              (.81,-.08,.006,.035),(1,-.04,.08,.007)],zinc)
    flashing(-.49,.533,.416,.32,.224,(-.53,-.12,.59),
             [(0,.015,.09,.015),(.26,.04,.006,.025),(.56,0,-.041,-.01),(1,.12,.022,-.042)],
             crop(zinc,0,0,.57,1))
    # A carved cornice torn off as one heavy piece. Dentils are in the atlas.
    profile(D,[(-.038,-.055),(.063,-.055),(.063,.055),(-.068,.055),
               (-.068,.029),(-.054,.029),(-.047,.012),(-.047,-.018),
               (-.039,-.023)],-.318,.318,moulding,(-.82,-.085,.843),(-.422,.098,.557))
    shadow(-.422,.098,.62,.147,.843)
    ironwork()
    print('architectural fragments + fill', D.count)

def chunk(x,y,z,l,w,h,yaw,pitch,roll,t,kind):
    R=rot((roll,pitch,yaw))
    c=V((x,y,z))
    stone=ashlar[t]
    wall=ashlar[min(3,t+1)]
    def v(a,b,d): return c+R@V((l*a,w*b,h*d))
    if kind==0:
        # A broken corner of a stone voussoir.
        ring=[v(-.52,-.46,-.41),v(.49,-.39,-.5),v(.21,.57,-.51)]
        top=[v(-.45,-.397,.27),v(.57,-.39,.49),v(.15,.435,.53)]
    else:
        ring=[v(-.45,-.43,-.5),v(.5,-.5,-.46),v(.46,.44,-.5),v(-.46,.54,-.5)]
        top=[v(-.51,-.5,.47),v(.46,-.52,.313),v(.43,.52,.53),v(-.37,.48,.45)]
    n=len(ring)
    D.face(ring,quad(wall)[:n],"Stone",True)
    D.face(top,quad(stone)[:n])
    for i in range(n):
        j=(i+1)%n
        D.face([ring[i],ring[j],top[j],top[i]],stone if i%2==0 else wall)
    spot(x,y,.65*max(l,w),.62*max(l,w),.66)

def scatter():
    # Arrange masonry at both scales. The fallen metalwork is left readable.
    taken=[]
    def rect(x,y,a,b,l,w,r):
        u,v=x-a,y-b
        return abs(u*cos(r)+v*sin(r))<l/2 and abs(v*cos(r)-u*sin(r))<w/2
    falls=[
        [(-.064,-.943,.034),(.035,-.907,.05),(.067,-.966,.04)],
        [(-.141,-.92,.074),(-.097,-.966,.04),(-.053,-.90,.116),(.076,-.937,.059),(.116,-.882,.07)],
        [(-.14,-.923,.047),(-.085,-.954,.048),(.018,-.925,.085),(.084,-.86,.093),(.128,-.95,.073)],
        [(-.105,-.954,.043),(-.056,-.896,.075),(.027,-.942,.052)]]
    for i,layout in enumerate(falls):
        for j,(offset,y,l) in enumerate(layout):
            x=BAYS[i]+offset
            z=floorz(x,y)+.003
            chunk(x,y,max(z,l*.69),l,l*.78,l*.63,G.uniform(-.98,.98),G.uniform(-.43,.43),
                  G.uniform(.42,1.03),G.choice((0,1,1,2,3)),(j+i)%2)
    tries=0
    while W.count+D.count+12<=2998 and tries<2000:
        tries+=1
        x=G.uniform(-.864,.864)
        y=G.uniform(-.759,.856)
        if (rect(x,y,.41,.33,.44,.32,-.29) or rect(x,y,-.422,.098,.662,.167,.843)
          or rect(x,y,.057,-.24,.64,.15,.155) or rect(x,y,-.49,.53,.311,.207,.59)): continue
        l=G.uniform(.121,.237) if len(taken)<27 else G.uniform(.042,.134)
        if any(hypot(x-a,y-b)<.39*(l+m) for a,b,m in taken): continue
        taken.append((x,y,l))
        z=floorz(x,y)
        h=l*G.uniform(.4,.79)
        kind=G.choice([0,0,1,1,1])
        dz=G.uniform(-.08,.27)*h
        if l>.145 and y<.1: dz+=.021
        chunk(x,y,z+dz,l,l*G.uniform(.56,.98),h,G.uniform(-pi,pi),G.uniform(-.71,.71),
              G.uniform(-.57,.52),G.choice([0,0,0,1,1,2,3]),kind)
    print("loose pieces",len(taken)+16,"total tris",W.count+D.count)

def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def share_texture():
    """Blender 5.3 can emit a duplicate sampler/source pair per material.
    Unify the five equivalent texture references without touching the BIN
    chunk, including the original JPEG, geometry and UV coordinates.
    """
    glb=OUT.read_bytes()
    old_size=struct.unpack_from('<I',glb,12)[0]
    doc=json.loads(glb[20:20+old_size])
    refs=doc['textures']
    assert all(item==refs[0] for item in refs)
    if len(refs)==1:
        return
    for material in doc['materials']:
        material['pbrMetallicRoughness']['baseColorTexture']['index']=0
    doc['textures']=refs[:1]
    payload=json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    payload+=b' '*(-len(payload)%4)
    binary=glb[20+old_size:]
    header=struct.pack('<4sIII4s',b'glTF',2,20+len(payload)+len(binary),len(payload),b'JSON')
    OUT.write_bytes(header+payload+binary)

def build():
    clean()
    facade()
    fill()
    wreckage()
    scatter()
    assert W.count+D.count<=3000
    print('Painting atlas...',flush=True)
    im=make_atlas()
    mats={}
    for name in MATS:
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        m.use_backface_culling=True
        shader=m.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Roughness"].default_value=.9
        shader.inputs["Metallic"].default_value=0.
        img=m.node_tree.nodes.new("ShaderNodeTexImage")
        img.image=im
        img.location=(-360,240)
        m.node_tree.links.new(img.outputs["Color"],shader.inputs["Base Color"])
        mats[name]=m
    root=bpy.data.objects.new(ROOT,None)
    bpy.context.collection.objects.link(root)
    root.empty_display_size=.16
    for p in W,D:
        ob=p.instantiate(root,mats)
        if p is D:
            # Loose material settles most at the highest part of the heap.
            for v in ob.data.vertices:
                v.co.z-=.17*max(0.,v.co.z-.4)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(OUT),export_format='GLB',export_yup=True,
        export_apply=True,export_keep_originals=False,export_materials='EXPORT',
        export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
        export_cameras=False,export_lights=False,export_animations=False,export_texcoords=True,
        export_normals=True,export_tangents=False,export_extras=False,export_skins=False)
    share_texture()
    print('Export complete',OUT,flush=True)

def verify():
    clean()
    raw=OUT.read_bytes()
    magic,version,total,n,typ=struct.unpack_from('<4sIII4s',raw)
    assert magic==b'glTF' and version==2 and total==len(raw)<1500000 and typ==b'JSON'
    doc=json.loads(raw[20:20+n])
    assert not (doc.get('animations') or doc.get('cameras') or doc.get('extensions',{}).get('KHR_lights_punctual'))
    print("GLB image descriptors",doc['images'],flush=True)
    assert len(doc['images'])==len(doc['textures'])==1
    for image in doc['images']:
        assert image.get('mimeType')=='image/jpeg' and 'bufferView' in image and 'uri' not in image
        view=doc['bufferViews'][image['bufferView']]
        loc=28+n+view.get('byteOffset',0)
        assert raw[loc:loc+2]==b'\xff\xd8'
    for m in doc['materials']:
        p=m['pbrMetallicRoughness']
        assert doc['textures'][p['baseColorTexture']['index']]['source']==0
        assert .85<=p['roughnessFactor']<=.95 and p['metallicFactor']==0
        assert not ('normalTexture' in m or 'metallicRoughnessTexture' in p)
    assert len(doc['nodes'])==3
    assert set(node['name'] for node in doc['nodes'])=={ROOT,'Walls','Debris'}
    root=next(n for n in doc['nodes'] if n['name']==ROOT)
    assert all(k not in root for k in ('translation','rotation','scale','matrix','mesh'))
    bpy.ops.import_scene.gltf(filepath=str(OUT),import_pack_images=True)
    bpy.context.view_layer.update()
    scene=bpy.context.scene
    report=[]
    coords={}
    tris=0
    for ob in sorted(scene.objects,key=lambda ob: (ob.type,ob.name)):
        if ob.type=='EMPTY':
            assert ob.name==ROOT and ob.parent is None
            nt=0
        else:
            assert ob.type=='MESH' and ob.parent and ob.parent.name==ROOT
            ob.data.calc_loop_triangles()
            nt=len(ob.data.loop_triangles)
            assert len(ob.data.uv_layers)==1
            coords[ob.name]=[ob.matrix_world@v.co for v in ob.data.vertices]
            # Ignore vertex splits at UV seams and hard normals. Each edge
            # must have a returning directed edge on the adjoining face.
            paths=Counter()
            for tri in ob.data.loop_triangles:
                pp=[tuple(coords[ob.name][v]) for v in tri.vertices]
                paths.update(zip(pp,pp[1:]+pp[:1]))
            assert all(paths[b,a]==n for (a,b),n in paths.items()),ob.name
        report.append((ob.name,ob.parent.name if ob.parent else 'none',nt))
        tris+=nt
    assert tris<=3000
    assert tris==sum(doc['accessors'][p['indices']]['count']//3 for mesh in doc['meshes'] for p in mesh['primitives'])
    def bounds(pts):
        return [(min(p[i] for p in pts),max(p[i] for p in pts)) for i in range(3)]
    limits=bounds(coords['Walls']+coords['Debris'])
    names=sorted(m.name for m in bpy.data.materials)
    print('Re-import in Blender',bpy.app.version_string)
    print("Object, parent, triangles",report)
    print('Triangles',tris,'world bounds (XYZ)',limits,'bytes',total)
    print("Materials",names,flush=True)
    assert names==sorted(MATS)
    assert all(abs(v-sign)<1.e-5 for pair in limits[:2] for v,sign in zip(pair,[-1,1]))
    assert abs(limits[2][0])<1e-6 and .9<=limits[2][1]<=1
    assert len({im.name for im in bpy.data.images if im.type=='IMAGE' and tuple(im.size)==(1024,1024)})==1
    for side in [-1,1]:
        wall=[p for p in coords['Walls'] if abs(p.x-side)<1e-5]
        assert .9<=max(p.z for p in wall)<=1.
        for y,z in [(-.92,0.),(-.81,0),(.89,0),(1.,0),(-.938,.44),(-.95,.47)]:
            assert any(abs(p.y-y)<1e-5 and abs(p.z-z)<1e-5 for p in wall)
        print("Party wall",side,"extents",bounds(wall),"string course OK")
    for x in BAYS:
        for a in (-.17,.17):
            assert any(abs(p.x-x-a)<1.e-5 and abs(p.y+.92)<1.e-5 and abs(p.z-.31)<1.e-5 for p in coords["Walls"])
        assert any(abs(p.x-x)<.17 and abs(p.y+1)<1e-5 and abs(p.z)<1e-5 for p in coords['Debris'])
    lines=['# Paris · facade-2-ruin','',
        f'Checked in a clean Blender {bpy.app.version_string} process by importing `{OUT.name}`.','',
        '| GLB object | Parent | Triangles |','| --- | --- | ---: |']
    lines.extend(f'| `{o}` | {par} | {n:,} |' for o,par,n in report)
    lines.extend([f'| **Total** | | **{tris:,}** |','',
        f'* The binary is {total:,} bytes ({total/1024:.1f} KiB).',
        '* The root is an empty at (0, 0, 0) with identity rotation and unit scale. Blender −Y faces the street, which is +Z in the Y-up GLB.',
        '* Measured world bounds in Blender tiles are '+', '.join(f'{axis} [{lo:.4f}, {hi:.4f}]' for axis,(lo,hi) in zip('XYZ',limits))+'.',
        '* Materials are '+', '.join(f'`{s}`' for s in names)+'. All share the same painted 1024 × 1024 sRGB JPEG at quality 88. Roughness is 0.90 and metallic is 0.',
        f'* The only image uses bufferView {image["bufferView"]} with no URI. The file contains no lights, cameras or animation.',
        '* Every directed triangle edge in each mesh has a matching return edge after joining identical positions across UV and normal seams.',
        '', '## Tiling and limits','',
        'The street wall is at y = −0.92. The four arches are centred at x = −0.75, −0.25, +0.25 and +0.75. All four scree fans reach the street at y = −1 and z = 0.',
        f'At x = ±1 the party walls reach {max(p.z for p in coords["Walls"] if p.x<-.99999):.3f} and {max(p.z for p in coords["Walls"] if p.x>.99999):.3f} tiles respectively. Both ends keep the string course at z = 0.44–0.47, projecting to y = −0.95. The highest debris vertex is {bounds(coords["Debris"])[2][1]:.3f} tiles.',
        '',
        'The intact roof, main cornice and high balcony sections cannot continue across a collapsed plot under the 1.00 tile limit. These edges are deliberately broken. Loose zinc, a cornice fragment and a folded railing lie within the plot. Fine joints, glass fractures, iron scrolls and small stone chips are painted. The asphalt and lighting appear only in the preview.',
        '', '## Rebuild', '', '`/opt/homebrew/bin/blender -b --factory-startup --python build_facade_2_ruin.py`',''])
    NOTES.write_text('\n'.join(lines), encoding='utf-8')
    print('Verified texture, bounds, tiling datums, hierarchy, index count and bay locations.',flush=True)

def preview():
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=10
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.cycles.diffuse_bounces=2
    scene.render.resolution_x=1200
    scene.render.resolution_y=1120
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.filepath=str(HERE/'preview.png')
    scene.view_settings.view_transform='Standard'
    world=bpy.data.worlds.new("Overcast")
    scene.world=world
    world.use_nodes=True
    bg=world.node_tree.nodes['Background']
    bg.inputs[0].default_value=(.71,.789,.89,1.)
    bg.inputs[1].default_value=.63
    target=V((0,0,.357))
    def aim(ob):
        ob.rotation_euler=(target-ob.location).to_track_quat('-Z','Y').to_euler()
    def light(pos,energy,size,color):
        bpy.ops.object.light_add(type='AREA',location=pos)
        ob=bpy.context.object
        ob.data.shape='DISK'
        ob.data.size=size
        ob.data.energy=energy
        ob.data.color=color
        aim(ob)
    light((-3.6,-4,6),540,4.65,(1,.933,.825))
    light((2.2,3.5,4.5),245,3.7,(.831,.899,1))
    bpy.ops.mesh.primitive_plane_add(size=30,location=(0,0,-.0012))
    mat=bpy.data.materials.new("Asphalt · preview only")
    bpy.context.object.data.materials.append(mat)
    mat.use_nodes=True
    nodes,link=mat.node_tree.nodes,mat.node_tree.links.new
    shader=nodes.get("Principled BSDF")
    shader.inputs['Roughness'].default_value=.95
    coords=nodes.new("ShaderNodeTexCoord")
    tex=nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value=135
    tex.inputs['Detail'].default_value=3.
    link(coords.outputs['Object'],tex.inputs['Vector'])
    color=nodes.new("ShaderNodeValToRGB")
    color.color_ramp.elements[0].position=.21
    color.color_ramp.elements[0].color=(.066,.070,.072,1.)
    color.color_ramp.elements[1].position=.79
    color.color_ramp.elements[1].color=(.152,.161,.164,1.)
    link(tex.outputs['Fac'],color.inputs[0])
    link(color.outputs[0],shader.inputs["Base Color"])
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.25
    bump.inputs['Distance'].default_value=.003
    link(tex.outputs['Fac'],bump.inputs['Height'])
    link(bump.outputs['Normal'],shader.inputs['Normal'])
    ang=radians(26)
    tilt=radians(50)
    view=V((sin(ang)*cos(tilt),-cos(ang)*cos(tilt),sin(tilt)))
    bpy.ops.object.camera_add(location=target+view*8)
    scene.camera=bpy.context.object
    scene.camera.data.type='ORTHO'
    scene.camera.data.ortho_scale=3.22
    aim(scene.camera)
    bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    if '--check-glb' in sys.argv:
        verify()
        preview()
    else:
        build()
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(HERE/'build_facade_2_ruin.py'),'--','--check-glb'],
                       check=True,cwd=str(HERE))
