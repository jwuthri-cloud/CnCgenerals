"""Build and inspect the Stride air arm's original two-seat scout helicopter.
Run with blender -b --factory-startup --python build.py
Options after -- are --check (import only), --preview (use existing GLB),
--no-render (rebuild and check), and --quick (smaller preview images).
"""
import bpy
import math, os, sys, struct, json, random, time
from math import sin, cos, pi, hypot, atan2
from mathutils import Vector, noise
from array import array
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
OUT = HERE / 'scout-helicopter.glb'
QUICK = '--quick' in sys.argv
N = 2048
START = time.time()
def log(*s):
    print('[%5.1fs]' % (time.time()-START),*s,flush=True)

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)

P,T,D,M,G = 'Paint','TeamColor','Dark','Metal','Glass'
PALETTE = {
    P: ((196,174,134),.79,.025), T: ((154,154,154),.79,.025),
    D: ((46,47,44),.62,.32), M: ((112,108,95),.53,.54),
    G: ((46,68,75),.155,.16)
}
def lerp(a,b,t): return a+(b-a)*t
def sat(x): return min(max(x,0.),1.)
def signpow(a,b): return math.copysign(abs(a)**b,a)

# Each cross-section loft becomes a continuous arc-length UV strip. Planar
# end caps get their own charts. All five mesh nodes use the same atlas.
class Mesh:
    def __init__(self,name,pivot=(0,0,0)):
        self.name,self.pivot=name,Vector(pivot)
        self.v=[]; self.f=[]; self.labels=[]; self.maps=[]; self.sm=[]
    def vertices(self,points):
        start=len(self.v)
        self.v.extend(map(Vector,points))
        return list(range(start,len(self.v)))
    def face(self,vi,uv,chart,label,smooth):
        self.f.append(vi)
        self.labels.append(label)
        self.maps.append((chart,uv))
        self.sm.append(smooth)
    def cap(self,ids,label,scale):
        a=self.v[ids[0]]
        b=max((self.v[i]-a for i in ids),key=lambda v:v.length_squared).normalized()
        c=max((b.cross(self.v[i]-a) for i in ids),key=lambda v:v.length_squared).normalized().cross(b)
        uv=[((self.v[i]-a).dot(b),(self.v[i]-a).dot(c)) for i in ids]
        self.face(ids,uv,Chart(uv,scale),label,False)
    def count(self): return sum(len(f)-2 for f in self.f)
    def object(self,parent):
        data=bpy.data.meshes.new(self.name+' skin')
        data.from_pydata([v-self.pivot for v in self.v],[],self.f)
        data.update()
        ob=bpy.data.objects.new(self.name,data)
        bpy.context.collection.objects.link(ob)
        ob.parent=parent; ob.location=self.pivot-parent.matrix_world.translation
        names=[k for k in PALETTE if any(l[0]==k for l in self.labels)]
        for k in names: data.materials.append(bpy.data.materials[k])
        uv=data.uv_layers.new(name='Atlas')
        for i,f in enumerate(data.polygons):
            f.material_index=names.index(self.labels[i][0]); f.use_smooth=self.sm[i]
            ch,uvs=self.maps[i]
            for j,p in zip(f.loop_indices,uvs):
                uv.data[j].uv=ch.map(*p)
        data.calc_loop_triangles()
        data.set_sharp_from_angle(angle=math.radians(48))
        self.obj=ob
        return ob

charts=[]
class Chart:
    def __init__(self,pts,scale):
        us,vs=zip(*pts)
        self.u=min(us); self.v=min(vs)
        self.du=max(max(us)-self.u,.0001); self.dv=max(max(vs)-self.v,.0001)
        self.scale=scale
        self.turn=self.dv>self.du
        charts.append(self)
    def size(self,density):
        w,h=[max(2,math.ceil(d*self.scale*density)) for d in (self.du,self.dv)]
        self.w=w; self.h=h
        return (h+8,w+8) if self.turn else (w+8,h+8)
    def map(self,u,v):
        u=(u-self.u)/self.du*self.w
        v=(v-self.v)/self.dv*self.h
        if self.turn: u,v=v,u
        return ((self.x+4+u)/N,(self.y+4+v)/N)

def pack():
    def fit(d):
        shelves=[]
        rects=[(*c.size(d),i,c) for i,c in enumerate(charts)]
        bottom=0
        for w,h,idx,ch in sorted(rects,key=lambda t:(-t[1],-t[0],t[2])):
            if w>N: return False
            slots=[s for s in shelves if s[0]+w<=N]
            if slots:
                row=max(slots,key=lambda s:s[0])
            else:
                if bottom+h>N: return False
                row=[0,bottom]; shelves.append(row); bottom+=h
            ch.x,ch.y=row
            row[0]+=w
        return True
    lo,hi=5,2500
    while hi-lo>1:
        mid=(lo+hi)//2
        if fit(mid): lo=mid
        else: hi=mid
    assert fit(lo)
    log('Atlas',len(charts),'islands,',lo,'texels/tile before priority weighting')

def loft(rings,mat=P,tag='skin',scale=.8,smooth=True,caps=True,
         bands=None,ends=None,split=(),reverse=False,along=None):
    # Ring normals determine winding, including on mirrored left/right parts.
    pts=[[Vector(v) for v in r] for r in rings]
    n=len(pts[0])
    idx=[mesh.vertices(p) for p in pts]
    centre=sum(pts[0],Vector())/n
    norm=sum(((p-centre).cross(q-centre) for p,q in zip(pts[0],pts[0][1:]+pts[0][:1])),Vector())
    direction=Vector(along) if along else sum(pts[-1],Vector())/n-centre
    flip=(norm.dot(direction)<0) != reverse
    def wind(a): return a[::-1] if flip else a
    if caps:
        ea,eb=ends or ((mat,tag),(mat,tag))
        if ea: mesh.cap(wind(idx[0][::-1]),ea,scale)
        if eb: mesh.cap(wind(idx[-1]),eb,scale)
    cuts=[0]+list(split)+[n]
    for s,e in zip(cuts,cuts[1:]):
        rows=[]; length=0
        for j,ring in enumerate(pts):
            if j:
                length+=sum((ring[k]-pts[j-1][k]).length for k in range(s,e))/(e-s)
            values=[0.]
            for k in range(s,e):
                values.append(values[-1]+(ring[k]-ring[(k+1)%n]).length)
            rows.append([(u-values[-1]*.5,length) for u in values])
        chart=Chart([xy for row in rows for xy in row],scale)
        for j in range(len(rings)-1):
            for i in range(s,e):
                ix=(i+1)%n
                v=[idx[j][i],idx[j][ix],idx[j+1][ix],idx[j+1][i]]
                a=i-s
                uv=[rows[j][a],rows[j][a+1],rows[j+1][a+1],rows[j+1][a]]
                label=bands(j,i) if bands else (mat,tag)
                if label: mesh.face(wind(v),wind(uv),chart,label,smooth)
    return idx

def tube(a,b,r,mat=D,tag='alloy',n=8,r2=None,scale=.46,smooth=True,caps=True):
    a,b=Vector(a),Vector(b)
    direction=(b-a).normalized()
    U=direction.orthogonal().normalized(); V=direction.cross(U)
    axes=[cos(i*2*pi/n)*U+sin(i*2*pi/n)*V for i in range(n)]
    loft([[a+u*r for u in axes],[b+u*(r if r2 is None else r2) for u in axes]],
         mat,tag,scale,smooth,caps)

def block(c,size,mat=P,tag='skin',bevel=0,scale=.55):
    x,y,z=c; w,l,h=(q/2 for q in size)
    b=min(bevel,w*.8,l*.8)
    base=[(-w,-l+b),(-w+b,-l),(w-b,-l),(w,-l+b),(w,l-b),(w-b,l),(-w+b,l),(-w,l-b)] if b else [(-w,-l),(w,-l),(w,l),(-w,l)]
    loft([[(x+i,y+j,z+k) for i,j in base] for k in (-h,h)],mat,tag,scale,False)

def ring(y,x,z,w,h,n=16,shape=1,skew=0):
    return [(x+w*signpow(sin(2*pi*i/n),shape),
             y+skew*signpow(-cos(2*pi*i/n),shape),
             z+h*signpow(-cos(2*pi*i/n),shape)) for i in range(n)]

def longpart(rows,mat=P,tag='skin',n=12,scale=.8,**kw):
    loft([ring(*row[:5],n,*row[5:]) for row in rows],mat,tag,scale,**kw)

