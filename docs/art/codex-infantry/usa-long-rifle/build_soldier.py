"""Build and verify the USA Long Rifle. Run with Blender in background mode."""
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
    'lens':('Dark','3c514f'), 'glassrim':('Dark','353b38'), 'tan':('Dark','8a7d5e'),
    'team':('TeamColor','9a9a9a'), 'hatband':('Gear','736951'),
    'scrim':('Uniform','b29e7d'), 'scrimshade':('Uniform','887858'),
    'straw':('Uniform','c0ac8b'), 'khaki':('Uniform','a3926d'),
    'black':('Dark','20201f'), 'steel':('Dark','514f46'),
    'bronze':('Dark','71674f'), 'buff':('Dark','a39475')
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
    prop=current_part=='Long Rifle' and d>=.007
    if prop:
        face(rows[0][::-1],finish,uv=uv[::-1],motif=9)
    for j,(a,b) in enumerate(zip(rows,rows[1:])):
        if d < .007:
            continue
        for k in range(len(a)):
            l=(k+1)%len(a)
            c=edge if edge and j==0 else finish
            if prop and j==1 and c=='tan':
                c='buff'
            face((a[k],a[l],b[l],b[k]),c)
    face(rows[-1],finish,False,sewn,uv,motif=9 if prop else 0)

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

# The bind pose has the rifle seated at the right shoulder.
forward=V((.205,-.97876,0)).normalized()
cross=V((-forward.y,forward.x,0))
butt=V((-.169,-.055,1.422))
def gunpt(length,across=0,height=0):
    return butt+forward*length+cross*across+Z*height

def make_skeleton():
    bone('hips',(0,.013,.925),(0,.01,1.122))
    bone('spine',(0,.01,1.122),(0,-.006,1.302),'hips')
    bone('chest',(0,-.006,1.302),(0,-.018,1.495),'spine')
    bone('neck',(0,-.018,1.495),(0,-.032,1.563),'chest')
    bone('head',(0,-.032,1.563),(0,-.03,1.823),'neck')
    for s,side in [(-1,'R'),(1,'L')]:
        sh=V((s*.206,-.008,1.454))
        wr=gunpt(.208,-.033,-.061) if s<0 else gunpt(.433,.037,-.066)
        el=solve_two(sh,wr,V((s*.39,.105 if s<0 else -.16,1.01)),.303,.26)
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
            (.184,.003,.051,.059)]],10,'boot',foot,.8,warp=shoe,motif=2,cap_base=False)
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
        loft(rings,10,'cloth',legweights,.91,warp=trouser,motif=3,cap_top=False,cap_base=False)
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
    loft([(0,.016,.945,.178,.109),(0,.014,.981,.17,.111),(0,.016,1.011,.161,.103),
          (0,.006,1.042,.155,.098)],10,'cloth','hips',1,cap_base=False,cap_top=False)
    # Shirt waist is visible below the webbing.
    def fabricwarp(p,t,j):
        p.z+=.008*sin(t*3+j*.8)
        return p
    loft([(0,.006,.984,.169,.105),(0,.004,1.012,.172,.113),(0,.006,1.033,.158,.100),
          (0,.003,1.056,.169,.112),(0,.006,1.09,.158,.103),(0,.002,1.18,.171,.110),
          (0,.002,1.292,.193,.122),(0,.002,1.394,.21,.121),(0,-.003,1.439,.201,.102),
          (0,-.014,1.487,.136,.083),(0,-.023,1.505,.075,.066)],12,'cloth',
         ['hips','hips','hips','spine','spine','spine','chest','chest','chest','chest','chest'],.87,warp=fabricwarp,cap_base=False,cap_top=False)
    loft([(0,.006,1.003,.179,.119),(0,.006,1.040,.173,.115)],12,'edge','hips',.80)
    tile((0,-.113,1.02),.058,.037,.014,'rubber','hips',cut=.05)
    def collar(p,t,j):
        p.z-=.027*max(0,cos(t))**6*(j/2)
        return p
    loft([(0,-.02,1.473,.088,.077),(0,-.021,1.514,.086,.074),(0,-.028,1.535,.072,.065)],
         12,'cloth','neck',.89,warp=collar,ring_colors={1:'seam'})
    panel([(-.016,.017),(.015,.018),(.002,-.021)],(0,-.101,1.489),X,Z,.003,'rubber','chest',0)
    loft([(0,-.027,1.505,.062,.057),(0,-.032,1.585,.066,.06)],10,'skin','neck',cap_base=False)

