"""USA attack helicopter. Run with Blender 5.3.1, from this directory.
Extra arguments after -- : draft (quick look), check (independent GLB audit).
All dimensions here are in tiles in Blender's right handed Z-up space.
"""
import bpy, math, random, os, sys, struct, json, time
from array import array
from math import sin, cos, pi, sqrt, atan2, floor
from mathutils import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
out = os.path.join(HERE, 'attack-helicopter.glb')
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
    'rotor': ('Paint','45473c'), 'edge': ('Metal','565647'),
    'iron': ('Metal','363731'), 'steel': ('Metal','616156'),
    'lens': ('Glass','192825'), 'pane': ('Glass','263838'),
    'team': ('TeamColor','9a9a9a')
}
m_names = ['Paint','Dark','Metal','Glass','TeamColor']
root = 'UsaAttackHelicopter'
# The aircraft faces -Y. Starboard is -X when looking out of the cockpit.
origins = {root:(0,0,0), 'Body':(0,0,0), 'Rotor':(0,0,.56),
           'TailRotor':(-.055,1.120,.385), 'Turret':(0,-.562,.154),
           'Gun':(0,-.575,.105)}
parents = {root:None, 'Body':root, 'Turret':'Body','Gun':'Turret',
           'TailRotor':'Body','Rotor':'Body'}
parts = {k:[] for k in origins if k!=root}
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
def bend(path,r,mat='iron',n=8,align=X):
    path=list(map(V,path))
    rings=[]
    for i,p in enumerate(path):
        a=(path[min(len(path)-1,i+1)]-path[max(0,i-1)]).normalized()
        b=V(align)
        c=a.cross(b).normalized()
        b=c.cross(a)
        rings.append([p+r*(b*cos(2*pi*j/n)+c*sin(2*pi*j/n)) for j in range(n)])
    loft(rings,mat)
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
def plaque(c,u,v,w,l,normal,thick,mat='sand',top=None,cut=0,style='',bevel=.04):
    return plate(rect(c,u,v,w,l,cut),V(normal)*thick,mat,top,style,bevel)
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
def yz(c,l,h,t,mat,side=1,cut=0,top=None,style=''):
    return plaque(c,Y,Z,l,h,X*side,t,mat,top,cut,style)
def count():
    return {k:sum(len(f[0])-2 for f in faces) for k,faces in parts.items()}

# Keel, broad shoulder break and narrow upper sill. The chine traces a
# continuous line from the tip past the two seats and into the tail root.
def hull_row(s):
    y,w,b,t,sill=s
    z=t-b
    half=[(.57*w,b),(.88*w,b+z*.18),(w,b+z*.60),(.96*w,t-z*.23),(sill,t)]
    return [(x,y,h) for x,h in half]+[(-x,y,h) for x,h in reversed(half)]
hull=[(-.736,.035,.206,.249,.024),(-.663,.081,.164,.280,.055),
      (-.554,.105,.140,.295,.079),(-.392,.118,.114,.305,.088),
      (-.206,.133,.109,.338,.098),(-.100,.147,.115,.361,.105),
      (.098,.150,.138,.376,.108),(.269,.140,.169,.367,.096),
      (.353,.118,.198,.354,.080),(.452,.078,.231,.339,.056)]
loft([hull_row(s) for s in hull],
     ['khaki','sand','sand','rim','sand','rim','sand','sand','khaki','shadow'],'skin')
# Armour fillets with angled ends on either side of the cockpit.
for s in [-1,1]:
    def cheek(row):
        y,w,z,dh = row
        return [(s*(w-.015),y,z-dh*.54),(s*(w+.006),y,z-dh*.39),
                (s*(w+.012),y,z+dh*.22),(s*w,y,z+dh*.50),(s*(w-.016),y,z+dh*.49)]
    loft([cheek(st) for st in [(-.660,.078,.218,.034),(-.555,.103,.208,.071),
          (-.369,.117,.203,.085),(-.215,.13,.216,.083),(-.137,.136,.223,.041)]],
         ['khaki','sand','rim','sand','shadow'],'armor')
    for y,x,z in [(-.441,.122,.172),(-.272,.136,.189)]:
        bend([(s*(x-.018),y-.035,z+.012),(s*(x+.018),y-.034,z-.007),
              (s*(x+.020),y+.037,z-.007),(s*(x-.01),y+.039,z+.012)],.0036,'edge',6,Z)
    # Flush latch with a recessed centre and low handhold.
    for y,x,z in [(-.410,.115,.271),(-.226,.130,.299)]:
        yz((s*(x-.004),y,z),.037,.011,.005,'shadow',s,.002,'iron')
        yz((s*x,y,z+.002),.026,.004,.0025,'rim',s)
