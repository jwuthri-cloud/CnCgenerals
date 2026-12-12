"""Soviet Heavy Gunship. Blender 5.3.1, no external libraries or assets.

blender -b --factory-startup --python build.py
blender -b --factory-startup --python build.py -- --check
"""
import bpy
from mathutils import Vector as V, noise
from mathutils.bvhtree import BVHTree
from math import sin, cos, pi, sqrt, radians, ceil
import sys, os, json, struct, random, time, array, pathlib

HERE = pathlib.Path(__file__).resolve().parent
os.chdir(HERE)
GLB = str(HERE / 'heavy-gunship.glb')
ARGS = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
ROOT = 'SovietHeavyGunship'
# Coordinates used for construction are global, even for the child of the swivel.
pivots = {ROOT:(0,0,0), 'Body':(0,0,0), 'Rotor':(0,0,.703),
          'TailRotor':(-.104,1.062,.487), 'Turret':(0,-.854,.216),
          'Gun':(0,-.892,.16)}
parents = {ROOT:None, 'Body':ROOT,'Rotor':'Body','TailRotor':'Body',
           'Turret':'Body','Gun':'Turret'}
surf = {
    # sRGB swatches, roughness and metalness. Sun fade is added at bake time.
    'Paint': (.81,.08), 'TeamColor':(.8,.07), 'Dark':(.87,.02),
    'Metal':(.57,.62), 'Glass':(.225,.31)}
colors = {}
def swatches(material, **tints):
    for tag, value in tints.items():
        colors[tag]=(material,tuple(bytes.fromhex(value)))
swatches('Paint',olive='50563e', side='484e39', plate='696d55', trim='60654b',
         ridge='575e45', light='757866', lower='414531', blade='414732',
         boom='54593e', cover='5b6048', mail='5e634a', nacelle='52573c',
         guard='51553d', pod='555b43', fin='555a40', tread='383c2f')
swatches('TeamColor',tint='9a9a9a')
swatches('Dark',coal='20211f', shadow='10120f', rubber='30302d',
         hole='0d0f0e',soot='252420', seal='252822')
swatches('Metal',iron='43443e', pewter='646459', rim='585953', band='393a36',
         bolt='47473e', tube='383937',edge='4b4942', exhaust='47423b', hub='404139')
swatches('Glass',pane='253634', sideglass='202e2b', lamp='aba487', lens='455c54')

def wipe():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0

def say(*words):
    print(*words,flush=True)
X,Y,Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
def unit(p): return V(p).normalized()
def mean(points): return sum(points,V((0,0,0)))/len(points)
def normal(pts):
    return sum(((p-pts[0]).cross(q-pts[0]) for p,q in zip(pts[1:],pts[2:])),V()).normalized()
class Mesh:
    def __init__(self,name):
        self.name=name
        self.v=[]
        self.faces=[]
        self.tags=[]
        self.soft=[]
        self.tris=0
    def add(self,ps):
        first=len(self.v)
        self.v.extend(V(p) for p in ps)
        return list(range(first,len(self.v)))
    def face(self,ii,tag,towards=None,smooth=False):
        if not tag: return
        ii=list(ii)
        if towards is not None and normal([self.v[i] for i in ii]).dot(V(towards))<0: ii.reverse()
        self.faces.append(ii)
        self.tags.append(tag)
        self.soft.append(smooth)
        self.tris+=len(ii)-2
    def sheet(self,points,tag,out):
        self.face(self.add(points),tag,out)
    def loft(self,rings,tag,start=None,end=None,soft=False,wrap=False):
        # Profiles may be oblique. Winding follows the path through their centroids.
        pts=[[V(p) for p in ring] for ring in rings]
        n=len(pts[0])
        ids=[self.add(ring) for ring in pts]
        cent=[mean(ring) for ring in pts]
        reverse=normal(pts[0]).dot(cent[1]-cent[0])<0
        if reverse: ids=[r[::-1] for r in ids]
        if not wrap:
            self.face(ids[0][::-1], tag if start is None else start)
            self.face(ids[-1], tag if end is None else end)
        for k in range(len(pts) if wrap else len(pts)-1):
            a,b=ids[k],ids[(k+1)%len(ids)]
            for i in range(n):
                j=(i+1)%n
                side_index=(n-2-i)%n if reverse else i
                self.face([a[i],a[j],b[j],b[i]],tag(k,side_index) if callable(tag) else tag,
                          smooth=soft)
    def prism(self,top,delta,tag,side=None,bottom=None):
        self.loft([[V(p)-V(delta) for p in top],top],side or tag,tag if bottom is None else bottom,tag)
    def box(self,c,size,tag,clip=0,side=None,base=None,axes=(X,Y,Z)):
        x,y,z=[d*.5 for d in size]
        u,v,w=axes
        top=[V(c)+u*a+v*b+w*z for a,b in rect(x,y,clip)]
        self.prism(top,w*(2*z),tag,side,base)
    def lathe(self,origin,axis,profile,tag,n=10,start=None,end=None,soft=True,phase=0):
        a=unit(axis)
        u=a.cross(Z if abs(a.z)<.85 else X).normalized()
        v=a.cross(u)
        dirs=[u*cos(phase+i*2*pi/n)+v*sin(phase+i*2*pi/n) for i in range(n)]
        rings=[[V(origin)+a*h+d*r for d in dirs] for h,r in profile]
        if callable(tag):
            if start is None: start=tag(0,0)
            if end is None: end=tag(len(profile)-2,0)
        self.loft(rings,tag,start,end,soft)
    def rod(self,a,b,r,tag,n=8,r2=None,start=None,end=None,soft=True):
        d=V(b)-V(a)
        self.lathe(a,d,[(0,r),(d.length,r if r2 is None else r2)],tag,n,start,end,soft)
    def beam(self,a,b,width,height,tag,up=Z):
        d=V(b)-V(a)
        v=d.normalized()
        u=v.cross(up).normalized()
        self.box((V(a)+V(b))*.5,(width,d.length,height),tag,axes=(u,v,u.cross(v)))
    def count(self): say(self.name, self.tris,'triangles')
def rect(x,y,c):
    if not c: return [(-x,-y),(x,-y),(x,y),(-x,y)]
    c=min(c,x*.97,y*.97)
    return [(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),(x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)]
def section(y,w,bot,top,lower,upper,offset=0):
    return [(offset+x,y,z) for x,z in [
        (-w+lower,bot),(w-lower,bot),(w,bot+lower),(w,top-upper),
        (w-upper,top),(-w+upper,top),(-w,top-upper),(-w,bot+lower)]]
def inset(poly,k):
    m=mean(poly)
    return [m+(p-m)*k for p in poly]
def patch(mesh,points,out,tag,border='seal',depth=.003,scale=.91):
    pts=list(map(V,points))
    n=unit(out)
    mesh.prism([p+n*depth for p in pts],n*(depth+.001),border,border,False)
    mesh.sheet([p+n*(depth+.0008) for p in inset(pts,scale)],tag,n)
def sideplate(mesh,s,x,y,z,span,h,c,thick,tag,side='lower'):
    poly=[(s*x,y+u,z+v) for u,v in rect(span*.5,h*.5,c)]
    mesh.prism(poly,X*s*thick,tag,side,False)
def fastener(mesh,p,out,r=.005):
    mesh.rod(V(p)-out*.001,V(p)+out*.002,r,'bolt',6,start=False,end='iron',soft=False)

# Geometry is laid out in rest coordinates. The shell stations and roof
# outlines are independent of the approved aircraft's mesh.
SIDES=(-1,1)
def handle(b,a,c,rise,d=.008,tag='iron'):
    a,c=V(a),V(c)
    w=V(rise)
    b.beam(a,a+w,d,d,tag,c-a)
    b.beam(c,c+w,d,d,tag,c-a)
    q=(c-a).normalized()*d*.48
    b.beam(a+w-q,c+w+q,d,d,tag,w)

