"""Build, texture, export and inspect the Stride field post.
Run from this directory with Blender 5.3.1, factory defaults, in background mode.
Use -- --check in a second process to run just the import audit.
"""
import bpy
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree
from math import sin, cos, atan2, pi, tau, radians, hypot
from pathlib import Path
from contextlib import contextmanager
from random import Random
import struct, json, sys, zlib, time

HERE = Path(__file__).resolve().parent
GLB = HERE/'gun-post.glb'
START = time.monotonic()
def report(*items):
    print('[%5.1fs]' % (time.monotonic()-START), *items, flush=True)

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def sat(x): return min(1.,max(0.,x))
def mix(a,b,t): return a+(b-a)*t
def band(x, center, w): return max(0.,1-abs(x-center)/w)
def vec(a): return Vector(a)
def zrot(a): return Matrix.Rotation(a,3,'Z')
def polar(a,r,z=0): return vec((r*cos(a),r*sin(a),z))
def rgb(h): return bytes.fromhex(h)
CX, CY = -.087, .064
DROP = (.706,-.706,0)
TURN = (CX,.024,.081)
PITCH = (CX,-.042,.482)
SC= 'Scaffold'
RB= 'Rubble'
ALL = ('Base','Net','Turret','Gun',SC,RB)
parents = {'IraqGunPost':None,**{n:'IraqGunPost' for n in (*ALL,'DropOff')},'Gun':'Turret'}
origins = {n:vec((0,0,0)) for n in parents}
origins.update(Turret=vec(TURN), Gun=vec(PITCH), DropOff=vec(DROP))
# One shared painted trim atlas. UVs wrap around folded fabric and revolved
# sections, with individual islands for shaped panels and ground projection.
ATLAS = {}
def swatch(name,mat,col,x,y,w,h):
    ATLAS[name]=(mat,rgb(col),x,y,w,h)