# Angular upper nose blister and optical glass.
loft([[(x*w,y,z) for x,z in [(-1,b),(-.98,t-.012),(-.68,t),(.68,t),(.98,t-.012),(1,b)]]
      for y,w,b,t in [(-.714,.038,.236,.272),(-.671,.044,.250,.302),(-.599,.037,.262,.299)]],
     'sand','armor')
N=V((0,-.60,.80))
inlay(rect((0,-.692,.289),X,(0,.8,.60),.067,.039,.006),N,'rubber','lens',.16,.0002)
inlay(rect((0,-.7146,.254),X,Z,.047,.022,.004),-Y,'iron','lens',.2)
for s in (-1,1):
    tube((s*.039,-.681,.268),(s*.047,-.681,.268),.008,'iron',8,cap='lens')
# One continuous two-level greenhouse. The windscreens slope inboard at
# each edge. Shared transverse hoops and the long sills are sand-painted.
canopy=[(-.589,.078,.280,.063,.291),(-.461,.091,.290,.062,.381),
        (-.368,.096,.301,.064,.385),(-.235,.105,.322,.067,.450),
        (-.147,.108,.332,.067,.453),(-.092,.112,.340,.075,.393)]
def glassrow(st):
    y,w,b,r,h=st
    return [V((x,y,z)) for x,z in [(-w,b),(-r,h),(r,h),(w,b)]]
rows=list(map(glassrow,canopy))
for i,(a,b) in enumerate(zip(rows,rows[1:])):
    for j,n in enumerate([(-1,0,.26),Z,(1,0,.26)]):
        q=[a[j],a[j+1],b[j+1],b[j]]
        normal=(q[1]-q[0]).cross(q[3]-q[0]).normalized()
        if normal.dot(V(n))<0: normal.negate()
        if i==4:
            poly(q,'sand',n,'armor')
            continue
        # Tan outer metal, a separate charcoal seal, and an opaque glass face.
        mid=shrink(q,.926 if j==1 else .914)
        for k in range(4):
            poly([q[k-1],q[k],mid[k],mid[k-1]],'rim',normal)
        inlay(mid,normal,'rubber','pane',.044,-.00035,'window')
    for j in range(4):
        tube(a[j],b[j],.004 if j in (0,3) else .0031,'sand',5)
    if i in (0,2):
        tube((a[1]+a[2])*.5+Z*.001,(b[1]+b[2])*.5+Z*.001,.0024,'shadow',5)
for i,row in enumerate(rows):
    for j in range(3):
        tube(row[j],row[j+1],.005 if i in (2,4) else .0034,'sand',6)
poly(rows[0],'sand',-Y)
poly(rows[-1],'sand',Y)
# Small folding shape above the back pane, with a notch in the leading edge.
plate([(-.003,y,z) for y,z in [(-.188,.448),(-.186,.467),(-.211,.503),
      (-.185,.493),(-.151,.451)]],.006*X,'iron')
tube((0,-.160,.455),(0,-.199,.495),.0026,'edge',5)
box((0,-.170,.454),(.025,.046,.008),'sand',.004)
log('hull',count())

# Twin banks set into the engine deck. Above the chine the outer face of
# each bank leans inward, leaving a broad, nearly flush inspection surface.
def bank(s,row):
    y,x,w,b,h=row
    return [V((s*i,y,j)) for i,j in
            [(x,b),(w-.014,b),(w,b+.028),(w,h-.041),(w-.033,h),(x+.012,h),(x,h-.023)]]
profile=[(-.122,.045,.122,.265,.369),(-.068,.028,.149,.282,.413),
         (.060,.024,.155,.290,.416),(.255,.022,.150,.279,.403),
         (.364,.021,.126,.275,.372),(.408,.016,.092,.267,.344)]
