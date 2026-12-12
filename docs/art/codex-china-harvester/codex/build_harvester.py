"""Build the Ore Loader with Blender, then inspect the exported asset in a clean process."""
import bpy
import math
import random
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from mathutils import Vector

HERE = Path(__file__).resolve().parent
GLB = HERE / "harvester.glb"
NOTES = HERE / "NOTES.md"
NAMES = ("Paint", "TeamColor", "Dark", "Metal", "Glass", "Ore")
P, T, D, M, G, O = range(6)
PI = math.pi
rng = random.Random(2041)
objects = []
materials = []
# Finish values distinguish surfaces that share a glTF material.
STANDARD, TYRE, SEAL, IRON, POLISHED, BUCKET, BINWALL, GLASS, ORE, BINLINER, OREBASE = range(11)


def rgb(code):
    vals = [int(code[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in vals) + (1,)


class Part:
    def __init__(self, name, origin=(0, 0, 0)):
        self.name, self.origin = name, Vector(origin)
        self.verts, self.faces, self.tags = [], [], []

    def solid(self, vertices, faces, material=P, finish=STANDARD, smooth=(), wear=True, reverse=None):
        vs = [Vector(v) for v in vertices]
        faces = list(faces)
        volume = sum(vs[f[0]].dot(vs[f[i]].cross(vs[f[i+1]]))
                     for f in faces for i in range(1, len(f)-1))
        base = len(self.verts)
        self.verts.extend(v-self.origin for v in vs)
        for k, f in enumerate(faces):
            flip = volume < 0 if reverse is None else reverse
            f = tuple(reversed(f)) if flip else tuple(f)
            self.faces.append(tuple(base+i for i in f))
            self.tags.append((material[k] if isinstance(material, list) else material,
                              finish[k] if isinstance(finish, list) else finish,
                              k in smooth, wear))

    def make(self):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.location = self.origin
        for mat in materials:
            mesh.materials.append(mat)
        # Six physical distances to face boundaries, interpolated over each face.
        # This makes narrow wear bands independent of UV orientation and scale.
        edges_a, edges_b = [mesh.attributes.new(n, 'FLOAT_VECTOR', 'CORNER').name
                            for n in ('edgeDistancesA', 'edgeDistancesB')]
        mesh.attributes.new('surfaceType', 'FLOAT', 'FACE')
        mesh.attributes.new('pieceTone', 'FLOAT', 'FACE')
        av, bv, finishes, tones = [], [], [], []
        for poly, (mat, finish, sm, worn) in zip(mesh.polygons, self.tags):
            poly.material_index, poly.use_smooth = mat, sm
            verts = [self.verts[i] for i in poly.vertices]
            lines = []
            if worn and len(verts) <= 10 and poly.area > .00011:
                for a, b in zip(verts, verts[1:]+verts[:1]):
                    delta = b-a
                    if delta.length > .00001:
                        lines.append((delta.length, a, poly.normal.cross(delta.normalized())))
                lines.sort(key=lambda item: -item[0])
            for v in verts:
                dist = [abs((v-a).dot(normal)) for _, a, normal in lines[:6]]
                dist.extend([1.]*(6-len(dist)))
                av.extend(dist[:3])
                bv.extend(dist[3:])
            finishes.append(finish)
            tones.append(rng.random())
        mesh.attributes[edges_a].data.foreach_set('vector', av)
        mesh.attributes[edges_b].data.foreach_set('vector', bv)
        mesh.attributes['surfaceType'].data.foreach_set('value', finishes)
        mesh.attributes['pieceTone'].data.foreach_set('value', tones)
        objects.append(obj)
        return obj


def cross_section(part, section1, section2, mat=P, finish=STANDARD, smooth=False, wear=True):
    n = len(section1)
    faces = [tuple(reversed(range(n))), tuple(range(n, 2*n))]
    faces += [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)]
    part.solid(list(section1)+list(section2), faces, mat, finish, range(2, 2+n) if smooth else (), wear)


def yz(part, profile, x1, x2, mat=P, finish=STANDARD):
    cross_section(part, [(x1,y,z) for y,z in profile], [(x2,y,z) for y,z in profile], mat, finish)


def xy(part, outline, z1, z2, mat=P, finish=STANDARD):
    cross_section(part, [(x,y,z1) for x,y in outline], [(x,y,z2) for x,y in outline], mat, finish)


def box(part, c, size, mat=P, finish=STANDARD, clip=0):
    x,y,z = c
    a,b,d = [s/2 for s in size]
    k = min(clip, a*.65, b*.65)
    outline = [(-a,-b),(a,-b),(a,b),(-a,b)] if not k else [
        (-a+k,-b),(a-k,-b),(a,-b+k),(a,b-k),(a-k,b),(-a+k,b),(-a,b-k),(-a,-b+k)]
    xy(part, [(x+i,y+j) for i,j in outline], z-d, z+d, mat, finish)


def axes(a,b):
    w = (Vector(b)-Vector(a)).normalized()
    v = w.cross(Vector((0,0,1)) if abs(w.z)<.9 else Vector((0,1,0))).normalized()
    return v, w.cross(v).normalized()


def rod(part, a, b, radius, mat=M, finish=IRON, n=10, r2=None, smooth=True):
    v,w = axes(a,b)
    ring = [v*math.cos(2*PI*i/n)+w*math.sin(2*PI*i/n) for i in range(n)]
    cross_section(part, [Vector(a)+radius*d for d in ring],
                  [Vector(b)+(radius if r2 is None else r2)*d for d in ring], mat, finish, smooth, False)


def tube(part, pts, radius, mat=D, finish=SEAL, n=7):
    # Miter adjoining rings so the pipe is continuous through elbows.
    pts = list(map(Vector, pts))
    rings = []
    tangent = (pts[1]-pts[0]).normalized()
    side = axes(pts[0], pts[1])[0]
    for j,p in enumerate(pts):
        tangent = ((p-pts[j-1]).normalized() if j else Vector((0,0,0))) + (
            (pts[j+1]-p).normalized() if j+1<len(pts) else Vector((0,0,0)))
        tangent.normalize()
        side = (side - tangent*side.dot(tangent)).normalized()
        up = tangent.cross(side)
        rings.extend(p + radius*(side*math.cos(i*2*PI/n)+up*math.sin(i*2*PI/n)) for i in range(n))
    fs = [tuple(reversed(range(n))),tuple(range(len(rings)-n,len(rings)))]
    fs += [(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(pts)-1) for i in range(n)]
    part.solid(rings, fs, mat, finish, range(2,len(fs)), False)


def bar(part,a,b,width,depth,mat=P,finish=STANDARD):
    v,w = axes(a,b)
    cross = [v*i*width/2+w*j*depth/2 for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    cross_section(part,[Vector(a)+d for d in cross],[Vector(b)+d for d in cross],mat,finish)


def slab(part, corners, delta, mat=P, finish=STANDARD):
    cross_section(part,corners,[Vector(p)+Vector(delta) for p in corners],mat,finish)


def ring_x(part, x, y, z, sign, profile, mat, finish, n=32, smooth=True):
    vs = [(x+sign*u, y+r*math.sin(i*2*PI/n), z+r*math.cos(i*2*PI/n))
          for u,r in profile for i in range(n)]
    fs = [(j*n+i,j*n+(i+1)%n,((j+1)%len(profile))*n+(i+1)%n,((j+1)%len(profile))*n+i)
          for j in range(len(profile)-1) for i in range(n)]
    part.solid(vs,fs,mat,finish,range(len(fs)) if smooth else (),False,reverse=(sign>0))


def wheel(s, y, name):
    x, z = s*.388, .208
    p = Part(name,(x,y,z))
    ring_x(p,x,y,z,s,[(-.076,.105),(-.077,.160),(-.052,.195),
                       (.053,.195),(.073,.179),(.083,.152),(.078,.105)],D,TYRE,26)
    # Interlocking, alternating shoulder lugs with tapered flanks and a swept crown.
    for j in range(20):
        for side in (-1,1):
            mid = j*2*PI/20 + (0 if side==1 else PI/20)
            vs=[]
            for outer in (False, True):
                for u,angle,rad in [(0,-.108,.207),(.048,-.055,.208),(.079,-.037,.187),
                                     (.079,.068,.187),(.049,.090,.208),(.001,.032,.207)]:
                    r = rad if outer else rad-.013
                    a = mid+angle*(.89 if outer else 1.)
                    vs.append((x+s*side*u, y+r*math.sin(a), z+r*math.cos(a)))
            faces=[tuple(range(6,12))]+[(i,(i+1)%6,6+(i+1)%6,6+i) for i in range(6)]
            # Orient this open tread shell using its buried face, then discard that face.
            p.solid(vs,[tuple(reversed(range(6)))]+faces,D,TYRE,wear=False)
            del p.faces[-len(faces)-1], p.tags[-len(faces)-1]
    ring_x(p,x,y,z,s,[(.077,.110),(.087,.106),(.087,.093),(.071,.082),(.063,.052)],P,STANDARD,24)
    ring_x(p,x,y,z,s,[(.081,.138),(.085,.134),(.083,.130)],D,TYRE,24)
    def cap(u1,u2,r,mat,finish,n=16,r2=None):
        first_face=len(p.faces)
        rod(p,(x+s*u1,y,z),(x+s*u2,y,z),r,mat,finish,n,r2)
        del p.faces[first_face],p.tags[first_face]  # buried rear cap
    cap(.053,.067,.087,M,IRON,18)
    cap(.064,.082,.050,P,STANDARD,12,.041)
    cap(.081,.086,.033,M,IRON,12)
    for j in range(6):
        a=j*PI/3
        yy,zz=y+.065*math.sin(a), z+.065*math.cos(a)
        rod(p,(x+s*.066,yy,zz),(x+s*.081,yy,zz),.0071,M,POLISHED,6, smooth=False)
        vent=[]
        for k in range(8):
            ph=k*PI/4
            angle=a+PI/6+.126*math.cos(ph)
            rr=.0875+.00375*math.sin(ph)
            dish=.071+(rr-.082)*1.455
            vent.append((x+s*(dish+.0011),y+rr*math.sin(angle),z+rr*math.cos(angle)))
        p.solid(vent,[tuple(range(8))],D,SEAL,wear=False,
                reverse=(Vector(vent[1])-Vector(vent[0])).cross(Vector(vent[2])-Vector(vent[0])).x*s<0)
    return p


def build_body():
    p=Part('Body')
    # Ladder chassis, axle housings, differential and drive shaft.
    for s in (-1,1):
        box(p,(s*.215,.130,.257),(.058,1.25,.085),D,IRON, .012)
    for y in (-.484,-.39,.02,.55,.73):
        box(p,(0,y,.26),(.47,.048,.055),M,IRON)
    for y in (-.39,.55):
        rod(p,(-.338,y,.208),(.338,y,.208),.042,M,IRON,12)
        rod(p,(-.075,y,.208),(.075,y,.208),.075,D,IRON,12,.061)
    rod(p,(0,-.38,.214),(0,.55,.214),.024,M,IRON)
    box(p,(0,.014,.334),(.63,1.04,.10),P,STANDARD,.035)
    box(p,(0,-.464,.367),(.623,.123,.096),P,STANDARD,.023)
    # Individually folded wheel wings with downturned lips and inboard braces.
    for s in (-1,1):
        for y in (-.39,.55):
            prof=[(y-.241,.309),(y-.201,.394),(y-.137,.444),(y+.139,.444),(y+.211,.391),(y+.239,.319)]
            yz(p,prof+[(a,b-.014) for a,b in reversed(prof)],s*.330,s*.457)
            yz(p,prof+[(a,b-.029) for a,b in reversed(prof)],s*.451,s*.460)
            for yy in (y-.145,y+.14):
                bar(p,(s*.267,yy,.340),(s*.423,yy,.422),.022,.022,M,IRON)
            yz(p,[(y+.205,.371),(y+.23,.337),(y+.235,.203),(y+.215,.198)],s*.32,s*.449,D,SEAL)
    for s in (-1,1):
        yz(p,[(-.096,.357),(.010,.357),(.011,.431),(-.023,.469),(-.062,.468),(-.088,.441)],
           s*.280,s*.295,M,IRON)
    # Bolted lower grille under the cab nose.
    box(p,(0,-.529,.363),(.334,.013,.063),D,SEAL,.004)
    for zz in (.344,.359,.374,.390):
        bar(p,(-.160,-.537,zz),(.160,-.537,zz),.006,.004,M,IRON)
    # Left-side forward control operator cell, including a raked upper windshield.
    cabprofile=[(-.522,.390),(-.529,.518),(-.477,.710),(-.455,.742),
                (-.078,.742),(-.053,.704),(-.053,.403)]
    rings=[]
    for xx,scale in ((-.270,.973),(-.265,1),(.073,1),(.078,.973)):
        rings.extend((xx,-.29+(y+.29)*scale,.57+(z-.57)*scale) for y,z in cabprofile)
    n=len(cabprofile)
    fs=[tuple(reversed(range(n))),tuple(range(3*n,4*n))]
    fs.extend((j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(3) for i in range(n))
    p.solid(rings,fs)
    # Door skin and its compressed weatherseal.
    outline=[(-.496,.423),(-.501,.516),(-.457,.701),(-.104,.701),(-.087,.679),(-.087,.427)]
    yz(p,outline,-.272,-.275,D,SEAL)
    yz(p,[(y*.977-.0066,(z-.56)*.975+.56) for y,z in outline],-.275,-.279)
    side=[(-.471,.561),(-.440,.686),(-.135,.686),(-.119,.664),(-.119,.561)]
    for x,sign in ((-.279,-1),(.078,1)):
        yz(p,side,x,x+sign*.003,D,SEAL)
        glazing=[((y+.293)*.935-.293,(z-.623)*.852+.623) for y,z in side]
        yz(p,glazing,x+sign*.003,x+sign*.005,G,GLASS)
        for yy in (-.354,-.212):
            bar(p,(x+sign*.009,yy,.559),(x+sign*.009,yy+.004,.685),.006,.006,M,IRON)
        rod(p,(x+sign*.011,-.465,.592),(x+sign*.011,-.124,.592),.0028,M,IRON,6)
    def fw(x,z,offset):
        return (x,-.529+(z-.518)*(.052/.192)-offset,z)
    def windshield(x1,x2,z1,z2,off,mat,finish):
        pts=[fw(x1,z1,off),fw(x2,z1,off),fw(x2,z2,off),fw(x1,z2,off)]
        slab(p,pts,(0,-.002,0),mat,finish)
    windshield(-.248,.055,.543,.699,.0015,D,SEAL)
    windshield(-.237,.044,.553,.689,.0038,G,GLASS)
    for xx in (-.199,-.062,.015):
        bar(p,fw(xx,.540,.013),fw(xx,.701,.013),.0055,.006,M,IRON)
    for zz in (.550,.688):
        rod(p,fw(-.246,zz,.013),fw(.054,zz,.013),.0034,M,IRON,7)
    rod(p,fw(-.210,.552,.008),fw(-.115,.624,.008),.0035,D,SEAL,6)
    bar(p,fw(-.158,.621,.009),fw(-.074,.630,.009),.005,.003,D,SEAL)
    # Gutter, roof stamping and a low rectangular ventilation cowl.
    box(p,(-.096,-.278,.743),(.382,.453,.019),P,STANDARD,.024)
    box(p,(-.096,-.281,.754),(.351,.412,.012),T,STANDARD,.021)
    box(p,(-.096,-.165,.764),(.183,.113,.013),D,SEAL,.013)
    box(p,(-.096,-.164,.772),(.194,.119,.014),T,STANDARD,.014)
    for xx in (-.238,.047):
        box(p,(xx,-.317,.762),(.009,.233,.005),T)
    for j in range(4):
        box(p,(-.095,-.192+j*.018,.780),(.139,.008,.004),M,IRON,.003)
    # Adjustable mirror, rain gutter and shallow rear glazing.
    tube(p,[(-.273,-.433,.680),(-.317,-.450,.682),(-.343,-.478,.670)],.0045,M,IRON,7)
    box(p,(-.345,-.477,.655),(.016,.046,.061),D,SEAL,.006)
    box(p,(-.345,-.452,.654),(.012,.003,.049),G,GLASS)
    box(p,(-.095,-.051,.634),(.253,.007,.105),D,SEAL,.005)
    box(p,(-.095,-.046,.634),(.235,.003,.086),G,GLASS)
    # Under-window recess, latch, hinges, sill, boarding steps and a bent grab rail.
    yz(p,[(-.466,.444),(-.467,.526),(-.203,.526),(-.203,.443)],-.279,-.281)
    box(p,(-.283,-.133,.529),(.008,.059,.020),D,SEAL,.002)
    rod(p,(-.291,-.154,.532),(-.291,-.111,.532),.005,M,IRON,8)
    for zz in (.445,.528):
        box(p,(-.284,-.474,zz),(.014,.032,.012),M,IRON)
    tube(p,[(-.270,-.059,.535),(-.292,-.059,.536),(-.300,-.059,.545),
            (-.300,-.059,.659),(-.291,-.059,.668),(-.268,-.059,.668)],.0055,M,IRON)
    for z,x in ((.229,-.377),(.304,-.358)):
        box(p,(x,-.033,z),(.094,.163,.016),M,IRON,.010)
        for yy in (-.085,-.059,-.033,-.007,.019):
            box(p,(x,yy,z+.009),(.076,.008,.004),D,SEAL)
    for yy in (-.090,.021):
        bar(p,(-.261,yy,.357),(-.385,yy,.230),.015,.019,M,IRON)
    # Engine hood on the passenger side, recessed radiator with inclined blades.
    yz(p,[(-.521,.393),(-.525,.522),(-.464,.562),(-.123,.576),(.076,.514),(.076,.388)],.087,.299)
    box(p,(.197,-.303,.569),(.182,.268,.012),D,IRON,.009)
    for j in range(10):
        yy=-.419+j*.026
        yz(p,[(yy-.007,.575),(yy+.009,.581),(yy+.010,.574),(yy-.007,.572)],.115,.276,M,IRON)
    # Lamps in armoured pockets on the front fascia and small rear lamp housings.
    for xx in (-.213,.208):
        box(p,(xx,-.547,.485),(.086,.044,.047),D,IRON,.005)
        box(p,(xx,-.571,.484),(.067,.007,.029),G,GLASS,.003)
        box(p,(xx,-.555,.510),(.098,.047,.008),P)
    # Dry air cleaner and thermally shielded exhaust stack behind the cab.
    rod(p,(.251,.066,.405),(.251,.066,.590),.041,D,SEAL,16)
    rod(p,(.251,.066,.583),(.251,.066,.600),.047,M,IRON,16)
    tube(p,[(.246,.071,.409),(.243,.122,.409),(.157,.097,.443),(.157,.097,.580)],.020,M,IRON,10)
    rod(p,(.157,.097,.527),(.157,.097,.698),.028,M,IRON,16)
    for z in (.548,.672):
        rod(p,(.157,.097,z),(.157,.097,z+.009),.031,P,STANDARD,12)
    tube(p,[(.157,.097,.695),(.157,.097,.756),(.157,.105,.775),(.157,.130,.787)],.016,M,IRON,12)
    rod(p,(.157,.127,.785),(.157,.133,.788),.0123,D,SEAL,12)
    # Fuel tank, retaining bands, filler and hinged tool chest.
    box(p,(.317,.101,.278),(.173,.299,.117),P,STANDARD,.024)
    for yy in (-.004,.204):
        box(p,(.318,yy,.278),(.177,.018,.123),M,IRON,.012)
    rod(p,(.361,.187,.335),(.361,.187,.348),.021,D,SEAL,10)
    box(p,(-.336,.180,.313),(.162,.190,.113),P,STANDARD,.010)
    box(p,(-.335,.179,.373),(.173,.20,.015),P,STANDARD,.012)
    for yy in (.122,.238):
        box(p,(-.42,yy,.345),(.009,.018,.039),M,IRON)
    # A strapped pressed-steel fuel can on an open cradle behind the cab.
    box(p,(-.157,.088,.453),(.125,.075,.156),P,STANDARD,.014)
    box(p,(-.157,.088,.379),(.146,.096,.014),M,IRON)
    tube(p,[(-.198,.083,.529),(-.190,.083,.546),(-.133,.083,.546),(-.126,.083,.529)],.006,M,IRON)
    box(p,(-.154,.087,.470),(.132,.080,.016),D,SEAL,.011)
    rod(p,(-.114,.092,.520),(-.114,.092,.535),.016,M,IRON,10)
    # Rear towing eyes, buffer, lamp protectors and bin pivot bearing blocks.
    box(p,(0,.764,.268),(.680,.077,.070),P,STANDARD,.017)
    for s in (-1,1):
        box(p,(s*.276,.805,.279),(.084,.013,.032),D,SEAL)
        box(p,(s*.278,.814,.278),(.058,.005,.018),G,GLASS)
        tube(p,[(s*.192,.790,.259),(s*.192,.834,.251),(s*.163,.845,.250),
                (s*.147,.830,.253),(s*.147,.792,.259)],.009,M,IRON,8)
        yz(p,[(.717,.310),(.790,.310),(.822,.388),(.799,.414),(.757,.399)],s*.253,s*.296,M,IRON)
    rod(p,(-.34,.783,.389),(.34,.783,.389),.023,M,IRON,16)
    # Retracted dump hoist between the frame rails and bin belly.
    rod(p,(0,.702,.286),(0,.452,.361),.037,M,IRON,12)
    rod(p,(0,.452,.361),(0,.347,.393),.022,M,POLISHED,12)
    return p


def build_bin():
    p=Part('Bin',(0,.783,.389))
    top=[(-.307,.145,.709),(.307,.145,.709),(.405,.191,.699),(.417,.832,.652),
         (.365,.900,.632),(-.365,.900,.632),(-.417,.832,.652),(-.405,.191,.699)]
    bottom=[(-.219,.285,.428),(.219,.285,.428),(.261,.311,.426),(.263,.746,.400),
            (.231,.789,.397),(-.231,.789,.397),(-.263,.746,.400),(-.261,.311,.426)]
    floor=[(x,y,z+.010) for x,y,z in bottom]
    slab(p,bottom,(0,0,.010),M,BUCKET)
    waist=[]
    for lo,hi in zip(bottom,top):
        x,y,z=Vector(lo).lerp(Vector(hi),.42)
        waist.append((x*1.119,.53+(y-.53)*1.084,z))
    waist_in=[(x*.976,.53+(y-.53)*.979,z+.003) for x,y,z in waist]
    inner=[(x*.970,.52+(y-.52)*.968,z-.002) for x,y,z in top]
    for i in range(8):
        j=(i+1)%8
        for lo,hi,ilo,ihi in ((bottom,waist,floor,waist_in),(waist,top,waist_in,inner)):
            cross_section(p,[lo[i],lo[j],hi[j],hi[i]],[ilo[i],ilo[j],ihi[j],ihi[i]],
                          P,[BINWALL,BINLINER,BINWALL,BINWALL,BINWALL,BINWALL])
        a,b=Vector(top[i]),Vector(top[j])
        # Box-section coaming, mitred at the clipped corners.
        ia,ib=Vector(inner[i]),Vector(inner[j])
        dz=Vector((0,0,.013))
        cross_section(p,[a-dz*.65,a+dz,ia+dz,ia-dz*.65],
                      [b-dz*.65,b+dz,ib+dz,ib-dz*.65],P,BINWALL)
    for s,edge in ((1,2),(-1,6)):
        a,b,c,d=[Vector(t) for t in (bottom[edge],bottom[(edge+1)%8],top[edge],top[(edge+1)%8])]
        def surf(u,v,offset=0):
            mid=Vector(waist[edge]).lerp(Vector(waist[(edge+1)%8]),u)
            surface=(a.lerp(b,u).lerp(mid,v/.42) if v<=.42 else mid.lerp(c.lerp(d,u),(v-.42)/.58))
            return surface+Vector((s*offset,0,0))
        # Raised replaceable liner-access cover, folded returns and fasteners.
        corners=[(.075,.52),(.108,.47),(.885,.47),(.925,.53),(.925,.88),(.075,.88)]
        seal=[surf(u,v,.002) for u,v in corners]
        slab(p,seal,(s*.003,0,0),D,SEAL)
        panel=[surf(.5+(u-.5)*.977,.68+(v-.68)*.944,.005) for u,v in corners]
        slab(p,panel,(s*.004,0,0),T,BINWALL)
        # The wear cover folds over the coaming, so the replaceable team-colour
        # steel is readable from directly above as well as from the side.
        fold=[(.066,.005),(.089,-.034),(.904,-.034),(.932,-.010),(.932,.005)]
        flange=[surf(u,1,offset)+Vector((0,0,.014)) for u,offset in fold]
        slab(p,flange,(0,0,.004),T,BINWALL)
        for u in (.11,.885):
            for v in (.54,.82):
                k=surf(u,v,.010)
                rod(p,k,k+Vector((s*.005,0,0)),.0067,M,IRON,6,smooth=False)
        for u in (.024,.34,.67,.974):
            h=.405
            wall=[surf(u-.013,.04,.002),surf(u+.013,.04,.002),
                  surf(u+.019,h,.002),surf(u-.019,h,.002)]
            slab(p,wall,(s*.010,0,0),P,BINWALL)
        yz(p,[(.699,.420),(.745,.386),(.795,.368),(.813,.390),(.777,.425)],s*.295,s*.331,P)
        rod(p,(s*.323,.783,.389),(s*.341,.783,.389),.027,M,IRON,14)
        rod(p,(s*.340,.783,.389),(s*.346,.783,.389),.014,M,POLISHED,8)
    # Pressed channels on the sloping front bulkhead carry stone impacts into the floor.
    def stiffener(xx,edge,out):
        b,m,t=[Vector(points[edge]) for points in (bottom,waist,top)]
        stations=(b.lerp(m,.12),m,m.lerp(t,.81))
        profile=[(v.y,v.z) for v in stations]
        profile.extend((v.y+out*.010,v.z) for v in reversed(stations))
        yz(p,profile,xx-.010,xx+.010,P,BINWALL)
    for xx in (-.199,0,.199):
        stiffener(xx,0,-1)
    # Low rolled tailgate with two exterior stiffeners and latch pins.
    for xx in (-.205,.205):
        stiffener(xx,4,1)
        rod(p,(xx-.025,.887,.566),(xx+.025,.887,.566),.009,M,IRON,10)
    for xx in (-.15,0,.15):
        bar(p,(xx,.310,.439),(xx,.753,.413),.018,.008,M,BUCKET)
    return p


def build_scoop():
    p=Part('Scoop',(0,-.044,.446))
    # One bent steel sheet. The increasing radius at the heel is visible inside.
    inside=[(-.890,.067),(-.782,.069),(-.720,.080),(-.677,.104),
            (-.646,.144),(-.628,.193),(-.613,.265),(-.605,.294)]
    outside=[(y+.009,z-.012) for y,z in inside]
    yz(p,inside+list(reversed(outside)),-.443,.443,M,BUCKET)
    # Dished cheeks and a replaceable full-width cutting edge.
    side=[(-.887,.060),(-.873,.095),(-.835,.116),(-.776,.139),(-.680,.250),
          (-.635,.299),(-.604,.305),(-.600,.258),(-.627,.127),(-.678,.066),(-.751,.050)]
    for s in (-1,1):
        yz(p,side,s*.439,s*.455,P)
        scuff=[(-.874,.071),(-.833,.088),(-.742,.084),(-.678,.109),(-.650,.143),
               (-.659,.102),(-.688,.072),(-.749,.057),(-.865,.057)]
        yz(p,scuff,s*.455,s*.458,M,BUCKET)
        for yy,zz in ((-.828,.077),(-.746,.073),(-.683,.09)):
            rod(p,(s*.458,yy,zz),(s*.461,yy,zz),.006,M,IRON,6)
    yz(p,[(-.900,.048),(-.897,.057),(-.848,.073),(-.843,.062),(-.860,.050)],-.475,.475,M,POLISHED)
    for xx in (-.371,-.224,-.076,.076,.224,.371):
        rod(p,(xx,-.854,.063),(xx,-.854,.070),.0075,M,IRON,6,smooth=False)
    bar(p,(-.454,-.609,.295),(.454,-.609,.295),.022,.018,M,BUCKET)
    # Two tapered box booms, a torque cross-tube, crowd linkage and pins.
    for s in (-1,1):
        x=s*.307
        boom=[(-.071,.405),(-.021,.421),(-.018,.460),(-.057,.481),(-.337,.505),
              (-.413,.496),(-.515,.438),(-.641,.309),(-.680,.212),(-.654,.195),
              (-.604,.243),(-.565,.319),(-.414,.420),(-.340,.445)]
        yz(p,boom,x-.018,x+.018)
        # Riveted cheek plates double the arm at its elbow.
        yz(p,[(-.459,.455),(-.408,.488),(-.329,.494),(-.287,.479),
              (-.348,.456),(-.410,.438)],x+s*.018,x+s*.024,P)
        yz(p,[(-.675,.176),(-.641,.193),(-.601,.219),(-.579,.228),
              (-.573,.202),(-.615,.155),(-.652,.136)],x-.029,x+.029,M,BUCKET)
        for yy,zz,r in ((-.044,.446,.031),(-.651,.207,.024),(-.401,.464,.017)):
            rod(p,(x-.032,yy,zz),(x+.032,yy,zz),r,M,IRON,14)
            rod(p,(x+s*.032,yy,zz),(x+s*.037,yy,zz),r*.63,P,STANDARD,10)
        a=Vector((s*.303,-.006,.358))
        b=Vector((s*.304,-.431,.473))
        for v,w,r,ma,fi in ((0,.61,.023,P,STANDARD),(.56,.64,.026,M,IRON),(.64,.97,.013,M,POLISHED)):
            rod(p,a.lerp(b,v),a.lerp(b,w),r,ma,fi,12)
        for q in (a,b):
            rod(p,(q.x-.029,q.y,q.z),(q.x+.029,q.y,q.z),.017,M,IRON,10)
        tube(p,[(s*.273,-.029,.346),(s*.266,-.065,.380),(s*.261,-.149,.399),
                (s*.263,-.182,.393),(s*.267,-.203,.386)],.0045,D,SEAL,6)
    rod(p,(-.311,-.469,.422),(.311,-.469,.422),.023,P,STANDARD,16)
    # Single central tilt cylinder mounted to the crossmember and rear bucket horn.
    a=Vector((.115,-.472,.420))
    b=Vector((.115,-.611,.272))
    rod(p,a,a.lerp(b,.58),.025,P,STANDARD,12)
    rod(p,a.lerp(b,.57),b,.013,M,POLISHED,12)
    for xx in (.091,.139):
        yz(p,[(-.643,.236),(-.616,.282),(-.592,.281),(-.585,.265),(-.623,.214)],xx-.005,xx+.005,M,BUCKET)
    rod(p,(.081,b.y,b.z),(.150,b.y,b.z),.012,M,IRON,10)
    return p


def build_load():
    p=Part('Load',(0,.53,.55))
    r=random.Random(792)
    # Low polyhedral core under a loose heap of individually fractured prisms.
    # A skirt of fractured ore fills gaps between larger individual pieces.
    vs=[]
    n=15
    for rx,ry,z in ((.222,.206,.443),(.238,.217,.503),(.174,.152,.598)):
        for i in range(n):
            a=2*PI*i/n
            v=r.uniform(.92,1.06)
            vs.append((rx*v*math.cos(a),.530+ry*v*math.sin(a),z+r.uniform(-.011,.016)))
    vs.append((-.020,.546,.637))
    fs=[tuple(reversed(range(n)))]
    for row in range(2):
        for i in range(n):
            a,b=row*n+i,row*n+(i+1)%n
            fs.extend(((a,b,b+n),(a,b+n,a+n)))
    fs.extend((2*n+i,2*n+(i+1)%n,3*n) for i in range(n))
    p.solid(vs,fs,O,OREBASE,wear=False)
    # Uneven rings bury the roots of the shards in the mound. Outside tips
    # lean towards the middle to stay inside the sloping hopper walls.
    for ring,(amount,rx,ry,base_z) in enumerate(((17,.229,.200,.487),(11,.170,.139,.546),
                                                  (6,.093,.070,.601),(2,.026,.021,.613))):
        for j in range(amount):
            a=2*PI*(j+r.uniform(-.21,.21))/amount+ring*.89
            x=rx*math.cos(a)+r.uniform(-.007,.007)
            y=.530+ry*math.sin(a)+r.uniform(-.008,.008)
            height=r.uniform(.064,.142) if ring<2 else r.uniform(.089,.148)
            rad=r.uniform(.029,.051)
            n=r.choice((4,5,5,6))
            theta=r.random()*2*PI
            lean=Vector((r.uniform(-.064,.064)-x*.13,
                         r.uniform(-.062,.062)-(y-.53)*.14,0))
            center=Vector((x,y,base_z+r.uniform(-.014,.009)))
            vs=[]
            polar=[(theta+2*PI*(k+r.uniform(-.11,.11))/n,rad*r.uniform(.80,1.15)) for k in range(n)]
            for level,scale,drift in ((0,.74,0),(.21,1,.20),(.75,.82,.75)):
                for ang,rr in polar:
                    vs.append(center+Vector((math.cos(ang)*rr*scale,math.sin(ang)*rr*scale,
                                             height*(level+r.uniform(-.086,.086))))+lean*drift)
            head=center+lean+Vector((rad*.22,-rad*.28,height))
            vs.extend([head+Vector((rad*.25,rad*.12,-height*.025)),head-Vector((rad*.25,rad*.12,0))])
            fs=[tuple(reversed(range(n)))]
            for j2 in range(2):
                fs.extend((j2*n+i,j2*n+(i+1)%n,(j2+1)*n+(i+1)%n,(j2+1)*n+i) for i in range(n))
            cap=[3*n if i<n//2 else 3*n+1 for i in range(n)]
            for i in range(n):
                k=(i+1)%n
                f=[2*n+i,2*n+k,cap[k]]
                if cap[k]!=cap[i]: f.append(cap[i])
                fs.append(f)
            p.solid(vs,fs,O,ORE,wear=False)
    return p


class Shader:
    """Small helpers for assembling ordinary Blender shader nodes."""
    def __init__(self, mat):
        self.tree=mat.node_tree
        self.tree.nodes.clear()

    def node(self,kind):
        return self.tree.nodes.new(kind)

    def put(self,node,key,value):
        sock=node.inputs[key]
        if isinstance(value,bpy.types.NodeSocket):
            self.tree.links.new(value,sock)
        else:
            sock.default_value=value

    def math(self,op,a,b=0):
        n=self.node('ShaderNodeMath')
        n.operation=op
        self.put(n,0,a)
        self.put(n,1,b)
        return n.outputs[0]

    def vector(self,op,a,b):
        n=self.node('ShaderNodeVectorMath')
        n.operation=op
        self.put(n,0,a)
        self.put(n,1,b)
        return n.outputs['Vector']

    def combine(self,x,y,z):
        n=self.node('ShaderNodeCombineXYZ')
        for i,v in enumerate((x,y,z)): self.put(n,i,v)
        return n.outputs[0]

    def separate(self,v):
        n=self.node('ShaderNodeSeparateXYZ')
        self.put(n,0,v)
        return list(n.outputs)

    def mix(self,t,a,b):
        n=self.node('ShaderNodeMixRGB')
        for i,v in enumerate((t,a,b)): self.put(n,i,v)
        return n.outputs[0]

    def noise(self,v,scale,detail=2,rough=.5):
        n=self.node('ShaderNodeTexNoise')
        self.put(n,'Vector',v)
        self.put(n,'Scale',scale)
        self.put(n,'Detail',detail)
        self.put(n,'Roughness',rough)
        return n.outputs['Fac']

    def attr(self,name,channel):
        n=self.node('ShaderNodeAttribute')
        n.attribute_name=name
        return n.outputs[channel]

    def ramp(self,x,a,b,first=0.,last=1.):
        n=self.node('ShaderNodeMapRange')
        n.clamp=True
        n.interpolation_type='SMOOTHERSTEP'
        for k,v in zip(('Value','From Min','From Max','To Min','To Max'),(x,a,b,first,last)):
            self.put(n,k,v)
        return n.outputs[0]

    def stencil(self,u,v,seed):
        # Piecewise affine field on a triangular lattice yields cut, angular blotches.
        op=self.math
        x,y=op('FLOOR',u),op('FLOOR',v)
        a,b=op('FRACT',u),op('FRACT',v)
        def sample(i,j):
            n=self.node('ShaderNodeTexWhiteNoise')
            self.put(n,'Vector',self.combine(op('ADD',x,i),op('ADD',y,j),seed))
            return n.outputs['Value']
        p,q,r,s=[sample(i,j) for i,j in ((0,0),(1,0),(0,1),(1,1))]
        terms=[op('MULTIPLY',p,op('SUBTRACT',1,op('MAXIMUM',a,b))),
               op('MULTIPLY',q,op('MAXIMUM',op('SUBTRACT',a,b),0)),
               op('MULTIPLY',r,op('MAXIMUM',op('SUBTRACT',b,a),0)),
               op('MULTIPLY',s,op('MINIMUM',a,b))]
        return op('ADD',op('ADD',*terms[:2]),op('ADD',*terms[2:]))


def make_source(mat,idx,img):
    h=Shader(mat)
    op=h.math
    pos=h.node('ShaderNodeNewGeometry').outputs['Position']
    x,y,z=h.separate(pos)
    fine=h.noise(pos,360,1.7)
    mid=h.noise(pos,39,2.2)
    large=h.noise(pos,8,2)
    tone=h.attr('pieceTone','Fac')
    kind=h.attr('surfaceType','Fac')
    def is_kind(k): return op('LESS_THAN',op('ABSOLUTE',op('SUBTRACT',kind,k)),.4)
    edgevals=h.separate(h.attr('edgeDistancesA','Vector'))+h.separate(h.attr('edgeDistancesB','Vector'))
    dist=edgevals[0]
    for v in edgevals[1:]: dist=op('MINIMUM',dist,v)
    if idx==P:
        q=op('ADD',x,op('MULTIPLY',z,.76))
        r=op('ADD',y,op('MULTIPLY',z,.59))
        u=op('ADD',op('MULTIPLY',q,7.0),op('MULTIPLY',r,2.7))
        v=op('ADD',op('MULTIPLY',r,5.7),op('MULTIPLY',q,-2.9))
        u=op('ADD',u,op('MULTIPLY',large,.41))
        v=op('ADD',v,op('MULTIPLY',mid,.105))
        olive=h.stencil(u,v,13.7)
        brown=h.stencil(op('ADD',op('MULTIPLY',v,1.14),8.3),
                         op('ADD',op('MULTIPLY',u,.89),op('MULTIPLY',v,.51)),4.17)
        color=h.mix(h.ramp(olive,.347,.370,1,0),rgb('a8a08c'),rgb('4e5138'))
        color=h.mix(h.ramp(brown,.300,.323,1,0),color,rgb('5a4632'))
        # The inside of the hopper retains paint near the rim. Repeated dumping
        # leaves a patina of rubbed steel and sand on the lower liner.
        liner=h.mix(h.ramp(large,.20,.76),rgb('625f55'),rgb('8c8573'))
        rubbed=h.ramp(z,.50,.70,.95,.52)
        color=h.mix(op('MULTIPLY',is_kind(BINLINER),rubbed),color,liner)
    elif idx==T: color=rgb('91928c')
    elif idx==D:
        color=h.mix(is_kind(TYRE),rgb('30312c'),rgb('292b2a'))
    elif idx==M:
        color=h.mix(is_kind(POLISHED),rgb('494943'),rgb('7e8079'))
        color=h.mix(is_kind(BUCKET),color,rgb('424647'))
    elif idx==G:
        color=h.mix(h.ramp(z,.47,.73),rgb('263839'),rgb('354e51'))
    else:
        color=h.mix(h.ramp(tone,.05,.97),rgb('50a394'),rgb('89d4be'))
        # Cleavage planes carry cloudy inclusions with darker, dusty roots.
        mineral=h.noise(h.vector('MULTIPLY',pos,(1.6,1,.66)),20,2.4)
        color=h.mix(h.ramp(mineral,.24,.69,.10,.59),color,rgb('3f8b80'))
        color=h.mix(h.ramp(z,.48,.71,.68,0),color,rgb('45766d'))
        color=h.mix(is_kind(OREBASE),color,h.mix(tone,rgb('49675c'),rgb('779b85')))
        vein=h.noise(h.vector('MULTIPLY',pos,(1.5,.8,5.2)),38,1.2)
        color=h.mix(h.ramp(vein,.64,.78,0,.28),color,rgb('afcdb8'))
    if idx in (P,T,M):
        # Grime just outside the abraded paint edge and patchy dark exposed steel.
        ew=op('ADD',.0009,op('MULTIPLY',mid,.0040))
        edge=h.ramp(op('DIVIDE',dist,ew),.17,1.45,1,0)
        color=h.mix(op('MULTIPLY',h.ramp(dist,.002,.013,1,0),.26),color,rgb('554f44'))
        color=h.mix(op('MULTIPLY',edge,h.ramp(fine,.28,.65,.35,.88)),color,rgb('393a36'))
        # Windblown deposits and rain marks vertically below the coaming.
        streaknoise=h.noise(h.vector('MULTIPLY',pos,(2.4,3.1,.13)),29,2.6)
        rimz=op('SUBTRACT',.721,op('MULTIPLY',y,.077))
        hang=h.ramp(op('SUBTRACT',rimz,z),.014,.228,1,0)
        streak=op('MULTIPLY',is_kind(BINWALL),op('MULTIPLY',hang,h.ramp(streaknoise,.51,.72,0,.41)))
        color=h.mix(streak,color,rgb('574e3b'))
        if idx==M:
            grain=h.noise(h.vector('MULTIPLY',pos,(8,.26,2.7)),115,1.2)
            color=h.mix(op('MULTIPLY',is_kind(BUCKET),h.ramp(grain,.58,.77,0,.44)),color,rgb('9b9a89'))
    if idx!=O:
        if idx==D:
            # Shoulder tread and lower sidewalls retain the most fine sediment.
            dust=h.ramp(z,.015,.49,.49,.11)
            dust=op('MULTIPLY',dust,h.ramp(mid,.22,.75,.31,1.15))
            dust=op('MULTIPLY',dust,h.ramp(fine,.2,.8,.50,1))
        elif idx==G: dust=h.ramp(fine,.2,.8,.012,.075)
        else:
            dust=h.ramp(z,.10,.74,.57,.055)
            dust=op('MULTIPLY',dust,h.ramp(large,.2,.8,.40,1.04))
        if idx==M:
            dust=op('MULTIPLY',dust,op('SUBTRACT',1,op('MULTIPLY',is_kind(BUCKET),.64)))
        color=h.mix(dust,color,rgb('897b65') if idx==D else rgb('a29478'))
        # A restrained darker grain breaks the paint at close range.
        color=h.mix(h.ramp(fine,.22,.79,.145,.013),color,rgb('4e493e'))
    if idx in (P,T,D,M):
        ao=h.node('ShaderNodeAmbientOcclusion')
        ao.samples=12
        ao.only_local=True
        h.put(ao,'Distance',.050)
        dirt=op('MULTIPLY',op('SUBTRACT',1,ao.outputs['AO']),.55)
        color=h.mix(dirt,color,rgb('36362f'))
    em=h.node('ShaderNodeEmission')
    h.put(em,'Color',color)
    out=h.node('ShaderNodeOutputMaterial')
    h.put(out,'Surface',em.outputs[0])
    target=h.node('ShaderNodeTexImage')
    target.image=img
    h.tree.nodes.active=target


def finish_materials(image):
    rough=[.78,.77,.89,.56,.225,.185]
    metal=[.13,.13,.03,.78,.10,.19]
    for i,mat in enumerate(materials):
        h=Shader(mat)
        bs=h.node('ShaderNodeBsdfPrincipled')
        h.put(bs,'Roughness',rough[i])
        h.put(bs,'Metallic',metal[i])
        if image:
            tex=h.node('ShaderNodeTexImage')
            tex.image=image
            tex.location=(-320,80)
            h.put(bs,'Base Color',tex.outputs['Color'])
        else:
            h.put(bs,'Base Color',rgb(('a8a08c','91928c','2a2b2a','555652','30484a','73cabb')[i]))
        if i==O:
            h.put(bs,'Emission Color',rgb('5ab9a6'))
            h.put(bs,'Emission Strength',.115)
            h.put(bs,'Transmission Weight',.18)
            h.put(bs,'IOR',1.48)
            h.put(bs,'Coat Weight',.30)
            h.put(bs,'Coat Roughness',.18)
        if i==G:
            h.put(bs,'Coat Weight',.24)
        out=h.node('ShaderNodeOutputMaterial')
        out.location=(320,0)
        h.put(out,'Surface',bs.outputs[0])
        mat.diffuse_color=rgb(('a8a08c','91928c','2a2b2a','555652','30484a','73cabb')[i])


def select_meshes():
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects: obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]


def unwrap():
    groups=[([o for o in objects if o.name in ('Body','Bin','Scoop')],(.002,.002,.638,.996)),
            ([o for o in objects if o.name.startswith('Wheel')],(.644,.261,.354,.737)),
            ([o for o in objects if o.name=='Load'],(.644,.002,.354,.255))]
    for batch,(u,v,w,h) in groups:
        bpy.ops.object.select_all(action='DESELECT')
        for obj in batch: obj.select_set(True)
        bpy.context.view_layer.objects.active=batch[0]
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(60),island_margin=.0019,
                                 margin_method='FRACTION',rotate_method='AXIS_ALIGNED',correct_aspect=True)
        bpy.ops.object.mode_set(mode='OBJECT')
        for obj in batch:
            layer=obj.data.uv_layers.active
            layer.name='Atlas'
            for loop in layer.uv:
                a,b=loop.vector
                loop.vector=(u+a*w,v+b*h)


def bake(directory):
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=1
    scene.render.bake.use_clear=True
    scene.render.bake.margin=4
    atlas=bpy.data.images.new('Ore Loader | field finish',2048,2048,alpha=False)
    atlas.colorspace_settings.name='sRGB'
    for i,mat in enumerate(materials): make_source(mat,i,atlas)
    # A single baking object lets Cycles dilate all chart boundaries together.
    bpy.ops.object.select_all(action='DESELECT')
    proxies=[]
    for obj in objects:
        proxy=obj.copy()
        proxy.data=obj.data.copy()
        bpy.context.collection.objects.link(proxy)
        matrix=obj.matrix_world.copy()
        proxy.parent=None
        proxy.matrix_world=matrix
        proxy.select_set(True)
        proxies.append(proxy)
        obj.hide_render=True
    bpy.context.view_layer.objects.active=proxies[0]
    bpy.ops.object.join()
    proxy=bpy.context.object
    try:
        bpy.ops.object.bake(type='EMIT',margin=6,margin_type='EXTEND')
    finally:
        bpy.data.objects.remove(proxy,do_unlink=True)
        for obj in objects: obj.hide_render=False
    atlas.filepath_raw=str(directory/'OreLoader_Albedo.jpg')
    atlas.file_format='JPEG'
    scene.render.image_settings.file_format='JPEG'
    scene.render.image_settings.quality=88
    # save_render controls JPEG quality. Standard transform passes scene-linear
    # colour through to the sRGB texture without the beauty render's tone mapping.
    scene.view_settings.view_transform='Standard'
    scene.view_settings.look='None'
    atlas.save_render(atlas.filepath_raw,scene=scene)
    packed=bpy.data.images.load(atlas.filepath_raw,check_existing=False)
    packed.name='OreLoader_Albedo'
    packed.pack()
    finish_materials(packed)
    bpy.data.images.remove(atlas)
    return packed


def preview():
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=48
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=6
    scene.render.resolution_x,scene.render.resolution_y=1280,1024
    scene.render.resolution_percentage=100
    scene.render.film_transparent=False
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=.38
    # Compact noon shadows, with a cooler skylight in their penumbrae.
    world=bpy.data.worlds.new('Desert skylight')
    scene.world=world
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.69,.78,.90,1)
    bg.inputs[1].default_value=.41
    light=bpy.data.lights.new('Noon','SUN')
    light.energy=3.7
    light.angle=math.radians(3.0)
    light.color=(1,.938,.82)
    sun=bpy.data.objects.new('Noon',light)
    scene.collection.objects.link(sun)
    sun.rotation_euler=Vector((.54,.26,-1)).to_track_quat('-Z','Y').to_euler()
    ground=bpy.data.materials.new('Preview ground')
    ground.use_nodes=True
    h=Shader(ground)
    pos=h.node('ShaderNodeNewGeometry').outputs['Position']
    lo=h.noise(pos,1.7,4.0,.62)
    gr=h.noise(pos,149,2.0)
    fine=h.noise(pos,620,1.5)
    col=h.mix(h.ramp(lo,.23,.76),rgb('9d835f'),rgb('bda47d'))
    col=h.mix(h.ramp(gr,.22,.75,.06,.22),col,rgb('8c7554'))
    col=h.mix(h.ramp(fine,.36,.72,0,.18),col,rgb('d3bd97'))
    # Windrows of coarse sand are shallow and cross the field obliquely.
    wave=h.noise(h.vector('MULTIPLY',pos,(.8,3.2,1)),11,2.3)
    col=h.mix(h.ramp(wave,.52,.79,0,.12),col,rgb('7f6648'))
    bump=h.node('ShaderNodeBump')
    h.put(bump,'Height',h.math('ADD',gr,h.math('MULTIPLY',fine,.24)))
    h.put(bump,'Strength',.23)
    h.put(bump,'Distance',.0018)
    bs=h.node('ShaderNodeBsdfPrincipled')
    h.put(bs,'Base Color',col)
    h.put(bs,'Normal',bump.outputs[0])
    h.put(bs,'Roughness',.96)
    out=h.node('ShaderNodeOutputMaterial')
    h.put(out,'Surface',bs.outputs[0])
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.001))
    plane=bpy.context.object
    plane.name='Desert floor'
    plane.data.materials.append(ground)
    # A sparse scatter of embedded shale fragments gives the terrain its scale.
    r=random.Random(75)
    verts,faces,pebble_colors=[],[],[]
    for j in range(1750):
        x,y=r.uniform(-2.5,2.5),r.uniform(-2.5,2.5)
        if abs(x)<.49 and abs(y)<.92: continue
        radius=.0020+.018*r.random()**4
        aspect=r.uniform(.43,.96)
        spin=r.random()*PI
        n=r.choice((4,5,6))
        idx=len(verts)
        for k in range(n):
            ang=(k+r.uniform(-.17,.17))*2*PI/n
            u=radius*math.cos(ang)
            v=radius*aspect*math.sin(ang)
            verts.append((x+u*math.cos(spin)-v*math.sin(spin),y+u*math.sin(spin)+v*math.cos(spin),-.0015))
        verts.append((x+radius*.13,y+radius*.12,radius*r.uniform(.23,.57)-.001))
        tint=r.randrange(3)
        for k in range(n):
            faces.append((idx+k,idx+(k+1)%n,idx+n))
            pebble_colors.append(tint)
    mesh=bpy.data.meshes.new('Sand gravel')
    mesh.from_pydata(verts,[],faces)
    gravel=bpy.data.objects.new('Sand gravel',mesh)
    scene.collection.objects.link(gravel)
    for col in ('aa9676','9d8768','baa685'):
        mat=bpy.data.materials.new('Aggregate')
        mat.diffuse_color=rgb(col)
        mat.use_nodes=True
        surface=mat.node_tree.nodes.get('Principled BSDF')
        surface.inputs['Base Color'].default_value=rgb(col)
        surface.inputs['Roughness'].default_value=.92
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index',pebble_colors)
    camera=bpy.data.cameras.new('Field view')
    cam=bpy.data.objects.new('Field view',camera)
    scene.collection.objects.link(cam)
    yaw,elev=math.radians(53),math.radians(50)
    direction=Vector((-math.sin(yaw)*math.cos(elev),-math.cos(yaw)*math.cos(elev),math.sin(elev)))
    orientation=(-direction).to_track_quat('-Z','Y')
    cam.rotation_euler=orientation.to_euler()
    right,up=orientation@Vector((1,0,0)),orientation@Vector((0,1,0))
    verts=[obj.matrix_world@v.co for obj in objects for v in obj.data.vertices]
    xx,yy=[v.dot(right) for v in verts],[v.dot(up) for v in verts]
    center=right*((min(xx)+max(xx))/2)+up*((min(yy)+max(yy))/2)
    cam.location=center+direction*5
    camera.type='ORTHO'
    aspect=scene.render.resolution_x/scene.render.resolution_y
    camera.ortho_scale=max(max(xx)-min(xx),(max(yy)-min(yy))*aspect)*1.18
    scene.camera=cam
    scene.render.filepath=str(HERE/'preview.png')
    bpy.ops.render.render(write_still=True)


