"""Corner house at the crossing. Run in Blender's factory background session.
All coordinates and paint are made here, in game tile units. No input assets.
"""
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
import math
from math import sin, cos, pi, sqrt, exp, floor
import random, struct, json, sys, subprocess, os
from pathlib import Path
from array import array

HERE = Path(__file__).resolve().parent
GLB = HERE / 'corner-damaged.glb'
NOTES = HERE / 'NOTES.md'
ROOT = 'Paris_CornerDamaged'
PARTS = ('Walls','Roof','Ironwork','Debris')
MATS = ('Stone','Zinc','Iron','Dark','Trim')
C = .37*sqrt(2)
L = 3.1+C
CENTRES = (.25,.75,1.25,L/2,L-1.25,L-.75,L-.25)
OPEN = ((.04,.37),(.50,.75),(.84,1.07),(1.17,1.38),(1.48,1.66))
rng = random.Random(1886)
def clamp(t): return min(1.,max(0.,t))
def smooth(t):
    t=clamp(t)
    return t*t*(3-2*t)
def mul(c,a): return c[0]*a,c[1]*a,c[2]*a
def add(c,a): return c[0]+a,c[1]+a,c[2]+a
def mix(c,d,a):
    b=1-a
    return c[0]*b+d[0]*a,c[1]*b+d[1]*a,c[2]*b+d[2]*a

# Periodic lattice noise, sampled at different scales for stone, soot and water.
def lattice():
    g=random.Random(7039)
    return [[g.random()-.5 for i in range(256)] for j in range(256)]
TABLE=lattice()
def n(x,y):
    i,j=floor(x),floor(y)
    u,v=x-i,y-j
    u=u*u*(3-2*u)
    v=v*v*(3-2*v)
    a,b=TABLE[j&255],TABLE[(j+1)&255]
    i,k=i&255,(i+1)&255
    return (a[i]*(1-u)+a[k]*u)*(1-v)+(b[i]*(1-u)+b[k]*u)*v
def weather(u,v):
    return n(u*5,v*4)*15+n(u*14,v*18)*12+n(u*48,v*51)*8
def edge(u,v):
    return max(0,1-min(u,1-u,v,1-v)*14)
def joint(t):
    return abs((t+.5)%1-.5)
def brick(c,x,y,w,h,strength):
    f=y/h
    t=x/w+floor(f)*.5
    d=min(joint(f),joint(t)*w/h)
    c=add(c,12*TABLE[floor(f)&255][floor(t)&255])
    if d<.043: c=add(c,-strength*(1-d/.043))
    elif f%1<.077: c=add(c,strength*.20)
    return c

# Atlas addresses in pixels, origin at lower left. The entire street elevation
# unfolds into one strip. Other islands reuse hand-painted architectural details.
R={}
def reg(key,x,y,w,h,pad=3):
    R[key]=(x,y,w,h,pad)
def uv(key,u,v):
    x,y,w,h,p=R[key]
    return ((x+p+.5+u*(w-2*p-1))/1024,(y+p+.5+v*(h-2*p-1))/1024)