for s in (-1,1):
    loft([bank(s,row) for row in profile],
         ['khaki','sand','sand','rim','sand','sand','shadow'],'cowl')
    # Front quarter intake and six recessed cross vanes, all in one socket.
    u=X*s
    v=V((0,1,.023)).normalized()
    n=V((0,-.023,1)).normalized()
    c=V((s*.081,-.008,.416))
    plaque(c-n*.004,u,v,.069,.106,n,.006,'olive','drab',.010)
    inlay(rect(c+n*.0022,u,v,.061,.098,.008),n,'iron','pit',.092,-.0001)
    for i in range(7):
        plaque(c+n*.0026+v*((i-3)*.0116),u,v,.052 if i in (0,6) else .055,.004,n,.0028,'edge','drab')
    # Recessed broad door on the top of each cowling.
    u=X*s
    v=V((0,1,-.06667)).normalized()
    n=V((0,.06667,1)).normalized()
    c=V((s*.079,.157,.4099))
    plaque(c-n*.002,u,v,.078,.177,n,.0045,'shadow','team',.010,'door')
    for yy in (.095,.213):
        plaque(c+v*(yy-.157)+s*X*.038,u,v,.008,.023,n,.004,'iron','khaki')
    # Small side cover and catches.
    n=V((s,.026,0)).normalized()
    v=V((-.026*s,1,-.066)).normalized()
    c=V((s*.153,.139,.339))
    plaque(c-n*.002,v,Z,.135,.054,n,.004,'shadow','sand',.009,'door')
    # The slotted outlets sit on an upswept outward bevel.
    face=[bank(s,profile[i])[j] for i,j in [(3,3),(4,3),(4,4),(3,4)]]
    n=(face[1]-face[0]).cross(face[3]-face[0]).normalized()
    if n.z<0: n.negate()
    v=(face[1]-face[0]).normalized()
    u=v.cross(n)
    c=avg(face)+n*.001
    plaque(c-n*.003,u,v,.060,.110,n,.007,'khaki','iron',.008)
    inlay(rect(c+n*.0042,u,v,.054,.104,.007),n,'edge','pit',.115,.0002)
    for i in range(3):
        plaque(c+n*.0045+u*((i-1)*.012),u,v,.004,.084,n,.003,'iron','coal')
    # Aft gearbox access louvers.
    v=V((0,1,-.285)).normalized()
    n=V((0,.285,1)).normalized()
    c=V((s*.063,.311,.3885))
    inlay(rect(c,X,v,.051,.078,.005),n,'shadow','pit',.125)
    for i in range(5):
        plaque(c+n*.0012+v*((i-2)*.012),X,v,.044,.005,n,.0018,'khaki','sand')
# Transmission spine and stepped mast shoe.
loft([rect((0,yy,z),X,Y,l,w,cut) for yy,z,l,w,cut in
      [(.078,.343,.151,.449,.044),(.064,.412,.102,.369,.038),
       (.012,.447,.083,.206,.026)]],'sand','spine')
box((0,.211,.405),(.052,.203,.037),'sand',.012,'khaki','door',.20)
tube((0,0,.410),(0,0,.452),.094,'sand',10,.077,style='armor')
tube((0,0,.452),(0,0,.482),.076,'rim',10,.054,cap='shadow')
tube((0,0,.481),(0,0,.487),.053,'iron',10,.05)
tube((0,0,.486),(0,0,.536),.032,'coal',10,.025)
tube((0,0,.490),(0,0,.496),.039,'steel',10)
for j in range(5):
    d=V((sin(j*2*pi/5),cos(j*2*pi/5),0))
    tube(d*.046+Z*.485,d*.034+Z*.535,.004,'edge',5)
log('power deck',count())

# Swept clipped stub wings, broad at the root with a shallow droop.
def wing(s,x,y0,y1,z,h):
    return [V((s*x,i,j)) for i,j in [(y0,z-h*.44),(y0+.017,z),(y1-.016,z),
             (y1,z-h*.60),(y1-.014,z-h*.76),(y0+.026,z-h)]]
