"""La tour Eiffel, Paris. Run with Blender 5.3 in background, from this directory.

The shop drawings are section tables in tile units. All ironwork, the UV
atlas and its weathering are constructed here. No input assets are needed.
"""
import bpy
from mathutils import Vector
import sys, random, struct, json, subprocess
from math import pi, sin, cos, radians, exp, floor, atan2, hypot
from pathlib import Path


HERE = Path(__file__).resolve().parent
GLB = HERE / 'eiffel_tower.glb'
PAINT = HERE / '.paris-paint.jpg'
SIZE = 2048
OPTS = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []

def init_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'NONE'
    scene.view_settings.view_transform = 'Standard'
    return scene

# Atlas coordinates are given in pixels from bottom left. Long reusable
# strips run up the direction of a member. Each has a gutter on all sides.
regions = {}
def region(key, x, y, w, h, material, pad=6):
    regions[key] = ((x+pad)/SIZE, (y+pad)/SIZE, (w-2*pad)/SIZE, (h-2*pad)/SIZE, material)

region('place',0,0,1280,1280,'Paving',8)
strips = ['post','leg','char','spire','brace','web','rib','rust','black',
          'rim','burnt','duct','stairs','cap','rail','joint']
for k,key in enumerate(strips):
    region(key,k*128,1280,128,768,'Dark' if key in ('black','duct','stairs','web') else 'Iron')
for k,key in enumerate(['ashlar','smoked','roof']):
    region(key,1280,k*256,768,256,'Stone' if k<2 else 'Dark')
for k,key in enumerate(['frieze','windows','scorched','blocks']):
    region(key,1280,768+k*128,768,128,['Iron','Dark','Iron','Stone'][k])

def sat(v):
    return min(1.,max(0.,v))

def fract(v):
    return v-floor(v)

def noise_field(seed):
    rng=random.Random(seed)
    values=[rng.uniform(-1,1) for _ in range(65536)]
    def sample(x,y):
        i,j=floor(x),floor(y)
        a,b=x-i,y-j
        a=a*a*(3-2*a)
        b=b*b*(3-2*b)
        n=(256*j+i)&65535
        m=(n+256)&65535
        return ((1-b)*((1-a)*values[n]+a*values[(n+1)&65535])+
                b*((1-a)*values[m]+a*values[(m+1)&65535]))
    return sample