def gltf_json():
    raw=GLB.read_bytes()
    magic,version,total,n,tag=struct.unpack_from('<4sIIII',raw)
    assert magic==b'glTF' and version==2 and total==len(raw) and tag==0x4e4f534a
    return json.loads(raw[20:20+n])


def share_texture_record():
    # Blender writes one texture entry per material even when they all name
    # the same sampler and JPEG. Give game loaders one shared texture handle.
    model=gltf_json()
    entries=model.get('textures',[])
    if len(entries)<2:
        return
    assert all(entry==entries[0] for entry in entries)
    model['textures']=entries[:1]
    for mat in model['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
    original=GLB.read_bytes()
    old_json_length=struct.unpack_from('<I',original,12)[0]
    binary=original[20+old_json_length:]
    content=json.dumps(model,separators=(',',':'),ensure_ascii=False).encode('utf8')
    content+=b' '*(-len(content)%4)
    header=struct.pack('<4sIIII',b'glTF',2,20+len(content)+len(binary),len(content),0x4e4f534a)
    GLB.write_bytes(header+content+binary)


def inspect_export():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB))
    mesh_objs=[o for o in bpy.context.scene.objects if o.type=='MESH']
    vertices=[obj.matrix_world@v.co for obj in mesh_objs for v in obj.data.vertices]
    lower=[min(v[i] for v in vertices) for i in range(3)]
    upper=[max(v[i] for v in vertices) for i in range(3)]
    dimensions=[b-a for a,b in zip(lower,upper)]
    triangles={}
    for obj in mesh_objs:
        obj.data.calc_loop_triangles()
        triangles[obj.name]=len(obj.data.loop_triangles)
    parents={o.name:o.parent.name if o.parent else None for o in bpy.context.scene.objects}
    model=gltf_json()
    images=model.get('images',[])
    mat_names=[m['name'] for m in model['materials']]
    count=sum(triangles.values())
    size=GLB.stat().st_size
    report={'triangles':count,'per_mesh':triangles,'bounding_box_blender':[lower,upper],
            'width_length_height':dimensions,'objects_and_parents':parents,'materials':mat_names,
            'bytes':size,'images':images}
    print(json.dumps(report,indent=2),flush=True)
    assert 8000<=count<=14000 and size<3000000
    assert all(abs(actual-target)<.02 for actual,target in zip(dimensions,(.95,1.80,.80)))
    assert abs(lower[0]+upper[0])<.02 and abs(lower[1]+upper[1])<.02 and abs(lower[2])<.002
    assert set(mat_names)==set(NAMES)
    assert parents['OreLoader'] is None and parents['Load']=='Bin'
    assert all(parents[name]=='OreLoader' for name in ('Body','Scoop','Bin','Wheel_FL','Wheel_FR','Wheel_RL','Wheel_RR'))
    assert len(parents)==9 and not model.get('animations') and not model.get('cameras')
    assert not model.get('extensions',{}).get('KHR_lights_punctual')
    for item in images:
        assert 'bufferView' in item and 'uri' not in item and item['mimeType']=='image/jpeg'
    if images:
        assert len(images)==1 and len(model['textures'])==1
        assert all(m['pbrMetallicRoughness']['baseColorTexture']['index']==0 for m in model['materials'])
        assert {(img.size[0],img.size[1]) for img in bpy.data.images if img.type=='IMAGE'} >= {(2048,2048)}
    for name,expected in [('OreLoader',(0,0,0)),('Bin',(0,.783,.389)),('Scoop',(0,-.044,.446))]:
        assert (bpy.data.objects[name].matrix_world.translation-Vector(expected)).length<.0001
    assert all(len(o.data.uv_layers)==1 for o in mesh_objs)
    raw_count=sum(model['accessors'][prim['indices']]['count']//3
                  for mesh in model['meshes'] for prim in mesh['primitives'])
    assert raw_count==count
    # Identify the most forward point in Blender and the corresponding glTF coordinate.
    scoop=bpy.data.objects['Scoop']
    front=min((scoop.matrix_world@v.co).y for v in scoop.data.vertices)
    assert abs(front+.9)<.001
    # Count first-hit material coverage on a 0.01-tile overhead sampling grid.
    deps=bpy.context.evaluated_depsgraph_get()
    seen=team=0
    for j in range(181):
        for i in range(96):
            start=Vector((-.48+(i+.5)*.01,-.90+(j+.5)*.01,1.1))
            hit,_,_,face,obj,_=bpy.context.scene.ray_cast(deps,start,Vector((0,0,-1)))
            if hit:
                seen+=1
                team+=obj.data.materials[obj.data.polygons[face].material_index].name=='TeamColor'
    team_percent=100*team/seen
    print(f'Overhead TeamColor coverage: {team_percent:.2f}%',flush=True)
    assert 10<=team_percent<=20
    formatted=lambda vals:', '.join(f'{v:.5f}' for v in vals)
    notes=['# Ore Loader','',
           'Original light, unarmed four-wheel crystal harvester. One Blender unit equals one game tile.','',
           '## Verified export','',
           f'- Blender {bpy.app.version_string}, fresh factory-startup glTF import.',
           f'- {count:,} triangles. Binary glTF size {size:,} bytes ({size/1000000:.3f} MB).',
           f'- Length {dimensions[1]:.5f}, width {dimensions[0]:.5f}, height {dimensions[2]:.5f} tiles.',
           f'- Blender bounds ({formatted(lower)}) to ({formatted(upper)}).',
           '- Scoop forward is Blender −Y and glTF +Z. The root origin is at ground centre.',
           '- Single UV layer on every mesh. No animation, cameras or lights in the GLB.','',
           '## Scene graph','',
           '| Object | Parent | Triangles |','|---|---|---:|']
    for name in ('OreLoader','Body','Wheel_FL','Wheel_FR','Wheel_RL','Wheel_RR','Scoop','Bin','Load'):
        notes.append(f'| `{name}` | {parents[name] or "—"} | {triangles.get(name,0):,} |')
    notes+=['','The bin hinge is at Blender (0, 0.783, 0.389). The scoop arms pivot at (0, −0.044, 0.446). '
            'Both rotate about their local X axis. Hide or show the entire load through the `Load` node.','',
            '## Materials and finish','',
            ', '.join('`'+m+'`' for m in NAMES)+'.',
            f'The grey roof stampings and folded hopper side covers use `TeamColor`, covering {team_percent:.1f}% of the top-view silhouette. '
            'The game can multiply the base colour by its team tint. The crystal heap uses `Ore` with faint emission.','']
    if images:
        view=images[0]['bufferView']
        notes += [f'The shared base-colour atlas is a baked 2048 × 2048 sRGB JPEG, quality 88. '
                  f'The image is embedded in buffer view {view} ({model["bufferViews"][view]["byteLength"]:,} bytes) '
                  'and has no URI. Roughness and metallic response use per-material factors.','',
                  'All required export checks passed.']
    else:
        notes += ['Texture baking failed. The export uses fallback flat PBR colours.']
    notes+=['','## Rebuild','','Run from this directory. The script also renders the 50° front three-quarter preview.','',
            '```sh','/opt/homebrew/bin/blender -b --factory-startup --python build_harvester.py','```','']
    NOTES.write_text('\n'.join(notes))


