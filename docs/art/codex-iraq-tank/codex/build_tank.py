"""Build the original 2041 Iraqi medium tank. Run with Blender in background mode."""
import json
import math
import random
import struct
import sys
from pathlib import Path

import bpy
from mathutils import Vector

OUT = Path(__file__).resolve().parent
MODEL = OUT / "tank.glb"
SEED = 2041
TAU = math.tau
V = Vector
rng = random.Random(SEED)
NAMES = ["Paint", "TeamColor", "Metal", "Dark", "Canvas", "Glass"]
P, T, M, D, C, G = range(6)
SAND = "B6A17C"
TOP = "C1AF8D"
KIT = "AB9978"
GREY = "989791"
DUST = "867961"
STEEL = "514D43"
IRON = "484740"
RUBBER = "48463F"
CAGE = "6B6150"
STRAP = "71694F"
OLIVE = "67674F"

def linear(c):
    c = c / 255
    return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4

def rgb(s):
    return tuple(linear(int(s[i:i+2], 16)) for i in (0,2,4))

def style(mat, color, edge=0., panel=0., oil=0.):
    return mat, color, edge, panel, oil

def tint(s, f):
    return ''.join(f'{min(255,round(int(s[i:i+2],16)*f)):02x}' for i in (0,2,4))

class Part:
    def __init__(self, name, pivot):
        self.name, self.pivot = name, V(pivot)
        self.vertices, self.faces, self.styles, self.smooth = [], [], [], []
        self.chunks=[]
    def add(self, verts, faces, paints, smooth=None):
        start = len(self.vertices)
        self.chunks.append((len(self.faces),len(faces),start,len(verts)))
        self.vertices.extend(tuple(V(v)-self.pivot) for v in verts)
        self.faces.extend(tuple(i+start for i in f) for f in faces)
        self.styles.extend(paints)
        self.smooth.extend(smooth or [False]*len(faces))
    def remove_buried_faces(self):
        # Convex containment is conservative. A whole face must lie strictly inside another solid.
        def bounds(pts):
            return tuple(min(p[k] for p in pts) for k in range(3)),tuple(max(p[k] for p in pts) for k in range(3))
        solids=[]
        for fi,nf,vs,nv in self.chunks:
            if nf<4: continue
            pts=[V(v) for v in self.vertices[vs:vs+nv]]
            lo,hi=bounds(pts)
            if max(hi[k]-lo[k] for k in range(3))<.032: continue
            planes=[]
            for face in self.faces[fi:fi+nf]:
                a,b,c=[V(self.vertices[i]) for i in face[:3]]
                normal=(b-a).cross(c-a)
                if normal.length<1e-9: continue
                normal.normalize()
                d=normal.dot(a)
                if any(normal.dot(v)-d>.00003 for v in pts): break
                planes.append((normal,d))
            else:
                # Accept only closed components, including both end caps.
                edges={}
                for face in self.faces[fi:fi+nf]:
                    for a,b in zip(face,face[1:]+face[:1]):
                        edge=tuple(sorted((a,b)))
                        edges[edge]=edges.get(edge,0)+1
                if all(value==2 for value in edges.values()):
                    solids.append((fi,lo,hi,planes))
        keep=[True]*len(self.faces)
        for fi,nf,vs,nv in self.chunks:
            lo,hi=bounds(self.vertices[vs:vs+nv])
            nearby=[(low,high,planes) for identifier,low,high,planes in solids if identifier!=fi
                    and all(hi[k]>low[k]-.0003 and lo[k]<high[k]+.0003 for k in range(3))]
            if not nearby: continue
            for i in range(fi,fi+nf):
                points=[V(self.vertices[v]) for v in self.faces[i]]
                direction=(points[1]-points[0]).cross(points[2]-points[0]).normalized()
                center=sum(points,V((0,0,0)))/len(points)
                points=[v.lerp(center,.00005)+direction*.00016 for v in points]
                for low,high,planes in nearby:
                    if all(low[k]-.00001<p[k]<high[k]+.00001 for p in points for k in range(3)) and all(
                            n.dot(p)<d+.000002 for n,d in planes for p in points):
                        keep[i]=False
                        break
        self.faces=[f for f,k in zip(self.faces,keep) if k]
        self.styles=[s for s,k in zip(self.styles,keep) if k]
        self.smooth=[s for s,k in zip(self.smooth,keep) if k]

    def object(self, materials):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()
        ob = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(ob)
        ob.location = self.pivot
        for mat in materials:
            mesh.materials.append(mat)
        swatch = mesh.color_attributes.new(name="FieldPaint", type='FLOAT_COLOR', domain='CORNER')
        marks = mesh.color_attributes.new(name="SurfaceFinish", type='FLOAT_COLOR', domain='CORNER')
        uv = mesh.uv_layers.new(name="Workshop")
        swatch=mesh.color_attributes["FieldPaint"]
        marks=mesh.color_attributes["SurfaceFinish"]
        for poly, info, smooth in zip(mesh.polygons, self.styles, self.smooth):
            mat, color, edge, panel, oil = info
            poly.material_index, poly.use_smooth = mat, smooth
            col = (*rgb(color), 1)
            loops, n = poly.loop_indices, len(poly.loop_indices)
            coords = [(0,0),(1,0),(1,1),(0,1)] if n==4 else [
                (.5+.5*math.cos(i*TAU/n), .5+.5*math.sin(i*TAU/n)) for i in range(n)]
            for li, co in zip(loops, coords):
                swatch.data[li].color = col
                marks.data[li].color = (edge,panel,oil,1)
                uv.data[li].uv = co
        mesh.set_sharp_from_angle(angle=math.radians(46))
        return ob

hull = Part("Hull",(0,0,0))
track = Part("Tracks",(0,0,0))
TY, TZ = -.165, .38
turret = Part("Turret",(0,TY,TZ))
GUN_Y, GUN_Z = -.568,.493
gun = Part("Gun",(0,GUN_Y,GUN_Z))

def polyarea(p):
    return sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(p,p[1:]+p[:1]))

def loft(part, rings, mat, color, sidecolors=None, caps=None, edgerows=(), panelrows=(), smooth=False, oil=0):
    rings = [list(r) for r in rings]
    if polyarea(rings[0])<0:
        rings = [list(reversed(r)) for r in rings]
    n, rows = len(rings[0]), len(rings)
    faces = [tuple(reversed(range(n)))]
    paints = [style(mat, color)]
    smoothing = [False]
    for j in range(rows-1):
        for i in range(n):
            a, b = j*n+i, j*n+(i+1)%n
            faces.append((a,b,b+n,a+n))
            paints.append(style(mat,sidecolors[j] if sidecolors else color, float(j in edgerows),float(j in panelrows),oil))
            smoothing.append(smooth)
    faces.append(tuple((rows-1)*n+i for i in range(n)))
    paints.append(caps or style(mat,color,oil=oil))
    part.add(sum(rings,[]),faces,paints,smoothing+[False])

def plan(x,y,w,l,cut=0):
    a,b=w/2,l/2
    cut=min(cut,a*.65,b*.65)
    pts = [(-a,-b),(a,-b),(a,b),(-a,b)] if not cut else [
        (-a+cut,-b),(a-cut,-b),(a,-b+cut),(a,b-cut),
        (a-cut,b),(-a+cut,b),(-a,b-cut),(-a,-b+cut)]
    return [(x+i,y+j) for i,j in pts]

def flatrow(points,z):
    return [(x,y,z(x,y) if callable(z) else z) for x,y in points]

def slab(part, points, low, high, mat=P, color=SAND, cap=None, edge=False, panel=0,oil=0):
    loft(part,[flatrow(points,low),flatrow(points,high)], mat,color,
         caps=style(mat,cap or color,0,panel,oil), edgerows=(0,) if edge else (),oil=oil)

def box(part,pos,size,mat=P,color=SAND,cut=0,cap=None,edge=False,panel=0,oil=0):
    x,y,z=pos
    w,l,h=size
    slab(part,plan(x,y,w,l,cut),z-h/2,z+h/2,mat,color,cap,edge,panel,oil)

def solid(part, corners, mat, color, end=None, omit=()):
    # Two convex cross-sections in any orientation. Correct outward winding per face.
    n=len(corners)//2
    faces=[tuple(range(n-1,-1,-1)),tuple(range(n,n*2))]
    faces += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    verts=list(map(V,corners))
    center=sum(verts,V((0,0,0)))/len(verts)
    for i,face in enumerate(faces):
        a,b,c=[verts[j] for j in face[:3]]
        if (b-a).cross(c-a).dot(sum((verts[j] for j in face),V((0,0,0)))/len(face)-center)<0:
            faces[i]=face[::-1]
    paints=[style(mat,color)]*len(faces)
    if end: paints[1]=end
    part.add(verts,[f for i,f in enumerate(faces) if i not in omit],
             [p for i,p in enumerate(paints) if i not in omit])

def beam(part,start,end,w,h,mat=M,color=STEEL):
    a,b=V(start),V(end)
    d=(b-a).normalized()
    ref=V((0,0,1)) if abs(d.z)<.93 else V((0,1,0))
    u=d.cross(ref).normalized()*w/2
    v=d.cross(u).normalized()*h/2
    solid(part,[p+i*u+j*v for p in (a,b) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))],mat,color)

