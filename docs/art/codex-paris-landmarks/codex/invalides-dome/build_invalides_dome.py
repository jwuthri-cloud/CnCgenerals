"""Dôme des Invalides. Run in Blender 5.3 in background mode.
All lengths are tiles. The south elevation is drawn on the negative Y side.
The atlas is baked directly in UV space, using the same dimensions as the mesh.
"""
import bpy
import math, random, os, sys, struct, zlib, json, subprocess, time
from math import pi, sin, cos, sqrt, atan2, radians, exp
from mathutils import Vector
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
GLB = HERE/'invalides_dome.glb'
NOTES = HERE/'NOTES.md'
ROOT = 'Paris_InvalidesDome'
TAU = 2*pi
N = 2048
def log(*s): print(*s,flush=True)
def sat(x): return min(1.,max(0.,x))
def shade(c,k): return tuple(min(255,max(0,int(a*k))) for a in c)
def mix(a,b,t): return tuple(round(u+(v-u)*t) for u,v in zip(a,b))
def bytes_chunk(kind,b): return struct.pack('>I',len(b))+kind+b+struct.pack('>I',zlib.crc32(kind+b))
def png_data(width,height,rgb):
    rows = b''.join(b'\0'+rgb[i*width*3:(i+1)*width*3] for i in reversed(range(height)))
    return (b'\x89PNG\r\n\x1a\n'+bytes_chunk(b'IHDR',struct.pack('>2I5B',width,height,8,2,0,0,0))
        +bytes_chunk(b'IDAT',zlib.compress(rows,3))+bytes_chunk(b'IEND',b''))

# UV paint primitives. The small border around each tile repeats the outermost texels.
atlas=bytearray([88,84,78])*(N*N)
tiles={}
rng=random.Random(1706)
rr=rng.uniform
cream=(213,201,174)
joint=(117,109,94)
soot=(54,49,42)
gilt=(183,146,70)
leaf=(206,168,86)
bronze=(106,77,37)
iron=(40,43,42)
class Tile:
    def __init__(self,key,x,y,w,h,bg):
        self.x,self.y=x+4,y+4
        self.w,self.h=w-8,h-8
        tiles[key]=(self.x+.5,self.y+.5,self.w-1,self.h-1)
        self.data=bytearray(bg)*(self.w*self.h)
    def rect(self,x,y,r,t,col):
        x,y,r,t=max(0,round(x)),max(0,round(y)),min(self.w,round(r)),min(self.h,round(t))
        if r<=x or t<=y: return
        line=bytes(col)*(r-x)
        for j in range(y,t):
            i=(j*self.w+x)*3
            self.data[i:i+len(line)]=line
    def oval(self,x,y,w,h,col):
        for j in range(max(0,int(y-h)),min(self.h,int(y+h)+1)):
            d=w*sqrt(max(0,1-((j+.5-y)/h)**2))
            self.rect(x-d,j,x+d,j+1,col)
    def poly(self,pts,col):
        for y in range(max(0,int(min(p[1] for p in pts))),min(self.h,1+int(max(p[1] for p in pts)))):
            hits=sorted(x+(u-x)*(y+.5-b)/(v-b) for (x,b),(u,v) in zip(pts,pts[1:]+pts[:1]) if (b<=y+.5)!=(v<=y+.5))
            for a,b in zip(hits[::2],hits[1::2]): self.rect(a,y,b,y+1,col)
    def line(self,pts,width,col):
        for (x,y),(u,v) in zip(pts,pts[1:]):
            d=max(.001,math.hypot(u-x,v-y))
            a,b=(y-v)*width/(2*d),(u-x)*width/(2*d)
            self.poly([(x+a,y+b),(u+a,v+b),(u-a,v-b),(x-a,y-b)],col)
        for x,y in pts:self.oval(x,y,width/2,width/2,col)
    def frame(self,x,y,u,v,t,c):
        self.rect(x,y,u,y+t,c); self.rect(x,y,x+t,v,c)
        self.rect(u-t,y,u,v,c); self.rect(x,v-t,u,v,c)
    def panel(self,x,y,r,t,k=1.):
        for d,wt,c in [(0,3,joint),(3,3,cream),(6,3,(155,143,122)),(9,2,(190,177,151)),(11,2,(128,119,102))]:
            self.frame(x+d,y+d,r-d,t-d,wt,shade(c,k))
        self.rect(x+13,y+13,r-13,t-13,shade((177,166,143),k))
        self.rect(x+15,y+15,r-15,t-20,shade((193,180,155),k))
    def blocks(self,bw,bh,c=cream):
        for j,y in enumerate(range(0,self.h,bh)):
            for x in range(-int((j%2)*bw/2),self.w,bw):
                base=shade(c,rr(.895,1.035))
                self.rect(x,y,x+bw,y+bh,shade(base,.69))
                self.rect(x+1,y+1,x+bw,y+bh,shade(base,.94))
                self.rect(x+1,y+2,x+bw-1,y+bh-1,base)
                self.rect(x+2,y+bh-2,x+bw-1,y+bh-1,shade(base,1.035))
    def streaks(self,y,x1,x2,n,length):
        for _ in range(n):
            x=rng.randrange(x1,x2); w=rng.randint(1,9)
            h=int(rr(.18,1.1)*length)
            f=rr(.06,.35)
            for j in range(max(y-h,0),min(self.h,y)):
                dx=x+int(1.7*sin(.056*j+x))
                for i in range(max(0,dx-w),min(self.w,dx+w)):
                    m=1.-f*(1.-abs(dx-i)/w)*(1.-(y-j)/h)
                    idx=3*(j*self.w+i)
                    for k in range(idx,idx+3):self.data[k]=int(self.data[k]*m)
    def finish(self,edge=0,low=0,high=0,lines=(),burn=0):
        # Dirt washes, soft edge occlusion, and water collecting at the mouldings.
        w,h=self.w,self.h
        if edge or low or high or lines or burn:
            fx=[1.-edge*exp(-min(x,w-1-x)/(.06*w)) for x in range(w)]
            for y in range(h):
                fy=(1.-low*exp(-4*y/h))*(1.-high*exp(-15*(h-y)/h))
                for yy in lines:
                    if y<=yy:fy*=1.-.32*exp(-(yy-y)/17)
                for x in range(w):
                    f=fy*fx[x]
                    if burn:
                        f*=1-burn*sat(.17+.85*y/h)*(.7+.2*sin(.031*x+.008*y)+.1*cos(.135*x+.02*y))
                    i=(y*w+x)*3
                    for j in range(i,i+3): self.data[j]=int(self.data[j]*f)
        for row in range(-4,h+4):
            i=min(h-1,max(0,row))*3*w
            s=self.data[i:i+3*w]
            d=((self.y+row)*N+self.x-4)*3
            atlas[d:d+3*(w+8)]=s[:3]*4+s+s[-3:]*4

def arc(x,y,r,a=0,b=pi,n=28,ry=None):
    return [(x+r*cos(a+(b-a)*i/n),y+(r if ry==None else ry)*sin(a+(b-a)*i/n)) for i in range(n+1)]