def grille(b,x,y,z,w,h,bars):
    b.box((x,y,z-.006),(w,h,.025),'coal',.009,'iron',False)
    b.box((x,y,z+.007),(w-.013,h-.012,.004),'shadow',base=False)
    for i in range(bars):
        b.box((x,y+(i-(bars-1)*.5)*(h-.018)/bars,z+.013),
               (w-.014,.007,.012),'trim',side='side',base=False)

def hull(b):
    # Wide flat belly, paired sloping chines and high shoulder under the cab.
    b.loft([section(*st) for st in [
        (-.903,.114,.266,.371,.021,.016),(-.863,.174,.249,.396,.032,.022),
        (-.749,.222,.231,.401,.042,.023),(-.64,.245,.178,.401,.054,.022),
        (-.472,.256,.146,.401,.058,.021),(-.325,.264,.134,.432,.057,.031),
        (-.074,.266,.131,.452,.058,.036),(.163,.257,.141,.447,.051,.038),
        (.314,.227,.155,.444,.05,.041),(.408,.201,.19,.44,.041,.041),
        (.5,.159,.23,.427,.035,.037)]],
        lambda k,i: 'lower' if i in (0,1,7) else ('guard' if i in (3,5) else 'olive'),
        'guard','side')
    b.box((0,-.188,.155),(.353,.81,.052),'lower',.036,'side')
    # Faceted, almost rectangular flight deck. Each windshield has its own
    # gasket, armour surround and inner pane. The roof is a continuous plate.
    base=[(.162,-.798),(.226,-.674),(.226,-.385),(.191,-.259)]
    crown=[(.161,-.611),(.208,-.521),(.208,-.392),(.176,-.284)]
    def cabin(outline,z):
        return [(s*x,y,z) for s in (1,-1) for x,y in (outline if s==1 else outline[::-1])]
    b.loft([cabin(base,.394),cabin(crown,.553)],'ridge',False,'olive')
    b.prism(cabin(crown,.562),Z*.015,'cover','side',False)
    def glazing(pts,direction,scale):
        pts=[V(p) for p in pts]
        n=normal(pts)
        if n.dot(direction)<0:n=-n
        b.prism([p+n*.005 for p in pts],n*.011,'trim','guard',False)
        patch(b,[p+n*.005 for p in inset(pts,scale)],n,
              'pane' if direction==-Y else 'sideglass','seal',.002,.934)
    for s in SIDES:
        a=(s*.009,-.798,.394)
        d=(s*.009,-.611,.553)
        f,g=(s*.162,-.798,.394),(s*.161,-.611,.553)
        h,j=(s*.226,-.674,.394),(s*.208,-.521,.553)
        k,l=(s*.226,-.431,.394),(s*.208,-.396,.553)
        glazing([a,f,g,d],-Y,.919)
        glazing([f,h,j,g],X*s-Y,.865)
        glazing([h,k,l,j],X*s,.866)
        b.beam(f,g,.017,.023,'guard')
        b.beam(h,j,.017,.021,'ridge')
        b.beam(k,l,.024,.016,'trim',Y)
        b.beam((s*.222,-.683,.403),(s*.235,-.434,.403),.023,.019,'trim')
        b.beam((s*.163,-.8,.4),(s*.227,-.676,.402),.023,.02,'ridge')
        # Protection around the footwell and lower door, edged in darker steel.
        for x,y,z,w,h in [(.249,-.67,.315,.126,.119),(.264,-.527,.305,.15,.148),
                          (.265,.147,.298,.145,.173),(.242,.283,.311,.115,.143)]:
            sideplate(b,s,x,y,z,w,h,.014,.045,'plate' if y!=-.527 else 'mail')
            for dy in SIDES:
                fastener(b,(s*x,y+dy*(w*.5-.014),z+h*.5-.014),X*s,.006)
        # A recessed backing plate under the two cheek panels.
        u=V((s*.07,.126,0))
        n=unit((s*.126,-.07,0))
        p=V((s*.171,-.863,.313))+n*.013
        b.prism([p+u*t+Z*z-n*.005 for t,z in [
            (.01,-.049),(.994,-.049),(.994,.051),(.01,.051)]],n*.032,'lower','guard',False)
        for t0,t1 in [(.016,.464),(.497,.966)]:
            for t in (t0+.071,t1-.071):
                fastener(b,p+u*t+Z*.041,n,.005)
            b.prism([p+u*t+Z*z for t,z in [(t0,-.052),(t1,-.052),(t1,.054),(t0,.054)]],
                    n*.03,'plate','lower',False)
        b.prism([(s*x,y,z) for x,y,z in [
            (.006,-.89,.388),(.109,-.89,.388),(.169,-.85,.398),(.184,-.807,.407),
            (.006,-.807,.407)]],Z*.018,'mail','side',False)
        b.box((s*.079,-.598,.566),(.148,.028,.016),'trim',side='lower',base=False)
        handle(b,(s*.262,-.557,.336),(s*.262,-.493,.336),s*X*.014,.007)
        # Boarding rung and visible front door hinges.
        handle(b,(s*.216,-.618,.205),(s*.218,-.484,.2),V((s*.063,0,-.061)),.012)
        for y in [-.602,-.511]:
            b.box((s*.245,y,.386),(.026,.039,.018),'band',base=False)
    b.beam((0,-.806,.397),(0,-.617,.56),.023,.021,'ridge')
    b.box((0,-.8,.404),(.343,.016,.018),'ridge',base=False)
    # Raised crew escape hatch with pressed rim and two hinge pins.
    b.box((0,-.49,.566),(.336,.195,.015),'seal',.036,'lower',False)
    b.box((0,-.49,.579),(.323,.181,.018),'mail',.035,'guard',False)
    for s in SIDES:
        b.rod((s*.078,-.4,.588),(s*.139,-.4,.588),.009,'band',7)
        handle(b,(s*.113,-.533,.587),(s*.113,-.471,.587),Z*.012,.0075)
        b.box((s*.18,-.453,.568),(.025,.088,.012),'ridge',base=False)
    # Recessed searchlight with guard and an adjacent dark vision block.
    b.box((0,-.903,.32),(.209,.023,.079),'guard',.009,'side')
    b.lathe((-.053,-.911,.324),-Y,[(0,.041),(.02,.041),(.026,.034),(.026,.029),(.022,.029)],
            lambda k,i: ('guard','iron','rim','band')[k],12,False,'lamp',False)
    b.box((.046,-.918,.327),(.077,.015,.04),'band',side='iron')
    b.box((.046,-.927,.327),(.061,.006,.023),'lens')
    b.count()

def sponsons(b):
    start=len(b.v)
    # Deep side chests. The outboard circular inspection doors close against
    # the drum ends. An inset ribbed step sits at the forward end of each lid.
    for s in SIDES:
        path=[(.211,-.457),(.323,-.457),(.377,-.392),(.377,.031),
              (.341,.083),(.206,.083)]
        def rim(z,k=1):return inset([V((s*a,c,z)) for a,c in path],k)
        b.loft([rim(.193,.88),rim(.224),rim(.398),rim(.423,.958)],
               lambda k,i:['lower','olive','ridge'][k],'side','guard')
        b.box((s*.304,-.176,.429),(.139,.415,.015),'seal',.012,'lower',False)
        b.box((s*.304,-.176,.438),(.13,.404,.013),'tint',.014,'trim',False)
        b.box((s*.306,-.367,.451),(.115,.077,.013),'tread',.008,'band',False)
        for i in range(4):
            b.box((s*.306,-.394+i*.018,.459),(.107,.007,.006),'rim',base=False)
        for y in [-.288,-.021]:
            b.box((s*.371,y,.426),(.017,.032,.049),'iron',side='band')
        for y in [-.287,-.08]:
            sideplate(b,s,.382,y,.312,.2,.17,.021,.014,'mail')
            q=V((s*.379,y,.309))
            b.lathe(q,X*s,[(0,.075),(.009,.075),(.015,.063),(.015,.056),(.01,.056)],
                    lambda k,i: ['band','guard','trim','lower'][k],12,False,'ridge',False)
            b.rod(q+s*X*.008,q+s*X*.018,.026,'rim',8,start=False,end='guard')
            for dy in SIDES:
                fastener(b,(s*.382,y+dy*.081,.375),s*X,.005)
        # Thick leading corner guards.
        b.box((s*.287,-.458,.314),(.078,.017,.145),'plate',.008,'guard',False)
        b.beam((s*.328,-.457,.35),(s*.381,-.392,.35),.013,.098,'mail')
    # Set the outer edges of the drum bosses on a common 0.754 tile span.
    for p in b.v[start:]:
        p.x=p.x*.88+(.0276 if p.x>0 else -.0276)
    b.count()