def lathe(part, start, axis, profile, mat, color, n=16, phase=0, smooth=True, caps=True):
    """Profile entries are axial distance, radius and optionally an outgoing material and swatch."""
    a,d=V(start),V(axis).normalized()
    u=V((0,0,1)).cross(d)
    if u.length<.001: u=V((1,0,0))
    u.normalize()
    v=d.cross(u)
    verts=[]
    for t,r,*_ in profile:
        for i in range(n):
            ang=phase+TAU*i/n
            verts.append(a+d*t+r*(math.cos(ang)*u+math.sin(ang)*v))
    faces=[tuple(reversed(range(n)))]
    paints=[style(mat,color)]
    flags=[False]
    for j,row in enumerate(profile[:-1]):
        m,c=row[2:] if len(row)>2 else (mat,color)
        for i in range(n):
            a0,b0=j*n+i,j*n+(i+1)%n
            faces.append((a0,b0,b0+n,a0+n))
            paints.append(style(m,c))
            flags.append(smooth and abs(profile[j+1][0]-row[0])>.00005)
    faces.append(tuple(range(len(verts)-n,len(verts))))
    paints.append(style(*(profile[-1][2:] if len(profile[-1])>2 else (mat,color))))
    flags.append(False)
    idx=slice(None) if caps else slice(1,-1)
    part.add(verts,faces[idx],paints[idx],flags[idx])

def cyl(part,a,b,r,mat=M,color=STEEL,n=10,r2=None):
    d=V(b)-V(a)
    lathe(part,a,d,[(0,r),(d.length,r if r2 is None else r2)],mat,color,n)

def stud(part,pos,normal=(0,0,1),r=.009,col=None):
    a,d=V(pos),V(normal).normalized()
    u=d.orthogonal().normalized()
    v=d.cross(u)
    # A low-relief hex fastener with a raised crown. Its underside is buried in the panel.
    verts=[a+.0006*d+r*(math.cos(i*TAU/6)*u+math.sin(i*TAU/6)*v) for i in range(6)]
    verts.append(a+d*r*.36)
    part.add(verts,[(i,(i+1)%6,6) for i in range(6)],[style(M,col or "766E5C")]*6)

def rail(part, points, width=.009, mat=M, color=CAGE, n=6):
    pts=list(map(V,points))
    # Continuous bent tube with one cross-section at each bend.
    verts=[]
    last=None
    for i,p in enumerate(pts):
        d=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        u=d.orthogonal().normalized() if last is None else (last-d*d.dot(last)).normalized()
        v=d.cross(u)
        last=u
        verts.extend(p+width*.5*(math.cos(j*TAU/n)*u+math.sin(j*TAU/n)*v) for j in range(n))
    faces=[(k*n+j,k*n+(j+1)%n,(k+1)*n+(j+1)%n,(k+1)*n+j) for k in range(len(pts)-1) for j in range(n)]
    part.add(verts,faces,[style(mat,color)]*len(faces),[True]*len(faces))

def tracks():
    # Envelope of four end rollers in the longitudinal section.
    circles=[(-.721,.134,.129),(.700,.134,.129),(-.902,.187,.095),(.887,.192,.102)]
    pts=sorted((y+r*math.cos(TAU*i/32),z+r*math.sin(TAU*i/32)) for y,z,r in circles for i in range(32))
    def chain(pts):
        out=[]
        for p in pts:
            while len(out)>=2:
                a,b=out[-2:]
                if (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])>0: break
                out.pop()
            out.append(p)
        return out
    outline=chain(pts)[:-1]+chain(pts[::-1])[:-1]
    seq=[(V(p),V(q)) for p,q in zip(outline,outline[1:]+outline[:1])]
    path=sum((b-a).length for a,b in seq)
    for s in (-1,1):
        x=s*.493
        # Continuous dark belt below individual, spaced tread castings.
        for a,b in seq:
            d=(b-a).normalized()
            norm=V((d.y,-d.x))
            p=[(a,b),(a-norm*.016,b-norm*.016)]
            verts=[(xx,v.x,v.y) for xx in (x-.089,x+.089) for v in (p[0][0],p[0][1],p[1][1],p[1][0])]
            solid(track,verts,D,"47463F",omit=(3,4,5))
        for i in range(57):
            rest=(i+.5)*path/57
            for a,b in seq:
                if rest <= (b-a).length+1e-8: break
                rest-=(b-a).length
            d=(b-a).normalized()
            norm=V((d.y,-d.x))
            center=a+rest*d
            def shoe(xlo,xhi,p0,p1,z0,z1,color):
                points=[(xx,*(center+d*t+norm*k)) for xx in (xlo,xhi)
                        for t,k in ((p0,z0),(p1,z0),(p1,z1),(p0,z1))]
                solid(track,points,M,color,omit=(2,) if z0<0 else (0,1,2))
            pitch=path/57
            shoe(x-.095,x+.095,-.43*pitch,.43*pitch,-.004,.002,
                 rng.choice(["786F5E","706958","746B5B"]))
            if norm.y<.96 or center.y<.281:
                shoe(x-.087,x+.087,-.006,.005,.002,.005,"847A67")
        for j,y in enumerate([-.715,-.435,-.155,.125,.405,.685]):
            z=.137
            # Recessed stamped road wheel, rubber rim and raised hub cover.
            lathe(track,(s*.424,y,z),(s,0,0),[
                (0,.118,D,RUBBER),(.117,.127,D,"58544A"),
                (.127,.118,M,"827862"),(.118,.093,P,"8C8069"),
                (.122,.062,P,"9D8D71"),(.143,.041,P,"AA9A7D")
                ],D,RUBBER,16)
            for k in range(6):
                a=k*TAU/6
                stud(track,(s*.547,y+.066*math.cos(a),z+.066*math.sin(a)),(s,0,0),.007,"6C6455")
        for rear,y,z,r in ((False,-.902,.187,.085),(True,.887,.192,.094)):
            lathe(track,(s*.425,y,z),(s,0,0),[
                (0,r*.87),(.019,r,M,DUST),(.104,r,M,"8B8069"),
                (.115,r*.88,P,DUST),(.107,r*.71,M,STEEL),(.125,r*.46,P,DUST),
                (.132,r*.31,P,"AB9879")],M,STEEL,14)
            if rear:
                for k in range(12):
                    ang=k*TAU/12
                    d=V((0,math.cos(ang),math.sin(ang)))
                    p=V((x,y,z))+d*.089
                    beam(track,p-d*.004,p+d*.012,.115,.018,M,"786F5F")
            for k in range(6):
                ang=TAU*k/6
                stud(track,(s*.535,y+.058*math.cos(ang),z+.058*math.sin(ang)),(s,0,0),.007)

