"""Rebuild the three Paris street wrecks, then audit and photograph the GLBs.
Run with Blender 5.3.1, -b --factory-startup --python build_cars.py
"""
import bpy
from mathutils import Vector, Matrix, noise
from math import sin, cos, pi, radians, sqrt, ceil, floor, exp, hypot
from array import array
from pathlib import Path
from types import SimpleNamespace
from collections import defaultdict
import json
import os
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
N = 1024
SPECS = {
    'A': (1.30, .62, .45, 2.25, 'Hatchback with a sprung, twisted bonnet and exposed engine bay'),
    'B': (1.45, .65, .43, 1.8, 'Saloon with collapsed roof skin and the right rear door torn away'),
    'C': (1.45, .66, .62, 2.4, 'Panel van with a sagging rear door and an empty load bay'),
}
def name(k):
    return 'Paris_CarWreck' + k
def file(k):
    return 'car-wreck-' + k.lower() + '.glb'
def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'NONE'
    noise.seed_set(812)

# Construction coordinates are (lateral, forward, up). Convert to Blender
# (lateral, -forward, up) once, when assembling the tilted shell.
V = Vector
UP, DOWN, FRONT, BACK = (0,0,1), (0,0,-1), (0,1,0), (0,-1,0)
def side(s):
    return (s,0,0)
def lerp(a,b,t):
    return a + (b-a)*t
def mix(a,b,t):
    return tuple(lerp(v,w,t) for v,w in zip(a,b))
def clamp(a):
    return max(0., min(a,1.))
def band(a,b,x):
    return clamp((x-a)/(b-a))