def equipment():
    global current_part
    current_part='Web harness'
    # Soft webbing under the ribs, open at the sternum. The narrow straps
    # disappear under the shoulder scrim and cross low on the back.
    loft([(0,.002,1.135,.177,.121),(0,.002,1.18,.181,.122)],14,'web','spine',.85)
    for s in (-1,1):
        x=s*.087
        ribbon([(x,-.133,1.19),(x,-.126,1.277),(x,-.119,1.375),
                (x*1.15,-.099,1.44),(x*1.27,-.063,1.484),(x*1.25,.012,1.49),
                (x*1.1,.085,1.451),(x*.63,.119,1.409),(0,.127,1.321),
                (-x*.99,.104,1.218),(-x*1.35,.081,1.15)],.049,X,'edge','chest')
        tile((x,-.125,1.338),.055,.041,.011,'rubber','chest',
              v=V((0,.08,1)),cut=0)
        tile((x,-.133,1.338),.038,.023,.004,'web','chest',
              v=V((0,.08,1)),cut=0)
        tile((x,-.13,1.294),.025,.043,.004,'web','chest',cut=0,sewn=True)
    tile((0,.128,1.32),.069,.055,.010,'edge','chest',u=-X,sewn=True)
    ribbon([(-.154,-.088,1.224),(-.105,-.127,1.224),(0,-.136,1.224),
            (.105,-.127,1.224),(.154,-.088,1.224)],.124,-Z,'edge','chest')
    for s in [-1,0,1]:
        c=V((s*.086,-.149+.015*abs(s),1.207+.006*s))
        u=V((1,s*.34,0)).normalized()
        outer=u.cross(Z)
        tile(c,.083,.135,.045,'pouch','chest',u=u,cut=.10,bevel=.14,sewn=True)
        tile(c+outer*.025+Z*.039,.084,.057,.011,'web','chest',u=u,cut=.08,sewn=True)
        tile(c+outer*.032+Z*.010,.019,.042,.004,'edge','chest',u=u,cut=0,sewn=True)
    veil()

def veil():
    """Layered cut fabric with a short, uneven hem. The back stays open below the scapulae."""
    global current_part
    current_part='Shoulder veil'
    rng=random.Random(73)
    # Three rails describe the collar, the shoulder ridge and the free edge.
    # Each point can move with the upper sleeve or stay attached to the yoke.
    track=[((.070,-.065,1.508),(.12,-.104,1.449),(.13,-.116,1.374)),
           ((.094,-.041,1.515),(.174,-.104,1.461),(.214,-.147,1.388)),
           ((.104,-.011,1.517),(.203,-.052,1.501),(.279,-.117,1.412)),
           ((.10,.017,1.522),(.221,-.006,1.508),(.287,-.066,1.409)),
           ((.092,.042,1.528),(.227,.041,1.496),(.286,-.002,1.394)),
           ((.081,.058,1.529),(.207,.080,1.479),(.256,.043,1.372)),
           ((.064,.064,1.525),(.170,.095,1.463),(.211,.093,1.334)),
           ((.044,.067,1.524),(.126,.111,1.45),(.146,.118,1.311)),
           ((.022,.068,1.523),(.072,.128,1.448),(.074,.132,1.312)),
           ((0,.069,1.525),(0,.132,1.445),(0,.138,1.313))]
    # A slight skew and independent notches keep the silhouette irregular at small sizes.
    for s,side in [(-1,'R'),(1,'L')]:
        def drape(t,v,layer=0):
            t=max(0,min(9.0,t))
            j=min(8,int(t))
            a,b,c=[blend(p,q,t-j) for p,q in zip(track[j],track[j+1])]
            p=blend(a,b,v/.47) if v<.47 else blend(b,c,(v-.47)/.53)
            normal=V((sin(t*pi/9),-cos(min(1,t/6.8)*pi),1.5*(1-v)+.2)).normalized()
            p+=normal*(layer+.004*sin(t*10+v*4+s))
            if s<0:
                arc=max(0,1-abs(t-3.45)/2.6)
                p.x+=.019*arc*min(1,1.55*v)
                p.z+=.009*arc*sin(pi*v)
                p.y-=.009*max(0,1-abs(t-1.9)/1.7)*v
            if s==1 and t<5:
                # The far sleeve sweeps forward in bind space.
                p.y-=.036*sin(pi*t/5)*v
                p.z+=.020*sin(pi*t/5)*v
                p.x-=.012*sin(pi*t/5)*v
            p.z-=.010*(1-v)**3
            p.x*=s
            w=min(1,max(0,1-abs(t-3.4)/3.1))*min(1,max(0,(v-.19)*1.6))
            return vertex(p,{'chest':1-w,'upper_arm.'+side:w} if w>.001 else 'chest')
        def patch(ids,shade,uv):
            if s<0:
                ids,uv=ids[::-1],uv[::-1]
            face(ids,shade,True,uv=uv,motif=7)
        rows=[[drape(j,v,-.006) for j in range(10)] for v in (0,.46,.82)]
        for a,b in zip(rows,rows[1:]):
            for i in range(9):
                patch([a[i],b[i],b[i+1],a[i+1]],'scrimshade',[(0,0),(0,1),(1,1),(1,0)])
        for layer in (0,1):
            count=16 if not layer else 11
            for j in range(count):
                start=(j-rng.uniform(0,.18))*9/count
                end=(j+rng.uniform(.78,1.08))*9/count
                shade=rng.choice(['scrim','straw','faded','scrim','khaki'])
                v0=rng.uniform(.02,.14) if not layer else 0
                v1=rng.uniform(.84,1.20) if not layer else rng.uniform(.55,.84)
                skew=rng.uniform(-.30,.24)
                alt=.002+.009*layer+rng.uniform(.001,.007)
                a,b=drape(start,v0,alt*.45),drape(end,v0,alt*.52)
                c=drape(start+skew*.54,.45,alt+.008)
                d=drape(end+skew*.54,.45,alt)
                e=drape(start+skew,v1,alt)
                f=drape(end+skew,v1-rng.uniform(-.06,.12),alt+.002)
                g=drape((start+end)*.5+skew,max(.48,v1-rng.uniform(.04,.18)),alt+.006)
                patch([a,c,d,b],shade,[(0,0),(0,.52),(1,.52),(1,0)])
                if not layer:
                    h=drape(start+skew*.78+.069,.73,alt-.006)
                    k=drape(end+skew*.78-.043,.72,alt+.006)
                    patch([c,h,k,d],shade,[(0,.52),(0,.74),(1,.74),(1,.52)])
                    c,d=h,k
                patch([c,e,g,f,d],shade,[(0,.74),(0,1),(.45,.89),(1,1),(1,.74)])

