"""USA Strike Jet. Run with Blender 5.3.1, from this directory.
Extra arguments after -- : draft (quick look), check (independent GLB audit).
All dimensions here are in tiles in Blender's right handed Z-up space.
"""
import bpy, math, random, os, sys, struct, json, time
from array import array
from math import sin, cos, pi, sqrt, atan2, floor
from mathutils import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
out = os.path.join(HERE, 'strike-jet.glb')
options = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
draft = 'draft' in options
start = time.time()
def log(*s):
    print('%.1fs' % (time.time()-start), *s, flush=True)
def wipe():
    bpy.ops.wm.read_factory_settings(use_empty=True)
wipe()
# A paint recipe, not an additional exported material. Tone variations in the
# sand finish are baked. No decals, masks or attributes required in the game.
swatches = {
    'sand': ('Paint','a38e6c'), 'rim': ('Paint','ab9572'),
    'shadow': ('Paint','897554'), 'khaki': ('Paint','92805e'),
    'olive': ('Paint','5e6045'), 'drab': ('Paint','51543d'),
    'deck': ('Paint','746848'), 'rubber': ('Dark','222322'),
    'pit': ('Dark','131614'), 'coal': ('Dark','32342f'),
    'edge': ('Metal','565647'),
    'iron': ('Metal','363731'), 'steel': ('Metal','616156'),
    'lens': ('Glass','192825'), 'pane': ('Glass','263838'),
    'team': ('TeamColor','9a9a9a')
}
m_names = ['Paint','Dark','Metal','Glass','TeamColor']

# Blender -Y is forward. Port lies on +X from the seat.
root = 'UsaStrikeJet'
origins = {root:(0,0,0), 'Body':(0,0,0), 'Gear':(0,.144,.161),
           'Exhaust':(.098,.98,.221), 'Exhaust2':(-.098,.98,.221),
           'TailplaneLeft':(.216,.728,.222),'TailplaneRight':(-.216,.728,.222)}
parents = {k:'Body' for k in origins}
parents.update({root:None,'Body':root})
parts = {k:[] for k in origins if k not in (root,'Exhaust','Exhaust2')}
part = 'Body'
X,Y,Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
def avg(p):
    return sum(p,V())/len(p)
def poly(points, mat='sand', outside=None, style=''):
    p = [V(v) for v in points]
    if outside is not None:
        n = (p[1]-p[0]).cross(p[-1]-p[0])
        if n.dot(V(outside))<0:
            p.reverse()
    parts[part].append((p, mat, style))
def bridge(a,b,mat,style='',inside=None):
    a,b = list(map(V,a)),list(map(V,b))
    mid = avg(a+b) if inside is None else V(inside)
    for i in range(len(a)):
        j=(i+1)%len(a)
        q=[a[i],a[j],b[j],b[i]]
        poly(q,mat[i] if isinstance(mat,list) else mat,avg(q)-mid,style)
def loft(rows,mat='sand',style='',caps=True,capmat=None):
    rows=[list(map(V,r)) for r in rows]
    if caps:
        poly(rows[0],capmat or (mat[0] if isinstance(mat,list) else mat),avg(rows[0])-avg(rows[1]),style)
        poly(rows[-1],capmat or (mat[0] if isinstance(mat,list) else mat),avg(rows[-1])-avg(rows[-2]),style)
    for a,b in zip(rows,rows[1:]):
        bridge(a,b,mat,style)
def tube(a,b,r,mat='iron',n=8,r2=None,align=None,cap=None,style='',phase=0):
    a,b=V(a),V(b)
    v=(b-a).normalized()
    d=V(align) if align is not None else (Z if abs(v.z)<.97 else X)
    u=(d-v*d.dot(v)).normalized()
    w=v.cross(u)
    profile=[u*cos(2*pi*i/n+phase)+w*sin(2*pi*i/n+phase) for i in range(n)]
    loft([[p+k*s for k in profile] for p,s in [(a,r),(b,r if r2 is None else r2)]],mat,style,True,cap)
def rect(c,u,v,a,b,cut=0):
    c,u,v=V(c),V(u),V(v)
    a,b=a/2,b/2
    cut=min(a*.87,b*.87,cut)
    xy=([(-a,-b),(a,-b),(a,b),(-a,b)] if not cut else
        [(-a+cut,-b),(a-cut,-b),(a,-b+cut),(a,b-cut),(a-cut,b),(-a+cut,b),(-a,b-cut),(-a,-b+cut)])
    return [c+u*x+v*y for x,y in xy]
def plate(p,delta,mat='sand',top=None,style='',bevel=0):
    p=list(map(V,p))
    h=V(delta)
    q=[x+h+(avg(p)-x)*bevel for x in p]
    poly(p,mat,-h)
    bridge(p,q,mat)
    poly(q,top or mat,h,style)
    return q
def box(c,size,mat='sand',cut=0,top=None,style='',bevel=0):
    w,l,h=size
    return plate(rect(V(c)-Z*h/2,X,Y,w,l,cut),Z*h,mat,top,style,bevel)
def shrink(points,f):
    m=avg(points)
    return [m+(p-m)*f for p in points]
def inlay(points,normal,edgemat,fill,margin=.1,depth=.001,style=''):
    # A gasket or a narrow chamfer around an inset pane.
    p=list(map(V,points))
    n=V(normal).normalized()
    inner=[a+n*depth for a in shrink(p,1-margin)]
    for i in range(len(p)):
        poly([p[i-1],p[i],inner[i],inner[i-1]],edgemat,n)
    poly(inner,fill,n,style)
    return inner
def count():
    return {k:sum(len(f[0])-2 for f in faces) for k,faces in parts.items()}

# All stations run fore to aft. This is the low, diamond-edged centre hull.
# Narrow facets below the chine pick up light at a different angle from
# either the shoulder or the belly.
def cross(y,x,z,w,h,clip=.20):
    return rect((x,y,z),X,Z,2*w,2*h,min(w,h)*clip)

def hull(r):
    y,w,t,b,c,f=r
    side=[(w*f,t),(w*.845,c+(t-c)*.53),(w,c+.004),(w*.975,c-.006),
          (w*.819,b+(c-b)*.22),(w*.54,b)]
    return [V((s*x,y,z)) for s in (1,-1) for x,z in (side if s==1 else side[::-1])]
stations=[
    (-1.120,.006,.229,.216,.223,.30),(-1.055,.026,.245,.201,.224,.38),
    (-.888,.068,.270,.177,.226,.44),(-.766,.087,.287,.160,.230,.52),
    (-.633,.102,.296,.148,.235,.62),(-.465,.119,.301,.139,.239,.64),
    (-.324,.139,.304,.135,.238,.59),(-.198,.162,.300,.132,.236,.56),
    (.017,.191,.284,.130,.236,.51),(.230,.202,.277,.130,.235,.49),
    (.425,.196,.271,.131,.233,.48),(.625,.169,.262,.138,.227,.46),
    (.750,.147,.256,.157,.222,.43),(.820,.080,.247,.187,.221,.40)]
profiles=list(map(hull,stations))
loft(profiles,'sand','skin',False)
poly(profiles[0],'khaki',-Y)
poly(profiles[-1],'iron',Y)

# Two shallow breaks about the nose and a faceted lower optical window.
def seam(r0,r1,t0,t1,shade):
    a,b=profiles[r0],profiles[r1]
    rings=[[V((p.x*1.006,p.y,.224+(p.z-.224)*1.008)) for p in
            (u.lerp(v,t) for u,v in zip(a,b))] for t in (t0,t1)]
    bridge(*rings,shade)
seam(1,2,.842,.871,'khaki')
seam(1,2,.871,.885,'shadow')
loft([cross(y,0,z,w,h,.53) for y,z,w,h in [
    (-.872,.181,.016,.009),(-.849,.164,.024,.019),(-.801,.163,.029,.021),(-.761,.169,.027,.009)]],
    'khaki','armor')
inlay(rect((0,-.8613,.1578),X,V((0,.646,-.763)),.023,.030,.004),
      (0,-.763,-.646),'iron','lens',.222,.002,'window')
inlay(rect((0,-.825,.1428),X,V((0,1,-.0625)),.028,.031,.004),
      (0,-.063,-1),'iron','lens',.19,.0009,'window')
