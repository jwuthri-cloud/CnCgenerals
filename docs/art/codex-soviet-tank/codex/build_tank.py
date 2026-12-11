"""Original heavy breakthrough tank. Run with Blender 5.3.1 in background mode."""
import bpy
import math
import random
import json
import struct
import os
import sys
import subprocess
from pathlib import Path
from mathutils import Vector

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
V = Vector
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
TAU = math.tau
MATS = ['Paint', 'TeamColor', 'Metal', 'Dark', 'Wood', 'Glass']
P, T, M, D, W, G = range(6)
rng = random.Random(2041)
materials = []
parts = []
charts = []
RING = V((0, .105, .465))
PIVOT = V((0, -.357, .594))
REAR = 1.305
MUZZLE = REAR - 3.0


def color(hexcode):
    rgb = tuple(int(hexcode[k:k+2], 16)/255 for k in (0, 2, 4))
    return tuple(c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in rgb) + (1,)


def shade_hex(s):
    return color(s) if isinstance(s, str) else s


class Chart:
    def __init__(self, w, h):
        self.w, self.h = max(.003, w), max(.003, h)
        charts.append(self)


class Part:
    def __init__(self, name, origin=(0, 0, 0)):
        self.name, self.origin = name, V(origin)
        self.v, self.f, self.info = [], [], []
        parts.append(self)

    def verts(self, vs):
        i = len(self.v)
        self.v.extend(V(p) for p in vs)
        return list(range(i, len(self.v)))

    def face(self, indices, mat, tone, style=0, smooth=False, uv_data=None):
        # Physical chart coordinates also give the paint shader panel-local coordinates.
        if uv_data is None:
            vs = [self.v[i] for i in indices]
            a = (vs[1]-vs[0]).normalized()
            b = (vs[-1]-vs[0])
            b = (b-a*b.dot(a)).normalized()
            coords = [((p-vs[0]).dot(a), (p-vs[0]).dot(b)) for p in vs]
            x0 = min(x for x,y in coords)
            y0 = min(y for x,y in coords)
            coords = [(x-x0,y-y0) for x,y in coords]
            chart = Chart(max(x for x,y in coords), max(y for x,y in coords))
        else:
            chart, coords = uv_data
        self.f.append(indices)
        self.info.append((mat, tone, style, smooth, chart, coords))

    def finish(self, parent, parent_origin):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([p-self.origin for p in self.v], [], self.f)
        used = sorted(set(info[0] for info in self.info))
        for i in used:
            mesh.materials.append(materials[i])
        uv = mesh.uv_layers.new(name='Atlas')
        local = mesh.attributes.new('PanelSpace', 'FLOAT_VECTOR', 'CORNER')
        params = mesh.attributes.new('Surface', 'FLOAT_COLOR', 'FACE')
        for poly, (mat,tone,style,smooth,chart,coords) in zip(mesh.polygons,self.info):
            poly.material_index = used.index(mat)
            poly.use_smooth = smooth
            params.data[poly.index].color = (tone, style, 0, 1)
            for li,(a,b) in zip(poly.loop_indices,coords):
                local.data[li].vector = (a/chart.w,b/chart.h,0)
                if chart.swap:
                    a,b = b,a
                uv.data[li].uv = ((chart.x+3.5+a*chart.scale)/2048,
                                  (chart.y+3.5+b*chart.scale)/2048)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent, obj.location = parent, self.origin-V(parent_origin)
        self.obj = obj


def pack_atlas():
    # Pack the real surface area of each face or curved strip, including island gutters.
    for c in charts:
        c.swap = c.h > c.w
    ordered = sorted(charts, key=lambda c:(min(c.w,c.h),max(c.w,c.h)), reverse=True)
    def arrange(scale):
        shelves = []
        height = 0
        for c in ordered:
            w,h = (math.ceil(v*scale)+7 for v in (max(c.w,c.h),min(c.w,c.h)))
            if w > 2048:
                return False
            for row in shelves:
                if row[0]+w <= 2048 and h <= row[2]:
                    break
            else:
                if height+h > 2048:
                    return False
                row = [0,height,h]
                shelves.append(row)
                height += h
            c.x,c.y,c.scale = row[0],row[1],scale
            row[0] += w
        return True
    lo,hi=1,1000
    for _ in range(15):
        s=(lo+hi)*.5
        if arrange(s):
            lo=s
        else:
            hi=s
    assert arrange(lo)
    print('Atlas:',len(charts),'charts at',round(lo,1),'texels/tile',flush=True)


def loft(part, rings, mat, *, bands=None, caps=(True,True), capm=None,
         styles=None, smooth=False, tone=None, split=0, capstyle=0):
    # Rings run counterclockwise as seen from the positive extrusion axis.
    tone = rng.uniform(.09,.91) if tone is None else tone
    ids = [part.verts(row) for row in rings]
    n = len(ids[0])
    capm = capm or (mat,mat)
    if caps[0]:
        part.face(ids[0][::-1],capm[0],tone)
    if caps[1]:
        part.face(ids[-1],capm[1],tone,capstyle)
    us=[0]
    for i in range(n):
        j=(i+1)%n
        us.append(us[-1]+max((row[i]-row[j]).length for row in rings))
    vs=[0]
    for r,q in zip(rings,rings[1:]):
        vs.append(vs[-1]+sum((a-b).length for a,b in zip(r,q))/n)
    split = split or n
    for first in range(0,n,split):
        end = min(n,first+split)
        chart=Chart(us[end]-us[first],vs[-1])
        for i in range(first,end):
            j=(i+1)%n
            a,b=us[i]-us[first],us[i+1]-us[first]
            for k in range(len(rings)-1):
                m = bands[k] if bands is not None else mat
                style=styles[k] if styles else 0
                coords=[(a,vs[k]),(b,vs[k]),(b,vs[k+1]),(a,vs[k+1])]
                part.face([ids[k][i],ids[k][j],ids[k+1][j],ids[k+1][i]],m,tone,style,
                          smooth[k] if isinstance(smooth,list) else smooth,(chart,coords))