def arms():
    global current_part
    current_part='Sleeves and gloves'
    for s,side in [(-1,'R'),(1,'L')]:
        upper,lower,hand=[n+'.'+side for n in ('upper_arm','forearm','hand')]
        sh,el,wr=joint(upper),joint(lower),joint(hand)
        path=[]
        for t,x,y in [(-.12,.054,.056),(.017,.077,.083),(.20,.082,.084),
                      (.37,.076,.077),(.57,.068,.072),(.70,.071,.070),
                      (.78,.062,.061),(.90,.064,.067),(1,.057,.06)]:
            path.append((blend(sh,el,t),x,y))
        # One continuous sleeve follows the elbow through its flexion arc.
        weights=[upper]*7+[{upper:.87,lower:.13},{upper:.50,lower:.50}]
        for t,x,y in [(.10,.063,.062),(.21,.063,.061),(.32,.065,.063),(.42,.055,.053),
                      (.63,.054,.054),(.81,.043,.046),(.87,.045,.047),(1.01,.039,.041)]:
            path.append((blend(el,wr,t),x,y))
            weights.append({upper:.13,lower:.87} if t==.10 else lower)
        section(path,10,'cloth',weights,power=.93,pleat=.045,motif=6 if s<0 else 4,
                ring_colors={0:'faded',1:'faded',2:'faded',15:'seam'})
        # Upper arm sleeve pocket and a darker abrasion panel at the elbow.
        up=(sh-el).normalized()
        normal=V((s,0,0))
        tang=up.cross(normal).normalized()
        c=blend(sh,el,.42)+normal*.073
        tile(c,.086,.106,.012,'faded',upper,u=tang,v=up,sewn=True)
        tile(c+up*.039+normal*.008,.085,.029,.005,'cloth',upper,u=tang,v=up,sewn=True)
        tile(c-up*.010+normal*.010,.076,.062,.005,'team',upper,u=tang,v=up,sewn=True)
        # Closed, articulated gloves. Short bands wrap the grip, with a separate thumb.
        if s>0:
            # The support glove forms a curved cup. Four independent fingertips
            # close on the visible side, with the thumb on the opposite side.
            section([(wr,.039,.035),(gunpt(.454,.023,-.048),.040,.035),
                     (gunpt(.476,-.005,-.042),.037,.029)],8,'glove',hand,ref=Z,
                    power=.81,ring_colors={0:'rubber'})
            for j in range(4):
                x=.442+.021*j
                section([(gunpt(x,.008,-.047),.014,.014),
                         (gunpt(x,-.032,-.034),.012,.015),
                         (gunpt(x-.006,-.036,.006-.005*abs(1-j)),.010,.010)],
                        6,'glove',hand,ref=forward)
            rod(gunpt(.433,.043,-.036),gunpt(.488,.035,.013),.019,'glove',hand,7,.013)
            continue
        grip=gunpt(.231,0,-.067)
        section([(wr,.038,.034),(wr.lerp(grip,.43)+Z*.010,.042,.038),
                 (grip+cross*s*.017,.041,.040)],8,'glove',hand,ref=Z,power=.83,ring_colors={0:'rubber'})
        for j in range(4):
            p=grip+Z*(.026-j*.018)+forward*(.034 if j==0 else .006)
            section([(p+cross*s*.028,.013,.016),(p+forward*.009,.014,.017),
                     (p-cross*s*.023-forward*.006,.011,.012)],6,'glove',hand,ref=Z)
        tile(grip+cross*s*.045-forward*.005,.043,.043,.006,'glove',hand,
             u=forward*(-s),v=Z,cut=.18,sewn=True)
        rod(grip+cross*s*.03+Z*.030,grip+forward*.029-cross*s*.010+Z*.019,.018,'glove',hand,7,.012)