def engines(b):
    # High intake boxes flank the central gearbox fairing. Recess the forward
    # and top vents behind projecting armoured lips to read at game scale.
    b.box((0,.034,.476),(.185,.753,.174),'guard',.047,'olive')
    b.box((0,.251,.561),(.152,.243,.025),'mail',.018,'lower',False)
    b.box((0,-.208,.567),(.133,.252,.026),'cover',.013,'lower',False)
    start=len(b.v)
    for s in SIDES:
        x=.181*s
        b.loft([section(y,w,z0,z1,c,d,x) for y,w,z0,z1,c,d in [
               (-.277,.097,.407,.577,.016,.023),(-.121,.11,.397,.586,.023,.022),
               (.042,.111,.399,.594,.023,.025),(.235,.107,.393,.585,.023,.025),
               (.302,.098,.39,.567,.017,.021),(.351,.081,.401,.537,.02,.025)]],
               'nacelle','guard','soot')
        b.box((x,-.239,.514),(.222,.239,.155),'ridge',.022,'olive')
        b.box((x,-.36,.519),(.195,.025,.114),'guard',side='trim')
        b.box((x,-.375,.518),(.176,.008,.096),'shadow')
        for i in range(9):
            b.box((x+(i-4)*.019,-.382,.518),(.008,.014,.095),'trim',side='ridge',base=False)
        b.box((x,-.242,.593),(.229,.252,.017),'coal',.016,'lower',False)
        b.box((x,-.242,.604),(.219,.241,.014),'tint',.016,'guard',False)
        b.box((s*.294,-.24,.514),(.014,.157,.098),'guard',side='ridge',base=False)
        for y in [-.323,-.157]:
            b.box((s*.294,y,.576),(.015,.031,.069),'iron',side='band')
        # Cowling straps, heat shields, service panels and louvers.
        b.box((x,-.028,.593),(.158,.147,.014),'cover',.012,'lower',False)
        b.box((x,-.024,.602),(.116,.104,.009),'mail',.012,'guard',False)
        for y,z in [(.058,.595),(.253,.584)]:
            b.box((x,y,z),(.17,.013,.013),'rim',side='iron',base=False)
        grille(b,x,.154,.595,.154,.159,9)
        sideplate(b,s,.299,-.019,.501,.171,.103,.013,.014,'plate')
        sideplate(b,s,.296,.144,.497,.144,.099,.014,.013,'mail')
        b.beam((s*.291,-.107,.442),(s*.293,.214,.437),.017,.021,'trim')
        handle(b,(s*.298,-.047,.511),(s*.298,.013,.511),X*s*.014,.007)
        b.box((x,.28,.577),(.133,.034,.013),'guard',side='iron',base=False)
        for dx in [-.05,.05]:
            fastener(b,(x+dx,.28,.584),Z,.006)
        # A broad, squared-off turning hood with an inset black mouth and lip.
        def duct(x,y,z,yaw,drop,w,h):
            u=V((s*cos(yaw),-sin(yaw),0))
            v=V((s*sin(yaw)*sin(drop),cos(yaw)*sin(drop),cos(drop)))
            return [V((x*s,y,z))+u*r+v*t for r,t in rect(w,h,.018)]
        a=duct(.181,.319,.476,0,0,.086,.069)
        c=duct(.185,.361,.474,.193,.064,.088,.068)
        d=duct(.213,.414,.466,.61,.146,.089,.065)
        e=duct(.281,.458,.439,1.075,.303,.091,.059)
        f=duct(.3,.468,.432,1.075,.303,.094,.062)
        g=inset(f,.832)
        h=[p-V((s*.053,.027,-.018)) for p in g]
        b.loft([a,c,d,e,f,g,h],lambda k,i:('iron','exhaust','exhaust','edge','band','soot')[k],
               False,'hole')
        b.box((x,.317,.545),(.139,.027,.019),'iron',side='band',base=False)
        # Overlapping heat shields along the upper bend.
        for i,(u,v) in enumerate([(c,d),(d,e)]):
            pts=[u[4],u[5],v[5],v[4]]
            b.prism([p+Z*.009 for p in inset(pts,.945)],Z*.013,'guard' if i==0 else 'exhaust','band',False)
        b.beam((s*.216,.382,.54),(s*.275,.425,.515),.013,.011,'iron')
    # Leave a narrow but visible strip of the outer steps exposed from above.
    for p in b.v[start:]:
        p.x+=.014 if p.x<0 else -.014
    # A tiered mast base, with the rotating hardware above the shoulder.
    b.lathe((0,0,.543),Z,[(0,.104),(.054,.101),(.078,.073),(.085,.073)],
            'guard',12,False,'lower',False)
    b.lathe((0,0,.626),Z,[(0,.061),(.015,.061),(.022,.045),(.06,.045)],
            lambda k,i:('rim','iron','band')[k],12,False)
    b.count()

def empennage(b,t):
    # Broad box boom, pronounced reinforcing ribs, high final gearbox.
    stations=[(.336,.217,.181,.44,.048,.042),(.488,.17,.226,.436,.04,.036),
              (.61,.14,.249,.425,.031,.033),(.79,.103,.279,.423,.024,.024),
              (.94,.082,.301,.43,.02,.021),(1.017,.071,.323,.5,.017,.015),
              (1.096,.06,.365,.517,.013,.014),(1.157,.041,.405,.474,.012,.013)]
    b.loft([section(*row) for row in stations],'boom','lower','guard')
    for y,w,z0,z1,c,d in [stations[2],stations[3],stations[4]]:
        b.loft([section(y+i,w+.008,z0-.005,z1+.007,c,d) for i in [-.008,.008]],
               'trim','side','side')
    for s in SIDES:
        b.beam((s*.103,.467,.437),(s*.059,.916,.431),.018,.018,'ridge')
        b.beam((s*.159,.538,.35),(s*.083,.944,.37),.014,.023,'trim')
        b.rod((s*.128,.526,.366),(s*.183,.763,.442),.0045,'band',6,.0016)
        b.rod((s*.252,.23,.446),(s*.318,.32,.611),.0037,'iron',5,.0013)
        # Louvered shoulders and clips along the boom.
        grille(b,s*.084,.54,.438,.068,.095,6)
        for y,x,z in [(.627,.09,.435),(.779,.073,.433),(.915,.058,.441)]:
            b.box((x*s,y,z),(.028,.023,.012),'rim',side='band',base=False)
            fastener(b,(x*s,y,z+.006),Z,.005)
        # The low horizontal tailplane clears the tail rotor disk.
        def point(x,y,z):return V((s*x,y,z))
        def plane(x,y):return point(x,y,.318-.019*(x-.074))
        b.prism([plane(x,y) for x,y in [(.042,.734),(.248,.828),(.312,.862),
                (.322,1.054),(.049,1.008)]],Z*.041,'olive','lower','side')
        b.prism([plane(x,y)+Z*.006 for x,y in [(.093,.774),(.309,.875),(.314,.989),
                (.082,.944)]],Z*.012,'cover','side',False)
        b.prism([plane(x,y)+Z*.004 for x,y in [(.082,.952),(.313,.997),(.313,1.044),
                (.081,1.007)]],Z*.015,'ridge','lower',False)
        for x,y in [(.142,.972),(.255,.994)]:
            b.box(point(x,y,.322),(.02,.049,.014),'guard',side='iron',base=False)
        b.beam(point(.105,.966,.321),point(.287,1.001,.317),.011,.013,'iron')
        # Both endplates carry a tall, slightly canted fin with a clipped
        # upper corner, a swept leading edge and dark perimeter protection.
        def fin(x,z,y0,y1,r):
            return [point(x+dx,y,z) for dx,y in [
                 (-r*.62,y0),(.62*r,y0),(r,y0+.037),(r*.64,y1-.039),
                 (.41*r,y1),(-.41*r,y1),(-r*.64,y1-.039),(-r,y0+.037)]]
        foils=[fin(*a) for a in [(.29,.218,.939,1.066,.012),(.306,.313,.83,1.086,.024),
                 (.312,.343,.835,1.103,.024),(.349,.582,1.013,1.214,.02),
                 (.353,.622,1.062,1.224,.016)]]
        b.loft(foils,lambda k,i: 'fin' if k<2 else ('guard' if i in (0,4) else 'tint'),
               'side','tint')
        b.beam(point(.308,.852,.329),point(.308,1.057,.329),.057,.025,'guard')
        b.beam(point(.328,1.055,.351),point(.362,1.171,.583),.009,.008,'iron',s*X)
    # Starboard is -X looking forward along -Y. Give the four-blader
    # clearance over the horizontal tail and beneath the main rotor.
    o=V(pivots['TailRotor'])
    b.lathe(o,-X,[(-.165,.033),(-.151,.044),(-.041,.044),(-.023,.023),(-.007,.022)],
            'olive',10,'trim','rim',False)
    t.lathe(o,-X,[(-.013,.028),(.013,.028),(.021,.018)],'iron',10,'band','rim')
    for i in range(4):
        a=radians(32+90*i)
        u,v=Y*cos(a)+Z*sin(a),Z*cos(a)-Y*sin(a)
        t.prism([o+u*d+v*w-X*.005 for d,w in [(.02,-.01),(.056,-.023),(.141,-.024),
                        (.154,-.015),(.154,.017),(.048,.019),(.02,.011)]],-X*.01,'blade','tread','blade')
        t.rod(o+u*.019,o+u*.05,.011,'rim',6,start=False)
    b.count()
    t.count()

