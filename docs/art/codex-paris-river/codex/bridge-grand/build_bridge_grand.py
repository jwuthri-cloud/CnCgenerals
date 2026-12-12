"""Paris_BridgeGrand | original low-poly river crossing for a one-unit grid.
Run /opt/homebrew/bin/blender -b --factory-startup --python build_bridge_grand.py
Pass -- --check to check an existing export in an empty factory session.
"""
import bpy
from mathutils import Vector
from math import sin, cos, pi, floor, sqrt, atan2, hypot, exp
from array import array
import random
import struct
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = HERE / "bridge-grand.glb"
ROOT = 'Paris_BridgeGrand'
SIZE = 1024
MATS = ['Stone','Paving','Iron','Dark','Gilt']
STONE, PAVING, IRON, DARK, GILT = range(5)

# The single UV set uses a trim atlas. Dimensions are in pixels, bottom left origin.
# The three long strips and the entire river elevation are at 54 pixels per tile.
AT = {
    'street':(6,6,324,972), 'walk+':(342,6,54,972), 'walk-':(408,6,54,972),
    'quay':(476,6,432,302), 'seat':(920,6,96,132), 'wallstone':(920,150,96,152),
    'rib':(476,320,536,40), 'valance':(476,372,536,28),
    'lip':(476,412,536,20), 'girder':(476,444,536,22),
    'sill':(476,478,536,18), 'coping':(476,508,536,24),
    'tower':(476,546,64,320), 'impact':(552,546,64,320),
    'smoke':(628,546,64,320), 'tower2':(704,546,64,320),
    'cap':(780,546,112,112), 'gold':(906,546,104,108),
    'iron':(780,670,106,102), 'shade':(900,670,112,102),
    'string':(780,784,232,82), 'bar':(476,878,146,138),
    'reed':(634,878,66,138), 'pane':(712,878,54,70),
    'roof':(712,960,54,56), 'web':(778,878,234,138)
}

def clamp(x):
    return min(1.,max(0.,x))

def lerp(a,b,f):
    return a + (b-a)*f

def mix(c,d,f):
    f=clamp(f)
    return (lerp(c[0],d[0],f),lerp(c[1],d[1],f),lerp(c[2],d[2],f))

def shade(c,m):
    return (c[0]*m,c[1]*m,c[2]*m)

def frac(x):
    return x-floor(x)

def dst(x):
    return abs(x-round(x))

def ease(x):
    x=clamp(x)
    return x*x*(3-2*x)

def blur(x,r):
    return clamp(1-abs(x)/r)

# Value noise, evaluated once into sRGB albedo. No shader-generated noise is exported.
rnd = random.Random(38369)
RAND = [rnd.random()-.5 for i in range(65536)]

def cell(a,b):
    return RAND[(a*9733 + b*23111)&65535]

def noise(x,y):
    a=floor(x)
    b=floor(y)
    x-=a
    y-=b
    x*=x*(3-2*x)
    y*=y*(3-2*y)
    k=a*9733 + b*23111
    return lerp(lerp(RAND[k&65535],RAND[(k+9733)&65535],x),
                lerp(RAND[(k+23111)&65535],RAND[(k+32844)&65535],x),y)

def mott(x,y):
    return .54*noise(x*2,y*2)+.28*noise(x*7+24,y*7)+.18*noise(x*21,y*21+20)

def grit(x,y):
    return cell(floor(x*91),floor(y*91)) * .068

def spot(x,y,rx,ry):
    return max(0.,1-(x/rx)**2-(y/ry)**2)

def scar(col,x,y,r,seed):
    # Chipped, darkened edge with a broken inner lip, a soot tail and radial splits.
    x=x/r
    y=y/r
    n=noise(x*3,y*3+seed)
    d=hypot(x,y) + .35*n+.22*noise(x*8,y*8)
    w=spot(x-.25*y+.25*n,y-.9,2.15,4.5)
    col=shade(col,1-.47*w*(.89+.6*noise(3*x, y+seed)))
    if d>2.8:
        return col
    a=atan2(y,x)
    col=shade(col,1-.3*ease((2.6-d)/1.65))
    crack=blur(dst(a*1.1 + .17*n+seed),.044)*ease((2.4-d)*.91)
    col=shade(col,1-.68*crack)
    col=mix(col, (120,109,91),clamp((1.25-d)*4)*(.73+.43*n))
    col=mix(col, (46,42,36),clamp((.96-d)*3)*(.93+.34*n))
    return shade(col,1-.22*blur(d,.82)+.16*n)

def pavement(u,v,sgn):
    x=u
    y=18*v-9
    b=y+12*sgn
    n=mott(x,b)
    # Two flag sizes, kerb stones, and slight spalling of the arrises.
    k=x<.143
    w=.143 if k else .339
    row=0 if k else floor((x-.143)/w)+1
    t=(y+.28*(row%2))/(.75 if k else .56)
    dx=dst(x/w if k else (x-.143)/w)*w
    dy=dst(t)*(.75 if k else .56)
    joint=min(dx,dy)+.005*noise(x*32,y*38)
    color=(165,158,141) if k else (125,121,111)
    mult=1+.116*cell(row+sgn*22,floor(t))+.26*n+grit(x,b)
    mult-=.29*blur(joint,.017)+.05*blur(joint,.048)
    mult-=.16*ease((x-.54)/.31)
    mult-=.10*spot(x-.44,abs(y)-8.48,.59,.64)
    for a in (0,3.8,7.6):
        mult-=.18*spot(x-.82,abs(y)-a,.38,.33)
    if sgn>0:
        mult-=.43*spot(x-.79+n*.36,y+2.6,.55,.69)
        mult-=.33*spot(x-.36+n*.23,y+8.45,.62,1.25)
    return shade(color,mult)

# Raked cracks in the old asphalt. Store only strokes near each scan line.
cracks=[[] for i in range(972)]
def fracture(x,y,ang,steps,sz):
    for i in range(steps):
        a=ang+rnd.uniform(-.85,.85)
        q=x+rnd.uniform(.045,.123)*cos(a)
        t=y+rnd.uniform(.045,.123)*sin(a)
        for j in range(int((min(y,t)+9)*54)-3,int((max(y,t)+9)*54)+4):
            if 0<=j<972:
                cracks[j].append((x,y,q-x,t-y,sz))
        if sz>.012 and rnd.random()<.19:
            fracture(x,y,ang+rnd.choice((-1.18,1.18)),rnd.randint(2,7),sz*.63)
        sz*=.98
        x,y=q,t
        ang+=rnd.uniform(-.31,.31)
for x,y,a,l in [(-2.8,-5.8,.3,19),(-2.3,2.1,1.1,12),(2.78,-2.6,2.86,25),
                (2.75,6.3,3.47,11),(-.75,4.8,1.65,15),(.7,-6.85,.34,10),(-2.7,.71,-.51,9)]:
    fracture(x,y,a,l,.019)