ROOT='IraqScoutHelicopter'
PARENTS={ROOT:None,'Body':ROOT,'Rotor':'Body','TailRotor':'Body','Turret':'Body','Gun':'Turret'}
ORIGINS={ROOT:(0,0,0),'Body':(0,0,0),'Rotor':(0,0,.459),
         'TailRotor':(.052,.753,.262),'Turret':(0,-.589,.121),'Gun':(0,-.613,.088)}

def collar(z,r,zt,rt,mat=D,tag='casting',n=12,x=0,y=0):
    tube((x,y,z),(x,y,zt),r,mat,tag,n,rt,.7)

def strip(points,mat=P,tag='skin',scale=1.0):
    mesh.cap(mesh.vertices(points),(mat,tag),scale)

def sideplate(x1,x2,yz,mat=P,tag='skin',scale=1.0):
    loft([[(x,y,z) for y,z in yz] for x in (x1,x2)],mat,tag,scale,False)

def pipe(path,r,mat,tag,n=8):
    # Constant-section tubing, with bisectors at the knees.
    path=list(map(Vector,path))
    tangents=[(q-p).normalized() for p,q in zip(path,path[1:])]
    u=tangents[0].orthogonal().normalized()
    rows=[]
    for i,p in enumerate(path):
        nrm=(tangents[max(0,i-1)]+tangents[min(i,len(path)-2)]).normalized()
        v=nrm.cross(u).normalized()
        u=v.cross(nrm)
        rows.append([p+r*(cos(2*pi*j/n)*u+sin(2*pi*j/n)*v) for j in range(n)])
    loft(rows,mat,tag,.62)

# Coordinates of the lower shell. A short chisel nose, lowered window sills
# and high rear keel leave a large gap above the runners in profile.
FORE=[ # y, half width, underside, deck
    (-.678,.035,.142,.18),(-.663,.055,.132,.191),(-.621,.077,.118,.209),
    (-.562,.094,.108,.217),(-.524,.105,.1,.217),(-.426,.126,.088,.198),
    (-.343,.13,.082,.199),(-.158,.13,.081,.205)]
AFT=[ # station, beam, keel, shoulder, crown
    (-.158,.13,.081,.205,.363),(-.095,.13,.08,.207,.365),
    (-.024,.128,.086,.21,.361),(.057,.123,.094,.217,.345),
    (.144,.108,.116,.225,.317),(.214,.084,.147,.23,.289),
    (.283,.062,.181,.233,.271),(.342,.046,.196,.234,.267)]
def hull():
    def ring_low(y,w,lo,z):
        return [(0,y,lo),(.612*w,y,lo+.015*(z-lo)),(.845*w,y,lo+.157*(z-lo)),
                (.968*w,y,lo+.421*(z-lo)),(w,y,lo+.77*(z-lo)),(w,y,z)]
    def mirror(row):
        return row+[(-x,y,z) for x,y,z in row[-2:0:-1]]
    loft([mirror(ring_low(y,w,l,z)+[(0,y,z)]) for y,w,l,z in FORE],P,'fore',1.42,
        split=(5,7),bands=lambda j,i:(D,'floor') if 5<=i<7 and j>=4 else (P,'fore'))
    sections=[]
    for y,w,lo,z,c in AFT:
        f=sat((y+.158)/.4)
        row=ring_low(y,w,lo,z)
        row += [(.966*w,y,lerp(z,c,.425)),((.846-.05*f)*w,y,lerp(z,c,.762)),
                ((.685-.17*f)*w,y,lerp(z,c,.98-.12*f)),(0,y,c)]
        sections.append(mirror(row))
    loft(sections,P,'body',1.44,split=(5,13),ends=((D,'seat'),None))
    # Two low sponsons with inspection panels and narrow, angled shoulders.
    for s in (1,-1):
        rows=[]
        for y,x,b,t,inset in [(-.14,.124,.129,.184,.014),(-.103,.142,.118,.207,.025),
                (.018,.139,.125,.21,.026),(.119,.122,.15,.218,.027),
                (.178,.1,.18,.217,.023),(.199,.084,.19,.211,.023)]:
            rows.append([(s*u,y,v) for u,v in [(x-inset,b),(x-.008,b),(x,b+.007),
                          (x,t-.012),(x-.009,t),(x-inset,t)]])
        loft(rows,P,'cheek',1.3,False)
        block((s*.141,-.071,.177),(.006,.046,.017),M,'hinge',.002)
        block((s*.145,-.071,.178),(.004,.025,.005),D,'slot')
        # Under-door grab handle and hinges.
        block((s*.131,-.210,.181),(.004,.043,.012),D,'frame',.0015)
        block((s*.135,-.210,.185),(.007,.032,.006),M,'rim',.002)
        for y in (-.378,-.259):
            tube((s*.125,y-.012,.127),(s*.125,y+.012,.127),.004,M,'hinge',6)
        # Paired, recessed mesh coolers under the transmission shoulders.
        loft([[(s*x,y,z) for x,z in [(w-.011,b),(w+.005,b+.006),(w+.004,h-.008),(w-.011,h)]]
              for y,w,b,h in [(-.091,.126,.237,.294),(-.072,.126,.23,.302),
                              (.018,.121,.232,.295),(.052,.116,.239,.281)]],
             P,'cheek',1.16,False,bands=lambda j,i:(D,'radiator') if j==1 and i==1 else (P,'sidevent'))
        for j in range(6):
            y=-.067+j*.015
            x=.132-.00083*j
            tube((s*x,y,.239),(s*(x-.001),y+.005,.292-.001*j),.0023,M,'hinge',4)
    # Recessed chin window and tinted lens.
    block((0,-.678,.161),(.065,.012,.031),D,'frame',.005)
    block((0,-.685,.161),(.051,.005,.019),D,'lens',.0015,.94)
    block((.011,-.688,.161),(.004,.001,.018),M,'casting')
    block((0,-.674,.18),(.072,.028,.006),P,'fore',.006)
    # Raised surrounds and a pair of small upper door hinges.
    for s in (1,-1):
        tube((s*.112,-.19,.321),(s*.111,-.19,.335),.0042,M,'hinge',6)
        tube((s*.11,-.275,.329),(s*.109,-.275,.341),.0042,M,'hinge',6)
        tube((s*.113,-.19,.328),(s*.112,-.276,.334),.0025,P,'roof',5)
        # Short exposed catches at both ends of the side cover.
        for y,x in [(.026,.14),(.105,.127)]:
            block((s*x,y,.185),(.005,.009,.016),M,'hinge',.001)
    # A fine raised box along the lower keel.
    longpart([(-.473,0,.101,.043,.009,.6),(-.361,0,.087,.062,.015,.6),
              (.018,0,.093,.06,.014,.6),(.11,0,.113,.039,.009,.63)],P,'belly',8,.68)

def pane(points,out,lip=.004,mat=G,tag='glass'):
    # Planar panes with inset glass, a bevel at the glazing bead, and an
    # opaque flange. The border has constant physical width even on a rake.
    pts=[Vector(p) for p in points]
    nrm=(pts[1]-pts[0]).cross(pts[2]-pts[0]).normalized()
    if nrm.dot(Vector(out))<0:
        pts.reverse();nrm.negate()
    axes=[nrm.cross(q-p).normalized() for p,q in zip(pts,pts[1:]+pts[:1])]
    corners=[(p+q)/max(.12,1+p.dot(q)) for p,q in zip(axes[-1:]+axes[:-1],axes)]
    rows=[[p+a*w+nrm*z for p,a in zip(pts,corners)] for w,z in
          [(-.0004,0),(lip*.62,.0012),(lip,-.0018)]]
    idx=loft(rows,D,'frame',.77,False,caps=False,along=nrm)
    mesh.cap(idx[-1],(mat,tag),1.13)