def gear(b):
    def wheel(o,axis,r,w,n):
        b.lathe(o,axis,[(-w*.5,r*.699),(-w*.414,r*.9),(-w*.257,r),
                         (w*.257,r),(w*.414,r*.9),(w*.5,r*.699)],'rubber',n)
        b.rod(o+axis*w*.487,o+axis*w*.536,r*.63,'band',n,start=False,end='guard')
        b.lathe(o,axis,[(w*.533,r*.42),(w*.574,r*.42),(w*.636,r*.282)],'rim',10,False,'olive')
    for s in SIDES:
        wheel(V((s*.294,.226,.101)),s*X,.101,.088,16)
        b.rod((s*.187,.163,.258),(s*.259,.226,.101),.02,'rim',8)
        b.rod((s*.187,.163,.261),(s*.232,.203,.159),.031,'ridge',8)
        b.rod((s*.178,.367,.244),(s*.25,.226,.101),.017,'iron',8)
        b.rod((s*.223,.226,.101),(s*.289,.226,.101),.023,'guard',8)
        b.rod((s*.04,-.469,.184),(s*.041,-.523,.074),.014,'guard',7)
    wheel(V((0,-.523,.074)),-X,.074,.067,16)
    b.rod((-.059,-.523,.074),(.059,-.523,.074),.015,'rim',8)
    b.rod((0,-.469,.22),(0,-.469,.149),.036,'iron',8)
    b.rod((0,-.416,.156),(0,-.501,.105),.011,'band',7)
    b.count()

def rotor(r):
    o=V(pivots['Rotor'])
    r.lathe(o,Z,[(-.039,.056),(-.023,.079),(-.014,.079),(.012,.078),(.022,.072)],
            lambda k,i:['iron','rim','band','iron'][k],12,'band','hub',False)
    r.lathe(o,Z,[(.022,.065),(.031,.065),(.045,.052),(.047,.036)],'hub',12,False,'trim',False)
    for i in range(6):
        a=i*pi/3
        v=V((sin(a),cos(a),0))
        u=v.cross(Z)
        def p(x,y,z):return o+u*x+v*y+Z*z
        def block(y,z,w,l,h,tag,side,clip=0):
            r.box(p(0,y,z),(w,l,h),tag,clip,side,axes=(u,v,Z))
        block(.092,0,.058,.075,.034,'hub','band',.009)
        r.rod(p(0,.1,-.019),p(0,.1,.022),.016,'iron',8,end='pewter')
        r.rod(p(0,.119,0),p(0,.19,0),.017,'rim',8,start=False,end=False)
        r.rod(p(-.033,.073,-.029),p(-.034,.164,-.003),.006,'iron',6,start=False)
        r.rod(p(.023,.091,.004),p(.036,.184,.004),.006,'rim',6,start=False)
        block(.197,.001,.077,.082,.027,'guard','iron',.008)
        for k in [-1,1]:
            for span in [.18,.214]:
                fastener(r,p(k*.022,span,.015),Z,.005)
        fastener(r,p(0,.05,.045),Z,.006)
        # Wide constant-chord blades, with a flared root and clipped outer corners.
        blade=[p(x,d,.009-(d-.22)*.009) for x,d in [
            (-.032,.213),(-.046,.265),(-.046,.981),(-.055,1.058),(-.046,1.0739),
            (.032,1.0739),(.046,1.034),(.046,.265),(.034,.213)]]
        r.prism(blade,Z*.014,'blade','tread','side')
        block(.239,.002,.086,.021,.021,'rim','iron')
    r.count()

def chin(b,t,g):
    # Cosmetic game geometry, built around two independent animation pivots.
    o=V(pivots['Turret'])
    b.lathe(o,Z,[(.008,.093),(.026,.106),(.056,.108)],'band',12,'iron','guard',False)
    t.lathe(o,Z,[(-.101,.073),(-.077,.107),(-.022,.119),(.011,.111)],
            lambda k,i:['lower','guard','ridge'][k],12,'iron','band',False)
    for s in SIDES:
        t.box((s*.099,-.886,.166),(.048,.155,.102),'mail',.016,'olive')
        t.rod((s*.12,-.892,.16),(s*.135,-.892,.16),.039,'band',10,start=False,end='trim')
        t.rod((s*.134,-.892,.16),(s*.139,-.892,.16),.02,'iron',8,start=False,end='rim')
    g.rod((-.106,-.892,.16),(.106,-.892,.16),.034,'band',10)
    g.box((0,-.941,.16),(.156,.094,.081),'guard',.012,'iron')
    for s in SIDES:
        g.lathe(V((s*.056,-.978,.16)),-Y,[(0,.031),(.035,.031),(.047,.022),(.124,.022),
                 (.135,.029),(.146,.029),(.15,.024),(.177,.024),(.181,.031),(.198,.031),
                 (.198,.018),(.18,.018)],
                lambda k,i:['iron','rim','tube','iron','edge','band','tube','band','iron','edge','soot'][k],
                10,False,'hole')
        g.box((s*.056,-1.142,.184),(.024,.016,.003),'hole',base=False)
        g.box((s*.08,-1.142,.16),(.003,.016,.022),'hole',base=False)
    t.count()
    g.count()

def design():
    m={name:Mesh(name) for name in pivots if name!=ROOT}
    b=m['Body']
    hull(b)
    sponsons(b)
    engines(b)
    empennage(b,m['TailRotor'])
    gear(b)
    rotor(m['Rotor'])
    chin(b,m['Turret'],m['Gun'])
    b.count()
    say('All nodes',sum(o.tris for o in m.values()))
    return m


def srgb(k):
    k/=255.
    return k/12.92 if k<=.04045 else ((k+.055)/1.055)**2.4
