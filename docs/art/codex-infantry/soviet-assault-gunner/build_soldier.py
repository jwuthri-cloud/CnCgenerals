"""Build the Assault Gunner, including its shared UV atlas, animation and proof render.
Run with Blender 5.3.1 from this directory. No third-party dependencies.
"""
import bpy
import math
import os
import sys
import struct
import json
import zlib
import random
import tempfile
from pathlib import Path
from collections import Counter
from mathutils import Vector, Matrix

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
B = bpy
V = Vector
pi = math.pi
sin, cos = math.sin, math.cos
rad = math.radians
clamp = lambda x, lo, hi: min(max(x, lo), hi)
def mix(a, b, t):
    return a * (1-t) + b*t

def v(x,y,z):
    return V((x,y,z))

def unit(p):
    return V(p).normalized()

def ring(n, rx, ry, z, x=0, y=0, warp=None):
    out=[]
    for i in range(n):
        t = pi + 2*pi*i/n
        p=v(x+rx*sin(t),y-ry*cos(t),z)
        out.append(p if warp is None else p+warp(t))
    return out

def chamfer(w,d,b=.16):
    a,h=w/2,d/2
    k=min(w,d)*b
    return [(-a+k,h),(-a,h-k),(-a,-h+k),(-a+k,-h),(a-k,-h),(a,-h+k),(a,h-k),(a-k,h)]

def solve_joint(a, b, upper, lower, pole):
    delta = b-a
    span=delta.length
    ax=unit(delta)
    mid=clamp((upper**2-lower**2+span**2)/(2*span),0,upper)
    height=math.sqrt(max(0,upper**2-mid**2))
    radial=unit(pole - ax*pole.dot(ax))
    return a+ax*mid+radial*height

class Surface:
    def __init__(self, w,h, appearance, role, name):
        self.w=max(w,.009)
        self.h=max(h,.009)
        self.appearance=appearance
        self.role=role
        self.name=name
        self.rect=None

verts=[]; weights=[]; faces=[]; face_data=[]; surfaces=[]
group_tris=Counter()
MATS=['Uniform','Gear','Skin','Dark','TeamColor']
class Swatch:
    def __init__(self, material, color, kind):
        self.mat=material; self.color=color; self.kind=kind

palette={}
def sw(name, mat, hexcol, kind):
    palette[name]=Swatch(mat,tuple(bytes.fromhex(hexcol)),kind)
sw('fatigues','Uniform','5e6148','cloth')
sw('sleeve','Uniform','696a50','cloth')
sw('trouser','Uniform','5a6047','cloth')
sw('gaiter','Uniform','62614b','dustcloth')
sw('knee','Gear','686852','canvas')
sw('web','Gear','535540','web')
sw('edging','Gear','393e31','edge')
sw('vest','Gear','454934','canvas')
sw('pocket','Gear','626347','canvas')
sw('flap','Gear','727258','canvas')
sw('bag','Gear','565c43','canvas')
sw('armor','Gear','42452f','paint')
sw('visor','Gear','484c37','paint')
sw('visorlip','Gear','353a30','metal')
sw('band','TeamColor','f4f2eb','team')
sw('pad','TeamColor','f7f5ee','team')
sw('face','Skin','9e7961','skin')
sw('lip','Skin','916a58','skin')
sw('nose','Skin','a68168','skin')
sw('leather','Dark','292c2a','boot')
sw('rubber','Dark','292c29','rubber')
sw('bootfront','Dark','30332d','boot')
sw('lace','Dark','535346','web')
sw('glove','Dark','40423a','glove')
sw('metal','Dark','2e2f2c','metal')
sw('slide','Dark','424541','metal')
sw('hole','Dark','232622','rubber')
sw('stock','Dark','32322c','rubber')
sw('case','Gear','595b3d','paint')
sw('edgepaint','Gear','595b41','paint')
sw('recess','Dark','131612','rubber')
sw('oxide','Dark','22241f','metal')
sw('glass','Dark','293332','glass')
sw('hardware','Dark','595b50','metal')

def add_face(ids,uvs,island,mat,smooth,name):
    faces.append(tuple(ids))
    face_data.append((uvs,island,MATS.index(palette[mat].mat),smooth))
    group_tris[name]+=len(ids)-2

def patch_surface(points,ids,style,name,smooth=False):
    normal=V((0,0,0))
    for i,p in enumerate(points):
        normal+=p.cross(points[(i+1)%len(points)])
    if normal.length<1e-8: return
    normal.normalize()
    candidates = [v(1,0,0), v(0,1,0), v(0,0,1)]
    candidates.sort(key=lambda a: abs(normal.dot(a)))
    ex=unit(candidates[0]-normal*normal.dot(candidates[0]))
    ey=normal.cross(ex)
    xy=[(p.dot(ex),p.dot(ey)) for p in points]
    xmin,ymin=map(min,zip(*xy)); xmax,ymax=map(max,zip(*xy))
    w=max(.0001,xmax-xmin); h=max(.0001,ymax-ymin)
    island=Surface(w,h,style,'cap',name); surfaces.append(island)
    add_face(ids,[((x-xmin)/w,(y-ymin)/h) for x,y in xy],island,style,smooth,name)

def loft(name,rings,style,bone,smooth=True,caps=True,flip=False,rowstyles=None):
    rings=[[V(p) for p in row] for row in rings]
    n=len(rings[0]); nr=len(rings)
    # Both ends of these sleeves and straps terminate inside larger solids.
    open_ends={'combat trousers','bloused lower legs','upper tunic sleeve','creased forearm',
               'neck','shoulder retaining strap','helmet recognition band',
               'tunic','jacket skirt','load belt','nose','cross laces','ballistic carrier','high collar','helmet chinstrap','pouch keeper','chest webbing','carrier shoulder yoke','pack webbing','helmet rim'}
    if name in open_ends: caps=False
    end_vector=sum(rings[-1],v(0,0,0))/n-sum(rings[0],v(0,0,0))/n
    area=sum((a.cross(rings[0][(i+1)%n]) for i,a in enumerate(rings[0])),v(0,0,0))
    if abs(area.dot(end_vector))>1e-9: flip=area.dot(end_vector)<0
    if name in ('muzzle shade','muzzle lip'): flip=False
    ids=[]
    for j,row in enumerate(rings):
        start=len(verts); verts.extend(row)
        weights.extend([bone[j] if isinstance(bone,list) else bone]*n)
        ids.append(list(range(start,start+n)))
    distances=[sum((r[(i+1)%n]-r[i]).length for r in rings)/nr for i in range(n)]
    width=sum(distances); us=[0]
    for d in distances: us.append(us[-1]+d/width)
    vs=[0]
    for a,b in zip(rings,rings[1:]):
        vs.append(vs[-1]+sum((p-q).length for p,q in zip(a,b))/n)
    height=max(vs[-1],.001)
    islands={}
    for j in range(nr-1):
        style_j=style if rowstyles is None else rowstyles[j]
        if style_j not in islands:
            islands[style_j]=Surface(width,height,style_j,'wall',name); surfaces.append(islands[style_j])
        for i in range(n):
            if n==4 and i==0 and name in {'helmet chinstrap','visor lower bead','carrier shoulder yoke','pack webbing','pouch keeper','chest webbing'}:
                continue
            k=(i+1)%n
            corners=[ids[j][i],ids[j][k],ids[j+1][k],ids[j+1][i]]
            uvs=[(us[i],vs[j]/height),(us[i+1],vs[j]/height),(us[i+1],vs[j+1]/height),(us[i],vs[j+1]/height)]
            if flip: corners.reverse(); uvs.reverse()
            add_face(corners,uvs,islands[style_j],style_j,smooth,name)
    top_only={'pressed helmet shell','leather field boot','shoulder armor','pauldron padded edge',
              'front utility pouch','shoulder slider','slider web','thigh cargo pocket','pouch lid',
              'cargo storm flap','pack ladder lock','pack top flap','pack pocket flap','belt kit flap',
              'boot tongue','kneecap insert','visor pivot mount','visor pivot cap','helmet rim'}
    if caps:
        for j,reverse in [(0,not flip),(-1,flip)]:
            if j==0 and name in top_only:continue
            ij=ids[j][::-1] if reverse else ids[j]
            patch_surface([verts[i] for i in ij],ij,style,name)
    return ids

