"""Run with Blender 5.3.1 in background mode. No external assets or libraries.
The build pass makes the meshes and bakes the atlas. A second Blender process
checks the binary, stages the imported meshes, and renders the two proofs.
"""
import bpy, bmesh, math, os, sys, random, time, json, struct, zlib, subprocess
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import numpy as np
from math import pi, sin, cos, sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
OUT = 'glide-strike-silo.glb'
V = Vector
Z = V((0,0,1))
X = V((1,0,0))
Y = V((0,1,0))
R = random.Random(2371)
def log(*a): print(*a,flush=True)

# Finishes share a single atlas and the six in-game materials.
colors = {}
def finish(group,rough,**entries):
    for name,col in entries.items():
        colors[name] = (group, tuple(bytes.fromhex(col)), rough)
finish('Paint',.80, tan='b7a481',khaki='a79270',desert='bcaa8c', brown='887656',rim='c9b99b',
       shale='95866f',earth='88735b',coyote='9e8661',gabion='b5a483',gravel='958670',
       cement='a49277',pad='988975',cap='b3a389',ply='947c59',ivory='cdc6b2',white='d1cec2',grey='a7a295')
finish('Dark',.66,black='20201e',coal='31312c',grille='383932',steel='474941',dark='373933',rubber='292824')
finish('Metal',.53,alloy='7c7c70',zinc='99998b',iron='616254',bright='b4b0a1',rail='6d6c62')
finish('Olive',.81,canvas='6b6b4d',od='595d45',green='717157',web='444735')
finish('Glass',.30,glass='31454c',lens='dddac9')
finish('TeamColor',.77,team='9a9a9a')

cy = -.345
names = ['Base','HatchL','HatchR','Missile','Radar','Masts','Scaffold','Rubble']
origins = {k:(0,0,0) for k in names}
origins.update(Missile=(0,cy,0),Radar=(-.655,1.31,1.51))
parts = {k:[] for k in names}
active = 'Base'
def part(name):
    global active
    active=name
def check(label):
    log(label, {k:sum(len(t[0])-2 for t in parts[k]) for k in names if parts[k]})
def face(pts,c,fx=''):
    vs = tuple(V(p) for p in pts)
    parts[active].append((vs,c,fx))
def bridge(a,b,c,fx='',skip=()):
    for i in range(len(a)):
        if i in skip: continue
        j=(i+1)%len(a)
        face([a[i],a[j],b[j],b[i]],c if isinstance(c,str) else c[i],fx)
def loft(a,b,c,fx='',cap=True,top=None,topfx='',bottom=True):
    bridge(a,b,c,fx)
    if cap: face(b,top or c,topfx)
    if bottom: face(a[::-1],c)
def rect(x,y,w,d,b=0,ang=0):
    u,v=w/2,d/2
    pts=[(-u,-v),(u,-v),(u,v),(-u,v)] if not b else [(-u+b,-v),(u-b,-v),(u,-v+b),(u,v-b),(u-b,v),(-u+b,v),(-u,v-b),(-u,-v+b)]
    return [(x+i*cos(ang)-j*sin(ang),y+j*cos(ang)+i*sin(ang)) for i,j in pts]
def flat(p,z): return [(x,y,z) for x,y in p]
def slab(p,z,h,c,**kw): loft(flat(p,z),flat(p,z+h),c,**kw)
def box(x,y,z,w,d,h,c,b=0,ang=0,**kw):
    slab(rect(x,y,w,d,b,ang),z-h/2,h,c,**kw)
def ring2(x,y,r,n,offset=0):
    return [(x+r*cos(i*2*pi/n+offset), y+r*sin(i*2*pi/n+offset)) for i in range(n)]
def collar(r,z,h,c,n=24,**kw): slab(ring2(0,cy,r,n,pi/n),z,h,c,**kw)
def hole(a,b,z,c,fx=''):
    # inner then outer, top facing
    bridge(flat(b,z),flat(a,z),c,fx)
def band(x,y,ri,ro,z,h,c,n=16,off=0):
    a,b=[ring2(x,y,r,n,off) for r in (ri,ro)]
    hole(a,b,z+h,c)
    bridge(flat(b,z),flat(b,z+h),c)
    bridge(flat(a,z+h),flat(a,z),c)
def frame(a,b,along=None):
    a,b=V(a),V(b)
    n=(b-a).normalized()
    if along is None: along=Z if abs(n.z)<.96 else Y
    v=n.cross(V(along)).normalized()
    u=v.cross(n)
    return a,b,u,v
def beam(a,b,w,c,d=None,along=None,ends=True,fx=''):
    a,b,u,v=frame(a,b,along)
    u*=w*.5
    v*=(d or w)*.5
    p=(-u-v,u-v,u+v,-u+v)
    loft([a+i for i in p],[b+i for i in p],c,fx,ends,bottom=ends)
def rod(a,b,r,c,n=8,r2=None,ends=True,off=0,fx=''):
    a,b,u,v=frame(a,b)
    p=[u*cos(i*2*pi/n+off)+v*sin(i*2*pi/n+off) for i in range(n)]
    loft([a+i*r for i in p],[b+i*(r if r2 is None else r2) for i in p],c,fx,ends,bottom=ends)
def wire(pts,r=.008,c='rubber',n=4):
    for a,b in zip(pts[:-1],pts[1:]): rod(a,b,r,c,n,ends=False,off=pi/4)
def bolt(x,y,z,r=.018,c='iron',n=6):
    p=ring2(x,y,r,n)
    loft(flat(p,z),flat(p,z+.009),c,bottom=False)
def plate_xy(p,z,c,fx=''): face(flat(p,z),c,fx)

# The shaft is continuous between the foot and the sill. Four courses of
# battered concrete surround it, capped by a metal deck and two slideways.
def foundation():
    box(0,0,.022,4,4,.044,'earth',.058,cap=False,bottom=False)
    # Let the missile start on the underside datum, even through the apron.
    outer=rect(0,0,4,4,.058)
    inner=ring2(0,cy,.49,8,-5*pi/8)
    hole(inner,outer,.044,'pad','paving')
    bridge(flat(inner,.044),flat(inner,0),'coal')
    def octa(x,y,b,z): return flat(rect(0,cy,x*2,y*2,b),z)
    courses=[(1.315,1.23,.48,.042),(1.315,1.23,.48,.14),(1.265,1.205,.465,.18),
             (1.023,.956,.425,.975),(1.02,.946,.409,1.025),(1.052,.967,.415,1.04),
             (1.052,.967,.415,1.113),(.999,.925,.40,1.133)]
    loops=[octa(*p) for p in courses]
    for i,(a,b) in enumerate(zip(loops[:-1],loops[1:])):
        bridge(a,b,['earth','cap','cement','shale','dark','khaki','rim'][i],
               ['','', 'cast','', '', 'plate',''][i])
    # Subdivide the top edges to match the round opening
    top=[]
    for i,a in enumerate(loops[-1]):
        for j in range(3): top.append(V(a).lerp(V(loops[-1][(i+1)%8]),j/3))
    opening=ring2(0,cy,.67,24,-5*pi/8)
    bridge(top,flat(opening,1.133),'shale')
    bridge(flat(opening,1.133),flat(opening,.042),'coal','well')
    collar(.68,.043,.009,'black',bottom=False)
    band(0,cy,.53,.607,.054,.115,'steel',16)
    band(0,cy,.606,.671,.99,.143,'steel',24,pi/24)
    for i in range(8):
        a=i*pi/4
        box(.618*cos(a),cy+.618*sin(a),.6,.048,.055,.84,'iron',ang=a)
    # Reinforcing walls that flare out toward the ground.
    for s in (-1,1):
        for k in (-1,1):
            def brace(w,d,x,y,z,clip):
                return flat(rect(x*s,cy+y*k,w,d,clip),z)
            low=brace(.286,.54,.748,1.025,.105,.045)
            high=brace(.196,.311,.626,.85,1.047,.028)
            bridge(low,high,'khaki','cast')
            face(high,'cap')
            beam((.748*s,cy+k*1.303,.145),(.626*s,cy+k*1.021,1.037),.116,'shale',.025,X)
            beam((.748*s,cy+k*1.322,.194),(.626*s,cy+k*1.036,.988),.073,'rim',.018,X)
    # Heavy sloping louvred face and projecting blast cheeks
    a=V((0,cy-1.237,.221)); b=V((0,cy-.996,.929))
    out=V((0,-.947,.32))
    beam(a,b,1.053,'brown',.134,X,fx='plate')
    beam(a.lerp(b,.12)+out*.077,a.lerp(b,.91)+out*.077,.897,'dark',.034,X)
    for s in (-1,1):
        for i in range(7):
            p=a.lerp(b,.167+i*.111)+out*.106
            box(s*.222,p.y,p.z,.397,.102,.037,'iron' if i%2 else 'steel')
    for x in [-.451,0,.451]:
        beam(a.lerp(b,.08)+out*.123+X*x,a.lerp(b,.944)+out*.123+X*x,.051,'khaki',.084,X)
    for s in (-1,1):
        box(.342*s,-1.829,.048,.28,.248,.014,'iron',top='grille',topfx='drain')
    for s in (-1,1):
        # Recessed receiving aprons with a clear path under the sliding leaves
        x=s*1.378
        box(x,cy,1.002,.715,1.64,.141,'brown',.075,fx='plate')
        box(x,cy,1.075,.723,1.559,.047,'dark',.055)
        box(x,cy,1.102,.551,1.423,.027,'team',.047,topfx='bed')
        for j in (-1,1):
            box(x,cy+j*.561,1.12,.669,.052,.029,'iron')
            box(x,cy+j*.561,1.135,.666,.023,.006,'zinc')
            box(1.628*s,cy+j*.645,.551,.144,.194,.806,'khaki',fx='plate')
            box(1.628*s,cy+j*.645,.127,.205,.25,.168,'shale')
            beam((1.616*s,cy+j*.644,.56),(1.616*s,cy+j*.3,.945),.075,'iron')
        box(1.711*s,cy,1.12,.063,1.441,.126,'khaki',fx='plate',topfx='plate')
        for j in [-1,0,1]:
            box(1.67*s,cy+j*.457,1.147,.058,.106,.112,'steel')
    for k in (-1,1):
        y=cy+k*.836
        box(0,y,1.077,3.6,.198,.117,'brown',.044,fx='plate')
        box(0,y,1.147,3.58,.15,.041,'coal')
        box(0,y,1.185,3.532,.064,.074,'iron',fx='plate',top='zinc')
        for j in [-1,1]:
            box(0,y+j*.069,1.179,3.532,.019,.033,'alloy')
        for s in (-1,1):
            box(1.738*s,y,1.214,.14,.206,.145,'khaki',.02,topfx='plate')
            box(1.64*s,y,1.211,.046,.103,.089,'dark')
            for j in range(4):
                box(s*(.22+j*.4),y+k*.102,1.085,.085,.044,.113,'iron')
    for s in [-1,1]:
        for k in [-1,1]:
            # small carriage locks just outside the sliding envelope
            box(1.182*s,cy+k*.955,1.106,.383,.064,.092,'khaki',fx='plate')
            for i in [-1,1]:
                box(1.182*s+.155*i,cy+k*.969,1.107,.042,.071,.12,'iron')
                bolt(1.182*s+.155*i,cy+k*.969,1.167,.014,'zinc',5)