def rgba(h): return (*[srgb(k) for k in bytes.fromhex(h)],1.)
def material(name,base,atlas=None):
    ma=bpy.data.materials.new(name)
    ma.use_nodes=True
    tree=ma.node_tree
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=surf[base][0]
    bs.inputs['Metallic'].default_value=surf[base][1]
    if atlas:
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.image=atlas
        tex.location=(-370,270)
        tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    else:
        bs.inputs['Base Color'].default_value=(*[srgb(k) for k in colors[name][1]],1)
    return ma
def assemble(ms,atlas=None):
    coll=bpy.context.scene.collection
    mats={k:material(k,k,atlas) for k in surf} if atlas else {k:material(k,a) for k,(a,b) in colors.items()}
    obs={}
    for name,org in pivots.items():
        data=None
        if name in ms:
            m=ms[name]
            data=bpy.data.meshes.new(name)
            data.from_pydata([p-V(org) for p in m.v],[],m.faces)
            data.update()
            names={}
            for i,p in enumerate(data.polygons):
                key=colors[m.tags[i]][0] if atlas else m.tags[i]
                if key not in names:
                    names[key]=len(names)
                    data.materials.append(mats[key])
                p.material_index=names[key]
                p.use_smooth=m.soft[i]
            if atlas:
                layer=data.uv_layers.new(name='Atlas')
                for p,coords in zip(data.polygons,m.uv):
                    for idx,pt in zip(p.loop_indices,coords):
                        layer.data[idx].uv=pt
        ob=bpy.data.objects.new(name,data)
        coll.objects.link(ob)
        obs[name]=ob
        if parents[name]:
            ob.parent=obs[parents[name]]
            ob.location=V(org)-V(pivots[parents[name]])
        else: ob.location=org
    bpy.context.view_layer.update()
    return obs

def coverage(obs,res=1300):
    # Orthographic software Z buffer at pixel centres, excluding ground and shadows.
    depth=array.array('f',[-1.])*(res*res)
    tint=bytearray(res*res)
    for ob in obs.values():
        if ob.type!='MESH':continue
        mesh=ob.data
        verts=[((p.x+1.25)*res/2.50,(p.y+1.23)*res/2.50,p.z)
                for p in (ob.matrix_world@v.co for v in mesh.vertices)]
        for tri in mesh.loop_triangles:
            (a,b,c),(d,e,f),(g,h,j)=[verts[i] for i in tri.vertices]
            den=(e-h)*(a-g)+(g-d)*(b-h)
            if abs(den)<1.e-7:continue
            team=mesh.materials[tri.material_index].name in ['tint','TeamColor']
            for y in range(max(0,ceil(min(b,e,h)-.5)),min(res,ceil(max(b,e,h)-.5))):
                t=y+.5-h
                for x in range(max(0,ceil(min(a,d,g)-.5)),min(res,ceil(max(a,d,g)-.5))):
                    s=x+.5-g
                    p=((e-h)*s+(g-d)*t)/den
                    q=((h-b)*s+(a-g)*t)/den
                    if p<0 or q<0 or p+q>1: continue
                    z=p*c+q*f+(1-p-q)*j
                    k=y*res+x
                    if z>depth[k]:
                        depth[k]=z
                        tint[k]=team
    share=sum(tint)*100/sum(x>=0 for x in depth)
    say('Top share',round(share,3),'% at',res)
    return share

def ground():
    bpy.ops.mesh.primitive_plane_add(size=20,location=(0,0,-.00002))
    ob=bpy.context.object
    ma=bpy.data.materials.new('Backdrop')
    ob.data.materials.append(ma)
    ma.use_nodes=True
    tr=ma.node_tree
    def node(name,**opts):
        n=tr.nodes.new('ShaderNode'+name)
        for k,v in opts.items():setattr(n,k,v)
        return n
    def plug(output,n,key):tr.links.new(output,n.inputs[key])
    def op(name,a,b):
        m=node('Math',operation=name)
        for i,s in enumerate((a,b)):
            if isinstance(s,(float,int)):m.inputs[i].default_value=s
            else:plug(s,m,i)
        return m.outputs[0]
    tex=node('TexCoord').outputs['Object']
    def grain(scale,detail):
        n=node('TexNoise')
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.72
        plug(tex,n,0)
        return n.outputs[0]
    gravel=grain(282,2)
    sand=grain(22,6)
    patches=grain(3.5,5)
    v=node('TexVoronoi',feature='DISTANCE_TO_EDGE')
    v.inputs['Scale'].default_value=6.2
    warp=node('VectorMath',operation='SCALE')
    plug(node('TexNoise').outputs['Color'],warp,0)
    warp.inputs['Scale'].default_value=.058
    w=node('VectorMath',operation='ADD')
    plug(tex,w,0)
    plug(warp.outputs[0],w,1)
    plug(w.outputs[0],v,0)
    fissure=op('MULTIPLY',op('LESS_THAN',v.outputs[0],.007),op('LESS_THAN',sand,.477))
    fac=op('ADD',op('MULTIPLY',patches,.50),op('MULTIPLY',sand,.29))
    fac=op('ADD',fac,op('MULTIPLY',gravel,.21))
    fac=op('SUBTRACT',fac,op('MULTIPLY',fissure,.108))
    ramp=node('ValToRGB')
    for el,pos,val in zip(ramp.color_ramp.elements,[.27,.73],['84694c','d3bd9f']):
        el.position=pos
        el.color=rgba(val)
    plug(fac,ramp,0)
    bs=tr.nodes.get('Principled BSDF')
    plug(ramp.outputs[0],bs,'Base Color')
    bs.inputs['Roughness'].default_value=.97
    bump=node('Bump')
    bump.inputs['Strength'].default_value=.29
    bump.inputs['Distance'].default_value=.0014
    plug(fac,bump,'Height')
    plug(bump.outputs[0],bs,'Normal')
    # Scattered chips of hardpan, subdued and close to ground level
    rng=random.Random(52)
    stones=Mesh('Ground chips')
    for i in range(165):
        x=rng.uniform(-1.85,1.85)
        y=rng.uniform(-1.45,1.9)
        r=.002+.013*rng.random()**3
        a=rng.random()*6
        points=[V((x+r*cos(a+t*1.047)*rng.uniform(.65,1.3),
                   y+r*sin(a+t*1.047)*.76,.0003)) for t in range(6)]
        stones.loft([points,[p+Z*r*rng.uniform(.1,.4) for p in inset(points,.69)]],'stone',False,'stone')
    mesh=bpy.data.meshes.new('Stones')
    mesh.from_pydata(stones.v,[],stones.faces)
    chips=bpy.data.objects.new('Sand chips',mesh)
    bpy.context.scene.collection.objects.link(chips)
    mat=bpy.data.materials.new('Clay')
    mat.use_nodes=True
    mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=rgba('80684d')
    chips.data.materials.append(mat)

def previews(ms,quick=False):
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=3 if quick else 12
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=2
    sc.cycles.diffuse_bounces=1
    sc.cycles.glossy_bounces=2
    sc.cycles.sample_clamp_indirect=2.
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.025
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.image_settings.color_depth='8'
    sc.render.film_transparent=False
    sc.view_settings.view_transform='Khronos PBR Neutral'
    sc.view_settings.exposure=0
    sc.world=bpy.data.worlds.new('Open desert')
    sc.world.use_nodes=True
    sky=sc.world.node_tree.nodes.get('Background')
    sky.inputs[0].default_value=(.76,.84,1,1)
    sky.inputs[1].default_value=.52
    light=bpy.data.lights.new('Noon','SUN')
    light.energy=3.12
    light.angle=radians(2.1)
    light.color=(1,.952,.865)
    sun=bpy.data.objects.new('Sun',light)
    sc.collection.objects.link(sun)
    sun.rotation_euler=V((.48,.145,-1)).to_track_quat('-Z','Y').to_euler()
    ground()
    cam=bpy.data.cameras.new('Unit view')
    cam.type='ORTHO'
    eye=bpy.data.objects.new('Unit view',cam)
    sc.collection.objects.link(eye)
    sc.camera=eye
    verts=[v for m in ms.values() for v in m.v]
    for top in (True,False):
        sc.render.resolution_x=(800 if quick else 1280)
        sc.render.resolution_y=(880 if quick else 1408) if top else (720 if quick else 1152)
        el,az=radians(50),radians(-55)
        eye.rotation_euler=(0,0,0) if top else (pi/2-el,0,az)
        inv=eye.rotation_euler.to_matrix().transposed()
        pts=[inv@v for v in verts]
        lo=V([min(q[i] for q in pts) for i in range(3)])
        hi=V([max(q[i] for q in pts) for i in range(3)])
        cam.ortho_scale=max(hi.x-lo.x,hi.y-lo.y)*1.136
        if top: cam.ortho_scale=2.735
        else: cam.ortho_scale=max((hi.x-lo.x),(hi.y-lo.y)/.9)*1.142
        eye.location=inv.transposed()@((lo+hi)*.5+Z*5+V((.023,.006,0)))
        sc.render.filepath=str(HERE/(('draft' if quick else 'preview')+('-top' if top else '')+'.png'))
        bpy.ops.render.render(write_still=True)
        say('Wrote',sc.render.filepath)

