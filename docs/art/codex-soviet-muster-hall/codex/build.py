"""Muster Hall | run with blender -b --factory-startup --python build.py
All geometry, texture synthesis, baking and preview lighting are local.
"""
import bpy, mathutils, os, sys, math, random, struct, json, time, subprocess
from array import array
from math import sin,cos,pi,sqrt,atan2,ceil,floor,exp
from mathutils import Vector as V, Matrix, noise
from mathutils.bvhtree import BVHTree
from pathlib import Path
HOME=Path(__file__).resolve().parent
os.chdir(HOME)
OUT=HOME/'muster-hall.glb'
DRAFT='--draft' in sys.argv
START=time.time()
def log(*a): print('%.1fs'%(time.time()-START),*a,flush=True)
def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system='NONE'
def empty(name,par=None,pos=(0,0,0)):
    ob=bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(ob)
    ob.parent=par
    ob.location=pos
    ob.empty_display_size=.06
    return ob

# Each finish below is a recipe for a part of the shared atlas.
palette={
 'cast':('Concrete',(154,149,136)), 'cap':('Concrete',(155,150,136)),
 'edge':('Concrete',(145,139,125)), 'pave':('Concrete',(155,146,125)),
 'break':('Concrete',(128,118,99)), 'ash':('Concrete',(90,83,73)),
 'olive':('Steel',(81,87,64)), 'light':('Steel',(97,101,76)),
 'trim':('Steel',(65,70,53)), 'pipe':('Steel',(70,74,55)),
 'roof':('TeamColor',(135,134,130)),
 'iron':('Dark',(52,49,42)), 'hole':('Dark',(28,27,24)), 'grill':('Dark',(42,43,36)),
 'soot':('Dark',(49,48,43)), 'rust':('Dark',(91,61,42)), 'coal':('Dark',(58,50,40)),
 'soil':('Earth',(154,127,91)), 'rock':('Earth',(150,124,89)),
 'bag':('Earth',(152,136,102)), 'wood':('Earth',(141,115,82)), 'burn':('Earth',(111,88,64)),
 'bulb':('Glass',(242,202,126)), 'lens':('Glass',(81,113,118))
}
mnames=['Concrete','Steel','Dark','Earth','Glass','TeamColor']
rough=[.89,.81,.84,.94,.53,.8]
def init_materials():
    for k,n in enumerate(mnames):
        m=bpy.data.materials.new(n)
        bs=m.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value=rough[k]
        bs.inputs['Metallic'].default_value=[0,.14,.23,0,.1,.15][k]
        m.use_backface_culling=True
        col=next(c for a,c in palette.values() if a==n)
        bs.inputs['Base Color'].default_value=[(v/255)**2.2 for v in col]+[1]
class Part:
    def __init__(self,name,par,pos=(0,0,0)):
        self.name,self.par,self.pos=name,par,V(pos)
        self.v=[];self.f=[];self.tags=[]; self.smooth=[]; self.last=0
    def verts(self,pts):
        s=len(self.v)
        self.v.extend([tuple(p) for p in pts])
        return list(range(s,len(self.v)))
    def face(self,ids,tag,sm=False):
        self.f.append(ids);self.tags.append(tag);self.smooth.append(sm)
    def mark(self,label):
        t=sum(len(f)-2 for f in self.f)
        log(self.name,label,t-self.last,'total',t)
        self.last=t
    def finish(self):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata([V(p)-self.pos for p in self.v],[],self.f)
        names=[]
        for tag in self.tags:
            n=palette[tag][0]
            if n not in names:
                names.append(n);mesh.materials.append(bpy.data.materials[n])
        for f,tag,sm in zip(mesh.polygons,self.tags,self.smooth):
            f.material_index=names.index(palette[tag][0])
            f.use_smooth=sm
        mesh.update()
        ob=bpy.data.objects.new(self.name,mesh)
        bpy.context.collection.objects.link(ob)
        ob.parent=self.par; ob.location=self.pos
        self.ob=ob
        return ob

def connect(low,high,t,sm=False):
    for i,j in enumerate(list(range(1,len(low)))+[0]):
        g.face([low[i],low[j],high[j],high[i]],t if isinstance(t,str) else t[i],sm)
def loft(rings,t,bot=True,top=True,sm=False):
    rings=[g.verts(r) for r in rings]
    tags=[t]*(len(rings)-1) if isinstance(t,str) else t
    if bot:g.face(rings[0][::-1],tags[0] if bot==True else bot)
    for i in range(len(rings)-1):connect(rings[i],rings[i+1],tags[i],sm)
    if top:g.face(rings[-1],tags[-1] if top==True else top)
    return rings
def rect(w,d,c=0):
    x=w*.5;y=d*.5
    if not c:return [(-x,-y),(x,-y),(x,y),(-x,y)]
    c=min(c,x*.96,y*.96)
    return [(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),(x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)]
def slab(x,y,z,h,w,d,t,c=0,sh=0,b=0,ang=0,bot=True,top=True):
    # Top inset sh on battered sections. b cuts a narrow bevel under the top.
    ca,sa=cos(ang),sin(ang)
    def row(a,H):
        return [(x+u*ca-v*sa,y+v*ca+u*sa,H) for u,v in rect(w-a*2,d-a*2,max(c-a*.46,1e-5) if c else 0)]
    rr=[row(0,z)]
    if b:rr.append(row(sh,z+h-b))
    rr.append(row(sh+b,z+h))
    return loft(rr,t,bot,top)
def box(x,y,z,w,d,h,t,**kw):return slab(x,y,z-h*.5,h,w,d,t,**kw)
def front(x,y,z,w,h,d,t,c=0,b=0):
    # extrude towards the front
    def row(a,q):
        return [(x+u,q,z+v) for u,v in rect(w-a*2,h-a*2,c)]
    return loft([row(0,y+d*.5)]+([row(0,y-d*.5+b)] if b else [])+[row(b,y-d*.5)],t,False)
def side(x,y,z,w,h,d,t,c=0):
    return loft([[(q,y+u,z+v) for u,v in rect(w,h,c)] for q in (x-d*.5,x+d*.5)],t,False)
def axes(a,b):
    n=(V(b)-V(a)).normalized()
    u=V((0,0,1)).cross(n).normalized() if abs(n.z)<.99 else V((1,0,0))
    v=n.cross(u).normalized()
    return v.cross(n),v
def beam(a,b,w,t,h=None):
    u,v=axes(a,b)
    return loft([[V(p)+u*x+v*y for x,y in rect(w,h or w)] for p in (a,b)],t)
def roundrow(p,u,v,r,n,off=0):
    return [V(p)+r*(u*cos(2*pi*(i+off)/n)+v*sin(2*pi*(i+off)/n)) for i in range(n)]
def rod(a,b,r,t,n=6,caps=True,sm=True):
    u,v=axes(a,b)
    return loft([roundrow(p,u,v,r,n) for p in (a,b)],t,caps,caps,sm)
def tube(pts,r,t,n=6,caps=False):
    # Mitred elbows. First axis perpendicular to run.
    pts=list(map(V,pts))
    vv=[(b-a).normalized() for a,b in zip(pts,pts[1:])]
    u=vv[0].cross(vv[-1]).normalized()
    if u.length<.01 and len(vv)>1:u=vv[0].cross(vv[1]).normalized()
    if u.length<.01:u=axes(*pts[:2])[0]
    rr=[]
    for i,p in enumerate(pts):
        N=(vv[max(0,i-1)]+vv[min(len(pts)-2,i)]).normalized()
        v=N.cross(u).normalized();u=v.cross(N)
        rr.append(roundrow(p,u,v,r,n))
    loft(rr,t,caps,caps,True)
def lathe(x,y,profile,t,n=16,bot=False,top=False,sm=True):
    return loft([roundrow((x,y,z),V((1,0,0)),V((0,1,0)),r,n,.5) for z,r in profile],t,bot,top,sm)
def pin(x,y,z,r=.011,t='iron'):
    lathe(x,y,[(z-.001,r),(z+.008,r)],t,6,False,True,False)
def fast4(x,y,z,w,d,r=.011):
    for i in (-1,1):
        for j in (-1,1):pin(x+i*w*.5,y+j*d*.5,z,r)

def move_group(index,pivot,rot,origin):
    for i in range(index,len(g.v)):
        g.v[i]=tuple(V(origin)+rot@(V(g.v[i])-V(pivot)))