def hatch(s):
    part('HatchL' if s<0 else 'HatchR')
    # Construct positive half in local plan view, then mirror about the seam
    def p(h,cut,gap=.009):
        return [(gap,cy-h),(h-cut,cy-h),(h,cy-h+cut),(h,cy+h-cut),(h-cut,cy+h),(gap,cy+h)]
    def points(h,cut,z,gap=.009): return flat(p(h,cut,gap),z)
    box(.007,cy,1.161,.014,1.45,.03,'rubber')
    tiers=[(.745,.248,1.141),(.753,.25,1.169),(.753,.25,1.227),(.724,.24,1.248)]
    layer=[points(*v) for v in tiers]
    face(layer[0][::-1],'steel')
    for a,b,c in zip(layer,layer[1:],['dark','khaki','rim']): bridge(a,b,c)
    face(layer[-1],'iron')
    slab(p(.696,.246,.019),1.248,.015,'brown',top='tan',topfx='hatch')
    # Worn annular wear plates, with a separate inset centre and seal
    def arc(r,z):
        end=math.acos(.035/r)
        return [(r*cos(-end+2*end*i/16),cy+r*sin(-end+2*end*i/16),z) for i in range(17)]
    def hoop(r1,z1,r2,z2,c):
        a=arc(r1,z1); b=arc(r2,z2)
        for i in range(16): face([a[i],a[i+1],b[i+1],b[i]],c)
    hoop(.658,1.264,.64,1.269,'steel')
    hoop(.64,1.269,.623,1.276,'bright')
    hoop(.623,1.276,.477,1.276,'rail')
    hoop(.477,1.276,.464,1.267,'dark')
    hoop(.464,1.267,.438,1.274,'iron')
    face(arc(.438,1.274),'desert','inset')
    for i in range(8):
        a=(i+.5)*pi/8-pi/2
        bolt(.555*cos(a),cy+.555*sin(a),1.276,.026,'coal')
        bolt(.555*cos(a),cy+.555*sin(a),1.285,.015,'bright')
        if i>0:
            q=i*pi/8-pi/2
            box(.547*cos(q),cy+.547*sin(q),1.277,.13,.009,.004,'steel',ang=q,bottom=False)
    for k in [-1,1]:
        for j in (0,1):
            x=.402+j*.228
            y=cy+k*(.613-j*.216)
            box(x,y,1.279,.123,.066,.039,'steel',ang=k*(-pi/4))
            box(x,y,1.296,.063,.078,.02,'khaki',ang=k*(-pi/4))
        for x in [.177,.595]:
            box(x,cy+k*.733,1.233,.154,.129,.061,'brown',top='cap')
            box(x,cy+k*.781,1.248,.119,.085,.041,'iron')
        box(.071,cy+k*.717,1.255,.115,.089,.058,'alloy')
    box(.029,cy,1.278,.044,1.39,.026,'iron',top='alloy')
    for k in (-1,1):
        box(.082,cy+.236*k,1.285,.042,.313,.025,'khaki',top='rim')
    if s<0:
        parts[active]=[([V((-q.x,q.y,q.z)) for q in reversed(f)],c,fx) for f,c,fx in parts[active]]
    coords=np.array([tuple(p) for f,c,fx in parts[active] for p in f])
    origins[active]=tuple((coords.max(0)+coords.min(0))*.5)

def payload():
    part('Missile')
    collar(.128,0,.759,'ivory',12,fx='plate')
    for z,h,r,c in [(0,.064,.145,'steel'),(.127,.048,.133,'rail'),(.53,.033,.133,'brown'),(.73,.05,.131,'iron')]:
        collar(r,z,h,c,12,bottom=False)
    # Graphic lifting-body silhouette with a graphite prow
    def profile(z,a,b,shift):
        return [(x,cy+y+shift,z) for x,y in [(0,-b),(a*.55,-b*.49),(a,b*.82),(a*.65,b),(-a*.65,b),(-a,b*.82),(-a*.55,-b*.49)]]
    a=profile(.772,.221,.106,0); b=profile(1.007,.084,.061,-.026); d=profile(1.112,.016,.018,-.045)
    face(a[::-1],'dark')
    bridge(a,b,['ivory','grey','dark','grey','dark','grey','ivory'])
    bridge(b,d,'coal')
    face(d,'steel')
    part('Base')

def guard(a,b,height,bays,c='iron'):
    a,b=V(a),V(b)
    for i in range(bays+1):
        p=a.lerp(b,i/bays)
        beam(p,p+Z*height,.014,c,ends=False)
    for v in [.49,1]:
        beam(a+Z*(height*v),b+Z*(height*v),.012,c,ends=False)
def hvac(x,y,z,w,d,h):
    for k in (-1,1):
        box(x+w*.35*k,y,z+.019,.039,d*.87,.038,'dark')
    box(x,y,z+.036+h/2,w,d,h,'desert',.016,fx='case',top='rim',topfx='plate')
    box(x,y-d/2-.004,z+.036+h/2,w*.81,.012,h*.67,'grille',fx='vent')
    box(x+w/2+.003,y,z+.036+h/2,.011,d*.68,h*.64,'grille',fx='vent')
    rod((x,y,z+h+.033),(x,y,z+h+.051),min(w,d)*.41,'steel',12)
    plate_xy(ring2(x,y,min(w,d)*.37,12),z+h+.052,'grille','fan')
def module(x,y,z,w,d,h,shade):
    box(x,y,z+h/2,w,d,h,shade,fx='rib',top='rim',topfx='roof')
    for k in (-1,1):
        for j in (-1,1):
            box(x+k*(w/2-.028),y+j*(d/2-.025),z+h/2,.069,.069,h+.012,'khaki',fx='plate')
        for t in (.028,h-.029):
            box(x,y+k*d/2,z+t,w,.044,.061,'khaki',fx='plate')
            box(x+w*k/2,y,z+t,.039,d,.059,'khaki',fx='plate')
    box(x,y,z+h+.009,w+.058,d+.054,.042,'desert',.025,top='rim',topfx='roof')
def window(x,y,z,w,k=0):
    if k:
        box(x,y,z,.04,w+.045,.23,'brown')
        box(x+.022,y,z,.015,w,.179,'glass',fx='pane')
        box(x+.062,y,z+.121,.144,w+.058,.02,'cap')
        for j in (-.2,.2): box(x+.031,y+w*j,z,.019,.013,.183,'alloy')
    else:
        box(x,y,z,w+.044,.036,.216,'brown')
        box(x,y-.023,z,w,.016,.172,'glass',fx='pane')
        box(x,y-.061,z+.12,w+.064,.156,.021,'grey')
        for j in (-.21,.21): box(x+w*j,y-.035,z,.014,.021,.183,'rim')
def station():
    module(-.655,1.306,.048,1.553,.916,.638,'khaki')
    module(-.655,1.306,.706,1.51,.894,.683,'tan')
    module(.818,1.335,.049,1.35,.833,.979,'desert')
    for x,w in [(-1.051,.516),(-.296,.575)]:
        window(x,.857,1.119,w)
    window(.098,1.307,1.136,.57,1)
    window(1.502,1.31,.721,.544,1)
    # Blast door, runners, latch bar and entrance canopy
    x=1.012
    box(x,.9,.417,.685,.081,.74,'brown',fx='plate')
    box(x,.852,.4,.579,.041,.712,'coal')
    for k in [-1,1]:
        box(x+.134*k,.824,.394,.253,.029,.668,'iron',fx='door')
        box(x+.314*k,.829,.406,.056,.126,.724,'tan',fx='plate')
        beam((x+.29*k,.824,.55),(x+.29*k,.655,.81),.02,'steel')
    box(x,.789,.373,.332,.023,.042,'dark')
    box(x,.785,.786,.749,.118,.101,'khaki',fx='plate')
    box(x,.751,.839,.756,.292,.045,'team',topfx='plate')
    box(.548,.892,.567,.111,.068,.19,'dark')
    box(.548,.851,.567,.085,.025,.16,'iron',fx='plate')
    box(x,.743,.083,.71,.243,.072,'shale')
    # Sun-bleached roof hatches, air handling plant and off-centre cable duct
    for xx in (.45,1.119):
        box(xx,1.338,1.077,.578,.681,.045,'khaki',.044)
        box(xx,1.338,1.102,.535,.647,.027,'team' if xx>1 else 'cap',.048,topfx='roof')
    hvac(.457,1.383,1.119,.411,.396,.178)
    for k in (-1,1):
        box(1.119,1.33+.208*k,1.123,.167,.018,.023,'iron')
    wire([(.659,1.438,1.202),(.79,1.438,1.202),(.818,1.438,1.084),(.818,1.731,1.084),
          (.818,1.819,1.01),(.818,1.819,.126)],.023,'steel',6)
    box(.193,1.338,1.161,.112,.682,.116,'alloy',fx='case',topfx='tray')
    # Downpipe manifolds and the external service ladder
    for k in (-1,1):
        wire([(.299+k*.044,1.174,1.239),(.299+k*.044,.994,1.239),(.299+k*.044,.835,1.071),
              (.299+k*.044,.835,.291),(.299+k*.044,.747,.186)],.019,'iron',6)
    for x1 in (1.097,1.284):
        beam((1.591,x1,.096),(1.591,x1,1.208),.019,'iron')
        beam((1.591,x1,1.208),(1.478,x1,1.079),.018,'iron')
        for z in [.188,.913]: box(1.551,x1,z,.101,.018,.021,'iron')
    for i in range(10):
        beam((1.591,1.097,.142+i*.106),(1.591,1.284,.142+i*.106),.016,'alloy',ends=False)
    guard((.181,1.745,1.064),(1.484,1.745,1.064),.166,4)
    guard((1.49,1.748,1.064),(1.49,1.326,1.064),.166,1)
    guard((-.063,1.751,1.412),(-1.397,1.751,1.412),.138,4)
    for x in (-1.297,-.013):
        box(x,1.311,1.433,.222,.722,.033,'grey',.023,topfx='roof')
    # Small wall-mounted AC with a dirty drip track on the rear wall
    for x in [-1.164,-.241]:
        box(x,1.823,.976,.373,.16,.19,'tan',fx='case',top='cap')
        box(x,1.908,.976,.313,.015,.13,'grille',fx='vent')