# Texture bake. Each polygon is projected in its own minimum-area frame.
# A common shelf packer handles all five moving and static meshes together.
SIZE=2048
PAD=3
class Island:
    def __init__(self,m,i):
        self.m,self.i=m,i
        self.tag=m.tags[i]
        self.points=pts=[m.v[k] for k in m.faces[i]]
        self.n=n=normal(pts)
        best=1.e6
        for a,b in zip(pts,pts[1:]+pts[:1]):
            v=n.cross(b-a).normalized()
            if not v.length:continue
            u=v.cross(n)
            xs=[p.dot(u) for p in pts]
            ys=[p.dot(v) for p in pts]
            w,h=max(xs)-min(xs),max(ys)-min(ys)
            cost=w*h+.0001*(w+h)
            if cost<best:
                if h>w:u,v,w,h=v,-u,h,w
                self.u,self.v,self.w,self.h=u,v,w,h
                best=cost
        self.xy=[(p.dot(self.u),p.dot(self.v)) for p in pts]
        x0=min(x for x,y in self.xy)
        y0=min(y for x,y in self.xy)
        self.xy=[(x-x0,y-y0) for x,y in self.xy]
        self.org=self.u*x0+self.v*y0+n*mean(pts).dot(n)
        # Give usable area to skins, glass and armour, with lower density on hidden faces.
        self.priority=1.14 if self.n.z>.4 else (.68 if self.n.z<-.5 else .94)
        if self.tag in ['pane','plate','mail','sideglass','tint','pod']:self.priority*=1.13
        if self.tag in ['hole','coal','shadow','seal','lower','soot']:self.priority*=.69
    def place(self,density,x,y):
        self.s=density*self.priority
        self.px=x
        self.py=y
        self.width=ceil(self.w*self.s)+2*PAD
        self.height=ceil(self.h*self.s)+2*PAD
        self.uv=[((x+PAD+u*self.s)/SIZE,(y+PAD+v*self.s)/SIZE) for u,v in self.xy]

def layout(ms):
    islands=[]
    for m in ms.values():
        m.uv=[None]*len(m.faces)
        islands.extend(Island(m,i) for i in range(len(m.faces)))
    islands.sort(key=lambda isl:isl.h*isl.priority,reverse=True)
    def fit(s):
        x=y=row=0
        for a in islands:
            if x+ceil(a.w*a.priority*s)+2*PAD>SIZE:
                y+=row
                row=x=0
            a.place(s,x,y)
            x+=a.width
            row=max(a.height,row)
            if y+row>SIZE or x>SIZE:return False
        return True
    lo,hi=10,1100
    while hi-lo>1:
        mid=(hi+lo)//2
        if fit(mid):lo=mid
        else:hi=mid
    assert fit(lo)
    for a in islands:a.m.uv[a.i]=a.uv
    say('UV atlas',len(islands),'islands, nominal texels/tile',lo)
    return islands

def clamp(v):
    return 0. if v<0 else 1. if v>1 else v

def grime_field(a,tree):
    # Sparse short-range occlusion rays. No rotor shadow is baked onto the airframe.
    stride=6
    w,h=a.width//stride+2,a.height//stride+2
    n=a.n
    dirs=[unit(n*.84+a.u*cos(2.4*i)+a.v*sin(2.4*i)) for i in range(9)]
    values=[]
    for j in range(h):
        row=[]
        for i in range(w):
            c=a.org+n*.0015+(a.u*(stride*i-PAD)+a.v*(stride*j-PAD))/a.s
            val=0
            for ray in dirs:
                hit=tree.ray_cast(c,ray,.062)[3]
                if hit is not None: val+=1-hit/.062
            row.append(1.-.034*val)
        values.append(row)
    return values,stride