def rz(a):return Matrix.Rotation(a,3,'Z')
def rx(a):return Matrix.Rotation(a,3,'X')
def ry(a):return Matrix.Rotation(a,3,'Y')
def slope(x,w,y1,y2,h1,h2,t,z1=0,z2=0,s=0):
    return loft([[(x-w/2,y1,z1),(x+w/2,y1,z1),(x+w/2,y2,z2),(x-w/2,y2,z2)],
                 [(x-w/2+s,y1,h1),(x+w/2-s,y1,h1),(x+w/2-s,y2,h2),(x-w/2+s,y2,h2)]],t)

C=-.405
SX,SY,TOP=.966,.991,1.748
DOOR=(C-.314,-.963,.041)
def ramp():
    # The yard grade is higher than the sill. The centre lane descends to the leaf.
    slope(C,.735,-1.50,-1.438,.012,.112,'edge')
    slope(C,.735,-1.438,-.852,.112,.025,'cast')
    for j in range(7):
        y=-1.393+j*.055;z=.112-(y+1.438)*.14846
        box(C,y,z+.001,.597,.012,.005,'edge')
    for i in (-1,1):
        x=C+i*.428
        slope(x,.152,-1.482,-.974,.192,.438,'cast',s=.018)
        slope(x,.143,-1.489,-.969,.21,.461,'cap',.18,.431)
        box(x,-1.494,.116,.128,.012,.172,'edge')
    box(C,-.966,.04,.693,.086,.018,'iron')
def lamp(x,y,z,w=.135):
    front(x,y,z,w+.022,.082,.038,'trim',.012)
    front(x,y-.022,z,w-.016,.046,.023,'bulb',.009)
    for i in (-.32,0,.32):box(x+i*w,y-.037,z,.007,.012,.052,'iron')
    box(x,y-.014,z+.042,w+.026,.065,.012,'olive')
def portal():
    # Inner shadow rebate and separate, chamfered bunker hood
    front(C,-.862,.344,.776,.67,.077,'hole',.065)
    for i in (-1,1):
        x=C+.428*i
        slope(x,.194,-1.05,-.768,.64,.74,'cast',s=.021)
        front(C+.35*i,-.931,.34,.059,.604,.119,'trim')
        front(C+.402*i,-1.055,.521,.083,.197,.028,'olive',.012)
        for z in (.458,.582):rod((C+.402*i,-1.064,z),(C+.402*i,-1.08,z),.011,'iron',6)
    front(C,-.919,.615,.723,.06,.132,'trim',.013)
    slab(C,-.914,.622,.164,1.146,.416,'cap',.069,.024,.014)
    front(C,-1.116,.707,.853,.102,.024,'roof',.012)
    for i in (-1,1):
        lamp(C+i*.304,-1.14,.718)
        front(C+i*.501,-1.075,.645,.071,.139,.041,'trim',.01)
    tube([(C-.29,-1.139,.697),(C+.29,-1.139,.697)],.008,'pipe')
    slab(C,-.96,.786,.014,.76,.159,'olive',.021)
def blast():
    # Reinforced single sliding leaf with welded stiles, sill and locking dogs.
    front(C,-.92,.318,.633,.567,.084,'olive',.018,.009)
    for s in (-1,1):
        front(C+s*.15,-.964,.318,.254,.435,.014,'trim',.028)
        front(C+s*.15,-.973,.318,.222,.392,.011,'olive',.021,.005)
        for z in (.082,.55):front(C+s*.209,-.974,z,.135,.038,.026,'trim',.005)
        for z in (.15,.482):front(C+s*.278,-.982,z,.074,.046,.038,'light',.006)
    for z in (.204,.427):front(C,-.986,z,.566,.032,.019,'light',.004)
    front(C,-.987,.318,.046,.47,.019,'trim')
    rod((C,-.982,.318),(C,-1.017,.318),.049,'iron',10)
    rod((C,-1.017,.318),(C,-1.025,.318),.032,'light',8)
    beam((C-.068,-1.032,.279),(C+.068,-1.032,.357),.018,'iron')
    for z in (.158,.317,.476):
        rod((C-.295,-.99,z-.047),(C-.295,-.99,z+.047),.019,'pipe',8)
def slit(x,y,z,w):
    front(x,y+.037,z,w+.044,.151,.109,'edge',.012)
    front(x,y-.016,z,w,.093,.03,'trim',.01)
    front(x,y-.032,z+.002,w-.024,.077,.011,'hole',.007)
    front(x,y-.028,z-.048,w+.026,.021,.074,'cap')
    front(x,y-.038,z+.053,w+.046,.027,.083,'olive')
    for i in (-1,1):front(x+w*.301*i,y-.043,z,.014,.074,.018,'iron')

def shell():
    slab(C,.251,.0,.77,1.63,2.276,'cast',.112,.116)
    slab(C,.251,.69,.248,1.441,2.099,'cast',.078,.027)
    for s in (-1,1):
        for y in (-.506,.112,.74,1.109):
            start=len(g.v)
            slit(0,0,.77,.396 if y<1 else .215)
            move_group(start,(0,0,0),rz(s*pi/2),(C+s*.788,y,0))
        slit(C+s*.552,-.814,.817,.242)
    slab(C,.251,.9,.043,1.55,2.179,'edge',.088)
    slab(C,.251,.934,.146,1.71,2.334,'cap',.108,.0,.017)
    ramp();portal()

def yard():
    # Staggered construction joints, raised outer kerb, and clean gaps around the posts
    slab(.926,-.536,.0,.058,1.133,1.914,'edge',.033)
    for j in range(4):
        for k in range(2):
            slab(.638+.543*k,-1.236+j*.461,.05,.033,.538,.455,'pave',.007,0,.004)
    for j in range(5):
        slab(1.454,-1.284+.372*j,.041,.088,.092,.365,'cap',.01,.005,.008)
    for y in (-1.332,-.543,.208):
        slab(1.411,y,.081,.052,.151,.151,'edge',.021)
        slab(1.411,y,.132,.233,.115,.115,'cap',.014,.017,.008)
        box(1.411,y,.293,.103,.104,.033,'trim')
    for k in range(2):
        slope(.638+.543*k,.538,-1.5,-1.463,.019,.083,'pave')
    # Short curb on the berm side
    for j in range(3):slab(.683,-1.174+j*.535,.064,.07,.088,.528,'edge',.008,.006,.006)

def sack(x,y,z,ang=0,L=.235,W=.127,H=.088,t='bag'):
    # Pillow outline, pinched corners and a sag across the broad faces.
    L*=rng.uniform(.958,1.044);W*=rng.uniform(.98,1.077);ang+=rng.uniform(-.057,.057)
    outline=[(-.82,-.84),(.0,-1.03),(.825,-.86),(1.0,-.06),(.88,.86),(-.04,1),(-.85,.87),(-1.0,0)]
    rows=[]
    for q,(a,b,h) in enumerate([(.9,.78,0),(1,1,.47),(.84,.74,.93)]):
        row=[]
        for i,(u,v) in enumerate(outline):
            U=(u*a+rng.uniform(-.038,.038))*L/2
            W1=(v*b+rng.uniform(-.03,.03))*W/2
            Z=z+(h+rng.uniform(-.06,.05)-(.079 if q==2 and i in (3,7) else 0))*H
            row.append((x+U*cos(ang)-W1*sin(ang),y+U*sin(ang)+W1*cos(ang),Z))
        rows.append(row)
    rr=loft(rows,t,False,False,True)
    p=g.verts([(x+.008,y,H*1.07+z)])[0]
    for i in range(8):g.face([rr[-1][i-1],rr[-1][i],p],t,True)

def rock(x,y,z,w,d,h,t='rock',n=5):
    a=rng.random()*2*pi
    profile=[(cos(a+i*2*pi/n)*w*rng.uniform(.39,.57),sin(a+i*2*pi/n)*d*rng.uniform(.39,.57)) for i in range(n)]
    rows=[[(x+u,y+v,z) for u,v in profile],[(x+u*.62+.04*w,y+v*.66,z+h*rng.uniform(.59,1.12)) for u,v in profile]]
    loft(rows,t,False)