for s in (-1,1):
    # Short blade-like receivers tucked against the chin.
    tube((s*.066,-.757,.199),(s*.081,-.770,.199),.006,'shadow',6,.005)
    tube((s*.081,-.770,.199),(s*.081,-.818,.197),.004,'iron',5,.0015)

# Raised cockpit sill, then the glazed enclosure. The widest rail flares
# outward toward the shoulder. The aft fairing becomes the thin dorsal keel.
rail=[(-.789,.036,.282),(-.747,.063,.295),(-.605,.086,.309),
      (-.447,.090,.315),(-.380,.078,.317),(-.333,.073,.317)]
def shoulder(y,w,z):
    return [(x,y,h) for x,h in [(-w*.72,z-.043),(-w*1.06,z-.020),
            (-w,z),(w,z),(w*1.06,z-.020),(w*.72,z-.043)]]
loft([shoulder(*q) for q in rail],'sand','armor')
canopy=[(-.747,.062,.295,.044,.304),(-.607,.085,.308,.059,.391),
        (-.449,.089,.314,.058,.399),(-.380,.078,.317,.051,.360)]
rows=[[V((x,y,z)) for x,z in [(-w,h),(-a,b),(a,b),(w,h)]] for y,w,h,a,b in canopy]
for i,(a,b) in enumerate(zip(rows,rows[1:])):
    for j,n in enumerate([-X+.36*Z,Z,X+.36*Z]):
        q=[a[j],a[j+1],b[j+1],b[j]]
        norm=(q[1]-q[0]).cross(q[-1]-q[0]).normalized()
        if norm.dot(n)<0: norm.negate()
        # Flat opaque panes with sand mouldings over a graphite seal.
        trim=shrink(q,.929 if i<2 else .904)
        for k in range(4):
            poly([q[k-1],q[k],trim[k],trim[k-1]],'rim',norm)
        inlay(trim,norm,'rubber','pane',.042,-.0004,'window')
    for j in range(4):
        tube(a[j],b[j],.0038 if j in (0,3) else .0028,'sand',5)
for i,row in enumerate(rows):
    for j in range(3):
        tube(row[j],row[j+1],.0043 if i in (1,3) else .0033,'sand',5)
poly(rows[0],'sand',-Y)
poly(rows[-1],'shadow',Y)
# Narrow central frame on the windscreen only.
tube((rows[0][1]+rows[0][2])*.5,(rows[1][1]+rows[1][2])*.5,.00215,'rim',5)
for s in (-1,1):
    for y in (-.559,-.477):
        tube((s*.088,y,.305),(s*.089,y+.024,.306),.0042,'shadow',6)
        tube((s*.088,y+.006,.305),(s*.089,y+.018,.306),.0046,'edge',6)

def dorsal(y,w,a,b,h):
    return [V((x,y,z)) for x,z in [(-w*.74,b-.027),(-w,b),(-a,h),(a,h),(w,b),(w*.74,b-.027)]]
keel=[dorsal(*p) for p in [
    (-.380,.078,.051,.317,.360),(-.337,.081,.051,.306,.356),
    (-.250,.083,.049,.297,.348),(-.105,.074,.043,.291,.330),
    (.048,.066,.036,.282,.317),(.187,.055,.032,.274,.308),
    (.325,.041,.022,.265,.291),(.464,.025,.012,.254,.277)]]
for k,(a,b) in enumerate(zip(keel,keel[1:])):
    bridge(a,b,'team' if k==1 else 'sand','spine')
poly(keel[0],'sand',-Y)
poly(keel[-1],'sand',Y)
# Flush door with clipped corners following the slight fall of the spine.
def fitting(c,u,v,w,l,fill='sand',style='hatch',cut=.008,lift=.0014,rim='shadow'):
    u,v=V(u).normalized(),V(v).normalized()
    n=u.cross(v).normalized()
    if n.z<0: n.negate()
    return inlay(rect(V(c)+n*.00055,u,v,w,l,cut),n,rim,fill,.073,lift,style)
fitting((0,-.177,.339),X,(0,1,-.124),.067,.098,'sand','door',.011)
tube((-.021,-.143,.337),(.021,-.143,.337),.003,'edge',6)
# Swept blade antenna, with a low mounting boot.
box((0,.064,.315),(.023,.052,.008),'khaki',.004)
plate([(-.0025,y,z) for y,z in [(.044,.318),(.072,.359),(.085,.359),(.081,.318)]],X*.005,'iron')
log('centre hull',count())