def bake_atlas(scene):
    """Rasterize a single base-colour bake into the parameterized UV islands."""
    print('Baking shared stone, paving and iron atlas',flush=True)
    w=SIZE
    pixels=bytearray(w*w*3)
    rng=random.Random(1889)
    noise=noise_field(324)
    rand=[rng.uniform(-1,1) for _ in range(65536)]
    def write(x,y,r,g,b):
        i=(y*w+x)*3
        pixels[i]=max(0,int(b))
        pixels[i+1]=max(0,int(g))
        pixels[i+2]=max(0,int(r))
    # Edge of a dressed block. Both the chamfer and the joint lose light.
    def edge(v):
        return abs(fract(v+.5)-.5)
    def joint(d):
        return 1-.24*sat(1.6-d)-.13*sat(1-d*.29)
    def ae(x,y,a,b):
        return exp(-((x/a)**2+(y/b)**2))
    # The paving uses courses of setts and a central circular apron.
    # Dark stains follow the four plinths and the fallen metal on the SW side.
    for j in range(1280):
        y=5*(sat((j-8)/1264)-.5)
        for i in range(1280):
            x=5*(sat((i-8)/1264)-.5)
            a,b=abs(x),abs(y)
            m=max(a,b)
            r=hypot(x,y)
            v=noise(i*.018,j*.018)
            u=noise(i*.148,j*.148)
            dust=rand[(i+1483*j)&65535]
            grain=5*u+4*v+3*dust
            if m>2.365:
                s=x if b>a else y
                f=(s+2.5)*4
                shade=joint(min(edge(f)*63,(m-2.365)*253,(2.5-m)*253))
                h=122+8*rand[(floor(f)+221)&65535]
            elif m>2.315 or 1.202<r<1.252:
                h=75
                shade=.92+.08*v
            elif .75<r<1.37 or r<.38:
                q=(r-1.20)/.075
                row=floor(q)
                n=max(6,round((1.237+row*.075)*2*pi/.14))
                f=(atan2(y,x)/2/pi+.5)*n+.5*(row%2)
                cell=rand[(row*141+floor(f))&65535]
                shade=joint(min(edge(q)*19,edge(f)*35)+u*.52)
                h=105+cell*9+(10 if row in (-16,-7,-6,-1,1,2) else 0)
            elif r<.75 or min(a,b)<.308:
                q=(x+y)*3.6
                f=(x-y)*3.6
                h=81+rand[(floor(f)+floor(q)*149)&65535]*3
                shade=.98+.035*v-.1*sat(1.1-min(edge(f),edge(q))*42)
            else:
                q=y*12+.018*u+.014*v
                row=floor(q)
                f=x*6.5+.5*(row%2)+.022*u+.12*rand[row&65535]
                cell=rand[(row*473+floor(f))&65535]
                shade=joint(min(edge(f)*39,edge(q)*21))
                h=108+cell*9
                if min(a,b)<.38 or m>2.24:
                    h+=10
            # Crevice occlusion, embedded dirt, irregular soot and smoke.
            dist=max(a-2.4,1.43-a,b-2.4,1.43-b,0)
            shade*=1-.42*exp(-dist*8.5)*(1+.19*v)
            c=0
            if x<.6 and y<.6:
                c=(ae(x+1.34,y+1.51,.6,.76)+.81*ae(x+.91,y+1.81,.54,.36)+
                   .75*ae(x+1.8,y+.91,.48,.45)+.36*ae(x+.60,y+1.2,.29,.46))
                c=sat(c*(.91+.42*v+.19*u+.24*noise(i*.046,j*.046)))
                shade*=1-.69*c
            h=(h+grain)*shade
            cold=1 if h>76 and (r<.75 or min(a,b)<.308) and m<2.315 and r>.38 else 0
            write(i,j,h*(1.037-.055*cold+.035*c),h,h*(.946+.086*cold-.06*c))
    # Masonry bed joints, long runoff stains, folded sheet-metal roofs,
    # mullions, ventilation openings, recessed panels and fascia seams.
    for j in range(1280):
        k=j//256 if j<768 else (j-768)//128+3
        ht=256 if j<768 else 128
        t=sat((j%ht-6)/(ht-12))
        for i in range(768):
            s=sat((i-6)/756)
            p=noise(i*.026,j*.026)
            d=noise(i*.135,j*.135)
            fleck=rand[(i+1307*j)&65535]
            run=sat(.53*noise(i*.075,t*2)+.47*noise(i*.21,t*3))
            lip=(1-t)**6*.65+t**7
            g=4*p+3*d+2*fleck
            if k in (0,1,6):
                u=t*(3 if k!=6 else 1)
                a=floor(min(u,2.9999))
                f=s*(6 if k!=6 else 9)+.5*(a%2)
                value=rand[(a*711+floor(f))&65535]
                dist=min(edge(u)*80,edge(f)*105)
                h=(1+.043*value)*joint(.7*dist+.48*d)
                h*=.99-.17*lip-.23*run*(.4+t**2)-.15*(1-t)**3
                if k==1:
                    h*=1-sat(.48+.22*p+.18*d+.28*run-.36*s)
                col=(168*h+g,159*h+g,139*h+g)
            elif k==2:
                f=s*12
                rib=edge(f)
                shade=(.89+.10*fract(f)+.052*p-.24*sat(1-14*rib)-
                       .16*sat(1-t*16)-.14*run+.07*sat(1-22*abs(fract(f)-.08)))
                col=(91*shade+g,90*shade+g,84*shade+g)
            else:
                f=s*(8 if k==4 else 6)
                a=edge(f)
                b=edge(t)
                if k==4:
                    # Recessed grey window lights with dark sills.
                    h=1-.3*lip-.17*run
                    if a<.065 or b<.105 or abs(t-.73)<.025:
                        col=(107*h+g,96*h+g,81*h+g)
                    else:
                        h*=.85+.16*t-.21*sat(1-(a-.065)*11)+.08*rand[floor(f)]
                        col=(52*h+g,57*h+g,57*h+g)
                else:
                    outer=min(a,b*.95)
                    h=1-.19*lip-.26*run*(.37+t)-.20*sat(1-26*outer)
                    if .087<outer<.144:
                        h*=.66+.34*sat((outer-.087)*17)
                    if outer>.135:
                        h*=.83-.11*t
                    if (a-.055)**2+(b-.072)**2<.00077:
                        h*=.54
                    if k==5:
                        h*=.46+.15*s+.10*p
                    col=(112*h+g,97*h+g,80*h+g)
            write(1280+i,j,*col)
    print('Baking ironwork',flush=True)
    swatches=[(115,101,84),(106,91,75),(61,51,44),(122,108,91),
              (103,90,76),(77,68,58),(111,97,79),(95,77,60),
              (65,58,51),(121,106,88),(67,57,49),(80,71,61),
              (85,75,64),(105,95,81),(111,98,82),(99,87,73)]
    for k,name in enumerate(strips):
        r,g,b=swatches[k]
        for i in range(128):
            s=sat((i-6)/116)
            a=min(s,1-s)
            for j in range(768):
                t=sat((j-6)/756)
                e=min(t,1-t)
                p=noise(i*.046,k*71+j*.012)
                q=noise(i*.16,j*.07)
                stain=sat(.57*noise(i*.094,t*3+k)+.66*noise(i*.2,t*2))
                grain=3.5*p+2.3*q+2.4*rand[(k*1199+i+967*j)&65535]
                h=1-.22*sat(1-19*a)-.13*sat(1-8*a)-.19*sat(1-12*e)-.13*stain
                rust=0.
                if k in (0,1,2,3,6,7,9,10,15):
                    # Straps, rivet rows, recessed webs and overlapping plates.
                    if .105<a<.146:
                        h*=.7
                    if .05<a<.09:
                        h*=1.09
                    if a>.146:
                        h*=.92+.08*sat((a-.146)*6)
                    if e<.075:
                        h*=.96
                    if abs(e-.075)<.007:
                        h*=.56
                    rivet=(a-.206)**2+(edge(t*10+.5)*.65)**2
                    if rivet<.0034:
                        h*=.54 if rivet>.00135 else 1.08
                    if k in (0,1,3) and .20<a and .094<e:
                        f=edge(t*5)
                        if min(abs(f-s*.5),abs(f-(1-s)*.5))>.052:
                            h*=.84
                if k in (1,2,7,10):
                    h*=.84+.16*t-.14*stain
                    rust=sat(.26+.22*p+stain-.43*t)
                    if k in (2,10):
                        h*=.87+.18*p+.08*q
                if k in (11,12):
                    f=fract(12*t+.45*s*(k==12))
                    h*=.64+.38*f
                    if a<.105:
                        h=1.08
                    elif f<.12:
                        h*=.58
                if k in (4,5,8,13,14):
                    h*=1-.14*sat(1-24*abs(a-.14))
                write(k*128+i,1280+j, r*h+grain+rust*13,g*h+grain-rust*3,b*h+grain-rust*9)
    # Write the raster losslessly into Blender, then use Blender's JPEG codec.
    raw=HERE / '.paris-bake.tga'
    raw.write_bytes(struct.pack('<BBB5xHHHHBB',0,0,2,0,0,w,w,24,0)+pixels)
    image=bpy.data.images.load(str(raw))
    scene.render.image_settings.file_format='JPEG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.quality=88
    image.save_render(str(PAINT),scene=scene)
    bpy.data.images.remove(image)
    raw.unlink()
    return bpy.data.images.load(str(PAINT))

def make_materials(image):
    image.name='Paris_Weathering'
    mats={}
    for name,rough in [('Iron',.89),('Dark',.96),('Stone',.95),('Paving',.98)]:
        m=bpy.data.materials.new(name)
        tree=m.node_tree
        shader=tree.nodes.get('Principled BSDF')
        shader.inputs['Metallic'].default_value=0.
        shader.inputs['Roughness'].default_value=rough
        shader.inputs['Specular IOR Level'].default_value=.21
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.location=(-450,285)
        tex.image=image
        tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
        mats[name]=m
    return mats

def rot(p,n):
    x,y,z=p
    return ((x,y,z),(-y,x,z),(-x,-y,z),(y,-x,z))[n%4]

def rect(x,y,z,w,d,ch=0):
    a,b=w*.5,d*.5
    if ch:
        v=[(-a+ch,-b),(a-ch,-b),(a,-b+ch),(a,b-ch),
           (a-ch,b),(-a+ch,b),(-a,b-ch),(-a,-b+ch)]
    else:
        v=[(-a,-b),(a,-b),(a,b),(-a,b)]
    return [(x+u,y+t,z) for u,t in v]