swatch('dirt','Ground','B59970',0,0,1024,1024)
for k,c in enumerate(('BDAE8B','AE9D77','998C68','C7B790','75654F')):
    swatch('bag'+str(k),'Canvas',c,512*(k//4),1024+256*(k%4),512,256)
swatch('tire','Canvas','39352D',512,1280,512,256)
swatch('team','TeamColor','939393',512,1536,512,256)
swatch('olive','Canvas','716E4D',512,1792,512,256)
tiles = [
 ('armor','Paint','C3AD82'), ('plate','Paint','AB976F'), ('lip','Paint','D0BA91'), ('paint','Paint','AC956E'),
 ('iron','Metal','645B4A'), ('rail','Metal','847763'), ('black','Metal','302D27'), ('bronze','Metal','B3965E'),
 ('case','Canvas','757050'), ('caseTop','Canvas','807953'), ('box','Canvas','A18D66'), ('boxTop','Canvas','AC9970'),
 ('burn','Canvas','4F4032'), ('burnTop','Canvas','604D3A'), ('web','Canvas','4C4B39'), ('rubber','Canvas','433F36'),
 ('wheel','Paint','B5A17C'), ('hatch','Paint','9E8B69'), ('pipe','Paint','C2AC85'), ('band','Metal','766D5D'),
 ('deck','Metal','7C705B'), ('grate','Metal','766F5F'), ('rock','Ground','BCA582'), ('pad','Ground','A18A6A'),
 ('char','Metal','3C362E'), ('ash','Ground','655441'), ('cord','Canvas','938362'), ('rag','Canvas','675B41'),
 ('rust','Metal','73543B'), ('lug','Paint','B39D79'), ('smoke','Ground','77614C'), ('axle','Paint','736C51')]
for k,(key,mat,color) in enumerate(tiles):
    swatch(key,mat,color,1024+(k%4)*256,(k//4)*256,256,256)
ATLAS['mesh']=('Net',None,0,0,512,512)

# Integer value-noise octaves. Each scanline is interpolated from two rows
# of lattice points. The result is deterministic on a CPU-only machine.
def octave(n,p,rng):
    out=bytearray(n*n)
    def row():
        keys=rng.randbytes(n//p+2)
        a=bytearray()
        for x in range(n//p+1):
            l=keys[x]*p
            d=keys[x+1]-keys[x]
            a.extend((l+d*i)//p for i in range(p))
        return a[:n]
    top=row()
    for y in range(0,n,p):
        bot=row()
        for j in range(min(p,n-y)):
            q=(y+j)*n
            out[q:q+n]=bytes((a*(p-j)+b*j)//p for a,b in zip(top,bot))
        top=bot
    return out

def png_chunk(code,payload):
    return struct.pack('>I',len(payload))+code+payload+struct.pack('>I',zlib.crc32(code+payload))
def write_png(path,w,h,rows,kind=6):
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+png_chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,kind,0,0,0))
        +png_chunk(b'IDAT',zlib.compress(b''.join(rows),5))+png_chunk(b'IEND',b''))

def bake_net(path):
    # Scrim on knotted cords. The two warped coordinates break up the
    # silhouettes of both the broad leaves and the much finer support yarn.
    r=Random(257)
    n=512
    low,mid,wob,fine=[octave(n,s,r) for s in (47,15,8,3)]
    grain=r.randbytes(n*n)
    rows=[]
    for y in reversed(range(n)):
        row=bytearray([0])
        for x in range(n):
            i=y*n+x
            f=(fine[i]-128)/128
            m=(mid[i]-128)/128
            q=(wob[i]-128)/128
            u=x/15.6+.18*sin(y/23)+.10*m+.045*q+.13*sin(y/48+x/52)
            v=y/28.0+.12*sin(x/19)+.09*q+.04*m+.15*cos(y/35-x/71)
            du=abs(u-round(u))
            dv=abs(v-round(v))
            cord=(du<.043 or dv<.038)
            # Fabric tabs, cut in offset, crescent-shaped runs.
            a=abs((u+.12*sin(v*4)+.057*f+.065*q)%1-.5)
            b=abs((v+.13*cos(u*5)+.052*f+.087*m)%1-.5)
            leaf=(a+.69*b < .405+.17*m+.106*f+.063*cos(3*u+v*2)) and (m+.54*q>-.93)
            edge=min(x,511-x,y*.85,(511-y)*.85)
            cut=edge<4.7+5.4*m+4.8*q+2*f
            alpha=255 if (leaf and not cut) or (cord and (edge>1 or not cut)) else 0
            tone=.80*(low[i]-128)+.34*(mid[i]-128)+9*f
            col=(110,99,68) if tone<-28 else ((148,136,94) if tone<20 else ((174,157,115) if tone<61 else (101,97,65)))
            if cord and not leaf: col=(92,82,58)
            value=12*f+13*q+(grain[i]-128)*.13-10*(a+b)
            row.extend((int(col[0]+value),int(col[1]+value),max(1,int(col[2]+value)),alpha))
        rows.append(row)
    write_png(path,n,n,rows)

def track(x,y):
    # Interrupted, worn-in diagonal tyre impressions.
    d=abs(abs(x-.706-.027*sin(6*y))-.143)
    if d>.066: return 0
    w=band(d,0,.064)
    s=((y+d*.42)/.044)%1
    return (6+17*band(s,.43,.35)+8*band(d,.043,.009)-5*band(s,.87,.18))*w

def bake_atlas(path):
    rng=Random(391)
    N=2048
    n1,n2,n3,n4=[octave(N,s,rng) for s in (84,23,7,3)]
    n5=rng.randbytes(N*N)
    canvas=bytearray(3*N*N)
    report('Painting ground, textile and hard-surface islands')
    for key,(mat,base,X,Y,W,H) in ATLAS.items():
        if key=='mesh': continue
        sack=key.startswith('bag')
        crate=key in ('case','caseTop','box','boxTop','burn','burnTop')
        cloth=key in ('team','olive','web','rag')
        metal=mat in ('Paint','Metal')
        edgepanel=key in ('armor','plate','grate','deck','hatch')
        for j in range(H):
            v=sat((j-4)/(H-9))
            t=min(v,1-v)
            for i in range(W):
                u=sat((i-4)/(W-9))
                s=min(u,1-u)
                l=(Y+j)*N+X+i
                a,b,c,d,f=(n1[l]-128)/128,(n2[l]-128)/128,(n3[l]-128)/128,(n4[l]-128)/128,(n5[l]-128)/128
                dust=0
                value=11*a+8*b+6*c+4*d+10*f
                if key=='dirt':
                    x,y=2*u-1,2*v-1
                    dx,dy=x-CX,y-CY
                    radius=hypot(dx,dy)+.011*c+.005*d
                    value=14*a+10*b+8*c+10*d+18*f
                    value+=max(0,d+.62*f-.64)*26-max(0,-c+.7*f-.68)*30
                    value-=22*band(radius,.61,.114)+33*band(radius,.446,.079)
                    value-=14*band(radius,.780,.043)-9*band(radius,.823,.06)
                    if radius<.61:
                        value-=15+14*band(radius,.527,.012)
                        if (x+.03)**2+(y+.21)**2+.02*b<.043: value-=24
                    if x>.37 and y<.11: value-=track(x,y)*sat((.1-y)*2)*1.6
                    if x<-.57:
                        value-=track(1.56+x,y-.14)*sat(-3*(x+.57))*.74
                    if y>.58:
                        value-=track(x+.778,y)*.8
                    if b+.46*c+.39*d<-.78: value-=13
                elif key=='pad':
                    x,y=.46+.492*u,-.952+.492*v
                    value=13*a+9*b+9*c+11*d+19*f-track(x,y)*2.58
                    oil=((u-.54)**2+(v-.43)**2*.85)+.013*c+.018*b+.006*d
                    value-=43*sat((.035-oil)*69)+19*sat((.069-oil)*60)
                    if (u-.27)**2+(v-.62)**2+.004*c<.006: value-=50
                    value-=25*sat(1-min(s,t)*14)
                elif sack:
                    # UV V circles the girth, with its join on the underside.
                    seam=abs(t-.23+.007*c+.008*b)
                    cross=abs(s-.050-.007*b-.003*d)
                    fade=sat(1-4*s)
                    pleat=sin(49*v+18*s+2*b+.9*c+2*sin(11*v)) + .43*cos(104*v-22*s+2*c)
                    value=16*a+13*b+10*c+9*d+18*f
                    value+=5-56*(1-2*t)**1.38-39*sat(1-s*7)
                    value-=19*sat(.3-1.25*a-.9*b-.3*c)*sat(1.45-1.8*t)
                    value+=fade*(16*pleat-8)-24*sat(1-cross*123)+6*band(cross,.015,.009)
                    value-=30*sat(1-seam*60)-7*band(seam,.019,.009)
                    value-=12*band(t,.16,.11)*max(0,1.2*b+c)
                    value+=3*((i+2*(j%2))%4-1.5)
                    if key=='bag4': value-=28*sat(.8+a+b*.4)
                elif key=='tire':
                    angle=(u*28+2.1*abs(v-.5)+.17*(v>.5))%1
                    value=8*a+6*b+6*c+7*f+11*abs(v-.5)
                    value+=10*band(angle,.28,.15)-22*band(angle,.08,.19)
                    value-=14*band(abs(v-.5),.26,.048)+15*band(v,.5,.037)
                    dust=8*max(0,a+b+c)
                elif cloth:
                    value=12*a+10*b+7*c+5*d+11*f+6*sin(81*u+2*b+5*v)
                    value+=3*cos(2.4*j)+2*sin(2.3*i)
                    value-=33*sat(1-min(t,s)*18)
                    value-=19*band(t,.041,.006)+18*band(s,.024,.004)
                    value-=15*max(0.,cos(60*u+sin(8*v))+a+c*.3)*sat(1-5*t)
                    dust=6*sat(b+c+1-5*v)
                elif crate:
                    top=key.endswith('Top')
                    value=10*a+9*b+7*c+9*f+4*sin(j*.7+2*c)+6*sin(123*v+1.9*b)
                    value-=34*sat(1-22*min(t,s))
                    line=v*(4 if top else 3)
                    value-=32*sat(1-abs(line-round(line))*22)
                    if not top:
                        value-=22*band(v,.816,.019)+16*band(v,.14,.026)
                        if s<.069: value+=12
                        if .40<u<.60 and .43<v<.54: value-=38
                    if abs(s-.153)<.037:
                        value-=42+12*band(abs(s-.153),.032,.005)
                        if not top and .68<v<.85: value+=19
                        if (s-.153)**2+(t-.09)**2<.00036: value+=25
                    if key.startswith('burn'): value-=27*sat(.5+a+b*.7+c*.3)
                    dust=11*sat(.55+c+b-2*v)
                elif metal:
                    value=12*a+9*b+8*c+6*d+13*f
                    dist=min(s,t)
                    if key in ('pipe','band'): dist=t if key=='pipe' else .42
                    value+=6-16*(1-v)**3
                    value-=29*sat(1-dist*16)+19*sat(.52+b+c*.3-3*v)
                    if edgepanel: value-=21*sat(.79-3*v+.28*a+.25*c)
                    scar=dist+.013*c+.008*d+.017*b
                    if scar<.039: value-=max(0,34+21*f+18*b)
                    if edgepanel:
                        value-=25*band(dist,.061,.007)-8*band(dist,.074,.007)
                        bolt=hypot(s-.095,t-.096)
                        value-=37*band(bolt,.016,.011)-15*band(bolt,.002,.012)
                        value-=10*band(s,.095,.019)*sat(1.15-abs(v-.79)*7+c*.45)
                    if key=='grate':
                        h=v*12
                        if .12<u<.88 and t>.082:
                            value-=50*band(h%1,.47,.39)-14*band(h%1,.91,.1)
                    if key=='deck':
                        rad=hypot(u-.5,v-.5)
                        value-=28*band(rad,.438,.008)+18*band(rad,.324,.014)
                        value+=9*sin(rad*320+c)
                    if key=='wheel':
                        rad=hypot(u-.5,v-.5)
                        value-=34*band(rad,.408,.031)+30*band(rad,.238,.01)
                        value-=44*band(hypot(rad-.324,((atan2(v-.5,u-.5)*1.27324+.5)%1-.5)*.24),.008,.035)
                    if key in ('rail','paint','plate','lug','iron'):
                        value-=18*band((u*2+v*.45+.01*d)%1,.47,.012)*sat(b+c)
                    dust=11*sat(.88+c+.38*b-v*2)
                else:
                    value=10*a+12*b+10*c+8*d+14*f-12*(1-v)
                    if key=='rubber':
                        rad=hypot(u-.5,v-.5)
                        value+=10*band(rad,.435,.008)-10*band(rad,.39,.013)
                    if key=='smoke': value-=41*sat(a+b*.58+c*.4+.56)
                q=3*((2047-(Y+j))*N+X+i)
                canvas[q]=max(3,min(248,int(base[0]+value+1.25*dust)))
                canvas[q+1]=max(3,min(245,int(base[1]+value*.95+dust)))
                canvas[q+2]=max(3,min(240,int(base[2]+value*.85+.61*dust)))
    # Save in sRGB without a display transform. Blender's own JPEG encoder
    # handles the final packed atlas, including the requested quality.
    temp=path.with_suffix('.png')
    write_png(temp,N,N,[b'\0'+canvas[i:i+N*3] for i in range(0,len(canvas),N*3)],2)
    im=bpy.data.images.load(str(temp))
    assert tuple(im.size)==(N,N)
    im.filepath_raw=str(path)
    im.file_format='JPEG'
    im.save(quality=88)
    bpy.data.images.remove(im)
    temp.unlink()
    report('Atlas complete')

JPG=HERE/'.gp-base.jpg'
PNG=HERE/'.gp-scrim.png'
def materials():
    if not (JPG.exists() and PNG.exists() and '--reuse' in sys.argv):
        bake_net(PNG)
        bake_atlas(JPG)
    ims = [bpy.data.images.load(str(p)) for p in (JPG,PNG)]
    for im,name in zip(ims,('Field textures','Scrim')):
        im.name=name
        im.pack()
    for name,m,r in (('Ground',0,.99),('Canvas',0,.96),('Metal',.36,.78),('Paint',.14,.85),('TeamColor',0,.97),('Net',0,.98)):
        mat=bpy.data.materials.new(name)
        mat.use_nodes=True
        nt=mat.node_tree
        p=nt.nodes.get('Principled BSDF')
        p.inputs['Roughness'].default_value=r
        p.inputs['Metallic'].default_value=m
        tex=nt.nodes.new('ShaderNodeTexImage')
        tex.location=(-420,260)
        tex.image=ims[int(name=='Net')]
        tex.extension='EXTEND'
        nt.links.new(tex.outputs['Color'],p.inputs['Base Color'])
        if name=='Net':
            mat.blend_method='CLIP'
            mat.alpha_threshold=.48
            nt.links.new(tex.outputs['Alpha'],p.inputs['Alpha'])

# The mesh builder stores world points until the pivots are assigned. Smooth
# rings have welded vertices, and hard edges keep independent corner UVs.
parts={k:[] for k in ALL}
which='Base'
rng=Random(1043)
R=rng.uniform
O=vec((0,0,0))
M=Matrix.Identity(3)
@contextmanager
def frame(pos=(0,0,0),rot=(0,0,0)):
    global O,M
    last=O,M
    O=O+M@vec(pos)
    M=M@(rot if isinstance(rot,Matrix) else Euler(rot).to_matrix())
    try: yield
    finally: O,M=last

QUV=((0,0),(1,0),(1,1),(0,1))
def face(pts,key,uv=QUV,smooth=False):
    pts=[tuple(O+M@vec(p)) for p in pts]
    if key=='dirt': uv=[(.5+x/2,.5+y/2) for x,y,z in pts]
    mat,_,x,y,w,h=ATLAS[key]
    pad=4.5 if key!='mesh' else .5
    n=2048 if key!='mesh' else 512
    tex=[((x+pad+u*(w-2*pad))/n,(y+pad+v*(h-2*pad))/n) for u,v in uv]
    assert len(pts)==len(tex)
    parts[which].append((pts,mat,tex,smooth))

def tri_count(k): return sum(len(f[0])-2 for f in parts[k])
def make_objects():
    objects={}
    for k in parents:
        mesh=None
        keys=[]
        if k in parts:
            pts,polys,coord,info=[],[],[],[]
            weld={}
            for ps,m,uv,smooth in parts[k]:
                if m not in keys: keys.append(m)
                poly=[]
                for p in ps:
                    if p not in weld:
                        weld[p]=len(pts)
                        pts.append(vec(p)-origins[k])
                    poly.append(weld[p])
                assert len(poly)==len(set(poly)), (k,poly)
                polys.append(poly)
                for t in uv: coord.extend(t)
                info.append((keys.index(m),smooth))
            mesh=bpy.data.meshes.new(k+' geometry')
            mesh.from_pydata(pts,[],polys)
            for m in keys: mesh.materials.append(bpy.data.materials[m])
            for p,(material,smooth) in zip(mesh.polygons,info):
                p.material_index=material
                p.use_smooth=smooth
            mesh.uv_layers.new(name='UVMap').data.foreach_set('uv',coord)
            mesh.update()
            assert not mesh.validate(verbose=True), k
        obj=bpy.data.objects.new(k,mesh)
        bpy.context.collection.objects.link(obj)
        if parents[k]:
            obj.parent=objects[parents[k]]
            obj.location=origins[k]-origins[parents[k]]
        objects[k]=obj
    bpy.context.view_layer.update()
    return objects

def box(c,d,key,top=None,rot=None,bottom=True):
    x,y,z=[v*.5 for v in d]
    with frame(c,rot or (0,0,0)):
        b=[(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z)]
        t=[(u,v,z) for u,v,_ in b]
        if bottom: face(b[::-1],key)
        face(t,top or key)
        for i in range(4): face([b[i-1],b[i],t[i],t[i-1]],key)

def axes(axis):
    n=vec(axis).normalized()
    u=vec((0,1,0)) if abs(n.x)>.92 else vec((1,0,0))
    v=n.cross(u).normalized()
    return v.cross(n),v,n

def beam(a,b,width,h,key,top=None):
    a,b=vec(a),vec(b)
    u,v,n=axes(b-a)
    with frame((a+b)*.5,Matrix([u,v,n]).transposed()):
        box((0,0,0),(width,h,(b-a).length),key,top)

def revolve(c,axis,profile,k,n=10,caps=(True,True),end=None,smooth=True,offset=0):
    # profile entries give distance along the axis and radial distance
    u,v,a=axes(axis)
    c=vec(c)
    ringpts=[u*cos(tau*i/n+offset)+v*sin(tau*i/n+offset) for i in range(n)]
    rings=[[c+a*y+r*point for point in ringpts] for y,r in profile]
    ks=[k]*(len(profile)-1) if isinstance(k,str) else k
    for j,(one,two) in enumerate(zip(rings,rings[1:])):
        for i in range(n):
            ip=(i+1)%n
            face([one[i],one[ip],two[ip],two[i]],ks[j],
                 [(i/n,0),((i+1)/n,0),((i+1)/n,1),(i/n,1)],smooth)
    uv=[(.5+.499*cos(tau*i/n+offset),.5+.499*sin(tau*i/n+offset)) for i in range(n)]
    if caps[0]: face(rings[0][::-1],end or ks[0],uv[::-1])
    if caps[1]: face(rings[-1],end or ks[-1],uv)

def rod(a,b,r,k,n=8,caps=(True,True),end=None,smooth=True):
    a,b=vec(a),vec(b)
    revolve(a,b-a,[(0,r),((b-a).length,r)],k,n,caps,end,smooth)

def disc(x,y,z1,z2,r,k,n,end=None,caps=(False,True)):
    rod((x,y,z1),(x,y,z2),r,k,n,caps,end)

def shard(x,y,z,r,h,key,n=5):
    a=R(0,tau)
    base=[polar(a+i*tau/n,R(.72,1.27)*r)+vec((x,y,z)) for i in range(n)]
    high=vec((x+r*R(-.36,.28),y+r*R(-.4,.41),z+h))
    for i in range(n):
        face([base[i-1],base[i],high],key,[(0,0),(1,0),(.4,1)])

def ground(state):
    # A slightly clipped earth skirt, with a recessed central floor. The pad
    # corner has a lower berm and enough bearing surface under its steel lip.
    n=40 if state=='Base' else 28
    rings=[]
    half=state==SC
    ruined=state==RB
    border=[]
    for j in range(6):
        ring=[]
        for i in range(n):
            a=tau*i/n
            if i==round(n*.875): a=atan2(-1-CY,1-CX)
            dx,dy=cos(a),sin(a)
            edge=min((1-CX* (1 if dx>0 else -1))/max(.001,abs(dx)),
                     (1-CY* (1 if dy>0 else -1))/max(.001,abs(dy)))
            ramp=dx>.28 and dy<-.28
            outer=max(.86,min(edge,R(1.04,1.17) if not ramp else 1.46))
            if i%(n//4)==0: outer=edge
            if ramp: outer=edge
            if j==0: border.append(outer)
            outer=border[i]
            rad=[.518,.603,.684,.776,.868,outer][j]
            if j<4: rad+=R(-.019,.019)
            z=[.023,.046,.114,.086,.010,0][j]
            if 0<j<4:
                entry=sat((abs(dx)-.145)*9) if dy>.6 else 1.
                z=.022+(z-.022)*entry
                if half: z=.015+(z-.015)*R(.48,1.19)
                elif ruined: z=.012+(z-.012)*(.38+.40*(.5+.5*cos(4*a+1.43)))
                else: z+=R(-.007,.006)
            # Stop the slope before the nearest point on the pad. The
            # intermediate toe ring keeps the long apron faces flat.
            if j==3 and dx>.27 and dy<-.27:
                rad=min(rad,.727)
                z=.014
            if j==4: rad=min(rad,outer-.026)
            x,y=CX+dx*rad,CY+dy*rad
            ring.append((x,y,z))
        rings.append(ring)
    mid=(CX,CY,.022)
    for i in range(n):
        nxt=(i+1)%n
        face([mid,rings[0][i],rings[0][nxt]],'dirt')
        for a,b in zip(rings,rings[1:]):
            face([a[i],b[i],b[nxt],a[nxt]],'dirt')
    if ruined:
        for x,y,r in [(CX,CY,.49),(.31,-.215,.275),(-.47,-.27,.235),(-.34,.422,.21)]:
            center=(x,y,.035)
            pts=[polar(tau*i/13,r*R(.78,1.13),.029)+vec((x,y,0)) for i in range(13)]
            for i in range(13):
                face([center,pts[i-1],pts[i]],'smoke',[(.5,.5)]+[(.5+.48*cos(tau*k/13),.5+.48*sin(tau*k/13)) for k in (i-1,i)])
    for _ in range({'Base':32,SC:17,RB:24}[state]):
        a=R(0,tau)
        r=R(.80,.883)
        x,y=CX+r*cos(a),CY+r*sin(a)
        if x>.39 and y<-.36: continue
        shard(x,y,.012,R(.012,.046),R(.027,.068),'rock' if not ruined else rng.choice(('ash','rock')),4)

def pad(state):
    with frame(DROP):
        box((0,0,.018),(.496,.496,.026),'rail','pad',bottom=False)
        for sign in [-1,1]:
            x=sign*.242
            box((x,.002,.035),(.021,.492,.030),'iron','rail',bottom=False)
            if state=='Base':
                for y in (-.179,.003,.192):
                    box((x,y,.050),(.033,.034,.013),'paint','lug',bottom=False)
                    disc(x,y,.055,.062,.008,'iron',5)
            box((.132*sign,.219,.034),(.22,.046,.015),'iron','grate',bottom=False)
        box((0,-.24,.028),(.465,.019,.014),'rail','plate',bottom=False)
        box((0,.239,.041),(.47,.024,.038),'iron','paint',bottom=False)
        if state=='Base':
            for x in (-.144,.144):
                box((x,.148,.033),(.086,.115,.008),'iron','grate',bottom=False)

# Full sacks use four hand-pinched cross sections. Lower detail sacks use
# three and retain the same sewn edge and pleat coordinates.
def bag(center,angle,length,width,height,detail=True,shade=None,curve=0,lean=0):
    key='bag'+str(shade if shade!=None else rng.choices([0,1,2,3],(4,5,2,3))[0])
    if detail:
        profile=[(-.06,-.475,0),(.399,-.36,.134),(.508,.048,.237),(.359,.416,.358),
                 (.017,.499,.5),(-.395,.388,.654),(-.506,.002,.774),(-.395,-.365,.895)]
        sections=[(-.51,.68,.56),(-.313,1,1),(.291,1,1),(.51,.73,.61)]
    else:
        profile=[(.303,-.434,.093),(.506,.013,.24),(.25,.47,.399),(-.335,.423,.64),(-.503,-.17,.799)]
        sections=[(-.511,.728,.66),(-.016,1.07,1.08),(.51,.762,.655)]
    with frame(center,(lean,R(-.058,.058),angle)):
        rings=[]
        for x,wy,hz in sections:
            offy,offz=R(-.035,.035),R(-.045,.051)
            ring=[]
            for y,z,v in profile:
                p=length*(x+R(-.028,.028))
                q=width*(offy+wy*y+R(-.027,.027))
                if curve: q+=.5*p*p/curve
                ring.append((p,q,height*(offz+hz*z+R(-.04,.04))))
            rings.append(ring)
        for j,(one,two) in enumerate(zip(rings,rings[1:])):
            u=sections[j][0]+.51
            up=min(1,sections[j+1][0]+.51)
            for i in range(len(profile)):
                ix=(i+1)%len(profile)
                v=profile[i][2]
                vp=profile[ix][2] if ix else 1
                face([one[i],one[ix],two[ix],two[i]],key,[(u,v),(u,vp),(up,vp),(up,v)],True)
        for side in (0,-1):
            pts=rings[side][::-1] if side==0 else rings[side]
            face(pts,key,[(.11+.14*y/width,.51+.31*z/height) for x,y,z in pts],True)

def wall():
    for course,num in enumerate((20,19,19)):
        radius=.693-course*.008
        arc=(tau-.49)/num
        for i in range(num):
            a=pi*.5+.245+(i+.5)*arc+(course%2)*.118+R(-.014,.014)
            r=radius+R(-.009,.009)
            pos=(CX+cos(a)*r,CY+sin(a)*r,.141+course*.086+R(-.007,.007))
            bag(pos,a+pi*.5+R(-.068,.068),r*arc*R(1.04,1.105),R(.163,.18),R(.097,.11),True,curve=r,lean=R(-.134,.134))

def crate(pos,a=0,kind='case',sc=1.,fine=True,tip=0):
    with frame(pos,(tip,0,a)):
        L,W,H=.208*sc,.112*sc,.094*sc
        facekey=kind+'Top'
        box((0,0,H*.5),(L,W,H),kind,facekey)
        if fine:
            box((0,0,.95*H),(L*1.046,W*1.048,H*.18),kind,facekey)
            for s in (-1,1):
                box((s*.344*L,0,H*1.05),(.014*sc,W*1.064,.009*sc),'web')

def stores():
    for angle,count,style in ((178,2,'case'),(148,3,'box'),(210,1,'box'),(12,2,'case'),(43,2,'box'),(-59,2,'case'),(-32,1,'box')):
        a=radians(angle)
        for j in range(count):
            p=vec((CX,CY,.038+j*.097))+polar(a,.524+R(-.007,.005))
            crate(p,a+pi*.5+R(-.036,.036),style if j!=1 else 'case',1,j==count-1)
    a=radians(-127)
    with frame(vec((CX,CY,.041))+polar(a,.517),(0,0,a+pi/2)):
        box((0,0,.057),(.25,.112,.111),'case','black')
        for sign in (-1,1):
            box((0,sign*.052,.126),(.254,.011,.044),'web')
        for i in range(5):
            x=(i-2)*.046
            z=R(.217,.251)
            disc(x,0,.102,z,.019,'bronze',7,'black')
            disc(x,0,z-.008,z,.021,'bronze',7,caps=(False,False))
    for x,y,a in ((.183,-.388,.3),(.27,-.342,.5),(-.063,-.464,1.7)):
        with frame((CX+x,CY+y,.046),(0,0,a)):
            rod((-.07,0,0),(.07,0,0),.016,'bronze',7,end='band')

def canopy(u,v):
    # Four non-coplanar suspension points. Pull the free front hem inwards
    # to leave the shield, barrel and front portion of the deck uncovered.
    su,sv=sin(pi*u),sin(pi*v)
    x=mix(mix(-.862,.681,u),mix(-.703,.529,u),v)+.070*sv*(1-2*u)
    y=.162+.701*v+.096*su*(1-1.77*v)+.011*sin(7*pi*u)*cos(pi*v)
    z=mix(mix(.731,.667,u),mix(.601,.644,u),v)-.137*su-.092*sv+.049*su*sv
    z+=.011*sin(10*pi*u+v*4)*sv+.013*sin(6*pi*v+u*4)*su
    return vec((x,y,z))

def netting():
    nx,ny=18,9
    points=[]
    for i in range(nx+1):
        col=[]
        for j in range(ny+1):
            p=canopy(i/nx,j/ny)
            if i not in (0,nx) or j not in (0,ny):
                p+=vec((R(-.013,.013),R(-.012,.012),R(-.013,.013)))
                if j in (0,ny):
                    p.z-=R(.003,.044)
                    p.y+=R(-.028,.029)
            col.append(p)
        points.append(col)
    for i in range(nx):
        for j in range(ny):
            c=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            face([points[x][y] for x,y in c],'mesh',[(x/nx,y/ny) for x,y in c],True)
    for ix,iy,peg in [(0,0,(-.976,-.149,.013)),(1,0,(.884,-.118,.012)),(0,1,(-.941,.967,.016)),(1,1,(.784,.959,.012))]:
        x,y,z=canopy(ix,iy)
        rod((x,y,.012),(x,y,z+.028),.011,'pipe',7,caps=(False,True),end='black')
        for h in (.46*z,z-.017):
            disc(x,y,h-.012,h+.021,.015,'band',6)
        anchor=vec(peg)
        knot=vec((x,y,z+.006))
        rod(anchor,knot,.0034,'cord',4,(False,False))
        rod(anchor,anchor+vec((.011,.009,.058)),.008,'iron',5,(False,True))
        rod(anchor.lerp(knot,.159),anchor.lerp(knot,.201),.007,'web',4,(False,False))
    # Bound corners connect the scrim to the tops even where the leaf
    # texture has missing tabs at the selvedge.
    for i,sx in ((0,1),(nx,-1)):
        for j,sy in ((0,1),(ny,-1)):
            for dx,dy in ((sx,0),(0,sy)):
                for t in (0,1,2):
                    rod(points[i+t*dx][j+t*dy],points[i+(t+1)*dx][j+(t+1)*dy],.0038,'web',3,(False,False))
    # Single grey air panel stitched onto the net, following the same folds.
    cloth={}
    for i in range(8):
        for j in range(7):
            p=canopy((9+i)/nx,(1+j)/ny)
            p.z=max(p.z,points[9+i][1+j].z)+.009+.004*sin(3*i+2*j)
            cloth[i,j]=p
    for i in range(7):
        for j in range(6):
            c=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            face([cloth[q] for q in c],'team',[(x/7,y/6) for x,y in c],True)

def platform(damaged=False):
    z=.03
    if damaged:
        revolve((0,0,z),(0,0,1),[(0,.435),(.045,.435)],'char',20,(False,True),'smoke')
        disc(0,0,.075,.108,.181,'black',12,'char')
        return
    revolve((0,0,0),(0,0,1),[(.022,.457),(.051,.457),(.062,.434),(.078,.433)],
            ['black','rail','iron'],32,(False,True),'deck')
    disc(0,0,.078,.085,.314,'band',24,'hatch')
    for j in range(12):
        a=tau*j/12
        disc(.398*cos(a),.398*sin(a),.077,.09,.012,'iron',5,'rail')

def wheel(sign,mode):
    fine=mode=='Base'
    burnt=mode==RB
    n=16 if fine else (9 if burnt else 12)
    c=(sign*.299,-.035,.268)
    axis=(sign,0,0)
    if fine:
        revolve(c,axis,[(-.054,.157),(-.037,.181),(.039,.181),(.057,.154)],
                ['rubber','tire','rubber'],n,(True,True),'rubber')
        revolve(c,axis,[(.056,.122),(.068,.109),(.062,.088)],['band','lip'],14,(False,True),'wheel')
        revolve(c,axis,[(.061,.048),(.082,.041)],'plate',9,(False,True),'iron')
        for i in range(6):
            y,z=.064*cos(i*tau/6),.064*sin(i*tau/6)
            rod((sign*.361,y-.035,z+.268),(sign*.374,y-.035,z+.268),.008,'iron',4,(False,True))
    else:
        rod((sign*.243,-.035,.268),(sign*.354,-.035,.268),.181,'tire',n,end='rubber')
        rod((sign*.352,-.035,.268),(sign*.374,-.035,.268),.103,'char' if burnt else 'plate',n,(False,True),'iron' if burnt else 'wheel')

def cheek(s,fine,burnt):
    # Bent and clipped dust shield, split down its centre.
    key='char' if burnt else 'armor'
    rim='rust' if burnt else 'lip'
    def bend(x,z):
        return vec((s*x,-.20+(z-.38)*.229+max(0,x-.267)*.72,z))
    def plank(points):
        uvs=[((x-.05)/.322,(z-.28)/.346) for x,z in points]
        fr=[bend(x,z) for x,z in points]
        bk=[p+vec((0,.024,0)) for p in fr]
        if s<0:
            fr.reverse()
            bk.reverse()
            uvs.reverse()
        face(fr,key,uvs)
        face(bk[::-1],'iron' if burnt else 'plate',uvs[::-1])
        for j in range(len(fr)):
            if abs(abs(fr[j].x)-.267)<1e-5 and abs(abs(fr[j-1].x)-.267)<1e-5: continue
            face([fr[j-1],bk[j-1],bk[j],fr[j]],rim if fr[j].z>.51 else 'band')
    plank([(.058,.294),(.267,.294),(.267,.624),(.104,.624),(.076,.577),(.076,.411),(.058,.383)])
    plank([(.267,.294),(.357,.328),(.375,.541),(.324,.624),(.267,.624)])
    if fine:
        for a,b in (((.097,.624),(.272,.624)),((.266,.624),(.329,.624)),((.324,.624),(.376,.542))):
            beam(bend(*a),bend(*b),.017,.024,'lip')
        beam(bend(.076,.39),bend(.076,.58),.017,.024,'iron')
        for x,z in ((.125,.588),(.231,.59),(.229,.342),(.106,.342),(.332,.512)):
            p=bend(x,z)
            rod(p+vec((0,.006,0)),p+vec((0,-.01,0)),.009,'band',5,(False,True),'lug')
        beam((s*.223,-.128,.492),(s*.168,.14,.20),.021,.024,'axle')
        beam(bend(.131,.319),bend(.306,.319),.019,.019,'band')

def carriage(mode):
    fine=mode=='Base'
    burnt=mode==RB
    key='char' if burnt else 'plate'
    sub='rust' if burnt else 'axle'
    if fine:
        platform()
        disc(0,0,.08,.123,.21,'iron',16,'plate')
    box((0,.008,.164),(.302,.265,.117),sub,key)
    rod((-.302,-.035,.268),(.302,-.035,.268),.057,'black',8,(False,False))
    box((0,-.021,.27),(.334,.232,.115),key,'iron')
    for s in (-1,1):
        wheel(s,mode)
        endx=.292 if mode!=SC else .041
        endy=.446 if mode!=SC else .627
        root=(s*.116,.034,.236)
        toe=(s*endx,endy,.134 if mode==SC else .097)
        beam(root,toe,.08,.097,key)
        box(toe,(.135,.092,.094),sub,'iron',rot=(.28,0,-s*.29))
        box((s*.102,-.036,.371),(.052,.173,.213),sub,key)
        if fine:
            beam((s*.116,.101,.271),(s*.29,endy,.13),.048,.034,'paint')
            box((s*.175,.194,.199),(.104,.048,.123),'band','iron',rot=(-.273,0,-s*.325))
            rod((s*.126,-.066,.482),(s*.162,-.066,.482),.05,'plate',10,(False,True),'wheel')
        cheek(s,fine,burnt)
    if fine:
        box((0,-.211,.33),(.268,.042,.108),'plate','lip')
        box((0,-.244,.33),(.152,.032,.052),'iron','lug')
        # Rolled plain canvas across the trails.
        revolve((0,.228,.319),(1,0,0),[(-.254,.049),(-.217,.068),(.219,.07),(.249,.056)],
                'team',10,end='web')
        for x in (-.171,.171):
            rod((x-.009,.228,.319),(x+.009,.228,.319),.073,'web',10,(False,False))
    elif mode==SC:
        rod((-.10,.318,.245),(.10,.318,.245),.077,'olive',8,end='web')
        beam((0,.492,.138),(0,.724,.094),.06,.058,'iron')

def gun(mode):
    fine=mode=='Base'
    burnt=mode==RB
    key='char' if burnt else 'paint'
    with frame((0,-.066,.482),(-.223 if not burnt else .12,0,0)):
        axis=(0,-1,0)
        box((0,.109,0),(.151,.243,.139),key,'char' if burnt else 'hatch')
        if fine:
            box((0,.216,0),(.163,.056,.159),'band','plate')
            box((0,.022,.058),(.124,.165,.07),'armor','hatch')
            revolve((0,0,0),axis,[(-.013,.073),(.175,.073),(.197,.064),(.318,.064),(.336,.048),(.720,.037),(.758,.039)],
                    ['band','lip','pipe','band','pipe','band'],12,(False,False))
            for y,rad,k in ((.215,.071,'paint'),(.303,.068,'iron'),(.362,.051,'paint'),(.714,.044,'iron')):
                rod((0,-y,0),(0,-y-.018,0),rad,k,12,(False,False))
            revolve((0,0,-.092),axis,[(.028,.035),(.302,.035),(.322,.028),(.375,.022)],
                    ['axle','band','iron'],9,(False,True),'black')
            # Deep shaded end, two separated vent slots and solid upper and
            # lower faces give the muzzle a distinct silhouette in plan view.
            revolve((0,0,0),axis,[(.746,.041),(.765,.062),(.896,.062),(.903,.056),(.903,.038),(.866,.036)],
                    ['band','black','rail','band','black'],12,(False,True),'black')
            for y in (.765,.822,.879):
                rod((0,-y,0),(0,-y-.018,0),.068,'band',10,(False,False),smooth=False)
            for s in (-1,1):
                box((0,-.827,s*.054),(.082,.137,.022),'iron','rail')
        elif burnt:
            rod((0,0,0),(0,-.416,0),.054,'char',8)
            rod((0,-.398,0),(.161,-.693,-.072),.039,'rust',7)
            rod((.155,-.682,-.07),(.205,-.764,-.088),.055,'char',7,end='black')
        else:
            revolve((0,0,0),axis,[(.00,.068),(.297,.068),(.322,.048),(.746,.037),(.771,.059),(.875,.059)],
                    ['pipe','band','pipe','band','iron'],9,(False,True),'black')
            rod((0,-.068,-.092),(0,-.378,-.092),.032,'axle',7)
            box((0,-.82,.051),(.079,.105,.023),'band')

def construction():
    ground(SC)
    pad(SC)
    for x,y,a,rows in ((-.70,.062,1.35,3),(.535,.21,1.89,3),(-.431,.575,.54,2)):
        with frame((x,y,0),(0,0,a)):
            for j in range(rows):
                for i in range(3 if j==0 else 2):
                    bag(((i-1 if j==0 else i-.5)*.211,R(-.024,.024),.126+.087*j),
                        R(-.128,.128),.226,.17,.112,False,lean=R(-.15,.15))
    for x,y,a,n in ((.624,-.744,.06,2),(.652,-.598,-.051,2),(.801,-.68,1.59,1)):
        for j in range(n):
            crate((x,y,.033+.098*j),a+R(-.034,.034),'case' if j else 'box',1.,j==n-1)
    with frame((-.04,.012,-.064),(0,0,-.357)):
        carriage(SC)
        gun(SC)
    for i in range(9):
        a=3.44+.159*i
        pos=vec((CX,CY,.045))+polar(a,R(.72,.78))
        shard(*pos,R(.069,.13),R(.083,.166),'rock',6)
    for a in (-1.4,-.74,.061,2.1):
        x,y,z=polar(a,.707)
        rod((CX+x,CY+y,.036),(CX+x+.021,CY+y,.282),.012,'cord',5,(False,True),'iron')

def wreck():
    ground(RB)
    pad(RB)
    with frame((TURN[0],TURN[1],0)):
        platform(True)
    with frame((.235,-.118,.054),zrot(-.975)@Matrix.Diagonal((.836,.836,.431))@Euler((.075,.317,0)).to_matrix()):
        carriage(RB)
        gun(RB)
    for i in range(20):
        if i in (0,6,7,8,9,13,14): continue
        a=pi*.5+i*tau/20
        for j in range(2 if i in (1,2,3,4,11,16,17,18) else 1):
            p=vec((CX,CY,.106+.078*j))+polar(a+.089*j,R(.647,.722))
            bag(p,a+pi*.5+R(-.22,.25),.238,.163,.102,False,rng.choice([0,2,1,4,4]),lean=R(-.36,.4))
    for x,y,z in [(-.804,-.443,.057),(-.57,-.657,.068),(-.396,-.49,.058),(.251,-.682,.069),(.434,-.545,.083),(-.80,.44,.084),(.71,.09,.068),(.317,.572,.08)]:
        bag((x,y,z),R(0,pi),.212,.166,.114,False,rng.choice([1,2,4,4]),lean=R(-.68,.6))
    for x,y,a in [(-.51,-.123,-.76),(.453,.258,.36),(-.432,.317,1.78),(.583,-.632,.172)]:
        crate((x,y,.052),a,'burn',.94,False,.257)
    for i in range(8):
        a=i*2.26
        p=vec((CX,CY,.066))+polar(a,R(.33,.573))
        box(p,(R(.089,.188),.038,.033),rng.choice(('char','burn','rust')),rot=(.057,R(-.24,.24),a+.6))
    for a,b in [((-.861,.174,.015),(-.671,.403,.294)),((-.703,.84,.013),(-.266,.76,.242)),
                ((.681,.175,.01),(.42,.494,.182)),((.529,.862,.014),(.51,.846,.286))]:
        rod(a,b,.012,'char',5)
    for i in range(10):
        for j in range(4):
            if i==5 or (j==0 and i in (1,4,7,8)) or (i==6 and j==1) or (i==3 and j==2): continue
            cells=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            ps=[]
            for u,v in cells:
                x=-.695+.118*u+.024*sin(u*24+v*3.1)
                y=.361+v*.112+.032*cos(u*13+v*16.6)+.061*sin(u*1.16)
                z=.101+.042*sin(16*u+v*4)+.163*abs(u-5)/5+.033*cos(v*2.3)
                ps.append((x,y,z))
            face(ps,'mesh',[(u/11,v/6) for u,v in cells],True)

def build():
    global which
    which='Base'
    ground(which)
    wall()
    pad(which)
    stores()
    which='Net'
    netting()
    which='Turret'
    with frame((TURN[0],TURN[1],0)):
        carriage('Base')
        which='Gun'
        gun('Base')
    which=SC
    construction()
    which=RB
    wreck()
    for k in parts:
        co=[p for pts,*_ in parts[k] for p in pts]
        report(k,tri_count(k),[tuple(round(f(x),4) for f in (min,max)) for x in zip(*co)])
    report('Total',sum(tri_count(k) for k in parts))
    return make_objects()

def read_glb():
    data=GLB.read_bytes()
    magic,ver,n,m,t=struct.unpack_from('<4sIII4s',data)
    assert magic==b'glTF' and ver==2 and t==b'JSON' and n==len(data)
    return json.loads(data[20:20+m]),data[20+m:]

def export():
    bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',export_yup=True,
        export_apply=True,export_keep_originals=False,export_image_format='AUTO',
        export_jpeg_quality=88,export_image_quality=88,export_materials='EXPORT',
        export_animations=False,export_cameras=False,export_lights=False,export_extras=False)
    doc,tail=read_glb()
    # Materials sharing a sampler and image share a glTF texture index.
    unique=[]
    for m in doc['materials']:
        slot=m['pbrMetallicRoughness']['baseColorTexture']
        item=doc['textures'][slot['index']]
        if item not in unique: unique.append(item)
        slot['index']=unique.index(item)
    doc['textures']=unique
    # Current Blender material alpha settings can be represented as BLEND.
    # Make mask testing unambiguous for engines with no sorted transparency.
    net=next(m for m in doc['materials'] if m['name']=='Net')
    net.update(alphaMode='MASK',alphaCutoff=.48,doubleSided=True)
    data=json.dumps(doc,separators=(',',':')).encode()
    data+=b' '*(-len(data)%4)
    GLB.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(data)+len(tail),len(data),b'JSON')+data+tail)
    report('Images',doc['images'],'Bytes',GLB.stat().st_size)

def desert():
    # Preview set, created after export and excluded from the asset.
    bpy.ops.mesh.primitive_plane_add(size=40,location=(0,0,-.001))
    floor=bpy.context.object
    floor.name='Preview floor'
    mat=bpy.data.materials.new('Preview loam')
    floor.data.materials.append(mat)
    mat.use_nodes=True
    n=mat.node_tree.nodes
    link=mat.node_tree.links.new
    bs=n.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.98
    coords=n.new('ShaderNodeTexCoord')
    def noise(freq,det):
        tex=n.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value=freq
        tex.inputs['Detail'].default_value=det
        tex.inputs['Roughness'].default_value=.68
        link(coords.outputs['Object'],tex.inputs[0])
        return tex.outputs['Fac']
    def blend(a,b,w):
        q=n.new('ShaderNodeMixRGB')
        q.inputs[0].default_value=w
        link(a,q.inputs[1])
        link(b,q.inputs[2])
        return q.outputs[0]
    def lin(s): return tuple((q/255)**2.22 for q in rgb(s))+(1.,)
    grain=noise(173,2)
    rough=blend(noise(23,4),grain,.65)
    field=blend(noise(2.75,5),rough,.72)
    c=n.new('ShaderNodeValToRGB')
    for j,(v,color) in enumerate([(.286,'776042'),(.713,'E3CA98'),(.396,'987B54'),(.558,'C2A67D')]):
        e=c.color_ramp.elements[j] if j<2 else c.color_ramp.elements.new(v)
        e.position=v
        e.color=lin(color)
    link(field,c.inputs['Fac'])
    link(c.outputs[0],bs.inputs['Base Color'])
    b=n.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=.44
    b.inputs['Distance'].default_value=.0036
    link(rough,b.inputs['Height'])
    link(b.outputs[0],bs.inputs['Normal'])

def studio():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=5 if '--quick' in sys.argv else 9
    sc.cycles.adaptive_threshold=.058
    sc.cycles.adaptive_min_samples=5
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=3
    sc.cycles.diffuse_bounces=2
    sc.cycles.transparent_max_bounces=8
    sc.cycles.seed=12
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.image_settings.color_depth='8'
    sc.render.resolution_percentage=100
    sc.render.film_transparent=False
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-.32
    world=bpy.data.worlds.new('Clear high sky')
    world.use_nodes=True
    sky=world.node_tree.nodes.get('Background')
    sky.inputs[0].default_value=(.742,.83,1,1)
    sky.inputs[1].default_value=.75
    sc.world=world
    bpy.ops.object.light_add(type='SUN',location=(-2.4,-3,6))
    light=bpy.context.object
    light.rotation_euler=(-light.location).to_track_quat('-Z','Y').to_euler()
    light.data.energy=4.15
    light.data.color=(1,.944,.846)
    light.data.angle=.045
    desert()
    bpy.ops.object.camera_add()
    cam=bpy.context.object
    sc.camera=cam
    cam.data.type='ORTHO'
    cam.data.ortho_scale=2.91
    a,e=radians(43),radians(50)
    d=vec((sin(a)*cos(e),-cos(a)*cos(e),sin(e)))
    cam.location=5*d+vec((-.01,0,.132))
    cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
    return sc

def png_rows(path):
    # Join the two state frames without a second colour conversion.
    raw=path.read_bytes()
    w,h=struct.unpack_from('>II',raw,16)
    assert raw[24:26]==bytes((8,2))
    payload=bytearray()
    offset=8
    while offset<len(raw):
        n,tag=struct.unpack_from('>I4s',raw,offset)
        if tag==b'IDAT': payload.extend(raw[offset+8:offset+8+n])
        offset+=12+n
    pixels=zlib.decompress(payload)
    prev=bytearray(3*w)
    for k in range(0,len(pixels),w*3+1):
        t=pixels[k]
        row=bytearray(pixels[k+1:k+1+3*w])
        for j in range(3*w):
            a=row[j-3] if j>2 else 0
            b=prev[j]
            c=prev[j-3] if j>2 else 0
            if t==1: x=a
            elif t==2: x=b
            elif t==3: x=(a+b)//2
            elif t==4:
                pa,pb,pc=abs(b-c),abs(a-c),abs(a+b-2*c)
                x=a if pa<=pb and pa<=pc else b if pb<=pc else c
            else: x=0
            row[j]=(row[j]+x)&255
        prev=row
        yield row

def render(objects):
    sc=studio()
    q='--quick' in sys.argv
    for k in ['Base',SC,RB]:
        for name in ALL:
            objects[name].hide_render=(name in (SC,RB)) if k=='Base' else name!=k
        if k=='Base':
            path=HERE/'preview.png'
            w,h=(896,812) if q else (1320,1200)
        else:
            path=HERE/('.gp-'+k+'.png')
            w,h=(700,630) if q else (946,860)
        sc.render.resolution_x,sc.render.resolution_y=w,h
        sc.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        report('Rendered',k)
    files=[HERE/('.gp-'+k+'.png') for k in (SC,RB)]
    write_png(HERE/'preview-states.png',2*w,h,[b'\0'+a+b for a,b in zip(*(png_rows(p) for p in files))],2)
    for p in files: p.unlink()

def fmt(co):
    return '('+', '.join('%.4f'%(i if abs(i)>.000005 else 0.) for i in co)+')'

def bounds(objects,names):
    co=[objects[k].matrix_world@v.co for k in names for v in objects[k].data.vertices]
    low=vec([min(x) for x in zip(*co)])
    high=vec([max(x) for x in zip(*co)])
    return low,high,high-low

def cloth_fraction(objects):
    # Estimate plan coverage on the structure without bare terrain. The
    # canopy counts at its full projected extent, including the mesh holes.
    pts,polys,keys=[],[],[]
    for name in ALL[:4]:
        obj=objects[name]
        mesh=obj.data
        offset=len(pts)
        pts.extend(obj.matrix_world@v.co for v in mesh.vertices)
        polys.extend([offset+i for i in poly.vertices] for poly in mesh.polygons)
        keys.extend(mesh.materials[poly.material_index].name for poly in mesh.polygons)
    tree=BVHTree.FromPolygons(pts,polys)
    total,cloth=0,0
    for x in range(400):
        for y in range(400):
            index=tree.ray_cast(((x+.5)/200-1,(y+.5)/200-1,1),(0,0,-1))[2]
            if index is not None and keys[index]!='Ground':
                total+=1
                cloth+=int(keys[index]=='TeamColor')
    return cloth/total

def audit(objects,imported):
    doc,tail=read_glb()
    size=GLB.stat().st_size
    assert len(doc['nodes'])==len(parents)
    assert not any(doc.get(k) for k in ['animations','cameras','skins'])
    assert not doc.get('extensions',{}).get('KHR_lights_punctual')
    mats=sorted(m['name'] for m in doc['materials'])
    assert mats==['Canvas','Ground','Metal','Net','Paint','TeamColor']
    report('Materials',mats)
    assert size<5_000_000
    report('File size',size,'bytes')
    assert len(doc['images'])==2
    assert sorted(im['mimeType'] for im in doc['images'])==['image/jpeg','image/png']
    for im in doc['images']:
        assert 'bufferView' in im and 'uri' not in im
        bv=doc['bufferViews'][im['bufferView']]
        pos=bv.get('byteOffset',0)+8
        assert tail[pos:pos+2]==(b'\xff\xd8' if im['mimeType']=='image/jpeg' else b'\x89P')
        report('Embedded',im['mimeType'],'bufferView',im['bufferView'],'no URI, bytes',bv['byteLength'])
    for m in doc['materials']:
        tid=m['pbrMetallicRoughness']['baseColorTexture']['index']
        im=doc['images'][doc['textures'][tid]['source']]
        if m['name']=='Net':
            assert m.get('alphaMode')=='MASK' and im['mimeType']=='image/png'
        else: assert im['mimeType']=='image/jpeg'
    if imported:
        ims=[tuple(im.size) for im in bpy.data.images if im.type=='IMAGE']
        assert sorted(ims)==[(512,512),(2048,2048)],ims
        report('Imported images',ims)
        assert sorted(m.name for m in bpy.data.materials)==mats
    assert set(objects)==set(parents)
    counts={}
    rows=[]
    for name,par in parents.items():
        obj=objects[name]
        assert (obj.parent.name if obj.parent else None)==par
        assert (obj.matrix_world.translation-origins[name]).length<1e-5
        n=0
        if name in ALL:
            mesh=obj.data
            assert len(mesh.uv_layers)==1
            mesh.calc_loop_triangles()
            n=len(mesh.loop_triangles)
            node=next(v for v in doc['nodes'] if v['name']==name)
            primitives=doc['meshes'][node['mesh']]['primitives']
            assert n*3==sum(doc['accessors'][p['indices']]['count'] for p in primitives)
        else: assert obj.type=='EMPTY'
        counts[name]=n
        report(name,'parent',par,'triangles',n,'world pivot',fmt(obj.matrix_world.translation))
        rows.append('| '+name+' | '+(par or '—')+f' | {n:,} | '+fmt(obj.matrix_world.translation)+' |')
    tot=sum(counts.values())
    report('All triangles',tot)
    assert 6000<=tot<=12000
    dim=[]
    for title,ks in [('All nodes',ALL),('Finished',ALL[:4]),('Scaffold',[SC]),('Rubble',[RB])]:
        low,high,ext=bounds(objects,ks)
        report(title,'bounds',fmt(low),'to',fmt(high),'dimensions',fmt(ext))
        assert max(abs(ext[i]-2) for i in (0,1))<.03
        assert min(low.x,low.y)>=-1.00001 and max(high.x,high.y)<=1.00001
        assert low.z>=-.00001 and high.z<(.4 if title==RB else 1.)
        dim.append('| '+title+' | '+fmt(low)+' | '+fmt(high)+' | '+fmt(ext)+' |')
    for key in ALL[:4]:
        ob=objects[key]
        if key in ('Net','Turret'):
            assert 'TeamColor' in [m.name for m in ob.data.materials]
    area=cloth_fraction(objects)
    report('Estimated structural TeamColor coverage',f'{area:.1%}')
    status='Verified after importing the GLB into an empty Blender scene.' if imported else 'Export verified against the generated mesh data.'
    summary=f"""# Iraq Gun Post

{status} Built with Blender {bpy.app.version_string}. The GLB is **{size:,} bytes** ({size/1000000:.3f} MB) with **{tot:,} triangles** across all states. The finished state uses {tot-counts[SC]-counts[RB]:,} triangles.

## Scene

| Object | Parent | Triangles | World pivot in Blender tiles |
| --- | --- | ---: | --- |
{chr(10).join(rows)}

One Blender unit is one tile. The root is at ground centre. Front is Blender −Y, exported as glTF +Z. DropOff lies at glTF (0.706, 0, 0.706), the centre of the unloading pad. Turret yaws around the vertical axis. Gun pitches around its local X axis.

| State | Minimum XYZ | Maximum XYZ | Size XYZ in Blender tiles |
| --- | --- | --- | --- |
{chr(10).join(dim)}

## Display

Use Base, Net, Turret and Gun for the complete post. During construction, show only Scaffold. For the destroyed state, show only Rubble. Keep the root and DropOff empties. All three states overlap in the file. The game controls visibility. In preview-states.png the construction view is on the left and the wreck on the right. Both previews use the same 50° camera angle. The lighting and surrounding desert are preview scenery only.

## Surfaces

The six materials are {', '.join(mats)}. The 2048 × 2048 JPEG colour atlas was baked procedurally at quality 88. The 512 × 512 RGBA PNG carries the desert scrim and its cutouts, with alpha mask threshold 0.48. Both images are packed in buffer views without URIs. TeamColor uses worn neutral grey cloth for the net panel and trail roll. A top-down ray sample estimates {area:.1%} coverage on the structure, excluding bare ground and counting the net as a full surface.

## Limits and reproduction

Repeated parts and states reuse UV islands. The baked dirt and wear stay fixed when parts rotate. Team tint, state switching and motion are left to the game. The model contains no animation, cameras or lights. No texture fallback was needed.

Rebuild in this folder and run the independent import check in a second process.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_gun_post.py
/opt/homebrew/bin/blender -b --factory-startup --python build_gun_post.py -- --check
```
"""
    (HERE/'NOTES.md').write_text(summary,encoding='utf-8')
    report('Validation passed')

def main():
    clear()
    if '--check' in sys.argv:
        bpy.ops.import_scene.gltf(filepath=str(GLB))
        bpy.context.view_layer.update()
        audit({o.name:o for o in bpy.context.scene.objects},True)
    else:
        materials()
        objects=build()
        export()
        audit(objects,False)
        render(objects)
        if '--quick' not in sys.argv:
            for path in (JPG,PNG):
                path.unlink(missing_ok=True)
    report('Done')

if __name__=='__main__': main()