for s in (-1,1):
    a=wing(s,.101,-.116,.149,.311,.060)
    b=wing(s,.365,-.004,.190,.265,.027)
    loft([a,b],['sand','sand','sand','shadow','khaki','khaki'],'wing')
    # Top skins deliberately stop short of the tip fairings.
    def panel(x,t):
        q=(x-.101)/.264
        p=(1-q)*((1-t)*a[1]+t*a[2])+q*((1-t)*b[1]+t*b[2])
        return p+Z*.0006
    wingpanel=[panel(x,t) for x,t in [(.159,.118),(.169,.053),(.325,.053),(.344,.134),
                    (.344,.882),(.331,.945),(.168,.945),(.159,.870)]]
    inlay(wingpanel,Z,'shadow','team',.034,.0011,'hatch')
    # Two small raised hinge pads on each upper service cover.
    for r in (.210,.303):
        hp,hq=panel(r,.95),panel(r+.022,.95)
        tube(hp+Z*.002,hq+Z*.002,.0039,'shadow',6)
    for r in (.179,.323):
        for t in (.144,.854):
            q=panel(r,t)+Z*.0015
            tube(q,q+Z*.0018,.003,'edge',6)
    # Wing tip electro-optical blister.
    loft([[(s*(.352+cos(i*pi/4+pi/8)*w),y,z+sin(i*pi/4+pi/8)*h) for i in range(8)]
        for y,z,w,h in [(-.037,.245,.015,.015),(.004,.249,.026,.026),
                        (.144,.249,.023,.023),(.202,.248,.010,.011)]],
        'sand','armor')
    tube((s*.352,-.038,.245),(s*.352,-.044,.245),.014,'rubber',8,.011,cap='lens')
    # Graphic exterior pod. A shallow two-tone pattern gives each socket
    # depth at sprite size without internal parts or transparent textures.
    x=s*.269
    z=.183
    box((x,.065,.239),(.054,.166,.050),'shadow',.009)
    tube((x,-.182,z),(x,-.160,z),.058,'olive',12,.066,phase=pi/12)
    tube((x,-.160,z),(x,.131,z),.066,'olive',12,phase=pi/12,style='pod')
    tube((x,.131,z),(x,.170,z),.066,'drab',12,.052,phase=pi/12,cap='coal')
    for y in [-.137,.100]:
        tube((x,y,z),(x,y+.014,z),.068,'khaki',12,phase=pi/12)
    tube((x,-.1822,z),(x,-.184,z),.055,'iron',12,cap='coal',phase=pi/12)
    dots=[(0,0)]+[(r*cos(i*2*pi/n),r*sin(i*2*pi/n)) for n,r in [(6,.0205),(12,.041)] for i in range(n)]
    for dx,dz in dots:
        q=V((x+dx,-.1846,z+dz))
        loop=[q+.0093*(X*cos(i*pi/3)+Z*sin(i*pi/3)) for i in range(6)]
        # Two hexagonal faces on the pod's front.
        poly(loop,'steel',-Y)
        poly([p-Y*.00035 for p in shrink(loop,.78)],'pit',-Y)
log('wings',count())

# Narrow raised tail, with metal breaks at the boom attachments.
def boom(row):
    y,w,b,t=row
    return [V((x*w,y,b+q*(t-b))) for x,q in [(-.59,0),(.59,0),(1,.29),
            (.90,.77),(.55,1),(-.55,1),(-.90,.77),(-1,.29)]]
boomrows=[(.338,.098,.209,.345),(.452,.077,.233,.341),(.575,.061,.254,.348),
          (.786,.046,.279,.356),(.934,.035,.295,.363),(1.066,.027,.310,.373),
          (1.154,.021,.326,.382)]
loft(list(map(boom,boomrows)),'sand','boom')
for y,w,b,t in [(.465,.078,.231,.345),(.909,.039,.290,.366)]:
    loft([boom((y,w,b,t)),boom((y+.013,w-.0007,b+.002,t+.0007))],'khaki')
plaque((0,.529,.3465),X,(0,1,.057),.052,.087,(0,-.057,1),.003,'shadow','olive',.007,'door')
for s in (-1,1):
    # Small tailplane with a forward notch at the root. The tips clear
    # the swept volume of the tail rotor.
    loft([wing(s,.016,.810,.930,.335,.025),wing(s,.181,.887,.958,.339,.014)],
         ['khaki','sand','rim','khaki','sand','sand'],'wing')
    tube((s*.180,.882,.332),(s*.180,.958,.332),.008,'khaki',6,.005)
# Canted sail tapers in thickness and chord. Grey band wraps the leading edge.
def sail(x,y0,y1,z,w):
    return [V((x+u*w,y0+v*(y1-y0),z)) for u,v in
            [(-.55,0),(.55,0),(1,.27),(.32,1),(-.32,1),(-1,.27)]]
fin=[(-.012,1.131,1.179,.226,.009),(0,1.003,1.157,.345,.025),
     (.022,1.099,1.199,.449,.018),(.032,1.146,1.218,.504,.014),(.038,1.170,1.229,.535,.011)]
sections=[sail(*f) for f in fin]
for i,(a,b) in enumerate(zip(sections,sections[1:])):
    bridge(a,b,'team' if i==2 else 'sand','fin')
poly(sections[0],'khaki',-Z)
poly(sections[-1],'sand',Z)
tube((.022,1.120,.385),(-.037,1.120,.385),.032,'khaki',10,.024)
tube((-.036,1.120,.385),(-.052,1.120,.385),.018,'iron',8)
# Short aerials on the spine and tail.
for y,z,h in [(.628,.350,.054),(.734,.354,.025)]:
    box((0,y,z+.001),(.018,.037,.007),'khaki',.004)
    plate([(-.002,y+dy,z+dz) for dy,dz in [(-.012,.004),(.010,h),(.016,h),(.009,.004)]],X*.004,'coal')