def paint_island(a,buf,lut,tree,rng):
    tag=a.tag
    family,(cr,cg,cb)=colors[tag]
    nx,ny,nz=a.n
    w,h=a.w,a.h
    scale=a.s
    area=w*h
    center=mean(a.points)
    metal=family=='Metal'
    paint=family in ('Paint','TeamColor')
    galv=tag=='tint'
    glazing=tag in ('pane','sideglass')
    panel=tag in ('plate','mail','cover','tint','guard','trim','ridge','olive','fin','boom','nacelle')
    wide=paint and h>.021 and w>.041
    rivets=panel and h>.039 and w>.07 and abs(nz)+abs(nx)>.7
    blade=tag=='blade' and w>.5
    rubber=tag=='rubber'
    detail=(paint or metal or rubber or glazing) and area>.0002
    sidebolt=tag in ('plate','mail') and abs(nx)>.9 and h>.06
    # Choose a local spacing that puts fasteners at the corners.
    inset=min(.012,h*.16)
    step=max(.002,(w-2*inset)/max(1,round((w-2*inset)/.044)))
    fade=0 if galv else ((max(0,nz)**2)*(.72 if tag=='blade' else 1.))
    base_jitter=rng.uniform(-2.5,2.5) if panel else 0
    cr+=fade*11+base_jitter
    cg+=fade*10+base_jitter
    cb+=fade*13+base_jitter
    # Distances to actual edge lines, not the enclosing rectangles.
    lines=[]
    for (ax,ay),(bx,by) in zip(a.xy,a.xy[1:]+a.xy[:1]):
        dx,dy=bx-ax,by-ay
        length=sqrt(dx*dx+dy*dy)
        if length>1e-6:lines.append((-dy/length,dx/length,(dy*ax-dx*ay)/length))
    occluded=area>.0006 and a.m.name=='Body' and tag not in ('hole','shadow')
    if occluded: ao,stride=grime_field(a,tree)
    if sidebolt:
        ys,zs=zip(*[(p.y,p.z) for p in a.points])
        ya,yb=min(ys)+.014,max(ys)-.014
        za,zb=min(zs)+.014,max(zs)-.014
    # Linear lookup samples also ensure a dark, hue-preserving three-pixel gutter.
    xs=[(ix+.5-PAD)/scale for ix in range(a.width)]
    ux,uy,uz=a.u
    vx,vy,vz=a.v
    ox,oy,oz=a.org
    nnoise=noise.noise
    for iy in range(a.height):
        v=(iy+.5-PAD)/scale
        row=(SIZE*(iy+a.py)+a.px)*4
        sx,sy,sz=ox+v*vx,oy+v*vy,oz+v*vz
        if occluded:
            j=iy//stride
            fy=iy/stride-j
            light=[p+(q-p)*fy for p,q in zip(ao[j],ao[j+1])]
        for ix,u in enumerate(xs):
            idx=row+4*ix
            x,y,z=sx+u*ux,sy+u*uy,sz+u*uz
            r,g,b=cr,cg,cb
            if detail:
                grain=rng.random()-.5
                low=nnoise((x*14+2,y*14,z*14+2))
                mid=nnoise((x*65,y*65+5,z*65))
                fine=nnoise((x*208,y*208,z*208+8))
                d=10*low+9*mid+7*fine+10*grain
                if glazing:
                    # A slightly deeper tint along the lower edge of the windscreen.
                    d=.22*d+90*(z-.475)
                r+=d
                g+=d
                b+=d
                if paint or glazing:
                    edge=min(abs(l*u+m*v+k) for l,m,k in lines)
                    if blade:edge=min(abs(v),abs(h-v),abs(w-u),abs(u))
                    # Soft dark wear, broken by scratches and oxidation.
                    wear=clamp(1-edge/(.0055+.003*mid))**1.4
                    wear*=clamp(.58+fine*.6+mid*.4+grain*.41)
                    if a.m.soft[a.i]:wear*=.21
                    if h<.012:wear*=.42
                    if glazing:wear*=.73
                    r+=(36-r)*wear
                    g+=(32-g)*wear
                    b+=(26-b)*wear
                    if wide:
                        # Stained joints and lines of small countersunk rivets.
                        seam=0.
                        rust=0.
                        if rivets:
                            du=abs((u-inset+step*.5)%step-step*.5)
                            dv=abs(min(v,h-v)-inset)
                            rr=du*du+dv*dv
                            if rr<.000041:
                                rr=sqrt(rr)
                                seam+=.53*clamp((.0045-rr)*510)
                                rust+=.48*clamp((.0063-rr)*350)
                            if not sidebolt and v<h*.5:
                                rust+=clamp(1-du/.0038)*clamp(1-abs(v-inset)/.021)*.29
                        if sidebolt:
                            ubolt=min(abs(y-ya),abs(y-yb))
                            rbolt=min(abs(z-za),abs(z-zb))
                            seam+=.5*clamp(1.7-(ubolt**2+rbolt**2)*40000)
                            run=zb-z
                            if -.005<run<.088:
                                rust+=clamp(1-ubolt/(.007+mid*.003))*clamp(1-run/.078)*.94
                        if tag in ('boom','fin') and w>.1:
                            seam+=clamp(1-abs(u-.026)/.0025)*.51
                        if blade:
                            seam+=.32*clamp(1-min(abs(u-.11),abs(u-w+.08))/.0028)
                            seam+=.19*clamp(1-abs(v-.012)/.002)
                        if tag in ('nacelle','olive','guard','cover','pod') and w>.115:
                            seam+=.36*clamp(1-abs(u-.023)/.0026)
                        rust=clamp(rust*(.9+mid+grain*.5)+wear*max(0,low+.11)*.56)
                        r=(r+(105-r)*rust)*(1-seam)
                        g=(g+(58-g)*rust)*(1-seam)
                        b=(b+(33-b)*rust)*(1-seam)
                # Engine wash and streaks of grease trailing aft of the cover catches.
                ax=abs(x)
                if a.m.name=='Body' and y>-.12 and z>.306 and ax<.37 and y<.73:
                    soot=clamp((y-.259)*6)*clamp((.7-y)*4.1)*clamp((ax-.051)*9)
                    soot=clamp(soot*(.75+.39*mid+.35*low))
                    oil=0.
                    if y<.37 and z>.485:
                        oil=clamp((y+.119)*12)*clamp((.365-y)*7)
                        oil*=clamp(.53+nnoise((x*179,y*10,z*33))*.79+fine*.33)
                    stain=clamp(.72*soot+.52*oil)
                    r+=(22-r)*stain
                    g+=(21-g)*stain
                    b+=(19-b)*stain
                if z<.345 and (paint or metal or rubber):
                    dust=clamp((.315-z)*2.15)*(.56+.38*mid+.41*low+.26*grain)
                    if rubber:dust*=.77
                    r+=(158-r)*dust
                    g+=(132-g)*dust
                    b+=(94-b)*dust
                    if rubber and abs(nx)<.25:
                        tread=abs((x+.0045)%.009-.0045)
                        if tread<.0011:r*=.7;g*=.7;b*=.7
            if occluded:
                i=ix//stride
                mul=light[i]+(light[i+1]-light[i])*(ix/stride-i)
                r*=mul
                g*=mul
                b*=mul
            buf[idx]=lut[int(r)+256]
            buf[idx+1]=lut[int(g)+256]
            buf[idx+2]=lut[int(b)+256]

def bake(ms):
    islands=layout(ms)
    begin=time.monotonic()
    rng=random.Random(9654)
    # Byte image buffers store the encoded channel values. Probe this Blender
    # build with a neutral midtone to avoid applying the transfer curve twice.
    probe=bpy.data.images.new('sRGB test',width=8,height=8,alpha=False,float_buffer=False)
    probe.colorspace_settings.name='sRGB'
    probe.pixels.foreach_set(array.array('f',[.5,.5,.5,1.])*64)
    probe.update()
    probe.file_format='JPEG'
    probe.filepath_raw=str(HERE/'albedo-probe.jpg')
    probe.save(quality=95)
    bpy.data.images.remove(probe)
    probe=bpy.data.images.load(str(HERE/'albedo-probe.jpg'))
    probe.colorspace_settings.name='Non-Color'
    test=probe.pixels[0]
    say('Encoded midtone',test)
    bpy.data.images.remove(probe)
    (HERE/'albedo-probe.jpg').unlink(missing_ok=True)
    encode=srgb if test>.62 else lambda x:x/255
    lut=[encode(min(255,max(0,k))) for k in range(-256,512)]
    px=array.array('f',[encode(62),encode(63),encode(50),1.0])*(SIZE*SIZE)
    tree=BVHTree.FromPolygons(ms['Body'].v,ms['Body'].faces)
    for i,a in enumerate(islands):
        paint_island(a,px,lut,tree,rng)
        if i in [10,100,500,1500,3000]:say('Baked through face',i,'in',round(time.monotonic()-begin,2),'s')
    img=bpy.data.images.new('Olive steel',width=SIZE,height=SIZE,alpha=False,float_buffer=False)
    img.colorspace_settings.name='sRGB'
    img.pixels.foreach_set(px)
    img.update()
    img.file_format='JPEG'
    img.filepath_raw=str(HERE/'baked-olive.jpg')
    img.save(quality=88)
    bpy.data.images.remove(img)
    image=bpy.data.images.load(str(HERE/'baked-olive.jpg'))
    image.pack()
    say('Baked 2048² albedo in',round(time.monotonic()-begin,2),'s')
    return image