def dome():
    x,y,_=origins['Radar']
    rod((x,y,1.414),(x,y,1.512),.537,'shale',20,.502,fx='plate')
    part('Radar')
    rod((x,y,1.509),(x,y,1.623),.501,'desert',20,fx='plate')
    rod((x,y,1.606),(x,y,1.638),.51,'steel',24)
    bm=bmesh.new()
    bmesh.ops.create_icosphere(bm,subdivisions=3,radius=.518)
    for f in bm.faces:
        vs=[v.co.copy()+V((x,y,1.742)) for v in f.verts]
        pts=[]
        for a,b in zip(vs,vs[1:]+vs[:1]):
            if a.z>=1.631: pts.append(a)
            if (a.z>=1.631)!=(b.z>=1.631):
                pts.append(a.lerp(b,(1.631-a.z)/(b.z-a.z)))
        if len(pts)>2: face(pts,'white','dome')
    bm.free()
    part('Base')

def dish(origin,direction,r):
    d=V(direction).normalized()
    a,b,u,v=frame(origin,V(origin)+d*r)
    p=[u*cos(i*pi/5)+v*sin(i*pi/5) for i in range(10)]
    lip=[a+d*r*.31+k*r for k in p]
    back=[a+k*(r*.228) for k in p]
    bridge(back,lip,'alloy')
    for i in range(10):
        face([a+d*.005,lip[i],lip[(i+1)%10]],'desert')
    tip=a+d*r*.877
    for i in (0,3,7): beam(lip[i],tip,.007,'steel',ends=False)
    rod(tip-d*.012,tip+d*.018,.015,'dark',5)
def mast(x,y,height,s):
    box(x,y,.147,.241,.221,.205,'shale',.02)
    box(x,y,.267,.226,.223,.055,'steel')
    top=height-.577
    def p(i,t):
        a=i*2*pi/3+pi/2
        r=.116-t*.074
        return V((x+r*cos(a),y+r*sin(a),.277+(top-.277)*t))
    for i in range(3):
        rod(p(i,0),p(i,1),.017,'steel',5,.011,False)
        for j in range(7):
            beam(p(i+(j%2),j/7),p(i+1-(j%2),(j+1)/7),.012,'iron',ends=False)
            if j%2==0: beam(p(i,j/7),p(i+1,j/7),.012,'steel',ends=False)
    rod((x,y,top-.026),(x,y,top+.033),.069,'iron',6)
    rod((x,y,top),(x,y,height-.228),.022,'iron',6,.016)
    rod((x,y,height-.236),(x,y,height),.01,'dark',5,.004)
    for i in range(2):
        z=top+.107+i*.114
        box(x,y,z,.327 if i==0 else .204,.015,.015,'alloy')
        for j in [-1,1]: box(x+j*(.129-.05*i),y,z,.009,.099,.01,'iron')
    box(x+s*.067,y-.046,top-.242,.072,.078,.377,'grey',fx='plate')
    loc=(x-s*.133,y-.071,top-.161)
    beam((x,y,top-.177),loc,.035,'iron')
    dish(loc,(-.78*s,-.67,.49),.152 if s>0 else .13)
    anchors = [(1.875*s,.197,.356),(1.9*s,1.905,.588),(.589*s,1.844,1.109 if s>0 else 1.472)]
    for j,q in enumerate(anchors):
        pt=V(q)
        if j==2: pt.y=1.746
        beam((x,y,top-.064),pt,.007,'steel',ends=False)
        beam(pt,pt.lerp(V((x,y,top-.064)),.071),.015,'iron')
def towers():
    part('Masts')
    mast(-1.627,1.514,2.986,-1)
    mast(1.683,1.513,2.791,1)
    part('Base')

def truss():
    # Twin side trusses on a wide pivot, external ram sleeves and cable looms
    a=V((-1.308,-1.54,1.405))
    b=V((-1.308,.529,2.107))
    t=(b-a).normalized()
    n=X.cross(t)
    def p(s,h,u): return a.lerp(b,u)+X*(.194*s)+n*(h*.121)
    for s in [-1,1]:
        x=a.x+.19*s
        low=flat(rect(x,-1.512,.205,.356),.052)
        high=flat(rect(x,-1.54,.114,.14),1.405)
        loft(low,high,'khaki',fx='plate')
        rod((x-.082,a.y,a.z),(x+.082,a.y,a.z),.112,'iron',10)
        rod((x-.089,a.y,a.z),(x+.089,a.y,a.z),.064,'khaki',8)
        rod((x-.099,a.y,a.z),(x+.099,a.y,a.z),.035,'dark',8)
        for h in [-1,1]:
            beam(p(s,h,0),p(s,h,1),.043,'khaki' if h==1 else 'steel',.054,X,fx='plate')
        for i in range(7):
            h=1 if i%2==0 else -1
            beam(p(s,h,i/7),p(s,-h,(i+1)/7),.026,'iron',.033,X,False)
            beam(p(s,1,i/7),p(s,-1,i/7),.023,'brown',ends=False)
        beam(p(s,1,1),p(s,-1,1),.045,'tan')
        for u in (.238,.62,.931):
            beam(p(s,1,u)+n*.014,p(s,1,u)+n*.053,.082,'steel',.084,X)
        wire([p(s,1,u)+n*.065 for u in (0,.238,.439,.62,.78,.931,1)],.014,'rubber')
        # Hinged lower support and polished inner rod
        foot=V((a.x+s*.272,-1.476,1.251))
        end=p(s*1.29,0,.604)
        mid=foot.lerp(end,.581)
        box(foot.x,foot.y,1.247,.135,.149,.154,'brown')
        rod(foot,mid,.053,'khaki',8)
        rod(mid,mid.lerp(foot,.109),.058,'steel',8)
        rod(mid,end,.029,'bright',8)
        rod(end-X*.063,end+X*.063,.054,'iron',8)
    for i in range(8):
        beam(p(-1,-1,i/7),p(1,-1,i/7),.034,'iron',ends=False)
        if i in (0,3,6,7):
            beam(p(-1,1,i/7),p(1,1,i/7),.044,'khaki')
    rod(p(-1,0,1),p(1,0,1),.066,'steel',10)
    for s in (-1,1):
        rod(p(s*.53,0,1),p(s*.88,0,1),.091,'brown',8)
    wire([p(0,-1,.031),p(0,-1,.77),p(0,0,1)],.017)

def gabion(x,y,w,d,z,h):
    # Slight spreading of the fabric between mesh cells, with an uneven fill
    base=rect(x,y,w-.023,d-.023,.022)
    rim=rect(x,y,w-.012,d-.012,.019)
    low=flat(base,z)
    top=flat(rim,z+h)
    bridge(low,top,R.choice(['gabion','gabion','desert','tan']),'mesh')
    inner=[(a*.65+x*.35,b*.65+y*.35,z+h+R.uniform(.001,.016)) for a,b in rim]
    bridge(top,inner,'gravel','stones')
    face(inner,'gravel','stones')
def fence(a,b,h,bays):
    a,b=V(a),V(b)
    for i in range(bays+1):
        p=a.lerp(b,i/bays)
        beam(p,p+Z*h,.023,'iron')
        beam(p+Z*h,p+Z*(h+.076)+V((0,-.033,0)),.013,'steel',ends=False)
    for i in range(1,bays*4):
        if i%4:
            p=a.lerp(b,i/(bays*4))
            beam(p+Z*.015,p+Z*h,.006,'alloy',ends=False)
    for t in (.07,.35,.65,1):
        beam(a+Z*h*t,b+Z*h*t,.009,'iron',ends=False)
    wire([a+Z*(h+.064)-Y*.027,b+Z*(h+.064)-Y*.027],.006,'dark')
def light(x,y,z):
    rod((x,y,.044),(x,y,.223),.063,'brown',6)
    rod((x,y,.206),(x,y,z),.023,'iron',6,.016)
    box(x,y,z,.285,.034,.039,'dark')
    for k in [-1,1]:
        xx=x+k*.077
        box(xx,y,z+.056,.134,.085,.091,'steel')
        box(xx,y-.045,z+.05,.111,.011,.063,'lens',fx='lamp')
        box(xx,y-.043,z+.106,.141,.062,.013,'iron')
    box(x,y-.03,.324,.078,.065,.109,'shale')