def roadway(u,v):
    x=(u-.5)*6
    y=(v-.5)*18
    a=abs(x)
    n=mott(x,y)
    d=3-a
    if d<.24:
        # Double drain course of setts, half-sett offset.
        s=(d/.12)
        t=y/.175+.5*floor(s)
        j=min(dst(s)*.12,dst(t)*.175)
        c=(100,97,88)
        m=1+.26*cell(floor(s),floor(t)+int(x*10))+.21*n
        m-=.37*blur(j,.018)+.15*blur(d,.07)
        return shade(c,m)
    c=(74,76,79)
    # Broad travelled zones and an irregular accumulation of fine aggregate.
    m=1+.29*n+.18*noise(x*1.4,y*.38)+.092*noise(x*15,y*1.8)+grit(x,y)*1.36
    m+=.06*noise(x*.72,y*.49)
    m-=.24*blur(d-.24,.16)+.20*blur(d-.24,.023)
    m-=.06*blur(abs(a-1.37)-.55,.38)
    m-=.07*ease((a-1.84)*1.33)
    m-=.22*spot(x-2.52+.43*n,y+2.5,.96,.85)
    m-=.12*spot(x+1.46+.48*n,y-5.28,.78,1.03)
    for cx,cy,w,h in ((-1.84,-4.77,.67,1.18),(.55,1.8,.49,.95),(2.13,5.57,.36,.54),(-.67,6.9,.61,.63)):
        b=max(abs(x-cx)-w,abs(y-cy)-h)+.16*n+.018*noise(x*23,y*22)
        m-=(.068+.062*noise(x*3,y*1.7))*ease(.6-24*b)+.071*blur(b,.029)
    for X,Y,dx,dy,width in cracks[int(v*972)]:
        if abs(x-X)>.18:
            continue
        t=clamp(((x-X)*dx+(y-Y)*dy)/(dx*dx+dy*dy))
        r=hypot(x-X-dx*t,y-Y-dy*t)
        m-=.24*blur(r,width)+.062*blur(r,.046)
    return shade(c,m)

def masonry(x,z,seat=False):
    # Horizontal phase repeats each tile near the cut ends. Shift alternate courses by 1/4.
    h=-z
    edge=ease((min(x,8-x)-.10)*3.2) if not seat else 1.
    a=x*2
    b=h/.35
    row=floor(b)
    a+=.5*(row%2)
    col=floor(a)
    n=mott(x,h)*edge
    grain=grit(x,h)*edge
    dx=dst(a)*.5
    dy=dst(b)*.35
    joint=min(dx,dy)+n*.013
    tone=1+.13*edge*cell(col,row)+.24*n+grain
    tone-=.27*blur(joint,.016)+.066*blur(joint,.043)
    tone-=.055*blur(frac(b),.12)
    drips=clamp(.5+noise(x*13,.66*h)+.48*noise(x*34,h*1.4))
    tone-=.19*edge*drips*ease((1.48-h)*.86)
    tone-=.26*blur(h-.35,.125)+.18*blur(h,.15)
    tone-=.082*edge*drips
    # The tide and the flood stain end at the same elevations on both edges.
    c=mix((202,192,168),(141,134,119),.17+h*.128)
    c=mix(c,(101,102,85),.71*ease((h-4.28+.16*n)*1.8))
    c=mix(c,(79,85,72),ease((h-5.15+.03*n)*10))
    if h>=4.32 and joint<.019:
        c=mix(c,(94,107,69),edge*blur(joint,.019)*clamp(.5+1.39*noise(x*6,h*5)))
    if seat:
        tone-=.08+.15*ease((4.17-h)*3)*drips
    return shade(c,tone)

def tower(u,v,style):
    # Elevation of the stonework, from the plinth to the weathering slab.
    h=3*v
    x=(u-.5)*.53
    q=abs(u-.5)
    t=style*6
    n=mott(x*2+t,h*1.37)
    drip=clamp(.5+noise(u*9+t,h*.9)+.51*noise(u*20,h*2))
    k=1+.23*n+grit(u,h)-.09*drip
    k-=.13*blur(q-.5,.056)
    k-=.12*ease((.60-h)*1.95)
    for z in (.24,.47,.65,2.48,2.62,2.83,2.98):
        k-=.29*blur(h-z,.022)+.083*blur(h-z+.04,.075)
    k-=.26*drip*ease((h-1.32)/1.25)
    if .65<h<2.48:
        j=dst((h-.65)*5/1.83)
        k-=.126*blur(j,.028)+.043*blur(j,.068)
        # Cut rectangular reveal with clipped corners and a channel in the arris.
        a=abs(x)-.177
        b=abs(h-1.563)-.774
        d=max(a,b,(a+b+.047)*.707)
        k-=.27*blur(d,.014)+.12*blur(d+.024,.009)
        k-=.091*ease((-d-.012)*68)
        k+=.049*blur(d-.015,.01)
        k-=.054*blur(d+.044,.014)
    if 2.63<h<2.8:
        k-=.19*blur(dst(u*9),.23)*ease((2.80-h)*17)
    c=shade((213,203,179),k)
    if style==1:
        c=shade(c,1-.36*spot(x+.056+.16*n,h-2.14,.324,.94)*(.69+drip*.7))
        for a,b,r in ((-.038,1.58,.117),(.115,1.79,.037),(-.143,1.94,.052),(.087,1.43,.039),(-.215,.99,.027)):
            c=scar(c,x-a,h-b,r,4)
    elif style==2:
        c=shade(c,1-.47*spot(x-.202+.14*n,h-1.94,.31,1.07)*(.52+.78*drip))
        c=scar(c,x-.105,h-1.71,.067,8)
        c=scar(c,x-.158,h-1.39,.046,4)
    return c

def metal_strip(tag,u,v):
    x=8*u
    y=v
    n=mott(x,2*y)
    grain=grit(x,y)
    rail=tag=='lip'
    base=(56,65,61) if rail else (45,53,51)
    if tag=='rib':
        base=(54,63,62)
    k=1+.37*n+grain+.12*noise(x*7,y*1.6)
    # Cover plates on the box girders, beaded outside flanges and paired rivet heads.
    s=dst(x*1.5)/1.5
    t=min(y,1-y)
    k-=.34*blur(s-.059,.014)
    k+=.16*blur(s,.049)
    k-=.26*blur(t,.104)
    k+=.41*blur(t-.114,.038)
    k-=.27*blur(t-.184,.048)
    if not rail:
        k-=.19*blur(t-.291,.081)
    if tag=='valance':
        k+=.55*blur(t-.066,.061)+.34*blur(t-.331,.053)
        k-=.2*blur(t-.401,.036)
    if tag=='girder':
        k-=.13
    if rail:
        k+=.17*blur(t-.34,.17)
    c=shade(base,k)
    patina=clamp(.43+noise(x*5,1.61*y)+.62*noise(x*26,3*y))
    c=mix(c,(109,68,43),.85*patina*blur(s,.128))
    c=mix(c,(96,68,51),.42*patina*blur(y,.21))
    if not rail:
        dist=min(hypot(s-.029,(t-.304)*.58),hypot(dst(x*7.5)/7.5,(t-.121)*.56))
        c=mix(c,(25,28,26),blur(dist,.033))
        c=mix(c,(129,127,101),blur(dist,.021))
    if tag=='valance':
        c=scar(c,x-5.19,(y-.44)*.32,.073,1)
        c=scar(c,x-5.4,(y-.61)*.32,.025,7)
    return c