tube((.038,1.20,.535),(.043,1.245,.570),.0023,'iron',5,.0013)
log('empennage',count())

# Skids touch z=0 along the level straight. Mud shoes and couplings are
# darker toward the ground. Both bent cross members run through the keel.
for y,h in [(-.300,.133),(.150,.161)]:
    bend([(i,y,z) for i,z in [(-.161,.014),(-.158,.046),(-.117,h-.015),
         (-.086,h),(.086,h),(.117,h-.015),(.158,.046),(.161,.014)]],.0115,'khaki',8,Y)
    for s in (-1,1):
        tube((s*.161,y-.020,.012),(s*.161,y+.020,.012),.012,'iron',8,align=Z)
        tube((s*.161,y,.015),(s*.158,y,.040),.014,'shadow',8,.013)
        box((s*.086,y,h),(.055,.053,.039),'shadow',.008)
for s in (-1,1):
    bend([(s*.161,y,z) for y,z in [(-.492,.066),(-.460,.036),(-.409,.015),
         (-.375,.011),(.232,.011),(.290,.014),(.324,.021)]],.011,'coal',8,X)
    for y in (-.350,.211):
        box((s*.161,y,.005),(.025,.048,.009),'iron',.004)
    bend([(s*.117,-.34,.160),(s*.169,-.323,.123),
          (s*.169,-.158,.123),(s*.123,-.147,.167)],.004,'iron',6,Z)
    box((s*.162,-.241,.127),(.026,.131,.007),'deck',.004,'khaki','walk')
# Hardware large enough to catch a highlight or cast a shadow at the
# preview scale. The smaller flush screw heads belong to the atlas.
for s in (-1,1):
    for i in (1,3):
        a,b=rows[i][0 if s<0 else 3],rows[i+1][0 if s<0 else 3]
        for t in (.17,.80):
            c=a.lerp(b,t)+X*s*.003
            tube(c-Y*.009,c+Y*.009,.005,'khaki',6)
            tube(c-Y*.004,c+Y*.004,.0057,'edge',6)
    for y in (.081,.230):
        for x in (.051,.108):
            q=V((s*x,y,.413-.06667*(y-.157)))
            tube(q-Z*.002,q+Z*.0015,.0029,'edge',6)
    # Tip blister window and cover.
    box((s*.352,.055,.272),(.025,.061,.005),'khaki',.004,'olive','door')
    box((s*.352,.012,.273),(.018,.013,.005),'iron',.003,'lens')
    # Octagonal side inspection panel following the taper of the boom.
    c=V((s*.0508,.681,.307))
    u=V((-.070*s,1,.074)).normalized()
    n=V((s,.067,.124)).normalized()
    v=n.cross(u).normalized()
    plaque(c-n*.0025,u,v,.115,.036,n,.005,'shadow','sand',.007,'door')
    for y in (-.035,.035):
        q=c+u*y+v*.016
        tube(q-u*.009,q+u*.009,.003,'khaki',6)
    # Upper shoulder access handles and a pair of flush latches.
    for y in (.123,.191):
        c=V((s*.135,y,.385-(y-.060)*.06667))
        u=V((s*.63,0,-.777)).normalized()
        n=V((s*.78,.05,.63)).normalized()
        plaque(c-n*.002,u,Y,.020,.027,n,.004,'shadow','khaki',.003)
        plaque(c+n*.002,u,Y,.006,.016,n,.002,'edge','iron')
    # Interleaved small vanes at the outboard intake.
    u=V((s*.63,0,-.777)).normalized()
    n=V((s*.78,-.05,.63)).normalized()
    c=V((s*.135,-.005,.3945))
    plaque(c-n*.003,u,Y,.033,.072,n,.006,'olive','coal',.005)
    for y in (-.023,-.008,.008,.023):
        plaque(c+n*.003+Y*y,u,Y,.027,.005,n,.002,'drab','olive')
log('fixed',count())

# Abstract external game shapes. Each rigid mesh is stored in the
# coordinates of its own pivot at the time the Blender objects are made.
tube((0,-.562,.152),(0,-.562,.174),.061,'shadow',12,.055)
part='Turret'
tube((0,-.562,.141),(0,-.562,.154),.055,'iron',12)
loft([rect((0,y,z),X,Y,w,l,k) for y,z,w,l,k in
      [(-.553,.067,.062,.062,.018),(-.560,.084,.095,.086,.021),
       (-.567,.130,.112,.100,.022),(-.562,.146,.091,.084,.018)]],'sand','armor')