def headgear():
    global current_part
    current_part='Head and face'
    head='head'
    # Asymmetric front/back volume gives the jaw a chin shelf and the rear skull a nape.
    profiles=[(1.537,-.068,.040,.048),(1.554,-.057,.066,.069),(1.578,-.047,.081,.082),
              (1.603,-.041,.089,.093),(1.631,-.037,.096,.098),(1.652,-.033,.098,.103),
              (1.677,-.032,.100,.106),(1.703,-.031,.102,.107),(1.741,-.026,.103,.106),
              (1.774,-.020,.091,.100),(1.806,-.018,.052,.064)]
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
    panel([(-.029,.001),(-.013,.003),(0,.001),(.014,.002),(.029,0),(.012,-.002),(-.011,-.002)],
          (0,-.140,1.594),X,Z,.002,'lip',head,0)
    current_part='Field hat'
    # Sewn cotton crown. A shallow depression, off-axis creases, and a raised
    # crown seam keep the profile irregular against the light.
    def crease(p,t,j):
        fold=.0035*sin(5*t+.55*j)+.0025*sin(8*t-.3*j)
        p.x+=sin(t)*fold+.004*(j/5)
        p.y-=cos(t)*fold
        p.z+=.0036*sin(t*3-.5*j)+.0022*cos(5*t)
        return p
    crown=loft([(0,-.026,1.698,.112,.123),(0,-.026,1.714,.12,.132),
          (0,-.024,1.749,.118,.128),(0,-.022,1.783,.115,.125),
          (0,-.024,1.816,.108,.117),(0,-.023,1.832,.093,.102),
          (0,-.023,1.834,.086,.095),(0,-.021,1.826,.057,.065)],
         18,'team',head,.94,warp=crease,motif=1,ring_colors={0:'edge',1:'hatband'},cap_base=False)
    # Planar coordinates for the stitched circular panel on the top.
    for i in range(len(faces)-2*len(crown[-1])-1,len(faces)):
        detail_uv[i]=[(.5+verts[k].x/.204,.5+(verts[k].y+.023)/.225) for k in faces[i]]
        motifs[i]=8
    # Shallow brim with rolled edge and a sand-coloured underside.
    # The front lifts slightly, the rear sags into a softer wave.
    n=24
    brim=[]
    for rx,ry,z,amount in [(.109,.117,1.703,.00),(.196,.209,1.678,1.0),
                           (.201,.214,1.684,1.05),(.186,.198,1.691,.96),
                           (.150,.162,1.700,.38),(.114,.126,1.718,0)]:
        row=[]
        for i in range(n):
            t=2*pi*i/n
            roll=(.014*sin(3*t-.57)+.010*sin(2*t+.63)+.023*abs(sin(t))**4+
                  .020*cos(t)+.005*sin(t*6)+.010*max(0,cos(t+.25))**14)
            r=.004*amount*sin(t*5+.37)
            p=((rx+r)*sin(t),-.027-(ry+r)*cos(t),z+amount*roll+.002*sin(4*t))
            row.append(vertex(p,head))
        brim.append(row)
    for j,(a,b) in enumerate(zip(brim,brim[1:])):
        shade=['khaki','edge','hatband','team','team'][j]
        for i in range(n):
            k=(i+1)%n
            low,high=(j-3)*.5,(j-2)*.5
            uv=[(i/n,low),(k/n,low),(k/n,high),(i/n,high)]
            face([a[i],a[k],b[k],b[i]],shade,j!=1,uv=uv if j>=3 else None,motif=1 if j>=3 else 0)
    # Short, flat fabric loops on the darker band.
    for i in range(0,18,2):
        t=(i+.5)*pi/9
        radial=V((sin(t),-cos(t),0))
        def midway(row):
            a,b=verts[crown[row][i]],verts[crown[row][i+1]]
            return (a+b)*.5
        a,b=midway(1),midway(2)
        u=verts[crown[1][i+1]]-verts[crown[1][i]]
        ribbon([a-radial*.001,(a+b)*.5+radial*.005,b-radial*.001],.022,u,'khaki',head)

