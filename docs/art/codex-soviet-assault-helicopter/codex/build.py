"""Soviet Assault Helicopter. Blender 5.3.1, no external libraries or assets.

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
GLB = str(HERE / 'assault-helicopter.glb')
ARGS = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
ROOT = 'SovietAssaultHelicopter'
# Coordinates used for construction are global, even for the child of the swivel.
pivots = {ROOT:(0,0,0), 'Body':(0,0,0), 'Rotor':(0,0,.611),
          'TailRotor':(-.063,1.2362,.466), 'Turret':(0,-.673,.173),
          'Gun':(0,-.705,.147)}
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
                self.face([a[i],a[j],b[j],b[i]],tag(k,i) if callable(tag) else tag,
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

def hull(b):
    # Deep, chamfered keel. The upper shell carries a single wide crew station.
    b.loft([section(*st) for st in [
        (-.787,.084,.219,.309,.022,.018),(-.746,.146,.194,.326,.032,.025),
        (-.662,.183,.178,.339,.047,.026),(-.527,.201,.154,.34,.051,.027),
        (-.335,.208,.137,.345,.054,.024),(-.165,.21,.128,.391,.05,.035),
        (.165,.207,.13,.402,.047,.038),(.309,.178,.166,.394,.045,.042),
        (.43,.114,.202,.376,.033,.03),(.495,.084,.232,.353,.024,.023)]],
        lambda k,i: ('lower' if i in (0,1,7) else 'olive'),'side','side')
    # Flat planes of the cab. Outer forward corners break back at the quarter lights.
    for s in [-1,1]:
        a=V((0,-.684,.332)); d=V((0,-.497,.476))
        f=V((s*.146,-.684,.332)); g=V((s*.141,-.497,.476))
        h=V((s*.191,-.598,.332)); j=V((s*.169,-.458,.476))
        k=V((s*.202,-.296,.333)); l=V((s*.168,-.299,.476))
        b.sheet([a,f,g,d],'guard',-Y+Z)
        b.sheet([f,h,j,g],'olive',s*X-Y)
        b.sheet([h,k,l,j],'olive',s*X)
        b.sheet([k,(s*.197,-.145,.353),(s*.148,-.186,.456),l],'olive',s*X)
        b.sheet([l,(s*.148,-.186,.456),(0,-.186,.456),(0,-.299,.476)],'ridge',Z)
        b.sheet([d,g,j,l,(0,-.299,.476)],'olive',Z)
        n=unit((0,-.144,.187))
        patch(b,[a+X*s*.005,f,g,d+X*s*.005],n,'pane',depth=.004,scale=.902)
        patch(b,[f,h,j,g],(.82*s,-.55,.47),'sideglass',depth=.0025,scale=.855)
        patch(b,[h,k,l,j],(s,-.03,.205),'sideglass',depth=.004,scale=.884)
        b.beam(g+Z*.004,f+Z*.003,.012,.012,'ridge')
        b.beam(j+Z*.002,h,.012,.012,'ridge')
        b.beam(j,k.lerp(h,.66)+s*X*.003,.009,.008,'guard',Y)
        # Roof inspection hatches, hinge and pull loop
        b.box((s*.078,-.392,.482),(.131,.15,.012),'mail',.014,'lower',False)
        b.box((s*.079,-.319,.49),(.066,.011,.01),'iron')
        b.box((s*.118,-.408,.49),(.008,.046,.01),'band')
        # Nose cheek pads and elevated coaming
        b.beam((s*.005,-.685,.336),(s*.148,-.685,.336),.012,.014,'ridge')
        b.beam((s*.006,-.496,.48),(s*.15,-.496,.48),.015,.013,'trim')
        b.beam((s*.192,-.599,.336),(s*.205,-.294,.336),.016,.016,'trim')
        b.prism([(s*x,y,z) for x,y,z in [
            (.01,-.77,.322),(.086,-.77,.322),(.141,-.718,.334),
            (.14,-.694,.338),(.01,-.694,.338)]],Z*.01,'cover','side',False)
        # Spaced, bolted protection. The cabin door is solid below the glass.
        for y,x,z,span,h,tag in [
            (-.574,.206,.264,.112,.098,'plate'),(-.425,.216,.255,.169,.124,'mail'),
            (-.255,.222,.257,.151,.15,'plate'),(-.087,.221,.219,.155,.101,'mail'),
            (.078,.22,.22,.149,.1,'plate'),(.205,.211,.257,.093,.133,'mail')]:
            sideplate(b,s,x,y,z,span,h,.012,.029,tag)
            if y<-.16:
                for dy in [-1,1]:
                    fastener(b,(s*x,y+dy*(span*.5-.014),z+h*.5-.014),X*s)
        for y in [-.492,-.354]:
            b.rod((s*.217,y,.299),(s*.217,y+.032,.299),.006,'iron',6)
        # Boarding step and lower folding rung
        for y in [-.478,-.365]:
            b.beam((s*.197,y,.208),(s*.232,y,.116),.009,.01,'iron',X)
        for x,z in [(.218,.159),(.231,.118)]:
            b.box((s*x,-.421,z),(.019,.129,.009),'rim')
        b.box((s*.22,-.421,.25),(.011,.051,.011),'iron')
        # Sponson seams and the louvred access panel aft of the door
        b.box((s*.199,-.235,.372),(.019,.091,.053),'coal')
        for i in range(5):
            b.box((s*.21,-.269+.017*i,.373),(.012,.009,.051),'trim')
    b.beam((0,-.686,.338),(0,-.495,.483),.014,.014,'ridge')
    b.box((0,-.785,.27),(.106,.014,.05),'guard',.006,'lower')
    b.rod((.062,-.759,.263),(.062,-.794,.263),.025,'iron',12,end='rim')
    b.rod((.062,-.793,.263),(.062,-.797,.263),.019,'rim',12,end='lamp')
    b.box((-.045,-.793,.268),(.049,.011,.019),'band')
    b.box((-.045,-.8,.268),(.037,.005,.012),'lens')
    b.box((0,.002,.423),(.183,.487,.1),'ridge',.04,'olive')
    b.count()

def engines(b):
    for s in [-1,1]:
        x=.125*s
        # Two discrete power eggs, tucked into the roof just aft of the crew hatches.
        b.loft([section(y,w,z1,z2,c,d,x) for y,w,z1,z2,c,d in [
            (-.218,.081,.366,.497,.017,.015),(-.055,.091,.369,.508,.021,.022),
            (.076,.091,.375,.504,.023,.026),(.223,.083,.365,.49,.019,.025),
            (.28,.071,.377,.465,.018,.02),(.314,.059,.389,.456,.012,.015)]],
            'nacelle','lower','soot')
        # Dust collector with a boxed lip, inset dark baffles and removable grey lid.
        b.box((x,-.153,.468),(.181,.201,.117),'olive',.013,'ridge')
        b.box((x,-.251,.482),(.162,.018,.077),'seal')
        b.box((x,-.261,.484),(.149,.009,.062),'shadow')
        for i in range(8):
            b.box((x+(i-3.5)*.018,-.267,.484),(.007,.012,.064),'trim')
        b.box((x,-.155,.528),(.183,.2,.012),'seal',.012)
        b.box((x,-.156,.537),(.174,.193,.012),'tint',.012,'trim',False)
        for y in (-.214,-.099):
            b.box((x+s*.089,y,.514),(.012,.024,.036),'iron')
        # Top intake ribs and a narrow service spine
        b.box((x,.021,.507),(.115,.134,.014),'cover',.009,'side',False)
        b.box((x,.15,.496),(.114,.103,.012),'seal',.008,'side',False)
        b.box((x,.15,.504),(.099,.092,.007),'shadow',0,'coal',False)
        for i in range(7):
            b.box((x,.112+i*.013,.51),(.103,.006,.012),'ridge',base=False)
        for y,z in [(-.042,.51),(.092,.501),(.212,.491)]:
            b.box((x,y,z),(.132,.009,.014),'rim',base=False)
        b.box((s*.212,.045,.429),(.018,.164,.075),'guard')
        sideplate(b,s,.224,.045,.43,.15,.061,.006,.006,'plate')
        # The swept exhaust follows a bent centreline, including a recessed black interior.
        centers=[V((s*q,y,z)) for q,y,z in [(.126,.272,.427),(.139,.327,.424),
                   (.167,.364,.409),(.208,.393,.382),(.223,.403,.371)]]
        directions=[Y,unit((s*.5,1,-.24)),unit((s*.83,.86,-.42)),
                    unit((s,.69,-.67)),unit((s,.69,-.67))]
        def ring(c,d,r):
            u=d.cross(Z).normalized()
            v=d.cross(u)
            return [c+r*(u*cos(i*pi/6)+v*sin(i*pi/6)) for i in range(12)]
        rr=[ring(a,d,r) for a,d,r in zip(centers,directions,[.054,.055,.053,.051,.054])]
        rr+= [ring(centers[-1],directions[-1],.044),
              ring(centers[-1]-.057*directions[-1],directions[-1],.042)]
        b.loft(rr,lambda k,i:['band','exhaust','exhaust','edge','iron','soot'][k],False,'hole',True)
        b.rod(centers[0],centers[0]+Y*.026,.058,'rim',12,start=False)
    # Fixed gearbox and short shrouded mast
    b.lathe((0,0,.465),Z,[(0,.089),(.048,.084),(.067,.063),(.073,.063)],'olive',12,False,'iron',False)
    b.lathe((0,0,.537),Z,[(0,.052),(.012,.052),(.017,.036),(.061,.032)],'iron',12,False)
    b.rod((0,0,.556),(0,0,.566),.055,'rim',12)
    b.count()

def stores(b):
    # Broad continuous wing, with exposed metal at the leading edge and hinge line.
    for s in [-1,1]:
        def wing_pt(t,c):
            return V((s*(.171+t*.305),-.213+t*.106+c*(.304-.08*t),.367-.041*t-.008*c))
        def plank(t0,t1,f0,f1,d,z,top,side):
            pts=[wing_pt(i,j)+Z*z for i,j in [(t0,f0),(t1,f0),(t1,f1),(t0,f1)]]
            b.prism(pts,Z*d,top,side,'side')
        plank(0,1,0,1,.046,0,'olive','side')
        plank(.09,1,.01,.105,.018,.002,'trim','lower')
        plank(.16,.945,.119,.825,.01,.005,'tint','seal')
        plank(.205,.958,.851,.99,.012,.004,'ridge','lower')
        plank(.948,1.013,.03,.98,.055,.008,'trim','side')
        for t in (.24,.84):
            p=wing_pt(t,.84)
            b.box(p+Z*.005,(.019,.028,.012),'iron',base=False)
        for j,x in enumerate([s*.283,s*.412]):
            y=-.297+j*.045
            z=.206-.018*j
            b.box((x,y+.228,z+.085),(.047,.213,.066),'side',.01,'lower')
            b.box((x,y+.212,z+.056),(.067,.241,.021),'trim',.009,'side')
            # Recessed, unlit sockets on the front plate keep the silhouette round.
            org=V((x,y,z))
            profile=[(0,.055),(.012,.061),(.034,.061),(.041,.058),(.321,.058),
                     (.33,.059),(.366,.059),(.38,.051)]
            b.lathe(org,Y,profile,lambda k,i:['rim','band','edge','pod','rim','band','iron'][k],
                    16,'rim','soot')
            for f in (.082,.283):
                b.rod(org+Y*f,org+Y*(f+.014),.0605,'guard',12, start=False,end=False)
            for row,count in enumerate([1,6,12]):
                for a in range(count):
                    theta=a*2*pi/count
                    pos=org+V((cos(theta)*row*.02,-.0018,sin(theta)*row*.02))
                    # Dark inset graphic with a short chamfer
                    b.lathe(pos,Y,[(0,.0091),(.00165,.0077)],'tube',7,False,'hole',False)
    b.count()

def empennage(b,t):
    b.loft([section(*st) for st in [
        (.306,.141,.19,.39,.042,.038),(.465,.105,.213,.373,.031,.031),
        (.59,.081,.233,.363,.019,.022),(.765,.064,.253,.356,.016,.019),
        (.952,.051,.271,.351,.014,.016),(1.132,.04,.286,.35,.011,.013),
        (1.242,.029,.302,.352,.01,.011)]],'boom','side','lower')
    b.beam((0,.424,.372),(0,1.161,.351),.044,.018,'ridge')
    for y,w,bt,tp in [(.51,.101,.217,.375),(.785,.066,.253,.36),(1.11,.046,.28,.355)]:
        b.loft([section(i,w,bt,tp,.017,.017) for i in [y,y+.012]],'trim','side','side')
    # A swept single fin. The side band wraps across the leading and trailing edges.
    def foil(z,a,c,r):
        return [(x,y,z) for x,y in [(0,a),(.88*r,a+.024),(r,a+.051),
                      (r*.31,c),(-r*.31,c),(-r,a+.051),(-.88*r,a+.024)]]
    b.loft([foil(*st) for st in [
        (.301,1.037,1.234,.031),(.393,1.106,1.274,.027),(.499,1.19,1.321,.023),
        (.551,1.23,1.344,.02),(.586,1.258,1.355,.018)]],
        lambda k,i:['fin','fin','tint','trim'][k],'side','ridge')
    b.prism([(.012,y,z) for y,z in [(1.1,.307),(1.236,.324),(1.257,.201),(1.207,.203)]],
            X*.024,'olive','lower')
    b.rod((0,1.223,.231),(0,1.31,.172),.007,'iron',6)
    for s in [-1,1]:
        def tailplane(x,y,z): return (s*x,y,z)
        b.prism([tailplane(*p) for p in [
            (.022,.784,.31),(.205,.869,.335),(.226,.897,.338),(.226,.971,.338),
            (.022,.966,.31)]],Z*.022,'guard','lower','olive')
        b.prism([tailplane(*p) for p in [(.052,.925,.317),(.21,.943,.34),
            (.21,.967,.34),(.052,.96,.317)]],Z*.009,'trim','side',False)
        b.box((s*.221,.925,.329),(.014,.103,.037),'ridge',.006,'side')
        b.rod((s*.083,.375,.344),(s*.105,.661,.381),.0038,'iron',6,.0015)
        b.rod((s*.154,.204,.344),(s*.254,.351,.521),.0032,'band',5,.0013)
    # Starboard is -X when seated facing -Y. Shaft and hub are coaxial.
    org=V(pivots[t.name])
    b.rod((.032,1.2362,.466),org+X*.004,.021,'iron',10,.014)
    b.rod((.032,1.2362,.466),(-.033,1.2362,.466),.034,'olive',10,.029)
    t.lathe(org,-X,[(-.009,.021),(.009,.021),(.016,.013)],'rim',10,'iron','band')
    for i in range(3):
        ang=radians(-15+120*i)
        u=Y*cos(ang)+Z*sin(ang)
        v=-Y*sin(ang)+Z*cos(ang)
        pts=[org+u*a+v*c-X*.003 for a,c in [
            (.01,-.008),(.043,-.017),(.148,-.02),(.151,.012),(.047,.015),(.01,.008)]]
        t.prism(pts,-X*.006,'blade','lower','blade')
        t.rod(org+u*.01,org+u*.043,.009,'iron',6)
    b.count()
    t.count()

def gear(b):
    for s in [-1,1]:
        # Broad tyres with a recessed centre and flat transition onto the ground.
        for main in [True,False]:
            x,y,r,w=(.241,.222,.078,.057) if main else (.033,-.446,.052,.037)
            org=V((s*x,y,r))
            n=16 if main else 12
            b.lathe(org,X*s,[(-.5*w,.71*r),(-.35*w,r),(.35*w,r),(.5*w,.71*r)],
                    'rubber',n,'rubber','rubber')
            b.rod(org+s*X*(.47*w),org+s*X*(.54*w),r*.56,'band',n,start=False,end='trim')
            b.rod(org+s*X*(.535*w),org+s*X*(.625*w),r*.31,'olive',8,start=False,end='rim')
        b.rod((s*.139,.156,.229),(s*.219,.222,.078),.019,'iron',8)
        b.rod((s*.137,.156,.232),(s*.191,.199,.133),.025,'ridge',8)
        b.rod((s*.171,.309,.205),(s*.217,.222,.078),.012,'lower',7)
        b.rod((s*.196,.222,.078),(s*.24,.222,.078),.018,'iron',8)
    b.rod((-.04,-.446,.052),(.04,-.446,.052),.013,'iron',8)
    b.rod((0,-.42,.172),(0,-.446,.052),.015,'rim',8)
    b.rod((0,-.417,.173),(0,-.435,.11),.023,'guard',8)
    b.rod((0,-.323,.158),(0,-.443,.07),.009,'iron',6)
    b.count()

def rotors(r):
    org=V(pivots['Rotor'])
    r.lathe(org,Z,[(-.034,.043),(-.023,.059),(-.012,.059),(.012,.061),
                   (.019,.061),(.024,.051)],lambda k,i:['iron','rim','band','rim','iron'][k],15)
    r.lathe(org,Z,[(.023,.048),(.032,.045),(.039,.032)],'guard',10,False,'trim',False)
    for i in range(5):
        theta=radians(i*72)
        v=V((sin(theta),cos(theta),0))
        u=V((cos(theta),-sin(theta),0))
        def rp(x,y,z): return org+u*x+v*y+Z*z
        # Broad root cuffs, an exposed hinge, and a clipped, slightly swept blade tip.
        r.box(rp(0,.075,0),(.045,.067,.027),'iron',.005,'band',axes=(u,v,Z))
        r.rod(rp(0,.088,0),rp(0,.162,0),.014,'rim',8)
        r.rod(rp(0,.069,-.018),rp(0,.069,.018),.013,'hub',8,end='pewter')
        r.rod(rp(.017,.079,-.006),rp(.037,.152,.003),.005,'iron',6)
        r.rod(rp(-.028,.048,-.041),rp(-.02,.125,-.002),.0045,'rim',6)
        r.box(rp(0,.168,0),(.063,.068,.022),'guard',.007,'iron',axes=(u,v,Z))
        blade=[rp(x,y,z) for x,y,z in [
            (-.028,.181,.007),(-.038,.235,.007),(-.038,.873,.004),
            (-.054,.963,.003),(-.047,.973,.003),(.021,.974,.003),
            (.037,.902,.004),(.037,.231,.007),(.028,.181,.007)]]
        r.prism(blade,Z*.011,'blade','tread','side')
        r.box(rp(0,.205,.003),(.074,.019,.017),'rim',axes=(u,v,Z))
        for v0 in (.152,.184):
            fastener(r,rp(-.017,v0,.011),Z,.004)
            fastener(r,rp(.017,v0,.011),Z,.004)
    r.count()

def chin(b,t,g):
    o=V(pivots['Turret'])
    b.rod(o+Z*.02,o+Z*.053,.068,'band',12)
    t.lathe(o,Z,[(-.068,.039),(-.047,.057),(.007,.062),(.026,.054)],
            'guard',10,'iron','side',False)
    for s in [-1,1]:
        t.box((s*.041,-.696,.149),(.023,.082,.062),'ridge',.008,'olive')
        t.rod((s*.048,-.705,.147),(s*.058,-.705,.147),.019,'iron',8,end='rim')
    g.rod((-.042,-.705,.147),(.042,-.705,.147),.018,'band',8)
    g.box((0,-.714,.147),(.037,.074,.033),'iron',.005,'band')
    g.lathe(V(pivots['Gun']),-Y,[(.035,.014),(.06,.014),(.061,.009),(.09,.009),
                              (.092,.011),(.107,.011)],'tube',8,False,'hole')
    t.count()
    g.count()

def design():
    m={name:Mesh(name) for name in pivots if name!=ROOT}
    b=m['Body']
    hull(b)
    engines(b)
    stores(b)
    empennage(b,m['TailRotor'])
    gear(b)
    rotors(m['Rotor'])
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
        verts=[((p.x+1.09)*res/2.25,(p.y+.829)*res/2.25,p.z)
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
    sc.cycles.samples=4 if quick else 6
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
        el,az=radians(50),radians(-52)
        eye.rotation_euler=(0,0,0) if top else (pi/2-el,0,az)
        inv=eye.rotation_euler.to_matrix().transposed()
        pts=[inv@v for v in verts]
        lo=V([min(q[i] for q in pts) for i in range(3)])
        hi=V([max(q[i] for q in pts) for i in range(3)])
        cam.ortho_scale=max(hi.x-lo.x,hi.y-lo.y)*1.136
        if top: cam.ortho_scale=2.49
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
                    d=.22*d+95*(z-.39)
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
                if a.m.name=='Body' and y>-.09 and z>.289 and ax<.295 and y<.65:
                    soot=clamp((y-.176)*6)*clamp((.622-y)*4.1)*clamp((ax-.025)*10)
                    soot=clamp(soot*(.75+.39*mid+.35*low))
                    oil=0.
                    if y<.32 and z>.405:
                        oil=clamp((y+.05)*15)*clamp((.29-y)*7)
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

def export():
    bpy.ops.export_scene.gltf(filepath=GLB,export_format='GLB',export_yup=True,
        export_apply=True,export_materials='EXPORT',export_keep_originals=False,
        export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
        export_texcoords=True,export_normals=True,export_animations=False,
        export_cameras=False,export_lights=False,export_extras=False)
    say('Exported',GLB,os.path.getsize(GLB),'bytes')

def make():
    wipe()
    ms=design()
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
    assert len(doc['images'])==1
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
    assert all('baseColorTexture' in a['pbrMetallicRoughness'] for a in doc['materials'])
    assert all('TEXCOORD_0' in p['attributes'] and 'TEXCOORD_1' not in p['attributes']
               for m in doc['meshes'] for p in m['primitives'])
    count=sum(doc['accessors'][p['indices']]['count']//3
              for m in doc['meshes'] for p in m['primitives'])
    say('File size',len(raw),'bytes,',count,'indexed triangles')
    say('Materials',[m['name'] for m in doc['materials']])
    assert length<4000000 and 6000<=count<=10000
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
    width=2*max(abs(p.x) for p in points['Body'] if -.33<p.y<-.22 and .207<p.z<.325 and abs(p.x)<.23)
    say('Overall triangles',total,'Blender bounding box',triple(lo),triple(hi),'size',triple(dims))
    say('Main disc %.5f, stub wings %.5f, armoured cab %.5f'%(rotor,span,width))
    assert total==indices
    assert -.00001<=lo.z<.001
    for value,expected in [(rotor,1.95),(span,.95),(width,.45),(dims.y,2.2),(hi.z,.65)]:
        assert abs(value-expected)<.03,(value,expected)
    share=coverage(obs,1700)
    assert 8<=share<=12
    notes=f"""# Soviet Assault Helicopter