class Shell:
    def __init__(self,k):
        self.k = k
        self.length, self.limit, self.cap, angle, _ = SPECS[k]
        self.roll = radians(angle)
        self.faces = []
        self.charts = defaultdict(list)
        self.w, self.front, self.back, self.top, self.frontax, self.backax, self.arch = {
            'A': (.274,.650,-.650,.245,.412,-.414,.111),
            'B': (.287,.725,-.725,.228,.459,-.464,.112),
            'C': (.289,.655,-.595,.255,.409,-.380,.117),
        }[k]
        self.roof, self.post, self.glass, self.roofF, self.roofB, self.eave, self.pillar = {
            'A': (.428,.305,-.602,.078,-.445,.210,-.115),
            'B': (.400,.328,-.497,.114,-.262,.221,-.044),
            'C': (.577,.335,-.595,.123,-.595,.252,.018)
        }[k]
        self.r = self.w-.020
        self.s = self.top-.022
        self.endwidth = self.w-.055
        self.ground = .066
        self.rim = {'A':.072,'B':.075,'C':.079}[k]
        self.fixed = False
        self.wheels = []
        self.seed = {'A':3.6,'B':13.7,'C':25.5}[k]

    def face(self, pts, finish='skin', aim=UP, chart=None, axes=None):
        # Charts on the same sheet of metal share their projected coordinates.
        # Individual bevels and small fittings use local planes.
        p = [V(q) for q in pts]
        n = (p[1]-p[0]).cross(p[2]-p[0])
        if n.length < .00000001:
            raise ValueError((pts,finish))
        if n.dot(V(aim))<0:
            p.reverse()
            n.negate()
        if axes is None:
            u = max((b-a for a,b in zip(p,p[1:]+p[:1])),key=lambda d:d.length).normalized()
            v = n.normalized().cross(u)
            uv = [(q.dot(u),q.dot(v)) for q in p]
        else:
            uv = [(q[axes[0]],q[axes[1]]) for q in p]
        f = SimpleNamespace(pts=p,finish=finish,uv=uv,fixed=self.fixed)
        self.charts[chart if chart is not None else len(self.faces)].append(f)
        self.faces.append(f)

    def strip(self, lo, hi, finish, aim, chart=None, axes=None, loop=False):
        for i in range(0 if loop else 1,len(lo)):
            self.face([lo[i-1],lo[i],hi[i],hi[i-1]],finish,aim,chart,axes)

    def box(self, c, dims, finish, tilt=0, twist=0, omit=()):
        rot = Matrix.Rotation(tilt,3,'X') @ Matrix.Rotation(twist,3,'Z')
        corners = [(-1,-1),(1,-1),(1,1),(-1,1)]
        for axis in range(3):
            for sign in (-1,1):
                if (axis,sign) in omit:
                    continue
                ring=[]
                direction = V((0,0,0))
                direction[axis]=sign
                for j,k in corners:
                    a=direction.copy()
                    a[(axis+1)%3]=j
                    a[(axis+2)%3]=k
                    ring.append(rot @ V(tuple(a[i]*dims[i]*.5 for i in range(3))) + V(c))
                self.face(ring,finish,rot @ direction)

    def build(self):
        for sign in (-1,1):
            self.flank(sign)
        self.ends()
        self.bonnet()
        self.cabin()
        self.inside()
        if self.k=='C':
            self.cargo()
        self.fixed=True
        for s in (-1,1):
            for i,y in enumerate((self.frontax,self.backax)):
                self.wheel(s,y,i)
        print('Geometry',self.k,sum(len(f.pts)-2 for f in self.faces),'triangles,',len(self.charts),'charts',flush=True)

    def flank(self,s):
        w,z,h,r,t = self.w,self.ground,self.s,self.arch,self.top
        out=side(s)
        def p(f,b,x=w):
            return (s*x,f,b)
        def sheet(v,tag='skin',g='side'):
            self.face(v,tag,out,(s,g),(1,2))
        # Rolled edges around the six-sided arch, a dark inner tub behind each wheel.
        for m,y in enumerate((self.frontax,self.backax)):
            def arc(radius,x):
                return [p(y+radius*cos(i*pi/6),z+radius*sin(i*pi/6),x) for i in range(7)]
            lip=arc(r+.010,w)
            edge=arc(r,w+.007)
            well=arc(r,w-.066)
            for i in range(6):
                a,b=lip[i],lip[i+1]
                sheet([a,b,p(b[1],h),p(a[1],h)])
                sheet([a,b,edge[i+1],edge[i]],'lip')
                self.face([edge[i],edge[i+1],well[i+1],well[i]],'well',DOWN)
            for i in range(1,6):
                self.face([well[0],well[i],well[i+1]],'well',out,(s,'tub',m),(1,2))
        # Nose and tail corners fold back around the lamp pockets.
        for d,limit,ax in [(1,self.front,self.frontax),(-1,self.back,self.backax)]:
            l=ax+d*(r+.010)
            b=limit-d*.055
            a=self.endwidth
            sheet([p(l,z),p(b,z+.006),p(b,h),p(l,h)])
            self.face([p(b,z+.006),p(limit,z+.019,a),p(limit,h,a),p(b,h)],'skin',(s,d,0))
            self.face([p(b,h),p(limit,h,a),p(limit,t,a),p(b,t,self.r)],'lip',(s,d,1))
        # Buckled sheet at the centre of the doors. Leave the entire rear door
        # aperture in B open, from the rain channel down to the sill.
        rear = self.backax+r+.010
        fore = self.frontax-r-.010
        out0=rear
        missing=(self.k=='B' and s==1)
        if missing:
            out0=self.pillar+.012
            self.box((w-.024,(out0+rear)/2,z+.012),(.047,out0-rear,.024),'rail')
            for y in (rear+.005,out0-.005):
                self.box((w-.025,y,(h+z)*.5),(.05,.012,h-z),'rim',omit=((2,-1),))
        seams = [out0,fore]
        if self.k=='B' and not missing:
            seams.insert(1,self.pillar)
        if self.k=='C':
            seams.insert(1,self.pillar)
        for j,(b,a) in enumerate(zip(seams,seams[1:])):
            low=z+.025
            sheet([p(b,z,w-.009),p(a,z,w-.009),p(a,low),p(b,low)],'sill')
            crest=h-.025
            sheet([p(b,crest),p(a,crest),p(a,h),p(b,h)],'doors')
            ring=[p(b,low),p(a,low),p(a,crest),p(b,crest)]
            if j==len(seams)-2:
                dent=p(lerp(b,a,.41 if s>0 else .67),lerp(low,crest,.56),w-(.033 if s>0 else .015))
                for i in range(4):
                    sheet([ring[i-1],ring[i],dent],'doors')
            else:
                sheet(ring,'doors')
        for a,b in ([(self.back+.055,rear),(out0,self.front-.055)] if missing else [(self.back+.055,self.front-.055)]):
            self.face([p(a,h),p(b,h),p(b,t,self.r),p(a,t,self.r)],'belt',(s,0,1))
        # Closed inner door returns block sight lines through the floor.
        # Keep the torn-away door bay open above its lower sill.
        left=max(out0,self.backax+r)
        right=self.frontax-r
        inner=w-.039
        self.face([p(left,t,self.r),p(right,t,self.r),p(right,t-.009,inner),p(left,t-.009,inner)],'rubber',UP)
        self.face([p(left,t-.009,inner),p(right,t-.009,inner),p(right,.075,inner),p(left,.075,inner)],'dash',side(-s))
        self.face([p(rear,z,w-.009),p(fore,z,w-.009),p(fore,.075,inner),p(rear,.075,inner)],'well',DOWN)
        for f in (left,right):
            self.face([p(f,t,self.r),p(f,t-.009,inner),p(f,.075,inner),p(f,.075,w-.009)],'well',FRONT)
        for f in {'A':[-.072],'B':([.007] if missing else [-.262,.007]),'C':[.069]}[self.k]:
            self.box(p(f,h-.021,w+.004),(.010,.054,.009),'hardware',twist=.025,omit=((0,-s),(2,-1)))
        # One damaged mirror survives.
        if s>0:
            self.box(p(self.post-.046,t+.007,w+.003),(.047,.045,.024),'iron',tilt=.16,twist=-.22,omit=((0,-1),))

    def wheel(self,s,y,i):
        # No tyres. Slumped suspension takes up the roll so all four steel
        # flanges rest on the pavement. A baked dish includes the lug holes.
        r=self.rim
        x=(self.w-.021)*s
        rot=Matrix.Rotation(radians((5 if s>0 else -7) if not i else -2),3,'Z') @ Matrix.Rotation(radians(s*(3 if i else -4)),3,'Y')
        def ring(dx,rad):
            return [rot @ V((dx*s,rad*sin(j*pi/6),rad*cos(j*pi/6))) + V((x,y,0)) for j in range(12)]
        a,b,c=ring(-.032,r),ring(.020,r),ring(.013,r*.82)
        dz=-min(p.z for p in a+b)
        for p in a+b+c:
            p.z+=dz
        hub = rot @ V((.013*s,0,0)) + V((x,y,dz))
        idx=len(self.wheels)
        self.wheels.append((hub,rot.inverted(),r))
        for j in range(12):
            self.face([a[j-1],a[j],b[j],b[j-1]],'barrel',b[j]-hub)
            self.face([b[j-1],b[j],c[j],c[j-1]],'rim',side(s),('wheel',idx),(1,2))
            self.face([c[j-1],c[j],hub],'disc'+str(idx),side(s),('wheel',idx),(1,2))

    def ends(self):
        # Blank, broken fascias. No registration recesses, lettering or badges.
        w,a,t=self.w,self.endwidth,self.top
        for d,y in [(1,self.front),(-1,self.back)]:
            aim=(0,d,0)
            def p(x,h,depth=0):
                return (x,y-d*depth,h)
            def panel(l,r,b,u,finish,depth=0):
                self.face([p(l,b,depth),p(r,b,depth),p(r,u,depth),p(l,u,depth)],finish,aim)
            z=self.ground+.019
            l=t-({'A':.081,'B':.064,'C':.093}[self.k] if d==1 else .070)
            h=t-.017
            cargo_end=self.k=='C' and d<0
            if cargo_end:
                panel(-a,a,z,.144,'iron')
            else:
                panel(-a,a,z,l,'apron')
                panel(-a,a,h,t,'lip')
            # A bent bumper, with a visible top return.
            xs=[-a,-a*.5,a*.49,a]
            sag=[.004,.006,-.002,-.012]
            pull=[.004,.018,.017,.003]
            if d>0 and self.k=='B':
                sag=[.003,-.004,-.020,-.045]
                pull=[.004,.015,.027,.051]
            low=[p(x,z+.009+o,-q) for x,o,q in zip(xs,sag,pull)]
            high=[(x,f,b+(.045 if self.k=='C' else .037)) for x,f,b in low]
            self.strip(low,high,'iron',aim)
            self.strip(high,[p(x,b) for x,f,b in high],'rim',UP)
            for j in (0,-1):
                self.face([low[j],high[j],p(xs[j],high[j][2]),p(xs[j],low[j][2])],'iron',side(-1 if j==0 else 1))
            if cargo_end:
                continue
            split=a*{'A':.46,'B':.60,'C':.68}[self.k]
            if d==-1:
                panel(-split,split,l,h,'skin')
            else:
                panel(-split,split,l,h,'radiator',.011)
                self.face([p(-split,l),p(split,l),p(split,l,.011),p(-split,l,.011)],'iron',UP)
                self.face([p(-split,h),p(split,h),p(split,h,.011),p(-split,h,.011)],'iron',DOWN)
                if self.k=='C':
                    for dz in (.024,.046):
                        self.face([p(-split,l+dz),p(.044,l+dz-.008),p(.043,l+dz-.001),p(-split,l+dz+.007)],'rail',FRONT)
                        self.face([p(.044,l+dz-.008),p(split,l+dz),p(split,l+dz+.007),p(.043,l+dz-.001)],'rail',FRONT)
            for s in (-1,1):
                # Recessed sockets with mismatched, soot-darkened reflector remnants.
                mouth=[p(s*split,l),p(s*a,l),p(s*a,h),p(s*split,h)]
                cavity=[p(s*(split+.009),l+.006,.025),p(s*(a-.008),l+.010,.025),
                        p(s*(a-.006),h-.004,.025),p(s*(split+.009),h-.006,.025)]
                self.strip(mouth,cavity,'iron',aim,loop=True)
                self.face(cavity,'socket' if s==1 else 'well',aim)
                if s==1 and d==1:
                    self.face([mouth[1],mouth[2],mix(cavity[0],cavity[2],.46)],'shard',aim)
                if d==1:
                    self.face([p(s*split,l),p(s*split,h),p(s*split,h,.011),p(s*split,l,.011)],'iron',side(-s))
        self.face([(-w+.037,self.back+.007,.075),(w-.037,self.back+.007,.075),
                   (w-.037,self.front-.007,.075),(-w+.037,self.front-.007,.075)],'well',DOWN)

    def bonnet(self):
        t,a,r,f,p=self.top,self.endwidth,self.r,self.front,self.post
        sprung=self.k=='A'
        half=a-.024
        for s in (-1,1):
            self.face([(s*half,p,t),(s*r,p,t),(s*r,f-.055,t),(s*half,f,t)],'shoulder',UP,('deck',s),(0,1))
            self.face([(s*r,f-.055,t),(s*a,f,t),(s*half,f,t)],'lip',UP,('deck',s),(0,1))
            if self.k!='C':
                g,y=self.glass,self.back
                self.face([(s*r,g,t),(s*r,y+.055,t),(s*a,y,t),(s*half,g,t)],'shoulder')
        if self.k!='C':
            # Boot lid or lower hatch, slightly out of square.
            low=[(-a,y,t),(0,y,t+.006),(a,y,t)]
            high=[(-half,g,t),(0,g,t+.012),(half,g,t)]
            self.strip(low,high,'trunk',UP,'boot',(0,1))
            self.face([low[0],low[1],low[2]],'iron',BACK)
            self.face([high[0],high[1],high[2]],'iron',FRONT)
        if sprung:
            self.box((0,(f+p)*.5,t-.085),(2*half,f-p,.036),'well',omit=((2,-1),))
            for s in (-1,1):
                self.face([(s*half,p,t),(s*half,f,t),(s*half,f,t-.092),(s*half,p,t-.092)],'iron',side(-s))
            self.box((-.023,.483,.213),(.228,.186,.093),'engine',tilt=.06,twist=-.12,omit=((2,-1),))
            self.box((.114,.55,.213),(.092,.114,.046),'iron',omit=((2,-1),))
            self.box((-.04,.595,.211),(.254,.025,.066),'radiator',tilt=-.12,omit=((2,-1),))
        # Three transverse folds set the bonnet's silhouette.
        grid=[]
        for j,v in enumerate([0,.57,1]):
            row=[]
            for i,u in enumerate([-1,-.69,.08,.73,1]):
                x=half*u
                y=lerp(p,f-(.049 if sprung else 0),v)
                z=t+(.003 if i in (0,4) else .012)
                if sprung:
                    z+=v*(.132-.028*u)
                    if j==1 and i in (1,2):
                        z+=.014
                    if j==2 and i in (2,3):
                        z-=.032
                        y-=.011
                elif j==1 and i in (2,3):
                    z-=.031 if self.k=='B' else .016
                row.append((x,y,z))
            grid.append(row)
        for i in (1,2):
            self.strip(grid[i-1],grid[i],'hood',UP,'hood',(0,1))
        for i in (0,-1):
            edge=[row[i] for row in grid]
            self.strip(edge,[(x,y,z-.011) for x,y,z in edge],'rim',side(1 if i else -1))
        self.strip(grid[-1],[(x,y+.001,z-.013) for x,y,z in grid[-1]],'lip',FRONT)
        self.face([(-r,p,t),(-r,p,.078),(r,p,.078),(r,p,t)],'well',BACK)

    def cabin(self):
        k,t,r,e=self.k,self.top,self.r,self.eave
        h,p,g,a,b,m=self.roof,self.post,self.glass,self.roofF,self.roofB,self.pillar
        # A separate profile for each transverse station. The saloon roof has
        # a crushed right cant rail and a deep asymmetric, creased basin.
        if k=='A':
            rows=[(a,[37,20,16,20,37]),(.01,[23,5,0,5,23]),(-.187,[20,4,1,11,25]),
                  (-.37,[28,10,9,10,28]),(b,[49,33,29,33,49])]
        elif k=='B':
            rows=[(a,[25,13,9,13,25]),(.052,[19,3,25,17,22]),
                  (-.061,[21,28,109,75,67]),(-.170,[26,8,50,100,41]),(b,[32,16,14,17,31])]
        else:
            rows=[(a,[35,20,17,20,35]),(.043,[21,4,2,4,21]),
                  (m,[19,3,1,3,19]),(-.276,[19,3,7,11,22]),(b,[21,6,4,6,21])]
        roof=[]
        for j,(y,heights) in enumerate(rows):
            row=[]
            for i,(u,z) in enumerate(zip((-1,-.78,0,.78,1),heights)):
                x=u*e
                if k=='B' and j in (2,3) and i in (2,3):
                    x+=.028 if j==2 else -.029
                row.append((x,y,h-z*.001))
            roof.append(row)
        for j in range(1,len(roof)):
            self.strip(roof[j-1],roof[j],'roof',UP,'roof',(0,1))
        def lowered(r,d=.014):
            return [(x,y,z-d) for x,y,z in r]
        for j,d in [(0,1),(-1,-1)]:
            self.strip(roof[j],lowered(roof[j],.019),'rail',(0,d,0),('header',d),(0,2))
        for s in (-1,1):
            out=side(s)
            edge=[row[-1 if s>0 else 0] for row in roof]
            self.strip(edge,lowered(edge),'rail',out,('rail',s),(1,2))
            # Windshield frame and the thin, charred seal along each pillar.
            lb=(s*r,p,t)
            lt=edge[0]
            rb=(s*r,p-.044,t)
            rt=(s*e,a-.034,lt[2]-.007)
            ib=(s*(r-.026),p,t)
            it=(s*(e-.024),a,lt[2]-.008)
            self.face([lb,lt,rt,rb],'frame',out)
            self.face([lb,lt,it,ib],'frame',FRONT)
            self.face([ib,it,rt,rb],'rubber',side(-s))
            # B post, leaning with the rail.
            def rail(y):
                for v,w in zip(edge,edge[1:]):
                    if w[1]<=y<=v[1]:
                        return mix(v,w,(y-v[1])/(w[1]-v[1]))
                return edge[-1]
            dx=.018 if k!='C' else .016
            if k!='C':
                bo=[(s*r,m+dx,t),(s*r,m-dx,t)]
                up=[rail(m+dx),rail(m-dx)]
                self.face(bo+up[::-1],'frame',out)
                for j in (0,1):
                    self.face([bo[j],up[j],(s*(e-.018),up[j][1],up[j][2]-.01),
                               (s*(r-.017),bo[j][1],t)],'rubber',(0,1-2*j,0))
                end=edge[-1]
                q=.095 if k=='A' else .145
                tail=(s*r,g,t)
                upper=rail(b+.066)
                self.face([end,tail,(s*r,g+q,t),upper],'frame',out)
                self.face([tail,end,(s*(e-.028),b,end[2]-.011),(s*(r-.03),g,t)],'frame',BACK)
                self.face([upper,(s*r,g+q,t),(s*(r-.020),g+q,t),(s*(e-.021),b+.066,upper[2]-.01)],'iron',FRONT)
            # Small surviving triangles of smoked glass, the apertures stay open.
            def shard(origin,v,w):
                self.face([origin,v,w],'shard',(s,.2,.1))
            shard(rb,mix(rb,rt,.33 if s==-1 else .19),mix(rb,(s*r,m,t),.26))
            shard(ib,mix(ib,it,.27 if s>0 else .49),mix(ib,(-ib[0],p,t),.12))
            if k!='C':
                shard((s*r,g+q,t),mix((s*r,g+q,t),upper,.32),(s*r,g+q+.045,t))
                shard((s*(r-.03),g,t),(s*(r-.106),g,t),mix((s*(r-.03),g,t),(s*(e-.028),b,end[2]-.011),.25))
        if k=='C':
            # Pressed roof stiffeners. Their feet track the damaged sheet.
            for x in [-.13,0,.13]:
                line=[]
                for row in roof[2:]:
                    i=1 if x<0 else 2
                    v,w=row[i],row[i+1]
                    line.append(mix(v,w,(x-v[0])/(w[0]-v[0])))
                line[0]=mix(line[0],line[1],.09)
                line[-1]=mix(line[-1],line[-2],.09)
                top=[(x,y,z+.008) for x,y,z in line]
                for s in (-1,1):
                    self.strip([(x+s*.014,y,z-.001) for x,y,z in line],top,'rib',(s,0,1))
                for i in (0,-1):
                    x,y,z=line[i]
                    self.face([(x-.014,y,z-.001),(x+.014,y,z-.001),top[i]],'lip',FRONT if i==0 else BACK)

    def inside(self):
        p,r,t,k=self.post,self.r,self.top,self.k
        # Deep cabin, dash, scorched cushions and the remains of two seat backs.
        self.box((0,p-.033,t-.038),(r*1.98,.082,.070),'dash',tilt=-.06,omit=((1,1),(2,-1)))
        # Charred instrument cowl and a bare steering hoop behind the dash.
        self.box((-.119,p-.044,t-.004),(.135,.057,.031),'iron',tilt=-.14,omit=((2,-1),(1,1)))
        centre=V((-.116,p-.101,t-.012))
        def hoop(rad,i):
            a=i*pi/5
            return centre+V((sin(a)*rad,-.57*cos(a)*rad,.82*cos(a)*rad))
        outer=[hoop(.061,i) for i in range(10)]
        inner=[hoop(.051,i) for i in range(10)]
        self.strip(outer,inner,'rim',BACK,loop=True)
        self.strip(outer,[p+V((0,.006,.004)) for p in outer],'iron',UP,loop=True)
        for i in (2,5,8):
            self.face([hoop(.054,i-.19),hoop(.054,i+.19),hoop(.013,i+1),hoop(.013,i-1)],'rail',BACK)
        self.box(centre+V((0,.017,0)),(.029,.049,.025),'iron',tilt=-.16,omit=((1,1),(2,-1)))
        sy=.12 if k=='C' else .047
        for s in (-1,1):
            x=s*.122
            self.box((x,sy,.119),(.177,.160,.065),'seat',omit=((2,-1),))
            self.box((x,sy-.070,.207),(.165,.054,.153),'seat',tilt=.20+s*.097,twist=.055*s,omit=((2,-1),))
            if k!='B' or s<0:
                self.box((x,sy-.09,.291 if k=='C' else .283),(.102,.044,.046),'fabric',tilt=.19,omit=((2,-1),))
        if k!='C':
            y=self.glass
            self.box((0,-.238,.119),(.453,.16,.065),'seat',omit=((2,-1),))
            self.box((0,-.322,.191),(.45,.063,.138),'fabric',tilt=.225,omit=((2,-1),))
            self.face([(-r,y,t),(r,y,t),(r,-.323,t-.013),(-r,-.323,t-.013)],'dash',UP)
        else:
            self.face([(-r,.018,t),(r,.018,t),(r,.018,.075),(-r,.018,.075)],'well',FRONT)

    def cargo(self):
        y,w,r,e,m,h,t=self.back,self.w,self.r,self.eave,self.pillar,self.roof,self.top
        # The load box is blank. Broad recessed stampings catch the skylight.
        for s in (-1,1):
            out=side(s)
            def q(f,z,x):
                return (x*s,f,z)
            rim=[q(m+.017,t,r),q(y+.055,t,r),q(y+.055,h-.026,e),q(m+.017,h-.022,e)]
            outer=[q(m-.011,t+.022,r-.001),q(y+.084,t+.022,r-.001),
                   q(y+.084,h-.053,e+.002),q(m-.011,h-.049,e+.002)]
            inner=[q(m-.022,t+.034,r-.011),q(y+.095,t+.034,r-.011),
                   q(y+.095,h-.065,e-.008),q(m-.022,h-.061,e-.008)]
            self.strip(rim,outer,'frame',out,('load',s),(1,2),True)
            self.strip(outer,inner,'rail',out,('load',s),(1,2),True)
            self.face(inner,'cargo',out,('load',s),(1,2))
            self.face([rim[1],q(y,t,self.endwidth),q(y,h-.021,e),rim[2]],'frame',(s,-.5,0))
            self.face([rim[0],rim[3],q(m+.017,h-.032,e-.018),q(m+.017,t,r-.02)],'iron',FRONT)
        # Rear door skins, recessed inner panels, scorched returns and hinges.
        # Swing the right leaf out about an almost vertical hinge and let it sag.
        for s in (-1,1):
            angle=radians(96 if s>0 else 0)
            ln=self.endwidth-.004
            z0=.146
            z1=h-.039
            def panel(u,v,depth=0):
                x=s*(self.endwidth-u*ln*cos(angle) + v*.015*(1-u)-depth*sin(angle))
                f=y-u*ln*sin(angle)+depth*cos(angle)
                z=lerp(z0,z1,v)-(.044*u if s>0 else 0)
                return x,f,z
            def border(a,b,d):
                return [panel(a,b,d),panel(1-a,b,d),panel(1-a,1-b,d),panel(a,1-b,d)]
            outside=border(0,0,0)
            ins=border(0,0,.020)
            normal=(s*sin(angle),-cos(angle),0)
            front=border(.073,.066,0)
            face=border(.101,.087,.005)
            self.strip(outside,front,'frame',normal,loop=True)
            self.strip(front,face,'rail',normal,loop=True)
            self.face(face,'cargo',normal)
            self.strip(outside,ins,'iron',UP,loop=True)
            if s>0:
                inside=border(.091,.085,.020)
                self.strip(ins,inside,'rim',(-1,0,0),loop=True)
                self.face(inside,'iron',(-1,0,0))
            for v in (.16,.83):
                self.box(panel(0,v),(.024,.026,.038),'iron',omit=((2,-1),(0,-s),(1,1)))
        self.face([(-.004,y,z0),(-.004,y,h-.032),(.008,y+.02,h-.032),(.008,y+.02,z0)],'iron',side(1))
        self.face([(-r,y+.055,.144),(-self.endwidth,y,.144),(self.endwidth,y,.144),(r,y+.055,.144)],'rail',UP)
        self.face([(-r,y+.055,.144),(r,y+.055,.144),(r,m,.144),(-r,m,.144)],'dash',UP)
        for s in (-1,1):
            x=s*(self.endwidth-.012)
            self.face([(x,y+.025,.144),(x,m,.144),(x,m,t),(x,y+.025,t)],'iron',side(-s))
            self.face([(x,y+.025,t),(x,m,t),(s*r,m,t),(s*r,y+.055,t)],'rail',UP)
            self.face([(x,y+.025,.144),(s*self.endwidth,y,.144),(s*self.endwidth,y,t),(x,y+.025,t)],'rail',BACK)
        self.face([(-e,y,h-.035),(e,y,h-.035),(e,y+.032,h-.035),(-e,y+.032,h-.035)],'iron',DOWN)

