"""Iraq Forward Post. Run in Blender 5.3.1 with -b --factory-startup --python.
No external data. The texture bake is a UV-space rasterizer with instanced islands.
"""
import bpy, math, os, sys, struct, json, zlib, random, subprocess
from mathutils import Vector, Quaternion
from math import pi, sin, cos, sqrt, atan2, exp
from pathlib import Path
from array import array

HERE = Path(__file__).resolve().parent
OUT = HERE / 'forward-post.glb'
V = Vector
PAD = (.57, -.654)
ROOT = "IraqForwardPost"
NODES = ['Base','Net','Mast','Scaffold','Rubble']
MATS = ['Canvas','Ground','Paint','Metal','TeamColor','Net']
def log(*items):
    print(*items, flush=True)

def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)

# UV-space bake. All colour measurements are in 8-bit sRGB.
def clamp(x):
    return min(1.,max(0.,x))
def mix(a,b,t):
    return a+(b-a)*t
def col(c):
    return tuple(bytes.fromhex(c))
def tone(a,b,t):
    return tuple(mix(p,q,t) for p,q in zip(a,b))
def byte(x):
    return max(0,min(255,int(x+.5)))
def png(name, w,h, pixels, nc=3):
    def chunk(k,v):
        return struct.pack('>I',len(v))+k+v+struct.pack('>I',zlib.crc32(k+v))
    raw = b''.join(b'\0'+pixels[j*w*nc:(j+1)*w*nc] for j in reversed(range(h)))
    path = HERE / name
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2 if nc==3 else 6,0,0,0))+
                     chunk(b'IDAT',zlib.compress(raw,5))+chunk(b'IEND',b''))
    return str(path)

