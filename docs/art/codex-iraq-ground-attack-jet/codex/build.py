"""Build and inspect the Stride air arm's original single-seat jet.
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
OUT = HERE / 'ground-attack-jet.glb'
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
        chart=Chart([xy for row in rows for xy in row],scale)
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

# Station, half-beam, keel, crown, and cross-section exponent.
HULL=[
    (-.931,.021,.178,.216,.88),(-.908,.046,.156,.229,.86),
    (-.861,.062,.14,.241,.86),(-.775,.076,.126,.253,.86),
    (-.691,.083,.116,.264,.83),(-.586,.089,.111,.269,.78),
    (-.456,.093,.11,.268,.77),(-.318,.099,.111,.26,.75),
    (-.220,.111,.112,.226,.74),(-.115,.135,.113,.228,.72),
    (.045,.147,.117,.242,.67),(.246,.15,.121,.243,.66),
    (.396,.146,.124,.244,.7),(.536,.135,.132,.244,.74),
    (.683,.108,.145,.24,.8),(.816,.051,.169,.238,.8),
    (.871,.016,.195,.23,.9)]
def fuselage():
    longpart([(y,0,(top+bot)/2,w,(top-bot)/2,a) for y,w,bot,top,a in HULL],
             P,'hull',20,1.25)
    # Raised spine, scalloped at the fore shoulders of the twin inlets.
    def spinetags(j,k):
        return (T,'spine') if j==4 else (P,'spine')
    longpart([(y,0,z,w,h,.77) for y,z,w,h in [
        (-.51,.246,.058,.032),(-.379,.252,.068,.05),(-.302,.251,.064,.047),
        (-.232,.246,.039,.046),(-.168,.238,.034,.046),(-.046,.242,.034,.049),
        (.132,.241,.043,.054),(.289,.241,.039,.053),(.45,.241,.031,.049),
        (.638,.231,.027,.041),(.805,.219,.018,.035),(.856,.22,.009,.013)]],
        P,'spine',12,1.13,bands=spinetags)
    # Offset dark nose detail. All stores and fittings are static exterior art.
    longpart([(-.934,.019,.17,.023,.021),(-.899,.019,.165,.024,.022),
              (-.84,.019,.152,.022,.018),(-.794,.019,.147,.012,.012)],D,'casting',10)
    for i in range(6):
        a=2*pi*i/6
        x=.019+.012*cos(a); z=.17+.012*sin(a)
        tube((x,-.95,z),(x,-.928,z),.0056,D,'muzzle',6)
    tube((.019,-.944,.17),(.019,-.932,.17),.005,D,'void',6)

def cockpit():
    # Sill and windscreen bow. A shallow curve below the glass lets the
    # titanium side cheeks run up under the grey frame.
    sections=[
      (-.725,.009,.246,.255),(-.692,.039,.25,.275),(-.629,.055,.257,.318),
      (-.586,.062,.258,.342),(-.535,.064,.259,.354),(-.462,.063,.259,.355),
      (-.406,.059,.258,.343),(-.35,.051,.256,.32),(-.298,.034,.255,.292),
      (-.263,.009,.256,.271)]
    def arc(row,extra=0,bottom=0):
        y,w,z,top=row
        p=[((w+extra)*cos(a*pi/10),y,z+extra*.5+(top-z+extra)*sin(a*pi/10)) for a in range(11)]
        p.extend([(-w*.79,y,z-.010-bottom),(w*.79,y,z-.010-bottom)])
        return p
    loft([arc(q) for q in sections],G,'glass',1.1,bands=lambda j,i:
         (D,'frame') if i>=10 or j in (0,8) else (G,'glass'))
    for k,width in [(1,.008),(3,.010),(7,.015)]:
        def at(d):
            mid=sections[k]; nxt=sections[k+(1 if d>0 else -1)]
            return [lerp(a,b,d/(nxt[0]-mid[0])) for a,b in zip(mid,nxt)]
        loft([arc(at(-width/2),.0026),arc(at(width/2),.0026)],D,'frame',.85,caps=False)
    for s in (-1,1):
        rows=[]
        for y,w,z,top in sections:
            rows.append([(s*(w+off),y,z+dz) for off,dz in
                         [(-.006,-.012),(.004,-.013),(.005,.004),(.002,.008),(-.003,.007)]])
        loft(rows,D,'frame',.76,False)
        # Wrap-around side armour with a chamfered upper and lower edge.
        rows=[]
        for y,x,hi,lo in [(-.731,.073,.227,.19),(-.66,.086,.248,.154),
                           (-.56,.093,.253,.144),(-.452,.096,.252,.148),
                           (-.354,.099,.244,.165),(-.312,.099,.222,.193)]:
            rows.append([(s*a,y,b) for a,b in [(x-.022,lo),(x-.008,lo),
                (x,lo+.01),(x,hi-.015),(x-.012,hi-.003),(x-.037,hi+.005),(x-.04,lo+.004)]])
        loft(rows,M,'tub',1.38,False)
    # Recessed coaming, headrest and helmet, visible through the smoke tint.
    block((0,-.499,.272),(.093,.205,.019),D,'seat',.012)
    block((0,-.573,.285),(.083,.044,.032),D,'seat',.011)
    block((0,-.432,.3),(.065,.035,.059),D,'frame',.006)
    block((0,-.467,.292),(.065,.056,.039),M,'seat',.012)
    longpart([(y,0,.315,w,h) for y,w,h in [(-.505,.012,.013),(-.493,.022,.022),
             (-.473,.023,.024),(-.458,.014,.017)]],P,'helmet',10,.55,
             bands=lambda j,i:(D,'visor') if j==0 and 2<=i<=7 else (P,'helmet'))
    # Probe alongside the cockpit on the shoulder.
    longpart([(-.666,-.084,.223,.012,.012),(-.601,-.087,.226,.015,.016),
              (-.52,-.086,.219,.013,.014)],P,'probe',8,.65)
    tube((-.088,-.608,.226),(-.117,-.714,.25),.008,P,'probe',8,.006)
    tube((-.117,-.714,.25),(-.117,-.825,.256),.006,M,'probe',8)
    tube((-.117,-.825,.256),(-.117,-.847,.257),.009,D,'casting',8,.006)

def engines(s):
    # The forward-facing lips rake back at the crown, leaving a visible
    # dark interior even in the plan view. Rings run out from the inside.
    inlet=[
      (-.094,.092,.268,.046,.032,.63,.016),
      (-.159,.092,.269,.050,.033,.60,.034),
      (-.171,.092,.269,.051,.033,.60,.036),
      (-.174,.092,.269,.056,.038,.60,.036),
      (-.165,.092,.269,.06,.042,.61,.035),
      (-.141,.092,.266,.0625,.047,.64,.033),
      (-.062,.092,.242,.067,.074,.69,.014),
      (.038,.091,.224,.071,.092,.78,0),
      (.217,.09,.22,.075,.091,.81,0),
      (.395,.086,.217,.078,.088,.87,0),
      (.575,.082,.215,.078,.082,.96,0),
      (.694,.080,.213,.074,.077,1,0),
      (.78,.079,.212,.071,.072,1,0),
      (.807,.079,.212,.068,.069,1,0)]
    def tint(j,i):
        if j==0:return D,'void'
        if j<4:return D,'lip'
        return P,'engine'
    longpart([(y,s*x,z,w,h,sh,k) for y,x,z,w,h,sh,k in inlet],P,'engine',16,1.2,
             ends=((D,'void'),(D,'soot')),bands=tint,along=(0,1,0))
    # Nested metal and carbon rings with a recessed exit.
    longpart([(y,s*.079,.212,r,r) for y,r in [(.794,.066),(.815,.068),(.841,.067),
         (.846,.0645),(.86,.065),(.937,.058),(.95,.057),(.95,.051),(.932,.05),(.846,.041)]],
         D,'nozzle',20,1.05,bands=lambda j,i: (M,'heat') if j in (0,2,6) else
         ((D,'void') if j>6 else (D,'nozzle')),ends=(None,(D,'void')),along=(0,1,0))

def plan(x):
    # A straight 29 degree leading edge outside the fillet.
    return -.147+(x-.204)*.56, .366-(x-.204)*.065
def wing(s):
    shape=[(0,0),(.014,.49),(.053,.8),(.24,1),(.56,.76),(.756,.47),(.985,.112),
           (1,-.03),(.987,-.159),(.66,-.43),(.28,-.61),(.066,-.48),(.014,-.28)]
    def section(x,front,back,z,h):
        return [(s*x,lerp(front,back,u),z+v*h) for u,v in shape]
    rows=[section(.06,-.535,.45,.184,.054),section(.106,-.383,.415,.184,.047),
          section(.14,-.256,.39,.183,.04),section(.17,-.186,.376,.183,.035)]
    for x,z,h in [(.204,.182,.031),(.318,.18,.026),(.445,.18,.021),(.568,.181,.0165),
                  (.678,.182,.012),(.717,.182,.010),(.725,.182,.008)]:
        rows.append(section(x,*plan(x),z,h))
    loft(rows,P,'wing',1.44,True,bands=lambda j,i: (T if j>=7 else P,'wing'),
         ends=((P,'wing'),(T,'tip')),split=(7,))
    # Shallow brake leaves and a recessed hinge at the squared ends.
    for top in (1,-1):
        rows=[]
        for x in [.627,.699,.713]:
            h=.0165-(x-.568)*.041
            f,r=plan(x); l=lerp(f,r,.604)
            rows.append([(s*x,y,.182+top*(h*a+b)) for y,a,b in
                         [(l,.60,0),(l,.73,.0017),(r-.008,.17,.0017),(r-.008,.10,0)]])
        loft(rows,T,'brake',1.25,False)
    tube((s*.641,.256,.192),(s*.699,.266,.190),.0028,M,'hinge',6)
    for x in [.232,.42,.557]:
        y=plan(x)[1]
        longpart([(y-.117,s*x,.17,.007,.01),(y-.02,s*x,.17,.009,.013),(y+.037,s*x,.172,.003,.005)],
                 P,'hinge',6,.56)
    # Under-wing fairings and inert external stores.
    for x,y0,y1,z0,z1 in [(.29,-.08,.234,.134,.177),(.488,.044,.23,.133,.18)]:
        rows=[]
        for z,a,b,w in [(z0,y0+.028,y1-.018,.014),(z1,y0,y1,.011)]:
            rows.append([(s*(x+dx),y,z) for dx,y in [(-w,a+.021),(0,a),(w,a+.021),
                    (w,b-.013),(0,b),(-w,b-.013)]])
        loft(rows,P,'pylon',.66,False)
    longpart([(y,s*.29,.101,r,r) for y,r in [(-.254,.007),(-.235,.023),(-.196,.038),
              (-.116,.048),(.043,.05),(.17,.047),(.312,.03),(.417,.007)]],
             P,'tank',12,.96)
    longpart([(y,s*.488,.116,r,r) for y,r in [(-.078,.027),(-.067,.034),(-.047,.035),
              (.178,.035),(.215,.031),(.225,.025)]],P,'pod',12,.89,
             ends=((D,'podface'),(D,'soot')),bands=lambda j,i:
             (D,'casting') if j in (0,4) else (P,'pod'))

def tail():
    # Low stabilizers, separate small ventral fillets, tall single rudder.
    foil=[(0,0),(.051,.65),(.312,1),(.789,.43),(1,.06),(.985,-.18),(.4,-.68),(.078,-.56)]
    for s in (-1,1):
        rows=[]
        for x,f,b,z,h in [(.038,.48,.816,.201,.029),(.129,.576,.86,.204,.021),
                           (.195,.643,.876,.208,.016),(.32,.77,.904,.216,.009),(.329,.781,.904,.216,.0065)]:
            rows.append([(s*x,lerp(f,b,u),z+v*h) for u,v in foil])
        loft(rows,P,'stabilizer',1.33,split=(4,))
        loft([[(s*(x+u*w),y,z) for y,u in [(f,0),(f+.023,1),(r,1),(r,-1),(f+.023,-1)]]
               for x,z,w,f,r in [(.126,.166,.008,.431,.712),(.15,.078,.004,.618,.743)]],
             P,'strake',.82,False)
    rows=[]
    for z,l,r,w in [(.225,.264,.85,.025),(.287,.346,.853,.023),(.319,.45,.857,.02),
                    (.476,.668,.895,.011),(.498,.701,.897,.009),(.50,.708,.891,.007)]:
        rows.append([(w*a,lerp(l,r,u),z) for u,a in [(0,0),(.047,.68),(.24,1),(.68,.65),
             (.986,.19),(1,0),(.986,-.19),(.68,-.65),(.24,-1),(.047,-.68)]])
    loft(rows,T,'fin',1.35,split=(5,))
    # A narrow spine blade and two low aerials toward the belly.
    for x,y,z,d in [(0,.151,.292,.043),(-.061,.399,.132,-.037),(.061,.399,.132,-.037)]:
        loft([[(x+dx,y+dy+off,h) for dx,dy in [(-w,0),(w,0),(w,l),(-w,l)]]
              for h,off,l,w in [(z,0,.039,.0035),(z+d,.022,.013,.0018)]],D,'casting',.55,False)
    tube((0,.878,.48),(0,.942,.48),.0033,D,'casting',6,.0019)

def wheel(x,y,r,half,n):
    rings=[]
    for f,q in [(-.82,.47),(-1,.61),(-1,.85),(-.66,.982),(.0,1),(.66,.982),(1,.85),(1,.61),(.82,.47)]:
        rings.append([(x+f*half,y+q*r*sin(i*2*pi/n),r-q*r*cos(i*2*pi/n)) for i in range(n)])
    loft(rings,D,'rubber',.73,ends=((M,'hub'),(M,'hub')),bands=lambda j,i:
         (M,'rim') if j in (0,7) else (D,'rubber'))
    for s in (-1,1):
        tube((x+s*half*.77,y,r),(x+s*half*1.065,y,r),r*.245,P,'hub',8,r*.18)

def landing():
    for s in (-1,1):
        wheel(.163*s,.182,.052,.021,16)
        tube((s*.112,.115,.165),(s*.135,.167,.088),.012,P,'leg',8)
        tube((s*.135,.167,.088),(s*.136,.182,.052),.009,M,'piston',8)
        tube((s*.131,.182,.052),(s*.157,.182,.052),.011,M,'leg',8)
        tube((s*.13,.173,.084),(s*.078,.248,.126),.0055,D,'leg',6)
        tube((s*.094,.226,.117),(s*.071,.259,.136),.0085,P,'leg',6)
        loft([[(s*(x+dx),y,z) for dx,y in [(-.003,f),(.003,f),(.003,b),(-.003,b)]]
              for x,f,b,z in [(.177,.092,.245,.168),(.196,.101,.24,.098),(.2,.143,.213,.061)]],
             P,'door',.9,False)
        block((s*.141,.174,.14),(.073,.157,.009),D,'void')
    wheel(0,-.548,.037,.014,12)
    tube((.0,-.503,.135),(.0,-.535,.081),.01,P,'leg',8)
    tube((.0,-.535,.091),(.0,-.543,.07),.007,M,'piston',8)
    tube((0,-.534,.085),(0,-.438,.116),.0055,D,'leg',6)
    block((0,-.542,.075),(.048,.015,.012),P,'leg')
    block((0,-.505,.113),(.078,.18,.009),D,'void')
    for s in (-1,1):
        tube((.02*s,-.542,.075),(.02*s,-.549,.037),.006,P,'leg',6)
        loft([[(s*(x+dx),y,z) for dx,y in [(-.002,f),(.002,f),(.002,b),(-.002,b)]]
              for x,z,f,b in [(.037,.123,-.603,-.401),(.056,.072,-.581,-.421)]],
             P,'door',.8,False)

def model():
    global mesh
    charts.clear()
    body=mesh=Mesh('Body')
    for fn in [fuselage,cockpit,lambda:engines(-1),lambda:engines(1),lambda:wing(-1),lambda:wing(1),tail]:
        fn(); log(fn.__name__,mesh.count())
    gear=mesh=Mesh('Gear',(0,.115,.158))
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
        mat.use_nodes=True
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
    root=empty('IraqGroundAttackJet')
    fixed=body.object(root)
    gear.object(fixed)
    for n,x in [('Exhaust',-.079),('Exhaust2',.079)]:
        empty(n,fixed,(x,.95,.212))
    bpy.context.view_layer.update()
    return body,gear

def light_scene():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=3 if QUICK else 5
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
    world=bpy.data.worlds.new('Pale afternoon sky')
    sc.world=world; world.use_nodes=True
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
    mat.use_nodes=True; sand.data.materials.append(mat)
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
            cam.location=(0,0,5); cam.data.ortho_scale=2.22
        else:
            sc.render.resolution_x,sc.render.resolution_y=(1000,800) if QUICK else (1550,1240)
            direction=Vector((.795,-.607,math.tan(math.radians(50)))).normalized()
            orient=direction.to_track_quat('Z','Y')
            cam.rotation_euler=orient.to_euler()
            # Fit both squared tips and the exhausts without cropping the shadow.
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
            val=2 if data.materials[f.material_index].name==T else 1
            z0=a.z; dz1=b.z-a.z; dz2=c.z-a.z
            for start,count,u,v,du,dv in scan(tri,w,h):
                z=z0+dz1*u+dz2*v; inc=dz1*du+dz2*dv
                for i in range(start,start+count):
                    if z>depth[i]:
                        depth[i]=z;cover[i]=val
                    z+=inc
    ratio=100*cover.count(2)/(w*h-cover.count(0))
    log('Visible TeamColor %.3f%%'%ratio)
    return ratio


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
    l,r=plan(a)
    if a<.204:
        d=max(0,.204-a)
        l-=d*(.05+14*d); r+=d*.305
    chord=r-l
    lead=y-l; trail=r-y
    # Long forward skin, then the split between flaps and ailerons.
    v=seam(lead-.115*chord,.87)+seam(trail-.24*chord,1.5)
    v+=fasten(lead-.115*chord-.006,a)+fasten(trail-.24*chord-.007,a)
    if lead<.026:v+=.205*sat(1-lead/.026)**1.7
    if trail<.025:v+=.14*sat(1-trail/.025)**1.4
    v+=seam(a-.568,1.1)+seam(a-.714)
    v+=fasten(a-.558,y)+fasten(a-.576,y)
    if a<.203:v+=.19*sat((.203-a)/.051)
    if trail<.24*chord:
        v+=seam(a-.43,1.42)+seam(a-.227,1.23)+seam(a-.62,1.3)
        v+=.038 if a>.43 else .015
        v+=seam(trail-.013,.53)
    elif lead>.115*chord:
        v+=seam(a-.214,.83)+seam(a-.337,.615)+seam(a-.466,.8)
        v+=fasten(a-.22,y)+fasten(a-.474,y)
        if .211<a<.47:v+=seam(trail-.395*chord,.58)
        if .337<a<.466 and trail<.395*chord:v+=.036
        v+=hatch(a-.266,y-.078,.024,.033,.008)
        v+=hatch(a-.376,y-.13,.015,.026,.006)
        v+=hatch(a-.522,y-.166,.018,.014,.004)
        if a<.33:v+=seam(hypot(a-.29,y-.174)-.014)
        if a>.56:v+=seam(hypot(a-.614,y-.19)-.011,.75)
    if z<.18: v+=.085
    return v

def hull_dirt(a,y,z):
    v=.0
    if y<-.273:
        v+=seam(y+.852,.85)+seam(y+.765)+seam(y+.663,.75)+seam(y+.396,.8)
        v+=fasten(y+.758,z+a)+fasten(y+.655,z+a)
        v+=seam(z-.176,.68)+seam(z-.221,.59)
        if z<.207:v+=hatch(y+.715,z-.167,.026,.019)
        if y<-.886:v+=.087*sat((-y-.886)/.04)
        if a<.083 and y>-.716:v+=.10*sat((.083-a)/.027)
    else:
        v+=seam(y+.228)+seam(y+.066)+seam(y-.24)+seam(y-.435)+seam(y-.62)
        v+=seam(z-.153,.88)+seam(z-.198)
        v+=hatch(y-.329,a-.058,.048,.026)
        v+=.18*sat((y-.624)/.21)
    return v

def engine_dirt(a,y,z):
    # Surface station joints, service covers, hot rear cowling and vent wakes.
    v=seam(y+.091-(z-.27)*.52,.96)
    v+=seam(y-.034,.82)+seam(y-.261)+seam(y-.419,.89)+seam(y-.625,1.28)
    v+=seam(y-.723)+seam(y-.782,1.43)
    v+=fasten(y-.268,a)+fasten(y-.426,a)+fasten(y-.633,a)+fasten(y-.716,a)
    if z>.229:
        v+=seam(a-.141,.9)+seam(a-.048,.66)
        v+=fasten(a-.136,y)
        if y<.23:
            v+=hatch(a-.092,y-.123,.036,.062,.012)
            v+=louver(a-.092,y-.109,.022,.042)
            v+=seam(hypot(a-.089,y+.023)-.014,.83)
        else:
            v+=hatch(a-.097,y-.339,.024,.039,.01)
            v+=louver(a-.106,y-.465,.015,.053)
            v+=seam(a-.08,.63) if y>.42 else 0
            v+=hatch(a-.102,y-.673,.013,.018)
        v+=.115*sat((.061-a)/.028)
    else:
        v+=seam(z-.196)+hatch(y-.31,z-.183,.068,.029)
    if y>.62:
        v+=.27*sat((y-.62)/.19)**1.8+.14*sat((y-.77)/.04)
        v+=.047*(.5+.5*cos(a*420))*sat((y-.634)/.15)
    return v

def panel(tag,a,y,z):
    if tag=='wing':return wing_dirt(a,y,z)
    if tag=='hull':return hull_dirt(a,y,z)
    if tag=='engine':return engine_dirt(a,y,z)
    if tag=='stabilizer':
        f=.576+(a-.129)*1.022
        b=.86+(a-.129)*.232
        v=seam(y-f-.014,.9)+seam(b-y-.264*(b-f),1.35)+seam(a-.286)
        v+=seam(a-.196,.57)+fasten(a-.279,y)+fasten(y-f-.019,a)
        v+=.185*sat((f+.018-y)/.018)+.15*sat((.17-a)/.038)
        v+=hatch(a-.166,y-.684,.013,.022)
        return v
    if tag=='spine':
        v=seam(y+.168)+seam(y+.046)+seam(y-.093)+seam(y-.251)
        v+=fasten(y+.056,a)+seam(a-.023,.76)
        v+=hatch(a,y-.021,.016,.031,.005)+louver(a,y-.205,.011,.026)
        v+=.14*sat((y-.33)/.15)
        if -.215<y<.29:v+=.14*sat((a-.01)/.021)
        return v
    if tag=='fin':
        u=(z-.319)/.18
        v=seam(y-.75-.082*u,1.31)+seam(z-.467)+seam(z-.342)
        v+=seam(y-.471-.248*u,.88)+fasten(z-.46,y)+fasten(y-.741-.082*u,z)
        v+=hatch(y-.633,z-.374,.023,.019)
        v+=.132*sat((.316-z)/.036)
        return v
    if tag=='brake':
        return .028+seam(a-.637)+seam(a-.7)+seam(y-.32)+fasten(a-.692,y)
    if tag=='tank':
        v=seam(y+.185)+seam(y+.102)+seam(y-.161)+seam(y-.248)+seam(z-.103,.64)
        v+=fasten(y+.107,a)+hatch(a-.29,y+.023,.016,.024)
        return v
    if tag=='pod':return seam(y+.026)+seam(y-.142)+seam(z-.129)
    if tag=='door':return .07+seam(z-.107)+fasten(z-.103,y,.018)+hatch(y-.18,z-.13,.037,.022)
    if tag=='tub':
        v=seam(y+.653)+seam(y+.43)+seam(z-.22,.78)+hatch(y+.56,z-.193,.036,.018)
        v+=fasten(z-.229,y,.029)*1.8+fasten(z-.163,y,.029)*1.8+fasten(y+.443,z,.024)*1.6
        return v
    if tag=='nozzle' or tag=='heat':
        phase=atan2(z-.212,a-.079)*2.865
        return (.20*(phase%1)+.44*sat(1-abs(phase%1-.5)*10)+seam(y-.875)+seam(y-.932))
    return 0

SOURCES={'seat':(43,42,37),'glass':(41,61,71),'lip':(52,52,48),'frame':(55,55,51),
    'soot':(42,40,36),'rubber':(48,46,41),'heat':(96,88,76),'tub':(121,117,105),
    'piston':(168,163,149),'void':(17,17,16),'podface':(73,68,59),'helmet':(137,132,109),
    'muzzle':(39,39,36),'visor':(23,28,27),'nozzle':(63,61,56),'casting':(48,47,42),
    'rim':(118,112,94),'hinge':(128,119,99)}
def paint(mat,tag,x,y,z,nz,grain):
    a=abs(x)
    coarse=noise.noise((x*16,y*16,z*16))
    mid=noise.noise((x*75,y*75,z*75))
    if mat==P and tag not in ('helmet','hinge'):
        # Asymmetric low-contrast ribbons crossing adjacent UV charts.
        track=y+.43*x+.053*sin(13*x+6*y)+.026*sin(26*x-10*y)+.024*cos(17*y+4*x)
        track+=.006*coarse+.0018*mid
        t=abs((track+.085)% .486-.243)
        width=.074+.016*sin(11*x-7*y)+.011*cos(y*14+16*x)
        m=sat(.5+(width-t)/.023)
        r=196-39*m; g=174-41*m; b=135-37*m
        if tag=='hull' and y<-.652 and z>.205:
            border=min(.049,.015+.19*(y+.931))
            shade=sat((border-a)/.002)*sat((z-.205)/.01)
            r=lerp(r,58,shade); g=lerp(g,56,shade); b=lerp(b,51,shade)
    else:
        r,g,b=SOURCES.get(tag,PALETTE[mat][0])
    if tag=='glass':
        k=sat((z-.257)/.097)
        return (25+25*k,39+35*k,43+42*k)
    v=panel(tag,a,y,z)
    if tag=='podface':
        d=hypot(a-.488,z-.116)
        angle=atan2(z-.116,a-.488)
        hole=min(d,hypot(.017-d*cos(angle%(pi/4)-pi/8),d*sin(angle%(pi/4)-pi/8)))
        v+=.74*sat((.006-hole)/.002)
    if tag=='rubber':
        v+=.14*(.5+.5*cos((a-.163)*580)) if y>0 else .08*cos(a*630)
    if tag=='muzzle' and y<-.948:v+=.29
    if tag=='void':return (15,15,14)
    dye=coarse*9.2+mid*8.6+grain*10.8
    # Dust is thickest on the gear and at the underside's panel boundaries.
    soil=sat((.192-z)*6+.15*max(0,-nz))
    dust=(.12+.062*mid+.064*coarse)*soil
    if tag in ('leg','door','rim','hub','piston','rubber'):
        dust+=.048+.04*mid
    if tag in ('rubber','nozzle','muzzle','seat'):dye*=.47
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


def inspect():
    doc=chunks()
    clear()
    bpy.ops.import_scene.gltf(filepath=str(OUT))
    bpy.context.view_layer.update()
    nodes={o.name:o for o in bpy.context.scene.objects}
    rootname='IraqGroundAttackJet'
    parents={rootname:None,'Body':rootname,'Gear':'Body','Exhaust':'Body','Exhaust2':'Body'}
    assert set(nodes)==set(parents)
    assert len(doc['nodes'])==5
    counts={}; materials=set(); points=[]; meshes=[]; origins={}
    def vector(v):return '('+', '.join('%0.3f'%(c if abs(c)>.00001 else 0) for c in v)+')'
    for name,parent in parents.items():
        obj=nodes[name]
        assert (obj.parent.name if obj.parent else None)==parent
        assert obj.matrix_world.to_quaternion().angle<1e-4
        assert obj.type==('MESH' if name in ('Body','Gear') else 'EMPTY')
        origins[name]=vector(obj.matrix_world.translation)
        counts[name]=0
        if obj.type=='MESH':
            meshes.append(obj); data=obj.data
            assert len(data.uv_layers)==1
            data.calc_loop_triangles()
            counts[name]=len(data.loop_triangles)
            points.extend(obj.matrix_world@v.co for v in data.vertices)
            materials.update(m.name for m in data.materials)
        log(name,'parent',parent,'origin',origins[name],'triangles',counts[name])
    for n in doc['nodes']:
        if 'mesh' in n:
            tris=sum(doc['accessors'][p['indices']]['count']//3 for p in doc['meshes'][n['mesh']]['primitives'])
            assert tris==counts[n['name']]
        if n['name'].startswith('Exhaust'):
            assert abs(n['translation'][2]+.95)<1e-5
    lo=Vector(tuple(min(p[i] for p in points) for i in range(3)))
    hi=Vector(tuple(max(p[i] for p in points) for i in range(3)))
    size=hi-lo; ntri=sum(counts.values())
    log('Bounding box XYZ',vector(lo),vector(hi),'size',vector(size))
    log('Triangles',ntri,'file bytes',OUT.stat().st_size)
    log('Materials',sorted(materials))
    assert materials==set(PALETTE) and len(doc['materials'])==5
    assert 5000<=ntri<=9000 and abs(lo.z)<.00001
    assert all(abs(a-b)<.03 for a,b in zip(size,(1.45,1.9,.5)))
    images=[im for im in bpy.data.images if im.type=='IMAGE' and not im.name.startswith('Render Result')]
    assert any(tuple(img.size)==(N,N) for img in images)
    log('Texture',[(im.name,tuple(im.size)) for im in images])
    share=projected(meshes)
    assert 8<=share<=12
    rows='\n'.join('| `%s` | %s | %s | %s |'%(k,v or '—',origins[k],format(counts[k],',')) for k,v in parents.items())
    report=f"""# Iraq Ground Attack Jet

