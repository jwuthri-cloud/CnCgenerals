"""Paris, street props. Run with Blender 5.3.1 in background mode.

The first pass constructs meshes and paints compact UV atlases. A second
factory-startup process reads the actual binaries, measures and renders them.
All construction coordinates below are (east, front, height) in tiles.
"""
import bpy
from mathutils import Vector, Euler, Matrix
from mathutils.bvhtree import BVHTree
from pathlib import Path
from array import array
from math import sin, cos, sqrt, pi, radians, floor, ceil
import random
import struct
import json
import sys
import subprocess
import os

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
SPEC = {
    'barricade': ('Paris_Barricade', 2.0, .60, .387, 1200),
    'sandbags': ('Paris_Sandbags', 1.0, .40, .222, 600),
    'rubble-pile': ('Paris_RubblePile', 1.0, 1.0, .405, 800),
}
OPTIONS = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
N = 1024
V = Vector
TAU = 2*pi
up = V((0,0,1))
def euler(x=0,y=0,z=0):
    return Euler(tuple(map(radians,(x,y,z))),'XYZ').to_matrix()
def vec_b(p):
    return (p[0],-p[1],p[2])
def limit(t):
    return min(1.,max(0.,t))
def lerp(a,b,t):
    return a+(b-a)*t
def report(*args):
    print(*args, flush=True)

# The colour specifications are in sRGB, like the pixels in the JPEG.
PALETTE = {
    'sack': ('Fabric', (140,130,107)),
    'wood': ('Wood', (123,114,99)),
    'end': ('Wood', (115,102,84)),
    'char': ('Burnt', (69,59,51)),
    'coal': ('Burnt', (61,53,47)),
    'iron': ('Iron', (54,60,56)),
    'steel': ('Iron', (103,107,104)),
    'lime': ('Stone', (204,193,169)),
    'soot': ('Stone', (154,147,132)),
    'mould': ('Stone', (214,203,177)),
    'paver': ('Stone', (114,110,102)),
    'fill': ('Stone', (116,109,97)),
    'brick': ('Brick', (148,99,78)),
    'plaster': ('Stone', (207,201,187)),
    'zinc': ('Zinc', (127,137,145)),
}
class Patch:
    """A planar island, or the unwrapped upper/lower envelope of a sack."""
    def __init__(self,kind,shade,w,h,outline=None,detail=0,density=1.):
        self.kind=kind
        self.material,base=PALETTE[kind]
        self.color=tuple(round(c*shade) for c in base)
        self.w,self.h=w,h
        self.outline=outline
        self.detail=detail
        self.density=density
        self.faces=[]
        self.seed=R.random()*163.
        self.edges=[]
        if outline:
            # Inside is positive, independently of chart handedness.
            for (x,y),(u,v) in zip(outline,outline[1:]+outline[:1]):
                a,b=y-v,u-x
                c=-a*x-b*y
                factor=(1 if a*w/2+b*h/2+c>=0 else -1)/(sqrt(a*a+b*b) or 1.)
                self.edges.append((a*factor,b*factor,c*factor))
        model.islands.append(self)
    def map_uv(self,co):
        x,y=co
        u=self.pw*x/self.w
        v=self.ph*y/self.h
        if self.rotated:
            u,v=v,u
        return ((self.left+u)/N,(self.bottom+v)/N)

class Model:
    def __init__(self,name):
        self.name=name
        self.root,self.width,self.depth,self.height,self.budget=SPEC[name]
        self.v=[]
        self.faces=[]
        self.islands=[]
        self.groups={}
    def add(self,points):
        i=len(self.v)
        self.v.extend(map(V,points))
        return i
    def face(self,ids,patch,uv,ns=None):
        # Preserve the concave cut on a broken timber, including its end grain.
        if len(ids)==7 and patch.kind in ('wood','char'):
            cut=[(0,1,2),(2,3,4),(0,2,4),(0,4,6),(4,5,6)]
            if ids[1]>ids[2]:
                cut=[tuple((-j)%7 for j in reversed(t)) for t in cut]
        else:
            cut=[(0,j,j+1) for j in range(1,len(ids)-1)]
        for ix in cut:
            tri=tuple(ids[i] for i in ix)
            p,q,r=(self.v[k] for k in tri)
            n=(q-p).cross(r-p)
            if n.length<1.e-10:
                raise ValueError(('Degenerate',tri,patch.kind))
            n.normalize()
            normals=tuple(ns[i] for i in ix) if ns else (n,)*3
            f=(tri,patch,tuple(uv[i] for i in ix),normals)
            self.faces.append(f)
            patch.faces.append(f)
    def panel(self,ids,kind,shade=1.,inside=None,direction=None,detail=0,density=1.):
        ids=list(ids)
        p=[self.v[i] for i in ids]
        n=(p[1]-p[0]).cross(p[2]-p[0]).normalized()
        if inside is not None and (p[0]-V(inside)).dot(n)<0:
            ids.reverse()
            p.reverse()
            n.negate()
        if direction is None or abs(n.dot(V(direction).normalized()))>.99:
            direction=max((q-a for a,q in zip(p,p[1:]+p[:1])),key=lambda v:v.length)
        x=V(direction).normalized()
        y=n.cross(x).normalized()
        x=y.cross(n).normalized()
        xs=[v.dot(x) for v in p]
        ys=[v.dot(y) for v in p]
        uv=[(a-min(xs),b-min(ys)) for a,b in zip(xs,ys)]
        w,h=max(xs)-min(xs),max(ys)-min(ys)
        if n.z<-.65:
            density*=.60
        patch=Patch(kind,shade,w,h,uv,detail,density)
        self.face(ids,patch,uv)
    def mark(self,label):
        self.groups[label]=len(self.faces)-sum(self.groups.values())
    def fit(self):
        # Work to exact terrain extents. Preserve the plane at h=0.
        low=V([min(p[k] for p in self.v) for k in range(3)])
        high=V([max(p[k] for p in self.v) for k in range(3)])
        span=high-low
        report(self.name, len(self.faces),'triangles',self.groups, 'raw',low,high)
        assert len(self.faces)<=self.budget
        assert abs(low.z)<1.e-5
        scale=V((self.width/span.x,self.depth/span.y,self.height/span.z))
        origin=(high+low)*.5
        origin.z=0
        for p in self.v:
            p-=origin
            for i in range(3):
                p[i]*=scale[i]
        self.scale=scale
    def normal(self,n):
        return V([n[i]/self.scale[i] for i in range(3)]).normalized()