# Chamfered side openings. The leading frame is skewed in plan and
# the dark return on the inside gives each intake a recessed throat.
for s in (-1,1):
    def intake(d,f=1):
        ring=[(-.047,.049),(.040,.049),(.061,.032),(.041,-.038),
              (.024,-.051),(-.041,-.051),(-.056,-.037),(-.056,.028)]
        return [V((s*(.167+x*f),-.307+x*.62-z*.35+d,.199+z*f)) for x,z in ring]
    lip,back= intake(0),intake(.034,1.033)
    bridge(lip,back,'olive','pod')
    bridge(back,intake(.046,1.04),'khaki')
    duct=[intake(.046,1.04)]
    for y,dx,dh,k in [(-.086,.016,.003,1.10),(.083,.022,.002,1.23),(.232,.014,0,1.22),(.426,-.010,0,1.13),(.575,-.045,.001,.976),(.722,-.060,.013,.779)]:
        duct.append([V((p.x*k+s*(dx+.167*(1-k)),y,(p.z-.199)*k+.199+dh)) for p in lip])
    loft(duct,'sand','armor',False)
    poly(duct[-1],'khaki',Y)
    opening= intake(-.001,.785)
    recess= intake(.012,.74)
    for i in range(8):
        poly([lip[i-1],lip[i],opening[i],opening[i-1]],'olive',-Y)
        poly([opening[i-1],opening[i],recess[i],recess[i-1]],'coal',-Y)
    poly(recess,'pit',-Y)
    # Blended shoulder above the inlet, merging into the wing root.
    def strake(y,x,xo,z):
        return [(s*u,y,v) for u,v in [(x,.224),(x,z),(xo-.027,z-.016),(xo,.247),(xo-.014,.227)]]
    loft([strake(*q) for q in [(-.492,.087,.126,.268),(-.360,.098,.162,.284),
         (-.256,.112,.229,.283),(-.122,.122,.256,.285),(.079,.114,.288,.277),
         (.256,.116,.272,.273),(.385,.124,.229,.266)]],'sand','skin')
    # Separate rectangular engine shoulders fade in under the spine.
    def bank(y,x,w,z,h,flat):
        return [V((s*(x+u*w),y,v)) for u,v in [
            (-.74,z-h*.67),(-1,z),(-.70,z+h*.65),(-flat,z+h),
            (flat,z+h),(.90,z+h*.59),(1,z),(.80,z-h*.69)]]
    housings=[bank(*r) for r in [
        (-.179,.114,.066,.231,.054,.32),(-.037,.122,.085,.224,.076,.41),
        (.142,.119,.102,.224,.093,.45),(.267,.116,.107,.224,.093,.45),
        (.425,.111,.105,.224,.088,.45),(.593,.103,.102,.222,.084,.52),
        (.721,.099,.098,.221,.078,.55),(.797,.098,.091,.221,.073,.63),
        (.840,.098,.086,.221,.065,.67)]]
    loft(housings,'sand','cowl',True,'khaki')
    # Scuffed foot boards taper down toward the shoulder.
    def onbank(i,j,u,v):
        a,b=housings[i:i+2]
        return a[j].lerp(a[j+1],u).lerp(b[j].lerp(b[j+1],u),v)
    def bankpatch(i,j,mat,style='',sh=.10,th=.08):
        a,b,c,d=[onbank(i,j,u,v) for u,v in [(sh,th),(1-sh,th),(1-sh,1-th),(sh,1-th)]]
        n=(b-a).cross(d-a).normalized()
        if n.z<0:n.negate()
        pts=[a.lerp(b,.13),b.lerp(a,.13),b.lerp(c,.060),c.lerp(b,.060),
             c.lerp(d,.13),d.lerp(c,.13),d.lerp(a,.060),a.lerp(d,.060)]
        inlay([p+n*.0012 for p in pts],n,'shadow',mat,.086,.0013,style)
    bankpatch(1,4,'khaki','walk',.17,.06)
    bankpatch(2,4,'khaki','walk',.17,.06)
    bankpatch(2,3,'olive','hatch',.17,.10)
    # Small latches give the cover edges a dark lip and cast a short shadow.
    for v in (.207,.738):
        a,b=onbank(2,3,.168,v),onbank(2,3,.168,v+.104)
        tube(a+.003*Z,b+.003*Z,.0027,'edge',5)
    # Paired dorsal air brakes sitting closed on the ramp of each housing.
    bankpatch(4,3,'sand','door',.055,.054)
    for t in (.24,.70):
        tube(onbank(4,3,t,.093)+Z*.003,onbank(4,3,t+.116,.093)+Z*.003,.00375,'edge',6)
    # Shallow louvres on a charcoal well with thin raised metal ribs.
    def grille(i,j,v0,v1,nb):
        n=(onbank(i,j,1,.5)-onbank(i,j,0,.5)).cross(onbank(i,j,.5,1)-onbank(i,j,.5,0)).normalized()
        if n.z<0:n.negate()
        def corner(a,b,d):return onbank(i,j,a,b)+n*d
        inlay([corner(a,b,.0016) for a,b in [(.123,v0),(.877,v0),(.877,v1),(.123,v1)]],n,
              'shadow','pit',.101,.0005)
        for k in range(nb):
            v=v0+(v1-v0)*(k+1)/(nb+1)
            delta=(v1-v0)*.37/(nb+1)
            blade=[corner(a,b,d) for a,b,d in [(.173,v,.0052),(.827,v,.0052),
                 (.827,v+delta,.0024),(.173,v+delta,.0024)]]
            poly(blade,'steel',n)
            poly([blade[0],blade[1],corner(.827,v-.003,.0021),corner(.173,v-.003,.0021)],'iron',-Y)
    grille(1,3,.43,.906,5)
    grille(5,4,.127,.782,5)
    # A tapered vent just behind the inlet shoulder.
    grille(0,3,.29,.75,4)
    # Short angular fairing running into the swept fin root.
    def boom(y,x,z,w,h):
        return [V((s*(x+u*w),y,z+v*h)) for u,v in
                 [(-.7,-.82),(-1,.15),(-.38,1),(.38,1),(1,.18),(.70,-.80)]]
    loft([boom(*r) for r in [
        (.202,.223,.235,.049,.032),(.370,.214,.234,.064,.048),
        (.486,.204,.228,.057,.063),(.627,.198,.225,.044,.063),
        (.771,.196,.223,.036,.049),(.884,.189,.219,.017,.021)]],'sand','boom')
    # Polygonal outlets and recessed end plates. Both empties lie exactly
    # in the rear rim plane, on the centre of its octagonal outline.
    def nozzle(y,w,h,cut=.24):
        return cross(y,s*.098,.221,w,h,cut)
    rings=[nozzle(*r) for r in [
        (.809,.087,.063),(.833,.090,.065),(.851,.090,.064),(.857,.087,.060),
        (.895,.085,.059),(.905,.087,.060),(.980,.078,.047)]]
    for k,shade in enumerate(['deck','khaki','edge','iron','steel','iron']):
        bridge(rings[k],rings[k+1],shade,'hot')
    inner=nozzle(.980,.070,.038,.22)
    deep=nozzle(.915,.065,.033,.22)
    for j in range(8):
        poly([rings[-1][j-1],rings[-1][j],inner[j],inner[j-1]],'edge',Y)
        p=[inner[j-1],inner[j],deep[j],deep[j-1]]
        poly(p,'coal',V((s*.098,.940,.221))-avg(p))
    poly(deep,'pit',Y)
    inlay(nozzle(.922,.051,.021),Y,'iron','pit',.115,.001)
    for sign in (-1,1):
        for i in range(6):
            def vane(u,d):
                return V((s*.098+u*(.072-.007*d),.905+.075*d,.221+sign*(.0615-.0136*d)))
            u=-1+i/3
            poly([vane(u+.010,0),vane(u+.324,0),vane(u+.320,.965),vane(u+.015,.965)],
                 'iron' if i%3 else 'coal',Z*sign,'hot')
    # Small exhaust relief slots in the adjoining skin.
    grille(6,3,.11,.88,4)
log('fuselage & engines',count())

# Cranked planform. Both leading segments are straight with a deliberate
# knuckle between them. The chord tapers independently of the trailing edge.
def chord(x):
    k=.375
    front=.054+(x-k)*(1.73205 if x<=k else .8391)
    aft=.438+(x-k)*(-.14 if x<=k else .166)
    return front,aft
def airfoil(s,x,y0,y1,z,h):
    return [V((s*x,y0+t*(y1-y0),z+h*v)) for t,v in
         [(0,0),(.065,.68),(.169,1),(.52,1),(.758,1),(.777,.84),
          (.987,.10),(1,-.08),(.77,-.55),(.205,-.91),(.057,-.66)]]
def wrow(s,x):
    return airfoil(s,x,*chord(x),.239,.030-(x-.110)*.032)
def wingpt(s,x,t):
    a,b=chord(x)
    return V((s*x,a+(b-a)*t,.269-(x-.110)*.032))
for s in (-1,1):
    spans=[.11,.249,.375,.508,.588,.697,.700]
    profiles=[wrow(s,x) for x in spans]
    for i,(a,b) in enumerate(zip(profiles,profiles[1:])):
        m='sand' if i<4 else 'team'
        mats=[m,m,m,m,'shadow' if i<4 else 'team',m,m,m,m,m,m]
        bridge(a,b,mats,'wing' if i!=5 else '')
    poly(profiles[0],'sand',-s*X)
    poly(profiles[-1],'team',s*X,'wing')
    # Tapered inset service panels and fasteners on the thin wing skins.
    for x0,x1,t0,t1 in [(.292,.357,.302,.465),(.416,.477,.557,.719),(.524,.573,.261,.444)]:
        q=[wingpt(s,x0+(x1-x0)*u,t0+(t1-t0)*v)+Z*.0006 for u,v in [
            (0,.135),(.135,0),(.865,0),(1,.135),(1,.865),(.865,1),(.135,1),(0,.865)]]
        inlay(q,Z,'shadow','sand',.069,.0007,'hatch')
    # Chordwise fairings underneath and exposed hinge ends above.
    for x in (.317,.450,.562):
        y0,y1=chord(x)
        y=y0+.762*(y1-y0)
        loft([cross(a,s*x,b,w,h,.5) for a,b,w,h in [
            (y-.051,.225,.011,.010),(y+.012,.219,.013,.014),(y1+.023,.229,.0045,.006)]],
            'khaki','pod')
        p0,p1=wingpt(s,x-.010,.764),wingpt(s,x+.010,.764)
        tube(p0,p1,.0038,'khaki',6)
    # A tiny unmarked lens under each clipped tip.
    a=wrow(s,.6938)[0]
    tube(a-Y*.011-Z*.002,a+.051*Y-Z*.003,.007,'edge',6,.006,cap='lens')
log('wing',count())