def masonry_arch(t,x,b,s,r,door=False):
    # Cut voussoirs, stepped reveals, a fanlight and narrow iron glazing bars
    for dd,col in [(26,joint),(24,(184,173,149)),(20,cream),(15,joint),(12,(168,155,133)),(9,(100,92,79)),(5,(63,60,54)),(0,(35,38,37))]:
        t.oval(x,s,r+dd,r+dd,col); t.rect(x-r-dd,b,x+r+dd,s,col)
    for k in range(13):
        a=k*pi/12
        t.line([(x+(r+15)*cos(a),s+(r+15)*sin(a)),(x+(r+26)*cos(a),s+(r+26)*sin(a))],2,joint)
    t.poly([(x-10,s+r+14),(x-15,s+r+34),(x+15,s+r+34),(x+10,s+r+14)],(153,139,114))
    t.poly([(x-7,s+r+16),(x-11,s+r+34),(x+11,s+r+34),(x+7,s+r+16)],cream)
    t.oval(x,s,r-6,r-6,(67,73,72))
    t.oval(x,s,r-11,r-11,(50,56,56))
    for k in range(9):
        a=k*pi/8
        t.line([(x,s),(x+(r-4)*cos(a),s+(r-4)*sin(a))],3,iron)
    for q in (.45,.51,.85): t.line(arc(x,s,r*q),2,iron)
    t.rect(x-r,b,x+r,s+2,iron)
    if door:
        for sign in (-1,1):
            l=x+sign*r*.47-r*.41
            for j in range(3):
                floor=b+8+j*(s-b-12)/3
                t.panel(l,floor,l+r*.82,floor+(s-b-12)/3-4,.34)
    else:
        rows=max(3,round((s-b)/(.62*r)))
        for j in range(rows):
            y=b+5+(s-b-9)*j/rows
            for k in range(4):
                l=x-r+5+(2*r-7)*k/4
                c=shade((59,65,65),rr(.76,1.17))
                t.rect(l,y,l+r*.5-5,y+(s-b-9)/rows-3,c)
                t.rect(l+1,y+1,l+r*.5-6,y+3,shade(c,1.23))
                t.rect(l,y,l+2,y+(s-b-9)/rows-3,shade(c,.71))
        t.rect(x-3,b,x+3,s,(33,34,31))
        t.rect(x-r,(s+b)/2-4,x+r,(s+b)/2+3,iron)
    for side in (-1,1):
        j=x+side*(r+19)
        t.rect(j-11,s-6,j+11,s+2,joint);t.rect(j-12,s-2,j+12,s+4,cream)
    t.rect(x-r-28,b-13,x+r+28,b-4,joint);t.rect(x-r-30,b-7,x+r+30,b+1,cream)
    t.streaks(b-11,round(x-r-24),round(x+r+24),12,94)

def architecture():
    for i in range(2):
        t=Tile('drum'+str(i),1080+256*i,0,256,540,cream)
        t.blocks(82,36)
        t.panel(44,12,204,87)
        masonry_arch(t,124,106,392,62)
        t.streaks(532,0,248,34,150)
        t.streaks(369,18,230,12,156)
        t.finish(.33,.19,.36,burn=.58*i)
        t=Tile('attic'+str(i),1080+256*i,540,256,228,cream)
        t.blocks(96,32)
        for rad,c in [(81,joint),(78,cream),(72,(155,143,124)),(67,cream),(63,(175,161,138)),(59,joint),(55,(81,76,65)),(51,(36,39,38)),(43,(59,64,63))]:
            t.oval(124,107,rad,rad,c)
        for a in range(0,360,30):
            t.line([(124+cos(radians(a))*r,107+sin(radians(a))*r) for r in (67,81)],2,joint)
        for j in range(-2,3):
            h=sqrt(44**2-(j*17)**2)
            t.rect(122+j*17,107-h,126+j*17,107+h,iron)
            t.rect(124-h,105+j*17,124+h,109+j*17,iron)
        t.streaks(35,80,162,13,50);t.streaks(220,0,248,17,95)
        t.finish(.24,.18,.31,burn=.53*i)
    for name,x,y,w in [('bay',1592,0,228),('pavilion',1820,0,228),('entry',1664,768,192),('wall',1856,768,192)]:
        t=Tile(name,x,y,w,768,cream)
        t.blocks(94,37)
        c=t.w//2
        if name=='bay':
            t.panel(26,56,t.w-26,161)
            masonry_arch(t,c,190,546,60)
            t.panel(26,670,t.w-26,740)
        else:
            r=51 if w==228 else 45
            masonry_arch(t,c,98 if name!='entry' else 16,275,r,name=='entry')
            if name!='entry': t.panel(24,9,t.w-24,81)
            t.panel(18,371,t.w-18,441)
            masonry_arch(t,c,469,630,r-4)
        t.streaks(760,0,t.w,36,193); t.streaks(438,0,t.w,14,124)
        t.finish(.23,.44,.35,lines=(443,) if name!='bay' else (650,))
    t=Tile('ashlar',1280,768,384,768,cream)
    t.blocks(100,41)
    t.streaks(760,0,t.w,60,236); t.streaks(421,0,t.w,23,143)
    t.finish(.13,.35,.3,lines=(422,))
    for i,name in enumerate(('shaft','char','lower','upper')):
        t=Tile(name,768+i*96,1536,96,512,cream)
        for x in range(t.w):
            t.rect(x,0,x+1,504,shade(cream,.955+.037*cos(x*.071)+.018*sin(x*.48)))
        for j in range(1,6):
            t.rect(0,j*84,t.w,j*84+2,(159,149,129))
        t.streaks(504,0,88,13,126)
        t.finish(0,.33 if i==2 else .16,.29,burn=.56 if i==1 else 0)
    t=Tile('pediment',0,1536,768,176,(163,151,130))
    t.blocks(94,35,(169,156,132))
    for d,w,c in [(0,35,joint),(-9,19,cream),(-25,13,joint),(-35,4,cream)]:
        t.line([(0,d),(380,166+d),(760,d)],w,c)
    for side in (-1,1):
        for i in range(11):
            c=380+side*(36+20*i)
            y=40-i*2
            t.line(arc(c,y,23,0,pi,10,15),7,(134,123,105))
            t.line(arc(c,y+6,22,0,pi,10,16),6,cream)
            t.oval(c,y-4,6,10,(195,182,156))
        t.line([(380,40),(380+side*76,21),(380+side*186,30)],5,(131,119,100))
    for i,c in enumerate([joint,cream,(129,118,100),(101,98,87),(46,48,45)]): t.oval(380,60,49-i*7,49-i*7,c)
    t.streaks(98,134,635,44,102); t.finish(.18,.15,.17)
    for j,key in enumerate(('band','frieze','dentil','foot','goldband','eave')):
        c=[cream,(193,180,155),cream,(160,151,134),gilt,(101,108,111)][j]
        t=Tile(key,0,1712+56*j,768,56,c)
        t.blocks([81,95,32,77,90,57][j],48,c)
        if j==1:
            for x in range(0,762,76):
                t.panel(x+3,4,x+50,44)
                for i in range(3): t.rect(x+53+7*i,6,x+56+7*i,42,joint)
        if j==2:
            for x in range(0,762,24):
                t.rect(x,4,x+23,30,joint); t.rect(x+3,10,x+20,32,c)
            t.rect(0,31,760,34,(164,151,125))
        if j==4:
            for x in range(0,762,32):
                t.line([(x,22),(x+16,35),(x+32,22),(x+16,10),(x,22)],4,bronze)
                t.oval(x+16,19,5,5,leaf)
        t.streaks(48,0,760,42,49)
        t.finish(0,.24,.15)

