"""Build and inspect the Stride air arm's original Pursuit Jet.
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
OUT = HERE / 'pursuit-jet.glb'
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
# end caps get their own charts. The two mesh nodes use the same atlas.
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
        ob.parent=parent; ob.location=self.pivot
        names=[k for k in PALETTE if any(l[0]==k for l in self.labels)]
        for k in names: data.materials.append(bpy.data.materials[k])
        uv=data.uv_layers.new(name='Atlas')
        for i,f in enumerate(data.polygons):
            f.material_index=names.index(self.labels[i][0]); f.use_smooth=self.sm[i]
            ch,uvs=self.maps[i]
            for j,p in zip(f.loop_indices,uvs):
                uv.data[j].uv=ch.map(*p)
        data.calc_loop_triangles()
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
        chart=Chart([xy for row in rows for xy in row],scale*(.62 if tag=="wing" and s==8 else 1))
        for j in range(len(rings)-1):
            for i in range(s,e):
                ix=(i+1)%n
                v=[idx[j][i],idx[j][ix],idx[j+1][ix],idx[j+1][i]]
                a=i-s
                uv=[rows[j][a],rows[j][a+1],rows[j+1][a+1],rows[j+1][a]]
                label=bands(j,i) if bands else (mat,tag)
                if label: mesh.face(wind(v),wind(uv),chart,label,smooth)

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

# Airframe stations go from nose to tail in Blender's +Y direction.
# Each row specifies Y, half-width, lower and upper limits, curve exponent.
HULL=[
    (-.854,.006,.180,.193,1),(-.834,.014,.174,.202,1),
    (-.788,.028,.162,.220,1),(-.725,.044,.148,.239,.98),
    (-.650,.058,.136,.256,.95),(-.565,.068,.127,.268,.93),
    (-.491,.073,.12,.271,.91),(-.39,.076,.116,.269,.88),
    (-.305,.077,.114,.271,.87),(-.24,.078,.113,.275,.88),
    (-.173,.082,.11,.28,.86),(-.072,.094,.105,.288,.83),
    (.056,.104,.103,.292,.83),(.18,.11,.104,.293,.83),
    (.316,.114,.106,.295,.85),(.446,.112,.11,.294,.88),
    (.546,.106,.111,.292,.92),(.625,.095,.116,.286,.97),
    (.689,.086,.119,.281,1),(.726,.081,.12,.28,1),(.75,.078,.122,.278,1)]

def profile(stations,y):
    for a,b in zip(stations,stations[1:]):
        if y<=b[0]:
            return [lerp(p,q,sat((y-a[0])/(b[0]-a[0]))) for p,q in zip(a[1:],b[1:])]
    return stations[-1][1:]

def fuselage():
    longpart([(y,0,(hi+lo)*.5,w,(hi-lo)*.5,k) for y,w,lo,hi,k in HULL],
             P,'hull',24,1.24)
    longpart([(y,0,.1865,r,r) for y,r in [(-.94,.00125),(-.91,.002),
              (-.877,.0021),(-.874,.003),(-.86,.0034),(-.852,.0066),(-.836,.009)]],
             M,'probe',10,.62,bands=lambda j,i:(D,'casting') if j in (0,2,4) else (M,'probe'))
    # Narrow raised fairing, integrated into the back of the cockpit.
    longpart([(y,0,z,w,h,k) for y,z,w,h,k in [
        (-.349,.25,.029,.021,.83),(-.286,.25,.037,.042,.85),
        (-.266,.256,.038,.045,.86),(-.248,.262,.046,.045,.84),
        (-.218,.266,.05,.045,.86),(-.191,.269,.049,.038,.86),
        (-.086,.277,.044,.029,.84),(.016,.279,.041,.026,.85),
        (.134,.285,.035,.021,.86),(.231,.288,.029,.016,.84),
        (.342,.288,.021,.013,.89),(.417,.286,.014,.009,.92)]],
        P,'spine',14,1.31,bands=lambda j,i:(T if j==5 else P,'spine'))

# A single continuous blister with a separate low windscreen bow.
CANOPY=[(-.594,.011,.259,.267),(-.564,.031,.259,.28),
        (-.519,.046,.257,.31),(-.474,.052,.256,.338),
        (-.426,.055,.254,.35),(-.382,.055,.254,.353),
        (-.334,.053,.256,.349),(-.299,.051,.259,.337),
        (-.265,.046,.264,.32),(-.231,.036,.271,.30),(-.212,.019,.276,.288)]

def cockpit():
    def section(row,extra=0):
        y,w,z,h=row
        curve=[((w+extra)*cos(t*pi/12),y,z+(h-z+extra)*sin(t*pi/12)) for t in range(13)]
        return curve+[(-.81*w,y,z-.014),(.81*w,y,z-.014)]
    loft([section(row) for row in CANOPY],G,'glass',1.05,
         bands=lambda j,i:(D,'frame') if i>=12 or j in (0,8,9) else (G,'glass'),
         ends=((D,'frame'),(D,'frame')))
    for index,width in [(3,.009),(8,.012)]:
        y=CANOPY[index][0]
        loft([section((k,*profile(CANOPY,k)),.0025) for k in (y-width/2,y,y+width/2)],
            D,'frame',.89,caps=False,bands=lambda j,i:(D,'frame') if i<12 else None)
    for s in (-1,1):
        rails=[]
        for y,w,z,h in CANOPY:
            rails.append([(s*(w+dx),y,z+dz) for dx,dz in
                          [(-.006,-.014),(.003,-.014),(.005,.002),(.002,.007),(-.004,.007)]])
        loft(rails,D,'frame',.78,False)
    # The darker coaming is visible beneath the transparency in the GLB.
    block((0,-.421,.271),(.081,.212,.014),D,'seat',.012)
    block((0,-.479,.28),(.078,.045,.026),D,'seat',.009)
    block((0,-.342,.297),(.061,.034,.061),D,'frame',.008)
    block((0,-.384,.292),(.069,.052,.033),M,'seat',.01)
    longpart([(y,0,.315,w,h) for y,w,h in [(-.421,.012,.013),(-.409,.021,.021),
             (-.389,.022,.023),(-.375,.014,.017)]],P,'helmet',10,.6,
             bands=lambda j,i:(D,'visor') if j==0 and 2<=i<=7 else (P,'helmet'))

def inlet(s):
    # Rounded D sections, flat against the shoulder, dark recessed interiors.
    # The rim is raked slightly to expose the inner surface in the plan view.
    rows=[]
    for y,x,w,h,z,rake,slant in [
        (-.122,.089,.053,.052,.194,0,0),
        (-.193,.088,.061,.057,.194,.031,.016),
        (-.207,.087,.061,.057,.194,.034,.018),
        (-.21,.085,.066,.062,.194,.034,.018),
        (-.205,.083,.07,.066,.194,.034,.018),
        (-.191,.081,.073,.069,.194,.033,.017),
        (-.143,.075,.082,.073,.193,.02,.011),
        (-.06,.067,.086,.078,.193,.006,.004),
        (.061,.058,.088,.081,.194,0,0),
        (.193,.051,.081,.079,.195,0,0),
        (.34,.05,.068,.072,.199,0,0),
        (.47,.051,.057,.067,.201,0,0),
        (.569,.049,.05,.056,.201,0,0)]:
        shape=[(sin(i*pi/14),-cos(i*pi/14)) for i in range(15)]+[(-.075,.91),(-.075,-.91)]
        rows.append([(s*(x+u*w),y+rake*v+slant*u,z+h*v) for u,v in shape])
    loft(rows,P,'intake',1.19,along=(0,1,0),ends=((D,'void'),(P,'intake')),
         bands=lambda j,i:(D,'void') if j<1 else ((D,'lip') if j<4 else (P,'intake')))
    # Swept, dark conical inserts. Only the outboard halves project from the cheeks.
    longpart([(y,s*x,.194,r,r) for y,x,r in [(-.31,.09,.0019),(-.287,.091,.01),
            (-.224,.092,.034),(-.202,.092,.037),(-.142,.09,.033)]],
            M,'cone',14,.92,bands=lambda j,i:(D,'lip') if j==3 else (M,'cone'))
    # Curved and tapered leading-edge extensions, from the cockpit shoulder
    # over the upper inboard edge of each inlet and out onto the wing root.
    sections=[]
    for y,inside,outside,z,h in [
            (-.492,.056,.068,.218,.003),(-.415,.055,.082,.224,.006),
            (-.33,.055,.087,.234,.009),(-.26,.054,.088,.247,.01),
            (-.203,.056,.095,.259,.011),(-.155,.056,.121,.261,.014),
            (-.088,.059,.139,.248,.018),(.017,.062,.135,.239,.022)]:
        sections.append([(s*lerp(inside,outside,u),y,z+v*h) for u,v in
                          [(0,-.91),(.78,-.59),(1,-.15),(.98,.17),(.68,.56),(0,1)]])
    loft(sections,P,'fillet',1.16)

def engine():
    def group(j,i):
        if j in (0,2,4,7):return M,'heat'
        if j>=8:return D,'void'
        return D,'nozzle'
    # Stepped outer collar, dark throat and an inner tapered liner.
    longpart([(y,0,.2,r,r) for y,r in [(.729,.081),(.747,.0805),(.757,.081),
            (.764,.081),(.789,.0795),(.798,.076),(.847,.0685),(.858,.0678),
            (.858,.0625),(.841,.062),(.761,.051)]],
             D,'nozzle',32,1.03,bands=group,ends=(None,(D,'void')),along=(0,1,0))
    # Sixteen individual overlapping, slightly ridged petals around the exit.
    for i in range(16):
        mid=pi*i/8
        def petal(y,r,width,lip):
            pts=[]
            for da,dr in [(-1,0),(0,.0016),(1,0),(.86,-.0032),(-.86,-.0032)]:
                a=mid+da*width
                pts.append(((r+dr)*sin(a),y-abs(da)*lip,.2+(r+dr)*cos(a)))
            return pts
        loft([petal(.784,.0802,.183,0),petal(.801,.079,.192,.001),
              petal(.86,.069,.181,.0025)],D,'petal',.99,False,
              ends=(None,(M,'heat')),along=(0,1,0))

def plan(a):
    # 51.34 degrees of leading-edge sweep, a shallow forward rake on
    # the trailing edge and straight clipped tips.
    return -.10+1.25*(a-.165), .587-.365*(a-.165)

def wing(s):
    foil=[(0,0),(.011,.46),(.051,.755),(.193,1),(.432,.922),(.68,.627),
          (.84,.365),(.99,.105),(1,-.035),(.988,-.187),
          (.66,-.51),(.285,-.75),(.061,-.57),(.01,-.32)]
    rows=[]
    for a,f,b,z,h in [(.064,-.212,.638,.195,.051),(.096,-.186,.628,.194,.047),
                      (.128,-.146,.606,.193,.042),(.165,*plan(.165),.193,.038),
                      (.242,*plan(.242),.19,.032),(.326,*plan(.326),.188,.025),
                      (.381,*plan(.381),.187,.021),(.423,*plan(.423),.186,.017),
                      (.453,*plan(.453),.185,.013),(.465,*plan(.465),.185,.011)]:
        rows.append([(s*a,lerp(f,b,u),z+h*v) for u,v in foil])
    loft(rows,P,'wing',1.49,True,split=(8,),bands=lambda j,i:(T if j>=6 else P,'wing'),
         ends=((P,'wing'),(T,'wing')))
    # Three small hinge fairings along the underside of each elevon.
    for a,h in [(.191,.014),(.297,.012),(.408,.009)]:
        front,back=plan(a)
        z=.175-.009*(.29-a)
        longpart([(y,s*a,z,w*h,h*t) for y,w,t in
                [(back-.145,.35,.46),(back-.091,.72,.94),
                 (back-.009,.61,.88),(back+.026,.19,.32)]],
                 P,'hinge',7,.71)
    # Small section of rail between the squared tip and its store.
    rail=[]
    for y,w,h in [(.24,.006,.006),(.268,.012,.011),(.466,.012,.011),(.499,.008,.008)]:
        rail.append([(s*(.469+u*w),y,.185+v*h) for u,v in
                    [(-1,-.83),(.75,-.83),(1,-.46),(1,.46),(.75,.83),(-1,.83)]])
    loft(rail,M,'rail',.8,False)
    # Underwing fairing.
    loft([[(s*(.289+w*u),lerp(f,b,v),z) for u,v in
           [(0,0),(1,.135),(1,.92),(0,1),(-1,.92),(-1,.135)]]
          for z,f,b,w in [(.122,.022,.277,.009),(.134,.027,.272,.012),
                          (.183,.091,.314,.013)]],P,'pylon',.83,False)
    store(s*.489,.115,.185)
    store(s*.289,-.117,.112)

def store(x,y,z):
    # Static, unmarked silhouettes in the same dusty finish as the aircraft.
    sections=[(0,.0014),(.017,.006),(.042,.0115),(.069,.015),
              (.09,.016),(.326,.016),(.393,.0155),(.404,.014),(.41,.014)]
    longpart([(y+t,x,z,r,r) for t,r in sections],P,'store',10,.96,
             ends=((M,'steel'),(D,'void')),bands=lambda j,i:
             (M,'steel') if j==7 else ((D,'cap') if j<2 else (P,'store')))
    for i in range(4):
        phi=pi/4+i*pi/2
        u=cos(phi); v=sin(phi)
        for base,outer,f,b,ft,bt in [(.012,.034,.082,.131,.115,.133),
                                      (.012,.049712,.309,.399,.364,.404)]:
            rows=[]
            for distance,front,back,width in [(base,f,b,.00235),(outer,ft,bt,.0012)]:
                rows.append([(x+distance*u-d*v,y+t,z+distance*v+d*u)
                             for d,t in [(-width,front),(width,front),(width,back),(-width,back)]])
            loft(rows,P,'vanes',.78,False,ends=(None,(M,'steel')))

def airbrake():
    # Closed dorsal brake. The curved leaf and its small hinge sit just
    # above the spine. Its edges are darkened in the common atlas.
    rows=[]
    for y,w,h in [(.022,.021,.3075),(.034,.028,.3075),(.152,.024,.307),
                  (.186,.015,.306)]:
        rows.append([(w*k,y,h-d) for k,d in [(-1,.01),(-1,.005),(-.55,.0017),(0,0),
                (.55,.0017),(1,.005),(1,.01),(0,.007)]])
    loft(rows,P,'brake',1.5,False)
    tube((-.021,.032,.306),(.021,.032,.306),.0028,M,'hinge',8)

def tail():
    # A swept dorsal fillet flowing into a tall single fin. No horizontal tail.
    foil=[(0,0),(.026,.48),(.118,.88),(.29,1),(.703,.59),(.983,.175),(1,0),
          (.983,-.175),(.703,-.59),(.29,-1),(.118,-.88),(.026,-.48)]
    rows=[]
    for z,f,b,w in [(.261,.247,.726,.023),(.295,.278,.729,.021),
                    (.311,.37,.732,.0185),(.338,.431,.742,.017),
                    (.445,.603,.79,.011),(.473,.648,.803,.0085),(.48,.659,.799,.0072)]:
        rows.append([(w*k,lerp(f,b,u),z) for u,k in foil])
    loft(rows,T,'fin',1.42,split=(6,))
    tube((0,.771,.453),(0,.833,.453),.0028,D,'casting',7,.0015)
    # Two very short ventral fins kicked out laterally.
    for s in (-1,1):
        loft([[(s*(a+w*v),lerp(f,b,u),z) for u,v in
               [(0,0),(.12,1),(.92,.51),(1,0),(.92,-.51),(.12,-1)]]
               for a,z,w,f,b in [(.057,.149,.009,.39,.68),
                                 (.087,.072,.005,.546,.713),(.092,.066,.004,.566,.715)]],
             P,'strake',.94,False)
    for x,y,z,span in [(0,-.056,.303,.039),(0,.224,.302,.021),
                       (0,-.244,.12,-.037)]:
        loft([[(x+dx,y+dy+off,h) for dx,dy in [(-w,0),(w,0),(w,l),(-w,l)]]
               for h,off,l,w in [(z,0,.034,.0032),(z+span,.018,.012,.0015)]],
             D,'casting',.57,False)

def wheel(x,y,r,half,n):
    rings=[]
    for f,q in [(-.82,.47),(-1,.61),(-1,.85),(-.66,.982),(.0,1),(.66,.982),(1,.85),(1,.61),(.82,.47)]:
        rings.append([(x+f*half,y+q*r*sin(i*2*pi/n),r-q*r*cos(i*2*pi/n)) for i in range(n)])
    loft(rings,D,'rubber',.73,ends=((M,'hub'),(M,'hub')),bands=lambda j,i:
         (M,'rim') if j in (0,7) else (D,'rubber'))
    for s in (-1,1):
        tube((x+s*half*.77,y,r),(x+s*half*1.065,y,r),r*.245,P,'hub',8,r*.18)

def landing():
    # All three complete assemblies share a visibility switch at the main
    # attachment line. The tyre sections touch the ground at exactly Z=0.
    for s in (-1,1):
        wheel(s*.158,.179,.047,.018,16)
        tube((s*.104,.12,.166),(s*.131,.16,.084),.011,P,'leg',9)
        tube((s*.127,.157,.098),(s*.135,.179,.047),.007,M,'piston',8)
        tube((s*.128,.179,.047),(s*.154,.179,.047),.009,M,'leg',8)
        tube((s*.127,.169,.084),(s*.064,.23,.136),.005,D,'leg',7)
        tube((s*.089,.206,.115),(s*.065,.23,.137),.008,P,'leg',7)
        tube((s*.125,.155,.089),(s*.138,.156,.089),.011,M,'rim',8)
        loft([[(s*(x+dx),y,z) for dx,y in [(-.0025,f),(.0025,f),(.0025,b),(-.0025,b)]]
              for x,f,b,z in [(.164,.091,.253,.179),(.185,.115,.244,.093),
                              (.191,.146,.211,.046)]],P,'door',1,False)
        block((s*.128,.165,.155),(.083,.171,.008),D,'void',.011)
    wheel(0,-.476,.034,.013,12)
    tube((.0,-.438,.139),(.0,-.464,.083),.009,P,'leg',8)
    tube((.0,-.463,.088),(.0,-.47,.063),.006,M,'piston',8)
    tube((0,-.464,.08),(0,-.382,.13),.0048,D,'leg',6)
    block((0,-.47,.069),(.046,.014,.012),P,'leg')
    block((0,-.458,.126),(.065,.17,.011),D,'void',.009)
    for s in (-1,1):
        tube((.018*s,-.47,.069),(.018*s,-.476,.034),.005,P,'leg',6)
        tube((.009*s,-.476,.034),(.02*s,-.476,.034),.006,M,'leg',6)
        loft([[(s*(x+dx),y,z) for dx,y in [(-.002,f),(.002,f),(.002,b),(-.002,b)]]
              for x,z,f,b in [(.031,.144,-.543,-.371),(.044,.076,-.532,-.39)]],
             P,'door',.85,False)

def model():
    global mesh
    charts.clear()
    body=mesh=Mesh('Body')
    for fn in [fuselage,cockpit,inlet,engine,wing,airbrake,tail]:
        if fn in (wing,inlet):
            for s in (-1,1):fn(s)
        else:fn()
        log(fn.__name__,mesh.count())
    gear=mesh=Mesh('Gear',(0,.12,.166))
    landing()
    log('Gear',gear.count(),'Total',body.count()+gear.count())
    pack()
    return body,gear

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
    body,gear=model()
    root=empty('IraqPursuitJet')
    fixed=body.object(root)
    gear.object(fixed)
    empty('Exhaust',fixed,(0,.86,.20))
    bpy.context.view_layer.update()
    return body,gear

def light_scene():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=4 if QUICK else 16
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=5
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=3
    sc.cycles.use_adaptive_sampling=True
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.resolution_percentage=100
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-.25
    world=bpy.data.worlds.new('Desert noon sky')
    sc.world=world
    tree=world.node_tree
    back=tree.nodes.get('Background')
    back.inputs[0].default_value=(.69,.805,1.,1)
    back.inputs[1].default_value=.68
    # Broad bright sky on one side gives the bubble a legible curved reflection.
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
    sun.energy=5.45; sun.color=(1,.905,.776); sun.angle=math.radians(3)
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

def render():
    sc,cam=light_scene()
    for planview in (True,False):
        if planview:
            sc.render.resolution_x,sc.render.resolution_y=(800,960) if QUICK else (1250,1500)
            cam.rotation_euler=(0,0,pi)
            cam.location=(0,-.026,5); cam.data.ortho_scale=2.08
        else:
            sc.render.resolution_x,sc.render.resolution_y=(1000,800) if QUICK else (1550,1240)
            direction=Vector((.795,-.607,math.tan(math.radians(50)))).normalized()
            orient=direction.to_track_quat('Z','Y')
            cam.rotation_euler=orient.to_euler()
            # Fit both squared tips and the exhaust without cropping the shadow.
            pts=[orient.inverted()@(o.matrix_world@v.co) for o in sc.objects if o.name in ('Body','Gear') for v in o.data.vertices]
            xmax,xmin=max(q.x for q in pts),min(q.x for q in pts)
            ymax,ymin=max(q.y for q in pts),min(q.y for q in pts)
            cam.location=orient@Vector(((xmin+xmax)/2+.033,(ymin+ymax)/2,5))
            cam.data.ortho_scale=max((xmax-xmin)*1.17,(ymax-ymin)*1.25*1.18)
        name='preview-top.png' if planview else 'preview.png'
        sc.render.filepath=str(HERE/name)
        log('Rendering',name)
        bpy.ops.render.render(write_still=True)

# The same scan converter is used for atlas sampling and projected coverage.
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
    w=1250; h=1600
    depth=array('f',[-99])*(w*h); cover=bytearray(w*h)
    for ob in objects:
        data=ob.data
        data.calc_loop_triangles()
        vs=[ob.matrix_world@v.co for v in data.vertices]
        for f in data.loop_triangles:
            a,b,c=[vs[i] for i in f.vertices]
            tri=[(v.x*800+w/2,v.y*800+h/2) for v in (a,b,c)]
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
    # Integrate the original continuous two-tone mask over exposed Paint.
    brown=total=0
    for i,code in enumerate(cover):
        if code==3:
            x=((i%w)+.5-w/2)/800
            y=((i//w)+.5-h/2)/800
            if y<-.524 and abs(x)<glare_edge(y) and depth[i]>.18:continue
            brown+=ribbons(x,y,0,0)
            total+=1
    percentage=100*brown/total
    log('Top-view light brown on Paint %.2f%%'%percentage)
    return ratio,percentage


# Texture painting is evaluated in aircraft space, then sampled back through
# each triangle's UV coordinates. Distances below are measured in game tiles.
def seam(d,strength=1):
    d=abs(d)
    if d>=.0075: return 0
    return strength*(.082*(1-d/.0075)+.355*max(0,1-d/.00178))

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


def wing_dirt(a,y,z):
    f,b=plan(a)
    if a<.165:
        b+=(.165-a)*.2
    lead=y-f; trail=b-y; chord=b-f
    slat=(lead-.102*chord)/1.5
    flap=trail-.15*chord-.025
    # Leading-edge skin, elevons, root seal and inspection panels.
    v=seam(slat,.98)+seam(flap,1.52)
    v+=fasten(slat-.006,a,.016)+fasten(flap-.007,a,.021)
    v+=.315*sat(1-lead/.035)**1.68+.235*sat(1-trail/.026)**1.27
    v+=seam(a-.381,1.06)+seam(a-.455,.91)+.15*sat((a-.447)/.017)
    v+=fasten(a-.388,y)+fasten(a-.374,y)
    v+=.21*sat((.16-a)/.04)
    if flap<0:
        v+=seam(a-.161,1.28)+seam(a-.26,1.53)+seam(a-.361,1.35)+seam(a-.433,1.16)
        v+=.048 if .26<a<.361 else .025
        v+=seam(trail-.015,.69)
        if .163<a<.258 or .366<a<.432:
            v+=seam(flap+.012,.62)
    elif slat>0:
        v+=seam(a-.167,1.03)+seam(a-.237,.74)+seam(a-.324,.86)
        v+=fasten(a-.174,y)+fasten(a-.33,y)
        v+=seam(trail-.25*chord-.084,.71)
        if .167<a<.324:
            v+=seam(y-.187-.32*(a-.167),.61)
            if y>.19 and trail<.255*chord+.084:v+=.024
        if a>.38:
            v+=seam(hypot(a-.417,y-.311)-.013,.87)
            v+=hatch(a-.422,y-.372,.014,.018,.004)
        elif a>.235:
            v+=hatch(a-.284,y-.279,.023,.034,.008)
            v+=hatch(a-.35,y-.24,.013,.015,.005)
            v+=seam(hypot(a-.282,y-.161)-.014)
        else:
            v+=hatch(a-.204,y-.118,.018,.028,.006)
            v+=hatch(a-.2,y-.265,.02,.032,.008)
            v+=seam(hypot(a-.2,y-.393)-.011,.84)
    else:
        v+=seam(a-.208,.84)+seam(a-.306,.84)+seam(a-.412,.84)
    if z<.182:v+=.072
    return v

def hull_dirt(a,y,z):
    v=0
    if y<-.23:
        v+=seam(y+.776,.82)+seam(y+.657,1.08)+seam(y+.546,.8)
        v+=seam(y+.437,.67)+seam(y+.316,.89)
        v+=fasten(y+.65,a+z,.019)+fasten(y+.54,z+a,.019)
        v+=seam(z-.178,.75)+seam(z-.218,.62)
        if z<.22:
            v+=hatch(y+.595,z-.198,.026,.014)
            v+=hatch(y+.384,z-.176,.04,.02,.007)
        if y<-.814:v+=.127*sat((-y-.814)/.039)
        if y>-.583 and z>.211:
            v+=.16*sat((.071-a)/.019)
    else:
        v+=seam(y+.19)+seam(y+.086)+seam(y-.022,.83)+seam(y-.186,.98)
        v+=seam(y-.286,.74)+seam(y-.412,1.11)+seam(y-.529,.91)
        v+=seam(y-.606,1.14)+seam(y-.682,.93)+seam(y-.72,1.46)
        v+=fasten(y-.179,a)+fasten(y-.419,a)+fasten(y-.6,a,.018)+fasten(y-.69,a,.018)
        if z>.22:
            v+=seam(a-.046,.73)+fasten(a-.052,y)
            v+=seam(a-.088,.68)
            if -.086<y<.18:
                v+=hatch(a-.065,y-.098,.0125,.031,.006)
            if y>.18:
                v+=louver(a-.065,y-.216,.014,.047,.0094)
                v+=hatch(a-.064,y-.349,.018,.029,.008)
                v+=hatch(a-.065,y-.56,.012,.015,.005)
                v+=.15*sat((.035-a)/.023)
        else:
            v+=seam(z-.142,.73)+seam(z-.202)
            v+=hatch(y-.352,z-.16,.044,.02,.007)
        if y>.565:
            v+=.292*sat((y-.565)/.174)**1.8+.145*sat((y-.696)/.034)
            v+=.06*(1+cos(a*365+z*97))*.5*sat((y-.59)/.132)
    return v

def panel(tag,a,y,z):
    if tag=='wing':return wing_dirt(a,y,z)
    if tag=='hull':return hull_dirt(a,y,z)
    if tag=='intake':
        # Pale fairings with a darker contact edge and narrow vent wakes.
        v=seam(y+.129-.26*(z-.195),.98)+seam(y+.006)+seam(y-.185)+seam(y-.286,.85)
        v+=fasten(y-.001,a)+fasten(y-.192,a)
        v+=seam(z-.197,.85)
        if y<-.062 or y>.149:v+=seam(z-.244,.69)
        if z>.219:
            t=a-.123+.067*(y+.06)
            v+=hatch(t,y-.072,.019,.051,.008)
            v+=louver(t,y-.047,.014,.045,.009)
            v+=hatch(a-.137,y+.031,.008,.013,.003)
            v+=.135*sat((.101-a)/.029)
        else:
            v+=hatch(y-.085,z-.16,.046,.018,.005)
        return v+.19*sat((-y-.139)/.055)
    if tag=='fillet':
        return seam(y+.249,.97)+seam(y+.375,.81)+seam(y+.109,.86)+fasten(y+.116,a,.017)+.1*sat((a-.082)/.02)
    if tag=='spine':
        v=seam(y+.191)+seam(y+.086)+seam(y-.018)+seam(y-.188)+seam(y-.279)
        v+=fasten(y+.094,a,.017)+fasten(y+.183,a,.017)+seam(a-.031,.66)
        if y>-.085:v+=.117*sat((a-.018)/.021)
        if .018<y<.19:v+=.182*sat((.034-a)/.011)
        return v
    if tag=='brake':
        return .042+seam(y-.04)+seam(y-.147,.69)+seam(a-.019,.91)+fasten(a-.014,y)+seam(y-.182)
    if tag=='fin':
        u=(z-.31)/.17
        d=y-.61-.142*u
        v=seam(d,1.38)+seam(z-.448)+seam(z-.334,.87)
        v+=seam(y-.402-.272*u,.95)+fasten(z-.441,y)+fasten(d+.007,z)
        v+=hatch(y-.569,z-.361,.024,.017)
        v+=.16*sat((.327-z)/.036)+.102*sat((y-.717-u*.07)/.015)
        return v
    if tag=='strake':return seam(z-.09)+seam(y-.636)+.15*sat((z-.115)/.027)
    if tag=='door':
        if y<0:return .074+seam(z-.091)+fasten(z-.098,y,.017)+seam(y+.428)
        return .07+seam(z-.108)+fasten(z-.101,y,.016)+hatch(y-.176,z-.137,.034,.019)
    if tag=='store':
        t=y-(.115 if a>.4 else -.117)
        return seam(t-.069,.96)+seam(t-.146,.97)+seam(t-.306,1.21)+seam(t-.38,.91)+.132*sat((t-.342)/.051)
    if tag=='vanes':return .081+.116*sat((abs(a-(.489 if a>.4 else .289))-.022)/.014)
    if tag=='rail':return seam(y-.284)+seam(y-.426)+.12
    if tag=='cone':return .142*sat((y+.29)/.09)+seam(y+.228)
    if tag in ('nozzle','heat','petal'):
        u=atan2(a,z-.2)*8/pi
        t=abs((u+.5)%1-.5)
        return .14+.12*t+.306*sat((t-.36)/.12)+seam(y-.803,.83)+seam(y-.847,.57)+.139*sat((y-.839)/.02)
    return 0

SOURCES={'seat':(43,42,37),'glass':(41,61,71),'lip':(52,52,48),'frame':(55,55,51),
    'soot':(42,40,36),'rubber':(48,46,41),'heat':(96,88,76),'cone':(96,89,76),
    'piston':(168,163,149),'void':(17,17,16),'cap':(67,65,58),'helmet':(137,132,109),
    'visor':(23,28,27),'nozzle':(63,61,56),'casting':(48,47,42),'petal':(78,77,72),
    'rim':(118,112,94),'hinge':(128,119,99),'rail':(137,127,105),'steel':(98,94,83)}

def glare_edge(y):
    return min(.046,.004+.168*(y+.854))

def ribbons(x,y,coarse,mid):
    # The approved air arm's wavy low-contrast desert pigment.
    track=y+.43*x+.053*sin(13*x+6*y)+.026*sin(26*x-10*y)+.024*cos(17*y+4*x)
    track+=.006*coarse+.0018*mid
    t=abs((track+.085)%.486-.243)
    width=.065+.016*sin(11*x-7*y)+.011*cos(y*14+16*x)
    return sat(.5+(width-t)/.023)

def paint(mat,tag,x,y,z,nz,grain):
    a=abs(x)
    coarse=noise.noise((x*16,y*16,z*16))
    mid=noise.noise((x*75,y*75,z*75))
    if mat==P and tag not in ('helmet','hinge'):
        m=ribbons(x,y,coarse,mid)
        r=196-39*m; g=174-41*m; b=135-37*m
        if tag=='hull' and y<-.524 and z>.185:
            shade=sat((glare_edge(y)-a)/.002)*sat((z-.185)/.006)
            r=lerp(r,58,shade); g=lerp(g,56,shade); b=lerp(b,51,shade)
        elif tag=='hull' and -.574<y<-.258 and z>.25 and a<.049:
            r,g,b=58,54,46
    else:
        r,g,b=SOURCES.get(tag,PALETTE[mat][0])
    if tag=='glass':
        k=sat((z-.254)/.097)
        return (25+25*k,39+35*k,43+42*k)
    v=panel(tag,a,y,z)
    if tag=='rubber':
        v+=.14*(.5+.5*cos((a-.158)*580)) if y>0 else .08*cos(a*630)
    if tag=='void':return (15,15,14)
    dye=coarse*9.2+mid*8.6+grain*10.8
    soil=sat((.192-z)*6+.15*max(0,-nz))
    dust=(.12+.062*mid+.064*coarse)*soil
    if tag in ('leg','door','rim','hub','piston','rubber'):
        dust+=.048+.04*mid
    if tag in ('rubber','nozzle','seat','petal'):dye*=.47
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
    assert not doc.get('animations') and not doc.get('cameras') and not doc.get('skins')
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


def inspect():
    doc=chunks()
    clear()
    bpy.ops.import_scene.gltf(filepath=str(OUT))
    bpy.context.view_layer.update()
    nodes={o.name:o for o in bpy.context.scene.objects}
    rootname='IraqPursuitJet'
    parents={rootname:None,'Body':rootname,'Gear':'Body','Exhaust':'Body'}
    assert set(nodes)==set(parents)
    assert len(doc['nodes'])==4
    counts={}; materials=set(); points=[]; meshes=[]; origins={}
    def vector(v):return '('+', '.join('%0.3f'%(c if abs(c)>.00001 else 0) for c in v)+')'
    for name,parent in parents.items():
        obj=nodes[name]
        assert (obj.parent.name if obj.parent else None)==parent
        assert obj.matrix_world.to_quaternion().angle<1e-4
        assert all(abs(k-1)<.00001 for k in obj.scale)
        assert obj.type==('MESH' if name in ('Body','Gear') else 'EMPTY')
        origins[name]=vector(obj.matrix_world.translation)
        counts[name]=0
        if obj.type=='MESH':
            meshes.append(obj); data=obj.data
            assert len(data.uv_layers)==1
            assert all(0<=k<=1 for p in data.uv_layers.active.data for k in p.uv)
            data.calc_loop_triangles()
            counts[name]=len(data.loop_triangles)
            xyz=[obj.matrix_world@v.co for v in data.vertices]
            points.extend(xyz)
            if name=='Gear':
                contact=[p.x for p in xyz if abs(p.z)<1e-6]
                assert all(any(abs(x-p)<1e-5 for p in contact) for x in (-.158,0,.158))
                log('Three wheel contacts verified')
            assert all(t.area>1e-12 for t in data.loop_triangles)
            materials.update(m.name for m in data.materials)
        log(name,'parent',parent,'origin',origins[name],'triangles',counts[name])
    for n in doc['nodes']:
        if 'mesh' in n:
            tris=sum(doc['accessors'][p['indices']]['count']//3 for p in doc['meshes'][n['mesh']]['primitives'])
            assert tris==counts[n['name']]
        if n['name'].startswith('Exhaust'):
            assert abs(n['translation'][2]+.86)<1e-5
    lo=Vector(tuple(min(p[i] for p in points) for i in range(3)))
    hi=Vector(tuple(max(p[i] for p in points) for i in range(3)))
    size=hi-lo; ntri=sum(counts.values())
    log('Bounding box XYZ',vector(lo),vector(hi),'size',vector(size))
    log('Triangles',ntri,'file bytes',OUT.stat().st_size)
    log('Materials',sorted(materials))
    assert materials==set(PALETTE) and len(doc['materials'])==5
    assert 5000<=ntri<=9000 and abs(lo.z)<.00001
    assert all(abs(a-b)<.03 for a,b in zip(size,(1.05,1.8,.48)))
    images=[im for im in bpy.data.images if im.type=='IMAGE' and not im.name.startswith('Render Result')]
    assert any(tuple(img.size)==(N,N) for img in images)
    log('Texture',[(im.name,tuple(im.size)) for im in images])
    share,brown=projected(meshes)
    assert 8<=share<=12
    rows='\n'.join('| `%s` | %s | %s | %s |'%(k,v or '—',origins[k],format(counts[k],',')) for k,v in parents.items())
    for name,expected in [(rootname,(0,0,0)),('Body',(0,0,0)),('Gear',(0,.12,.166)),
                           ('Exhaust',(0,.86,.20))]:
        assert (nodes[name].matrix_world.translation-Vector(expected)).length < 1e-5
    assert all(abs(p-q)<1e-5 for p,q in [(lo.y,-.94),(hi.y,.86),(size.y,1.8)])
    assert len(doc['buffers'])==1 and 'uri' not in doc['buffers'][0]
    assert 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    assert abs(next(m for m in doc['materials'] if m['name']==P)['pbrMetallicRoughness']['roughnessFactor']-.79)<.001
    for n in doc['nodes']:
        log('glTF',n['name'],'XYZ',vector(n.get('translation',(0,0,0))))
    report=f"""# Iraq Pursuit Jet