# The twin vertical surfaces are slightly toed out in elevation. Their
# clipped caps and the swept tailplanes leave two gaps in the top silhouette.
for s in (-1,1):
    def fin(x,z,front,aft,t):
        return [V((s*(x+u*t),front+v*(aft-front),z)) for u,v in
            [(0,0),(.804,.085),(1,.31),(.60,.761),(.12,1),
            (-.12,1),(-.60,.761),(-1,.31),(-.804,.085)]]
    base=fin(.194,.253,.404,.822,.019)
    shoe=fin(.207,.291,.460,.836,.016)
    mid=fin(.256,.408,.617,.879,.012)
    tip=fin(.296,.495,.745,.909,.008)
    cap=fin(.297,.500,.753,.903,.006)
    for i,(a,b) in enumerate(zip([base,shoe,mid,tip],[shoe,mid,tip,cap])):
        bridge(a,b,'sand' if i==0 else 'team','fin' if i<3 else '')
    poly(base,'shadow',-Z)
    poly(cap,'team',Z)
    # Single flush access cover per side on the broadest fin facet.
    for u,v in ((2,3),(7,6)):
        def onfin(a,b):return shoe[u].lerp(shoe[v],a).lerp(mid[u].lerp(mid[v],a),b)
        n=(onfin(1,0)-onfin(0,0)).cross(onfin(0,1)-onfin(0,0)).normalized()
        if n.dot(X)*s*(1 if u==2 else -1)<0:n.negate()
        panel=[onfin(a,b)+n*.001 for a,b in [(.30,.18),(.35,.13),(.69,.13),(.74,.18),
             (.74,.41),(.69,.46),(.35,.46),(.30,.41)]]
        inlay(panel,n,'edge','team',.070,.00051,'hatch')
    for a,b in [(shoe,mid),(mid,tip)]:
        for j in (3,6):
            d=1 if j==3 else -1
            p=a[j]+s*d*X*.00044
            q=b[j]+s*d*X*.00044
            poly([p,q,q-Y*.0027,p-Y*.0027],'edge',s*d*X)
    tube((s*.194,.728,.222),(s*.243,.728,.222),.018,'iron',8)
    tube((s*.217,.728,.222),(s*.234,.728,.222),.021,'khaki',8)
    part='TailplaneLeft' if s==1 else 'TailplaneRight'
    def stab(x,y0,y1,h):
        return [V((s*x,y0+t*(y1-y0),.222+v*h)) for t,v in [
            (0,0),(.120,.73),(.374,1),(.790,.46),(1,0),(.80,-.48),(.30,-.93),(.096,-.67)]]
    a=stab(.219,.574,.831,.018)
    b=stab(.336,.702,.893,.013)
    c=stab(.440,.816,.948,.008)
    d=stab(.4405,.817,.947,.007)
    loft([a,b,c,d],'sand','wing')
    part='Body'
log('tail',count())

# Two permanently modelled, stylised underwing stores. The olive shape
# projects ahead of the wing, with sand collars breaking up the dark mass.
for s in (-1,1):
    x=s*.391
    z=.144
    pylon=[(x-.016,y,h) for y,h in [(.108,.183),(.139,.239),(.363,.234),
                                      (.385,.209),(.341,.181)]]
    plate(pylon,X*.032,'khaki',style='skin',bevel=.03)
    box((x,.243,.193),(.055,.270,.020),'shadow',.009,style='pod')
    for y in (.129,.324):
        box((x,y,.194),(.069,.035,.018),'edge',.004)
    def store(y,r):
        return [V((x+r*cos((j+.5)*pi/6),y,z+r*sin((j+.5)*pi/6))) for j in range(12)]
    rings=[store(y,r) for y,r in [(-.457,.007),(-.433,.020),(-.358,.040),
            (-.303,.048),(-.273,.050),(-.143,.051),(.306,.051),(.417,.044),(.451,.037)]]
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        bridge(a,b,['iron','drab','olive','olive','olive','olive','drab','drab'][i],'pod')
    poly(rings[0],'coal',-Y)
    inlay(rings[-1],Y,'edge','coal',.225,.0006)
    for y,w,r,m in [(-.281,.017,.0515,'khaki'),(-.093,.016,.052,'sand'),(.314,.012,.052,'khaki')]:
        bridge(store(y,r),store(y+w,r),m)
        for k in (0,w):
            bridge(store(y+k,r-.006),store(y+k,r),m)
    for sign in (-1,1):
        for a,b,c,d,span in [(-.178,-.122,-.072,-.081,.073),(.251,.379,.440,.436,.094)]:
            plate([(x+sign*u,y,z-.003) for u,y in [(.046,a),(span,b),(span,c),(.040,d)]],
                  Z*.006,'drab','olive','pod',.035)
        plate([(x-.003,y,z+sign*u) for u,y in [(.043,.319),(.072,.389),(.068,.444),(.036,.429)]],
              X*.006,'olive',style='pod')
log('external shapes',count())

# Gear is a single hideable assembly. Its origin is on the shared main
# trunnion axis. Sidewall rings are slightly flattened across the tread.
part='Gear'
def wheel(x,y,r,w):
    c=V((x,y,r))
    def ring(a,b,n=16):
        return [c+X*(w*a)+r*b*(Z*cos(i*2*pi/n)+Y*sin(i*2*pi/n)) for i in range(n)]
    prof=[(-.96,.55),(-1,.76),(-.76,.929),(-.49,1),(.49,1),(.76,.929),(1,.76),(.96,.55)]
    loft([ring(a,b) for a,b in prof],'rubber','tire',False)
    for sign in (-1,1):
        def hub(a):return c+X*(a*w*sign)
        tube(hub(.87),hub(1.025),r*.584,'iron',12,cap='khaki')
        inlay(ring(1.028*sign,.462,12),sign*X,'shadow','edge',.182,.0007)
        tube(hub(1.03),hub(1.145),r*.236,'steel',8,cap='iron')
        for k in range(6):
            d=hub(1.08)+(Z*cos(k*pi/3)+Y*sin(k*pi/3))*(r*.319)
            poly([d+r*.061*(Y*cos(j*pi*.5)+Z*sin(j*pi*.5)) for j in range(4)],'pit',sign*X)

wheel(0,-.602,.041,.016)
box((0,-.551,.158),(.069,.165,.020),'iron',.009)
tube((0,-.543,.181),(0,-.565,.105),.012,'khaki',8)
tube((0,-.561,.124),(0,-.577,.075),.0084,'steel',8)
tube((0,-.574,.084),(0,-.577,.071),.013,'shadow',8)
tube((-.025,-.602,.041),(.025,-.602,.041),.007,'iron',8)
tube((0,-.565,.099),(0,-.467,.158),.005,'edge',6)
for s in (-1,1):
    tube((0,-.575,.077),(s*.022,-.580,.073),.0075,'khaki',6)
    tube((s*.022,-.58,.073),(s*.022,-.602,.041),.006,'shadow',6)
    # Forward doors open on either side of the nose wheel.
    plate([(s*x,y,z) for x,y,z in [(.032,-.648,.165),(.032,-.488,.152),
           (.056,-.493,.104),(.057,-.619,.108),(.049,-.646,.121)]],X*s*.005,'khaki','sand','door')
    wheel(.184*s,.196,.050,.021)
    tube((s*.095,.144,.161),(s*.140,.144,.161),.022,'iron',8)
    tube((s*.119,.144,.161),(s*.151,.166,.094),.015,'khaki',8)
    tube((s*.146,.161,.111),(s*.156,.176,.071),.010,'steel',8)
    tube((s*.151,.171,.083),(s*.156,.196,.050),.011,'shadow',8)
    tube((s*.147,.196,.050),(s*.184,.196,.050),.009,'iron',8)
    tube((s*.145,.165,.104),(s*.064,.229,.150),.007,'edge',6)
    tube((s*.154,.180,.076),(s*.132,.091,.121),.005,'iron',6)
    tube((s*.132,.091,.121),(s*.125,.084,.156),.006,'khaki',6)
    for y,z in [(.165,.103),(.176,.079)]:
        tube((s*.135,y,z),(s*.167,y,z),.006,'iron',6)
    # Inboard well and hinged outboard door, with an inset outer skin.
    box((s*.145,.198,.139),(.105,.192,.016),'coal',.018)
    plate([(s*x,y,z) for x,y,z in [(.187,.089,.171),(.195,.281,.159),
           (.223,.260,.086),(.226,.121,.081),(.209,.087,.116)]],s*X*.007,'khaki','sand','door',.028)
    plate([(s*x,y,z) for x,y,z in [(.091,.116,.142),(.091,.272,.142),(.065,.249,.091),
           (.064,.130,.089)]],-s*X*.005,'shadow','khaki','hatch')
part='Body'
log('triangles before validation',count(),sum(count().values()))
def rgbcode(mat):
    return tuple(bytes.fromhex(swatches[mat][1]))
def linear(code):
    return tuple((max(0,c/255+.055)/1.055)**2.4 for c in code)+(1,)