unit_uv=[(0,0),(1,0),(1,1),(0,1)]
class Geometry:
    def __init__(self,name):
        self.name=name
        self.vertices=[]
        self.index={}
        self.faces=[]
        self.uvs=[]
        self.paint=[]
        self.tris=0
        self.turn=0

    def vert(self,p):
        p=rot(p,self.turn)
        if p not in self.index:
            self.index[p]=len(self.vertices)
            self.vertices.append(p)
        return self.index[p]

    def face(self,v,key,uv=None):
        if uv is None:
            uv=unit_uv[:len(v)]
        x,y,w,h,m=regions[key]
        f=tuple(self.vert(p) for p in v)
        assert len(v)==len(uv) and len(set(f))==len(v),(f,v)
        self.faces.append(f)
        self.tris+=len(f)-2
        self.paint.append(m)
        self.uvs.extend((x+w*s,y+h*t) for s,t in uv)

    def skin(self,lo,hi,key,a=0,b=1):
        for i in range(len(lo)):
            j=(i+1)%len(lo)
            self.face([lo[i],lo[j],hi[j],hi[i]],key if isinstance(key,str) else key[i],
                      [(0,a),(1,a),(1,b),(0,b)])

    def end(self,v,key,reverse=False):
        if len(v)<=4:
            uv=unit_uv[:len(v)]
        else:
            uv=[(.5+.49*cos(2*pi*i/len(v)),.5+.49*sin(2*pi*i/len(v))) for i in range(len(v))]
        self.face(v[::-1] if reverse else v,key,uv[::-1] if reverse else uv)

    def solid(self,lo,hi,key,top=None,bottom=True):
        self.skin(lo,hi,key)
        cap=top or (key if isinstance(key,str) else key[0])
        self.end(hi,cap)
        if bottom:
            self.end(lo,cap,True)

    def box(self,x,y,z,w,d,h,key,top=None,bevel=0,bottom=True):
        self.solid(rect(x,y,z-h*.5,w,d,bevel),rect(x,y,z+h*.5,w,d,bevel),
                   key,top,bottom)

    def beam(self,p,q,w,key,d=None,caps=False,ref=None,n=4):
        # Inset members terminate inside the chords and need no internal caps.
        p,q=Vector(p),Vector(q)
        t=(q-p).normalized()
        if ref is None:
            ref=(0,0,1) if abs(t.z)<.86 else (1,0,0)
        b=t.cross(Vector(ref)).normalized()
        a=b.cross(t)
        a*=w*.5
        b*=(d or w)*.5
        offsets=[-a-b,a-b,a+b,-a+b] if n==4 else [a*cos(i*2*pi/n)+b*sin(i*2*pi/n) for i in range(n)]
        lo=[tuple(p+v) for v in offsets]
        hi=[tuple(q+v) for v in offsets]
        if caps:
            self.solid(lo,hi,key)
        else:
            self.skin(lo,hi,key)

    def mesh_object(self,root,materials):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.vertices,[],self.faces)
        mesh.update()
        obj=bpy.data.objects.new(self.name,mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent=root
        mat_order=[k for k in materials if k in self.paint]
        for k in mat_order:
            mesh.materials.append(materials[k])
        uv=mesh.uv_layers.new(name='Atlas')
        uv.uv.foreach_set('vector',[c for p in self.uvs for c in p])
        mesh.polygons.foreach_set('material_index',[mat_order.index(m) for m in self.paint])
        mesh.calc_loop_triangles()
        assert self.tris==len(mesh.loop_triangles)
        return obj

# Height, outer and inner chord centre lines, and section of the box girder.
# Draw the south-west pile, then quarter-turn it about the landmark origin.
pile=[
    (.300,2.275,1.555,.098),
    (.766,1.996,1.331,.091),
    (1.24,1.751,1.135,.085),
    (1.72,1.527,.966,.078),
    (2.24,1.315,.804,.073),
    (2.82,1.121,.646,.068),
    (3.39,.961,.518,.065),
    (3.96,.827,.410,.062),
    (4.56,.718,.315,.059),
    (5.15,.617,.215,.055),
    (5.72,.529,.120,.052),
    (6.28,.454,.044,.051)]
def corners(i):
    z,o,u,w=pile[i]
    return [(-o,-o,z),(-u,-o,z),(-u,-u,z),(-o,-u,z)]

def bent(g,points,w,key,ref):
    # Mitred folds. The bisecting plane carries the section through each bend.
    rings=[]
    path=list(map(Vector,points))
    edges=[(v-u).normalized() for u,v in zip(path,path[1:])]
    for i,p in enumerate(path):
        t=(edges[max(0,i-1)]+edges[min(i,len(edges)-1)]).normalized()
        b=t.cross(Vector(ref)).normalized()*w*.5
        a=b.cross(t)
        rings.append([tuple(p+v) for v in (-a-b,a-b,a+b,-a+b)])
    for lo,hi in zip(rings,rings[1:]):
        g.skin(lo,hi,key)
    g.end(rings[0],key,True)
    g.end(rings[-1],key)

def legs(g):
    for leg in range(4):
        g.turn=leg
        hit=leg==0
        for x,y,z in corners(0):
            g.box(x,y,.316,.166,.166,.052,'burnt' if hit else 'black','rust')
            g.solid(rect(x,y,.34,.148,.148),rect(x+.055,y+.055,.451,.105,.105),
                    'char' if hit else 'rust','black',False)
        for i in range(len(pile)-1):
            z,o,u,w=pile[i]
            z1,o1,u1,w1=pile[i+1]
            L,H=corners(i),corners(i+1)
            smoked=hit and i<4
            main='char' if smoked else ('leg' if i<3 else 'post')
            trim='burnt' if smoked else ('rust' if i<2 else 'rib')
            br='burnt' if smoked else ('rust' if i==0 else 'brace')
            th=.035 if i<4 else (.029 if i<8 else .024)
            for j in range(4):
                a,b=L[j],H[j]
                k=(j+1)%4
                lo,hi=rect(*a,w,w),rect(*b,w1,w1)
                if hit and i==1 and j==0:
                    mid=rect(-1.966,-2.044,1.033,.084,.084)
                    g.skin(lo,mid,'char')
                    g.skin(mid,hi,'leg')
                else:
                    g.skin(lo,hi,'leg' if smoked and j==2 else main)
                # Broken outside corner of the south-west leg. Leave a clear
                # gap through both faces, including part of the horizontal tie.
                torn=hit and ((j==0 and i in (0,1,2)) or (j==3 and i in (0,1)))
                if i+1 not in (4,8) and not (torn and i<2):
                    g.beam(b,H[k],th*1.35,trim,th*1.03)
                if not torn:
                    g.beam(a,H[k],th,br,ref=(0,1,0) if j%2==0 else (1,0,0))
                    g.beam(L[k],b,th*.94,br if j in (0,3) else 'web',
                           ref=(0,1,0) if j%2==0 else (1,0,0))
            # Paired stair and inclined lift ways within each open leg.
            xc=-(o+u)*.5
            xt=-(o1+u1)*.5
            for side in (-1,1):
                def way(c,s,h):
                    return rect(c+side*s*.135,c-side*s*.135,h,s*.177,s*.19)
                g.skin(way(xc,o-u,z),way(xt,o1-u1,z1),
                       'black' if smoked else ('duct' if side==1 else 'stairs'))
                # Guide shoe along each inclined duct.
                r=.212*side
                g.beam((xc+r*(o-u),xc-r*(o-u),z),(xt+r*(o1-u1),xt-r*(o1-u1),z1),
                       .026 if i<4 else .019,'burnt' if smoked else 'rust' if i<2 else 'brace')
            if i in (1,3,6,9):
                g.beam(H[0],H[2],.038,'web')
                g.beam(H[1],H[3],.035,'web')
        g.box(-1.915,-1.915,.318,.392,.392,.057,'black','joint')
        if hit:
            bent(g,[(-.966,-1.527,1.72),(-1.32,-1.82,1.42),(-1.48,-2.06,1.24),
                    (-1.55,-2.156,.87)],.047,'burnt',(0,1,0))
            bent(g,[(-1.75,-1.135,1.24),(-2.08,-1.435,.987),(-2.253,-1.489,.693),
                    (-2.32,-1.4,.604)],.051,'rust',(1,0,0))
            bent(g,[(-1.13,-1.75,1.24),(-1.00,-1.954,.989),(-.893,-2.025,.623)],.043,'char',(0,1,0))
            g.beam((-1.555,-2.275,.31),(-1.65,-2.199,.492),.039,'char',caps=True)
        # Small riveted collars at prominent load transfers.
        for i in [1,3,6,9]:
            w=pile[i][-1]
            for j,(x,y,z) in enumerate(corners(i)):
                if j!=2:
                    g.box(x,y,z,1.31*w,1.31*w,1.04*w,'burnt' if hit and i<4 else 'joint','web')
    g.turn=0

# Each arch lies on a sloping facade. Its depth is interpolated from the
# same chord table, keeping springers flush against the legs on all sides.
def facade(z):
    for i,(h,x,_,_) in enumerate(pile[1:],1):
        if z<=h:
            z0,x0=pile[i-1][:2]
            return x0+(x-x0)*(z-z0)/(h-z0)
    return pile[-1][1]

def arches(g):
    for turn in range(4):
        g.turn=turn
        def scorched(x):
            return (turn==0 and x<-.46) or (turn==3 and x>.46)
        def arc(t,dr=0,offset=0):
            z=.33+(1.517+dr)*cos(t)
            x=(1.73+dr)*sin(t)
            return (x,-facade(z)-.018-offset,z)
        count=24
        a=1.546
        angles=[-a+2*a*i/count for i in range(count+1)]
        for r,width,depth,key in [(0,.072,.071,'rib'),(.148,.043,.053,'rim')]:
            rings=[]
            for t in angles:
                rings.append([arc(t,r-width/2,-depth/2),arc(t,r-width/2,depth/2),
                              arc(t,r+width/2,depth/2),arc(t,r+width/2,-depth/2)])
            for i in range(count):
                k='burnt' if scorched(rings[i][0][0]) else key
                g.skin(rings[i][::-1],rings[i+1][::-1],k)
            g.end(rings[0],key)
            g.end(rings[-1],key,True)
        for i,t in enumerate(angles[:-1]):
            t1=angles[i+1]
            key='burnt' if scorched(arc(t)[0]) else 'brace'
            g.beam(arc(t,.148*(i%2)),arc(t1,.148*(1-i%2)),.026,key,ref=(0,1,0))
        # The ribs sit on cast springing blocks between the steel shoes.
        for sign in (-1,1):
            finish='burnt' if scorched(sign*1.8) else 'rust'
            g.box(1.807*sign,-2.261,.324,.272,.156,.059,finish,'web')
            g.box(1.807*sign,-2.252,.371,.229,.118,.045,finish,'joint')
        for i in range(3,count-3):
            t,t1=angles[i:i+2]
            key='char' if scorched(arc(t)[0]) else 'web'
            g.beam(arc(t,.148*(1-i%2)),arc(t1,.148*(i%2)),.019,key,ref=(0,1,0))
        # Radial fan in each spandrel, with slender king posts at the crown.
        for i in range(-5,6):
            t=i*.105
            p=arc(t,.153)
            x=p[0]
            key='burnt' if scorched(x) else 'rib'
            g.beam(p,(x*1.24,-facade(2.20)-.018,2.20),.036 if i%2==0 else .025,key,
                   ref=(0,1,0))
            if i%2==0 and abs(i)<5:
                g.beam(arc(t,0),p,.024,key,ref=(0,1,0))
    g.turn=0

def shaft(g):
    # The four sloping frames meet here. Above the knot the faces share
    # a single open truss, with a central narrow elevator shaft.
    mast=[(6.28,.454),(6.86,.391),(7.39,.342),(7.9,.299),(8.37,.263),
          (8.81,.235),(9.215,.211),(9.60,.194),(9.95,.181),(10.29,.169),
          (10.60,.159),(10.89,.153)]
    for i,((z,x),(h,y)) in enumerate(zip(mast,mast[1:])):
        w=.028+.06*x
        u=.028+.06*y
        t=.012+.032*x
        for side in range(4):
            g.turn=side
            g.skin(rect(-x,-x,z,w,w),rect(-y,-y,h,u,u),'spire')
            g.beam((-y,-y,h),(y,-y,h),1.35*t,'rim',t*1.2)
            g.beam((-x,-x,z),(y,-y,h),t,'brace',ref=(0,1,0))
            g.beam((x,-x,z),(-y,-y,h),t,'rib',ref=(0,1,0))
            if i<3:
                g.beam((0,-x,z),(0,-y,h),t*.8,'web')
            if i==0:
                g.beam((-.044,-x,z),(-y,-y,h),t,'post')
                g.beam((.044,-x,z),(y,-y,h),t,'post')
                g.beam((-.055,-x,z),(.055,-x,z),.043,'rib')
            if i in (0,3,6,9):
                g.beam((-y,-y,h-.056),(y,-y,h-.056),t*.78,'web')
        g.turn=0
        g.skin(rect(0,0,z,.112+x*.11,.112+x*.11),rect(0,0,h,.112+y*.11,.112+y*.11),'duct')
    g.box(0,0,5.401,.162,.162,1.81,'stairs','web')
    # Transfer beams and a maintenance walkway at the four-way junction.
    floor_ring(g,6.254,.898,.042,.135,'joint','web')
    for side in range(4):
        g.turn=side
        g.beam((-.117,-.529,5.72),(.117,-.529,5.72),.032,'web')
        g.beam((-.12,-.529,5.72),(.044,-.454,6.28),.02,'rib')
        g.beam((.12,-.529,5.72),(-.044,-.454,6.28),.02,'rib')
        g.beam((0,-.563,5.466),(.12,-.529,5.72),.021,'brace')
        g.beam((0,-.563,5.466),(-.12,-.529,5.72),.021,'brace')
    g.turn=0

def floor_ring(g,z,w,h,well,side,top='cap',below='web',burn=False):
    # Four trapezoids meet at mitres around an actual open centre.
    for s in range(4):
        g.turn=s
        a,b=w/2,well/2
        p=[(-a,-a,z),(a,-a,z),(b,-b,z),(-b,-b,z)]
        t=[(x,y,Z+h) for x,y,Z in p]
        smoky=burn and s in (0,3)
        g.face(t,top)
        g.face(p[::-1],'black' if smoky else below)
        g.face([p[2],p[3],t[3],t[2]],below)
        if smoky:
            cut=-a*.18 if s==0 else a*.18
            for i,(l,r) in enumerate([(-a,cut),(cut,a)]):
                key=side
                if (s==0)==(i==0):
                    key='scorched' if side=='frieze' else 'burnt'
                g.face([(l,-a,z),(r,-a,z),(r,-a,z+h),(l,-a,z+h)],key)
        else:
            g.face([p[0],p[1],t[1],t[0]],side)
    g.turn=0

def rail(g,z,w,h,n,style='straight',damage=False):
    a=w*.5
    span=w/n
    c=min(.023,h*.164)
    for side in range(4):
        g.turn=side
        front=damage and side==0
        for j in range(n):
            x=-a+j*span
            if front and j in (2,3,4):
                continue
            key='burnt' if front and j<7 else 'rib'
            g.beam((x,-a,z),(x,-a,z+h),c,key,c)
            if style=='arcade':
                # Shallow scalloped heads spring from the gallery stanchions.
                if front and j==1:
                    continue
                for s in (-1,1):
                    xx=x+span*(s==1)
                    g.beam((xx,-a,z+h*.55),(xx-s*span*.25,-a,z+h*.90),c*.73,key,c*.86)
            if style=='cross':
                g.beam((x,-a,z),(x+span,-a,z+h),.011,key)
                g.beam((x,-a,z+h),(x+span,-a,z),.011,key)
        if front:
            left=-a+span
            right=-a+span*5
            g.beam((-a,-a,z+h),(left,-a,z+h),c*1.2,'burnt',c*1.35)
            g.beam((right,-a,z+h),(a,-a,z+h),c*1.2,'rim',c*1.35)
            bent(g,[(left,-a,z+h),(left+.089,-a-.102,z+h*.66),
                    (left+.128,-a-.14,z-.052)],c*1.3,'char',(0,1,0))
            bent(g,[(right,-a,z+h),(right-.081,-a-.033,z+h*1.19),
                    (right-.155,-a-.085,z+h*.99)],c*1.3,'burnt',(0,1,0))
            g.beam((left+span,-a,z),(left+span*1.23,-a-.04,z+.047),c,'char',caps=True)
        else:
            g.beam((-a,-a,z+h),(a,-a,z+h),c*1.2,'rim',c*1.37)
            if style=='straight':
                g.beam((-a,-a,z+h*.48),(a,-a,z+h*.48),c*.68,'brace')
    g.turn=0

def pavilion(g,x,y,z,w,d,h,high):
    # Low glazed waiting galleries, with deep eaves and rolled zinc roofs.
    g.box(x,y,z+.012,w+.032,d+.028,.024,'joint','web')
    g.box(x,y,z+.5*h,w,d,h,['windows','joint','windows','joint'],'web',bottom=False)
    g.box(x,y,z+h,w+.06,d+.06,.024,'rim','roof')
    g.solid(rect(x,y,z+h+.012,w+.048,d+.048),
            rect(x,y,z+h+.070,w-.084,d*.47),'roof','roof',False)
    g.box(x,y,z+h+.073,w-.065,d*.49,.014,'rim','cap',bottom=False)
    if high:
        g.box(x-w*.31,y,z+h+.107,.09,.092,.060,'duct','web')
        g.box(x-w*.31,y,z+h+.142,.112,.11,.018,'cap')
    for j in range(5):
        xx=x+w*(j*.25-.5)
        g.beam((xx,y-d*.5-.006,z+.02),(xx,y-d*.5-.006,z+h),.017,'rim')

def decks(g):
    floor_ring(g,2.174,2.806,.036,1.465,'web','rib','black',True)
    floor_ring(g,2.21,2.831,.095,1.434,'frieze','cap','web',True)
    floor_ring(g,2.305,2.884,.031,1.405,'rim','cap','web',True)
    rail(g,2.336,2.833,.149,16,'arcade',True)
    rail(g,2.336,1.447,.103,8)
    for turn in range(4):
        g.turn=turn
        if turn in (0,2):
            pavilion(g,0,-1.040,2.336,1.241,.371,.169,turn==2)
        else:
            for side in [-1,1]:
                pavilion(g,side*.375,-1.032,2.336,.529,.302,.143,side==1)
        if turn in (0,2):
            # Clerestory along the roof ridge of the longer galleries.
            g.box(0,-1.04,2.608,.847,.119,.059,'windows','web',bottom=False)
            g.box(0,-1.04,2.642,.907,.159,.018,'cap','roof')
        # Diagonal bearers tie the open well to the outer gallery.
        for l in [-1,1]:
            g.beam((l*.87,-.846,2.18),(l*.46,-1.343,2.18),.058,'web')
            g.beam((l*.881,-.881,2.004),(l*.506,-1.04,2.192),.054,'rib')
    g.turn=0
    floor_ring(g,4.47,1.555,.035,.457,'web')
    floor_ring(g,4.505,1.604,.078,.428,'frieze')
    floor_ring(g,4.583,1.644,.028,.418,'rim')
    rail(g,4.611,1.61,.105,11,'cross')
    for turn in range(4):
        g.turn=turn
        for side in (-1,1):
            g.beam((side*.377,-.786,4.17),(0,-.73,4.486),.036,'rib')
            g.beam((side*.767,-.767,4.25),(side*.766,-.766,4.49),.039,'web')
        if turn in (1,3):
            pavilion(g,0,-.499,4.61,.541,.287,.132,False)
        else:
            g.box(0,-.504,4.70,.523,.296,.182,'windows','roof',bottom=False)
    g.turn=0
    floor_ring(g,4.795,1.431,.036,.384,'joint','roof')
    rail(g,4.831,1.414,.088,9)
    for turn in range(4):
        g.turn=turn
        g.beam((-.546,-.562,4.618),(.546,-.562,4.793),.027,'web')
        g.beam((.546,-.562,4.618),(-.546,-.562,4.793),.027,'web')
        g.box(.115,-.444,4.886,.164,.145,.108,'duct','cap')
        g.box(.115,-.444,4.945,.188,.17,.022,'rim','roof')
        g.beam((-.234,-.63,5.032),(0,-.563,5.466),.025,'brace')
        g.beam((.234,-.63,5.032),(0,-.563,5.466),.025,'brace')
    g.turn=0

def finial(g):
    for side in range(4):
        g.turn=side
        for s in [-1,1]:
            g.beam((s*.157,-.157,10.56),(s*.244,-.244,10.891),.024,'post')
            g.beam((0,-.157,10.63),(s*.214,-.224,10.882),.02,'rib')
    g.turn=0
    g.solid(rect(0,0,10.785,.368,.368),rect(0,0,10.872,.48,.48),'frieze','web')
    g.box(0,0,10.894,.531,.531,.044,'rim','cap')
    g.box(0,0,10.989,.425,.425,.146,'windows','roof',bottom=False)
    g.box(0,0,11.078,.519,.519,.032,'rim','roof')
    rail(g,11.094,.492,.085,4)
    g.box(0,0,11.172,.339,.339,.156,'windows','roof',bottom=False)
    g.box(0,0,11.268,.394,.394,.036,'post','roof')
    g.solid(rect(0,0,11.286,.384,.384),rect(0,0,11.408,.247,.247),'roof','cap',False)
    def octagon(h,d):
        return [(cos((k+.5)*pi/4)*d/2,sin((k+.5)*pi/4)*d/2,h) for k in range(8)]
    # Antenna starts with a stepped lantern on the upper observation room.
    tiers=[(11.404,.242),(11.54,.219),(11.555,.272),(11.59,.272),
           (11.60,.17),(11.742,.17),(11.782,.133),(12.01,.128),
           (12.04,.106),(12.39,.093),(12.40,.076),(12.829,.063),
           (12.852,.045),(13.236,.039),(13.246,.025),(13.48,.017)]
    for i,((a,w),(b,v)) in enumerate(zip(tiers,tiers[1:])):
        g.skin(octagon(a,w),octagon(b,v),['duct','rim','rib','cap','windows','rim',
                'spire','joint','rib','joint','spire','joint','rib','joint','spire'][i])
    g.end(octagon(*tiers[-1]),'rim')
    for h,w in [(11.803,.17),(11.956,.156),(12.24,.137),(12.62,.113),
                (12.81,.097),(13.099,.066)]:
        g.solid(octagon(h,w),octagon(h+.023,w),'rim','cap')
    for s in range(4):
        g.turn=s
        g.beam((-.138,-.138,11.323),(-.049,-.049,11.818),.019,'rib')
    g.turn=0

region('limestone',1320,8,592,240,'Stone')
region('chip',1320,123,81,36,'Stone',2)
region('coal',1341,272,136,147,'Stone',4)
region('tread',1300,1162,696,104,'Stone',3)
region('curb',1280,1152,768,128,'Paving')

def foundations(g):
    g.box(0,0,.016,5,5,.032,'curb','place')
    for leg in range(4):
        g.turn=leg
        c=-1.915
        stone='smoked' if not leg else 'ashlar'
        coping='smoked' if not leg else 'limestone'
        g.box(c,c,.052,1.04,1.04,.04,'blocks',coping,.059,False)
        g.solid(rect(c,c,.072,.996,.996,.052),
                rect(c,c,.226,.929,.929,.048),stone,coping,False)
        g.box(c,c,.235,.961,.961,.018,'blocks','chip',.049,False)
        g.box(c,c,.269,.998,.998,.05,'blocks',coping,.054,False)
        # Stair with flanking stone cheeks on the two inward faces.
        for s in (0,1):
            def orient(x,y):
                return (x,y) if s==0 else (y,x)
            for j in range(5):
                x,y=orient(c,-1.105-j*.071)
                d,w=orient(.357,.079)
                g.box(x,y,.053+j*.026,d,w,.042+j*.052,'blocks','tread',bottom=False)
            for j in [-1,1]:
                x,y=orient(c+j*.201,-1.256)
                w,d=orient(.052,.385)
                lo=rect(x,y,.033,w,d)
                hi=[(a,b,.103+(-1.062-(a if s else b))*.612) for a,b,z in lo]
                g.solid(lo,hi,stone,'tread',False)
    g.turn=0

def damage(g):
    # Broken plates and members on the plaza, with a few separated fragments.
    for p,q,w,key in [
        ((-1.397,-1.594,.057),(-.774,-1.206,.056),.051,'char'),
        ((-1.141,-1.748,.056),(-.636,-1.509,.057),.052,'rust'),
        ((-1.182,-1.663,.117),(-1.426,-.932,.059),.056,'burnt'),
        ((-1.887,-1.005,.058),(-2.14,-.563,.047),.039,'burnt'),
        ((-.843,-1.887,.048),(-.458,-2.003,.048),.033,'leg')]:
        g.beam(p,q,w,key,w*.88,True)
        g.beam((p[0],p[1],p[2]+w*.42),(q[0],q[1],q[2]+w*.42),
               w*.20,'rib' if key=='rust' else 'burnt',w*1.36,True)
    rng=random.Random(271)
    # Small fractured limestone pieces with asymmetric sloping tops.
    for i in range(49):
        cx,cy=rng.choice([(-1.175,-1.402),(-1.612,-.954),(-.768,-1.862),(-1.147,-2.104)])
        x=cx+rng.uniform(-.336,.336)
        y=cy+rng.uniform(-.254,.254)
        if x<-1.39 and y<-1.39 or (-2.15<x<-1.695 and y<-1.029) or (x<-1.06 and -2.15<y<-1.685):
            continue
        a=rng.uniform(.026,.109)*(.61 if i>20 else 1.)
        h=rng.uniform(.55,1.47)*a
        n=rng.choice((4,5,6))
        lo=[]
        hi=[]
        ang=rng.uniform(0,2*pi)
        for k in range(n):
            theta=ang+2*pi*k/n
            dx=a*cos(theta)
            dy=.74*a*sin(theta)
            lo.append((x+dx,y+dy,.031))
            hi.append((x+.71*dx+.1*a,y+.71*dy-.18*a,.032+h*(.88+.24*sin(theta))))
        key=rng.choice(['coal','coal','chip','limestone','chip'])
        g.solid(lo,hi,key,key,False)

def model():
    root=bpy.data.objects.new('Paris_EiffelTower',None)
    bpy.context.collection.objects.link(root)
    tower=Geometry('Tower')
    base=Geometry('Base')
    for f in (legs,arches,shaft,decks,finial):
        f(tower)
    for f in (foundations,damage):
        f(base)
    print('Geometry:',tower.tris,'tower,',base.tris,'base',flush=True)
    assert tower.tris+base.tris<=25000
    return root,tower,base

def export():
    result=bpy.ops.export_scene.gltf(
        filepath=str(GLB),export_format='GLB',export_yup=True,export_apply=True,
        export_normals=True,export_texcoords=True,export_materials='EXPORT',
        export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
        export_keep_originals=False,export_cameras=False,export_lights=False,
        export_animations=False,export_skins=False,export_morph=False,
        export_extras=False,export_unused_images=False)
    assert 'FINISHED' in result

def preview_stage(scene):
    # This stage is created only *after* the binary scene has been written.
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=11
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=3
    scene.cycles.diffuse_bounces=2
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.052
    scene.cycles.adaptive_min_samples=4
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.color_depth='8'
    scene.render.resolution_percentage=100
    scene.render.film_transparent=False
    scene.render.use_file_extension=True
    scene.render.filter_size=1.17
    scene.world=bpy.data.worlds.new('Overcast')
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.83,.882,1.,1.)
    bg.inputs['Strength'].default_value=.52
    def softbox(p,power,size,color):
        light=bpy.data.lights.new('Cloud cover','AREA')
        light.energy=power
        light.shape='DISK'
        light.size=size
        light.color=color
        obj=bpy.data.objects.new('Cloud cover',light)
        scene.collection.objects.link(obj)
        obj.location=p
        obj.rotation_euler=(Vector((0,0,4.7))-Vector(p)).to_track_quat('-Z','Y').to_euler()
    softbox((-7,-10,16.2),3220,9.2,(1.,.971,.934))
    softbox((7,5,12),1540,7.5,(.925,.946,1.))
    sun=bpy.data.lights.new('Soft daylight','SUN')
    sun.energy=1.33
    sun.angle=.32
    daylight=bpy.data.objects.new('Soft daylight',sun)
    scene.collection.objects.link(daylight)
    daylight.rotation_euler=Vector((.87,.22,-1.5)).to_track_quat('-Z','Y').to_euler()
    # Large muted stone flags on the studio ground, in world coordinates.
    bpy.ops.mesh.primitive_plane_add(size=140, location=(0,0,-.003))
    ground=bpy.context.object
    mat=bpy.data.materials.new('Presentation pavement')
    ground.data.materials.append(mat)
    tree=mat.node_tree
    shader=tree.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value=.97
    shader.inputs['Specular IOR Level'].default_value=.12
    def node(kind,**settings):
        n=tree.nodes.new('ShaderNode'+kind)
        for k,v in settings.items():
            socket=n.inputs[k.replace('_',' ')]
            if isinstance(v,bpy.types.NodeSocket):
                tree.links.new(v,socket)
            else:
                socket.default_value=v
        return n
    xyz=node('TexCoord').outputs['Object']
    brick=node('TexBrick',Vector=xyz,Scale=1.,Brick_Width=.783,Row_Height=.485,
               Mortar_Size=.004,Mortar_Smooth=.95,
               Color1=(.285,.293,.301,1),Color2=(.249,.255,.263,1),Mortar=(.145,.151,.157,1))
    fine=node('TexNoise',Vector=xyz,Scale=85.,Detail=2.5,Roughness=.7)
    patina=node('TexNoise',Vector=xyz,Scale=.48,Detail=5.,Roughness=.68)
    wash=node('MixRGB',Fac=.24,Color1=brick.outputs[0],Color2=patina.outputs[0])
    wash.blend_type='MULTIPLY'
    colour=node('MixRGB',Fac=.17,Color1=wash.outputs[0],Color2=fine.outputs[0])
    colour.blend_type='MULTIPLY'
    tree.links.new(colour.outputs[0],shader.inputs['Base Color'])
    bump=node('Bump',Height=brick.outputs[0],Strength=.25,Distance=.012)
    tree.links.new(bump.outputs[0],shader.inputs['Normal'])
    cam=bpy.data.cameras.new('Survey')
    obj=bpy.data.objects.new('Survey',cam)
    scene.collection.objects.link(obj)
    scene.camera=obj
    cam.type='ORTHO'
    cam.clip_end=200
    return obj