def tank():
    x=1.555
    z=.397
    def p(y): return (x,y,z)
    rod(p(-.882),p(.19),.224,'khaki',16,ends=False,fx='tank')
    for s in (-1,1):
        y=-.346+s*.536
        rod(p(y),p(y+s*.061),.224,'desert',16,.173)
        rod(p(y+s*.061),p(y+s*.066),.156,'shale',12)
        rod(p(y+s*.066),p(y+s*.078),.086,'desert',10)
        y=-.346+s*.339
        rod(p(y-.028),p(y+.028),.239,'iron',16)
        box(x,y,.134,.437,.129,.174,'cement',fx='cast')
        box(x,y,.232,.398,.09,.12,'steel')
    bolt(x,-.544,.617,.081,'steel',10)
    rod((x,-.544,.624),(x,-.544,.665),.054,'alloy',8)
    wire([(x,.267,z),(x,.402,z),(x+.19,.412,z),(x+.19,.416,.111),(1.534,.531,.111),(1.293,.531,.111)],.024,'iron',6)
    wire([(x-.053,-.967,z),(x-.053,-1.057,z),(x-.053,-1.057,.22),(x-.203,-1.192,.22)],.019,'dark',6)
    # Auxiliary generator next to the flight line
    box(1.531,.656,.249,.478,.372,.373,'od',.014,fx='case',top='green',topfx='plate')
    box(1.777,.655,.26,.022,.285,.211,'grille',fx='vent')
    box(1.538,.655,.457,.487,.377,.039,'green',topfx='roof')
def drum(x,y,z,r,h):
    a=V((x-h*.49,y,z));b=a+X*(h*.98)
    rod(a,b,r*.74,'rubber',12,fx='spool')
    for k in [-1,1]:
        p=V((x+k*h/2,y,z))
        rod(p-X*.015,p+X*.015,r,'ply',12,fx='plate')
        rod(p-X*.021,p+X*.021,r*.385,'iron',8)
        rod(p-X*.028,p+X*.028,r*.189,'black',7)
def crate(x,y,z,w,d,h,c='od',a=0):
    def pt(u,v):return x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a)
    box(x,y,z+h/2,w,d,h,c,ang=a,fx='case',topfx='plate')
    for k in [-1,1]:
        box(*pt(k*w*.32,0),z+h*.53,w*.092,d+.014,h*1.05,'web' if c=='od' else 'brown',ang=a)
def perimeter():
    for s in [-1,1]:
        for j in range(9):
            y=-1.765+j*.441
            gabion(1.887*s,y,.225,.436,.044,.382 if (j>=7 or j==0) else R.uniform(.334,.379))
            if j>=7 or j==0:
                gabion(1.884*s,y,.224,.429,.426,.262)
        for i in range(3):
            gabion((.795+i*.389)*s,-1.862,.389,.263,.044,.365 if i==2 else R.uniform(.315,.354))
            if i==2: gabion(1.574*s,-1.868,.381,.254,.409,.273)
    for j in range(8):
        gabion(-1.547+j*.442,1.892,.441,.216,.044,.332)
    # Wickets and compact service yard
    fence((.915,-1.863,.383),(1.378,-1.863,.383),.286,2)
    fence((-.905,-1.863,.383),(-1.369,-1.863,.383),.286,2)
    fence((1.873,.278,.399),(1.873,1.063,.399),.278,2)
    fence((-1.873,-.35,.399),(-1.873,.756,.399),.29,3)
    for s in [-1,1]:
        box(s*.586,-1.867,.271,.086,.194,.454,'cement')
        box(s*.586,-1.867,.509,.096,.191,.031,'iron')
    light(1.727,-1.512,1.185)
    light(-1.744,.795,1.482)
    tank()
    drum(1.424,-1.408,.241,.194,.195)
    crate(1.051,-1.508,.047,.358,.314,.244,'od',.106)
    crate(1.043,-1.496,.309,.277,.222,.174,'od',-.088)
    crate(-.985,-1.547,.045,.226,.246,.193,'coyote',-.137)
    # Weatherproof disconnect box and exposed conduits on the battered wall
    for s in [-1,1]:
        for i in [0,1]:
            wire([(s*(.912+.069*i),-1.269,.83),(s*(.969+.069*i),-1.359,.61),
                  (s*(1.054+.069*i),-1.406,.555),(s*(1.187+.069*i),-1.397,.323)],.018,'iron',5)
        box(s*.94,-1.299,.822,.236,.156,.243,'brown',ang=s*.45,fx='plate')
        box(s*.973,-1.369,.826,.196,.055,.206,'khaki',ang=s*.45,fx='case')
    # Side runs under the hatch extensions
    for i in range(3):
        wire([(-1.531+i*.062,.874,.253),(-1.531+i*.062,.218,.235),
              (-1.531+i*.062,-.728,.247),(-1.353,-1.166+i*.082,.315)],.026,'iron' if i==1 else 'dark',6)
    for y in [-.619,.036,.618]:
        box(-1.486,y,.308,.236,.044,.041,'khaki')
    box(-1.511,-.338,.585,.419,.783,.364,'od',.025,fx='case',topfx='vent')

def scaffold():
    part('Scaffold')
    box(0,0,.021,4,4,.042,'earth',.068,top='pad',topfx='paving',bottom=False)
    a=rect(0,cy,2.58,2.358,.45)
    b=rect(0,cy,2.269,2.087,.422)
    c=ring2(0,cy,.734,8,-5*pi/8)
    bridge(flat(a,.042),flat(b,.599),'cement','cast')
    hole(c,b,.599,'cap','form')
    bridge(flat(c,.599),flat(c,.043),'dark','well')
    collar(.74,.043,.012,'black',8)
    band(0,cy,.701,.764,.597,.033,'iron',16)
    for i in range(16):
        t=2*pi*i/16
        x,y=.793*cos(t),cy+.793*sin(t)
        beam((x,y,.583),(x,y,R.uniform(.726,1.009)),.014,'iron',ends=False)
    # Stages keyed to partly raised rear prefab walls
    box(0,1.274,.121,2.91,.944,.168,'shale',.04,topfx='form')
    for x,w,h in [(-.949,1.009,.982),(.053,.922,.982),(.983,.902,.633)]:
        box(x,1.654,.21+h/2,w,.078,h,'tan',fx='rib')
        box(x,1.654,.223+h,w,.106,.052,'brown')
    for x in (-1.447,-.468,.538,1.447):
        for y in [.871,1.661]:
            box(x,y,.707,.059,.068,1.009,'iron')
        beam((x,.869,1.206),(x,1.662,1.206),.053,'khaki')
    box(-1.451,1.278,.695,.07,.71,.99,'desert',fx='rib')
    box(-.976,.879,.68,.928,.074,.95,'khaki',fx='rib')
    window(-.975,.823,.897,.532)
    for x in [-1.377,1.377]:
        def p(i,j,z):return (x+.152*j,-1.642+i*.694,z)
        for j in [-1,1]:
            for i in range(6):
                beam(p(i,j,.045),p(i,j,1.51),.029,'iron',ends=False)
                if i<5:
                    z1,z2=(.236,1.044) if i%2 else (1.044,.236)
                    beam(p(i,j,z1),p(i+1,j,z2),.022,'alloy',ends=False)
                for z in (.495,1.127):
                    if j==1: beam(p(i,-1,z),p(i,1,z),.05,'iron',ends=False)
            for z in (.223,.572,1.105,1.426):
                beam(p(0,j,z),p(5,j,z),.022,'alloy',ends=False)
        for z in (.527,1.164):
            for k in (-1,1):
                box(x+k*.073,-.197,z,.137,2.896,.038,'ply',topfx='plank')
    for y,z in [(-1.601,.508),(.711,1.138)]:
        for i in range(5):
            x=-1.22+i*.61
            box(x,y,.758,.029,.03,1.448,'iron')
            if i<4:
                beam((x,y,.14),(x+.61,y,z),.027,'alloy',ends=False)
        for v in [.339,z,1.451]:box(0,y,v,2.46,.032,.028,'iron')
        for j in (-1,1):box(0,y+j*.068,z+.026,2.449,.118,.037,'ply',topfx='plank')
    for x in (.537,.761):
        beam((x,-1.924,.044),(x,-1.53,.778),.025,'iron')
    for j in range(6):
        t=(j+1)/7
        beam((.537,-1.924+t*.394,.043+t*.734),(.76,-1.924+t*.394,.043+t*.734),.023,'alloy')
    for i in range(4):
        box(1.785,.38,.064+i*.055,.271,1.453,.049,'tan' if i<3 else 'team',ang=.023*i,topfx='rib')
    for i in range(3):
        crate(-1.781,.496*i-.452,.043,.318,.454,.263,'od' if i else 'coyote')
    drum(-.642,-1.819,.19,.148,.24)
    for y in (.82,1.648):
        box(0,y,1.222,2.991,.066,.045,'khaki')