def dome_paint():
    # One full bay laid flat in meridional coordinates. Four adjacent bays
    # have their own continuous paint across the torn eastern seam.
    for v in range(5):
        t=Tile('shell'+str(v),v*216,0,216,768,(79,86,92))
        for j in range(14):
            for i in range(3):
                x,y=i*69,j*56
                c=shade((83,90,96),rr(.92,1.06))
                t.rect(x,y,x+70,y+56,c)
                t.rect(x,y,x+70,y+2,shade(c,.79))
                t.rect(x,y,x+2,y+56,shade(c,.79))
                t.rect(x+2,y+2,x+3,y+56,shade(c,1.09))
        for y in (60,174,340,505,620,760): t.streaks(y,0,208,12,98)
        bare=t.data[:]
        def vine(pts,w):
            t.line([(x,y-3) for x,y in pts],w+5,(49,48,40))
            t.line(pts,w+2,bronze)
            t.line(pts,w,gilt)
            if w>4:t.line([(x,y+1) for x,y in pts],w*.3,leaf)
        def bud(x,y,r,s):
            for k,c in enumerate(((60,54,40),bronze,gilt,leaf)):
                t.oval(x-k*.6,y+k*.8,r*(1.32-.27*k),s*(1.32-.27*k),c)
        def blade(p,q,r):
            x,y=p; u,f=q; dx,dy=u-x,f-y
            l=math.hypot(dx,dy)
            a,b=-dy*r/l,dx*r/l
            def points(k):
                return [p,(x+.54*dx+a*k,y+.54*dy+b*k),q,(x+.54*dx-a*k,y+.54*dy-b*k)]
            t.poly(points(1.34),bronze);t.poly(points(1),gilt)
            t.poly([p,(x+.54*dx+a*.63,y+.54*dy+b*.63),q],leaf)
        for x in (16,192):
            vine([(x,5),(x,754)],4)
        for y in (11,26,54,736,749):vine([(0,y),(208,y)],7)
        for x in range(12,208,23):bud(x,39,5,5)
        for s in (-1,1):
            # Drooping swags growing out of the ribs and a pair of scrolls
            vine([(104+s*(90-5*k),299-117*sin(k*pi/28)) for k in range(17)],6)
            for j in range(8):
                a=j*1.88
                x,y=104+s*(90-5*a),299-117*sin(a*pi/28)
                blade((x,y),(x+s*22,y-32+j*1.6),7)
                bud(x,y,5,6)
            vine([(104+s*(48+(.2+1.5*a)*cos(a)),119+(1.5+.9*a)*sin(a)) for a in (i*.22 for i in range(56))],6)
            vine([(104+s*23,165),(104+s*74,107),(104+s*46,71),(104+s*12,60)],9)
            for j in range(5):blade((104+s*(13+5*j),91+j*10),(104+s*(56+5*j),78+j*12),7)
            blade((104+s*6,174),(104+s*45,243),10)
            blade((104+s*4,222),(104+s*26,267),9)
            vine([(104+s*(85-4*i),731-57*sin(pi*i/36)) for i in range(22)],10)
            for i in range(4):
                blade((104+s*(12+18*i),684+i*9),(104+s*(31+18*i),623+i*21),13)
            vine([(104+s*(56+24*cos(a)),680+12*sin(a)) for a in (i*.24 for i in range(30))],6)
        blade((104,174),(104,291),13)
        bud(104,145,33,51); t.oval(104,147,22,34,bronze)
        bud(104,149,14,25)
        for y in (94,198):vine([(80,y),(128,y)],6)
        blade((104,709),(104,582),18)
        bud(104,657,14,15)
        if v:
            # Variably exposed grey lead and carbonized tears continuous around the impact.
            for y in range(760):
                for x in range(208):
                    a=v-3+x/208
                    dx,dy=a*.33,(y-443.33)*.00278
                    d=math.hypot(dx,dy)
                    m=sin(42*dx+9*dy)+sin(49*dy-11*dx)+.5*sin(x*.37+y*.39)+rr(-.5,.5)
                    peel=sat(5*(1.13-abs(a)+.16*m+.24*sin(y*.038+a)-.006*max(0,y-534)))
                    scar=sat(4.1*(.51-d+.033*m))
                    strip=max(peel,scar)
                    idx=(y*208+x)*3
                    ash=1-.71*scar-.12*peel
                    if v in (2,3):ash*=1-.19*sat((590-y)/300)
                    blisters=(.13+.19*sin(dx*69+dy*35)+.105*m)*strip
                    for i in range(idx,idx+3):
                        t.data[i]=max(15,int(((1-strip)*t.data[i]+strip*bare[i]*(1+blisters))*ash))
        t.finish(.23,.09,.06)

swatches=[
    ('rock',cream),('worn',(179,167,144)),('pale',(222,211,187)),('smoke',(116,107,94)),
    ('darkstone',(131,124,111)),('soffit',(134,125,110)),('mortar',(157,148,128)),
    ('gold',gilt),('bright',leaf),('old',(152,118,55)),('copper',bronze),
    ('raw',(131,133,130)),('burnt',(71,68,60)),('fragment',(102,100,93)),
    ('slate',(79,86,92)),('cap',(105,112,117)),('zinc',(124,132,139)),('strip',(63,66,68)),
    ('peel',(114,117,116)),('blister',(89,88,82)),('charcoal',(41,39,35)),
    ('iron',(43,48,45)),('black',(16,16,15)),('wood',(70,51,38)),('break',(115,87,60)),
    ('kerb',(132,127,116)),('plinth',(99,95,89)),('pave',(112,107,98))]