def render_views(scene):
    cam=preview_stage(scene)
    def render(path,w,h,scale,target,direction):
        scene.render.resolution_x=w
        scene.render.resolution_y=h
        cam.location=Vector(target)+Vector(direction)*40
        cam.rotation_euler=((0.,0.,0.) if direction[2]==1 else
                            (-Vector(direction)).to_track_quat('-Z','Y').to_euler())
        cam.data.ortho_scale=scale
        print('Rendering',path, w, 'x', h,flush=True)
        scene.render.filepath=str(HERE/path)
        bpy.ops.render.render(write_still=True)
    a,b=radians(50),radians(23)
    reach=2.5*(abs(sin(b))+abs(cos(b)))
    bottom=-reach*sin(a)
    top=13.48*cos(a)
    mid=(top+bottom)*.5/cos(a)
    dim=1600
    render('preview.png',int(dim*.75),dim,(top-bottom)*1.109,(0,0,mid),
           (sin(b)*cos(a),-cos(b)*cos(a),sin(a)))
    render('preview-top.png',1280,1280,5.91,(0,0,0),(0,0,1))

def binary_scene():
    data=GLB.read_bytes()
    magic,version,size,n,kind=struct.unpack_from('<4sIII4s',data)
    assert (magic,version,size,kind)==(b'glTF',2,len(data),b'JSON')
    return json.loads(data[20:20+n]),data[20+n:]