Blender 5.3.1 · 1 tile per unit · binary glTF 2.0

The exported model was imported into an empty scene. The triangle count was checked against the GLB index buffers. The dimensions include the blades in their rest position.

| Measurement | Result |
| --- | --- |
| Total triangles | {total:,} |
| File size | {size:,} bytes ({size/1000000:.3f} MB) |
| Blender minimum XYZ | {triple(lo)} |
| Blender maximum XYZ | {triple(hi)} |
| Width × length × height | {dims.x:.4f} × {dims.y:.4f} × {dims.z:.4f} tiles |
| Nominal lengthTiles | 2.2 |
| Main rotor swept diameter | {rotor:.4f} tiles |
| Stub wing span including pods | {span:.4f} tiles |
| Armoured cab width | {width:.4f} tiles |
| Visible TeamColor area | {share:.2f}% |

## Rig

World positions and parent offsets below use Blender coordinates. The root empty sits on the ground under the main mast. The nose points along −Y. In the exported file, (x, y, z) becomes (x, z, −y), the nose faces +Z and the vertical spin axes become Y. Starboard is −X for a crew facing Blender −Y. Every local rest rotation is zero and every scale is one.

| Object | Parent | Triangles | World origin | Local offset | Axis |
| --- | --- | ---: | --- | --- | --- |
"""+'\n'.join(rows)+f"""