def surface(tag,u,v):
    if tag=='street':
        return roadway(u,v)
    if tag.startswith('walk'):
        return pavement(u,v,1 if tag=='walk+' else -1)
    if tag=='quay':
        return masonry(u*8,(v-1)*5.6)
    if tag=='seat':
        return masonry(u*1.77778+2,-6+v*2.44444,True)
    if tag in ('tower','impact','smoke','tower2'):
        return tower(u,v,('tower','impact','smoke','tower2').index(tag))
    if tag in ('rib','valance','lip','girder'):
        return metal_strip(tag,u,v)
    if tag in ('sill','coping','string'):
        x=u*(4 if tag=='string' else 8)
        y=v*(1.4 if tag=='string' else .32)
        # Each border of a modular run has the same dirt and joint profile.
        f=ease((min(u,1-u)*8-.1)*5)
        edge=min(v,1-v)
        m=1+f*(.18*mott(x,y)+.105*cell(floor(x*2),14)+grit(x,y))
        m-=.26*blur(dst(x*2),.035)+.144*blur(edge,.104)
        m-=.132*blur(edge,.28)*clamp(.45+f*noise(x*15,v))
        if tag=='string':
            m-=.27*blur(v,.32)+.18*blur(dst(y/.35),.055)
        return shade((181,172,152) if tag=='sill' else (203,193,171),m)
    d=min(u,1-u,v,1-v)
    m=1+.23*mott(2*u,2*v)+grit(u,v)
    if tag in ('cap','wallstone'):
        m-=.19*blur(d,.067)+.075*blur(d-.102,.024)
        return shade((205,195,173) if tag=='cap' else (157,150,134),m)
    if tag=='gold':
        m+=.109*noise(8*u,v*2)-.16*blur(v,.24)
        m-=.12*blur(dst(v*2),.052)
        return shade((162,139,79),m)
    if tag=='pane':
        # Opaque, unlit frosted glass framed in dark iron.
        e=min(u,1-u)
        c=shade((169,163,140),m*.94-.29*blur(e,.25)-.23*blur(v,.44))
        return mix(c,(38,43,40),clamp((.096-min(e,.91*v,.83*(1-v)))*43))
    if tag=='roof':
        return shade((54,62,58),m-.33*blur(d,.097)+.32*blur(v-.17,.071))
    if tag=='reed':
        m+=.27*noise(7*u,v*2)
        m+=.41*blur(dst(2*u),.20)-.22*blur(dst(2*u+.36),.18)
        m+=.55*blur(v-.128,.022)+.54*blur(v-.915,.019)
        return shade((43,51,48),m)
    if tag=='bar':
        m+=.108*noise(u*14,v*3)
        m+=.224*blur(dst(u),.079)-.24*blur(dst(u)-.124,.053)
        m-=.21*blur(dst(v)-.077,.026)
        c=shade((47,56,52),m)
        return mix(c,(107,68,47),blur(dst(v),.16)*clamp(.51+noise(u*12,v*4)))
    if tag=='web':
        m-=.21*blur(dst(u*4),.054)+.32*blur(dst(v*2),.05)
        m+=.15*noise(14*u,3*v)
    if tag=='shade':
        m-=.16*blur(dst(u*3),.071)
        return shade((34,38,36),m)
    return shade((44,50,47),m+.14*noise(u*7,v*8))

def bake():
    # Rasterize directly in UV space. Extrude island borders five pixels before JPEG encoding.
    print('Baking 1024 px colour atlas',flush=True)
    def linear(i):
        t=i/255
        return t/12.92 if t<=.04045 else ((t+.055)/1.055)**2.4
    lut=[linear(i) for i in range(256)]
    pixels=array('f',[.048,.05,.047,1.])*SIZE**2
    for tag,(x,y,w,h) in AT.items():
        for j in range(-5,h+5):
            v=(max(0,min(h-1,j))+.5)/h
            row=array('f')
            for i in range(-5,w+5):
                u=(max(0,min(w-1,i))+.5)/w
                rgb=surface(tag,u,v)
                row.extend([lut[max(0,min(255,round(c)))] for c in rgb])
                row.append(1.)
            k=4*((y+j)*SIZE+x-5)
            pixels[k:k+len(row)]=row
    im=bpy.data.images.new('AlbedoBake',width=SIZE,height=SIZE,alpha=False,float_buffer=True)
    im.pixels.foreach_set(pixels)
    im.update()
    sc=bpy.context.scene
    sc.view_settings.view_transform='Standard'
    sc.view_settings.look='None'
    sc.render.image_settings.file_format='JPEG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.image_settings.quality=88
    sc.render.dither_intensity=0
    path=HERE/'.bridge-grand-atlas.jpg'
    im.save_render(str(path),scene=sc)
    bpy.data.images.remove(im)
    tex=bpy.data.images.load(str(path))
    tex.name='BridgeGrand_Albedo'
    tex.pack()
    path.unlink()
    print('Baked JPEG',tex.packed_file.size,'bytes',flush=True)
    return tex

def materials(img):
    mats=[]
    for i,name in enumerate(MATS):
        m=bpy.data.materials.new(name)
        m.use_backface_culling=True
        tree=m.node_tree
        p=tree.nodes.get('Principled BSDF')
        p.inputs['Roughness'].default_value=(.88,.95,.78,.9,.74)[i]
        p.inputs['Metallic'].default_value=(0.,0.,.34,.06,.54)[i]
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.location=(-350,250)
        tex.image=img
        tree.links.new(tex.outputs['Color'],p.inputs['Base Color'])
        mats.append(m)
    return mats

# Geometry is authored in Blender world coordinates, with +Z up.
# Each face stores a patch and normalized coordinates within the patch.
RECT=((0,0),(1,0),(1,1),(0,1))
def rect(a=0,b=0,c=1,d=1):
    return ((a,b),(c,b),(c,d),(a,d))