# UV packing and object-space painting. No external libraries or bake engine.
DENSITY = {'well':.40,'iron':.74,'rubber':.58,'seat':.67,'fabric':.79,
           'dash':.60,'engine':.74,'frame':1.03,'shard':.62,'barrel':.69,
           'hood':1.19,'roof':1.17,'doors':1.14,'cargo':1.17,'rim':1.09,
           'radiator':1.2,'trunk':1.21,'lip':.94,'skin':1.03}
def unwrap(car):
    charts=[]
    for group in car.charts.values():
        coords=[q for face in group for q in face.uv]
        x,y=map(min,zip(*coords))
        a,b=map(max,zip(*coords))
        res=max(DENSITY.get(f.finish,1.35 if f.finish.startswith('disc') else 1.) for f in group)
        charts.append(SimpleNamespace(faces=group,x=x,y=y,w=a-x,h=b-y,res=res,turn=a-x>b-y))
    charts.sort(key=lambda g:-max(g.h,g.w)*g.res)
    pad=4
    def pack(density):
        shelves=[]
        level=0
        for chart in charts:
            w=max(3,ceil(chart.w*chart.res*density))
            h=max(3,ceil(chart.h*chart.res*density))
            chart.pw,chart.ph=w,h
            if chart.turn:
                w,h=h,w
            w+=2*pad
            h+=2*pad
            if w>N:
                return False
            shelf=min((s for s in shelves if s[0]+w<=N and h<=s[2]),key=lambda s:s[2],default=None)
            if shelf is None:
                if level+h>N:
                    return False
                shelf=[0,level,h]
                shelves.append(shelf)
                level+=h
            chart.a,chart.b=shelf[0]+pad,shelf[1]+pad
            shelf[0]+=w
        return True
    lo,hi=5,1100
    while hi-lo>1:
        mid=(lo+hi)//2
        if pack(mid):
            lo=mid
        else:
            hi=mid
    assert pack(lo)
    for c in charts:
        for face in c.faces:
            face.tex=[]
            for u,v in face.uv:
                a=(u-c.x)/max(c.w,1.e-9)*c.pw
                b=(v-c.y)/max(c.h,1.e-9)*c.ph
                if c.turn:
                    a,b=b,c.pw-a
                face.tex.append((c.a+a,c.b+b))
    print(car.k,lo,'atlas pixels/tile before priority weighting',flush=True)

