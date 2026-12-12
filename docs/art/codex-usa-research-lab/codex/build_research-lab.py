"""Forward research laboratory. Run in factory-startup Blender 5.3.
Geometry, texture art, UV packing and the studio are generated locally.
The default build writes research-lab.glb, loads that file into an empty scene
and renders both PNGs. Pass -- --verify to test an existing export only.
"""
import bpy, bmesh, math, os, sys, struct, json, random, time
import numpy as np
from math import pi, sin, cos, sqrt, radians
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
from pathlib import Path

OUT = Path(__file__).resolve().parent
os.chdir(OUT)
start = time.time()
def log(*a):
    print('%.1fs' % (time.time()-start), *a, flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
rng = random.Random(12019)
up = V((0,0,1))
X, Y = V((1,0,0)), V((0,1,0))
state_names = ['Base','Masts','Dish','Scaffold','Rubble']
data = {k:[] for k in state_names}
pivots = {k:V((0,0,0)) for k in data}
pivots['Dish'] = V((-1.003,.690,1.908))
colors = {
 'sand':('Paint','b49e7b'), 'bone':('Paint','c7b697'), 'upper':('Paint','bca886'),
 'trim':('Paint','a38e6c'), 'clay':('Paint','8c7859'), 'tan':('Paint','ae9774'),
 'roof':('Paint','c5b495'), 'wall':('Paint','b29e7c'), 'fabric':('Paint','a39679'),
 'green':('Olive','616247'), 'canvas':('Olive','72755b'), 'drab':('Olive','4b503c'),
 'black':('Dark','252623'), 'seal':('Dark','373934'), 'iron':('Dark','464943'),
 'wire':('Dark','535651'), 'alu':('Metal','918f80'), 'zinc':('Metal','797b71'),
 'satin':('Metal','a49f8f'), 'ivory':('Metal','cfcabe'), 'dome':('Metal','ddd9cc'),
 'dish':('Metal','c8c2b2'), 'concrete':('Metal','948977'), 'soil':('Paint','8a7963'),
 'glass':('Glass','344f58'), 'team':('TeamColor','9a9a9a')
}
class Face:
    __slots__ = ('p','c','style','gain','uv','rect','frame','dens','ao','part')
def face(pts,c='sand',style='',dens=1):
    f=Face()
    f.p = [V(p) for p in pts]
    f.c, f.style, f.gain, f.dens, f.part = c,style, rng.uniform(.96,1.034),dens,part
    data[part].append(f)
def frame(a,b):
    d=(V(b)-V(a)).normalized()
    i=(X if abs(d.z)>.94 else up).cross(d).normalized()
    return i,d.cross(i),d

def box(p,dim,c='sand',side='',top='',ends=None,front=None,rot=None,den=1):
    a,b,h=[v*.5 for v in dim]
    q=[V((i*a,j*b,k*h)) for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    q=[V(p)+(rot@u if rot is not None else u) for u in q]
    for i in range(4):
        j=(i+1)%4
        st=side
        if ends is not None and i%2==0: st=ends
        if front is not None and i==0: st=front
        face([q[i],q[j],q[4+j],q[4+i]],c,st,den)
    face(q[4:],c,top,den)
    face(q[3::-1],c,'',den*.46)
def span(x1,x2,y1,y2,z1,z2,*args,**kwargs):
    box(((x1+x2)/2,(y1+y2)/2,(z1+z2)/2),(x2-x1,y2-y1,z2-z1),*args,**kwargs)
def beam(a,b,w,c='iron',depth=None,cap=False,style=''):
    i,j,d=frame(a,b)
    u=i*w/2
    v=j*(depth or w)/2
    p=[V(a)+o for o in (-u-v,u-v,u+v,-u+v)]
    q=[V(b)+o for o in (-u-v,u-v,u+v,-u+v)]
    for k in range(4):
        l=(k+1)%4
        face([p[k],p[l],q[l],q[k]],c,style,.75)
    if cap:
        face(q,c)
        face(p[::-1],c)
def loop(o,u,v,r,n,offset=0):
    return [V(o)+r*(cos(2*pi*(i+offset)/n)*u+sin(2*pi*(i+offset)/n)*v) for i in range(n)]
def link(p,q,c,style='',den=.85):
    for i in range(len(p)):
        j=(i+1)%len(p)
        face([p[i],p[j],q[j],q[i]],c,style,den)
def rod(a,b,r,c='iron',n=5,cap=False,r2=None,style=''):
    i,j,d=frame(a,b)
    p=loop(a,i,j,r,n)
    q=loop(b,i,j,r if r2 is None else r2,n)
    link(p,q,c,style,.65 if r<.02 else 1)
    if cap:
        face(q,c)
        face(p[::-1],c,'',.5)
def pin(a,b,r=.006,c='iron'):
    rod(a,b,r,c,3)
def cyl(x,y,z0,z1,r,c='iron',n=12,cap=True,r2=None,style=''):
    rod((x,y,z0),(x,y,z1),r,c,n,cap,r2,style)
def pipe(points,r,c='alu',n=6):
    pp=[V(x) for x in points]
    norm=(pp[1]-pp[0]).normalized()
    u,v,_=frame(pp[0],pp[1])
    last=loop(pp[0],u,v,r,n)
    for ix,p in enumerate(pp[1:]):
        dest=(pp[ix+2]-p).normalized() if ix+2<len(pp) else norm
        half=(norm+dest).normalized()
        # Project a circular section onto the miter plane.
        ring=[p+u*(r*cos(i*2*pi/n))+v*(r*sin(i*2*pi/n)) for i in range(n)]
        ring=[t-norm*((t-p).dot(half)/norm.dot(half)) for t in ring]
        link(last,ring,c)
        q=norm.rotation_difference(dest)
        u,v,norm=q@u,q@v,dest
        last=ring
def chamfer(cx,cy,z,w,d,h,b,c='sand',top='',side=''):
    a=w/2
    l=d/2
    pts=[V((cx+x,cy+y,z-h/2)) for x,y in [(-a+b,-l),(a-b,-l),(a,-l+b),(a,l-b),(a-b,l),(-a+b,l),(-a,l-b),(-a,-l+b)]]
    q=[p+h*up for p in pts]
    link(pts,q,c,side)
    face(q,c,top)
    face(pts[::-1],c,'',.45)
def count():
    log('triangles', {p:sum(len(f.p)-2 for f in v) for p,v in data.items()})
def rail(a,b,deck,h=.128,div=3,c='zinc'):
    a,b=V((*a,deck)),V((*b,deck))
    for i in range(div+1):
        p=a.lerp(b,i/div)
        beam(p,p+up*h,.013,c)
    for z in (h*.5,h):
        beam(a+up*z,b+up*z,.012,c)

# Floor cassettes. The structural corner castings stand clear of the skins.
part='Base'
def window(p,axis,width=.158,h=.158):
    x,y,z=p
    if axis==0:
        box((x,y-.012,z),(width+.026,.028,h+.03),'trim','frame')
        box((x,y-.03,z),(width,.011,h),'glass','window')
    else:
        box((x+axis*.012,y,z),(.028,width+.026,h+.03),'trim','frame')
        box((x+axis*.03,y,z),(.011,width,h),'glass','window')
def ac(x,y,z,axis,w):
    if axis==1:
        box((x+.06,y,z),(.135,w,.154),'bone','vent','lid','case')
        box((x+.013,y,z-.096),(.026,w-.038,.044),'clay')
        for b in (-1,1):
            beam((x,y+b*w*.36,z-.132),(x+.112,y+b*w*.36,z-.074),.014,'iron')
    else:
        box((x,y-.06,z),(w,.133,.145),'bone','case','lid','vent')
        for b in (-1,1):
            beam((x+b*w*.36,y,z-.134),(x+b*w*.36,y-.107,z-.07),.014,'iron')
def hatch(x,y,z,w,d,team=False):
    chamfer(x,y,z+.010,w,d,.021,.042,'clay')
    chamfer(x,y,z+.031,w-.025,d-.025,.031,.035,'team' if team else 'bone','lid')
    yy=y-d*.27
    for s in (-1,1):
        beam((x+s*.055,yy,z+.046),(x+s*.055,yy,z+.073),.011,'wire')
        box((x+s*.165,y+d*.46,z+.042),(.064,.028,.019),'zinc')
    beam((x-.06,yy,z+.073),(x+.06,yy,z+.073),.011,'wire')
def module(cx,front,back,left):
    w=.793
    x0,x1=cx-w/2,cx+w/2
    mid=(front+back)/2
    length=back-front
    box((cx,mid,.054),(w-.022,length-.025,.108),'clay','skirt')
    for floor in range(2):
        z=.075+floor*.666
        box((cx,mid,z+.319),(w-.03,length-.028,.642),'wall' if floor==0 else 'upper',
            'siding' if not floor else 'smooth','', 'smooth' if floor or not left else 'siding')
        box((cx,mid,z+.014),(w+.005,length+.006,.061),'trim','sill')
        box((cx,mid,z+.646),(w+.004,length+.007,.048),'sand','sill')
        for xx in (x0+.022,x1-.022):
            for yy in (front+.023,back-.023):
                box((xx,yy,z+.333),(.064,.066,.664),'sand','post')
        for yy in ([front+.60,back-.61] if left else [front+.58,back-.55]):
            for xx in (x0+.009,x1-.009):
                box((xx,yy,z+.33),(.031,.029,.592),'trim','post')
        if floor or not left:
            for dx in (-.20,0,.20):
                window((cx+dx,front+.012,z+.375),0,.149,.164)
            box((cx,front-.041,z+.5),(.686,.123,.025),'bone','sill',rot=Matrix.Rotation(.105,3,'X'))
        else:
            ac(cx+.10,front+.013,z+.414,-1,.36)
            box((cx-.205,front-.003,z+.325),(.158,.035,.43),'trim','case')
    # Long side portholes and rain eyebrows
    for side in [-1,1]:
        xx=cx+side*(w/2-.014)
        for y0 in (front+.29,back-.29):
            for dy in (-.108,.108):
                window((xx,y0+dy,1.114),side,.162)
            box((xx+.048*side,y0,1.241),(.112,.50,.021),'bone')
        if left and side==-1:
            for y0 in (mid-.145,mid+.145):
                window((xx,y0,.448),side,.18)
        if not left and side==1:
            ac(xx,mid,1.098,1,.379)
    box((cx,mid,1.417),(w+.012,length+.012,.052),'roof','sill','roof')
    for s in (-1,1):
        box((cx+s*(w/2-.011),mid,1.455),(.033,length+.005,.033),'bone','', 'sill')
        box((cx,mid+s*(length/2-.011),1.455),(w-.035,.033,.033),'bone')
    hatch(cx,front+.36,1.443,.648,.528 if left else .49,True)

L,R=-1.003,.482
module(L,-.884,1.245,True)
module(R,-.378,1.268,False)

# Weather-tight elevated link with bellows at the expansion joints.
span(-.62,.1,.036,.652,.761,1.324,'sand','smooth','roof')
for xx in (-.571,.052):
    box((xx,.344,1.044),(.081,.655,.59),'clay','bellows','bellows')
    for s in (-1,1):
        box((xx+s*.038,.344,1.044),(.014,.666,.61),'bone')
for i in range(3):
    window((-.259+(i-1)*.168,.034,1.09),0,.125,.166)
box((-.26,.006,1.208),(.54,.106,.024),'bone')
box((-.26,.342,.774),(.638,.675,.076),'trim','sill')
box((-.26,.343,1.334),(.54,.663,.041),'roof','sill','lid')
for y in (.491,.545,.599):
    rod((-.624,y,1.383),(.12,y,1.383),.019,'zinc',6)
for xx in (-.426,-.08):
    box((xx,.545,1.384),(.028,.177,.048),'trim')
# Recessed lower lab corridor leaves daylight under the bridge.
span(-.63,.125,.435,1.113,.01,.702,'tan','smooth','roof')
span(-.48,-.045,-.25,.47,.012,.608,'trim','siding','roof')
# Airlock pod
A=-.256
box((A,-.714,.084),(.653,.942,.128),'clay','skirt')
box((A,-.704,.384),(.603,.93,.512),'upper','smooth','roof','case')
box((A,-.726,.643),(.665,.97,.061),'roof','sill','roof')
for side in (-1,1):
    for y in (-1.154,-.29,-.705):
        box((A+side*.297,y,.382),(.039,.045,.511),'trim','post')
    box((A+side*.307,-.715,.68),(.028,.98,.033),'bone')
hatch(A,-.601,.672,.465,.395,True)
# Sealed pressure door with inset gasket, narrow glazing and locking bar
box((A,-1.185,.372),(.439,.066,.525),'trim','frame')
box((A,-1.226,.371),(.361,.038,.455),'black')
box((A,-1.252,.369),(.328,.034,.43),'iron','door')
box((A,-1.275,.44),(.165,.023,.103),'zinc')
box((A,-1.289,.44),(.137,.009,.077),'glass','window')
box((A-.108,-1.277,.309),(.024,.026,.104),'alu')
box((A+.245,-1.195,.372),(.055,.055,.106),'iron','case')
box((A,-1.24,.629),(.585,.224,.037),'sand','sill','lid')
box((A,-1.302,.068),(.571,.194,.128),'trim','skirt','grid')
box((A,-1.442,.045),(.563,.116,.082),'zinc','sill','grid')
for x in (A-.27,A+.27):
    rail((x,-1.19),(x,-1.458),.121,.18,1,'wire')
# Decontamination drain, water return and spray hoop
box((.321,-.924,.043),(.429,.443,.086),'clay','skirt','grid',den=1.45)
for y in (-.787,-1.054):
    pipe([(.157,y,.082),(.157,y,.539),(.195,y,.577),(.445,y,.577),(.483,y,.539),(.483,y,.082)],.014,'zinc',5)
    for x in (.16,.48):
        cyl(x,y,.079,.118,.032,'seal',6)
for x in (.164,.324,.477):
    rod((x,-1.07,.573),(x,-.775,.573),.011,'alu',5)
for i,x in enumerate((.19,.324,.45)):
    cyl(x,-.916,.502,.544,.037,'iron',7,True,.012)
    cyl(x,-.916,.535,.58,.009,'zinc',5,False)
pipe([(.156,-.795,.181),(.10,-.754,.181),(.10,-.621,.131),(.04,-.621,.131)],.015,'wire',5)
# Bolted fittings, exposed service runs and flashing
for cx,y0,yl in ((L,-.884,1.245),(R,-.378,1.268)):
    for s in (-1,1):
        for z in (.102,.71,1.398):
            box((cx+s*.366,y0-.014,z),(.068,.023,.053),'trim','cleat')
            box((cx+.405,(yl+y0)/2+s*(yl-y0-.094)/2,z),(.027,.071,.057),'trim','cleat')
        for z in ((1.236,) if cx==L else (.57,1.236)):
            pin((cx+s*.30,y0,z-.081),(cx+s*.30,y0-.085,z),.009,'wire')
        for x in (cx+.365*s,):
            box((x,y0+.04,1.474),(.055,.057,.019),'clay','', 'cleat')
            box((x,yl-.04,1.474),(.055,.057,.019),'clay','', 'cleat')
for xx in (-1.28,-1.241):
    pipe([(xx,-.885,.122),(xx,-.935,.145),(xx,-.935,.507),(-1.071,-.935,.507)],.011,'zinc',5)
for xx in (R+.303,R+.258):
    pipe([(xx,-.401,.079),(xx,-.435,.132),(xx,-.435,.269),(xx,-.382,.269)],.01,'zinc',5)
for y0 in (.149,.194):
    pipe([(.98,.329,1.114),(.98,y0,1.114),(.926,y0,1.077),(.926,y0,.627),(.977,y0,.627)],.014,'wire',5)
    box((.914,y0,.895),(.061,.032,.049),'trim')
for y0 in (.291,.575):
    box((.909,y0,.923),(.053,.018,.225),'trim')
# Cable ladder on the bridge fascia and a second weather seal above the door
for x0 in (A-.205,A+.205):
    pin((x0,-1.191,.517),(x0,-1.311,.617),.011,'wire')
box((A,-1.32,.609),(.468,.044,.025),'iron')
box((A,-1.326,.596),(.352,.027,.012),'ivory')
for y in (-1.045,-.984):
    box((A,y,.686),(.568,.031,.029),'bone')
# Roof maintenance access, kick rails and ladder
rail((-.635,.722),(-.635,1.203),1.455,.13,2)
rail((-1.373,-.644),(-1.373,1.212),1.455,.132,5)
rail((.854,.23),(.854,1.222),1.454,.135,3)
rail((.119,1.232),(.852,1.232),1.454,.135,2)
for y in (-.685,-.46):
    pipe([(-1.372,y,.153),(-1.463,y,.153),(-1.463,y,1.54),(-1.425,y,1.575),(-1.36,y,1.575),(-1.36,y,1.443)],.012,'wire',4)
for k in range(13):
    pin((-1.463,-.685,.19+k*.103),(-1.463,-.46,.19+k*.103),.012,'zinc')
count()

# Twin-layer plinth and faceted, panelized composite radome.
D=.817
cyl(R,D,1.442,1.489,.358,'trim',20)
cyl(R,D,1.486,1.618,.333,'bone',20,False,style='post')
cyl(R,D,1.593,1.625,.34,'wire',20)
cyl(R,D,1.621,1.653,.343,'satin',20,False,.337)
bm=bmesh.new()
bmesh.ops.create_icosphere(bm,subdivisions=3,radius=.341)
for vert in bm.verts:
    if abs(vert.co.z)<.00005: vert.co.z=0.
for poly in bm.faces:
    q=[]
    for i,v in enumerate(poly.verts):
        a=poly.verts[i-1].co
        b=v.co
        if a.z*b.z < -1e-9:
            q.append(a.lerp(b,a.z/(a.z-b.z)))
        if b.z>=-.000001: q.append(b.copy())
    if len(q)>=3:
        face([v+V((R,D,1.631)) for v in q],'dome','facet',1.16)
bm.free()
# Cooling yard, service manifold, vibration isolators, fans and pipe risers.
xc=1.159
box((1.161,.456,.022),(.547,1.791,.044),'concrete','', 'slab')
for z in (.657,.73):
    pipe([(.866,-.279,z),(.972,-.279,z),(.998,-.247,z),(.998,1.198,z),(.976,1.224,z),(.862,1.224,z)],.021,'alu' if z<.7 else 'zinc',6)
    for y in (-.209,.206,.748,1.148):
        rod((.998,y-.022,z),(.998,y+.022,z),.027,'wire',6)
for j in range(3):
    y=-.096+j*.547
    box((xc,y,.082),(.389,.456,.078),'seal','skirt')
    box((xc,y,.296),(.427,.491,.382),'tan','vent','', 'case',den=1.32)
    box((xc,y,.477),(.442,.504,.054),'bone','sill','lid')
    box((xc,y,.139),(.439,.51,.055),'clay','sill')
    for s in (-1,1):
        yy=y+s*.146
        pipe([(.992,yy,.486),(.992,yy,.593),(.998,yy+.036*s,.653 if s<0 else .733)],.018,'zinc',5)
        cyl(.992,yy,.49,.526,.031,'wire',6,False)
        box((1.378,y+s*.219,.298),(.018,.032,.297),'sand','post')
    # Rotor sits below an annular shroud and a cross brace.
    cyl(xc+.019,y,.504,.512,.177,'black',18)
    origin=V((xc+.019,y,.535))
    a=loop(origin,X,Y,.155,18)
    b=loop(origin,X,Y,.178,18)
    link([v-.023*up for v in b],b,'wire')
    link(b,a,'alu')
    link(a,[v-.022*up for v in a],'seal')
    for k in range(8):
        phi=k*pi/4
        face([origin + V((r*cos(phi+t),r*sin(phi+t),z)) for r,t,z in (
            (.03,0,-.011),(.144,.33,-.011),(.142,.809,-.019),(.04,.54,-.019))],'zinc')
    cyl(origin.x,y,.512,.548,.042,'iron',9)
    for phi in (.45,2.021):
        d=V((cos(phi),sin(phi),0))*.172
        beam(origin-d,origin+d,.009,'wire')
# Diamond wire fence, cut on the bias at each edge.
def fence(start,end,n):
    a=V((*start,.047))
    d=V((*end,.047))-a
    length=d.length
    v=d.normalized()
    H=.356
    for j in range(n+1):
        if n==2 and ((j==n and v.x>0) or (j==0 and v.x<0)): continue
        b=a+d*j/n
        beam(b-.043*up,b+up*(H+.032),.023,'wire',cap=True)
    for h in (0,H):
        beam(a+up*h,a+d+up*h,.016,'zinc')
    for sign in (1,-1):
        q=-H
        while q<length:
            lo=max(0,q)
            hi=min(length,q+H)
            if hi-lo>.012:
                p=a+v*lo+up*((lo-q) if sign==1 else H-(lo-q))
                t=a+v*hi+up*((hi-q) if sign==1 else H-(hi-q))
                w=(v-sign*up)*.0023
                face([p-w,t-w,t+w,p+w],'zinc','',.45)
            q+=.086
fence((1.464,-.446),(1.464,1.365),5)
fence((.896,-.446),(1.464,-.446),2)
fence((1.464,1.365),(.925,1.365),2)

# Acoustic generator set, exhaust elbow and filler on the canopy.
box((.97,-.919,.055),(.668,.467,.105),'iron','skirt')
box((.97,-.919,.252),(.627,.427,.332),'green','vent','lid','genset',den=1.42)
box((.97,-.919,.429),(.658,.463,.054),'canvas','sill','lid')
for x in (.713,1.21):
    box((x,-.919,.254),(.033,.458,.363),'drab','post')
box((.886,-.942,.462),(.241,.31,.017),'drab','', 'vent',den=1.5)
cyl(1.109,-.942,.456,.477,.048,'iron',8)
pipe([(1.176,-.773,.443),(1.176,-.773,.55),(1.211,-.773,.594),(1.253,-.773,.594)],.025,'seal',7)
box((.667,-.604,.044),(.157,.614,.086),'zinc','sill','tray')
box((.667,-.572,.082),(.16,.049,.035),'iron')
# Fabric gabions. Slight offsets at the joints and loose packing on top.
def basket(x,y,w,d,h):
    box((x,y,h*.49),(w,d,h*.98),'fabric','gabion','gravel',den=1.48)
    box((x,y,h-.009),(w-.022,d-.022,.018),'soil','','gravel',den=1.42)
    for s in (-1,1):
        pin((x-w*.5,y+d*.483*s,h),(x+w*.5,y+d*.483*s,h),.0065,'wire')
        pin((x+w*.483*s,y-d*.5,h),(x+w*.483*s,y+d*.5,h),.0065,'wire')
    for dx in (-w*.478,w*.478):
        for dy in (-d*.48,d*.48):
            pin((x+dx,y+dy,.005),(x+dx,y+dy,h+.014),.007,'wire')
for i in range(3):
    basket(-1.357+.284*i,-1.326,.281,.33,.344+rng.uniform(-.011,.012))
for i in range(3):
    basket(.769+.287*i,-1.355,.284,.283,.284+rng.uniform(-.009,.014))
for i in range(6):
    basket(-1.343+.31*i,1.3799,.307,.235,.371+rng.uniform(-.018,.02))
# Portable floodlights on the corner post
fx,fy=1.341,1.291
cyl(fx,fy,0,.157,.063,'clay',7)
cyl(fx,fy,.154,1.098,.023,'wire',7,False,.015)
box((fx,fy,1.112),(.256,.034,.033),'iron')
for s in (-1,1):
    p=V((fx+s*.084,fy,1.166))
    r=Matrix.Rotation(s*.33,3,'Z') @ Matrix.Rotation(.38,3,'X')
    box(p,(.125,.065,.085),'wire','case',rot=r)
    box(p+r@V((0,-.037,0)),(.105,.012,.064),'ivory',rot=r)
count()

# Independent lattice truss on roof bearers, with cable raceway.
part='Masts'
T=V((L,.69,0))
for s in (-1,1):
    box((L+s*.218,.557,1.478),(.087,1.234,.069),'trim','sill')
box((L,.542,1.465),(.177,1.32,.044),'zinc','', 'tray')
for side in (-1,1):
    for k in (-1,1):
        x=L+side*.213
        y=.652+k*.354
        box((x,y,1.515),(.114,.111,.048),'wire','sill','lid')
        beam((x,y,1.508),(x,y,1.883),.036,'iron')
    # Longitudinal truss in two bays
    for z in (1.548,1.873):
        beam((x,.28,z),(x,1.034,z),.027,'wire')
    for i in range(2):
        a=.299+i*.354
        for p,q in [(a,a+.354),(a+.354,a)]:
            pin((x,p,1.548),(x,q,1.88),.014,'wire')
    y=.652+side*.354
    for a,b in ((L-.213,L+.213),(L+.213,L-.213)):
        pin((a,y,1.545),(b,y,1.874),.015,'iron')
    for z in (1.552,1.875):
        beam((L-.223,y,z),(L+.223,y,z),.031,'wire')
box((L,.658,1.871),(.497,.797,.033),'wire','sill','grid')
cyl(L,.69,1.887,1.929,.166,'iron',14)
box((L,.69,1.54),(.279,.448,.152),'clay','vent','lid')
for x,y,z,tip in ((L-.224,1.143,1.857,2.596),(L+.248,1.148,1.857,2.563),(L-.319,.223,1.853,2.341)):
    bx=L+(-.213 if x<L else .213)
    by=1.006 if y>.5 else .298
    beam((bx,by,1.86),(x,y,1.86),.024,'iron')
    pin((bx,by,1.61),(x,y,1.86),.016,'wire')
    cyl(x,y,z-.035,z+.109,.024,'alu',6)
    cyl(x,y,z+.104,tip,.010,'seal',5,False,.003)
    cyl(x,y,z+.141,z+.164,.016,'wire',5)
# Side outriggers
for x,y,z in ((L+.108,-.107,1.89),(-.503,.402,1.919),(-1.303,-.210,1.753)):
    ox=max(L-.213,min(L+.213,x))
    oy=max(.298,y)
    beam((ox,oy,1.834),(x,y,1.834),.037,'iron')
    pin((ox,oy,1.545),(x,y,1.834),.017,'wire')
    beam((x,y,1.827),(x,y,z),.035,'wire')
    cyl(x,y,z-.031,z+.009,.042,'iron',7)
for y in (.264,.328):
    beam((L-.207,y,1.83),(L+.21,y,1.83),.028,'wire')
for s in (-1,1):
    x=L+s*.21
    pipe([(x,.355,1.769),(x,.294,1.808),(L+s*.105,.163,1.715),(L+.083,-.091,1.84)],.012,'seal',4)
# Dish bowls use concentric turned profiles and a separate folded lip.
def reflector(origin,r,bearing,elev,n,main=False):
    o=V(origin)
    bearing=radians(bearing)
    elev=radians(elev)
    u=V((cos(bearing),sin(bearing),0))
    axis=V((sin(bearing)*cos(elev),-cos(bearing)*cos(elev),sin(elev)))
    v=axis.cross(u)
    def ring(t,h):
        return loop(o+r*h*axis,u,v,r*t,n)
    inner=[(.148,.006),(.40,.044),(.72,.145),(1,.292)] if main else [(.18,.01),(.57,.091),(1,.292)]
    rings=[ring(*e) for e in inner]
    face(rings[0],'satin')
    for a,b in zip(rings,rings[1:]):
        link(b,a,'dish' if main else 'ivory','petal',1.13)
    lip=ring(1.012,.252)
    link(lip,rings[-1],'bone')
    rear=ring(.545,.026)
    base=ring(.214,-.127)
    link(rear,lip,'wire')
    link(base,rear,'iron')
    face(base[::-1],'seal')
    if main:
        for k in range(0,n,2):
            pin(base[k],rear[k]-.014*axis,.008,'alu')
            pin(rear[k]-.014*axis,lip[k],.008,'alu')
    rod(o-axis*r*.276,o,r*.141,'seal',8,True)
    if not main:
        p=o-axis*r*.235
        rod(p-u*r*.221,p+u*r*.221,.024,'wire',6,True)
    feed=o+axis*r*.852
    for k in (0,n//3,n*2//3):
        pin(rings[-1][k],feed,r*.017 if main else r*.024,'iron')
    rod(feed-axis*r*.11,feed+axis*r*.142,r*.086,'seal',8,True,r*.109)
    rod(feed+axis*r*.111,feed+axis*r*.157,r*.126,'alu',8,True)
    if main:
        for s in (-1,1):
            beam(o+u*s*.064-axis*.065,o+u*s*.064-axis*.065-up*.119,.041,'iron')
        rod(o-axis*.068-u*.119,o-axis*.068+u*.119,.044,'wire',10,True)
reflector((L+.108,-.134,1.908),.242,42,29,15)
reflector((-.473,.407,1.935),.196,99,28,12)
reflector((-1.307,-.234,1.763),.142,-66,38,12)
part='Dish'
cyl(L,.69,1.908,1.986,.126,'zinc',14)
cyl(L,.69,1.976,2.068,.075,'iron',10)
reflector((L,.69,2.168),.428,-33,40,24,True)
count()

# Construction state. Standards, putlogs, X braces and staggered work decks.
part='Scaffold'
def staging(p1,p2,bays):
    p=V((*p1,0))
    d=V((*p2,0))-p
    n=up.cross(d).normalized()
    for i in range(bays+1):
        a=p+d*i/bays
        for k in (0,.205):
            b=a+n*k
            box(b+up*.02,(.081,.081,.04),'clay')
            rod(b,b+up*1.514,.016,'wire',5,True)
        for z in (.173,.714,1.292):
            pin(a-n*.018+up*z,a+n*.225+up*z,.019,'zinc')
        if i<bays:
            b=a+d/bays
            for z in (.166,.721):
                pin(a+up*z,b+up*(z+.535),.013,'zinc')
                pin(b+up*z,a+up*(z+.535),.013,'zinc')
    for z in (.171,.705,1.282,1.461):
        rod(p+up*z,p+d+up*z,.013,'wire',4)
    for z in (.748,1.32):
        for i in range(bays):
            if i==0 and z>1.0: continue
            for t in (.049,.155):
                a=p+n*t+up*z
                beam(a+d*(i+.006)/bays,a+d*(i+.994)/bays,.10,'trim' if (i+int(t*10))%2 else 'bone',.027,True,'plank')
staging((-1.437,1.34),(-1.437,-1.02),4)
staging((1.418,-.666),(1.418,1.34),3)
staging((1.116,1.435),(-1.156,1.435),3)
staging((-1.114,-1.373),(.736,-1.373),3)
for x,a,b in ((-.807,-.862,1.04),(.677,-.395,1.04)):
    y=(a+b)/2
    h=b-a
    box((x,y,.071),(.764,h,.142),'clay','skirt','roof')
    box((x,y,.766),(.771,h,.065),'trim','sill','roof')
    for s in (-1,1):
        for t in (-1,1):
            u=x+s*.358
            v=y+t*(h/2-.029)
            beam((u,v,.119),(u,v,1.406),.05,'trim',cap=True,style='post')
        box((x+s*.354,y,1.392),(.057,h,.045),'sand')
        box((x+s*.354,y+h*.19,.439),(.052,h*.592,.599),'sand','siding')
        box((x,y+s*(h/2-.023),1.392),(.759,.046,.045),'sand')
    box((x,b-.029,.456),(.678,.049,.63),'sand','smooth')
    if x<0:
        box((x-.36,y+.47,1.083),(.044,.799,.589),'upper','smooth')
        box((x,b-.029,1.083),(.714,.049,.585),'upper','siding')
        box((x,a+.027,.443),(.662,.04,.591),'sand','smooth')
        window((x,a,.49),0)
        for dy in (.167,.58):
            box((x,a+dy,1.396),(.67,.033,.027),'iron')
for y in (.146,.683):
    beam((-.44,y,.741),(.322,y,.741),.047,'iron')
for i in range(4):
    box((.563,-.861,.053+i*.066),(.72,.405,.062),'upper' if i!=3 else 'team','sill','lid')
for x in (.344,.77):
    box((x,-.861,.164),(.034,.42,.25),'seal')
for y in (-.824,-.519):
    box((-.128,y,.152),(.384,.292,.304),'green','case','lid')
for y in (-.21,.021):
    beam((1.04,y,.024),(1.189,y,1.483),.021,'wire')
for i in range(12):
    z=.082+i*.111
    pin((1.04+z*.1,-.215,z),(1.04+z*.1,.029,z),.012,'alu')
count()

# Destroyed state. A fractured pad and a fan of collapsed roof cassettes.
part='Rubble'
def stone(x,y,z,w,d,h,c,n=6):
    q=[(2*pi*(i+rng.uniform(-.24,.24))/n,rng.uniform(.72,1.)) for i in range(n)]
    p=[V((x+w*t*cos(a),y+d*t*sin(a),z)) for a,t in q]
    top=[V((x+w*t*cos(a)*.60,y+d*t*sin(a)*.63,z+rng.uniform(.45,.88)*h)) for a,t in q]
    link(p,top,c,'',.72)
    for i in range(n):
        face([top[i-1],top[i],(x+.083*w,y-.11*d,z+h)],c,'',.75)
def debris(x,y,z,w,d,h,turn,lean,c,style='siding'):
    rot=Matrix.Rotation(radians(turn),3,'Z')@Matrix.Rotation(radians(lean),3,'X')
    box((x,y,z),(w,d,h),c,'skirt',style,rot=rot,den=1.12)
    for s in (-1,1):
        box(V((x,y,z))+rot@V((w*.47*s,0,h*.5)),(.026,d,.022),'clay','', 'post',rot=rot)
def wreck(x,y,z,w,d,angle,c):
    rot=Matrix.Rotation(radians(angle),3,'Z')
    Q=V((x,y,z))
    last=None
    for t,h in ((-.51,-.06),(-.26,.082),(.056,.12),(.32,.006),(.54,-.03)):
        nxt=[]
        for j in range(21):
            rid=.034 if j%4 in (1,2) else 0
            v=(t+rng.uniform(-.065,.065) if abs(t)>.4 else t)*d
            nxt.append(Q+rot@V(((j/20-.5)*w,v,h+rid+rng.uniform(-.012,.012))))
        if last:
            for j in range(20):
                face([last[j],last[j+1],nxt[j+1],nxt[j]],c,'scrap')
        last=nxt
box((-.856,.02,.048),(.853,2.267,.096),'clay','skirt','roof')
box((.616,.381,.054),(.866,1.923,.108),'clay','skirt','grid')
for x,y in ((-.49,.421),(.414,.154),(-.116,-.38),(-.323,.928),(.74,.91)):
    stone(x,y,0,.692,.505,.313,'soil',8)
stone(-.952,-1.191,0,.485,.301,.139,'soil',8)
stone(1.043,-.818,0,.35,.468,.171,'soil',8)
debris(-.843,.599,.22,.862,1.11,.096,-24,16,'upper')
debris(.644,.58,.237,.776,1.136,.097,-13,-17,'trim','roof')
debris(-.707,-.53,.157,.72,.96,.08,33,12,'upper','smooth')
debris(.606,-.535,.176,.478,.762,.088,12,-16,'sand','case')
debris(-.468,.268,.34,.603,.608,.077,15,-16,'team','lid')
wreck(.343,.211,.254,.827,1.43,-32,'sand')
wreck(-.881,-.112,.223,.61,1.231,23,'tan')
wreck(.764,-.692,.112,.533,.775,44,'trim')
# Fallen triangulated mast lying across the foreground.
a=V((-1.224,-1.187,.198))
b=V((.844,-.388,.309))
u,v,d=frame(a,b)
q=[u*.118-v*.078,-u*.118-v*.078,v*.144]
for i in range(3):
    beam(a+q[i],b+q[i],.033,'wire',cap=True)
    for j in range(6):
        p=a.lerp(b,j/6)
        t=a.lerp(b,(j+1)/6)
        pin(p+q[i],p+q[i-1],.013,'zinc')
        pin(p+q[i],t+q[i-1],.013,'wire')
# Crumpled reflector, feed missing
cc=V((.728,.815,.307))
o=loop(cc,X,Y,.29,16)
k=loop(cc-up*.032,X,Y,.133,16)
o=[p+up*(.066+.041*cos(j*1.23)) for j,p in enumerate(o)]
link(o,k,'dish','petal')
face(k,'zinc')
for x,y,z,theta in ((-.592,.85,.36,-.16),(-.443,-.539,.317,.39),(.719,.019,.348,.61),(-.943,-.726,.284,-.59),(.436,-.911,.211,-.21)):
    rot=Matrix.Rotation(theta,3,'Z')
    for dx in (-.095,.095):
        beam(V((x,y,z))+rot@V((dx,-.208,-.129)),V((x,y,z))+rot@V((dx,.2,.043)),.028,'trim',cap=True)
    box((x,y,z-.048),(.178,.348,.026),'iron','', 'vent',rot=rot@Matrix.Rotation(.399,3,'X'))
for i in range(4):
    p0=V((-.893+i*.053,.682,.313))
    pipe([p0,p0+V((.095,.215,.115)),p0+V((.036,.552,-.091)),p0+V((.103,.652,-.201))],.016,'wire',4)
pin(cc-up*.042,cc+up*.113,.039,'iron')
for n in range(86):
    if n<36:
        x=rng.uniform(-1.354,1.337)
        y=rng.choice((-1,1))*rng.uniform(1.092,1.387)
    elif n<62:
        x=rng.choice((-1,1))*rng.uniform(1.131,1.394)
        y=rng.uniform(-1.097,1.132)
    else:
        x=rng.uniform(-1.125,1.081)
        y=rng.uniform(-1.015,1.102)
    w=rng.uniform(.029,.144)
    w=min(w,1.497-abs(x),1.497-abs(y))
    stone(x,y,0,w,w*rng.uniform(.48,1),w*rng.uniform(.41,1.29),rng.choice(['soil','concrete','clay','zinc','tan']),4)
for i in range(10):
    x,y=rng.uniform(-1,1),rng.uniform(-1,1)
    beam((x,y,.05),(x+rng.uniform(-.446,.457),y+rng.uniform(-.442,.427),rng.uniform(.208,.412)),.039,rng.choice(['iron','clay','bone']),.066,True)
# Gravel tailing from two split gabions.
for c0 in ((-.987,-1.193),(.948,-1.066),(1.165,.827)):
    for j in range(27):
        a=rng.uniform(-pi,pi)
        r=rng.uniform(.114,.504)
        x=c0[0]+r*cos(a)
        y=c0[1]+r*sin(a)
        if max(abs(x),abs(y))>1.453: continue
        size=rng.uniform(.012,.046)
        p=loop((x,y,.001),X,Y,size,4,rng.random())
        c=rng.choice(('soil','clay','concrete','trim','alu'))
        for i in range(4):
            face([p[i-1],p[i],(x,y,size*.97)],c,'',.54)
count()
faces=sum(data.values(),[])
for name,ff in data.items():
    arr=np.array([list(p) for f in ff for p in f.p])
    log(name,len(ff),arr.min(0),arr.max(0))

def linear(rgb):
    return tuple(((int(rgb[k:k+2],16)/255+.055)/1.055)**2.4 for k in (0,2,4))+(1,)
root=bpy.data.objects.new('ResearchLab',None)
scene.collection.objects.link(root)
objects={}
def assemble(materials):
    for name,ff in data.items():
        verts=[]
        polys=[]
        ind={}
        for f in ff:
            poly=[]
            for q in f.p:
                p=tuple(q-pivots[name])
                if p not in ind:
                    ind[p]=len(verts)
                    verts.append(p)
                poly.append(ind[p])
            polys.append(poly)
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(verts,[],polys)
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        scene.collection.objects.link(obj)
        objects[name]=obj
        obj.parent=root
        obj.location=pivots[name]
        slots={}
        for poly,f in zip(mesh.polygons,ff):
            key=colors[f.c][0]
            if key not in slots:
                slots[key]=len(slots)
                mesh.materials.append(materials[key])
            poly.material_index=slots[key]
        uv=mesh.uv_layers.new(name='Atlas')
        uv.data.foreach_set('uv',np.asarray([xy for f in ff for xy in f.uv],dtype='f').ravel())
        assert not mesh.validate(verbose=True), name
        mesh.calc_loop_triangles()
        log(name,len(mesh.loop_triangles),'tris')
def create_node(tree,kind,**props):
    q=tree.nodes.new(kind)
    for k,v in props.items(): setattr(q,k,v)
    return q
def sand():
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0,0,-.00045))
    ob=bpy.context.object
    ob.name='Preview ground'
    mat=bpy.data.materials.new('Dry wadi • preview only')
    ob.data.materials.append(mat)
    mat.use_nodes=True
    tree=mat.node_tree
    link=tree.links.new
    def node(kind,**kw): return create_node(tree,'ShaderNode'+kind,**kw)
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.96
    coord=node('TexCoord').outputs['Object']
    def noise(freq,detail):
        t=node('TexNoise')
        link(coord,t.inputs['Vector'])
        t.inputs['Scale'].default_value=freq
        t.inputs['Detail'].default_value=detail
        t.inputs['Roughness'].default_value=.68
        return t.outputs[0]
    def mathnode(op,a,b):
        t=node('Math',operation=op)
        for i,v in enumerate((a,b)):
            if isinstance(v,(int,float)): t.inputs[i].default_value=v
            else: link(v,t.inputs[i])
        return t.outputs[0]
    a=noise(.964,6)
    b=noise(9,5)
    c=noise(131,2)
    mix=mathnode('ADD',mathnode('MULTIPLY',a,.363),mathnode('MULTIPLY',b,.273))
    f=mathnode('ADD',mix,mathnode('MULTIPLY',c,.364))
    # Scattered grains, fine aggregate and small depressions.
    stones=node('TexVoronoi')
    stones.inputs['Scale'].default_value=49.
    link(coord,stones.inputs['Vector'])
    pebble=mathnode('MAXIMUM',0.,mathnode('SUBTRACT',.292,stones.outputs['Distance']))
    f=mathnode('SUBTRACT',f,mathnode('MULTIPLY',pebble,.737))
    ramp=node('ValToRGB')
    stops=ramp.color_ramp.elements
    stops[0].position=.29
    stops[0].color=linear('4d3e30')
    stops[1].position=.708
    stops[1].color=linear('c1a781')
    stops.new(.476).color=linear('90734f')
    stops.new(.573).color=linear('aa9169')
    link(f,ramp.inputs[0])
    link(ramp.outputs[0],bs.inputs['Base Color'])
    bump=node('Bump')
    bump.inputs['Strength'].default_value=.78
    bump.inputs['Distance'].default_value=.024
    link(mathnode('ADD',f,mathnode('MULTIPLY',pebble,1.57)),bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
def studio(draft=False):
    sand()
    scene.world=bpy.data.worlds.new('Desert skylight')
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.70,.811,1,1)
    bg.inputs[1].default_value=.66
    bpy.ops.object.light_add(type='SUN', location=(-1.78,-4.53,7.22))
    sun=bpy.context.object
    sun.rotation_euler=(-sun.location).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=3.14
    sun.data.angle=.028
    sun.data.color=(1,.932,.842)
    bpy.ops.object.camera_add()
    camera=scene.camera=bpy.context.object
    camera.data.type='ORTHO'
    scene.render.engine='CYCLES'
    scene.cycles.samples=4 if draft else 16
    scene.cycles.max_bounces=3
    scene.cycles.diffuse_bounces=2
    scene.cycles.use_denoising=True
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=-.17
    def render(path,width,height,scale,target,shown):
        ele=radians(50)
        theta=radians(27)
        vec=V((cos(ele)*sin(theta),-cos(ele)*cos(theta),sin(ele)))
        camera.location=V(target)+vec*10
        camera.rotation_euler=(-vec).to_track_quat('-Z','Y').to_euler()
        camera.data.ortho_scale=scale
        for name,obj in objects.items(): obj.hide_render=name not in shown
        scene.render.resolution_x=width
        scene.render.resolution_y=height
        scene.render.resolution_percentage=100
        scene.render.filepath=str(OUT/path)
        bpy.ops.render.render(write_still=True)
    w=840 if draft else 1440
    render('preview.png',w,w,4.99,(0,0,.987),('Base','Masts','Dish'))
    w=620 if draft else 1024
    for name in ('Scaffold','Rubble'):
        render('.'+name+'.png',w,w,4.72,(0,0,.508),(name,))
    states=bpy.data.images.new('Review',width=2*w,height=w,alpha=False)
    result=np.empty((w,2*w,4),dtype='f')
    for i,name in enumerate(('Scaffold','Rubble')):
        path=str(OUT/('.'+name+'.png'))
        src=bpy.data.images.load(path,check_existing=False)
        pix=np.empty(w*w*4,dtype='f')
        src.pixels.foreach_get(pix)
        result[:,i*w:(i+1)*w]=pix.reshape(w,w,4)
        bpy.data.images.remove(src)
        os.remove(path)
    states.pixels.foreach_set(result.ravel())
    states.filepath_raw=str(OUT/'preview-states.png')
    states.file_format='PNG'
    states.save()
# Orthogonal chart per hard-edged surface. Each part, including both alternate
# states, gets its own non-overlapping area in the same atlas.
N=2048
pad=3
def unwrap():
    plates=[]
    for f in faces:
        p=f.p
        u=(p[1]-p[0]).normalized()
        n=u.cross(p[-1]-p[0]).normalized()
        if n.length<.95:
            raise ValueError((f.c,f.style,p))
        v=n.cross(u)
        lx=min(t.dot(u) for t in p)
        ly=min(t.dot(v) for t in p)
        w=max(t.dot(u) for t in p)-lx
        h=max(t.dot(v) for t in p)-ly
        a=p[0]+(lx-p[0].dot(u))*u+(ly-p[0].dot(v))*v
        f.frame=(a,u,v,n,w,h)
        d=f.dens
        if f.part=='Rubble': d*=.59
        if f.part=='Scaffold': d*=.59
        if f.c in ['glass','team'] or f.style in ('vent','case','door','window','gabion','genset','lid','frame','grid','cleat','post','sill','tray','bellows'):
            d*=1.25
        if f.style in ('siding','smooth'): d*=1.19
        if f.style in ('facet','petal'): d*=1.35
        if not f.style: d*=.48
        if f.part=='Base' and v.z<.1 and n.z<-.9: d*=.53
        if f.style in ('sill','plank','post'): d*=.68
        if f.style=='roof': d*=1.19
        if f.style=='gabion' and a.y>1.21: d*=.65
        plates.append((f,d*w,d*h))
    def layout(scale):
        row=[(max(2,math.ceil(w*scale)),max(2,math.ceil(h*scale)),f) for f,w,h in plates]
        row.sort(key=lambda v:-v[1])
        x=y=bh=0
        for w,h,f in row:
            if x+w+pad*2>N:
                x=0
                y+=bh
                bh=0
            f.rect=x+pad,y+pad,w,h
            x+=w+2*pad
            bh=max(bh,h+2*pad)
        return y+bh
    lo,hi=1,420
    while hi-lo>1:
        m=(lo+hi)//2
        if layout(m)<=N: lo=m
        else: hi=m
    height=layout(lo)
    log('atlas:',lo,'pixels per tile, height',height)
    for f in faces:
        x,y,dx,dy=f.rect
        a,u,v,n,w,h=f.frame
        f.uv=[((x+dx*(q-a).dot(u)/w)/N,(y+dy*(q-a).dot(v)/h)/N) for q in f.p]

# Bake local skylight occlusion against each state independently. The moving
# antenna receives its own occlusion without a frozen shadow on the lattice.
def light_bake():
    for group in (['Base','Masts'],['Dish'],['Scaffold'],['Rubble']):
        ff=sum([data[k] for k in group],[])
        pp=[]
        polygons=[]
        for f in ff:
            polygons.append(list(range(len(pp),len(pp)+len(f.p))))
            pp.extend(f.p)
        bvh=BVHTree.FromPolygons(pp,polygons)
        ray=bvh.ray_cast
        rays=14
        samples=[(sqrt((i+.5)/rays)*cos(i*2.399963),sqrt((i+.5)/rays)*sin(i*2.399963),sqrt(1-(i+.5)/rays)) for i in range(rays)]
        for f in ff:
            a,u,v,n,w,h=f.frame
            cols=max(2,math.ceil(w*25*f.dens)+1)
            rows=max(2,math.ceil(h*25*f.dens)+1)
            a=a+n*.0014+u*min(w*.19,.0027)+v*min(h*.19,.0027)
            du=u*(w-2*min(w*.19,.0027))/(cols-1)
            dv=v*(h-2*min(h*.19,.0027))/(rows-1)
            dirs=[u*x+v*y+n*z for x,y,z in samples]
            values=[]
            for j in range(rows):
                p=a+j*dv
                for i in range(cols):
                    occ=0.
                    for d in dirs:
                        t=ray(p,d,.34)[3]
                        if t is not None:
                            occ+=.115/(.115+t)*max(0.,1.-t*t*8.65)
                    values.append(occ/rays)
                    p+=du
            f.ao=np.asarray(values,dtype='f').reshape(rows,cols)
        log('baked skylight',group)
def sat(x):
    return np.clip(x,0.,1.)
def band(x,w,aa=.004):
    return sat((w-abs(x))/aa+.5)
def rep(x,w):
    return abs(x-w*np.floor(x/w+.5))
def smooth(x):
    t=sat(x)
    return t*t*(3.-2.*t)
def lerp(a,b,t):
    return a+(b-a)*t
def sample(arr,u,v):
    h,w=arr.shape
    i=np.minimum(u.astype('i'),w-2)
    j=np.minimum(v.astype('i'),h-2)
    a,b=u-i,v-j
    return lerp(lerp(arr[j,i],arr[j,i+1],a),lerp(arr[j+1,i],arr[j+1,i+1],a),b)

# Surface recipes in chart metres (one unit is one tile). The first result is
# ink/value, the second is relief. Both survive downsampling at game distance.
def treatment(s,x,y,w,h,aa,grain,grain2):
    u,v=x/w,y/h
    dx=np.minimum(x,w-x)
    dy=np.minimum(y,h-y)
    edge=np.minimum(dx,dy)
    p=np.zeros_like(x)
    b=np.zeros_like(x)
    def stripe(q,r):
        return band(q,r,aa)
    def line(q,r=.004,depth=42,relief=.8):
        a=stripe(q,r)
        p[:]-=depth*a
        b[:]-=relief*a
    def bead(q,r=.004,value=16,relief=.55):
        a=stripe(q,r)
        p[:]+=a*value
        b[:]+=a*relief
    def rivet(i,j,r=.009):
        dist=np.sqrt(i*i+j*j)
        line(dist,r,70,.55)
        bead(dist-.001,r*.62,56,1.)
    def seal(inset):
        line(edge-inset,.0045,60)
        bead(edge-inset-.007,.0032,18)
    def grid(q,n):
        pitch=q/np.maximum(1,np.round(q/n))
        return pitch
    if s=='siding' or s=='smooth':
        pitch=grid(w,.266 if s=='smooth' else .467)
        cell=rep(x,pitch)
        line(cell,.005,55,.8)
        bead(cell-.009,.003,13,.4)
        line(dy-.049,.004,43,.6)
        line(dy-.067,.003,13,.3)
        rivet(cell-.024,dy-.084,.010)
        streak=np.maximum(0,grain2+.22)*sat((y-.085)*10)*sat((h-y-.055)*24)
        p[:]-=np.exp(-cell*25)*streak*31
        if s=='siding':
            q=rep(x+.013,grid(w,.068))
            inside=smooth((dy-.043)*39)
            p[:]+=inside*(-19*stripe(q,.013)-18*stripe(q-.01,.005)+13*stripe(q-.021,.004))
            b[:]-=inside*stripe(q,.014)*1.46
        else:
            line(cell-.024,.002,8,.22)
    elif s in ('sill','post','skirt','plank'):
        xx,yy=(x,y) if s!='post' else (y,x)
        length,height=(w,h) if s!='post' else (h,w)
        de=np.minimum(yy,height-yy)
        if s!='plank':
            line(de-np.minimum(.01,height*.22),.0032,26,.48)
            rivet(rep(xx+.056,grid(length,.267)),yy-.5*height,.0078)
        if s=='skirt':
            line(de-.021,.006,33,.9)
            line(rep(x,grid(w,.239)),.006,36,.7)
        if s=='plank':
            p[:]+=grain2*29
            rivet(dx-.032,dy-.021,.009)
    elif s in ('lid','case','frame','door','roof','slab','genset'):
        inset=np.minimum(.023,np.minimum(w,h)*.13)
        seal(inset)
        rivet(dx-inset*1.52,dy-inset*1.52,.0085)
        if s=='roof' or s=='slab':
            line(rep(y,grid(h,.339)),.0048,44,.71)
            line(rep(x,grid(w,.373)),.0048,34,.72)
            rivet(rep(y-.023,grid(h,.339)),dx-.057,.01)
        elif s=='door':
            seal(.048)
            for z in (.232,.772):
                bead(np.maximum(abs(x-w+.019)-.013,abs(y-h*z)-.022),.005,63,1)
        elif s=='genset':
            line(x-.339,.007,62)
            slots=np.logical_and(dx>.066,x>.389)&(dy>.061)
            p[:]-=slots*(15+68*stripe(rep(y,.027),.008))
            b[:]-=slots*stripe(rep(y,.027),.008)
            bead(np.maximum(abs(x-.274)-.011,abs(y-.17)-.047),.004,43)
        elif s=='lid':
            bevel=np.minimum(w,h)*.078
            line(np.minimum(edge,(dx+dy-bevel)*.71)-inset,.0035,22,.35)
            rivet(rep(x-.032,grid(w,.212)),dy-.022,.0068)
    elif s=='vent':
        inset=np.minimum(.033,.141*np.minimum(w,h))
        seal(inset*.60)
        inside=smooth((edge-inset)/aa)
        q=rep(y,grid(h,.028))
        p[:]-=inside*(91+41*stripe(q,.007)-45*stripe(q-.012,.004))
        b[:]-=inside*(1.6+stripe(q,.007)*1.1)
        rivet(dx-.011,dy-.011)
    elif s=='cleat':
        line(np.sqrt((x-w/2)**2+(y-h/2)**2),.013,94,1.)
    elif s=='bellows':
        line(rep(x,.023),.006,60,1.)
    elif s=='window':
        p[:]+=v*29-20+12*stripe(x-.68*y,.018)
        line(edge,.011,53,1.2)
        bead(edge-.013,.002,26,.45)
    elif s=='gabion':
        a=rep(x,grid(w,.049))
        k=rep(y,grid(h,.049))
        mesh=np.minimum(a,k)
        p[:]+=grain2*35-12*stripe(dx,.02)
        line(mesh,.0048,71,1.1)
        bead(np.minimum(rep(x-.003,grid(w,.049)),rep(y-.003,grid(h,.049))),.002,23,1.57)
        line(dy-.012,.002,44)
    elif s=='gravel':
        p[:]+=grain*12+grain2*24-14
        b[:]+=.69*grain2+.32*grain
        line(edge,.01,39,.4)
    elif s in ('grid','tray'):
        q=rep(x,grid(w,.028 if s=='grid' else .037))
        inboard=sat((edge-.015)/aa)
        k=np.minimum(q,rep(y,grid(h,.049 if s=='grid' else .133)))
        slots=inboard*(1-stripe(k,.004))
        p[:]-=slots*(71 if s=='grid' else 54)
        b[:]-=slots*1.6
        seal(.009)
    elif s=='scrap':
        p[:]+=grain2*17-21*stripe(edge,.012)
    return p,b

def paint():
    rgb=np.full((N,N,3),.46,'f')
    height=np.zeros((N,N),'f')
    rough=np.full((N,N),.84,'f')
    rnd=np.random.default_rng(32)
    def noise(width,height=N):
        small=rnd.standard_normal((height,width),dtype='f')
        if width==height==N: return small
        i=np.arange(N,dtype='f')*(width-1)/N
        j=np.arange(N,dtype='f')*(height-1)/N
        return sample(small,i[None,:],j[:,None]).astype('f')
    micro=noise(N)
    grit=noise(840,840)
    broad=noise(242,242)
    streak=noise(866,88)
    large=noise(82,82)
    groups={}
    for f in faces:
        groups.setdefault(f.style,[]).append(f)
    # Shade batches of charts with the same surface construction together.
    for style,grp in groups.items():
        for step in range(0,len(grp),320):
            ff=grp[step:step+320]
            row=[]
            polygons=[]
            ao=[]
            for f in ff:
                x,y,w,h=f.rect
                a,U,W,n,l,k=f.frame
                x0,y0=x-pad,y-pad
                nx,ny=w+2*pad,h+2*pad
                mat,hexcol=colors[f.c]
                code=[int(hexcol[i:i+2],16) for i in (0,2,4)]
                dy,dx=f.ao.shape
                row.append([x0,y0,nx,ny,l,k,*a,*U,*W,*n,*code,f.gain,f.part=='Rubble',f.c=='glass',mat=='TeamColor',mat=='Paint',f.c in ('dish','ivory','dome'),dx,dy,len(ao),mat=='Metal'])
                ao.extend(f.ao.ravel())
                if style in ('facet','petal'):
                    uv=[((q-a).dot(U),(q-a).dot(W)) for q in f.p]
                    polygons.append(uv+[uv[-1]]*(4-len(uv)))
            params=np.array(row,'f')
            length=(params[:,2]*params[:,3]).astype('i')
            ids=np.repeat(np.arange(len(row),dtype='i'),length)
            table=params.T[:,ids].T
            i0,j0,nx,ny,w,h,ox,oy,oz,ux,uy,uz,vx,vy,vz,xx,yy,zz,cr,cg,cb,gain,ruin,glass,team,painted,white,dx,dy,offset,metal=table.T
            n=np.arange(len(ids))-(np.cumsum(length)-length)[ids]
            ix=(n%nx.astype('i')).astype('i')
            iy=(n//nx.astype('i')).astype('i')
            I=i0.astype('i')+ix
            J=j0.astype('i')+iy
            u=sat((ix-pad+.5)/(nx-2*pad)).astype('f')
            v=sat((iy-pad+.5)/(ny-2*pad)).astype('f')
            x=u*w
            y=v*h
            X=ox+x*ux+y*vx
            Y=oy+x*uy+y*vy
            Z=oz+x*uz+y*vz
            aa=np.maximum(.0036,.54*(w/(nx-2*pad)+h/(ny-2*pad)))
            # Bilinear lookup in each chart's local light grid.
            i=u*(dx-1)
            j=v*(dy-1)
            ic=np.minimum(np.floor(i),dx-2)
            jc=np.minimum(np.floor(j),dy-2)
            ao=np.array(ao,'f')
            k=(offset+ic+dx*jc).astype('i')
            l=k+dx.astype('i')
            shadow=lerp(lerp(ao[k],ao[k+1],i-ic),lerp(ao[l],ao[l+1],i-ic),j-jc)
            g=micro[J,I]
            q=grit[J,I]
            t=broad[J,I]
            b=large[J,I]
            streaks=streak[J,I]
            edge=np.minimum(np.minimum(x,w-x),np.minimum(y,h-y))
            if polygons:
                pp=np.array(polygons,'f')
                edge=w+h
                for a in range(4):
                    ax,ay=pp[ids,a-1].T
                    bx,by=pp[ids,a].T
                    dist=((x-ax)*(ay-by)+(y-ay)*(bx-ax))/np.maximum(1e-7,np.sqrt((ax-bx)**2+(ay-by)**2))
                    edge=np.where((ax==bx)&(ay==by),edge,np.minimum(edge,abs(dist)))
            ink,bump=treatment(style,x,y,w,h,aa,g,q)
            if style=='grid':
                ink-=np.where(painted==1,23.,0.)
            if style=='window': ink+=4
            # Panel joints along the rim and between moulded radome triangles.
            if style in ('petal','facet'):
                edgeink=band(edge,.0027 if style=='facet' else .0036,aa)
                ink-=edgeink*(22 if style=='facet' else 32)
                bump-=edgeink*.32
            # Chalking, fine sand, paint flakes, water staining and earth splash.
            wall=1-np.abs(zz)
            water=(sat(1-abs(X+.905)*4.86)*sat(1-abs(Y+.876)*21)*sat((.445-Z)*8.)
                  +sat(1-abs(Y-.445)*4.83)*sat(1-abs(X-.861)*14)*sat((1.04-Z)*7.))
            streak_mask=sat(.53*streaks+.18*t+.26*q+.31)*wall
            mud=sat((.284-Z+.047*b+.037*t+.023*q+.012*g)*4.3)
            wear=sat((.018-edge)/.016)
            chip=wear*sat(1.52*q+.69*g+.46*t-.52)*sat(np.minimum(w,h)*35)
            sun=sat(zz)*painted*(1.-ruin)
            pigment=(g*5.8+q*6.2+t*6.0+b*4.4+streaks*wall*3.9)*(1.-.60*white-.66*glass+.53*ruin)
            stain=streak_mask*(10*painted+52*water)+mud*(28+14*streak_mask+8*t)
            weather=(pigment+sun*5-stain+(wear*6+chip*(17-68*painted))*(1-white)+ink)
            weather-=ruin*(19+20*sat(b*.88+t*.46)+g*3.5)
            # TeamColor stores the variation separately from its neutral factor.
            exposure=(1.-shadow*.47)*(1.+(gain-1.)*(1.-.52*white))
            for c,base in enumerate((cr,cg,cb)):
                val=(base+weather+mud*(3-c*2.2)+painted*(c-1)*3.7)
                val=lerp(val,(249+weather*.90),team)*exposure
                val=lerp(val,[124.,108.,87.][c],sat(.27*mud+.086*ruin))
                rgb[J,I,c]=np.clip(val/255.,.045,1)
            height[J,I]=bump+.058*chip+.064*g+.084*q-.17*wear
            rough[J,I]=np.clip(.832+.051*t+.040*q+.061*mud+.057*ruin-.14*metal-.455*glass+.041*shadow,.29,.987)
    def half(img):
        return (img[::2,::2]+img[::2,1::2]+img[1::2,::2]+img[1::2,1::2])*.25
    # Tangent-space relief is derived from the exact same seam and grit masks.
    gy,gx=np.gradient(half(height))
    normal=np.stack((-gx*.72,-gy*.72,np.ones_like(gx)),axis=2)
    normal=normal/np.sqrt(np.sum(normal*normal,axis=2))[:,:,None]*.5+.5
    rough=half(rough)
    rgh=np.stack((rough,rough,rough),axis=2)
    log('albedo, roughness and relief baked')
    return rgb,rgh,normal

def texture(name,array,color=False):
    h,w=array.shape[:2]
    im=bpy.data.images.new(name,width=w,height=h,alpha=False,float_buffer=False)
    im.colorspace_settings.name='sRGB' if color else 'Non-Color'
    rgba=np.ones((h,w,4),dtype='f')
    rgba[:,:,:3]=array
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im
def surface_materials(atlas):
    albedo=texture('Lab coating',atlas[0],True)
    roughness=texture('Lab roughness',atlas[1])
    normal=texture('Lab normal',atlas[2])
    mats={}
    for name in ('Paint','Olive','Dark','Metal','Glass','TeamColor'):
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        m.use_backface_culling=False
        tree=m.node_tree
        link=tree.links.new
        bs=tree.nodes.get('Principled BSDF')
        def tex(im):
            q=create_node(tree,'ShaderNodeTexImage')
            q.image=im
            return q.outputs['Color']
        al=tex(albedo)
        if name=='TeamColor':
            mix=create_node(tree,'ShaderNodeMixRGB',blend_type='MULTIPLY')
            mix.inputs[0].default_value=1.
            mix.inputs[1].default_value=linear('9a9a9a')
            link(al,mix.inputs[2])
            al=mix.outputs[0]
            m.diffuse_color=linear('9a9a9a')
        link(al,bs.inputs['Base Color'])
        split=create_node(tree,'ShaderNodeSeparateColor')
        link(tex(roughness),split.inputs[0])
        link(split.outputs[1],bs.inputs['Roughness'])
        bs.inputs['Metallic'].default_value=0.
        nm=create_node(tree,'ShaderNodeNormalMap')
        link(tex(normal),nm.inputs['Color'])
        link(nm.outputs[0],bs.inputs['Normal'])
        mats[name]=m
    return mats

def pack_maps(filename):
    # Preserve a lossless tangent map in the JPEG export. Point each material at
    # the same three texture records and set an explicit, replaceable team tint.
    path=OUT/filename
    stream=path.read_bytes()
    length=struct.unpack_from('<I',stream,12)[0]
    gl=json.loads(stream[20:20+length])
    payload=stream[28+length:]
    normal=bytes(bpy.data.images['Lab normal'].packed_file.data)
    assert normal[:4]==b'\x89PNG'
    images=gl['images']
    index=next(k for k,q in enumerate(images) if q['name']=='Lab normal')
    images[index]['mimeType']='image/png'
    blocks=bytearray()
    for i,b in enumerate(gl['bufferViews']):
        start=b.get('byteOffset',0)
        raw=normal if i==images[index]['bufferView'] else payload[start:start+b['byteLength']]
        b['byteOffset']=len(blocks)
        b['byteLength']=len(raw)
        blocks.extend(raw)
        blocks.extend(bytes((-len(blocks))%4))
    gl['buffers'][0]['byteLength']=len(blocks)
    tex=gl['textures']
    for mat in gl['materials']:
        pbr=mat['pbrMetallicRoughness']
        if mat['name']=='TeamColor':
            pbr['baseColorFactor']=linear('9a9a9a')
        for record in [pbr['baseColorTexture'],pbr['metallicRoughnessTexture'],mat['normalTexture']]:
            record['index']=tex[record['index']]['source']
    gl['textures']=[next(t for t in tex if t['source']==i) for i in range(len(images))]
    meta=json.dumps(gl,separators=(',',':')).encode()
    meta+=b' '*((-len(meta))%4)
    head=struct.pack('<4s4I',b'glTF',2,28+len(meta)+len(blocks),len(meta),0x4e4f534a)
    result=head+meta+struct.pack('<II',len(blocks),0x004e4942)+blocks
    assert len(result)<5000000
    path.write_bytes(result)

def inspect_export(filename):
    with open(filename,'rb') as f:
        head=f.read(12)
        n,tag=struct.unpack('<II',f.read(8))
        gl=json.loads(f.read(n))
    log('GLB bytes',os.stat(filename).st_size)
    assert not any(gl.get(k) for k in ('cameras','lights','animations','skins'))
    assert len(gl['images'])==len(gl['textures'])==3
    assert [q['mimeType'] for q in gl['images']].count('image/jpeg')==2
    assert len(gl['materials'])==6 and os.stat(filename).st_size<5000000
    tint=next(m for m in gl['materials'] if m['name']=='TeamColor')
    assert np.allclose(tint['pbrMetallicRoughness']['baseColorFactor'],linear('9a9a9a'))
    log('images',gl['images'])
    log('glTF nodes',gl['nodes'])
    log('image bytes',[gl['bufferViews'][i['bufferView']]['byteLength'] for i in gl['images']])
def export_lab():
    bpy.ops.object.select_all(action='DESELECT')
    for ob in [root]+list(objects.values()): ob.select_set(True)
    target='research-lab.glb'
    bpy.ops.export_scene.gltf(filepath=str(OUT/target),export_format='GLB',export_yup=True,
        use_selection=True,export_apply=True,export_materials='EXPORT',
        export_image_format='JPEG',export_jpeg_quality=91,export_image_quality=91,
        export_texcoords=True,export_normals=True,export_animations=False,
        export_lights=False,export_cameras=False,export_skins=False,export_morph=False,
        export_extras=False,export_tangents=False)
    pack_maps(target)



def verify():
    global objects,scene
    target=str(OUT/'research-lab.glb')
    inspect_export(target)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=target)
    bpy.context.view_layer.update()
    ob=bpy.data.objects
    assert set(ob.keys())==set(state_names+['ResearchLab'])
    objects={k:ob[k] for k in state_names}
    triangles=0
    allpts=[]
    def coords(o):
        return [o.matrix_world @ v.co for v in o.data.vertices]
    for o in ob:
        log(o.name,'parent',o.parent.name if o.parent else None,'pivot',list(o.matrix_world.translation))
        if o.type=='MESH':
            assert o.parent==ob['ResearchLab'] and len(o.data.uv_layers)==1
            assert (o.matrix_world.translation-pivots[o.name]).length<1.e-5
            o.data.calc_loop_triangles()
            tris=len(o.data.loop_triangles)
            triangles+=tris
            points=np.array(coords(o))
            allpts.extend(points)
            log('  ',tris,'triangles',points.min(0),points.max(0),'materials',[m.name for m in o.data.materials])
            assert min(poly.area for poly in o.data.polygons)>1.e-10
            if o.name=='Rubble': assert points[:,2].max()<=.5
            if o.name=='Scaffold': assert 1.4<points[:,2].max()<1.6
        else:
            assert o.name=='ResearchLab' and o.type=='EMPTY' and o.parent is None
            assert o.matrix_world.translation.length<1.e-6
    a=np.array(allpts)
    log('Total',triangles,'Bounds',a.min(0),a.max(0),'Size',np.ptp(a,axis=0))
    assert 8000<=triangles<=16000 and np.max(np.abs(a[:,:2]))<=1.5
    assert np.min(np.ptp(a[:,:2],axis=0))>=2.98 and a[:,2].min()==0 and a[:,2].max()<=2.60
    log('Materials',list(bpy.data.materials.keys()))
    log('Images',[(i.name,tuple(i.size)) for i in bpy.data.images])
    assert sorted(tuple(i.size) for i in bpy.data.images)==[(1024,1024),(1024,1024),(2048,2048)]
    # Sweep against fixed aerials, except for the mating surfaces of the bearing.
    o=ob['Masts']
    p=coords(o)
    static=BVHTree.FromPolygons(p,[list(f.vertices) for f in o.data.polygons])
    o=ob['Dish']
    p=coords(o)
    cen=o.matrix_world.translation
    assert max((v-cen).xy.length for v in p)+max(abs(cen.x),abs(cen.y))<1.5
    f=[list(poly.vertices) for poly in o.data.polygons if max(p[i].z for i in poly.vertices)>1.99]
    for deg in range(0,360,2):
        rot=Matrix.Rotation(radians(deg),3,'Z')
        test=BVHTree.FromPolygons([rot@(v-cen)+cen for v in p],f)
        assert not static.overlap(test), ('dish clearance',deg)
    log('Dish clearance passed')
    # Measure the tint as a fraction of occupied pixels in an orthographic top view.
    p=[]
    polys=[]
    tints=[]
    for k in ('Base','Masts','Dish'):
        o=ob[k]
        off=len(p)
        p.extend(coords(o))
        for poly in o.data.polygons:
            polys.append([v+off for v in poly.vertices])
            tints.append(o.data.materials[poly.material_index].name=='TeamColor')
    bvh=BVHTree.FromPolygons(p,polys)
    num=den=0
    for x in range(400):
        for y in range(400):
            k=bvh.ray_cast((x*.0075-1.49625,y*.0075-1.49625,4),(0,0,-1))[2]
            if k is not None:
                den+=1
                num+=int(tints[k])
    log('TeamColor top visibility',round(num/den*100,3),'%')
    assert .08<=num/den<=.12

if '--verify' not in sys.argv:
    unwrap()
    light_bake()
    assemble(surface_materials(paint()))
    export_lab()
verify()
if '--verify' not in sys.argv:
    studio('--quick' in sys.argv)
log('Done')