def main_hull():
    bottom=[(-.32,-.89),(.32,-.89),(.43,-.70),(.43,.84),(.36,.98),(-.36,.98),(-.43,.84),(-.43,-.70)]
    waist=[(-.432,-1.054),(.432,-1.054),(.51,-.92),(.51,.93),(.444,1.047),(-.444,1.047),(-.51,.93),(-.51,-.92)]
    deck=[(-.435,-.70),(.435,-.70),(.502,-.64),(.502,.93),(.444,1.028),(-.444,1.028),(-.502,.93),(-.502,-.64)]
    loft(hull,[flatrow(bottom,.112),flatrow(waist,.264),flatrow(deck,.371)],P,SAND,["948267",SAND],style(P,TOP))
    def slope(y): return .264+(y+1.054)*(.107/.354)
    for s in (-1,1):
        pts=[(s*x,y) for x,y in ((.017,-1.021),(.405,-1.021),(.449,-.966),(.445,-.733),(.402,-.712),(.017,-.712))]
        slab(hull,pts,lambda x,y:slope(y)+.001,lambda x,y:slope(y)+.018,P,KIT,"B19E7C",True)
        # A matched pair of replaceable leading-edge strips continues the skirt kit across the nose.
        edge_plate=[(s*x,y) for x,y in ((.027,-1.016),(.398,-1.016),(.427,-.983),
                                        (.421,-.960),(.027,-.960))]
        slab(hull,edge_plate,lambda x,y:slope(y)+.018,lambda x,y:slope(y)+.024,
             T,"93928B",GREY,True)
        for y in (-.979,-.752):
            for x in (.053,.388):
                stud(hull,(s*x,y,slope(y)+(.025 if y<-.9 else .019)),(0,-.29,.96),.009)
        # Mudguards with a clipped nose that slopes down toward the idler.
        guard=[(s*x,y) for x,y in ((.43,-1.014),(.563,-1.014),(.599,-.963),(.599,.95),(.565,1.025),(.43,1.025))]
        def fender(x,y): return .323+min(0,y+.845)*.32
        slab(hull,guard,lambda x,y:fender(x,y)-.016,fender,P,"A49274",SAND)
        # Segmented side skirts, dark separation gaps and overlapping fasteners.
        for j,(y0,y1) in enumerate(((-.951,-.647),(-.638,-.307),(-.299,.033),(.041,.375))):
            low=.184 if j==0 else (.161 if j==1 else .153)
            ends=[(y0+.022,low),(y1-.016,low),(y1,low+.026),(y1,.307),(y0,.309),(y0,low+.034)]
            pts=[(s*(xx+(.307-z)*.035),y,z) for xx in (.588,.610) for y,z in ends]
            solid(hull,pts,T,GREY)
            face=[(s*(.613+max(0,.217-z)*.05),y,z) for y,z in
                  ((y0+.018,low+.017),(y1-.015,low+.017),(y1-.015,.274),(y0+.018,.274))]
            plate=[(x-s*.006,y,z) for x,y,z in face]+face
            solid(hull,plate,T,("95958F" if j%2==0 else "9B9A94"),style(T,GREY,0,1))
            for y in (y0+.041,y1-.042):
                stud(hull,(s*.615,y,.282),(s,0,0),.009)
            # Sloping cap, visible from the RTS camera.
            corners=[(s*x,y,z) for y in (y0+.005,y1-.005) for x,z in ((.498,.329),(.608,.305),(.608,.32),(.498,.344))]
            solid(hull,corners,T,GREY)
            for y in (y0+.048,y1-.048):
                box(hull,(s*.54,y,.338),(.047,.022,.014),P,KIT,.004)
        # Front lamp castings, dark inset lenses, and bent tubular brush guards.
        lx=s*.485
        box(hull,(lx,-.80,.356),(.099,.091,.066),P,SAND,.011)
        box(hull,(lx,-.848,.357),(.081,.012,.043),D,IRON,.004)
        for k in (-1,1):
            cyl(hull,(lx+k*.019,-.855,.357),(lx+k*.019,-.861,.357),.014,G,"B5AF8F",12)
        for xx in (lx-.057,lx+.057):
            rail(hull,[(xx,-.867,.314),(xx,-.874,.391),(xx,-.85,.401),(xx,-.762,.394),(xx,-.748,.327)],.007,P,KIT)
        beam(hull,(lx-.058,-.873,.389),(lx+.058,-.873,.389),.006,.006,P,KIT)
        # Forged tow eye on the nose.
        box(hull,(s*.322,-1.032,.251),(.076,.033,.049),P,"9B886C",.007)
        rail(hull,[(s*.30,-1.04,.254),(s*.298,-1.073,.234),(s*.307,-1.084,.222),
                   (s*.334,-1.084,.222),(s*.346,-1.074,.235),(s*.346,-1.04,.252)],.017,M,"665C4D",8)
    # Driver's cast hood, hatch, hinges and armoured periscope.
    hood=plan(-.186,-.665,.25,.188,.044)
    loft(hull,[flatrow(hood,.345),flatrow(hood,.369),flatrow(plan(-.186,-.65,.209,.156,.035),.396)],P,SAND,caps=style(P,TOP))
    box(hull,(-.186,-.649,.400),(.174,.103,.009),P,"B8A785",.026)
    box(hull,(-.186,-.709,.410),(.109,.034,.025),P,KIT,.005)
    box(hull,(-.186,-.727,.409),(.081,.005,.012),G,"384849")
    for x in (-.252,-.121):
        cyl(hull,(x-.016,-.59,.40),(x+.016,-.59,.40),.008,M,DUST)
    # Modular engine access covers and two separate banks of louvres.
    box(hull,(0,.716,.377),(.847,.535,.017),M,"756A56",.023)
    for j,(x,w) in enumerate(((-.224,.368),(.193,.418))):
        box(hull,(x,.718,.389),(w,.505,.023),P,KIT,.013,oil=.75)
        box(hull,(x,.70,.403),(w-.048,.309,.012),D,"3F403A",.009,oil=.75)
        for k in range(13):
            y=.552+k*.0244
            corners=[(xx,y+dy,z) for xx in (x-w/2+.029,x+w/2-.029)
                     for dy,z in ((0,.403),(.013,.404),(.011,.419),(-.001,.413))]
            solid(hull,corners,P,"A69779" if k%4 else "A09279")
        for xx in (x-w/2+.055,x+w/2-.055):
            beam(hull,(xx,.544,.419),(xx,.854,.419),.006,.006,M,"847961")
        for yy in (.493,.914):
            for xx in (x-w/2+.028,x+w/2-.028):
                stud(hull,(xx,yy,.403),r=.008)
    # Fuel filler, pipes and back plate service fittings.
    for x in (-.265,.26):
        lathe(hull,(x,.928,.401),(0,0,1),[(0,.052),(.009,.052),(.014,.042)],P,"A19173",16)
        box(hull,(x,.924,.416),(.038,.009,.008),M,DUST)
    for s in (-1,1):
        box(hull,(s*.327,1.035,.299),(.092,.029,.055),P,KIT,.007)
        box(hull,(s*.327,1.052,.30),(.067,.008,.023),D,"584B3D")
    box(hull,(0,1.048,.244),(.38,.016,.077),D,IRON,.007)
    for i in range(4):
        box(hull,(0,1.059,.218+i*.018),(.363,.017,.008),M,"756B59")

def cage_line(part,start,end,out,z0,z1,rows,posts,shade=CAGE,flare=.027,end_offsets=None):
    # Raked square-section rails expose the air gaps even at a steep camera angle.
    a,b=V((*start,0)),V((*end,0))
    off=V((*out,0))
    da,db=(V((*d,0)) for d in end_offsets) if end_offsets else (off*flare,off*flare)
    for i in range(rows):
        f=i/(rows-1)
        high=V((0,0,z0+f*(z1-z0)))
        first=len(part.styles)
        beam(part,a+da*f+high,b+db*f+high,.012,.010 if i not in (0,rows-1) else .013,
             M,rng.choice([shade,shade,"716450","655B4C"]))
        for j in range(first,len(part.styles)):
            part.styles[j]=(*part.styles[j][:4],.8)
    for i in range(posts):
        f=i/(posts-1)
        c=a.lerp(b,f)-off*.005
        beam(part,c+V((0,0,z0-.004)),c+da.lerp(db,f)+V((0,0,z1+.005)),.013,.014,M,"786D57")

def rear_cages():
    for s in (-1,1):
        cage_line(hull,(s*.608,.392),(s*.608,1.014),(s,0),.164,.385,6,4,end_offsets=((s*.046,0),(s*.046,.017)))
        for y in (.42,.703,.993):
            beam(hull,(s*.528,y,.247),(s*.620,y,.235),.025,.019,M,DUST)
            beam(hull,(s*.57,y,.326),(s*.648,y,.369),.015,.012,P,KIT)
        cage_line(hull,(s*.608,1.014),(s*.505,1.092),(s*.55,.7),.164,.385,6,2,end_offsets=((s*.046,.017),(s*.012,.028)))
    cage_line(hull,(-.505,1.092),(.505,1.092),(0,1),.164,.385,6,5,end_offsets=((- .012,.028),(.012,.028)))
    for x in (-.45,0,.45):
        beam(hull,(x,1.016,.248),(x,1.104,.233),.023,.019,M,DUST)
        beam(hull,(x,1.004,.35),(x,1.117,.378),.017,.014,P,KIT)

def hull_stowage():
    # Pressed steel jerrycans in a dedicated side rack.
    x=-.503
    box(hull,(x,.686,.339),(.146,.523,.02),M,DUST,.008)
    for i in range(4):
        y=.493+i*.127
        lip=plan(x,y,.107,.101,.012)
        loft(hull,[flatrow(lip,.35),flatrow(lip,.472),flatrow(plan(x,y,.084,.076,.012),.496)],P,
             OLIVE,sidecolors=[OLIVE,"71715A"],caps=style(P,"78765D"))
        for xx in (x-.055,x+.055):
            for a,b in (((xx,y-.034,.371),(xx,y,.405)),((xx,y+.034,.371),(xx,y,.405)),
                        ((xx,y,.405),(xx,y-.033,.452)),((xx,y,.405),(xx,y+.033,.452))):
                beam(hull,a,b,.005,.004,P,"77765B")
        for xx in (x-.018,x+.013):
            rail(hull,[(xx,y-.028,.493),(xx,y-.019,.514),(xx,y+.024,.514),(xx,y+.03,.489)],.009,P,OLIVE)
        cyl(hull,(x+.028,y-.024,.49),(x+.028,y-.024,.50),.013,M,"595A48",8)
    for xx in (x-.067,x+.067):
        box(hull,(xx,.68,.404),(.012,.524,.016),M,"80765C")
        for y in (.433,.924):
            box(hull,(xx,y,.381),(.013,.014,.089),M,DUST)
    for i,(y,l) in enumerate(((.542,.242),(.814,.269))):
        x=.499
        box(hull,(x,y,.373),(.172,l,.097),P,"9B8D70",.015)
        box(hull,(x,y,.421),(.178,l+.007,.013),M,"80745F",.014)
        box(hull,(x,y,.431),(.178,l+.009,.018),P,KIT,.016,cap="B5A382")
        for yy in (y-l*.29,y+l*.29):
            box(hull,(x+.09,yy,.41),(.009,.016,.037),M,"685F50")
        rail(hull,[(x-.026,y,.443),(x-.02,y,.454),(x+.02,y,.454),(x+.026,y,.443)],.005,M,DUST)