def cabin():
    for s in (1,-1):
        def p(x,y,z):return (s*x,y,z)
        a=p(0,-.562,.217); b=p(.086,-.524,.217); c=p(.126,-.426,.198)
        d=p(.13,-.158,.205)
        e=p(0,-.367,.363); f=p(.086,-.329,.363)
        g=p(.1057,-.3072,.3337); h=p(.11,-.158,.3254)
        i=p(.089,-.158,.363); j=p(0,-.158,.363)
        pane([a,b,f,e],(s,-1,1),.0048)
        pane([b,c,g,f],(s,-1,.25),.004)
        # Angled door post between the forward and side windows.
        pane([c,d,h,g],(s,0,.2),.0054)
        pane([f,g,h,i],(s,0,1),.0038,P,'roof')
        # Small, high skylights tucked into the roof behind a deep sun brow.
        def cross(u,v):
            return Vector(e).lerp(Vector(j),v).lerp(Vector(f).lerp(Vector(i),v),u)
        def roofpiece(u0,u1,v0,v1,mat,tag):
            row=[cross(u0,v0),cross(u1,v0),cross(u1,v1),cross(u0,v1)]
            if s==-1: row.reverse()
            strip(row,mat,tag,1.18)
        roofpiece(0,1,0,.15,D,'glare')
        roofpiece(0,1,.81,1,P,'roof')
        roofpiece(0,.233,.15,.81,P,'roof')
        roofpiece(.923,1,.15,.81,P,'roof')
        pane([cross(u,v) for u,v in [(.233,.15),(.923,.15),(.923,.81),(.233,.81)]],
             (0,0,1),.0048)
        for start,end,r in [(a,b,.0047),(b,c,.0045),(c,d,.0056),(b,f,.0046),
                            (c,g,.0047),(e,f,.0048),(g,h,.0043),(d,h,.0065)]:
            tube(start,end,r,D,'frame',6)
        # Thin windshield wipers.
        tube(p(.077,-.528,.219),p(.049,-.464,.276),.0019,M,'casting',5)
        tube(p(.064,-.489,.253),p(.029,-.428,.309),.0021,D,'frame',5)
        # Side-by-side seat backs, coaming, shoulders, helmet and smoked visor.
        block(p(.056,-.231,.26),(.079,.044,.137),D,'seat',.009)
        block(p(.056,-.242,.323),(.064,.037,.041),D,'frame',.006)
        block(p(.056,-.291,.248),(.085,.087,.067),M,'suit',.019)
        longpart([(y,s*.056,z,w,h,.8) for y,z,w,h in [
                   (-.337,.297,.013,.015),(-.327,.299,.026,.025),
                   (-.302,.302,.031,.032),(-.28,.302,.027,.027),(-.273,.302,.014,.016)]],
                   P,'helmet',10,.6,bands=lambda j,i:(D,'visor') if j<2 and 2<=i<=7 else (P,'helmet'))
        tube(p(.077,-.304,.298),p(.09,-.304,.298),.014,D,'seat',8)
        block(p(.053,-.431,.222),(.084,.055,.047),D,'seat',.009)
    tube((0,-.562,.217),(0,-.367,.363),.0053,D,'frame',6)
    block((0,-.34,.216),(.024,.281,.029),D,'seat',.005)
    block((0,-.23,.361),(.032,.133,.012),P,'roof',.006,1.05)
    # Swept wire cutter and its brace.
    sideplate(-.003,.003,[(-.21,.365),(-.234,.406),(-.254,.42),(-.241,.394),
        (-.249,.395),(-.225,.365)],D,'casting')
    tube((0,-.199,.364),(0,-.23,.397),.0027,M,'hinge',5)

def engine():
    # A single power pod with swept intake shoulders and removable upper covers.
    # The curved roof starts above the panel joint on either side.
    sections=[(.021,.324,.046,.367),(.042,.318,.070,.398),(.083,.312,.08,.407),
              (.14,.302,.079,.405),(.222,.288,.068,.388),(.245,.285,.06,.38),
              (.272,.286,.05,.368)]
    rows=[]
    for y,b,w,t in sections:
        rows.append([(w*x,y,lerp(b,t,h)) for x,h in [
            (0,0),(.73,.08),(.958,.29),(1,.58),(.91,.802),(.70,.945),
            (.38,.994),(0,1),(-.38,.994),(-.7,.945),(-.91,.802),(-1,.58),
            (-.958,.29),(-.73,.08)]])
    def tags(j,i):
        if 1<=j<=3 and 5<=i<=8:return (T,'cowling')
        return (P,'cowling')
    loft(rows,P,'cowling',1.64,bands=tags,split=(4,10))
    for s in (-1,1):
        # Recessed inlet, dark lip and fixed slats over the mesh.
        x=s*.078
        rows=[]
        for y,u,z,w,h in [(.009,.063,.36,.011,.021),(.027,.067,.362,.023,.032),
                          (.056,.069,.358,.024,.034),(.095,.067,.35,.02,.035),(.138,.061,.337,.018,.029)]:
            rows.append(ring(y,s*u,z,w,h,10,.7,.007))
        loft(rows,P,'inlet',1.22,bands=lambda j,i: (D,'lip') if j==0 else (P,'inlet'),
            ends=((D,'void'),(P,'inlet')))
        sideplate(x,s*.094,[(.029,.349),(.035,.38),(.05,.387),(.082,.372),(.082,.334),(.04,.333)],D,'radiator')
        for j in range(5):
            y=.038+j*.009
            tube((s*.095,y,.337),(s*.095,y+.004,.38-.002*j),.0021,M,'rim',5)
        # Long shoulder channels running into the boom.
        rows=[]
        for y,x,z,w,h in [(.05,.098,.257,.025,.035),(.124,.089,.259,.026,.037),
                       (.21,.074,.254,.02,.031),(.275,.055,.244,.011,.022),(.326,.044,.236,.005,.011)]:
            rows.append(ring(y,x*s,z,w,h,8,.68))
        loft(rows,P,'duct',1.3)
        for y,w,z in [(.101,.061,.393),(.199,.055,.38)]:
            block((w*s,y,z),(.009,.024,.007),M,'hinge',.0018)
    # Narrow mount carried through into the tapering fairing.
    longpart([(.151,0,.304,.055,.025,.58),(.205,0,.293,.049,.027,.62),
              (.257,0,.283,.036,.022,.64),(.273,0,.279,.029,.013,.72)],M,'cowlsill',10,1.08)
    # Double walled swept exhaust with a recessed black interior.
    exhaust=[(.246,.33,.044,.04),(.268,.33,.046,.039),(.281,.33,.044,.038),
             (.326,.334,.039,.034),(.329,.334,.035,.03),(.278,.33,.039,.034)]
    loft([ring(y,0,z,w,h,16,.87,.007) for y,z,w,h in exhaust],D,'nozzle',1.14,
         bands=lambda j,i:[(M,'heat'),(D,'nozzle'),(D,'nozzle'),(M,'heat'),(D,'soot')][j],
         ends=(None,(D,'void')),along=(0,1,0),split=(4,12))
    # Folded trailing lip to catch the light against the dark inner wall.
    loft([ring(y,0,.334,w,h,16,.87,.007) for y,w,h in [(.32,.0406,.035),(.327,.04,.0347),
           (.3295,.035,.0301)]],M,'heat',.92,caps=False,along=(0,1,0))
    # Tapered transmission housing and the stationary base of the rotor.
    longpart([(-.159,0,.348,.034,.016,.7),(-.109,0,.353,.057,.03,.73),
              (-.045,0,.357,.061,.034,.73),(.036,0,.36,.058,.034,.8),
              (.078,0,.359,.051,.029)],P,'gearbox',12,1.4)
    collar(.368,.048,.395,.043,P,'gearbox')
    collar(.394,.042,.4,.041,D,'lip')
    collar(.4,.031,.409,.029,M,'rim')
    collar(.402,.016,.451,.014,D,'casting',10)
    collar(.416,.032,.423,.032,M,'hub')
    collar(.423,.03,.427,.024,D,'hub')
    for s in (1,-1):
        tube((s*.041,-.017,.378),(s*.023,-.01,.422),.0037,M,'piston',6)