def noise(size, sx, sy, rng):
    # Smooth periodic value noise, including anisotropic canvas streaks
    m = size//sx
    n = size//sy
    lut = [[rng.uniform(-1,1) for i in range(m)] for j in range(n)]
    out = array('f')
    for y in range(size):
        d = y%sy/sy
        a,b=lut[y//sy],lut[(y//sy+1)%n]
        row = [mix(p,q,d*d*(3-2*d)) for p,q in zip(a,b)]
        if sx==1:
            out.extend(row)
        else:
            row.append(row[0])
            for i in range(m):
                u,v = row[i],row[i+1]-row[i]
                out.extend(u+v*(t/sx)**2*(3-2*t/sx) for t in range(sx))
    return out

# Every island gets a padded, edge-dilated border to protect the distant LODs.
rects={}
def layout():
    rects['soil']=(0,0,1024,1024)
    rects['ash']=(1024,1024,1024,1024)
    for i in range(4):
        rects['bag'+str(i)]=(1024+i*256,0,256,160)
    for i in range(3):
        rects['barrel'+str(i)]=(1024+i*336,160,336,192)
        rects['lid'+str(i)]=(1024+i*160,352,160,160)
    rects['gravel']=(1504,352,320,320)
    rects['rail']=(1824,352,224,112)
    rects['tread']=(1824,464,224,208)
    for i,k in enumerate(['box','lidbox','hatch']):
        rects[k]=(1024+160*i,512,160,160)
    for i,k in enumerate(['sand','steel','black','olive','hemp','burn','wood','lamp']):
        rects[k]=(1024+i*128,672,128,160)
    for i,k in enumerate(['can','web','cloth','char','fold']):
        rects[k]=(1024+i*200,832,200,192)
    rects.update(roof=(0,1024,512,512),team=(512,1024,512,512),
                 wall=(0,1536,512,256),end=(0,1792,512,256),
                 shade=(512,1536,256,512),drab=(768,1536,256,512))
layout()

def bake():
    log('Baking the shared 2048 atlas')
    rng=random.Random(9914)
    buf=bytearray((120,100,70))*2048**2
    field=[noise(512,s,s,rng) for s in (2,8,32,128)]
    f,g,h,k=field
    streak=noise(512,4,64,rng)
    grain=noise(512,1,1,rng)
    def deposit(tex,x,y,rx,ry,angle,color,opacity,fade=1,rough=0):
        # ellipse in texture pixels
        x0,y0,w,ht=rects[tex]
        c,s=cos(angle),sin(angle)
        dx,dy=int(abs(rx*c)+abs(ry*s)+2),int(abs(rx*s)+abs(ry*c)+2)
        for j in range(max(0,int(y)-dy),min(ht,int(y)+dy+1)):
            for i in range(max(0,int(x)-dx),min(w,int(x)+dx+1)):
                t=(j&511)*512+(i&511)
                d=(((i-x)*c+(j-y)*s)/rx)**2+(((j-y)*c-(i-x)*s)/ry)**2
                a=opacity*clamp((1-d+rough*(.50*g[t]+.75*f[t]+.30*grain[t]))*fade)
                if a<=0: continue
                b=((y0+j)*2048+x0+i)*3
                for l in range(3):
                    buf[b+l]=byte(mix(buf[b+l],color[l]+grain[t]*10+f[t]*7,a))
    def ground(tex):
        burnt=tex=='ash'
        x0,y0,w,ht=rects[tex]
        for j in range(ht):
            y=(j-512)/506
            for i in range(w):
                x=(i-512)/506
                t=(j&511)*512+(i&511)
                l=((j//2)&511)*512+((i//2)&511)
                s=f[t]*15+grain[t]*16+g[t]*12+h[l]*17+k[l]*17
                # Compact the sand towards the centre, bank grit near the perimeter.
                edge=max(abs(x),abs(y))
                s-=clamp((edge-.76)*6)*18+clamp((edge-.953)*30)*21
                s+=3*clamp(1-abs(x-.16)*2-y)
                # Old twin tyre prints curve towards the drop. Dust has filled part of each groove.
                for lane in (-.165,.165):
                    d=x-.57-lane+.20*(y+.65)**2+.002*f[t]
                    if abs(d)<.084 and y<-.02:
                        z=clamp((-y-.02)*2.6+.20*h[t]+.18*g[t])
                        s-=z*(11*clamp(1-abs(d)*13)+14*clamp((.048-abs(d))*150)*
                              (.32+.68*int(((y-abs(d)*.66)% .037)<.020)))
                # A second, earlier pass in the dusty approach
                if -.94<y<-.08:
                    d=abs(abs(x-.116+.12*(y+.8)**2)-.155)
                    if d<.068:
                        s-=clamp(1-d*17)*clamp(-y+.15*h[t])*(15+23*int((y*25-d*17)%1<.46))
                if burnt:
                    d=((x+.16)/.82)**2+((y-.12)/.82)**2
                    s-=clamp(1.35-d+.26*h[t]+.17*g[l])*91
                idx=3*((j+y0)*2048+i+x0)
                buf[idx:idx+3]=bytes((byte(174+s),byte(146+s*.89),byte(109+s*.70)))
        def spot(x,y,a,b,r,c,t,sharp=1,rough=.2):
            deposit(tex,512+x*506,512+y*506,506*a,506*b,r,c,t,sharp,rough)
        for x,y,a,b in [(-.3,.38,.64,.70),(-.55,-.55,.45,.39),(.4,.25,.34,.4),(.77,.77,.17,.14),(.56,-.62,.36,.34)]:
            spot(x,y,a,b,.0,(56,41,26),.49,1.25)
        for x,y,r in [(-.45,-.45,.17),(-.32,-.73,.105),(.41,-.84,.066),(.73,-.54,.12),(.21,-.17,.062)]:
            for i in range(14):
                spot(x+rng.gauss(0,r*.46),y+rng.gauss(0,r*.4),r*rng.uniform(.15,.67),r*rng.uniform(.1,.45),
                     rng.random()*pi,(48,38,25),rng.uniform(.12,.5),1.7,.55)
        for i in range(3400):
            x,y=rng.randrange(1024),rng.randrange(1024)
            a=.7+3.6*rng.random()**4
            b=a*rng.uniform(.45,.95)
            d=rng.random()*pi
            deposit(tex,x+1,y-1,a,b,d,(66,48,32),.54,2,.36)
            v=rng.randrange(106,207)
            deposit(tex,x,y,a,b,d,(v,v-19,v-45),.95,2,.36)
        for i in range(70):
            x,y=rng.uniform(-.18,.37),rng.uniform(-1,.18)
            spot(x,y,.012,.033,rng.uniform(-.7,.18),(75,55,36),.16,1,.5)
    ground('soil')
    ground('ash')
    log('Baking cloth, painted steel, sandbag folds and wear')
    palette=dict(roof='b39e76',team='888887',wall='a28e66',end='ad996f',shade='bcaa84',drab='615d41',
        sand='bca67e',steel='5a5547',black='272621',olive='626145',hemp='a09370',burn='39312a',
        wood='896e4c',lamp='ded2a9',box='837950',lidbox='91835c',hatch='3f3d31',gravel='aa8d65',
        tread='756954',rail='8e8069',can='6e6d48',web='59573e',cloth='8b8065',char='51463a',fold='96845f')
    for i,c in enumerate(('c3af85','ac9971','b6a57e','a59774')):
        palette['bag'+str(i)]=c
    for i,c in enumerate(('666443','967c58','463932')):
        palette['barrel'+str(i)]=c
        palette['lid'+str(i)]=c
    for key,cc in palette.items():
        x0,y0,w,ht=rects[key]
        base=col(cc)
        off=rng.randrange(512)
        for j in range(ht):
            v=clamp((j-5)/(ht-10))
            for i in range(w):
                u=clamp((i-5)/(w-10))
                t=((j+off)&511)*512+((i+off)&511)
                a,b,c,n,q=f[t],g[t],h[t],grain[t],streak[t]
                edge=min(u,1-u,v,1-v)
                du,dv=abs(u-.5)*2,abs(v-.5)*2
                s=n*5+a*4+b*6+c*8
                dust=0
                if key.startswith('bag'):
                    # Gradual contact shadow and stitched fold along the belly
                    s+=2-36*dv**3-39*du**5 + 11*q+7*n+6*b
                    s-=29*exp(-((dv-.66)*40)**2)
                    s+=7*exp(-((dv-.62)*39)**2)
                    p=sin(27*v+3*b+16*du)
                    s-=du**2*(16*p+26*max(p,0)**4)
                    s-=10*exp(-((du-.85+.026*b)*39)**2)
                    s-=17*max(0,b+.51*q)*dv
                    dust=.15*dv
                elif key in ('roof','team','wall','end','shade','drab','fold','cloth','char'):
                    s+=11*q+6*b+3*sin(2.7*i)+2*sin(3*j)-27*exp(-edge*63)
                    if key in ('wall','end'):
                        s-=28*(1-v)**3+14*exp(-((v-.11)*50)**2)
                        if v<.115: s-=23
                        dust=.38*clamp(1-4*v+b*.22)
                    if key in ('roof','wall','end','drab','shade','fold'):
                        dist=abs((u*3+.5)%1-.5)
                        s-=21*exp(-dist*31)+16*(dist<.009)
                        s+=10*exp(-((dist-.023)*65)**2)
                        s+=sin(47*u+5*v+c*2)*4+6*v
                    s-=17*int(.017<edge<.023)
                    s+=9*int(.026<edge<.031)
                    s-=max(0,q+.32*b-.20)*27*(1-v)
                    if key=='char': s-=27*clamp(.4+b+c)
                elif key.startswith('barrel'):
                    s+=11*q+5*c+6*v+2*n
                    for r in (.025,.32,.68,.975):
                        s+=13*exp(-((v-r-.014)*67)**2)-28*exp(-((v-r+.016)*56)**2)
                    s-=16*exp(-((u-.85)*125)**2)
                    dust=.46*clamp(1-v*3+.33*b+.27*q)
                    if key[-1]=='2': s-=16+20*clamp(b+c)
                elif key in ('lid0','lid1','lid2'):
                    r=sqrt(du*du+dv*dv)
                    s+=8-43*exp(-((r-.84)*24)**2)+14*exp(-((r-.92)*28)**2)
                    s-=17*exp(-((r-.72)*22)**2)
                    for px,py,rad in [(.25,.42,.083),(.75,.58,.04)]:
                        d=sqrt((u-px)**2+(v-py)**2)/rad
                        s+=16*(d<.68)-45*(d<1)+14*(d<1.16)
                    dust=.11
                elif key=='gravel':
                    s+=10*n+9*a+5*b-46*exp(-edge*14)
                    for r in (.206,.794):
                        d=u-r+.004*a
                        p=clamp((.094-abs(d))*43)
                        s-=p*(22+32*int((v*14-abs(d)*10)%1<.48))*(1-.31*v)
                elif key in ('box','lidbox','hatch','rail','tread','can','web'):
                    s-=21*exp(-edge*31)
                    if key in ('box','lidbox'):
                        s-=23*int(.085<edge<.105)+17*int(.14<u<.18 or .82<u<.86)
                        s-=19*int(abs(v-.72)<.017)
                        if .18<u<.82 and .105<v<.72:
                            s-=12+19*int((v*5)%1<.045)
                        if .36<u<.64 and .44<v<.55 and key=='box': s-=45
                        if min(abs(u-.16),abs(u-.84))<.039 and .57<v<.84 and key=='box': s-=33
                    elif key in ('rail','tread'):
                        if key=='tread': s+=12*((u*17+v*8)%1<.22)
                        s-=29*(.042<edge<.068)
                        if (du-.79)**2+(dv-.55)**2<.010: s-=36
                    elif key=='hatch':
                        s+=8*(j%4<1)+6*(i%4<1)-15*(edge<.065)
                    elif key=='can':
                        s-=19*exp(-((du-dv)*10)**2)
                        s+=8*exp(-((du-dv-.13)*16)**2)
                    elif key=='web': s+=10*(j%4==0)
                    dust=.24*(1-v)**4
                else:
                    s+=a*2+q*4-17*exp(-edge*27)
                    dust=.24*(1-v)**4
                rgb=tuple(byte(mix(p+s,(174,149,110)[l],dust)) for l,p in enumerate(base))
                idx=3*((y0+j)*2048+x0+i)
                buf[idx:idx+3]=bytes(rgb)
    for _ in range(530):
        v=rng.randrange(95,196)
        deposit('gravel',rng.randrange(320),rng.randrange(320),rng.uniform(1,2.7),rng.uniform(.7,2),
                rng.random()*pi,(v,v-22,v-50),.88,3,.25)
    for x,y in ((70,102),(245,211),(171,44)):
        for j in range(8):
            deposit('gravel',rng.gauss(x,9),rng.gauss(y,11),rng.uniform(3,19),rng.uniform(2,11),
                    rng.random()*pi,(47,37,25),.43,1.6,.65)
    source=png('.post-bake.png',2048,2048,buf)
    im=bpy.data.images.load(source)
    assert tuple(im.size)==(2048,2048)
    im.filepath_raw=str(HERE/'.post-color.jpg')
    im.file_format='JPEG'
    bpy.context.scene.render.image_settings.quality=88
    im.save(quality=88)
    bpy.data.images.remove(im)
    os.unlink(source)
    atlas=bpy.data.images.load(str(HERE/'.post-color.jpg'))
    atlas.name='Field fabric and earth'
    atlas.pack()
    return atlas

def net_mask():
    # Warped knotted mesh, scrim strips with broken edges and missing sections.
    rng=random.Random(147)
    small,mid,coarse,cloud=[noise(512,s,s,rng) for s in (2,8,32,64)]
    px=bytearray()
    count=0
    for y in range(512):
        for x in range(512):
            t=y*512+x
            a,b,c=small[t],mid[t],coarse[t]
            d=cloud[t]
            p=41*x/512+3*y/512+.31*c+.09*b+.42*sin(y*.022)
            q=23*y/512-3*x/512+.28*d+.07*b+.23*sin(x*.037)
            u,v=abs((p+.5)%1-.5),abs((q+.5)%1-.5)
            # Thin continuous cords under larger punched-out pieces
            cut=min(u-.115+.19*b-.093*a,v-.099-.13*b-.041*a)
            keep=(u<.035 or v<.023 or cut<.115*c+.069*d+.051*a)
            if min(x,y,511-x,511-y)<2: keep=True
            count+=int(keep)
            rgb=tone((77,69,48),(162,143,99),clamp(.43+d*1.03+c*.64))
            shade=b*16+a*9+rng.uniform(-8,8)
            px.extend([byte(channel+shade) for channel in rgb]+[255 if keep else 0])
    log('Net coverage',round(count/512**2,3))
    im=bpy.data.images.load(png('.post-net.png',512,512,px,4))
    im.name='Cut scrim'
    im.pack()
    return im

def materials(atlas,mask):
    allm={}
    for name in MATS:
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        nt=m.node_tree
        bs=nt.nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value=.86 if name in ('Metal','Paint') else .98
        bs.inputs['Metallic'].default_value=.17 if name=='Metal' else 0
        bs.inputs['Specular IOR Level'].default_value=.22
        tx=nt.nodes.new('ShaderNodeTexImage')
        tx.location=(-380,220)
        tx.image=mask if name=='Net' else atlas
        nt.links.new(tx.outputs['Color'],bs.inputs['Base Color'])
        if name=='Net':
            clip=nt.nodes.new('ShaderNodeMath')
            clip.operation='GREATER_THAN'
            clip.inputs[1].default_value=.45
            nt.links.new(tx.outputs['Alpha'],clip.inputs[0])
            nt.links.new(clip.outputs[0],bs.inputs['Alpha'])
            m.use_backface_culling=False
        allm[name]=m
    return allm

def matkey(tex):
    if tex=='net': return 'Net'
    if tex=='team': return 'TeamColor'
    if tex in ('soil','gravel','ash'): return 'Ground'
    if tex in ('steel','rail','tread','black','burn','lamp'): return 'Metal'
    if tex.startswith(('bag','roof','end','wall','shade','drab','cloth','fold','char','hemp','web','hatch')):
        return 'Canvas'
    return 'Paint'

def uv(tex,p):
    if tex=='net': return p
    x,y,w,h=rects[tex]
    return ((x+5+clamp(p[0])*(w-10))/2048,(y+5+clamp(p[1])*(h-10))/2048)

quad=[(0,0),(1,0),(1,1),(0,1)]
def disk(n,offset=0):
    return [(.5+.5*cos(i*2*pi/n+offset),.5+.5*sin(i*2*pi/n+offset)) for i in range(n)]

class Part:
    def __init__(self,name):
        self.name=name
        self.verts=[]
        self.faces=[]
        self.data=[]
        self.tris=0
    def pts(self,points):
        start=len(self.verts)
        self.verts.extend([tuple(p) for p in points])
        return list(range(start,len(self.verts)))
    def face(self,ids,tex,coords=None,smooth=False,flip=False):
        if coords is None:
            coords=quad if len(ids)==4 else disk(len(ids))
        if flip: ids,coords=ids[::-1],coords[::-1]
        self.faces.append(tuple(ids))
        self.data.append((matkey(tex),[uv(tex,p) for p in coords],smooth))
        self.tris+=len(ids)-2
    def panel(self,points,tex,coords=None,flip=False):
        self.face(self.pts(points),tex,coords,False,flip)
    def finish(self,root,library):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts,[],self.faces)
        mesh.update()
        used=[k for k in MATS if any(x[0]==k for x in self.data)]
        for i in used: mesh.materials.append(library[i])
        layer=mesh.uv_layers.new(name='UVMap')
        for p,(key,coords,smooth) in zip(mesh.polygons,self.data):
            p.material_index=used.index(key)
            p.use_smooth=smooth
            for i,c in zip(p.loop_indices,coords): layer.data[i].uv=c
        ob=bpy.data.objects.new(self.name,mesh)
        bpy.context.collection.objects.link(ob)
        ob.parent=root
        log(self.name,self.tris,'triangles')
        return ob

Z=V((0,0,1))
def spin(p,ang):
    x,y,z=p
    return V((x*cos(ang)-y*sin(ang),x*sin(ang)+y*cos(ang),z))
def box(m,p,d,tex,ang=0,top=None,rot=None,bottom=True):
    p=V(p)
    x,y,z=[a*.5 for a in d]
    corners=[V((a*x,b*y,c*z)) for c in (-1,1) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    r=m.pts([p+(rot@v if rot is not None else spin(v,ang)) for v in corners])
    for i in range(4):
        j=(i+1)%4
        m.face([r[i],r[j],r[j+4],r[i+4]],tex)
    m.face(r[4:],top or tex)
    if bottom: m.face(r[:4],tex,flip=True)

def beam(m,a,b,w,t,tex):
    a,b=V(a),V(b)
    box(m,(a+b)*.5,(w,t,(b-a).length),tex,rot=Z.rotation_difference((b-a).normalized()))

def tube(m,a,b,r,tex,n=6,r2=None,caps=True,smooth=True):
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    x=axis.orthogonal().normalized()
    y=axis.cross(x)
    ring=[cos(i*2*pi/n)*x+sin(i*2*pi/n)*y for i in range(n)]
    lo=m.pts([a+v*r for v in ring])
    hi=m.pts([b+v*(r if r2 is None else r2) for v in ring])
    for i in range(n):
        j=(i+1)%n
        u,v=i/n,(i+1)/n
        m.face([lo[i],lo[j],hi[j],hi[i]],tex,[(u,0),(v,0),(v,1),(u,1)],smooth)
    if caps:
        m.face(lo,tex,flip=True)
        m.face(hi,tex)

def line(m,points,r,tex='hemp',n=3):
    for a,b in zip(points,points[1:]): tube(m,a,b,r,tex,n,caps=False)

def grid(m,nx,ny,fn,tex,flip=False,uvfn=None,smooth=True,skip=None):
    rows=[m.pts([fn(i/nx,j/ny) for i in range(nx+1)]) for j in range(ny+1)]
    for j in range(ny):
        for i in range(nx):
            if skip and skip(i,j): continue
            keys=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            idx=[rows[b][a] for a,b in keys]
            coords=[(uvfn(a/nx,b/ny) if uvfn else (a/nx,b/ny)) for a,b in keys]
            m.face(idx,tex,coords,smooth,flip)

def earth(m):
    rng=random.Random(9937)
    outline=[]
    for t in range(4):
        for j in range(9):
            a=-.935+j*.232
            b=1 if j in (2,5) else rng.uniform(.974,.999)
            v=spin((a,-b,0),t*pi*.5)
            outline.append((v.x,v.y))
    tex='ash' if m.name=='Rubble' else 'soil'
    lo=m.pts([(x,y,0) for x,y in outline])
    hi=m.pts([(x*.987,y*.987,.014) for x,y in outline])
    center=m.pts([(0,0,.014)])[0]
    coords=[(.5+x*.5,.5+y*.5) for x,y in outline]
    for i in range(len(lo)):
        j=(i+1)%len(lo)
        m.face([center,hi[i],hi[j]],tex,[(.5,.5),coords[i],coords[j]])
        m.face([lo[i],lo[j],hi[j],hi[i]],tex,[coords[i],coords[j],(.5+.48*outline[j][0],.5+.48*outline[j][1]),(.5+.48*outline[i][0],.5+.48*outline[i][1])])

def sack(m,pos,ang,l,w,height,rng,lite=False,burnt=False,roll=0):
    # Bulging shoulders over a pinched, stitched belly. Each course has a different squash.
    p=V(pos)
    tex='char' if burnt else 'bag'+str(rng.randrange(4))
    def pack(x,y,z):
        x+=rng.uniform(-.042,.042)
        y+=rng.uniform(-.052,.052)
        q=V((x*l/2,y*w/2,(z+.044*rng.random())*height/2))
        if roll: q=Quaternion((1,0,0),roll)@q
        return p+spin(q,ang)
    if lite:
        contour=[(-.85,-.85),(.62,-1),(1,-.45),(.94,.75),(-.6,1),(-1,.42)]
    else:
        contour=[(-.81,-.89),(.02,-1),(.83,-.82),(1,-.23),(.91,.78),(.02,1),(-.73,.86),(-.99,.30)]
    layers=[(-.7,.94,.90,.94),(.68,.94,.90,.30)] if lite else [(-.72,.88,.83,.94),(-.07,1.,1.,.66),(.69,.89,.81,.33)]
    rings=[]
    for z,r,s,v in layers:
        rings.append((m.pts([pack(x*r,y*s,z+rng.uniform(-.07,.07)) for x,y in contour]),
                      [(.5+.484*x,.5+.5*v*y) for x,y in contour]))
    n=len(contour)
    for k in range(len(rings)-1):
        a,ua=rings[k]
        b,ub=rings[k+1]
        for i in range(n):
            j=(i+1)%n
            m.face([a[i],a[j],b[j],b[i]],tex,[ua[i],ua[j],ub[j],ub[i]],True)
    for idx,z in ([(-1,1.04)] if m.name=='Base' and p.z<.08 else [(0,-.93),(-1,1.04)]):
        a,ua=rings[idx]
        cid=m.pts([pack(.01,.04,z)])[0]
        for i in range(n):
            j=(i+1)%n
            m.face([a[i],a[j],cid],tex,[ua[i],ua[j],(.52,.49)],True,idx==0)

def perimeter(m):
    rng=random.Random(271)
    broken=m.name=='Rubble'
    partial=m.name=='Scaffold'
    # Left return, left, rear, right. Stretcher courses bridge the joints below.
    spans=[((-.19,-.894),(-.879,-.894),2),((-.89,-.82),(-.89,.82),6),
           ((-.97,.89),(.969,.89),7),((.89,.815),(.89,-.365),4)]
    for level in range(1 if broken else 2 if partial else 3):
        for si,((xa,ya),(xb,yb),n) in enumerate(spans):
            length=math.hypot(xb-xa,yb-ya)
            ang=atan2(yb-ya,xb-xa)
            cuts=[0]+[(i+(.4 if level==1 else 0)+rng.uniform(-.074,.074))/n for i in range(1,n)]+[1]
            for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
                if partial and ((level and (si==0 or (i+si)%4==0)) or (si==3 and i>=2)): continue
                if broken and rng.random()<.15: continue
                t=(a+b)/2
                x=mix(xa,xb,t)+rng.uniform(-.011,.011)
                y=mix(ya,yb,t)+rng.uniform(-.011,.011)
                yaw=ang+rng.uniform(-.065,.065)
                l=(b-a)*length+.011
                w=rng.uniform(.144,.163)
                if broken:
                    x=clamp_in(x+rng.uniform(-.17,.17),.80)
                    y=clamp_in(y+rng.uniform(-.14,.14),.80)
                    yaw+=rng.uniform(-.51,.51)
                    l=min(.30,l)
                sack(m,(x,y,.056+level*.074),yaw,l,w,rng.uniform(.093,.103),rng,partial or broken,broken and rng.random()<.33)
    if broken:
        for j in range(15):
            x,y=rng.choice([(-.69,rng.uniform(-.74,.71)),(rng.uniform(-.64,.7),.69),(.72,rng.uniform(-.45,.72)),(rng.uniform(-.71,-.23),-.73)])
            sack(m,(x,y,rng.uniform(.082,.128)),rng.random()*pi,.274,.155,.103,rng,True,j%3==0,rng.uniform(-.8,.8))
def clamp_in(x,limit):
    return max(-limit,min(limit,x))

def tent(m):
    x0=-.287
    yf,yb=-.106,.732
    # Ridge and eaves hang in three bays. The forward right gores take the team tint.
    def surface(side,u,v):
        bow=sin(pi*3*u)**2
        return V((x0+side*(.425*v-.009*bow*v),
                 mix(yf-.036,yb+.032,u),
                 .623-.263*v-.031*sin(pi*v)-.025*bow*(.54+v*.46)+.004*sin(28*u+v*3)*sin(pi*v)))
    for sign in (-1,1):
        for i in range(3):
            tex='team' if sign==1 and i==0 else 'roof'
            grid(m,4,5,lambda u,v:surface(sign,(i+u)/3,v),tex,sign>0,lambda u,v:(u,1-v))
        for i in range(4):
            line(m,[surface(sign,i/3,j/4)+Z*.003 for j in range(5)],.0055,'cloth',4)
        def wall(u,v):
            wave=sin(pi*u*3)**2
            return (x0+sign*(.39-.015*wave*sin(pi*v)+.011*(1-v)**4),
                    mix(yf,yb,u),.016+v*(.366-.014*wave))
        grid(m,12,3,wall,'wall',sign<0)
        # Scalloped storm valance and exposed ridge knots
        grid(m,12,1,lambda u,v:surface(sign,u,1)+V((-sign*.002*v,0,-.032*v)),'shade',sign>0)
        grid(m,9,1,lambda u,v:V(wall(u,.17*v))+V((.003*sign,0,0)),'drab',sign<0)
        for j in range(2):
            y=yf+.203+.418*j
            x=x0+sign*.397
            m.panel([(x,y-.125,.143),(x,y+.125,.143),(x,y+.125,.278),(x,y-.125,.278)],'hatch',flip=sign<0)
            m.panel([(x,y-.14,.29),(x,y+.14,.29),(x+sign*.046,y+.14,.25),(x+sign*.046,y-.14,.25)],'drab',flip=sign<0)
            for d in [-1,1]:
                line(m,[(x,y+d*.134,.182),(x+sign*.046,y+d*.134,.25)],.0028)
        for i,u in enumerate((.018,.52,.988)):
            top=surface(sign,u,1)
            end=V((x0+sign*(.49 if sign==-1 else .542),[-.269,.31,.785][i],.033))
            line(m,[top,end],.0037)
            tube(m,end-Z*.019,end+V((.012*sign,0,.038)),.009,'steel',4)
            tube(m,(x0+.391*sign,mix(yf,yb,u),.017),top,.009,'olive',5,caps=False)
    line(m,[surface(1,i/12,0)+Z*.003 for i in range(13)],.010,'shade',4)
    for s,y in [(-1,yf),(1,yb)]:
        # Pitched gable, tie tapes and vertical under-wall
        m.panel([(x0-.393,y,.366),(x0+.393,y,.366),(x0,y,.619)],'end',[(0,0),(1,0),(.5,1)],s==1)
        beam(m,(x0-.40,y,.368),(x0+.40,y,.368),.020,.019,'cloth')
        if s==1:
            m.panel([(x0-.391,y,.014),(x0+.391,y,.014),(x0+.391,y,.37),(x0-.391,y,.37)],'wall',flip=True)
            continue
        m.panel([(x0-.178,y+.024,.015),(x0+.178,y+.024,.015),(x0+.178,y+.024,.36),(x0-.178,y+.024,.36)],'black')
        # Two tied-back overlapping flaps, with dark return folds
        for side in (-1,1):
            def half(u,v):
                return (x0+side*(.15+.243*u+.006*sin(v*7)*sin(u*pi)), y-.008*sin(u*8+v*3),.014+.355*v)
            grid(m,4,3,half,'end',side==-1)
            def flap(u,v):
                width=.084+.064*cos(pi*v)**2-.042*sin(pi*v)+.027*v
                return (x0+side*(.184-u*width), y-.020-.012*sin(14*u+v*3)*(.54+abs(v-.45)),.018+.321*v)
            grid(m,5,4,flap,'shade',side==1)
            line(m,[flap(1,j/4) for j in range(5)],.005,'drab',4)
            box(m,(x0+side*.159,y-.036,.175),(.069,.019,.017),'olive')
            beam(m,(x0+.38*side,y-.01,.02),(x0+.38*side,y-.01,.37),.018,.017,'cloth')
        tube(m,(x0-.194,y-.028,.349),(x0+.194,y-.028,.349),.030,'shade',8)
        for r in (-.137,.137):
            tube(m,(x0+r-.01,y-.028,.349),(x0+r+.01,y-.028,.349),.0315,'drab',7,caps=False)
        m.panel([(x0-.062,y-.005,.465),(x0+.062,y-.005,.465),(x0,y-.005,.54)],'hatch')
        box(m,(x0,y-.087,.017),(.297,.201,.006),'web',bottom=False)

def tarp(u,v):
    # Four-corner catenary with variable tension and shallow diagonal folds.
    au,av=sin(pi*u),sin(pi*v)
    x=mix(-.786,.625,u)+.039*(1-2*u)*av+.008*au*sin(13*v)
    y=mix(.050,.792,v)+.080*(1-2*v)*au+.021*u*(1-v)
    z=mix(mix(.848,.737,u),mix(.780,.855,u),v)
    z-=.117*au+.061*av-.047*au*av
    z+=.014*sin(16*u+5*v)*av+.013*cos(19*v-8*u)*au+.007*sin(38*u-14*v)*au
    return V((x,y,z))
def poles(m):
    for i,j in ((0,0),(1,0),(0,1),(1,1)):
        q=tarp(i,j)
        p=V((q.x+(.012 if i==0 else -.019),q.y,.015))
        tube(m,p,q+Z*.036,.012,'sand',6,.009)
        tube(m,q-Z*.018,q+Z*.03,.017,'olive',6)
        if m.name=='Net':
            tube(m,p.lerp(q,.48),p.lerp(q,.51),.014,'steel',5,caps=False)
            tube(m,p,p+Z*.048,.019,'steel',5,caps=False)
            d=V((q.x+(.118 if i else -.018),q.y+(.005 if j else -.24),.025))
            if j==0:
                line(m,[q,d],.0031)
                tube(m,d-Z*.012,d+Z*.04,.007,'steel',4)
def canopy(m):
    poles(m)
    rng=random.Random(882)
    def scallop(u,v):
        p=tarp(u,v)
        if (u==0 or u==1 or v==0 or v==1) and not ((u==0 or u==1) and (v==0 or v==1)):
            p.z-=rng.uniform(0,.045)
            p.y+=rng.uniform(-.024,.024)
        return p
    grid(m,26,14,scallop,'net')
    for a,b in [(0,0),(1,1)]:
        line(m,[tarp(i/10,b) for i in range(11)],.004,'hemp')
        line(m,[tarp(a,i/6) for i in range(7)],.0036,'hemp')
    # A single sewn recognition cloth, tied to the upper surface.
    def panel(u,v):
        return tarp(.115+.342*u,.104+.72*v)+Z*.0095
    grid(m,8,6,panel,'team')
    for u,v in quad:
        p=panel(u,v)
        line(m,[p,p+V(((u-.5)*.08,(v-.5)*.06,-.023))],.0029,'drab')

def radio(m):
    p=V((.746,.705,0))
    def at(z): return p+Z*z
    box(m,at(.052),(.106,.115,.079),'olive',top='sand',bottom=False)
    for a,b,r in [(.078,.63,.022),(.63,1.145,.015),(1.145,1.54,.0105),(1.54,1.76,.005)]:
        tube(m,at(a),at(b),r,'sand' if a<1.5 else 'steel',7,r*.79)
        tube(m,at(b-.036),at(b-.008),r*1.18,'steel',7)
    for z in (.21,.567,1.08,1.386,1.51):
        tube(m,at(z),at(z+.017),.023 if z<1 else .015,'olive',6)
    # Narrow offset dipole head and feed
    beam(m,at(1.52)+V((-.049,0,0)),at(1.52)+V((.052,0,0)),.012,.014,'steel')
    for side in (-1,1):
        d=V((side*.048,0,0))
        tube(m,at(1.463)+d,at(1.676)+d,.0048,'olive',5)
    for x,y in [(.802,-.198),(.162,.796),(.807,.798)]:
        anchor=V((x,y,.054))
        line(m,[at(1.396),anchor],.0027,'steel')
        tube(m,anchor-Z*.039,anchor+Z*.033,.011,'olive',5)
        tube(m,anchor.lerp(at(1.396),.072),anchor.lerp(at(1.396),.11),.006,'sand',5)
    line(m,[at(1.524),at(1.47)+V((-.035,-.025,0)),at(1.11)+V((0,-.017,0)),at(.59)+V((0,-.028,0)),at(.078)+V((.03,-.024,0))],.004,'black')

def drum(m,p,style=0,angle=0,side=False,lite=False):
    n=12 if not lite else 8
    r=.079
    height=.225
    axis=spin((0,-1,0) if side else (0,0,1),angle)
    x=spin((1,0,0),angle)
    y=axis.cross(x)
    p=V(p)
    tex='barrel'+str(style)
    lid='lid'+str(style)
    profile=[(0,.992),(.32,1.03),(.68,.978),(1,1.0)] if lite else [
        (0,1),(.291,.992),(.32,1.03),(.349,.992),(.651,.992),(.68,1.03),(.709,.992),(.977,.992),(1,1.023)]
    prev=None
    for z,radius in profile:
        ring=m.pts([p+axis*((z-.5)*height)+(x*cos(i*2*pi/n)+y*sin(i*2*pi/n))*r*radius for i in range(n)])
        if prev is not None:
            for i in range(n):
                j=(i+1)%n
                u,v=i/n,(i+1)/n
                m.face([prev[i],prev[j],ring[j],ring[i]],tex,[(u,a),(v,a),(v,z),(u,z)],True)
        elif side:
            m.face(ring,lid,flip=True)
        a=z
        prev=ring
    # Separate lid vertices to keep the crimped rim hard.
    m.face(m.pts([m.verts[i] for i in ring]),lid)
    if not lite:
        bung=p+axis*height*.5-x*.039-y*.0126
        tube(m,bung,bung+axis*.005,.011,'steel',6)
def fuel(m):
    for j in range(2):
        for i in range(3):
            drum(m,(-.707+i*.171+.029*j,-.391-j*.171,.127),[0,0,1,1,0,0][i+3*j],i*1.4+j*.5)
    drum(m,(-.189,-.706,.097),1,.81,True)
    for j in range(2):
        pos=V((-.252+.014*j,-.396-.091*j,.016))
        a=-.23+j*.16
        def at(x,y,z): return pos+spin((x,y,z),a)
        box(m,at(0,0,.07),(.105,.068,.14),'can' if j==0 else 'sand',a,bottom=False)
        for x in (-.027,.029):
            box(m,at(x,0,.15),(.012,.018,.03),'olive',a)
        box(m,at(0,0,.166),(.069,.018,.013),'olive',a)
        tube(m,at(-.038,-.012,.137),at(-.038,-.012,.151),.014,'steel',6)

def crate(m,p,angle=0,s=.18,h=.122,detail=True):
    p=V(p)
    box(m,p+Z*(h/2),(s,s*.77,h),'box',angle,'lidbox',bottom=False)
    if detail:
        box(m,p+Z*h,(s+.008,s*.77+.008,.015),'olive',angle,'lidbox')
        for u in (-1,1):
            box(m,p+spin((u*s*.36,0,h*.51),angle),(.011,s*.77+.012,h+.019),'web',angle,'wood',bottom=False)

def station(m):
    # Knockdown field table under the net
    x,y=.397,.203
    box(m,(x,y,.228),(.345,.179,.021),'wood',top='lidbox')
    for side in (-1,1):
        for t in (-1,1):
            beam(m,(x+side*.138,y+t*.074,.019),(x+side*.138,y-t*.066,.222),.011,.013,'steel')
    beam(m,(x-.142,y,.119),(x+.142,y,.119),.012,.012,'olive')
    box(m,(.46,.221,.265),(.139,.096,.062),'olive',-.11,'box')
    box(m,(.46,.163,.265),(.112,.021,.044),'hatch',-.11,'steel')
    line(m,[(.497,.237,.29),(.505,.249,.418)],.0027,'steel')
    # Folded canvas chair propped up at the end of the table
    for xx in (.661,.79):
        for a in (-1,1):
            tube(m,(xx,.302+a*.033,.02),(xx,.379-a*.018,.298),.006,'sand',5)
    for j in (0,1):
        z=.09+.142*j
        yy=.314+.041*j
        m.panel([(.659,yy,z),(.79,yy,z),(.79,yy+.014,z+.067),(.659,yy+.014,z+.067)],'drab')
        beam(m,(.656,yy+.014,z+.067),(.796,yy+.014,z+.067),.01,.011,'olive')
    for p,a in [((.32,.534,.015),.135),((.535,.534,.015),-.067),((.43,.538,.149),.04),((.499,-.066,.015),-.16)]:
        crate(m,p,a,.194)
    # Portable floodlamp and cable to the field set
    at=V((.754,-.265,0))
    tube(m,at+Z*.016,at+Z*.048,.044,'olive',7,.029)
    tube(m,at+Z*.041,at+Z*.432,.011,'sand',6,.008)
    tube(m,at+Z*.253,at+Z*.273,.014,'steel')
    q=Quaternion((0,0,1),-.37)@Quaternion((1,0,0),.52)
    p=at+Z*.439
    box(m,p,(.121,.049,.079),'olive',rot=q)
    box(m,p+q@V((0,-.03,0)),(.096,.014,.057),'steel',rot=q)
    box(m,p+q@V((0,-.039,0)),(.081,.006,.041),'lamp',rot=q)
    line(m,[(.755,-.263,.033),(.714,-.316,.02),(.637,-.294,.019),(.595,-.211,.019),(.625,-.085,.019),(.694,.021,.019),(.698,.098,.019),(.552,.147,.019),(.527,.225,.248)],.005,'black',4)

def dock(m,detail=True):
    x,y=PAD
    box(m,(x,y,.02),(.554,.536,.012),'steel',top='gravel',bottom=False)
    box(m,(x,y-.257,.026),(.558,.037,.011),'steel',top='tread',bottom=False)
    for s in (-1,1):
        xx=x+.278*s
        box(m,(xx,y,.037),(.044,.549,.043),'steel',top='rail',bottom=False)
        if detail:
            for i in range(3):
                box(m,(xx,y-.18+i*.18,.058),(.055,.168,.013),'sand',top='rail',bottom=False)
                for dy in (-.064,.064):
                    tube(m,(xx,y-.18+i*.18+dy,.064),(xx,y-.18+i*.18+dy,.07),.0085,'steel',5)
        box(m,(x+.164*s,y+.212,.05),(.135,.045,.05),'steel',top='sand',bottom=False)
    box(m,(x,y+.264,.038),(.6,.036,.047),'steel',top='rail',bottom=False)

def setup(m):
    poles(m)
    dock(m,False)
    # Strapped roll of folded tentage, groundsheet, poles laid out alongside
    for j in range(2):
        a=-.16+.05*j
        p=V((-.241,.336,.108+.137*j))
        tube(m,p-spin((.355,0,0),a),p+spin((.355,0,0),a),.09-.013*j,'fold' if j else 'drab',9)
        for x in (-.252,0,.252):
            tube(m,p+spin((x-.016,0,0),a),p+spin((x+.016,0,0),a),.096-.013*j,'web',9,caps=False)
    for j in range(3):
        tube(m,(-.63,.122-.031*j,.033),(.061,-.036-.024*j,.033),.014,'sand',5)
    for x,y,i in [(-.626,-.533,1),(-.43,-.56,0),(-.58,-.34,0)]:
        drum(m,(x,y,.127),i,angle=x*4,lite=True)
    for x,y,z,a in [(.47,-.612,.027,.05),(.668,-.581,.027,-.18),(.57,-.58,.15,.075),(.29,.233,.015,.142)]:
        crate(m,(x,y,z),a,detail=False)

def wreck(m):
    rng=random.Random(952)
    def folded(u,v):
        x=-.711+.923*u+.045*sin(17*v+5*u)
        y=-.147+.9*v+.068*sin(16*u+v*4)
        z=.044+.119*sin(u*pi)**2*sin(v*pi)+.022*sin(26*u+9*v)+.021*cos(37*v-3*u)
        return (x,y,max(.023,z))
    grid(m,12,9,folded,'fold',skip=lambda i,j:(j<4 and i==3) or (i>8 and j==6) or rng.random()<.072,smooth=False)
    for i in (0,5,10):
        grid(m,2,6,lambda u,v:V(folded((i+u*1.5)/12,v))+Z*.009,'char',smooth=False)
    def heap(u,v):
        x=.333+.427*u+.08*cos(16*v)
        y=-.09+.63*v+.052*sin(16*u)
        z=.058+.128*sin(u*pi)*sin(v*pi)+.042*sin(29*u+12*v)
        return (x,y,max(.018,z))
    grid(m,10,7,heap,'net',smooth=False)
    for j in range(4):
        line(m,[heap(j*.25+.1,i*.2) for i in range(6)],.006,'burn')
    for x,y,ang,side in [(-.60,-.59,.05,False),(-.407,-.43,.93,True),(-.234,-.6,.51,True),(.49,-.254,2,True)]:
        drum(m,(x,y,.098 if side else .127),2,ang,side,True)
    # Buckled mast, one loose support and a blackened wheel stop
    a,b,c,d=V((.735,.684,.101)),V((.176,.261,.243)),V((-.198,-.091,.188)),V((-.486,-.232,.064))
    for start,end,r in [(a,b,.025),(b,c,.017),(c,d,.012)]:
        tube(m,start,end,r,'burn',6,r*.72)
        tube(m,start,start.lerp(end,.065),r*1.17,'sand',6)
    tube(m,d,(-.656,-.327,.037),.006,'steel',5)
    tube(m,(-.683,.513,.17),(.057,.462,.209),.014,'olive',5)
    for p,ang in [((.518,-.505,.046),-.15),((.304,-.7,.038),1.47),((.73,-.689,.037),1.65)]:
        box(m,p,(.401,.055,.043),'burn',ang,'tread')
    for i in range(9):
        x,y=rng.uniform(-.638,.71),rng.uniform(-.76,.52)
        box(m,(x,y,.029),(rng.uniform(.035,.10),.017,.028),'burn',rng.uniform(-2,2))

def empty(name,parent=None):
    ob=bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(ob)
    ob.parent=parent
    ob.empty_display_size=.1
    return ob
def assemble(library):
    root=empty(ROOT)
    empty('DropOff',root).location=(*PAD,0)
    graph={'Base':[earth,perimeter,tent,fuel,station,dock], 'Net':[canopy], 'Mast':[radio],
           'Scaffold':[earth,perimeter,setup], 'Rubble':[earth,perimeter,wreck]}
    obs={}
    total=0
    for name,steps in graph.items():
        m=Part(name)
        for step in steps: step(m)
        obs[name]=m.finish(root,library)
        total+=m.tris
    log('Full cost',total)
    bpy.context.view_layer.update()
    return obs

def export_model():
    bpy.ops.export_scene.gltf(filepath=str(OUT),export_format='GLB',export_keep_originals=False,
        export_yup=True,export_apply=True,export_materials='EXPORT',export_image_format='AUTO',
        export_jpeg_quality=88,export_image_quality=88,export_cameras=False,export_lights=False,
        export_animations=False,export_skins=False,export_morph=False,export_texcoords=True,
        export_normals=True,export_unused_images=False,export_extras=False)
    doc,binary=read_glb()
    log('Images:',doc['images'])
    log('Materials:',[m['name'] for m in doc['materials']])
    log('Bytes:',OUT.stat().st_size)

def read_glb():
    raw=OUT.read_bytes()
    magic,version,length,size,chunk=struct.unpack_from('<4sIII4s',raw)
    assert magic==b'glTF' and version==2 and length==len(raw) and chunk==b'JSON'
    data=json.loads(raw[20:20+size].decode())
    return data,raw[28+size:]

def studio():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.device='CPU'
    sc.cycles.samples=9
    sc.cycles.max_bounces=4
    sc.cycles.diffuse_bounces=2
    sc.cycles.transparent_max_bounces=8
    sc.cycles.use_denoising=True
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.resolution_percentage=100
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-.33
    world=sc.world=bpy.data.worlds.new('High desert')
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.75,.83,1,1)
    bg.inputs['Strength'].default_value=.68
    lamp=bpy.data.lights.new('Noon','SUN')
    lamp.energy=5.2
    lamp.angle=.04
    lamp.color=(1,.937,.824)
    sun=bpy.data.objects.new('Sun',lamp)
    bpy.context.collection.objects.link(sun)
    sun.rotation_euler=V((.48,.33,-1)).to_track_quat('-Z','Y').to_euler()
    cd=bpy.data.cameras.new('Aerial')
    cd.type='ORTHO'
    camera=bpy.data.objects.new('Camera',cd)
    bpy.context.collection.objects.link(camera)
    sc.camera=camera
    el=math.radians(50)
    az=math.radians(27)
    offset=V((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    camera.rotation_euler=(-offset).to_track_quat('-Z','Y').to_euler()
    camera.location=offset*8+V((0,0,.261))
    # Render-only desert surround. The exported model ends at the beveled earthen patch.
    bpy.ops.mesh.primitive_plane_add(size=25,location=(0,0,-.001))
    plane=bpy.context.object
    mat=bpy.data.materials.new('Surround')
    mat.use_nodes=True
    plane.data.materials.append(mat)
    tree=mat.node_tree
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=1.
    coord=tree.nodes.new('ShaderNodeTexCoord')
    def noise_tex(scale,detail):
        obj=tree.nodes.new('ShaderNodeTexNoise')
        obj.inputs['Scale'].default_value=scale
        obj.inputs['Detail'].default_value=detail
        obj.inputs['Roughness'].default_value=.7
        tree.links.new(coord.outputs['Object'],obj.inputs['Vector'])
        return obj.outputs['Fac']
    mixnode=tree.nodes.new('ShaderNodeMixRGB')
    mixnode.inputs[0].default_value=.51
    tree.links.new(noise_tex(3,7),mixnode.inputs[1])
    tree.links.new(noise_tex(211,3),mixnode.inputs[2])
    ramp=tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.29
    ramp.color_ramp.elements[0].color=(.168,.109,.058,1)
    ramp.color_ramp.elements[1].position=.71
    ramp.color_ramp.elements[1].color=(.62,.445,.254,1)
    tree.links.new(mixnode.outputs[0],ramp.inputs[0])
    tree.links.new(ramp.outputs[0],bs.inputs['Base Color'])
    bump=tree.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.006
    bump.inputs['Strength'].default_value=.41
    tree.links.new(noise_tex(139,3),bump.inputs['Height'])
    tree.links.new(bump.outputs[0],bs.inputs['Normal'])
    return sc

def render(obs):
    sc=studio()
    cd=sc.camera.data
    def take(names,filename,w,h,span):
        for k,v in obs.items(): v.hide_render=k not in names
        cd.ortho_scale=span
        sc.render.resolution_x=w
        sc.render.resolution_y=h
        log('Rendering',filename,w,h)
        sc.render.filepath=str(HERE/filename)
        bpy.ops.render.render(write_still=True)
    take(['Base','Net','Mast'],'preview.png',1280,1140,3.075)
    sc.camera.location.z-=.028
    w,h=(896,774)
    pics=[]
    for name in ['Scaffold','Rubble']:
        filename='.'+name+'.png'
        take([name],filename,w,h,3.05)
        pic=bpy.data.images.load(str(HERE/filename))
        assert tuple(pic.size)==(w,h)
        pix=array('f',[0])*(4*w*h)
        pic.pixels.foreach_get(pix)
        pics.append(pix)
        bpy.data.images.remove(pic)
        (HERE/filename).unlink()
    # Concatenate in display space, preserving the same camera and sun.
    im=bpy.data.images.new('States',width=w*2,height=h,alpha=False)
    joined=array('f')
    for i in range(h):
        for pixels in pics: joined.extend(pixels[i*w*4:(i+1)*w*4])
    im.pixels.foreach_set(joined)
    im.file_format='PNG'
    im.filepath_raw=str(HERE/'preview-states.png')
    im.save()

def build():
    clean()
    atlas=bake()
    library=materials(atlas,net_mask())
    obs=assemble(library)
    export_model()
    share_textures()
    render(obs)

def share_textures():
    """Fold duplicate Blender-exported texture records that use one sampler and source."""
    doc,binary=read_glb()
    unique=[]
    for mat in doc['materials']:
        texture=mat['pbrMetallicRoughness']['baseColorTexture']
        record=doc['textures'][texture['index']]
        if record not in unique: unique.append(record)
        texture['index']=unique.index(record)
    doc['textures']=unique
    for im in doc['images']:
        im['name']='Post atlas' if im['mimeType']=='image/jpeg' else 'Camouflage cutout'
    raw=json.dumps(doc,separators=(',',':')).encode()
    raw+=b' '*(-len(raw)%4)
    head=struct.pack('<4sIII4s',b'glTF',2,28+len(raw)+len(binary),len(raw),b'JSON')
    OUT.write_bytes(head+raw+struct.pack('<I4s',len(binary),b'BIN\0')+binary)

def verify():
    clean()
    doc,binary=read_glb()
    cost=OUT.stat().st_size
    log('GLB size',cost,'bytes')
    assert cost<5_000_000
    assert not any(doc.get(key) for key in ('animations','cameras','skins'))
    assert not doc.get('extensions',{}).get('KHR_lights_punctual')
    assert len(doc['textures'])==2
    assert sorted(im['mimeType'] for im in doc['images'])==['image/jpeg','image/png']
    for im in doc['images']:
        log('Image',im,'has URI:', 'uri' in im)
        assert 'bufferView' in im and 'uri' not in im
        view=doc['bufferViews'][im['bufferView']]
        start=view.get('byteOffset',0)
        blob=binary[start:start+view['byteLength']]
        assert len(blob)==view['byteLength']
        if im['mimeType']=='image/png':
            assert blob[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack_from('>II',blob,16)==(512,512)
            assert blob[25]==6
        else: assert blob.startswith(b'\xff\xd8')
    assert next(m for m in doc['materials'] if m['name']=='Net')['alphaMode']=='MASK'
    assert all('TEXCOORD_0' in p['attributes'] and 'TEXCOORD_1' not in p['attributes']
               for mesh in doc['meshes'] for p in mesh['primitives'])
    point=next(n for n in doc['nodes'] if n['name']=='DropOff')
    log('glTF DropOff',point['translation'])
    assert (V(point['translation'])-V((PAD[0],0,-PAD[1]))).length<.0001
    bpy.ops.import_scene.gltf(filepath=str(OUT))
    bpy.context.view_layer.update()
    obs={o.name:o for o in bpy.context.scene.objects}
    assert sorted(obs)==sorted([ROOT,'DropOff']+NODES)
    names=sorted(m.name for m in bpy.data.materials)
    log('Reimported materials',names)
    assert names==sorted(MATS) and len(names)<=6
    assert sorted(tuple(i.size) for i in bpy.data.images)==[(512,512),(2048,2048)]
    assert obs[ROOT].type==obs['DropOff'].type=='EMPTY'
    assert obs[ROOT].matrix_world.translation.length<.00001
    assert (obs['DropOff'].matrix_world.translation-V((*PAD,0))).length<.0001
    counts={}
    verts={}
    team_area=0
    for name in [ROOT]+NODES+['DropOff']:
        obj=obs[name]
        parent=obj.parent.name if obj.parent else None
        assert parent==(None if name==ROOT else ROOT)
        counts[name]=0
        if name in NODES:
            mesh=obj.data
            mesh.calc_loop_triangles()
            counts[name]=len(mesh.loop_triangles)
            verts[name]=[obj.matrix_world@v.co for v in mesh.vertices]
            if name in ('Base','Net'):
                for tri in mesh.loop_triangles:
                    if mesh.materials[tri.material_index].name=='TeamColor':
                        a,b,c=[verts[name][j] for j in tri.vertices]
                        team_area+=abs((b-a).cross(c-a).z)/2
        log(name,'parent',parent,'triangles',counts[name])
    total=sum(counts.values())
    log('All triangles',total,'TeamColor plan area',round(team_area,4))
    assert 6000<=total<=12000
    assert total==sum(doc['accessors'][p['indices']]['count']//3 for mesh in doc['meshes'] for p in mesh['primitives'])
    def bounds(keys):
        points=[v for name in keys for v in verts[name]]
        lo=V(list(map(min,zip(*points))))
        hi=V(list(map(max,zip(*points))))
        log(keys,'min',tuple(lo),'max',tuple(hi),'size',tuple(hi-lo))
        assert all(abs(x-1)<.0001 for x in (-lo.x,hi.x,-lo.y,hi.y))
        assert lo.z>=-.00001 and hi.z<=1.8
        return hi.z
    zall=bounds(NODES)
    zmain=bounds(NODES[:3])
    zbuild=bounds(['Scaffold'])
    zbroken=bounds(['Rubble'])
    assert zbroken<.4
    statecost=sum(counts[n] for n in NODES[:3])
    rows='\n'.join(f'| `{k}` | '+('—' if k==ROOT else '`IraqForwardPost`')+f' | {counts[k]:,} |' for k in [ROOT]+NODES+['DropOff'])
    notes=f"""# Iraq Forward Post

`forward-post.glb` is a Y-up binary glTF. One Blender unit equals one game tile. The origin is at ground centre. Blender −Y maps to glTF +Z, with the unloading apron on +X.

## Runtime states

The three states share a footprint. A viewer that enables all meshes will show them superimposed. Display only the meshes listed for the active state.

| State | Visible meshes | Triangles | Height in tiles |
| --- | --- | ---: | ---: |
| Deployed | `Base`, `Net`, `Mast` | {statecost:,} | {zmain:.4f} |
| Under construction | `Scaffold` | {counts['Scaffold']:,} | {zbuild:.4f} |
| Destroyed | `Rubble` | {counts['Rubble']:,} | {zbroken:.4f} |

`DropOff` is an empty at ({PAD[0]:.3f}, 0, {-PAD[1]:.3f}) in glTF, or ({PAD[0]:.3f}, {PAD[1]:.3f}, 0) in Blender. The low rim surrounds a 0.554 × 0.536 tile bed. The front is open for approach. The static `Mast` can be hidden independently.

## Fresh Blender {bpy.app.version_string} import

The GLB is **{cost:,} bytes** ({cost/1_000_000:.2f} MB) with **{total:,} triangles** across all states. Both the full scene and deployed camp span 2.000 × 2.000 tiles. Bounds below use Blender XYZ coordinates.

| Mesh set | Minimum | Maximum |
| --- | --- | --- |
| All nodes | (−1, −1, 0) | (1, 1, {zall:.4f}) |
| Deployed | (−1, −1, 0) | (1, 1, {zmain:.4f}) |

| Node | Parent | Triangles |
| --- | --- | ---: |
{rows}

## Surface and lighting

Materials are {', '.join('`'+k+'`' for k in names)}. `TeamColor` covers the forward right roof section and the plain recognition cloth on the net. The two neutral grey panels project onto {team_area/4:.1%} of the footprint from above, before occlusion.

The script bakes colour directly in UV space with reusable islands for repeated parts. One 2048 × 2048 JPEG at quality 88 carries the fabric, bags, painted steel, soil, wear and stains. The separate 512 × 512 net PNG carries the cutout alpha and scrim colours. The net uses glTF MASK. Each image has a bufferView and neither has a URI. All meshes use a single UV channel. There are no cameras, lights or animations in the GLB.

`preview.png` shows the deployed camp. `preview-states.png` shows setup on the left and destruction on the right. Both use the same 50° aerial angle and hard sunlight. The surrounding desert is render scenery only.

## Rebuild

Run in this folder with the supplied Blender installation.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_forward_post.py
```

The script generates the geometry and both textures locally, renders the previews and starts a fresh Blender process to import and check the GLB. No add-ons or external artwork are required beyond Blender's bundled glTF tools.

All requested parts were built. No flat-colour fallback was used. The checks cover the exported file and Blender re-import. In-engine team tint and state switching have not been tested.
"""
    (HERE/'NOTES.md').write_text(notes,encoding='utf-8')
    log('GLB checks passed')

if __name__=='__main__':
    if '--verify' in sys.argv:
        verify()
    else:
        build()
        for temp in ('.post-net.png','.post-color.jpg'):
            (HERE/temp).unlink(missing_ok=True)
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--verify'],cwd=str(HERE),check=True)