def other_paint():
    t=Tile('cobbles',0,768,768,768,(65,65,64))
    for j,y in enumerate(range(0,760,11)):
        for x in range(-10*(j%2),760,21):
            c=shade((117,112,103),rr(.78,1.14))
            t.rect(x+1,y+1,x+21,y+11,shade(c,.85))
            t.rect(x+2,y+2,x+20,y+10,c)
            t.rect(x+3,y+9,x+19,y+10,shade(c,1.06))
    for d in (0,17,89):
        t.frame(d,d,760-d,760-d,4,(61,61,57))
        if d!=17:
            for j in range(d,760-d,30):
                c=shade((135,128,115),rr(.88,1.06))
                for u in (d+2,746-d):
                    t.rect(j+1,u,j+29,u+12,c); t.rect(u,j+1,u+12,j+29,c)
    for x in (225,523):
        t.rect(x,20,x+14,90,(83,80,74))
        for j in range(22,88,22):t.rect(x+2,j,x+12,j+20,(148,141,126))
    t.finish(.22)
    for j,key in enumerate(('roof','tiles')):
        t=Tile(key,768,768+256*j,512,256,(51,55,59))
        for r,y in enumerate(range(0,248,31 if j else 124)):
            h=31 if j else 124
            for x in range((-21*(r%2)) if j else 0,504,42 if j else 63):
                w=42 if j else 63
                c=shade((82,89,95) if j else (113,121,127),rr(.89,1.08))
                t.rect(x+1,y+2,x+w-1,y+h,c)
                t.rect(x+2,y+2,x+w-2,y+4,shade(c,.77))
                t.rect(x+1,y+3,x+3,y+h,shade(c,1.1))
                if not j:t.rect(x+4,y+1,x+6,y+h,shade(c,.78))
        t.streaks(247,0,504,64,157); t.finish(.10,.14,.14)
    t=Tile('grass',768,1280,512,256,(101,96,72))
    for k in range(13800):
        x=rr(0,504); y=rr(0,248)
        c=shade((108,101,74) if sin(x*.039)+cos(y*.17)>-.34 else (87,88,65),rr(.66,1.27))
        t.oval(x,y,rr(1,5),rr(1,3),c)
    t.finish(.39,.24,.25)
    for j,(name,c) in enumerate(swatches):
        t=Tile(name,1152+(j%7)*128,1536+(j//7)*128,128,128,c)
        if name in ('rock','worn','smoke','mortar','raw','peel','blister'):
            t.streaks(120,0,120,14,75)
        if name in ('peel','blister','fragment','burnt'):
            for i in range(52):
                t.oval(rr(0,120),rr(0,120),rr(1,8),rr(2,10),shade(c,rr(.55,1.08)))
        t.finish(.065,.13,.05)

def bake():
    log('Baking the architectural atlas')
    architecture(); dome_paint(); other_paint()
    # Correlated noise in several octaves. No bright flecks or white scratches.
    fog=bytearray([128])*(N*N)
    for step,depth in [(64,17),(24,11),(9,10),(4,7)]:
        n=N//step+2
        values=[[rng.randint(-depth,depth) for i in range(n)] for _ in range(n)]
        for y in range(N):
            r,p=divmod(y,step)
            row=[a+((b-a)*p)//step for a,b in zip(values[r],values[r+1])]
            z=y*N
            for i in range(n-1):
                a=row[i];d=row[i+1]-a
                for j in range(min(step,N-i*step)):
                    fog[z]+=a+(d*j)//step
                    z+=1
    grain=rng.randbytes(N*N)
    for i,a in enumerate(fog):
        f=128+a+((grain[i]-128)>>4)
        j=i*3
        atlas[j]=(atlas[j]*f)>>8
        atlas[j+1]=(atlas[j+1]*f)>>8
        atlas[j+2]=(atlas[j+2]*f)>>8
    # Lossless staging buffer. The glTF exporter encodes the final JPEG once.
    tmp=HERE/'.atlas_stage.png'
    tmp.write_bytes(png_data(N,N,atlas))
    img=bpy.data.images.load(str(tmp)); img.name='Invalides'; img.pack();tmp.unlink()
    return img

# Mesh assembly. Each patch has its own UV coordinates. Smooth areas share
# geometric vertices across texture seams without welding the masonry edges.
CY=.085
def loc(a,u,d,h):
    return Vector((cos(a)*u+sin(a)*d, CY+sin(a)*u-cos(a)*d,h))
def polar(a,r,h):return loc(a,0,r,h)
def uvrect(u=0,v=0,U=1,V=1):return [(u,v),(U,v),(U,V),(u,V)]
def category(tex):
    if tex in ('gold','bright','old','copper','goldband'): return 'Gilt'
    if tex in ('iron','black','wood','break','charcoal'):return 'Dark'
    if tex in ('cobbles','grass','plinth','kerb','pave'):return 'Paving'
    if tex in ('roof','tiles','eave','raw','peel','strip','slate','zinc','cap','blister','fragment','burnt') or tex.startswith('shell'):return 'Lead'
    return 'Stone'
class Part:
    def __init__(self,name):
        self.name=name;self.v=[];self.idx={};self.faces=[];self.maps=[];self.smooth=[];self.tex=[];self.tris=0
    def face(self,vs,tex,uv=None,smooth=False):
        if not tex:return
        if uv==None:
            if len(vs)==4: uv=uvrect()
            elif len(vs)==3:uv=[(0,0),(1,0),(.5,1)]
            else:uv=[(.5+.48*cos(TAU*i/len(vs)),.5+.48*sin(TAU*i/len(vs))) for i in range(len(vs))]
        assert len(vs)==len(uv)
        indices=[]
        for p in vs:
            co=tuple(round(x,6) for x in p)
            if co not in self.idx:
                self.idx[co]=len(self.v);self.v.append(co)
            indices.append(self.idx[co])
        if len(set(indices))<len(indices):raise ValueError((self.name,vs))
        self.faces.append(indices);self.tex.append(tex);self.maps.append(uv);self.smooth.append(smooth)
        self.tris+=len(vs)-2
    def make(self,root,mats):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.faces)
        mesh.update()
        obj=bpy.data.objects.new(self.name,mesh)
        bpy.context.collection.objects.link(obj); obj.parent=root
        keys=[k for k in mats if any(category(t)==k for t in self.tex)]
        for k in keys:mesh.materials.append(mats[k])
        uv=mesh.uv_layers.new(name='Atlas')
        data=[]
        for i,p in enumerate(mesh.polygons):
            t=self.tex[i]
            p.material_index=keys.index(category(t))
            p.use_smooth=self.smooth[i]
            x,y,w,h=tiles[t]
            for u,v in self.maps[i]:
                data.extend(((x+w*u)/N,(y+h*v)/N))
        uv.data.foreach_set('uv',data)
        mesh.update()
        assert not mesh.validate(verbose=True)
        log(self.name,self.tris,'triangles')
        return obj

def face(*args,**kw): part.face(*args,**kw)
def connect(lo,hi,tex,smooth=False,rep=1,v=0,V=1):
    n=len(lo)
    for j in range(n):
        k=(j+1)%n
        face([lo[j],lo[k],hi[k],hi[j]],tex if isinstance(tex,str) else tex[j],uvrect((j%rep)/rep,v,(j%rep+1)/rep,V),smooth)
def corners(x,y,z,w,d,a=0):
    return [Vector((x+u*cos(a)-v*sin(a),y+v*cos(a)+u*sin(a),z)) for u,v in ((-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2))]
def box(x,y,z,w,d,h,tex,a=0,top=True,bottom=False,taper=1):
    lo=corners(x,y,z,w,d,a); hi=corners(x,y,z+h,w*taper,d*taper,a)
    connect(lo,hi,tex)
    if top:face(hi,tex if top==True else top)
    if bottom:face(lo[::-1],tex if bottom==True else bottom)
def abox(a,u,r,z,w,d,h,tex,**kw):
    p=loc(a,u,r,z)
    box(*p,w,d,h,tex,a=a,**kw)
def beam(p,q,width,tex,depth=None,end=None):
    p,q=Vector(p),Vector(q)
    axis=(q-p).normalized()
    across=axis.cross(Vector((0,0,1)))
    if across.length<.001:across=Vector((1,0,0))
    across.normalize(); side=axis.cross(across)
    a,b=across*width*.5,side*(depth or width)*.5
    lo,hi=([x-a-b,x+a-b,x+a+b,x-a+b] for x in (p,q))
    connect(lo,hi,tex)
    if end: face(hi,end);face(lo[::-1],end)
def ring(x,y,z,r,n,a):
    return [Vector((x+r*sin(a+TAU*i/n),y-r*cos(a+TAU*i/n),z)) for i in range(n)]
def lathe(x,y,prof,n=24,a=0,cap=None,under=None,smooth=True):
    # profile of (height, radius, surface ending here [, UV span in facets])
    prev=None
    for row in prof:
        z,r=row[:2]
        if not r:
            for j in range(n):face([prev[j],prev[(j+1)%n],(x,y,z)],row[2],smooth=smooth)
            return
        curve=ring(x,y,z,r,n,a)
        if prev!=None:
            if row[2]:connect(prev,curve,row[2],smooth=smooth and abs(z-last)>.0001,rep=row[3] if len(row)>3 else 1)
        elif under: face(curve[::-1],under)
        prev=curve; last=z
    if cap:face(prev,cap)
def tier(prof,n=32,**kw):lathe(0,CY,prof,n,**kw)
def mark(name):log(name,part.tris)
def panel(a,left,right,d,z,h,tex):
    face([loc(a,x,d,f) for x,f in ((left,z),(right,z),(right,z+h),(left,z+h))],tex)

def plinth():
    box(0,0,0,5,5,.037,'plinth',top='cobbles',bottom='plinth')
    for s in (-1,1):
        for j in range(2):
            y=(-.92,1.01)[j]
            box(s*2.288,y,.037,.295,1.77,.016,'plinth',top=False)
            face(corners(s*2.288,y,.053,1.77,.295,pi/2),'grass')
            for k in (-1,1):
                box(s*2.288+k*.16,y,.037,.028,1.82,.029,'kerb')
                box(s*2.288,y+k*.899,.037,.316,.028,.029,'kerb')
        # Entry fence with short stone piers. Centre gap lines up with the porch.
        for j in range(4):
            x=s*(1.102+j*.423)
            box(x,-2.365,.037,.097,.104,.184,'worn',top=False)
            box(x,-2.365,.221,.123,.127,.037,'rock',bottom='soffit',taper=.88)
            if j<3:
                for z in (.086,.195):box(x+.2115*s,-2.365,z,.36,.019,.016,'iron',bottom=True)
                for k in range(6):
                    box(x+.06043*s*(k+1),-2.365,.083,.012,.012,.123,'iron',top=False)
    mark('paving')
    rand=random.Random(740);un=rand.uniform
    for i,(x,y,size) in enumerate([(1.41,-2.15,.105),(1.71,-2.1,.125),(1.25,-2.23,.055),(2.04,-2.03,.115),
              (1.647,-2.25,.062),(1.798,-2.17,.055),(.923,-2.345,.048),(-1.357,-2.09,.053),(2.2,-2.03,.041),
              (1.446,-2.263,.042),(1.91,-2.21,.036),(-1.514,-2.228,.065),(.818,-2.322,.048)]):
        pts=corners(x,y,.038,size,size*un(.57,.87),un(0,pi))
        up=[(x+(p.x-x)*un(.56,1.15),y+(p.y-y)*un(.64,1.05),.038+size*un(.22,.88)) for p in pts]
        connect(pts,up,'mortar' if i%3 else 'smoke')
        face(up,'worn' if i%3 else 'mortar')
    for i,(x,y,a,l) in enumerate([(1.57,-2.14,.26,.168),(1.935,-2.114,-.45,.235),(1.16,-2.098,-.86,.163),(-1.27,-2.22,.58,.114)]):
        lines=[]
        for u,h in ((-.5,.013),(-.23,.003),(.08,.018),(.38,.010),(.53,.049)):
            lines.append([(x+l*(u*cos(a)-v*sin(a)),y+l*(u*sin(a)+v*cos(a)),.037+h+un(0,.018)) for v in (-.26,.25)])
        for left,right in zip(lines,lines[1:]):
            face([left[0],right[0],right[1],left[1]],'peel')
    mark('forecourt')

def order(x,y,z,height,r,mat,n=8,a=0,rich=False):
    # Square abacus and plinth frame an entasis, torus and flared capital
    dark=mat=='char'
    base='smoke' if dark else ('mortar' if mat=='lower' else 'worn')
    light='smoke' if dark else 'rock'
    box(x,y,z,2.39*r,2.39*r,.086*height,base,a)
    prof=[(.078,1.09),(.139,1.06,base),(.162,.92,light),(.813,.78,mat,n),(.843,.87,base)]
    if rich:prof+=[(.916,1.16,light)]
    else:prof+=[(.917,1.04,light)]
    lathe(x,y,[(z+t[0]*height,r*t[1],*t[2:]) for t in prof],n,a=a+pi/n)
    box(x,y,z+height*.912,r*2.40,r*2.40,height*.088,light,a,top=False,bottom=base)
def gable(a,d,z,w,h,depth):
    lo=[loc(a,u,d,f) for u,f in ((-w/2,z),(w/2,z),(0,z+h))]
    hi=[p-(loc(a,0,depth,0)-loc(0,0,0,0)) for p in lo]
    face(lo,'pediment');face(hi[::-1],'ashlar')
    for k in (0,1):
        e=lo[k]; b=lo[2]
        face([lo[k],hi[k],hi[2],lo[2]] if not k else [lo[2],hi[2],hi[k],lo[k]],'roof')
        shift=polar(a,.012,0)-polar(a,0,0)
        beam(e+shift,b+shift,.067,'pale',.045,'rock')
    abox(a,0,d-.022,z-.025,w+.08,.118,.044,'band',bottom='soffit')
def chapel():
    # Recessed nave between four projecting square pavilions
    box(0,CY,1.699,3.29,3.175,.074,"eave",top="roof")
    for z,w,d,h,tex,top in [(.037,3.98,3.54,.101,'foot','kerb'),(.138,3.91,3.47,.058,'band','mortar'),
        (1.532,3.92,3.49,.085,'frieze','worn'),(1.617,4,3.55,.048,'dentil','pale'),
        (1.665,4.026,3.574,.046,'band','roof')]:
        box(0,CY,z,w,d,h,tex,top=top,bottom='soffit' if z>1 else False)
    for i in range(4):
        a=i*pi/2
        d=(1.672,1.91)[i%2]
        span=(2.32,2.27)[i%2]
        bays=5 if i==0 else 4
        width=span/bays
        for j in range(bays):
            l=-span/2+j*width
            panel(a,l,l+width,d,.189,1.347,('entry' if j==2 else 'wall') if i==0 else 'bay')
            if i:
                abox(a,l+width*.5,d+.015,.503,width*.72,.073,.025,'rock',bottom='soffit')
                abox(a,l+width*.5,d+.01,1.305,.072,.039,.07,'rock',taper=1.3)
            if j:
                abox(a,l,d+.013,.189,.09,.066,1.31,'ashlar')
                abox(a,l,d+.015,1.458,.128,.095,.083,'rock',bottom='worn')
        if i==0:abox(a,0,d+.025,.858,2.4,.11,.116,'frieze')
        # Hipped lead roofs stepping up to the circular crossing
        for z,r,out,h,tex in [(1.71,d+.043,d-.47,.253,'roof')]:
            edge=[loc(a,u,r,z) for u in (-1.18,1.18)]
            inner=[loc(a,u,out,z+h) for u in (-.813,.813)]
            face([*edge,*inner[::-1]],tex)
            for j in (0,1):
                face([edge[j],inner[j],loc(a,(-1,1)[j]*1.18,out,z)] if j else [inner[j],edge[j],loc(a,-1.18,out,z)],'tiles')
                beam(edge[j],inner[j],.044,'zinc')
            abox(a,0,out-.095,z+h-.031,1.64,.20,.042,'eave',top='zinc')
            abox(a,0,out-.2,1.71,1.64,.413,h-.018,'tiles',top='roof')
    mark('nave')
    for sx in (-1,1):
        for sy in (-1,1):
            x,y=sx*1.552,CY+sy*1.51
            for z,w,h,tex,top in [(.037,1.003,.113,'foot','kerb'),(.15,.972,.052,'band','worn'),
                          (.85,.944,.089,'frieze','worn'),(.939,.969,.032,'band','rock'),
                          (1.531,.959,.093,'frieze','worn'),(1.624,1.005,.057,'dentil','rock'),
                          (1.681,1.019,.049,'band','cap')]:
                box(x,y,z,w,w,h,tex,top=top,bottom='soffit' if z>.8 else False)
            box(x,y,.20,.877,.877,1.333,'pavilion',top=False)
            for dx in (-1,1):
                for dy in (-1,1):
                    px,py=x+dx*.387,y+dy*.387
                    box(px,py,.20,.148,.148,1.335,'ashlar',top=False)
                    box(px,py,1.461,.175,.175,.079,'rock',bottom='mortar')
            for a in (sx*pi/2,0 if sy<0 else pi):
                dx,dy=sin(a),-cos(a)
                for z in (.353,.998):
                    box(x+.45*dx,y+.45*dy,z,.556,.076,.036,'worn',a,bottom='soffit')
                box(x+.451*dx,y+.451*dy,1.349,.126,.058,.101,'rock',a,taper=1.23)
            # Truncated slate hips and a zinc cap with raised rolled ridges
            ll=corners(x,y,1.731,.949,.949)
            mm=corners(x,y,1.946,.622,.622)
            hh=corners(x,y,2.022,.25,.25)
            connect(ll,mm,'tiles');connect(mm,hh,'roof')
            for j in range(4):
                beam(ll[j],mm[j],.028,'cap')
                beam(mm[j],hh[j],.022,'zinc')
            box(x,y,2.02,.276,.276,.035,'eave',top='zinc')
            box(x,y,2.055,.132,.132,.031,'cap',top='zinc',taper=.79)
    mark('pavilions')
    # Two superposed orders and a broad worn staircase
    for j in range(5):
        abox(0,0,2.359-j*.056-(.195 if j==4 else 0),.037+j*.031,2.013-j*.035,.095 if j<4 else .480,.031,'foot',top='band')
    for a in (-1,1):
        abox(0,a*.959,2.166,.037,.107,.464,.152,'foot',top='worn')
        abox(0,a*.959,2.166,.189,.121,.49,.03,'band')
    for j in range(2):
        z,h=(.192,.665) if not j else (.996,.55)
        for x in (-.838,-.557,-.256,.256,.557,.838):
            order(x,CY-2.06+j*.032,z,h,.083-j*.012,'upper' if j else 'lower',rich=bool(j))
        d=1.92-.022*j
        w=1.97-.04*j
        for off,ww,dd,hh,tex,top in [(0,0,.55,.074,'frieze','worn'),(.074,.054,.59,.039,'dentil','rock'),(.113,.088,.626,.036,'band','roof')]:
            abox(0,0,d,z+h+off,w+ww,dd,hh,tex,top=top,bottom='soffit')
    gable(0,2.18,1.696,2.005,.401,.532)
    mark('portico')

def drum():
    # Twelve large bays. The columns stand in pairs either side of each pier.
    step=TAU/12
    tier([(1.718,1.37),(1.932,1.37,'foot',4),(1.997,1.332,'band',4),
          (2.022,1.30,'rock'),(2.022,1.105,'worn')],36,cap='soffit')
    for i in range(12):
        a=i*step
        b=a+step*.5
        charred=i in (2,3)
        shade1='smoke' if i==2 else 'worn'
        shade2='darkstone' if i==2 else 'rock'
        # Two facets per bay carry a complete unbroken arch.
        for j in range(2):
            l=a+(j-1)*step/2; r=l+step/2
            face([polar(l,1.112,2.006),polar(r,1.112,2.006),polar(r,1.112,3.069),polar(l,1.112,3.069)],
                 'drum'+str(int(charred)),uvrect(j/2,0,j/2+.5,1),True)
        abox(a,0,1.116,2.187,.411,.082,.038,shade2,bottom=shade1)
        abox(a,0,1.108,2.916,.069,.055,.082,shade2,taper=1.32)
        abox(b,0,1.208,1.963,.398,.333,.166,shade1,top=shade2)
        for side in (-1,1):
            x,y,z=polar(b+.077*side,1.222,2.117)
            order(x,y,z,.913,.075,'char' if i==2 or (i==1 and side==1) else 'shaft',8,b,True)
        # Sculpted S-profile stone consoles with a rolled foot
        profile=[(1.28,1.786),(1.655,1.786),(1.656,1.915),(1.621,1.953),(1.558,1.969),
                 (1.498,2.017),(1.458,2.121),(1.42,2.207),(1.356,2.227),(1.28,2.227)]
        l,r=([loc(b,u,d,h) for d,h in profile] for u in (-.069,.069))
        face(l,shade1);face(r[::-1],shade1)
        for j in range(1,len(l)-1):
            face([l[j],r[j],r[j+1],l[j+1]],shade2)
        for side in (-1,1):
            pt=[loc(b,side*.071,1.565+.068*cos(f*TAU/9),1.886+.068*sin(f*TAU/9)) for f in range(9)]
            face(pt if side==-1 else pt[::-1],shade2)
        abox(b,0,1.219,3.019,.396,.33,.125,shade2,bottom='soffit')
    mark('peristyle')
    tier([(3.022,1.106),(3.046,1.27,'soffit'),(3.139,1.27,'frieze',6),
          (3.164,1.33,'worn'),(3.218,1.33,'dentil',6),(3.239,1.365,'pale'),(3.264,1.365,'band',3),
          (3.264,1.014,'cap')],36)
    for i in range(12):
        a=i*step; b=a+step/2
        abox(b,0,1.268,3.263,.166,.152,.182,'rock')
        abox(b,0,1.268,3.445,.186,.174,.032,'pale',bottom='worn')
        for j in range(5):
            v=a+(j-2)*.089
            abox(v,0,1.283,3.263,.054,.068,.069,'worn',top=False,taper=.68)
            abox(v,0,1.283,3.332,.0367,.0462,.085,'rock',top=False,taper=1.46)
    tier([(3.411,1.23),(3.411,1.329,'soffit'),(3.449,1.329,'band',3),(3.449,1.23,'pale'),
          (3.411,1.23,'mortar')],36)
    mark('balusters')
    # Attic with circular lights, spandrel blocks and stepped lead flashing
    for i in range(12):
        a=i*step; b=a+step*.5
        for j in range(2):
            l=a+(j-1)*step/2;r=l+step/2
            face([polar(l,1.054,3.245),polar(r,1.054,3.245),polar(r,1.054,3.729),polar(l,1.054,3.729)],
                 'attic'+str(int(i in (2,3))),uvrect(j/2,0,j/2+.5,1),True)
        abox(b,0,1.041,3.255,.103,.125,.458,'smoke' if i==2 else 'rock')
        abox(b,0,1.073,3.608,.149,.129,.074,'smoke' if i==2 else 'worn',bottom='soffit')
    tier([(3.669,1.05),(3.683,1.132,'soffit'),(3.735,1.132,'band',4),(3.754,1.213,'strip'),
          (3.798,1.213,'goldband',4),(3.818,1.19,'old')],48)
    mark('attic')

Z0=3.81
R=1.19
H=1.84
DT=1.35/12
DA=TAU/64
HIT=12*DA
TH=7*DT
def skin(a,t):
    return polar(a,R*cos(t),Z0+H*sin(t))
def normal(a,t):
    return Vector((sin(a)*cos(t)/R,-cos(a)*cos(t)/R,sin(t)/H)).normalized()
def tangent(a):
    return Vector((cos(a),sin(a),0))
def dent(a,t,depth):
    return skin(a,t)+normal(a,t)*depth

def opening(edges):
    # The cut stops on the exposed thickness of the lead skin. Beyond this is
    # a separate, deep charred lining and an incomplete timber substructure.
    r=random.Random(402)
    n=len(edges)
    wall=[];lower=[];crown=[]
    for a,t,z in edges:
        wall.append(dent(a,t,z));lower.append(dent(a,t,-.045-r.random()*.032))
        crown.append(dent(a,t,-.236))
    for i in range(n):
        j=(i+1)%n
        face([wall[i],wall[j],lower[j],lower[i]],r.choice(['burnt','raw','fragment']))
        face([lower[i],lower[j],crown[j],crown[i]],'charcoal' if i%3 else 'black')
        face([crown[i],crown[j],dent(HIT,TH,-.31)],'black')
        # Some sheets are only lifted at the very edge, others have folded
        # sharply back on themselves, leaving the scorched wood uncovered.
        if i in (1,4,7,8,12,15,18): continue
        a,t,z=edges[i];b,u,w=edges[j]
        k=r.uniform(1.14,1.43)
        v=r.uniform(.023,.073)
        def fold(A,B,kk,h):
            return dent(HIT+(A-HIT)*kk,TH+(B-TH)*kk,h)
        p=fold(a,t,k,v);q=fold(b,u,k*.87,v*.89)
        face([wall[i],p,q,wall[j]],'raw' if i%2 else 'peel')
        if i%3:
            e=fold(a*.68+b*.32,t*.68+u*.32,k+.42,v*.68+.02)
            face([p,e,q],'blister' if i%2 else 'fragment')
    o=skin(HIT,TH)
    axis=normal(HIT,TH); x=tangent(HIT); y=axis.cross(x)
    def pt(u,v,d):return o+x*u+y*v-axis*d
    for dx,f,t in [(-.106,-.284,.248),(.009,-.253,-.083),(.018,.29,.128),(.116,.254,-.012)]:
        a=pt(dx,f,.105);b=pt(dx-.024,t,.093)
        beam(a,b,.026,'wood',.034,'break')
        if dx>0:
            v=pt(dx-.031,t+(.042 if t<0 else -.043),.087)
            face([b-x*.013,b+x*.012,v],'break')
    beam(pt(-.272,-.032,.148),pt(.278,.015,.152),.031,'wood',.028,'wood')
    beam(pt(-.176,.143,.165),pt(.066,-.137,.166),.018,'strip',end='burnt')
    beam(pt(.163,-.219,.073),pt(.126,-.093,.049),.013,'burnt',end='raw')

def vault():
    # Shared boundary table ensures the opening is a real break in both layers.
    rand=random.Random(69)
    border=([(i,5) for i in range(9,15)]+[(15,j) for j in range(5,9)]+
            [(i,9) for i in range(15,9,-1)]+[(9,j) for j in range(9,5,-1)])
    grid={(i,j):(i*DA,j*DT,0) for i in range(65) for j in range(13)}
    for k,(i,j) in enumerate(border):
        ang=(k-3)*TAU/20-pi/2
        size=rand.uniform(.88,1.14)
        grid[i,j]=(HIT+.267*cos(ang)*size,TH+.143*sin(ang)*size,rand.uniform(-.026,.022))
    for i in range(64):
        bay=i//4
        tex='shell'+str(bay if 1<=bay<=4 else 0)
        for j in range(12):
            if 9<=i<15 and 5<=j<9:continue
            points=[grid[k] for k in ((i,j),(i+1,j),(i+1,j+1),(i,j+1))]
            uv=[(sat(a/(4*DA)-bay),sat(t/1.35)) for a,t,_ in points]
            face([dent(*p) for p in points],tex,uv,True)
    opening([grid[k] for k in border])
    mark('shell and opening')
    # Five-sided raised ogee ribs. One meridian terminates on the broken lip.
    for i in range(16):
        a=i*4*DA; rows=[]
        for j in range(13):
            _,t,z=grid[i*4,j]
            half=.034*(1-.47*(j/12)**2)
            if i==3 and j in (5,9): z+=.013
            x=tangent(a)
            rows.append([dent(a,t,z+h)+x*u*half for u,h in
                    ((-1,-.006),(-.98,.014),(-.58,.033),(.58,.033),(.98,.014),(1,-.006))])
        for j in range(12):
            if i==3 and 5<=j<9:continue
            stripped=(i==3 or (i==2 and j<9) or (i==4 and 2<=j<10))
            tarnished=(i in (1,5) and j in (2,6,7))
            sheets=['strip','old','gold','bright','strip']
            if stripped:
                sheets=['charcoal','strip','blister' if j%2 else 'fragment','burnt','charcoal']
            elif tarnished:sheets=['strip','burnt','old','raw','strip']
            for k,c in enumerate(sheets):
                face([rows[j][k],rows[j][k+1],rows[j+1][k+1],rows[j+1][k]],c,smooth=k==2)
            if j in (1,4,9) and not stripped:
                b=skin(a,j*DT)+normal(a,j*DT)*.023
                beam(b-tangent(a)*.036,b+tangent(a)*.036,.022,'gold',.024,'old')
        if i==3:
            face(rows[5],'burnt');face(rows[9][::-1],'raw')
    mark('ribs')
    # Dimensional bosses and acanthus leaves sit on the painted trophies.
    for i in range(16):
        a=(i+.5)*TAU/16
        dark=i in (2,3)
        col,side,tip=('blister','strip','raw') if dark else ('gold','old','bright')
        t=1.35*145/760
        base=skin(a,t); out=normal(a,t)
        X=tangent(a); Y=out.cross(X)
        rings=[]
        for size,h in ((1,-.008),(.78,.027),(.59,.035)):
            rings.append([base+out*h+size*(.078*cos(j*pi/5)*X+.16*sin(j*pi/5)*Y) for j in range(10)])
        connect(rings[0],rings[1],side);connect(rings[1],rings[2],col)
        for j in range(10):
            face([rings[2][j],rings[2][(j+1)%10],base+out*.058],tip if j<5 else col)
        if dark:continue
        for u in (-1,1):
            p=dent(a+.018*u,t-.056,.017)
            q=dent(a+.122*u,t-.001,.021)
            v=dent(a+.141*u,t+.085,.011)
            w=dent(a+.031*u,t+.048,.024)
            loop=[p,q,v,w]
            if u<0: loop.reverse()
            for j in range(4):
                face([loop[j],loop[(j+1)%4],dent(a+u*.077,t+.022,.049)],tip if j==1 else col)
    mark('ornaments')

def lantern():
    # Crown, open colonnade, bell and needle. The last vertex is exactly z=7.
    tier([(5.54,.265),(5.593,.331,'old'),(5.626,.331,'goldband',4),(5.636,.302,'bright'),
          (5.687,.265,'gold'),(5.708,.298,'old'),(5.738,.30,'goldband',4)],24,cap='old',under='copper')
    for i in range(8):
        a=i*TAU/8
        x,y,z=polar(a,.216,5.737)
        box(x,y,z,.081,.081,.049,'old',a,top='gold')
        lathe(x,y,[(5.779,.041),(5.804,.041,'bright'),(5.82,.032,'old'),
                   (6.103,.026,'gold'),(6.135,.041,'bright')],7)
        box(x,y,6.131,.081,.081,.041,'old',a,top=False,bottom='old')
        p=polar(a,.285,5.76); q=polar(a,.239,5.91)
        beam(p,q,.029,'gold',.043)
    tier([(6.157,.238),(6.184,.278,'old'),(6.22,.28,'goldband',4),
          (6.237,.299,'bright'),(6.254,.284,'old'),(6.279,.217,'gold')],24,under='copper')
    prof=[(6.276,.224),(6.326,.222,'old'),(6.385,.197,'gold'),(6.441,.139,'gold'),
          (6.477,.087,'gold'),(6.536,.063,'old'),(6.555,.078,'bright')]
    tier(prof,16,cap='gold')
    for i in range(8):
        a=i*pi/4
        for s,e in zip(prof[1:4],prof[2:5]):
            beam(polar(a,s[1],s[0]),polar(a,e[1],e[0]),.018,'bright')
    tier([(6.55,.055),(6.616,.031,'gold'),(6.642,.058,'old'),(6.653,.058,'bright'),
          (6.662,.036,'gold'),(6.679,.058,'old'),(6.716,.073,'gold'),
          (6.76,.06,'gold'),(6.787,.033,'bright'),(6.817,.033,'old'),(7.,0,'gold')],12)
    mark('lantern')

def materials(img):
    mats={}
    for k,rough in [('Stone',.94),('Lead',.86),('Gilt',.84),('Paving',.98),('Dark',.91)]:
        m=bpy.data.materials.new(k)
        m.use_nodes=True
        nt=m.node_tree
        bs=nt.nodes.get('Principled BSDF')
        bs.inputs['Metallic'].default_value=0.
        bs.inputs['Roughness'].default_value=rough
        im=nt.nodes.new('ShaderNodeTexImage')
        im.location=(-420,240)
        im.image=img
        nt.links.new(im.outputs['Color'],bs.inputs['Base Color'])
        mats[k]=m
    return mats
def export():
    global part
    bpy.ops.wm.read_factory_settings(use_empty=True)
    img=bake()
    mats=materials(img)
    root=bpy.data.objects.new(ROOT,None)
    bpy.context.collection.objects.link(root)
    for name,funcs in [('Base',[plinth]),('Church',[chapel]),('Dome',[drum,vault,lantern])]:
        part=Part(name)
        for fun in funcs:fun()
        part.make(root,mats)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',export_yup=True,
        export_apply=True,export_keep_originals=False,export_materials='EXPORT',
        export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
        export_animations=False,export_skins=False,export_morph=False,
        export_cameras=False,export_lights=False,export_texcoords=True,export_normals=True)
    log('Wrote',GLB.name,GLB.stat().st_size,'bytes')

def verify():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    raw=GLB.read_bytes()
    magic,version,size,jl,kind=struct.unpack_from('<4s4I',raw)
    assert magic==b'glTF' and version==2 and size==len(raw) and kind==0x4e4f534a
    doc=json.loads(raw[20:20+jl])
    assert len(doc['images'])==1
    for im in doc['images']:
        log('Image',im)
        assert 'bufferView' in im and 'uri' not in im and im['mimeType']=='image/jpeg'
        view=doc['bufferViews'][im['bufferView']]
        start=28+jl+view.get('byteOffset',0)
        assert raw[start:start+2]==b'\xff\xd8'
    assert not any(doc.get(s) for s in ['animations','cameras','skins'])
    assert 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    assert len(doc['buffers'])==1 and 'uri' not in doc['buffers'][0]
    tris=0
    for m in doc['meshes']:
        for p in m['primitives']:
            assert p.get('mode',4)==4 and 'TEXCOORD_0' in p['attributes'] and 'TEXCOORD_1' not in p['attributes']
            tris+=doc['accessors'][p['indices']]['count']//3
    for m in doc['materials']:
        assert m['pbrMetallicRoughness']['roughnessFactor']>=.8
        assert doc['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]['source']==0
    bpy.ops.import_scene.gltf(filepath=str(GLB))
    bpy.context.view_layer.update()
    objects=sorted(bpy.context.scene.objects,key=lambda o:o.name)
    assert {o.name for o in objects}=={ROOT,'Church','Dome','Base'}
    assert len(bpy.data.images)==1 and tuple(bpy.data.images[0].size)==(N,N)
    lines=[];total=0;positions=[]
    for obj in objects:
        parent=obj.parent.name if obj.parent else '—'
        if obj.name==ROOT:
            assert obj.type=='EMPTY' and not obj.parent and obj.matrix_world.translation.length<.0001
            lines.insert(0,f'| {ROOT} | — | 0 | — |')
            log(ROOT,'parent',parent,'origin',tuple(obj.matrix_world.translation))
            continue
        assert parent==ROOT and len(obj.data.uv_layers)==1
        obj.data.calc_loop_triangles()
        n=len(obj.data.loop_triangles);total+=n
        mats=', '.join(m.name for m in obj.data.materials)
        lines.append(f'| {obj.name} | {parent} | {n:,} | {mats} |')
        log(obj.name,'parent',parent,n,'triangles, materials',mats)
        for v in obj.data.vertices:
            x,y,z=obj.matrix_world@v.co
            positions.append((x,z,-y))
    bounds=[(min(axis),max(axis)) for axis in zip(*positions)]
    dims=[hi-lo for lo,hi in bounds]
    names=sorted(m['name'] for m in doc['materials'])
    log('Fresh GLB import, triangles:',total,'indexed:',tris)
    log('Bounds in glTF (X, height, Z):',bounds,'size',dims)
    log('Materials:',names,'file size',len(raw),'bytes')
    assert all(abs(a-b)<.02 for a,b in zip(dims,(5,7,5)))
    assert all(abs(p-q)<.0001 for axis,want in zip(bounds,[(-2.5,2.5),(0,7),(-2.5,2.5)]) for p,q in zip(axis,want))
    assert total==tris and total<=20000 and len(raw)<6000000
    assert names==['Dark','Gilt','Lead','Paving','Stone']
    NOTES.write_text(f"""# Paris · Dôme des Invalides

Original static RTS landmark. Rebuilt and verified with Blender {bpy.app.version_string}.

## Export check

The script inspected the GLB and re-imported it in a fresh Blender process. The indexed triangle count matches the imported mesh count.

| Object | Parent | Triangles | Materials |
| --- | --- | ---: | --- |
"""+'\n'.join(lines)+f"""

**{total:,} triangles** across the three meshes ({100*total/20000:.1f}% of the budget). The GLB is **{len(raw):,} bytes** ({len(raw)/1000000:.2f} MB).

| glTF axis | Minimum | Maximum | Tiles |
| --- | ---: | ---: | ---: |
"""+'\n'.join(f'| {a} | {lo:.3f} | {hi:.3f} | {d:.3f} |' for a,(lo,hi),d in zip(('X','Y (height)','Z'),bounds,dims))+f"""

The root is at street level at (0, 0, 0). One unit equals one tile. The portico faces +Z. The breach is cut through the +X dome skin. There are no lights, cameras, animations or skins in the GLB.

All five materials use the same embedded 2048 × 2048 JPEG at quality 88. The image occupies buffer view {im['bufferView']} ({view['byteLength']:,} bytes) and has no URI. All meshes have a single UV set. The script bakes the atlas procedurally in UV space, reusing regions for repeated architectural elements. Four adjoining dome panels carry localized stripping and soot.

## Scope and simplifications

The chapel is an original exterior interpretation for a distant camera. Small window recesses, glazing bars, stone carving and most garlands are painted into the atlas. The torn rim, peeled sheets, broken supports, raised bosses and meridian ribs use geometry. The dark recess behind the opening is local to the breach. There is no complete interior. No flat-colour fallback was needed.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_invalides_dome.py` in this directory. A second headless Blender process checks the saved GLB, rewrites these measurements and renders both PNGs. Only the previews include the surrounding street and studio lighting.
""")
    log('All export checks passed')

def ground():
    bpy.ops.mesh.primitive_plane_add(size=50,location=(0,0,-.002))
    obj=bpy.context.object
    mat=bpy.data.materials.new('Preview street')
    obj.data.materials.append(mat);mat.use_nodes=True
    graph=mat.node_tree
    def node(typ):return graph.nodes.new('ShaderNode'+typ)
    def link(a,b):graph.links.new(a,b)
    p=graph.nodes.get('Principled BSDF')
    p.inputs['Roughness'].default_value=1.
    uv=node('TexCoord').outputs['Object']
    brick=node('TexBrick');brick.offset=.5;brick.offset_frequency=2
    link(uv,brick.inputs[0])
    for key,val in [('Color1',(.132,.14,.155,1)),('Color2',(.087,.094,.1,1)),('Mortar',(.056,.059,.063,1)),
                    ('Mortar Size',.0045),('Mortar Smooth',.85),('Scale',1.),('Brick Width',.36),('Row Height',.189)]:
        brick.inputs[key].default_value=val
    noise=node('TexNoise');noise.inputs['Scale'].default_value=24.
    link(uv,noise.inputs[0])
    mixnode=node('MixRGB');mixnode.blend_type='MULTIPLY';mixnode.inputs[0].default_value=.42
    link(brick.outputs['Color'],mixnode.inputs[1]);link(noise.outputs[0],mixnode.inputs[2])
    link(mixnode.outputs[0],p.inputs['Base Color'])
def light(x,y,z,power,size,col):
    bpy.ops.object.light_add(type='AREA',location=(x,y,z))
    obj=bpy.context.object
    obj.data.energy=power
    obj.data.shape='DISK';obj.data.size=size
    obj.data.color=col
    obj.rotation_euler=(Vector((0,0,2))-obj.location).to_track_quat('-Z','Y').to_euler()
def render():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=20
    sc.cycles.max_bounces=4
    sc.cycles.use_denoising=True
    sc.render.resolution_x=sc.render.resolution_y=1440
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.world=bpy.data.worlds.new('Cloud cover')
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.69,.79,.96,1)
    bg.inputs[1].default_value=.66
    points=[o.matrix_world@v.co for o in sc.objects if o.type=='MESH' for v in o.data.vertices]
    ground()
    light(-4,-6,11,1150,6.,(1.,.94,.82))
    light(5,3,9,665,5.,(.84,.91,1.))
    bpy.ops.object.camera_add()
    cam=bpy.context.object
    sc.camera=cam
    cam.data.type='ORTHO'
    for top,name in [(False,'preview.png'),(True,'preview-top.png')]:
        az,el=(0,pi/2) if top else (radians(38),radians(50))
        to=Vector((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
        up=Vector((-sin(az)*sin(el),cos(az)*sin(el),cos(el)))
        cam.rotation_euler=(pi/2-el,0,az)
        ys=[p.dot(up) for p in points]
        mid=(max(ys)+min(ys))/2
        cam.location=to*20+up*mid
        cam.data.ortho_scale=(max(ys)-min(ys))*(1.13 if top else 1.135)
        sc.render.filepath=str(HERE/name)
        log('Rendering',name)
        bpy.ops.render.render(write_still=True)

def main():
    if '--check-render' in sys.argv:
        verify()
        render()
    elif '--check' in sys.argv:
        verify()
    else:
        export()
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--check-render'],cwd=HERE,check=True)
if __name__=='__main__':main()