def material(label,name,im=None,base=(1.,1.,1.,1.)):
    m=bpy.data.materials.new(label)
    m.use_nodes=True
    nd=m.node_tree.nodes
    bs=nd.get('Principled BSDF')
    bs.inputs['Roughness'].default_value={'Paint':.78,'TeamColor':.78,'Metal':.57,'Dark':.75,'Glass':.238}[name]
    bs.inputs['Metallic'].default_value={'Metal':.56,'Glass':.23}.get(name,0.)
    bs.inputs['Base Color'].default_value=base
    if im:
        img=nd.new('ShaderNodeTexImage')
        img.image=im
        img.location=(-400,400)
        m.node_tree.links.new(img.outputs['Color'],bs.inputs['Base Color'])
    return m
def assemble(im=None,uvs=None):
    if im:
        materials={k:material(k,k,im) for k in m_names}
    else:
        materials={k:material(k,m,None,linear(rgbcode(k))) for k,(m,c) in swatches.items()}
    ob={}
    for name,pivot in origins.items():
        objdata=None
        if name in parts:
            vertices=[]
            ids={}
            faces=[]
            keys=[]
            for pts,tone,style in parts[name]:
                f=[]
                for p in pts:
                    k=tuple(round(x,7) for x in p)
                    if k not in ids:
                        ids[k]=len(vertices)
                        vertices.append(tuple(p-V(pivot)))
                    f.append(ids[k])
                faces.append(f)
                keys.append(swatches[tone][0] if im else tone)
            objdata=bpy.data.meshes.new(name)
            objdata.from_pydata(vertices,[],faces)
            slots=list(dict.fromkeys(keys))
            for k in slots: objdata.materials.append(materials[k])
            for i,p in enumerate(objdata.polygons):
                p.material_index=slots.index(keys[i])
            if uvs:
                uv=objdata.uv_layers.new(name='UVMap')
                flat=array('f',(x for p in uvs[name] for uvpt in p for x in uvpt))
                uv.data.foreach_set('uv',flat)
            # Abutting polygon rings can share the same internal cap.
            # Clean those caps with the same mesh validation used by glTF,
            # keeping the matching UV corners, then check the result.
            if objdata.validate(verbose=False,clean_customdata=False):
                log('Cleaned coincident internal faces on',name)
                assert not objdata.validate(verbose=True,clean_customdata=False)
            objdata.update()
        o=bpy.data.objects.new(name,objdata)
        bpy.context.collection.objects.link(o)
        ob[name]=o
        if parents[name]:
            o.parent=ob[parents[name]]
            o.location=V(pivot)-V(origins[parents[name]])
    bpy.context.view_layer.update()
    return ob

def desert():
    bpy.ops.mesh.primitive_plane_add(size=30,location=(0,0,-.00015))
    floor=bpy.context.object
    floor.name='Preview terrain'
    m=bpy.data.materials.new('Preview soil')
    m.use_nodes=True
    floor.data.materials.append(m)
    nt=m.node_tree
    nodes=nt.nodes
    link=nt.links.new
    tex=nodes.new('ShaderNodeTexCoord').outputs['Object']
    def node(name):
        return nodes.new('ShaderNode'+name)
    def signal(source,op,value):
        t=node('Math')
        t.operation=op
        link(source,t.inputs[0])
        if isinstance(value,(float,int)): t.inputs[1].default_value=value
        else: link(value,t.inputs[1])
        return t.outputs[0]
    def noise(scale,detail,r=.6):
        t=node('TexNoise')
        link(tex,t.inputs['Vector'])
        t.inputs['Scale'].default_value=scale
        t.inputs['Detail'].default_value=detail
        t.inputs['Roughness'].default_value=r
        return t
    def ramp(source,stops):
        t=node('ValToRGB')
        link(source,t.inputs[0])
        cr=t.color_ramp
        cr.elements.remove(cr.elements[1])
        for k,(pos,c) in enumerate(stops):
            el=cr.elements.new(pos) if k else cr.elements[0]
            el.position=pos
            el.color=linear(bytes.fromhex(c))
        return t.outputs[0]
    patches=noise(3,4)
    grit=noise(124,3)
    sand=noise(495,1)
    height=signal(signal(patches.outputs[0],'MULTIPLY',.42),'ADD',
                  signal(grit.outputs[0],'MULTIPLY',.34))
    height=signal(height,'ADD',signal(sand.outputs[0],'MULTIPLY',.24))
    # Faint shrinkage cracks in patches of the hardpan.
    v=node('VectorMath')
    v.operation='SCALE'
    link(noise(29,2).outputs['Color'],v.inputs[0])
    v.inputs['Scale'].default_value=.020
    w=node('VectorMath')
    w.operation='ADD'
    link(v.outputs[0],w.inputs[1])
    link(tex,w.inputs[0])
    cells=node('TexVoronoi')
    cells.feature='DISTANCE_TO_EDGE'
    cells.inputs['Scale'].default_value=21
    link(w.outputs[0],cells.inputs['Vector'])
    cracks=signal(cells.outputs[0],'LESS_THAN',.010)
    cracks=signal(cracks,'MULTIPLY',signal(patches.outputs[0],'LESS_THAN',.49))
    height=signal(height,'SUBTRACT',signal(cracks,'MULTIPLY',.047))
    color=ramp(height,[(.22,'614d3b'),(.42,'795f44'),(.51,'8b7155'),(.63,'a28568'),(.80,'b99a74')])
    bump=node('Bump')
    link(height,bump.inputs['Height'])
    bump.inputs['Distance'].default_value=.0015
    bump.inputs['Strength'].default_value=.28
    bs=nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.96
    link(color,bs.inputs['Base Color'])
    link(bump.outputs[0],bs.inputs['Normal'])
    # Occasional angular grains in the dirt, much smaller than the aircraft.
    rng=random.Random(550)
    pts,faces=[],[]
    for i in range(1400):
        x,y=rng.uniform(-1.6,1.6),rng.uniform(-1.4,1.8)
        if -.52<y<.36 and abs(x)<.20: continue
        r=rng.uniform(.0011,.0062)
        k=len(pts)
        a=rng.random()*6
        pts.extend([(x+r*cos(a+j*1.57),y+.69*r*sin(a+j*1.57),-.00032) for j in range(4)])
        pts.append((x+r*.22,y-r*.15,r*rng.uniform(.21,.53)))
        faces.extend([(k+j,k+(j+1)%4,k+4) for j in range(4)])
    data=bpy.data.meshes.new('Grit')
    data.from_pydata(pts,[],faces)
    obj=bpy.data.objects.new('Grit',data)
    bpy.context.collection.objects.link(obj)
    for i,c in enumerate(['a58e70','c2ab89','846747']):
        data.materials.append(material('Pebbles%d'%i,'Paint',None,linear(bytes.fromhex(c))))
    for i,f in enumerate(data.polygons): f.material_index=(i//4)%3

def preview(objects):
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=4 if draft else 8
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.cycles.diffuse_bounces=2
    scene.cycles.glossy_bounces=2
    scene.cycles.seed=115
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.resolution_percentage=100
    scene.render.film_transparent=False
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    world=scene.world=bpy.data.worlds.new('Desert sky')
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.77,.845,1,1)
    bg.inputs[1].default_value=.50
    bpy.ops.object.light_add(type='SUN',location=(-3,-4,6))
    sun=bpy.context.object
    sun.data.energy=4.3
    sun.data.color=(1,.93,.81)
    sun.data.angle=.028
    sun.rotation_euler=V((.32,.38,-1)).to_track_quat('-Z','Y').to_euler()
    desert()
    bpy.ops.object.camera_add()
    cam=bpy.context.object
    scene.camera=cam
    cam.data.type='ORTHO'
    cam.data.clip_start=.05
    cam.data.clip_end=30
    positions=[o.matrix_world @ v.co for o in objects.values() if o.type=='MESH' for v in o.data.vertices]
    for top in (True,False):
        if top:
            cam.rotation_euler=(0,0,pi/2)
        else:
            elev=math.radians(50)
            az=math.radians(54)
            direction=V((-sin(az)*cos(elev),-cos(az)*cos(elev),sin(elev)))
            cam.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
        matrix=cam.rotation_euler.to_matrix()
        p=[matrix.transposed() @ xyz for xyz in positions]
        mn=V([min(q[i] for q in p) for i in range(3)])
        mx=V([max(q[i] for q in p) for i in range(3)])
        center=(mn+mx)/2
        if top: center+=V((.024,-.010,0))
        cam.location=matrix @ (center+Z*5)
        w,h=(1536,1152) if top else (1536,1280)
        cam.data.ortho_scale=max((mx.x-mn.x), (mx.y-mn.y)*w/h)*(1.142 if top else 1.122)
        scene.render.resolution_x=w//2 if draft else w
        scene.render.resolution_y=h//2 if draft else h
        path=('draft' if draft else 'preview')+('-top' if top else '')+'.png'
        scene.render.filepath=os.path.join(HERE,path)
        log('Rendering',path)
        bpy.ops.render.render(write_still=True)
        log('Written',path)