def outline(w,h,c):
    a,b=w/2,h/2
    c=min(c,a*.7,b*.7)
    if c <= 0:
        return [(-a,-b),(a,-b),(a,b),(-a,b)]
    return [(-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]


def plate(part,center,w,h,thick,mat=P,cut=.01,lip=.0015,u=X,v=Y,tone=None,style=1,base=False):
    u,v=V(u).normalized(),V(v).normalized()
    n=u.cross(v).normalized()
    center=V(center)
    levels=[(-thick*.5,0),(thick*.5-lip,0),(thick*.5,lip)] if lip else [(-thick*.5,0),(thick*.5,0)]
    rings=[[center+u*x+v*y+n*z for x,y in outline(w-2*off,h-2*off,max(.00005,cut-off*.35) if cut else 0)] for z,off in levels]
    loft(part,rings,mat,styles=[style]*(len(rings)-1),tone=tone,caps=(base,True),capstyle=style)


def axes(n):
    n=V(n).normalized()
    u=(Z.cross(n) if abs(n.z)<.95 else X-n*n.x).normalized()
    return u,n.cross(u).normalized(),n


def lathe(part,start,axis,profile,mat,nseg=16,capm=None,smooth=True,phase=0,caps=(True,True)):
    u,v,n=axes(axis)
    circle=[u*math.cos(i*TAU/nseg+phase)+v*math.sin(i*TAU/nseg+phase) for i in range(nseg)]
    rings=[[V(start)+n*row[0]+d*row[1] for d in circle] for row in profile]
    bands=[row[2] if len(row)>2 else mat for row in profile[:-1]]
    loft(part,rings,mat,bands=bands,caps=caps,capm=capm,smooth=smooth)


def rod(part,a,b,r,mat=M,seg=8,r2=None):
    a,b=V(a),V(b)
    lathe(part,a,b-a,[(0,r),((b-a).length,r if r2 is None else r2)],mat,seg,caps=(False,True))


def tube(part,points,r,mat=M,n=6):
    pts=list(map(V,points))
    rings=[]
    prev=None
    for i,p in enumerate(pts):
        d=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        if prev is None:
            u=axes(d)[0]
        else:
            u=(prev-d*prev.dot(d)).normalized()
        v=d.cross(u)
        rings.append([p+r*(u*math.cos(TAU*j/n)+v*math.sin(TAU*j/n)) for j in range(n)])
        prev=u
    loft(part,rings,mat,smooth=True,caps=(False,False))


def bolt(part,p,n,r=.009,mat=M):
    # A low chamfered bolt head. The underside is buried in its mounting face.
    u,v,n=axes(n)
    p=V(p)
    rim=[p+r*(u*math.cos(j*TAU/6)+v*math.sin(j*TAU/6)) for j in range(6)]
    ids=part.verts(rim+[p+n*.004])
    uv=[(.5+.5*math.cos(j*TAU/6),.5+.5*math.sin(j*TAU/6)) for j in range(6)]
    ch=Chart(2*r,2*r)
    for j in range(6):
        k=(j+1)%6
        coords=[(a*2*r,b*2*r) for a,b in [uv[j],uv[k],(.5,.5)]]
        part.face([ids[j],ids[k],ids[-1]],mat,.55,uv_data=(ch,coords))


def handle(part,p,u=X,up=Z,w=.055,h=.018,r=.0035,mat=M):
    p,u,up=V(p),V(u),V(up)
    tube(part,[p+u*x+up*z for x,z in [(-w/2,0),(-w/2,h*.65),(-w*.40,h),(w*.40,h),(w/2,h*.65),(w/2,0)]],r,mat)


def make_tracks(tr):
    # Fit one belt over the raised end wheels and the lower road-wheel run.
    # The four arcs share a radius, so the sloping segments are common tangents.
    end=.926
    last_wheel=.702
    axle_z=.219
    wheel_z=.140
    radius=.121
    slope=math.atan2(axle_z-wheel_z,end-last_wheel)
    a=math.pi-slope
    b=math.pi+slope
    path_segments=[]
    route=[]
    def arc(cy,cz,begin,finish,steps):
        def sample(distance):
            theta=begin+distance/radius
            return (cy+radius*math.sin(theta),cz+radius*math.cos(theta),
                    math.cos(theta),-math.sin(theta))
        length=radius*(finish-begin)
        path_segments.append((length,sample))
        route.extend(sample(length*i/steps) for i in range(steps))
    def straight(cy,cz,theta,length):
        def sample(distance):
            dy,dz=math.cos(theta),-math.sin(theta)
            return (cy+radius*math.sin(theta)+distance*dy,
                    cz+radius*math.cos(theta)+distance*dz,dy,dz)
        path_segments.append((length,sample))
        route.append(sample(0))
    incline=math.hypot(axle_z-wheel_z,end-last_wheel)
    arc(end,axle_z,0,a,10)
    straight(end,axle_z,a,incline)
    arc(last_wheel,wheel_z,a,math.pi,2)
    straight(last_wheel,wheel_z,math.pi,2*last_wheel)
    arc(-last_wheel,wheel_z,math.pi,b,2)
    straight(-last_wheel,wheel_z,b,incline)
    arc(-end,axle_z,b,TAU,10)
    straight(-end,axle_z,TAU,2*end)
    perimeter=sum(length for length,_ in path_segments)
    def path(distance):
        for length,sample in path_segments:
            if distance<=length:
                return sample(distance)
            distance-=length
        return route[0]

    for sign in [-1,1]:
        x=sign*.538
        # Tread casing cross section and removable grousers.
        rings=[]
        for y,z,dy,dz in route:
            normal=V((0,-dz,dy)).normalized()
            c=V((x,y,z))
            rings.append([c+X*dx+normal*h for dx,h in [(-.108,.007),(.108,.007),(.108,-.014),(-.108,-.014)]])
        for i in range(len(rings)):
            ids=tr.verts(rings[i]+rings[(i+1)%len(rings)])
            for k in range(4):
                j=(k+1)%4
                tr.face([ids[k],ids[j],ids[4+j],ids[4+k]],D if k==0 else M,.5)
        for i in range(55):
            y,z,dy,dz=path((i+.5)*perimeter/55)
            tangent=V((0,dy,dz))
            normal=X.cross(tangent)
            c=V((x,y,z))
            plate(tr,c+normal*.012,.224,.038,.014,M,0,0,u=X,v=tangent,style=0,base=False)
            # Small hinge knuckles articulate the exposed ends of the shoes.
            if i%3==0:
                lathe(tr,c+sign*X*.10,sign*X,[(0,.013),(.011,.013)],D,6,caps=(False,True))
        n=X*sign
        for i in range(7):
            y=-last_wheel+last_wheel*i/3
            c=V((sign*.448,y,wheel_z))
            # Outer rubber tyre, dished stamped web and projecting hub.
            lathe(tr,c,n,[(0,.107,D),(.141,.111,D),(.15,.103,D),(.15,.088,P),
                            (.135,.068,P),(.143,.038,P),(.156,.033)],P,16,capm=(D,P),caps=(False,True))
            for j in range(6):
                a=j*TAU/6+.20*(i%2)
                bolt(tr,c+n*.143+Y*(.059*math.cos(a))+Z*(.059*math.sin(a)),n,.008,P)
        # Rear toothed drive wheels.
        c=V((sign*.454,end,axle_z))
        tooth=[]
        for j in range(11):
            for da,r in [(-.46,.095),(-.25,.114),(.22,.114),(.43,.095)]:
                a=(j+da)*TAU/11
                tooth.append(Y*math.cos(a)*r+Z*math.sin(a)*r*sign)
        loft(tr,[[c+n*s+d for d in tooth] for s in [.018,.127]],M,caps=(False,True))
        lathe(tr,c+n*.127,n,[(0,.091),(.009,.085),(.009,.064),(.016,.043),(.023,.039)],P,14,caps=(False,True))
        for j in range(7):
            a=j*TAU/7
            lathe(tr,c+n*.137+Y*(.071*math.cos(a))+Z*(.071*math.sin(a)),n,[(0,.014),(.002,.014)],D,6,caps=(False,True))
        c=V((sign*.45,-end,axle_z))
        lathe(tr,c,n,[(0,.102),(.012,.110),(.13,.110),(.145,.105),(.145,.091),(.13,.074),(.137,.042),(.157,.035)],P,16,caps=(False,True))
        for j in range(6):
            a=j*TAU/6
            bolt(tr,c+n*.144+Y*(.083*math.cos(a))+Z*(.083*math.sin(a)),n,.011)
        for y in [-.56,0,.56]:
            lathe(tr,(sign*.465,y,.298),n,[(0,.045),(.097,.045),(.10,.033)],D,10,caps=(False,True))


def hull_rings(hu):
    def row(z,w,y0,y1,frontcut,rearcut):
        return [V((x,y,z)) for x,y in [(-w+frontcut,y0),(w-frontcut,y0),(w,y0+frontcut),(w,y1-rearcut),
                                          (w-rearcut,y1),(-w+rearcut,y1),(-w,y1-rearcut),(-w,y0+frontcut)]]
    loft(hu,[row(.118,.412,-.928,.986,.11,.065),row(.276,.494,-1.12,1.085,.106,.07),
             row(.309,.515,-1.125,1.102,.095,.075),row(.45,.505,-.69,1.125,.075,.062)],P,split=1,
         styles=[1,1,1])
    lathe(hu,RING-Z*.022,Z,[(0,.387),(.013,.407,D),(.023,.404),(.034,.378)],M,36)
    # Upper glacis cassette field. Keep an exposed steel margin around the pack.
    d=V((0,.435,.141)).normalized()
    n=X.cross(d)
    def glacis(x,y):
        return V((x,y,.309+(y+1.125)*.141/.435))
    for j in range(3):
        for i in range(6):
            x=(i-2.5)*.142
            y=-1.038+j*.128
            c=glacis(x,y)
            plate(hu,c+n*.017,.135,.126,.033,P,.009,.0035,v=d)
            for dx in [-.052,.052]:
                bolt(hu,c+X*dx+d*.045+n*.034,n,.0048,M)
    # Driver's small access cover and armoured episcopes behind the glacis.
    plate(hu,(-.067,-.554,.457),.306,.171,.019,P,.043,.004)
    plate(hu,(-.067,-.594,.472),.194,.055,.024,P,.008,.003)
    for x in [-.126,-.067,-.008]:
        plate(hu,(x,-.624,.474),.047,.014,.008,G,.002,0)
    for x in [-.17,.032]:
        rod(hu,(x-.023,-.488,.472),(x+.023,-.488,.472),.011,M,10)
    for s in [-1,1]:
        # Folded fenders and individual suspended skirt sections.
        plate(hu,(s*.54,-.008,.359),.202,2.09,.034,P,.048,.004)
        for j in range(7):
            y=-.88+j*.292
            # Local cross section goes around the sloping shoulder down to the detachable flap.
            side=[(.442,.405),(.507,.437),(.609,.415),(.644,.371),(.651,.232),(.637,.220),(.619,.231),(.611,.353),(.502,.404)]
            points=[[V((s*x,y+dy,z)) for x,z in side] for dy in [-.141,.141]]
            if s<0:
                points=[r[::-1] for r in points]
            team=1 <= j <= 5
            loft(hu,points,P,bands=[T if team else P],split=1,styles=[1],capm=(M,M))
            if team:
                # Each cassette sits proud of the sloped skirt shoulder on its carrier.
                across = V((s,0,-.35)).normalized()
                normal = (-s*Y).cross(across)
                for dy in (-.068,.068):
                    c = V((s*.570,y+dy,.429)) + normal*.010
                    plate(hu,c,.126,.106,.017,T,0,.0018,u=-s*Y,v=across,style=1)
                    bolt(hu,c+across*.033+Y*.041+normal*.0085,normal,.0048,M)
            # Slightly overlapping lower dust flap and external fixing pins.
            plate(hu,(s*.637,y,.231),.264,.073,.012,D,.009,.001,u=Y*s,v=Z)
            for dy in [-.098,.098]:
                bolt(hu,(s*.651,y+dy,.342),X*s,.0085)
            rod(hu,(s*.514,y-.043,.438),(s*.514,y+.043,.438),.009,P,8)
        # Front towing eyes, lamp bodies, guard cages and wire runs.
        x=s*.379
        plate(hu,(x,-1.047,.294),.115,.087,.046,P,.014,.004,v=d)
        tube(hu,[(x-.034,-1.043,.297),(x-.034,-1.102,.285),(x-.026,-1.123,.265),
                 (x+.019,-1.126,.256),(x+.033,-1.108,.269),(x+.033,-1.044,.291)],.012,M,9)
        first_lamp_vertex=len(hu.v)
        x=s*.521
        plate(hu,(x,-.827,.397),.088,.113,.065,P,.009,.002)
        lathe(hu,(x,-.803,.439),-Y,[(0,.034),(.049,.044),(.061,.044,M),(.064,.035)],P,16,capm=(P,G))
        for y in [-.884,-.81]:
            tube(hu,[(x-.052,y,.399),(x-.052,y,.462),(x-.033,y,.49),
                     (x+.034,y,.49),(x+.052,y,.462),(x+.052,y,.399)],.0045,M)
        for dx in [-.034,.034]:
            rod(hu,(x+dx,-.884,.49),(x+dx,-.81,.49),.0035,M,7)
        for point in hu.v[first_lamp_vertex:]:
            point.z += .038
        # Rear fender bins, hinged lids.
        plate(hu,(s*.539,.864,.425),.143,.316,.057,P,.017,.003)
        plate(hu,(s*.539,.864,.457),.147,.314,.014,P,.017,.002)
        handle(hu,(s*.54,.86,.465),Y,w=.060,h=.012,r=.003)
    # A field recovery cable is doubled back through two cradles on the right bow.
    cable=[(.239,-.661),(.307,-.651),(.370,-.624),(.411,-.576),(.427,-.507),
           (.431,-.409),(.423,-.328),(.412,-.301),(.399,-.293),(.385,-.307),
           (.384,-.341),(.393,-.410),(.389,-.502),(.372,-.563),(.343,-.602),(.298,-.622)]
    tube(hu,[(x,y,.459) for x,y in cable],.0075,M,6)
    for x,y in [cable[0],cable[-1]]:
        tube(hu,[(x+.009,y+.001,.461),(x-.010,y-.006,.462),(x-.034,y-.020,.463),
                 (x-.052,y-.017,.462),(x-.057,y-.007,.462),(x-.047,y+.002,.462),
                 (x-.026,y+.004,.462),(x-.010,y-.006,.462)],.005,M,6)
        rod(hu,(x-.011,y-.003,.459),(x+.016,y+.004,.459),.010,M,8)
    for y in [-.493,-.377]:
        plate(hu,(.408,y,.469),.065,.013,.009,P,0,0)
    # Recessed radiator packs with individual canted louvers and central removable service panel.
    for s in [-1,1]:
        x=s*.244
        plate(hu,(x,.807,.454),.291,.427,.013,M,.020,.002)
        plate(hu,(x,.807,.463),.265,.399,.009,D,.015,.001)
        for j in range(15):
            y=.627+j*.0256
            plate(hu,(x,y,.476),.248,.014,.015,P,0,0,v=V((0,.96,.28)))
        for dx in [-.086,.086]:
            rod(hu,(x+dx,.619,.485),(x+dx,.994,.485),.0035,M,6)
        for dx in [-.129,.129]:
            for y in [.616,.999]:
                bolt(hu,(x+dx,y,.4635),Z,.006)
    plate(hu,(0,.799,.46),.15,.418,.021,P,.012,.003)
    for y in [.673,.925]:
        handle(hu,(0,y,.472),w=.072,h=.013)
    for s in [-1,1]:
        # Rear drum cradle and folded steel retaining straps.
        for ax in [.155,.438]:
            x=s*ax
            plate(hu,(x,1.159,.297),.041,.245,.035,M,.006,.002)
            rod(hu,(x,1.053,.249),(x,1.229,.308),.011,P,8)
        start=V((s*.052,1.222,.365))
        axis=s*X
        lathe(hu,start,axis,[(0,.073),(.005,.083),(.014,.083),(.017,.078),(.470,.078),(.474,.083),(.483,.083),(.488,.073)],P,18)
        for pos in [.11,.368]:
            lathe(hu,start+axis*pos,axis,[(0,.0785),(.004,.081),(.025,.081)],M,18,caps=(False,False))
        lathe(hu,start+axis*.23+Z*.078,Z,[(0,.019),(.006,.019),(.009,.015)],M,10)
        bolt(hu,start+axis*.491,axis,.014,P)
    # A peeled, uneven timber with an elliptical cross section and visible end grain.
    bark=[]
    noise=[rng.uniform(.92,1.08) for i in range(17)]
    for i,xx in enumerate([-.599,-.571,-.31,-.04,.22,.47,.594]):
        ring=[]
        for j,k in enumerate(noise):
            a=j*TAU/len(noise)
            ring.append(V((xx+(rng.uniform(-.005,.005) if i in (0,6) else 0),
                           1.143+(.052+.004*math.cos(xx*5))*k*math.cos(a),.216+.050*k*math.sin(a)+.006*math.cos(4*xx))))
        bark.append(ring)
    loft(hu,bark,W)
    for x in [-.391,.397]:
        lathe(hu,(x,1.144,.217),X,[(0,.057),(.022,.057)],M,18,caps=(False,False))


def turret_shell(tu):
    cy=RING.y
    # A flattened cast shell. The plan has a fuller rear half and softly
    # radiused shoulders. All meridians converge on the same turned ring.
    def surface(a,scale,z):
        sa,ca=math.sin(a),math.cos(a)
        x=math.copysign(abs(sa)**.78,sa)*.46*(1-.055*ca)
        y=-math.copysign(abs(ca)**.78,ca)*(.49 if ca>0 else .465)
        return V((x*scale,cy+y*scale,z))
    layers=[(.846,.469),(.955,.492),(1,.53),(1.014,.563),(.995,.594),(.942,.631),
            (.861,.671),(.785,.703),(.716,.726),(.655,.737),(.610,.738)]
    rings=[[surface(j*TAU/32,s,z) for j in range(32)] for s,z in layers]
    loft(tu,rings,P,smooth=True,split=8,caps=(False,True))
    lathe(tu,RING,Z,[(0,.381),(.010,.39),(.025,.378)],M,36)
    # Two courses of cassettes on the cast cheek. Their seat follows the
    # casting meridians and the cap is raised along the local surface normal.
    for side in [-1,1]:
        for row,(a0,step,count,s0,z0,s1,z1) in enumerate([
            (.325,.245,6,1.018,.546,.957,.633),
            (.405,.238,6,.960,.633,.773,.707)]):
            for k in range(count):
                lo=a0+k*step
                hi=lo+step-.012
                loop=[surface(side*lo,s0,z0+.002),surface(side*hi,s0,z0+.002),
                      surface(side*hi,s1,z1-.003),surface(side*lo,s1,z1-.003)]
                if side<0:
                    loop.reverse()
                u=(loop[1]-loop[0]).normalized()
                v=(loop[3]-loop[0]).normalized()
                n=u.cross(v).normalized()
                ctr=sum(loop,V((0,0,0)))/4
                if n.dot(ctr-V((0,cy,.52)))<0:
                    loop.reverse()
                    n=-n
                # Narrow bevel along the lip of each cassette catches raking sunlight.
                outer=[p+n*.036 for p in loop]
                crown=[p.lerp(ctr+n*.039,.055)+n*.003 for p in outer]
                loft(tu,[loop,outer,crown],P,styles=[1,0],split=1,caps=(False,True),capstyle=1)
                if k%2==0:
                    for p in [crown[0],crown[2]]:
                        bolt(tu,p.lerp(sum(crown,V((0,0,0)))/4,.24),n,.0054)
        # Bent applique follows a sequence of meridians on the cast roof.
        # Its inner edge lies on the flat crown. The outer edge turns down the shoulder.
        for lo,hi in [(.79,1.53),(1.553,2.42)]:
            rows=[(.551,.748),(.655,.748),(.716,.737),(.785,.715),(.856,.684)]
            angles=[lo+(hi-lo)*i/5 for i in range(6)]
            vertices=[[surface(side*a,scale,z) for a in angles] for scale,z in rows]
            ids=[tu.verts(row) for row in vertices]
            for j in range(len(rows)-1):
                for k in range(len(angles)-1):
                    face=[ids[j][k],ids[j+1][k],ids[j+1][k+1],ids[j][k+1]]
                    tu.face(face if side>0 else face[::-1],T,.46)
            rim=vertices[0]+[r[-1] for r in vertices[1:]]+vertices[-1][-2::-1]+[r[0] for r in vertices[-2:0:-1]]
            for a,b in zip(rim,rim[1:]+rim[:1]):
                pts=[a,b,b-Z*.010,a-Z*.010]
                tu.face(tu.verts(pts if side>0 else pts[::-1]),T,.30,1)
            for a in (lo+.10,hi-.10):
                bolt(tu,surface(side*a,.63,.748),Z,.006)
                bolt(tu,surface(side*a,.80,.7095),V((side*.68,0,.73)),.0058)
        # Paired smoke launcher clusters tilt away from the roof.
        plate(tu,(side*.432,.235,.602),.199,.063,.044,P,.011,.003,u=Y*side,v=Z)
        for i in range(4):
            y=.164+.052*i
            a=V((side*(.65+i*.025),-.37+i*.15,.75)).normalized()
            c=V((side*.440,y,.585))
            lathe(tu,c,a,[(0,.014),(.022,.019),(.028,.0245),(.100,.0245,M),(.110,.0245),(.111,.018,D),(.098,.017)],
                  P,10,capm=(M,D),caps=(False,True))
        # Foundry seam along the back shoulder and grab rail below the roof.
        tube(tu,[surface(side*a,.983,.57)+V((side*.009,0,0)) for a in [1.88,2.04,2.20,2.36,2.52,2.68]],.004,P,6)
        handle(tu,(side*.414,.317,.609),Y,X*side,w=.13,h=.026,r=.0055)
    # Rear counterweight / stowage chest with folded ribs and draw latches.
    plate(tu,(0,.563,.608),.566,.178,.135,P,.043,.009)
    plate(tu,(0,.566,.680),.580,.182,.017,T,.037,.004)
    for x in [-.206,-.074,.074,.206]:
        plate(tu,(x,.567,.691),.012,.136,.009,P,.004,.001)
    for x in [-.18,.18]:
        plate(tu,(x,.654,.636),.031,.052,.009,M,.003,.001,u=-X,v=Z)
        rod(tu,(x-.024,.653,.660),(x+.024,.653,.660),.0065,P,8)
    # Commander's annular vision cupola and independent loader's lid.
    c=V((-.130,.124,.736))
    lathe(tu,c,Z,[(0,.126),(.009,.128),(.016,.121,D),(.034,.120),(.039,.126),(.044,.120)],P,28)
    for i in range(8):
        a=i*TAU/8
        radial=V((math.cos(a),math.sin(a),0))
        tang=Z.cross(radial)
        plate(tu,c+radial*.119+Z*.025,.047,.013,.006,G,.002,0,u=tang,v=Z)
    lathe(tu,c+Z*.043,Z,[(0,.112),(.008,.114),(.012,.105)],P,28)
    handle(tu,c+V((0,.012,.056)),w=.057,h=.012)
    for dx in [-.047,.047]:
        rod(tu,c+V((dx-.016,.092,.052)),c+V((dx+.016,.092,.052)),.009,M,9)
    l=V((.138,.101,.739))
    lathe(tu,l,Z,[(0,.111),(.007,.116),(.012,.108)],M,24)
    plate(tu,l+Z*.016,.186,.182,.017,P,.038,.003)
    rod(tu,l+V((-.067,.077,.022)),l+V((.069,.077,.022)),.0095,P,12)
    handle(tu,l+V((0,-.030,.025)),w=.055,h=.016)
    # Raised sight housings with deep, dark optical apertures and brows.
    for x,y,w in [(.128,-.100,.113),(-.157,-.102,.066),(.039,.308,.072)]:
        plate(tu,(x,y,.745),w+.02,.071,.022,P,.009,.003)
        plate(tu,(x,y,.760),w,.049,.021,D,.005,.001)
        plate(tu,(x,y-.025,.763),w*.78,.008,.013,G,.003,0)
        plate(tu,(x,y-.005,.775),w+.012,.067,.008,P,.006,.001)
    # Machine gun and ammunition tin on the forward arc of the cupola ring.
    m=V((-.218,.040,.785))
    lathe(tu,m,Z,[(0,.025),(.010,.025),(.013,.016),(.048,.014)],M,12)
    for x in [-.025,.025]:
        plate(tu,m+V((x,-.005,.057)),.010,.047,.043,P,.003,.001)
    plate(tu,m+V((0,-.024,.083)),.042,.136,.039,M,.005,.002)
    plate(tu,m+V((0,-.024,.107)),.045,.093,.012,M,.004,.001)
    rod(tu,m+V((-.03,-.005,.068)),m+V((.03,-.005,.068)),.009,M,8)
    lathe(tu,m+V((0,-.089,.085)),-Y,[(0,.015),(.031,.016),(.042,.0125),(.086,.0125),
           (.091,.008),(.166,.007),(.167,.010),(.188,.010),(.188,.006),(.184,.005)],M,10,capm=(M,D))
    for ax in [.050,.064,.078]:
        lathe(tu,m+V((0,-.089-ax,.085)),-Y,[(0,.014),(.004,.014)],D,12,caps=(False,False))
    for x in [-.011,.011]:
        rod(tu,m+V((x,.04,.092)),m+V((x,.092,.062)),.006,M,7)
    rod(tu,m+V((-.015,.091,.060)),m+V((.016,.091,.060)),.009,D,8)
    plate(tu,m+V((-.043,-.024,.068)),.041,.067,.055,P,.004,.001)
    plate(tu,m+V((-.043,-.024,.098)),.045,.071,.008,M,.003,.001)
    # Spring base and short whip, with a barely perceptible backward rake.
    a=V((.215,.362,.714))
    lathe(tu,a,Z,[(0,.019),(.016,.019),(.019,.010),(.045,.008)],M,12)
    for i in range(4):
        lathe(tu,a+Z*(.019+i*.006),Z,[(0,.010),(.003,.010)],D,10,caps=(False,False))
    rod(tu,a+Z*.043,a+V((.011,.029,.174)),.0033,M,8,.0014)


def make_gun(gu):
    c=PIVOT
    # Armoured trunnion cover, corrugated dust boot, thermal jacket, extractor and bored muzzle.
    rings=[]
    for dy,w,h,z in [(.072,.271,.172,.0),(-.043,.257,.173,.002),(-.132,.201,.147,.005)]:
        rings.append([c+V((x,dy,y+z)) for x,y in outline(w,h,.038)])
    loft(gu,rings,P,split=1,styles=[1,1])
    axis=-Y
    mouth=V((0,-.481,.599))
    lathe(gu,mouth,axis,[(0,.081),(.020,.087),(.027,.078),(.042,.082),(.050,.073),
          (.065,.076),(.074,.064),(.090,.063),(.093,.054)],D,16,caps=(False,False))
    start=mouth+axis*.082
    end=start.y-MUZZLE
    profile=[(0,.055,M),(.028,.058,P),(.046,.055,P),(.052,.048,P),
             (.235,.044,P),(.237,.048,M),(.250,.048,P),(.253,.044,P),
             (.333,.042,P),(.343,.051,P),(.366,.057,P),(.501,.054,P),(.524,.041,P),(.532,.040,P),
             (.721,.037,P),(.724,.039,M),(.737,.039,P),(.740,.036,P),
             (.931,.033,M),(.936,.035,M),(.948,.035,P),(.950,.032,P),
             (end-.130,.030,M),(end-.120,.038,M),(end-.105,.040,M),(end-.018,.040,M),
             (end-.016,.042,M),(end-.005,.042,M),(end,.038,M),(end,.026,D),(end-.015,.024,D),(end-.090,.023,D)]
    lathe(gu,start,axis,profile,P,16,capm=(M,D),caps=(False,True))
    for s in [-1,1]:
        bolt(gu,c+V((s*.130,-.028,.004)),s*X,.019,P)


class Shader:
    """Small expressions for constructing Blender's offline bake and preview shaders."""
    def __init__(self,mat):
        self.nt=mat.node_tree
        self.nt.nodes.clear()
        self.out=self.node('ShaderNodeOutputMaterial')

    def node(self,kind):
        return self.nt.nodes.new(kind)

    def feed(self,socket,value):
        if isinstance(value,bpy.types.NodeSocket):
            self.nt.links.new(value,socket)
        else:
            socket.default_value=value

    def math(self,op,a,b=0,clamp=False):
        node=self.node('ShaderNodeMath')
        node.operation=op
        self.feed(node.inputs[0],a)
        self.feed(node.inputs[1],b)
        node.use_clamp=clamp
        return node.outputs[0]

    def mul(self,*args):
        out=args[0]
        for b in args[1:]:
            out=self.math('MULTIPLY',out,b)
        return out

    def add(self,a,b):
        return self.math('ADD',a,b)

    def sub(self,a,b):
        return self.math('SUBTRACT',a,b)

    def ramp(self,x,a,b,c=0,d=1):
        node=self.node('ShaderNodeMapRange')
        node.interpolation_type='SMOOTHERSTEP'
        for i,value in enumerate([x,a,b,c,d]):
            self.feed(node.inputs[i],value)
        return node.outputs[0]

    def vec(self,op,a,b):
        n=self.node('ShaderNodeVectorMath')
        n.operation=op
        self.feed(n.inputs[0],a)
        self.feed(n.inputs[1],b)
        return n.outputs['Vector']

    def sep(self,v):
        n=self.node('ShaderNodeSeparateXYZ')
        self.feed(n.inputs[0],v)
        return list(n.outputs)

    def noise(self,p,scale,detail=3,rough=.62,distort=0):
        n=self.node('ShaderNodeTexNoise')
        for key,value in [('Vector',p),('Scale',scale),('Detail',detail),('Roughness',rough),('Distortion',distort)]:
            self.feed(n.inputs[key],value)
        return n.outputs['Fac']

    def mix(self,fac,a,b,mode='MIX'):
        n=self.node('ShaderNodeMixRGB')
        n.blend_type=mode
        for i,value in enumerate((fac,shade_hex(a),shade_hex(b))):
            self.feed(n.inputs[i],value)
        return n.outputs[0]

    def emit(self,socket):
        n=self.node('ShaderNodeEmission')
        self.feed(n.inputs['Color'],socket)
        self.feed(self.out.inputs['Surface'],n.outputs[0])
        return n

    def attr(self,name,output):
        n=self.node('ShaderNodeAttribute')
        n.attribute_name=name
        return n.outputs[output]


PALETTE=[
    ('383d2f','505640','535a43','686f59',.79,.12),
    ('484946','686a65','646662','858781',.79,.12),
    ('242624','383b34','363933','51534c',.61,.72),
    ('20221e','30322c','292d29','3e4039',.89,.08),
    ('423220','70583e','523d26','826548',.90,0),
    ('18292c','243f44','1d3339','405c60',.29,.33)]


def weather_shader(mat,index):
    s=Shader(mat)
    geo=s.node('ShaderNodeNewGeometry')
    p=geo.outputs['Position']
    x,y,z=s.sep(p)
    up=s.sep(geo.outputs['True Normal'])[2]
    tone,style,_=s.sep(s.attr('Surface','Color'))
    u,v,_=s.sep(s.attr('PanelSpace','Vector'))
    coarse=s.noise(p,8.2,4,.62,.20)
    grain=s.noise(p,132,2,.66)
    field=s.add(s.mul(coarse,.58),s.mul(tone,.26))
    field=s.add(field,s.mul(grain,.16))
    field=s.ramp(field,.16,.83)
    a,b,c,d,rough,metal=PALETTE[index]
    shade=s.mix(s.ramp(up,.26,.92),s.mix(field,a,b),s.mix(field,c,d))
    stripe=s.noise(s.vec('MULTIPLY',p,(2.1,2.1,.12)),41,3,.63,.22)
    oil=0
    if index in (P,T,M):
        # Island-local distance makes dark wear continuous around the edges.
        du=s.math('MINIMUM',u,s.sub(1,u))
        dv=s.math('MINIMUM',v,s.sub(1,v))
        edge=s.math('MINIMUM',du,dv)
        broken=s.ramp(s.add(s.mul(grain,.54),s.mul(coarse,.46)),.39,.66,.14,.88)
        wear=s.mul(s.ramp(edge,0,.054,1,0),style,broken)
        shade=s.mix(s.mul(wear,.87),shade,'303329')
        # Paint is locally abraded to its brown-black primer. Fine casting pits
        # break up the broader rubbed patches and continue across chart boundaries.
        flecks=s.noise(p,72,3,.72,.38)
        pores=s.noise(p,158,2,.61,.16)
        freckle=s.ramp(s.add(s.mul(flecks,.62),s.mul(pores,.38)),.531,.665)
        exposed=s.ramp(s.add(s.mul(coarse,.59),s.mul(tone,.41)),.28,.74,.17,.83)
        edge_zone=s.mul(s.ramp(edge,.003,.115,1,0),style)
        abrasion=s.mul(freckle,s.add(exposed,s.mul(edge_zone,.50)))
        shade=s.mix(s.mul(abrasion,.74),shade,'302d23')
        scratch_field=s.noise(s.vec('MULTIPLY',p,(2.5,.30,1.02)),71,2,.60,.22)
        scuffs=s.mul(s.ramp(scratch_field,.64,.76),s.ramp(coarse,.45,.62),.49)
        shade=s.mix(scuffs,shade,'3d4032')
        # Faded runoff starts on the lips and trails down the upper side plates.
        oxide=s.mul(s.ramp(stripe,.54,.73),s.ramp(up,.35,.86,1,.08),
                    s.ramp(coarse,.24,.68),.78)
        shade=s.mix(oxide,shade,'59432f')
        # A narrow pair of rust trails descends from each pair of skirt pins.
        wiggle=s.mul(s.sub(coarse,.50),.012)
        t=s.math('PINGPONG',s.add(s.add(y,1.026),wiggle),.146)
        dist=s.math('ABSOLUTE',s.sub(t,.048))
        trails=s.mul(s.ramp(dist,.0015,.013,1,0),s.ramp(z,.243,.335),s.ramp(z,.341,.348,1,0),
                     s.ramp(s.math('ABSOLUTE',x),.62,.647),.8)
        shade=s.mix(trails,shade,'523b28')
        # Rust washes down the glacis from the cassette fasteners. The contact
        # stain is wider near the washer and narrows toward the bottom of the run.
        dx=s.math('ABSOLUTE',s.sub(s.math('PINGPONG',s.add(x,.426),.071),.019))
        dy=s.sub(s.math('FLOORED_MODULO',s.add(y,1.072),.128),.067)
        wav=s.mul(s.sub(grain,.50),.007)
        streak_width=s.add(.002,s.mul(s.ramp(dy,-.055,-.005),.009))
        wash=s.mul(s.ramp(s.add(dx,wav),0,streak_width,1,0),
                   s.ramp(dy,-.066,-.014),s.ramp(dy,-.002,.005,1,0),
                   s.ramp(y,-1.107,-1.09),s.ramp(y,-.718,-.698,1,0),
                   s.ramp(s.math('ABSOLUTE',x),.413,.428,1,0),s.ramp(z,.31,.33),
                   s.ramp(z,.483,.50,1,0))
        shade=s.mix(s.mul(wash,.72),shade,'563b27')
        # Short, wicking marks below the lid hinge and along the rear chest latches.
        hinges=0
        for hx,hy,hz in [(-.177,.216,.789),(-.083,.216,.789),
                          (.078,.178,.761),(.200,.178,.761),(-.18,.655,.637),(.18,.655,.637)]:
            ax=s.math('ABSOLUTE',s.add(s.sub(x,hx),wav))
            ay=s.math('ABSOLUTE',s.sub(y,hy))
            bleed=s.mul(s.ramp(ax,.001,.015,1,0),s.ramp(ay,.002,.036,1,0),
                        s.ramp(z,hz-.052,hz-.012),s.ramp(z,hz+.005,hz+.011,1,0))
            hinges=s.math('MAXIMUM',hinges,bleed)
        shade=s.mix(s.mul(hinges,.67),shade,'4a3828')
        # Panel joins, with a second, narrower hairline inside selected rims.
        line=s.mul(s.ramp(s.math('ABSOLUTE',s.sub(edge,.037)),.002,.012,1,0),style,.32,broken)
        shade=s.mix(line,shade,'30332a')
        oil=s.mul(s.ramp(y,.55,.66),s.ramp(y,.98,1.04,1,0),s.ramp(z,.445,.453),
                  s.ramp(z,.485,.51,1,0),s.ramp(s.math('ABSOLUTE',x),.38,.43,1,0),
                  s.ramp(s.noise(p,10.5,3,.57,1.15),.45,.65))
        shade=s.mix(s.mul(oil,.79),shade,'27291f')
    elif index==W:
        bark=s.noise(s.vec('MULTIPLY',p,(.07,1,1)),86,4,.65,1.3)
        shade=s.mix(s.ramp(bark,.25,.75),'413323','8b7453')
        # A tight set of uneven growth rings on the sawn ends.
        yy=s.sub(y,1.143)
        zz=s.sub(z,.211)
        rr=s.math('SQRT',s.add(s.mul(yy,yy),s.mul(zz,zz)))
        ring=s.math('SINE',s.add(s.mul(rr,1470),s.mul(grain,2.5)))
        end=s.mix(s.ramp(ring,-1,1),'706048','ac9066')
        shade=s.mix(s.ramp(s.math('ABSOLUTE',x),.579,.588),shade,end)
    # Height and surface orientation carry the road dust from the tyres to the upper deck.
    dust=s.mul(s.ramp(z,.055,.596,.85,.12),s.ramp(coarse,.14,.80,.16,1),
               .72 if index!=G else .11)
    dustcol=s.mix(grain,'79694e','998669')
    if index==P:
        # The wheel webs have six shallow pressed recesses between the lug positions.
        wheel_y=s.sub(s.math('FLOORED_MODULO',s.add(y,.819),.234),.117)
        wheel_h=s.sub(z,.140)
        wheel_r=s.math('SQRT',s.add(s.mul(wheel_y,wheel_y),s.mul(wheel_h,wheel_h)))
        theta=s.math('ARCTAN2',wheel_h,wheel_y)
        recess=s.mul(s.ramp(s.math('COSINE',s.mul(theta,6)),-.18,-.80),
                     s.ramp(wheel_r,.043,.053),s.ramp(wheel_r,.070,.080,1,0),
                     s.ramp(s.math('ABSOLUTE',x),.564,.581),
                     s.ramp(s.math('ABSOLUTE',y),.808,.82,1,0),.84)
        shade=s.mix(recess,shade,'28291f')
    if index==D:
        dust=s.mul(dust,.69)
    # Dust settles in uneven patches and survives most strongly at low elevation.
    dust=s.mul(dust,s.ramp(grain,.27,.72,.64,1.20))
    shade=s.mix(dust,shade,dustcol)
    ao=s.node('ShaderNodeAmbientOcclusion')
    ao.samples=8
    ao.inputs['Distance'].default_value=.095
    shade=s.mix(s.ramp(ao.outputs['AO'],.0,1,.49,.0),shade,'282920')
    emission=s.emit(shade)
    # Linear green and blue channels carry glTF roughness and metalness.
    packed=s.node('ShaderNodeCombineColor')
    s.feed(packed.inputs[0],1)
    s.feed(packed.inputs[1],s.add(s.add(rough,s.mul(s.sub(grain,.5),.17)),s.mul(oil,-.24)))
    s.feed(packed.inputs[2],s.mul(metal,s.sub(1,s.mul(dust,.86))))
    return s,emission,packed.outputs[0]


class BakeFailure(Exception):
    """Cycles or the image encoder could not finish an atlas."""


def baked_surfaces(meshes):
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=4
    scene.render.bake.margin=3
    scene.render.bake.margin_type='EXTEND'
    bpy.ops.object.select_all(action='DESELECT')
    for ob in meshes:
        ob.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    shaders=[weather_shader(m,i) for i,m in enumerate(materials)]
    textures=[]
    for kind,size in [('Field finish',2048),('Surface response',1024)]:
        response=size==1024
        im=bpy.data.images.new(kind,size,size,alpha=False)
        im.colorspace_settings.name='Non-Color' if response else 'sRGB'
        for s,em,packed in shaders:
            target=s.node('ShaderNodeTexImage')
            target.image=im
            s.nt.nodes.active=target
            if response:
                s.feed(em.inputs['Color'],packed)
        print('Baking',kind,flush=True)
        disk=HERE/('.'+kind.replace(' ','_')+'.jpg')
        try:
            result=bpy.ops.object.bake(type='EMIT',margin=2 if response else 3,
                                       margin_type='EXTEND',use_clear=True)
            if 'FINISHED' not in result:
                raise BakeFailure('Cycles returned '+str(result))
            im.file_format='JPEG'
            im.filepath_raw=str(disk)
            im.save(quality=85)
            im.pack()
        except (RuntimeError,OSError) as error:
            raise BakeFailure(str(error)) from error
        finally:
            disk.unlink(missing_ok=True)
        textures.append(im)
    for mat in materials:
        s=Shader(mat)
        bs=s.node('ShaderNodeBsdfPrincipled')
        base=s.node('ShaderNodeTexImage')
        base.image=textures[0]
        s.feed(bs.inputs['Base Color'],base.outputs['Color'])
        tx=s.node('ShaderNodeTexImage')
        tx.image=textures[1]
        sep=s.node('ShaderNodeSeparateColor')
        s.feed(sep.inputs[0],tx.outputs['Color'])
        s.feed(bs.inputs['Roughness'],sep.outputs['Green'])
        s.feed(bs.inputs['Metallic'],sep.outputs['Blue'])
        s.feed(s.out.inputs['Surface'],bs.outputs[0])
def clear_bake_attributes(meshes):
    # Only the shared Atlas UV is needed at runtime.
    for ob in meshes:
        for nm in ['PanelSpace','Surface']:
            ob.data.attributes.remove(ob.data.attributes[nm])


def welds(hu,tu):
    # Slight scalloping of the two exposed weld runs across the front and rear plates.
    def bead(part,a,b,r,count,normal):
        a,b=V(a),V(b)
        side=(b-a).normalized().cross(normal)
        rings=[]
        for i in range(count+1):
            p=a.lerp(b,i/count)
            rr=r*(1 if i%2 else .74)
            rings.append(part.verts([p+rr*(side*math.cos(j*math.pi/3)+normal*math.sin(j*math.pi/3)) for j in range(4)]))
        chart=Chart((b-a).length,math.pi*r)
        for i in range(count):
            a0,a1=chart.w*i/count,chart.w*(i+1)/count
            for j in range(3):
                b0,b1=chart.h*j/3,chart.h*(j+1)/3
                face=[rings[i][j],rings[i+1][j],rings[i+1][j+1],rings[i][j+1]]
                part.face(face,P,.25,1,True,(chart,[(a0,b0),(a1,b0),(a1,b1),(a0,b1)]))
    bead(hu,(-.414,-.691,.450),(.414,-.691,.450),.0048,34,Z)
    bead(tu,(-.219,.652,.602),(.219,.652,.602),.0035,18,Y)


def export_asset(root,meshes):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in [root]+meshes:
        ob.select_set(True)
    result=bpy.ops.export_scene.gltf(filepath=str(HERE/'tank.glb'),export_format='GLB',
        use_selection=True,export_yup=True,export_apply=True,export_image_format='JPEG',
        export_jpeg_quality=85,export_image_quality=85,export_animations=False,
        export_cameras=False,export_lights=False,export_attributes=False,export_extras=True,
        export_vertex_color='NONE',export_tangents=False)
    if 'FINISHED' not in result:
        raise RuntimeError('glTF export failed')


def preview_ground():
    # Everything below belongs to the photographic set, created after the GLB is closed.
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.006))
    ground=bpy.context.object
    mat=bpy.data.materials.new('Preview | desert pavement')
    mat.use_nodes=True
    ground.data.materials.append(mat)
    s=Shader(mat)
    p=s.node('ShaderNodeNewGeometry').outputs['Position']
    x,y,z=s.sep(p)
    broad=s.noise(p,1.24,5,.60,.40)
    grit=s.noise(p,195,2,.69)
    middle=s.noise(p,19.0,4,.70,.27)
    field=s.add(s.add(s.mul(broad,.56),s.mul(middle,.30)),s.mul(grit,.14))
    albedo=s.mix(s.ramp(field,.28,.72),'67553e','baa17b')
    sand=s.noise(p,311,2,.70)
    pepper=s.mul(s.ramp(sand,.50,.74),s.ramp(middle,.32,.65,.2,.65))
    albedo=s.mix(pepper,albedo,'705d45')
    warp=s.noise(p,3.3,3,.65,1.45)
    vor=s.node('ShaderNodeTexVoronoi')
    vor.feature='DISTANCE_TO_EDGE'
    s.feed(vor.inputs['Vector'],s.vec('ADD',p,s.vec('MULTIPLY',warp,(.10,.12,0))))
    vor.inputs['Scale'].default_value=8.5
    cracks=s.mul(s.ramp(vor.outputs['Distance'],.001,.029,1,0),s.ramp(broad,.46,.67),.44)
    albedo=s.mix(cracks,albedo,'67553d')
    # The departing vehicle leaves two shallow patterned disturbances in the loose dust.
    depart=s.ramp(y,1.00,1.26)
    curve=s.mul(s.math('MAXIMUM',s.sub(y,1.1),0),s.math('MAXIMUM',s.sub(y,1.1),0),.063)
    wheel=s.math('ABSOLUTE',s.sub(s.math('ABSOLUTE',s.add(x,curve)),.538))
    trail=s.mul(depart,s.ramp(wheel,.071,.124,1,0),s.ramp(middle,.24,.76,.19,.72))
    pitch=s.add(s.mul(y,76.4),s.mul(middle,3.2))
    trackprint=s.mul(trail,s.ramp(s.math('COSINE',pitch),-.48,.44,.22,1))
    albedo=s.mix(s.mul(trackprint,.7),albedo,'695842')
    speck=s.ramp(grit,.35,.70,.18,.85)
    albedo=s.mix(s.mul(speck,.16),albedo,'d4bc97')
    bs=s.node('ShaderNodeBsdfPrincipled')
    s.feed(bs.inputs['Base Color'],albedo)
    bs.inputs['Roughness'].default_value=.96
    bump=s.node('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.29
    bump.inputs['Distance'].default_value=.009
    s.feed(bump.inputs['Height'],s.sub(s.add(s.mul(middle,.58),s.mul(grit,.33)),s.add(s.mul(cracks,.35),trackprint)))
    s.feed(bs.inputs['Normal'],bump.outputs[0])
    s.feed(s.out.inputs['Surface'],bs.outputs[0])

    def set_mesh(name,verts,faces,indices,colors):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(verts,[],faces)
        obj=bpy.data.objects.new(name,mesh)
        bpy.context.collection.objects.link(obj)
        for i,h in enumerate(colors):
            m=bpy.data.materials.new(name+' '+str(i))
            m.diffuse_color=color(h)
            m.use_nodes=True
            bs=m.node_tree.nodes.get('Principled BSDF')
            bs.inputs['Base Color'].default_value=color(h)
            bs.inputs['Roughness'].default_value=.95
            mesh.materials.append(m)
        for poly,idx in zip(mesh.polygons,indices):
            poly.material_index=idx
    r=random.Random(9712)
    verts,faces,indices=[],[],[]
    for i in range(3300):
        x,y=r.uniform(-3.1,3.1),r.uniform(-3.1,3.1)
        if abs(x)<.69 and abs(y)<1.17:
            continue
        rad=.0027+r.random()**4*.016
        if r.random()<.025:
            rad*=1.8
        n=r.randint(5,7)
        phase=r.random()*TAU
        sx,sy=r.uniform(.70,1.35),r.uniform(.56,1.0)
        a=len(verts)
        shape=[r.uniform(.8,1.12) for _ in range(n)]
        for level in range(2):
            for j in range(n):
                theta=phase+j*TAU/n
                rr=rad*shape[j]*(.65 if level else 1)
                verts.append((x+math.cos(theta)*sx*rr,y+math.sin(theta)*sy*rr,
                             -.0067+(r.uniform(.36,.62)*rad if level else -.0005)))
        verts.append((x+rad*.17,y-rad*.12,-.006+rad*r.uniform(.5,.82)))
        idx=r.choices(range(4),[3,4,2,1])[0]
        for j in range(n):
            k=(j+1)%n
            faces.extend([(a+j,a+k,a+n+k,a+n+j),(a+n+j,a+n+k,a+2*n)])
            indices.extend([idx,idx])
    set_mesh('Preview | gravel',verts,faces,indices,['887960','9c886a','ac997a','716751'])
    # Sparse dry stems help establish the scale at the margins of the frame.
    verts,faces,indices=[],[],[]
    for x,y in [(-1.18,-1.23),(1.49,.93),(-1.33,.58),(.19,1.91),(1.49,-.73),(-1.82,-.50),
                (-.80,1.55),(1.18,-1.61),(.24,-2.02)]:
        for j in range(r.randint(20,38)):
            theta=r.random()*TAU
            rr=r.random()*.039
            px,py=x+rr*math.cos(theta),y+rr*math.sin(theta)
            dx,dy=math.cos(theta),math.sin(theta)
            h=r.uniform(.024,.102)
            lean=r.uniform(.014,.065)
            w=r.uniform(.0012,.0035)
            a=len(verts)
            verts.extend([(px+dy*w,py-dx*w,-.006),(px-dy*w,py+dx*w,-.006),
                          (px+dx*lean*.41-dy*w*.5,py+dy*lean*.41+dx*w*.5,h*.72),
                          (px+dx*lean*.41+dy*w*.5,py+dy*lean*.41-dx*w*.5,h*.72),
                          (px+dx*lean,py+dy*lean,h)])
            faces.extend([(a,a+1,a+2,a+3),(a+3,a+2,a+4)])
            idx=r.randrange(3)
            indices.extend([idx,idx])
    set_mesh('Preview | dry grass',verts,faces,indices,['776a43','928256','ae9b6b'])


def render_preview(meshes):
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=40
    scene.cycles.use_denoising=True
    scene.cycles.adaptive_threshold=.045
    scene.cycles.max_bounces=5
    scene.render.resolution_x=1536
    scene.render.resolution_y=1120
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.film_transparent=False
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.world=bpy.data.worlds.new('High desert daylight')
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.72,.81,1,1)
    bg.inputs[1].default_value=.55
    sun=bpy.data.lights.new('Noon sun','SUN')
    sun.energy=3.45
    sun.color=(1,.92,.78)
    sun.angle=math.radians(1.25)
    ob=bpy.data.objects.new('Noon sun',sun)
    bpy.context.collection.objects.link(ob)
    ob.rotation_euler=V((-.94,1.68,-3.65)).to_track_quat('-Z','Y').to_euler()
    preview_ground()
    camera=bpy.data.cameras.new('50 degree observer')
    obj=bpy.data.objects.new('50 degree observer',camera)
    bpy.context.collection.objects.link(obj)
    elevation=math.radians(50)
    direction=V((.81,-.586,0)).normalized()*math.cos(elevation)+Z*math.sin(elevation)
    quat=(-direction).to_track_quat('-Z','Y')
    right,up=quat@X,quat@Y
    pts=[mesh.matrix_world@v.co for mesh in meshes for v in mesh.data.vertices]
    px,py=[p.dot(right) for p in pts],[p.dot(up) for p in pts]
    target=right*((max(px)+min(px))*.5)+up*((max(py)+min(py))*.5)
    camera.type='ORTHO'
    camera.ortho_scale=max((max(px)-min(px))*1.16,
        (max(py)-min(py))*scene.render.resolution_x/scene.render.resolution_y*1.21)
    obj.location=target+direction*6
    obj.rotation_euler=quat.to_euler()
    scene.camera=obj
    scene.render.filepath=str(HERE/'preview.png')
    print('Rendering 50 degree preview',flush=True)
    bpy.ops.render.render(write_still=True)