for s in (-1,1):
    tube((s*.044,-.575,.105),(s*.059,-.575,.105),.026,'shadow',10,.020,cap='drab')
    tube((s*.059,-.575,.105),(s*.061,-.575,.105),.011,'iron',8)
part='Gun'
tube((0,-.583,.105),(0,-.625,.105),.027,'coal',10,.022)
for i in range(3):
    c=V((.0105*sin(i*2*pi/3),0,.105+.0105*cos(i*2*pi/3)))
    tube(c-Y*.620,c-Y*.735,.0074,'iron',8,cap='pit')
for y in [-.644,-.716]:
    tube((0,y,.105),(0,y-.011,.105),.020,'edge',10,cap='coal')
part='Rotor'
tube((0,0,.524),(0,0,.541),.046,'iron',10,.057)
tube((0,0,.541),(0,0,.570),.057,'coal',10,.049)
tube((0,0,.570),(0,0,.582),.051,'edge',10,.046)
tube((0,0,.582),(0,0,.597),.045,'iron',10,.030,cap='coal')
tube((0,0,.596),(0,0,.601),.021,'iron',10,.019,cap='edge')
for i in range(5):
    d=V((sin(i*2*pi/5),cos(i*2*pi/5),0))
    t=V((d.y,-d.x,0))
    def at(r,v=0,z=.558):
        return d*r+t*v+Z*z
    tube(at(.037),at(.108),.018,'edge',8,.013)
    for r in [.060,.087]:
        tube(at(r),at(r+.010),.019,'coal',8)
    plate([at(a,b,.550) for a,b in [(.093,-.017),(.142,-.022),(.16,0),
             (.142,.022),(.093,.017)]],.017*Z,'iron','edge',bevel=.036)
    tube(at(.120,0,.566),at(.120,0,.570),.009,'iron',8,cap='steel')
    tube(at(.047,.029,.534),at(.109,.015,.554),.004,'steel',6)
    tube(at(.040,0,.580),at(.040,0,.586),.005,'steel',6)
    # Narrow planform with a swept, clipped tip and a subtle change in pitch.
    def blade(r,offset,width,z):
        return [at(r,offset+width*k,z+h) for k,h in
            [(-.50,-.002),(-.435,.004),(.41,.002),(.5,-.001),(.42,-.004),(-.42,-.005)]]
    stations=[(.134,0,.034,.556),(.191,0,.056,.557),(.278,0,.055,.558),
              (.790,0,.050,.560),(.840,-.007,.049,.559),(.874,-.021,.039,.554)]
    rings=[blade(*row) for row in stations]
    for j,(a,b) in enumerate(zip(rings,rings[1:])):
        bridge(a,b,['edge','rotor','coal','coal','rotor','coal'],'blade')
    poly(rings[0],'iron',-d)
    poly(rings[-1],'edge',d)
part='TailRotor'
C=V(origins[part])
tube(C+X*.008,C-X*.010,.020,'iron',10,.017)
tube(C-X*.010,C-X*.017,.017,'edge',8,.011)
for i in range(4):
    a=.48+i*pi*.5
    d=Y*cos(a)+Z*sin(a)
    v=-Y*sin(a)+Z*cos(a)
    def tailpoint(r,w):
        return C+d*r+v*w
    tube(tailpoint(.010,0),tailpoint(.046,0),.007,'iron',6)
    length=(.144-.012*sin(.48))/cos(.48)
    plate([tailpoint(r,w)+X*.003 for r,w in [(.030,-.007),(.052,-.014),
           (length,-.012),(length,.007),(length-.020,.011),(.040,.011)]],
            -.006*X,'iron','rotor','blade',.012)
    tube(tailpoint(.037,0)-X*.003,tailpoint(.037,0)-X*.008,.005,'steel',6)