class Patina:
    # All colours here are byte sRGB paint values, varied at multiple scales.
    tones={'well':(24,22,21),'rubber':(30,28,26),'seat':(46,41,37),
           'fabric':(55,48,41),'dash':(38,35,32),'hardware':(65,58,51),
           'rail':(74,65,55),'iron':(49,45,40),'barrel':(65,57,48),
           'shard':(46,58,61),'socket':(56,51,43),'rim':(103,94,81),
           'engine':(63,58,51),'radiator':(31,29,27)}
    def __init__(self,car):
        self.car=car
        self.paint={'A':(103,127,140),'B':(155,136,107),'C':(175,170,155)}[car.k]
        self.seed=car.seed
        self.split={'A':(-.132,.256),'B':(-.337,-.044,.283),'C':(.018,.298,-.510)}[car.k]
        self.spots={'A':[(.152,.167,.30,.19),(-.084,-.27,.405,.145),(-.235,-.47,.206,.115)],
                    'B':[(.06,-.083,.392,.22),(-.21,.36,.238,.144),(.175,-.64,.187,.149)],
                    'C':[(.20,.235,.296,.173),(-.152,-.31,.53,.263),(.225,-.445,.29,.167)]}[car.k]

    def __call__(self,x,y,z,tag):
        car=self.car
        sd=self.seed
        # Rust islands, scale flaking off in brittle flakes, vertical rain tracks.
        grit=noise.noise((x*318+sd,y*318,z*318))
        grain=noise.fractal((x*38+sd,y*38,z*38),.83,2.13,4)
        stain=noise.fractal((x*7.4,y*7.4+sd,z*7.4),.71,2.06,5)
        rng=grain*23+grit*11
        if tag.startswith('disc'):
            origin,rot,r=car.wheels[int(tag[4:])]
            _,u,v=rot @ (V((x,y,z))-origin)
            u,v=u/r,v/r
            d=hypot(u,v)
            if d<.145:
                shade=43 if d<.104 else 97
            elif d<.34:
                shade=118-d*71
                if min((u-.232*cos(i*pi/2))**2+(v-.232*sin(i*pi/2))**2 for i in range(4))<.072**2:
                    shade=31
            elif d<.71:
                shade=82+(d-.35)*50
                if min((u-.555*cos(i*pi/4))**2+(v-.555*sin(i*pi/4))**2 for i in range(8))<.118**2:
                    shade=22
            else:
                shade=47+abs(.757-d)*372
            shade+=rng*.74
            return shade*1.11,shade*.96,shade*.79
        if tag in self.tones:
            c=self.tones[tag]
            shade=.94+stain*.39+rng*.010
            if tag=='radiator':
                shade+=.83 if (z*92)%1<.285 else -.31
                if (x*22)%1<.094:
                    shade+=.53
            elif tag=='engine':
                shade+=.36 if (x*38)%1<.26 else -.15
            elif tag=='socket':
                shade+=.38*sin(x*141+z*150)
            elif tag=='shard':
                shade=1+grain*.09+.21*sin((x+y-z)*26)
            elif tag=='seat':
                shade-=.26 if (x*26+.3)%1<.105 else 0
            elif tag=='rim':
                shade+=.03-grain*.08
            rust=band(.13,.6,stain+grain*.28) if tag in ('iron','rail','rim','barrel','engine') else 0
            return c[0]*shade+rust*22,c[1]*shade-rust*4,c[2]*shade-rust*13

        flakes=stain*.72+grain*.40+grit*.23
        bleed=noise.fractal((x*11.1+sd,y*10,z*11.7+1.5),.93,2.18,4)
        tide=noise.fractal((x*3.73+sd+9.4,y*3.9+1.4,z*4.6),.86,2.12,4)
        runs=noise.fractal((x*64+sd,y*64,z*6),.75,2,3)
        # Paint islands break down through a thin burnt umber transition.
        steel=clamp(.36+bleed*.95+stain*.34)
        base=(62+steel*39,54+steel*40,48+steel*42)
        oxide=band(.149,.428,bleed+.33*grain+.13*grit-.18*stain)
        c=mix(base,(129,76,45),oxide*.87)
        field=tide+flakes*.62-.08+bleed*.19
        c=mix(c,(105,65,40),.66*band(-.145,.033,field))
        c=mix(c,self.paint,band(-.012,.069,field))
        # Blistering from the windows, the engine bay and the roof fire.
        fire=max(1-((x-a)**2+(y-b)**2+(z-c0)**2)/radius**2 for a,b,c0,radius in self.spots)
        hot=fire*.92+stain*.44-grain*.12
        soot=band(-.18,.87,hot)
        if tag in ('roof','rib'):
            hot2=.34+.67*noise.fractal((x*4.2,y*4+sd,z*4.9),.87,2.06,4)+flakes*.49
            soot=max(soot,band(.12,.86,hot2)*.89)
        if tag=='hood':
            soot=max(soot,band(-.10,.64,.123-stain*.57-tide*.44+grain*.11)*.87)
        if tag in ('frame','belt','shoulder'):
            soot=max(soot,band(-.06,.68,stain+.14-tide*.21)*.85)
        c=mix(c,(30,28,26),soot)
        shade=1.0
        if tag=='lip':
            shade=.84
        if tag=='sill':
            shade=.62
        if tag=='belt':
            shade=.87
        if tag=='rib':
            shade=1.09
        if tag=='roof' and car.k=='B':
            shade*=1-.48*band(.040,.103,car.roof-z)
        if tag=='cargo':
            shade=.93
        if tag=='trunk':
            shade=.97
        if tag in ('skin','doors','sill','lip','apron','cargo','belt'):
            shade*=.55+.45*band(.058,.191,z)
            shade-=.19*band(.08,.56,runs)
            if abs(x)>car.w-.033:
                arch=min(hypot(y-ax,z-car.ground) for ax in (car.frontax,car.backax))
                shade*=.55+.45*band(car.arch,car.arch+.024,arch+grain*.004)
                # Door shuts, folded belt line and eroded lower trim.
                sep=min(abs(y-f-.022*(z-car.top)) for f in self.split)
                if z<car.top+.001:
                    shade*=.26+.74*band(.0011,.0054,sep)
                    shade*=.69+.31*band(.0008,.0034,abs(z-car.s+.025))
                    shade*=.46+.54*band(.0003,.0036,abs(z-.091))
                    if .099<z<.108 and car.backax<y<car.frontax:
                        shade*=.79
            if tag=='apron' and abs(x)<.145 and y>0 and .133<z<.152:
                shade*=.48
        if tag=='hood':
            crease=abs(abs(x)-(.14+.039*(y-car.post)))
            shade*=.75+.25*band(.0004,.0047,crease)
        # Fine mottling darkens pits and keeps the surface matte.
        fleck=(rng+bleed*5)*(.99-.39*soot)-8*band(.24,.55,grit)
        return tuple(q*shade+fleck for q in c)

