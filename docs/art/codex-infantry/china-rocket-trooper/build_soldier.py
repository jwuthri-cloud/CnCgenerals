"""Original China rocket trooper. Run in Blender 5.3.1, in background, from this directory.

All geometry, surface colour and motion are generated here. Coordinates used by the
tailoring tools are metres; only the final mesh and the skeleton are scaled to tiles.
Append -- --verify to check an existing GLB and regenerate only NOTES.md.
"""
import bpy
import math
import os
import struct
import sys
import json
import random
import zlib
from pathlib import Path
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from math import pi, sin, cos, sqrt, exp

VIEW_AZ = -39

OUT = Path(__file__).resolve().parent
os.chdir(OUT)
S = 1.30 / 1.78
V = Vector
I = Matrix.Identity(4)
MATERIALS = ['Uniform', 'Gear', 'Skin', 'Dark', 'TeamColor']
verts, faces, faceinfo, weights, patches = [], [], [], [], []
bone = 'hips'
style = 'cloth'
v = lambda x,y,z: V((x,y,z))

def clamp(x, lo=0., hi=1.):
    return max(lo, min(hi, x))

def vertex(p, weight=None):
    verts.append(tuple(V(p)*S))
    weights.append(weight or bone)
    return len(verts)-1

def patch(w,h,s=None):
    patches.append((max(.005,w), max(.005,h), s or style))
    return len(patches)-1

def poly(ids, uv, p, smooth=False):
    faces.append(tuple(ids))
    faceinfo.append((p, uv, smooth))

def cap(ids, coords, s=None, reverse=False):
    a,b = zip(*coords)
    w,h = max(a)-min(a), max(b)-min(b)
    uv = [((x-min(a))/max(w,1e-9),(y-min(b))/max(h,1e-9)) for x,y in coords]
    poly(ids[::-1] if reverse else ids, uv[::-1] if reverse else uv, patch(w,h,s))