def read_glb():
    with open(HERE/'tank.glb','rb') as f:
        magic,version,total=struct.unpack('<4sII',f.read(12))
        assert magic==b'glTF' and version==2 and total==(HERE/'tank.glb').stat().st_size
        length,kind=struct.unpack('<I4s',f.read(8))
        assert kind==b'JSON'
        doc=json.loads(f.read(length))
        byte_length,kind=struct.unpack('<I4s',f.read(8))
        binary=f.read(byte_length)
    return doc,binary


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def team_fraction_from_above(lo,hi):
    # Sample the first visible face in ortho projection, including the gun overhang.
    scene=bpy.context.scene
    deps=bpy.context.evaluated_depsgraph_get()
    pitch=.008
    hit_count=team_count=0
    for i in range(math.ceil((hi.x-lo.x)/pitch)):
        for j in range(math.ceil((hi.y-lo.y)/pitch)):
            origin=(lo.x+(i+.5)*pitch,lo.y+(j+.5)*pitch,hi.z+.1)
            hit,_,_,face,obj,_=scene.ray_cast(deps,origin,(0,0,-1))
            if hit:
                hit_count+=1
                mat=obj.data.materials[obj.data.polygons[face].material_index]
                team_count+=mat.name=='TeamColor'
    return team_count/hit_count