def rubble():
    part('Rubble')
    box(0,0,.019,4,4,.038,'earth',.091,top='earth',topfx='wreck',bottom=False)
    def mound(x,y,dx,dy,h,c,n=10):
        a=[];b=[]
        for j in range(n):
            t=j*2*pi/n
            u=dx*cos(t);v=dy*sin(t)
            size=R.uniform(.73,1.0)
            a.append((x+u*size,y+v*size,.039))
            b.append((x+u*.49,y+v*.53,.04+h*R.uniform(.55,.88)))
        bridge(a,b,c,'stones')
        for i in range(n):
            face([b[i],b[(i+1)%n],(x,y,h+.039)],c,'stones')
    mound(-.272,.329,1.69,1.593,.44,'earth',14)
    mound(.559,-.424,1.352,1.275,.361,'gravel',13)
    mound(-1.044,-.721,.916,1.18,.27,'gravel')
    for k in [-1,1]:
        for j in range(4):
            mound(k*1.69,-1.442+j*.941,.29,.519,R.uniform(.095,.169),'gravel',7)
    # Spalled wall fragments, opened out and buckled
    def panel(x,y,z,w,d,a,h,c):
        def q(u,v,j):
            return (x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),j)
        for i in range(3):
            u=-w/2+w*i/3
            v=-w/2+w*(i+1)/3
            b=[q(u,-d*.5,z+h[i]),q(v,-d*.5,z+h[i+1]),q(v,d*.5,z+h[i+1]-.044),q(u,d*.5,z+h[i]-.044)]
            bottom=[V(p)-Z*.027 for p in b]
            bridge(bottom,b,'brown',skip=([3] if i else [])+([1] if i!=2 else []))
            face(bottom[::-1],'brown')
            face(b,c,'rib')
            beam(b[0],b[1],.033,'iron',ends=False)
    panel(-.633,1.339,.126,1.913,.596,-.199,[.012,.207,.016,.107],'khaki')
    panel(.867,.935,.132,1.443,.722,.4,[.119,.371,.081,.035],'tan')
    panel(-1.384,.183,.145,1.31,.491,1.297,[.059,.193,0,.113],'desert')
    panel(.076,-1.489,.136,1.42,.48,.171,[.002,.156,.014,.085],'khaki')
    panel(1.527,-.504,.123,1.365,.427,1.41,[.015,.218,.006,.093],'team')
    # Part of the circular door remains readable in the debris
    for s in (-1,1):
        a=R.uniform(-.62,.676)+s*.505
        m=Matrix.Rotation(a,3,'Z')@Matrix.Rotation(-s*.214,3,'Y')
        p=V((s*.191,-.039+s*.226,.358))
        pts=[p+m@V((s*.68*cos(k*pi/12),s*.68*sin(k*pi/12),0)) for k in range(-6,5 if s<0 else 7)]
        loft([i-Z*.099 for i in pts],pts,'dark',top='shale',topfx='hatch')
        beam(pts[0],pts[-1],.032,'alloy')
        for k in range(len(pts)-1):
            a=(pts[k]-p)*.86+p
            b=(pts[k+1]-p)*.86+p
            beam(a,b,.042,'steel',.085,along=Z,ends=False)
            if k%2: bolt(a.x,a.y,a.z+.022,.022,'iron',5)
    for j in range(47):
        t=2*pi*j/47
        x=cos(t)*R.uniform(1.03,1.751)
        y=sin(t)*R.uniform(1.123,1.689)
        z=R.uniform(.045,.106)
        k=R.uniform(.043,.129)
        a=R.uniform(0,pi)
        low=flat(rect(x,y,k*2,k*1.36,ang=a),.039)
        high=[(u+.028,v,R.uniform(z+.031,z+k+.044)) for u,v in rect(x,y,k*1.38,k*.98,ang=a)]
        loft(low,high,R.choice(['earth','cement','shale','brown','iron','cap']),bottom=False)
    for j in range(12):
        x=R.uniform(-1.49,1.49); y=R.choice([-1,1])*R.uniform(.784,1.426)
        beam((x,y,.107),(x+R.uniform(-.362,.362),y+.418,R.uniform(.135,.399)),.057,'steel',.066)
    # Collapsed triangular communications tower
    a=V((-1.782,-1.51,.221)); b=V((.419,-.613,.484))
    def p(i,t):
        theta=pi/2+i*2*pi/3
        return a.lerp(b,t)+(Z*sin(theta)+V((-.378,.926,0))*cos(theta))*(.117-.058*t)
    for i in range(3):
        beam(p(i,0),p(i,1),.023,'iron')
        for j in range(6):
            beam(p(i+j%2,j/6),p(i+1-j%2,(j+1)/6),.016,'alloy',ends=False)
    beam(b,(1.117,-.361,.416),.037,'steel')
    for j in (0,.33,.66,1):
        beam(p(0,j),p(1,j),.018,'steel')
    # Scatter fractured masonry on the surfaces of the individual heaps.
    ground=acceleration(['Rubble'])
    for i in range(178):
        x=R.uniform(-1.86,1.86);y=R.uniform(-1.86,1.86)
        pt,n,_,_=ground.ray_cast((x,y,1),-Z)
        if pt is None or pt.z>.477:continue
        r=R.uniform(.026,.103)
        q=R.uniform(.44,1.05)
        ring=[(a,b,pt.z+R.uniform(-.019,.013)) for a,b in rect(x,y,1.8*r,q*r,ang=R.uniform(0,pi))]
        top=(x+r*.22,y+r*.19,pt.z+r*R.uniform(.46,1.03))
        c=R.choice(['shale','earth','cement','cap','iron','brown','dark'])
        for j in range(4):
            face([ring[j-1],ring[j],top],c)
        face(ring[::-1],c)
    for x,y in [(-.85,-.831),(1.178,.56),(-.796,1.287)]:
        pts=[(x-.21,y-.36,.19),(x-.14,y,.425),(x+.239,y+.129,.371),(x+.348,y+.325,.131)]
        wire(pts,.021,'rubber')
    dish((-1.414,-1.218,.229),(.27,-.76,.721),.155)
    part('Base')

def design():
    foundation()
    hatch(-1)
    hatch(1)
    payload()
    station()
    dome()
    towers()
    truss()
    perimeter()
    scaffold()
    rubble()
    check('Design triangles')

def empty_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def basic_mat(name):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    return m,bs
def construct(atlas=None):
    root=bpy.data.objects.new('GlideStrikeSilo',None)
    bpy.context.collection.objects.link(root)
    mats={}
    for c in colors:
        k=colors[c][0] if atlas else c
        if k in mats:continue
        mat,bs=basic_mat(k)
        mats[k]=mat
        bs.inputs['Base Color'].default_value=(*((np.array(colors[c][1])/255)**2.2),1)
        bs.inputs['Roughness'].default_value=colors[c][2]
        bs.inputs['Metallic'].default_value={'Metal':.48,'Dark':.22,'Glass':.22}.get(colors[c][0],0)
        if atlas: link_maps(mat,bs,atlas)
    for name,fs in parts.items():
        me=bpy.data.meshes.new(name)
        obj=bpy.data.objects.new(name,me)
        bpy.context.collection.objects.link(obj)
        obj.parent=root
        obj.location=origins[name]
        vs=[];polys=[];slots={};mi=[];indices={}
        for f,c,fx in fs:
            key=colors[c][0] if atlas else c
            if key not in slots:
                slots[key]=len(slots)
                me.materials.append(mats[key])
            mi.append(slots[key])
            poly=[]
            for v in f:
                pt=tuple(v)
                if pt not in indices:
                    indices[pt]=len(vs)
                    vs.append(v-obj.location)
                poly.append(indices[pt])
            polys.append(poly)
        me.from_pydata(vs,[],polys)
        me.polygons.foreach_set('material_index',np.asarray(mi,dtype=np.int32))
        if atlas:
            uv=me.uv_layers.new(name='UVMap')
            uv.data.foreach_set('uv',np.asarray(uvs[name],dtype=np.float32).ravel())
        me.update()
        if name in ('Scaffold','Rubble'): obj.hide_render=True