reg('facade',0,0,1024,496,4)
reg('flat',0,496,416,416)
reg('front',416,496,376,160)
reg('side',416,656,376,160)
for i in range(8): reg('win'+str(i),792+i%4*58,496+i//4*88,58,88)
for i in range(2): reg('shop'+str(i),792+i*116,672,116,112)
reg('board',792,784,232,32)
for i,(key,w) in enumerate([('ashlar',120),('coal',96),('sheet',100),('plank',100)]):
    reg(key,(0,120,216,316)[i],912,w,112)
reg('grille',416,816,216,80)
reg('burnt',632,816,132,80)
reg('chip',764,816,100,80)
reg('stack',864,816,160,80)
reg('teeth',416,896,304,48)
reg('gable',720,896,160,48)
reg('metal',880,896,144,48)
for key,x,w in [('green',416,128),('clay',544,112),('ash',656,120),('plain',776,128),('floor',904,120)]:
    reg(key,x,944,w,80)

def facade(u,v):
    x,z=u*L,v*1.9
    idx=(0 if x<.5 else 1 if x<1 else 2 if x<1.55 else 3 if x<L-1.55 else
         4 if x<L-1 else 5 if x<L-.5 else 6)
    a=x-CENTRES[idx]
    ax=abs(a)
    b=x-L/2
    dirt=n(x*7,z*4)
    grit=n(x*38,z*33)
    drip=n(94*x,4*z)+.62*n(219*x,6*z)+.52*n(31*x,2*z)
    f=0 if z<.454 else 1 if z<.80 else 2 if z<1.13 else 3 if z<1.44 else 4
    low,high=OPEN[f]
    c=mix((213,201,173),(126,121,106),.86*smooth(1-z/.38))
    c=add(c,21*dirt+13*grit+10*n(103*x,108*z)+10*drip)
    if f==0:
        c=brick(c,x,z,.33,.076,70)
        if joint(z/.076)<.045: c=mul(c,.84)
    else:
        c=brick(c,x,z-.45,.264,.113,29)
    # Recessed panels in the pilaster shafts and a band of small frieze blocks.
    pil=min(x,L-x,abs(x-1.55),abs(x-L+1.55))
    if pil<.045:
        if pil>.039: c=mul(c,.64)
        elif pil>.033: c=add(c,6)
        elif pil>.026: c=mul(c,.86)
        elif f>0: c=add(c,4)
    if 1.714<z<1.8:
        t=joint((x-CENTRES[idx])/.08333)
        if t<.38 and 1.731<z<1.783: c=mul(c,.91 if t<.30 else .74)
        if z<1.725: c=mul(c,.64 if z<1.718 else 1.02)
    # Staining below sills and underneath each projecting course.
    shade=.0
    for lip in (.043,.449,.772,1.414,1.80):
        if 0<lip-z<.22:
            dist=lip-z
            shade+=.32*exp(-dist*47)+(.16+.26*drip)*exp(-dist*10)
    if f:
        d=max(ax-.1,low-z,z-high)
        if 0<=d<.034:
            c=add(c,7)
            if d<.006: c=mul(c,.61)
            elif .011<d<.015: c=mul(c,.80)
            elif .022<d<.026: c=mul(c,.70)
            elif d>=.026: shade+=.14
            if ax<.029 and high<z<high+.032:
                c=mul(c,1.02 if ax<.022 else .64)
        if ax<.15 and 0<low-z<.105:
            shade+=(.3+.19*drip)*exp(-(low-z)*17)
        if .10<ax<.14 and low-.017<z<low: c=mul(c,.82)
        # Pairs of folded, louvred shutters. The jamb alongside them is in shade.
        if (idx,f) in ((0,1),(0,3),(1,4),(1,2),(2,3),(4,2),(5,1),(5,3),(6,4),(6,2)):
            if .13<ax<.211 and low<z<high:
                p=(ax-.13)/.081
                q=(z-low)/(high-low)
                c=add((85,88,75),dirt*22+drip*11+grit*17)
                if min(p,1-p)<.07 or min(q,1-q)<.025: c=mul(c,.54)
                elif .16<p<.84 and .08<q<.91 and abs(q-.5)>.04:
                    c=mul(c,.53+.54*((z*77)%1))
                if .16<q<.19 or .81<q<.84: c=mul(c,.5 if p<.37 else .91)
            elif .13<ax<.221 and low-.009<z<high: shade+=.35
        if 0<z-high<.11 and ax<.15:
            shade+=.24*exp(-(z-high)*14)*smooth((.15-ax)*34)
    c=mul(c,1-min(.62,max(0,shade)))
    # Wind-blown lampblack above the windows and on either side of the shell scar.
    grain=.19*dirt+.115*grit+.12*n(x*15,z*11)+.054*drip
    fire=(.84-abs(b+.055*sin(5*z)+.052*z))/.53+grain*2
    burn=.90*smooth(fire)
    h=max(0,z-high)
    flume=smooth((.164+.32*h-abs(a+.17*h))/.132+grain*1.45)
    if z>high-.065:
        burn=max(burn,flume*(.94 if idx in (2,3,4) else .52 if idx in (1,5) else .23))
    blast=sqrt((b*1.03)**2+(z-1.11)**2)
    if blast<.5:
        burn=max(burn,smooth((.44-blast)*5+grain))
        ray=math.atan2(z-1.11,b)
        if .17<blast<.45 and joint(ray*1.91+.24*n(x*35,z*30))<.024: c=mul(c,.46)
    soot=add((41,36,32),grit*21+dirt*18+14*n(x*118,z*99)+drip*11)
    return mix(c,soot,clamp(burn))

# Slopes and the terrasson share a standing-seam pitch, with folded edges,
# oxidised panels, staggered locks and dense scorch near the collapsed truss.
def roofpaint(key,u,v):
    flat=key=='flat'
    if flat:
        x=.38+u*1.62
        y=.38+v*1.62
        a=x
        b=y
        radius=sqrt((x*1.01)**2+(y*1.12)**2)
    else:
        x=2-u*1.92
        y=v*.703
        a,b=x,y
        radius=(x if key=='front' else x+.31)-.095*v+.21
    panel=floor((a+.0001)/.08)
    stain=n(a*32,b*4)
    c=add((121,131,140),18*n(7*a,6*b)+11*n(29*a,27*b)+10*n(a*90,b*82)
          +stain*20+17*TABLE[3][panel&255]+n(a*120,b*3)*9)
    q=(a/.08)%1
    if q<.072 or q>.967: c=mul(c,.47)
    elif q<.136: c=add(c,9)
    elif q<.29: c=mul(c,.84+(q-.136)*.95)
    if joint((b/.566)+.5*(panel%2))<.009: c=mul(c,.68)
    if not flat:
        if y<.045 or abs(y-.47)<.02: c=mul(c,.77)
        t=joint((x-.25)*2)*.5
        if t<.15 and y<.48: c=mul(c,1-.5*smooth((.15-t)*15)*smooth((.48-y)*10))
    else:
        if min(x,y)<.403: c=mul(c,.67)
        for ch in (.5,1.5):
            dist=max(abs(x-ch)-.08,abs(y-1.2)-.05)
            if dist<.18: c=mul(c,1-.48*exp(-max(0,dist)*16))
    s=smooth((1.64-radius)*2.1+.52*n(a*10,b*8)+.29*n(a*39,b*36)+stain*.16)
    if flat: s=max(s,.54*smooth((.32-abs(x-1.48))*3+n(x*8,y*5))*smooth((y-1)*3))
    return mix(c,add(mul(c,.25),n(a*14,b*28)*11),.975*s)

def window(i,u,v):
    # French casements, missing panes, splintered glass and charred woodwork.
    attic=i>=6
    cols=2
    rows=3 if attic else 4
    tx=u*cols
    ty=v*rows
    ix,iy=min(cols-1,int(tx)),min(rows-1,int(ty))
    r=TABLE[i+10][iy*cols+ix]+.5
    fractured=(.08,.38,.58,.77,1.,1.,.19,.83)[i]
    remnant=(r<fractured) or i in (4,5)
    c=add((46,53,57),r*15+n(u*7,v*6)*9+v*9-10)
    if remnant:
        c=add((19,20,20),r*6+n(u*6,v*10)*5)
        if i not in (4,5) and joint(tx)+joint(ty)*.7<.26+sin(tx*33+ty*56)*.065 and r>.17:
            c=add((61,68,69),n(u*19,v*18)*18)
    else:
        if (u+.29*v)%1<.16: c=add(c,9)
    bead=min(joint(tx)/cols,joint(ty)/rows)
    if bead<.027: c=mul(c,.7)
    if bead<.014 or min(u,1-u)<.055 or min(v,1-v)<.041:
        if i not in (4,5) or min(u,1-u,v,1-v)<.05 or (i==4 and abs(u-.5)<.025 and v<.45+n(u*10,v*29)*.2):
            c=add([(105,101,86),(78,78,68),(67,66,60),(59,52,45),(50,44,36),(31,29,25),(106,105,91),(78,69,55)][i],n(u*14,v*17)*19)
    if v>.86: c=mul(c,1-(v-.86)*2.6)
    return c

def shop(i,u,v):
    frame=(49,55,49) if i==0 else (43,35,31)
    c=window(3 if not i else 5,u,v)
    if min(u,1-u)<.067 or abs(u-.5)<.036 or abs(v-.78)<.035 or v<.20 or v>.94:
        c=add(frame,weather(u,v))
        if min(u,1-u)<.022 or .018<abs(u-.5)<.028 or .153<v<.172: c=mul(c,1.54)
        if v<.14 and joint(2*u-.5)<.30: c=mul(c,.60)
    elif v>.77 and joint(u*6)<.062: c=add(frame,20)
    elif i and min(u,1-u)<.23 and v<.24+.12*n(u*31,4): c=(66,64,56)
    return c

def grille(u,v):
    # An opaque wrought-iron panel. Each repeat has two volutes and a lozenge.
    x=(u*4)%1
    y=v
    d=abs(x-.5)
    f=abs(y-.5)
    c=add((78,77,67),n(u*7,v*6)*12-17*f)
    line=min(joint(x),abs(f-.41),abs(f-.33)*1.4)
    circ=abs(sqrt(((d-.267)*.83)**2+(f-.148)**2)-.125)
    diamond=abs(d*.75+f-.268)
    if line<.036 or diamond<.031 or circ<.032 or d<.032 or d*d+f*f<.008:
        c=add((29,35,32),n(u*40,v*8)*11+3)
    if f>.45: c=(28,32,29)
    return c

def sample(key,u,v):
    if key=='facade': return facade(u,v)
    if key in ('flat','front','side'): return roofpaint(key,u,v)
    if key.startswith('win'): return window(int(key[-1]),u,v)
    if key.startswith('shop'): return shop(int(key[-1]),u,v)
    if key=='grille': return grille(u,v)
    e=edge(u,v)
    k=weather(u,v)
    streak=n(u*34,v*3)
    if key=='ashlar': return add((203,193,169),k+streak*15-e*20)
    if key=='chip': return add((142,131,110),k*2+streak*12-e*40)
    if key=='coal': return add((24,23,22),k*.66)
    if key=='sheet': return add((100,111,117),k+streak*14-e*22)
    if key=='plank' or key=='burnt':
        w=n(u*3,v*22)+.65*n(u*7,v*64)
        c=(126,112,92) if key=='plank' else (55,43,33)
        return add(c,k*.8+w*29-11*e)
    if key=='board':
        c=add((52,64,57),k)
        if .05<v<.14 or .84<v<.94 or min(u,1-u)<.022: c=add(c,38)
        return mul(c,1-.55*e)
    if key=='teeth':
        t=joint(u*12)
        c=add((199,190,166),k+streak*16)
        if .21<v<.81:
            if t>.315: c=mul(c,.47)
            elif t>.23: c=mul(c,.78)
        if v<.15 or .76<v<.83: c=mul(c,.66)
        return c
    if key=='gable':
        d=min(v,.94-abs(u-.5)*1.86-v)
        c=add((190,181,158),k)
        if .08<d<.18: c=mul(c,.51)
        elif d>.18: c=mul(c,.79)
        return c
    if key=='green': return add((65,75,68),k+12*streak-16*e)
    if key=='metal': return add((39,45,42),k*.65-5*e)
    if key=='stack':
        c=brick((180,163,136),u,v,.38,.187,42)
        return add(c,k+streak*25-81*v**4-24*e)
    if key=='clay': return add((85,58,44),k+streak*12-32*v**3-7*e)
    if key=='ash': return add((67,61,53),k*1.9-18*e)
    if key=='plain': return add(brick((186,179,160),u,v,.25,.105,18),k-30*(1-v)**4+streak*10)
    if key=='floor':
        c=add((56,48,40),k+n(u*32,v*5)*19)
        if joint(u*14)<.074: c=mul(c,.38)
        return mul(c,1-.44*e)
    raise KeyError(key)

def paint():
    # Store the sRGB artwork in Blender's byte-backed image interface.
    lut=[x/255 for x in range(256)]
    buf=array('f',[1.0])*(1024*1024*4)
    for key,(x,y,w,h,p) in R.items():
        for row in range(h):
            v=clamp((row-p)/(h-2*p-1))
            k=((y+row)*1024+x)*4
            for col in range(w):
                u=clamp((col-p)/(w-2*p-1))
                r,g,b=sample(key,u,v)
                buf[k]=lut[min(224,max(10,int(r)))]
                buf[k+1]=lut[min(218,max(10,int(g)))]
                buf[k+2]=lut[min(205,max(10,int(b)))]
                k+=4
    im=bpy.data.images.new('Lutetia',1024,1024,alpha=False,float_buffer=False)
    im.pixels.foreach_set(buf)
    im.update()
    tmp=HERE/'.corner-paint.jpg'
    im.file_format='JPEG'
    im.filepath_raw=str(tmp)
    im.save(quality=88)
    bpy.data.images.remove(im)
    im=bpy.data.images.load(str(tmp))
    im.name='Limestone and smoke'
    im.pack()
    tmp.unlink()
    return im

def materials(im):
    for name in MATS:
        mat=bpy.data.materials.new(name)
        mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value=.91
        bs.inputs['Metallic'].default_value=0
        tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tex.image=im
        tex.location=(-400,320)
        mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])