The landed aircraft measures **{size.y:.3f} long × {size.x:.3f} wide × {size.z:.3f} high** in tiles. Its `lengthTiles` value is **1.8**. The GLB contains **{ntri:,} triangles** and occupies **{OUT.stat().st_size:,} bytes**.

## Geometry and pivots

One Blender unit equals one tile. The nose points along Blender −Y and glTF +Z. The root is on the ground below the mid-fuselage. The imported Blender XYZ bounds run from {vector(lo)} to {vector(hi)}. All three tyres touch Z = 0.

| Object | Parent | Blender XYZ origin | Triangles |
| --- | --- | --- | ---: |
{rows}

All nodes have zero rotation and unit scale. `Gear` contains the wheels, legs, braces and open doors. Its pivot lies on the common main-leg attachment axis. Hide the whole node in flight. Its glTF XYZ origin is (0, 0.166, −0.120). The empty `Exhaust` sits at the centre of the nozzle exit, glTF (0, 0.200, −0.860), with the rearward direction along glTF −Z.

## Paint and coverage

The two meshes use one shared UV layout and five materials called `Paint`, `TeamColor`, `Dark`, `Metal` and `Glass`. A single 2048 × 2048 sRGB JPEG at quality 88 contains the base colours, soft camouflage, seams, fasteners, vent streaks, edge wear, dust and soot. All five materials use the same texture index. Image bufferView {doc['images'][0]['bufferView']} is embedded and has no URI. The skin and team panels use roughness 0.79. The canopy has a smoke tint and alpha blending.