def boom():
    # Long, rising and continuously tapered tail cone, with a separate spine.
    rows=[(.236,.228,.068,.062),(.312,.23,.049,.04),(.39,.232,.041,.036),
          (.48,.237,.035,.031),(.631,.247,.025,.024),
          (.705,.252,.021,.022),(.754,.259,.022,.024),(.79,.262,.017,.019),(.809,.263,.008,.011)]
    longpart([(y,0,z,w,h,.865) for y,z,w,h in rows],P,'boom',12,1.42,split=(3,9))
    longpart([(y,0,z+h,w*.31,.007,.73) for y,z,w,h in rows[:-2]],P,'spine',6,1.17)
    # Thin reinforcement at the tail joint, with fasteners on both sides.
    longpart([(.521,0,.2397,.0336,.0302,.865),(.526,0,.24,.034,.0305,.865),
              (.536,0,.2408,.0333,.0301,.865),(.54,0,.241,.0327,.0296,.865)],
              P,'joint',12,1.19,caps=False)
    # A tall swept fin. The colour band continues around the leading edge.
    def foil(z,front,rear,w):
        return [(x*w,lerp(front,rear,t),z) for x,t in
                [(0,0),(.7,.044),(1,.22),(.74,.613),(.24,1),(-.24,1),(-.74,.613),(-1,.22),(-.7,.044)]]
    rows=[(.227,.672,.762,.013),(.25,.652,.796,.017),(.284,.692,.809,.016),
          (.34,.74,.835,.012),(.375,.769,.851,.011),(.417,.8,.873,.01)]
    loft([foil(*r) for r in rows],P,'fin',1.45,split=(5,),
         bands=lambda j,i:(T,'fin') if j==3 else (P,'fin'))
    # Short ventral extension and tail bumper.
    loft([foil(*r) for r in [(.156,.762,.8,.005),(.212,.716,.782,.01),(.248,.698,.77,.012)]],
         P,'finbase',1.25)
    tube((0,.781,.161),(0,.829,.111),.0036,M,'rim',6)
    tube((0,.829,.111),(0,.847,.111),.0036,D,'casting',6)
    for s in (-1,1):
        rows=[]
        for x,f,b,z,t in [(0,.778,.879,.415,.01),(.025,.783,.88,.415,.0094),
                           (.14,.822,.899,.419,.006),(.163,.833,.9,.42,.0048)]:
            rows.append([(s*x,lerp(f,b,u),z+v*t) for u,v in
                        [(0,0),(.055,.69),(.247,1),(.72,.56),(1,.168),(1,-.18),(.282,-.86),(.047,-.61)]])
        loft(rows,T,'tailplane',1.58,bands=lambda j,i:(P if j==0 else T,'tailplane'),split=(4,))
        sideplate(.16*s,.166*s,[(.828,.415),(.856,.446),(.882,.446),(.90,.418),
                   (.899,.398),(.88,.396),(.856,.412)],P,'endplate',1.3)
    # With the aircraft pointing down Blender Y, port is positive X.
    tube((-.026,.753,.262),(.032,.753,.262),.021,P,'finbase',10,.018)
    tube((.027,.753,.262),(.041,.753,.262),.016,M,'hub',10,.013)
    tube((.039,.753,.262),(.054,.753,.262),.008,D,'hub',8)
    # Two slim aerials well below the rotor plane.
    sideplate(-.0035,.0035,[(.472,.264),(.496,.305),(.504,.306),(.497,.265)],D,'casting')
    tube((0,.496,.294),(0,.544,.368),.002,D,'casting',5,.0009)
    sideplate(-.004,.004,[(.127,.114),(.154,.056),(.17,.056),(.164,.132)],D,'casting')
    tube((-.010,.775,.265),(-.019,.869,.274),.0023,D,'casting',6,.001)

def undercarriage():
    # Bent rear and forward arches, runner shoes and paired boarding steps.
    for y in (-.353,.077):
        pipe([(s*x,y+offset,z) for s in (-1,1)
              for x,offset,z in ([ (.162,.011,.013),(.153,.008,.033),(.125,0,.093),
                  (.107,0,.108),(.079,0,.11)][::-s])],.0086,P,'leg',8)
        for s in (1,-1):
            block((s*.161,y+.011,.018),(.024,.037,.019),M,'leg',.004)
            block((s*.108,y,.107),(.037,.062,.023),P,'leg',.005)
    for s in (1,-1):
        # Ring sampled at the bottom to keep the entire flat run on z=0.
        longpart([(y,s*.162,z,r,r) for y,z,r in [(-.55,.062,.0075),
                  (-.532,.039,.009),(-.504,.018,.0095),(-.469,.0095,.0095),
                  (.178,.0095,.0095),(.21,.013,.008)]],M,'runner',8,.92,
                  bands=lambda j,i:(D,'shoe') if j==0 or j==4 or i in (0,7) else (M,'runner'))
        for y in (-.43,.118):
            block((s*.162,y,.005),(.022,.055,.01),D,'shoe',.004)
        for y in (-.31,-.145):
            tube((s*.109,y,.119),(s*.165,y,.067),.004,M,'leg',6)
        block((s*.158,-.228,.068),(.031,.199,.009),P,'step',.008,1.1)
        block((s*.161,-.228,.073),(.018,.178,.003),D,'tread',.005,1.1)
        tube((s*.16,-.31,.063),(s*.158,-.339,.025),.0037,M,'leg',5)

def rotor():
    # Low exposed four-arm head. One blade is aligned exactly down the boom.
    collar(.438,.022,.453,.029,D,'hub')
    collar(.45,.029,.467,.03,D,'hub')
    collar(.467,.03,.472,.024,M,'rim')
    collar(.472,.019,.48,.016,D,'hub',8)
    for x,y in [(1,0),(0,1),(-1,0),(0,-1)]:
        def pos(r,t,z):return (r*x-t*y,r*y+t*x,z)
        tube(pos(.017,0,.459),pos(.072,0,.459),.011,D,'hub',8)
        tube(pos(.044,0,.459),pos(.058,0,.459),.014,M,'rim',8)
        tube(pos(.038,.014,.459),pos(.018,.012,.422),.003,M,'piston',5)
        tube(pos(.022,.018,.457),pos(.053,.014,.457),.0036,M,'casting',5)
        tube(pos(.034,0,.465),pos(.034,0,.473),.006,M,'hinge',6)
        # Squared blade cuffs with two recessed pins.
        side=[(.069,-.012),(.09,-.015),(.115,-.011),(.115,.011),(.09,.015),(.069,.012)]
        loft([[pos(r,t,z) for r,t in side] for z in (.451,.467)],D,'hub',.92,False)
        for r in (.08,.099):
            tube(pos(r,0,.466),pos(r,0,.47),.004,M,'hinge',6)
        rows=[]
        for r,lead,trail,z,th in [(.094,-.009,.009,.459,.005),(.13,-.019,.019,.459,.005),
                (.532,-.018,.019,.458,.0045),(.633,-.018,.017,.456,.0042),
                (.689,-.023,.008,.454,.0035),(.7,-.021,.001,.453,.0025)]:
            rows.append([pos(r,lerp(lead,trail,u),z+t*th) for u,t in [
                (0,-.27),(.14,.56),(.68,.88),(.91,.58),(1,.04),(.94,-.49),(.13,-.70)]])
        loft(rows,D,'blade',1.09,split=(4,),bands=lambda j,i:(M,'bladeedge') if i in (3,4) else (D,'blade'))

def tailrotor():
    x,y,z=ORIGINS['TailRotor']
    tube((x-.009,y,z),(x+.009,y,z),.013,D,'hub',10)
    tube((x+.009,y,z),(x+.014,y,z),.008,M,'rim',8,.005)
    for s in (1,-1):
        def pos(u,v,w):
            return (x+w,y+s*(.96*u-.28*v),z+s*(.28*u+.96*v))
        tube(pos(.006,0,0),pos(.032,0,0),.0055,M,'rim',7)
        rows=[]
        for r,a,b in [(.023,-.005,.005),(.036,-.011,.011),(.114,-.012,.008),(.123,-.011,.002)]:
            rows.append([pos(r,lerp(a,b,u),t*.0025) for u,t in
                        [(0,0),(.35,.87),(.95,.5),(1,0),(.4,-.89)]])
        loft(rows,D,'blade',1.12,False)

def chin():
    # Stylized exterior geometry only, split for the game's two named pivots.
    collar(.115,.04,.132,.042,D,'casting',12,0,-.589)
    collar(.109,.043,.117,.041,M,'rim',12,0,-.589)
    collar(.079,.035,.11,.044,P,'chin',12,0,-.589)
    collar(.066,.023,.079,.035,P,'chin',12,0,-.589)
    for s in (-1,1):
        sideplate(.025*s,.039*s,[(-.589,.11),(-.623,.107),(-.629,.087),
                            (-.616,.069),(-.586,.073)],P,'chin')
        tube((.038*s,-.613,.088),(.043*s,-.613,.088),.011,D,'casting',8)
        tube((.043*s,-.613,.088),(.045*s,-.613,.088),.006,M,'rim',6)

def twins():
    block((0,-.619,.088),(.049,.042,.031),D,'casting',.005)
    for x in (-.016,.016):
        longpart([(y,x,.088,r,r) for y,r in [(-.7,.0065),(-.682,.0065),
                   (-.681,.0045),(-.651,.0045),(-.649,.007),(-.631,.007)]],
                   D,'muzzle',8,.76,ends=((D,'void'),None))