def raster(face,painter,pixels,used):
    for i in range(1,len(face.tex)-1):
        idx=(0,i,i+1)
        (ax,ay),(bx,by),(cx,cy)=(face.tex[j] for j in idx)
        a,b,c=(face.pts[j] for j in idx)
        area=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax)
        if abs(area)<.000001:
            raise ValueError(('Degenerate UV',face.finish,face.pts,face.tex))
        vx,vy=(cy-ay)/area,(ax-cx)/area
        wx,wy=(ay-by)/area,(bx-ax)/area
        ex,ey,ez=b-a
        fx,fy,fz=c-a
        for row in range(floor(min(ay,by,cy)),ceil(max(ay,by,cy))):
            y=row+.5-ay
            for col in range(floor(min(ax,bx,cx)),ceil(max(ax,bx,cx))):
                x=col+.5-ax
                v,w=x*vx+y*vy,x*wx+y*wy
                if v<-.0001 or w<-.0001 or v+w>1.0001:
                    continue
                rgb=painter(a.x+v*ex+w*fx,a.y+v*ey+w*fy,a.z+v*ez+w*fz,face.finish)
                n=row*N+col
                used[n]=1
                for j in range(3):
                    pixels[3*n+j]=max(9,min(212,int(rgb[j]+.5)))