def bag(mapping,base,height,shade,turned=1):
    """Three uneven rings. The full belly pushes out past both tucked ends."""
    inner=[(-.69,-.51),(0,-.65),(.69,-.51),(.69,.51),(0,.65),(-.69,.51)]
    belt=[(-.92,-.82),(0,-1),(.92,-.82),(1,0),(.92,.82),(0,1),(-.92,.82),(-1,0)]
    start=len(model.v)
    uv=[]
    normals=[]
    skew=R.uniform(-.09,.09)
    tilt=R.uniform(-.055,.055)
    w=2*(mapping(.5,0)-mapping(-.5,0)).length
    d=2*(mapping(0,.5)-mapping(0,-.5)).length
    for side,ring in [(0,belt),(1,inner),(-1,inner)]:
        for x,y in ring:
            a=x*(1+R.uniform(-.047,.047))+y*skew
            b=y*(1+R.uniform(-.056,.056))+skew*x*.24
            if side==0:
                rise=.45+.07*abs(x)+R.uniform(-.074,.074)
                nx,ny,nz=x**5,y**5,-.025
            elif side==1:
                rise=1-.16*abs(x)+R.uniform(-.034,.034)+x*tilt
                nx,ny,nz=.44*x,.86*y,1
            else:
                rise=0 if base<=.001 else .055*abs(x)
                nx,ny,nz=.55*x,.79*y,-1
            p=mapping(a,b)
            dx=(mapping(a+.01,b)-p).normalized()
            dy=(mapping(a,b+.01)-p).normalized()
            normals.append((nx*dx+ny*dy+nz*up).normalized())
            model.add([p+(base+height*rise)*up])
            uv.append(((x*turned+1)*w*.5,(y+1)*d*.5))
    for side,k in [(1,8),(-1,14)]:
        patch=Patch('sack',shade*(1 if side==1 else .87),w,d,None,side,1.18 if side==1 else .85)
        def part(*ii):
            if side<0:
                ii=ii[::-1]
            model.face([start+j for j in ii],patch,[uv[j] for j in ii],[normals[j] for j in ii])
        part(k,k+1,k+4,k+5)
        part(k+1,k+2,k+3,k+4)
        for i,j,a,b in ((0,1,0,1),(1,2,1,2),(4,5,3,4),(5,6,4,5)):
            part(i,j,k+b,k+a)
        for i,j,l,a,b in ((2,3,4,2,3),(6,7,0,5,0)):
            part(i,j,k+a)
            part(j,k+b,k+a)
            part(j,l,k+b)

def sack(x,d,base,length,width,h,angle,shade):
    rot=euler(z=angle)
    slump=R.uniform(-.009,.009)
    def position(u,v):
        return V((x,d,0))+rot@V((u*length/2,v*width/2+slump*(1-u*u),0))
    bag(position,base,h,shade,R.choice((-1,1)))

def sandbags():
    # Individual end cuts give the courses a running bond with two half sacks.
    cuts=[[-1,-.59,-.2,.195,.60,1.],
          [-.99,-.77,-.382,.02,.416,.797,1.01],
          [-.964,-.571,-.183,.209,.586,.973]]
    for i,row in enumerate(cuts):
        for j,(a,b) in enumerate(zip(row,row[1:])):
            mid=(a+b)*.5
            length=(b-a)*.545
            rad=.54+R.uniform(-.007,.007)-i*.004
            depth=R.uniform(.078,.086)-.002*i
            twist=R.uniform(-.018,.018)
            def curve(u,v):
                t=(mid+length*u+twist*v)*1.035
                r=rad+depth*v-twist*u*.64
                return V((sin(t)*r,cos(t)*r-.422,0.))
            bag(curve,i*.064,R.uniform(.084,.096),R.uniform(.94,1.065),(-1)**(j+i))
        model.mark('course '+str(i+1))

def plank(center,size,angles,shade=1,kind='wood',split=0,nails=False):
    """Local X follows the grain. A split end is a little sawtooth silhouette."""
    l,w,h=[s*.5 for s in size]
    rot=angles if isinstance(angles,Matrix) else euler(*angles)
    path=[(-l,-w),(l,-w)]
    if split:
        path.extend([(l*(1-split*.7),-w*.19),(l*.99,w*.01),(l*(1-split),w*.25)])
    path.extend([(l,w),(-l,w)])
    p=[V(center)+rot@V((x,y,z)) for z in (-h,h) for x,y in path]
    offset=max(0,-min(v.z for v in p))
    start=model.add([v+offset*up for v in p])
    n=len(path)
    # Start both windings at the unbroken end for the splinter cut.
    for layer in range(2):
        ix=[start+i+n*layer for i in range(n)]
        if not layer:
            ix=ix[:1]+ix[:0:-1]
        model.panel(ix,kind,shade,direction=rot@V((1,0,0)),detail=int(nails))
    for i in range(n):
        j=(i+1)%n
        end=0<i<n-2 or i==n-1
        paint={'wood':'end','char':'coal'}.get(kind,kind) if end else kind
        axis=rot@V((0,1,0) if end else (1,0,0))
        model.panel([start+i,start+j,start+n+j,start+n+i],paint,shade*R.uniform(.88,1.),direction=axis)

def rail(path,size,kind='iron',shade=1.,caps=True):
    # A mitred square-section iron tube swept along a polyline in space.
    p=list(map(V,path))
    tangents=[(b-a).normalized() for a,b in zip(p,p[1:])]
    ref=min((V((0,1,0)),up,V((1,0,0))),key=lambda r:max(abs(r.dot(t)) for t in tangents))
    start=len(model.v)
    for i,c in enumerate(p):
        backward=tangents[max(0,i-1)]
        forward=tangents[min(i,len(tangents)-1)]
        t=(backward+forward).normalized()
        u=t.cross(ref).normalized()
        v=t.cross(u)
        for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]:
            d=(x*u+y*v)*(.5*size)
            if (forward-backward).length>.01:
                b=(forward-backward).normalized()
                d+=d.dot(b)*(1./t.dot(forward)-1)*b
            model.add([c+d])
    for i in range(len(p)-1):
        s=start+i*4
        for j in range(4):
            a=s+j
            b=s+(j+1)%4
            model.panel([a,b,b+4,a+4],kind,shade,direction=tangents[i],density=.88)
    if caps:
        model.panel([start+3,start+2,start+1,start],kind,shade*.8)
        last=start+4*(len(p)-1)
        model.panel(range(last,last+4),kind,shade*.8)