# Mesh helpers. All UV discontinuities are loop data, with positions shared.
V=Vector
Z=V((0,0,1))
Q=((0,0),(1,0),(1,1),(0,1))
class Mesh:
    def __init__(self,name):
        self.name=name
        self.points=[]
        self.index={}
        self.faces=[]
        self.mats=[]
        self.uvs=[]
        self.used=[]
    def vert(self,p):
        # Loose fragments stop inside the paving strip even after random rotation.
        if self.name=='Debris':
            p=(max(-.998,min(.998,p[0])),max(-.998,min(.998,p[1])),p[2])
        k=tuple(round(x,7) for x in p)
        if k not in self.index:
            self.index[k]=len(self.points)
            self.points.append(k)
        return self.index[k]
    def face(self,points,mat,key,st=None,out=None):
        p=[V(x) for x in points]
        assert len(p)>=3
        if st is None:
            st=Q if len(p)==4 else ((0,0),(1,0),(.5,1)) if len(p)==3 else auto_uv(p)
        tc=[uv(key,*s) for s in st]
        if out is not None:
            normal=sum(((p[j]-p[0]).cross(p[j+1]-p[0]) for j in range(1,len(p)-1)), V((0,0,0)))
            if normal.dot(V(out))<0:
                p.reverse()
                tc.reverse()
        ids=[self.vert(pt) for pt in p]
        assert len(ids)==len(tc) and len(set(ids))==len(ids),(points,mat,key)
        if mat not in self.used: self.used.append(mat)
        self.faces.append(ids)
        self.mats.append(self.used.index(mat))
        self.uvs.extend(tc)
    def finish(self,root):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.points,[],self.faces)
        for key in self.used: me.materials.append(bpy.data.materials[key])
        for i,f in enumerate(me.polygons): f.material_index=self.mats[i]
        data=me.uv_layers.new(name='Atlas').data
        for loop,t in zip(data,self.uvs): loop.uv=t
        me.update()
        me.calc_loop_triangles()
        print(self.name,len(me.loop_triangles),'triangles')
        ob=bpy.data.objects.new(self.name,me)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent=root
        return ob

def auto_uv(pts):
    axes=sorted(range(3),key=lambda k:max(p[k] for p in pts)-min(p[k] for p in pts),reverse=True)
    a,b=axes[:2]
    def scale(i):
        lo=min(p[i] for p in pts)
        return [(p[i]-lo)/max(1.e-8,max(q[i] for q in pts)-lo) for p in pts]
    return list(zip(scale(a),scale(b)))