def berms():
    for s in (-1,1):
        # profile around the cheek of the portal, along the hall and round the back
        L=1.093 if s==-1 else 1.085
        stations=[(.491,-1.38,.482,-.833,.495),(.666,-1.34,.564,-.856,.594),
                  (.915,-1.216,.707,-.777,.615),(1.028,-1.045,.759,-.685,.553)]
        for i in range(13 if s==-1 else 7):
            y=-.72+i*.161
            stations.append((min(1.095 if s<0 else 1.1,L+rng.uniform(-.031,.025)),y-.045,.74+rng.uniform(-.012,.01),y,.551+rng.uniform(-.012,.023)))
        if s<0:
            stations.extend([(.997,1.435,.723,1.261,.526),(.738,1.5,.591,1.321,.455),(.425,1.466,.347,1.322,.352),(.09,1.454,.035,1.31,.284)])
        else:stations.extend([(1.087,.423,.722,.39,.496),(.794,.484,.676,.479,.45)])
        rows=[]
        for i,(a,b,u,v,h) in enumerate(stations):
            row=[]
            for j,(f,k) in enumerate([(0,0),(.24,.16),(.44,.45),(.676,.949),(.865,1),(1.37,.926)]):
                if 0<j<4:f+=rng.uniform(-.071,.072);k+=rng.uniform(-.074,.061)
                X=C+s*(a+(u-a)*f);Y=b+(v-b)*f
                Z=k*h
                row.append((min(1.499,max(-1.50,X)),Y,Z))
            rows.append(g.verts(row))
        for a,b in zip(rows,rows[1:]):
            for i in range(len(a)-1):
                face=[a[i],b[i],b[i+1],a[i+1]]
                if s<0:face.reverse()
                g.face(face,'soil',True)
        g.face(rows[0] if s>0 else rows[0][::-1],'soil')
        g.face(rows[-1][::-1] if s>0 else rows[-1],'soil')
        for q in range(2):
            for k in range(8-q if s<0 else 5-q):
                sack(C+s*(.836-.017*q),-.619+k*.243+q*.12,.535+.076*q,pi/2,.252,.155,.094)
            for k in range(2):
                sack(C+s*(.567+.158*k-.012*q),-.92+.097*k+.016*q,.541+.082*q,
                     s*(.306+.412*k),.205,.139,.103)
        for j in range(14):
            y=rng.uniform(-1.02,1.23 if s<0 else .306)
            q=rng.uniform(.046,.133)
            rock(C+s*(.994+(.005-rng.random()*.057)),y,.075 if y>-.82 else .096,q*.77,q,q*.616)
    for q in range(2):
        for i in range(3-q):sack(.868+i*.205+.094*q,-1.318+.052*q,.077+q*.08,.077,.217,.142,.101)
        sack(1.286,-1.137+q*.049,.077+q*.08,1.33,.246,.143,.098)

def grille(x,y,z,w,d):
    slab(x,y,z,.024,w,d,'trim',.023)
    slab(x,y,z+.024,.014,w-.041,d-.041,'hole',.009)
    n=int((d-.049)/.039)
    for i in range(n):
        box(x,y+(i-(n-1)*.5)*.039,z+.052,w-.061,.022,.032,'olive')
    for i in (-1,1):
        box(x+i*(w*.5-.067),y,z+.066,.014,d-.027,.017,'pipe')
def hood(x,y,z,w=.34,d=.46):
    slab(x,y,z,.058,w+.026,d+.041,'trim',.022,.006)
    rx1=w*.5
    profile=[(-rx1,0),(rx1,0)]+[(cos(k*pi/8)*rx1,.054+sin(k*pi/8)*.125) for k in range(9)]
    def shell(a,b,r,t):
        loft([[(x+u*r,Y,z+.046+v*r) for u,v in profile] for Y in (y+b,y+a)],t,True,True,True)
    shell(-d/2,d/2,1,'olive')
    for Y in (-d*.37,d*.37):shell(Y-.012,Y+.012,1.045,'trim')
    front(x,y-d*.5-.003,z+.119,w-.063,.141,.017,'hole',.053)
    for i in range(3):
        front(x,y-d*.5-.018,z+.074+i*.042,w-.076-i*i*.009,.021,.042,'light',.004)
def hatch(x,y,z,w,d):
    slab(x,y,z,.033,w,d,'iron',.038)
    slab(x,y,z+.033,.052,w-.008,d-.008,'olive',.035,.0,.013)
    # Panel rib and recessed pull
    for i in (-1,1):
        box(x+w*.5*i,y-.08,z+.049,.046,.073,.039,'trim')
        box(x+w*.5*i,y+.088,z+.049,.046,.073,.039,'trim')
    for s in (-1,1):
        box(x+s*w*.282,y,z+.092,.022,d*.721,.017,'light')
    tube([(x-.068,y,z+.082),(x-.068,y,z+.109),(x+.068,y,z+.109),(x+.068,y,z+.082)],.009,'iron',5)
    fast4(x,y,z+.084,w-.136,d-.105,.009)
def guard(a,b,z,n=3,h=.181):
    x,y=a;u,v=b
    for i in range(n):
        t=i/(n-1);X=x+(u-x)*t;Y=y+(v-y)*t
        box(X,Y,z+.013,.048,.048,.026,'trim')
        rod((X,Y,z+.018),(X,Y,z+h),.013,'pipe',6,False)
    for H in (z+h*.471,z+h):rod((x,y,H),(u,v,H),.011,'pipe',6)
def roof():
    z=1.08
    # Long, low replaceable armour strips round the concrete perimeter.
    for s in (-1,1):
        x=C+s*.676
        for j in range(3):
            y=-.512+j*.697
            slab(x,y,z,.019,.187,.683,'trim',.025)
            slab(x,y,z+.019,.026,.179,.675,'roof',.022,0,.006)
            for q in (-1,1):pin(x,y+.287*q,z+.045,.014,'pipe')
    slab(C,-.790,z,.019,1.115,.152,'trim',.021)
    slab(C,-.790,z+.019,.023,1.104,.148,'roof',.021,0,.007)
    fast4(C,-.790,z+.042,.953,.066)
    # Paired air intakes, protected rear walkway
    for i in (-1,1):hood(C-.173+i*.189,.83,z,.322,.497)
    grille(C+.334,.808,z,.328,.601)
    guard((C-.733,1.337),(C+.321,1.337),z,4)
    guard((C-.794,.437),(C-.794,1.333),z,3)
    for h in (.085,.181):
        rod((C-.794,1.333,z+h),(C-.733,1.337,z+h),.011,'pipe',6,False)
    # Kit clustered at the service end, clear roof in front of vents
    hatch(C-.148,-.314,z,.667,.47)
    for j in range(2):
        y=.335+j*.083
        tube([(C-.511,.548,z+.016),(C-.511,y+.058,z+.03),(C-.455,y,z+.03),
              (C+.364,y,z+.03),(C+.418,y+.057,z+.03),(C+.418,.52,z+.03)],.018,'pipe',7)
    for i in (-1,1):box(C+.277*i,.382,z+.044,.031,.169,.039,'trim')
    x,y=C+.392,-.372
    lathe(x,y,[(z,.106),(z+.047,.092),(z+.062,.064),(z+.18,.058)],['trim','olive','pipe'],12,False,True)
    lathe(x,y,[(z+.144,.066),(z+.17,.066)],'roof',12,False,True)
    front(x,y-.024,z+.207,.159,.092,.158,'olive',.016,.007)
    front(x,y-.103,z+.207,.127,.064,.019,'hole',.01)
    front(x,y-.114,z+.207,.103,.041,.006,'lens',.005)
    box(x,y-.049,z+.26,.179,.168,.018,'light')
    # Access ladder between the generator ledge and the walk
    for i in (-1,1):
        X=C+.474+i*.111
        tube([(X,1.406,.222),(X,1.46,.267),(X,1.46,1.183),(X,1.416,1.235),(X,1.33,1.235),(X,1.30,1.19),(X,1.3,z)],.014,'trim',6)
    for i in range(8):rod((C+.363,1.46,.339+i*.104),(C+.585,1.46,.339+i*.104),.012,'pipe',5,False)

def chimney(x,y,z,top,wreck=False):
    # Rolled steel stack with thick annular coping and an actual open bore
    h=top-z
    n=12 if wreck else 20
    def rev(p,t,cap=False):
        lathe(x,y,[(z+a*h,r) for a,r in p],t,n,False,cap)
    rev([(0,.222),(.083,.222),(.103,.195),(.273,.162),(.737,.153),(.925,.166),(.976,.166)],
         ['trim','olive','olive','olive','pipe','soot'])
    for a in (.258,.564,.804):
        r=.178 if a<.3 else .169
        rev([(a,r-.016),(a+.008,r),(a+.056,r),(a+.064,r-.016)],['trim','roof','trim'])
    rev([(.923,.165),(.93,.184),(.994,.184),(1,.169),(1,.137),(.971,.134),(.72,.128)],
        ['soot','soot','soot','iron','soot','hole'],'hole')
    if not wreck:
        for i in range(8):pin(x+.202*cos(i*pi/4),y+.202*sin(i*pi/4),z+h*.083,.014)