def cast_turret():
    lathe(turret,(0,TY,.366),(0,0,1),[(0,.303),(.015,.325,M,"686351"),(.025,.326,P,KIT),(.036,.31)],M,DUST,40)
    rings=[]
    for z,rx,ry,shift in ((.389,.314,.359,-.007),(.404,.371,.413,0),(.44,.399,.435,0),
                           (.474,.394,.424,.006),(.512,.364,.398,.014),(.551,.316,.343,.019),
                           (.587,.253,.28,.024),(.61,.176,.197,.027),(.618,.105,.123,.026)):
        ring=[]
        for i in range(32):
            a=TAU*i/32
            k=1+.009*math.cos(a*3+.3)+.004*math.sin(a*5)
            ring.append((rx*math.cos(a)*k,TY+shift+ry*math.sin(a)*k,z+.0018*math.sin(a*4+.3)))
        rings.append(ring)
    loft(turret,rings,P,SAND,["98866C","A69374","AC9979","B2A07E","B9A684","BEAC8A","C1AF8E","C2B191"],style(P,TOP),smooth=True)
    # A narrow cast joint circling the lower rear of the dome.
    line=[(.391*math.cos(a),TY+.421*math.sin(a)+.003,.448+.002*math.cos(a*5))
          for a in [i*math.pi/24 for i in range(25)]]
    rail(turret,line,.007,P,"938367",5)
    for s in (-1,1):
        # Replaceable cheek modules. The rising inner lip leaves a crescent of exposed casting.
        xy=[(.114,-.457),(.188,-.463),(.403,-.306),(.42,-.155),(.326,-.104),(.244,-.248),(.121,-.331)]
        foot=[(s*x,TY+y) for x,y in xy]
        def crown(x,y): return .578-(abs(x)-.12)*.172+(y-TY+.33)*.027
        slab(turret,foot,lambda x,y:crown(x,y)-.119,lambda x,y:crown(x,y)-.091,M,"5E584A")
        # A thin bedding flange projects past the lower edge of the armour.
        center=V((s*.277,TY-.286))
        flange=[tuple(center+(V(p)-center)*1.035) for p in foot]
        slab(turret,flange,lambda x,y:crown(x,y)-.09,lambda x,y:crown(x,y)-.077,P,"93846A")
        inset=[tuple(center+(V(p)-center)*.966) for p in foot]
        loft(turret,[flatrow(foot,lambda x,y:crown(x,y)-.076),
              flatrow(foot,lambda x,y:crown(x,y)-.0055),flatrow(inset,crown)],T,GREY,
              ["8D8D86","A29F94"],style(T,GREY,.67),edgerows=(1,))
        for x,y in ((.143,-.428),(.194,-.421),(.366,-.30),(.389,-.182),(.33,-.143),(.258,-.256),(.154,-.328)):
            stud(turret,(s*x,TY+y,crown(s*x,TY+y)+.0001),(s*.17,-.027,.985),.009,"746F5F")
        # Side panels stand clear of the dome on two large attachment blocks.
        for y in (-.071,.165):
            box(turret,(s*.356,TY+y,.46),(.112,.066,.065),M,"6F6757",.008)
        for y0,y1 in ((-.148,.038),(.051,.244)):
            pts=[(s*x,TY+y) for x,y in ((.353,y0+.017),(.395,y0),(.419,y0+.021),
                  (.415,y1-.015),(.391,y1),(.345,y1-.018))]
            def side_top(x,y): return .541-(abs(x)-.345)*.25-(y-TY+.15)*.06
            slab(turret,pts,lambda x,y:side_top(x,y)-.104,side_top,T,GREY,"9E9D97",True)
            for y in (y0+.034,y1-.034):
                stud(turret,(s*.413,TY+y,.478-(y-TY)*.035),(s,0,.05),.009,"766F60")
                stud(turret,(s*.385,TY+y,side_top(s*.385,TY+y)),(s*.24,.06,.97),.007)
        # Compact banks of capped smoke dischargers nest below the cheek edge.
        beam(turret,(s*.378,TY-.254,.442),(s*.405,TY-.128,.449),.035,.028,M,"746954")
        for i in range(3):
            a=V((s*(.382+i*.006),TY-.249+i*.039,.449+i*.003))
            d=V((s*.65,-.39,.68)).normalized()
            lathe(turret,a,d,[(0,.017),(.018,.017,P,"887B63"),(.022,.022,P,KIT),
                  (.080,.022,M,"635F51"),(.084,.019,D,"4F5046")],M,STEEL,9)
    # Roof hatches with raised rims, hinge pins, hold-down latches and a lifting bow.
    x,y=-.139,TY+.053
    lathe(turret,(x,y,.586),(0,0,1),[(0,.107),(.014,.117,P,"897F6A"),(.023,.114,P,KIT),
          (.029,.1,P,TOP),(.035,.096,P,TOP)],M,DUST,28)
    for xx in (x-.040,x+.04):
        box(turret,(xx,y+.093,.617),(.045,.043,.023),P,KIT,.006)
        cyl(turret,(xx-.026,y+.111,.626),(xx+.026,y+.111,.626),.011,M,"897E69",10)
    rail(turret,[(x-.032,y-.023,.621),(x-.031,y-.023,.64),(x+.019,y-.023,.64),(x+.025,y-.023,.621)],.008,M,"817762")
    box(turret,(x-.069,y-.049,.627),(.026,.036,.012),P,"9B8E75",.005)
    # Commander's independent panoramic sight, with a recessed objective and protective eyebrow.
    x,y=-.111,TY-.143
    lathe(turret,(x,y,.582),(0,0,1),[(0,.052),(.028,.052),(.034,.047,M,IRON),(.045,.047,P,KIT),(.051,.043)],P,KIT,18)
    box(turret,(x,y,.657),(.084,.079,.065),P,SAND,.012)
    box(turret,(x,y-.04,.657),(.058,.006,.036),M,"504F45")
    box(turret,(x,y-.044,.66),(.044,.003,.023),G,"31484B")
    box(turret,(x,y-.004,.691),(.089,.094,.009),P,TOP,.01)
    # Two small periscope heads follow the slope of the forward casting.
    for x in (.01,.091):
        box(turret,(x,TY-.208,.592),(.052,.033,.028),P,KIT,.004)
        box(turret,(x,TY-.226,.593),(.039,.004,.011),G,"394846")
    for x,y in ((-.247,TY+.197),(.24,TY+.199)):
        rail(turret,[(x,y-.034,.535),(x,y-.02,.561),(x,y+.018,.56),(x,y+.037,.53)],.012,P,KIT,8)

def remote_station():
    x,y=.118,TY+.029
    lathe(turret,(x,y,.594),(0,0,1),[(0,.098),(.016,.103,P,KIT),(.025,.096,M,"6A6557"),
          (.035,.081,P,SAND),(.042,.075,P,TOP)],P,KIT,24)
    lathe(turret,(x,y,.636),(0,0,1),[(0,.047),(.043,.046),(.051,.058)],M,"706B5C",16)
    outline=plan(x,y,.148,.172,.024)
    loft(turret,[flatrow(plan(x,y,.125,.138,.02),.68),flatrow(outline,.709),flatrow(outline,.761),
          flatrow(plan(x,y+.006,.118,.143,.018),.785)],P,KIT,["8E846C",SAND,"B7A584"],style(P,TOP))
    # Gun cradle, receiver, fluted shroud, and a narrow barrel ahead of the sensor housing.
    gx=x-.033
    box(turret,(gx,y-.085,.751),(.052,.083,.044),M,"535449",.007)
    lathe(turret,(gx,y-.119,.753),(0,-1,0),[(0,.015),(.026,.016),(.032,.013),
          (.098,.012),(.105,.008),(.16,.007),(.162,.009),(.177,.009)],M,"535449",12)
    for pos in (.046,.067,.088):
        cyl(turret,(gx,y-.119-pos,.753),(gx,y-.124-pos,.753),.013,M,"69695B",10)
    # Lidded ammunition box and a covered feed.
    box(turret,(x-.096,y+.018,.728),(.064,.112,.07),P,"85836A",.008)
    box(turret,(x-.097,y+.019,.767),(.069,.118,.012),P,"9E977B",.006)
    box(turret,(x-.066,y-.009,.737),(.021,.045,.027),M,"605D4C")
    for xx in (x-.052,x+.053):
        stud(turret,(xx,y+.063,.784),r=.006)
    for x0,y0,h,lean in ((.256,TY+.179,.231,.017),(-.296,TY+.119,.158,-.011)):
        z=.53
        lathe(turret,(x0,y0,z),(0,0,1),[(0,.027),(.022,.026),(.027,.014),(.048,.014),(.052,.009)],M,"736D59",10)
        cyl(turret,(x0,y0,z+.05),(x0+lean,y0+.021,z+h),.0035,D,"53554A",6,.0017)