def weapon():
    """Hand-drawn silhouette in the same bind space as the gloves.
    One rigid, purely cosmetic game prop, with all vertices on hand.R.
    """
    global current_part
    current_part='Long Rifle'
    hand='hand.R'
    def flank(poly,width,color,rim=0,offset=0):
        panel(poly,gunpt(0,offset),forward,Z,width,color,hand,rim)
    def lathe(profile,z,color,n=8,tones=None,offset=0,cap=True):
        rings=[]
        for along,r in profile:
            rings.append([vertex(gunpt(along,offset+r*cos(k*2*pi/n),z+r*sin(k*2*pi/n)),hand)
                          for k in range(n)])
        if cap:
            face(rings[0][::-1],color)
        for j,(a,b) in enumerate(zip(rings,rings[1:])):
            shade=tones.get(j,color) if tones else color
            for k in range(n):
                m=(k+1)%n
                face([a[k],a[m],b[m],b[k]],shade,True)
        if cap:
            face(rings[-1],color)
    # The stock has a stepped cheek rest, dark heel, and an open triangular space.
    flank([(-.017,-.051),(.005,-.06),(.009,.047),(-.016,.044)],.051,'rubber',.11)
    flank([(.001,-.049),(.028,-.046),(.042,.002),(.078,.012),(.076,.042),(.001,.041)],.044,'tan')
    flank([(.022,.014),(.065,.034),(.208,.034),(.202,.008),(.077,-.001),(.032,-.011)],.029,'metal')
    flank([(.021,-.050),(.047,-.052),(.152,.004),(.125,.006)],.024,'bronze')
    flank([(.064,.028),(.164,.027),(.150,.061),(.076,.061),(.055,.051)],.054,'bronze',.12)
    flank([(.155,.044),(.208,.044),(.210,-.003),(.169,.002)],.043,'tan')
    flank([(.205,-.011),(.25,-.012),(.223,-.111),(.188,-.100)],.038,'rubber',.1)
    # Sand chassis, short dark insert, recessed flanks and narrow top ridge.
    flank([(.178,.059),(.439,.059),(.457,.026),(.441,-.023),(.38,-.032),
           (.312,-.034),(.277,-.012),(.209,-.012),(.178,.012)],.061,'tan',.095)
    flank([(.31,-.026),(.37,-.027),(.376,-.097),(.316,-.109)],.042,'metal',.12)
    flank([(.314,-.1),(.376,-.088),(.38,-.104),(.315,-.116)],.046,'gun')
    flank([(.396,.051),(.728,.051),(.748,.037),(.748,-.009),(.712,-.027),(.4,-.029)],.057,'tan',.12)
    flank([(.191,.054),(.712,.052),(.706,.063),(.195,.067)],.036,'gun')
    # Shallow ribs break up the ridge against the bright ground.
    for i in range(13):
        x=.211+.039*i
        tile(gunpt(x,0,.067-.003*i/12),.009,.033,.002,'steel',hand,
             u=forward,v=cross,cut=0)
    for s in (-1,1):
        def inset(x,y,w,h,col,across=.0299):
            panel([(-w/2,-h/2),(w/2-.006,-h/2),(w/2,h/2),(-w/2+.006,h/2)],
                  gunpt(x,s*across,y),forward*(-s),Z,.0015,col,hand,0)
        inset(.304,.024,.146,.022,'gun',.031)
        inset(.291,.026,.075,.011,'metal',.032)
        inset(.343,-.068,.027,.044,'gun',.022)
        inset(.34,-.068,.008,.041,'steel',.023)
        inset(.4,.014,.028,.043,'bronze',.032)
        inset(.602,-.008,.186,.009,'bronze')
        inset(.192,.024,.034,.019,'metal',.0225)
        inset(.118,.046,.050,.007,'rubber',.028)
        for j in range(5):
            inset(.468+.055*j,.019,.037,.013,'rubber')
    # Long thin forward silhouette, with a separate dark cylindrical tip.
    lathe([(.723,.014),(1.113,.012)],.021,'metal',8,cap=False)
    lathe([(.74,.018),(.82,.017)],.021,'tan',7)
    lathe([(1.075,.015),(1.098,.016),(1.105,.025),(1.119,.026),
           (1.127,.024),(1.297,.024),(1.304,.025),(1.322,.024),(1.327,.018)],
          .021,'gun',8,{0:'metal',2:'steel',5:'metal'})
    face([vertex(gunpt(1.328,.009*cos(k*pi/4),.021+.009*sin(k*pi/4)),hand)
          for k in range(8)],'black')
    # A pair of folded struts seen edge-on below the fore-end.
    flank([(.646,-.025),(.704,-.021),(.688,-.053),(.657,-.056)],.083,'metal')
    for s in (-1,1):
        rod(gunpt(.675,.037*s,-.046),gunpt(.897,.021*s,-.033),.0095,'gun',hand,6,.0075)
        rod(gunpt(.88,.022*s,-.034),gunpt(.907,.021*s,-.032),.012,'rubber',hand,6,.014)
    for x1,z1,x2,z2 in [(.233,-.056,.283,-.056),(.283,-.056,.293,-.018)]:
        rod(gunpt(x1,0,z1),gunpt(x2,0,z2),.005,'gun',hand,5)
    # Oversized, stepped optic with a dark glass recess at each end.
    for x in (.322,.461):
        flank([(x-.025,.062),(x+.025,.062),(x+.014,.085),(x+.014,.117),
               (x-.015,.117),(x-.016,.080)],.045,'metal')
    lathe([(.221,.026),(.225,.033),(.248,.033),(.252,.031),(.282,.031),(.307,.021),
           (.476,.021),(.542,.042),(.612,.042),(.623,.044),(.642,.044)],
          .128,'gun',9,{1:'steel',3:'metal',6:'metal',8:'rubber'})
    for x in (.322,.461):
        lathe([(x-.014,.026),(x+.014,.026)],.128,'rubber',7)
    for x,s,r in [(.219,-1,.021),(.643,1,.037)]:
        face([vertex(gunpt(x,r*cos(k*pi/5),.128+s*r*sin(k*pi/5)),hand)
              for k in range(10)],'lens')
    rod(gunpt(.39,0,.141),gunpt(.39,0,.175),.021,'metal',hand,8,.023)
    rod(gunpt(.39,-.032,.128),gunpt(.39,.032,.128),.018,'gun',hand,8)
    lathe([(.374,.027),(.408,.027)],.128,'metal',8,cap=False)