class Batch:
    def __init__(self,label):
        self.name=ROOT+'_'+label
        self.verts=[]
        self.faces=[]
        self.ids={}
        self.uvs=[]
        self.mi=[]
        self.total=0
    def face(self,verts,index,patch,uv=RECT):
        ids=[]
        for co in verts:
            key=tuple(round(q,7) for q in co)
            if key not in self.ids:
                self.ids[key]=len(self.verts)
                self.verts.append(key)
            ids.append(self.ids[key])
        assert len(ids)==len(uv) and len(ids)==len(set(ids))
        self.faces.append(ids)
        self.total+=len(ids)-2
        self.mi.append(index)
        x,y,w,h=AT[patch]
        for a,b in uv:
            assert -.001<=a<=1.001 and -.001<=b<=1.001,(patch,a,b)
            self.uvs.extend(((x+clamp(a)*w)/SIZE,(y+clamp(b)*h)/SIZE))
    def finish(self,parent,mats):
        data=bpy.data.meshes.new(self.name)
        data.from_pydata(self.verts,[],self.faces)
        uv=data.uv_layers.new(name='UVMap')
        uv.data.foreach_set('uv',array('f',self.uvs))
        order=sorted(set(self.mi))
        for n in order:
            data.materials.append(mats[n])
        data.polygons.foreach_set('material_index',array('i',(order.index(i) for i in self.mi)))
        assert not data.validate(verbose=True)
        data.update()
        ob=bpy.data.objects.new(self.name,data)
        bpy.context.collection.objects.link(ob)
        ob.parent=parent
        data.calc_loop_triangles()
        assert self.total==len(data.loop_triangles)
        return ob
S=Batch('Stone')
I=Batch('Iron')

def face(verts,mat=IRON,patch='iron',uv=RECT):
    (S if mat in (STONE,PAVING) else I).face(verts,mat,patch,uv)

def strip_uv(patch,lo,hi,w,h):
    # Bilateral reuse of long trim strips on the span.
    tw,th=AT[patch][2:]
    u=min(w*59/tw,1)
    v=min(h*59/th,1)
    return rect(lo,.5-.5*v,hi,.5+.5*v) if lo is not None else rect(.5-.5*u,.5-.5*v,.5+.5*u,.5+.5*v)

def box(x0,x1,y0,y1,z0,z1,mat=IRON,patch='iron',*,skip='',custom=None):
    assert x1>x0 and y1>y0 and z1>z0
    a,b,c,d=[(x,y,z0) for x,y in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]]
    e,f,g,h=[(x,y,z1) for x,y in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]]
    for side,vs in zip('frblud',((a,b,f,e),(b,c,g,f),(c,d,h,g),(d,a,e,h),(e,f,g,h),(d,c,b,a))):
        if side in skip:
            continue
        if custom and side in custom:
            pat,uv=custom[side]
        else:
            pat=patch
            uv=strip_uv(pat,None,None,(Vector(vs[1])-Vector(vs[0])).length,
                        (Vector(vs[2])-Vector(vs[1])).length)
        face(vs,mat,pat,uv)

def beam(start,end,width,depth,mat=IRON,patch='bar',cap=False,axis=(1,0,0)):
    a,b=Vector(start),Vector(end)
    n=(b-a).normalized()
    v=n.cross(Vector(axis)).normalized()
    u=v.cross(n)
    u*=width/2
    v*=depth/2
    unit=(-u-v,u-v,u+v,-u+v)
    lower=[a+t for t in unit]
    upper=[b+t for t in unit]
    for i in range(4):
        j=(i+1)%4
        w=width if i%2==0 else depth
        uv=rect(0,0,min(1,w*110/AT[patch][2]),min(1,(b-a).length*76/AT[patch][3]))
        face([lower[i],lower[j],upper[j],upper[i]],mat,patch,uv)
    if cap:
        face(lower[::-1],mat,patch)
        face(upper,mat,patch)

def band(x,y0,y1,width,z0,z1,mat,patch,side=None,ends=True,down=True):
    # Narrow longitudinal ledge. Mapping wraps at the centre of the bridge.
    if y0<0<y1:
        band(x,y0,0,width,z0,z1,mat,patch,side,False,down)
        band(x,0,y1,width,z0,z1,mat,patch,side,False,down)
        return
    r=side or patch
    a,b=abs(y0)/8,abs(y1)/8
    q=min(1,width*64/AT[patch][3])
    custom={'r':(r,rect(a,0,b,1)),'l':(r,rect(b,0,a,1)),
            'u':(patch,((a,0),(a,q),(b,q),(b,0))),
            'd':(patch,((b,0),(b,q),(a,q),(a,0)))}
    box(x-width/2,x+width/2,y0,y1,z0,z1,mat,patch,
        skip=('' if ends else 'fb')+('' if down else 'd'),custom=custom)

SIGNS=(-1,1)
RIBS=(-3.51,-1.755,0,1.755,3.51)
def abutments():
    for s in SIGNS:
        back='b' if s==1 else 'f'
        # Both cuts are on integer X, the large face is set back .06 from the water.
        cuts={}
        for k in 'frbl':
            rev=k in 'bl'
            a,b=(0.,1.) if k in 'fb' else (0.,.94/8)
            if rev:
                a,b=b,a
            cuts[k]=('quay',rect(a,0,b,1))
        box(-4,4,*sorted((8.06*s,9*s)),-5.60,0,STONE,'wallstone',skip='u',custom=cuts)
        box(-3.94,3.94,*sorted((7.94*s,8.99*s)),-6,-5.60,STONE,'shade',skip='')
        # Continuous rounded string course. The straight cut at either end joins the kit.
        prof=[(.06,-.35),(.021,-.342),(0,-.314),(0,-.269),(.018,-.25),(.06,-.25)]
        for i,((a,z),(b,w)) in enumerate(zip(prof,prof[1:])):
            coords=[(-4,(8+a)*s,z),(4,(8+a)*s,z),(4,(8+b)*s,w),(-4,(8+b)*s,w)]
            if s<0:
                coords.reverse()
            face(coords,STONE,'coping',rect(0,.19+i*.106,1,.296+i*.106))
        for x in (-4,4):
            verts=[(x,(8+a)*s,z) for a,z in prof]
            uv=[(.5+a,.5+z) for a,z in prof]
            if x*s>0:
                verts.reverse()
                uv.reverse()
            face(verts,STONE,'cap',uv)
        # Keep the top of the heavy bearing toe below the water, too, to
        # prevent coplanar faces at the game's water level of -5.25.
        for x in RIBS:
            for w,y0,z0,z1 in [(.88,7.63,-6,-5.34),(.768,7.71,-5.34,-4.2),(.856,7.64,-4.2,-4.03)]:
                sides={}
                for k in 'frbl':
                    tw=w if k in 'fb' else 8.075-y0
                    sides[k]=('seat',rect((.89-tw/2)/1.77778,(z0+6)/2.44444,(.89+tw/2)/1.77778,(z1+6)/2.44444))
                box(x-w/2,x+w/2,*sorted((s*y0,s*8.075)),z0,z1,STONE,'wallstone',
                    skip=back+('d' if z0>-6 else ''),custom=sides)
            box(x-.298,x+.298,*sorted((s*7.705,s*8.062)),-4.03,-3.962,IRON,'bar',skip=back+'d')
        for q in SIGNS:
            # A short straight continuation from the adjacent quay meets the pylon.
            # Stop the perpendicular side parapet against the inner face of this run.
            for ya,yb,z0,z1,tag in [(8.06,8.32,0,.24,'sill'),(8.,8.36,.24,.30,'coping')]:
                a,b=sorted((q*3.4,q*4))
                uv=rect((a+4)/8,.18,(b+4)/8,.84)
                box(a,b,*sorted((s*ya,s*yb)),z0,z1,STONE,tag,skip='d',
                    custom={'u':(tag,uv),'f':(tag,uv),'b':(tag,uv)})
            def cut_run(lo,hi,start,z0,z1,tag):
                a,b=sorted((q*lo,q*hi))
                ya,yb=sorted((s*start,s*9))
                t0,t1=(9-abs(ya))/8,(9-abs(yb))/8
                uv=rect(t0,.18,t1,.84)
                box(a,b,ya,yb,z0,z1,STONE,tag,skip='d',
                    custom={'u':(tag,((t0,.07),(t0,.93),(t1,.93),(t1,.07))),'r':(tag,uv),'l':(tag,uv)})
            cut_run(3.68,3.94,8.32,.0,.24,'sill')
            cut_run(3.64,4,8.36,.24,.30,'coping')