def rock(center,size,angles,kind='lime',shade=1.,sides=6,cap=False,chip=.16):
    """Clipped ashlar with independent fracture planes and a broken crown."""
    l,w,h=[s*.5 for s in size]
    rot=angles if isinstance(angles,Matrix) else euler(*angles)
    a=R.uniform(.25,.58)
    outlines={
        4:[(-.99,-.91),(.91,-1),(1,.94),(-.97,.99)],
        5:[(-1,-1),(a,-1),(1,-a),(1,1),(-1,.88)],
        6:[(-1,-a),(-.63,-1),(.96,-1),(1,.59),(a,1),(-1,.94)],
        7:[(-1,-a),(-.62,-1),(.78,-1),(1,-.36),(.89,.82),(-.69,1),(-1,.62)],
        8:[(-1,-.65),(-.72,-1),(.65,-1),(1,-.63),(1,.68),(.69,1),(-.63,1),(-1,.62)]}
    path=outlines[sides]
    pts=[]
    for k,(z,f) in enumerate([(-1,.96),(.58 if cap else .93,1.)]+([(1,.83)] if cap else [])):
        for x,y in path:
            def change():
                return R.uniform(-chip,chip)
            pts.append(V(center)+rot@V((l*x*(f+change()),w*y*(f+change()),h*(z+change()))))
    offset=-min(v.z for v in pts)
    if center[2]!=0:
        offset=max(0,offset)
    s=model.add([v+offset*up for v in pts])
    def plane(idx,shade):
        model.panel([s+i for i in idx],kind,shade,density=.94)
    n=sides
    plane(list(range(n))[::-1],shade*.81)
    for k in range(1+int(cap)):
        for i in range(n):
            j=(i+1)%n
            plane([n*k+i,n*k+j,n*k+j+n,n*k+i+n],shade*R.uniform(.9,1.02))
    last=n*(1+int(cap))
    plane(range(last,last+n),shade)

def pallet(position,width,height,yaw,lean,cant,count,fade):
    # The two cross pieces sit behind spaced boards. Lean is toward the pile.
    basis=euler(z=yaw)@euler(x=lean)@euler(y=cant)
    along,front,rise=basis.col
    bottom=V(position)+abs(along.z)*width*.5*up
    upright=Matrix((rise,along,front)).transposed()
    cross=Matrix((along,rise,-front)).transposed()
    for j in range(count):
        a=(j+.5)/count-.5
        length=height*R.uniform(.89,1.04)
        if j==count-2:
            length*=.8
        c=bottom+along*(a*width)+rise*(length*.5)
        plank(c,(length,width/count*R.uniform(.70,.86),.026),upright,fade*R.uniform(.84,1.12),
              split=.17 if j==count-2 else 0,nails=True)
    for k in (.16,.73):
        c=bottom+rise*(height*k)-.026*front
        plank(c,(width,.055,.029),cross,.85*fade)

def barricade():
    # The footprint narrows at the shoulder of each course.
    for x,d,ang in [(-.788,.035,-25),(-.464,.014,7),(-.156,-.003,-5),
                    (.148,.04,16),(.466,.012,-11),(.784,-.008,13)]:
        sack(x,d,0,.349,.215,.112,ang,R.uniform(.92,1.03))
    for x,d,ang in [(-.629,.025,4),(-.32,0,-14),(.001,.004,10),(.309,.001,-2),(.635,.0,-15)]:
        sack(x,d,.079,.351,.214,.111,ang,R.uniform(.95,1.09))
    for x,d,ang in [(-.476,.011,6),(-.14,-.019,-14),(.19,.018,13),(.521,0,4)]:
        sack(x,d,.158,.351,.204,R.uniform(.111,.134),ang,R.uniform(.94,1.10))
    sack(-.624,.187,0,.34,.16,.107,-11,.93)
    sack(-.058,.152,0,.319,.158,.094,7,.99)
    model.mark('bank')
    pallet((-.603,-.095,.002),.565,.365,7,23,-4,5,1.04)
    pallet((.539,.253,.002),.454,.319,-8,37,7,4,.93)
    plank((-.69,.175,.131),(.49,.065,.032),(13,-20,17),.84,split=.18)
    plank((.141,-.188,.168),(.682,.076,.033),(69,-23,-5),1.1,split=.10)
    plank((-.135,-.125,.119),(.413,.059,.036),(71,28,-15),.92)
    model.mark('timbers')
    # Discarded pedestrian barrier lying back against the middle of the bank.
    def frame(x,t):
        return (-.117+x,.277-.177*t+.064*x,.014+.271*t-.017*x)
    rail([frame(x,t) for x,t in [(-.36,0),(-.36,.90),(-.333,1),(.333,1),(.36,.9),(.36,0)]],
          .021,'steel',1.03)
    rail([frame(-.36,.165),frame(.36,.165)],.017,'steel',.91,False)
    for j in range(-2,3):
        x=j*.12
        rail([frame(x,.165),frame(x+(.046 if j==-1 else 0),1)],.013,'steel',.86,False)
    # Torn length of bent cast iron, with two uprights still attached.
    rail([(.318,-.104,.266),(.489,-.155,.356),(.691,-.129,.337),
          (.792,-.086,.292),(.936,.037,.239)],.022)
    rail([(.498,-.143,.106),(.489,-.155,.357)],.017,'iron',1.,False)
    rail([(.754,-.107,.106),(.691,-.129,.336)],.017,'iron',1.,False)
    rail([(.48,-.154,.231),(.73,-.112,.211)],.016,'iron',.92)
    model.mark('railings')
    for x,d,z,l,w,h,a,kind,shade,n in [
        (-.887,.147,0,.199,.15,.134,23,'lime',.92,6),(-.85,.12,.139,.146,.16,.109,-12,'soot',1,5),
        (-.928,-.078,0,.131,.192,.12,-7,'paver',1.08,5),(-.528,.255,0,.104,.118,.084,-14,'paver',1.03,6),
        (-.317,.175,0,.125,.097,.064,15,'soot',1.07,5),(.177,.179,0,.222,.129,.081,-8,'lime',.92,5),
        (.879,.219,0,.127,.119,.090,-25,'paver',.94,5),(.894,.057,0,.202,.166,.156,17,'lime',.97,6),
        (.799,-.129,0,.195,.142,.141,8,'soot',1.,5),(.89,.053,.178,.15,.152,.14,35,'paver',1.07,5),
        (.272,.222,0,.093,.11,.075,21,'paver',1.,5)]:
        rock((x,d,z),(l,w,h),(R.uniform(-9,9),R.uniform(-12,12),a),kind,shade,n,chip=.107)
    model.mark('masonry')