def barrel():
    outline=plan(0,GUN_Y-.003,.193,.169,.029)
    loft(gun,[flatrow(plan(0,GUN_Y-.004,.16,.138,.021),.423),flatrow(outline,.449),
          flatrow(outline,.523),flatrow(plan(0,GUN_Y+.003,.153,.143,.023),.551)],P,"A79575",
         ["96846B","AD9C7D","B9A887"],style(P,TOP))
    for x in (-.071,.071):
        stud(gun,(x,GUN_Y-.089,.494),(0,-1,0),.009)
    # Distances measure from the trunnion. The straight bore has a recessed, plain crown.
    tip=3.0-(1.092+.028+.006)-abs(GUN_Y)
    profile=[(.06,.055,C,"897C63"),(.083,.060,C,"8E8167"),(.09,.052,C,"9A896F"),(.101,.056,C,"9B8D72"),(.108,.049,M,"7D7561"),(.117,.048,P,KIT),(.123,.045,P,SAND),
             (.25,.043,M,"7E7768"),(.257,.043,P,"B6A582"),(.367,.04,P,"B5A27E"),
             (.384,.051,P,KIT),(.404,.054,P,"AF9E7E"),(.558,.051,P,"B7A483"),
             (.58,.037,P,"AB9B7F"),(.789,.034,P,"BBA985"),(.798,.032,P,KIT),
             (1.004,.029,P,"B4A17F"),(1.015,.025,P,"A99777"),
             (tip-.105,.023,M,"6F6C5E"),(tip-.095,.026,M,"666558"),
             (tip-.009,.026,M,"5D5D53"),(tip,.024,M,"878373"),(tip,.018,D,"2F312C"),
             (tip-.041,.016,D,"222923")]
    lathe(gun,(0,GUN_Y,GUN_Z),(0,-1,0),profile,P,SAND,16)
    for t,r in ((.162,.046),(.285,.044),(.45,.055),(.545,.053),(.681,.037),(.792,.035),(.919,.031)):
        lathe(gun,(0,GUN_Y-t,GUN_Z),(0,-1,0),[(0,r-.002),(.002,r),(.01,r)],P,"9F9176",10,caps=False)
    # Raised sleeve seam and a compact muzzle reference unit on its saddle.
    for a,b,r1,r2 in ((.134,.361,.044,.040),(.585,.782,.037,.034),(.803,.996,.032,.029)):
        beam(gun,(r1*.70,GUN_Y-a,GUN_Z+r1*.72),(r2*.70,GUN_Y-b,GUN_Z+r2*.72),.004,.004,P,"AB9C80")
    box(gun,(0,GUN_Y-tip+.066,GUN_Z+.027),(.032,.074,.017),M,"656458",.003)
    box(gun,(0,GUN_Y-tip+.062,GUN_Z+.04),(.038,.052,.019),P,KIT,.005)
    box(gun,(0,GUN_Y-tip+.090,GUN_Z+.04),(.024,.004,.012),G,"414B45")

def canvas_pack(pos,size,shade,phase):
    x,y,z=pos
    w,l,h=size
    n=16
    def point(a,k,height):
        def sq(v): return math.copysign(abs(v)**.53,v)
        fold=1+.036*math.sin(5*a+phase+height*4)+.023*math.cos(8*a+phase)
        return (x+w/2*k*sq(math.cos(a))*fold,y+l/2*k*sq(math.sin(a))*fold,
                z+h*height+.003*math.sin(3*a+phase))
    rings=[[point(TAU*i/n,k,height) for i in range(n)] for k,height in
           ((.71,0),(.98,.13),(1.,.54),(.90,.83),(.69,1))]
    loft(turret,rings,C,shade,[tint(shade,.88),shade,shade,tint(shade,1.055)],style(C,tint(shade,1.045)),smooth=True)
    # Closely fitted webbing follows the cross-section over the sagging canvas.
    for k in (-1,1):
        xx=x+k*w*.265
        path=[(xx,y+v*l,z+u*h) for v,u in ((-.445,.10),(-.506,.39),(-.489,.7),(-.404,.92),
                   (-.302,1.015),(.31,1.02),(.42,.91),(.488,.68),(.50,.33),(.447,.1))]
        for a,b in zip(path,path[1:]):
            delta=.006
            front=[(a[0]-delta,a[1],a[2]),(a[0]+delta,a[1],a[2]),
                   (b[0]+delta,b[1],b[2]),(b[0]-delta,b[1],b[2])]
            turret.add(front,[(0,1,2,3)],[style(C,"888165")])
        box(turret,(xx,y-.24*l,z+h*1.037),(.019,.021,.006),M,"746F5D",.003)
        box(turret,(xx,y-.24*l,z+h*1.073),(.010,.012,.002),C,STRAP)

def bustle():
    # A shallow basket behind the turret keeps the curved casting visible between the brackets.
    y0,y1=TY+.265,TY+.622
    for x in (-.24,.24):
        beam(turret,(x,TY+.22,.419),(x,y1,.47),.025,.024,P,"9C8E72")
    box(turret,(0,(y0+y1)/2,.459),(.663,y1-y0,.017),M,"83775D",.038)
    cage_line(turret,(-.298,y1),(.298,y1),(0,1),.451,.558,4,4,end_offsets=((- .008,.023),(.008,.023)))
    for s in (-1,1):
        cage_line(turret,(s*.324,y0+.022),(s*.324,y1-.032),(s,0),.451,.558,4,3,end_offsets=((s*.02,0),(s*.02,.011)))
        cage_line(turret,(s*.324,y1-.032),(s*.298,y1),(s*.7,.7),.451,.558,4,2,end_offsets=((s*.02,.011),(s*.008,.023)))
    canvas_pack((-.183,TY+.384,.47),(.244,.182,.128),"6F7155",.7)
    canvas_pack((.044,TY+.389,.472),(.183,.176,.115),"93876A",1.4)
    canvas_pack((.227,TY+.392,.468),(.146,.157,.096),"79785B",2.1)
    # Rolled scrim. A puckered, irregular cross-section, wound ends and two webbing ties.
    y,z,length=TY+.544,.525,.565
    rings=15
    n=14
    pts=[]
    for j in range(rings):
        x=(j/(rings-1)-.5)*length
        for i in range(n):
            a=i*TAU/n
            r=(.047+.003*math.sin(3*a+j*.64)+.0026*math.cos(6*a-j*1.2))
            r*=.92 if j in (3,11) else 1
            pts.append((x,y+r*math.cos(a),z+r*math.sin(a)))
    fs=[]; ps=[]
    for j in range(rings-1):
        for i in range(n):
            a,b=j*n+i,j*n+(i+1)%n
            fs.append((a,b,b+n,a+n))
            ps.append(style(C,rng.choice(["70705A","686A51","78765B","63664D","77765C","717055"]),oil=1))
    for j in (0,rings-1):
        fs.append(tuple(j*n+i for i in (range(n-1,-1,-1) if j==0 else range(n))))
        ps.append(style(C,"696951"))
    turret.add(pts,fs,ps,[True]*(len(fs)-2)+[False]*2)
    # Irregular scrim leaves break up the cylinder, held flat where the two straps pass over it.
    for i in range(125):
        xx=rng.uniform(-length*.496,length*.496)
        if abs(abs(xx)-.157)<.013: continue
        a=rng.uniform(0,TAU)
        def leaf(dx,ang,rad):
            return (xx+dx,y+rad*math.cos(ang),z+rad*math.sin(ang))
        span=rng.uniform(.009,.021)
        turn=rng.uniform(-.28,.28)
        pts=[leaf(-span,a,.047),leaf(-span*.15,a+.09+turn,.053),
             leaf(span,a+.12+turn,.052),leaf(span*.65,a+.23+turn,.051),leaf(-span*.6,a+.18,.05)]
        turret.add(pts,[(0,1,2,3,4)],[style(C,rng.choice(["676A50","818166","595E49","877D5F","797657"]),oil=1)])
    for s in (-1,1):
        spiral=[]
        for i in range(17):
            a=i*.75
            r=.004+i*.00230
            spiral.append((s*(length/2+.001),y+r*math.cos(a),z+r*math.sin(a)))
        rail(turret,spiral,.0035,C,"858066",4)
        lathe(turret,(s*.157-.008,y,z),(1,0,0),[(0,.048),(.016,.048)],C,"92876A",16)
        box(turret,(s*.157,y-.008,z+.049),(.022,.019,.006),M,"77705E",.003)