The Body carries the fixed structure. Rotor includes the hub and five blades with one pointing aft. TailRotor has three blades. Gun inherits the chin swivel and pitches on its own lateral axis.

## Surfaces

Paint, Dark, Metal, Glass and TeamColor share one UV layout and a single 2,048 × 2,048 sRGB base-colour JPEG at quality 88. The JPEG occupies {jpeg:,} bytes in bufferView {view}. The GLB contains no image URI. The script bakes the painted detail directly into the UV islands, including short-range occlusion, sun fade, seams, fasteners, wear, rust, soot, oil and dust. Each material uses a constant roughness. No optional roughness map was used.

A 1,700 × 1,700 orthographic depth test of the imported triangles counts the nearest visible material at each aircraft pixel. The calculation includes both rotors and excludes terrain and shadows. The neutral grey tint material covers the two wing panels, the two intake lids and the fin band.

## Rebuild and checks

Run `/opt/homebrew/bin/blender -b --factory-startup --python build.py` in this folder. The ground, sun and orthographic camera are created only for the PNGs. The GLB has no cameras, lights or animation. For the independent import test, run the same command with ` -- --check` appended.

The model is an exterior game asset. The dark glazing is opaque and the interior is not modelled. The small rivet rows and panel wear are baked to keep the asset within budget.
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