if draft:
    preview(assemble())

def coverage(objects,scale=600):
    # Orthographic depth test over the imported triangle soup. Each covered
    # pixel contributes once, even overlapping surfaces.
    w=int(scale*2.32)
    zbuf=array('f',[-10.])*(w*w)
    pixels=bytearray(w*w)
    for o in objects:
        if o.type!='MESH': continue
        pts=[o.matrix_world @ v.co for v in o.data.vertices]
        coords=[((p.x+1.1)*scale,(p.y+1.16)*scale,p.z) for p in pts]
        o.data.calc_loop_triangles()
        for face in o.data.loop_triangles:
            value=2 if o.data.materials[face.material_index].name=='TeamColor' else 1
            (x,y,z),(x1,y1,z1),(x2,y2,z2)=[coords[k] for k in face.vertices]
            dx,dy,du,dv=x1-x,y1-y,x2-x,y2-y
            det=dx*dv-du*dy
            if abs(det)<1e-8: continue
            x0=int(min(x,x1,x2))
            xe=int(max(x,x1,x2))+1
            for j in range(int(min(y,y1,y2)),int(max(y,y1,y2))+1):
                jy=j+.5-y
                for i in range(x0,xe):
                    ix=i+.5-x
                    a=(ix*dv-jy*du)/det
                    b=(jy*dx-ix*dy)/det
                    if a>=0 and b>=0 and a+b<=1:
                        h=z+a*(z1-z)+b*(z2-z)
                        k=j*w+i
                        if h>zbuf[k]:
                            zbuf[k]=h
                            pixels[k]=value
    allpixels=pixels.count(1)+pixels.count(2)
    return 100*pixels.count(2)/allpixels,pixels.count(2),allpixels

if 'measure' in options:
    assembly=assemble(bpy.data.images.new('measure',16,16))
    log('Visible grey',coverage(assembly.values()))
# Deterministic per-facet UV unwrap. Project onto the best fitting plane,
# find a tight rectangle, orient its long axis horizontally, then shelf pack.
S=2048
PAD=4
def chart(name,i,p,mat,style):
    n=sum(((a-p[0]).cross(b-p[0]) for a,b in zip(p,p[1:])), V()).normalized()
    best=1e10
    assert n.length>.99,(name,i,p)
    for a,b in zip(p,p[1:]+p[:1]):
        u=(b-a).normalized()
        v=n.cross(u).normalized()
        u=v.cross(n).normalized()
        wh=[]
        for axis in (u,v):
            q=[pt.dot(axis) for pt in p]
            wh.append(max(q)-min(q))
        if wh[0]*wh[1]<best:
            best=wh[0]*wh[1]
            axes=(u,v) if wh[0]>=wh[1] else (v,-u)
    u,v=axes
    if u.y<-.0001: u,v=-u,-v
    minx=min(q.dot(u) for q in p)
    miny=min(q.dot(v) for q in p)
    uv=[(q.dot(u)-minx,q.dot(v)-miny) for q in p]
    rootpos=n*avg(p).dot(n)+u*minx+v*miny
    w,h=[max(pair) for pair in zip(*uv)]
    # Large access panels and top surfaces get most of the texture area.
    priority=1.16 if style in ('door','hatch','armor','skin','boom','wing','fin','cowl','pod','spine') else .78
    if h<.012: priority*=.84
    return dict(node=name,index=i,tone=mat,style=style,n=n,uv=uv,u=u,v=v,origin=rootpos,
                w=w,h=h,priority=priority)
def unwrap():
    charts=[chart(k,i,*f) for k,faces in parts.items() for i,f in enumerate(faces)]
    def pack(density):
        for f in charts:
            t=f['priority']*density
            f['W']=max(3,math.ceil(t*f['w']))+2*PAD
            f['H']=max(3,math.ceil(t*f['h']))+2*PAD
        charts.sort(key=lambda f:(-f['H'],-f['W']))
        shelves=[]
        height=0
        for f in charts:
            for row in shelves:
                if row[0]+f['W']<=S: break
            else:
                row=[0,height]
                shelves.append(row)
                height+=f['H']
                if height>S: return False
            f['x'],f['y']=row
            row[0]+=f['W']
        return True
    lo,hi=50,1800
    while hi-lo>1:
        mid=(lo+hi)//2
        if pack(mid): lo=mid
        else: hi=mid
    assert pack(lo)
    log(len(charts),'charts at',lo,'pixels per tile')
    uvs={k:[None]*len(f) for k,f in parts.items()}
    for f in charts:
        sx=(f['W']-2*PAD)/f['w']
        sy=(f['H']-2*PAD)/f['h']
        uvs[f['node']][f['index']]=[((f['x']+PAD+x*sx)/S,(f['y']+PAD+y*sy)/S) for x,y in f['uv']]
    return charts,uvs