def texture(car):
    unwrap(car)
    pixels=bytearray((45,41,38))*(N*N)
    used=bytearray(N*N)
    paint=Patina(car)
    for f in car.faces:
        raster(f,paint,pixels,used)
    # A soft, dark edge patina on UV boundaries. Dilate colours into the
    # gutters to prevent the atlas from bleeding pale seams at smaller mips.
    border=[]
    for i in range(N,N*N-N):
        if not used[i]:
            continue
        if not (used[i-1] and used[i+1] and used[i-N] and used[i+N]):
            border.append(i)
            fac=.67
        elif not (used[i-2] and used[i+2] and used[i-2*N] and used[i+2*N]):
            fac=.85
        elif not (used[i-3] and used[i+3] and used[i-3*N] and used[i+3*N]):
            fac=.951
        else:
            continue
        for j in range(3*i,3*i+3):
            pixels[j]=int(pixels[j]*fac)
    for step in range(5):
        more=[]
        for i in border:
            for j in (i-1,i+1,i-N,i+N):
                if 0<=j<N*N and not used[j]:
                    used[j]=1
                    pixels[3*j:3*j+3]=pixels[3*i:3*i+3]
                    more.append(j)
        border=more
    rgba=array('f',[1.])*(N*N*4)
    for i in range(3):
        rgba[i::4]=array('f',(b/255. for b in pixels[i::3]))
    img=bpy.data.images.new('Wreck'+car.k,width=N,height=N,alpha=False,float_buffer=False)
    img.pixels.foreach_set(rgba)
    img.update()
    path=HERE/('.wreck-'+car.k+'.jpg')
    img.file_format='JPEG'
    img.filepath_raw=str(path)
    img.save(quality=88)
    bpy.data.images.remove(img)
    img=bpy.data.images.load(str(path))
    img.name='Patina'+car.k
    img.pack()
    path.unlink()
    return img