def louvre(x,y,z,w,h,num):
    front(x,y,z,w,h,.046,'trim',.021)
    front(x,y-.027,z,w-.044,h-.052,.027,'hole',.009)
    for i in range(num):
        q=(i+.5)/num-.5
        v=len(g.v)
        box(x,y-.055,z+q*(h-.06),w-.058,.057,.023,'olive')
        o=(x,y-.055,z+q*(h-.06))
        move_group(v,o,rx(.36),o)
    for i in (-1,1):box(x+i*(w*.5-.022),y-.052,z,.019,.064,h-.014,'pipe')
def generator():
    x,y=.919,.922
    slab(x,y,0,.151,1.045,1.095,'edge',.073,.034)
    slab(x,y,.137,.531,.953,1.001,'cast',.059,.044)
    slab(x,y,.622,.102,1.03,1.073,'cap',.079,0,.012)
    louvre(x,.444,.39,.706,.369,6)
    st=len(g.v);louvre(0,0,.398,.484,.33,6)
    move_group(st,(0,0,0),rz(pi/2),(1.374,1.056,0))
    side(1.376,.621,.398,.227,.34,.043,'olive',.016)
    for z in (.299,.496):side(1.401,.548,z,.038,.055,.022,'trim')
    slab(SX,SY,.724,.062,.563,.56,'olive',.068,.022,.007)
    chimney(SX,SY,.786,TOP)
    grille(.893,.552,.724,.524,.194)
    for i in (-1,1):
        for s in (-1,1):
            y1=SY+.119*s
            tube([(SX+.132*i,y1,.894),(SX+.276*i,y1,.894),(SX+.328*i,y1,.852),(SX+.328*i,y1,.724)],.044,'olive',8)
            lathe(SX+.328*i,y1,[(.724,.057),(.767,.057)],'trim',8,False,True)
    box(.539,.782,.751,.115,.563,.073,'trim')
    for j in range(2):
        tube([(.422,.667+.166*j,.675),(.489,.667+.166*j,.826),(.592,.667+.166*j,.826),(.66,.667+.166*j,.754)],.034,'pipe',7)
    # Protected cable conduit on the front cheek
    tube([(.578,.38,.189),(1.282,.38,.189),(1.325,.38,.226),(1.325,.38,.532),(1.325,.434,.568)],.012,'pipe')
    lamp(1.296,.389,.548,.09)

def make_finished():
    global g,rng
    rng=random.Random(2401)
    g=Part('Building',root)
    shell();yard();g.mark('structure')
    berms();g.mark('embankments')
    roof();g.mark('roof')
    generator();g.mark('generator')
    hall=g;hall.finish()
    empty('Smoke',hall.ob,(SX,SY,TOP))
    g=Part('Door',hall.ob,DOOR)
    blast();g.mark('door')
    g.finish()
    return [hall,g]


# Construction state. Bare foundation and partly stripped pours with shutters,
# projecting reinforcement, one tube scaffold and a stack of unused decking.
def scaffold():
    global rng,g
    rng=random.Random(413)
    g=Part('Scaffold',root)
    slab(C,.251,0,.124,1.708,2.374,'edge',.103,.025)
    slab(.922,-.528,0,.056,1.115,1.939,'pave',.03)
    slab(.919,.922,0,.168,1.045,1.095,'cast',.073,.033)
    slope(C,.739,-1.5,-.849,.102,.049,'cast')
    for i in (-1,1):
        x=C+.689*i
        H=.774 if i<0 else .549
        slab(x,.263,.098,H-.098,.257,2.202,'cast',.023,.04)
        slab(C+i*.501,-.778,.088,.526,.253,.23,'cast',0,.022)
        slope(C+.431*i,.122,-1.47,-.884,.155,.301,'cast',s=.011)
        # Upstands for the next lift
        for j in range(11):
            y=-.743+j*.197
            Z=H+rng.uniform(.176,.309)
            rod((x,y,H-.009),(x,y,Z),.010,'rust',5,False)
        for z in (.06,.148):box(x,.242,H+z,.014,2.06,.014,'iron')
    slab(C,1.254,.11,.612,1.21,.201,'cast',0,.027)
    for j in range(7):box(C-.527+j*.173,1.256,.831,.015,.253*.069,.326,'rust')
    box(C,1.25,.854,1.375,.016,.017,'iron')
    g.mark('pours')
    for i in (-1,1):
        for k in range(4):
            box(C+i*.547,-.923,.21+.129*k,.415,.041,.122,'wood')
        for k in (-1,1):box(C+i*.547+.157*k,-.959,.407,.043,.047,.601,'trim')
        beam((C+i*.647,-.966,.577),(C+i*.749,-1.31,.031),.052,'wood')
    # Braced plywood and plank forms on both sides
    for j in range(9):
        box(.431,-.723+j*.239,.414,.053,.236,.617,'wood')
        if j%2==0:box(.487,-.711+j*.239,.423,.061,.046,.699,'pipe')
    for z in (.226,.575):box(.533,.243,z,.051,2.224,.071,'wood')
    for j in range(5):
        box(-1.224,-.641+j*.438,.462,.073,.066,.815,'wood')
        beam((-1.245,-.641+j*.438,.63),(-1.476,-.641+j*.438,.032),.042,'olive')
    for z in (.35,.66):box(-1.197,.239,z,.038,2.177,.066,'wood')
    g.mark('forms')
    for j in range(4):
        y=-.997+j*.788
        for x in (.586,.954):
            Z=.078 if j<2 else .17
            rod((x,y,Z), (x,y,1.173),.018,'pipe',7)
            box(x,y,Z,.133,.131,.045,'iron')
        box(.77,y,.788,.469,.046,.045,'trim')
        if j<3:
            beam((.964,y,.226),(.964,y+.788,.772),.023,'pipe')
            beam((.949,y,.772),(.949,y+.788,.226),.023,'pipe')
    for z in (.201,.975,1.154):rod((.954,-1.042,z),(.954,1.404,z),.015,'trim')
    for j in range(3):box(.652+j*.12,.181,.832,.112,2.442,.051,'wood')
    for i in (-1,1):beam((.769+.113*i,-1.336,.056),(.769+.113*i,-.924,.994),.027,'olive')
    for j in range(7):
        box(.77,-1.287+.051*j,.167+j*.116,.226,.026,.025,'olive')
    g.mark('staging')
    for j in range(5):
        box(1.239,-.283,.095+j*.065,.326,1.036,.062,'wood',ang=rng.uniform(-.029,.029))
    for y in (-.563,.009):box(1.239,y,.235,.334,.043,.338,'trim')
    for a,b in ((0,0),(1,0),(.5,1)):
        rod((1.122+a*.165,.489,.245+b*.136),(1.122+a*.165,1.345,.245+b*.136),.079,'pipe',10)
    # Tied rebar mats on the foundation
    for i in range(6):box(C-.45+.18*i,.186,.139,.013,1.841,.013,'rust')
    for i in range(9):box(C,-.621+i*.202,.15,1.083,.013,.013,'iron')
    g.mark('stock')
    g.finish()
    return g