def deck():
    # Slab, road and the two one-tile strips. Two rows of setts lie within the road.
    face([(-3,-9,0),(3,-9,0),(3,9,0),(-3,9,0)],PAVING,'street')
    for s in SIGNS:
        x0,x1=sorted((s*3,s*4))
        # Land pavement is flush at 0. The raised walks span the sixteen water tiles.
        for ya,yb,h in [(-9,-8,0),(-8,8,.05),(8,9,0)]:
            a,b=(0,1) if s==1 else (1,0)
            uv=rect(a,(ya+9)/18,b,(yb+9)/18)
            walk='walk+' if s>0 else 'walk-'
            if h:
                box(x0,x1,ya,yb,0,h,PAVING,'string',skip='d',custom={'u':(walk,uv)})
            else:
                face([(x0,ya,h),(x1,ya,h),(x1,yb,h),(x0,yb,h)],PAVING,walk,uv)
        # Land slab continues the street to the face of the quay.
        box(-4,4,*sorted((s*8,s*8.06)),-.15,0,STONE,'string',skip='u'+('b' if s==1 else 'f'))
    # Plate floor viewed through the ribs.
    for i in range(4):
        x=-4+i*2
        for j in range(8):
            y=-8+2*j
            face([(x,y+2,-.276),(x+2,y+2,-.276),(x+2,y,-.276),(x,y,-.276)],DARK,'shade')
    for s in SIGNS:
        # Sharp outer cornice with two returns, inset fascia, lower nosing.
        band(s*3.917,-8,8,.132,-.264,-.019,IRON,'lip','valance')
        band(s*3.91,-8,8,.18,-.058,0,IRON,'lip')
        band(s*3.91,-8,8,.18,-.297,-.238,IRON,'lip')
        band(s*3.90,-8,8,.20,.05,.124,STONE,'sill',down=False)
        # Low stepped stone piers at the lamps.
        for y in (-7.6,-3.8,0,3.8,7.6):
            x=3.857*s
            box(x-.119,x+.119,y-.139,y+.139,.05,.305,STONE,'string',skip='ud')
            box(x-.141,x+.141,y-.16,y+.16,.305,.355,STONE,'cap',skip='')
            # Thin slab overhang is shadowed by the lamp foot.
        rail(s)

def rail(s):
    x=3.902*s
    # Broken bay on the downstream face, with both ends of the handrail left in place.
    gap=(-3.30,-2.1) if s>0 else None
    runs=[(-8,8)] if not gap else [(-8,gap[0]),(gap[1],8)]
    for a,b in runs:
        band(x,a,b,.104,.284,.329,IRON,'lip')
    for k in range(-8,9):
        y=k*.95
        if k%4==0 or (gap and gap[0]<y<gap[1]):
            continue
        beam((x,y,.119),(x,y,.295),.078,.083,IRON,'reed')
    # Alternating diagonal bars fit between the stone sill and the rolled handrail.
    for k in range(-40,40):
        a=k*.19
        b=a+.19
        if gap and a>=gap[0]-.06 and b<=gap[1]+.055:
            continue
        p,q=(a,b) if k%2==0 else (b,a)
        if gap and gap[0]-.14<(a+b)*.5<gap[1]+.14:
            continue
        beam((x,p,.114),(x,q,.295),.042,.036)
    for k in SIGNS:
        beam((x,7.83*k,.116),(x,7.83*k,.293),.061,.056)
    if gap:
        for y,f in zip(gap,SIGNS):
            beam((x,y,.29),(x-.046,y-.156*f,.221),.084,.042,cap=True)
            beam((x,y+.056*f,.124),(x,y-.032*f,.289),.053,.045)

def arc(y):
    return -.704-3.696*(y/8)**2

def rib(x,halfwidth,bottom,top,patch):
    # Box segments share their end loops. On the outside girders the two flanges
    # project beyond the steel web and carry the beaded, riveted fascia.
    for j in range(24):
        a=(j-12)*8/12
        b=(j-11)*8/12
        A,B=abs(a)/8,abs(b)/8
        z,w=arc(a),arc(b)
        coords=[(x-halfwidth,a,z+bottom),(x+halfwidth,a,z+bottom),
                (x+halfwidth,b,w+bottom),(x-halfwidth,b,w+bottom),
                (x-halfwidth,a,z+top),(x+halfwidth,a,z+top),
                (x+halfwidth,b,w+top),(x-halfwidth,b,w+top)]
        uvs=((A,0),(A,1),(B,1),(B,0))
        for ids,tag,uv in [((1,2,6,5),patch,rect(A,0,B,1)),((3,0,4,7),patch,rect(B,0,A,1)),
                           ((4,5,6,7),'girder',uvs),((3,2,1,0),'girder',uvs[::-1])]:
            face([coords[i] for i in ids],IRON,tag,uv)

