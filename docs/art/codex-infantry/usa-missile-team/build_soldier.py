"""Build and verify the USA Missile Team infantry model. Run with Blender in background mode."""
import bpy
import math
import os
import sys
import json
import struct
from array import array
import random
from pathlib import Path
from math import sin, cos, pi, sqrt, radians, exp
from mathutils import Vector, Quaternion, Matrix
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
V = Vector
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
scene = bpy.context.scene
scene.render.fps = 24

def clean():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for collection in (bpy.data.actions, bpy.data.meshes, bpy.data.armatures,
                       bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for item in list(collection):
            if not item.users:
                collection.remove(item)

def linear(channel):
    c = channel / 255
    return c / 12.92 if c < 0.04045 else ((c + .055) / 1.055) ** 2.4

def rgb(code):
    return tuple(linear(int(code[i:i+2],16)) for i in (0,2,4))

# Palette entries describe textile, edging and hardware finishes within the five game materials.
palette = {
    'cloth':('Uniform','a18c6d'), 'crease':('Uniform','88775d'),
    'faded':('Uniform','ab9779'), 'seam':('Uniform','84735c'),
    'plate':('Gear','917d5d'), 'edge':('Gear','6a604c'), 'web':('Gear','a28d6a'),
    'thread':('Gear','b5a384'), 'pouch':('Gear','937c59'), 'pad':('Gear','756a53'),
    'shell':('Gear','a29170'), 'skin':('Skin','a4775c'), 'lip':('Skin','946a55'),
    'sclera':('Skin','b19780'), 'socket':('Skin','805f4e'), 'brow':('Skin','50483d'), 'eye':('Skin','48483e'),
    'boot':('Dark','9b8461'), 'sole':('Dark','665e4d'), 'glove':('Dark','726449'),
    'rubber':('Dark','524e43'), 'gun':('Dark','30312f'), 'metal':('Dark','424441'),
    'lens':('Dark','3c514f'), 'glassrim':('Dark','353b38'), 'tan':('Dark','918065'),
    'casing':('Dark','7a7356'), 'bumper':('Dark','2e2f2c'),
    'trim':('Dark','55523f'), 'inset':('Dark','1d1f1e'),
    'lipwear':('Dark','59584f'), 'canvas':('Gear','837253'),
    'scope':('Dark','324b48'), 'team':('TeamColor','9a9a9a')
}
verts, faces, tags, finishes, smooth, stitch, detail_uv = [], [], [], [], [], [], []
motifs=[]
parts = {}
current_part = 'Body'

def vertex(p, bone):
    verts.append(V(p))
    tags.append(bone)
    return len(verts)-1

def face(ids, finish, soft=False, sewn=False, uv=None, motif=0):
    faces.append(tuple(ids))
    finishes.append(finish)
    smooth.append(soft)
    stitch.append(sewn)
    motifs.append(motif)
    detail_uv.append(uv or [(0,0)]*len(ids))
    parts[current_part] = parts.get(current_part,0) + len(ids)-2

def signpow(t, a):
    return math.copysign(abs(t)**a,t)

def loft(rings, n, finish, bone, power=1, soft=True, warp=None, phase=0, ring_colors=None, motif=0, cap_top=True, cap_base=True):
    """Horizontal anatomical cross sections; angle zero is the front centerline."""
    loops=[]
    for j,(cx,cy,z,rx,ry) in enumerate(rings):
        loop=[]
        for k in range(n):
            t=phase+2*pi*k/n
            p=V((cx+rx*signpow(sin(t),power),cy-ry*signpow(cos(t),power),z))
            if warp:
                p=warp(p,t,j)
            loop.append(vertex(p,bone[j] if isinstance(bone,list) else bone))
        loops.append(loop)
    if cap_base:
        face(loops[0][::-1],finish)
    for j,(a,b) in enumerate(zip(loops,loops[1:])):
        col=ring_colors.get(j,finish) if ring_colors else finish
        for k in range(n):
            l=(k+1)%n
            low=(rings[j][2]-rings[0][2])/(rings[-1][2]-rings[0][2])
            high=(rings[j+1][2]-rings[0][2])/(rings[-1][2]-rings[0][2])
            face([a[k],a[l],b[l],b[k]],col,soft,uv=[(k/n,low),((k+1)/n,low),((k+1)/n,high),(k/n,high)],motif=motif)
    if cap_top:
        face(loops[-1],finish,soft)
    return loops

def section(path,n,finish,bone, ref=X, power=1, ring_colors=None, phase=0, pleat=0, motif=0):
    loops=[]
    for j,(pt,rx,ry) in enumerate(path):
        pt=V(pt)
        axis=(V(path[min(j+1,len(path)-1)][0])-V(path[max(j-1,0)][0])).normalized()
        ux=(ref-axis*ref.dot(axis)).normalized()
        uy=axis.cross(ux)
        row=[]
        for k in range(n):
            t=2*pi*k/n+phase
            fold=1+pleat*cos(3*t+j*1.36)
            p=pt+ux*(rx*signpow(cos(t),power)*fold)+uy*(ry*signpow(sin(t),power)*fold)
            row.append(vertex(p,bone[j] if isinstance(bone,list) else bone))
        loops.append(row)
    face(loops[0][::-1],finish)
    for j,(a,b) in enumerate(zip(loops,loops[1:])):
        c=ring_colors.get(j,finish) if ring_colors else finish
        for k in range(n):
            l=(k+1)%n
            t0,t1=j/(len(loops)-1),(j+1)/(len(loops)-1)
            face((a[k],a[l],b[l],b[k]),c,True,uv=[(k/n,t0),((k+1)/n,t0),((k+1)/n,t1),(k/n,t1)],motif=motif)
    face(loops[-1],finish)

def rod(a,b,r,finish,bone,n=6,r2=None):
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    ref=X if abs(axis.x)<.85 else Y
    section([(a,r,r),(b,r if r2 is None else r2,r if r2 is None else r2)],n,finish,bone,ref=ref)

def panel(poly,center,u,v,d,finish,bone,bevel=.08,edge=None,sewn=False):
    """Extruded hand-drawn outline with a small bevel and planar fabric coordinates."""
    u,v=V(u).normalized(),V(v).normalized()
    normal=u.cross(v).normalized()
    c=V(center)
    area=sum(x*y1-x1*y for (x,y),(x1,y1) in zip(poly,poly[1:]+poly[:1]))
    if area<0:
        poly=poly[::-1]
    minx,maxx=min(p[0] for p in poly),max(p[0] for p in poly)
    miny,maxy=min(p[1] for p in poly),max(p[1] for p in poly)
    mx,my=(minx+maxx)/2,(miny+maxy)/2
    uv=[((x-minx)/(maxx-minx),(y-miny)/(maxy-miny)) for x,y in poly]
    if d < .014:
        bevel=0
    profile=[(-d/2,1),(d/2,1)] if not bevel else [(-d/2,1),(d*.24,1),(d/2,1-bevel)]
    rows=[]
    for offset,s in profile:
        rows.append([vertex(c+u*(mx+(x-mx)*s)+v*(my+(y-my)*s)+normal*offset,bone) for x,y in poly])
    if current_part in ('Slung carbine','Shoulder launcher') and d>=.007:
        face(rows[0][::-1],finish)
    for j,(a,b) in enumerate(zip(rows,rows[1:])):
        if d < .007:
            continue
        for k in range(len(a)):
            l=(k+1)%len(a)
            face((a[k],a[l],b[l],b[k]),edge if edge and j==0 else finish)
    face(rows[-1],finish,False,sewn,uv)

def octagon(w,h,cut=.14):
    a,b=w/2,h/2
    dx,dy=min(w,h)*cut,min(w,h)*cut
    return [(-a+dx,-b),(a-dx,-b),(a,-b+dy),(a,b-dy),(a-dx,b),(-a+dx,b),(-a,b-dy),(-a,-b+dy)]

def tile(p,w,h,d,finish,bone,u=X,v=Z,cut=.12,bevel=.08,sewn=False,edge=None):
    panel(octagon(w,h,cut) if cut else [(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)],
          p,u,v,d,finish,bone,bevel,edge,sewn)

def ribbon(points,width,u,finish,bone,sewn=True,padding=0):
    u=V(u).normalized()*width/2
    rows=[]
    for p in points:
        rows.append([vertex(V(p)-u,bone),vertex(V(p)+u,bone)])
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        v0,v1=i/(len(rows)-1),(i+1)/(len(rows)-1)
        face([a[0],a[1],b[1],b[0]],finish,False,sewn,[(0,v0),(1,v0),(1,v1),(0,v1)])
    if padding:
        low=[[vertex(verts[k]-Z*padding,bone) for k in row] for row in rows]
        for j in range(len(rows)-1):
            for k in (0,1):
                face([rows[j][k],rows[j+1][k],low[j+1][k],low[j][k]],'edge')
        for j in (0,-1):
            face(rows[j]+low[j][::-1],'edge')

def blend(a,b,t):
    return V(a).lerp(V(b),t)

def solve_two(start,end,pole,l1,l2):
    direction=(end-start).normalized()
    dist=max(.001,min((end-start).length,l1+l2-.00001))
    along=(l1*l1-l2*l2+dist*dist)/(2*dist)
    perp=(pole-start)-direction*(pole-start).dot(direction)
    return start+direction*along+perp.normalized()*sqrt(max(0,l1*l1-along*along))

bones={}
def bone(name,start,end,parent=None):
    bones[name]=(V(start),V(end),parent)
def joint(n):
    return bones[n][0]

# As on the rifleman, scale the tailoring coordinates into game tiles at bind time.
# The right shoulder is on negative X. All the handheld geometry uses one local frame.
PITCH=5
forward=Quaternion(X,radians(-PITCH))@(-Y)
cross=X.copy()
rise=forward.cross(cross)
seat=V((-.234,-.008,1.596))
rear,front=-.616,.824

def prop_point(along,side=0,above=0):
    return seat+forward*along+cross*side+rise*above

def grip_center(s):
    return prop_point(.269,-.003,-.167) if s<0 else prop_point(.426,.087,-.169)

def wrist(s):
    return grip_center(s)+cross*s*.039-forward*.047-rise*.015

def make_skeleton():
    bone('hips',(0,.013,.925),(0,.01,1.122))
    bone('spine',(0,.01,1.122),(0,-.006,1.302),'hips')
    bone('chest',(0,-.006,1.302),(0,-.018,1.495),'spine')
    bone('neck',(0,-.018,1.495),(0,-.032,1.563),'chest')
    bone('head',(0,-.032,1.563),(0,-.03,1.823),'neck')
    for s,side in [(-1,'R'),(1,'L')]:
        sh=V((s*.206,-.008,1.454))
        wr=wrist(s)
        # Maintain the original segment lengths while bringing the left elbow
        # forward to clear the front of the carrier.
        pole=V((-.339,-.058,1.011)) if s<0 else V((.319,-.320,1.195))
        el=solve_two(sh,wr,pole,.303,.26)
        bone('upper_arm.'+side,sh,el,'chest')
        bone('forearm.'+side,el,wr,'upper_arm.'+side)
        bone('hand.'+side,wr,wr+forward*.074,'forearm.'+side)
        y=.067 if s<0 else -.062
        hip=V((s*.095,.016,.933))
        knee=V((s*.112,y-.056,.514))
        ankle=V((s*.123,y,.106))
        bone('thigh.'+side,hip,knee,'hips')
        bone('shin.'+side,knee,ankle,'thigh.'+side)
        bone('foot.'+side,ankle,ankle+V((s*.016,-.155,-.051)),'shin.'+side)

def body():
    global current_part
    current_part='Fatigues and footwear'
    for s,side in [(-1,'R'),(1,'L')]:
        foot='foot.'+side
        sh='shin.'+side
        th='thigh.'+side
        a=joint(foot)
        k=joint(sh)
        h=joint(th)
        # Separate outsole, welt, vamp, ankle and reinforced heel counter.
        def bootring(z,cy,w,d):
            return (a.x,a.y+cy,z,w,d)
        def shoe(p,t,j):
            p.x=a.x+(p.x-a.x)*(.86+.14*cos(t)) + s*.12*(a.y-p.y)
            return p
        loft([bootring(z,cy,w,d) for z,cy,w,d in [
            (0,-.044,.054,.125),(.012,-.047,.061,.132),(.034,-.047,.062,.131),
            (.042,-.047,.060,.129)]],10,'sole',foot,.72,warp=shoe,ring_colors={2:'boot'},motif=5)
        loft([bootring(z,cy,w,d) for z,cy,w,d in [
            (.036,-.047,.06,.129),(.061,-.052,.061,.125),(.076,-.049,.06,.12),
            (.089,-.027,.055,.095),(.114,-.003,.051,.068),(.166,.004,.054,.063),
            (.184,.003,.051,.059)]],10,'boot',foot,.8,warp=shoe,motif=2,cap_base=False,cap_top=False)
        # A leather tongue follows the instep up to the ankle. Flat lace bands cross it.
        pts=[(a.x+s*.01,a.y-.124,.087),(a.x+s*.009,a.y-.090,.104),
             (a.x+s*.005,a.y-.069,.131),(a.x+s*.004,a.y-.063,.158)]
        ribbon(pts,.054,X,'boot',foot)
        for j in range(3):
            low=V(pts[j])+V((0,-.002,.001))
            high=V(pts[j+1])+V((0,-.002,.001))
            for sign in [-1,1]:
                ribbon([low+X*(sign*.027),low.lerp(high,.5)+V((0,-.002,.002)),
                        high-X*(sign*.028)],.0047,V((0,.75,.65)),'sole',foot,False)
        # The tilted leg sections describe fabric bunching around the gaiter and knee.
        def trouser(p,t,j):
            p.z+=(sin(t*2+.52*j)*(.009 if j not in (0,10) else .002))
            p.x+=.003*cos(t*3+j*.95)
            if j>=14:
                st=sin(t)
                out=s*st>=-1e-8
                target=V((.178*st if out else 0,.016-.109*cos(t),
                          .945 if out else .945-.142*abs(st)**.76))
                p=p.lerp(target,.47 if j==14 else 1.)
            return p
        rings=[]
        legweights=[]
        for z,rx,ry,fore in [
            (.156,.054,.060,0),(.187,.066,.069,-.002),(.206,.063,.065,0),
            (.231,.070,.072,.003),(.256,.061,.063,.002),(.349,.071,.076,.007),
            (.427,.074,.074,.008),(.466,.072,.068,0),(.494,.081,.08,-.004),
            (.530,.082,.077,-.001),(.558,.079,.081,0),(.635,.092,.092,.002),
            (.738,.099,.103,.005),(.820,.106,.108,0),(.910,.104,.109,0),(.961,.093,.096,0)]:
            c=blend(a,k,(z-a.z)/(k.z-a.z)) if z<=k.z else blend(k,h,(z-k.z)/(h.z-k.z))
            rings.append((c.x,c.y+fore,z,rx,ry))
            legweights.append(sh if z<.46 else th if z>.566 else {sh:1-(z-.46)/.106,th:(z-.46)/.106})
        legweights[-2]={th:.58,'hips':.42}
        legweights[-1]='hips'
        loft(rings,10,'cloth',legweights,.91,warp=trouser,motif=3,cap_top=False)
        # Anatomical pad with recessed backing and three segmented molded facets.
        center=k+V((0,-.076,.003))
        panel([(-.063,-.023),(-.047,-.071),(-.028,-.083),(.030,-.082),(.049,-.066),
               (.063,-.020),(.062,.043),(.044,.072),(-.042,.072),(-.064,.038)],
              center+V((0,.005,0)),X,Z,.015,'edge',sh,.08,sewn=True)
        poly=[(-.049,-.046),(-.034,-.066),(.029,-.066),(.049,-.045),(.055,.023),(.043,.053),(.022,.067),(-.033,.061),(-.053,.035)]
        panel(poly,center+V((0,-.010,0)),X,Z,.029,'pad',sh,.28)
        for offset,width in [(-.028,.069),(.003,.081),(.031,.067)]:
            panel([(-width/2,-.002),(0,-.007),(width/2,-.001),(width/2,.004),(0,0),(-width/2,.004)],
                  center+V((0,-.025,offset)),X,Z,.003,'edge',sh,0)
        # Side cargo pocket has a pleated pouch and a separate stitched lid.
        c=blend(k,h,.53)+V((s*.091,.002,-.003))
        u=Y*s
        tile(c,.133,.148,.029,'faded',th,u=u,sewn=True)
        tile(c+V((s*.016,0,.042)),.14,.059,.016,'cloth',th,u=u,sewn=True,edge='seam')
    loft([(0,.016,.945,.178,.109),(0,.014,.981,.170,.111),(0,.016,1.011,.161,.103)],
         10,'cloth','hips',1,cap_base=False,cap_top=False)
    # Shirt waist is visible below the short plate bag.
    def fabricwarp(p,t,j):
        p.z+=.008*sin(t*3+j*.8)
        return p
    loft([(0,.006,.984,.169,.105),(0,.004,1.012,.172,.113),(0,.006,1.033,.158,.100),
          (0,.003,1.056,.169,.112),(0,.006,1.09,.158,.103),
          (0,.002,1.394,.21,.121),(0,-.003,1.439,.201,.102),
          (0,-.014,1.487,.136,.083),(0,-.023,1.505,.075,.066)],12,'cloth',
         ['hips','hips','hips','spine','spine','chest','chest','chest','chest'],.87,warp=fabricwarp,cap_top=False,cap_base=False)
    loft([(0,.006,1.003,.17,.111),(0,.006,1.040,.166,.11)],12,'edge','hips',.80,cap_base=False,cap_top=False)
    tile((0,-.107,1.02),.058,.037,.014,'rubber','hips',cut=.05)
    def collar(p,t,j):
        p.z-=.027*max(0,cos(t))**6*(j/2)
        return p
    loft([(0,-.02,1.473,.088,.077),(0,-.021,1.514,.086,.074),(0,-.028,1.535,.072,.065)],
         12,'cloth','neck',.89,warp=collar,ring_colors={1:'seam'})
    panel([(-.016,.017),(.015,.018),(.002,-.021)],(0,-.101,1.489),X,Z,.003,'rubber','chest',0)
    loft([(0,-.027,1.505,.062,.057),(0,-.032,1.585,.066,.06)],8,'skin','neck',cap_base=False,cap_top=False)

def equipment():
    global current_part
    current_part='Plate carrier and assault pack'
    # Body-hugging side wrap and clipped upper corners on the two plate bags.
    loft([(0,.002,1.113,.16,.116),(0,.003,1.134,.175,.121),
          (0,.001,1.268,.182,.128),(0,-.002,1.302,.18,.124)],12,'plate','spine',.68)
    outline=[(-.139,-.157),(.139,-.157),(.159,-.13),(.16,.047),(.110,.137),(.093,.154),(-.094,.154),(-.113,.138),(-.16,.052),(-.158,-.13)]
    panel(outline,(0,-.117,1.295),X,Z,.060,'plate','chest',.05,'edge',True)
    panel(outline,(0,.105,1.295),-X,Z,.052,'plate','chest',.05,'edge',True)
    for s in (-1,1):
        xc=.151*s
        ribbon([(xc*.82,.128,1.389),(xc,.087,1.475),(xc,.026,1.498),(xc,-.033,1.504),
                (xc,-.089,1.480),(xc*.79,-.137,1.412)],.099,X,'edge','chest',padding=.021)
        ribbon([(xc*.89,.107,1.456),(xc,.085,1.479),(xc,.022,1.503),(xc,-.039,1.510),
                (xc,-.092,1.483),(xc*.83,-.125,1.444)],.094,X,'team','chest')
        tile((xc*.80,-.137,1.428),.064,.031,.013,'web','chest',cut=.03,sewn=True)
    # Rows of stitched loops sit above the ammunition cells.
    for z in [1.332,1.376]:
        for i in (-2,-1,0,1,2):
            x=i*.044
            ribbon([(x-.021,-.149,z),(x-.014,-.155,z),(x+.014,-.156,z),
                    (x+.021,-.149,z)],.021,Z,'web','chest')
    for s in [-1,0,1]:
        c=V((s*.091,-.166+(abs(s)*.006),1.202+(.007 if s==-1 else 0)))
        u=V((1,s*.10,0)).normalized()
        tile(c,.086,.162,.052,'pouch','chest',u=u,cut=.09,bevel=.13,sewn=True,edge='pouch')
        ribbon([c+V((-.036,-.027,-.038)),c+V((-.020,-.028,-.041)),
                c+V((.021,-.028,-.042)),c+V((.036,-.027,-.037))],.013,Z,'web','chest')
        tile(c+V((0,-.028,.042)),.087,.060,.014,'web','chest',u=u,cut=.07,sewn=True)
        tile(c+V((0,-.038,.011)),.021,.039,.007,'edge','chest',u=u,cut=.04,bevel=0)
    # Shallow, vertically tapered assault pack, its external pocket and compression bands.
    loft([(0,.145,1.107,.081,.03),(0,.162,1.127,.112,.059),(0,.163,1.185,.129,.076),
          (0,.158,1.350,.129,.082),(0,.150,1.415,.103,.058),(0,.136,1.446,.068,.037)],8,'pouch','chest',.59)
    tile((0,.229,1.234),.191,.168,.039,'plate','chest',u=-X,cut=.13,sewn=True,edge='edge')
    # Piping around the zipper line and a pair of small, plain cord pulls.
    for sx in [-1,1]:
        xx=sx*.105
        ribbon([(xx*.69,.176,1.429),(xx,.201,1.397),(xx*1.11,.213,1.339),
                (xx*1.16,.211,1.249),(xx*1.12,.205,1.17)],.007,Y,'edge','chest',False)
        rod((xx,.211,1.377),(xx+sx*.008,.220,1.344),.0035,'rubber','chest',5)
    for s in (-1,1):
        xx=s*.097
        ribbon([(xx,.175,1.379),(xx,.224,1.349),(xx,.243,1.291),(xx,.25,1.208),
                (xx,.230,1.157),(xx,.195,1.131)],.017,-X,'web','chest')
    for x0,x1,z0,z1 in [(-.044,-.032,1.433,1.461),(-.032,.029,1.461,1.462),(.029,.042,1.462,1.433)]:
        rod((x0,.142,z0),(x1,.142,z1),.006,'edge','chest',5)

def arms():
    global current_part
    current_part='Sleeves and gloves'
    for s,side in [(-1,'R'),(1,'L')]:
        upper,lower,hand=[n+'.'+side for n in ('upper_arm','forearm','hand')]
        sh,el,wr=joint(upper),joint(lower),joint(hand)
        path=[]
        for t,x,y in [(-.12,.054,.056),(.017,.077,.083),(.20,.082,.084),
                      (.452,.074,.075),(.57,.068,.072),(.70,.071,.070),
                      (.78,.062,.061),(.90,.064,.067),(1,.057,.06)]:
            path.append((blend(sh,el,t),x,y))
        # One continuous sleeve follows the elbow through its flexion arc.
        weights=[upper]*7+[{upper:.87,lower:.13},{upper:.50,lower:.50}]
        for t,x,y in [(.10,.063,.062),(.21,.063,.061),(.32,.065,.063),(.42,.055,.053),
                      (.63,.054,.054),(.81,.043,.046),(.87,.045,.047),(1.01,.039,.041)]:
            path.append((blend(el,wr,t),x,y))
            weights.append({upper:.13,lower:.87} if t==.10 else lower)
        section(path,9,'cloth',weights,power=.93,pleat=.045,motif=6 if s<0 else 4,
                ring_colors={0:'team',1:'team',2:'team',15:'seam'})
        # Upper arm sleeve pocket and a darker abrasion panel at the elbow.
        up=(sh-el).normalized()
        normal=V((s,0,0))
        tang=up.cross(normal).normalized()
        normal=tang.cross(up).normalized()
        c=blend(sh,el,.475)+normal*.069
        tile(c,.086,.106,.028,'faded',upper,u=tang,v=up,sewn=True,bevel=0)
        tile(c+up*.031+normal*.015,.085,.035,.005,'team',upper,u=tang,v=up,sewn=True)
        # Closed, articulated gloves. Short bands wrap the grip, with a separate thumb.
        grip=grip_center(s)
        section([(wr,.038,.034),(wr.lerp(grip,.45)+cross*s*.012,.042,.045),
                 (grip+cross*s*.024+forward*.008,.040,.034)],7,'glove',hand,ref=rise,
                power=.80,ring_colors={0:'rubber'})
        for j in range(4):
            p=grip+rise*(.027-j*.018)+forward*(.012 if j else .017)
            section([(p+cross*s*.029,.013,.015),(p+forward*.012,.012,.015),
                     (p-cross*s*.023-forward*.004,.010,.012)],5,'glove',hand,ref=rise)
        tile(grip+cross*s*.046-forward*.009,.044,.049,.006,'rubber',hand,
             u=forward*(-s),v=rise,cut=.18,sewn=True)
        rod(grip+cross*s*.029+rise*.026-forward*.022,
            grip-cross*s*.016+rise*.033+forward*.012,.018,'glove',hand,6,.013)

def headgear():
    global current_part
    current_part='Head and helmet'
    head='head'
    # Asymmetric front/back volume gives the jaw a chin shelf and the rear skull a nape.
    profiles=[(1.537,-.068,.040,.048),(1.554,-.057,.066,.069),(1.578,-.047,.081,.082),
              (1.603,-.041,.089,.093),(1.631,-.037,.096,.098),(1.652,-.033,.098,.103),
              (1.677,-.032,.100,.106),(1.703,-.031,.102,.107),(1.741,-.026,.103,.106)]
    def sculpt(p,t,j):
        a=abs(math.atan2(sin(t),cos(t)))
        # Lower cheeks, recessed sockets, brow shelf and forward chin.
        if j in (1,2,3):
            p.z+=.016*(1-cos(t))
        if j==1:
            p.y-=.009*exp(-(a/.44)**2)
        if j in (3,4,5):
            p.y-=.009*exp(-((a-.64)/.29)**2)
        if j==5:
            p.y+=.011*exp(-((a-.40)/.22)**2)
        if j==6:
            p.y-=.008*exp(-((a-.36)/.32)**2)
        return p
    loft([(0,cy,z,rx,ry) for z,cy,rx,ry in profiles],16,'skin',head,.94,warp=sculpt,cap_top=False)
    loft([(0,-.138,1.615,.013,.006),(0,-.145,1.622,.021,.012),
          (0,-.151,1.631,.016,.017),(0,-.142,1.648,.011,.015),(0,-.134,1.670,.010,.007)],
         8,'skin',head,.92)
    for s in (-1,1):
        # Anatomical ear, helix inset, relaxed upper eyelid and brow.
        loft([(s*.093,-.029,1.613,.009,.012),(s*.100,-.024,1.628,.015,.020),
              (s*.103,-.023,1.654,.016,.021),(s*.100,-.022,1.668,.010,.016)],8,'skin',head)
        tile((s*.116,-.024,1.646),.020,.031,.002,'socket',head,u=s*Y,cut=.25)
        u=V((1,s*.38,0))
        eye_center=V((s*.039,-.133,1.652))
        # Orbital planes sit under the brow. Only a small opening remains between the lids.
        panel([(-.017,0),(-.007,.0038),(.006,.004),(.017,0),(.006,-.003),(-.006,-.003)],
              eye_center,u,Z,.003,'sclera',head,0)
        tile(eye_center+V((0,-.002,0)),.009,.007,.002,'eye',head,u=u,cut=.27,bevel=0)
        panel([(-.015,0),(-.007,.0035),(.006,.0037),(.015,0),(.005,-.002),(-.006,-.002)],
              (s*.038,-.134,1.656),u,Z,.003,'socket',head,0)
        panel([(-.018,0),(-.010,.006),(.006,.006),(.017,.002),(.014,-.001),(-.005,.001)],
              (s*.039,-.136,1.670),u,Z,.003,'brow',head,0)
        # Chin retention passes in front of the exposed ears.
        ribbon([(s*.110,-.071,1.705),(s*.100,-.073,1.651),(s*.081,-.081,1.595),
                (s*.057,-.086,1.562),(s*.028,-.084,1.546)],.012,Y,'edge',head,False)
    panel([(-.029,.001),(-.013,.003),(0,.001),(.014,.002),(.029,0),(.012,-.002),(-.011,-.002)],
          (0,-.140,1.594),X,Z,.002,'lip',head,0)
    helmet_start=len(verts)
    # A cut-away shell with a blunt forehead brim, low occipital lip, and squared sidewalls.
    def helmetwarp(p,t,j):
        side=abs(sin(t))**3.6
        rear=(1-cos(t))*.5
        p.x*=1.055
        p.y=-.023+(p.y+.023)*1.032
        p.z+=(.045*side-.027*rear)*[1,1,1,.66,.28,.11,0,0,0][j]
        if j==7:
            p.z-=.006*cos(t)**2
        return p
    loft([(0,-.027,1.702,.119,.142),(0,-.027,1.709,.127,.150),
          (0,-.026,1.722,.130,.149),(0,-.023,1.749,.132,.149),
          (0,-.019,1.784,.129,.144),(0,-.017,1.807,.118,.132),
          (0,-.015,1.830,.087,.102),(0,-.014,1.835,.059,.092),(0,-.014,1.839,.035,.057)],16,'team',head,
         .79,warp=helmetwarp,motif=1,ring_colors={0:'rubber',1:'edge',2:'team',3:'team',4:'team',5:'team',6:'team'})
    # Rear goggle elastic skirts the high ear cut, beneath the coloured cover band.
    elastic=[]
    for k in range(21):
        t=radians(52+256*k/20)
        elastic.append((.139*signpow(sin(t),.79),-.027-.155*signpow(cos(t),.79),
                        1.717+.041*abs(sin(t))**3.6-.014*(1-cos(t))))
    ribbon(elastic,.017,Z,'rubber',head)
    # Side accessory rails curve up over the ear cut. Molded recesses break up the rail.
    for s in (-1,1):
        u=Y*s
        outline=[(-.056,-.012),(.044,-.014),(.060,.006),(.055,.018),(-.036,.016),(-.057,.005)]
        panel(outline,(s*.135,-.009,1.744),u,Z,.010,'edge',head,.13)
        for d in [-.027,.010]:
            tile((s*.141,d,1.748),.024,.006,.003,'rubber',head,u=u,cut=.18,bevel=0)
    # Wraparound raised goggle frame. Its face follows the curvature of the helmet.
    for s in (-1,1):
        u=V((1,s*.39,0)).normalized()
        c=V((s*.053,-.166,1.740))
        outer=[(-.050,-.007),(-.043,-.024),(-.014,-.031),(.030,-.028),(.047,-.017),
               (.048,.015),(.034,.026),(-.026,.028),(-.047,.019)]
        if s<0:
            outer=[(-x,y) for x,y in outer]
        panel(outer,c,u,Z,.019,'glassrim',head,.09,'rubber')
        lens=[(x*.85,y*.70+.001) for x,y in outer]
        panel(lens,c+V((s*.002,-.011,0)),u,Z,.006,'lens',head,.16)
        tile((s*.121,-.094,1.744),.080,.032,.009,'rubber',head,u=V((.48,s*.88,0))*s,cut=.09)
    tile((0,-.17,1.743),.020,.020,.014,'glassrim',head,cut=.11)
    # An exposed trapezoidal night-vision shoe rises behind the stowed lenses.
    panel([(-.030,-.018),(.030,-.018),(.032,.009),(.022,.024),(-.020,.024),(-.032,.010)],
          (0,-.150,1.791),X,V((0,.40,1)),.014,'edge',head,.11)
    tile((0,-.159,1.793),.033,.025,.012,'metal',head,v=V((0,.4,1)),cut=.13)
    tile((0,-.166,1.796),.021,.006,.004,'rubber',head,cut=0,bevel=0)

    # The crown has a stitched longitudinal join and two short bar tacks.
    ribbon([(0,-.117,1.829),(0,-.091,1.838),(0,-.055,1.840),
            (0,.030,1.840),(0,.063,1.838),(0,.082,1.831)],.007,X,'web',head)
    for y in (-.062,.044):
        ribbon([(-.016,y,1.8405),(.017,y,1.8405)],.0028,Y,'edge',head,False)
    for p in verts[helmet_start:]:
        p.x*=1.065
        p.y=-.025+(p.y+.025)*1.060

def slung_carbine():
    global current_part
    current_part='Slung carbine'
    b='chest'
    down=V((-.555,0,-.832)).normalized()
    top=Y.cross(down)
    anchor=V((.177,.267,1.435))
    def at(u,v=0,lift=0):
        return anchor+u*down+v*top+lift*Y
    def shape(poly,depth,dye,offset=0):
        panel(poly,at(0,0,offset),down,top,depth,dye,b,0)
    # Compact, angular silhouette in profile. Both ends are retained by fabric loops.
    shape([(-.01,-.060),(.009,-.057),(.088,-.002),(.160,.002),(.160,.037),
           (.027,.043),(-.009,.035)],.049,'tan')
    shape([(-.017,-.060),(-.006,-.060),(-.003,.038),(-.017,.039)],.052,'rubber')
    shape([(.115,.045),(.345,.045),(.367,.022),(.341,-.026),(.228,-.022),
           (.173,-.007),(.115,-.003)],.056,'gun')
    shape([(.164,-.003),(.2,-.007),(.174,-.089),(.143,-.083)],.035,'tan')
    shape([(.246,-.017),(.30,-.016),(.31,-.068),(.327,-.112),(.277,-.129),
           (.254,-.08)],.044,'gun')
    shape([(.335,.044),(.498,.044),(.516,.031),(.516,-.01),(.34,-.016)],.061,'tan')
    shape([(.154,.044),(.479,.044),(.483,.054),(.157,.054)],.036,'metal')
    shape([(.212,.051),(.216,.094),(.274,.093),(.281,.054)],.045,'gun')
    for u in (.362,.400,.438,.476):
        shape([(u,.025),(u+.019,.025),(u+.019,.012),(u,.012)],.003,'gun',.031)
    rod(at(.51,.019),at(.594,.019),.012,'metal',b,6)
    rod(at(.58,.019),at(.623,.019),.018,'gun',b,7)
    ribbon([(.123,.089,1.478),(.145,.161,1.454),at(.065,.038,.021),
            at(.065,.025,.029),at(.065,-.032,.028),(.137,.237,1.335),(.078,.170,1.303)],.031,down,'canvas',b)
    ribbon([(-.145,.066,1.148),(-.133,.183,1.134),at(.453,.051,.020),
            at(.453,.036,.035),at(.453,-.021,.035),(-.041,.245,1.065),(-.017,.160,1.148)],.027,down,'web',b)

def weapon():
    global current_part
    slung_carbine()
    current_part='Shoulder launcher'
    hand='hand.R'
    p=prop_point
    # Sections of the cylindrical prop share one wrap for the worn paint.
    # Keep the end disks flat, separate from the soft curved faces of the sleeves.
    def lathe(stations,dyes,n=14,cap=None,motif=0):
        rows=[]
        for along,r in stations:
            row=[]
            for k in range(n):
                a=(k+.5)*2*pi/n
                row.append(vertex(p(along,r*cos(a),r*sin(a)),hand))
            rows.append(row)
        for j,(a,b) in enumerate(zip(rows,rows[1:])):
            y0=(stations[j][0]-rear)/(front-rear)
            y1=(stations[j+1][0]-rear)/(front-rear)
            soft=abs(stations[j+1][0]-stations[j][0])>.003
            for k in range(n):
                l=(k+1)%n
                face((a[k],a[l],b[l],b[k]),dyes[j],soft,
                     uv=[(k/n,y0),((k+1)/n,y0),((k+1)/n,y1),(k/n,y1)],motif=motif)
        if cap=='back':
            face(rows[0][::-1],'inset')
        elif cap=='front':
            face(rows[-1],'inset')
    # Build continuous steps for the clamps. The thinner bindings are painted
    # directly into this wrap so they survive minification without detached edges.
    lathe([(rear+.092,.076),(.190,.076),(.192,.083),(.229,.083),
           (.231,.076),(.369,.076),(.371,.083),(.410,.083),(.412,.076),
           (front-.091,.076)],
          ['casing','metal','bumper','metal','casing','metal','bumper','metal','casing'],
          14,motif=7)
    # Asymmetric rubber bumpers, contrasting worn rims and recessed dark end faces.
    lathe([(rear+.017,.069),(rear,.075),(rear,.089),(rear+.013,.098),
           (rear+.079,.098),(rear+.092,.076)],
          ['metal','bumper','lipwear','bumper','trim'],14,'back',7)
    lathe([(front-.091,.076),(front-.078,.094),(front-.015,.094),
           (front,.087),(front,.072),(front-.013,.065)],
          ['trim','bumper','lipwear','bumper','metal'],14,'front',7)
    # The angled, steel-grey case and inset smoked window are on the soldier's left.
    def case(at,length,height,depth,dye,rim=0,cut=0):
        tile(p(*at),length,height,depth,dye,hand,u=-forward,v=rise,
             cut=cut,bevel=rim,edge='metal')
    case((.30,.070,-.019),.225,.077,.083,'metal')
    case((.316,.134,.005),.250,.129,.120,'bumper',.067,.17)
    case((.304,.196,.006),.165,.084,.009,'metal',0,.12)
    case((.305,.202,.010),.119,.057,.004,'gun')
    tile(p(.445,.134,.012),.101,.094,.013,'inset',hand,cross,rise,cut=.18)
    tile(p(.452,.134,.012),.084,.073,.004,'scope',hand,cross,rise,cut=.16)
    tile(p(.183,.135,.018),.074,.070,.026,'rubber',hand,-cross,rise,cut=.2,bevel=0)
    # A raised top lip and a recessed plate break up the silhouette.
    tile(p(.300,.134,.073),.080,.141,.012,'metal',hand,cross,forward,cut=.14,bevel=0)
    tile(p(.300,.134,.080),.056,.118,.003,'bumper',hand,cross,forward,cut=.1)
    for x in (.269,.300,.331):
        tile(p(x,.134,.082),.042,.007,.003,'lipwear',hand,cross,forward,cut=0)
    # Two stepped hand holds, a low shoulder pad and two visible strap keepers.
    case((.267,-.003,-.116),.050,.197,.042,'bumper')
    case((.420,.087,-.133),.043,.168,.040,'rubber')
    case((.398,.038,-.073),.089,.046,.145,'metal')
    case((-.019,0,-.073),.222,.032,.098,'rubber',0,.27)
    for x in (.210,.390):
        tile(p(x,-.079,-.010),.058,.057,.016,'metal',hand,forward,rise,cut=.10,bevel=0)
        tile(p(x,-.089,-.012),.036,.021,.006,'lipwear',hand,forward,rise,cut=0,bevel=0)

def select(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj

def build_rig():
    global scale,rig,root,model
    scale=1.30/max(p.z for p,tag in zip(verts,tags) if tag=='head')
    root=bpy.data.objects.new('Soldier',None)
    scene.collection.objects.link(root)
    rig=bpy.data.objects.new('Rig',bpy.data.armatures.new('Missile Team skeleton'))
    scene.collection.objects.link(rig)
    rig.parent=root
    select(rig)
    bpy.ops.object.mode_set(mode='EDIT')
    for name,(h,t,parent) in bones.items():
        b=rig.data.edit_bones.new(name)
        b.head=h*scale
        b.tail=t*scale
        if parent:
            b.parent=rig.data.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    mesh=bpy.data.meshes.new('Missile Team skin')
    mesh.from_pydata([p*scale for p in verts],[],faces)
    mesh.update()
    model=bpy.data.objects.new('MissileTeam',mesh)
    scene.collection.objects.link(model)
    model.parent=rig
    groups={n:model.vertex_groups.new(name=n) for n in bones}
    for i,tag in enumerate(tags):
        if isinstance(tag,str):
            groups[tag].add([i],1,'REPLACE')
        else:
            for key,weight in tag.items():
                groups[key].add([i],weight,'REPLACE')
    mod=model.modifiers.new('Rig','ARMATURE')
    mod.object=rig
    for polygon,is_smooth in zip(mesh.polygons,smooth):
        polygon.use_smooth=is_smooth
    return mesh

def add_paint_data(mesh):
    # A small-radius ambient term bakes contact only where pieces actually come close.
    bvh=BVHTree.FromPolygons(verts,faces)
    normal_sum=[V((0,0,0)) for _ in verts]
    for poly in mesh.polygons:
        for idx in poly.vertices:
            normal_sum[idx]+=poly.normal
    occlusion=[]
    for p,n in zip(verts,normal_sum):
        n.normalize()
        if n.length==0:
            occlusion.append(1)
            continue
        u=n.cross(X if abs(n.x)<.8 else Y).normalized()
        v=n.cross(u)
        shade=0
        for j in range(12):
            ct=(j+.6)/12.2
            st=sqrt(1-ct*ct)
            t=j*2.399963
            ray=n*ct+(u*cos(t)+v*sin(t))*st
            _,_,idx,dist=bvh.ray_cast(p+n*.0025,ray,.051)
            if idx is not None:
                shade+=(1-dist/.051)
        occlusion.append(1-.33*shade/12)
    base=mesh.color_attributes.new(name='Dye',type='FLOAT_COLOR',domain='CORNER')
    detail=mesh.uv_layers.new(name='Tailoring')
    pattern=mesh.uv_layers.new(name='Finish pattern')
    mask=mesh.attributes.new(name='Stitched',type='FLOAT',domain='FACE')
    textile=mesh.attributes.new(name='Fatigue',type='FLOAT',domain='FACE')
    for i,poly in enumerate(mesh.polygons):
        code=finishes[i]
        textile.data[i].value=1 if code in ('cloth','faded','crease') else 0
        mask.data[i].value=float(stitch[i])
        color=(1.,1.,1.) if code=='team' else rgb(palette[code][1])
        for j,loopidx in enumerate(poly.loop_indices):
            vi=mesh.loops[loopidx].vertex_index
            p=verts[vi]
            dust=0
            if p.z<.40:
                dust=max(0,.41-p.z)*.68
            if code in ('cloth','faded','pad','edge') and .44<p.z<.58:
                dust+=.155*(1-abs(p.z-.51)/.07)
            if code in ('cloth','faded') and p.z>1.0:
                el=min((p-joint('forearm.'+s)).length for s in ('R','L'))
                dust+=max(0,1-el/.14)*.29
            if code=='skin':
                # Subtle beard shadow below the lower lip, with a warmer nose and ears.
                beard=min(1.,max(0,(1.628-p.z)/.066))*max(0,min(1,(-p.y+.044)/.092))
                cskin=rgb('796654')
                color=tuple(a*(1-beard*.28)+b*beard*.28 for a,b in zip(rgb('a4775c'),cskin))
            if code=='scope':
                # Tinted sky reflection falls off toward the frame.
                du,dv=detail_uv[i][j]
                fac=.55+dv*.95+du*.18
            elif code=='lens':
                # A dusty sky gradient on the stowed lenses.
                fac=.68+.62*min(1,max(0,(p.z-1.71)/.06))
            else:
                fac=1
            c=tuple((val*(1-dust)+dst*dust)*occlusion[vi]*fac for val,dst in zip(color,rgb('baa483')))
            base.data[loopidx].color=(*c,1)
            du,dv=detail_uv[i][j]
            detail.data[loopidx].uv=(du,dv)
            pattern.data[loopidx].uv=(.002+du*.996,(motifs[i]+.005+dv*.990)/8)
    atlas=mesh.uv_layers.new(name='Atlas')
    mesh.uv_layers.active=atlas
    atlas.active_render=True
    select(model)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=radians(58),island_margin=.0028,area_weight=.15,
                             scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    atlas=mesh.uv_layers['Atlas']
    for i,poly in enumerate(mesh.polygons):
        if finishes[i]=='team':
            for loop in poly.loop_indices:
                atlas.data[loop].uv.x+=2
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True,margin=.003,shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')

def finish_patterns():
    """Paint tailored seam paths, leather overlays and local wear in pattern-piece space."""
    w,h=512,288
    data=array('f',[1.0])*(w*h*8)
    seed=random.Random(51)
    slot=0
    def dabline(a,b,width,val,opacity=1):
        x0,y0=a[0]*w,a[1]*h
        x1,y1=b[0]*w,b[1]*h
        vx,vy=x1-x0,y1-y0
        length=max(1e-5,vx*vx+vy*vy)
        radius=width/2
        for y in range(max(0,int(min(y0,y1)-radius-1)),min(h,int(max(y0,y1)+radius+2))):
            for x in range(max(0,int(min(x0,x1)-radius-1)),min(w,int(max(x0,x1)+radius+2))):
                t=min(1,max(0,((x+.5-x0)*vx+(y+.5-y0)*vy)/length))
                d=math.hypot(x+.5-x0-t*vx,y+.5-y0-t*vy)
                alpha=min(1,max(0,radius+.5-d))*opacity
                idx=(slot*h+y)*w+x
                data[idx]+=(val-data[idx])*alpha
    def path(points,width,val,alpha=1):
        for a,b in zip(points,points[1:]):
            dabline(a,b,width,val,alpha)
    def seam(points,width=3.5,dashes=True):
        path(points,width+2,.80)
        path(points,width,.62)
        offset=[(x+.002,y+.004) for x,y in points]
        path(offset,width*.37,1.19)
        if dashes:
            for (ax,ay),(bx,by) in zip(points,points[1:]):
                length=math.hypot((bx-ax)*w,(by-ay)*h)
                count=max(1,round(length/7))
                for i in range(count):
                    t0=(i+.08)/count
                    t1=(i+.55)/count
                    dabline((ax+(bx-ax)*t0+.004,ay+(by-ay)*t0+.01),
                            (ax+(bx-ax)*t1+.004,ay+(by-ay)*t1+.01),1.7,1.23,.84)
    # Four darts shape the textile helmet cover. Edge stitches circle the elastic band.
    slot=1
    for center in [.133,.358,.642,.867]:
        sg=1 if center<.5 else -1
        seam([(center,.08),(center+sg*.012,.27),(center+sg*.016,.50),
              (center+sg*.013,.74),(center+sg*.005,.86),(center-sg*.002,1.0)],3.6)
    for yy in [.18,.84]:
        seam([(0,yy),(.25,yy+.011),(.5,yy),(.75,yy+.011),(1,yy)],2.6)
    # Small abrasions follow the crown and its broad elastic band.
    for i in range(135):
        x,y=seed.random(),seed.uniform(.30,.95)
        dabline((x,y),(x+seed.uniform(.002,.015),y+.003),seed.uniform(.6,1.9),.70,.46)
    # A two-piece field boot: toe cap, vamp, quarters and raised heel reinforcement.
    slot=2
    seam([(0,.24),(.055,.24),(.11,.23),(.16,.16),(.20,.11)],3.4)
    seam([(.80,.11),(.84,.16),(.89,.23),(.945,.24),(1,.24)],3.4)
    for flip in [False,True]:
        def reflect(pts):
            return [(1-x if flip else x,y) for x,y in pts]
        seam(reflect([(.08,.98),(.105,.75),(.12,.56),(.146,.37),(.184,.26),
                      (.22,.29),(.261,.38),(.294,.40),(.34,.32),(.405,.23),(.49,.24)]))
        seam(reflect([(.17,.98),(.183,.79),(.23,.73),(.29,.72),(.32,.78),(.34,.95)]),3.3)
        seam(reflect([(.29,.07),(.34,.17),(.399,.29),(.44,.46),(.50,.48)]),3.1)
    # Trousers: outer-leg double felled seam, knee reinforcement and fabric compression.
    slot=3
    for x in [.258,.742]:
        seam([(x,.0),(x+.015,.11),(x+.010,.23),(x-.01,.43),
              (x-.022,.57),(x-.013,.77),(x,1)],2.8)
    for x in [-.04,.46,.96]:
        for y in [.065,.14,.35,.51,.62]:
            bend=seed.uniform(-.04,.035)
            pts=[(x-.09,y+.013),(x-.02,y),(x+.057,y+bend),(x+.116,y+bend*.75)]
            path(pts,7,.86,.52)
            path([(a,b+.008) for a,b in pts],3.6,1.12,.57)
    # Sleeve seams crimp around the bent arm and the wrist closure.
    for slot in [4,6]:
        seam([(.46,0),(.48,.23),(.482,.44),(.505,.69),(.51,1)],3)
        for i in range(4):
            u=seed.uniform(.06,.78)
            v=seed.uniform(.17,.90)
            pts=[(u-.08,v),(u,v+.04),(u+.074,v+.035),(u+.12,v+.053)]
            path(pts,8,.85,.5)
            path([(x,y+.008) for x,y in pts],3,1.13,.55)
        for center in ([.50] if slot==6 else [0,1]):
            edge=[(center-.12,.42),(center-.075,.373),(center+.075,.37),
                  (center+.122,.429),(center+.102,.58),(center+.058,.627),
                  (center-.068,.616),(center-.107,.562),(center-.12,.42)]
            for y in range(int(.368*h),int(.63*h)):
                v=(y+.5)/h
                hits=[]
                for (x0,y0),(x1,y1) in zip(edge,edge[1:]):
                    if min(y0,y1)<=v<max(y0,y1):
                        hits.append(x0+(x1-x0)*(v-y0)/(y1-y0))
                if len(hits)==2:
                    for x in range(max(0,round(min(hits)*w)),min(w,round(max(hits)*w))):
                        data[(slot*h+y)*w+x]*=.90
            seam(edge,2.8)
        if slot in (4,6):
            seam([(0,.88),(.27,.885),(.53,.88),(.84,.891),(1,.88)])
            seam([(0,.97),(1,.97)],2.3)
    # Rubber outsole interrupts the continuous welt with shallow molded tread.
    slot=5
    path([(0,.57),(1,.57)],7,.62)
    for i in range(31):
        x=i/30
        path([(x-.008,.04),(x,.38),(x+.007,.50)],5,.50)
    # A separate pattern panel for longitudinal scuffs, dusty rubbed bands and
    # narrow shadow lines. The cylinder wraps without any labels or emblems.
    slot=7
    def band(y,width,value,opacity=1):
        path([(0,y),(1,y)],width,value,opacity)
    for along in (rear+.098,-.384,-.337,.188,.234,.367,.414,.638,.672,front-.096):
        v=(along-rear)/(front-rear)
        band(v,5,.79,.74)
        band(v,1.8,.57)
        band(v+.005,1.6,1.36)
    for along,span in [(-.380,.038),(.642,.026)]:
        v=(along+span/2-rear)/(front-rear)
        band(v,span*h/(front-rear)+1.5,.20)
        band(v,span*h/(front-rear)-.6,.54)
        band(v+.003,1.3,.68)
    for v in (.112,.287,.701,.797,.889):
        band(v,1.4,.70)
        band(v+.004,1.1,1.34)
    for i in range(360):
        u=seed.random()
        v=seed.uniform(.07,.94)
        path([(u,v),(u+seed.uniform(-.018,.012),v+seed.uniform(.002,.055))],
             seed.uniform(.8,3.2),seed.choice([.43,.68,1.64,1.92]),seed.uniform(.45,.88))
    for a,b in [(.011,.052),(.949,.988)]:
        # Rubber end guards have short grip ribs and dusty bevels.
        for x in range(28):
            u=(x+.5)/28
            path([(u,a),(u,b)],6.8,.46)
            path([(u+.007,a),(u+.007,b)],3.4,1.8)
        band(a,1.5,1.85)
        band(b,1.2,1.80)
    for u in [.173,.398,.645,.922]:
        path([(u,.08),(u,.92)],2,.75,.55)
        path([(u+.005,.08),(u+.005,.92)],1.4,1.26,.60)
    im=bpy.data.images.new('Workshop stitch patterns',width=w,height=h*8,alpha=False,float_buffer=True)
    im.colorspace_settings.name='Non-Color'
    pixels=array('f',[1])*(len(data)*4)
    pixels[0::4]=data
    pixels[1::4]=data
    pixels[2::4]=data
    im.pixels.foreach_set(pixels)
    im.update()
    return im

def author_shader(mat,img):
    mat.use_nodes=True
    tree=mat.node_tree
    nodes=tree.nodes
    nodes.clear()
    def new(kind):
        return nodes.new(kind)
    def feed(sock,value):
        if isinstance(value,bpy.types.NodeSocket):
            tree.links.new(value,sock)
        else:
            sock.default_value=value
    def mathnode(op,a,b=0):
        n=new('ShaderNodeMath')
        n.operation=op
        feed(n.inputs[0],a)
        feed(n.inputs[1],b)
        return n.outputs[0]
    def mix(a,b,fac,mode='MIX'):
        n=new('ShaderNodeMixRGB')
        n.blend_type=mode
        feed(n.inputs[0],fac)
        feed(n.inputs[1],a)
        feed(n.inputs[2],b)
        return n.outputs[0]
    def attr(name,idx):
        n=new('ShaderNodeAttribute')
        n.attribute_name=name
        return n.outputs[idx]
    def noise(coord,freq,levels,rough=.57,dist=0):
        n=new('ShaderNodeTexNoise')
        feed(n.inputs['Vector'],coord)
        n.inputs['Scale'].default_value=freq
        n.inputs['Detail'].default_value=levels
        n.inputs['Roughness'].default_value=rough
        n.inputs['Distortion'].default_value=dist
        return n.outputs['Fac']
    def ramp(value,stops):
        n=new('ShaderNodeValToRGB')
        n.color_ramp.interpolation='EASE'
        for i,(x,val) in enumerate(stops):
            e=n.color_ramp.elements[i] if i<2 else n.color_ramp.elements.new(x)
            e.position=x
            e.color=(*val,1)
        feed(n.inputs[0],value)
        return n.outputs[0]
    tex=new('ShaderNodeTexCoord')
    co=tex.outputs['Object']
    dye=attr('Dye','Color')
    field=noise(co,15,2.6,.56,.29)
    cam=ramp(field,[(.29,(.66,.72,.62)),(.42,(.69,.74,.65)),(.445,(1.03,1.02,.99)),
                    (.55,(1.04,1.03,1.0)),(.572,(1.21,1.20,1.16)),(.72,(1.24,1.21,1.18))])
    dye=mix(dye,cam,attr('Fatigue','Fac'),'MULTIPLY')
    grain=noise(co,425,1.3)
    mottled=noise(co,46,3.1)
    value=mathnode('ADD',.64,mathnode('ADD',mathnode('MULTIPLY',grain,.44),mathnode('MULTIPLY',mottled,.28)))
    dye=mix(dye,value,1,'MULTIPLY')
    painting=new('ShaderNodeTexImage')
    painting.image=finish_patterns()
    coords=new('ShaderNodeUVMap')
    coords.uv_map='Finish pattern'
    feed(painting.inputs['Vector'],coords.outputs[0])
    dye=mix(dye,painting.outputs['Color'],1,'MULTIPLY')
    # Double lines of edge stitching, with separated thread dashes and a recessed seam.
    uv=new('ShaderNodeUVMap')
    uv.uv_map='Tailoring'
    sep=new('ShaderNodeSeparateXYZ')
    feed(sep.inputs[0],uv.outputs[0])
    dx,dy=[mathnode('MINIMUM',c,mathnode('SUBTRACT',1,c)) for c in sep.outputs[:2]]
    dist=mathnode('MINIMUM',dx,dy)
    line=mathnode('LESS_THAN',mathnode('ABSOLUTE',mathnode('SUBTRACT',dist,.073)),.017)
    use_x=mathnode('LESS_THAN',dy,dx)
    along=mix(sep.outputs[1],sep.outputs[0],use_x)
    dash=mathnode('LESS_THAN',mathnode('FRACT',mathnode('MULTIPLY',along,17)),.64)
    sewn=attr('Stitched','Fac')
    dye=mix(dye,(.51,.46,.40,1),mathnode('MULTIPLY',sewn,mathnode('LESS_THAN',dist,.040)),'MULTIPLY')
    dye=mix(dye,(*rgb('c8b99a'),1),mathnode('MULTIPLY',.57,mathnode('MULTIPLY',sewn,mathnode('MULTIPLY',line,dash))))
    em=new('ShaderNodeEmission')
    feed(em.inputs[0],dye)
    out=new('ShaderNodeOutputMaterial')
    feed(out.inputs['Surface'],em.outputs[0])
    target=new('ShaderNodeTexImage')
    target.image=img
    nodes.active=target

def surface(mat,img,rough,base):
    mat.use_nodes=True
    tree=mat.node_tree
    tree.nodes.clear()
    out=tree.nodes.new('ShaderNodeOutputMaterial')
    bs=tree.nodes.new('ShaderNodeBsdfPrincipled')
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Base Color'].default_value=(*rgb(base),1)
    mat.diffuse_color=(*rgb(base),1)
    if img:
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.image=img
        color=tex.outputs['Color']
        if mat.name=='TeamColor':
            tint=tree.nodes.new('ShaderNodeMix')
            tint.data_type='RGBA'
            tint.blend_type='MULTIPLY'
            tint.inputs[0].default_value=1
            tint.inputs[7].default_value=(*rgb(base),1)
            tree.links.new(color,tint.inputs[6])
            color=tint.outputs[2]
        tree.links.new(color,bs.inputs['Base Color'])
    tree.links.new(bs.outputs[0],out.inputs['Surface'])

def bake(mesh):
    global bake_ok
    add_paint_data(mesh)
    img=bpy.data.images.new('Missile Team albedo',width=1024,height=1024,alpha=False)
    img.generated_color=(*rgb('968361'),1)
    temp=bpy.data.materials.new('Atlas paint')
    mesh.materials.append(temp)
    author_shader(temp,img)
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=1
    scene.render.bake.margin=4
    scene.render.bake.margin_type='EXTEND'
    bake_ok=True
    try:
        bpy.ops.object.bake(type='EMIT',uv_layer='Atlas')
        if not img.has_data:
            raise RuntimeError('Empty albedo after baking')
        img.pack()
    except RuntimeError as exc:
        print('Albedo bake failed',exc,flush=True)
        bake_ok=False
    mesh.materials.clear()
    mats={}
    for name,rough,base in [('Uniform',.87,'a18c6d'),('Gear',.83,'96805e'),
                            ('Skin',.83,'a4775c'),('Dark',.76,'30312f'),('TeamColor',.85,'9a9a9a')]:
        mat=bpy.data.materials.new(name)
        surface(mat,img if bake_ok else None,rough,base)
        mats[name]=len(mesh.materials)
        mesh.materials.append(mat)
    for i,poly in enumerate(mesh.polygons):
        poly.material_index=mats[palette[finishes[i]][0]]
    for key in ('Dye','Stitched','Fatigue'):
        mesh.attributes.remove(mesh.attributes[key])
    mesh.uv_layers.remove(mesh.uv_layers['Tailoring'])
    mesh.uv_layers.remove(mesh.uv_layers['Finish pattern'])
    bpy.data.materials.remove(temp)

def quat(axis,angle):
    return Quaternion(axis,radians(angle))

def animate():
    # Each desired rigid-body transform maps bind-space points to posed points in meters.
    # Analytical two-link solves keep both gloves on the launcher and stance feet planted.
    def affine(start,pos,q):
        return Matrix.Translation(pos)@q.to_matrix().to_4x4()@Matrix.Translation(-start)
    def turn(parent,name,q):
        p=joint(name)
        return parent@affine(p,p,q)
    def arm_transform(start,end,posed_start,posed_end):
        q=(end-start).rotation_difference(posed_end-posed_start)
        return affine(start,posed_start,q)
    soles={name:[p-joint(name) for p,b in zip(verts,tags) if b==name and p.z<.035]
           for name in ('foot.L','foot.R')}
    rig.animation_data_create()
    for clip,duration in [('idle',48),('walk',24),('fire',12)]:
        act=bpy.data.actions.new(clip)
        act.use_fake_user=True
        rig.animation_data.action=act
        prev={}
        for f in range(duration+1):
            t=(f%duration)/duration
            w=t*2*pi
            H={}
            swing=sin(w)
            breath=.5-.5*cos(w)
            walk=clip=='walk'
            firing=clip=='fire'
            kick=[0,.87,1,.62,.29,.09,-.05,-.07,-.04,-.015,0,0,0][f] if firing else 0
            shift=V((.014*swing if walk else .006*swing if not firing else 0,
                     (.006*cos(w) if walk else .005*kick),
                     (-.018+.014*(-cos(2*w)) if walk else 0 if firing else .0025*breath)))
            H['hips']=affine(joint('hips'),joint('hips')+shift,quat(Z,3.4*swing if walk else 0 if firing else .4*swing))
            H['spine']=turn(H['hips'],'spine',quat(X,(-3.3 if walk else 0)-kick*1.7-.55*breath*(not firing)))
            H['chest']=turn(H['spine'],'chest',quat(Z,(-6.2 if walk else 0 if firing else .7)*swing)@quat(X,-2.1*kick))
            H['neck']=turn(H['chest'],'neck',quat(X,-6.4 if firing else 2.5 if walk else -.2*breath))
            H['head']=turn(H['neck'],'head',quat(Z,(-2*swing if walk else 1.35*swing if not firing else -3))@quat(X,1.2*kick))
            if firing:
                pivot=quat(X,PITCH-15-3.9*kick)
                slip=V((0,.024*kick,.007+.013*kick))
            elif walk:
                pivot=quat(Z,1.2*swing)@quat(X,1.25+1.6*cos(2*w-.28))
                slip=V((0,.009*swing,.004*(1-cos(2*w))))
            else:
                pivot=quat(X,-.55*breath)
                slip=V((0,.002*swing,.002*breath))
            G=H['chest']@affine(seat,seat+slip,pivot)
            for s,side in [(-1,'R'),(1,'L')]:
                up,lo,hand=[key+'.'+side for key in ('upper_arm','forearm','hand')]
                sh,el,wr=joint(up),joint(lo),joint(hand)
                shoulder=H['chest']@sh
                wrist=G@wr
                pole=H['chest']@(el+V((s*.010*kick,.008*swing if walk else 0,0)))
                elbow=solve_two(shoulder,wrist,pole,(el-sh).length,(wr-el).length)
                H[up]=arm_transform(sh,el,shoulder,elbow)
                H[lo]=arm_transform(el,wr,elbow,wrist)
                H[hand]=G
                th,shin,foot=[key+'.'+side for key in ('thigh','shin','foot')]
                h,k,a=joint(th),joint(shin),joint(foot)
                hip=H['hips']@h
                ankle=a.copy()
                footrot=Quaternion()
                if walk:
                    # The support boot moves backwards relative to the hips.
                    # During swing the trailing foot comes forward and clears the floor.
                    cycle=(t+(.5 if s<0 else 0))%1
                    if cycle<.5:
                        u=cycle*2
                        stride=2*u-1
                        lift=0
                        angle=10*u**5-8*(1-u)**5
                    else:
                        u=cycle*2-1
                        stride=cos(pi*u)
                        lift=.071*sin(pi*u)**1.35
                        angle=10-18*u+12*sin(2*pi*u)
                    ankle.y=.004+.186*stride
                    footrot=quat(X,angle)
                    ankle.z=lift-min((footrot@q).z for q in soles[foot])
                pole=k+V((s*.024,-.296,0))
                knee=solve_two(hip,ankle,pole,(k-h).length,(a-k).length)
                H[th]=arm_transform(h,k,hip,knee)
                H[shin]=arm_transform(k,a,knee,ankle)
                H[foot]=affine(a,ankle,footrot)
            for name,(h,tail,parent) in bones.items():
                # Convert an absolute bind-space deformation to the bone's local pose basis.
                B=rig.data.bones[name].matrix_local.copy()
                def scaled(M):
                    m=M.copy()
                    m.translation*=scale
                    return m
                T=scaled(H[name])
                if parent:
                    T=scaled(H[parent]).inverted()@T
                local=B.inverted()@T@B
                pb=rig.pose.bones[name]
                loc,rot,_=local.decompose()
                if prev.get(name):
                    rot.make_compatible(prev[name])
                prev[name]=rot.copy()
                pb.location=loc
                pb.rotation_mode='QUATERNION'
                pb.rotation_quaternion=rot
                pb.keyframe_insert(data_path='location',frame=f,group=name)
                pb.keyframe_insert(data_path='rotation_quaternion',frame=f,group=name)
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for key in fc.keyframe_points:
                            key.interpolation='LINEAR'
    rig.animation_data.action=bpy.data.actions['idle']
    scene.frame_start=0
    scene.frame_end=48
    scene.frame_set(0)
    bpy.context.view_layer.update()

def export_asset():
    for ob in (root,rig,model):
        ob.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.export_scene.gltf(filepath=str(HERE/'soldier.glb'),export_format='GLB',use_selection=True,
        export_yup=True,export_apply=True,export_skins=True,export_animations=True,
        export_animation_mode='ACTIONS',export_force_sampling=True,export_frame_step=1,
        export_image_format='JPEG',export_jpeg_quality=91,export_cameras=False,export_lights=False,
        export_rest_position_armature=True,export_optimize_animation_size=True)
    share_atlas()

def share_atlas():
    # Blender can emit five identical texture descriptors for one baked image.
    # Use one texture object for all five materials. Keep the BIN chunk intact.
    doc,blob=glb_data()
    entries=doc.get('textures',[])
    if len(entries)<2 or any(item!=entries[0] for item in entries):
        return
    doc['textures']=entries[:1]
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
    chunk=json.dumps(doc,separators=(',',':')).encode('utf-8')
    chunk+=b' '*(-len(chunk)%4)
    binary=(struct.pack('<4sII',b'glTF',2,28+len(chunk)+len(blob))+
            struct.pack('<I4s',len(chunk),b'JSON')+chunk+
            struct.pack('<I4s',len(blob),b'BIN\0')+blob)
    (HERE/'soldier.glb').write_bytes(binary)

def ground_material():
    mat=bpy.data.materials.new('Preview sand')
    mat.use_nodes=True
    t=mat.node_tree
    bs=t.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.94
    tex=t.nodes.new('ShaderNodeTexCoord').outputs['Object']
    def noise(freq,detail,rough,distortion=0):
        n=t.nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=freq
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        n.inputs['Distortion'].default_value=distortion
        t.links.new(tex,n.inputs['Vector'])
        return n.outputs[0]
    broad=noise(2.2,5,.67,.20)
    soil=t.nodes.new('ShaderNodeValToRGB')
    t.links.new(broad,soil.inputs[0])
    for e,x,col in zip(soil.color_ramp.elements,[.25,.76],['8f785c','cab796']):
        e.position=x
        e.color=(*rgb(col),1)
    grit=noise(212,2,.68)
    fine=t.nodes.new('ShaderNodeValToRGB')
    for e,x,col in zip(fine.color_ramp.elements,[.27,.71],['aa9d88','fff6df']):
        e.position=x
        e.color=(*rgb(col),1)
    t.links.new(grit,fine.inputs[0])
    overlay=t.nodes.new('ShaderNodeMixRGB')
    overlay.blend_type='MULTIPLY'
    overlay.inputs[0].default_value=.50
    t.links.new(soil.outputs[0],overlay.inputs[1])
    t.links.new(fine.outputs[0],overlay.inputs[2])
    # Low ripples and sparse pockets of coarse grains on the hardpan.
    wave=t.nodes.new('ShaderNodeTexWave')
    wave.wave_type='BANDS'
    wave.bands_direction='DIAGONAL'
    wave.inputs['Scale'].default_value=11
    wave.inputs['Distortion'].default_value=10.4
    wave.inputs['Detail'].default_value=4
    wave.inputs['Detail Scale'].default_value=.71
    t.links.new(tex,wave.inputs['Vector'])
    rip=t.nodes.new('ShaderNodeMixRGB')
    rip.blend_type='MULTIPLY'
    rip.inputs[0].default_value=.085
    t.links.new(overlay.outputs[0],rip.inputs[1])
    t.links.new(wave.outputs[0],rip.inputs[2])
    dots=t.nodes.new('ShaderNodeTexVoronoi')
    dots.inputs['Scale'].default_value=104
    t.links.new(tex,dots.inputs['Vector'])
    shading=t.nodes.new('ShaderNodeValToRGB')
    for e,x,col in zip(shading.color_ramp.elements,[.10,.28],['655644','fff8e9']):
        e.position=x
        e.color=(*rgb(col),1)
    t.links.new(dots.outputs['Distance'],shading.inputs[0])
    pits=t.nodes.new('ShaderNodeMixRGB')
    pits.blend_type='MULTIPLY'
    pits.inputs[0].default_value=.47
    t.links.new(rip.outputs[0],pits.inputs[1])
    t.links.new(shading.outputs[0],pits.inputs[2])
    t.links.new(pits.outputs[0],bs.inputs['Base Color'])
    b=t.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=.25
    b.inputs['Distance'].default_value=.00095
    t.links.new(grit,b.inputs['Height'])
    ridge=t.nodes.new('ShaderNodeBump')
    ridge.inputs['Strength'].default_value=.19
    ridge.inputs['Distance'].default_value=.0008
    t.links.new(wave.outputs[0],ridge.inputs['Height'])
    t.links.new(ridge.outputs[0],b.inputs['Normal'])
    t.links.new(b.outputs[0],bs.inputs['Normal'])
    return mat

def preview_gravel(right,up,target,span):
    rand=random.Random(2041)
    mesh_pts,mesh_faces,shades=[],[],[]
    ground_up=V((up.x,up.y,0)).normalized()
    def terrain_point(x,y):
        return right*(target.dot(right)+x*span)+ground_up*((target.dot(up)+y*span)/ground_up.dot(up))
    # Sparse clasts gather in patches as they do on a deflated desert surface.
    for k in range(47):
        origin=terrain_point(rand.uniform(-.6,.59),rand.uniform(-.43,.43))
        for _ in range(rand.randint(3,10)):
            x=origin.x+rand.gauss(0,.061)
            y=origin.y+rand.gauss(0,.049)
            r=rand.uniform(.0025,.009)*(.7 if k%3 else 1.45)
            if math.hypot(x,y)<.16:
                continue
            n=rand.choice([5,6,7])
            angle=rand.random()*pi
            aspect=rand.uniform(.50,.93)
            start=len(mesh_pts)
            base=[]
            for i in range(n):
                a=i*2*pi/n
                xx=r*rand.uniform(.77,1.17)*cos(a)
                yy=r*aspect*rand.uniform(.77,1.17)*sin(a)
                base.append(V((xx*cos(angle)-yy*sin(angle),xx*sin(angle)+yy*cos(angle),0)))
            c=V((x,y,0))
            for v in base:
                mesh_pts.append(c+v-Z*.0004)
            for v in base:
                mesh_pts.append(c+v*rand.uniform(.47,.78)+Z*(r*rand.uniform(.22,.40)))
            mesh_pts.append(c+base[0]*.18+Z*r*rand.uniform(.40,.58))
            shade=rand.randrange(4)
            for i in range(n):
                j=(i+1)%n
                mesh_faces.extend([(start+i,start+j,start+n+j,start+n+i),
                                   (start+n+i,start+n+j,start+2*n)])
                shades.extend([shade,shade])
    me=bpy.data.meshes.new('Terrain grains')
    me.from_pydata(mesh_pts,[],mesh_faces)
    ob=bpy.data.objects.new('Wind-scoured gravel',me)
    scene.collection.objects.link(ob)
    for idx,c in enumerate(['9d8c73','ac997c','c2ad8c','887967']):
        m=bpy.data.materials.new('Stone '+str(idx))
        surface(m,None,.91,c)
        me.materials.append(m)
    for face,index in zip(me.polygons,shades):
        face.material_index=index

def preview_view(azimuth=None):
    az=V((-.79,-.613,0)).normalized() if azimuth is None else quat(Z,azimuth)@(-Y)
    eye=az*cos(radians(50))+Z*sin(radians(50))
    right=Z.cross(eye).normalized()
    up=eye.cross(right).normalized()
    return eye,right,up

def team_coverage(obj,azimuth=None):
    deps=bpy.context.evaluated_depsgraph_get()
    eval_obj=obj.evaluated_get(deps)
    mesh=eval_obj.data
    points=[v.co.copy() for v in mesh.vertices]
    polys=[p.vertices[:] for p in mesh.polygons]
    bvh=BVHTree.FromPolygons(points,polys)
    eye,right,up=preview_view(azimuth)
    ll=[min(p.dot(k) for p in points) for k in (right,up)]
    ur=[max(p.dot(k) for p in points) for k in (right,up)]
    h=288
    step=(ur[1]-ll[1])/h
    counts={}
    for j in range(h):
        base=up*(ll[1]+(j+.5)*step)+eye*3
        for i in range(math.ceil((ur[0]-ll[0])/step)):
            _,_,idx,_=bvh.ray_cast(base+right*(ll[0]+(i+.5)*step),-eye)
            if idx is not None:
                key=mesh.materials[mesh.polygons[idx].material_index].name
                counts[key]=counts.get(key,0)+1
    return 100*counts.get('TeamColor',0)/sum(counts.values())

def render_preview(obj):
    scene.frame_set(0)
    deps=bpy.context.evaluated_depsgraph_get()
    posed=obj.evaluated_get(deps)
    copy_mesh=bpy.data.meshes.new_from_object(posed,depsgraph=deps)
    small=bpy.data.objects.new('Game-scale study',copy_mesh)
    scene.collection.objects.link(small)
    eye,right,up=preview_view()
    points=[v.co.copy() for v in copy_mesh.vertices]
    ox=[p.dot(right) for p in points]
    oy=[p.dot(up) for p in points]
    width,height=1060,800
    hero_pixels=654
    px=(max(oy)-min(oy))/hero_pixels
    span=px*width
    # Hero and 60-pixel study both use the identical frozen, skinned pose.
    x=(max(ox)+min(ox))/2+(.5-.422)*span
    y=(max(oy)+min(oy))/2+(.5-.508)*height*px
    target=right*x+up*y
    small.scale=(60/hero_pixels,)*3
    small_x=(.82-.422)*width*px+(1-small.scale.x)*(max(ox)+min(ox))/2
    small_y=(.34-.508)*height*px+(1-small.scale.x)*(max(oy)+min(oy))/2
    ground_up=V((up.x,up.y,0)).normalized()
    small.location=right*small_x+ground_up*(small_y/ground_up.dot(up))
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.00025))
    floor=bpy.context.object
    floor.name='Preview terrain'
    floor.data.materials.append(ground_material())
    preview_gravel(right,up,target,span)
    cam_data=bpy.data.cameras.new('Orthographic observer')
    cam=bpy.data.objects.new('Preview camera',cam_data)
    scene.collection.objects.link(cam)
    cam.location=target+eye*6
    cam.rotation_euler=(-eye).to_track_quat('-Z','Y').to_euler()
    cam_data.type='ORTHO'
    cam_data.ortho_scale=span
    scene.camera=cam
    lamp=bpy.data.lights.new('Desert noon','SUN')
    sun=bpy.data.objects.new('Hard warm sun',lamp)
    scene.collection.objects.link(sun)
    sun.rotation_euler=V((.32,.075,-1.0)).to_track_quat('-Z','Y').to_euler()
    lamp.energy=3.9
    lamp.angle=radians(1.05)
    lamp.color=(1.0,.921,.787)
    world=scene.world or bpy.data.worlds.new('Open desert')
    scene.world=world
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.76,.835,.95,1)
    bg.inputs['Strength'].default_value=.34
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=32
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=5
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.resolution_x=width
    scene.render.resolution_y=height
    scene.render.resolution_percentage=100
    scene.render.film_transparent=False
    scene.render.image_settings.file_format='PNG'
    scene.render.filepath=str(HERE/'preview.png')
    bpy.ops.render.render(write_still=True)