def field_fittings():
    # A single stowed recovery cable doubles back around the forward starboard fender.
    def deckz(y): return .380+min(0,y+.695)*.30
    route=[(.454,-.751),(.459,-.584),(.46,-.30),(.452,.02),(.453,.248),
           (.457,.283),(.467,.301),(.480,.292),(.486,.263),(.486,.112),
           (.481,-.153),(.484,-.404),(.48,-.600)]
    rail(hull,[(x,y,deckz(y)) for x,y in route],.014,M,"666353",8)
    for x,y in ((.454,-.751),(.48,-.600)):
        a=V((x,y,deckz(y)))
        b=V((x,y-.042,deckz(y-.042)))
        cyl(hull,a,b,.0105,M,"857D68",8)
        eye=[(x+u,y+v,deckz(y+v)) for u,v in ((0,-.039),(-.014,-.064),(-.013,-.084),
             (-.005,-.096),(.008,-.095),(.015,-.084),(.014,-.067),(0,-.039))]
        rail(hull,eye,.008,M,"6C6A5D")
    for yy in (-.49,-.053,.199):
        rail(hull,[(.444,yy,.372),(.448,yy,.391),(.49,yy,.391),(.494,yy,.372)],.008,P,KIT)
    # A compact rack for three spare shoe castings mounted on the port glacis.
    slope=lambda y: .264+(y+1.054)*(.107/.354)+.019
    for xx in (-.363,-.201):
        p=plan(xx,-.879,.018,.236)
        slab(hull,p,lambda x,y:slope(y),lambda x,y:slope(y)+.010,M,"766B55")
    for j in range(3):
        yy=-.949+j*.067
        pp=plan(-.28,yy,.201,.054,.008)
        slab(hull,pp,lambda x,y:slope(y)+.009,lambda x,y:slope(y)+.023,M,"746F60")
        for xx in (-.335,-.232):
            rib=[(xx-.045,yy-.012),(xx+.040,yy+.001),(xx+.042,yy+.010),(xx-.043,yy-.002)]
            slab(hull,rib,lambda x,y:slope(y)+.023,lambda x,y:slope(y)+.030,M,"89816D")
        for xx in (-.376,-.185):
            cyl(hull,(xx-.012,yy,slope(yy)+.016),(xx+.012,yy,slope(yy)+.016),.012,M,"817966",8)
    # Worn weld fillets around the front armour, with short ripple sequences.
    for s in (-1,1):
        for xx in (.03,.421):
            line=[(s*(xx+.0008*math.sin(j*2.1)),yy,slope(yy)-.015+.0007*math.cos(j*2.1))
                  for j in range(7) for yy in [-.983+j*.036]]
            rail(hull,line,.0055,P,"8D8067",4)
    # Three small service covers beside the engine bay and a pressed rib on each fender box lid.
    for s in (-1,1):
        for y in (-.11,.12,.342):
            x=s*.435
            box(hull,(x,y,.373),(.079,.137,.006),M,"827961",.009)
            box(hull,(x,y,.378),(.071,.130,.006),P,"B4A381",.008)
            for yy in (y-.052,y+.052):
                stud(hull,(x,yy,.381),r=.005)
    for yy,l in ((.542,.242),(.814,.269)):
        for xx in (.453,.545):
            box(hull,(xx,yy,.443),(.008,l*.72,.006),P,"AD9C7E",.003)
    # Cantilevered dual-channel optic with metal divider and recessed glass on the remote station.
    x,y=.118,TY+.029
    box(turret,(x+.089,y-.030,.744),(.052,.099,.075),P,"A8997D",.009)
    box(turret,(x+.09,y-.08,.744),(.043,.007,.06),D,"45493F",.003)
    for j,shade in enumerate(("405A5C","354B50")):
        box(turret,(x+.09,y-.085,.73+j*.028),(.033,.004,.019),G,shade)
    box(turret,(x+.09,y-.035,.785),(.060,.11,.009),P,TOP,.006)
    box(turret,(x,y+.014,.787),(.070,.069,.006),P,"AA9D81",.009)
    for xx in (x-.021,x+.022):
        stud(turret,(xx,y+.037,.79),r=.005)
    # Pressed hatch keepers and a protected vision slit on the rear upper casting.
    for x,y in ((-.220,TY+.024),(-.111,TY+.139)):
        box(turret,(x,y,.621),(.029,.014,.009),M,"887F6A",.002)
    # Shallow creases and edge binding distinguish the pack lids from their straps.
    for x,y,z,w,l,h in ((-.183,TY+.384,.47,.244,.182,.128),(.044,TY+.389,.472,.183,.176,.115),
                          (.227,TY+.392,.468,.146,.157,.096)):
        bent=[(x+u*w,y+v*l,z+h*k) for u,v,k in ((-.43,.25,.88),(-.29,.36,.95),
              (-.09,.397,.96),(.13,.38,.95),(.31,.36,.94),(.43,.23,.88))]
        rail(turret,bent,.0045,C,"615F4C",5)

class Shader:
    def __init__(self,mat):
        mat.use_nodes=True
        self.nodes=mat.node_tree.nodes
        self.links=mat.node_tree.links
    def node(self,kind):
        return self.nodes.new(kind)
    def feed(self,inp,value):
        if isinstance(value,bpy.types.NodeSocket):
            self.links.new(value,inp)
        else:
            inp.default_value=value
    def op(self,op,a,b=0):
        node=self.node("ShaderNodeMath")
        node.operation=op
        self.feed(node.inputs[0],a)
        self.feed(node.inputs[1],b)
        return node.outputs[0]
    def mix(self,a,b,f,mode="MIX"):
        node=self.node("ShaderNodeMixRGB")
        node.blend_type=mode
        for inp,val in zip(node.inputs,(f,a,b)):
            self.feed(inp,val)
        return node.outputs[0]
    def ramp(self,socket,stops):
        node=self.node("ShaderNodeValToRGB")
        self.feed(node.inputs[0],socket)
        ramp=node.color_ramp
        ramp.elements.remove(ramp.elements[1])
        for j,(position,color) in enumerate(stops):
            e=ramp.elements[0] if j==0 else ramp.elements.new(position)
            e.position=position
            e.color=(*rgb(color),1) if isinstance(color,str) else (color,color,color,1)
        ramp.interpolation='EASE'
        return node.outputs[0]
    def noise(self,coords,scale,detail=3,rough=.62):
        node=self.node("ShaderNodeTexNoise")
        for key,value in (("Vector",coords),("Scale",scale),("Detail",detail),("Roughness",rough)):
            self.feed(node.inputs[key],value)
        return node.outputs["Fac"]
    def axes(self,coord):
        sep=self.node("ShaderNodeSeparateXYZ")
        self.feed(sep.inputs[0],coord)
        return tuple(sep.outputs)
    def vecscale(self,coord,vec):
        node=self.node("ShaderNodeVectorMath")
        node.operation="MULTIPLY"
        self.feed(node.inputs[0],coord)
        self.feed(node.inputs[1],vec)
        return node.outputs[0]

def workshop_material(name,idx,image):
    mat=bpy.data.materials.new(name)
    g=Shader(mat)
    geo=g.node("ShaderNodeNewGeometry")
    pos=geo.outputs["Position"]
    x,y,z=g.axes(pos)
    swatch=g.node("ShaderNodeVertexColor")
    swatch.layer_name="FieldPaint"
    attrib=g.node("ShaderNodeVertexColor")
    attrib.layer_name="SurfaceFinish"
    edge,panel,oil=g.axes(attrib.outputs["Color"])
    coords=g.node("ShaderNodeUVMap")
    coords.uv_map="Workshop"
    fu,fv,_=g.axes(coords.outputs[0])
    broad=g.noise(pos,8,4)
    patina=g.noise(pos,68,3)
    grain=g.noise(pos,470,2)
    ao=g.node("ShaderNodeAmbientOcclusion")
    ao.samples=6
    ao.inputs["Distance"].default_value=.084
    # Slight grey sun bleaching on horizontal surfaces, accumulated khaki dust below the skirts.
    col=swatch.outputs["Color"]
    if idx!=G:
        nz=g.axes(geo.outputs["Normal"])[2]
        bleach=g.op("MULTIPLY",g.op("MAXIMUM",nz,0),g.op("MULTIPLY",broad,.14 if idx in (P,T) else .06))
        fade="D4C8AB" if idx==P else ("BCB9AE" if idx==T else "B4A790")
        col=g.mix(col,(*rgb(fade),1),bleach)
        fluct=g.op("ADD",g.op("MULTIPLY",broad,.32),.84)
        col=g.mix(col,fluct,1,"MULTIPLY")
        mottled=g.ramp(patina,[(.21,.65),(.45,.88),(.68,1)])
        col=g.mix(col,mottled,.57,"MULTIPLY")
        dust=g.op("MULTIPLY",g.ramp(z,[(.02,.62),(.16,.45),(.35,.15),(.60,.024)]),
                   g.ramp(broad,[(.23,.3),(.67,.86)]))
        col=g.mix(col,(*rgb("A4987C"),1),dust)
        # Dark, interrupted perimeter wear and capillary dirt, sampled in local face coordinates.
        near=g.op("MINIMUM",g.op("MINIMUM",fu,g.op("SUBTRACT",1,fu)),g.op("MINIMUM",fv,g.op("SUBTRACT",1,fv)))
        border=g.ramp(near,[(0,.82),(.021,.25),(.063,0)])
        wear=g.op("MULTIPLY",g.op("MULTIPLY",border,g.ramp(patina,[(.3,.85),(.53,.27),(.65,0)])),
                  g.op("MINIMUM",1,g.op("ADD",.20,g.op("ADD",edge,panel))))
        col=g.mix(col,(*rgb("625E51"),1),wear)
        # Small bolt impressions in the applique panel texture, in addition to the attached fasteners.
        if idx==T:
            du=g.op("SUBTRACT",g.op("MINIMUM",fu,g.op("SUBTRACT",1,fu)),.078)
            dv=g.op("SUBTRACT",g.op("MINIMUM",fv,g.op("SUBTRACT",1,fv)),.17)
            radius=g.op("SQRT",g.op("ADD",g.op("MULTIPLY",du,du),g.op("MULTIPLY",dv,dv)))
            col=g.mix(col,(*rgb("676559"),1),g.op("MULTIPLY",panel,g.ramp(radius,[(.014,.9),(.026,.26),(.042,0)])))
        if idx in (P,T):
            # Sparse shallow scoring in the paint, broken up by dirt across the direction of travel.
            fine=g.noise(g.vecscale(pos,(150,14,99)),3.9,2)
            mask=g.op("MULTIPLY",g.ramp(fine,[(.59,0),(.73,.32),(.84,.51)]),
                      g.ramp(patina,[(.40,0),(.60,.72),(.74,.88)]))
            col=g.mix(col,(*rgb("645F51"),1),mask)
        if idx==P:
            streaknoise=g.noise(g.vecscale(pos,(32,30,2.6)),3.2,2)
            streaks=g.op("MULTIPLY",g.ramp(streaknoise,[(.40,0),(.64,.16),(.77,.23)]),
                         g.op("SUBTRACT",1,g.op("MAXIMUM",0,nz)))
            col=g.mix(col,(*rgb("857960"),1),streaks)
            stains=g.op("MULTIPLY",oil,g.ramp(g.noise(pos,16,4),[(.36,.74),(.5,.20),(.60,0)]))
            col=g.mix(col,(*rgb("5E594D"),1),stains)
        if idx==M:
            oxidized=g.op("MULTIPLY",oil,g.ramp(patina,[(.47,0),(.63,.19),(.76,.57)]))
            col=g.mix(col,(*rgb("825338"),1),oxidized)
        if idx==C:
            fiber=g.noise(g.vecscale(pos,(1.35,2.6,2.6)),208,2)
            col=g.mix(col,g.ramp(fiber,[(.26,.37),(.49,.77),(.72,1)]),g.op("MULTIPLY",oil,.89),"MULTIPLY")
            nap=g.ramp(grain,[(.28,.58),(.70,1)])
            col=g.mix(col,nap,.65,"MULTIPLY")
        col=g.mix(col,g.ramp(grain,[(.2,.72),(.75,1)]),.36,"MULTIPLY")
        cavity=g.ramp(ao.outputs["AO"],[(0,.43),(.37,.67),(.70,.90),(1,1)])
        col=g.mix(col,cavity,1,"MULTIPLY")
    em=g.node("ShaderNodeEmission")
    g.feed(em.inputs[0],col)
    g.feed(g.nodes.get("Material Output").inputs["Surface"],em.outputs[0])
    target=g.node("ShaderNodeTexImage")
    target.image=image
    g.nodes.active=target
    return mat