def environment():
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=9
    scene.cycles.max_bounces=4
    scene.cycles.use_denoising=True
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=-.54
    world=bpy.data.worlds.new('Sky')
    scene.world=world
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.794,.879,1,1)
    bg.inputs[1].default_value=1.03
    bpy.ops.object.light_add(type='SUN',location=(-5,-4,9))
    sun=bpy.context.object
    sun.data.energy=4.85
    sun.data.angle=.043
    sun.data.color=(1,.922,.811)
    sun.rotation_euler=V((.573,.411,-1.073)).to_track_quat('-Z','Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,-.002))
    ground=bpy.context.object
    m,bs=basic_mat('Sand (render only)')
    ground.data.materials.append(m)
    nodes=m.node_tree.nodes
    links=m.node_tree.links
    bs.inputs['Roughness'].default_value=.958
    pos=nodes.new('ShaderNodeTexCoord').outputs['Object']
    def noise(freq,detail,rough):
        node=nodes.new('ShaderNodeTexNoise')
        links.new(pos,node.inputs['Vector'])
        node.inputs['Scale'].default_value=freq
        node.inputs['Detail'].default_value=detail
        node.inputs['Roughness'].default_value=rough
        return node.outputs['Fac']
    coarse=noise(1.397,8,.743)
    grains=noise(79,3,.688)
    mix=nodes.new('ShaderNodeMixRGB')
    mix.inputs[0].default_value=.52
    links.new(coarse,mix.inputs[1]); links.new(grains,mix.inputs[2])
    ramp=nodes.new('ShaderNodeValToRGB')
    links.new(mix.outputs[0],ramp.inputs[0])
    r=ramp.color_ramp
    r.elements[0].position=.283
    r.elements[0].color=(.066,.042,.028,1)
    r.elements[1].position=.706
    r.elements[1].color=(.495,.376,.234,1)
    r.elements.new(.493).color=(.232,.159,.09,1)
    links.new(ramp.outputs[0],bs.inputs['Base Color'])
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.35
    bump.inputs['Distance'].default_value=.018
    links.new(mix.outputs[0],bump.inputs['Height'])
    links.new(bump.outputs[0],bs.inputs['Normal'])
    bpy.ops.object.camera_add()
    cam=bpy.context.object
    scene.camera=cam
    cam.data.type='ORTHO'
    return scene,cam
def render(quick=False,states=True):
    scene,cam=environment()
    ang=math.radians(50)
    az=math.radians(31)
    direc=V((cos(ang)*sin(az),-cos(ang)*cos(az),sin(ang)))
    right=V((cos(az),sin(az),0))
    cam.rotation_euler=(-direc).to_track_quat('-Z','Y').to_euler()
    def shoot(path,w,h,width,aim):
        cam.location=direc*18+Z*aim
        cam.data.ortho_scale=width
        scene.render.resolution_x=w
        scene.render.resolution_y=h
        if quick:
            scene.cycles.samples=4
            scene.render.resolution_percentage=70
        scene.render.filepath=str(HERE/path)
        bpy.ops.render.render(write_still=True)
    for k in names:
        bpy.data.objects[k].hide_render=k in ['Scaffold','Rubble']
    shoot('preview.png',1408,1344,6.538,1.075)
    if states:
        for k in names:
            bpy.data.objects[k].hide_render=k not in ['Scaffold','Rubble']
        bpy.data.objects['Scaffold'].location=-right*2.987
        bpy.data.objects['Rubble'].location=right*2.987
        shoot('preview-states.png',2048,960,12.46,.39)

# Texture baker. Project a unique island for each flat panel, orient long edges
# along the packing rows, and allocate more samples to hero surfaces. All maps
# use the same islands. The hidden construction and wreck sets have separate AO.
N=2048
uvs={k:[] for k in names}
def charts():
    out=[]
    for name,fs in parts.items():
        for f,c,fx in fs:
            a=f[0]
            n=(f[1]-a).cross(f[2]-a).normalized()
            assert n.length>.9, (name,f)
            if abs(n.z)<.80 and fx in ('rib','cast','mesh','well','door','vent','pane','case'):
                u=Z.cross(n).normalized()
            elif abs(n.z)>.992 and fx in ('paving','bed','roof','fan','hatch','inset','drain'):
                u=Y.cross(n).normalized()
            else:
                u=max((v-f[i-1] for i,v in enumerate(f)),key=lambda v:v.length_squared).normalized()
                u=(u-n*u.dot(n)).normalized()
            v=n.cross(u)
            coords=[((q-a).dot(u),(q-a).dot(v)) for q in f]
            l,b=map(min,zip(*coords))
            co=[(x-l,y-b) for x,y in coords]
            w,h=map(max,zip(*co))
            assert min(w,h)>.000001
            factor=1 if fx else .62
            if n.z<-.91: factor*=.49
            if name in ('Scaffold','Rubble'): factor*=.68
            if min(w,h)<.036: factor*=.56
            if fx in ('vent','case','dome','plate','plank','lamp'): factor*=1.12
            if fx=='stones' and name=='Base': factor*=.84
            if fx in ('mesh','hatch','stones','fan','rib','inset','bed','pane','roof'): factor*=1.68
            if name.startswith('Hatch'): factor*=1.40
            if fx in ('paving','wreck'): factor*=.49
            if name=='Missile': factor*=1.12
            out.append(dict(name=name,col=c,fx=fx,n=n,u=u,v=v,p=a+l*u+b*v,
                       co=co,w=w,h=h,factor=factor,flip=w<h))
    return out
def pack(out):
    pad=2
    def attempt(scale):
        rows=[]
        todo=[]
        for a in out:
            k=a['factor']*scale
            i,j=[max(2,math.ceil(a[wh]*k)) for wh in ('w','h')]
            a['pw'],a['ph']=i,j
            if i<j:i,j=j,i
            todo.append((j+pad*2,i+pad*2,a))
        ymax=0
        for h,w,a in sorted(todo,key=lambda t:(t[0],t[1]),reverse=True):
            r=next((r for r in reversed(rows) if r[0]+w<=N and h<=r[2]),None)
            if r is None:
                r=[0,ymax,h]
                rows.append(r)
                ymax+=h
            a['x']=r[0]+pad
            a['y']=r[1]+pad
            r[0]+=w
        return ymax<=N
    lo,hi=5,300
    for i in range(11):
        mid=(lo+hi)/2
        if attempt(mid):lo=mid
        else: hi=mid
    assert attempt(lo)
    log('Packed',len(out),'panels at',round(lo,1),'base texels per tile')
    for a in out:
        for x,y in a['co']:
            s,t=x/a['w']*a['pw'],y/a['h']*a['ph']
            if a['flip']: s,t=a['ph']-t,s
            uvs[a['name']].append(((a['x']+s)/N,(a['y']+t)/N))
    return pad
def acceleration(group):
    points=[]; polygons=[]
    for name in group:
        for f,c,fx in parts[name]:
            polygons.append(tuple(range(len(points),len(points)+len(f))))
            points.extend(f)
    return BVHTree.FromPolygons(points,polygons,epsilon=0)
def ambient(a,tree):
    # Low discrepancy cosine-weighted samples, interpolated in the face plane
    w,h=a['pw'],a['ph']
    cols,rows=max(1,math.ceil(w/4)),max(1,math.ceil(h/4))
    oc=np.zeros((rows,cols),np.float32)
    n,u,v=a['n'],a['u'],a['v']
    origin=a['p']+n*.0024
    dx=u*(a['w']/cols)
    dy=v*(a['h']/rows)
    k=12 if w*h>72 else 6
    rays=[]
    for i in range(k):
        phase=2.39996*i+.32
        r=sqrt((i+.5)/k)
        rays.append(n*sqrt(1-r*r)+r*(u*cos(phase)+v*sin(phase)))
    cast=tree.ray_cast
    for j in range(rows):
        p=origin+(j+.5)*dy+dx*.5
        for i in range(cols):
            val=0
            for ray in rays:
                d=cast(p,ray,.495)[3]
                if d is not None:val+=1/(1+d*9.5)
            oc[j,i]=val/k
            p+=dx
    return oc
def clamp(a):
    return np.clip(a,0.,1.)
def sample(table,x,y):
    x0=np.floor(x).astype(np.int32); y0=np.floor(y).astype(np.int32)
    i=x-x0; j=y-y0
    return (table[y0,x0]*(1-i)+table[y0,x0+1]*i)*(1-j)+(table[y0+1,x0]*(1-i)+table[y0+1,x0+1]*i)*j
rng=np.random.default_rng(1714)
table=rng.uniform(-1,1,(514,514)).astype('f')
def noise(x,y):
    return sample(table,x%511,y%511)
def tile(x,t):
    return abs((x+.5*t)%t-.5*t)
def line(distance,width,blur=.004):
    return clamp(.5+(width-abs(distance))/blur)
def field(ch,ao,pad):
    # Texel centre coordinates, physical edge distance, and contact term.
    w,h=ch['pw'],ch['ph']
    y,x=np.mgrid[-pad:h+pad,-pad:w+pad].astype(np.float32)
    if ch['flip']:
        ij=(ch['y']+x)*N+ch['x']+h-1-y
    else:
        ij=(ch['y']+y)*N+ch['x']+x
    u=clamp((x+.5)/w);v=clamp((y+.5)/h)
    occ=sample(np.pad(ao,1,mode='edge'),u*ao.shape[1]+.5,v*ao.shape[0]+.5)
    s=u*ch['w'];t=v*ch['h']
    dist=np.full_like(s,10.)
    poly=ch['co']
    for i,(a,b) in enumerate(poly):
        du,dv=poly[i-1][0]-a,poly[i-1][1]-b
        dist=np.minimum(dist,((s-a)*dv-(t-b)*du)/max(math.hypot(du,dv),.000001))
    group,col,rough=colors[ch['col']]
    attrs=(ij,s,t,np.maximum(0,dist),occ,ch['w'],ch['h'],ch['n'].z,rough,
           *[ch['p'][i]+s*ch['u'][i]+t*ch['v'][i] for i in range(3)],
           *col, R.uniform(-1,1), int(ch['name']=='Rubble'),int(group=='TeamColor'))
    buf=np.empty((len(attrs),s.size),np.float32)
    for i,src in enumerate(attrs):
        buf[i,:]=src.ravel() if isinstance(src,np.ndarray) else src
    return buf

def shade(data,fx,target):
    idx,s,t,edge,ao,w,h,nz,rough,x,y,z,r,g,b,tint,wreck,team=data
    # Continuous noise in world space plus local grain and vertical runoff
    a=x+.68*z
    d=y-.43*z
    broad=noise(a*5,d*5)
    grit=noise(a*34+9,d*34)
    grain=rng.normal(0,1,s.shape).astype('f')
    scratch=noise(a*83,d*92)
    streak=noise((x+y*.66)*42,z*3)
    speck=grain*.48+grit*.49+scratch*.41+broad*.36
    X0=np.minimum(s,w-s);Y0=np.minimum(t,h-t)
    u=s/w;v=t/h
    # Worn, sand-scoured edges and discontinuous flecks of exposed primer
    edgewear=clamp(1-edge/.014)
    fleck=clamp((speck-edge*48+.035)*2)
    chips=clamp((speck+.39*edgewear-1.08)*4)
    foot=clamp((.282-z+.115*grit+.086*broad)/.202)
    col=4.8*tint+7.7*broad+6.7*grit+6.4*grain+4.5*scratch
    col+=8.3*streak*(1-abs(nz))+23*fleck+8*edgewear-32*chips
    col-=foot*(17+8*grain+18*grit)
    col+=clamp(nz)*(6-6*team)-ao*63
    relief=(grit+grain*.46+scratch)*.052+fleck*.13-chips*.22
    gloss=.04*grain+grit*.038-.084*fleck+foot*.064
    if fx in ('cast','form','paving','wreck'):
        col+=grit*6+scratch*6+grain*4+broad*5
        relief+=grit*.137+grain*.12
        if fx=='cast':
            joints=line(tile(s,.417),.005,.008)
            ties=line(np.hypot(tile(s-.074,.246),tile(t-.094,.262)),.013,.006)
            col-=joints*39+ties*64+clamp(.15-v)*124
            col+=line(tile(s+.01,.417),.006,.006)*14
            relief-=joints*.46+ties*.6
        else:
            joint=line(np.minimum(tile(x+.112,.762),tile(y,.762)),.008,.011)
            col-=joint*40
            relief-=joint*.79
    elif fx=='mesh':
        # Fabric liner, wire grid and shadows of the wire
        pitch=.071
        seamx=tile(s,pitch)
        seamy=tile(z-.045,pitch)
        grid=np.minimum(seamx,seamy)
        shade=line(np.minimum(tile(s+.006,pitch),tile(z-.039,pitch)),.006)
        strand=line(grid,.0036,.004)
        col+=-50*shade-29*strand+line(grid,.0016,.002)*34
        col+=grain*6+grit*8+7*np.cos(s*132+grit*.676)
        col-=line(edge,.009,.006)*37
        relief+=.80*strand-.17*shade-.17*line(edge,.008)
        gloss-=strand*.23
    elif fx=='stones':
        # Cellular aggregate with irregular facets
        f=62+5*bool(np.mean(wreck)>.5)
        px=(x+.21*z)*f
        py=(y-.49*z)*f
        ix=np.floor(px);iy=np.floor(py)
        nearest=np.full_like(x,12)
        second=nearest.copy()
        val=0
        for i in (-1,0,1):
            for j in (-1,0,1):
                xx=ix+i;yy=iy+j
                vx=xx+.5+.475*noise(xx,yy)-px
                vy=yy+.5+.475*noise(yy+67,xx+164)-py
                score=vx*vx+vy*vy
                pick=nearest>score
                val=np.where(pick,noise(xx+33,yy+79)+vx*.5+vy*.74,val)
                second=np.minimum(second,np.maximum(score,nearest))
                nearest=np.minimum(score,nearest)
        dark=line(second-nearest,.092,.138)
        col+=val*35-dark*31+grain*9+grit*9-11
        relief+=.41*val-.35*dark+.14*grain
    elif fx=='rib':
        pitch=.091
        g0=tile(s+.019,pitch)
        stripe=line(g0,.013,.007)
        lower=clamp((.185-t+.049*grit)/.168)
        stain=clamp((.47-h+t)/.414)*clamp(.24+streak*.97)
        col+=-32*stripe-22*line(g0-.013,.004)+21*line(g0-.02,.004)
        col-=stain*36+lower*(22+grain*14)
        col+=grit*5+scratch*6
        relief-=.92*stripe
    elif fx in ('plate','case','door','well','bed','roof','inset','hatch','plank'):
        inset=np.minimum(np.minimum(w,h)*.143,.026)
        if fx=='inset': inset=.016
        rimline=line(edge-inset,.0041,.006)
        lip=line(edge-inset-.009,.0038,.006)
        large=(np.minimum(w,h)>.087)
        col+=large*(-59*rimline+22*lip-23*line(edge,.004))
        relief+=large*(-.61*rimline+.13*lip)
        holes=line(np.hypot(X0-inset*1.55,Y0-inset*1.55),.009)*large
        col-=holes*69
        relief-=holes*.39
        if fx in ('case','door','well','plate'):
            seam=line(tile(s,.418),.004,.006)*(w>.593)
            col-=seam*46
            col-=clamp(.11-v)*169
            relief-=.59*seam
        if fx in ('bed','door','roof'):
            inner=edge>.043
            rivets=line(np.hypot(tile(s-.058,.134),Y0-.058),.008)
            col-=inner*58*rivets
            relief-=.48*rivets
            if fx=='bed':
                # Parallel scuffing on the exposed slide tables
                rails=line(tile(t-.064,.176),.005)
                col+=inner*(noise(s*4,t*127)*9+6*grit-29*rails)
                relief-=inner*rails*.35
            if fx=='roof':
                col+=9*noise(s*87,t*3)+grit*4
                col-=clamp((1-v)*4)*clamp(.4+streak)*14
        if fx in ('inset','hatch'):
            rad=np.hypot(x,y-cy)
            grip=line(tile(y-cy+.058,.116),.006,.004)*(edge>.032)
            groove=line(rad-.376,.005,.006)
            seam=line(abs(x)-.129,.007)
            holes=line(np.hypot(abs(x)-.103,tile(y-cy+.062,.123)),.008)
            col+=6*noise(s*3,t*167)-31*grip-62*groove-51*seam-61*holes
            relief-=.49*grip+.7*groove+.71*seam+.4*holes
        if fx=='plank':col+=10*noise(s*4,t*231)
    elif fx=='dome':
        col=2.2*tint+3*broad+2.1*grit+2.4*grain-ao*39
        joint=line(edge,.0027,.0048)
        col-=joint*33+clamp((1.83-z)/.19)*6
        relief=.014*grain-joint*.235
    elif fx=='pane':
        col=2.1*grain+v*13-24*(1-v)+tint*3-24*ao+12*edgewear
        relief=.012*grain
    elif fx=='fan':
        xx=u-.5; yy=v-.5
        rr=np.hypot(xx,yy)
        phi=np.arctan2(xx,yy)+rr
        blades=(np.cos(8*phi)>.02)*(rr<.409)
        mesh=line(tile(rr,.073),.007,.013)
        hub=rr<.125
        col+=37*blades-27+mesh*56+53*hub
        relief+=blades*.31+mesh*.58
    elif fx in ('drain','vent','lamp','tray','spool'):
        phase=s if fx in ('drain','spool','lamp') else t
        grooves=line(tile(phase,.029),.009,.006)
        col+=61*grooves-26
        relief+=grooves*.74
    if fx!='dome':
        col-=wreck*(17+23*broad+14*grit+32*ao)
    # A touch of cool grey in the dust. Keep the tint mask neutral.
    col*=np.minimum(1,.61+.005*g)
    sand=(7*foot+8*speck)*clamp((153-g)/91)*(1-team)
    red=r+col+sand;green=g+col+sand*.79;blue=b+col+sand*.5
    target[idx.astype(np.int32)]=np.stack((red,green,blue,rough+gloss,relief),axis=-1)

def png_bytes(pixels):
    def chunk(tag,payload):
        return struct.pack('>I',len(payload))+tag+payload+struct.pack('>I',zlib.crc32(tag+payload))
    h,w,channels=pixels.shape
    fmt=2 if channels==3 else 0
    header=struct.pack('>IIBBBBB',w,h,8,fmt,0,0,0)
    lines=b''.join(b'\0'+line.tobytes() for line in pixels[::-1])
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'IDAT',zlib.compress(lines,6))+chunk(b'IEND',b'')
def tex(name,pixels,color=False):
    # Use Blender's image loader for consistent colour management
    p=HERE/('.'+name+'.png')
    blob=png_bytes(np.uint8(np.clip(pixels,0,255)))
    p.write_bytes(blob)
    im=bpy.data.images.load(str(p))
    im.name=name
    if not color:im.colorspace_settings.name='Non-Color'
    im.pack()
    p.unlink()
    return im