def surface(rows, s=None, smooth=True, closed=True, caps=True, ws=None):
    """Loft rings in winding order, with continuous circumferential UVs."""
    n = len(rows[0])
    ids = [[vertex(x, ws[i] if ws else None) for x in r] for i,r in enumerate(rows)]
    kmax = n if closed else n-1
    lengths = [sum((r[(j+1)%n]-r[j]).length for j in range(kmax)) for r in rows]
    steps = [0.]
    for a,b in zip(rows,rows[1:]):
        steps.append(steps[-1]+sum((x-y).length for x,y in zip(a,b))/n)
    styles=s if isinstance(s,list) else [s]*(len(rows)-1)
    uv_sections=[]
    lo=0
    while lo<len(styles):
        hi=lo+1
        while hi<len(styles) and styles[hi]==styles[lo]:
            hi+=1
        p=patch(max(lengths[lo:hi+1]),steps[hi]-steps[lo],styles[lo])
        uv_sections.extend([(p,(steps[j]-steps[lo])/(steps[hi]-steps[lo]),(steps[j+1]-steps[lo])/(steps[hi]-steps[lo])) for j in range(lo,hi)])
        lo=hi
    for i in range(len(rows)-1):
        for j in range(kmax):
            k = (j+1)%n
            u,U=j/kmax,(j+1)/kmax
            p,t,T=uv_sections[i]
            poly([ids[i][j],ids[i][k],ids[i+1][k],ids[i+1][j]],[(u,t),(U,t),(U,T),(u,T)],p,smooth)
    if caps and closed:
        for i in ([0] if caps=='start' else [-1] if caps=='end' else [0,-1]):
            r = rows[i]
            normal=(r[n//3]-r[0]).cross(r[(2*n)//3]-r[0])
            axis=max(range(3),key=lambda t:abs(normal[t]))
            axes=[t for t in range(3) if t!=axis]
            cap(ids[i],[(q[axes[0]],q[axes[1]]) for q in r],styles[0 if i==0 else -1],i==0)

def ellipse(c,rx,ry,n=12,power=1,shape=None):
    r=[]
    for j in range(n):
        a=2*pi*j/n
        x,y=sin(a),cos(a)
        q=c+v(math.copysign(abs(x)**power,x)*rx, -math.copysign(abs(y)**power,y)*ry,0)
        r.append(shape(q,a) if shape else q)
    return r

def rings(spec,n=12,s=None,power=1,ws=None,irregular=0,caps=True):
    rows=[]
    for i,(x,y,z,rx,ry) in enumerate(spec):
        def fold(q,a):
            f=irregular*(sin(3*a+1.4*i)+.45*cos(5*a-.8*i))
            return v(x+(q.x-x)*(1+f),y+(q.y-y)*(1+.7*f),q.z+irregular*.075*sin(2*a+i))
        rows.append(ellipse(v(x,y,z),rx,ry,n,power,fold))
    surface(rows,s,ws=ws,caps=caps)

def axis_rings(spec,n=9,s=None,ref=(1,0,0),ws=None,faceted=False,caps=True):
    rows=[]
    for i,(c,a,b) in enumerate(spec):
        tangent=(spec[min(i+1,len(spec)-1)][0]-spec[max(0,i-1)][0]).normalized()
        x=V(ref)-tangent*tangent.dot(V(ref))
        if x.length<.05:
            x=v(0,1,0)-tangent*tangent.y
        x.normalize()
        y=tangent.cross(x)
        rows.append([c+x*(a*cos(2*pi*j/n))+y*(b*sin(2*pi*j/n)) for j in range(n)])
    surface(rows,s,not faceted,ws=ws,caps=caps)

def ribbon(points,width,s,across=(1,0,0)):
    # Double-sidedness is supplied by the material; both edges share the same UV length.
    dirs=[V(across)]*len(points) if isinstance(across,tuple) else across
    rows=[[V(p)-d*width/2,V(p)+d*width/2] for p,d in zip(points,dirs)]
    surface(rows,s,False,False,False)

def block(c, size, s=None, bevel=.12, basis=None):
    """Soft kit has a tapered octagonal profile. Hard cases get a lip too."""
    w,d,h=[e*.5 for e in size]
    b=min(w,d,h)*bevel
    rows=[]
    levels=[(-h,b*.38),(h,0)] if s in ('pocket','flap') else [(-h,b),(h-b,0),(h,b)]
    for z,inset in levels:
        x,y=w-inset,d-inset
        cham=min(x,y)*.24
        coords=[(-x+cham,-y),(x-cham,-y),(x,-y+cham),(x,y-cham),(x-cham,y),(-x+cham,y),(-x,y-cham),(-x,-y+cham)]
        rows.append([V(c)+(basis@v(a,e,z) if basis else v(a,e,z)) for a,e in coords])
    surface(rows,s,False,caps=True)

def box(c,size,s,basis=None):
    w,d,h=[e*.5 for e in size]
    ids=[vertex(V(c)+(basis@v(x,y,z) if basis else v(x,y,z))) for z in [-h,h] for x,y in [(-w,-d),(w,-d),(w,d),(-w,d)]]
    for a,b,ww,hh in [((0,3,2,1),0,2*w,2*d),((4,5,6,7),0,2*w,2*d),((0,1,5,4),0,2*w,2*h),((1,2,6,5),0,2*d,2*h),((2,3,7,6),0,2*w,2*h),((3,0,4,7),0,2*d,2*h)]:
        poly([ids[i] for i in a],[(0,0),(1,0),(1,1),(0,1)],patch(ww,hh,s))

# A single shared set of anatomical landmarks drives tailoring and animation.
bones={}
def joint(name,a,b,parent=None):
    bones[name]=(V(a),V(b),parent)
joint('hips',(0,.01,.88),(0,.005,1.01))
joint('spine',(0,.005,1.01),(0,0,1.19),'hips')
joint('chest',(0,0,1.19),(0,0,1.427),'spine')
joint('neck',(0,0,1.427),(0,-.009,1.515),'chest')
joint('head',(0,-.009,1.515),(0,-.015,1.748),'neck')
# Local prop frame. The two palms, sleeve patterns and animation all use
# these same landmarks. The root of the tube rests over the right deltoid.
gun_origin=v(-.215,.0,1.531)
direction=v(.0,-1,-.125).normalized()
wide=v(1,0,0)
up=direction.cross(wide)
def gun(d,x=0,z=0):
    return gun_origin+direction*d+wide*x+up*z
grips={'R':(.255,0.,-.133),'L':(.479,.039,-.128)}
def contact(side,d=0,x=0,z=0):
    along,across,high=grips[side]
    return gun(along+d,across+x,high+z)
wrists={s:contact(s,-.042,.043 if s=='L' else -.031,-.014) for s in grips}
for side,sign in [('R',-1),('L',1)]:
    hip=v(.091*sign,.014,.902)
    knee=v(.116*sign,-.018-.063*sign,.514)
    ankle=v(.132*sign,.023-.08*sign,.12)
    shoulder=v(.175*sign,-.003,1.407)
    elbow=v(-.281,-.114,1.137) if side=='R' else v(.103,-.287,1.277)
    for name,a,b,parent in [('thigh',hip,knee,'hips'),('shin',knee,ankle,'thigh.'+side),('foot',ankle,ankle+v(0,-.158,-.063),'shin.'+side),('upper_arm',shoulder,elbow,'chest'),('forearm',elbow,wrists[side],'upper_arm.'+side),('hand',wrists[side],wrists[side]+direction*.088,'forearm.'+side)]:
        joint(name+'.'+side,a,b,parent)

def loc(name):
    return bones[name][0].copy()

def clothes():
    global bone
    for side,sg in [('R',-1),('L',1)]:
        th,sh,ft=['%s.%s'%(x,side) for x in ('thigh','shin','foot')]
        hip,knee,ank=map(loc,(th,sh,ft))
        specs=[]; ws=[]
        # Stacked, asymmetric cloth folds concentrate at the gaiter and knee.
        for z,rx,ry,dy in [(.179,.061,.062,0),(.205,.073,.072,.002),(.225,.077,.079,.005),(.256,.077,.076,.008),(.336,.074,.073,.012),(.413,.078,.078,.002),(.447,.073,.074,.004),(.472,.086,.088,-.005),(.493,.079,.078,-.003),(.528,.087,.092,-.012),(.568,.087,.089,-.003),(.651,.095,.1,.004),(.745,.104,.112,.006),(.83,.106,.112,0),(.949,.073,.09,0)]:
            t=clamp((z-ank.z)/(knee.z-ank.z))
            c=ank.lerp(knee,t) if z<=knee.z else knee.lerp(hip,clamp((z-knee.z)/(hip.z-knee.z)))
            specs.append((c.x,c.y+dy,z,rx,ry))
            k=clamp((z-.457)/.11)
            ws.append({sh:1-k,th:k} if .001<k<.999 else (th if k>.5 else sh))
        rings(specs,10,'trouser',.91,ws,.037,False)
        bone=th
        pocket=hip.lerp(knee,.49)+v(sg*.088,-.002,0)
        block(pocket,(.045,.132,.152),'pocket',.36)
        block(pocket+v(sg*.017,-.001,.047),(.028,.137,.054),'flap',.30)
        bone=ft
        # Sculpted boots have a rounded, projecting toe, a defined heel and a fitted ankle.
        outline=[(0,-1),(.64,-.95),(.93,-.71),(1,-.22),(.76,.25),(.77,.78),(.59,1),(-.58,1),(-.78,.78),(-.79,.14),(-.98,-.30),(-.92,-.76),(-.60,-.95)]
        def shoe(z,width,fore,back,tilt=0):
            return [v(ank.x+x*width,ank.y+y*(fore if y<0 else back),z+tilt*max(-y,0)) for x,y in outline]
        surface([shoe(.0,.057,.186,.071),shoe(.028,.064,.19,.074),shoe(.035,.06,.183,.072)],'sole',False,caps='start')
        upper=[shoe(.032,.06,.184,.07),shoe(.060,.062,.18,.068,-.004),shoe(.083,.056,.164,.062,-.013),shoe(.112,.050,.105,.054,-.013),shoe(.206,.055,.056,.056),shoe(.215,.054,.057,.055)]
        surface(upper,'boot',caps=False)
        def vamp(x,z,pad):
            ys=[]
            for row0,row1 in zip(upper,upper[1:]):
                for j in range(len(row0)):
                    k=(j+1)%len(row0)
                    for a,b,c in [(row0[j],row0[k],row1[k]),(row0[j],row1[k],row1[j])]:
                        cross=(b.x-a.x)*(c.z-a.z)-(b.z-a.z)*(c.x-a.x)
                        if abs(cross)<1e-10:
                            continue
                        u=((x-a.x)*(c.z-a.z)-(z-a.z)*(c.x-a.x))/cross
                        t=((z-a.z)*(b.x-a.x)-(x-a.x)*(b.z-a.z))/cross
                        if u>=-.0001 and t>=-.0001 and u+t<=1.0001:
                            ys.append(a.y+u*(b.y-a.y)+t*(c.y-a.y))
            return v(x,min(ys)-pad,z)
        heights=[.075,.092,.109,.129,.149,.169,.189]
        widths=[.018,.026,.029,.029,.028,.027,.026]
        tongue=[[vamp(ank.x+dx*ww,zz,.0015) for dx in [-1,0,1]] for zz,ww in zip(heights,widths)]
        surface(tongue,'tongue',False,False,False)
        for d in [-1,1]:
            flap=[[vamp(ank.x+dx*d*ww,zz,.0026) for dx in [.71,1.23]] for zz,ww in zip(heights,widths)]
            surface(flap,'leather',False,False,False)
        for i in range(1,6):
            for d in [-1,1]:
                z0,z1=heights[i:i+2];w0,w1=widths[i:i+2]
                ribbon([vamp(ank.x-w0*.87*d,z0,.0038),vamp(ank.x,(z0+z1)/2,.0051),vamp(ank.x+w1*.87*d,z1,.0038)],.005,'lace',(0,-.48,.88))
    bone='hips'
    rings([(0,.01,.812,.132,.099),(0,.015,.861,.171,.114),(0,.015,.92,.167,.114),(0,.008,.984,.144,.098)],12,'cloth',.78,caps=False)
    # A field jacket with a bloused waist, not an armour shell.
    spec=[(.902,.158,.118,.009),(.914,.171,.123,.006),(.949,.169,.117,.006),(.974,.151,.111,.004),(1.014,.15,.109,.002),(1.045,.156,.115,0),(1.10,.157,.108,-.001),(1.19,.174,.113,0),(1.282,.185,.123,-.003),(1.356,.199,.118,0),(1.405,.19,.097,.002),(1.439,.117,.078,.003),(1.45,.070,.061,.003)]
    ws=['hips','hips','hips','hips','spine','spine','spine',{'spine':.45,'chest':.55},'chest','chest','chest','chest','chest']
    shirt_faces=len(faces)
    rings([(0,y,z,x,d) for z,x,d,y in spec],16,'jacket',.83,ws,.013)
    shirt_end=len(faces)
    bone='hips'
    rings([(0,.008,.972,.157,.118),(0,.008,.982,.157,.119),(0,.008,1.013,.154,.115)],16,'belt',.8,caps=False)
    box((0,-.112,.995),(.046,.013,.031),'buckle')
    bone='neck'
    rings([(0,.001,1.397,.07,.063),(0,.002,1.436,.067,.061),(0,-.001,1.487,.051,.053),(0,-.009,1.525,.059,.056)],12,'skin',caps=False)
    bone='chest'
    # Conform seams and suspension webbing to the actual sewn jacket.
    jacket=BVHTree.FromPolygons([V(a)/S for a in verts],faces[shirt_faces:shirt_end])
    centre=v(0,.002,1.25)
    def on_jacket(p):
        ray=(V(p)-centre).normalized()
        pos,normal,_,_=jacket.ray_cast(centre+ray*.85,-ray,1.3)
        return pos+ray*.0065 if pos is not None else V(p)
    # Shaped collar stand, low at the throat and taller at the nape.
    collar=[]
    for h,rx,ry in [(1.412,.084,.078),(1.453,.069,.063),(1.457,.067,.061)]:
        row=[]
        for j in range(15):
            a=.36+(2*pi-.72)*j/14
            row.append(v(rx*sin(a),-.001-ry*cos(a),h-.013*max(0,cos(a))))
        collar.append(row)
    surface(collar,'collar',True,False,False)
    # Two collar leaves and a shadowed throat opening.
    for sg in [-1,1]:
        pts=[v(sg*.005,-.086,1.402),v(sg*.041,-.120,1.349),v(sg*.086,-.083,1.406),v(sg*.067,-.046,1.455),v(sg*.042,-.060,1.453)]
        pts=[on_jacket(p)+v(0,-.005,.002) if p.z<1.43 else p for p in pts]
        cap([vertex(a) for a in pts],[(p.x,p.z) for p in pts],'collar')
    # Shoulder yoke, load-bearing webbing, girth strap and four separate soft cells.
    for sg in [-1,1]:
        path=[(.111,-.127,1.195),(.111,-.132,1.253),(.113,-.131,1.303),(.114,-.120,1.349),
              (.113,-.088,1.406),(.108,-.045,1.436),(.102,.001,1.444),(.105,.057,1.426),
              (.096,.100,1.392),(.080,.119,1.328),(.072,.124,1.268),(.079,.121,1.213),(.102,.112,1.167)]
        rows=[[on_jacket(v(sg*(xx+d),yy,zz)) for d in [-.021,0,.021]] for xx,yy,zz in path]
        surface([[a,c] for a,b,c in rows],'web',True,False,False)
        clasp=rows[2][1]+v(0,-.004,.002)
        box(clasp,(.049,.013,.033),'slider')
        box(clasp+v(0,-.008,0),(.034,.004,.015),'web')
        # Bias-cut pocket mouths stitched into the jacket above the cell flaps.
        pts=[on_jacket(v(sg*x,-.14,z))+v(0,-.003,0) for x,z in [(.027,1.321),(.05,1.317),(.087,1.307)]]
        ribbon(pts,.009,'collar',(0,0,1))
    ribbon([(-.081,.122,1.27),(0,.126,1.27),(.081,.122,1.27)],.027,'web',(0,0,1))
    bone='spine'
    rings([(0,0,1.151,.168,.121),(0,0,1.182,.173,.122)],16,'web',.8,caps=False)
    for i in [-1.5,-.5,.5,1.5]:
        a=i*.408
        n=v(sin(a),-cos(a),0)
        tangent=v(cos(a),sin(a),0)
        basis=Matrix((tangent,-n,v(0,0,1))).transposed()
        c=v(.193*sin(a),-.154*cos(a),1.197+.005*cos(a))
        block(c,(.078,.049,.143),'pocket',.34,basis)
        block(c+n*.012+v(0,0,.045),(.080,.052,.054),'flap',.39,basis)
        box(c+n*.027+v(0,0,-.011),(.018,.009,.069),'web',basis)
        box(c+n*.036+v(0,0,.023),(.020,.007,.025),'slider',basis)
    bone='hips'
    block((-.166,.053,.924),(.082,.096,.113),'pocket',.48)
    block((-.17,.053,.958),(.083,.102,.05),'flap',.30)
    rings([(.145,.073,.854,.038,.039),(.154,.079,.871,.057,.044),(.157,.08,.937,.056,.046),(.154,.081,.971,.046,.037),(.15,.081,.982,.029,.023)],10,'canteen',.85)
    rings([(.149,.081,.978,.024,.023),(.149,.081,1.001,.022,.022)],8,'cap')
    ribbon([(.166,.033,.957),(.173,.033,.93),(.174,.036,.888)],.02,'web')

def arms():
    global bone
    for side,sg in [('R',-1),('L',1)]:
        ua,fa,hand=['%s.%s'%(k,side) for k in ('upper_arm','forearm','hand')]
        shoulder,elbow,wrist=map(loc,(ua,fa,hand))
        upper=(elbow-shoulder).normalized()
        lower=(wrist-elbow).normalized()
        # One sleeve from sleevehead to cuff with a soft, weighted elbow.
        profile=[(shoulder-upper*.057-v(.034*sg,0,.019),.023,.033,ua),
                 (shoulder-upper*.025-v(.008*sg,0,.006),.065,.068,ua),
                 (shoulder+upper*.010,.077,.079,ua),(shoulder+upper*.057,.079,.080,ua),
                 (shoulder+upper*.125,.074,.075,ua),
                 (shoulder+upper*.205,.064,.066,ua),
                 (elbow-upper*.041,.060,.061,ua),(elbow-upper*.02,.060,.059,{ua:.8,fa:.2}),
                 (elbow,.059,.060,{ua:.5,fa:.5}),(elbow+lower*.027,.062,.060,{ua:.18,fa:.82}),
                 (elbow+lower*.047,.056,.055,fa),(elbow+lower*.072,.057,.056,fa),
                 (elbow.lerp(wrist,.57),.053,.053,fa),(wrist-lower*.059,.044,.045,fa),
                 (wrist-lower*.044,.046,.044,fa),(wrist-lower*.029,.036,.037,fa)]
        sections=['team']*6+['sleeve']*(len(profile)-7)
        axis_rings([(c,a,b) for c,a,b,w in profile],10,sections,ref=(0,0,1) if sg>0 else (1,0,0),ws=[w for c,a,b,w in profile],caps=False)
        bone=fa
        axis_rings([(wrist-lower*.049,.044,.044),(wrist-lower*.015,.037,.037)],9,'cuff',caps=False)
        bone=hand
        # A palm, a wrap of bent fingers and an opposing thumb for each contact.
        def handpt(d,x,z):
            return contact(side,d,sg*x,z)
        axis_rings([(wrist-lower*.025,.034,.032),
                    (handpt(-.021,.028,-.004),.036,.036),
                    (handpt(.005,.029,0),.030,.042),
                    (handpt(.023,.024,.002),.021,.034)],8,'glove',ref=up,caps='end')
        for i in range(4):
            d=.025-i*.003
            z=.026-i*.018
            axis_rings([(handpt(d-.008,.038,z),.011,.011),
                        (handpt(d+.009,.012,z),.011,.011),
                        (handpt(d+.004,-.018,z+.002),.009,.009)],5,'finger',ref=up,caps='end')
        axis_rings([(handpt(-.028,.036,.020),.017,.016),
                    (handpt(-.018,.029,.041),.015,.014),
                    (handpt(.009,.011,.043),.012,.011)],6,'glove',ref=up,caps='end')

def head():
    global bone
    bone='head'
    face_start=len(verts)
    # Continuous front topology carries the brow ridge, orbital shelf, cheek,
    # alae, philtrum and chin. The side and occiput share its perimeter.
    levels=[
        # z, halfwidth, side y, projected mid-face, nose relief
        (1.478,.030,-.038,-.066,.000),(1.484,.046,-.028,-.083,.0),
        (1.496,.063,-.020,-.095,.0),(1.508,.072,-.014,-.095,.0),
        (1.518,.076,-.011,-.100,.002),
        (1.534,.079,-.008,-.100,.004),(1.543,.080,-.007,-.100,.010),
        (1.550,.082,-.006,-.102,.021),(1.558,.084,-.006,-.104,.028),
        (1.569,.085,-.006,-.106,.018),(1.578,.085,-.006,-.100,.016),
        (1.587,.085,-.006,-.100,.012),(1.598,.085,-.006,-.108,.009),
        (1.608,.086,-.004,-.109,.005),(1.629,.085,-.001,-.106,.0),
        (1.686,.056,.008,-.066,.0)]
    coords=[-1,-.88,-.69,-.5,-.31,-.19,-.11,0,.11,.19,.31,.5,.69,.88,1]
    def front(row,x):
        z,w,edge,mid,nose=row
        a=abs(x)
        curve=(1-a**2.65)**.64
        y=edge+(mid-edge)*curve-nose*exp(-(a/(.207 if z<1.565 else .16))**2.6)
        if 1.548<=z<=1.559:
            y-=.006*exp(-((a-.18)/.087)**2)
        if 1.568<=z<=1.58:
            y-=.005*exp(-((a-.61)/.24)**2)
        return v(w*x,y,z)
    rows=[]
    for row in levels:
        z,w,edge,mid,nose=row
        r=[front(row,x) for x in coords]
        for i in range(1,3):
            a=pi*i/3
            r.append(v(w*cos(a),edge+(.061 if z>1.56 else .048)*sin(a),z+.007*sin(a)))
        rows.append(r)
    surface(rows,'face',caps=False)
    def face_y(x,z):
        for a,b in zip(levels,levels[1:]):
            if a[0]<=z<=b[0]:
                t=(z-a[0])/(b[0]-a[0])
                return front(a,clamp(x/a[1],-1,1)).y*(1-t)+front(b,clamp(x/b[1],-1,1)).y*t
        return -.10
    # Eye whites are narrow, warm and shadowed by the upper lids.
    for sg in [-1,1]:
        eye=[]
        for i in range(7):
            t=i/6
            x=sg*(.017+.035*t)
            cz=1.585+.0025*t
            f=sin(pi*t)
            eye.append([v(x,face_y(x,cz)-.0025,cz-.0034*f),v(x,face_y(x,cz)-.0038,cz+.0042*f)])
        surface(eye,'eye',True,False,False)
        x=sg*.034
        y=face_y(x,1.586)-.0048
        ids=[]; uv=[]
        for j in range(10):
            a=2*pi*j/10
            ids.append(vertex(v(x+.0043*cos(a),y,1.586+.0038*sin(a))))
            uv.append((.5+.5*cos(a),.5+.5*sin(a)))
        poly(ids,uv,patch(.009,.008,'iris'))
        upper=[]; lower=[]; brow=[]
        for i in range(7):
            t=i/6
            x=sg*(.017+.035*t)
            z=1.585+.0025*t
            for group,h,span in [(upper,z+.0042*sin(pi*t),.0038),(lower,z-.0034*sin(pi*t),-.0021)]:
                y=face_y(x,z)-.0047
                group.append([v(x,y,h),v(x,y+.001,h+span*(.35+.65*sin(pi*t)))])
            x=sg*(.011+.049*t)
            z=1.596+.005*sin(pi*t)+.001*t
            y=face_y(x,z)-.002
            brow.append([v(x,y,z),v(x,y,z+.0044*(.18+.82*sin(pi*t)**.5))])
        surface(upper,'lid',True,False,False)
        surface(lower,'skin',True,False,False)
        surface(brow,'brow',True,False,False)
        # Small nostril planes under the wings of the nose.
        x=.013*sg
        pts=[(x-.004,-.121,1.550),(x,-.1245,1.5515),(x+.004,-.122,1.55),(x,-.120,1.549)]
        cap([vertex(p) for p in pts],[(p[0],p[2]) for p in pts],'nostril')
    for s,offset,width in [('lip',0,.0039),('mouth',.0006,.0010)]:
        r=[]
        for j in range(9):
            t=(j-4)/4
            x=t*.026
            z=1.518+(-.0004*t*t)+offset
            y=face_y(x,z)-(.0035 if s=='mouth' else .002)
            h=width*(1-abs(t)**1.4)+.0001
            r.append([v(x,y,z-h),v(x,y,z+h)])
        surface(r,s,True,False,False)
    # Set the face forward under the front cut of the shell.
    for idx in range(face_start,len(verts)):
        x,y,z=verts[idx]; verts[idx]=(x,y-.013*S,z)
    # Retention webbing under the jaw bifurcates below the ear coverage.
    for sg in [-1,1]:
        ribbon([(sg*.096,.026,1.582),(sg*.083,.0,1.541),(sg*.068,-.047,1.508),(sg*.050,-.060,1.489),(sg*.027,-.065,1.48),(0,-.068,1.479)],.012,'chin',(.0,1,.12))
        ribbon([(sg*.095,-.049,1.596),(sg*.087,-.042,1.569),(sg*.079,-.051,1.543),(sg*.068,-.047,1.508)],.009,'chin',(0,1,0))
    # Pressed, uninterrupted bowl. The lower edge drops behind the ears.
    def shell(rx,ry,z,drop,brim=0):
        def tune(p,a):
            rear=(1-cos(a))/2
            e=.015*rear+.050*sin(a)**2+.017*rear**2
            return v(p.x,p.y-.5*brim*max(0,cos(a))**2,p.z-drop*e)
        return ellipse(v(0,.002,z),rx,ry*.961,20,1,tune)
    shell_spec=[(.117,.132,1.631,1,.012),(.122,.137,1.636,1,.013),(.124,.137,1.654,.81,.01),
                (.1233,.1355,1.679,.43,.004),(.122,.134,1.685,.34,.003),(.115,.1275,1.705,.16,0),
                (.109,.121,1.715,.11,0),(.086,.098,1.744,.026,0),(.064,.074,1.762,0,0),
                (.035,.041,1.775,0,0),(.009,.011,1.78,0,0)]
    surface([shell(*r) for r in shell_spec],['rim','helmet','team','team','team','team','team','helmet','helmet','helmet'])

def slung_rifle():
    global bone
    bone='chest'
    # Reuse the issued bullpup outline, rolled so its magazine lies over
    # the carrier and its raised handle is outboard.
    direction=v(.186,0,.983).normalized()
    out=v(-direction.z,0,direction.x)
    up=out*cos(.68)-v(0,sin(.68),0)
    wide=up.cross(direction)
    def gun(d,x=0,z=0):
        return v(-.218,.174,.864)+direction*d+wide*x+up*z
    # Solid visual prop. Profiles are sketched along its long axis.
    def profile(points,w,s):
        if s=='mag' or (s=='rubber' and max(d for d,z in points)<.18 and min(z for d,z in points)<-.1):
            points=[(d-.020,z*1.12) for d,z in points]

        cd=sum(t[0] for t in points)/len(points)
        rings3=[[gun(d,x,z) for d,z in points] for x in (-w/2,w/2)]
        surface(rings3,s,False,caps=False)
        finish={'gunmetal':'receiver_side','stock':'foreend_side' if cd>.4 else 'stock_side','mag':'mag_side'}.get(s,s)
        for j in [0,-1]:
            cap([vertex(q) for q in rings3[j]],points,finish,j==0)
    def rod(a,b,r,s,n=10):
        axis_rings([(gun(a,0,.014),r,r),(gun(b,0,.014),r,r)],n,s,wide,caps='end')
    profile([(-.012,.045),(.013,.053),(.20,.055),(.25,.045),(.256,-.025),(.215,-.043),(.102,-.044),(.025,-.071),(-.014,-.066)],.065,'stock')
    profile([(-.016,.046),(.005,.049),(.008,-.067),(-.014,-.072)],.067,'rubber')
    profile([(.129,.045),(.168,.069),(.483,.063),(.557,.048),(.565,.008),(.526,-.029),(.407,-.036),(.249,-.032),(.136,-.025)],.068,'gunmetal')
    profile([(.104,-.020),(.192,-.020),(.194,-.047),(.179,-.061),(.110,-.055)],.058,'gunmetal')
    # The aft magazine projects independently from the stock well.
    profile([(.132,-.027),(.199,-.026),(.19,-.104),(.17,-.19),(.105,-.183),(.125,-.10)],.042,'mag')
    profile([(.104,-.176),(.171,-.184),(.172,-.195),(.102,-.189)],.050,'rubber')
    profile([(.307,-.02),(.361,-.026),(.35,-.079),(.329,-.141),(.291,-.133),(.307,-.073)],.037,'rubber')
    profile([(.346,-.103),(.394,-.096),(.425,-.033),(.416,-.026),(.386,-.085),(.348,-.091)],.014,'gunmetal')
    profile([(.432,.04),(.545,.041),(.58,.021),(.57,-.032),(.526,-.052),(.444,-.049)],.075,'stock')
    # A daylight opening beneath the arched carry handle survives the RTS view.
    profile([(.19,.056),(.209,.119),(.226,.133),(.416,.133),(.448,.115),(.475,.054),(.451,.054),(.422,.102),(.403,.108),(.24,.108),(.228,.099),(.212,.056)],.029,'gunmetal')
    profile([(.222,.132),(.414,.132),(.411,.142),(.228,.142)],.034,'gunedge')
    rod(.554,.681,.020,'barrel',7)
    ribbon([gun(.004,.026,.032),(-.159,.15,1.05),(-.123,.13,1.28),
            (-.116,.093,1.401),(-.126,.152,1.387),gun(.484,.028,.062)],.033,'web')

def carrier():
    global bone
    bone='chest'
    # Flat canvas cradle and two covered spares, canted away from the helmet.
    tilt=.196
    axis=v(sin(tilt),-.043,cos(tilt)).normalized()
    across=v(cos(tilt),0,-sin(tilt))
    rear=axis.cross(across)
    base=v(.081,.192,1.225)
    def pack(x,y,z):
        return base+across*x+rear*y+axis*z
    basis=Matrix((across,rear,axis)).transposed()
    block(pack(0,-.061,.006),(.223,.067,.37),'pocket',.44,basis)
    ribbon([pack(-.03,-.077,-.125),(-.083,.143,1.114),(-.167,.160,1.118),
            (-.188,.207,1.123),(-.141,.227,1.119),pack(-.042,.043,-.125)],
           .035,'web',(0,0,1))
    for s in [-1,1]:
        rows=[]
        for z,r in [(-.322,.055),(-.275,.055),(-.269,.049),
                    (.292,.049),(.296,.055),(.352,.055),(.36,.048),(.36,.034),(.356,.032)]:
            row=[]
            for k in range(9):
                a=2*pi*k/9
                row.append(pack(.059*s+r*cos(a),r*sin(a),z))
            rows.append(row)
        surface(rows,['endcap','rubber','reserve','gunedge','endcap','rubber','rim','rubber'],False)
    for z in (-.125,.139):
        # Two webbing loops wrap both rolls and tuck into the back panel.
        path=[(-.109,-.042),(-.121,.003),(-.102,.041),(-.072,.054),
              (.072,.054),(.102,.041),(.121,.003),(.109,-.042)]
        ribbon([pack(x,y,z) for x,y in path],.048,'web',[axis]*len(path))
        box(pack(.029,.058,z),(.043,.009,.055),'slider',basis)
        box(pack(.029,.064,z),(.021,.006,.044),'belt',basis)

def launcher():
    global bone
    bone='hand.R'
    # A continuous hard-surface silhouette. Both ends use closed shadow
    # disks. All trim, grooves, scuffing and the glass are painted on the atlas.
    profile=[
        (-.398,.052),(-.398,.079),(-.385,.090),(-.319,.090),
        (-.306,.081),(-.302,.076),(-.166,.076),(-.158,.080),
        (.112,.080),(.12,.076),(.575,.076),(.582,.086),(.597,.086),
        (.606,.092),(.683,.092),(.697,.083),(.697,.065),(.673,.061)]
    colors=['gunmetal','rubber','endcap','rubber','gunedge','shell','rim',
            'wrap','rim','shell','gunedge','collar_metal','rubber','endcap',
            'rubber','gunedge','bore']
    rows=[]
    for d,r in profile:
        rows.append([gun(d,r*cos(2*pi*k/12),r*sin(2*pi*k/12)) for k in range(12)])
    surface(rows,colors,False,caps=False)
    for i in (0,-1):
        cap([vertex(p) for p in rows[i]],[(cos(2*pi*k/12),sin(2*pi*k/12)) for k in range(12)],'void',i==0)
    # Low saddle, dark hand grips and a chamfered square sight.
    basis=Matrix((wide,-direction,up)).transposed()
    box(gun(.008,.003,-.077),(.109,.175,.03),'rubber',basis)
    for s in ('R','L'):
        box(contact(s,.004,0,.063),(.058,.078,.039),'gunmetal',basis)
        box(contact(s,0,0,-.001),(.037,.051,.126),'rubber',basis@Matrix.Rotation(-.16 if s=='R' else .08,3,'X'))
        box(contact(s,-.008 if s=='R' else .004,0,-.061),(.045,.058,.016),'gunmetal',basis)
    box(gun(.243,.056,.046),(.102,.112,.064),'gunmetal',basis)
    block(gun(.248,.104,.079),(.108,.170,.107),'optic',.11,basis)
    box(gun(.334,.104,.079),(.088,.020,.087),'rubber',basis)
    box(gun(.345,.104,.079),(.068,.004,.067),'glass',basis)
    box(gun(.16,.104,.079),(.088,.031,.083),'rubber',basis)

# Each swatch is baked into its own dimensioned UV island, including a gutter
# filled by edge extension. All five materials sample this same colour image.
palettes={
    'Uniform': {'cloth':'6e7563','jacket':'6e7563','sleeve':'707666','trouser':'6c7261','helmet':'747967','collar':'66705e','cuff':'606856'},
    'Gear': {'web':'4b523f','pocket':'505843','flap':'646d54','belt':'505640','slider':'414638','canteen':'5b6452','chin':'4c5144','rim':'4b5044'},
    'Skin': {'skin':'a5836e','face':'a5826c','lid':'876554','lip':'9c7061','mouth':'624a40','eye':'b6aa97','iris':'473d32','brow':'494438','nostril':'715444'},
    'Dark': {'shell':'5d6655','reserve':'636953','endcap':'31352f','collar_metal':'6e7462',
             'wrap':'525845','glass':'364d4e','optic':'454d41','void':'131611','stock':'353933','rubber':'30312e','gunmetal':'444944','gunedge':'5b6156','barrel':'3e413b','vent':'1b201b','bore':'252823','mag':'41463e','boot':'32342f','tongue':'373a32','leather':'3c3e35','receiver_side':'3d413b','stock_side':'353933','foreend_side':'3d4038','mag_side':'494e43','sole':'2b2d29','lace':'56554a','glove':'494b41','finger':'45473e','buckle':'56594d','cap':'484f40'},
    'TeamColor': {'team':'9a9a9a'}}
def rgb(h):
    return tuple(bytes.fromhex(h))
base={s:rgb(h) for m,styles in palettes.items() for s,h in styles.items()}
stylemat={s:i for i,m in enumerate(MATERIALS) for s in palettes[m]}
noise_source=random.Random(1482041)
noise_grid=[[noise_source.random() for x in range(128)] for y in range(128)]
def noise(x,y):
    ix,iy=math.floor(x),math.floor(y)
    dx,dy=x-ix,y-iy
    a,b=noise_grid[iy%128],noise_grid[(iy+1)%128]
    return (a[ix%128]*(1-dx)+a[(ix+1)%128]*dx)*(1-dy)+(b[ix%128]*(1-dx)+b[(ix+1)%128]*dx)*dy

def atlas():
    gap=3
    def arrange(density):
        # More atlas space for upward-facing camo, binding tape and eyes.
        detail={'shell':1.35,'team':1.21,'wrap':1.22,'helmet':1.45,'sleeve':1.18,
                'optic':1.8,'glass':1.65,'endcap':1.15,'face':1.3,'eye':2.4,
                'iris':2.2,'brow':1.8,'lip':1.4,'lid':1.45,'trouser':1.23,
                'jacket':1.04,'boot':1.07,'reserve':.84}
        rects=[]
        for i,(w,h,s) in enumerate(patches):
            scale=density*detail.get(s,.82)
            rects.append((max(4,round(w*scale)),max(4,round(h*scale)),i))
        rects.sort(key=lambda r:-r[1])
        result=[None]*len(rects)
        x=y=height=0
        for w,h,i in rects:
            if w+2*gap>1024:
                return None
            if x+w+2*gap>1024:
                x=0; y+=height; height=0
            if y+h+2*gap>1024:
                return None
            result[i]=x+gap,y+gap,w,h
            x+=w+2*gap; height=max(height,h+2*gap)
        return result
    density=520
    rects=arrange(density)
    while rects is None:
        density-=4
        rects=arrange(density)
    print('UV atlas density',density,flush=True)
    pixels=bytearray(bytes((90,93,79))*1024**2)
    for index,((pw,ph,s),(ox,oy,w,h)) in enumerate(zip(patches,rects)):
        m=stylemat[s]
        R,G,B=(253,253,253) if s=='team' else base[s]
        cloth=m==0
        xoff=(index*47)%113
        yoff=(index*31)%127
        for j in range(-gap,h+gap):
            jj=int(clamp(j,0,h-1))
            t=jj/max(1,h-1)
            yy=t*ph
            for i in range(-gap,w+gap):
                ii=int(clamp(i,0,w-1))
                u=ii/max(1,w-1)
                xx=u*pw
                grain=noise_grid[(jj+yoff)%128][(ii+xoff)%128]-.5
                cloud=noise(xx*27+xoff,yy*27+yoff)
                delta=(cloud-.5)*9+grain*(9 if m in (0,1) else 5)
                r,g,b=R,G,B
                if cloth:
                    # The edges of the hierarchical noise field are sampled on
                    # a square physical grid before thresholding to print colours.
                    cx=math.floor(xx/.009)+xoff
                    cy=math.floor(yy/.009)+yoff
                    field=noise(cx*.21,cy*.21)*.56+noise(cx*.49+17,cy*.49)*.31+noise_grid[cy%128][cx%128]*.13
                    if field<.375:
                        r,g,b=79,86,70
                    elif field<.44:
                        r,g,b=92,99,82
                    elif field>.655:
                        r,g,b=139,143,124
                    elif field>.58:
                        r,g,b=125,131,111
                    delta+=1.7*((ii%2)-.5)+1.6*((jj%3)-1)
                    dust=0
                    if s=='trouser':
                        dust=clamp((.32-t)*1.5+(cloud-.5)*.25)
                        dust+=.20*exp(-((t-.45)/.073)**2)
                        seam=min(abs(u-.245),abs(u-.755))*pw
                        if seam<.003:
                            delta+=6 if seam<.0017 else -9
                    if s=='sleeve':
                        dust=.08+.18*max(0,1-5*t)+.18*exp(-((t-.20)/.085)**2)
                    if s=='jacket':
                        dust=.19*max(0,(t-.67)*3)
                        if min(u,1-u)*pw<.0035:
                            delta-=10
                    if s=='helmet':
                        dust=.12+.16*t*t
                        pole=clamp((t-.62)*2)
                        mix=.08+.19*pole
                        r=r*(1-mix)+116*mix;g=g*(1-mix)+122*mix;b=b*(1-mix)+105*mix
                        hem=abs(((u*4+.5)%1)-.5)*pw/4
                        delta+=5 if .002<hem<.004 else -6 if hem<.002 else 0
                    r+=(151-r)*dust; g+=(144-g)*dust; b+=(119-b)*dust
                if s in ('sleeve','trouser','jacket'):
                    # Low-frequency folds and narrow seam relief baked into the
                    # cloth colour. Reinforcement panels are printed with the
                    # same camouflage and sewn down with two rows of stitching.
                    if s=='trouser':
                        region=.13+.90*exp(-((t-.43)/.11)**2)+.48*exp(-((t-.075)/.075)**2)
                        ridge=sin(32*t+4.2*sin(u*2*pi+.5)+1.8*sin(u*4*pi+2.1*t))
                        delta+=region*(6*ridge-12*max(0,ridge)**9)
                        dx=(min(u,1-u)*pw)/.064
                        dz=(t-.455)*ph/.075
                        edge=max(abs(dx),abs(dz),(.76*abs(dx)+.76*abs(dz))-.36)
                        if edge<1:
                            delta+=3.3
                        if .885<edge<.93 or .98<edge<1.035:
                            delta+=7 if (int((xx+yy)*245)%3) else -5
                        if 1.035<=edge<1.065:
                            delta-=7
                    elif s=='sleeve':
                        ridge=sin(36*t+3.1*sin(2*pi*u+1)+1.3*sin(4*pi*u-t))
                        delta+=(.25+.77*exp(-((t-.20)/.15)**2))*(6*ridge-12*max(0,ridge)**8)
                        seam=abs(u-.50)*pw
                        if seam<.005:
                            delta+=6 if seam<.002 else -8
                    else:
                        delta+=4*sin(u*6*pi+1.3*sin(t*pi*3))*sin(t*pi)
                if m in (0,1,4):
                    # Parallel hems and individual lockstitches, in physical units.
                    edge=min(yy,ph-yy)
                    if s in ('web','chin','team'):
                        edge=min(edge,xx,pw-xx) if pw<.08 else edge
                    if s in ('web','flap','pocket','cuff','belt','team','collar','jacket','trouser','chin') and ph>.014:
                        if .002<edge<.0045:
                            delta+=8 if (int(xx/.004)%3)!=0 else -6
                        elif edge<.002:
                            delta-=10
                    if s=='flap' and .005<edge<.008:
                        delta+=10*(.3+.7*(int(xx/.004)%2))
                    if s in ('web','belt','chin'):
                        delta+=3.2*(1 if (jj//2)%2==0 else -1)
                    if s in ('pocket','flap'):
                        delta+=5.5*sin(6*pi*u+1.2*cos(3*pi*t))
                        if s=='pocket' and ph>.085:
                            delta-=14*exp(-((t-.67)/.10)**2)
                            delta+=5*max(0,1-t*4)
                        if s=='flap' and ph>.03:
                            delta-=11*(1-t)**3
                if s in ('receiver_side','stock_side','foreend_side','mag_side'):
                    for px,py in [(.13,.68),(.82,.69),(.89,.29)]:
                        radius=((u-px)*pw)**2+((t-py)*ph)**2
                        if radius < .0035**2:
                            delta+=17 if radius>.00215**2 else -17
                    if s=='receiver_side' and .16<u<.81 and .44<t<.51:
                        delta-=12
                    if s=='stock_side':
                        wear=clamp((t-.58)*2.)*clamp((.67-u)*2.)
                        delta+=7*wear
                        if .02<u<.10 and int(yy/.008)%2==0:
                            delta-=7
                    if s=='foreend_side' and .13<u<.84 and .26<t<.72:
                        if int((xx+.25*yy)/.013)%2==0:
                            delta-=10
                    if s=='mag_side' and .15<u<.85 and .15<t<.84:
                        line=(xx-.105*yy)%.014
                        delta+=7 if line<.002 else -10 if line<.0048 else 0
                if s in ('shell','wrap','reserve','endcap','optic','collar_metal','gunedge'):
                    # Rubber rings, rubbed edges and sun-bleached paint.
                    edge=min(yy,ph-yy)
                    wear=noise(xx*80+xoff,yy*90+yoff)
                    delta+=(noise(xx*9+xoff,yy*13+yoff)-.5)*11+5*grain
                    if edge<.0035:
                        delta+=12 if wear>.4 else -6
                    if s in ('shell','reserve'):
                        delta-=9*max(0,1-edge/.018)
                        xseam=abs((u*4+.5)%1-.5)*pw/4
                        if xseam<.004:
                            delta+=6 if xseam<.0018 else -7
                        # Faded unmarked binding tape, interrupted by scratches.
                        y0=ph-yy
                        if .023<y0<.044 and ph>.32:
                            r+=21;g+=14;b+=4
                        if (.048<y0<.052 or .018<y0<.022) and ph>.32:
                            delta-=18
                        if .012<yy<.034:
                            delta-=16
                        if .033<yy<.037 or .009<yy<.012:
                            delta+=10
                        if wear>.81 and grain>.15:
                            delta+=22
                    if s=='wrap':
                        if .006<edge<.014: delta+=14
                        if .022<yy<.045 or .022<ph-yy<.045:
                            delta-=17
                        if min(yy,ph-yy)>.05:
                            delta+=4 if int(yy*110)%2 else -4
                    if s=='endcap':
                        if .17<t<.83:
                            delta+=-13 if (u*24)%1<.46 else 4
                        elif .11<t<.16 or .84<t<.89:
                            delta+=9
                    if s=='optic':
                        # Flat panel, edge reveal and four dark fasteners.
                        sx,sy=min(xx,pw-xx),min(yy,ph-yy)
                        if min(sx,sy)<.009: delta-=14
                        if .09<pw<.12 and ph>.14:
                            outline=min(sx-.014,sy-.021)
                            if -.003<outline<.003: delta-=22
                            elif .003<=outline<.007: delta+=13
                            if .01<outline and .46<t<.8:
                                delta-=14 if int(yy/.008)%2 else 0
                            distance=(sx-.014)**2+(sy-.013)**2
                            if distance<.006**2:
                                delta-=27 if distance<.004**2 else -15
                        if .30<t<.70 and .16<u<.84 and ph>.10:
                            delta-=8
                        if ((u-.12)*pw)**2+((t-.16)*ph)**2<.006**2:
                            delta-=17
                if s=='glass':
                    if min(xx,pw-xx,yy,ph-yy)<.005:
                        r,g,b=23,32,30
                    else:
                        delta+=(t-.5)*44+21*exp(-((u+t-1.3)/.13)**2)
                if s=='team':
                    edge=min(yy,ph-yy)
                    # Neutral wear leaves the runtime tint in the material.
                    delta-=4+22*(1-cloud)**2+22*max(0,1-edge/.019)
                    if edge<.007: delta-=25
                    elif .011<edge<.014 and int(xx*148)%3: delta-=16
                    # Faint, broken fabric weave appears even under player tint.
                    cx=math.floor(xx/.009)+xoff
                    cy=math.floor(yy/.009)+yoff
                    delta-=12 if noise(cx*.32,cy*.32)<.295 else 0
                    delta+=grain*8
                    if pw>.64:
                        seam=abs(((4*u+.5)%1)-.5)*pw/4
                        if seam<.0035:
                            delta-=29
                        if .005<seam<.010:
                            delta-=15 if int(yy/.006)%2 else 3
                    else:
                        wrinkle=sin(25*t+2.3*sin(2*pi*u)+.9*cos(6*pi*u))
                        delta+=6*wrinkle-17*max(0,wrinkle)**9
                        if .01<edge<.015: delta-=26
                        # Reinforced sleeve seam, cloth bunching at the elbow.
                        centre=.50 if u>.25 and u<.75 else round(u)
                        dist=abs(u-centre)*pw
                        if dist<.0035: delta-=23
                        elif dist<.009: delta+=6
                        hem=ph-yy
                        crease=sin(40*t+4*sin(2*pi*u+.35)+sin(8*pi*u))
                        delta+=clamp((.117-hem)*10)*(10*crease-28*max(0,crease)**7)
                        if .017<hem<.021 and int(xx*160)%3: delta-=31
                    # Rolled hems and running stitches weather like the sleeve fabric.
                    if .0025<edge<.0057:
                        delta+=13 if (int(xx/.0045)%3) else -11
                    if edge<.002:
                        delta-=30
                    seam=abs(u-.55)*pw
                    if seam<.0035:
                        delta-=8
                    if ph>.07:
                        delta+=3.5*sin(2*pi*u+.45*sin(2*pi*t))*(1-t)
                        delta+=2.5*cos(4*pi*t+3*sin(2*pi*u))
                if s=='leather' and min(u,1-u)*pw<.003:
                    delta+=9 if int(yy/.004)%2 else -4
                if s=='boot':
                    # Leather quarters and toe seam, with parallel topstitch.
                    a=min(u,1-u)
                    welt=abs(t-(.249+.075*cos(u*2*pi)))
                    if a<.23 and welt<.015:
                        delta+=10 if welt<.006 else -10
                if s=='face':
                    # Restrained beard shadow at chin and temples, warm cheeks.
                    side=min(1,abs(u-.366)/.31)
                    beard=clamp((.30-t)*2.2+max(0,side-.6)*.35)
                    r-=13*beard; g-=7*beard; b-=4*beard
                    delta+=grain*beard*12
                    delta+=3*exp(-((t-.43)/.14)**2)
                if s in ('boot','sole','lace'):
                    dust=clamp(.025+.29*(1-t)**2.2+(cloud-.47)*.29)
                    if s=='sole':
                        dust*=.81
                        if t>.22 and t<.68 and int(xx/.016)%2==0:
                            delta-=8
                    r+=(151-r)*dust; g+=(134-g)*dust; b+=(104-b)*dust
                if s in ('stock','rubber','gunmetal','mag','gunedge','barrel','glove','finger'):
                    delta-=2
                    if min(xx,pw-xx,yy,ph-yy)<.0022 and cloud>.47:
                        delta+=9
                    if s in ('stock','rubber','glove','finger'):
                        delta+=grain*4
                target=((1023-(oy+j))*1024+ox+i)*3
                pixels[target:target+3]=bytes((int(clamp(r+delta,0,255)),int(clamp(g+delta,0,255)),int(clamp(b+delta,0,255))))
    def chunk(kind,data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    raw=b''.join(b'\0'+pixels[j*3072:(j+1)*3072] for j in range(1024))
    path=OUT/'.trooper-atlas.png'
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1024,1024,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b''))
    img=bpy.data.images.load(str(path)); img.name='Field cloth and equipment'; img.pack(); path.unlink()
    return img,rects

def make_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.render.fps=24
    clothes(); arms(); head(); slung_rifle(); carrier(); launcher()
    # A slightly raised gaze keeps the face readable below the low brim.
    look=pivot(loc('head')*S,rotate('Z',-.14)@rotate('X',-.162))
    head_ids=[i for i,w in enumerate(weights) if w=='head']
    for i in head_ids:
        verts[i]=tuple(look@V(verts[i]))
    adjust=1.30-max(verts[i][2] for i in head_ids)
    for i in head_ids:
        x,y,z=verts[i];verts[i]=(x,y,z+adjust)
    for side,sg in [('R',-1),('L',1)]:
        name='foot.'+side
        turn=pivot(loc(name)*S,rotate('Z',sg*.12))
        for i,w in enumerate(weights):
            if w==name:
                verts[i]=tuple(turn@V(verts[i]))
    img,rects=atlas()
    root=bpy.data.objects.new('Soldier',None); sc.collection.objects.link(root)
    sk=bpy.data.armatures.new('Rig')
    rig=bpy.data.objects.new('Rig',sk); sc.collection.objects.link(rig); rig.parent=root
    bpy.context.view_layer.objects.active=rig; rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for name,(a,b,parent) in bones.items():
        eb=sk.edit_bones.new(name); eb.head=a*S; eb.tail=b*S
        if parent:
            eb.parent=sk.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    mesh=bpy.data.meshes.new('Tailored field kit')
    mesh.from_pydata(verts,[],faces); mesh.update()
    ob=bpy.data.objects.new('Rocket Trooper',mesh); sc.collection.objects.link(ob); ob.parent=rig
    layer=mesh.uv_layers.new(name='Field atlas')
    for i,name in enumerate(MATERIALS):
        mat=bpy.data.materials.new(name)
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=(.88,.86,.82,.77,.88)[i]
        tex=mat.node_tree.nodes.new('ShaderNodeTexImage'); tex.image=img
        color=tex.outputs['Color']
        if name=='TeamColor':
            tint=mat.node_tree.nodes.new('ShaderNodeMix')
            tint.data_type='RGBA'; tint.blend_type='MULTIPLY'
            tint.inputs[0].default_value=1
            grey=((154/255+.055)/1.055)**2.4
            tint.inputs[7].default_value=(grey,grey,grey,1)
            mat.node_tree.links.new(color,tint.inputs[6])
            color=tint.outputs[2]
        mat.node_tree.links.new(color,shader.inputs['Base Color'])
        mesh.materials.append(mat)
    for f,(idx,uvs,smooth) in zip(mesh.polygons,faceinfo):
        x,y,w,h=rects[idx]
        f.material_index=stylemat[patches[idx][2]]
        f.use_smooth=smooth
        for loop,(u,t) in zip(f.loop_indices,uvs):
            layer.data[loop].uv=((x+.5+u*(w-1))/1024,(y+.5+t*(h-1))/1024)
    groups={k:ob.vertex_groups.new(name=k) for k in bones}
    for idx,w in enumerate(weights):
        for name,amount in ({w:1} if isinstance(w,str) else w).items():
            groups[name].add([idx],amount,'REPLACE')
    mod=ob.modifiers.new('Humanoid skin','ARMATURE'); mod.object=rig
    return sc,root,rig,ob

def translate(x):
    return Matrix.Translation(V(x))

def rotate(axis,angle):
    return Matrix.Rotation(angle,4,axis)

def pivot(p,m):
    return translate(p)@m@translate(-p)

def solve_chain(a,target,pole,upper,lower):
    ab=target-a
    dist=clamp(ab.length,abs(upper-lower)+.00001,upper+lower-.00001)
    aim=ab.normalized()
    aim_pole=(pole-a)-aim*aim.dot(pole-a)
    aim_pole.normalize()
    along=(upper**2-lower**2+dist**2)/(2*dist)
    return a+aim*along+aim_pole*sqrt(max(0,upper**2-along**2)),a+aim*dist

def delta_between(start,end,target0,target1):
    q=(end-start).rotation_difference(target1-target0)
    return translate(target0)@q.to_matrix().to_4x4()@translate(-start)

def sample_pose(clip,phase):
    p=2*pi*phase
    if phase==1:
        p=0
    walk=clip=='walk'; fire=clip=='fire'; idle=clip=='idle'
    beat=sin(p); double=sin(p*2)
    # Crisp, short recoil and a longer recovery; endpoints share the aim.
    recoil=0.0
    if fire:
        f=phase*12
        curve=[(0,0),(1,1),(2,.76),(3,.40),(4,.20),(6,.035),(8,0),(12,0)]
        for (a,u),(b,t) in zip(curve,curve[1:]):
            if a<=f<=b:
                recoil=u+(t-u)*(f-a)/(b-a); break
    dx=(.006 if idle else .020 if walk else 0)*beat
    dz=-.0040*(beat**2) if idle else (-.025+.008*cos(2*p)) if walk else -.006*recoil
    hips=translate(v(dx,.018*recoil,dz))@pivot(loc('hips'),rotate('Y',(.011 if idle else .034 if walk else 0)*beat)@rotate('Z',.048*beat if walk else 0))
    spine=hips@pivot(loc('spine'),rotate('X',(-.04 if walk else -.018 if fire else 0)+.011*beat*(not fire))@rotate('X',-.060*recoil))
    chest=spine@pivot(loc('chest'),rotate('Z',(-.095*beat if walk else .012*beat if idle else -.038*recoil))@rotate('X',-.031*recoil+(.008*beat if idle else 0)))
    neck=chest@pivot(loc('neck'),rotate('Z',-.022*beat if idle else .035*beat if walk else .014*recoil))
    hd=neck@pivot(loc('head'),rotate('Y',-.043 if fire else .008*beat)@rotate('X',.074 if fire else .006*beat))
    D={'hips':hips,'spine':spine,'chest':chest,'neck':neck,'head':hd}
    if fire:
        # Level at both loop boundaries. Pivot the prop about the shoulder
        # and solve both arms against the displaced contact points.
        lift=-math.atan(.125)-.112*recoil
        anchor=chest@gun_origin+v(0,.011*recoil,.009*recoil)
        G=translate(anchor)@rotate('X',lift)@translate(-gun_origin)
    else:
        G=chest@pivot(gun_origin,rotate('Y',.017*beat if walk else 0)@rotate('X',.023*double if walk else -.009*beat))
    for side,sg in [('R',-1),('L',1)]:
        ua,fa,hand=[n+'.'+side for n in ['upper_arm','forearm','hand']]
        a,b,c=[loc(n) for n in (ua,fa,hand)]
        start=chest@a
        pole=chest@b
        if fire:
            pole+=v(sg*.025,-.022,.013)*recoil
        joint_pos,target=solve_chain(start,G@c,pole,(b-a).length,(c-b).length)
        D[ua]=delta_between(a,b,start,joint_pos)
        D[fa]=delta_between(b,c,joint_pos,target)
        D[hand]=translate(target-(G@c))@G
        th,sh,ft=[n+'.'+side for n in ['thigh','shin','foot']]
        a,b,c=[loc(n) for n in (th,sh,ft)]
        start=hips@a
        if walk:
            angle=p+(pi if sg<0 else 0)
            stride=cos(angle)
            lift=max(0,-sin(angle))
            target=c+v(.009*sg*lift,-.19*stride+.060*sg,.090*lift**1.35)
            pitch=-.075*stride
            # Lift exactly to the lower edge of the rotated boot sole.
            toe,heel=.186*cos(.12),.071*cos(.12)+.59*.057*sin(.12)
            target.z+=max(toe*sin(pitch),-heel*sin(pitch))-.12*(1-cos(pitch))
            sole=translate(target)@rotate('X',pitch)@translate(-c)
        else:
            target=c.copy()
            sole=I
        # A forward pole keeps the knees flexing towards the toes.
        pole=(b+v(0,-.45,0)) if walk or fire else b
        knee,end=solve_chain(start,target,pole,(b-a).length,(c-b).length)
        D[th]=delta_between(a,b,start,knee)
        D[sh]=delta_between(b,c,knee,end)
        D[ft]=translate(end-target)@sole
    return D

def animate(sc,rig):
    rig.animation_data_create()
    for clip,length in [('idle',48),('walk',24),('fire',12)]:
        action=bpy.data.actions.new(clip)
        rig.animation_data.action=action
        last={}
        for frame in range(length+1):
            deforms=sample_pose(clip,frame/length)
            for name in bones:
                pb=rig.pose.bones[name]
                R=pb.bone.matrix_local
                D=deforms[name].copy(); D.translation*=S
                if pb.parent:
                    parent=deforms[pb.parent.name].copy(); parent.translation*=S
                    D=parent.inverted()@D
                B=R.inverted()@D@R
                tr,q,_=B.decompose()
                if name in last:
                    q.make_compatible(last[name])
                last[name]=q.copy()
                pb.location=tr
                pb.rotation_mode='QUATERNION'; pb.rotation_quaternion=q
                for path in ('location','rotation_quaternion'):
                    pb.keyframe_insert(data_path=path,frame=frame,group=name)
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for key in fc.keyframe_points:
                            key.interpolation='LINEAR'
        action.use_fake_user=True
    rig.animation_data.action=bpy.data.actions['idle']
    sc.frame_start=0; sc.frame_end=48; sc.frame_set(0)
    bpy.context.view_layer.update()

def share_atlas_binding():
    # The stock exporter emits one texture binding per material node. Coalesce
    # the identical sampler/source pairs so engines also see one texture object.
    doc,payload=read_glb()
    bindings=doc['textures']
    assert all(binding==bindings[0] for binding in bindings)
    doc['textures']=bindings[:1]
    doc['images'][0]['name']='Field atlas'
    for material in doc['materials']:
        material['pbrMetallicRoughness']['baseColorTexture']['index']=0
    metadata=json.dumps(doc,separators=(',',':'),ensure_ascii=False).encode('utf-8')
    metadata+=b' '*(-len(metadata)%4)
    chunks=struct.pack('<I4s',len(metadata),b'JSON')+metadata+struct.pack('<I4s',len(payload),b'BIN\0')+payload
    path=OUT/'soldier.glb'
    temporary=OUT/'.soldier-packed.glb'
    temporary.write_bytes(struct.pack('<4sII',b'glTF',2,12+len(chunks))+chunks)
    temporary.replace(path)

def export():
    bpy.ops.export_scene.gltf(filepath=str(OUT/'soldier.glb'),export_format='GLB',
        export_image_format='JPEG',export_jpeg_quality=90,export_yup=True,
        export_apply=True,export_skins=True,export_animations=True,
        export_animation_mode='ACTIONS',export_force_sampling=True,export_frame_step=1,
        export_rest_position_armature=True,export_cameras=False,export_lights=False,
        export_morph=False,export_optimize_animation_size=False,
        export_current_frame=False,export_anim_single_armature=True)
    share_atlas_binding()

def preview(sc,ob):
    # Use the exact same evaluated mesh for a 60-pixel in-scene comparison.
    # Staging objects are created after export, and only live in the render scene.
    dep=bpy.context.evaluated_depsgraph_get()
    posed=ob.evaluated_get(dep)
    display=bpy.data.meshes.new_from_object(posed,depsgraph=dep)
    mini=bpy.data.objects.new('60 pixel study',display)
    sc.collection.objects.link(mini)
    cam_data=bpy.data.cameras.new('Orthographic field view')
    camera=bpy.data.objects.new('Field camera',cam_data); sc.collection.objects.link(camera)
    sc.camera=camera
    elev=math.radians(50); az=math.radians(VIEW_AZ)
    back=v(-sin(az)*cos(elev),-cos(az)*cos(elev),sin(elev))
    rotation=(-back).to_track_quat('-Z','Y')
    screen_x=rotation@v(1,0,0); screen_y=rotation@v(0,1,0)
    coords=[vv.co for vv in display.vertices]
    x0=min(p.dot(screen_x) for p in coords); x1=max(p.dot(screen_x) for p in coords)
    y0=min(p.dot(screen_y) for p in coords); y1=max(p.dot(screen_y) for p in coords)
    W,H=1000,860
    ppu=(H*.85)/(y1-y0)
    frame_w=W/ppu; frame_h=H/ppu
    cx=(x0+x1)/2+(.5-.405)*frame_w; cy=(y0+y1)/2
    camera.location=back*6+screen_x*cx+screen_y*cy
    camera.rotation_euler=rotation.to_euler()
    cam_data.type='ORTHO'; cam_data.ortho_scale=frame_w
    ratio=60/(ppu*(y1-y0))
    mini.scale=(ratio,)*3
    x=cx+(.821-.5)*frame_w-(x1+x0)*ratio/2
    y=cy+(.343-.5)*frame_h-(y1+y0)*ratio/2
    ground_back=v(back.x,back.y,0).normalized()
    mini.location=screen_x*x-ground_back*(y/sin(elev))
    sc.render.engine='CYCLES'; sc.cycles.samples=48; sc.cycles.use_denoising=True
    sc.cycles.max_bounces=4
    sc.cycles.filter_width=1.05
    sc.render.resolution_x=W; sc.render.resolution_y=H; sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGB'
    sc.world=bpy.data.worlds.new('Dust sky')
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.72,.79,.86,1); bg.inputs[1].default_value=.435
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    bpy.ops.object.light_add(type='SUN', location=(-3,-4,6))
    sun=bpy.context.object; sun.name='High desert sun'
    sun.rotation_euler=v(-.136,.732,-1.40).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=3.76; sun.data.color=(1,.90,.75); sun.data.angle=math.radians(.83)
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.0006))
    ground=bpy.context.object; ground.name='Wind-scoured sand'
    sand=bpy.data.materials.new('Preview • mineral sand')
    ground.data.materials.append(sand)
    tree=sand.node_tree; nodes=tree.nodes; links=tree.links
    bs=nodes.get('Principled BSDF'); bs.inputs['Roughness'].default_value=.96
    tex=nodes.new('ShaderNodeTexCoord')
    def noise_node(scale,detail,distort):
        n=nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.72;n.inputs['Distortion'].default_value=distort
        links.new(tex.outputs['Object'],n.inputs['Vector'])
        return n.outputs['Fac']
    def ramp(input_stops,socket):
        n=nodes.new('ShaderNodeValToRGB')
        for i,(pos,col) in enumerate(input_stops):
            e=n.color_ramp.elements[i] if i<2 else n.color_ramp.elements.new(pos)
            e.position=pos;e.color=(*col,1)
        links.new(socket,n.inputs[0]);return n.outputs[0]
    large=noise_node(3.7,6,.28); grain=noise_node(216,3,.18)
    dry=ramp([(.12,(.16,.113,.065)),(.84,(.48,.356,.236))],large)
    dust=ramp([(.19,(.40,.34,.27)),(.80,(.99,.94,.86))],grain)
    mul=nodes.new('ShaderNodeMixRGB');mul.blend_type='MULTIPLY';mul.inputs[0].default_value=.72
    links.new(dry,mul.inputs[1]);links.new(dust,mul.inputs[2]); links.new(mul.outputs[0],bs.inputs['Base Color'])
    bump=nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=.35;bump.inputs['Distance'].default_value=.0028
    links.new(grain,bump.inputs['Height']); links.new(bump.outputs[0],bs.inputs['Normal'])
    # A shallow scatter of gravel gives scale to the foreground. Each stone
    # is built from a chipped perimeter instead of a smooth procedural sphere.
    rng=random.Random(214)
    vs=[];fs=[];mats=[]
    for i in range(1500):
        px,py=rng.uniform(-2.5,2.5),rng.uniform(-2.5,2.5)
        radius=.0015+.009*rng.random()**4
        h=radius*rng.uniform(.19,.48)
        idx=len(vs); n=rng.randrange(4,8)
        for level in [0,1]:
            for j in range(n):
                a=j*2*pi/n
                r=radius*rng.uniform(.73,1.25)*(1 if not level else .62)
                vs.append((px+r*cos(a),py+r*.7*sin(a),-.0004+level*h*rng.uniform(.6,1.2)))
        mat=rng.randrange(3)
        for j in range(n):
            fs.append((idx+j,idx+(j+1)%n,idx+n+(j+1)%n,idx+n+j));mats.append(mat)
        fs.append(tuple(idx+n+j for j in range(n)));mats.append(mat)
    me=bpy.data.meshes.new('Small angular grit');me.from_pydata(vs,[],fs)
    pebbles=bpy.data.objects.new('Desert grit',me);sc.collection.objects.link(pebbles)
    for i,col in enumerate([(.24,.19,.13),(.32,.246,.167),(.195,.15,.101)]):
        mat=bpy.data.materials.new('Preview • gravel %d'%i)
        rock=mat.node_tree.nodes.get('Principled BSDF');rock.inputs['Base Color'].default_value=(*col,1);rock.inputs['Roughness'].default_value=.95;me.materials.append(mat)
    for p,m in zip(me.polygons,mats):
        p.material_index=m
    sc.render.filepath=str(OUT/'preview.png')
    bpy.ops.render.render(write_still=True)