def ring(x,y,z,r,t,depth,n):
    # True annular sections. Open centres stay clear in silhouette.
    def pt(j,rad,d):
        a=2*pi*j/n
        return (x+d,y+rad*cos(a),z+rad*sin(a))
    for j in range(n):
        l=-depth/2
        h=depth/2
        pts=[pt(k,f,d) for d in (l,h) for k,f in ((j,r-t),(j,r),(j+1,r),(j+1,r-t))]
        coords=((0,1,2,3),(4,5,6,7),(1,5,6,2),(0,3,7,4))
        for k,ids in enumerate(coords):
            if k==0:
                ids=ids[::-1]
            if k==2 or k==3:
                ids=ids[::-1]
            a=j/n
            b=(j+1)/n
            uv=((a,.22),(a,.72),(b,.72),(b,.22)) if k<2 else rect(a,.13,b,.79)
            face([pts[m] for m in ids],IRON,'lip' if k<2 else 'girder',uv)

def steelwork():
    for x in RIBS:
        outer=abs(x)>3
        if outer:
            band(x,-8,8,.264,-.343,-.275,IRON,'girder')
            rib(x,.158,-.197,.197,'rib')
            rib(x,.233,-.259,-.187,'lip')
            rib(x,.233,.187,.259,'lip')
        else:
            rib(x,.147,-.236,.236,'rib')
        for s in SIGNS:
            for a in (2.48,3.38,4.87,7.64):
                y=s*a
                b=arc(a)+.192
                w=.146 if outer else .133
                beam((x,y,b),(x,y,-.268),w*1.44,w)
                if outer:
                    box(x-.154,x+.154,y-.14,y+.14,-.41,-.269,IRON,'web',skip='u')
                    if a>3:
                        box(x-.151,x+.151,y-.125,y+.125,b,b+.168,IRON,'bar',skip='d')
            if outer:
                for y,r,t,n in ((2.93,.335,.075,10),(4.125,.57,.086,12),(6.255,1.109,.111,12)):
                    ring(x,s*y,-.316-r,r,t,.142,n)
            else:
                y=s*6.23
                beam((x,y,arc(y)+.2),(x,y,-.27),.198,.127)
    # Girder floor beams and alternating wind bracing along the arch barrel.
    for a in (0,-2.48,2.48,-3.38,3.38,-4.87,4.87,-7.64,7.64,-6.23,6.23):
        box(-3.88,3.88,a-.084,a+.084,-.413,-.275,IRON,'girder',skip='u')
        z=arc(a)
        box(-3.53,3.53,a-.072,a+.072,z-.116,z+.105,IRON,'girder',skip='rl')
    for j in range(8):
        a=-8+2*j
        b=a+2
        for k in (0,2):
            l,r=RIBS[k],RIBS[k+2]
            if j%2==0:
                l,r=r,l
            beam((l,a,arc(a)),(r,b,arc(b)),.108,.124,IRON,'web',axis=(0,0,1))

def spin(x,y,profile,sides,mat,tag,close=False,top=True,angle=pi/6):
    # Profile tuples are (elevation, radius[, offset along the bridge]).
    def loop(p):
        h,r=p[:2]
        d=p[2] if len(p)>2 else 0
        return [(x+cos(angle+j*2*pi/sides)*r,y+d+sin(angle+j*2*pi/sides)*r,h) for j in range(sides)]
    def disc(p,flip=False):
        vs=loop(p)
        uv=[(.5+.454*cos(angle+j*2*pi/sides),.5+.454*sin(angle+j*2*pi/sides)) for j in range(sides)]
        if flip:
            vs.reverse()
            uv.reverse()
        face(vs,mat,tag,uv)
    if close:
        disc(profile[0],True)
    for a,b in zip(profile,profile[1:]):
        upper=loop(b)
        lower=loop(a)
        for i in range(sides):
            j=(i+1)%sides
            if b[1]==0:
                face([lower[i],lower[j],upper[i]],mat,tag,[(0,0),(1,0),(.5,1)])
            else:
                uv=RECT
                if tag in ('gold','iron'):
                    v0=(a[0]-profile[0][0])/(profile[-1][0]-profile[0][0])
                    v1=(b[0]-profile[0][0])/(profile[-1][0]-profile[0][0])
                    uv=rect(i/sides,v0,(i+1)/sides,v1)
                face([lower[i],lower[j],upper[j],upper[i]],mat,tag,uv)
    if profile[-1][1]>0 and top:
        disc(profile[-1])