def select(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj

def build_rig():
    global scale,rig,root,model
    scale=1.30/max(p.z for p in verts)
    root=bpy.data.objects.new('Soldier',None)
    scene.collection.objects.link(root)
    rig=bpy.data.objects.new('Rig',bpy.data.armatures.new('Long Rifle skeleton'))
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
    mesh=bpy.data.meshes.new('Long Rifle skin')
    mesh.from_pydata([p*scale for p in verts],[],faces)
    mesh.update()
    model=bpy.data.objects.new('Long Rifle',mesh)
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
        textile.data[i].value=1 if code in ('cloth','faded','crease','scrim','khaki','straw','scrimshade') else 0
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
            if code=='lens':
                # Cool reflection constrained to the optic glass.
                fac=.52+.85*min(1,max(0,(p.z-1.53)/.068))
            else:
                fac=1
            c=tuple((val*(1-dust)+dst*dust)*occlusion[vi]*fac for val,dst in zip(color,rgb('baa483')))
            base.data[loopidx].color=(*c,1)
            du,dv=detail_uv[i][j]
            detail.data[loopidx].uv=(du,dv)
            pattern.data[loopidx].uv=(.002+du*.996,(motifs[i]+.005+dv*.990)/10)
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
    data=array('f',[1.0])*(w*h*10)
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
    # Radial panel joins and concentric stitching across the brim.
    slot=1
    for center in [.133,.358,.642,.867]:
        sg=1 if center<.5 else -1
        seam([(center,.08),(center+sg*.012,.27),(center+sg*.016,.50),
              (center+sg*.013,.74),(center+sg*.005,.86),(center-sg*.002,1.0)],3.6)
    for yy in [.055,.20,.35,.50,.65,.8,.945]:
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
    # Pulled threads, shadowed folds and frayed ends on the veil.
    slot=7
    for i in range(69):
        u=seed.uniform(.005,.995)
        path([(u,.04),(u+.024,.53),(u,1)],seed.uniform(2,8),seed.uniform(.44,1.1),.84)
    for i in range(30):
        v=seed.uniform(.06,.99)
        path([(0,v),(.46,v-.01),(1,v+.015)],1.7,.68,.84)
    for u in (0,.97):
        path([(u,0),(u+.02,.48),(u+.01,1)],27,.68)
    slot=8
    for radius in [.423,.45]:
        seam([(.5+cos(t*pi/34)*radius,.5+sin(t*pi/34)*radius) for t in range(69)],4)
    for start in [.12,.66]:
        path([(start,.20),(start+.063,.31),(start+.105,.49),(start+.088,.69),
              (start+.12,.85)],14,.78,.64)
    for i in range(100):
        x,y=seed.random(),seed.random()
        dabline((x,y),(x+seed.uniform(.008,.1),y+.009),seed.uniform(1.6,7),.69,.42)
    slot=9
    # Small irregular streaks and sand-polished edge highlights on the prop.
    for i in range(300):
        x,y=seed.random(),seed.random()
        dabline((x,y),(x+seed.uniform(.002,.047),y+.01),seed.uniform(1,5),seed.choice([.33,1.5]),.48)
    for yy in (.09,.91):
        path([(0,yy),(.62,yy),(.98,yy)],6,.7)
        path([(0,yy+.014),(.62,yy+.014),(.98,yy+.014)],3,1.44)
    im=bpy.data.images.new('Workshop stitch patterns',width=w,height=h*10,alpha=False,float_buffer=True)
    im.colorspace_settings.name='Non-Color'
    pixels=array('f',[1])*(len(data)*4)
    pixels[0::4]=data
    pixels[1::4]=data
    pixels[2::4]=data
    im.pixels.foreach_set(pixels)
    im.update()
    return im

def author_shader(mat,img):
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
    img=bpy.data.images.new('Long Rifle • albedo',width=1024,height=1024,alpha=False)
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
    # Map the bind-space points to posed points. Exact sole samples keep
    # the planted foot on the plane even while the heel rolls through a step.
    soles={side:[p-joint('foot.'+side) for p,tag in zip(verts,tags)
                 if tag=='foot.'+side and p.z<.04] for side in ('L','R')}
    # Analytical two-link solves keep both gloves on the long rifle and stance feet planted.
    def affine(start,pos,q):
        return Matrix.Translation(pos)@q.to_matrix().to_4x4()@Matrix.Translation(-start)
    def turn(parent,name,q):
        p=joint(name)
        return parent@affine(p,p,q)
    def arm_transform(start,end,posed_start,posed_end):
        q=(end-start).rotation_difference(posed_end-posed_start)
        return affine(start,posed_start,q)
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
                     (-.028+.011*(-cos(2*w)) if walk else -.024 if firing else .0025*breath)))
            H['hips']=affine(joint('hips'),joint('hips')+shift,quat(Z,3.4*swing if walk else 0 if firing else .4*swing))
            H['spine']=turn(H['hips'],'spine',quat(X,(-3.3 if walk else 5 if firing else 0)-kick*1.4-.6*breath*(not firing)))
            H['chest']=turn(H['spine'],'chest',quat(X,-5 if firing else 0)@quat(Z,-math.degrees(math.atan2(forward.x,-forward.y)) if firing else (-6.2 if walk else .7)*swing)@quat(X,-1.5*kick))
            H['neck']=turn(H['chest'],'neck',quat(Y,-15 if firing else 0)@quat(X,13 if firing else 2.5 if walk else -.2*breath))
            if not firing:
                H['head']=turn(H['neck'],'head',quat(Z,-2*swing if walk else -6+1.35*swing))
            # At rest the stock sits lower and the muzzle points down and slightly across the body.
            if firing:
                gunrot=quat(cross,-3.9*kick)
                displacement=V((.053,-.004+.015*kick,.057+.005*kick))
            else:
                gunrot=quat(Z,22.5+(-2.8*swing if walk else 0))@quat(cross,19+(2.1*cos(w) if walk else .85*breath))
                displacement=V((-.026,-.060+(.009*swing if walk else 0),-.074+(.011*cos(w) if walk else 0)))
            G=H['chest']@affine(butt,butt+displacement,gunrot)
            if firing:
                # Follow the prop with a braced pose. The right eye lines up with
                # the optic at rest, with a little give during the recoil beat.
                anchor=V((-.039,-.133,1.652))
                q=gunrot@quat(Z,math.degrees(math.atan2(forward.x,-forward.y)))@quat(Y,-16)
                target=butt+displacement+gunrot@(gunpt(.127,0,.128)-butt)+Z*(.004*kick)
                H['head']=H['chest']@affine(anchor,target,q)
            for s,side in [(-1,'R'),(1,'L')]:
                up,lo,hand=[key+'.'+side for key in ('upper_arm','forearm','hand')]
                sh,el,wr=joint(up),joint(lo),joint(hand)
                shoulder=H['chest']@sh
                wrist=G@wr
                pole=H['chest']@(el+V((s*.035,.045 if not firing else 0,-.06 if not firing else 0)))
                elbow=solve_two(shoulder,wrist,pole,(el-sh).length,(wr-el).length)
                H[up]=arm_transform(sh,el,shoulder,elbow)
                H[lo]=arm_transform(el,wr,elbow,wrist)
                H[hand]=G
                th,shin,foot=[key+'.'+side for key in ('thigh','shin','foot')]
                h,k,a=joint(th),joint(shin),joint(foot)
                hip=H['hips']@h
                stride=w+(pi if s<0 else 0)
                fly=max(0,sin(stride))
                ankle=a.copy()
                footrot=Quaternion()
                if walk:
                    ankle.y=.004+.187*cos(stride)
                    roll=12*cos(stride)+6*sin(stride)
                    if sin(stride)<0:
                        roll*=max(0,1+2.1*sin(stride))
                    footrot=quat(X,roll)
                    floor_z=-min((footrot@p).z for p in soles[side])
                    ankle.z=floor_z+.064*fly**1.6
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