def rubble():
    global g,rng
    rng=random.Random(183)
    g=Part('Rubble',root)
    # Singed hollow, broken front ramp and walls
    slab(C,.251,0,.083,1.669,2.291,'ash',.094,.036)
    slab(.923,-.541,0,.048,1.114,1.905,'pave',.03)
    slope(C,.737,-1.493,-.797,.084,.035,'edge')
    for i in (-1,1):
        slope(C+.428*i,.132,-1.458,-.971,.13,.238 if i<0 else .302,'break',s=.021)
    slab(.919,.922,0,.174,1.045,1.095,'ash',.073,.034)
    for s in (-1,1):
        rows=[]
        for k in range(11):
            h=rng.uniform(.243,.669) if s<0 else rng.uniform(.136,.441)
            x=C+s*.688;y=k*.211-.799
            rows.append(g.verts([(x-.12,y,.05),(x-.091,y+rng.uniform(-.05,.05),h),(x+.078,y,h*rng.uniform(.78,1.17)),(x+.121,y,.05)]))
        g.face(rows[0][::-1],'break')
        g.face(rows[-1],'break')
        for a,b in zip(rows,rows[1:]):connect(a,b,['cast','break','cast','ash'])
    # Remnants of the earthwork, irregular charred debris fan
    for x,y,w,d,h,t in [(-.42,.112,1.95,2.235,.32,'coal'),(-1.15,.203,.569,2.17,.319,'soil'),
        (-.954,-.892,.725,.968,.304,'soil'),(.211,-.484,.95,1.641,.314,'burn'),(.711,.627,1.34,1.41,.369,'coal'),
        (-.343,.975,1.71,.823,.394,'ash'),(-.42,-.752,.974,.932,.204,'burn')]:
        rock(x,y,.01,w,d,h,t,9)
    g.mark('ruins')
    def shard(x,y,z,w,d,h,angles,t='cap',panel=0):
        idx=len(g.v)
        pp=[(-.5,-.38),(-.22,-.5),(.05,-.374),(.268,-.488),(.5,-.379),(.5,.403),(.362,.5),(-.5,.5)]
        loft([[(u*w+rng.uniform(-.027,.027),v*d+rng.uniform(-.017,.017),Z) for u,v in pp] for Z in (0,h)],'break',True,t)
        if panel:slab(0,d*.282,h,.036,w*.891,.138,'roof',.02)
        move_group(idx,(0,0,0),rz(angles[2])@ry(angles[1])@rx(angles[0]),(x,y,z))
    shard(-.781,.861,.42,.939,.868,.147,(.373,.31,.093),'edge',1)
    shard(-.231,.592,.373,.769,.818,.113,(-.14,-.479,-.148),'ash')
    shard(-.872,-.053,.414,.914,.711,.149,(.068,.517,1.856),'cap',1)
    shard(-.165,-.382,.287,.734,.799,.13,(.125,-.22,-.55),'cast')
    shard(-.631,-.85,.277,.676,.47,.137,(.326,-.097,.214),'edge')
    shard(.913,1.034,.278,.867,.645,.128,(.12,-.207,.239),'ash')
    shard(.213,.041,.313,.684,.48,.092,(-.228,.11,-.124),'break')
    shard(.732,-.604,.101,.496,.417,.095,(-.169,.041,.822),'edge')
    # Collapsed hood, bent rail and twisted metal exposed at slab tears
    idx=len(g.v)
    hood(0,0,0)
    move_group(idx,(0,0,0),rz(.343)@rx(.721)@ry(-.401),(-.739,.752,.568))
    for i in range(4):
        a=-.98+i*.118
        tube([(a,-.09,.604),(a-.031,-.278,.628),(a+.037,-.441,.502+i*.033)],.012,'rust',5)
    for i in range(5):
        a=.276+i*.164
        tube([(.284,a,.283),(.28,a,.599),(.307+i*.04,a-.054,.739-i*.059)],.012,'rust',5)
    for i in range(3):
        x=-.061+i*.184
        beam((x,1.137,.353),(x-.062,1.136,.716-.106*i),.022,'trim')
    beam((-.247,1.14,.806),(.375,1.14,.431),.022,'trim')
    g.mark('slabs')
    idx=len(g.v);chimney(0,0,0,.962,True)
    move_group(idx,(0,0,0),rz(.231)@rx(1.827),(.878,.739,.48))
    idx=len(g.v)
    front(0,0,0,.596,.489,.086,'trim',.028)
    for i in (-1,1):front(i*.14,-.054,0,.248,.339,.03,'olive',.016)
    move_group(idx,(0,0,0),rz(-.359)@rx(-1.159),(-.14,-.948,.226))
    # Seat each loose shard on the surface below it.
    tree=BVHTree.FromPolygons(g.v,g.f)
    def deck(x,y):
        pt=tree.ray_cast((x,y,1.6),(0,0,-1))[0]
        return pt.z if pt else .0
    for j in range(46):
        s=rng.uniform(.056,.275)
        x,y=rng.uniform(-1.169,.326),rng.uniform(-.974,1.214)
        rock(x,y,max(0,deck(x,y)-s*.233),s,s*.961,s*.556,rng.choice(['break','ash','cast','coal']))
    for j in range(43):
        s=rng.uniform(.046,.234)
        x=rng.uniform(.471,1.313);y=rng.uniform(-1.363,1.307)
        rock(x,y,.039 if y<.43 else .146,s*1.14,s,s*.664,rng.choice(['break','cast','coal','rock']),4)
    for i in range(4):
        x,y=C-.531-i*.126,-1.004+.088*i
        sack(x,y,max(.014,deck(x,y)-.035),.397,.232,.16,.102,'burn')
    for j in range(14):
        x,y=rng.uniform(-.79,.093),rng.uniform(-1.403,-.893)
        q=rng.uniform(.06,.199)
        rock(x,y,max(0,deck(x,y)-q*.201),q,q*.848,q*.532,rng.choice(['break','coal','rock']),4)
    for j in range(2):
        beam((1.418,-1.301+.704*j,.024),(1.382,-1.344+.704*j,.163+.068*j),.103,'break')
    g.mark('falls')
    g.finish()
    return g


# Unique rectangular charts, including the two alternate meshes. Faces visible
# from above and the front are given the largest share of the texels.
S=2048
def combine(group):
    vs=[];fs=[]
    for part in group:
        fs.extend([[len(vs)+i for i in face] for face in part.f])
        vs.extend(part.v)
    return BVHTree.FromPolygons(vs,fs)