def read_glb():
    blob=(OUT/'soldier.glb').read_bytes()
    n,=struct.unpack_from('<I',blob,12)
    doc=json.loads(blob[20:20+n])
    return doc,blob[28+n:]

def team_coverage(me,world):
    # Depth test each face at preview azimuth/elevation, measuring only the
    # visible character pixels, including the prop and silhouette holes.
    el,az=math.radians(50),math.radians(VIEW_AZ)
    eye=v(-sin(az)*cos(el),-cos(az)*cos(el),sin(el))
    rot=(-eye).to_track_quat('-Z','Y')
    sx,sy=rot@v(1,0,0),rot@v(0,1,0)
    xyz=[world@p.co for p in me.vertices]
    xs=[q.dot(sx) for q in xyz];ys=[q.dot(sy) for q in xyz]
    m=320/max(max(xs)-min(xs),max(ys)-min(ys))
    min_x,min_y=min(xs),min(ys)
    xy=[((x-min_x)*m,(y-min_y)*m,q.dot(eye)) for x,y,q in zip(xs,ys,xyz)]
    W=322
    depth=[-100.]*(W*W); ids=bytearray(W*W)
    me.calc_loop_triangles()
    for tri in me.loop_triangles:
        a,b,c=[xy[i] for i in tri.vertices]
        cross=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
        if abs(cross)<1e-8:
            continue
        team=2 if me.materials[tri.material_index].name=='TeamColor' else 1
        for iy in range(max(0,math.floor(min(a[1],b[1],c[1]))),min(W,math.ceil(max(a[1],b[1],c[1])))):
            y=iy+.5-a[1]
            for ix in range(max(0,math.floor(min(a[0],b[0],c[0]))),min(W,math.ceil(max(a[0],b[0],c[0])))):
                x=ix+.5-a[0]
                u=(x*(c[1]-a[1])-(c[0]-a[0])*y)/cross
                t=((b[0]-a[0])*y-x*(b[1]-a[1]))/cross
                if u<0 or t<0 or t+u>1:
                    continue
                z=a[2]+u*(b[2]-a[2])+t*(c[2]-a[2]); j=iy*W+ix
                if z>depth[j]:
                    depth[j]=z; ids[j]=team
    return 100*ids.count(2)/(ids.count(1)+ids.count(2))