def export(car):
    image=texture(car)
    mat=bpy.data.materials.new('Burnt')
    if not mat.node_tree:
        mat.use_nodes=True
    mat.use_backface_culling=False
    bs=mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.957
    bs.inputs['Metallic'].default_value=.12
    tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image=image
    tex.location=(-440,300)
    mat.node_tree.links.new(tex.outputs[0],bs.inputs['Base Color'])
    verts,polys,uv=[],[],[]
    ids={}
    rot=Matrix.Rotation(car.roll,3,'Y')
    for f in car.faces:
        ring=[]
        for q,coord in reversed(list(zip(f.pts,f.tex))):
            p=q if f.fixed else rot @ q
            key=tuple(round(v,7) for v in (p.x,-p.y,p.z))
            if key not in ids:
                ids[key]=len(verts)
                verts.append(key)
            ring.append(ids[key])
            uv.append((coord[0]/N,coord[1]/N))
        polys.append(ring)
    xmin,ymin,zmin=map(min,zip(*verts))
    xmax,ymax,zmax=map(max,zip(*verts))
    dx,dy=(xmin+xmax)/2,(ymin+ymax)/2
    sy=car.length/(ymax-ymin)
    verts=[(x-dx,(y-dy)*sy,z-zmin) for x,y,z in verts]
    assert abs(zmin)<.0001 and xmax-xmin<=car.limit and zmax<=car.cap
    root=bpy.data.objects.new(name(car.k),None)
    bpy.context.collection.objects.link(root)
    mesh=bpy.data.meshes.new(root.name+'_Body')
    mesh.from_pydata(verts,[],polys)
    uvl=mesh.uv_layers.new(name='Paint')
    for loop,coord in zip(uvl.uv,uv):
        loop.vector=coord
    mesh.materials.append(mat)
    mesh.update()
    obj=bpy.data.objects.new(mesh.name,mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent=root
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    root.select_set(True)
    bpy.context.view_layer.update()
    assert 'FINISHED' in bpy.ops.export_scene.gltf(
        filepath=str(HERE/file(car.k)),export_format='GLB',export_yup=True,
        use_selection=True,export_apply=True,export_texcoords=True,
        export_materials='EXPORT',export_normals=True,export_image_format='JPEG',
        export_jpeg_quality=88,export_image_quality=88,export_keep_originals=False,
        export_cameras=False,export_lights=False,export_animations=False)

# Binary checks are independent of Blender's re-import and run on every build.
def binary_check(k):
    data=(HERE/file(k)).read_bytes()
    magic,version,length,n,typ=struct.unpack_from('<4sIII4s',data)
    assert (magic,version,length,typ)==(b'glTF',2,len(data),b'JSON')
    assert len(data)<1000000
    glb=json.loads(data[20:20+n])
    bsize,btype=struct.unpack_from('<I4s',data,20+n)
    assert btype==b'BIN\0' and bsize+n+28==length
    assert len(glb['images'])==len(glb['textures'])==1
    image=glb['images'][0]
    assert image['mimeType']=='image/jpeg' and 'uri' not in image
    view=glb['bufferViews'][image['bufferView']]
    address=28+n+view.get('byteOffset',0)
    assert data[address:address+3]==b'\xff\xd8\xff'
    assert len(glb['materials'])==1
    assert glb['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']==0
    assert not any(glb.get(x) for x in ('animations','cameras','skins'))
    assert 'KHR_lights_punctual' not in glb.get('extensionsUsed',[])
    assert len(glb['scenes'])==1 and len(glb['scenes'][0]['nodes'])==1
    prim=[p for mesh in glb['meshes'] for p in mesh['primitives']]
    assert all(p.get('mode',4)==4 and 'TEXCOORD_0' in p['attributes'] and 'TEXCOORD_1' not in p['attributes'] for p in prim)
    tri=sum(glb['accessors'][p['indices']]['count']//3 for p in prim)
    assert tri<=1200
    print(file(k),'binary',tri,'triangles,',len(data),'bytes, JPEG bufferView',image['bufferView'],'no uri',flush=True)
    return tri,len(data),image['bufferView']

def load(k):
    result=bpy.ops.import_scene.gltf(filepath=str(HERE/file(k)),import_pack_images=True)
    assert 'FINISHED' in result
    return bpy.data.objects[name(k)]

def check(k):
    clear()
    tri,size,view=binary_check(k)
    root=load(k)
    assert root.type=='EMPTY' and not root.parent and root.matrix_world==Matrix.Identity(4)
    items=list(bpy.context.scene.objects)
    meshes=[o for o in items if o.type=='MESH']
    assert len(items)==2 and len(meshes)==1 and meshes[0].parent==root
    assert meshes[0].name==name(k)+'_Body'
    assert len(meshes[0].data.uv_layers)==1
    materials=[m.name for m in meshes[0].data.materials]
    assert materials==['Burnt']
    img=next(n.image for n in meshes[0].data.materials[0].node_tree.nodes if n.type=='TEX_IMAGE')
    assert tuple(img.size)==(N,N)
    count=0
    points=[]
    for o in meshes:
        o.data.calc_loop_triangles()
        count+=len(o.data.loop_triangles)
        for v in o.data.vertices:
            x,y,z=o.matrix_world @ v.co
            points.append((x,z,-y))
    lo,hi=tuple(map(min,zip(*points))),tuple(map(max,zip(*points)))
    dims=tuple(b-a for a,b in zip(lo,hi))
    names=[(o.name,o.parent.name if o.parent else None) for o in items]
    print('Re-imported',file(k),count,'triangles, glTF XYZ bounds',lo,hi,'size',dims,
          'objects and parents',names,'materials',materials,'bytes',size,'atlas',tuple(img.size),flush=True)
    assert tri==count
    length,width,height,angle,desc=SPECS[k]
    assert dims[0]<=width+.000001 and dims[1]<=height+.000001
    assert abs(dims[2]-length)<.0001
    assert abs(lo[1])<.000001 and all(abs(lo[i]+hi[i])<.000001 for i in (0,2))
    assert len({(x>0,z>0) for x,y,z in points if abs(y)<.000001})==4
    return dict(lo=lo,hi=hi,dims=dims,tri=tri,size=size,view=view,mesh=meshes[0].name,
                root=root.name,material=materials[0])

def notes(reports,rendered=False):
    def xyz(vals):
        return '('+', '.join('%.5f'%v for v in vals)+')'
    rows=['# Paris street wrecks','',
          'Run `/opt/homebrew/bin/blender -b --factory-startup --python build_cars.py` from this folder. '
          'The script builds all three assets and launches a fresh Blender process to audit the binaries and render the lineup.','',
          '## Geometry and files','',
          'All measurements are in tiles. The coordinate order below is glTF X, Y, Z with Y vertical. '
          'Each identity root sits at the ground centre of its complete bounding box. The front points along +Z.','',
          '| GLB | Triangles | Bytes | Width × height × length | Body roll |',
          '| --- | ---: | ---: | --- | ---: |']
    for k in SPECS:
        if k in reports:
            a=reports[k]
            dims=' × '.join('%.5f'%q for q in a['dims'])
            rows.append(f"| `{file(k)}` | {a['tri']:,} | {a['size']:,} | {dims} | {SPECS[k][3]}° |")
        else:
            rows.append(f'| `{file(k)}` | pending | | | |')
    for k,a in reports.items():
        rows+=['',f"### {k} · {SPECS[k][4]}",'',
               f"- Bounds from `{xyz(a['lo'])}` to `{xyz(a['hi'])}`.",
               f"- `{a['root']}` is the sole unparented empty. Its only child is the mesh `{a['mesh']}`.",
               f"- `{a['material']}` uses one 1024 × 1024 base-colour JPEG in bufferView {a['view']}, with no URI."]
    if len(reports)==3:
        rows+=['','## Verification','',
               'Blender '+bpy.app.version_string+' re-imported each GLB into an empty scene. '
               'The imported triangle counts matched the binary indices. Each model has one UV set, one matte double-sided material and four ground contacts. '
               'The script checked the root, parent links, size limits, ground plane, embedded image and absence of cameras, lights and animation.','',
               'All requested model features are included. The thin panels and glass fragments use two-sided faces. '
               'Rim perforations, soot, seams and oxidation are painted into the atlas. The raised bonnet and hanging rear door are fixed poses.','',
               ('`preview.png` shows A, B and C from left to right, looking down 50° onto a one-tile asphalt grid. The staging exists only in the render.' if rendered else 'Preview render pending.')]
    (HERE/'NOTES.md').write_text('\n'.join(rows)+'\n',encoding='utf-8')

def asphalt():
    bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,-.00035))
    ground=bpy.context.object
    mat=bpy.data.materials.new('Asphalt')
    if not mat.node_tree:
        mat.use_nodes=True
    ground.data.materials.append(mat)
    tree=mat.node_tree
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=1.
    def node(t):
        return tree.nodes.new('ShaderNode'+t)
    def connect(v,port):
        if isinstance(v,(int,float)):
            port.default_value=v
        else:
            tree.links.new(v,port)
    def math(op,a,b=0):
        n=node('Math')
        n.operation=op
        connect(a,n.inputs[0])
        connect(b,n.inputs[1])
        return n.outputs[0]
    loc=node('TexCoord').outputs['Object']
    sep=node('SeparateXYZ')
    connect(loc,sep.inputs[0])
    lines=[]
    for v in sep.outputs[:2]:
        q=math('ABSOLUTE',math('SUBTRACT',math('FRACT',v),.5))
        lines.append(math('LESS_THAN',q,.0022))
    grid=math('MAXIMUM',*lines)
    def grain(size,detail):
        n=node('TexNoise')
        connect(loc,n.inputs['Vector'])
        n.inputs['Scale'].default_value=size
        n.inputs['Detail'].default_value=detail
        return math('SUBTRACT',n.outputs['Fac'],.5)
    fine=grain(207,2)
    coarse=grain(3.4,6)
    level=math('ADD',.144,math('MULTIPLY',fine,.105))
    level=math('ADD',level,math('MULTIPLY',coarse,.064))
    level=math('ADD',level,math('MULTIPLY',grid,.092))
    rgb=node('CombineXYZ')
    for i,f in enumerate((.965,.997,1.034)):
        connect(math('MULTIPLY',level,f),rgb.inputs[i])
    connect(rgb.outputs[0],bs.inputs['Base Color'])
    bump=node('Bump')
    bump.inputs['Distance'].default_value=.001
    bump.inputs['Strength'].default_value=.23
    connect(fine,bump.inputs['Height'])
    connect(bump.outputs[0],bs.inputs['Normal'])