class Chart:
    def __init__(self,part,face,tree):
        self.part=part; self.id=face.index
        self.t=part.tags[self.id]
        self.tree=tree
        self.N=N=face.normal.copy()
        pts=[V(part.v[k]) for k in face.vertices]
        # Align with the longest edge of the face and project locally.
        u=max([b-a for a,b in zip(pts,pts[1:]+pts[:1])],key=lambda v:v.length)
        v=N.cross(u).normalized()
        u=v.cross(N)
        def coords(u,v):
            us=[p.dot(u) for p in pts];vs=[p.dot(v) for p in pts]
            a,b=min(us),min(vs)
            return a,b,max(us)-a,max(vs)-b,[(x-a,y-b) for x,y in zip(us,vs)]
        a,b,w,h,self.uv=coords(u,v)
        if w<h:
            u,v=v,-u
            a,b,w,h,self.uv=coords(u,v)
        self.o=u*a+v*b+N*sum(p.dot(N) for p in pts)/len(pts)
        self.u=u;self.v=v;self.w=w;self.h=h
        self.center=face.center+part.pos
        self.weight=self.importance(pts,face.area)
        self.pad=3 if self.weight>.64 else 2
        if self.weight==0:self.pad=1
    def importance(self,pts,area):
        n=self.N
        if n.z<-.93 and self.center.z<.18:return 0
        a=self.part.name
        if self.t=='soil' and a=='Building':return 1.11
        if area>.0035:
            # Test against long occluders to reclaim UV area on buried faces.
            seen=False
            directions=[n,(n+V((.34,-.49,.71))).normalized(),(n+V((-.52,.43,.42))).normalized()]
            for D in directions:
                if D.z<-.38 or D.dot(n)<.14:continue
                for p in [self.center]+[self.center.lerp(p,.827) for p in pts[::max(1,len(pts)//4)]]:
                    if self.tree.ray_cast(p+n*.0004,D)[0] is None:
                        seen=True;break
                if seen:break
            if not seen:return .105 if n.z>-.5 else .042
        w=(1.17 if n.z>.4 else .923) if area>.004 else .732
        if n.z<-.25:w*=.303
        if a=='Scaffold':w*=.42
        if a=='Rubble':w*=.475
        if a=='Building':
            if self.t in ('cap','roof','pave') and n.z>.91:w*=1.22
            if self.t in ('hole','soot','iron','grill'):w*=.79
            if self.t=='bag':w*=1.13
        return w
def pack(group):
    charts=[]
    for parts1 in [group[:2],group[2:3],group[3:]]:
        tree=combine(parts1)
        for part in parts1:
            mesh=part.ob.data
            mesh.uv_layers.new(name='Atlas')
            charts.extend(Chart(part,face,tree) for face in mesh.polygons)
    def attempt(scale):
        for c in charts:
            c.W=max(1,ceil(c.w*c.weight*scale))
            c.H=max(1,ceil(c.h*c.weight*scale))
        bins=[];height=0
        for c in sorted(charts,key=lambda c:(c.H+2*c.pad,c.W+2*c.pad),reverse=True):
            w,h=c.W+2*c.pad,c.H+2*c.pad
            if w>S:return False
            for b in bins:
                if b[0]+w<=S:break
            else:
                b=[0,height];height+=h;bins.append(b)
                if height>S:return False
            c.X=b[0]+c.pad;c.Y=b[1]+c.pad
            b[0]+=w
        return True
    low=1;high=480
    while high-low>1:
        mid=(low+high)//2
        if attempt(mid):low=mid
        else:high=mid
    assert attempt(low)
    log('Atlas',len(charts),'charts, nominal px/unit',low,'area',sum(c.W*c.H for c in charts))
    for c in charts:
        mesh=c.part.ob.data
        layer=mesh.uv_layers.active.data
        for k,(x,y) in zip(mesh.polygons[c.id].loop_indices,c.uv):
            layer[k].uv=((c.X+x*c.W/c.w)/S,(c.Y+y*c.H/c.h)/S)
    return charts

# Texture baker. All values are in sRGB byte units until the final image write.
# The ray fan is evaluated in the coordinate system of each chart, against
# geometry belonging to this game state only.
def ambient(c):
    w,h=c.W,c.H
    nx=max(1,(w+2)//3);ny=max(1,(h+2)//3)
    if c.t=='soil':return [.978]*(w*h)
    if c.weight<.13 or c.t in ('hole','bulb','lens'):
        return [1.0]*(w*h)
    rays=[]
    for i in range(13):
        a=i*2.399963+.41
        z=sqrt((i+.5)/13);r=sqrt(1-z*z)
        rays.append(c.u*(r*cos(a))+c.v*(r*sin(a))+c.N*z)
    m=c.tree.ray_cast
    start=c.o+c.N*.0029
    U=c.u*(c.w/nx);V1=c.v*(c.h/ny)
    out=[]
    for j in range(ny+1):
        for i in range(nx+1):
            p=start+U*(.224 if i==0 else nx-.224 if i==nx else i)+V1*(.224 if j==0 else ny-.224 if j==ny else j)
            amount=0
            for D in rays:
                d=m(p,D,.218)[3]
                if d is not None and d>.0001:amount+=1-sqrt(d/.218)
            out.append(1-.57*amount/13)
    values=[]
    xx=[]
    for i in range(w):
        a=(i+.5)*nx/w
        xx.append((int(a),a-int(a)))
    for j in range(h):
        a=(j+.5)*ny/h;idx=int(a)*(nx+1);v=a-int(a)
        q=[out[idx+i]*(1-v)+out[idx+i+nx+1]*v for i in range(nx+1)]
        values.extend([q[i]*(1-u)+q[i+1]*u for i,u in xx])
    return values
def fracture(c,rand,points):
    # Random-walk hairline fractures with finer forks, authored at atlas scale.
    w,h=c.W,c.H
    def trace(x,y,a,L,weight,branch):
        arc=a
        while L>0:
            a+=rand.uniform(-.87,.87)
            a=.74*a+.26*arc
            run=rand.uniform(1.1,4.7)
            dx,dy=cos(a),sin(a)
            if branch and L>8 and rand.random()<.136:
                trace(x,y,a+rand.choice((-1,1))*1.12,L*rand.uniform(.2,.58),weight*.69,False)
            for _ in range(ceil(run*1.47)):
                if 0<=x<w and 0<=y<h:
                    ix=int(x);iy=int(y);o=iy*w+ix
                    t=weight*rand.uniform(.68,1.12)*min(1,L/4)
                    points[o]=max(points.get(o,0),t)
                    q=o+(1 if x-ix>.5 else -1)
                    points[q]=max(points.get(q,0),t*abs(x-ix-.5)*.83)
                x+=dx*.68;y+=dy*.68;L-=.68
    for _ in range(int(c.w*c.h*3.6+rand.random())+int(c.w>1.0)):
        x=w*rand.uniform(.06,.94)
        y=rand.choice((0,h-1))
        a=rand.uniform(.61,2.55)*(1 if y==0 else -1)
        trace(x,y,a,min(h*rand.uniform(.41,1.22),w*.56),rand.uniform(.241,.447),True)
def clamp(x):return min(1.,max(0.,x))
def fall(d,f):return max(0.,1-d*f)
# A sparse set of localised rusty washes under bolt heads, feet and brackets.
def drips(c):
    if c.part.name not in ('Building','Door'):return []
    sites=[]
    if c.t=='roof':
        for s in (-1,1):
            for j in range(3):
                for q in (-1,1):sites.append((C+.676*s,-.512+.697*j+q*.287,1.126))
            for q in (-1,1):sites.append((C+s*.4765,-.79+.033*q,1.123))
    if c.t in ('olive','light','trim','pipe'):
        for i in (-1,1):
            for j in (-1,1):
                sites.append((C-.148+i*.2655,-.314+j*.1825,1.166))
                sites.append((C+.274*i,-.982,.317+j*.166))
                sites.append((C+.402*i,-1.07,.521+j*.062))
            for z in (.158,.317,.476):sites.append((C-.295,-.984,z))
        for k in range(8):sites.append((SX+.202*cos(k*pi/4),SY+.202*sin(k*pi/4),.866))
    if c.t in ('cast','cap','edge'):
        for i in range(4):sites.append((C-.733+i*1.054/3,1.337,1.08))
        for i in range(3):sites.append((C-.794,.437+i*.448,1.08))
        for s in (-1,1):
            sites.extend([(.919+s*.331,.424,.276),(.919+s*.331,.424,.488),
                 (C+.407*s,-1.061,.492),(C+s*.482,-1.103,.759),
                 (C+s*.751,.74,.742),(C+s*.751,-.506,.742)])
    p=c.center
    r=.54*sqrt(c.w*c.w+c.h*c.h)
    return [(x,y,z) for x,y,z in sites if (x-p.x)**2+(y-p.y)**2<(r+.076)**2 and p.z-r-.05<=z<=p.z+r+.21]
def paint(c,buf,rb,rand):
    w,h=c.W,c.H
    t=c.t
    mat,rgb=palette[t]
    cc=mat=='Concrete';steel=mat in ('Steel','TeamColor','Dark')
    damage=c.part.name=='Rubble'
    sharp=not c.part.smooth[c.id]
    up=c.N.z>.71;vertical=abs(c.N.z)<.39
    along=abs(c.N.x)>abs(c.N.y)
    ao=ambient(c)
    fr=noise.fractal; per=noise.noise
    cracks={}
    if cc and w*h>402 and c.weight>.15:fracture(c,rand,cracks)
    drip=drips(c) if w*h>55 else []
    # Edge damage is evaluated in chart space. The base coat is continuous in 3D.
    U=c.u*(c.w/w); VV=c.v*(c.h/h)
    x0,y0,z0=c.o+(U+VV)*.5
    xx,xy,xz=U;yx,yy,yz=VV
    pitch=c.w/w;step=c.h/h
    dx=[min(i+.5,w-i-.5)*pitch for i in range(w)]
    base=rough[mnames.index(mat)]
    broad=(rand.random()-.5)*(.092 if cc else .056)
    if not sharp:broad=0.
    if t=='bag':
        broad=.19*per((c.center.x*3,c.center.y*3,c.center.z*3))
    if c.weight<.104:broad-=.15
    grain=rand.random
    for j in range(h):
        x=x0+yx*j;y=y0+yy*j;z=z0+yz*j
        dy=min(j+.5,h-j-.5)*step
        for i in range(w):
            ind=j*w+i; idx=(c.Y+j)*S+c.X+i
            edge=min(dx[i],dy)
            # Multiscale aggregate, paint fade and irregular pitting.
            m=fr((x*4.11+1.45,y*4.11,z*4.11+.89),.92,2.28,4)
            q=fr((x*24.1,y*24.1+8.25,z*24.1),.79,2.19,3)
            p=per((x*87,y*87,z*87+3))
            f=grain()-.5
            light=1+broad
            dust=0;rust=0
            if cc:
                light+=m*.131+q*.116+p*.085+f*.088
                if t=='break':light+=p*.191+q*.237
                if t=='pave':
                    # Windblown grit on the margins and polished traffic lane
                    dust=.107+.22*clamp(abs(x-1.026)*3.1+q*.72)
                    light+=.071*per((x*31,y*2,z))-.072*m
                if t in ('cap','cast','edge') and (vertical or up):
                    # Uneven board lifts and spaced form tie holes.
                    b=y if along else x
                    if up:
                        v=(x+.018)*4.47;u=(y+.233)*1.39
                    else:
                        v=(z+.047)*6.009;u=(b+.189)*2.41
                    V1=v+.008*q+.002*p
                    U1=u+.005*p+.007*m
                    seam=abs(V1-round(V1))
                    join=abs(U1+.50*(floor(V1)%2)-round(U1+.50*(floor(V1)%2)))
                    factor=.54 if up else 1
                    light+=factor*(.028*sin(9.91*floor(V1)+2.543*floor(U1))-.161*fall(seam,33)-.114*fall(join,61))
                    if vertical:
                        streak=fr((b*14.5,3,z*1.86),.91,2.63,4)
                        light+=min(0,streak-.012)*.417+.043*per((b*3,z*92,6))
                        if seam>.443 and abs(U1-round(U1))<.026:
                            light-=.27
                    elif z>1.04:
                        light+=.026*per((x*109,y*4,1))
                        # Rain and dust radiating from the paired intake curbs
                        wet=fall(abs(y-.565),4.25)*fall(abs(x-C+.182),2.091)
                        light-=wet*max(0,.139+per((x*34,y*3,1))*.234)
                if edge<.041:
                    light-=fall(edge,26)*max(0,.109+q*.192+m*.16+p*.063)
                    if edge<.004+.013*q+.011*m:light-=.196+f*.107
                if q+p*.34<-.565:light-=.127
                if ind in cracks:light-=cracks[ind]
                if z<.433:dust+=.39*clamp(1-z*2.37+.41*q+.22*m)
            elif steel:
                light+=.114*m+.091*q+.071*p+.054*f
                light+=.057*max(0,c.N.z)-.043*max(0,-c.N.z)
                if t=='roof':light+=.024*q+.032*m
                if sharp and edge<.02 and min(c.w,c.h)>.029:
                    light-=fall(edge,57)*max(.0,.174+m*.3+q*.293+.136*p)
                    if edge<.0026+.0054*q+.0051*p:light-=.206
                if t not in ('roof','hole','bulb','soot') and z<.3:
                    dust=clamp(.292-z+.105*q)
                if (x-SX)**2+(y-SY)**2<.041 and z>1.387:
                    light-=.56*clamp((z-1.419)*3.48+m*.314+.32*q)
                if sharp and mat=='Steel' and (q+.41*p>.44 and edge<.012):rust=.45*clamp(q+.41*p)
                if t=='hole':light*=.78
            elif mat=='Earth':
                if t=='bag':
                    light+=.091*m+.087*q+.093*p+.105*f
                    light+=.052*sin(232*z+sin(x*71+y*49)*1.73+2*m)
                    light-=.134*fall(abs((z+.006*per((x*36,y*36,1))-.031)%.079-.0395),232)
                elif t=='wood':
                    length=y if along or up else x
                    across=x if up else z
                    light+=.095*m+.05*q+.086*p+.074*f+.209*fr((length*4,across*62,3),.7,2,3)
                else:
                    light+=.173*m+.173*q+.163*p+.171*f
                    if q+p*.51<-.515:light-=.116
            if drip:
                for a,b,h1 in drip:
                    if up:
                        u=abs(x-a+.003*q+.004*p)
                        v=y-b
                        if u>.063 or v>.064 or v<-.123:continue
                        r=sqrt(u*u+v*v)
                        rust=max(rust,(.52*fall(r,26)+.39*fall(u,71)*fall(abs(v),8.2))*(.81+.24*m+.51*q))
                    else:
                        u=abs((y-b if along else x-a)+q*.006+.003*p)
                        if u>.044:continue
                        dz=h1-z
                        if -.012<dz<.208:
                            rust=max(rust,fall(u,38)*fall(abs(dz),5.35)*(.88+q*.53))
            if damage:
                r1=sqrt((x+.21)**2+(y-.16)**2)
                r2=sqrt((x-.927)**2+(y-.599)**2)
                scorch=clamp(max(1.31-r1*1.069,1.082-r2*1.531)+.31*m+.32*q)
                light*=1-.608*scorch
            wash=clamp(dust)
            rust=clamp(rust)
            scale=max(.22,light)*ao[ind]
            r,g1,b=rgb
            r=(r+(173-r)*wash)*(1-rust)+rust*106
            g1=(g1+(137-g1)*wash)*(1-rust)+rust*60
            b=(b+(98-b)*wash)*(1-rust)+rust*35
            buf[idx*4]=min(1,scale*r/255)
            buf[idx*4+1]=min(1,scale*g1/255)
            buf[idx*4+2]=min(1,scale*b/255)
            rb[idx]=clamp(base+.052*m+.034*q+.041*p+.028*f+.041*rust+.03*wash)
            x+=xx;y+=xy;z+=xz
    # Extrude the outermost texels to keep bilinear sampling inside this island.
    for j in range(-c.pad,h+c.pad):
        row=(c.Y+j)*S+c.X
        src=(c.Y+max(0,min(h-1,j)))*S+c.X
        if row!=src:
            buf[row*4:(row+w)*4]=buf[src*4:(src+w)*4]
            rb[row:row+w]=rb[src:src+w]
        for k in range(c.pad):
            for p,q in ((row-1-k,row),(row+w+k,row+w-1)):
                buf[p*4:p*4+4]=buf[q*4:q*4+4];rb[p]=rb[q]
def baked_image(name,size,data,raw=False):
    im=bpy.data.images.new(name,width=size,height=size,alpha=False)
    if raw:im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data)
    im.update()
    im.pack()
    return im
def bake(charts):
    buf=array('f',[.41,.385,.316,1])*(S*S)
    rb=array('f',[.87])*(S*S)
    rand=random.Random(6234)
    for i,c in enumerate(charts):
        if i%700==0:log('Baking',i,c.part.name)
        paint(c,buf,rb,rand)
    col=baked_image('Muster_Albedo',S,buf)
    del buf
    # Roughness goes in G. glTF specifies that metallic is read from B.
    data=array('f',[1.0])*(S*S)
    for j in range(0,S,2):
        for i in range(0,S,2):
            a=j*S+i
            data[j*S+i*2+1]=(rb[a]+rb[a+1]+rb[a+S]+rb[a+S+1])*.25
    rm=baked_image('Muster_Roughness',S//2,data,True)
    for name in mnames:
        mat=bpy.data.materials[name]
        nt=mat.node_tree; bs=nt.nodes.get('Principled BSDF')
        tex=nt.nodes.new('ShaderNodeTexImage');tex.image=col;tex.location=(-550,408)
        nt.links.new(tex.outputs[0],bs.inputs['Base Color'])
        tex=nt.nodes.new('ShaderNodeTexImage');tex.image=rm;tex.location=(-660,-70)
        sep=nt.nodes.new('ShaderNodeSeparateColor');sep.location=(-325,-97)
        nt.links.new(tex.outputs[0],sep.inputs[0]);nt.links.new(sep.outputs[1],bs.inputs['Roughness'])
    log('Atlas complete')
def export():
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(OUT),export_format='GLB',export_apply=True,
        export_image_format='JPEG',export_jpeg_quality=86,export_image_quality=86,
        export_yup=True,export_materials='EXPORT',export_cameras=False,
        export_lights=False,export_animations=False,export_texcoords=True,
        export_normals=True,export_vertex_color='NONE')
    log('Wrote',OUT.name,OUT.stat().st_size)


def studio():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=5 if DRAFT else 8
    sc.cycles.max_bounces=3
    sc.cycles.diffuse_bounces=1
    sc.cycles.use_denoising=True
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.resolution_percentage=100
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.world=bpy.data.worlds.new('Sky')
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.77,.866,1.0,1.0)
    bg.inputs[1].default_value=.61
    sun=bpy.data.lights.new('Sun','SUN')
    sun.energy=4.35;sun.angle=.076;sun.color=(1,.89,.735)
    lamp=bpy.data.objects.new('Sun',sun)
    bpy.context.collection.objects.link(lamp)
    lamp.rotation_euler=V((.494,.48,-1)).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.cameras.new('Camera')
    cam.type='ORTHO'
    sc.camera=bpy.data.objects.new('Camera',cam)
    bpy.context.collection.objects.link(sc.camera)
    a=math.radians(31); el=math.radians(50)
    axis=V((sin(a)*cos(el),-cos(a)*cos(el),sin(el)))
    sc.camera.location=axis*12+V((0,0,.494))
    sc.camera.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    # preview-only desert floor
    bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,-.002))
    ground=bpy.context.object
    mat=bpy.data.materials.new('Desert studio')
    ground.data.materials.append(mat)
    nt=mat.node_tree;bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=1
    def node(t):return nt.nodes.new('ShaderNode'+t)
    def link(a,b):nt.links.new(a,b)
    tc=node('TexCoord').outputs['Object']
    def tex(freq):
        m=node('TexNoise')
        m.inputs['Scale'].default_value=freq
        m.inputs['Detail'].default_value=7
        m.inputs['Roughness'].default_value=.69
        link(tc,m.inputs[0])
        return m.outputs['Fac']
    a=tex(2.7);b=tex(152)
    mix=node('MixRGB');mix.inputs[0].default_value=.39
    link(a,mix.inputs[1]);link(b,mix.inputs[2])
    ramp=node('ValToRGB');ramp.color_ramp.elements[0].position=.218
    ramp.color_ramp.elements[0].color=(.193,.126,.072,1)
    ramp.color_ramp.elements[1].position=.79
    ramp.color_ramp.elements[1].color=(.547,.405,.242,1)
    link(mix.outputs[0],ramp.inputs[0]);link(ramp.outputs[0],bs.inputs[0])
    bump=node('Bump');bump.inputs['Strength'].default_value=.28
    bump.inputs['Distance'].default_value=.0028
    link(b,bump.inputs['Height']);link(bump.outputs['Normal'],bs.inputs['Normal'])
    return sc