def model():
    global mesh
    charts.clear()
    parts=[]
    for name,functions in [('Body',(hull,cabin,engine,boom,undercarriage)),
                            ('Rotor',(rotor,)),('TailRotor',(tailrotor,)),
                            ('Turret',(chin,)),('Gun',(twins,))]:
        mesh=Mesh(name,ORIGINS[name])
        for func in functions:
            func()
            log(func.__name__,mesh.count())
        parts.append(mesh)
    log('Total triangles',sum(p.count() for p in parts))
    pack()
    return parts

def empty(name,parent=None,loc=(0,0,0)):
    obj=bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(obj)
    obj.parent=parent; obj.location=loc
    obj.empty_display_size=.02
    return obj

def rgb(s):
    return tuple((u/255/12.92 if u<=10 else ((u/255+.055)/1.055)**2.4) for u in s)+(1.,)

def make_materials():
    for name,(base,rough,metallic) in PALETTE.items():
        mat=bpy.data.materials.new(name)
        bs=mat.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=rgb(base)
        bs.inputs['Roughness'].default_value=rough
        bs.inputs['Metallic'].default_value=metallic
        if name==G:
            bs.inputs['IOR'].default_value=1.49
            bs.inputs['Alpha'].default_value=.68
            mat.surface_render_method='BLENDED'
            mat.use_transparency_overlap=False
        mat.diffuse_color=rgb(base)
        mat.use_backface_culling=True

def assemble():
    clear()
    make_materials()
    parts=model()
    nodes={ROOT:empty(ROOT)}
    for p in parts:
        nodes[p.name]=p.object(nodes[PARENTS[p.name]])
        bpy.context.view_layer.update()
    return parts