def weather_field():
    # Periodic, octave-filtered value noise in texture space. Keeping one
    # field for the bake avoids a dependency on any external image library.
    rng=random.Random(1927)
    field=[0.0]*(512*512)
    for step,strength in [(32,3.0),(12,2.4),(4,2.2),(2,2.4),(1,3.6)]:
        stride=512//step+2
        samples=[rng.uniform(-strength,strength) for _ in range(stride*stride)]
        for y in range(512):
            line=(y//step)*stride
            f=(y%step)/step
            values=[samples[line+i]*(1-f)+samples[line+i+stride]*f for i in range(stride)]
            for x in range(512):
                j=x//step
                t=(x%step)/step
                field[512*y+x]+=values[j]+(values[j+1]-values[j])*t
    return field

def bake():
    charts,uv=unwrap()
    rng=random.Random(5188)
    field=weather_field()
    data=bytearray((69,81,92))*(S*S)
    for index,f in enumerate(charts):
        if index%800==0: log('Baking chart',index)
        mat,style=f['tone'],f['style']
        name=swatches[mat][0]
        R,G,B=rgbcode(mat)
        painted=name in ('Paint','TeamColor')
        glazed=name=='Glass'
        hot=style=='hot'
        w,h=f['w'],f['h']
        W,H=f['W'],f['H']
        stepx,stepy=w/(W-PAD*2),h/(H-PAD*2)
        nx,ny,nz=f['n']
        ux,uy,uz=f['u']
        vx,vy,vz=f['v']
        ox,oy,oz=f['origin']
        # Edge equations in local tangent space, including longitudinal
        # coordinates for evenly spaced recessed screw heads.
        q=f['uv']
        edges=[]
        for (x0,y0),(x1,y1) in zip(q,q[1:]+q[:1]):
            length=math.hypot(x1-x0,y1-y0)
            a,b=(x1-x0)/length,(y1-y0)/length
            repeat=length/max(1,round(length/.040))
            edges.append((-b,a,b*x0-a*y0,-a*x0-b*y0,repeat,length))
        top=max(0,nz)
        fade=rng.uniform(-2,2)+top*(4.9 if painted and mat!='team' else 1.4)
        amount=.92 if painted else .53
        if hot: amount=.60
        if glazed: amount=.18
        if mat=='pit': amount=.10
        # Special treatment for visibility at RTS scale. Larger covers
        # include recessed seams, latches and hinge bars. Each exhaust has its
        # own soot fan along the skin, with streaks in the slipstream.
        seams=painted and style in ('skin','boom','cowl','armor','wing','door','fin','hatch','pod','spine')
        bolts=seams and h>.030 and w>.053 and style!='pod'
        cover=style in ('hatch','door')
        # Avoid fragmentary doors on facets that run under adjacent skins.
        mid=avg(parts[f['node']][f['index']][0])
        inspection=(w>.104 and h>.051 and (
            (style=='skin' and -.890<mid.y<-.36 and (abs(nx)>.50 or nz>.98))
            or (style=='armor' and abs(nx)>.82 and -.19<mid.y<.38)
            or (style=='boom' and abs(nx)>.65 and mid.y>.436)))
        slipstream=style in ('skin','spine','cowl','boom','wing') and nz>.52
        leading=style=='wing' and ny<-.14 and nz>.0
        scuff=18. if leading or style in ('door','hatch') else 12.
        if style=='hot': fade-=3
        soot=(style in ('cowl','boom','skin','spine','hot','fin') and oy+max(0,uy*w)+max(0,vy*h)>.605)
        stain=(style in ('armor','boom','skin','door','cowl','wing') and w>.061)
        pitch=.0046 if style!='wing' else .0062
        seedx,seedy=rng.randrange(512),rng.randrange(512)
        centerx,centery=.52*w,.51*h
        ww,hh=min(w*.264,.043),min(h*.28,.024)
        if style=='boom': ww*=.74
        if inspection:
            # Only engrave a whole door inside the fastener line.
            spare=min(a*centerx+b*centery+c-abs(a)*ww-abs(b)*hh for a,b,c,*_ in edges)
            inspection=spare>.007
        for j in range(H):
            v=(j+.5-PAD)*stepy
            k=3*((j+f['y'])*S+f['x'])
            fx=(seedy+j & 511)*512
            row=[(a,b*v+c,b,d-a*v,repeat,length) for a,b,c,d,repeat,length in edges]
            xx,yy,zz=ox+vx*v,oy+vy*v,oz+vz*v
            for i in range(W):
                u=(i+.5-PAD)*stepx
                noise=field[fx+((seedx+i)&511)]
                grain=field[((seedx+i*3)&511)+512*((seedy+j*5)&511)]
                shade=fade+amount*(noise*1.31+grain*.48)
                z=zz+uz*u
                dust=max(0,.23-z)*3.35 if not glazed else 0.
                if dust>0:
                    shade+=dust*(noise*1.45-10 if painted else noise+5)
                if (style or h>.008) and mat!='pit':
                    dist=5.
                    for a,b,c,d,rep,ln in row:
                        di=a*u+b
                        if di<dist:
                            dist=di
                            k0,k1,repeat,ln0=c,d,rep,ln
                    dist=max(0,dist)
                    wear=max(0,1-dist/(pitch*.74+.0015+noise*.00015 if noise>-9 else pitch))
                    shade-=amount*wear*(scuff+max(-4,grain)*2.0)
                    if seams:
                        # Vary the strength of the cut, so joints don't
                        # introduce a uniform black wireframe.
                        shade-=max(0,1-dist/.00175)*(26+noise*2.0)
                        if cover:
                            shade-=max(0,1-abs(dist-.005)/.0015)*24
                        if bolts and dist<.014 and ln0>.031:
                            t=k0*u+k1
                            da=(t%repeat)-repeat*.5
                            db=dist-(.0092 if cover else .0065)
                            dd=da*da+db*db
                            if dd<.000009:
                                shade-=max(0,1-abs(sqrt(dd)-.00155)/.0016)*59
                                if dd<.0000015: shade-=19
                    if inspection:
                        x,y=abs(u-centerx)-ww,abs(v-centery)-hh
                        e=max(x,y,(x+y+.006)*.7071)
                        if e<.003:
                            shade-=max(0,1-abs(e)/.00195)*46
                            if e<0: shade+=3
                            if abs(x+.006)<.00175 and abs(y+.0055)<.00175: shade-=55
                            if -ww*.55<x<-ww*.24 and abs(v-centery-hh)<.0024: shade-=42
                    if cover and abs(v-.51*h)<.0032 and .72*w<u<.82*w:
                        shade-=30+grain
                    if style=='walk':
                        shade-=23+(14 if (u*270)%1<.36 else 0)
                        shade-=max(0,1.-dist/.009)*(22.+noise)
                    if glazed:
                        shade+=top*5.0+(v/h-.5)*11.0+(u/w-.5)*7
                        shade-=max(0,1-dist/.009)*11
                    if stain:
                        # Thin wind-drawn oil traces near cover corners.
                        dy=v-h*.26-sin(u*22)*.0017
                        if u>w*.38 and abs(dy)<.012:
                            shade-=max(0,1-abs(dy)/.009)*(1.-u/w)*(24+noise*2)
                    if slipstream:
                        # Stains crossing multiple facets follow the airframe axes.
                        px,py=abs(xx+ux*u),yy+uy*u
                        if .068<px<.17 and .07<py<.705:
                            for start,side,reach in ((.105,.120,.093),(.25,.142,.133),(.577,.077,.129)):
                                if 0<py-start<reach:
                                    t=(py-start)/reach
                                    width=.003+.007*t
                                    band=abs(px-side+t*.006+noise*.00042)
                                    shade-=max(0,1-band/width)*(1-t)*(32+grain)
                    if soot:
                        x,y=abs(xx+ux*u),yy+uy*u
                        if y>.605 and x<.247:
                            progress=min(1.,(y-.605)/.210)
                            streak=.51+.20*sin(x*219.+noise*.10)+.22*sin(x*501.+grain*.18)
                            intensity=progress**1.54*max(0.,1.-abs(x-.110)*6.60)
                            shade-=intensity*(42+streak*34+noise*1.77) if painted else intensity*(12+grain*.91)
                            if hot:
                                shade+=6*sin(487*x+grain*.1)-max(0,y-.895)*110
                    if style=='tire':
                        shade+=max(0.,1.-abs(nz))*(4.5+noise)
                if mat=='team':
                    dust=0
                data[k]=min(255,max(3,int(B+shade-dust*4)))
                data[k+1]=min(255,max(3,int(G+shade)))
                data[k+2]=min(255,max(3,int(R+shade+dust*6)))
                k+=3
    # Blender decodes this lossless temporary into an sRGB byte image.
    # The GLB writer performs the sole JPEG encoding.
    path=os.path.join(HERE,'.airframe-bake.tga')
    with open(path,'wb') as fp:
        fp.write(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,S,S,24,0))
        fp.write(data)
    im=bpy.data.images.load(path,check_existing=False)
    im.name='Airframe'
    im.colorspace_settings.name='sRGB'
    im.pack()
    os.remove(path)
    log('Atlas complete')
    return im,uv

def share_texture():
    # Some exporter builds create a descriptor per material even for the
    # same image and sampler. Keep one descriptor and the unmodified BIN.
    with open(out,'rb') as fp:
        raw=fp.read()
    size=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+size])
    textures=doc['textures']
    if len(textures)==1:
        return
    assert len(doc['images'])==1 and all(t==textures[0] for t in textures)
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
    doc['textures']=textures[:1]
    chunk=json.dumps(doc,separators=(',',':'),allow_nan=False).encode('utf8')
    chunk+=b' '*((-len(chunk))%4)
    binary=raw[20+size:]
    header=struct.pack('<4sIII4s',b'glTF',2,20+len(chunk)+len(binary),len(chunk),b'JSON')
    with open(out+'.tmp','wb') as fp:
        fp.write(header+chunk+binary)
    os.replace(out+'.tmp',out)
    log('Identical texture descriptors consolidated',len(textures),'to 1')

def write_glb():
    im,uv=bake()
    objects=assemble(im,uv)
    log('Exporting binary glTF')
    bpy.ops.export_scene.gltf(filepath=out,export_format='GLB',
        export_apply=True,export_yup=True,export_materials='EXPORT',
        export_texcoords=True,export_normals=True,export_image_format='JPEG',
        export_jpeg_quality=88,export_image_quality=88,export_keep_originals=False,
        export_animations=False,export_lights=False,export_cameras=False,
        export_skins=False,export_morph=False)
    share_texture()
    log('Exported',os.path.getsize(out),'bytes')
    return objects

def imported():
    wipe()
    bpy.ops.import_scene.gltf(filepath=out)
    bpy.context.view_layer.update()
    return {o.name:o for o in bpy.context.scene.objects}
if not options or 'export' in options:
    write_glb()
    if not options:
        preview(imported())
if 'preview' in options:
    preview(imported())