def beam(m,a,b,w,h,mat,key,ends=True,skew=0):
    a,b=V(a),V(b)
    t=(b-a).normalized()
    s=Z.cross(t)
    if s.length<.001: s=V((0,1,0))
    s.normalize()
    top=t.cross(s).normalized()
    offsets=[s*(i*w/2)+top*(j*h/2) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    l=[a+q for q in offsets]
    r=[b+q+t*skew*mul for q,mul in zip(offsets,(0,-.25,.9,-.8))]
    for i in range(4):
        k=(i+1)%4
        m.face([l[i],r[i],r[k],l[k]],mat,key,out=offsets[i]+offsets[k])
    if ends:
        m.face(l,mat,key,out=-t)
        m.face(r,mat,'chip' if skew else key,out=t)
W,H,I,D=[Mesh(k) for k in PARTS]

# Local coordinates s (along street), z (height), p (projection from the wall).
class Elevation:
    def __init__(self,corner,tan,length,start,ids):
        self.base=V((*corner,0))
        self.t=V((*tan,0))
        self.normal=self.t.cross(Z)
        self.length=length
        self.start=start
        self.ids=ids
    def pt(self,s,z,p=0):
        return self.base+s*self.t+z*Z+p*self.normal
    def at(self,s,z,p=0):
        if s==0 and self.start>0: s-=(sqrt(2)-1)*p
        if s==self.length and self.start<2: s+=(sqrt(2)-1)*p
        return self.pt(s,z,p)
    def mapping(self,s,z):
        return clamp((self.start+s)/L),clamp(z/1.9)
    def wall(self,l,r,b,h,p=0):
        if r-l<1e-6 or h-b<1e-6: return
        a=[(l,b),(r,b),(r,h),(l,h)]
        W.face([self.pt(x,z,p) for x,z in a],'Stone','facade',[self.mapping(x,z) for x,z in a])
    def quad(self,m,a,b,c,d,mat,key,normal=None):
        m.face([self.pt(*q) for q in (a,b,c,d)],mat,key,out=normal)
    def profile(self,m,l,r,path,mat,key,cap=False,miter=True):
        # Sections run from bottom to top, coordinates are (height, projection).
        pt=self.at if miter else self.pt
        left=[pt(l,z,p) for z,p in path]
        right=[pt(r,z,p) for z,p in path]
        for j in range(len(path)-1):
            k=key[j] if isinstance(key,list) else key
            st=None
            if k=='facade':
                z0,z1=path[j][0],path[j+1][0]
                if abs(z1-z0)<.005: z0-=.008
                st=[self.mapping(l,z0),self.mapping(r,z0),self.mapping(r,z1),self.mapping(l,z1)]
            m.face([left[j],right[j],right[j+1],left[j+1]],mat,k,st)
        if cap:
            k=key[0] if isinstance(key,list) else key
            if k=='facade': k='chip'
            if not miter or l>0: m.face(left,mat,k,out=-self.t)
            if not miter or r<self.length: m.face(right,mat,k,out=self.t)
    def opening(self,s,j,bay):
        z,h=OPEN[j]
        wide=.10 if j else .184
        l,r=s-wide,s+wide
        pts=[(l,z),(r,z),(r,h),(l,h)]
        dep=-.03 if j else -.042
        # A deep stone reveal on all four edges, darkened at the burnt end.
        key='ash' if bay==3 else 'chip' if bay in (2,4) else 'ashlar'
        for i,(x,y) in enumerate(pts):
            a,b=pts[(i+1)%4]
            self.quad(W,(x,y,0),(a,b,0),(a,b,dep),(x,y,dep),'Stone',key)
        choices=((0,1,0,1),(2,0,2,2),(4,3,4,5),(5,5,5,5),(4,5,3,3),(1,3,0,1),(0,1,2,0))
        glass='win'+str(choices[bay][j-1]) if j else 'shop'+str(int(bay in (2,3,4)))
        W.face([self.pt(x,y,dep) for x,y in pts],'Dark',glass)
        if j in (1,3):
            self.profile(W,s-.138,s+.138,[(z-.018,0),(z-.015,.026),(z,.026),(z,0)],'Stone',key,True,False)
        if j==2:
            # Low pediment with an inset tympanum on the piano nobile.
            a,b=s-.149,s+.149
            y=h+.013
            self.profile(W,a,b,[(h,0),(h,.028),(y,.028),(y,0)],'Stone',key,True,False)
            ridge=(s,1.125)
            points=[(a,y),(b,y),ridge]
            W.face([self.pt(x,z,.022) for x,z in points],'Stone','gable' if bay not in (2,4) else 'chip')
            for a1,a2 in ((points[1],ridge),(ridge,points[0])):
                self.quad(W,(*a1,.022),(*a2,.022),(*a2,0),(*a1,0),'Stone',key)
        if not j:
            self.profile(W,s-.211,s+.211,[(h,0),(h,.012),(.432,.012),(.432,0)],'Trim',
                         ['burnt','board' if bay not in (2,3,4) else 'burnt','green'],True,False)
            for x in (l+.009,r-.009):
                self.quad(I,(x-.009,z,-.006),(x+.009,z,-.006),(x+.009,h,-.006),(x-.009,h,-.006),'Iron','metal')
        # A few of the unsafe lights have been nailed shut.
        if (bay,j) in ((1,1),(5,2),(6,0),(0,0),(2,3),(4,1)):
            for k in range(3 if j else 4):
                mid=z+.055+k*(.066 if j else .07)
                slope=rng.uniform(-.045,.049)
                if k==1: slope=-.039
                a,b=l-.018+rng.uniform(-.012,.012),r+.022+rng.uniform(-.01,.014)
                ht=.032 if j else .046
                p=.007+.003*k
                self.quad(W,(a,mid-slope,p),(b,mid+slope,p),(b,mid+slope+ht,p),(a,mid-slope+ht,p),
                          'Trim','plank' if bay!=2 else 'burnt')
    def build(self):
        prev=0
        for j,(lo,hi) in enumerate(OPEN):
            if self.start==1.55 and j in (2,3):
                if j==2: breach(self,prev,1.38)
                prev=1.38
                continue
            self.wall(0,self.length,prev,lo)
            prev=hi
            s0=0
            width=.1 if j else .184
            for bay in self.ids:
                s=CENTRES[bay]-self.start
                self.wall(s0,s-width,lo,hi)
                self.opening(s,j,bay)
                s0=s+width
            self.wall(s0,self.length,lo,hi)
        self.wall(0,self.length,prev,1.90)
        self.profile(W,0,self.length,[(0,.014),(.04,.014),(.04,0)],'Stone','facade')
        self.profile(W,0,self.length,[(.44,0),(.444,.03),(.47,.03),(.47,0)],'Stone','facade')
        # The two end pilasters are precisely .04 wide.
        if len(self.ids)>1:
            x=0 if self.start==0 else self.length-.04
            self.wall(x,x+.04,.47,1.80,.009)
            for a in ((x+.04,) if x==0 else (x,)):
                self.quad(W,(a,.47,0),(a,.47,.009),(a,1.8,.009),(a,1.8,0),'Stone','chip',
                          self.t if a>x else -self.t)
            self.quad(W,(x,1.8,0),(x,1.8,.009),(x+.04,1.8,.009),(x+.04,1.8,0),'Stone','chip',Z)
        corn=[(1.8,0),(1.805,.025),(1.841,.033),(1.854,.059),(1.867,.059),(1.883,.08),(1.9,.08),(1.9,0)]
        spans=[(0,self.length)] if len(self.ids)>1 else [(0,.107),(.379,C)]
        for a,b in spans:
            # Split the dentil course at the burnt end to keep the stone sooted.
            if len(self.ids)>1:
                self.profile(W,a,b,corn,'Stone','facade',False)
                for j in self.ids:
                    x=CENTRES[j]-self.start
                    if j in (2,4): continue
                    self.quad(W,(x-.25,1.805,.0255),(x+.25,1.805,.0255),(x+.25,1.841,.0335),(x-.25,1.841,.0335),'Stone','teeth')
            else:
                self.profile(W,a,b,corn,'Stone','ash',True)
        for z in (.8,1.44):
            slab=[(z-.03,0),(z-.03,.07),(z,.07),(z,0)]
            pieces=[(0,self.length)] if len(self.ids)>1 or z<1 else [(0,.211),(.33,C)]
            for a,b in pieces:
                self.profile(W,a,b,slab,'Stone','facade',len(pieces)>1)
            for i in self.ids:
                s=CENTRES[i]-self.start
                k='ashlar' if i not in (2,3,4) else 'chip' if i!=3 else 'ash'
                for x in (s-.148,s+.148):
                    self.profile(W,x-.016,x+.016,[(z-.099,0),(z-.082,.023),(z-.046,.053),(z-.03,.053),(z-.03,0)],
                                 'Stone',k,True,False)
            railing(self,z)

def breach(e,lo,hi):
    # The blast joins two gutted windows. A spalled stone perimeter steps down
    # to exposed voussoirs, a secondary burnt reveal and a deep, closed cavity.
    shape=[(-.100,.84),(-.031,.84),(.071,.832),(.10,.84),(.10,.943),(.157,.951),
           (.149,.996),(.203,1.024),(.186,1.079),(.225,1.127),(.177,1.14),
           (.19,1.213),(.13,1.214),(.134,1.26),(.1,1.28),(.1,1.367),
           (.048,1.369),(-.025,1.355),(-.103,1.372),(-.104,1.277),
           (-.151,1.266),(-.14,1.225),(-.204,1.208),(-.188,1.16),
           (-.216,1.119),(-.165,1.085),(-.196,1.03),(-.137,1.014),
           (-.149,.982),(-.102,.959)]
    outer=[]; rim=[]; inner=[]
    for i,(x,z) in enumerate(shape):
        bevel=rng.uniform(.012,.036) if .944<z<1.29 else .004
        dx=x+math.copysign(bevel,x)
        dz=z+(z-1.11)*bevel*1.1
        outer.append((C/2+dx,dz,0))
        rim.append((C/2+x,z,rng.uniform(-.037,-.009)))
        inner.append((C/2+x*.91,1.11+(z-1.11)*.94,-.132))
    # Tessellate a flat rim including its rectangular outer wall boundary.
    frame=[(0,lo,0),(C,lo,0),(C,hi,0),(0,hi,0)]
    loops=[[V(p) for p in frame],[V(p) for p in reversed(outer)]]
    pts=loops[0]+loops[1]
    for tri in tessellate_polygon(loops):
        ps=[pts[j] if isinstance(j,int) else j for j in tri]
        W.face([e.pt(*p) for p in ps],'Stone','facade',[e.mapping(p.x,p.y) for p in ps],e.normal)
    for i in range(len(rim)):
        j=(i+1)%len(rim)
        k=rng.choice(('chip','chip','ashlar','ash')) if .944<rim[i][1]<1.30 else 'ash'
        for a,b,key in ((outer,rim,k),(rim,inner,'ash' if i%4 else 'chip')):
            e.quad(W,a[i],a[j],b[j],b[i],'Stone',key)
    W.face([e.pt(*q) for q in inner],'Dark','coal',auto_uv(inner),e.normal)
    for a,b in (((-.1,.91),(.113,.991)),((-.137,1.24),(.097,1.315))):
        beam(W,e.pt(C/2+a[0],a[1],-.098),e.pt(C/2+b[0],b[1],-.091),.017,.021,'Trim','burnt',False)

def railing(e,z):
    # An opaque front, back, cap and foot. The surviving top tube is folded
    # down across the missing slab, with a separate torn stump.
    if e.start==1.55 and z>1:
        paths=[[(0,0,0),(.112,-.003,.002),(.214,-.062,.006),(.286,-.209,.007)],
               [(.351,-.028,.007),(C,0,0)]]
    else:
        paths=[[(0,0,0),(e.length,0,0)]]
    def ring(x,d,t):
        return [e.at(x,z+d+h,p+t) for h,p in ((0,.07),(.08,.07),(.08,.073),(.09,.073),(.09,.062),(.08,.064),(0,.064))]
    for path in paths:
        for a,b in zip(path,path[1:]):
            ra,rb=ring(*a),ring(*b)
            for j,k in ((0,1),(1,2),(2,3),(3,4),(4,5),(5,6),(6,0)):
                if j in (0,5) and b[0]-a[0]>.6:
                    for h in range(3):
                        u=h/3; v=(h+1)/3
                        I.face([ra[j].lerp(rb[j],u),ra[j].lerp(rb[j],v),ra[k].lerp(rb[k],v),ra[k].lerp(rb[k],u)],'Iron','grille')
                else:
                    I.face([ra[j],rb[j],rb[k],ra[k]],'Iron','grille' if j in (0,5) else 'metal')
        if len(paths)>1:
            end=path[0] if path[0][0] else path[-1]
            I.face(ring(*end),'Iron','metal',out=-e.t if path[0]==end else e.t)

def awning(e):
    # Narrow bare iron ribs, with just two torn pieces of fabric left.
    for j in range(5):
        x=.039+j*(C-.078)/4
        beam(I,e.pt(x,.365,.002),e.pt(x,.281,.128),.007,.007,'Iron','metal',False)
    beam(I,e.pt(.038,.281,.128),e.pt(C-.038,.281,.128),.008,.009,'Iron','metal')
    for q in [(.038,.141,.09),(.374,.489,.46)]:
        l,r,m=q
        I.face([e.pt(l,.365,.003),e.pt(m,.276,.13),e.pt(r,.365,.003)],'Trim','burnt',out=Z)
    for a,b in [((.094,.04),(.11,.209)),((.397,.04),(.40,.30)),((.049,.285),(.474,.263))]:
        beam(I,e.pt(*a,-.016),e.pt(*b,-.016),.011,.014,'Iron','metal',False)

front=Elevation((-1,-.92),(1,0),1.55,0,[0,1,2])
corner=Elevation((.55,-.92),(sqrt(.5),sqrt(.5)),C,1.55,[3])
side=Elevation((.92,-.55),(0,1),1.55,1.55+C,[4,5,6])

# The roof is modelled in the pair of positive depths (from east, from south).
def roofpt(u,v,h):
    return V((1-u,v-1,h))
def M(d):
    if d<=.20: return 1.9+(d-.08)*.46/.12
    return min(2.5,2.36+(d-.20)*.14/.18)

def party():
    # An uninterrupted wall plane and a folded coping within the lot.
    for flip in (False,True):
        def pt(d,z,t=0):
            return roofpt(d,2-t,z) if flip else roofpt(2-t,d,z)
        out=V((0,1,0)) if flip else V((-1,0,0))
        path=[(.066,0),(2,0),(2,2.50),(.38,2.50),(.20,2.36),(.08,1.90),
              (0,1.90),(0,1.883),(.021,1.867),(.021,1.854),(.047,1.841),(.055,1.805),(.071,1.80),
              (.071,1.44),(.01,1.44),(.01,1.41),(.071,1.41),(.071,.80),(.01,.80),(.01,.77),(.071,.77),
              (.071,.47),(.05,.47),(.05,.444),(.08,.44),(.08,.04),(.066,.04)]
        # The .009 pilaster return already covers a vertical sliver at the seam.
        W.face([pt(d,z) for d,z in path],'Stone','plain',[(d/2,z/2.5) for d,z in path],out)
        # Coping is flush with the top, bounded by the prescribed profile.
        W.face([pt(.38,2.5),pt(2,2.5),pt(1.978,2.5,.022),pt(.38,2.5,.022)],'Stone','chip',out=Z)
    W.face([front.at(0,0,.014),front.at(1.55,0,.014),side.at(0,0,.014),
            side.at(1.55,0,.014),(-1,1,0)],'Stone','plain',out=-Z)

def roof_shell():
    # A continuous broken line runs up one slope, around the cavity, and
    # down the other. Every torn edge has a return to the attic deck.
    south=[(1.005,.08),(.982,.118),(1.046,.125),(1.058,.162),(.987,.177),
           (1.021,.20),(1.014,.244),(1.117,.261),(1.078,.314),(1.132,.38)]
    east=[(.615,.08),(.603,.11),(.644,.13),(.61,.156),(.636,.178),
          (.611,.20),(.671,.279),(.625,.294),(.673,.326),(.638,.38)]
    torn=[(1.076,.461),(1.093,.543),(.994,.523),(1.018,.657),(.936,.699),(.969,.80),
          (.826,.782),(.742,.954),(.666,.896),(.551,.954),(.554,.843),(.463,.87),(.491,.726),(.404,.757)]
    trace=[]
    for flip,line,name in ((False,south,'front'),(True,east,'side')):
        def pt(x,d,z): return roofpt(d,x,z) if flip else roofpt(x,d,z)
        def coord(x,d):
            return ((2-x)/1.92, ((d-.08)/.12*.475 if d<=.20 else .475+(d-.20)/.18*.228)/.703)
        for j,((a,d),(b,h)) in enumerate(zip(line,line[1:])):
            H.face([pt(x,y,M(y)) for x,y in ((2,d),(a,d),(b,h),(2,h))],'Zinc',name,
                   [coord(x,y) for x,y in ((2,d),(a,d),(b,h),(2,h))],Z)
        # Two exposed facets of a zinc roll break the slope.
        end=line[5][0]
        band=[(.1969,2.3481),(.190,2.363),(.20,2.370),(.214, M(.214))]
        for (d,z),(h,k) in zip(band,band[1:]):
            H.face([pt(2,d,z),pt(end,d,z),pt(end,h,k),pt(2,h,k)],'Zinc','sheet',
                   out=(1,0,1) if flip else (0,-1,1))
        H.face([pt(end,d,z) for d,z in band],'Zinc','coal',out=(0,-1,0) if flip else (1,0,0))
    trace=[(u,v,M(v)) for u,v in south]+[(u,v,2.50) for u,v in torn]+[(u,v,M(u)) for v,u in reversed(east)]
    top=[(1.978,.38),south[-1]]+torn+[(.38,east[-1][0]),(.38,1.978),(1.978,1.978)]
    H.face([roofpt(u,v,2.5) for u,v in top],'Zinc','flat',[((u-.38)/1.62,(v-.38)/1.62) for u,v in top],Z)
    deck=[roofpt(u,v,min(1.945,z)) for u,v,z in trace]
    for i,((u,v,z),(a,b,h)) in enumerate(zip(trace,trace[1:])):
        p,q=roofpt(u,v,z),roofpt(a,b,h)
        r,t=deck[i],deck[i+1]
        nrm=(q-p).cross(Z)
        # In XY the torn rim traverses from south to east, looking into the crater.

        midp,midq=roofpt(u,v,max(r.z,z-.035)),roofpt(a,b,max(t.z,h-.035))
        def lining(l,m,j,k,mat,key):
            pts=[l,m]
            if (j-m).length>1e-5: pts.append(j)
            if (k-l).length>1e-5: pts.append(k)
            if len(pts)>2: H.face(pts,mat,key,out=nrm)
        lining(p,q,midq,midp,'Zinc','ash' if i%3 else 'sheet')
        lining(midp,midq,t,r,'Dark','coal' if i%4 else 'burnt')
    # Deck with a raised charred kerb on the lost corner.
    border=[roofpt(.08,.45,1.945),roofpt(.45,.08,1.945)]
    loop=deck+border
    H.face(loop,'Trim','floor',[(clamp((1-p.x)/1.15),clamp(p.y+1)) for p in loop],Z)
    ring=[deck[-1]]+border+[deck[0]]
    for a,b in zip(ring,ring[1:]):
        pts=[a,b]
        if b.z>1.91: pts.append(V((b.x,b.y,1.90)))
        if a.z>1.91: pts.append(V((a.x,a.y,1.90)))
        H.face(pts,'Stone','ash',out=(1,-1,0))

def dormer(e,s,dark=False):
    # Each cheek reaches into the steep roof. A slight batter to the cast
    # surround lets the sill clear the slope even at z=2.00.
    def point(x,z,t=0):
        return e.pt(s+x,z,-.016-.084*(z-2)-t)
    def quad(a,b,c,d,key,mat='Stone',out=None):
        H.face([point(*i) for i in (a,b,c,d)],mat,key,out=out)
    st='chip' if dark else 'ashlar'
    for sign in (-1,1):
        x=.05*sign
        a=.078*sign
        quad((a,1.985),(x,1.985),(x,2.244),(a,2.244),st,out=e.normal)
        quad((x,2),(x,2,.009),(x,2.24,.009),(x,2.24),st,out=-sign*e.t)
        quad((a,1.985),(a,1.985,.012),(a,2.25,.082),(a,2.25),'sheet','Zinc',sign*e.t)
    quad((-.05,2,.009),(.05,2,.009),(.05,2.24,.009),(-.05,2.24,.009),'win7' if dark else 'win6','Dark')
    quad((-.091,1.979,-.012),(.091,1.979,-.012),(.091,2,-.012),(-.091,2,-.012),st)
    quad((-.091,2,-.012),(.091,2,-.012),(.091,2,.018),(-.091,2,.018),st,out=Z)
    for x in (-.091,.091):
        quad((x,1.979,-.012),(x,2,-.012),(x,2,.015),(x,1.979,.015),st,out=e.t*x)
    quad((-.096,2.24,-.015),(.096,2.24,-.015),(.096,2.255,-.015),(-.096,2.255,-.015),st)
    quad((-.096,2.24,-.015),(.096,2.24,-.015),(.096,2.24,.08),(-.096,2.24,.08),'ash','Zinc',-Z)
    g=[(-.099,2.255),(0,2.326),(.099,2.255)]
    H.face([point(*a,-.015) for a in g],'Stone','gable',[(0,0),(.5,1),(1,0)],e.normal)
    for (x,z),(u,v) in zip(g,g[1:]):
        quad((x,z,-.022),(u,v,-.022),(u,v,.088),(x,z,.088),'sheet','Zinc',Z)
        quad((x,z-.009,-.022),(u,v-.009,-.022),(u,v,-.022),(x,z,-.022),'sheet','Zinc',e.normal)

def stack(x):
    # Slab, flashing, masonry and a two-step cap with three hollow-looking pots.
    def rect(w,d,h):
        return [V((x+i*w/2,.2+j*d/2,h)) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    shapes=[(.213,.146,2.50),(.16,.10,2.525),(.16,.10,2.69),(.18,.12,2.695),(.18,.12,2.72)]
    for a,b,k in zip(shapes,shapes[1:],('sheet','stack','chip','ashlar')):
        r,t=rect(*a),rect(*b)
        for i in range(4):
            j=(i+1)%4
            H.face([r[i],r[j],t[j],t[i]],'Zinc' if k=='sheet' else 'Stone',k)
    H.face(rect(*shapes[-1]),'Stone','chip')
    for dx in (-.053,0,.053):
        rings=[]
        for z,r in ((2.72,.018),(2.782,.017),(2.784,.022),(2.80,.022)):
            rings.append([V((x+dx+r*cos(i*pi/3),.2+r*sin(i*pi/3),z)) for i in range(6)])
        for low,hi in zip(rings,rings[1:]):
            for i in range(6):
                j=(i+1)%6
                H.face([low[i],low[j],hi[j],hi[i]],'Trim','clay')
        H.face(rings[-1],'Dark','coal')

def trusses():
    # Birdsmouth ends, broken spars, tie beams and a fallen purlin.
    poles=[
        ((.908,.107,1.931),(.95,.229,2.412),.031),
        ((.779,.109,1.927),(.803,.192,2.24),.027),
        ((.606,.103,1.927),(.626,.154,2.094),.028),
        ((.469,.096,1.927),(.478,.189,2.285),.034),
        ((.117,.526,1.926),(.206,.56,2.33),.028),
        ((.257,.308,1.927),(.366,.442,2.22),.032),
        ((.985,.453,1.92),(.986,.449,2.52),.037),
        ((.784,.803,1.925),(.782,.806,2.536),.04),
        ((.504,.787,1.926),(.509,.783,2.419),.029),
        ((.456,.233,1.933),(.799,.81,2.419),.026),
        ((.975,.368,2.396),(.516,.782,2.394),.036),
        ((.128,.515,1.938),(.553,.836,2.373),.024),
        ((.92,.155,2.26),(.749,.174,2.228),.024),
        ((.701,.8,1.951),(.548,.172,1.986),.035),
        ((.96,.356,1.948),(.368,.427,1.981),.03)]
    for a,b,w in poles:
        beam(H,roofpt(*a),roofpt(*b),w,w*1.25,'Trim','burnt',True,.026)
    for a,b in [((.82,.694,2.496),(.762,.376,2.287)),((.565,.884,2.498),(.398,.72,2.279)),
                ((1.056,.4,2.49),(.942,.241,2.31))]:
        # Torn standing seams with a folded sheet still clinging to the roof.
        p,q=roofpt(*a),roofpt(*b)
        w=V((.082,-.028,.02))
        H.face([p-w,q-w*.7,q,p],'Zinc','sheet',out=Z)
        H.face([p,q,q+w*.74-Z*.062,p+w*.4],'Zinc','sheet',out=Z)

def build_structure():
    for e in (front,corner,side): e.build()
    awning(corner)
    party()
    roof_shell()
    for s in (.25,.75): dormer(front,s)
    for s in (.30,.80,1.30): dormer(side,s,s==.3)
    for x in (-.5,.5): stack(x)
    trusses()

def chip(m,base,axis,depth,w,h,d,key):
    # A block knocked out of square. The base is bedded in the pile.
    x,y=axis*w*.5,depth*d*.5
    b=[base+x*i+y*j for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    top=[base+(a-base)*rng.uniform(.65,1.07)+Z*rng.uniform(h*.62,h) for a in b]
    m.face(top,'Stone',key,out=Z)
    for j in range(4):
        i=(j+1)%4
        m.face([b[j],b[i],top[i],top[j]],'Stone',key,out=(b[j]+b[i])*.5-base)

def debris():
    for e in (front,side,corner):
        bevel=e==corner
        number=10 if not bevel else 8
        sections=[]
        for k in range(number+1):
            fraction=k/number
            s=.012+(e.length-.024)*fraction
            extent=(fraction if e==front else 1-fraction)
            height=(.04+.052*extent)*rng.uniform(.48,1.06)
            far=rng.uniform(.056,.0795)
            if bevel:
                far=.103+.202*sin(fraction*pi)*rng.uniform(.71,1.05)
                height=.086+.054*rng.random()
            if k in (0,number) and not bevel: height=.008
            sections.append([e.pt(s,0,.004),e.pt(s,height,far*rng.uniform(.33,.65)),e.pt(s,0,far)])
        for a,b in zip(sections,sections[1:]):
            for j in range(2):
                D.face([a[j],b[j],b[j+1],a[j+1]],'Stone',rng.choice(('ash','chip','ash')),out=Z)
        D.face(sections[0],'Stone','ash',out=-e.t)
        D.face(sections[-1],'Stone','ash',out=e.t)
        for k in range(14 if bevel else 10):
            s=e.length*rng.uniform(.12,.88)
            theta=rng.uniform(-.21,.21)
            ax=cos(theta)*e.t+sin(theta)*e.normal
            deep=-sin(theta)*e.t+cos(theta)*e.normal
            if bevel:
                s=rng.uniform(.098,C-.098)
                p=rng.uniform(.079,.151)
                w,d=rng.uniform(.041,.14),rng.uniform(.038,.086)
                h=rng.uniform(.058,.143)
            else:
                p=rng.uniform(.039,.046)
                w,d=rng.uniform(.047,.129),rng.uniform(.027,.041)
                h=rng.uniform(.036,.104)
            chip(D,e.pt(s,.003 if k%3 else .034,p),ax,deep,w,h,d,rng.choice(('chip','chip','ashlar','ash')))
        for j in range(2):
            mid=(.57 if j else 1.27) if e==front else (.963 if j else .238) if e==side else .25
            a,b=mid-.171,mid+.178
            low,hi=(.031,.114) if j else (.105,.024)
            p=.143 if bevel else .04
            beam(D,e.pt(a,low,p-.019),e.pt(b,hi,p+.019),.026,.032,'Trim','burnt' if j==0 else 'plank',True,.017)
            # Folded strips of roofing between the broken blocks.
            mid=mid+.08 if not bevel or not j else .135
            p=.172 if bevel else .047
            for l,r,z0,z1 in ((-.089,-.013,.018,.105),(-.013,.054,.105,.042)):
                D.face([e.pt(mid+l,z0,p-.026),e.pt(mid+l,z0+.013,p+.026),
                        e.pt(mid+r,z1+.007,p+.026),e.pt(mid+r,z1,p-.026)],'Zinc','sheet',out=Z)
    beam(D,corner.pt(.089,.136,.153),corner.pt(.408,.083,.121),.074,.059,'Stone','ashlar')
    for j in range(7):
        p=roofpt(rng.uniform(.47,.85),rng.uniform(.25,.64),1.937)
        chip(H,p,V((.8,.6,0)),V((-.6,.8,0)),rng.uniform(.047,.111),rng.uniform(.036,.082),.061,'ash' if j%3 else 'chip')

def share_atlas():
    """Collapse identical texture descriptors while preserving the binary chunk."""
    data=GLB.read_bytes()
    jsz=struct.unpack_from('<I',data,12)[0]
    doc=json.loads(data[20:20+jsz])
    textures=doc['textures']
    if len(textures)==1:
        return
    assert all(t['source']==0 and t.get('sampler')==textures[0].get('sampler') for t in textures)
    doc['textures']=textures[:1]
    for material in doc['materials']:
        material['pbrMetallicRoughness']['baseColorTexture']['index']=0
    encoded=json.dumps(doc,separators=(',',':')).encode('utf8')
    encoded+=b' '*(-len(encoded)%4)
    binary=data[20+jsz:]
    size=20+len(encoded)+len(binary)
    GLB.write_bytes(struct.pack('<4sIII4s',b'glTF',2,size,len(encoded),b'JSON')+encoded+binary)

def export():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='NONE'
    root=bpy.data.objects.new(ROOT,None)
    scene.collection.objects.link(root)
    build_structure()
    debris()
    total=sum(len(f)-2 for m in (W,H,I,D) for f in m.faces)
    print('Source triangles',total,flush=True)
    materials(paint())
    for m in (W,H,I,D): m.finish(root)
    bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',export_yup=True,
         export_apply=True,export_animations=False,export_lights=False,export_cameras=False,
         export_texcoords=True,export_materials='EXPORT',export_keep_originals=False,
         export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88)
    share_atlas()
    print('Exported',GLB,GLB.stat().st_size,'bytes',flush=True)

def preview(obs,filename='preview.png',size=1360,angle=50,yaw=39,samples=20):
    # A plain, finely grained road surface and a broad patch of bright sky.
    # These objects exist in the preview session only.
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=samples
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=5
    scene.cycles.diffuse_bounces=3
    scene.cycles.seed=1802
    scene.render.resolution_x=round(size*.925)
    scene.render.resolution_y=size
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.view_settings.view_transform='Standard'
    scene.view_settings.exposure=-.12
    world=bpy.data.worlds.new('Cloud cover')
    scene.world=world
    world.use_nodes=True
    world.node_tree.nodes['Background'].inputs[0].default_value=(.76,.84,1.,1)
    world.node_tree.nodes['Background'].inputs[1].default_value=.69
    bpy.ops.mesh.primitive_plane_add(size=120,location=(0,0,-.001))
    ground=bpy.context.object
    road=bpy.data.materials.new('Asphalt')
    road.use_nodes=True
    nt=road.node_tree
    bs=nt.nodes['Principled BSDF']
    bs.inputs['Roughness'].default_value=.98
    tex=nt.nodes.new('ShaderNodeTexCoord')
    noise=nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=48.
    noise.inputs['Detail'].default_value=5
    nt.links.new(tex.outputs['Object'],noise.inputs['Vector'])
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color=(.071,.076,.080,1)
    ramp.color_ramp.elements[1].color=(.156,.165,.173,1)
    nt.links.new(noise.outputs['Fac'],ramp.inputs[0])
    nt.links.new(ramp.outputs[0],bs.inputs['Base Color'])
    ground.data.materials.append(road)
    for loc,energy,radius,color in [((-2.7,-4.5,6.3),585,5.5,(1.,.928,.814)),((4,1.5,4.8),238,4.7,(.84,.91,1.))]:
        bpy.ops.object.light_add(type='AREA',location=loc)
        lamp=bpy.context.object
        lamp.data.energy=energy
        lamp.data.color=color
        lamp.data.shape='DISK'
        lamp.data.size=radius
        lamp.rotation_euler=(V((0,0,1))-lamp.location).to_track_quat('-Z','Y').to_euler()
    a,b=map(math.radians,(angle,yaw))
    view=V((sin(b)*cos(a),-cos(b)*cos(a),sin(a)))
    rot=(-view).to_track_quat('-Z','Y')
    bpy.ops.object.camera_add()
    cam=bpy.context.object
    scene.camera=cam
    cam.data.type='ORTHO'
    cam.rotation_euler=rot.to_euler()
    pts=[rot.inverted()@(ob.matrix_world@v.co) for ob in obs for v in ob.data.vertices]
    x0,x1=min(p.x for p in pts),max(p.x for p in pts)
    y0,y1=min(p.y for p in pts),max(p.y for p in pts)
    cam.data.ortho_scale=max((x1-x0)/.925,y1-y0)*1.138
    cam.location=rot@V(((x0+x1)*.5,(y0+y1)*.5,9.))
    scene.render.filepath=str(HERE/filename)
    bpy.ops.render.render(write_still=True)

def check_edges(objects):
    # Intersect only the structural zinc sheets and coping. The roll, dormers
    # and chimney flashings intentionally stand proud of this surface.
    verts=[]
    faces=[]
    eps=2.e-5
    for name in ('Roof','Walls'):
        ob=objects[name]
        me=ob.data
        for tri in me.loop_triangles:
            ps=[ob.matrix_world@me.vertices[i].co for i in tri.vertices]
            if all(p.z>=1.89999 and abs(p.z-min(M(1-p.x),M(p.y+1)))<eps for p in ps):
                faces.append(tuple(range(len(verts),len(verts)+3)))
                verts.extend(ps)
    # Project each imported triangle onto XY and interpolate its exact height
    # in double precision, including points on the shared edges of two sheets.
    triangles=[]
    for face in faces:
        (x,y,z),(x1,y1,z1),(x2,y2,z2)=[tuple(verts[i]) for i in face]
        a,b,c,d=x1-x,y1-y,x2-x,y2-y
        det=a*d-b*c
        if abs(det)>1.e-12:
            triangles.append((x,y,z,a,b,c,d,z1-z,z2-z,det))
    def sheet_height(px,py):
        heights=[]
        for x,y,z,a,b,c,d,h,k,det in triangles:
            rx,ry=px-x,py-y
            l=(rx*d-ry*c)/det
            m=(ry*a-rx*b)/det
            if min(l,m,1-l-m)>-2.e-6:
                heights.append(z+l*h+m*k)
        return max(heights) if heights else None
    w=objects['Walls']
    wallverts=[w.matrix_world@v.co for v in w.data.vertices]
    allverts=wallverts+[objects['Roof'].matrix_world@v.co for v in objects['Roof'].data.vertices]
    for sidewall in (False,True):
        def point(t,d,z):
            return V((1-d,1-t,z)) if sidewall else V((-1+t,-1+d,z))
        key='y = +1' if sidewall else 'x = -1'
        for d,z in [(0,1.90),(.08,1.90),(.20,2.36),(.38,2.50),(2,2.50),(.08,1.8),(.01,.8),(.01,1.44),(.05,.47)]:
            assert min((p-point(0,d,z)).length for p in allverts)<eps,(key,d,z)
        worst=0
        for t in (.00002,.0101,.045,.15,.24,.3):
            for j in range(192):
                d=.085+j*.01
                pos=point(t,d,3)
                hit=sheet_height(pos.x,pos.y)
                assert hit is not None,('Uncovered roof',key,t,d)
                worst=max(worst,abs(M(d)-hit))
        print('Tiling',key,'roof 0.08/1.90 0.20/2.36 0.38/2.50 2.00/2.50, eaves 0/1.90, maximum error',worst)
        assert worst<eps

def audit():
    data=GLB.read_bytes()
    magic,ver,length,jsz,typ=struct.unpack_from('<4sIII4s',data)
    assert magic==b'glTF' and length==len(data) and ver==2 and typ==b'JSON'
    doc=json.loads(data[20:20+jsz])
    images=doc['images']
    print('Embedded images',images,flush=True)
    assert len(images)==1 and 'bufferView' in images[0] and 'uri' not in images[0]
    assert images[0]['mimeType']=='image/jpeg'
    view=doc['bufferViews'][images[0]['bufferView']]
    offset=28+jsz+view.get('byteOffset',0)
    assert data[offset:offset+2]==b'\xff\xd8'
    assert not any(doc.get(key) for key in ('animations','cameras','skins'))
    assert len(data)<1500000 and len(doc['materials'])<=5 and len(doc['textures'])==1
    for mat in doc['materials']:
        idx=mat['pbrMetallicRoughness']['baseColorTexture']['index']
        assert doc['textures'][idx]['source']==0
    rootnode=next(n for n in doc['nodes'] if n['name']==ROOT)
    assert rootnode.get('scale',[1,1,1])==[1,1,1] and rootnode.get('translation',[0,0,0])==[0,0,0]
    assert rootnode.get('rotation',[0,0,0,1])==[0,0,0,1]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB),import_pack_images=True)
    objects={o.name:o for o in bpy.context.scene.objects}
    assert set(objects)=={ROOT,*PARTS}
    root=objects[ROOT]
    assert root.parent is None and root.type=='EMPTY'
    assert root.location.length<1.e-5 and (root.scale-V((1,1,1))).length<1.e-5
    assert root.matrix_world.to_quaternion().angle<1.e-5
    rows=['| Object | Parent | Triangles |','|---|---|---:|',f'| `{ROOT}` | — | 0 |']
    names=set()
    points=[]
    total=0
    print('Object',ROOT,'parent None, identity at (0,0,0)')
    for name in PARTS:
        ob=objects[name]
        assert ob.type=='MESH' and ob.parent==root
        me=ob.data
        me.calc_loop_triangles()
        count=len(me.loop_triangles)
        total+=count
        pts=[ob.matrix_world@v.co for v in me.vertices]
        points.extend(pts)
        assert len(me.uv_layers)==1
        if name=='Debris': assert max(p.z for p in pts)<=.2
        names.update(m.name for m in me.materials)
        print('Object',name,'parent',ob.parent.name,'triangles',count)
        rows.append(f'| `{name}` | `{ROOT}` | {count:,} |')
    rows.append(f'| **Total** | | **{total:,}** |')
    lo=[min(p[i] for p in points) for i in range(3)]
    hi=[max(p[i] for p in points) for i in range(3)]
    print('Imported totals',total,'triangles. Bounds',lo,hi,'File size',len(data),'bytes')
    print('Materials',sorted(names))
    assert names==set(MATS) and total<=3500
    assert all(abs(u-v)<2.e-5 for u,v in zip(lo+hi,[-1,-1,0,1,1,2.8]))
    pics={n.image for ob in objects.values() if ob.type=='MESH' for m in ob.data.materials
          for n in m.node_tree.nodes if n.type=='TEX_IMAGE'}
    assert len(pics)==1 and tuple(next(iter(pics)).size)==(1024,1024)
    check_edges(objects)
    def coord(pts): return '('+', '.join(f'{v+0.000001:.3f}' for v in pts)+')'
    note=f"""# Paris_CornerDamaged

Measured in a fresh Blender {bpy.app.version_string} background session after importing `corner-damaged.glb`.

{os.linesep.join(rows)}

- The GLB is {len(data):,} bytes. Its Blender bounds run from `{coord(lo)}` to `{coord(hi)}` in tiles.
- The identity root is at street level at the footprint centre. Blender −Y and +X face the streets. The GLB is Y up, with the main street facing +Z.
- The five materials are {', '.join('`'+k+'`' for k in sorted(names))}. Each uses the same 1024 × 1024 JPEG at quality 88. The sole image has bufferView {images[0]['bufferView']} and no URI.
- There are no cameras, lights or animation in the GLB. The 50° preview uses the imported mesh.

## Tiling checks

At x = −1 and y = +1 the cornice reaches depth 0 at height 1.90. The roof passes through (depth, height) pairs (0.08, 1.90), (0.20, 2.36), (0.38, 2.50) and (2.00, 2.50). The script checks the junction vertices and samples the roof surface over the first 0.30 tiles in from both edges. The two balcony slabs reach those edges at 0.80 and 1.44.

## Damage and simplifications

The chamfer and adjacent front bay have lost their dormers with the collapsed roof. Five dormers survive. The blast joins two burnt window openings into a closed recess. The missing cornice and hanging rail are confined to the corner. The iron scrolls, shutter louvres, window divisions, joints and zinc seams are painted. There are no playable interiors.

Rebuild with `/opt/homebrew/bin/blender -b --factory-startup --python build_corner_damaged.py`. The script launches a second factory session for the checks and render.
"""
    NOTES.write_text(note,encoding='utf8')
    print('Verified and updated',NOTES,flush=True)
    return [objects[key] for key in PARTS]

if __name__=='__main__':
    if '--check-corner' in sys.argv:
        preview(audit())
    else:
        if not NOTES.exists():
            NOTES.write_text('# Paris_CornerDamaged\n\nBuild started. Import checks pending.\n')
        export()
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--check-corner'],check=True,cwd=HERE)