def share_atlas():
    # Blender can emit multiple texture entries for the same sampler/image
    # pair. Keep a single reference without re-encoding the binary payload.
    doc,binary=binary_scene()
    assert len(doc['images'])==1
    tex=doc['textures'][0]
    assert all(item==tex for item in doc['textures'])
    doc['images'][0]['name']='Paris_Weathering'
    doc['textures']=[tex]
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
    j=json.dumps(doc,separators=(',',':')).encode()
    j+=b' '*(-len(j)%4)
    header=struct.pack('<4sIII4s',b'glTF',2,20+len(j)+len(binary),len(j),b'JSON')
    GLB.write_bytes(header+j+binary)

def verify():
    init_scene()
    doc,binary=binary_scene()
    size=GLB.stat().st_size
    assert size<6000000 and len(doc['images'])==len(doc['textures'])==1
    assert len(doc['buffers'])==1 and 'uri' not in doc['buffers'][0]
    assert not any(doc.get(key) for key in ('animations','skins','cameras'))
    assert not any('KHR_lights_punctual' in n.get('extensions',{}) for n in doc['nodes'])
    for entry in doc['images']:
        print('Packed image:',entry)
        assert 'bufferView' in entry and 'uri' not in entry
        assert entry['mimeType']=='image/jpeg'
        view=doc['bufferViews'][entry['bufferView']]
        start=8+view.get('byteOffset',0)
        jpeg=binary[start:start+view['byteLength']]
        assert jpeg[:2]==b'\xff\xd8' and jpeg[-2:]==b'\xff\xd9'
    assert doc['textures'][0]['source']==0
    for m in doc['materials']:
        pbr=m['pbrMetallicRoughness']
        assert pbr['baseColorTexture']['index']==0 and pbr['roughnessFactor']>.8
        assert m.get('alphaMode','OPAQUE')=='OPAQUE'
        assert not any(m.get('emissiveFactor',[]))
    result=bpy.ops.import_scene.gltf(filepath=str(GLB))
    assert 'FINISHED' in result
    bpy.context.view_layer.update()
    objs={o.name:o for o in bpy.context.scene.objects}
    assert set(objs)=={'Paris_EiffelTower','Base','Tower'}
    root=objs['Paris_EiffelTower']
    assert root.type=='EMPTY' and root.parent is None
    assert root.matrix_world.translation.length<.00001
    mats=sorted(m.name for m in bpy.data.materials if m.users)
    assert mats==['Dark','Iron','Paving','Stone'],mats
    images=[i for i in bpy.data.images if i.type=='IMAGE' and i.users]
    print('Loaded images:',[(i.name,tuple(i.size)) for i in images])
    assert len(images)==1 and tuple(images[0].size)==(2048,2048)
    print('File:',GLB.name, size,'bytes')
    print('Materials:',', '.join(mats))
    print('Paris_EiffelTower  EMPTY  parent=None  origin=(0,0,0)')
    stats={}
    points=[]
    for name in ('Tower','Base'):
        o=objs[name]
        assert o.parent==root and o.type=='MESH'
        mesh=o.data
        assert len(mesh.uv_layers)==1
        mesh.calc_loop_triangles()
        n=len(mesh.loop_triangles)
        assert all(t.area>1e-10 for t in mesh.loop_triangles)
        prim=next(item['primitives'] for item in doc['meshes'] if item['name']==name)
        assert all(p.get('mode',4)==4 for p in prim)
        assert sum(doc['accessors'][p['indices']]['count'] for p in prim)==n*3
        used=', '.join(m.name for m in mesh.materials)
        stats[name]=(n,used)
        print(name,'MESH, parent='+o.parent.name, f'{n:,} triangles, materials =',used)
        for v in mesh.vertices:
            p=o.matrix_world@v.co
            points.append((p.x,p.z,-p.y))
    total=sum(n for n,_ in stats.values())
    assert total<=25000
    lower=tuple(min(axis) for axis in zip(*points))
    upper=tuple(max(axis) for axis in zip(*points))
    dims=[hi-lo for lo,hi in zip(lower,upper)]
    def xyz(a):
        return ' × '.join(f'{v:.3f}' for v in a)
    print('Triangles:',total)
    print('Bounds in glTF (X, height, Z):',lower,'to',upper)
    print('Dimensions:',xyz(dims),'tiles')
    assert all(abs(a-b)<.0001 for a,b in zip(lower,(-2.5,0,-2.5)))
    assert abs(upper[0]-2.5)<.0001 and abs(upper[2]-2.5)<.0001
    assert 13<=dims[1]<=14
    print('All import and binary checks passed.',flush=True)
    notes=f"""# Paris · Eiffel Tower

Static landmark for the Paris map. All measurements use one tile per Blender unit. The root is at the centre of the underside of the plinth. In glTF, X runs across the frontage, Y is height, and the front faces positive Z. The scorched pile is at negative X and positive Z.

## Verified export

A fresh Blender {bpy.app.version_string} process re-imported `eiffel_tower.glb` and measured the world-space vertices. Triangle counts agree with the index buffers in the binary.

| Object | Type | Parent | Triangles | Materials |
| --- | --- | --- | ---: | --- |
| Paris_EiffelTower | Empty | None | 0 | None |
| Tower | Mesh | Paris_EiffelTower | {stats['Tower'][0]:,} | {stats['Tower'][1]} |
| Base | Mesh | Paris_EiffelTower | {stats['Base'][0]:,} | {stats['Base'][1]} |
| **Total** | | | **{total:,}** | **4 materials** |

- Dimensions in glTF X, Y, Z are **{xyz(dims)}** tiles.
- X and Z each span −2.500 to +2.500. Y spans 0.000 to {upper[1]:.3f}. The root origin is (0, 0, 0).
- File size is **{size:,} bytes** ({size/1000000:.2f} MB). The mesh uses {total/250:.1f}% of the 25,000 triangle budget.
- One opaque 2048 × 2048 base-colour JPEG, baked at quality 88, is shared by all four matte materials. The image is embedded in buffer view {entry['bufferView']} with no URI. Each mesh has one UV set.
- The export contains no camera, lighting, animation or skin.

## Construction and scope

The four curved legs, main cross-bracing, arch ribs, guardrails, observation galleries and antenna are geometry. The damaged leg has a torn opening, three hanging members and a buckled chord. The broken gallery edge, soot, fallen metal and stone fragments are fixed in place.

The script rasterizes a shared UV atlas from procedural paint, stone and paving patterns. The square plaza has dedicated UV space. Repeated girders and architectural trim reuse strips for rivets, joints, relief and weathering. The stair and lift ways are simplified ducts. The galleries have no interiors. No flat-colour fallback was needed. All requested deliverables were produced.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_eiffel_tower.py` from this folder. The script generates its own texture, exports with `export_keep_originals=False`, and invokes a second factory-startup Blender process to verify the GLB and write these notes. The two renders use a separate presentation ground and overcast lighting added after export. The front three-quarter view looks down 50° and the overhead view places the damaged corner at lower left.

To check the current binary alone, append `-- --verify` to the command.
"""
    (HERE/'NOTES.md').write_text(notes,encoding='utf8')


def main():
    if '--verify' in OPTS:
        verify()
        return
    scene=init_scene()
    root,tower,base=model()
    image=bake_atlas(scene)
    mats=make_materials(image)
    for shape in (tower,base):
        shape.mesh_object(root,mats)
    export()
    share_atlas()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(Path(__file__).resolve()),'--','--verify'],check=True,cwd=HERE)
    render_views(scene)
    PAINT.unlink()

if __name__=='__main__':
    main()