def ground_material():
    mat=bpy.data.materials.new('Preview sand')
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

def preview_view(bearing=None):
    if bearing is None:
        az=V((-.733,-.680,0)).normalized()
    else:
        az=V((sin(radians(bearing)),-cos(radians(bearing)),0))
    eye=az*cos(radians(50))+Z*sin(radians(50))
    right=Z.cross(eye).normalized()
    up=eye.cross(right).normalized()
    return eye,right,up

def team_coverage(obj,bearing=None):
    deps=bpy.context.evaluated_depsgraph_get()
    eval_obj=obj.evaluated_get(deps)
    mesh=eval_obj.data
    points=[v.co.copy() for v in mesh.vertices]
    polys=[p.vertices[:] for p in mesh.polygons]
    bvh=BVHTree.FromPolygons(points,polys)
    eye,right,up=preview_view(bearing)
    ll=[min(p.dot(k) for p in points) for k in (right,up)]
    ur=[max(p.dot(k) for p in points) for k in (right,up)]
    h=180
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
    small_x=(.864-.422)*width*px+(1-small.scale.x)*(max(ox)+min(ox))/2
    small_y=(.402-.508)*height*px+(1-small.scale.x)*(max(oy)+min(oy))/2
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
    sun.rotation_euler=V((.30,.195,-1.0)).to_track_quat('-Z','Y').to_euler()
    lamp.energy=3.9
    lamp.angle=radians(1.05)
    lamp.color=(1.0,.921,.787)
    world=scene.world or bpy.data.worlds.new('Open desert')
    scene.world=world
    bg=world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.76,.835,.95,1)
    bg.inputs['Strength'].default_value=.39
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
    assert 3000<=tris<=6000 and size<2000000
    assert abs(bounds[0][2])<1e-5 and abs(bounds[1][2]-1.30)<1e-5, bounds
    assert set(mats)=={'Uniform','Gear','Skin','Dark','TeamColor'}
    assert len(doc['skins'])==1 and len(arm.data.bones)==17 and len(sc.objects)==3
    assert arm.parent.name=='Soldier' and obj.parent==arm
    assert arm.name=='Rig' and arm.parent.type=='EMPTY' and obj.name=='Long Rifle'
    assert arm.parent.parent is None and len(doc['animations'])==3
    assert len(doc['meshes'])==1 and len(doc['meshes'][0]['primitives'])==5
    assert all(.7<=m['pbrMetallicRoughness']['roughnessFactor']<=.9 for m in doc['materials'])
    # The glove lies between the extreme ends of the prop. Its vertex group
    # gives an exact axial length, even in the rotated, low-ready idle pose.
    def transform(bone_name):
        b=arm.pose.bones[bone_name]
        return b.matrix@b.bone.matrix_local.inverted()
    hand_pose=transform('hand.R')
    idle_axis=(hand_pose.to_3x3()@forward).normalized()
    assert idle_axis.dot(-Y)>.60 and idle_axis.z<-.20
    hand_index=obj.vertex_groups['hand.R'].index
    right_hand={v.index for v in obj.data.vertices if any(g.group==hand_index and g.weight>.99 for g in v.groups)}
    axial=[pts[i].dot(idle_axis) for i in right_hand]
    length=max(axial)-min(axial)
    assert abs(length-.95)<.01
    # Include the hand region, leaving out the projecting front of the rifle.
    non_prop=[pt.x for i,pt in enumerate(pts)
              if i not in right_hand or pt.dot(idle_axis)-min(axial)<.25]
    width=max(non_prop)-min(non_prop)
    assert width<=.5
    print('Idle body width',round(width,6),'axial prop length',round(length,6),'tiles')
    assert 'cameras' not in doc and 'lights' not in doc
    assert len(obj.data.uv_layers)==1
    images=doc.get('images',[])
    if images:
        assert len(images)==1 and images[0]['mimeType']=='image/jpeg'
        assert all(doc['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]['source']==0
                   for m in doc['materials'])
        im=next(im for im in bpy.data.images if im.type=='IMAGE' and im.size[0]==1024)
        assert tuple(im.size)==(1024,1024)
    def values(accessor):
        a=doc['accessors'][accessor]
        v=doc['bufferViews'][a['bufferView']]
        k={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
        pos=v.get('byteOffset',0)+a.get('byteOffset',0)
        return [struct.unpack_from('<'+'f'*k,blob,pos+i*v.get('byteStride',4*k)) for i in range(a['count'])]
    for clip in doc['animations']:
        name=clip['name']
        n={'idle':48,'walk':24,'fire':12}[name]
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
    samples=[team_coverage(obj,a) for a in range(0,360,15)]
    print('TeamColor coverage range over 24 headings at 50 degrees',round(min(samples),2),round(max(samples),2))
    assert min(samples)>=12 and max(samples)<=18
    tm=next(m for m in doc['materials'] if m['name']=='TeamColor')
    tint=tm['pbrMetallicRoughness']['baseColorFactor'][:3]
    assert max(abs(a-b) for a,b in zip(tint,rgb('9a9a9a')))<1e-5
    assert not obj.data.shape_keys and not any(p.constraints for p in arm.pose.bones)
    assert max(abs(v) for v in arm.parent.matrix_world.translation)<1e-7
    arm.animation_data.action=act['fire']
    sc.frame_set(0)
    direction=transform('hand.R').to_3x3()@forward
    assert direction.normalized().dot(-Y)>.9999
    # Check the two independent skin transforms at the point of alignment.
    scale=arm.data.bones['head'].head_local.z/1.563
    eye=transform('head')@(V((-.039,-.133,1.652))*scale)
    optic=transform('hand.R')@(gunpt(.221,0,.128)*scale)
    assert (optic-eye).cross(direction).length<.001 and (optic-eye).dot(direction)>0
    sc.frame_set(2)
    assert (transform('hand.R').to_3x3()@forward).z>.10
    arm.animation_data.action=act['walk']
    ground=[]
    for f in range(25):
        sc.frame_set(f)
        mesh=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        ground.append(min(v.co.z for v in mesh.vertices))
    assert max(map(abs,ground))<.0001,ground
    print('Walk ground contact verified across all 25 samples')
    arm.animation_data.action=act['idle']
    sc.frame_set(0)
    if write_notes:
        bmin,bmax=[', '.join(f'{v if abs(v)>=.0000005 else 0:.6f}' for v in row) for row in bounds]
        names=', '.join('`'+n+'`' for n in arm.data.bones.keys())
        notes=f"""# USA Long Rifle

This soldier shares the USA Rifleman’s fatigues, face and skeleton. A soft field hat and short strips of sand-coloured cloth break up the shoulder line. A light web harness carries three pouches and leaves the back open. The long tan rifle has a dark scope and suppressor, a stepped stock and a folded bipod.

## Verified export

| Property | Imported result |
| --- | --- |
| File | `soldier.glb` · {size:,} bytes |
| Triangles | {tris:,} across five material primitives |
| Standing height | {bounds[1][2]-bounds[0][2]:.6f} tiles, first pose of `idle` |
| Body width in idle | {width:.4f} tiles without the rifle |
| Rifle length | {length:.4f} tiles along its axis |
| Idle bounds in Blender XYZ | Min ({bmin}), max ({bmax}) |
| Hierarchy | `Soldier` (ground-level empty) → `Rig` (armature) → `Long Rifle` (skinned mesh) |
| Orientation | Blender −Y forward, glTF +Z forward and +Y up |
| Texture | {'One shared 1024 × 1024 baked base-colour JPEG, embedded in the GLB. One UV set.' if images else 'Flat PBR fallback. The base-colour bake failed.'} |
| Materials | {', '.join('`'+m+'`' for m in mats)} |
| Team colour | Crown, top of brim and two sleeve patches. {coverage:.1f}% of the visible area in the preview and {min(samples):.1f}–{max(samples):.1f}% across 24 headings at 50° elevation. |

The game can replace the neutral `#9A9A9A` tint on `TeamColor`. The shared atlas retains the fabric shading and wear.

The 17 deform bones are {names}. The rifle is weighted to `hand.R`. Both gloves move with it throughout all three clips.

## Animation

| Rig action | Duration at 24 fps | Sample range | Motion |
| --- | ---: | ---: | --- |
| `idle` | 48 frames · 2.0 s | 0–48 | Low ready, soft breathing and lateral weight shift |
| `walk` | 24 frames · 1.0 s | 0–24 | One left and one right step in place |
| `fire` | 12 frames · 0.5 s | 0–12 | Shoulder-level aim, quick kick and recovery |

Each clip repeats its initial pose at the end. The duration counts frame intervals. Only the bones animate. The import check verifies the loop endpoints, ground contact throughout the walk and level aim at the start of `fire`.

## Build and inspection

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` from this folder. The script creates the mesh, bakes its atlas, animates and exports the GLB, then renders the 50° orthographic study with a 60-pixel companion. A fresh Blender process imports the binary, checks the results and regenerates these notes. To repeat just the import audit, append `-- --verify` to the command.

## Limitations

{'All four deliverables were produced. Roughness uses a constant per material from 0.76 to 0.87. The veil follows the shoulder and chest bones without cloth simulation.' if images else 'The requested baked texture could not be produced.'}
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
    render_preview(model)
    import subprocess
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(Path(__file__).resolve()),'--','--verify'],check=True,cwd=HERE)

if __name__=='__main__':
    if '--verify' in sys.argv:
        validate(True)
    else:
        build()