def share_texture():
    # Blender can emit a separate identical texture record per material.
    # Collapse those records, leaving geometry, accessors and JPEG bytes intact.
    path=pathlib.Path(GLB)
    raw=path.read_bytes()
    size=struct.unpack_from('<I',raw,12)[0]
    obj=json.loads(raw[20:20+size])
    textures=obj['textures']
    if len(textures)==1: return
    assert all(t==textures[0] for t in textures)
    for mat in obj['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
    obj['textures']=textures[:1]
    data=json.dumps(obj,separators=(',',':')).encode('utf-8')
    data+=b' '*(-len(data)%4)
    binary=raw[20+size:]
    header=struct.pack('<4sIII4s',b'glTF',2,20+len(data)+len(binary),len(data),b'JSON')
    path.write_bytes(header+data+binary)

def export():
    bpy.ops.export_scene.gltf(filepath=GLB,export_format='GLB',export_yup=True,
        export_apply=True,export_materials='EXPORT',export_keep_originals=False,
        export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
        export_texcoords=True,export_normals=True,export_animations=False,
        export_cameras=False,export_lights=False,export_extras=False)
    share_texture()
    say('Exported',GLB,os.path.getsize(GLB),'bytes')

def make():
    wipe()
    ms=design()
    if '--draft' in ARGS or '--stats' in ARGS:
        obs=assemble(ms)
        coverage(obs)
        say('Bounding box',bounds([p for m in ms.values() for p in m.v]))
        if '--draft' in ARGS: previews(ms,True)
        return
    atlas=bake(ms)
    obs=assemble(ms,atlas)
    export()
    (HERE/'baked-olive.jpg').unlink(missing_ok=True)
    if '--asset-only' not in ARGS:
        previews(ms)

def triple(pt):
    return '('+', '.join('%.4f'%(0 if abs(v)<.00005 else v) for v in pt)+')'
def bounds(points):
    return (V([min(p[i] for p in points) for i in range(3)]),
            V([max(p[i] for p in points) for i in range(3)]))
def inspect_glb():
    raw=pathlib.Path(GLB).read_bytes()
    magic,version,length,js,kind=struct.unpack_from('<4sIII4s',raw)
    assert magic==b'glTF' and version==2 and length==len(raw) and kind==b'JSON'
    doc=json.loads(raw[20:20+js])
    assert raw[24+js:28+js]==b'BIN\x00'
    assert 'uri' not in doc['buffers'][0]
    assert len(doc['images'])==len(doc['textures'])==1
    assert doc['textures'][0]['source']==0
    assert not doc.get('extensions',{}).get('KHR_lights_punctual')
    assert not any(doc.get(k) for k in ('animations','cameras','skins'))
    embedded=doc['images'][0]
    say('Image record',embedded)
    assert 'uri' not in embedded and 'bufferView' in embedded
    assert embedded['mimeType']=='image/jpeg'
    view=doc['bufferViews'][embedded['bufferView']]
    offset=28+js+view.get('byteOffset',0)
    assert raw[offset:offset+2]==b'\xff\xd8'
    assert {a['name'] for a in doc['materials']}==set(surf)
    assert {a['name'] for a in doc['nodes']}==set(parents)
    assert len(doc['nodes'])==6 and len(doc['meshes'])==5
    assert all(a['pbrMetallicRoughness']['baseColorTexture']['index']==0 for a in doc['materials'])
    assert all('TEXCOORD_0' in p['attributes'] and 'TEXCOORD_1' not in p['attributes']
               for m in doc['meshes'] for p in m['primitives'])
    count=sum(doc['accessors'][p['indices']]['count']//3
              for m in doc['meshes'] for p in m['primitives'])
    say('File size',len(raw),'bytes,',count,'indexed triangles')
    say('Materials',[m['name'] for m in doc['materials']])
    assert length<4000000 and 7000<=count<=10000
    return length,count,view['byteLength'],embedded['bufferView']

def check(render=False):
    wipe()
    size,indices,jpeg,view=inspect_glb()
    bpy.ops.import_scene.gltf(filepath=GLB,import_pack_images=True)
    bpy.context.view_layer.update()
    obs={o.name:o for o in bpy.context.scene.objects}
    assert set(obs)==set(parents)
    assert obs[ROOT].type=='EMPTY'
    mats={slot.name for ob in obs.values() for slot in ob.material_slots}
    say('Imported materials',sorted(mats))
    assert mats==set(surf)
    assert any(list(i.size)==[2048,2048] for i in bpy.data.images)
    rows=[]
    points={}
    total=0
    for name in parents:
        ob=obs[name]
        parent=ob.parent.name if ob.parent else None
        org=ob.matrix_world.translation
        count=0
        if ob.type=='MESH':
            me=ob.data
            count=len(me.loop_triangles)
            total+=count
            points[name]=[ob.matrix_world@v.co for v in me.vertices]
            assert len(me.uv_layers)==1
        say('Node',name,'parent',parent,'triangles',count,'origin',triple(org),
            'parent offset',triple(ob.location))
        assert parents[name]==parent and (org-V(pivots[name])).length<.0001
        assert all(abs(ob.matrix_basis[r][c]-float(r==c))<.00002 for r in range(3) for c in range(3))
        axis={'Rotor':'Z','TailRotor':'X','Turret':'Z','Gun':'X'}.get(name,'—')
        rows.append('| '+name+' | '+(parent or '—')+' | '+format(count,',')+
                    ' | '+triple(org)+' | '+triple(ob.location)+' | '+axis+' |')
    lo,hi=bounds([p for group in points.values() for p in group])
    dims=hi-lo
    span=bounds(points['Body'])
    span=span[1].x-span[0].x
    rotor=2*max(sqrt(p.x**2+p.y**2) for p in points['Rotor'])
    width=2*max(abs(p.x) for p in points['Body'] if -.17<p.y<.06 and .2<p.z<.45)
    say('Overall triangles',total,'Blender bounding box',triple(lo),triple(hi),'size',triple(dims))
    say('Main disc %.5f, body span %.5f, over side armour %.5f'%(rotor,span,width))
    assert total==indices
    assert -.00001<=lo.z<.001
    for value,expected in [(rotor,2.15),(span,.75),(width,.75),(dims.y,2.4),(hi.z,.75)]:
        assert abs(value-expected)<.03,(value,expected)
    share=coverage(obs,1700)
    assert 8<=share<=12
    notes=f"""# Soviet Heavy Gunship

Blender 5.3.1 · 1 tile per unit · binary glTF 2.0

The length runs from the forward ends of the barrels to the aft tips of the twin fins. The width includes all six blades at rest, with one pointing aft along the boom. The wheels touch the ground at Z = 0.

A fresh Blender import confirmed the dimensions and node hierarchy. The imported triangle count matches the GLB index buffers.

| Measurement | Result |
| --- | --- |
| Total triangles | {total:,} |
| File size | {size:,} bytes ({size/1000000:.3f} MB) |
| Blender minimum XYZ | {triple(lo)} |
| Blender maximum XYZ | {triple(hi)} |
| Width × length × height | {dims.x:.4f} × {dims.y:.4f} × {dims.z:.4f} tiles |
| lengthTiles | 2.4 |
| Main rotor swept diameter | {rotor:.4f} tiles |
| Width across sponsons | {width:.4f} tiles |
| Visible TeamColor area from above | {share:.2f}% |

## Rig

World positions and parent offsets below use Blender coordinates. The root empty sits on the ground under the main mast. The nose points along −Y. In the exported file, (x, y, z) becomes (x, z, −y), the nose faces +Z and the vertical spin axes become Y. Starboard is −X for a crew facing Blender −Y. Every local rest rotation is zero and every scale is one.

| Object | Parent | Triangles | World origin | Local offset | Axis |
| --- | --- | ---: | --- | --- | --- |
"""+'\n'.join(rows)+f"""

Body includes all fixed parts. Rotor carries the hub and six blades. TailRotor carries four blades. Gun inherits the chin swivel and pitches on its own lateral axis.

## Surfaces

Paint, Dark, Metal, Glass and TeamColor share one UV layout and a single 2,048 × 2,048 sRGB base-colour JPEG at quality 88. The JPEG occupies {jpeg:,} bytes in bufferView {view}. All five materials reference texture 0. The GLB contains no image URI. The script bakes the painted detail directly into the UV islands, including short-range occlusion, sun fade, seams, fasteners, wear, rust, soot, oil and dust. Each material uses a constant roughness. No optional roughness map was used.

A 1,700 × 1,700 orthographic depth test of the imported triangles counts the nearest visible material at each aircraft pixel. The calculation includes both rotors and excludes terrain and shadows. The neutral grey tint material covers the two sponson tops, both filter lids and the two tail fins.

## Rebuild and checks

Run `/opt/homebrew/bin/blender -b --factory-startup --python build.py` in this folder. The ground, sun and orthographic camera are created only for the PNGs. The GLB has no cameras, lights or animation. For the independent import test, run the same command with ` -- --check` appended.

## Scope

The approved aircraft supplied the paint swatches, surface bake and preview lighting. The airframe and moving parts use new geometry. This exterior game model uses opaque dark glazing and omits the cabin interior. The fine rivet rows and panel wear are baked. The larger fasteners, hinges and grab handles use geometry. The texture bake succeeded and all required export checks passed.
"""
    (HERE/'NOTES.md').write_text(notes,encoding='utf-8')
    say('Re-import checks passed')
    if render:
        proxies={}
        for name,coords in points.items():
            proxies[name]=Mesh(name)
            proxies[name].v=coords
        previews(proxies)

if __name__=='__main__':
    if '--check' in ARGS:check('--render' in ARGS)
    else:make()