def tower_mesh(s,t):
    x=3.45*s
    y=8.497*t
    hit=s==1 and t==-1
    # Square courses, two scotias at the base of the shaft, an abacus and sloped cap.
    prof=[(0,.776),(.213,.776),(.258,.697),(.436,.697),(.456,.753),
          (.506,.753),(.551,.635),(.621,.635),(.668,.565),
          (2.409,.481),(2.444,.548),(2.49,.548),(2.506,.506),
          (2.594,.514),(2.713,.701),(2.77,.701),(2.796,.785),
          (2.852,.785),(2.926,.589),(2.933,.471),(2.999,.471)]
    def level(h,d):
        return [(x+p*d/2,y+q*d/2,h) for p,q in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    for (z,d),(h,w) in zip(prof,prof[1:]):
        a,b=level(z,d),level(h,w)
        for i in range(4):
            j=(i+1)%4
            tex=('tower','tower2')[(i+(s==1))%2]
            if hit:
                tex=['smoke','impact','smoke','tower'][i]
            face([a[i],a[j],b[j],b[i]],STONE,tex,rect(0,z/3,1,h/3))
    face(level(*prof[-1]),STONE,'cap')
    # A low bronze shoe remains on the scorched pylon.
    if hit:
        spin(x,y,[(2.997,.191),(3.037,.191),(3.075,.113,.036)],8,IRON,'iron')
    else:
        spin(x,y,[(2.995,.19),(3.052,.19),(3.099,.119),(3.153,.117),
                  (3.221,.181),(3.338,.209),(3.454,.152),(3.6,0)],8,GILT,'gold')

def lamp(s,y,broken):
    x=s*3.857
    # Fluted hexagonal shaft, splayed foot, two rising bracket arms and three lanterns.
    if broken:
        spin(x,y,[(.354,.091),(.418,.091),(.477,.053),(.585,.044),(.681,.038,.136)],6,IRON,'reed')
        return
    spin(x,y,[(.354,.092),(.418,.092),(.46,.057),(.528,.052),(.562,.038),(.899,.034),
              (.929,.065),(.969,.064),(1.011,.032),(1.132,.036)],6,IRON,'reed',top=False)
    for t in SIGNS:
        beam((x,y,.81),(x,y+t*.211,.957),.041,.041,IRON,'iron')
        beam((x,y+t*.2,.935),(x,y+t*.2,1.02),.052,.049,IRON,'iron')
        beam((x,y,.959),(x,y+t*.206,.959),.03,.032,IRON,'iron')
    for off in (-.2,0,.2):
        h=1.114 if off==0 else 1.006
        # The top of the middle light finishes just over a tile above the pier.
        spin(x,y+off,[(h,.056),(h+.163,.081)],6,DARK,'pane',close=True,top=False)
        if off==0:
            # Narrow gilt ferrule and a small pointed knop on the central lantern.
            spin(x,y,[(.933,.068),(.958,.068)],6,GILT,'gold',top=False)
            spin(x,y,[(h+.162,.096),(h+.194,.084),(h+.245,.026)],6,IRON,'roof',top=False)
            spin(x,y,[(h+.245,.026),(h+.303,0)],6,GILT,'gold')
        else:
            spin(x,y+off,[(h+.162,.096),(h+.194,.084),(h+.251,0)],6,IRON,'roof')

def build_meshes():
    def log(text):
        print(text, S.total,I.total,'total',S.total+I.total,flush=True)
    abutments()
    deck()
    log('Deck, railings and quay')
    steelwork()
    log('With arch')
    for s in SIGNS:
        for t in SIGNS:
            tower_mesh(s,t)
    log('With pylons')
    for s in SIGNS:
        for j in range(-2,3):
            lamp(s,j*3.8,s==1 and j==-1)
    log('With candelabra')

def model():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_meshes()
    assert S.total+I.total<=10000
    tex=bake()
    mats=materials(tex)
    root=bpy.data.objects.new(ROOT,None)
    bpy.context.collection.objects.link(root)
    for batch in (S,I):
        batch.finish(root,mats)
    bpy.context.view_layer.update()
    result=bpy.ops.export_scene.gltf(
        filepath=str(TARGET),export_format='GLB',export_yup=True,
        export_keep_originals=False,export_image_format='AUTO',
        export_jpeg_quality=88,export_image_quality=88,
        export_texcoords=True,export_normals=True,export_apply=True,
        export_materials='EXPORT',export_cameras=False,export_lights=False,
        export_animations=False,export_skins=False,export_morph=False,
        export_extras=False,export_vertex_color='NONE')
    assert 'FINISHED' in result
    share_texture()

def share_texture():
    # The exporter can emit a separate texture record for each Image Texture
    # node, even when all use the very same sampler and embedded image.
    # Canonicalize those records, leaving the entire BIN chunk untouched.
    raw=TARGET.read_bytes()
    n=struct.unpack_from('<I',raw,12)[0]
    data=json.loads(raw[20:20+n])
    assert len(data['images'])==1
    assert all(t==data['textures'][0] for t in data['textures'])
    data['textures']=data['textures'][:1]
    data['images'][0]['name']='BridgeGrand_Albedo'
    for mat in data['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
    encoded=json.dumps(data,separators=(',',':')).encode('utf8')
    encoded+=b' '*(-len(encoded)%4)
    binary=raw[20+n:]
    header=struct.pack('<4sIII4s',b'glTF',2,20+len(encoded)+len(binary),len(encoded),b'JSON')
    TARGET.write_bytes(header+encoded+binary)

def inspect_glb():
    raw=TARGET.read_bytes()
    magic,version,length,n,typ=struct.unpack_from('<4sIII4s',raw)
    assert (magic,version,length,typ)==(b'glTF',2,len(raw),b'JSON')
    data=json.loads(raw[20:20+n])
    assert len(data['images'])==1
    im=data['images'][0]
    print('GLB image',im,flush=True)
    assert 'bufferView' in im and 'uri' not in im and im['mimeType']=='image/jpeg'
    view=data['bufferViews'][im['bufferView']]
    offset=28+n+view.get('byteOffset',0)
    jpg=raw[offset:offset+view['byteLength']]
    assert jpg[:2]==b'\xff\xd8'
    # JPEG start of frame, height then width, both big endian.
    pos=2
    while jpg[pos:pos+2] not in [b'\xff\xc0',b'\xff\xc2']:
        assert jpg[pos]==255
        pos+=2+struct.unpack_from('>H',jpg,pos+2)[0]
    wh=struct.unpack_from('>HH',jpg,pos+5)
    print('Embedded JPEG dimensions',wh,'bytes',len(jpg))
    assert wh==(1024,1024)
    assert len(raw)<1500000
    assert {m['name'] for m in data['materials']}==set(MATS)
    ids={data['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]['source'] for m in data['materials']}
    assert ids=={0} and len(data['textures'])==1
    assert not {'animations','cameras','skins'} & data.keys()
    assert len(data['nodes'])==3 and len(data['meshes'])==2
    assert data['scenes'][0]['nodes']==[next(i for i,o in enumerate(data['nodes']) if o['name']==ROOT)]
    assert all(not set(node.keys()) & {'matrix','translation','rotation','scale'} for node in data['nodes'])
    counts={}
    bounds=[]
    for mesh in data['meshes']:
        tris=0
        for p in mesh['primitives']:
            assert p.get('mode',4)==4 and 'TEXCOORD_0' in p['attributes']
            assert 'TEXCOORD_1' not in p['attributes']
            idx=data['accessors'][p['indices']]
            assert idx['count']%3==0
            tris+=idx['count']//3
            a=data['accessors'][p['attributes']['POSITION']]
            bounds.extend((a['min'],a['max']))
        counts[mesh['name']]=tris
    print('Triangle counts from GLB indices',counts,'total',sum(counts.values()))
    print('GLB size',len(raw),'bytes')
    print('glTF bounds in X, Y, Z',[(min(a),max(a)) for a in zip(*bounds)])
    assert sum(counts.values())<=10000
    for axis,(lo,hi) in zip(zip(*bounds),[(-4,4),(-6,3.6),(-9,9)]):
        assert abs(min(axis)-lo)<.0001 and abs(max(axis)-hi)<.0001
    return counts,len(raw),len(jpg)

def write_notes(counts,n,jbytes,checked):
    status=('Verified by importing the GLB into a clean Blender scene. Geometry counts agree with the GLB index accessors.'
            if checked else 'Checked the GLB directly. A fresh import is pending.')
    md=f"""# Paris grand steel arch

{status}

| Object | Parent | Triangles | Materials |
| --- | --- | ---: | --- |
| `{ROOT}` | None | 0 | Empty |
| `{ROOT}_Stone` | `{ROOT}` | {counts[ROOT+'_Stone']:,} | Stone, Paving |
| `{ROOT}_Iron` | `{ROOT}` | {counts[ROOT+'_Iron']:,} | Iron, Dark, Gilt |
| **Total** | | **{sum(counts.values()):,}** | **5 materials** |

- **bridge-grand.glb** weighs {n:,} bytes. All five materials use the same packed 1024 × 1024 base-colour JPEG ({jbytes:,} bytes, quality 88). The image has a bufferView and no URI.
- **Geometry** measures 8.00 × 18.00 tiles in plan. In glTF, X runs from −4 to +4, Y from −6 to +3.60 and Z from −9 to +9. In Blender, X runs from −4 to +4, Y from −9 to +9 and Z from −6 to +3.60. The pivot is the deck centre at (0, 0, 0).
- **Construction** uses one open span of five box ribs. The two outside ribs have projecting flanges and circular spandrel bracing. The wall faces stop at −5.60. Submerged bearing foundations reach −6.00 without introducing a river pier. The road remains level at 0.
- **Wear** includes a scorched pylon with a lost finial, impact scars, one broken three-light lamp and a gap in the +X railing. There is no debris on the road.
- **Texture** was baked procedurally in UV space, including the ashlar, tide marks, moss, road repairs and dark wear. The road and walks have unique UVs. Repeated courses, metal sections and trim reuse atlas areas. Small fittings have extra resolution for legibility. No flat-colour fallback was needed.
- **Preview** uses an orthographic view from +X toward the front at 49° elevation. Its water, street surfaces, camera and soft lighting are excluded from the model.
- **Integration** follows the supplied quay section. No adjacent kit meshes were available for a side-by-side seam check.

## Rebuild

Run both commands in this directory, the second in a fresh process for the re-import check.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_bridge_grand.py
/opt/homebrew/bin/blender -b --factory-startup --python build_bridge_grand.py -- --check
```
"""
    (HERE/'NOTES.md').write_text(md,encoding='utf-8')

def check():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    counts,n,jbytes=inspect_glb()
    bpy.ops.import_scene.gltf(filepath=str(TARGET))
    scene=bpy.context.scene
    bpy.context.view_layer.update()
    names={ob.name for ob in scene.objects}
    assert names=={ROOT,ROOT+'_Stone',ROOT+'_Iron'}
    root=scene.objects[ROOT]
    assert root.type=='EMPTY' and root.parent is None
    triangles=0
    positions=[]
    used=set()
    for ob in scene.objects:
        print('Object',ob.name,'parent',ob.parent.name if ob.parent else None,'type',ob.type)
        assert ob.matrix_world.is_identity
        if ob.type!='MESH':
            continue
        assert ob.parent==root
        mesh=ob.data
        mesh.calc_loop_triangles()
        assert not any(all(abs(mesh.vertices[i].co.z+5.25)<.0001 for i in f.vertices)
                       for f in mesh.loop_triangles), 'Face coincident with the water plane'
        k=len(mesh.loop_triangles)
        materials=[m.name for m in mesh.materials]
        print('  triangles',k,'materials',materials)
        used.update(materials)
        assert k==counts[ob.name]
        triangles+=k
        positions.extend([ob.matrix_world@v.co for v in mesh.vertices])
        assert len(mesh.uv_layers)==1
    limits=[(min(a),max(a)) for a in zip(*positions)]
    print('Fresh-import triangles',triangles,'materials',sorted(used))
    print('Blender bounds in X, Y, Z',limits,'dimensions',[b-a for a,b in limits])
    print('File size',TARGET.stat().st_size,'bytes')
    assert used==set(MATS) and triangles<=10000
    for (a,b),(lo,hi) in zip(limits,[(-4,4),(-9,9),(-6,3.6)]):
        assert abs(a-lo)<.0001 and abs(b-hi)<.0001
    print('All geometry, hierarchy, material and image checks passed.',flush=True)
    write_notes(counts,n,jbytes,True)

# The studio below is constructed only once the glTF exporter has finished.
def linear3(rgb):
    return tuple(((q/255+.055)/1.055)**2.4 for q in rgb)+(1.,)

def flat(label,rgb):
    m=bpy.data.materials.new(label)
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=linear3(rgb)
    bs.inputs['Roughness'].default_value=1.
    bs.inputs['Specular IOR Level'].default_value=.14
    return m

def plane(x0,x1,y0,y1,z,mat):
    mesh=bpy.data.meshes.new('Context')
    mesh.from_pydata([(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)],[],[(0,1,2,3)])
    ob=bpy.data.objects.new('Context',mesh)
    bpy.context.collection.objects.link(ob)
    mesh.materials.append(mat)

def point(ob,coord,target):
    ob.location=coord
    ob.rotation_euler=(Vector(target)-Vector(coord)).to_track_quat('-Z','Y').to_euler()

def preview(width=1560,samples=9):
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.device='CPU'
    sc.cycles.samples=samples
    sc.cycles.max_bounces=2
    sc.cycles.diffuse_bounces=1
    sc.cycles.glossy_bounces=1
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.055
    sc.render.resolution_x=width
    sc.render.resolution_y=round(width*.748)
    sc.render.resolution_percentage=100
    sc.render.film_transparent=False
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.dither_intensity=.6
    sc.view_settings.view_transform='Standard'
    sc.view_settings.look='None'
    sc.view_settings.exposure=-.23
    sc.world=bpy.data.worlds.new('Soft sky')
    sky=sc.world.node_tree.nodes.get('Background')
    sky.inputs['Color'].default_value=(.89,.94,1,1)
    sky.inputs['Strength'].default_value=.95
    def softbox(loc,size,power,tint):
        light=bpy.data.lights.new('Cloud break','AREA')
        light.shape='DISK'
        light.size=size
        light.energy=power
        light.color=tint
        ob=bpy.data.objects.new('Cloud break',light)
        sc.collection.objects.link(ob)
        point(ob,loc,(0,0,0))
    softbox((6,-7,14),9,1830,(1,.924,.798))
    softbox((-7,7,9),10,480,(.88,.94,1))
    softbox((13,1,1),10,1170,(.94,.961,1))
    plane(-80,80,-80,80,-5.25,flat('Seine',(86,100,94)))
    street=flat('Street',(119,117,110))
    cut=flat('Land edge',(124,120,109))
    for side in SIGNS:
        plane(-60,60,*sorted((9*side,60*side)),0,street)
        mesh=bpy.data.meshes.new('Street edge')
        mesh.from_pydata([(-60*side,9*side,-5.6),(60*side,9*side,-5.6),
                          (60*side,9*side,0),(-60*side,9*side,0)],[],[(0,1,2,3)])
        sc.collection.objects.link(bpy.data.objects.new('Street edge',mesh))
        mesh.materials.append(cut)
    cam=bpy.data.cameras.new('Survey')
    eye=bpy.data.objects.new('Survey',cam)
    sc.collection.objects.link(eye)
    cam.type='ORTHO'
    cam.ortho_scale=22.4
    cam.clip_end=200
    target=(0,0,-1.05)
    az=14*pi/180
    el=49*pi/180
    point(eye,Vector(target)+36*Vector((cos(el)*cos(az),-cos(el)*sin(az),sin(el))),target)
    sc.camera=eye
    sc.render.filepath=str(HERE/'preview.png')
    bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    if '--check' in sys.argv:
        check()
    else:
        model()
        write_notes(*inspect_glb(),False)
        preview()