def sheet(name, rows, style, bone, thickness, orientation):
    n=len(rows[0]); m=len(rows)
    width=sum((p-q).length for p,q in zip(rows[0],rows[0][1:]))
    height=sum((a[n//2]-b[n//2]).length for a,b in zip(rows,rows[1:]))
    island=Surface(width,height,style,'panel',name); surfaces.append(island)
    ids=[]
    for row in rows:
        ids.append(list(range(len(verts),len(verts)+n))); verts.extend(row); weights.extend([bone]*n)
    for j in range(m-1):
        for i in range(n-1):
            face=[ids[j][i],ids[j][i+1],ids[j+1][i+1],ids[j+1][i]]
            uv=[(i/(n-1),j/(m-1)),((i+1)/(n-1),j/(m-1)),((i+1)/(n-1),(j+1)/(m-1)),(i/(n-1),(j+1)/(m-1))]
            add_face(face[::orientation],uv[::orientation],island,style,True,name)
    if name in {'viewport socket','armored sight glass','toe cap seam','elbow reinforcement'}:
        return
    perimeter=ids[0]+[r[-1] for r in ids[1:]]+ids[-1][-2::-1]+[r[0] for r in ids[-2:0:-1]]
    back=[]
    for i in perimeter: back.append(len(verts)); verts.append(verts[i]+thickness); weights.append(bone)
    lengths=[(verts[perimeter[(i+1)%len(perimeter)]]-verts[j]).length for i,j in enumerate(perimeter)]
    rim_island=Surface(sum(lengths),V(thickness).length,style,'rim',name)
    surfaces.append(rim_island)
    u=0
    for k,f in enumerate(perimeter):
        l=(k+1)%len(perimeter)
        rim=[perimeter[l],f,back[k],back[l]][::orientation]
        end=u+lengths[k]/rim_island.w
        add_face(rim,[(end,0),(u,0),(u,1),(end,1)][::orientation],rim_island,style,False,name)
        u=end

def box(name,center,w,d,h,style,bone,bevel=.012, transform=None):
    c=V(center)
    b=min(bevel,w*.2,d*.2,h*.32)
    rings=[]
    sections=[(-h/2,w,d),(h/2-b,w,d),(h/2,w-1.3*b,d-1.3*b)]
    if h<.125: sections=[(-h/2,w-1.1*b,d-1.1*b),(h/2,w,d)]
    for z,a,e in sections:
        row=[v(x,y,z) for x,y in chamfer(a,e)]
        rings.append([c+(transform@p if transform else p) for p in row])
    loft(name,rings,style,bone,False)

def tube(name,start,end,radii,style,bone,n=8,smooth=True,caps=True):
    start,end=V(start),V(end)
    ax=unit(end-start); ref=v(0,-1,0) if abs(ax.y)<.88 else v(1,0,0)
    ex=unit(ref-ax*ax.dot(ref)); ey=ax.cross(ex)
    rings=[]
    for t,rx,ry in radii:
        row=[]
        for i in range(n):
            ang=2*pi*i/n;fold=0;slant=0
            if name in ('creased forearm','upper tunic sleeve'):
                fold=.0045*cos(3*ang+11*t)+.0028*sin(2*ang-19*t)
                slant=.010*sin(ang*.999+12*t)+.004*cos(2*ang)
            row.append(start+(end-start)*t+ex*((rx+fold)*cos(ang))+ey*((ry+fold)*sin(ang))+ax*slant)
        rings.append(row)
    loft(name,rings,style,bone,smooth,caps)

def rod(name,a,b,r,style,bone,n=6):
    tube(name,a,b,[(0,r,r),(1,r,r)],style,bone,n)
def poly(name,outline,thickness,style,bone):
    # The outline is ordered so that its face normal points in the extrusion direction.
    a=[V(p) for p in outline]; t=V(thickness)
    normal=sum((p.cross(a[(i+1)%len(a)]) for i,p in enumerate(a)),v(0,0,0))
    if normal.dot(t)<0: a.reverse()
    if name in {'inset','relief','visor slots'}:
        visible=[p+t for p in a]; ids=list(range(len(verts),len(verts)+len(a)))
        verts.extend(visible); weights.extend([bone]*len(a)); patch_surface(visible,ids,style,name)
    else:
        loft(name,[a,[p+t for p in a]],style,bone,False)

def stripe(name,points,width,thickness,style,bone):
    """A strip of belting following the contour of its support."""
    points=list(map(V,points)); w=V(width)*.5; e=V(thickness)
    rs=[[p-w,p+w,p+w+e,p-w+e] for p in points]
    normal=(2*w).cross(e)
    loft(name,rs,style,bone,False,flip=normal.dot(points[-1]-points[0])<0)

def horiz(name,rows,style,bone,n=12,smooth=True):
    loft(name,[ring(n,rx,ry,z,x,y) for z,rx,ry,x,y in rows],style,bone,smooth)

def disc(name,p,axis,r,l,style,bone,n=8):
    if name in ('stud','pauldron fastener','shield service rivet','pivot recess','dark socket','stamped lid','lid well','cap inset','round','round rim','shadow'):
        axis=unit(axis);ex=unit(axis.cross(v(0,0,1)) if abs(axis.z)<.9 else axis.cross(v(1,0,0)));ey=axis.cross(ex)
        center=V(p)+axis*l
        points=[center+(ex*cos(i*2*pi/n)+ey*sin(i*2*pi/n))*r for i in range(n)]
        ids=list(range(len(verts),len(verts)+n)); verts.extend(points);weights.extend([bone]*n)
        patch_surface(points,ids,style,name)
        return
    rod(name,V(p),V(p)+unit(axis)*l,r,style,bone,n)

# The right-handed soldier looks down -Y. All authored lengths below are in metres.
# One final uniform conversion puts the skinned geometry and skeleton into game tiles.
hipC=v(0,.012,.921)
chestC=v(0,-.014,1.29)
neckC=v(0,-.030,1.518)
headC=v(0,-.043,1.575)
shoulders={}; hips={}; knees={}; ankles={}; elbows={}; wrists={}
weapon_butt=v(-.170,-.153,1.147)
def gun_basis(yaw,pitch):
    yaw,pitch=rad(yaw),rad(pitch)
    f=v(sin(yaw)*cos(pitch),-cos(yaw)*cos(pitch),sin(pitch))
    side=v(cos(yaw),sin(yaw),0)
    up=side.cross(f)*-1
    return Matrix((f,side,up)).transposed()
G=gun_basis(14,-6)
def gunpos(length,width,height): return weapon_butt+G@v(length,width,height)
grips={'R':v(.172,-.044,-.103),'L':v(.336,.200,.012)}
def arm_pole(side): return v(1.36 if side=='L' else -.60,.77,-.70)
for side,s in [('R',-1),('L',1)]:
    shoulders[side]=v(s*.221,-.004,1.446)
    hips[side]=v(s*.106,.014,.921)
    ankles[side]=v(s*.174,.081 if s<0 else -.071,.141)
    knees[side]=solve_joint(hips[side],ankles[side],.410,.402,v(s*.19,-1,0))
    wrists[side]=weapon_butt+G@grips[side]
    elbows[side]=solve_joint(shoulders[side],wrists[side],.308,.281,arm_pole(side))

def along_leg(name,a,b,ringspec,style,bone,s):
    # Horizontal garment sections leave recognizable pressed folds across the leg.
    rows=[]
    for j,(t,xr,yr,dy,fold) in enumerate(ringspec):
        c=a.lerp(b,t); c.y+=dy
        def crease(th):
            return v(fold*.30*cos(2*th+.9*j),fold*.45*sin(3*th+j),
                     fold*(sin(th+.9*j)+.45*cos(2*th-j)))
        rows.append(ring(9,xr,yr,c.z,c.x,c.y,crease))
    loft(name,rows,style,bone,True,flip=(b.z<a.z))

def build_legs():
    horiz('jacket skirt',[(.800,.169,.117,0,.019),(.856,.192,.134,0,.015),(.957,.179,.126,0,.01)],'fatigues','hips',12)
    for side,s in [('R',-1),('L',1)]:
        a,k,h=ankles[side],knees[side],hips[side]
        thigh='thigh.'+side; shin='shin.'+side; foot='foot.'+side
        along_leg('combat trousers',h,k,[(-.026,.106,.114,.012,.002),(.25,.117,.111,.0,.006),(.57,.11,.099,.0,.016),(.78,.09,.089,-.006,.010),(1.07,.083,.080,0,.008)],'trouser',thigh,s)
        along_leg('bloused lower legs',k,a,[(-.08,.080,.08,0,.005),(.21,.087,.082,.002,.012),(.43,.085,.082,.012,.015),(.65,.078,.070,0,.012),(.82,.060,.056,0,.005)],'gaiter',shin,s)
        # Stitched, contoured ballistic-fabric knee reinforcements.
        z=k.z+.001
        boundary=[(-.046,.084),(.045,.081),(.070,.035),(.056,-.051),(.027,-.085),(-.040,-.079),(-.064,-.032),(-.067,.035)]
        # Domed knee pad follows the kneecap and sweeps back toward the shin.
        center=v(k.x,k.y-.106,z)
        edge=[v(k.x+xx,k.y-.094+.044*(abs(xx)/.070)**1.8+max(0,-zz)*.50,z+zz) for xx,zz in boundary]
        crown=[center+(p-center)*.76+v(0,-.012,0) for p in edge]
        loft('knee rand',[edge,crown],'web',shin,False,caps=False)
        loft('kneecap insert',[crown,[center+(p-center)*.72+v(0,-.005,.002) for p in crown]],'knee',shin,False)
        # Hard fluted greaves above the boot, with raised cheeks around the tibia.
        rows=[]
        for t,ww,r,trim in [(.143,.052,.096,.026),(.208,.078,.106,0),(.643,.066,.090,0),(.729,.050,.08,-.020)]:
            c=k.lerp(a,t)
            rows.append([c+v(u*ww,-r+.049*u*u,trim*(1-abs(u))) for u in (-1,-.51,0,.51,1)])
        sheet('shin plate',rows,'armor',shin,v(0,.019,.002),-1)
        c=h.lerp(k,.46)+v(s*.084,.005,-.005)
        box('thigh cargo pocket',c,.063,.145,.165,'pocket',thigh,.013)
        box('cargo storm flap',c+v(s*.007,-.001,.053),.068,.150,.054,'flap',thigh,.008)
        # Toe and vamp share a sculpted last, with a projecting welt and heel.
        yaw=Matrix.Rotation(rad(s*7),3,'Z')
        def last(profile):
            rows=[]
            for z,rx,ry,cy in profile:
                points=[]
                for i in range(10):
                    t=pi+2*pi*i/10
                    xx=math.copysign(abs(sin(t))**.81,sin(t))*rx
                    yy=-math.copysign(abs(cos(t))**.77,cos(t))*ry
                    points.append(v(a.x,a.y,0)+yaw@v(xx*(1-.075*yy/ry),cy+yy,z))
                rows.append(points)
            return rows
        loft('boot outsole',last([(0,.073,.143,-.045),(.012,.082,.151,-.047),(.040,.082,.151,-.047),(.047,.076,.148,-.046)]),'rubber',foot)
        loft('leather field boot',last([(.042,.077,.146,-.044),(.071,.080,.144,-.046),(.095,.074,.128,-.041),(.151,.066,.073,-.001),(.211,.065,.065,0),(.229,.068,.066,.001)]),'leather',foot)
        def bootpt(x,y,z):return v(a.x,a.y,0)+yaw@v(x,y,z)
        # Curved toe overlay, with a U-shaped double-needle seam behind the cap.
        toe=[]
        for shift in (0,.004):
            toe.append([bootpt(xx,yy+shift,zz+.002) for xx,yy,zz in
                [(-.072,-.083,.080),(-.060,-.090,.096),(-.032,-.098,.105),(0,-.100,.107),(.032,-.098,.105),(.060,-.090,.096),(.072,-.083,.080)]])
        sheet('toe cap seam',toe,'bootfront',foot,v(0,0,-.001),1)
        tongue=bootpt(0,-.065,.161)
        box('boot tongue',tongue,.074,.021,.108,'bootfront',foot,.005,yaw@Matrix.Rotation(rad(-17),3,'X'))
        for j in range(4):
            zz=.127+j*.020; yy=-.091+j*.006
            for sign in (-1,1):
                rod('cross laces',bootpt(sign*.034,yy,zz-.002),bootpt(-sign*.034,yy+.002,zz+.016),.0037,'lace',foot,3)

def build_torso():
    horiz('tunic',[(.91,.171,.128,0,.012),(1.464,.220,.116,0,-.005),(1.51,.087,.077,0,-.022)],'fatigues','chest',10)
    horiz('load belt',[(.941,.194,.150,0,.01),(1.001,.192,.15,0,.009)] ,'web','hips',12)
    # Ballistic carrier is tapered into the armholes and thick at the front plate.
    horiz('ballistic carrier',[(1.030,.209,.161,0,-.004),(1.173,.218,.169,0,-.006),(1.341,.239,.176,0,-.01),(1.431,.235,.152,0,-.009),(1.493,.117,.089,0,-.019)],'vest','chest',12)
    # Contoured ceramic insert inside a textile sleeve. The plate follows the
    # ribcage and slopes back into the shoulder straps at the collarbones.
    prs=[]
    for z,w,yf in [(1.219,.135,-.172),(1.248,.166,-.186),(1.348,.173,-.190),(1.391,.150,-.181),(1.437,.105,-.152)]:
        prs.append([v(u*w,yf+.038*(u*w/.167)**2,z-.006*u*u) for u in (-1,-.54,0,.54,1)])
    sheet('chest plate cover',prs,'vest','chest',v(0,.007,0),1)
    for row in range(1):
        z=1.349+row*.044; yf=-.194+row*.002
        # Short bartacks divide the horizontal load-bearing webbing into cells.
        for j in range(3):
            mid=(j-1)*.089
            path=[v(x,yf+.038*(x/.167)**2-.002*cos((x-mid)*34),z) for x in (mid-.043,mid,mid+.043)]
            stripe('chest webbing',path,(0,0,.018),(0,-.003,0),'web','chest')
    for s in (-1,1):
        box('shoulder slider',v(s*.141,-.159,1.416),.057,.018,.031,'hardware','chest',.003,Matrix.Rotation(rad(-32),3,'X'))
        box('slider web',v(s*.141,-.169,1.416),.038,.009,.032,'web','chest',.002,Matrix.Rotation(rad(-32),3,'X'))
    for s in (-1,1):
        stripe('carrier shoulder yoke',[(s*.161,.145,1.36),(s*.163,.089,1.461),(s*.157,.004,1.493),(s*.145,-.083,1.478),(s*.123,-.152,1.423),(s*.136,-.175,1.371)],(.054,0,0),(0,0,.006),'web','chest')
    # Broad quilted collar with a turned top edge and an open throat.
    for s in (-1,1):
        arcs=[rad(s*a) for a in (10,36,67,100,140,181)]
        def collar(rx,ry,z,rise):
            return [v(rx*sin(t),-.018-ry*cos(t),z-rise*cos(t)) for t in arcs]
        collar_rows=[collar(.186,.162,1.409,.030),collar(.176,.155,1.511,.068),
                     collar(.161,.145,1.555,.071),collar(.130,.12,1.544,.068)]
        sheet('ballistic collar',collar_rows,'armor','chest',v(-s*.005,.004,-.009),s)
    # The suspension apron hangs below the belt; its bottom edge is rounded off.
    outline=[(-.109,1.030),(.109,1.030),(.099,.925),(.057,.820),(.03,.790),(-.036,.790),(-.074,.829),(-.105,.942)]
    poly('groin guard',[v(x,-.150-(1.025-z)*.159,z) for x,z in outline],(0,-.019,0),'vest','hips')
    for x in (-.081,.081):
        c=v(x,-.173,1.237)
        rot=Matrix.Rotation(rad(14*x/.081),3,'Z')
        box('front utility pouch',c,.150,.079,.144,'pocket','chest',.012,rot)
        box('pouch lid',c+rot@v(0,-.008,.046),.156,.088,.061,'flap','chest',.008,rot)
        stripe('pouch keeper',[c+rot@v(0,-.055,.064),c+rot@v(0,-.057,.030),c+rot@v(0,-.049,.012)],rot@v(.025,0,0),rot@v(0,-.003,0),'web','chest')
    for s in (-1,1):
        c=v(.187*s,.055,.976)
        box('belt kit',c,.087,.128,.115,'bag','hips',.012)
        box('belt kit flap',c+v(s*.005,0,.037),.093,.139,.044,'pocket','hips',.008)

def build_pack():
    rows=[]
    for z,w,d,y in [(1.005,.315,.147,.184),(1.049,.393,.18,.192),(1.365,.39,.178,.181),(1.429,.342,.158,.177)]:
        rows.append([v(x,y+dy,z+.004*sin(x*16)) for x,dy in chamfer(w,d,.19)])
    loft('square field pack',rows,'bag','chest',False)
    box('pack top flap',(0,.209,1.396),.396,.149,.098,'pocket','chest',.017)
    # Two capped olive canisters in matching canvas sleeves, high on the rear pack.
    for s in (-1,1):
        x=s*.126; y=.296
        def stack(name,rows,style,caps=False):
            loft(name,[ring(12,r,r,z,x,y) for z,r in rows],style,'chest',True,caps)
        stack('canister',[(1.013,.079),(1.029,.094),(1.515,.094),(1.539,.086)],'case',True)
        stack('carrier sleeve',[(1.032,.098),(1.256,.099)],'bag')
        stack('canister binding',[(1.212,.102),(1.251,.102)],'web')
        stack('canister binding',[(1.388,.098),(1.420,.098)],'edging')
        stack('canister lid',[(1.510,.097),(1.544,.098),(1.559,.088)],'edgepaint',True)
        disc('lid well',(x,y,1.559),(0,0,1),.069,.001,'edging','chest',12)
        disc('stamped lid',(x,y,1.560),(0,0,1),.059,.001,'case','chest',12)
        box('cap grip',(x,y,1.568),.09,.023,.020,'web','chest',.005,Matrix.Rotation(rad(14*s),3,'Z'))
        box('pack ladder lock',(x,.396,1.232),.044,.011,.028,'hardware','chest',.004)

def build_head():
    horiz('neck',[(1.466,.068,.071,0,-.026),(1.583,.072,.068,0,-.042)],'face','neck',10)
    # Tapered chin, wider cheekbones and a swept jawline, with the earward edge raised.
    rows=[]
    for z,rx,ry,cy,tilt in [(1.495,.043,.046,-.093,.022),(1.513,.071,.071,-.076,.027),(1.544,.082,.086,-.066,.015),(1.580,.094,.093,-.061,.006),(1.604,.100,.094,-.058,.003),(1.641,.099,.088,-.054,.0),(1.676,.103,.096,-.053,0)]:
        rows.append(ring(14,rx,ry,z,0,cy,lambda t:v(0,0,tilt*(1-cos(t))*.6)))
    loft('face and jaw',rows,'face','head')
    # The nose uses a continuous bridge and wider alae, with a definite underside.
    horiz('nose',[(1.568,.013,.010,0,-.150),(1.577,.024,.012,0,-.159),(1.584,.020,.017,0,-.163),(1.593,.014,.016,0,-.163),(1.619,.010,.008,0,-.151),(1.630,.009,.006,0,-.145)],'nose','head',8)
    upper=[(-.028,-.150,1.552),(-.014,-.157,1.555),(0,-.159,1.553),(.014,-.157,1.555),(.028,-.150,1.552),(.012,-.156,1.550),(-.012,-.156,1.550)]
    poly('upper lip',upper,(0,-.002,0),'lip','head')
    poly('lower lip',[(-.021,-.152,1.548),(0,-.157,1.549),(.021,-.152,1.548),(.011,-.153,1.544),(-.01,-.153,1.544)],(0,-.002,0),'nose','head')
    for s in (-1,1):
        stripe('helmet chinstrap',[(s*.103,-.049,1.652),(s*.094,-.078,1.600),(s*.078,-.083,1.546),(s*.051,-.093,1.507),(s*.024,-.092,1.497)],(0,.022,.002),(s*.003,0,0),'web','head')
    # The neck skirt is open below the eye line, wraps around the occiput and flares away.
    angles=[rad(t) for t in range(62,300,20)]
    levels=[(1.659,.151,.148),(1.597,.151,.153),(1.555,.143,.151)]
    rows=[[v(rx*sin(t),-.038-ry*cos(t),z+.020*(1+cos(t))) for t in angles] for z,rx,ry in levels]
    sheet('nape armor',rows,'armor','head',v(0,-.005,0),-1)
    def helmet_ring(z,rx,ry,sweep):
        return ring(16,rx,ry,z,0,-.041,lambda t:v(0,0,sweep*cos(t)))
    specs=[(1.642,.137,.155,.022),(1.650,.151,.164,.022),(1.723,.153,.163,.006),(1.772,.143,.151,.001),(1.813,.121,.129,0),(1.839,.089,.095,0),(1.855,.049,.055,0),(1.860,.013,.015,0)]
    loft('pressed helmet shell',[helmet_ring(*r) for r in specs],'armor','head')
    loft('helmet rim',[helmet_ring(1.642,.138,.157,.022),helmet_ring(1.646,.151,.165,.022),helmet_ring(1.655,.153,.166,.021)],'visorlip','head',True,False)
    # The team band widens over the temples and narrows at the nape.
    band=[helmet_ring(1.711,.159,.170,.002),helmet_ring(1.770,.147,.156,.001),helmet_ring(1.796,.134,.144,.0)]
    for i in range(16):
        a=2*pi*i/16
        band[0][i].z+=.040*max(0,cos(a))**2-.015*sin(a)**4
        band[0][i].y-=.006*max(0,cos(a))**3
        band[2][i].z+=.009*sin(a)**2-.019*max(0,cos(a))**2
        band[2][i].x*=1-.037*sin(a)**2
        band[2][i].y+=.009*max(0,cos(a))**2
    loft('helmet recognition band',band,'band','head',True,False)
    # Closed face shield. The lower contour wraps back under the chin. The
    # viewport is raked so the dark glass still shows from the game camera.
    angles=[rad(a) for a in (-85,-68,-54,-36,-18,0,18,36,54,68,85)]
    levels=[(.129,.166,1.516,-.035),(.149,.197,1.537,-.039),
            (.171,.209,1.602,-.024),(.170,.175,1.673,.008),(.159,.162,1.693,.010)]
    def visorpt(t,level):
        rx,ry,z,dz=level
        return v(rx*sin(t),-.043-ry*cos(t),z+dz*cos(t))
    shield=[[visorpt(t,l) for t in angles] for l in levels]
    sheet('closed armored visor',shield,'visor','head',v(0,.014,-.006),1)
    def insert(name,aa,lo,hi,push,style,base=2):
        rows=[]
        for q in (lo,hi):
            level=[mix(a,b,q) for a,b in zip(levels[base],levels[base+1])]
            rows.append([visorpt(rad(t),level)+unit(v(sin(rad(t)),-cos(rad(t)),.24))*push for t in aa])
        sheet(name,rows,style,'head',v(0,.003,-.001),1)
    arc=(-63,-54,-36,-18,0,18,36,54,63)
    insert('viewport socket',arc,-.045,1.055,.005,'visorlip')
    insert('armored sight glass',(-56,-54,-36,-18,0,18,36,54,56),.082,.907,.008,'glass')
    # Short recessed slots in the turned-under chin panel.
    for i in range(-2,3):
        outline=[visorpt(rad(9*i+t),[mix(a,b,q) for a,b in zip(levels[1],levels[2])])
                 for t,q in [(-1.9,.20),(1.9,.20),(1.9,.70),(-1.9,.70)]]
        poly('visor slots',outline,(0,-.002,.0001),'hole','head')
    for s in (-1,1):
        pp=visorpt(rad(s*68),levels[2])
        disc('shield service rivet',pp,(s,-.45,0),.007,.003,'hardware','head',7)
        disc('visor pivot mount',(s*.146,-.066,1.651),(s,0,0),.035,.027,'visorlip','head',10)
        disc('visor pivot cap',(s*.173,-.066,1.651),(s,0,0),.024,.006,'hardware','head',10)
        disc('pivot recess',(s*.179,-.066,1.651),(s,0,0),.010,.0015,'hole','head',6)

def build_arms():
    for side,s in [('R',-1),('L',1)]:
        sh,el,wr=shoulders[side],elbows[side],wrists[side]
        arm='upper_arm.'+side; fore='forearm.'+side; hand='hand.'+side
        tube('upper tunic sleeve',sh,el,[(-.08,.068,.081),(.12,.083,.084),(.58,.085,.088),(.83,.085,.083),(1.06,.069,.066)],'sleeve',arm,8)
        tube('creased forearm',el,wr,[(-.10,.062,.064),(.11,.077,.077),(.38,.077,.071),(.70,.061,.060),(.97,.048,.050)],'fatigues',fore,8)
        tube('wrist closure',el,wr,[(.86,.060,.055),(.998,.057,.052),(1.047,.044,.043)],'web',fore,8)
        # A continuous closed crown stands just above the deltoid. The outside hem
        # drops lower than the armhole, with a dark padded welt beneath the plate.
        def caprow(rx,ry,z,slope):
            row=[]
            for i in range(12):
                t=2*pi*i/12;xx=cos(t);yy=sin(t)
                xx=math.copysign(abs(xx)**.84,xx); yy=math.copysign(abs(yy)**.78,yy)
                row.append(sh+v(s*(.012+rx*xx*.872),-.014+ry*yy*1.05,z+.009+(.012 if s>0 else 0)-slope*xx-.007*abs(yy)-.014*max(0,xx)*max(.0,-yy+.5)*min(1,rx/.12)))
            return row
        br=[caprow(.128,.143,-.063,.090),caprow(.135,.149,-.053,.090)]
        loft('pauldron padded edge',br,'edging',arm,True)
        plate=[caprow(.135,.150,-.051,.090),caprow(.138,.151,-.030,.078),caprow(.119,.134,.031,.047),caprow(.081,.091,.065,.024),caprow(.035,.043,.075,.009)]
        loft('shoulder armor',plate,'pad',arm,True)
        for sign in (-1,1):
            pos=caprow(.138,.151,-.030,.078)[sign]
            disc('pauldron fastener',pos,unit(v(s*.91,sign*.58,.15)),.008,.0012,'hardware',arm,7)
        # A short suspension tab links the inboard crown of each pad to its carrier.
        inn=caprow(.078,.091,.069,.024)[6]
        stripe('pauldron suspension tab',[inn+v(-s*.042,0,-.002),inn+v(-s*.017,0,.004),inn+v(s*.018,0,.005)],(0,.036,0),(0,0,.003),'web',arm)
        # Faded reinforced elbow overlays wrap the outer rear sleeve.
        d=unit(wr-el); e=unit(v(s,.36,0)-d*v(s,.36,0).dot(d)); tangent=d.cross(e)
        panel=[]
        for dist,r,w in [(-.024,.067,.042),(.025,.079,.053),(.083,.074,.051),(.116,.079,.034)]:
            panel.append([el+d*dist+e*(r-.013*abs(k))+tangent*(k*w) for k in (-1,0,1)])
        sheet('elbow reinforcement',panel,'knee',fore,-e*.002,1)
        tube('shoulder retaining strap',sh,el,[(.50,.089,.090),(.575,.089,.089)],'web',arm,8)
        # Forearm plates wrap the lateral and upper surfaces of the sleeves.
        facing=v(s,-.52,.65)
        e=unit(facing-d*d.dot(facing)); tangent=d.cross(e)
        rows=[]
        for t,r,w,turn in [(.24,.086,.05,.021),(.34,.091,.078,0),(.73,.077,.066,0),(.86,.068,.048,-.017)]:
            rows.append([el+d*(t*(wr-el).length+turn*abs(u))+e*(r-.044*u*u)+tangent*w*u for u in (-1,-.52,0,.52,1)])
        sheet('bracer',rows,'armor',fore,-e*.019,1)
        # Glove palms close around the prop. Keep both wrist seams under the cuffs.
        gp=lambda x: weapon_butt+G@V(x)
        if side=='R':
            palm=[grips[side],(.194,-.045,-.080),(.211,-.037,-.042)]
            sizes=[(.044,.037),(.049,.040),(.040,.030)]
        else:
            palm=[grips[side],(.372,.211,.006),(.398,.204,.021)]
            sizes=[(.038,.041),(.041,.049),(.029,.041)]
        palmrows=[]
        for p,(r,h) in zip(palm,sizes):
            palmrows.append([gp(V(p)+v(r*cos(2*pi*i/7),h*sin(2*pi*i/7),0)) if side=='R' else
                             gp(V(p)+v(0,r*cos(2*pi*i/7),h*sin(2*pi*i/7))) for i in range(7)])
        loft('glove palm',palmrows,'glove',hand,True)
        for j in range(4):
            if side=='L':
                z=.045-.020*j
                start=(.399,.212,z); end=(.423-.003*j,.165,z-.007)
            else:
                z=-.049-.019*j
                start=(.225,-.045,z); end=(.245-.004*j,.014,z+.004)
            tube('gloved fingers',gp(start),gp(end),[(0,.014,.014),(1,.011,.011)],'glove',hand,5)
        a,b=((.352,.209,.029),(.384,.165,.073)) if side=='L' else ((.178,-.028,-.061),(.211,.019,-.048))
        tube('glove thumb',gp(a),gp(b),[(0,.021,.020),(1,.014,.016)],'glove',hand,6)

def build_launcher():
    # Single rigid game prop. The fluted silhouette, six stamped circles,
    # open stock outline and recessed muzzle are readable from high angles.
    bone='hand.R'
    def relief(name,profile,w,style,offset=0):
        poly(name,[gunpos(x,offset-w/2,z) for x,z in profile],G@v(0,w,0),style,bone)
    def circ(x,r,z,n=16,flute=0):
        row=[]
        for i in range(n):
            a=i*2*pi/n
            rr=r-flute*max(0,cos(6*a))
            row.append(gunpos(x,rr*cos(a),z+rr*sin(a)))
        return row
    def band(name,profile,style,z=.018,n=16):
        loft(name,[circ(x,r,z,n) for x,r in profile],style,bone,True,False)
    # Folding stock with an open frame, tucked beside the hip.
    relief('stock heel',[(0,-.084),(0,.031),(.026,.032),(.037,-.089),(.010,-.094)],.052,'stock')
    relief('stock upper strut',[(.012,.012),(.014,.037),(.134,.029),(.150,.006)],.043,'slide')
    relief('stock lower strut',[(.018,-.088),(.024,-.062),(.146,-.015),(.148,-.037)],.034,'metal')
    rod('fold joint',gunpos(.136,0,-.042),gunpos(.136,0,.045),.032,'hardware',bone,8)
    relief('rear case',[(.149,.042),(.242,.061),(.320,.054),(.332,-.059),(.238,-.050),(.15,-.034)],.086,'metal')
    relief('rear grip',[(.195,-.015),(.245,-.035),(.217,-.135),(.168,-.131)],.044,'stock')
    relief('carry loop',[(.223,-.108),(.286,-.102),(.307,-.05),(.292,-.05),(.278,-.09),(.223,-.096)],.018,'metal')
    for side in (-1,1):
        for x in (.177,.255):
            disc('stud',gunpos(x,.043*side,.013),G@v(0,side,0),.010,.002,'hardware',bone,7)
    relief('side pad',[(.350,-.048),(.411,-.037),(.412,.076),(.37,.067)],.064,'stock',.167)
    z=-.042
    loft('six flute drum',[circ(x,r,z,24,f) for x,r,f in
         [(.302,.152,0),(.309,.175,0),(.338,.175,0),(.345,.172,.019),
          (.506,.172,.019),(.513,.175,0),(.540,.175,0),(.547,.152,0)]],'metal',bone,True)
    for i in range(6):
        angle=pi/6+i*pi/3
        c=gunpos(.547,.101*cos(angle),z+.101*sin(angle))
        disc('round rim',c,G@v(1,0,0),.045,.001,'hardware',bone,10)
        disc('round',c,G@v(1,0,0),.035,.002,'oxide',bone,10)
    disc('cap inset',gunpos(.548,0,z),G@v(1,0,0),.043,.002,'slide',bone,8)
    # Raised bridge over the drum, kept low so the outline stays compact.
    relief('upper bridge',[(.23,.05),(.311,.142),(.550,.142),(.607,.084),(.588,.072),(.503,.111),(.323,.111),(.287,.045)],.075,'oxide')
    relief('flat top',[(.312,.137),(.331,.155),(.496,.155),(.52,.136)],.082,'slide')
    for side in (-1,1):
        for x in (.344,.407,.47):
            disc('stud',gunpos(x,.042*side,.145),G@v(0,side,0),.006,.001,'hardware',bone,6)
    # Black inset end and a beveled rim, with a green-grey rubbed outer edge.
    band('barrel jacket',[(.535,.089),(.589,.092),(.617,.081),(.795,.081)],'metal')
    band('barrel cuff',[(.568,.096),(.606,.096),(.612,.084)],'slide')
    band('muzzle rim',[(.775,.082),(.787,.099),(.845,.099),(.859,.092)],'slide')
    band('muzzle lip',[(.859,.092),(.859,.068),(.853,.0644)],'hardware')
    mouth=[circ(x,.0644,.018) for x in (.853,.736)]
    loft('muzzle shade',mouth,'recess',bone,True,False,flip=True)
    disc('dark socket',gunpos(.735,0,.018),G@v(1,0,0),.0645,.001,'recess',bone,16)

# UV atlas --------------------------------------------------------------------
# Each cap, swept surface and open panel has its own padded rectangle. Physical
# dimensions control texel density; small fittings receive a minimum allocation.
def layout_atlas():
    def pack(density,commit=False):
        rects=[]
        for i,s in enumerate(surfaces):
            w=max(5,round(s.w*density)); h=max(5,round(s.h*density))
            turn=w<h
            if turn: w,h=h,w
            rects.append((h+4,w+4,i,turn))
        rects.sort(reverse=True)
        shelves=[]
        for h,w,i,turn in rects:
            if w>1024: return False
            candidates=[(right,ind,y,sh) for ind,(right,y,sh) in enumerate(shelves) if right+w<=1024 and sh>=h]
            if candidates:
                right,ind,y,sh=max(candidates)
                shelves[ind]=(right+w,y,sh)
            else:
                right=0; y=sum(row[2] for row in shelves)
                if y+h>1024: return False
                shelves.append((w,y,h))
            if commit: surfaces[i].rect=(right+2,y+2,w-4,h-4,turn)
        return True
    lo,hi=20,650
    while hi-lo>.3:
        d=(lo+hi)/2
        if pack(d):lo=d
        else:hi=d
    assert pack(lo,True)
    return lo

def write_png(path,w,h,pixels):
    def block(tag, data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    raw=b''.join(b'\0'+pixels[y*w*3:(y+1)*w*3] for y in range(h))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+block(b'IHDR',struct.pack('>2I5B',w,h,8,2,0,0,0))+block(b'IDAT',zlib.compress(raw,5))+block(b'IEND',b''))

def bake_contact():
    # Trace a short cosine-weighted hemisphere at a coarse grid in each
    # island. Short rays keep the shadowing local to hems, edges and recesses.
    from mathutils.bvhtree import BVHTree
    # Match the sampling diagonal of non-planar quads to the ray geometry.
    # Do not bake dark patches from the backs of overlapping cloth layers.
    tris=[]
    owners=[]
    for ids,(_,isl,_,_) in zip(faces,face_data):
        for j in range(1,len(ids)-1):
            tris.append((ids[0],ids[j],ids[j+1]))
            owners.append(isl)
    tree=BVHTree.FromPolygons(verts,tris,all_triangles=True)
    by_surface={isl:[] for isl in surfaces}
    for ids,(uv,isl,_,_) in zip(faces,face_data):
        by_surface[isl].append((ids,uv))
    def rays(normal):
        x=normal.orthogonal().normalized()
        y=normal.cross(x)
        dirs=[]
        for k in range(14):
            t=(k+.5)/14
            a=2.39996323*k
            dirs.append(normal*math.sqrt(1-t)+(x*cos(a)+y*sin(a))*math.sqrt(t))
        return dirs
    for isl,polys in by_surface.items():
        nx=max(1,round(isl.w*92));ny=max(1,round(isl.h*92))
        field=[0.]*(nx+1)*(ny+1)
        isl.ao=(nx,ny,field)
        if isl.role=='rim' or max(nx,ny)<4:continue
        for indices,uvs in polys:
            for j in range(1,len(indices)-1):
                pa,pb,pc=[verts[indices[k]] for k in (0,j,j+1)]
                (ax,ay),(bx,by),(cx,cy)=[(uvs[k][0]*nx,uvs[k][1]*ny) for k in (0,j,j+1)]
                div=(bx-ax)*(cy-ay)-(cx-ax)*(by-ay)
                if abs(div)<.000001:continue
                n=unit((pb-pa).cross(pc-pa))
                dirs=rays(n)
                for iy in range(max(0,math.ceil(min(ay,by,cy)-1e-6)),min(ny,math.floor(max(ay,by,cy)+1e-6))+1):
                    for ix in range(max(0,math.ceil(min(ax,bx,cx)-1e-6)),min(nx,math.floor(max(ax,bx,cx)+1e-6))+1):
                        b=((ix-ax)*(cy-ay)-(iy-ay)*(cx-ax))/div
                        c=((bx-ax)*(iy-ay)-(by-ay)*(ix-ax))/div
                        a=1-b-c
                        if min(a,b,c)<-1e-5:continue
                        p=pa*a+pb*b+pc*c+n*.0011
                        occ=0.
                        for direction in dirs:
                            _,hit_normal,index,dist=tree.ray_cast(p,direction,.058)
                            if dist is not None and owners[index]!=isl and hit_normal.dot(direction)<0:
                                occ+=1-dist/.058
                        field[iy*(nx+1)+ix]=occ/len(dirs)

def bake_atlas(path):
    den=layout_atlas()
    print('Atlas density',round(den),'pixels per authored metre',flush=True)
    bake_contact()
    rand=random.Random(74081)
    field=[rand.random() for i in range(128*128)]
    def noise(x,y):
        ix=math.floor(x); iy=math.floor(y); fx=x-ix; fy=y-iy
        idx=(iy%128)*128; idy=((iy+1)%128)*128
        a=ix%128; b=(ix+1)%128
        return mix(mix(field[idx+a],field[idx+b],fx),mix(field[idy+a],field[idy+b],fx),fy)
    pix=bytearray(bytes((84,85,66))*(1024**2))
    for si,island in enumerate(surfaces):
        l,t,w,h,rot=island.rect
        nx,ny,ao=island.ao
        st=palette[island.appearance]; c=st.color; kind=st.kind; nm=island.name
        seedx=rand.random()*99; seedy=rand.random()*99
        fabric=kind in ('cloth','dustcloth','web','canvas','glove')
        hard=kind in ('paint','team','metal','rubber','boot')
        for row in range(-2,h+2):
            vv=clamp((row+.5)/h,0,1)
            for col in range(-2,w+2):
                uu=clamp((col+.5)/w,0,1)
                u,vv0=(vv,uu) if rot else (uu,vv)
                x=u*island.w; y=vv0*island.h
                x0=seedx+x*15; y0=seedy+y*15
                cloud=noise(x0,y0)-.5; fleck=noise(x0*5.6,y0*5.6)-.5
                grain=rand.random()-.5
                edge=min(x,island.w-x,y,island.h-y)
                if island.role=='wall':
                    edge=min(y,island.h-y)
                if nm=='pressed helmet shell':
                    edge=1
                rim=clamp(1-edge/.009,0,1)
                blend=0; target=(152,137,104)
                shade=cloud*12+fleck*7+grain*7
                if fabric:
                    weave=sin((x+y*.16)*1660)*1.7+cos(y*1570)*1.5
                    shade+=weave+cloud*10+fleck*4
                    if kind=='web':
                        shade+=3*sin(y*1770)+3*cos(x*1700)+2*cos(x*700)
                    if kind in ('cloth','dustcloth'):
                        # The long side and inseam have paired faded lines of stitching.
                        dst=min(abs(u-q)*island.w for q in (.23,.727))
                        if dst<.006: shade+=(-9 if dst<.002 else 3+4*sin(y*950))
                        wave=math.sin(y*77+sin(x*20)+si)
                        shade+=max(0,wave-.54)*(-17)*(1+cloud)
                        wrinkle=y*91+2.6*sin(x*18+si)+1.2*cos(x*34-y*11)
                        shade+=max(0,cos(wrinkle)-.32)*(-10)+max(0,cos(wrinkle-.8)-.5)*8
                        if dst<.014 and dst>.009:shade-=4
                    if nm in ('kneecap insert','pouch lid','cargo storm flap','pack top flap','pack pocket flap','groin guard','chest plate cover') and island.role=='cap':
                        if .003<edge<.008: shade+=(-9 if edge<.005 else 6 if sin((x+y)*1550)>.0 else -3)
                    if kind=='canvas':
                        shade+=rim*(4+8*grain)
                        if nm in ('pack top flap','front utility pouch','pouch lid','cargo storm flap','thigh cargo pocket','carrier sleeve','belt kit flap'):
                            seam=min(abs(y-.012),abs(y-island.h+.012))
                            if seam<.004:
                                shade+=-17 if seam<.002 else 11
                            if nm=='pouch lid' and island.role=='wall':
                                shade-=12*(1-vv0)**4
                    blend=.05+max(0,.25+cloud)*.10
                    if kind=='dustcloth':blend+=.08+.14*vv0+max(0,fleck)*.10
                    if nm in ('kneecap insert','elbow reinforcement'):blend+=.09+.13*max(0,cos((u-.5)*pi)*cos((vv0-.5)*pi))
                    if nm in ('front utility pouch','pouch lid','thigh cargo pocket','cargo storm flap','pack outside pocket','pack pocket flap','square field pack','belt kit') and island.role=='wall':
                        if .10<vv0<.16 or .84<vv0<.91:
                            shade+=(-10 if sin(x*1190)<.3 else 9)
                        stitch=min(abs(u-q)*island.w for q in (.155,.345,.655,.845))
                        if stitch<.005:shade+=-12 if stitch<.0023 else 5
                        if nm in ('thigh cargo pocket','front utility pouch','pack outside pocket'):
                            fold=min(abs(u-q-.021*(vv0-.5))*island.w for q in (.24,.51,.76))
                            shade-=max(0,1-fold/.017)*16
                if hard:
                    shade+=rim*max(0,8+fleck*26)+cloud*7
                    if kind=='team':
                        target=(168,163,143); blend=.07+.10*max(0,cloud+.5)
                        shade=cloud*25+fleck*16+grain*11-rim*12
                        if nm=='shoulder armor' and island.role=='wall':
                            # Bound outer edge, paired rows of sun-bleached saddle stitching.
                            d=vv0-.19-.025*cos(u*4*pi)
                            shade-=53*max(0,1-abs(d)/.034)
                            shade+=12*max(0,1-abs(d-.040)/.022)
                            if abs(d-.077)<.015:shade-=8+7*sin(x*1000)
                            shade-=28*max(0,1-vv0/.34)
                            blend+=.18*max(0,1-vv0/.42)
                        if nm=='shoulder armor' and island.role=='wall':
                            scuff=noise(x0*7,y0*7)
                            shade+=max(0,scuff-.60)*87*max(.1,1-vv0)
                        if nm=='helmet recognition band':
                            shade+=2.0*sin(x*1490)
                            if min(vv0,1-vv0)<.10:shade-=39 if sin(x*690)<.3 else 16
                            shade-=24*max(0,1-abs(u-.169)*120)
                    elif kind in ('boot','rubber') and nm.startswith(('boot','leather field')):
                        blend=.032+(1-vv0)*.085+max(0,cloud+.22)*.16
                        if nm=='leather field boot' and island.role=='wall':
                            dt=abs(u-.5);vamp=.245-.63*dt
                            if dt<.28:
                                e=vv0-vamp
                                if abs(e)<.024: shade-=14*(1-abs(e)/.024)
                                if .022<e<.051:shade+=10 if sin(x*1070)>.05 else -9
                                if e<-.025:shade+=3
                            side_seam=abs(dt-.27-.058*sin(vv0*4))
                            if side_seam<.016:shade-=14*max(0,1-side_seam/.016)
                        if nm=='boot outsole' and island.role=='wall':
                            shade-=12*max(0,cos((x*.94+y*.45)*400))*(1-vv0)
                    elif kind=='paint':blend=.045+max(0,cloud+.12)*.09
                if kind=='skin':
                    shade=cloud*6+fleck*5+grain*4
                    if nm=='face and jaw' and island.role=='wall':
                        stubble=max(0,1-vv0/.38)*(.35+.65*min(1,abs(u-.50)*10))
                        shade-=stubble*(12+12*grain)
                        blend=stubble*.13;target=(87,82,70)
                if kind=='glass':
                    # Diffuse sky reflection under a rubber gasket, without gloss.
                    light=max(0,1-abs(.29+.62*(u-.5)-vv0)*4)**2
                    shade=4*cloud+33*vv0+14*math.cos(u*7)+3*grain-19*rim+light*22
                if nm in ('shin plate','bracer','closed armored visor','ballistic collar') and island.role=='rim':
                    shade-=22*vv0
                if nm in ('shin plate','bracer') and island.role=='panel':
                    d=min(x,island.w-x, y,island.h-y)
                    shade+=max(0,1-abs(.009-d)*210)*(-24)+12*rim
                    relief=min(abs(u-.29),abs(u-.71))+.17*abs(.44-vv0)**2
                    f=clamp((.36-abs(.48-vv0))*15,0,1)
                    shade+=f*(14*max(0,1-abs(relief-.024)*52)-27*max(0,1-relief*54))
                    if nm=='shin plate':blend+=.07+.12*vv0+max(0,cloud)*.13
                if nm in ('muzzle rim','barrel cuff','canister binding','canister lid'):
                    shade-=16*max(0,1-abs(.70-vv0)*11)
                    shade+=14*max(0,1-abs(.85-vv0)*10)
                if nm=='barrel jacket':
                    d=abs((u*16+.5)%1-.5)
                    shade-=20*max(0,1-d*6)*clamp((.24-abs(vv0-.62))*27,0,1)
                if nm=='pressed helmet shell':shade*=.50+.57*(1-vv0)
                if nm=='flat top' and island.role=='wall':
                    shade-=17*clamp((cos(x*302)-.23)*4,0,1)
                if nm in ('muzzle shade','dark socket'):shade=2*grain-8*vv0
                if nm=='six flute drum' and island.role=='wall':
                    d=min(vv0,1-vv0)
                    if d<.217:
                        shade+=21-21*max(0,1-abs(.16-d)*58)+15*max(0,1-abs(.075-d)*43)
                    else:
                        shade-=10*cos(6*u*2*pi)+20*max(0,1-abs((6*u+.5)%1-.5)*11)
                        slot=abs((6*u)%1-.5)
                        if abs(.5-vv0)<.155 and slot<.145:
                            shade+=-10 if slot<.105 else 6
                if kind in ('paint','metal'):
                    worn=clamp(1-edge/.007,0,1)*max(0,.2+fleck+.45*cloud)
                    shade+=worn*57
                    line=abs(sin(158*x+247*y+5*cloud))
                    if line<.17 and fleck>.19:shade+=12+grain*15
                # The unit wears plain fatigues; irregular fading is more legible than a busy print.
                gx=u*nx;gy=vv0*ny
                ix=min(int(gx),nx-1);iy=min(int(gy),ny-1);j=iy*(nx+1)+ix
                occ=mix(mix(ao[j],ao[j+1],gx-ix),mix(ao[j+nx+1],ao[j+nx+2],gx-ix),gy-iy)
                light=1-(.18 if kind=='team' else .235)*occ
                colr=tuple(int(clamp(mix(c[k]+shade,target[k],blend)*light,0,255)) for k in range(3))
                ii=((t+row)*1024+l+col)*3; pix[ii:ii+3]=bytes(colr)
    write_png(path,1024,1024,pix)

def linear(c):
    c=c/255
    return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4

def make_materials(image):
    mats=[]
    for name,rough in zip(MATS,[.88,.83,.82,.78,.82]):
        m=B.data.materials.new(name); m.use_nodes=True
        tree=m.node_tree
        p=tree.nodes.get('Principled BSDF')
        p.inputs['Roughness'].default_value=rough
        p.inputs['Specular IOR Level'].default_value=.28
        tex=tree.nodes.new('ShaderNodeTexImage');tex.image=image; tex.location=(-640,260)
        tex.label='Baked color · 1024²'
        if name=='TeamColor':
            mult=tree.nodes.new('ShaderNodeMixRGB'); mult.blend_type='MULTIPLY';mult.inputs[0].default_value=1
            mult.inputs[2].default_value=(*([linear(154)]*3),1)
            mult.location=(-330,270); tree.links.new(tex.outputs['Color'],mult.inputs[1]);tree.links.new(mult.outputs[0],p.inputs['Base Color'])
        else:tree.links.new(tex.outputs['Color'],p.inputs['Base Color'])
        mats.append(m)
    return mats

def build_rig(scale):
    bones={}
    bones['hips']=(hipC,v(0,.01,1.067),None)
    bones['spine']=(v(0,.01,1.067),chestC,'hips')
    bones['chest']=(chestC,neckC,'spine')
    bones['neck']=(neckC,headC,'chest')
    bones['head']=(headC,v(0,-.04,1.837),'neck')
    for side in ('R','L'):
        def bone(n,a,b,p): bones[n+'.'+side]=(a,b,p)
        so,el,wr=shoulders[side],elbows[side],wrists[side]
        th,kn,an=hips[side],knees[side],ankles[side]
        bone('upper_arm',so,el,'chest');bone('forearm',el,wr,'upper_arm.'+side)
        bone('hand',wr,wr+G@v(.049,0,.028),'forearm.'+side)
        bone('thigh',th,kn,'hips');bone('shin',kn,an,'thigh.'+side)
        bone('foot',an,an+v(0,-.148,-.079),'shin.'+side)
    root=B.data.objects.new('Soldier',None);B.context.collection.objects.link(root)
    data=B.data.armatures.new('Assault Gunner skeleton')
    rig=B.data.objects.new('Rig',data);B.context.collection.objects.link(rig)
    rig.parent=root; B.context.view_layer.objects.active=rig;rig.select_set(True)
    B.ops.object.mode_set(mode='EDIT')
    for name,(a,b,parent) in bones.items():
        eb=data.edit_bones.new(name);eb.head=a*scale;eb.tail=b*scale
        if parent: eb.parent=data.edit_bones[parent]
    B.ops.object.mode_set(mode='OBJECT')
    return root,rig,bones

def build_mesh(rig,scale,mats):
    mesh=B.data.meshes.new('Assault Gunner geometry')
    mesh.from_pydata([p*scale for p in verts],[],faces);mesh.update()
    obj=B.data.objects.new('Assault Gunner',mesh);B.context.collection.objects.link(obj);obj.parent=rig
    for m in mats:mesh.materials.append(m)
    uv=mesh.uv_layers.new(name='Field atlas')
    for poly_,(coords,isl,mat,smooth) in zip(mesh.polygons,face_data):
        l,t,w,h,rot=isl.rect
        for idx,(u,vv) in zip(poly_.loop_indices,coords):
            if rot: u,vv=vv,u
            uv.data[idx].uv=((l+u*w)/1024,1-(t+vv*h)/1024)
        poly_.material_index=mat;poly_.use_smooth=smooth
    grps={b:obj.vertex_groups.new(name=b) for b in dict.fromkeys(weights)}
    for b in grps: grps[b].add([i for i,bone in enumerate(weights) if bone==b],1,'REPLACE')
    mesh.calc_loop_triangles()
    assert len(mesh.loop_triangles)==sum(group_tris.values())<=6000
    mod=obj.modifiers.new('Skeletal deformation','ARMATURE');mod.object=rig
    return obj

# All transforms below deform the rest skeleton in armature space. Solve the
# two arms against the same moving launcher, so the support hand stays in contact.
def translate(p):return Matrix.Translation(V(p))
def pivot(point,rot):return translate(point)@rot.to_4x4()@translate(-point)
def align(source,target,a,b):
    q=unit(b-a).rotation_difference(unit(target-source))
    return translate(source)@q.to_matrix().to_4x4()@translate(-a)
def rotate(axis,deg): return Matrix.Rotation(rad(deg),3,axis)
def make_animation(rig,bones,scale):
    scene=B.context.scene
    rig.animation_data_create()
    soles={side:[p-ankles[side] for p,b in zip(verts,weights) if b=='foot.'+side and p.z<.001] for side in ('R','L')}
    for clip,frames in [('idle',48),('walk',24),('fire',12)]:
        action=B.data.actions.new(clip);action.use_fake_user=True
        rig.animation_data.action=action
        prev={}
        for frame in range(frames+1):
            t=(frame%frames)/frames;p=2*pi*t
            if clip=='idle':
                shift=v(.009*sin(p),.002*(1-cos(p)),.003*(1-cos(p)))
                pelvis=rotate('Y',.65*sin(p))
                back=rotate('X',-.65*(1-cos(p)))@rotate('Z',.65*sin(p))
                thorax=rotate('Y',-.6*sin(p))
                look=rotate('Z',2.4*sin(p))@rotate('X',.8*(1-cos(p)))
            elif clip=='walk':
                shift=v(.020*cos(p),0,-.046+.018*cos(2*p))
                pelvis=rotate('Z',3.8*sin(p))@rotate('Y',2.3*cos(p))
                back=rotate('X',4.3+1.4*cos(2*p))@rotate('Z',-4.1*sin(p))
                thorax=rotate('Z',-2.8*sin(p))@rotate('Y',-1.4*cos(p))
                look=rotate('X',-2.4-cos(2*p))@rotate('Z',2.8*sin(p))
            else:
                kick=[0,.72,1,.61,.32,.11,-.025,-.06,-.033,-.012,0,0,0][frame]
                shift=v(.003,.004+.025*kick,-.020+.009*kick)
                pelvis=rotate('Y',-.5)
                back=rotate('Z',-2)@rotate('X',5.6-6.3*kick)
                thorax=rotate('Y',-1.2)@rotate('X',-4.2*kick)
                look=rotate('Z',2)@rotate('X',-6+4*kick)
            d={}
            d['hips']=translate(shift)@pivot(hipC,pelvis)
            d['spine']=d['hips']@pivot(bones['spine'][0],back)
            d['chest']=d['spine']@pivot(chestC,thorax)
            d['neck']=d['chest']@pivot(neckC,look)
            d['head']=d['neck']
            gun=d['chest']
            if clip=='walk':
                gun=gun@pivot(weapon_butt,rotate('X',-3.2*cos(2*p))@rotate('Z',1.5*sin(p)))
            elif clip=='fire':
                aimed=gun_basis(0,10+5.8*kick)
                butt=v(-.167,-.174+.092*kick,1.137+.016*kick)
                gun=translate(butt)@(aimed@G.inverted()).to_4x4()@translate(-weapon_butt)
            for side,s in [('R',-1),('L',1)]:
                a=hips[side]; b=knees[side]; c=ankles[side]
                a1=d['hips']@a; c1=c.copy(); footroll=0
                if clip=='walk':
                    phase=p+(pi if s<0 else 0)
                    c1.y=.006+.222*cos(phase)
                    c1.z+=.096*max(0,sin(phase))**1.55
                    footroll=5*cos(phase)+8*max(0,sin(phase))*cos(phase)
                    # Keep the toe or heel planted when the foot rolls at contact.
                    roll=rotate('X',footroll)
                    c1.z-=c.z+min((roll@p).z for p in soles[side])
                b1=solve_joint(a1,c1,.410,.402,v(s*.19,-1,0))
                d['thigh.'+side]=align(a1,b1,a,b);d['shin.'+side]=align(b1,c1,b,c)
                d['foot.'+side]=translate(c1)@rotate('X',footroll).to_4x4()@translate(-c)
                a=shoulders[side]; b=elbows[side]; c=wrists[side]
                a1=d['chest']@a;c1=gun@c
                pole=arm_pole(side)
                if clip=='fire' and side=='R':
                    pole.x+=.08+.074*kick
                b1=solve_joint(a1,c1,.308,.281,pole)
                d['upper_arm.'+side]=align(a1,b1,a,b);d['forearm.'+side]=align(b1,c1,b,c);d['hand.'+side]=gun
            # Convert world-space deformations to bone-local channels without constraints.
            posed={}
            for name,(a,b,parent) in bones.items():
                deform=d[name].copy();deform.translation*=scale
                rest=rig.data.bones[name].matrix_local
                posed[name]=deform@rest
                local=rest.inverted()@posed[name] if not parent else (rig.data.bones[parent].matrix_local.inverted()@rest).inverted()@posed[parent].inverted()@posed[name]
                loc,quat,_=local.decompose()
                pb=rig.pose.bones[name]; pb.rotation_mode='QUATERNION'
                if name in prev: quat.make_compatible(prev[name])
                prev[name]=quat.copy()
                pb.location=loc; pb.rotation_quaternion=quat
                pb.keyframe_insert(data_path='location',frame=frame,group=name)
                pb.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=name)
        action.use_frame_range=True;action.frame_start=0;action.frame_end=frames
    rig.animation_data.action=B.data.actions['idle']
    scene.frame_start=0;scene.frame_end=48;scene.frame_set(0);B.context.view_layer.update()

# Preview --------------------------------------------------------------------
def sandbox_scene():
    B.ops.mesh.primitive_plane_add(size=150,location=(0,0,-.0002))
    ground=B.context.object;ground.name='Preview | desert floor'
    m=B.data.materials.new('Preview | aeolian sand');m.use_nodes=True
    ground.data.materials.append(m);nodes=m.node_tree.nodes;links=m.node_tree.links
    bs=nodes.get('Principled BSDF');bs.inputs['Roughness'].default_value=.96
    coords=nodes.new('ShaderNodeTexCoord')
    def noise(scale,detail,rough):
        a=nodes.new('ShaderNodeTexNoise');a.inputs['Scale'].default_value=scale
        a.inputs['Detail'].default_value=detail;a.inputs['Roughness'].default_value=rough
        links.new(coords.outputs['Object'],a.inputs['Vector']);return a
    large=noise(3.9,5,.74); grit=noise(215,2,.77); med=noise(38,3,.72)
    grain=nodes.new('ShaderNodeMixRGB');grain.inputs[0].default_value=.39
    links.new(large.outputs['Fac'],grain.inputs[1]);links.new(grit.outputs['Fac'],grain.inputs[2])
    ramp=nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.25;ramp.color_ramp.elements[0].color=(*[linear(c) for c in (128,108,80)],1)
    ramp.color_ramp.elements[1].position=.76;ramp.color_ramp.elements[1].color=(*[linear(c) for c in (201,177,139)],1)
    links.new(grain.outputs[0],ramp.inputs[0]);links.new(ramp.outputs['Color'],bs.inputs['Base Color'])
    bumps=nodes.new('ShaderNodeMixRGB');bumps.inputs[0].default_value=.65
    links.new(med.outputs[0],bumps.inputs[1]);links.new(grit.outputs[0],bumps.inputs[2])
    bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.25;bump.inputs['Distance'].default_value=.007
    links.new(bumps.outputs[0],bump.inputs['Height']);links.new(bump.outputs[0],bs.inputs['Normal'])
    # Sparse wind-sorted gravel makes the ground scale visible in the proof render.
    rng=random.Random(183)
    gv=[];gf=[];gi=[]
    for i in range(440):
        cx=rng.uniform(-1.9,1.9);cy=rng.uniform(-2.0,1.8)
        radius=.0023+.011*rng.random()**2.6
        if i%13==0: radius*=1.6
        height=radius*rng.uniform(.29,.66);n=rng.choice([5,6,7])
        rot=rng.random()*2*pi;aspect=rng.uniform(.45,.92);base=len(gv);mi=rng.randrange(4)
        outline=[(radius*rng.uniform(.73,1.19)*cos(2*pi*j/n),radius*aspect*rng.uniform(.73,1.19)*sin(2*pi*j/n)) for j in range(n)]
        for z,fac in [(-.001,1),(height*.65,.86),(height,.43)]:
            for xx,yy in outline:
                x=xx*fac;y=yy*fac
                gv.append((cx+x*cos(rot)-y*sin(rot),cy+y*cos(rot)+x*sin(rot),z*rng.uniform(.8,1.12)))
        for j in range(2):
            for k in range(n):
                gf.append((base+j*n+k,base+j*n+(k+1)%n,base+(j+1)*n+(k+1)%n,base+(j+1)*n+k));gi.append(mi)
        gf.append(tuple(base+2*n+k for k in range(n)));gi.append(mi)
    gmesh=B.data.meshes.new('Desert fragments');gmesh.from_pydata(gv,[],gf);gmesh.update()
    gravel=B.data.objects.new('Preview | gravel',gmesh);B.context.collection.objects.link(gravel)
    for i,col in enumerate([(145,127,99),(157,140,108),(174,154,123),(128,113,88)]):
        mat=B.data.materials.new('Preview | stone '+str(i));mat.use_nodes=True
        stone=mat.node_tree.nodes.get('Principled BSDF')
        stone.inputs['Base Color'].default_value=(*[linear(c) for c in col],1)
        stone.inputs['Roughness'].default_value=.92;gmesh.materials.append(mat)
    for f,i in zip(gmesh.polygons,gi):f.material_index=i
    scene=B.context.scene
    scene.world.color=(.3,.3,.3);scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.76,.83,.92,1);bg.inputs[1].default_value=.52
    sun=B.data.lights.new('Preview | midday sun','SUN'); sun.energy=4.1;sun.angle=rad(1.1)
    sun.color=(1,.883,.743)
    lamp=B.data.objects.new('Preview | midday sun',sun);B.context.collection.objects.link(lamp)
    lamp.rotation_euler=v(.265,.889,-1.072).to_track_quat('-Z','Y').to_euler()
    cam=B.data.objects.new('Preview | field camera',B.data.cameras.new('Orthographic'))
    B.context.collection.objects.link(cam);cam.data.type='ORTHO';scene.camera=cam
    scene.render.engine='CYCLES';scene.cycles.samples=28;scene.cycles.use_denoising=True
    scene.cycles.device='CPU';scene.cycles.max_bounces=5
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB';scene.render.image_settings.color_depth='8'
    scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.resolution_percentage=100;scene.render.film_transparent=False
    return scene,cam

def read_rgb_png(path):
    data=path.read_bytes();off=8;stream=bytearray()
    while off<len(data):
        n,tag=struct.unpack_from('>I4s',data,off);buf=data[off+8:off+8+n];off+=n+12
        if tag==b'IHDR':
            w,h,depth,ct,_,_,inter=struct.unpack('>2I5B',buf)
            assert (depth,ct,inter)==(8,2,0)
        elif tag==b'IDAT':stream.extend(buf)
    raw=zlib.decompress(stream);stride=w*3;out=bytearray(h*stride)
    for y in range(h):
        pos=y*(stride+1);typ=raw[pos];line=bytearray(raw[pos+1:pos+1+stride])
        if typ:
            for x in range(stride):
                a=line[x-3] if x>=3 else 0
                b=out[(y-1)*stride+x] if y>0 else 0
                if typ==1:k=a
                elif typ==2:k=b
                elif typ==3:k=(a+b)//2
                else:
                    c=out[(y-1)*stride+x-3] if y and x>=3 else 0
                    p=a+b-c;da,db,dc=abs(p-a),abs(p-b),abs(p-c)
                    k=a if da<=db and da<=dc else b if db<=dc else c
                line[x]=(line[x]+k)&255
        out[y*stride:(y+1)*stride]=line
    return w,h,out

def render_preview(obj,temp):
    scene,cam=sandbox_scene()
    az=rad(40);elev=rad(50)
    view=v(-sin(az)*cos(elev),-cos(az)*cos(elev),sin(elev))
    q=(-view).to_track_quat('-Z','Y');cam.rotation_euler=q.to_euler()
    right=q@v(1,0,0); up=q@v(0,1,0)
    mesh=obj.evaluated_get(B.context.evaluated_depsgraph_get())
    pts=[mesh.matrix_world@vert.co for vert in mesh.data.vertices]
    xs,ys=[p.dot(right) for p in pts],[p.dot(up) for p in pts]
    low,high=min(ys),max(ys);height=high-low;width=max(xs)-min(xs)
    mid=right*((min(xs)+max(xs))*.5)+up*((low+high)*.5)
    def render(path,w,h,ortho,target):
        cam.location=target+view*5;cam.data.ortho_scale=ortho
        scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.filepath=str(path)
        B.ops.render.render(write_still=True)
    w,h=1000,916
    ortho=max(width/.79,height*w/(h*.85))
    hero=temp/'hero.png'
    render(hero,w,h,ortho,mid+right*(ortho*-.030)-up*.013)
    # Render the same shot at exactly 60 pixels of projected soldier height,
    # at double the resolution first to preserve subpixel geometry.
    iw,ih=148,132
    small=temp/'sector.png'
    render(small,iw*2,ih*2,height*iw/60,mid)
    _,_,large=read_rgb_png(hero);ww,hh,little=read_rgb_png(small)
    x0=w-iw-28;y0=h-ih-28
    for y in range(-2,ih+2):
        for x in range(-2,iw+2):
            if 0<=x<iw and 0<=y<ih:
                offsets=[((2*y+dy)*ww+2*x+dx)*3 for dy in (0,1) for dx in (0,1)]
                col=bytes(sum(little[j+c] for j in offsets)//4 for c in range(3))
            else:
                col=bytes((190,177,150)) if x in (-2,iw+1) or y in (-2,ih+1) else bytes((80,75,59))
            ii=((y0+y)*w+x0+x)*3;large[ii:ii+3]=col
    write_png(HERE/'preview.png',w,h,large)

def finish_material_export(path):
    # Blender 5.3 can omit a constant multiply from a base-color texture
    # node chain. Set that standard glTF factor explicitly and share a sampler.
    raw=path.read_bytes();n=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+n]);binary_chunk=raw[20+n:]
    assert len(doc['images'])==1
    for mat in doc['materials']:
        pbr=mat['pbrMetallicRoughness'];pbr['baseColorTexture']['index']=0
        if mat['name']=='TeamColor': pbr['baseColorFactor']=[linear(154)]*3+[1]
    assert all(t==doc['textures'][0] for t in doc['textures'])
    doc['textures']=doc['textures'][:1]
    payload=json.dumps(doc,separators=(',',':'),ensure_ascii=False).encode()
    payload+=b' '*(-len(payload)%4)
    path.write_bytes(struct.pack('<4sIIII',b'glTF',2,20+len(payload)+len(binary_chunk),len(payload),0x4e4f534a)+payload+binary_chunk)