def make_uv_and_bake(objects,image):
    scene=bpy.context.scene
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    for ob in objects:
        layer=ob.data.uv_layers.new(name="Atlas2048")
        ob.data.uv_layers.active=layer
        layer.active_render=True
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(61),island_margin=.00063,
                             margin_method="FRACTION",area_weight=.15)
    bpy.ops.object.mode_set(mode='OBJECT')
    scene.render.engine="CYCLES"
    scene.cycles.samples=3
    scene.render.bake.use_clear=True
    scene.render.bake.margin=4
    scene.render.bake.margin_type='EXTEND'
    print("Baking the shared colour atlas",flush=True)
    bpy.ops.object.bake(type="EMIT",uv_layer="Atlas2048")
    # Save a genuine JPEG so every GLB material references the same embedded image.
    file=OUT/".tank-albedo-bake.jpg"
    scene.render.image_settings.file_format="JPEG"
    scene.render.image_settings.color_mode="RGB"
    scene.render.image_settings.quality=85
    image.filepath_raw=str(file)
    image.file_format='JPEG'
    image.save()
    packed=bpy.data.images.load(str(file))
    packed.name="Field finish • 2048"
    packed.pack()
    file.unlink()
    return packed

def game_materials(materials,atlas):
    rough=[.81,.79,.71,.86,.94,.27]
    metal=[.10,.1,.56,.06,0,.47]
    base=[SAND,GREY,STEEL,RUBBER,OLIVE,"394C4C"]
    for i,mat in enumerate(materials):
        mat.node_tree.nodes.clear()
        g=Shader(mat)
        out=g.node("ShaderNodeOutputMaterial")
        p=g.node("ShaderNodeBsdfPrincipled")
        p.inputs["Metallic"].default_value=metal[i]
        p.inputs["Roughness"].default_value=rough[i]
        p.inputs["Base Color"].default_value=(*rgb(base[i]),1)
        mat.diffuse_color=(*rgb(base[i]),1)
        g.feed(out.inputs["Surface"],p.outputs[0])
        if atlas:
            im=g.node("ShaderNodeTexImage")
            im.image=atlas
            g.feed(p.inputs["Base Color"],im.outputs["Color"])

def isolate_asset_materials(ob):
    # Remove staging coordinates and paint attributes after baking.
    mesh=ob.data
    mesh.uv_layers.remove(mesh.uv_layers["Workshop"])
    for name in ("FieldPaint","SurfaceFinish"):
        mesh.color_attributes.remove(mesh.color_attributes[name])
    used=sorted({p.material_index for p in mesh.polygons})
    data=[mesh.materials[i] for i in used]
    indices=[used.index(p.material_index) for p in mesh.polygons]
    mesh.materials.clear()
    for m in data:
        mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index",indices)

def render_preview(objects,materials,atlas):
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.samples=48
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=5
    scene.cycles.diffuse_bounces=3
    scene.cycles.device="CPU"
    scene.world.use_nodes=True
    background=scene.world.node_tree.nodes.get("Background")
    background.inputs[0].default_value=(.72,.81,1,1)
    background.inputs[1].default_value=.60
    # The preview is an in-game Iraqi paint assignment. Neutral base pixels are retained in the GLB.
    m=materials[T]
    g=Shader(m)
    p=next(n for n in g.nodes if n.type=='BSDF_PRINCIPLED')
    if atlas:
        tex=next(n for n in g.nodes if n.type=='TEX_IMAGE')
        factor=tuple(i/j for i,j in zip(rgb(KIT),rgb(GREY)))+(1,)
        g.feed(p.inputs["Base Color"],g.mix(tex.outputs["Color"],factor,1,"MULTIPLY"))
    else:
        p.inputs["Base Color"].default_value=(*rgb(KIT),1)
    # Natural dry soil for the preview only.
    soil=bpy.data.materials.new("Preview dry alluvium")
    g=Shader(soil)
    p=g.nodes.get("Principled BSDF")
    pos=g.node("ShaderNodeNewGeometry").outputs["Position"]
    broad=g.noise(pos,1.85,5,.65)
    broken=g.noise(pos,32,4,.71)
    grain=g.noise(pos,440,2,.67)
    ground=g.ramp(broad,[(.16,"806C50"),(.45,"9D8565"),(.65,"B19A79"),(.86,"BCAA88")])
    ground=g.mix(ground,g.ramp(broken,[(.22,.38),(.45,.79),(.69,1)]),.86,"MULTIPLY")
    ground=g.mix(ground,g.ramp(grain,[(.26,.38),(.74,1)]),.80,"MULTIPLY")
    cracks=g.node("ShaderNodeTexVoronoi")
    cracks.voronoi_dimensions="2D"
    cracks.feature="DISTANCE_TO_EDGE"
    g.feed(cracks.inputs["Vector"],pos)
    cracks.inputs["Scale"].default_value=12
    cracks.inputs["Randomness"].default_value=.93
    fissures=g.op("MULTIPLY",g.ramp(cracks.outputs["Distance"],[(0,.6),(.009,.35),(.026,0)]),
                  g.ramp(broad,[(.35,.67),(.53,.12),(.64,0)]))
    ground=g.mix(ground,(*rgb("5E513D"),1),fissures)
    g.feed(p.inputs["Base Color"],ground)
    p.inputs["Roughness"].default_value=.97
    bump=g.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value=.40
    bump.inputs["Distance"].default_value=.004
    g.feed(bump.inputs["Height"],g.mix(broken,grain,.69))
    g.feed(p.inputs["Normal"],bump.outputs["Normal"])
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.003))
    bpy.context.object.data.materials.append(soil)
    # Sparse embedded gravel at scale, with an irregular distribution in the dust.
    gravel=Part("Preview desert gravel",(0,0,0))
    rr=random.Random(91)
    for i in range(2100):
        x,y=rr.uniform(-3.3,3.3),rr.uniform(-3.2,3.2)
        k=rr.random()
        if k<.54 and math.sin(x*5+y*2)*math.sin(y*6)<.25: continue
        r=rr.uniform(.002,.009)*(1.65 if k>.93 else 1)
        n=rr.randint(4,7)
        rings=[[],[]]
        phase=rr.uniform(0,TAU)
        for j in range(n):
            a=TAU*j/n+phase
            v=r*rr.uniform(.78,1.21)
            rings[0].append((x+math.cos(a)*v,y+math.sin(a)*v*.71,-.0043))
            rings[1].append((x+math.cos(a)*v*.70+r*.13,y+math.sin(a)*v*.50,-.003+r*rr.uniform(.23,.59)))
        loft(gravel,rings,0,SAND)
    rock=gravel.object([soil])
    # Directional noon light and a cool open-sky fill. No cameras or staging meshes enter the export.
    sun_data=bpy.data.lights.new("Noon","SUN")
    sun=bpy.data.objects.new("Noon",sun_data)
    bpy.context.collection.objects.link(sun)
    sun.rotation_euler=V((-.16,.55,-1)).to_track_quat('-Z','Y').to_euler()
    sun_data.energy=3.45
    sun_data.color=(1,.946,.855)
    sun_data.angle=math.radians(3.1)
    camera_data=bpy.data.cameras.new("RTS observer")
    camera=bpy.data.objects.new("RTS observer",camera_data)
    bpy.context.collection.objects.link(camera)
    angle=math.radians(50)
    direction=V((.856,-.517,math.tan(angle))).normalized()
    camera.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
    basis=camera.rotation_euler.to_matrix()
    right,up=basis@V((1,0,0)),basis@V((0,1,0))
    coords=[ob.matrix_world@v.co for ob in objects for v in ob.data.vertices]
    left,rightmost=min(v.dot(right) for v in coords),max(v.dot(right) for v in coords)
    low,high=min(v.dot(up) for v in coords),max(v.dot(up) for v in coords)
    ratio=1.425
    center=right*(left+rightmost)*.5+up*(low+high)*.5
    camera.location=center+direction*7
    camera_data.type='ORTHO'
    camera_data.ortho_scale=max(rightmost-left,(high-low)*ratio)*1.14
    scene.camera=camera
    scene.render.resolution_x,scene.render.resolution_y=1539,1080
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=-.18
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.filepath=str(OUT/"preview.png")
    print("Rendering the 50-degree preview",flush=True)
    bpy.ops.render.render(write_still=True)