def glb_data():
    with open(HERE/'soldier.glb','rb') as f:
        magic,version,length=struct.unpack('<4sII',f.read(12))
        assert magic==b'glTF' and version==2
        size,kind=struct.unpack('<II',f.read(8))
        doc=json.loads(f.read(size))
        size,kind=struct.unpack('<II',f.read(8))
        return doc,f.read(size)

def validate(write_notes=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps=24
    bpy.ops.import_scene.gltf(filepath=str(HERE/'soldier.glb'),import_pack_images=True,disable_bone_shape=True)
    sc=bpy.context.scene
    arm=next(o for o in sc.objects if o.type=='ARMATURE')
    obj=next(o for o in sc.objects if o.type=='MESH')
    act={a.name:a for a in bpy.data.actions}
    print('Imported objects and parents',[(o.name,o.parent and o.parent.name) for o in sc.objects])
    print('Imported actions',[(name,list(a.frame_range)) for name,a in act.items()])
    assert set(act)=={'idle','walk','fire'}, set(act)
    arm.animation_data.use_nla=False
    arm.animation_data.action=act['idle']
    sc.frame_set(0)
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    posed=obj.evaluated_get(deps)
    pts=[posed.matrix_world@v.co for v in posed.data.vertices]
    bounds=[tuple(fn(p[i] for p in pts) for i in range(3)) for fn in (min,max)]
    posed.data.calc_loop_triangles()
    tris=len(posed.data.loop_triangles)
    mats=[m.name for m in obj.data.materials]
    print('Imported triangles',tris,'idle AABB in Blender XYZ',bounds)
    print('Imported materials',mats,'bones',[b.name for b in arm.data.bones])
    doc,blob=glb_data()
    size=(HERE/'soldier.glb').stat().st_size
    assert [o.name for o in (arm.parent,arm,obj)]==['Soldier','Rig','MissileTeam']
    assert arm.parent.parent is None and arm.parent.type=='EMPTY'
    assert len(doc['animations'])==3 and {a['name'] for a in doc['animations']}==set(act)
    assert len(doc['materials'])==5 and len(doc['meshes'])==1
    assert all(.70<=m['pbrMetallicRoughness']['roughnessFactor']<=.90 for m in doc['materials'])
    assert len(doc['meshes'][0]['primitives'])==5
    nidx=sum(doc['accessors'][p['indices']]['count'] for p in doc['meshes'][0]['primitives'])
    assert nidx==tris*3
    width=bounds[1][0]-bounds[0][0]
    assert width<=.50
    # The right glove is between the two tips, so the span of the hand group
    # along the prop axis gives the end-to-end length including both caps.
    right=obj.vertex_groups['hand.R'].index
    extent=[p.dot(forward) for v,p in zip(obj.data.vertices,pts)
            if any(g.group==right and g.weight>.999 for g in v.groups)]
    length=max(extent)-min(extent)
    print('Idle width and launcher length in tiles',width,length)
    assert .98<=length<=1.05
    assert 3000<=tris<=6000 and size<2000000
    assert abs(bounds[0][2])<1e-5 and abs(bounds[1][2]-1.30)<1e-5, bounds
    assert set(mats)=={'Uniform','Gear','Skin','Dark','TeamColor'}
    assert len(doc['skins'])==1 and len(arm.data.bones)==17 and len(sc.objects)==3
    assert arm.parent.name=='Soldier' and obj.parent==arm
    assert 'cameras' not in doc and 'lights' not in doc
    assert len(obj.data.uv_layers)==1
    images=doc.get('images',[])
    if images:
        assert len(doc['textures'])==len(images)==1 and images[0]['mimeType']=='image/jpeg'
        im=next(im for im in bpy.data.images if im.type=='IMAGE' and im.size[0]==1024)
        assert tuple(im.size)==(1024,1024)
        assert all(doc['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]['source']==0
                   for m in doc['materials'])
    def values(accessor):
        a=doc['accessors'][accessor]
        v=doc['bufferViews'][a['bufferView']]
        k={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
        pos=v.get('byteOffset',0)+a.get('byteOffset',0)
        return [struct.unpack_from('<'+'f'*k,blob,pos+i*v.get('byteStride',4*k)) for i in range(a['count'])]
    for clip in doc['animations']:
        name=clip['name']
        n={'idle':48,'walk':24,'fire':12}[name]
        assert max(doc['accessors'][s['input']]['count'] for s in clip['samplers'])==n+1
        assert tuple(act[name].frame_range)==(0,n)
        nodes={doc['nodes'][c['target']['node']]['name'] for c in clip['channels']}
        assert nodes.issubset(set(arm.data.bones.keys()))
        for sampler in clip['samplers']:
            t=values(sampler['input'])
            assert t[0][0]==0 and abs(t[-1][0]-n/24)<1e-6
            v=values(sampler['output'])
            assert max(abs(a-b) for a,b in zip(v[0],v[-1]))<.0001
    coverage=team_coverage(obj)
    print('Visible TeamColor coverage at preview angle',round(coverage,2),'percent')
    assert 12<=coverage<=18,coverage
    samples=[team_coverage(obj,azimuth) for azimuth in range(0,360,45)]
    print('TeamColor every 45 degrees from the front',[round(s,2) for s in samples])
    assert all(12<=s<=18 for s in samples)
    tm=next(m for m in doc['materials'] if m['name']=='TeamColor')
    tint=tm['pbrMetallicRoughness']['baseColorFactor'][:3]
    assert max(abs(a-b) for a,b in zip(tint,rgb('9a9a9a')))<1e-5
    assert not obj.data.shape_keys and not any(p.constraints for p in arm.pose.bones)
    assert max(abs(v) for v in arm.parent.matrix_world.translation)<1e-7
    def relative(hand):
        pb=arm.pose.bones[hand]
        return pb.matrix@pb.bone.matrix_local.inverted()
    ground_error=grip_error=0
    for name,action in act.items():
        arm.animation_data.action=action
        angles=[]
        for frame in range(0,1+int(action.frame_range[1])):
            sc.frame_set(frame)
            bpy.context.view_layer.update()
            right=relative('hand.R')
            left=relative('hand.L')
            grip_error=max(grip_error,max(abs(v) for row in right-left for v in row))
            direction=(right.to_3x3()@forward).normalized()
            if frame==0 and name in ('idle','fire'):
                pitch=PITCH if name=='idle' else 15
                assert direction.dot(quat(X,-pitch)@(-Y))>.99999
            angles.append(math.degrees(math.atan2(direction.z,math.hypot(direction.x,direction.y))))
            posed=obj.evaluated_get(deps)
            ground_error=max(ground_error,abs(min(v.co.z for v in posed.data.vertices)))
        print(name,'pitch range in degrees',round(min(angles),2),round(max(angles),2))
        if name=='fire':
            assert angles[2]>angles[0]+5 and abs(angles[-1]-15)<.01
    print('Largest ground contact error',ground_error,'and glove transform difference',grip_error)
    assert ground_error<1e-5 and grip_error<1e-4
    arm.animation_data.action=act['idle']
    sc.frame_set(0)
    if write_notes:
        bmin,bmax=[', '.join(f'{v:.6f}' for v in row) for row in bounds]
        names=', '.join('`'+n+'`' for n in arm.data.bones.keys())
        notes=f"""# USA Missile Team

The soldier keeps the USA Rifleman’s sand and coyote fatigues, high-cut helmet, raised goggles and slim carrier. A tan-olive tube with dark ribbed caps rests on the right shoulder. A boxy sight sits on its left side. Two fabric straps hold the compact carbine diagonally across the pack, muzzle down.

## Imported model

| Property | Measured result |
| --- | --- |
| File | `soldier.glb` · {size:,} bytes ({size/1024:.1f} KiB) |
| Geometry | {tris:,} triangles in one skinned mesh with five material primitives |
| Object hierarchy | `Soldier` (empty at the origin) → `Rig` (armature) → `MissileTeam` (mesh) |
| Units and axes | One Blender unit per tile. Blender −Y forward, glTF +Z forward and +Y up |
| Height | {bounds[1][2]-bounds[0][2]:.6f} tiles from boot soles to helmet at frame 0 of `idle` |
| Width | {width:.6f} tiles including both props at frame 0 of `idle` |
| Idle bounds in Blender XYZ | Min ({bmin}), max ({bmax}) |
| Launcher | {length:.3f} tiles from cap to cap, approximately 0.107 tile across the tube |
| Materials | {', '.join('`'+m+'`' for m in mats)} |
| Texture | {'One embedded 1024 × 1024 base-colour JPEG and one UV set shared by all five materials' if images else 'Flat PBR fallback because the bake failed'} |

`TeamColor` tints the helmet cover and shoulder panels. The panels extend over the tops of the sleeves to keep the team colour visible past the launcher. The neutral tint is `#9A9A9A`. The atlas retains seams and wear when the tint changes.

At 50° above ground, `TeamColor` covers {coverage:.1f}% of the visible soldier in `preview.png`. It ranges from {min(samples):.1f}% to {max(samples):.1f}% across eight headings sampled 45° apart. The preview shows the first idle pose and the same pose at 60 pixels tall.

## Rig and motion

The 17 deform bones are {names}.

The launcher follows `hand.R` and the slung carbine follows `chest`. Both hands stay on their grips through all three actions. Only bones animate. The root stays fixed between the feet.

| Action on `Rig` | Frames at 24 fps | Duration | Samples | Motion |
| --- | ---: | ---: | ---: | --- |
| `idle` | 48 | 2.0 s | 0–48 | 5° upward rest pose, breathing and a small weight shift |
| `walk` | 24 | 1.0 s | 0–24 | One stride in place with alternating foot contact |
| `fire` | 12 | 0.5 s | 0–12 | 15° upward aim, quick shoulder and tube kick, return to aim |

Each final sample repeats frame 0 to close the loop. The frame counts give the number of intervals between samples.

## Rebuild and checks

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` in this folder with Blender 5.3.1. The script builds the scene, bakes the atlas, exports the GLB and renders the preview. A fresh Blender process imports the exported file and writes these measurements. Append `-- --verify` to run just the import checks.

The checks cover mesh bounds, triangle count, hierarchy, texture, materials, team coverage and animation channels. They compare the loop endpoints and test ground contact and hand alignment at every sampled frame. The preview lights, ground, camera and small copy stay outside the export.

## Limitations

{'All requested deliverables passed the Blender checks. Roughness uses per-material values from 0.76 to 0.87. The optional roughness map was omitted. The 60-pixel view is a Blender render. In-engine appearance has not been tested.' if images else 'The base-colour bake failed. The model uses flat PBR colours.'}
"""
        (HERE/'NOTES.md').write_text(notes)
    return coverage

def build():
    clean()
    make_skeleton()
    body()
    equipment()
    arms()
    headgear()
    weapon()
    mesh=build_rig()
    bake(mesh)
    animate()
    export_asset()
    print('Authored triangle counts',parts,flush=True)
    print('Projected team area',team_coverage(model),flush=True)
    render_preview(model)
    import subprocess
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(Path(__file__).resolve()),'--','--verify'],check=True,cwd=HERE)

if __name__=='__main__':
    if '--verify' in sys.argv:
        validate(True)
    else:
        build()