def cornice():
    # The courses of the drip edge, cyma and fillet are part of the profile.
    profile=[(-.083,-.084),(.028,-.084),(.028,-.043),(.054,-.036),
             (.051,-.014),(.074,.012),(.102,.019),(.102,.039),(.082,.043),
             (.087,.058),(.113,.063),(.113,.096),(-.083,.096)]
    rot=euler(49,10,-14)
    center=V((-.137,.276,.17))
    path=[]
    for sign in (-1,1):
        for y,z in profile:
            x=sign*(.252+R.uniform(-.014,.014))+.16*y+sign*z*.23
            path.append(center+rot@V((x,y,z)))
    s=model.add(path)
    n=len(profile)
    # Fan from inside the backing for an irregular broken end.
    for end in range(2):
        c=model.add([center+rot@V(((end*2-1)*.252,-.058,-.003))])
        for i in range(n):
            a=s+n*end+i
            b=s+n*end+(i+1)%n
            model.panel([c,a,b] if end else [c,b,a],'lime',R.uniform(.86,.97))
    for i in range(n):
        j=(i+1)%n
        model.panel([s+i,s+j,s+j+n,s+i+n],'mould',
                    (.8,.96,.75,.95,.86,.89,1.,.68,.94,.8,1.,1.,.84)[i],direction=rot.col[0])
    for j in range(-2,3):
        c=center+rot@V((j*.081,.046,-.061))
        plank(c,(.049,.035,.051),rot,R.uniform(.9,1.0),'mould')

def sheet():
    # A torn piece of standing-seam zinc, buckled over the stones.
    # Two folds across its fall and two small raised longitudinal ribs.
    section=[(-.168,0),(-.143,.002),(-.132,.021),(-.124,.001),
             (.109,.0),(.119,.019),(.126,.001),(.155,.008)]
    center=V((.214,-.105,0))
    turn=euler(z=-6)
    s=len(model.v)
    for j,(y,h) in enumerate([(-.272,.19),(-.099,.356),(.029,.364),(.211,.206)]):
        for i,(x,ridge) in enumerate(section):
            k=abs(x)*x*1.6
            yy=y+(R.uniform(-.02,.015) if j in (0,3) else .032*sin(x*15+j))
            bend=k*(.32-j*.31)+x*.155
            if i in (0,len(section)-1):
                bend+=R.uniform(-.026,.02)
            model.add([center+turn@V((x,yy,h+ridge+bend))])
    n=len(section)
    for j in range(3):
        for i in range(n-1):
            a=s+j*n+i
            model.panel([a,a+1,a+n+1,a+n],'zinc',(.92,1.03,.78,1.,.83,1.02,.91)[i],
                        direction=turn.col[1],detail=int(i==3),density=1.14)

def rubble():
    # The compacted core is a rough truncated mound. The larger dressed
    # fragments break its skyline and cast shadows into the open gaps.
    s=len(model.v)
    count=10
    for radius,h in [(.414,.0),(.309,.141),(.163,.25)]:
        for i in range(count):
            t=TAU*i/count
            r=radius*R.uniform(.86,1.08)
            model.add([(r*cos(t)-.015,r*sin(t)-.026,h*R.uniform(.764,1.09))])
    for k in range(2):
        for i in range(count):
            a=s+count*k+i
            b=s+count*k+(i+1)%count
            model.panel([a,b,b+count,a+count],'fill',R.uniform(.83,1.),density=.77)
    model.panel(range(s+2*count,s+3*count),'fill',.89)
    model.mark('core')
    # Ashlar, spalls and square paving stones. Height 0 seats a fragment.
    for x,d,z,l,w,h,rx,ry,rz,mat,tone,n,bevel in [
        (-.295,-.155,.088,.32,.232,.183,-8,12,-17,'soot',.97,6,1),
        (-.356,.032,0,.240,.194,.15,-10,-19,17,'lime',.89,6,1),
        (.284,.129,.094,.286,.188,.165,16,19,36,'soot',1.,6,1),
        (.33,-.147,0,.236,.27,.173,9,-18,-24,'paver',1.18,6,0),
        (-.17,-.318,0,.273,.203,.123,-14,17,32,'lime',.93,6,0),
        (.094,-.337,0,.251,.204,.169,14,12,-7,'soot',.88,5,0),
        (-.247,.027,.202,.227,.204,.16,-18,-15,-32,'soot',1.05,6,0),
        (-.093,-.092,.283,.268,.213,.177,-12,-9,21,'lime',.98,7,1),
        (.061,.085,.201,.271,.218,.139,18,15,-14,'lime',.94,5,0),
        (.33,.148,.172,.192,.176,.141,14,22,9,'lime',.97,6,1),
        (-.357,.226,0,.21,.155,.131,13,21,-5,'paver',1.07,5,0),
        (.193,.296,0,.202,.157,.122,18,16,22,'lime',.86,6,0),
        (-.116,.354,0,.186,.162,.112,-12,8,-32,'soot',1.04,5,0),
        (.426,.0,0,.108,.193,.099,17,15,12,'lime',.89,5,0),
        (-.376,-.3,0,.161,.124,.112,-11,-4,-18,'plaster',.98,5,0),
        (.338,-.312,0,.189,.153,.095,-12,22,-21,'plaster',.91,5,0),
        (.29,.344,0,.127,.097,.073,14,13,14,'plaster',1.,5,0),
        (-.426,.133,0,.142,.089,.068,15,-28,19,'plaster',.92,5,0),
        (.019,.261,.108,.168,.14,.106,12,25,14,'plaster',.92,5,0)]:
        rock((x,d,z),(l,w,h),(rx,ry,rz),mat,tone,n,bevel,.11 if bevel else .18)
    model.mark('blocks')
    for x,d,z,rx,ry,rz,tone in [
        (-.407,-.071,.165,8,-16,44,1.03),(-.36,-.156,.211,20,-4,27,.82),
        (-.316,.115,.146,11,-21,-31,.97),(.373,.286,0,-20,-15,28,.87),
        (.055,.416,0,-13,8,19,1.04),(-.299,.386,0,18,15,11,.89),
        (.404,-.248,.108,3,26,-19,.84),(.042,-.268,.196,-8,-14,22,.92)]:
        rock((x,d,z),(.137,.074,.071),(rx,ry,rz),'brick',tone,4 if x in (-.36,.055,.404) else 5,False,.108)
    model.mark('brick')
    cornice()
    model.mark('cornice')
    # Half-buried, projecting from the pile in three different directions.
    plank((-.209,-.099,.24),(.637,.084,.079),(12,-17,-150),1.02,'char',.16)
    plank((.112,.081,.234),(.735,.085,.091),(-11,-21,34),.92,'char',.18)
    plank((-.073,-.246,.211),(.467,.067,.086),(21,-9,-62),1.18,'char',.21)
    model.mark('beams')
    sheet()
    model.mark('zinc')

def construct(name):
    global R,model
    R=random.Random(142+list(SPEC).index(name))
    model=Model(name)
    {'barricade':barricade,'sandbags':sandbags,'rubble-pile':rubble}[name]()
    model.fit()
    return model