def verify():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(MODEL))
    scene=bpy.context.scene
    bpy.context.view_layer.update()
    objects={ob.name:ob for ob in scene.objects}
    triangles={}
    coords=[]
    root=objects["IraqTank"]
    for ob in scene.objects:
        if ob.type=='MESH':
            ob.data.calc_loop_triangles()
            triangles[ob.name]=len(ob.data.loop_triangles)
            coords.extend(ob.matrix_world@v.co for v in ob.data.vertices)
    low=tuple(min(v[i] for v in coords) for i in range(3))
    high=tuple(max(v[i] for v in coords) for i in range(3))
    dims=tuple(b-a for a,b in zip(low,high))
    parents={name:(ob.parent.name if ob.parent else None) for name,ob in objects.items()}
    materials=sorted({m.name for ob in scene.objects if ob.type=='MESH' for m in ob.data.materials})
    raw=MODEL.read_bytes()
    chunk_size=struct.unpack_from('<I',raw,12)[0]
    gltf=json.loads(raw[20:20+chunk_size])
    images=gltf.get('images',[])
    origins={name:tuple(objects[name].matrix_world.translation) for name in ("IraqTank","Turret","Gun")}
    def fmt(values, places=4):
        return '('+', '.join(f'{v:.{places}f}' for v in values)+')'
    print("\nFRESH GLB IMPORT",flush=True)
    print("Triangle counts",triangles,"total",sum(triangles.values()))
    print("Bounding box (Blender XYZ)",fmt(low),fmt(high),"dimensions",fmt(dims))
    print("Parents",parents,"pivots",origins,"materials",materials,"file bytes",len(raw))
    print("Texture images",images,flush=True)
    assert parents=={"IraqTank":None,"Hull":"IraqTank","Tracks":"IraqTank","Turret":"IraqTank","Gun":"Turret"}
    assert materials==sorted(NAMES)
    assert 10000<=sum(triangles.values())<=20000 and len(raw)<4_000_000
    assert abs(dims[1]-3)<.012 and abs(low[2])<.001
    assert (objects["Turret"].matrix_world.translation-V((0,TY,TZ))).length<.0001
    assert (objects["Gun"].matrix_world.translation-V((0,GUN_Y,GUN_Z))).length<.0001
    assert root.matrix_world.translation.length<.00001
    assert not gltf.get('animations') and not gltf.get('cameras')
    assert len(images)<=1
    if images:
        assert images[0]['mimeType']=='image/jpeg' and "bufferView" in images[0]
        dataimage=next(im for im in bpy.data.images if im.type=='IMAGE' and im.size[0]==2048)
        assert tuple(dataimage.size)==(2048,2048)
        assert all(len(ob.data.uv_layers)==1 for ob in scene.objects if ob.type=='MESH')
    # Sample the visible, upward-facing footprint including gun overhang and cage apertures.
    deps=bpy.context.evaluated_depsgraph_get()
    visible=tintable=0
    step=.008
    for row in range(math.ceil(dims[1]/step)):
        for column in range(math.ceil(dims[0]/step)):
            ray=(low[0]+(column+.5)*step,low[1]+(row+.5)*step,1.5)
            hit,_,_,face,obj,_=scene.ray_cast(deps,ray,(0,0,-1),distance=2)
            if hit:
                visible+=1
                material=obj.data.materials[obj.data.polygons[face].material_index]
                tintable+=material.name=="TeamColor"
    coverage=100*tintable/visible
    print(f"TeamColor covers {coverage:.2f}% of the visible plan area.",flush=True)
    assert 15<=coverage<=20
    counts='\n'.join(f'| {name} | {parents[name] or "—"} | {triangles.get(name,0):,} |' for name in ("IraqTank","Hull","Tracks","Turret","Gun"))
    notes=f"""# Iraqi main battle tank · 2041

An original medium chassis with a cast turret, standoff composite kit and a slatted rear cage. The model uses one tile per Blender unit.

## Verified export

A fresh Blender {bpy.app.version_string} process imported `tank.glb` and measured the mesh geometry in world space.

| Measurement | Value |
| --- | --- |
| Triangles | {sum(triangles.values()):,} |
| Binary glTF size | {len(raw):,} bytes ({len(raw)/1_000_000:.3f} MB) |
| Overall length, width and height | {dims[1]:.4f} × {dims[0]:.4f} × {dims[2]:.4f} tiles |
| Blender bounding box, min to max | {fmt(low)} to {fmt(high)} |
| Main hull shell length | 2.101 tiles |
| Width across track shoes | 1.176 tiles |
| Height to cast turret roof | approximately 0.618 tiles |
| TeamColor share of visible plan area | {coverage:.1f}% |
| Root origin, Blender XYZ | {fmt(origins["IraqTank"])} |
| Turret ring origin, Blender XYZ | {fmt(origins["Turret"])} |
| Gun trunnion, Blender XYZ, world space | {fmt(origins["Gun"])} |

| Node | Parent | Triangles |
| --- | --- | ---: |
{counts}

The bore faces glTF +Z. The turret rotates around local glTF Y. The gun elevates around local X. Both moving mesh nodes retain their own pivots. The hull and running gear are centered about the root.

## Surface finish and preview

Material slots across the asset are {', '.join(f'`{m}`' for m in NAMES)}. {"All six sample the same embedded 2048 × 2048 sRGB JPEG base-colour atlas on one UV set. Surface variation, dust, contact grime and panel wear are baked. The panel hardware, rail gaps, treads and deck louvres also have geometry." if images else "The colour bake was unavailable. The model uses flat PBR colours."} Roughness and metalness are per-material constants. No separate roughness map is included.

`TeamColor` has a neutral mid-grey finish in the GLB. For the preview, its linear RGB is multiplied by the ratio between the newer sand kit colour and the neutral grey. This displays the Iraqi livery while preserving the texture. The ground, sunlight and orthographic camera are render staging. The camera looks down at 50° from the front right.

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build_tank.py`

The script builds and bakes the asset, writes the GLB, starts a separate Blender process for the import checks, and renders the PNG. Run with `-- --verify-only` to repeat only the import checks.
"""
    (OUT/"NOTES.md").write_text(notes,encoding="utf8")

def build():
    import subprocess
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.world=bpy.data.worlds.new("Desert sky")
    atlas=bpy.data.images.new("Albedo baking target",2048,2048,alpha=False)
    materials=[workshop_material(name,i,atlas) for i,name in enumerate(NAMES)]
    for make in (tracks,main_hull,rear_cages,hull_stowage,cast_turret,remote_station,barrel,bustle,field_fittings):
        make()
    parts=[hull,track,turret,gun]
    for part in parts:
        part.remove_buried_faces()
    objects=[part.object(materials) for part in parts]
    # The shoe ridges on the straight lower run establish z=0 exactly.
    bottom=min(v.co.z for v in objects[1].data.vertices)
    for v in objects[1].data.vertices:
        v.co.z-=bottom
    root=bpy.data.objects.new("IraqTank",None)
    bpy.context.collection.objects.link(root)
    for ob,part in zip(objects,parts):
        parent=objects[2] if part is gun else root
        ob.parent=parent
        ob.location=part.pivot-(turret.pivot if part is gun else V((0,0,0)))
    bpy.context.view_layer.update()
    print("Geometry complete",[(p.name,sum(len(f)-2 for f in p.faces)) for p in parts],flush=True)
    try:
        texture=make_uv_and_bake(objects,atlas)
    except RuntimeError as ex:
        print("Colour bake failed",ex,flush=True)
        texture=None
    game_materials(materials,texture)
    for ob in objects:
        isolate_asset_materials(ob)
    bpy.ops.object.select_all(action='DESELECT')
    for ob in [root]+objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active=root
    bpy.ops.export_scene.gltf(filepath=str(MODEL),export_format='GLB',use_selection=True,
                              export_yup=True,export_apply=True,export_materials='EXPORT',
                              export_image_format='JPEG',export_jpeg_quality=85,
                              export_image_quality=85,export_animations=False,export_cameras=False,
                              export_lights=False,export_extras=False,export_attributes=False)
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(Path(__file__).resolve()),'--','--verify-only'],check=True)
    render_preview(objects,materials,texture)
    print("Build complete",flush=True)

if __name__=="__main__":
    if "--verify-only" in sys.argv:
        verify()
    else:
        build()