def verify():
    fresh()
    glb=HERE/'tank.glb'
    bpy.ops.import_scene.gltf(filepath=str(glb))
    bpy.context.view_layer.update()
    obs=list(bpy.context.scene.objects)
    meshes=[o for o in obs if o.type=='MESH']
    names={o.name for o in obs}
    assert names=={'SovietTank','Hull','Tracks','Turret','Gun'},names
    root=bpy.data.objects['SovietTank']
    tu=bpy.data.objects['Turret']
    gun=bpy.data.objects['Gun']
    assert root.parent is None and root.matrix_world.translation.length<1e-6
    assert gun.parent==tu and all(bpy.data.objects[n].parent==root for n in ['Hull','Tracks','Turret'])
    def triple(v):
        return '('+', '.join(f'{i:.4f}' for i in v)+')'
    counts={}
    for o in meshes:
        o.data.calc_loop_triangles()
        counts[o.name]=len(o.data.loop_triangles)
        assert len(o.data.uv_layers)==1
    pts=[o.matrix_world@v.co for o in meshes for v in o.data.vertices]
    lo=V(tuple(min(p[i] for p in pts) for i in range(3)))
    hi=V(tuple(max(p[i] for p in pts) for i in range(3)))
    size=hi-lo
    doc,buf=read_glb()
    indices={n['name']:i for i,n in enumerate(doc['nodes'])}
    print('Re-imported',names,flush=True)
    serialized={}
    for mesh in doc['meshes']:
        total=0
        for prim in mesh['primitives']:
            assert prim.get('mode',4)==4
            total+=doc['accessors'][prim['indices']]['count']//3
        serialized[mesh['name']]=total
    assert serialized==counts
    print('Triangles by part',counts,'total',sum(counts.values()))
    print('Blender bounding box',triple(lo),triple(hi),'dimensions',triple(size))
    gltf_min=V((lo.x,lo.z,-hi.y))
    gltf_max=V((hi.x,hi.z,-lo.y))
    print('glTF Y-up bounding box',triple(gltf_min),triple(gltf_max))
    for ob in sorted(obs,key=lambda ob:ob.name):
        print(ob.name,'parent',ob.parent.name if ob.parent else None,'world origin',triple(ob.matrix_world.translation))
    print('Materials',sorted(m.name for m in bpy.data.materials if m.users))
    print('GLB file size',glb.stat().st_size,'bytes')
    print('Raw glTF turret translation',doc['nodes'][indices['Turret']]['translation'])
    print('Raw glTF gun translation',doc['nodes'][indices['Gun']]['translation'],flush=True)
    assert 12000<=sum(counts.values())<=22000
    assert abs(size.y-3)<.001 and 1.28<size.x<1.34 and .88<size.z<.92 and abs(lo.z)<.0001
    assert (tu.matrix_world.translation-RING).length<.0001
    assert (gun.matrix_world.translation-PIVOT).length<.0001
    assert set(m['name'] for m in doc['materials'])==set(MATS)
    assert glb.stat().st_size<4000000
    assert not any(doc.get(k) for k in ['cameras','animations'])
    assert all(p['attributes'].get('TEXCOORD_0') is not None for m in doc['meshes'] for p in m['primitives'])
    assert all('COLOR_0' not in p['attributes'] for m in doc['meshes'] for p in m['primitives'])
    assert not doc.get('extensions',{}).get('KHR_lights_punctual')
    assert all('TEXCOORD_1' not in p['attributes'] for m in doc['meshes'] for p in m['primitives'])
    assert abs(lo.y-MUZZLE)<.00001 and abs(hi.y-REAR)<.00001
    assert abs(lo.z)<.000001
    assert abs(bpy.data.objects['Tracks'].dimensions.x-1.3)<.000001
    assert doc['scenes'][0]['nodes']==[indices['SovietTank']]
    raw_turret=doc['nodes'][indices['Turret']]
    raw_gun=doc['nodes'][indices['Gun']]
    assert (V(raw_turret['translation'])-V((0,RING.z,-RING.y))).length<.00001
    trunnion_world=V(raw_gun['translation'])+V(raw_turret['translation'])
    assert (trunnion_world-V((0,PIVOT.z,-PIVOT.y))).length<.00001
    team_fraction=team_fraction_from_above(lo,hi)
    print(f'Top-view TeamColor coverage {team_fraction:.1%}',flush=True)
    assert .15 <= team_fraction <= .20
    images=doc.get('images',[])
    for im in images:
        bv=doc['bufferViews'][im['bufferView']]
        off=bv.get('byteOffset',0)
        assert im['mimeType']=='image/jpeg' and buf[off:off+2]==b'\xff\xd8'
    fallback=doc['nodes'][indices['SovietTank']].get('extras',{}).get('bake_fallback')
    if fallback is not None:
        assert not images
        finish_note=f"Cycles baking failed. The GLB uses flat PBR materials. Blender reported {fallback}."
    else:
        assert len(images)==2
        dims=sorted(tuple(i.size) for i in bpy.data.images if i.packed_file)
        assert dims==[(1024,1024),(2048,2048)],dims
        sources=set()
        for m in doc['materials']:
            pbr=m['pbrMetallicRoughness']
            sources.add(tuple(doc['textures'][pbr[key]['index']]['source']
                              for key in ('baseColorTexture','metallicRoughnessTexture')))
        assert len(sources)==1 and len(set(next(iter(sources))))==2
        finish_note=("Both maps share one UV layout across all four meshes. The 2048 × 2048 "
                     "base-colour bake carries the panel seams, dark edge wear, oxide streaks, "
                     "dust, engine-deck oil, and contact shading. The 1024 × 1024 map stores "
                     "roughness in green and metalness in blue. Both are embedded JPEGs at quality 85.")
        print('Embedded JPEG dimensions',dims,flush=True)
    preview=HERE/'preview.png'
    with open(preview,'rb') as image:
        assert image.read(8)==b'\x89PNG\r\n\x1a\n'
        image.seek(16)
        assert struct.unpack('>II',image.read(8))==(1536,1120)
    size_bytes=glb.stat().st_size
    text=f"""# Soviet breakthrough tank

Original 2041 heavy tank for an overhead RTS. The asset uses one game tile per Blender unit. All measurements below come from a fresh Blender {bpy.app.version_string} import of the delivered GLB.

## Geometry

| Node | Parent | Triangles |
| --- | --- | ---: |
| SovietTank | World | 0 |
| Hull | SovietTank | {counts['Hull']:,} |
| Tracks | SovietTank | {counts['Tracks']:,} |
| Turret | SovietTank | {counts['Turret']:,} |
| Gun | Turret | {counts['Gun']:,} |
| **Total** | | **{sum(counts.values()):,}** |

The model measures **{size.y:.4f} long × {size.x:.4f} wide × {size.z:.4f} high**. The 2.250-tile hull body runs from −1.125 to +1.125 on Blender Y. The tracks measure 1.300 across. The two rear fuel drums reach +{hi.y:.3f}. The cast roof is 0.738 high, the roof armour reaches 0.748 and the machine gun reaches {hi.z:.4f}.

The Blender bounding box runs from **{triple(lo)}** to **{triple(hi)}**. The glTF Y-up bounds run from **{triple(gltf_min)}** to **{triple(gltf_max)}**. The root lies at (0, 0, 0), centered between the track belts at ground level. Each belt encloses seven road wheels, one rear sprocket, one front idler and three return rollers.

| Pivot | Blender world, Z up | glTF translation relative to parent, Y up |
| --- | --- | --- |
| Turret ring | {triple(tu.matrix_world.translation)} | {triple(doc['nodes'][indices['Turret']]['translation'])} |
| Gun trunnion | {triple(gun.matrix_world.translation)} | {triple(doc['nodes'][indices['Gun']]['translation'])} |

Forward is −Y in Blender and +Z in the GLB. Rotate Turret around its local glTF Y axis and elevate Gun around its local X axis.

## Surfaces and export

The six materials are `Paint`, `TeamColor`, `Metal`, `Dark`, `Wood` and `Glass`. The neutral grey `TeamColor` covers the turret shoulder plates, rear stowage lid and five skirt sections per flank. It accounts for **{team_fraction:.1%}** of the top silhouette, measured with downward rays on a 0.008-tile grid. Multiply this material’s glTF base-colour factor by the team tint to preserve the baked surface detail.

{finish_note}

**GLB size** is {size_bytes:,} bytes ({size_bytes/1048576:.2f} MiB). The exported scene contains the five listed nodes and four meshes. The 50° front three-quarter preview uses a separate desert ground, lighting and camera created after export.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_tank.py` from this directory. The script builds the meshes, bakes both images, exports the GLB, renders the preview, then starts a fresh Blender process for re-import checks. To run the checks alone, append `-- --verify`.

## Limitations

{("The contact shading is baked in the forward-facing rest pose and stays fixed when the turret turns." if not fallback else finish_note)}
"""
    (HERE/'NOTES.md').write_text(text)
    print('Validation passed.',flush=True)