def fresh_scene():
    B.ops.wm.read_factory_settings(use_empty=True)
    sc=B.context.scene
    sc.render.fps=24;sc.render.fps_base=1;sc.world=B.data.worlds.new('Field daylight')
    return sc

def projected_team_coverage(obj,az=40,el=50,sc=380):
    az,el=rad(az),rad(el)
    view=v(-sin(az)*cos(el),-cos(az)*cos(el),sin(el))
    q=(-view).to_track_quat('-Z','Y')
    rr=q@v(1,0,0);up=q@v(0,1,0)
    ev=obj.evaluated_get(B.context.evaluated_depsgraph_get())
    m=ev.to_mesh();m.calc_loop_triangles()
    pts=[ev.matrix_world@vert.co for vert in m.vertices]
    co=[v(p.dot(rr),p.dot(up),p.dot(view)) for p in pts]
    x1,x2=min(p.x for p in co),max(p.x for p in co)
    y1,y2=min(p.y for p in co),max(p.y for p in co)
    scl=sc/max(x2-x1,y2-y1);nx=int((x2-x1)*scl)+2;ny=int((y2-y1)*scl)+2
    projected=[((p.x-x1)*scl,(p.y-y1)*scl,p.z) for p in co]
    zb=[-1e10]*(nx*ny);buf=[0]*(nx*ny)
    for tri in m.loop_triangles:
        (ax,ay,az),(bx,by,bz),(cx,cy,cz)=[projected[i] for i in tri.vertices]
        den=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
        if abs(den)<1e-10: continue
        for iy in range(int(min(ay,by,cy)),int(max(ay,by,cy))+1):
            for ix in range(int(min(ax,bx,cx)),int(max(ax,bx,cx))+1):
                a=((by-cy)*(ix+.5-cx)+(cx-bx)*(iy+.5-cy))/den
                b=((cy-ay)*(ix+.5-cx)+(ax-cx)*(iy+.5-cy))/den
                if a<0 or b<0 or a+b>1:continue
                depth=a*az+b*bz+(1-a-b)*cz;k=iy*nx+ix
                if depth>zb[k]:
                    buf[k]=2 if m.materials[tri.material_index].name=='TeamColor' else 1;zb[k]=depth
    coverage=100*buf.count(2)/(nx*ny-buf.count(0));print(f'Visible TeamColor at 50 degrees: {coverage:.2f}%')
    ev.to_mesh_clear()
    return coverage