def bake():
    out=charts()
    pad=pack(out)
    tree=acceleration(names[:6])
    trees={k:acceleration([k]) if k in names[-2:] else tree for k in names}
    maps=np.empty((N*N,5),dtype=np.float32)
    maps[:]=[129,117,97,.78,0]
    from collections import defaultdict
    jobs=defaultdict(list)
    for a in out:jobs[a['fx']].append(a)
    start=time.time()
    for fx,items in jobs.items():
        batch=[];count=0
        for j,a in enumerate(items):
            ao=ambient(a,trees[a['name']])
            buf=field(a,ao,pad)
            batch.append(buf)
            count+=buf.shape[1]
            if count>196608 or j+1==len(items):
                shade(np.concatenate(batch,axis=1),fx,maps)
                batch=[];count=0
        log('Baked',fx or 'plain',len(items),'faces at',round(time.time()-start,1),'s')
    maps=maps.reshape((N,N,5))
    base=tex('Desert',maps[:,:,:3],True)
    def reduce2(p):
        return (p[0::2,0::2]+p[1::2,0::2]+p[0::2,1::2]+p[1::2,1::2])*.25
    # Feed grayscale through the green socket for the glTF roughness channel.
    rough=reduce2(maps[:,:,3])
    rough=tex('Roughness',clamp(rough[:,:,None])*255)
    dy,dx=np.gradient(maps[:,:,4])
    dx=reduce2(dx)*1.31
    dy=reduce2(dy)*1.31
    normals=np.stack((-dx,-dy,np.ones_like(dx)),axis=-1)
    normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
    # The game gets a data PNG for normals, avoiding JPEG chroma subsampling.
    global relief_png
    relief_png=normal_png(normals)
    norms=tex('Relief',127.5+normals*127.5)
    return base,rough,norms

def link_maps(mat,bs,atlas):
    tree=mat.node_tree
    def node(type,x,y):
        n=tree.nodes.new(type)
        n.location=(x,y)
        return n
    color,rough,normal=[node('ShaderNodeTexImage',-879,332-374*i) for i in range(3)]
    for n,im in zip([color,rough,normal],atlas):n.image=im
    tree.links.new(color.outputs['Color'],bs.inputs['Base Color'])
    split=node('ShaderNodeSeparateColor',-416,-66)
    tree.links.new(rough.outputs[0],split.inputs[0])
    tree.links.new(split.outputs[1],bs.inputs['Roughness'])
    bump=node('ShaderNodeNormalMap',-393,-415)
    tree.links.new(normal.outputs[0],bump.inputs['Color'])
    tree.links.new(bump.outputs[0],bs.inputs['Normal'])

def export(atlas):
    bpy.ops.export_scene.gltf(filepath=str(HERE/OUT),export_format='GLB',export_image_format='JPEG',
           export_jpeg_quality=91,export_image_quality=91,export_materials='EXPORT',export_yup=True,
           export_apply=True,export_cameras=False,export_lights=False,export_animations=False,
           use_renderable=False,use_visible=False,export_texcoords=True,export_normals=True)

def normal_png(n):
    # Index a palette sampled more densely around the neutral normal.
    levels=np.array([-85,-57,-37,-24,-15,-9,-5,-2,0,2,5,9,15,24,37,57])
    def q(v):return np.digitize(v*127.5,(levels[:-1]+levels[1:])*.5)
    index=np.uint8(q(n[:,:,0])+16*q(n[:,:,1]))
    x,y=np.meshgrid(levels,levels)
    z=np.sqrt(127**2-x*x-y*y)
    rgb=np.uint8(np.stack([x,y,z],axis=-1)+128)
    def block(typ,b):
        return struct.pack('>I',len(b))+typ+b+struct.pack('>I',zlib.crc32(typ+b))
    h,w=index.shape
    data=b''.join(b'\x00'+row.tobytes() for row in index[::-1])
    return (b'\x89PNG\r\n\x1a\n'+block(b'IHDR',struct.pack('>IIBBBBB',w,h,8,3,0,0,0))+
            block(b'PLTE',rgb.tobytes())+block(b'IDAT',zlib.compress(data,9))+block(b'IEND',b''))