**{share:.2f}%** of the aircraft area seen from directly above uses `TeamColor`. That includes the outer delta panels, fin and single band on the spine. A 1,250 × 1,600 orthographic depth test on the re-imported meshes counts only the nearest surface at each aircraft pixel. It excludes shadows and the ground. The light brown mask covers approximately **{brown:.1f}%** of visible two-tone paint before the small grain perturbations.

## Rebuild and verification

Run in this directory with Blender 5.3.1.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python build.py -- --check
```

The build creates the model, bakes the atlas, exports, clears the scene and renders both previews from the re-imported GLB. The sun, sky, sand and camera exist only in the preview scene. The second command repeats the binary and import checks in a fresh process and writes these measurements. It checks the packed JPEG, node hierarchy, origins, dimensions, triangle counts, materials, UV layout and team coverage.

## Scope

The build uses the approved air arm’s atlas and material helpers with new airframe geometry and panel layouts. The four stores and closed air brake are static parts of `Body`. The landing gear switches visibility as a unit. There is no retraction animation. The optional roughness texture is omitted because each material uses a constant roughness. Both previews show the landed configuration. Flight checks with `Gear` hidden used a scale of 60 and 120 pixels per aircraft length. At 60 pixels the silhouette, canopy and grey tips carry most of the detail.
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