log('airframe triangles',count(),sum(count().values()))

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
        if name!=root:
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
            az=math.radians(57)
            direction=V((-sin(az)*cos(elev),-cos(az)*cos(elev),sin(elev)))
            cam.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
        matrix=cam.rotation_euler.to_matrix()
        p=[matrix.transposed() @ xyz for xyz in positions]
        mn=V([min(q[i] for q in p) for i in range(3)])
        mx=V([max(q[i] for q in p) for i in range(3)])
        center=(mn+mx)/2
        cam.location=matrix @ (center+Z*5)
        w,h=(1440,1240) if top else (1440,1152)
        cam.data.ortho_scale=max((mx.x-mn.x), (mx.y-mn.y)*w/h)*1.115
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
    # pixel contributes once, even over double skins, blades or cowling doors.
    w=int(scale*2.2)
    zbuf=array('f',[-10.])*(w*w)
    pixels=bytearray(w*w)
    for o in objects:
        if o.type!='MESH': continue
        pts=[o.matrix_world @ v.co for v in o.data.vertices]
        coords=[((p.x+1.1)*scale,(p.y+.85)*scale,p.z) for p in pts]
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
    priority=1.16 if style in ('door','hatch','armor','skin','boom','wing','fin','cowl','pod') else (.76 if style=='blade' else .80)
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
        rotor=style=='blade'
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
        fade=rng.uniform(-2,2)+top*(4.9 if painted and not rotor and mat!='team' else 1.4)
        amount=.92 if painted else .53
        if rotor: amount=.50
        if glazed: amount=.18
        if mat=='pit': amount=.10
        # Special treatment for visibility at RTS scale. Larger covers
        # include recessed seams, latches and hinge bars. Blade edges use
        # shallower lengthwise abrasion instead of panel engraving.
        seams=painted and style in ('skin','boom','cowl','armor','wing','door','fin','hatch','pod','spine')
        bolts=seams and h>.030 and w>.053 and style!='pod'
        cover=style in ('hatch','door')
        inspection=(style in ('skin','armor','boom','fin','cowl') and
                    w>.089 and h>.047 and (abs(nx)>.44 or nz>.72))
        soot=(style in ('cowl','boom','skin','spine') and oy+max(0,uy*w)+max(0,vy*h)>.294)
        stain=(style in ('armor','boom','skin','door','cowl','wing') and w>.061)
        pitch=(.030 if rotor else .0042)
        seedx,seedy=rng.randrange(512),rng.randrange(512)
        centerx,centery=.52*w,.51*h
        ww,hh=min(w*.264,.043),min(h*.28,.024)
        if style=='boom': ww*=.74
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
                shade=fade+amount*(noise*1.23+grain*.44)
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
                    shade-=amount*wear*(12.0+max(-4,grain)*2.0)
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
                        shade-=17+(12 if (u*270)%1<.36 else 0)
                    if rotor:
                        shade+=min(3.,(v/h-.5)*7)
                        shade-=max(0,1-abs(v-.006)/.0015)*10
                    if glazed:
                        shade+=top*5.0+(v/h-.5)*11.0+(u/w-.5)*7
                        shade-=max(0,1-dist/.009)*11
                    if stain:
                        # Thin wind-drawn oil traces near cover corners.
                        dy=v-h*.26-sin(u*22)*.0017
                        if u>w*.38 and abs(dy)<.012:
                            shade-=max(0,1-abs(dy)/.009)*(1.-u/w)*(24+noise*2)
                    if soot:
                        x,y=abs(xx+ux*u),yy+uy*u
                        if .290<y<.731:
                            progress=(y-.290)/.441
                            plume=abs(x-(.120-.093*progress+noise*.0008))
                            if plume<.061:
                                shade-=max(0,1-plume/.061)**1.35*min(1,(y-.29)*18)*(1-progress)*(68+grain*2.6)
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