def glb_data():
    payload=Path(OUT).read_bytes()
    length=struct.unpack_from('<I',payload,12)[0]
    return json.loads(payload[20:20+length]),payload[28+length:]
def pack_normal():
    # Blender's JPEG option affects every texture. Replace only the normal
    # buffer view with the data PNG, preserving four-byte alignment.
    doc,old=glb_data()
    mi=doc['materials'][0]['normalTexture']['index']
    im=doc['images'][doc['textures'][mi]['source']]
    target=im['bufferView']
    im['mimeType']='image/png'
    # Consolidate identical image/sampler bindings emitted for each material.
    unique=[]
    for mat in doc['materials']:
        pbr=mat['pbrMetallicRoughness']
        for slot in (mat['normalTexture'],pbr['baseColorTexture'],pbr['metallicRoughnessTexture']):
            entry=doc['textures'][slot['index']]
            if entry not in unique: unique.append(entry)
            slot['index']=unique.index(entry)
    doc['textures']=unique
    assert len(unique)==3
    for i in doc['images']: i['name']=i['name'].lstrip('.')
    binary=bytearray()
    for i,view in enumerate(doc['bufferViews']):
        start=view.get('byteOffset',0)
        piece=relief_png if i==target else old[start:start+view['byteLength']]
        binary.extend(b'\0'*(-len(binary)%4))
        view.update(byteOffset=len(binary),byteLength=len(piece))
        binary.extend(piece)
    doc['buffers'][0]['byteLength']=len(binary)
    binary.extend(b'\0'*(-len(binary)%4))
    code=json.dumps(doc,separators=(',',':')).encode()
    code+=b' '*(-len(code)%4)
    blob=(struct.pack('<4sIII4s',b'glTF',2,28+len(code)+len(binary),len(code),b'JSON')+
          code+struct.pack('<I4s',len(binary),b'BIN\0')+binary)
    Path(OUT).write_bytes(blob)
    log('Packed GLB bytes',len(blob))

def xyz(a):
    return '('+', '.join(f'{x:.5f}'.rstrip('0').rstrip('.') if abs(x)>1e-6 else '0' for x in a)+')'

def audit():
    empty_scene()
    bpy.ops.import_scene.gltf(filepath=str(HERE/OUT),import_pack_images=True)
    bpy.context.view_layer.update()
    doc,_=glb_data()
    root='GlideStrikeSilo'
    obs=bpy.data.objects
    assert set(obs.keys())==set(names+[root])
    assert obs[root].parent is None and obs[root].type=='EMPTY'
    assert obs[root].location.length<1.e-6
    assert not any(k in doc for k in ('cameras','animations','lights'))
    mats=sorted(m.name for m in bpy.data.materials)
    assert mats==['Dark','Glass','Metal','Olive','Paint','TeamColor']
    log('Materials',mats)
    log('Imported hierarchy and world bounds, Blender XYZ')
    log(root,'parent None')
    bounds={};counts={};slots={};pts={};tri={}
    for k in names:
        obj=obs[k]
        assert obj.parent==obs[root] and obj.type=='MESH'
        me=obj.data
        me.calc_loop_triangles()
        pts[k]=[obj.matrix_world@v.co for v in me.vertices]
        tri[k]=[tuple(t.vertices) for t in me.loop_triangles]
        counts[k]=len(tri[k])
        slots[k]=[s.material.name for s in obj.material_slots]
        assert len(me.uv_layers)==1
        a=np.array(pts[k])
        bounds[k]=a.min(0),a.max(0)
        log(k,'parent',obj.parent.name,'triangles',counts[k], 'bounds',*[xyz(v) for v in bounds[k]],'materials',slots[k])
        if k in ('HatchL','HatchR'):
            assert (V((bounds[k][0]+bounds[k][1])*.5)-obj.location).length<1e-5
    low=np.min([a for a,b in bounds.values()],axis=0)
    high=np.max([b for a,b in bounds.values()],axis=0)
    total=sum(counts.values())
    size=Path(OUT).stat().st_size
    log('Imported total',total,'triangles. AABB',xyz(low),xyz(high),'Size',xyz(high-low))
    assert 12000<=total<=20000 and size<5000000
    assert np.allclose(low,(-2,-2,0),atol=.00001) and np.allclose(high[:2],(2,2),atol=.00001)
    assert high[2]<=3 and bounds['Rubble'][1][2]<=.60
    assert abs(bounds['Scaffold'][1][2]-1.5)<.06
    assert (obs['Missile'].location-V((0,cy,0))).length<.00001
    assert bounds['Missile'][1][2]<bounds['HatchL'][0][2]
    imgs=sorted((i.name,*i.size) for i in bpy.data.images if i.type=='IMAGE')
    log('Packed textures',imgs)
    assert sorted((i,j) for _,i,j in imgs)==[(1024,1024),(1024,1024),(2048,2048)]
    assert len(doc['images'])==3 and all('bufferView' in im for im in doc['images'])
    assert len({m['pbrMetallicRoughness']['baseColorTexture']['index'] for m in doc['materials']})==1
    def from_objects(keys):
        vs=[];fs=[];tags=[]
        for key in keys:
            off=len(vs)
            vs.extend(pts[key])
            fs.extend([(i+off,j+off,k+off) for i,j,k in tri[key]])
            tags.extend([(key,slots[key][t.material_index]) for t in obs[key].data.loop_triangles])
        return BVHTree.FromPolygons(vs,fs,all_triangles=True),tags
    fixed,_=from_objects(['Base','Radar','Masts'])
    for key,sign in [('HatchL',-1),('HatchR',1)]:
        for t in range(41):
            moving=BVHTree.FromPolygons([v+X*(sign*.02*t) for v in pts[key]],tri[key],all_triangles=True)
            assert not moving.overlap(fixed), (key,'obstruction at',t)
    top,tags=from_objects(names[:6])
    seen=0;team=0
    for i in range(300):
        for j in range(300):
            hit=top.ray_cast(((i+.5)/75-2,(j+.5)/75-2,4),-Z)[2]
            if hit is None:continue
            ob,mat=tags[hit]
            assert ob!='Missile'
            seen+=1
            team+=mat=='TeamColor'
    share=100*team/seen
    log('Closed top coverage',round(share,2),'% TeamColor. Both leaves clear through 0.8 tiles.')
    assert 8<=share<=12
    rows=['# USA Glide Strike Silo','',
          f'Verified by importing `{OUT}` into a clean Blender {bpy.app.version_string} process.',
          '',f'- The GLB is **{size:,} bytes** ({size/1e6:.2f} MB) with **{total:,} triangles** in all three states.',
          f'- The finished building uses {sum(counts[k] for k in names[:6]):,} triangles. Scaffold uses {counts["Scaffold"]:,} and Rubble uses {counts["Rubble"]:,}.',
          f'- The footprint is 4 × 4 tiles. The highest point is {high[2]:.3f} tiles above the slab. The Blender bounds run from {xyz(low)} to {xyz(high)}.',
          f'- Scaffold is {bounds["Scaffold"][1][2]:.3f} tiles high. Rubble is {bounds["Rubble"][1][2]:.3f} tiles high.',
          '- One unit equals one game tile. The front faces Blender −Y and glTF +Z. The GLB uses Y up.',
          '', '## Hierarchy and materials','',
          'All eight meshes are direct children of the ground-centred empty. Material assignments are listed per mesh.','',
          '| Object | Parent | Triangles | Materials |','|---|---|---:|---|',
          '| GlideStrikeSilo | — | 0 | — |']
    for k in names:
        rows.append(f'| {k} | {root} | {counts[k]:,} | {", ".join(sorted(slots[k]))} |')
    rows.extend(['','## Pivots and state selection','',
                 '| Node | Blender XYZ | glTF XYZ |','|---|---|---|'])
    for k in (root,'HatchL','HatchR','Missile','Radar'):
        x,y,z=obs[k].location
        rows.append(f'| {k} | {xyz((x,y,z))} | {xyz((x,z,-y))} |')
    rows.extend(['','Each lid pivots at its own centre. Move HatchL by −0.8 along X and HatchR by +0.8 along X for the open pose. Both paths were checked against the imported fixed meshes at 41 positions. The Missile origin lies at its foot and its upward axis is glTF +Y. Radar is centred on the dome axis.',
                 '','The GLB contains all three appearances. For the finished state, hide Scaffold and Rubble. For construction or destruction, show only the corresponding mesh. The application selects visibility. No animations, lights, ground scenery or cameras are exported.',
                 '','## Finish and previews','',
                 'The shared UV atlas includes a 2048 × 2048 JPEG base colour, a 1024 × 1024 roughness map in the green channel and a 1024 × 1024 tangent-space PNG normal map. The bake includes panel joints, edge wear, dirt, streaks and contact shading for each state.',
                 '',f'TeamColor uses neutral #9A9A9A under the wear pass. The slide beds, entry canopy and one roof panel account for {share:.1f}% of visible plan area by a 300 × 300 top-down ray test.',
                 '','Both previews use the imported meshes and the same orthographic view at 50° elevation. The second view widens the framing for the two separate states. The sand and sunlight are render-only.',
                 '','All requested meshes and textures are included. As with any static contact bake, shading on moving parts stays in the closed pose.',
                 '','## Rebuild','','```sh','/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_glide-strike-silo.py','```',''])
    (HERE/'NOTES.md').write_text('\n'.join(rows))

# MAIN
if __name__=='__main__':
    if '--audit' in sys.argv:
        audit()
        render()
    else:
        empty_scene()
        design()
        atlas=bake()
        construct(atlas)
        export(atlas)
        pack_normal()
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--audit'],check=True,cwd=HERE)