def verify():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene;sc.render.fps=24
    bpy.ops.import_scene.gltf(filepath=str(OUT/'soldier.glb'),disable_bone_shape=True)
    rig=bpy.data.objects['Rig']
    doc,data=read_glb()
    # The importer stashes the clips as NLA tracks. Isolate idle explicitly.
    for tr in rig.animation_data.nla_tracks:
        tr.mute=True
    idle=next(t for t in bpy.data.actions if t.name.split('_')[0]=='idle' or t.name=='idle')
    rig.animation_data.action=idle
    sc.frame_set(round(idle.frame_range[0]))
    dep=bpy.context.evaluated_depsgraph_get()
    points=[];tri=0
    for o in sc.objects:
        if o.type=='MESH':
            obj=o.evaluated_get(dep);me=obj.to_mesh();me.calc_loop_triangles()
            coverage=team_coverage(me,obj.matrix_world)
            print("Visible TeamColor coverage",coverage)
            tri+=len(me.loop_triangles)
            points.extend(obj.matrix_world@p.co for p in me.vertices)
            obj.to_mesh_clear()
    lo=tuple(min(p[i] for p in points) for i in range(3))
    hi=tuple(max(p[i] for p in points) for i in range(3))
    objects=[(o.name,o.parent.name if o.parent else None) for o in sc.objects]
    materials=[m['name'] for m in doc['materials']]
    actions={a.name:tuple(a.frame_range) for a in bpy.data.actions}
    print('Re-imported mesh triangles',tri,'idle bounds XYZ',lo,hi)
    print('Re-imported objects with parents',objects)
    print('Re-imported materials',materials)
    print('Re-imported actions in frames at 24 fps',actions)
    print('Re-imported bones',[b.name for b in rig.data.bones])
    def values(i):
        a=doc['accessors'][i]; view=doc['bufferViews'][a['bufferView']]
        k={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
        off=view.get('byteOffset',0)+a.get('byteOffset',0)
        stride=view.get('byteStride',4*k)
        return [struct.unpack_from('<'+'f'*k,data,off+j*stride) for j in range(a['count'])]
    expected={'idle':48,'walk':24,'fire':12}
    ranges={}
    for a in doc['animations']:
        seconds=0
        for ch in a['channels']:
            assert doc['nodes'][ch['target']['node']]['name'] in bones
            sm=a['samplers'][ch['sampler']]
            times=values(sm['input']); keys=values(sm['output'])
            assert len(keys)==len(times)==expected[a['name']]+1
            assert all(abs(t[0]*24-i)<.0001 for i,t in enumerate(times))
            assert times[0][0]==0 and all(abs(x-y)<.0001 for x,y in zip(keys[0],keys[-1])),(a['name'],ch)
            seconds=max(seconds,times[-1][0])
        ranges[a['name']]=round(24*seconds)
    assert ranges==expected and len(doc['animations'])==3,ranges
    assert actions=={k:(0,n) for k,n in expected.items()},actions
    assert 3000<=tri<=6000 and abs(hi[2]-lo[2]-1.30)<.0001 and abs(lo[2])<.0001
    assert hi[0]-lo[0]<=.50
    assert 12.0<=coverage<=18.0,coverage
    assert set(materials)==set(MATERIALS) and len(materials)==5
    for mat in doc['materials']:
        pbr=mat['pbrMetallicRoughness']
        assert .7<=pbr['roughnessFactor']<=.9
        assert pbr['baseColorTexture']['index']==0
    team=next(m for m in doc['materials'] if m['name']=='TeamColor')
    factor=team['pbrMetallicRoughness']['baseColorFactor']
    assert all(abs(c-((154/255+.055)/1.055)**2.4)<.0001 for c in factor[:3])
    assert len(doc['skins'])==1 and len(doc['meshes'])==1
    assert set(o[0] for o in objects)=={'Rig','Soldier','Rocket Trooper'}
    assert dict(objects)['Rig']=='Soldier' and dict(objects)['Rocket Trooper']=='Rig'
    assert bpy.data.objects['Soldier'].matrix_world==I
    model=bpy.data.objects['Rocket Trooper']
    assert len(model.data.uv_layers)==1 and model.data.shape_keys is None
    assert {m.name for m in model.data.materials}==set(materials)
    assert not doc.get('cameras') and not doc.get('lights')
    assert sum(doc['accessors'][p['indices']]['count'] for p in doc['meshes'][0]['primitives'])==tri*3
    assert set(b.name for b in rig.data.bones)==set(bones)
    assert len(doc['textures'])==1 and len(doc['images'])==1 and doc['images'][0]['mimeType']=='image/jpeg'
    image=next(img for img in bpy.data.images if tuple(img.size)==(1024,1024))
    assert all(len(o.constraints)==0 for o in [*rig.pose.bones,*sc.objects])
    # Locate opposite corners of the two rims by their bind coordinates.
    # Measure the deformed geometry after re-import, independently of the
    # analytic pose solver and of Blender's imported bone roll convention.
    def match(d,x):
        p=gun(d,x)*S
        idx=min(range(len(points)),key=lambda i:(points[i]-p).length_squared)
        assert (points[idx]-p).length<.00005
        return idx
    ends=[(match(d,-r),match(d,r)) for d,r in [(-.398,.079),(.697,.083)]]
    def prop_axis(clip,frame):
        rig.animation_data.action=bpy.data.actions[clip]
        sc.frame_set(frame)
        obj=model.evaluated_get(bpy.context.evaluated_depsgraph_get())
        pts=obj.data.vertices
        a,b=[obj.matrix_world@((pts[i].co+pts[j].co)*.5) for i,j in ends]
        return b-a
    carried=prop_axis('idle',0)
    level=prop_axis('fire',0)
    kick=prop_axis('fire',1)
    assert abs(carried.length-.8)<.002 and (carried.normalized()-direction).length<.0001
    assert (level.normalized()-v(0,-1,0)).length<.0001 and kick.z>.05
    assert (level-prop_axis('fire',12)).length<.0001
    print('Launcher length',carried.length,'idle / fire 0 / fire 1 vectors',carried,level,kick)
    # Sample the imported skin as well as the raw glTF channels. The
    # supporting hand must travel with the prop even at peak recoil.
    feet={model.vertex_groups['foot.'+s].index for s in ('L','R')}
    boots=[p.index for p in model.data.vertices
           if any(g.group in feet and g.weight>.999 for g in p.groups)]
    stance=grip_error=0
    for clip,length in expected.items():
        rig.animation_data.action=bpy.data.actions[clip]
        for f in range(length+1):
            sc.frame_set(f)
            obj=model.evaluated_get(bpy.context.evaluated_depsgraph_get())
            stance=max(stance,abs(min(obj.data.vertices[i].co.z for i in boots)))
            hands=[rig.pose.bones['hand.'+s] for s in ('L','R')]
            L,R=[b.matrix@b.bone.matrix_local.inverted() for b in hands]
            pt=loc('hand.L')*S
            grip_error=max(grip_error,(L@pt-R@pt).length)
    print('Largest planted sole and support hand errors in tiles',stance,grip_error)
    assert max(stance,grip_error)<.0001
    prop_axis('idle',0)
    size=(OUT/'soldier.glb').stat().st_size
    assert size<2_000_000
    fmt=lambda xyz:'('+', '.join('%.6f'%(0 if abs(q)<.0000005 else q) for q in xyz)+')'
    note=f'''# China Rocket Trooper

This variant uses the supplied rifle soldier’s grey-green digital uniform, face, low helmet and 17-bone rig. The right shoulder carries a grey-green launcher with dark collars and a square sight. The bullpup hangs beside two capped spares on a slim canvas carrier.

## Verified GLB

| Property | Re-imported value |
|---|---|
| Triangles | {tri:,} |
| Height in the first idle pose | {hi[2]-lo[2]:.6f} tiles |
| Full width, including carried equipment | {hi[0]-lo[0]:.6f} tiles |
| Launcher length | {carried.length:.6f} tiles |
| Blender-space minimum XYZ | {fmt(lo)} |
| Blender-space maximum XYZ | {fmt(hi)} |
| File size | {size:,} bytes |
| Visible team-colour area | {coverage:.1f}% of the first idle silhouette from the preview camera, depth-tested at 320 pixels tall |
| Object hierarchy | `Soldier` (empty) → `Rig` (armature) → `Rocket Trooper` (skinned mesh) |
| Materials | {', '.join('`'+s+'`' for s in materials)} |
| Texture | One UV set and one embedded 1024 × 1024 JPEG base-colour atlas |
| Orientation | Blender −Y forward, +Z up. glTF +Z forward, +Y up. |

The 17 bones are {', '.join('`'+s+'`' for s in bones)}. The launcher follows `hand.R`. The rifle, carrier and spares follow `chest`.

## Motion

| Rig action | Frame range at 24 fps | Cycle length |
|---|---|---|
| `idle` | 0–48 | 48 frames / 2 seconds |
| `walk` | 0–24 | 24 frames / 1 second |
| `fire` | 0–12 | 12 frames / 0.5 seconds |

Frame zero starts each cycle. The closing sample repeats frame zero at the exact loop time. All channels target bones. The root stays at the ground origin. The idle stance has a slight downward tilt and breathing motion. The walk alternates foot plants in place. The fire pose starts level, kicks back and up on frame 1, then returns to level. The re-import checks cover all sampled frames for ground contact and hand alignment.

## Surface and preview

The script bakes colour directly into dimensioned UV islands with edge padding. The atlas includes the pixel print, cloth seams, lockstitches, pocket hems, shoulder fading, dust and finish wear. Roughness is constant per material, from 0.77 to 0.88. The `TeamColor` bands remain on the helmet and upper sleeves. I widened them to compensate for occlusion by the launcher. Their base-colour factor is sRGB `#9A9A9A`. Replacing this factor retains the fabric wear in the shared atlas.

`preview.png` shows the first idle pose from 50° elevation, {abs(VIEW_AZ)}° off the front. The figure at right uses the same evaluated mesh at a projected height of 60 pixels. The sun, sand and comparison figure belong to the preview scene.

## Reproduction

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` in this folder. To repeat the independent import checks and regenerate these measurements, run the same command with `-- --verify` appended.

## Build choices and limits

I scaled the supplied 1.24-tile figure to the requested 1.30 tiles. I simplified the slung rifle, pocket bevels, sleeve rings and hidden surfaces to fit the triangle budget. The colour atlas baked successfully. I used material roughness values and omitted the optional roughness map. Team-colour coverage is view-dependent because the carried gear hides part of the sleeves from behind.
'''
    (OUT/'NOTES.md').write_text(note)
    print('Verified',size,'bytes,',tuple(image.size),'JPEG,',ranges)

if __name__=='__main__':
    if '--verify' in sys.argv:
        verify()
    else:
        scene,root,rig,model=make_scene()
        animate(scene,rig)
        export()
        preview(scene,model)
        verify()