This original game mesh faces Blender −Y and glTF +Z. One Blender unit equals one tile. The root is at ground level beneath the mid-fuselage.

## Verified binary

The GLB contains **{ntri:,} triangles** and occupies **{OUT.stat().st_size:,} bytes**. The re-imported aircraft measures **{size.y:.3f} long × {size.x:.3f} wide × {size.z:.3f} high** in tiles. Its Blender XYZ bounds run from {vector(lo)} to {vector(hi)}. The bottoms of the tyres touch Z = 0. The value of `lengthTiles` is 1.9.

| Object | Parent | Origin in Blender XYZ | Triangles |
| --- | --- | --- | ---: |
{rows}

All rotations are zero. Gear has a common pivot at the main strut attachments and includes the wheels, legs and open doors. Hide the complete Gear node for flight. Exhaust and Exhaust2 sit on the left and right exit planes. Their glTF XYZ positions are (−0.079, 0.212, −0.950) and (0.079, 0.212, −0.950). The engine effect can extend along glTF −Z.

## Finish and coverage

The materials are `Paint`, `TeamColor`, `Dark`, `Metal` and `Glass`. A single 2048 × 2048 sRGB JPEG contains the baked surface colour and weathering on one shared UV layout. All five materials reference the same glTF texture. The image uses bufferView {doc['images'][0]['bufferView']} with no URI. Each material supplies constant roughness. The canopy uses translucent smoked glass.

The grey tips, fin and spine band cover **{share:.2f}%** of the top view. This is the fraction of aircraft pixels with TeamColor nearest the camera in a 1,250 × 1,600 orthographic depth test of the re-imported geometry. Ground and shadows are excluded. A separate check of the soft paint mask put light brown on about 33% of the visible two-tone paint.

## Rebuild and checks

Run these commands in this directory with Blender 5.3.1.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python build.py -- --check
```

The second command repeats the GLB and scene checks without rendering. The two previews use the imported file, with a procedural sand plane, sky, sun and orthographic camera added after import. The binary excludes the preview scene and contains no animation.

## Scope

Flight checks at about 60 and 120 pixels used the exported model with Gear hidden. The gear switches visibility as one unit. There is no animated retraction. Fine seams, fasteners, grime and soot are baked into the colour image. The optional roughness map was omitted.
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