def light_scene():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=4 if QUICK else 8
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=5
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=3
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.062
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.resolution_percentage=100
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-.25
    world=bpy.data.worlds.new('Pale afternoon sky')
    sc.world=world
    tree=world.node_tree
    back=tree.nodes.get('Background')
    back.inputs[0].default_value=(.69,.805,1.,1)
    back.inputs[1].default_value=.68
    # Broad bright sky on one side gives the canopy a legible reflection.
    tc=tree.nodes.new('ShaderNodeTexCoord')
    dot=tree.nodes.new('ShaderNodeVectorMath'); dot.operation='DOT_PRODUCT'
    dot.inputs[1].default_value=(.32,.39,.864)
    tree.links.new(tc.outputs['Normal'],dot.inputs[0])
    ramp=tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.82
    ramp.color_ramp.elements[0].color=(.69,.805,1,1)
    ramp.color_ramp.elements[1].position=.99
    ramp.color_ramp.elements[1].color=(3,3.3,3.6,1)
    tree.links.new(dot.outputs['Value'],ramp.inputs[0]); tree.links.new(ramp.outputs[0],back.inputs[0])
    sun=bpy.data.lights.new('Sun','SUN')
    sun.energy=5.45; sun.color=(1,.905,.776); sun.angle=math.radians(2.75)
    lamp=bpy.data.objects.new('Sun',sun); sc.collection.objects.link(lamp)
    lamp.rotation_euler=Vector((-.84,-.46,1.79)).to_track_quat('Z','Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,-.0002))
    sand=bpy.context.object
    mat=bpy.data.materials.new('Preview sand')
    sand.data.materials.append(mat)
    tree=mat.node_tree; node=tree.nodes.new; link=tree.links.new
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.96
    v=node('ShaderNodeTexCoord').outputs['Object']
    def grit(freq,detail):
        t=node('ShaderNodeTexNoise')
        link(v,t.inputs['Vector']); t.inputs['Scale'].default_value=freq
        t.inputs['Detail'].default_value=detail
        t.inputs['Roughness'].default_value=.71
        return t.outputs['Fac']
    def mathnode(a,b,op='MULTIPLY'):
        p=node('ShaderNodeMath'); p.operation=op; link(a,p.inputs[0])
        if isinstance(b,(int,float)): p.inputs[1].default_value=b
        else: link(b,p.inputs[1])
        return p.outputs[0]
    fine=grit(565,1.4)
    multi=mathnode(mathnode(grit(4,6),.47),mathnode(grit(57,4),.18),'ADD')
    m=mathnode(multi,mathnode(fine,.35),'ADD')
    grad=node('ShaderNodeValToRGB')
    left,right=grad.color_ramp.elements
    left.position=.28; left.color=rgb((119,93,69))
    right.position=.71; right.color=rgb((202,174,137))
    link(m,grad.inputs[0]); link(grad.outputs[0],bs.inputs[0])
    bump=node('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.27
    bump.inputs['Distance'].default_value=.00075
    link(fine,bump.inputs['Height']); link(bump.outputs[0],bs.inputs['Normal'])
    cam=bpy.data.cameras.new('Orthographic')
    ob=bpy.data.objects.new('View',cam); sc.collection.objects.link(ob); sc.camera=ob
    cam.type='ORTHO'; cam.clip_start=.01
    return sc,ob

def scan(tri,width,height):
    (ax,ay),(bx,by),(cx,cy)=tri
    det=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax)
    if abs(det)<1e-10: return
    db=(cy-ay)/det; dc=(ay-by)/det
    edges=[(p,q) if p[1]<q[1] else (q,p) for p,q in zip(tri,tri[1:]+tri[:1]) if abs(p[1]-q[1])>1e-10]
    for j in range(max(0,math.ceil(min(ay,by,cy)-.5)),min(height,math.ceil(max(ay,by,cy)-.5))):
        y=j+.5
        xx=[x0+(y-y0)*(x1-x0)/(y1-y0) for (x0,y0),(x1,y1) in edges if y0<=y<y1]
        if len(xx)!=2: continue
        lo=max(0,math.ceil(min(xx)-.5)); hi=min(width,math.ceil(max(xx)-.5))
        if lo>=hi:continue
        b=((lo+.5-ax)*(cy-ay)-(y-ay)*(cx-ax))/det
        c=((y-ay)*(bx-ax)-(lo+.5-ax)*(by-ay))/det
        yield j*width+lo,hi-lo,b,c,db,dc

def projected(objects):
    w=1500; h=1800
    depth=array('f',[-99])*(w*h); cover=bytearray(w*h)
    for ob in objects:
        data=ob.data
        data.calc_loop_triangles()
        vs=[ob.matrix_world@v.co for v in data.vertices]
        for f in data.loop_triangles:
            a,b,c=[vs[i] for i in f.vertices]
            tri=[(v.x*1000+w/2,(v.y-.1)*1000+h/2) for v in (a,b,c)]
            val={T:2,P:3}.get(data.materials[f.material_index].name,1)
            z0=a.z; dz1=b.z-a.z; dz2=c.z-a.z
            for start,count,u,v,du,dv in scan(tri,w,h):
                z=z0+dz1*u+dz2*v; inc=dz1*du+dz2*dv
                for i in range(start,start+count):
                    if z>depth[i]:
                        depth[i]=z;cover[i]=val
                    z+=inc
    ratio=100*cover.count(2)/(w*h-cover.count(0))
    log('Visible TeamColor %.3f%%'%ratio)
    paint_area=0; mask=0.
    for i,c in enumerate(cover):
        if c!=3:continue
        x=(i%w+.5-w*.5)*.001
        y=(i//w+.5-h*.5)*.001+.1
        z=depth[i]
        if glare(abs(x),y,z)>.5:continue
        mask+=brown(x,y,noise.noise((x*16,y*16,z*16)),noise.noise((x*75,y*75,z*75)))
        paint_area+=1
    tint=100*mask/paint_area
    log('Visible light brown %.3f%% of two-tone paint'%tint)
    return ratio,tint


# Texture painting is evaluated in aircraft space, then sampled back through
# each triangle's UV coordinates. Distances below are measured in game tiles.
def seam(d,strength=1):
    d=abs(d)
    if d>=.0075: return 0
    return strength*(.074*(1-d/.0075)+.32*max(0,1-d/.00162))

def fasten(d,t,space=.022):
    if abs(d)>.0027: return 0
    dist=hypot(d,(t+space*.5)%space-space*.5)
    return .338*sat((.00225-dist)/.0012)

def hatch(x,y,w,h,r=.005):
    # Rounded-rectangle signed distance, with a grime line and recessed bolts.
    x=abs(x); y=abs(y)
    if x>w+.008 or y>h+.008:return 0
    a=x-w+r; b=y-h+r
    d=hypot(max(0,a),max(0,b))+min(max(a,b),0)-r
    v=seam(d,.95)
    if d<0:
        v+=.042
        if hypot(x-w+.0055,y-h+.0055)<.002: v+=.28
    return v

def louver(x,y,w,h,spacing=.0085):
    ax=abs(x)
    if ax>w+.009 or y<-.012 or y>h+.12: return 0
    if y>h:
        return .195*(1-(y-h)/.12)**2*sat((w+.006-ax)/.009)*(.73+.27*sin(604*x))
    if ax>w or y<0: return .045*sat(1-(max(ax-w,-y))/.008)
    t=y%spacing/spacing
    return (.132+.56*sat(3*t)*sat((.77-t)*6))*sat((w-ax)/.0025)


def render():
    sc,cam=light_scene()
    for planview in (True,False):
        if planview:
            sc.render.resolution_x,sc.render.resolution_y=(860,970) if QUICK else (1440,1620)
            cam.rotation_euler=(0,0,pi)
            cam.location=(.093,.156,5); cam.data.ortho_scale=2.044
        else:
            sc.render.resolution_x,sc.render.resolution_y=(1100,900) if QUICK else (1804,1476)
            direction=Vector((.835,-.55,math.tan(math.radians(50)))).normalized()
            orient=direction.to_track_quat('Z','Y')
            cam.rotation_euler=orient.to_euler()
            pts=[orient.inverted()@(o.matrix_world@v.co) for o in sc.objects if o.name in PARENTS and o.type=='MESH' for v in o.data.vertices]
            xmax,xmin=max(q.x for q in pts),min(q.x for q in pts)
            ymax,ymin=max(q.y for q in pts),min(q.y for q in pts)
            cam.location=orient@Vector(((xmin+xmax)/2+.075,(ymin+ymax)/2-.144,5))
            cam.data.ortho_scale=max((xmax-xmin)*1.255,(ymax-ymin+.328)*11/9*1.11)
        name='preview-top.png' if planview else 'preview.png'
        sc.render.filepath=str(HERE/name)
        log('Rendering',name)
        bpy.ops.render.render(write_still=True)

def fore_panels(a,y,z):
    v=seam(y+.634,.73)+seam(y+.531,.94)+fasten(y+.538,z+a)
    v+=.17*sat((-.649-y)/.029)
    if y<-.49:
        v+=seam(z-.155,.77)+fasten(z-.149,y,.016)
        v+=hatch(y+.581,z-.175,.027,.011,.004)
        if z>.198:v+=.09*sat((.104-a)/.06)*sat((y+.59)/.043)
    else:
        # Winged door outline sweeps up from the lower sill to the front post.
        s=y+.426-.61*(.199-z)
        v+=seam(s,1.42)+fasten(s+.007,z,.018)
        if s>0:
            v+=seam(z-.126,1.35)+fasten(z-.133,y,.019)
            v+=seam(z-.192,.8)+seam(y+.171,1.39)+fasten(y+.18,z)
            v+=hatch(y+.293,z-.165,.034,.014,.006)
            v+=.035 if z<.125 or y>-.172 else 0
        else:
            v+=seam(y+.483,.81)+hatch(y+.458,z-.142,.013,.02)
    v+=seam(z-.109,.72)
    if a<.086:v+=seam(a-.04,.64)+hatch(y+.32,a-.052,.078,.018)
    return v

def body_panels(a,y,z):
    v=seam(y+.142,1.24)+fasten(y+.135,z+a,.016)
    v+=seam(y+.031,.78)+seam(y-.069+(z-.237)*.35)+seam(y-.166)+seam(y-.258)
    v+=fasten(y-.174,z+a)+seam(z-.216,.96)+fasten(z-.222,y)
    v+=seam(z-.141)+seam(z-.316,.94)+fasten(z-.322,y,.018)
    if z>.31:
        v+=seam(a-.081,.78)+fasten(a-.074,y,.017)
        v+=hatch(y+.088,a-.075,.029,.018,.004)
        v+=.155*sat((.068-a)/.026)
    elif z>.216:
        v+=hatch(y-.089,z-.264,.025,.023)
        v+=seam(hypot(y-.139,z-.244)-.012)
        v+=.14*sat((.026-y)/.086)*sat((z-.219)/.014)*sat((.31-z)/.026)
    else:
        v+=hatch(y+.067,z-.142,.04,.032,.007)
        v+=hatch(y-.156,z-.18,.032,.019,.006)
        v+=.145*sat((.19-y)/.08)*sat((a-.073)/.038)
    v+=.154*sat((y-.186)/.12)*sat((z-.236)/.024)
    return v

def pod_panels(a,y,z):
    v=seam(y-.042,.94)+seam(y-.083,.83)+fasten(y-.091,a+z)+seam(y-.222,1.16)
    v+=fasten(y-.215,a+z,.016)+seam(y-.145,.7)+seam(y-.261,1.36)
    v+=.25*sat((y-.225)/.045)+.145*sat((.072-y)/.036)
    if z>.373:
        v+=seam(a-.048)+fasten(a-.042,y,.017)
        v+=hatch(a,y-.141,.035,.041,.007)
        v+=louver(a,y-.124,.026,.042,.0084)
    else:
        v+=seam(z-.33,.82)+hatch(y-.164,z-.351,.041,.017,.005)
        v+=fasten(z-.324,y)+seam(z-.314,.67)
        if y<.13:v+=.185*sat((.128-y)/.049)
    return v

def panel(tag,a,y,z):
    if tag=='fore':return fore_panels(a,y,z)
    if tag=='body':return body_panels(a,y,z)
    if tag=='joint':return .085+fasten(y-.531,z+a,.015)+seam(y-.536,.77)
    if tag=='cowling':return pod_panels(a,y,z)
    if tag=='roof':
        return seam(y+.214)+seam(y+.278,.8)+fasten(a-.093,y,.014)+.116*sat((a-.093)/.018)
    if tag=='gearbox':
        v=seam(y+.071)+seam(y-.021)+fasten(y+.065,a,.016)
        v+=hatch(a,y+.108,.027,.021)+louver(a,y+.119,.018,.021,.007)
        return v+.19*sat((.064-hypot(a,y))/.036)
    if tag=='inlet':
        return .15*sat((.058-y)/.041)+seam(y-.043)+fasten(y-.05,z)
    if tag=='cheek':
        v=seam(y+.106)+seam(y-.019)+seam(y-.117)
        v+=fasten(y+.099,z)+fasten(y-.025,z)+seam(z-.196,.85)
        v+=hatch(y+.044,z-.164,.049,.026)+hatch(y-.069,z-.179,.032,.022)
        return v+.14*sat((y-.126)/.062)
    if tag=='duct':
        return seam(y-.126)+seam(y-.208)+fasten(y-.201,z)+louver(z-.26,y-.146,.014,.035,.007)+.056
    if tag=='boom' or tag=='spine':
        u=z-.234-(y-.391)*.071
        v=seam(y-.317,1.23)+seam(y-.393)+seam(y-.531)+seam(y-.672,1.24)
        v+=fasten(y-.386,u+a,.016)+fasten(y-.538,u+a,.016)+fasten(y-.665,u+a,.018)
        v+=hatch(y-.448,u-.006,.029,.013,.004)+seam(u+.009,.84)
        v+=hatch(y-.584,u-.001,.021,.012,.005)+seam(y-.732)
        if tag=='spine':v+=seam(y-.472)+seam(y-.602)+.105*sat(a/.012)
        # Brown-black wake strongest on the upper boom just aft of the outlet.
        w=sat((.548-y)/.235)**1.77*sat((u+.01)/.038)
        return v+w*(.56+.061*cos(a*433))+.14*sat((y-.658)/.055)
    if tag in ('fin','finbase'):
        t=(z-.247)
        v=seam(y-.766-t*.435,1.27)+fasten(y-.76-t*.435,z,.016)
        v+=seam(z-.34)+seam(z-.375)+seam(z-.294)
        v+=fasten(z-.334,y,.017)+seam(y-.685-t*.82)
        v+=hatch(y-.758,z-.314,.017,.012,.004)
        return v+.162*sat((z-.382)/.034)+.22*sat((.04-hypot(y-.753,z-.262))/.025)
    if tag=='tailplane':
        f=.783+.345*(a-.025); b=.88+.16*(a-.025)
        v=seam(y-f-.012)+fasten(y-f-.017,a,.018)
        v+=seam(y-b+.023,1.27)+fasten(y-b+.029,a,.018)
        v+=seam(a-.025)+seam(a-.118,.85)+fasten(a-.111,y,.017)
        v+=hatch(a-.07,y-.837,.017,.011,.005)
        return v+.18*sat((f+.016-y)/.016)+.215*sat((a-.145)/.018)+.139*sat((.034-a)/.021)
    if tag=='endplate':return .062+seam(y-.873)+fasten(z-.419,y,.016)
    if tag=='belly':return .1+seam(y+.225)+fasten(a-.036,y)
    if tag=='chin':return seam(z-.106,.86)+fasten(z-.099,y,.014)
    if tag in ('nozzle','heat'):
        phase=(atan2(z-.331,a)*2.54648)%1
        return .18*phase+.35*sat(1-abs(phase-.5)*11)+seam(y-.298)+seam(y-.321)+.18*sat((y-.31)/.017)
    if tag in ('blade','bladeedge'):
        r=max(a,abs(y)); u=min(a,abs(y))
        if z<.42:return .07
        return seam(r-.146,.94)+seam(r-.606,.85)+seam(r-.657,.74)+.16*sat((u-.012)/.009)+.12*sat((.155-r)/.06)
    if tag=='radiator':return .45*(.5+.5*cos(z*1500))+.27*(.5+.5*cos(y*1600))
    if tag=='runner':return .07+.17*sat((.064-min(abs(y+.34),abs(y-.09)))/.051)+seam(y+.486)
    if tag=='tread':return .262*(.5+.5*cos(y*881))+.132*sat((a-.166)/.003)
    return 0

SOURCES={'seat':(43,42,37),'glass':(41,61,71),'lip':(52,52,48),'frame':(55,55,51),
    'soot':(31,29,26),'shoe':(48,46,41),'heat':(96,88,76),'floor':(36,37,34),
    'piston':(168,163,149),'void':(17,17,16),'helmet':(148,143,114),'suit':(87,84,68),
    'muzzle':(39,39,36),'visor':(23,28,27),'nozzle':(63,61,56),'casting':(48,47,42),
    'rim':(118,112,94),'hinge':(128,119,99),'glare':(58,56,51),'runner':(104,99,86),
    'blade':(66,66,60),'bladeedge':(92,90,79),'slot':(33,33,28),'radiator':(38,36,33)}

def brown(x,y,coarse=0,mid=0):
    # Air-arm ribbons, adjusted to the shorter length and slender beam.
    track=y+.43*x+.046*sin(16*x+7*y)+.021*sin(31*x-11*y)+.02*cos(18*y+4*x)
    track+=.006*coarse+.0018*mid
    t=abs((track-.066)%.36-.18)
    width=.064+.012*sin(11*x-7*y)+.009*cos(y*14+16*x)
    return sat(.5+(width-t)/.021)

def glare(a,y,z):
    if y>-.514 or z<.178:return 0
    border=min(.077,.023+.41*(y+.678))
    return sat((border-a)/.002)*sat((z-.178)/.009)

def paint(mat,tag,x,y,z,nz,grain):
    a=abs(x)
    if tag=='glass':
        k=sat((z-.195)/.168)
        return (25+25*k,39+35*k,43+42*k)
    if tag=='lens':
        k=sat((z-.152)/.018)
        return (14+28*k,24+60*k,26+66*k)
    if tag=='void':return (15,15,14)
    coarse=noise.noise((x*16,y*16,z*16))
    mid=noise.noise((x*75,y*75,z*75))
    if mat==P and tag!='helmet':
        m=brown(x,y,coarse,mid)
        r=196-39*m; g=174-41*m; b=135-37*m
        if tag=='fore':
            shade=glare(a,y,z)
            r=lerp(r,58,shade); g=lerp(g,56,shade); b=lerp(b,51,shade)
    else:
        r,g,b=SOURCES.get(tag,PALETTE[mat][0])
    v=panel(tag,a,y,z)
    dye=coarse*9.2+mid*8.6+grain*10.8
    soil=sat((.192-z)*6+.15*max(0,-nz))
    dust=(.12+.062*mid+.064*coarse)*soil
    if tag in ('leg','step','shoe','runner','rim','hub','piston'):dust+=.048+.04*mid
    if tag in ('blade','bladeedge','nozzle','muzzle','seat','frame'):dye*=.52
    v=min(.77,v*(1+mid*.23+coarse*.19)+soil*(.086-.055*mid))
    factor=1-v
    return (lerp(r*factor+dye,160,dust),lerp(g*factor+dye,134,dust),lerp(b*factor+dye,102,dust))

def atlas(pieces):
    # Four pixels of dilation on every border. Fill unused regions to the
    # edge of each chart too, keeping mip levels free of black outlines.
    pixels=bytearray(N*N*4)
    rng=random.Random(240619)
    for part in pieces:
        data=part.obj.data
        layer=data.uv_layers.active.data
        for f in data.loop_triangles:
            mat,tag=part.labels[f.polygon_index]
            tri=[(layer[k].uv.x*N,layer[k].uv.y*N) for k in f.loops]
            va,vb,vc=(part.v[k] for k in f.vertices)
            ax,ay,az=va; bx,by,bz=vb-va; cx,cy,cz=vc-va
            nz=f.normal.z
            for start,num,u,v,du,dv in scan(tri,N,N):
                x=ax+bx*u+cx*v; y=ay+by*u+cy*v; z=az+bz*u+cz*v
                dx=bx*du+cx*dv;dy=by*du+cy*dv;dz=bz*du+cz*dv
                for i in range(start*4,(start+num)*4,4):
                    r,g,b=paint(mat,tag,x,y,z,nz,rng.random()-.5)
                    pixels[i]=int(r+.5);pixels[i+1]=int(g+.5);pixels[i+2]=int(b+.5)
                    pixels[i+3]=255
                    x+=dx;y+=dy;z+=dz
        log(part.name,'colour bake complete')
    for chart in charts:
        w,h=chart.w,chart.h
        if chart.turn:w,h=h,w
        x,y=chart.x,chart.y
        valid=[]
        for t in range(y+4,y+h+4):
            base=(t*N+x)*4
            begin=base+16; end=begin+4*w
            while begin<end and not pixels[begin+3]:begin+=4
            if begin>=end:continue
            while not pixels[end-1]:end-=4
            pixels[base:begin]=pixels[begin:begin+4]*((begin-base)//4)
            after=base+4*(w+8)
            pixels[end:after]=pixels[end-4:end]*((after-end)//4)
            valid.append(t)
        for t in range(y,y+h+8):
            base=(t*N+x)*4
            if pixels[base+3]:continue
            if valid:
                off=(min(valid,key=lambda k:abs(k-t))*N+x)*4
                pixels[base:base+4*(w+8)]=pixels[off:off+4*(w+8)]
            else:
                pixels[base:base+4*(w+8)]=bytes([105,99,89,255])*(w+8)
    # A byte-buffer image stores sRGB values directly.
    img=bpy.data.images.new('Sandstone',width=N,height=N,alpha=False,float_buffer=False)
    img.colorspace_settings.name='sRGB'
    table=[i/255 for i in range(256)]
    values=array('f',map(table.__getitem__,pixels))
    img.pixels.foreach_set(values)
    img.update()
    img.file_format='JPEG'
    img.pack()
    for name in PALETTE:
        mat=bpy.data.materials[name]
        tree=mat.node_tree
        tex=tree.nodes.new('ShaderNodeTexImage');tex.image=img
        tex.location=(-400,310)
        bs=tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=(1.,1.,1.,1.)
        tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    log('Finished atlas')

def export():
    bpy.ops.export_scene.gltf(filepath=str(OUT),export_format='GLB',export_keep_originals=False,
           export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
           export_texcoords=True,export_normals=True,export_yup=True,export_apply=True,
           export_cameras=False,export_lights=False,export_animations=False,export_materials='EXPORT')
    share_texture()
    log('Export',OUT,OUT.stat().st_size,'bytes')

def share_texture():
    # Some Blender builds emit a separate reference for each material even
    # when the sampler and image are identical. Keep the binary chunk intact.
    raw=OUT.read_bytes()
    size=struct.unpack_from('<I',raw,12)[0]
    model=json.loads(raw[20:20+size])
    tex=model['textures']
    if len(tex)==1:
        return
    assert all(entry==tex[0] for entry in tex)
    for mat in model['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
    model['textures']=tex[:1]
    header=json.dumps(model,separators=(',',':'),ensure_ascii=False).encode('utf-8')
    header+=b' '*(-len(header)%4)
    payload=raw[20+size:]
    OUT.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(header)+len(payload),
                                len(header),b'JSON')+header+payload)


def chunks():
    data=OUT.read_bytes()
    magic,version,n,l,typ=struct.unpack_from('<4sIIII',data)
    assert (magic,version,n,typ)==(b'glTF',2,len(data),0x4e4f534a)
    doc=json.loads(data[20:20+l])
    assert not doc.get('animations') and not doc.get('cameras')
    assert len(doc['images'])==len(doc['textures'])==1
    assert doc['textures'][0]['source']==0
    assert all(m['pbrMetallicRoughness']['baseColorTexture']['index']==0 for m in doc['materials'])
    for img in doc['images']:
        log('Packed image',img)
        assert 'bufferView' in img and 'uri' not in img
        view=doc['bufferViews'][img['bufferView']]
        off=28+l+view.get('byteOffset',0)
        assert img['mimeType']=='image/jpeg' and data[off:off+2]==b'\xff\xd8'
    assert len(data)<4000000
    return doc


def fmt(v):
    return '('+', '.join('%0.3f'%(c if abs(c)>.00001 else 0) for c in v)+')'

def inspect():
    doc=chunks()
    clear()
    bpy.ops.import_scene.gltf(filepath=str(OUT))
    bpy.context.view_layer.update()
    nodes={o.name:o for o in bpy.context.scene.objects}
    assert set(nodes)==set(PARENTS) and len(doc['nodes'])==len(nodes)
    assert len(doc['meshes'])==5 and not doc.get('skins')
    assert not doc.get('extensions',{}).get('KHR_lights_punctual')
    assert doc['scenes'][doc.get('scene',0)]['nodes']==[next(i for i,n in enumerate(doc['nodes']) if n['name']==ROOT)]
    counts={};materials=set();points=[];meshes=[];origins={};coords={};use={}
    for name,parent in PARENTS.items():
        obj=nodes[name]
        assert (obj.parent.name if obj.parent else None)==parent
        assert obj.matrix_world.to_quaternion().angle<1e-5
        assert (obj.scale-Vector((1,1,1))).length<1e-5
        assert obj.type==('EMPTY' if name==ROOT else 'MESH')
        world=obj.matrix_world.translation
        origins[name]=fmt(world)
        assert (world-Vector(ORIGINS[name])).length<1e-5
        counts[name]=0; use[name]='—'
        if obj.type=='MESH':
            meshes.append(obj); data=obj.data
            assert len(data.uv_layers)==1
            assert all(min(x.uv)>=0 and max(x.uv)<=1 for x in data.uv_layers.active.data)
            data.calc_loop_triangles()
            counts[name]=len(data.loop_triangles)
            assert all(t.area>1e-12 for t in data.loop_triangles)
            coords[name]=[obj.matrix_world@v.co for v in data.vertices]
            points.extend(coords[name])
            materials.update(m.name for m in data.materials)
            use[name]=', '.join(sorted(m.name for m in data.materials))
        log(name,'parent',parent,'origin',origins[name],'triangles',counts[name],'materials',use[name])
    local={}
    for n in doc['nodes']:
        name=n['name']
        if 'mesh' in n:
            primitives=doc['meshes'][n['mesh']]['primitives']
            assert all(p.get('mode',4)==4 for p in primitives)
            tris=sum(doc['accessors'][p['indices']]['count']//3 for p in primitives)
            assert tris==counts[name]
        t=Vector(n.get('translation',(0,0,0)))
        x,y,z=nodes[name].location
        assert (Vector((x,z,-y))-t).length<1e-5
        local[name]=fmt(t)
    def bounds(pts):
        return [Vector(tuple(key(p[i] for p in pts) for i in range(3))) for key in (min,max)]
    lo,hi=bounds(points)
    size=hi-lo; ntri=sum(counts.values())
    log('Bounding box Blender XYZ',fmt(lo),fmt(hi),'size',fmt(size))
    log('Triangles',ntri,'file bytes',OUT.stat().st_size)
    log('Materials',sorted(materials))
    assert materials==set(PALETTE) and len(doc['materials'])==5
    assert 4000<=ntri<=8000 and abs(lo.z)<.00001
    assert all(abs(a-b)<.03 for a,b in zip(size,(1.4,1.6,.48)))
    front,back=bounds(coords['Body'])
    assert abs(back.y-front.y-1.6)<.03 and front.y<0<back.y
    cabin=[p for p in coords['Body'] if -.42<p.y<-.237 and .14<p.z<.195]
    width=max(p.x for p in cabin)-min(p.x for p in cabin)
    assert abs(width-.26)<.03
    rl,rh=bounds(coords['Rotor'])
    assert all(abs((rh-rl)[i]-1.4)<.003 for i in range(2))
    assert abs(rh.z-.48)<.003
    log('Cabin shell width',round(width,4),'rotor',fmt(rh-rl),'fixed body length',round(back.y-front.y,5))
    images=[im for im in bpy.data.images if im.type=='IMAGE' and not im.name.startswith('Render Result')]
    assert any(tuple(img.size)==(N,N) for img in images)
    log('Texture',[(im.name,tuple(im.size)) for im in images])
    share,tint=projected(meshes)
    assert 8<=share<=12 and 27<=tint<=33
    rows='\n'.join('| `%s` | %s | %s | %s | %s | %s |'%(k,v or '—',origins[k],local[k],format(counts[k],','),use[k]) for k,v in PARENTS.items())
    report=f"""# Iraq Scout Helicopter

The exported mesh contains **{ntri:,} triangles** and occupies **{OUT.stat().st_size:,} bytes**. One Blender unit equals one game tile. The landed model faces Blender −Y and glTF +Z.

## Dimensions and rig

The re-imported helicopter measures **{size.y:.3f} tiles long × {size.x:.3f} wide × {size.z:.3f} high** with the blades at rest. Set `lengthTiles` to 1.6. Blender XYZ bounds run from {fmt(lo)} to {fmt(hi)}. The fixed airframe spans {back.y-front.y:.4f} tiles from nose to tail. The cabin shell measures {width:.3f} across, the rotor spans {rh.x-rl.x:.3f} and the hub reaches Z = {rh.z:.3f}. The skid bottoms and the root under the mast are at Z = 0.

| Object | Parent | Blender world XYZ | glTF local XYZ | Triangles | Materials |
| --- | --- | --- | --- | ---: | --- |
{rows}

All six nodes have zero rest rotation and unit scale. The main rotor and chin pivots turn around Blender Z, glTF Y. The port rotor and pitch pivot turn around X in both coordinate systems. The open tail rotor is on the pilot’s left. One main blade rests along the tail. The Gun origin in the glTF column is relative to Turret.

## Surface and top view

The mid-grey `TeamColor` panels cover **{share:.2f}%** of the visible aircraft from above. They include both horizontal tailplane halves, a band around the swept fin and the upper engine covers. The measurement uses a 1,500 × 1,800 orthographic depth test on the re-imported triangles with the rotors in place. It excludes sand, sky and shadows. The light brown mask covers approximately {tint:.1f}% of the visible two-tone paint.

All five materials use a single UV set and share one packed 2048 × 2048 sRGB JPEG at quality 88. The image has bufferView {doc['images'][0]['bufferView']} and no URI. The bake includes panel seams, fasteners, soft edge darkening, exhaust soot and dust. Paint and TeamColor use roughness 0.79. The glazing uses alpha-blended smoke tint.

## Reproduction and checks

Run from this folder with Blender 5.3.1.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python build.py -- --check
```

The first command builds, bakes, exports and re-imports the GLB, then renders both views from that import. The second starts a fresh process to check the saved binary and imported scene. It verifies dimensions, ground contact, pivots, hierarchy, triangle counts, materials, UV bounds, texture embedding and file size. Only the previews use the sun, sky, sand plane and cameras.

## Limits

The optional roughness map is omitted. Each material uses a constant roughness. Moving nodes are delivered in their rest pose without animation. Fine surface wear and most fasteners are baked into the colour image.
"""
    (HERE/'NOTES.md').write_text(report,encoding='utf8')
    log('Checks passed')

if __name__=='__main__':
    if '--check' not in sys.argv and '--preview' not in sys.argv:
        atlas(assemble())
        export()
    inspect()
    if '--check' not in sys.argv and '--no-render' not in sys.argv:
        render()