def linear(color):
    return tuple((((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6) for c in color)+(1.,)

def material(name,color,im=None):
    mat=bpy.data.materials.new(name)
    mat.use_backface_culling=(name!='Zinc')
    if mat.node_tree is None:
        mat.use_nodes=True
    bs=mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=linear(color)
    bs.inputs['Roughness'].default_value=.91 if name not in ('Zinc','Iron') else .79
    bs.inputs['Metallic'].default_value=0.
    if im is not None:
        tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tex.image=im
        tex.location=(-390,270)
        mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    return mat

def mesh_object(m,img=None):
    root=bpy.data.objects.new(m.root,None)
    bpy.context.collection.objects.link(root)
    root.empty_display_size=.12
    obname=m.root+'_Body'
    data=bpy.data.meshes.new(obname)
    # The front-to-Blender conversion is a reflection. Reverse every winding.
    data.from_pydata([vec_b(p) for p in m.v],[],[f[0][::-1] for f in m.faces])
    data.update()
    ob=bpy.data.objects.new(obname,data)
    bpy.context.collection.objects.link(ob)
    ob.parent=root
    uv=data.uv_layers.new(name='UVMap')
    normals=[]
    slots={}
    for poly,(_,patch,st,ns) in zip(data.polygons,m.faces):
        label=patch.material if img else patch.kind
        if label not in slots:
            slots[label]=len(slots)
            data.materials.append(material(label,PALETTE[patch.kind][1],img))
        poly.material_index=slots[label]
        poly.use_smooth=True
        for loop,co,n in zip(poly.loop_indices,reversed(st),reversed(ns)):
            if img:
                uv.data[loop].uv=patch.map_uv(co)
            normals.append(vec_b(m.normal(n)))
    data.normals_split_custom_set(normals)
    data.update()
    return root

def asphalt():
    bpy.ops.mesh.primitive_plane_add(size=40,location=(0,0,-.0006))
    ground=bpy.context.object
    ground.name='Preview pavement'
    mat=material('Asphalt',(77,79,82))
    ground.data.materials.append(mat)
    tree=mat.node_tree
    def node(t):
        return tree.nodes.new('ShaderNode'+t)
    def plug(src,dest):
        if isinstance(src,(tuple,float,int)):
            dest.default_value=src
        else:
            tree.links.new(src,dest)
    def math(op,a,b=0):
        m=node('Math')
        m.operation=op
        plug(a,m.inputs[0])
        plug(b,m.inputs[1])
        return m.outputs[0]
    coord=node('TexCoord').outputs['Object']
    xyz=node('SeparateXYZ')
    plug(coord,xyz.inputs[0])
    def grid(axis):
        return math('ABSOLUTE',math('PINGPONG',math('ADD',axis,.5),.5))
    dist=math('MINIMUM',grid(xyz.outputs[0]),grid(xyz.outputs[1]))
    line=math('MULTIPLY',math('MAXIMUM',math('SUBTRACT',1,math('MULTIPLY',dist,244)),0),.43)
    def noise(scale,detail):
        n=node('TexNoise')
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        plug(coord,n.inputs['Vector'])
        return n.outputs[0]
    grit=noise(257.,1.5)
    variation=math('ADD',math('MULTIPLY',grit,.62),math('MULTIPLY',noise(4.,3.),.26))
    brightness=math('ADD',line,math('ADD',variation,.56))
    m=node('VectorMath')
    m.operation='SCALE'
    plug(linear((77,80,83))[:3],m.inputs[0])
    plug(brightness,m.inputs['Scale'])
    bs=tree.nodes.get('Principled BSDF')
    plug(m.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Specular IOR Level'].default_value=.12

def preview(roots,filename='preview.png',az=25,el=50,width=2550,samples=18):
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=samples
    scene.cycles.max_bounces=3
    scene.cycles.diffuse_bounces=2
    scene.cycles.use_denoising=True
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.045
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.resolution_x=width
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='Standard'
    scene.view_settings.look='None'
    world=bpy.data.worlds.new('Grey sky')
    scene.world=world
    if world.node_tree is None:
        world.use_nodes=True
    sky=world.node_tree.nodes['Background']
    sky.inputs[0].default_value=(.84,.909,1.,1.)
    sky.inputs[1].default_value=.63
    a,r=map(radians,(az,el))
    ray=V((sin(a)*cos(r),-cos(a)*cos(r),sin(r)))
    right=V((cos(a),sin(a),0.))
    vertical=ray.cross(right)
    cam=bpy.data.cameras.new('Overview')
    cam.type='ORTHO'
    camera=bpy.data.objects.new('Overview',cam)
    scene.collection.objects.link(camera)
    camera.rotation_euler=(-ray).to_track_quat('-Z','Y').to_euler()
    scene.camera=camera
    spacing=.156
    pen=0
    y0=1.e6
    y1=-y0
    for root in roots:
        pts=[ob.matrix_world@v.co for ob in root.children for v in ob.data.vertices]
        x=[v.dot(right) for v in pts]
        y=[v.dot(vertical) for v in pts]
        root.location+=right*(pen-min(x))
        pen+=max(x)-min(x)+spacing
        y0=min(y0,min(y))
        y1=max(y1,max(y))
    span=pen-spacing
    for root in roots:
        root.location-=right*span*.5
    camera.location=ray*7.+vertical*((y1+y0)*.5)
    cam.ortho_scale=span+.42
    scene.render.resolution_y=2*round(width*(y1-y0+.50)/cam.ortho_scale*.5)
    asphalt()
    for loc,energy,size,tint in [
        ((-2.2,-1.1,4.4),260,3.6,(1.,.963,.905)),
        ((1.8,3.4,3.1),114,3.4,(.84,.914,1.))]:
        light=bpy.data.lights.new('Sky softbox','AREA')
        light.shape='DISK'
        light.energy=energy
        light.size=size
        light.color=tint
        ob=bpy.data.objects.new(light.name,light)
        scene.collection.objects.link(ob)
        ob.location=loc
        ob.rotation_euler=(-V(loc)).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(HERE/filename)
    bpy.ops.render.render(write_still=True)

# ---- UV layout and procedural painting ----------------------------------
GUTTER=4
def layout(m):
    """Best-fit rows with a density search. No overlapping islands."""
    def attempt(scale):
        rects=[]
        for patch in m.islands:
            patch.pw=max(5,ceil(scale*patch.w*patch.density))
            patch.ph=max(5,ceil(scale*patch.h*patch.density))
            patch.rotated=patch.pw<patch.ph
            rects.append((max(patch.pw,patch.ph)+2*GUTTER,min(patch.pw,patch.ph)+2*GUTTER,patch))
        rows=[]
        used=0
        for w,h,p in sorted(rects,key=lambda i:(-i[1],-i[0])):
            if w>N:
                return False
            row=min((r for r in rows if r[0]+w<=N),key=lambda r:N-r[0]-w+(r[1]-h)*2,default=None)
            if row is None:
                if used+h>N:
                    return False
                row=[0,h,used]
                rows.append(row)
                used+=h
            p.left=row[0]+GUTTER
            p.bottom=row[2]+GUTTER
            row[0]+=w
        return True
    a,b=12,2200
    while b-a>1:
        k=(a+b)//2
        if attempt(k):
            a=k
        else:
            b=k
    ok=attempt(a)
    assert ok
    report('Paint',m.name,len(m.islands),'islands at',a,'px/tile')

def surface(patch,u,v):
    # Extend the nearest triangle under the gutters too.
    best=-1.e20
    face=None
    for ids,_,((x,y),(s,t),(a,b)),ns in patch.faces:
        s-=x
        t-=y
        a-=x
        b-=y
        det=s*b-a*t
        if abs(det)<1.e-12:
            continue
        f=((u-x)*b-(v-y)*a)/det
        g=((v-y)*s-(u-x)*t)/det
        z=min(f,g,1-f-g)
        if z>best:
            best=z
            face=ids,ns,f,g
            if z>=-1.e-6:
                break
    ids,ns,f,g=face
    weights=[max(0,t) for t in (1-f-g,f,g)]
    total=sum(weights)
    a,b,c=[t/total for t in weights]
    i,j,k=ids
    verts=model.v
    pos=a*verts[i]+b*verts[j]+c*verts[k]
    normal=model.normal(a*ns[0]+b*ns[1]+c*ns[2])
    return pos,normal

def ambient_grid(patch,tree):
    # Small cosine-weighted hemisphere, followed by interpolation in UV.
    # Distances stay local so the albedo is usable in other lighting.
    samples=24
    rays=[]
    for i in range(samples):
        u=(i+.5)/samples
        a=i*2.39996323+patch.seed
        rays.append(V((sqrt(u)*cos(a),sqrt(u)*sin(a),sqrt(1-u))))
    nx,ny=ceil(patch.pw/5),ceil(patch.ph/5)
    rows=[]
    for j in range(ny+1):
        line=[]
        for i in range(nx+1):
            point,n=surface(patch,patch.w*i/nx,patch.h*j/ny)
            orient=up.rotation_difference(n)
            org=point+.0012*n
            occluded=0.
            for r in rays:
                d=orient@r
                dist=tree.ray_cast(org,d,.177)[3]
                if dist is not None:
                    occluded+=(1-dist/.177)**1.35
            dark=1.-.55*occluded/samples
            dirt=1.-.208*max(0.,1.-point.z/.095)**1.75
            line.append(dark*dirt)
        rows.append(line)
    return rows,nx,ny

# A small repeatable lattice for value noise. All frequencies are in tiles.
_noise_rng=random.Random(728)
lattice=[_noise_rng.uniform(-1.,1.) for i in range(65536)]
def noise(x,y):
    a=floor(x)
    b=floor(y)
    x-=a
    y-=b
    x=x*x*(3.-2.*x)
    y=y*y*(3.-2.*y)
    i=a+b*256
    return ((1-x)*lattice[i&65535]+x*lattice[(i+1)&65535])*(1-y)+(
            (1-x)*lattice[(i+256)&65535]+x*lattice[(i+257)&65535])*y
def band(t):
    return max(0.,1.-abs(t))

def textile(x,y,s,t,r,grain):
    # Coordinates run from the centre to the side seam. The ring follows
    # the octagonal pattern in bag(), with a double hem on the folded end.
    ax,ay=abs(x),abs(y)
    ridge=max(ax+.09756*ay,ay+.19565*ax)
    u=t if ax>ay else s
    seam=ridge+.009*noise(u*45,r)
    hem=1.-.10*ridge**3-.32*band((seam-.972)*39)+.084*band((seam-.936)*36)
    if seam>.90:
        thread=band((seam-.924)*59)*band(2*((u*128+r)%1)-1)
        hem-=thread*.32
    if x<-.58:
        edge=-x+.073*ay+.012*sin(9*y+r)
        hem-=.24*band((edge-.795)*30)+.08*band((edge-.858)*44)
        hem+=.065*band((edge-.827)*42)
    # Tension folds in the corners and around the gathered short ends.
    curl=y+.08*sin(r+x*4.2)+.06*sin(4*x+2*y)
    k=curl*(7.-2.85*ax)+.24*sin(8*y+r)
    wrinkle=sin(k*3.14159)
    pinch=limit((ax-.32)*2.13)
    hem+=pinch*(.045*wrinkle-.128*max(0.,wrinkle)**6)
    hem-=.074*band((ay-.77*ax+.027*sin(r+x*6))/.084)*pinch
    hem-=.081*band((ax-.34+.18*ay+.05*sin(r+6*y))/.1)*ay**4
    weave=sin(1518*s+.4*sin(t*80))*sin(1390*t+.2*sin(s*81))
    return hem+.039*weave+.044*grain+.031*noise(27*s+r,31*t)+.028*noise(64*s,87*t+r)

def timber(p,s,t,r,grain,end):
    # Long checking, knots and blackened fissures. Exposed end grain uses
    # a different cut through the growth rings.
    w,h=p.w,p.h
    if end:
        rings=sin(sqrt((s+.012)**2+(t+.021)**2)*880.+.6*noise(23*s,47*t+r))
        return .945+.068*rings+.062*grain
    a=s-w*(.32+.24*sin(r))
    b=t-h*(.6+.31*cos(r*2))
    knot=sqrt((a*.45)**2+b*b)
    curve=t+.0023*sin(s*29+r)+.0007*noise(s*42,r)
    if knot<.026:
        curve+=.004*sin(b*150)*band(knot/.026)
    long=noise(s*9+r,curve*176)
    dark=noise(s*16+r,curve*343)
    ring=sin(curve*1043+2.7*long+.45*dark)
    factor=1.+.092*long+.056*dark+.051*ring+.041*grain
    if knot<.023:
        factor+=band(knot/.023)*(.16*sin(knot*927)-.19)
    factor-=.34*limit((noise(12*s,curve*212+r)-.59)*4.)
    if p.kind=='char':
        factor+=.20*noise(s*19+r,curve*38)
        factor-=.41*limit((.095-abs(noise(56*s,38*t+r)))*13.)*max(0,dark)
    if p.detail and h>.037:
        d=sqrt((min(s,w-s)-w*.164)**2+(t-h*.5)**2)
        factor-=.56*band(d/.006)
    return factor

def pigment(p,s,t,grain):
    kind=p.kind
    r=p.seed
    w,h=p.w,p.h
    if kind=='sack':
        return textile(2*s/w-1,2*t/h-1,s,t,r,grain),0.
    # Eroded edges have a low value, with fragments of the original colour
    # still showing through. No colour is added as a bright fleck.
    edge=min(abs(a*s+b*t+c) for a,b,c in p.edges)
    if len(p.edges)==7 and kind in ('wood','char'):
        # Keep end wear local to the splinters.
        edge=min(s,t,w-s,h-t)
    fleck=noise(103*s+r,103*t)
    cloud=noise(13*s,16*t+r)
    detail=noise(44*s+r,48*t)
    stain=0.
    if kind in ('wood','end','char','coal'):
        value=timber(p,s,t,r,grain,kind in ('end','coal'))+.058*cloud
        value-=.26*band(edge/.0055)+.072*band(edge/.019)
    elif kind in ('iron','steel','zinc'):
        patina=noise(9*s+r,135*t)
        value=1.+.083*cloud+.041*detail+.055*fleck+.033*grain+.057*patina
        if kind=='zinc':
            value-=.138*band(edge/.009)
            value+=.032*sin(77*t+2*sin(r+25*s))
            if p.detail:
                value-=.13*band((t-h*.112+.005*sin(18*s+r))/.006)
        else:
            value-=.16*band(edge/.003)
            stain=limit((cloud+.47*detail+.39*fleck-.45)*1.8)
    else:
        value=1.+.077*cloud+.048*detail+.037*fleck+.043*grain
        value-=.18*band(edge/(.006+.003*fleck))+.058*band(edge/.022)
        value-=.11*limit((-cloud-.34*detail-.4)*2)
        # Sporadic hairline fractures with a dark, feathered margin.
        if w>.087 and kind!='mould' and sin(r*17)>.12:
            fracture=s-w*(.53+.21*cos(r))-.37*(t-h*.5)
            fracture+=.018*detail+.0035*fleck+.004*sin(87*t)
            value-=.28*band(fracture/.0029)*limit(1.54-t*1.9/h)
        if kind=='brick':
            value+=.054*detail
        if kind=='fill':
            value-=.12*band((fleck+.6*detail)/.24)
    return value,stain

def paint(m):
    layout(m)
    tree=BVHTree.FromPolygons(m.v,[tri for tri,*_ in m.faces],all_triangles=True)
    buf=bytearray([92,86,76,255])*(N*N)
    rng=random.Random(732)
    for p in m.islands:
        ao,nx,ny=ambient_grid(p,tree)
        for j in range(-GUTTER,p.ph+GUTTER):
            v=limit((j+.5)/p.ph)
            t=v*p.h
            b=min(ny-1,int(v*ny))
            fy=v*ny-b
            line=[lerp(l,h,fy) for l,h in zip(ao[b],ao[b+1])]
            k=((p.bottom-GUTTER)*N+p.left+j if p.rotated else (p.bottom+j)*N+p.left-GUTTER)*4
            step=N*4 if p.rotated else 4
            for i in range(-GUTTER,p.pw+GUTTER):
                u=limit((i+.5)/p.pw)
                a=min(nx-1,int(u*nx))
                contact=lerp(line[a],line[a+1],u*nx-a)
                paint,rust=pigment(p,u*p.w,t,rng.random()*2-1)
                red,green,blue=p.color
                if rust:
                    red=lerp(red,91,rust)
                    green=lerp(green,73,rust)
                    blue=lerp(blue,59,rust)
                l=max(.17,paint)*contact
                buf[k]=min(248,int(red*l+.5))
                buf[k+1]=min(244,int(green*l+.5))
                buf[k+2]=min(237,int(blue*l+.5))
                k+=step
    # Blender can pack and export the original encoded JPEG data directly.
    im=bpy.data.images.new(m.name,width=N,height=N,alpha=False,float_buffer=False)
    im.colorspace_settings.name='sRGB'
    im.pixels.foreach_set(array('f',(c/255. for c in buf)))
    im.update()
    path=HERE/('.'+m.name+'-atlas.jpg')
    im.file_format='JPEG'
    im.filepath_raw=str(path)
    im.save(quality=88)
    im.pack()
    path.unlink()
    return im

def export(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    m=construct(name)
    root=mesh_object(m,paint(m))
    for obj in [root,*root.children]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=root
    bpy.context.view_layer.update()
    result=bpy.ops.export_scene.gltf(
        filepath=str(HERE/(name+'.glb')),export_format='GLB',
        use_selection=True,export_yup=True,export_apply=True,
        export_texcoords=True,export_normals=True,export_materials='EXPORT',
        export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
        export_keep_originals=False,export_cameras=False,export_lights=False,
        export_animations=False,export_skins=False,export_morph=False)
    assert result=={'FINISHED'}


# ---- Binary checks, re-import and report --------------------------------
def glb_parts(path):
    raw=path.read_bytes()
    magic,version,total,jlen,kind=struct.unpack_from('<4sIII4s',raw)
    assert (magic,version,total,kind)==(b'glTF',2,len(raw),b'JSON')
    doc=json.loads(raw[20:20+jlen])
    binary=raw[20+jlen:]
    assert struct.unpack_from('<I4s',binary)==(len(binary)-8,b'BIN\0')
    return doc,binary

def share_texture(path):
    # Blender 5.3 can emit a separate, identical sampler/source reference
    # for each material. Keep the single JPEG and point every slot to it.
    doc,binary=glb_parts(path)
    refs=doc['textures']
    assert all(t==refs[0] for t in refs) and len(doc['images'])==1
    assert refs[0]['source']==0
    doc['textures']=refs[:1]
    doc['images'][0]['name']=path.stem+'-atlas'
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
    body=json.dumps(doc,separators=(',',':')).encode('utf8')
    body+=b' '*(-len(body)%4)
    header=struct.pack('<4sIII4s',b'glTF',2,20+len(body)+len(binary),len(body),b'JSON')
    path.write_bytes(header+body+binary)

def validate(name):
    root_name,w,d,h,cap=SPEC[name]
    path=HERE/(name+'.glb')
    doc,binary=glb_parts(path)
    size=path.stat().st_size
    assert size<1000000
    assert len(doc['images'])==len(doc['textures'])==len(doc['buffers'])==1
    assert 'uri' not in doc['buffers'][0] and doc['textures'][0]['source']==0
    im=doc['images'][0]
    assert im['mimeType']=='image/jpeg' and 'uri' not in im and 'bufferView' in im
    view=doc['bufferViews'][im['bufferView']]
    start=8+view.get('byteOffset',0)
    jpg=binary[start:start+view['byteLength']]
    assert view['buffer']==0 and jpg.startswith(b'\xff\xd8') and jpg.endswith(b'\xff\xd9')
    assert not any(doc.get(k) for k in ('cameras','animations','skins','lights'))
    assert len(doc['materials'])<=5
    for mat in doc['materials']:
        pbr=mat['pbrMetallicRoughness']
        assert pbr['baseColorTexture']['index']==0
        assert pbr['roughnessFactor']>.7 and pbr['metallicFactor']==0
    counts=[]
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            assert p.get('mode',4)==4
            assert set(p['attributes'])=={'POSITION','NORMAL','TEXCOORD_0'}
            counts.append(doc['accessors'][p['indices']]['count'])
    assert all(c%3==0 for c in counts)
    # Load into empty Blender data each time, so material names are literal.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result=bpy.ops.import_scene.gltf(filepath=str(path),import_pack_images=True)
    assert result=={'FINISHED'}
    bpy.context.view_layer.update()
    objects=list(bpy.context.scene.objects)
    root=bpy.data.objects[root_name]
    meshes=[ob for ob in objects if ob.type=='MESH']
    assert len(objects)==len(meshes)+1 and len(meshes)==1
    assert root.type=='EMPTY' and root.parent is None
    assert root.matrix_world.translation.length<.00001
    assert all(o.parent==root and o.name==root_name+'_Body' for o in meshes)
    assert all(len(o.data.uv_layers)==1 for o in meshes)
    slots=[mat for o in meshes for mat in o.data.materials]
    mats=[mat.name for mat in slots]
    assert sorted(mats)==sorted(mat['name'] for mat in doc['materials'])
    images={node.image for mat in slots for node in mat.node_tree.nodes if node.type=='TEX_IMAGE'}
    assert len(images)==1 and tuple(next(iter(images)).size)==(N,N)
    tris=sum(len(o.data.loop_triangles) for o in meshes)
    assert tris==sum(counts)//3 and tris<=cap
    world=[o.matrix_world@v.co for o in meshes for v in o.data.vertices]
    pts=[(x,z,-y) for x,y,z in world]  # glTF XYZ
    lo=tuple(min(p[i] for p in pts) for i in range(3))
    hi=tuple(max(p[i] for p in pts) for i in range(3))
    assert max(abs(a-b) for a,b in zip(lo+hi,(-w/2,0,-d/2,w/2,h,d/2)))<.00001
    assert lo[1]>=0
    if name=='sandbags':
        assert max(z for x,y,z in pts if abs(x)<.1)>.19
        assert max(z for x,y,z in pts if abs(x)>.465)<0
    bb=lambda xyz:'('+', '.join(f'{n:.3f}' for n in xyz)+')'
    info=dict(file=path.name,size=size,tris=tris,cap=cap,lo=bb(lo),hi=bb(hi),
              span=' × '.join(f'{hi[i]-lo[i]:.3f}' for i in (0,2,1)),root=root_name,
              mesh=meshes[0].name,materials=(', '.join(mats[:-1])+' and ' if len(mats)>1 else '')+mats[-1],
              view=im['bufferView'])
    report('\nPASS',path.name, size,'bytes | triangles',tris,'/',cap)
    report('glTF bounds XYZ',info['lo'],'to',info['hi'],'| X × Z × Y',info['span'])
    for ob in objects:
        report(' ',ob.type,ob.name,'parent',ob.parent.name if ob.parent else None)
    report('Materials',info['materials'])
    report('JPEG 1024 × 1024 | bufferView',im['bufferView'],'| no uri | 1 texture | 1 UV map\n')
    return info

def notes(records,rendered=False):
    lines=['# Paris street props · Kit 3, group 4','',
           'One unit equals one tile. In glTF, +Z faces the street and +Y is up. '
           'Each empty sits at the centre of the footprint at ground level.','',
           '| Binary | X × Z × height (tiles) | Triangles / limit | Bytes |',
           '| --- | --- | ---: | ---: |']
    for rec in records:
        lines.append('| [{file}]({file}) | {span} | {tris:,} / {cap:,} | {size:,} |'.format(**rec))
    if len(records)<len(SPEC):
        lines.extend(['','Re-import checks are pending for '+', '.join(list(SPEC)[len(records):])+'.'])
    for rec in records:
        lines.extend(['','## {root}'.format(**rec),'',
            '- The glTF bounding box runs from `{lo}` to `{hi}` in XYZ order.'.format(**rec),
            '- `{root}` is an unparented empty. Its only child is the mesh `{mesh}`.'.format(**rec),
            '- The mesh uses {materials} with one UV map and one embedded 1024 × 1024 base-colour JPEG '
            'at quality 88. The image has `bufferView` {view} and no `uri`.'.format(**rec)])
    if len(records)==len(SPEC):
        lines.extend(['','## Verification','',
            'Blender '+bpy.app.version_string+' re-imported each GLB into empty scene data in a fresh process. '
            'The triangle counts agree with the binary index counts. Each file passed the bounds, origin, '
            'hierarchy, material, UV, image and file size checks. No cameras, lights or animation are included.',''])
        if rendered:
            lines.extend(['[The preview](preview.png) shows the curved wall, barricade and rubble from left to right. '
                          'The orthographic view looks down 50° from 25° to the right of the front. '
                          'Grid lines on the asphalt are one tile apart.','',
                          'All requested assets are included. The painted atlases carry the wear and contact '
                          'shading. The bent zinc uses a two-sided surface to keep its folds inexpensive.',''])
        else:
            lines.extend(['The preview render is pending.',''])
    lines.extend(['## Rebuild','',
        'Run this command in the asset folder. The script also starts the clean verification pass and renders the preview.',
        '', '```sh','/opt/homebrew/bin/blender -b --factory-startup --python build_defences.py','```',''])
    (HERE/'NOTES.md').write_text('\n'.join(lines),encoding='utf-8')

def review():
    records=[]
    for name in SPEC:
        records.append(validate(name))
        notes(records)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    roots=[]
    for n in ('sandbags','barricade','rubble-pile'):
        bpy.ops.import_scene.gltf(filepath=str(HERE/(n+'.glb')))
        roots.append(bpy.data.objects[SPEC[n][0]])
    bpy.context.view_layer.update()
    preview(roots)
    assert (HERE/'preview.png').stat().st_size>1000
    notes(records,True)

def main():
    if '--verify' in OPTIONS:
        review()
        return
    notes([])
    for name in SPEC:
        export(name)
        share_texture(HERE/(name+'.glb'))
        report('Wrote',name,(HERE/(name+'.glb')).stat().st_size,'bytes')
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(Path(__file__).resolve()),'--','--verify'],cwd=HERE,check=True)

if __name__=='__main__':
    main()