def preview():
    sc=studio()
    def render(name,w,h,size):
        sc.camera.data.ortho_scale=size
        sc.render.resolution_x=w;sc.render.resolution_y=h
        sc.render.filepath=str(HOME/name)
        bpy.ops.render.render(write_still=True)
    items=bpy.data.objects
    for k in ('Scaffold','Rubble'):items[k].hide_render=True
    render('preview.png',1120 if DRAFT else 1600,960 if DRAFT else 1372,4.84)
    if 'Rubble' in items:
        dx=sc.camera.rotation_euler.to_matrix() @ V((4.32,0,0))
        items['Building'].location=-dx
        items['Rubble'].location=dx
        for k in ('Scaffold','Rubble'):items[k].hide_render=False
        render('preview-states.png',1860 if DRAFT else 3000,600 if DRAFT else 968,13.68)

def fmt(point):
    return '('+', '.join(f'{0 if abs(v)<1e-6 else v:.4f}' for v in point)+')'
def check():
    # Run in a second, factory-startup process. Measurements below are taken
    # from imported mesh vertices, with transforms and child offsets applied.
    clear()
    raw=OUT.read_bytes()
    assert raw[:4]==b'glTF'
    doc=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
    print('Embedded images:',[(a.get('name'),a.get('mimeType')) for a in doc['images']])
    print('GLB node transforms:',[(a['name'],a.get('translation',[0,0,0])) for a in doc['nodes']])
    bpy.ops.import_scene.gltf(filepath=str(OUT))
    bpy.context.view_layer.update()
    obs={a.name:a for a in bpy.context.scene.objects}
    expected={'SovietMusterHall':None,'Building':'SovietMusterHall','Door':'Building','Smoke':'Building','Scaffold':'SovietMusterHall','Rubble':'SovietMusterHall'}
    tris={};rows=[];parents={};mats=set()
    for name,parent in expected.items():
        a=obs[name]
        parents[name]=a.parent.name if a.parent else None
        tris[name]=t=len(a.data.loop_triangles) if a.type=='MESH' else 0
        point=a.matrix_world.translation
        print(name,'parent',parents[name],t,'triangles, world origin',fmt(point))
        rows.append(f'| `{name}` | '+(f'`{parents[name]}`' if parent else '—')+f' | {t:,} | {fmt(point)} |')
        if t:
            mats.update(m.name for m in a.data.materials)
            assert len(a.data.uv_layers)==1
    def bounds(names):
        pts=[a.matrix_world@v.co for a in obs.values() if a.name in names and a.type=='MESH' for v in a.data.vertices]
        return [V(tuple(fn(v[i] for v in pts) for i in range(3))) for fn in (min,max)]
    lines=[]
    for label,names in [('Finished',('Building','Door')),('Scaffold',('Scaffold',)),('Rubble',('Rubble',)),('All nodes',obs)]:
        lo,hi=bounds(names)
        print(label,'bounds',fmt(lo),fmt(hi),'size',fmt(hi-lo))
        lines.append(f'| {label} | {fmt(lo)} | {fmt(hi)} |')
    total=sum(tris.values())
    images=[tuple(im.size) for im in bpy.data.images if im.type=='IMAGE']
    print('Triangles:',total,'Materials:',sorted(mats),'Size:',len(raw),'bytes. Resolutions:',images)
    # Measure the first visible surface (including overlaps) in plan view.
    vs=[];fs=[];mask=[]
    for name in ('Building','Door'):
        a=obs[name];mesh=a.data
        for poly in mesh.polygons:
            fs.append([len(vs)+k for k in poly.vertices])
            mask.append(mesh.materials[poly.material_index].name=='TeamColor')
        vs.extend([a.matrix_world@v.co for v in mesh.vertices])
    ray=BVHTree.FromPolygons(vs,fs,all_triangles=True).ray_cast
    hits=team=0
    for j in range(480):
        for i in range(480):
            ind=ray(((i-239.5)/160,(j-239.5)/160,2.2),(0,0,-1))[2]
            if ind!=None:hits+=1;team+=int(mask[ind])
    share=team/hits*100
    print(f'TeamColor: {share:.3f}% of visible overhead area')
    rim=set(tuple(v) for v in vs if abs(v.z-TOP)<.00001)
    centre=sum(map(V,rim),V())/len(rim)
    print('Centre of chimney lip',fmt(centre))
    assert (centre-obs['Smoke'].matrix_world.translation).length<.00001
    assert (V(DOOR)-obs['Door'].matrix_world.translation).length<.00001
    assert set(obs)==set(expected) and parents==expected
    assert len(raw)<5000000 and 8000<=total<=16000 and 8<=share<=12
    assert total==sum(doc['accessors'][p['indices']]['count']//3 for m in doc['meshes'] for p in m['primitives'])
    assert mats==set(mnames) and len(doc['materials'])<=6
    assert not doc.get('cameras') and not doc.get('animations')
    assert sorted(images)==[(1024,1024),(2048,2048)]
    assert len(doc['images'])==2 and all(a['mimeType']=='image/jpeg' and 'bufferView' in a for a in doc['images'])
    assert abs(lo.x+1.5)<1.e-6 and abs(lo.y+1.5)<1.e-6 and abs(lo.z)<1.e-6
    assert abs(hi.x-1.5)<1.e-6 and abs(hi.y-1.5)<1.e-6 and abs(hi.z-TOP)<1.e-6
    assert all((a-b).length<1.e-6 for a,b in zip(bounds(('Building','Door')),(lo,hi)))
    notes=f"""# Soviet Muster Hall

The GLB contains **{total:,} triangles** and weighs **{len(raw):,} bytes** ({len(raw)/1e6:.2f} MB). The closed, finished state uses {tris['Building']+tris['Door']:,} triangles.

## Imported hierarchy

Coordinates in this table are Blender world coordinates in tiles, with Z up. The three states share the ground-centre pivot. The front faces Blender −Y and glTF +Z.

| Node | Parent | Triangles | Origin (X, Y, Z) |
| --- | --- | ---: | --- |
{chr(10).join(rows)}

`Door` is a closed single leaf. Its local origin lies on the left end of the slide line at the sill. The intended opening motion retracts it vertically into a slot below the sill along Blender −Z (glTF −Y). `Smoke` is an empty centred on the upper lip of the open exhaust. Their respective glTF coordinates are {fmt((DOOR[0],DOOR[2],-DOOR[1]))} and {fmt((SX,TOP,-SY))}.

For a finished hall, show `Building` and its children. During construction or after destruction, hide that subtree and show only the corresponding sibling. The GLB includes all states at the origin. An ordinary viewer may display all three together.

## Bounds after re-import

The finished model and the complete file both measure 3.000 × 3.000 × {TOP:.3f} tiles in Blender. The corresponding glTF size is 3.000 × {TOP:.3f} × 3.000. The roof is 1.080 tiles above the ground.

| State | Minimum (X, Y, Z) | Maximum (X, Y, Z) |
| --- | --- | --- |
{chr(10).join(lines)}

## Surfaces

The six materials are {', '.join('`'+t+'`' for t in mnames)}. All meshes use one atlas layout. The file embeds a 2048 × 2048 sRGB base-colour JPEG and a 1024 × 1024 linear roughness JPEG with roughness in green. The script bakes procedural weathering and short-range ambient occlusion directly into the atlas, with independent occlusion for each state.

`TeamColor` covers **{share:.2f}%** of the visible finished model in plan view ({team:,} of {hits:,} surface hits on a 480 × 480 ray grid). Its weathered grey panels and stack bands are ready for a multiplicative tint.

## Rebuild and verification

Run `/opt/homebrew/bin/blender -b --factory-startup --python build.py` in this folder. The script starts a fresh Blender process to re-import the GLB, measure it, verify the hierarchy and textures, write this report, and render the actual exported meshes. To repeat just the audit, append ` -- --verify`.

The previews use an orthographic camera looking down 50° from the front right. The sandy ground, lighting and separation of the states are preview-only. The asset has no authored animation. Door motion, state switching, smoke and army tint are left to the game. No requested deliverable was omitted.
"""
    (HOME/'NOTES.md').write_text(notes,encoding='utf8')
    print('Import checks passed.')

if __name__=='__main__' and '--verify' in sys.argv:
    check()
    if '--render-import' in sys.argv:preview()
elif __name__=='__main__': 
    clear()
    init_materials()
    root=empty('SovietMusterHall')
    parts=make_finished()
    parts.extend((scaffold(),rubble()))
    if not DRAFT:
        bake(pack(parts))
        export()
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(HOME/'build.py'),'--','--verify','--render-import'],check=True)
    else:preview()