def main():
    fresh()
    rng.seed(2041)
    materials.clear()
    charts.clear()
    parts.clear()
    for name,palette in zip(MATS,PALETTE):
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        m.diffuse_color=color(palette[1])
        materials.append(m)
    root=bpy.data.objects.new('SovietTank',None)
    bpy.context.collection.objects.link(root)
    root.empty_display_size=.16
    hu=Part('Hull')
    tr=Part('Tracks')
    tu=Part('Turret',RING)
    gu=Part('Gun',PIVOT)
    hull_rings(hu)
    make_tracks(tr)
    sole=min(p.z for p in tr.v)
    for p in tr.v:
        p.z -= sole
    turret_shell(tu)
    make_gun(gu)
    welds(hu,tu)
    pack_atlas()
    for part in [hu,tr,tu,gu]:
        part.finish(tu.obj if part==gu else root, RING if part==gu else (0,0,0))
    meshes=[part.obj for part in parts]
    bpy.context.view_layer.update()
    try:
        baked_surfaces(meshes)
    except BakeFailure as error:
        root['bake_fallback']=str(error)
        print('Using flat PBR after bake failure:',error,flush=True)
        for material,palette in zip(materials,PALETTE):
            shader=Shader(material)
            bs=shader.node('ShaderNodeBsdfPrincipled')
            bs.inputs['Base Color'].default_value=color(palette[1])
            bs.inputs['Roughness'].default_value=palette[4]
            bs.inputs['Metallic'].default_value=palette[5]
            shader.feed(shader.out.inputs['Surface'],bs.outputs[0])
    clear_bake_attributes(meshes)
    export_asset(root,meshes)
    fresh()
    bpy.ops.import_scene.gltf(filepath=str(HERE/'tank.glb'))
    render_preview([o for o in bpy.context.scene.objects if o.type=='MESH'])
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
        '--python',str(Path(__file__).resolve()),'--','--verify'],check=True,cwd=HERE)


if __name__=='__main__':
    if '--verify' in sys.argv:
        verify()
    elif '--preview' in sys.argv:
        fresh()
        bpy.ops.import_scene.gltf(filepath=str(HERE/'tank.glb'))
        render_preview([o for o in bpy.context.scene.objects if o.type=='MESH'])
    else:
        main()