def inspect_export():
    # A fresh Blender process can run this independently with -- check.
    with open(out,'rb') as fp:
        raw=fp.read()
    magic,version,size,length,kind=struct.unpack_from('<4sIIII',raw)
    assert magic==b'glTF' and version==2 and size==len(raw) and kind==0x4e4f534a
    doc=json.loads(raw[20:20+length])
    log('File',out,'bytes',size)
    assert size<4000000 and not doc.get('animations') and not doc.get('cameras')
    assert len(doc['images'])==len(doc['textures'])==1
    for im in doc['images']:
        log('Image',im,'uri present', 'uri' in im)
        assert 'bufferView' in im and 'uri' not in im and im['mimeType']=='image/jpeg'
        view=doc['bufferViews'][im['bufferView']]
        offset=28+length+view.get('byteOffset',0)
        assert raw[offset:offset+2]==b'\xff\xd8'
    exported_counts={}
    for node in doc['nodes']:
        log('glTF node',node['name'],'local offset',node.get('translation',[0,0,0]))
        assert 'camera' not in node and 'matrix' not in node
        n=node['name']
        x,y,z=origins[n]
        assert (V((x,z,-y))-V(node.get('translation',[0,0,0]))).length<1.e-5
        assert ('mesh' in node)==(n in parts)
        assert not doc.get('extensions',{}).get('KHR_lights_punctual')
        assert node.get('rotation',[0,0,0,1]) in ([0,0,0,1],[0,0,0,-1])
        assert node.get('scale',[1,1,1])==[1,1,1]
        total=0
        if 'mesh' in node:
            for prim in doc['meshes'][node['mesh']]['primitives']:
                assert prim.get('mode',4)==4
                assert 'TEXCOORD_0' in prim['attributes'] and 'TEXCOORD_1' not in prim['attributes']
                total+=doc['accessors'][prim['indices']]['count']//3
        exported_counts[node['name']]=total
    assert set(exported_counts)==set(origins) and len(doc['nodes'])==len(origins)
    mats=[m['name'] for m in doc['materials']]
    assert len(mats)==5 and set(mats)==set(m_names)
    for m in doc['materials']:
        pbr=m['pbrMetallicRoughness']
        assert list(k for k in pbr if k.endswith('Texture'))==['baseColorTexture']
        assert doc['textures'][pbr['baseColorTexture']['index']]['source']==0
    objects=imported()
    assert sorted(objects)==sorted(origins)
    vert={}
    def fmt(pt):
        return '('+', '.join('%.5f'%(q if abs(q)>.000001 else 0.) for q in pt)+')'
    tri={}
    rows=[]
    found_mats=set()
    for name,p in origins.items():
        o=objects[name]
        world=o.matrix_world
        parent=o.parent.name if o.parent else None
        local=o.location
        wp=world.translation
        triangles=0
        used=[]
        if o.type=='MESH':
            o.data.calc_loop_triangles()
            triangles=len(o.data.loop_triangles)
            vert[name]=[world@v.co for v in o.data.vertices]
            used=[m.name for m in o.data.materials]
            found_mats.update(used)
            assert len(o.data.uv_layers)==1
            for loop in o.data.uv_layers[0].data:
                assert all(0<=q<=1 for q in loop.uv)
            assert all(face.area>0 for face in o.data.polygons),name
        log('Imported',name,'parent',parent,'triangles',triangles,'world origin',fmt(wp),
            'local',fmt(local),'materials',used)
        assert parent==parents[name] and (wp-V(p)).length<.00001
        assert abs(world.to_quaternion().w)>.99999
        assert triangles==exported_counts[name]
        tri[name]=triangles
        rows.append('| %s | %s | %d | %s | %s | %s |'%(name,parent or '—',triangles,fmt(wp),fmt(local),', '.join(used) or '—'))
    assert objects[root].type=='EMPTY'
    nt=sum(tri.values())
    assert 5000<=nt<=9000
    points=sum(vert.values(),[])
    def bounds(pts):
        return (V([min(q[i] for q in pts) for i in range(3)]),
                V([max(q[i] for q in pts) for i in range(3)]))
    low,high=bounds(points)
    dims=high-low
    log('Total triangles',nt,'Blender bounds',fmt(low),fmt(high),'size',fmt(dims))
    log('Materials',sorted(found_mats))
    assert found_mats==set(m_names)
    assert abs(low.z)<1e-6 and max(abs(a-b) for a,b in zip(dims,[1.4,2.1,.5]))<.03
    assert abs(dims.y-2.1)<1e-5
    nose=min(vert['Body'],key=lambda q:q.y)
    assert nose.y<0 and abs(nose.x)<.01
    for key in ('Exhaust','Exhaust2'):
        centre=objects[key].matrix_world.translation
        ring=[q for q in vert['Body'] if abs(centre.y-q.y)<1e-5 and q.x*centre.x>0]
        assert len(ring)>=8 and abs(centre.y-high.y)<1e-6
        p,q=bounds(ring)
        assert ((p+q)/2-centre).length<1e-6
    contacts=[q for q in vert['Gear'] if abs(q.z)<1e-6]
    assert len({round(q.x/.1) for q in contacts})==3 and min(q.z for q in vert['Body'])>0
    images=[i for i in bpy.data.images if i.type=='IMAGE' and tuple(i.size)==(S,S)]
    assert len(images)==1
    log('Packed JPEG',tuple(images[0].size),view['byteLength'],'bytes')
    pct,grey,visible=coverage(objects.values(),720)
    log('TeamColor',round(pct,3),'%',grey,visible)
    assert 8<=pct<=12
    notes=f"""# USA Strike Jet

The imported aircraft has **{nt:,} triangles** and five materials. The file `strike-jet.glb` is **{size:,} bytes** ({size/1000000:.3f} MB).

## Scale and pose

One Blender unit equals one game tile. The landed aircraft measures **{dims.y:.3f} long × {dims.x:.3f} wide × {dims.z:.3f} high**. Use `lengthTiles = 2.1`. The bounding box in Blender XYZ runs from {fmt(low)} to {fmt(high)}. The nose points along Blender −Y, which becomes glTF +Z with +Y up. All three tyres touch Z = 0. The root is at ground level under the central fuselage.

## Nodes and origins

World and local positions are in Blender XYZ. Every parent has its origin at zero, with identity rotation and unit scale. Convert positions to glTF with (x, z, −y).

| Object | Parent | Triangles | World origin | Local offset | Materials |
|---|---|---:|---|---|---|
{chr(10).join(rows)}

- `Gear` groups all three struts, wheels and open doors. Its origin lies on the main hinge line. Hide this node in flight.
- The two all-moving tailplanes are separate children of `Body`, each with its origin at its inboard pivot along local X. Both rest at zero rotation.
- `Exhaust` is on the pilot’s left and `Exhaust2` on the right. The unrotated empties are centred on the rear rims at glTF (+0.098, 0.221, −0.980) and (−0.098, 0.221, −0.980). Aft is glTF −Z.

## Finish and export

**TeamColor** covers **{pct:.2f}%** of the top view ({grey:,} of {visible:,} visible aircraft samples). The check uses a vertical orthographic depth buffer at 720 samples per tile on the imported mesh. It excludes terrain and shadows and counts only the nearest surface. The tint regions are the outer wing panels, both canted fins and the band immediately aft of the canopy.

All five materials use the same UV map and a single 2048 × 2048 sRGB JPEG at quality 88. The image is embedded in bufferView {im['bufferView']} ({view['byteLength']:,} bytes) with no URI. The bake includes sun fade, abrasion, panel gaps, fasteners, oil traces, soot and dust. Paint and TeamColor have roughness 0.78. Roughness and metallic values are constant per material. The base-colour bake succeeded.

## Scope

The smoked panes use an opaque, reflective finish like the supplied reference. The cockpit has no interior. The two underwing stores and closed air brakes are fixed to the body. Gear visibility and tailplane rotation are left to the game. The GLB contains no animation, lights, ground or cameras. Both previews use the re-imported GLB on a temporary desert surface in Blender.

## Rebuild and verify

Run in this directory with Blender {bpy.app.version_string}. The second command checks the binary container, re-imports in a fresh process, measures the result and refreshes this report.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python-exit-code 1 --python build.py -- check
```
"""
    with open('NOTES.md','w',encoding='utf8') as fp:
        fp.write(notes)
    log('GLB checks passed, NOTES.md written')
if not options or 'check' in options:
    inspect_export()