def photo(path='preview.png',az=45,elevation=50,width=2160,samples=16):
    clear()
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=samples
    sc.cycles.max_bounces=4
    sc.cycles.use_denoising=True
    sc.cycles.seed=16
    sc.render.resolution_percentage=100
    sc.render.resolution_x=width
    sc.render.resolution_y=round(width*.417)
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.render.filepath=str(HERE/path)
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.world=bpy.data.worlds.new('Overcast')
    if not sc.world.node_tree:
        sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.73,.81,.95,1)
    bg.inputs[1].default_value=.54
    az,el=radians(az),radians(elevation)
    right=V((cos(az),sin(az),0))
    for i,k in enumerate(SPECS):
        root=load(k)
        root.location=right*((i-1)*1.49)
    asphalt()
    def soft(position,energy,size,color):
        bpy.ops.object.light_add(type='AREA',location=position)
        lamp=bpy.context.object
        lamp.rotation_euler=(-lamp.location).to_track_quat('-Z','Y').to_euler()
        lamp.data.shape='DISK'
        lamp.data.size=size
        lamp.data.energy=energy
        lamp.data.color=color
    soft((-2.6,-3.1,5.5),490,5.3,(1.,.932,.838))
    soft((2.4,3.0,4.2),245,3.6,(.825,.89,1.))
    focus=V((0,0,.155))
    direction=V((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    bpy.ops.object.camera_add(location=focus+direction*9)
    cam=bpy.context.object
    cam.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
    cam.data.type='ORTHO'
    cam.data.ortho_scale=4.61
    sc.camera=cam
    bpy.ops.render.render(write_still=True)

def main():
    if '--audit' in sys.argv:
        results={}
        for k in SPECS:
            results[k]=check(k)
            notes(results)
        photo()
        notes(results,True)
    elif '--photo' in sys.argv:
        photo()
    else:
        notes({})
        for k in SPECS:
            clear()
            car=Shell(k)
            car.build()
            export(car)
            binary_check(k)
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(HERE/'build_cars.py'),'--','--audit'],cwd=HERE,check=True)

if __name__=='__main__':
    main()