def main():
    NOTES.write_text('# Ore Loader\n\nBuilding the asset. Verified dimensions and export statistics will follow.\n')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name in NAMES:
        mat=bpy.data.materials.new(name)
        mat.use_nodes=True
        materials.append(mat)
    root=bpy.data.objects.new('OreLoader',None)
    bpy.context.collection.objects.link(root)
    bin_obj=None
    for part in (build_body(),build_bin(),build_scoop(),build_load(),
                 wheel(-1,-.39,'Wheel_FL'),wheel(1,-.39,'Wheel_FR'),
                 wheel(-1,.55,'Wheel_RL'),wheel(1,.55,'Wheel_RR')):
        obj=part.make()
        if obj.name=='Bin': bin_obj=obj
        if obj.name=='Load':
            obj.parent=bin_obj
            obj.location-=bin_obj.location
        else: obj.parent=root
        if obj.name.startswith('Wheel'):
            obj.location.z=-min(v.co.z for v in obj.data.vertices)
    bpy.context.view_layer.update()
    print('Geometry ready. Unwrapping shared atlas.',flush=True)
    unwrap()
    print('UVs ready. Baking albedo.',flush=True)
    with tempfile.TemporaryDirectory(dir=HERE,prefix='.ore-bake-') as temp:
        try:
            bake(Path(temp))
        except RuntimeError as error:
            print('Albedo bake failed:',error,flush=True)
            finish_materials(None)
        for obj in objects:
            for name in ('edgeDistancesA','edgeDistancesB','surfaceType','pieceTone'):
                obj.data.attributes.remove(obj.data.attributes[name])
        select_meshes()
        root.select_set(True)
        bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',use_selection=True,
                                  export_yup=True,export_apply=True,export_animations=False,
                                  export_keep_originals=False,export_image_format='JPEG',export_jpeg_quality=88,
                                  export_materials='EXPORT',export_cameras=False,export_lights=False,
                                  export_vertex_color='NONE',export_attributes=False)
    share_texture_record()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1','--python',
                    str(Path(__file__).resolve()),'--','--verify'],cwd=HERE,check=True)
    print('Verified GLB. Rendering preview.',flush=True)
    preview()


if __name__=='__main__':
    if '--verify' in sys.argv: inspect_export()
    else: main()