if 'measure' in options:
    assembly=assemble(bpy.data.images.new('measure',16,16))
    log('Visible grey',coverage(assembly.values()))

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
        assert 'camera' not in node
        assert node.get('rotation',[0,0,0,1]) in ([0,0,0,1],[0,0,0,-1])
        assert node.get('scale',[1,1,1])==[1,1,1]
        total=0
        if 'mesh' in node:
            for prim in doc['meshes'][node['mesh']]['primitives']:
                assert prim.get('mode',4)==4
                assert 'TEXCOORD_0' in prim['attributes'] and 'TEXCOORD_1' not in prim['attributes']
                total+=doc['accessors'][prim['indices']]['count']//3
        exported_counts[node['name']]=total
    assert set(exported_counts)==set(origins) and len(doc['nodes'])==6
    mats=[m['name'] for m in doc['materials']]
    assert len(mats)==5 and set(mats)==set(m_names)
    for m in doc['materials']:
        pbr=m['pbrMetallicRoughness']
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
        log('Imported',name,'parent',parent,'triangles',triangles,'world origin',fmt(wp),
            'local',fmt(local),'materials',used)
        assert parent==parents[name] and (wp-V(p)).length<.00001
        assert abs(world.to_quaternion().w)>.99999
        assert triangles==exported_counts[name]
        tri[name]=triangles
        rows.append('| %s | %s | %d | %s | %s | %s |'%(name,parent or '—',triangles,fmt(wp),fmt(local),', '.join(used) or '—'))
    assert objects[root].type=='EMPTY'
    nt=sum(tri.values())
    assert 6000<=nt<=10000
    points=sum(vert.values(),[])
    def bounds(pts):
        return (V([min(q[i] for q in pts) for i in range(3)]),
                V([max(q[i] for q in pts) for i in range(3)]))
    low,high=bounds(points)
    dims=high-low
    diameter=2*max(math.hypot(p.x,p.y) for p in vert['Rotor'])
    left,right=bounds(vert['Body'])
    span=right.x-left.x
    shell=[p for p in vert['Body'] if -.07<p.y<.26 and p.z>.316]
    port,starboard=bounds(shell)
    width=starboard.x-port.x
    nose=min(q.y for q in vert['Body'])
    aft=max(q.y for q in vert['TailRotor'])
    log('Total triangles',nt,'AABB',fmt(low),fmt(high),'size',fmt(dims))
    log('Rotor sweep diameter',diameter,'wing span',span,'engine deck width',width,
        'nose to tail rotor',aft-nose,'mast height',high.z)
    log('Materials',sorted(found_mats))
    assert found_mats==set(m_names)
    assert abs(low.z)<.00001 and abs(dims.y-2)<.03 and dims.x<dims.y
    assert abs(aft-nose-2)<.03 and abs(diameter-1.75)<.03 and abs(span-.75)<.03
    assert abs(width-.30)<.03 and abs(high.z-.6)<.03
    images=[i for i in bpy.data.images if i.type=='IMAGE' and tuple(i.size)==(S,S)]
    assert len(images)==1
    pct,grey,visible=coverage(objects.values(),720)
    log('TeamColor',round(pct,3),'%',grey,visible)
    assert 8<=pct<=12
    notes=f"""# USA Attack Helicopter

Built in Blender {bpy.app.version_string}. The GLB contains one aircraft, {nt:,} triangles and five materials. File size is {size:,} bytes ({size/1000000:.3f} MB).

## Dimensions and rest pose

One Blender unit is one game tile. The ground pivot is under the mast at (0, 0, 0). The nose is along Blender −Y, exported as glTF +Z with +Y up. To convert a position below into glTF, use (x, z, −y).

- Blender bounds run from {fmt(low)} to {fmt(high)}. Dimensions along X, Y and Z are {fmt(dims)} tiles.
- Nose to aft tail rotor is {aft-nose:.5f} tiles. The longest horizontal extent gives `lengthTiles = 2.0`.
- Main rotor sweep is {diameter:.5f} tiles across, measured as twice the maximum horizontal radius. One blade rests over the tail. Five blades give a smaller static bounding box than the full sweep.
- The body measures {width:.5f} across the engine deck. Span including tip fairings is {span:.5f}. Ground to hub cap is {high.z:.5f}.
- The skids touch the ground. The tail rotor is on the pilot’s right (Blender −X). The main rotor and turret have vertical pivot axes. The tail rotor and gun pivot about their local X axes. Every node has identity rotation and unit scale.

## Imported hierarchy and pivots

All coordinates are Blender XYZ in tiles. Local offsets are relative to the parent.

| Object | Parent | Triangles | World origin | Local offset | Materials |
|---|---|---:|---|---|---|
{chr(10).join(rows)}

## Surface and export checks

The single UV map uses one 2048 × 2048 sRGB base-colour JPEG at quality 88. The procedural bake includes the tan and olive finishes, panel gaps, fasteners, dark abrasion, exhaust deposits, dirt and oil traces. Roughness and metallic values are constants per material. The image occupies {view['byteLength']:,} bytes in bufferView {im['bufferView']} with no URI. All five materials share it.

The visible **TeamColor** area is **{pct:.2f}%** ({grey:,} of {visible:,} covered samples). This is a vertical orthographic depth test at 720 samples per tile on the imported triangles with the rotors at rest. It excludes the background, counts overlapping surfaces once and includes the rotors in the denominator. Grey panels cover the stub wings, the paired cowling doors and part of the fin.

The file contains no cameras, lights or animation. The sun, ground and cameras are added only for the two preview renders, after re-importing the GLB. Glass is opaque with a smoky reflective finish. Seats are indicated by the stepped canopy. Pod openings and the chin assembly are exterior game geometry only. There is no separate roughness map. No fallback materials were needed.

## Reproduction

Run these commands in this directory. The second command verifies the raw binary container and performs a new import in a separate factory-startup session. It refreshes this report.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python-exit-code 1 --python build.py -- check
```
"""
    with open('NOTES.md','w',encoding='utf8') as fp:
        fp.write(notes)
    log('GLB checks passed, NOTES.md written')
if 'consolidate' in options:
    share_texture()
if 'check' in options:
    inspect_export()