def import_report():
    fresh_scene()
    path=HERE/'soldier.glb';raw=path.read_bytes()
    doclen=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+doclen])
    B.ops.import_scene.gltf(filepath=str(path),disable_bone_shape=True)
    scene=B.context.scene;scene.render.fps=24
    rig=next(o for o in scene.objects if o.type=='ARMATURE')
    for tr in rig.animation_data.nla_tracks:tr.mute=True
    actions={ac.name:ac for ac in B.data.actions}
    print('Imported actions:',[(n,list(a.frame_range)) for n,a in actions.items()])
    assert set(actions)=={'idle','walk','fire'},list(actions)
    rig.animation_data.action=actions['idle'];scene.frame_set(int(actions['idle'].frame_range.x))
    B.context.view_layer.update()
    dg=B.context.evaluated_depsgraph_get();points=[];tri=0
    for o in scene.objects:
        print('Object:',o.name,'parent:',o.parent.name if o.parent else None)
        if o.type=='MESH':
            ev=o.evaluated_get(dg);me=ev.to_mesh();me.calc_loop_triangles();tri+=len(me.loop_triangles)
            points.extend(ev.matrix_world@vt.co for vt in me.vertices);ev.to_mesh_clear()
    low=tuple(min(p[i] for p in points) for i in range(3));high=tuple(max(p[i] for p in points) for i in range(3))
    mats=[m['name'] for m in doc['materials']]
    print('Triangles:',tri,'\nIdle rest bounds (Blender XYZ):',low,high,'\nMaterials:',mats)
    print('Bones:',list(rig.data.bones.keys()))
    assert 3000<=tri<=6000 and abs(low[2])<.0001 and abs(high[2]-1.30)<.0001
    assert set(mats)==set(MATS) and len(doc['images'])==1 and doc['images'][0]['mimeType']=='image/jpeg'
    imported_images=[im for im in B.data.images if im.packed_file]
    assert len(imported_images)==1 and tuple(imported_images[0].size)==(1024,1024)
    assert len(raw)<2_000_000 and len(rig.data.bones)==17
    assert all(not o.constraints for o in scene.objects)
    assert all(not pb.constraints for pb in rig.pose.bones)
    assert B.data.objects['Assault Gunner'].data.shape_keys is None
    assert not doc.get('cameras') and len(doc['skins'])==1
    assert sorted(o.name for o in scene.objects)==['Assault Gunner','Rig','Soldier']
    # Inspect raw channels as well as Blender's reconstructed actions.
    blob=raw[20+doclen+8:]
    def values(idx):
        a=doc['accessors'][idx];bv=doc['bufferViews'][a['bufferView']]
        start=bv.get('byteOffset',0)+a.get('byteOffset',0)
        width={'SCALAR':1,'VEC3':3,'VEC4':4}[a['type']]
        stride=bv.get('byteStride',width*4)
        return [struct.unpack_from('<'+'f'*width,blob,start+j*stride) for j in range(a['count'])]
    framecounts={'idle':48,'walk':24,'fire':12}
    for anim in doc['animations']:
        durations=[]
        for ch in anim['channels']:
            node=doc['nodes'][ch['target']['node']]['name'];assert node in rig.data.bones
            samp=anim['samplers'][ch['sampler']];times=values(samp['input']);vals=values(samp['output']);durations.append(times[-1][0]-times[0][0])
            err=max(abs(a-b) for a,b in zip(vals[0],vals[-1]))
            if ch['target']['path']=='rotation':err=min(err,max(abs(a+b) for a,b in zip(vals[0],vals[-1])))
            assert err<.0001,(node,anim['name'],err)
        assert abs(24*max(durations)-framecounts[anim['name']])<.0001
    team=next(m for m in doc['materials'] if m['name']=='TeamColor')['pbrMetallicRoughness']
    assert 'baseColorTexture' in team and abs(team['baseColorFactor'][0]-linear(154))<1e-4,team
    obj=B.data.objects['Assault Gunner']
    assert obj.parent==rig and rig.parent==B.data.objects['Soldier'] and rig.parent.parent is None
    assert rig.parent.type=='EMPTY' and rig.parent.matrix_world.translation.length<1e-6
    assert len(obj.data.uv_layers)==1
    assert {m.name for m in obj.data.materials}==set(MATS)
    assert len(doc['animations'])==3 and len(doc['textures'])==1 and len(doc['meshes'])==1
    assert all(.70<=m['pbrMetallicRoughness']['roughnessFactor']<=.90 for m in doc['materials'])
    assert not doc.get('extensions',{}).get('KHR_lights_punctual')
    assert not any('targets' in prim for prim in doc['meshes'][0]['primitives'])
    assert all(tuple(actions[name].frame_range)==(0,n) for name,n in framecounts.items())
    assert not any(o.animation_data for o in scene.objects if o!=rig)
    # Measure the prop in local coordinates using its imported right-hand group.
    scale=1.30/1.860
    idx=obj.vertex_groups['hand.R'].index
    local=[G.transposed()@(obj.matrix_world@vert.co-scale*weapon_butt) for vert in obj.data.vertices
           if any(g.group==idx and g.weight>.999 for g in vert.groups)]
    length=max(p.x for p in local)-min(p.x for p in local)
    inner=[p for p in local if abs(p.x-.853*scale)<.00001]
    bore=max(p.y for p in inner)-min(p.y for p in inner)
    print(f'Prop length {length:.5f}, opening diameter {bore:.5f} tiles')
    assert abs(length-.60)<.005 and abs(bore-.09)<.002
    coverage=projected_team_coverage(obj)
    assert 12<=coverage<=18,coverage
    max_width=0
    max_drift=0
    for clip,count in framecounts.items():
        rig.animation_data.action=actions[clip]
        for frame in range(count+1):
            scene.frame_set(frame)
            soldier=obj.evaluated_get(dg)
            pts=[soldier.matrix_world@vert.co for vert in soldier.data.vertices]
            sole=min(p.z for p in pts)
            width=max(p.x for p in pts)-min(p.x for p in pts)
            max_width=max(width,max_width)
            assert width<=.50001 and abs(sole)<.0002,(clip,frame,sole,width)
            def motion(name):
                return rig.pose.bones[name].matrix@rig.data.bones[name].matrix_local.inverted()
            # Both hands should track the prop even at maximum recoil.
            right=motion('hand.R')
            left=motion('hand.L')
            anchor=rig.data.bones['hand.L'].head_local
            max_drift=max(max_drift,(right@anchor-left@anchor).length)
            assert max_drift<.0002,(clip,frame,max_drift)
            if clip=='fire' and frame==0:
                direction=right.to_3x3()@G@v(1,0,0)
                assert (direction-v(0,-cos(rad(10)),sin(rad(10)))).length<.0001
    print(f'Maximum width {max_width:.6f} tiles. Maximum hand drift {max_drift:.7f} tiles.')
    rig.animation_data.action=actions['idle'];scene.frame_set(0)
    print('All round-trip checks passed.')
    vec=lambda p:'('+', '.join(f'{val if abs(val)>0.000005 else 0:.5f}' for val in p)+')'
    notes=f"""# Soviet Assault Gunner

A heavy infantry unit based on the Soviet Motor Rifleman. The closed face shield, raised collar, plated forearms and greaves distinguish the kit. Two capped canisters ride high on the pack. The short, broad launcher has a folding stock, a fluted drum with six round faces and a recessed muzzle.

## Re-imported model

| Measurement | Value |
|---|---|
| Triangles | {tri:,} |
| Height from soles to helmet | {high[2]-low[2]:.5f} tiles |
| Width at idle, including equipment | {high[0]-low[0]:.5f} tiles |
| Maximum sampled width across all clips | {max_width:.5f} tiles |
| Minimum at idle, Blender XYZ | {vec(low)} |
| Maximum at idle, Blender XYZ | {vec(high)} |
| Launcher length / opening diameter | {length:.4f} / {bore:.4f} tiles |
| GLB size | {len(raw):,} bytes |
| Meshes / skins / bones | 1 / 1 / {len(rig.data.bones)} |
| Visible TeamColor at 50° in the preview | {coverage:.1f}% of the silhouette |

One Blender unit equals one tile. The root is on the ground between the feet. The soldier faces Blender −Y, exported as glTF +Z with +Y up. `preview.png` shows the first idle sample under a warm sun. The inset shows the same view at 60 pixels tall.

## Scene

`Soldier` (empty) → `Rig` (armature) → `Assault Gunner` (skinned mesh). The prop is weighted to `hand.R`. Both hands track the same transform throughout the clips.

**Bones** — {', '.join('`'+b.name+'`' for b in rig.data.bones)}.

**Materials** — {', '.join('`'+m+'`' for m in mats)}. All five share a single UV set and one embedded 1024 × 1024 base-color JPEG. The script bakes the olive fabric, seam lines, pocket folds, scuffs, dust and painted edges into the atlas. The shoulder plates and helmet band use the linear equivalent of #9A9A9A as their team tint, multiplied by the baked wear. Roughness ranges from 0.78 to 0.88.

## Animation

| Action | Samples at 24 fps | Elapsed frames | Duration | Motion |
|---|---|---|---|---|
| `idle` | 0–48 | 48 | 2.00 s | Low hip hold with heavy breathing |
| `walk` | 0–24 | 24 | 1.00 s | Heavy two-step stride in place |
| `fire` | 0–12 | 12 | 0.50 s | Forward hip hold at 10° elevation, recoil peaking at frame 2, then recovery |

Frame 0 and the extra closing sample match in every channel. All animation targets are bones. The planted sole stays within 0.0002 tiles of the ground on every sampled walk frame.

## Rebuild and verification

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_soldier.py` in this folder. The script exports the GLB, renders the preview, then starts a fresh background Blender process to inspect the file and regenerate these notes. Append `-- --verify` to run the checks alone.

## Limitations

The drum and stock are static parts of the prop. Roughness uses material constants. There is no separate roughness texture. The color bake succeeded.
"""
    (HERE/'NOTES.md').write_text(notes,encoding='utf-8')

def main():
    scene=fresh_scene()
    build_legs();build_torso();build_pack();build_head();build_arms();build_launcher()
    scale=1.30/max(p.z for p in verts)
    with tempfile.TemporaryDirectory(prefix='.assault-',dir=HERE) as scratch:
        temp=Path(scratch);atlas=temp/'Field atlas.png'
        bake_atlas(atlas);im=B.data.images.load(str(atlas));im.name='Field atlas';im.pack()
        mats=make_materials(im);root,rig,bones=build_rig(scale)
        obj=build_mesh(rig,scale,mats);make_animation(rig,bones,scale)
        scene.frame_set(0)
        B.ops.export_scene.gltf(filepath=str(HERE/'soldier.glb'),export_format='GLB',export_yup=True,export_apply=True,
            export_skins=True,export_animations=True,export_animation_mode='ACTIONS',export_force_sampling=True,
            export_frame_step=1,export_frame_range=False,export_image_format='JPEG',export_image_quality=90,
            export_cameras=False,export_lights=False,export_texcoords=True,export_normals=True,export_tangents=False,
            export_extras=False,export_all_vertex_colors=False)
        finish_material_export(HERE/'soldier.glb')
        render_preview(obj,temp)
    import subprocess
    subprocess.run([B.app.binary_path,'-b','--factory-startup','--python-exit-code','1','--python',str(HERE/'build_soldier.py'),'--','--verify'],cwd=HERE,check=True)

if __name__=='__main__':
    if '--verify' in sys.argv:import_report()
    else:main()
