#!/usr/bin/env python3
"""Choreograph the light show and write web/show.json + web/show.bin (shared by the browser preview and Gazebo).
Edit SHOW below to change patterns, order or timing, then run this file again. The build fails if drones get too close or too fast."""
import json, math, os, sys
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N=120; HZ=5; CENTER=np.array([-2.,-50.,50.]); PAD_Z=20.9+.12
MIN_GAP=1.2; MAX_SPEED=9.; MAX_ACC=5.
col=lambda h:np.array([int(h[i:i+2],16) for i in(0,2,4)],float)/255
SAFFRON,WHITE,GREEN,BLUE,GOLD,PINK,CYAN,VIOLET,RED=map(col,('ff8a1c','fff4e0','28e070','2f6bff','ffc02e','ff4f9a','2fe0ff','9a5cff','ff3b30'))
mix=lambda a,b,t:a*(1-np.asarray(t)[...,None])+b*np.asarray(t)[...,None]
# Formations return local points (u right, v up, w away, as seen from the terrace) and colours.
def along(paths,n):
    """Spread n points evenly along several polylines."""
    L=[np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))] for p in paths]; tot=sum(l[-1] for l in L)
    k=[max(2,int(round(n*l[-1]/tot))) for l in L]
    while sum(k)!=n: i=int(np.argmax([(l[-1]/q)*(1 if sum(k)<n else -1) for l,q in zip(L,k)])); k[i]+=1 if sum(k)<n else -1
    out=[]
    for p,l,q in zip(paths,L,k):
        closed=np.allclose(p[0],p[-1]); s=np.linspace(0,l[-1],q,endpoint=not closed); out.append(np.stack([np.interp(s,l,p[:,i]) for i in range(2)],1))
    return np.concatenate(out),np.repeat(np.arange(len(k)),k)
def globe(t):
    i=np.arange(N)+.5; ph=np.arccos(1-2*i/N); th=math.pi*(1+5**.5)*i+t*.32; r=13.5
    p=np.stack([r*np.sin(ph)*np.cos(th),r*np.cos(ph),r*np.sin(ph)*np.sin(th)],1); return p,mix(CYAN,VIOLET,.5+.5*np.sin(ph*3-t*1.4))
def chakra(t):
    a=t*.16; o=48; th=2*math.pi*np.arange(o)/o+a; P=[np.stack([15*np.cos(th),15*np.sin(th)],1)]; C=[np.tile(WHITE,(o,1))]
    for k in range(24):
        q=2*math.pi*k/24+a
        for r in ((12.6,9.6,6.8) if k%2==0 else (12.6,9.6)): P.append([[r*math.cos(q),r*math.sin(q)]]); C.append([mix(BLUE,CYAN,.35+.35*math.sin(r*.6-t*2.4))])
    m=N-o-60; th=2*math.pi*np.arange(m)/m-a; P.append(np.stack([4.0*np.cos(th),4.0*np.sin(th)],1)); C.append(np.tile(GOLD,(m,1)))
    p=np.concatenate(P); return np.c_[p,np.zeros(N)],np.concatenate(C)
def bird(t):
    f=math.sin(t*.98); P=[]
    for g in(-1,1):
        P.append(np.array([[1.6,1.8],[4.5,5.2],[8.5,7.4],[13,6.6],[17.5,3.6],[21,-.6]])*[g,1]); P.append(np.array([[19.2,-1.2],[15.6,.4],[14.4,-2.2],[11.2,-.2],[9.6,-3.0],[6.6,-1.0],[4.4,-3.6],[2.2,-2.6]])*[g,1])
        P.append(np.array([[5.6,3.0],[9.2,4.4],[13,3.4],[16.4,1.2]])*[g,1])
    P+= [np.array([[0,8.4],[1.1,6.8],[1.5,3.8],[1.3,-3.4],[.5,-6.6]]),np.array([[-.5,-6.6],[-1.3,-3.4],[-1.5,3.8],[-1.1,6.8]]),np.array([[-1.2,-7.8],[-4.4,-12.6],[-1.6,-11.6],[0,-13.6],[1.6,-11.6],[4.4,-12.6],[1.2,-7.8]])]
    q,k=along(P,N); r=np.clip(np.abs(q[:,0])/21,0,1); v=q[:,1]+4.1*f*r**1.5; w=-1.2*math.cos(t*.98)*r**1.5
    c=mix(SAFFRON,PINK,r); c=np.where((k==8)[:,None],GOLD,np.where((k>5)[:,None],WHITE,c)); return np.c_[q[:,0]*(1-.07*f*f*r),v,w],c
def petal(cx,cy,ang,L,Wd,n=24):
    s=np.linspace(0,1,n); w=np.sin(s**.8*math.pi)*Wd; l=np.r_[np.c_[s*L,w],np.c_[s[::-1]*L,-w[::-1]]]; c,q=math.cos(ang),math.sin(ang); return np.c_[cx+l[:,0]*c-l[:,1]*q,cy+l[:,0]*q+l[:,1]*c]
def lotus(t):
    o=.80+.20*float(smooth((t+5)/12)); P=[petal(0,-7,math.pi/2+a*o,L,w) for a,L,w in((0,19,4.4),(.62,17.5,3.3),(-.62,17.5,3.3),(1.18,16.5,2.8),(-1.18,16.5,2.8))]
    p,k=along(P,N-14); z=np.linspace(-1,1,14); base=np.c_[z*11,-10.6-1.7*np.cos(z*1.5)]; h=np.clip((p[:,1]+7)/19,0,1)
    c=np.concatenate([mix(PINK,WHITE,np.clip(h*1.1-.15+.18*np.sin(t*2-h*6),0,1)),np.tile(GREEN,(14,1))]); q=np.concatenate([p,base]); d=np.concatenate([np.array([0,2.4,-2.4,4.6,-4.6])[k],np.zeros(14)]); return np.c_[q,d],c
def text(word,H=12.5,W=7.0,gap=2.7):
    arc=lambda cx,cy,rx,ry,a0,a1:np.stack([cx+rx*np.cos(np.linspace(a0,a1,18)),cy+ry*np.sin(np.linspace(a0,a1,18))],1); p=math.pi
    G={'S':[np.r_[arc(.5,.75,.46,.25,.2*p,1.5*p),arc(.5,.25,.46,.25,.5*p,-.8*p)]],'A':[np.array([[0,0],[.5,1],[1,0]]),np.array([[.3,.36],[.7,.36]])],
     'R':[np.r_[[[0,0],[0,1],[.5,1]],arc(.55,.75,.42,.25,p/2,-p/2),[[.12,.5]]],np.array([[.55,.42],[.98,0]])],'V':[np.array([[0,1],[.5,0],[1,1]])],'M':[np.array([[0,0],[.06,1],[.5,.32],[.94,1],[1,0]])]}
    P=[];T=len(word)*W+(len(word)-1)*gap; L=[]
    for i,ch in enumerate(word):
        for s in G[ch]: P.append(np.c_[s[:,0]*W+i*(W+gap)-T/2,s[:,1]*H-H/2])
    q,k=along(P,N)
    def f(t):
        x=q[:,0]/T+.5; v=q[:,1]+.7*np.sin(x*5-t*1.3); return np.c_[q[:,0],v,2.2*np.sin(x*4+t*.8)],mix(SAFFRON,GOLD,.5+.5*np.sin(x*7-t*2.2))
    return f
def helix(t):
    n=N//2; s=np.arange(n)/(n-1); P=[];C=[]
    for k,(a,b) in enumerate(((SAFFRON,WHITE),(GREEN,CYAN))): th=s*2*math.pi*2.6+t*.42+k*math.pi; r=8.2+1.6*np.sin(s*6.28-t); P.append(np.stack([r*np.cos(th),-16+34*s,r*np.sin(th)],1)); C.append(mix(a,b,.5+.5*np.sin(s*12-t*3)))
    return np.concatenate(P),np.concatenate(C)
SHOW=[('Globe',globe,14),('Chakra',chakra,14),('Bird in flight',bird,15),('Lotus',lotus,14),('SARVAM',text('SARVAM'),14),('Double helix',helix,13)]
TRANS=10.; FIRST=17.5; LAST=21.; ARM=4.; CLIMB=11.; DOWN=13.   # seconds
gi,gj=np.meshgrid(np.arange(15),np.arange(8)); gx=(gi.ravel()-7)*1.3; gy=15.+(gj.ravel()-3.5)*1.25
PAD=np.c_[gx,gy,np.full(N,PAD_Z)]; STAGE=np.c_[gx*1.75,12+(gj.ravel()-3.5)*2.3,33.+(gj.ravel())*.9]
def world(q): return CENTER+np.c_[-q[:,0],-q[:,2],q[:,1]]
def smooth(s): s=np.clip(s,0,1); return s**3*(10-15*s+6*s*s)
segs=[]; t=ARM+CLIMB
for i,(nm,f,h) in enumerate(SHOW): d=TRANS if i else FIRST; segs.append((nm,f,t,t+d,t+d+h)); t+=d+h
back=t; END=back+LAST+DOWN+2; T=np.arange(0,END+1e-6,1/HZ)
# choose who flies where: shortest total squared distance keeps paths from crossing
def cost(a,b): return ((a[:,None]-b[None])**2).sum(-1)
perm=[]; prev=STAGE
for nm,f,a,b,c in segs:
    q=world(f(0)[0]); assert len(q)==N,(nm,len(q)); _,j=linear_sum_assignment(cost(prev,q)); perm.append(j); prev=world(f(c-b+TRANS)[0])[j]
_,home=linear_sum_assignment(cost(prev,STAGE))
def sample(i,t): nm,f,a,b,c=segs[i]; p,k=f(t-b+TRANS*.5); return world(p)[perm[i]],k[perm[i]]
Pn=np.zeros((len(T),N,3)); Cn=np.zeros((len(T),N,3)); rk=gj.ravel()
for n,t in enumerate(T):
    if t<ARM+CLIMB:
        s=smooth((t-ARM-(7-rk)*.28)/(CLIMB-2.2))[:,None]; Pn[n]=PAD*(1-s)+STAGE*s; tw=.35+.65*(.5+.5*np.sin(t*3+gx*.6+gy)); Cn[n]=WHITE*np.clip(t/2,0,1)*tw[:,None]
    elif t<back:
        i=max(k for k in range(len(segs)) if t>=segs[k][2]-1e-9); nm,f,a,b,c=segs[i]; B,cb=sample(i,t)
        if t<b:
            A,ca=(STAGE,np.tile(WHITE*.7,(N,1))) if i==0 else sample(i-1,t); s=smooth((t-a)/(b-a)); Pn[n]=A*(1-s)+B*s; Cn[n]=(ca*(1-s)+cb*s)*(1-.55*math.sin(math.pi*s))
        else: Pn[n],Cn[n]=B,cb
    else:
        A,ca=sample(len(segs)-1,t); s=smooth((t-back)/LAST); Pn[n]=A*(1-s)+STAGE[home]*s; Cn[n]=ca*(1-s)+WHITE*.6*s; d=t-back-LAST
        if d>0: s=smooth((d-rk[home]*.3)/(DOWN-2.2))[:,None]; Pn[n]=STAGE[home]*(1-s)+PAD[home]*s; Cn[n]=WHITE*.6*np.clip((END-t)/2,0,1)
air=(T>ARM+CLIMB*.75)&(T<END-DOWN*.75-2)
def gaps(P): return np.array([cKDTree(p).query(p,k=2)[0][:,1].min() for p in P])
raw=gaps(Pn)[air].min()
for it in range(260):                                   # push close pairs apart, smoothly in time
    D=np.zeros_like(Pn); worst=9.
    for n in np.where(air)[0]:
        for i,j in cKDTree(Pn[n]).query_pairs(MIN_GAP*1.12):
            v=Pn[n,i]-Pn[n,j]; d=np.linalg.norm(v); worst=min(worst,d); 
            if d<.05: v=np.array([0,0,1.]) if i<j else np.array([0,0,-1.]); d=max(d,.05); v=v*d
            D[n,i]+=v/d*(MIN_GAP*1.14-d)*.5; D[n,j]-=v/d*(MIN_GAP*1.14-d)*.5
    if worst>=MIN_GAP: break
    Pn+=gaussian_filter1d(D,5.,axis=0)*3.
v=np.diff(Pn,axis=0)*HZ; a=np.diff(v,axis=0)*HZ; speed=np.linalg.norm(v,axis=-1).max(); acc=np.linalg.norm(a,axis=-1).max(); gap=gaps(Pn); 
A_=np.linalg.norm(a,axis=-1).max(1); V_=np.linalg.norm(v,axis=-1).max(1)
if '--debug' in sys.argv: print('acc>5 at',[(float(T[i]),round(float(A_[i]),1)) for i in np.where(A_>MAX_ACC)[0]][:40],'fast at',[(float(T[i]),round(float(V_[i]),1)) for i in np.where(V_>MAX_SPEED)[0]][:20],segs and [(s[0],s[2],s[3],s[4]) for s in segs],back)
print(f'{N} drones, {END:.0f} s, closest pair in the air {gap[air].min():.2f} m (before spacing pass {raw:.2f}), on pad {gap[0]:.2f} m, top speed {speed:.1f} m/s, top acceleration {acc:.1f} m/s2, height up to {Pn[...,2].max():.0f} m, passes {it}')
low=Pn[air][...,2].min(); over=Pn[(Pn[...,1]<0.)][...,2].min(); print(f'lowest flight over the street {over:.1f} m (Norfolk pines are 30 m)')
meta=dict(drones=N,hz=HZ,samples=len(T),duration=float(END),chapters=[dict(name='Take-off',t=0)]+[dict(name=s[0],t=round(s[2],2),full=round(s[3],2),end=round(s[4],2)) for s in segs]+[dict(name='Landing',t=round(back,2))],layout='int16 cm xyz [sample][drone], then uint8 rgb [sample][drone]',stats=dict(min_gap=round(float(gap[air].min()),2),max_speed=round(float(speed),1),max_accel=round(float(acc),1),max_height=round(float(Pn[...,2].max()))))
json.dump(meta,open(f'{R}/web/show.json','w'),indent=1)
with open(f'{R}/web/show.bin','wb') as f: f.write(np.round(Pn*100).astype('<i2').tobytes()); f.write((np.clip(Cn,0,1)*255).astype(np.uint8).tobytes())
if '--plot' in sys.argv:
    from PIL import Image,ImageDraw
    im=Image.new('RGB',(1500,900),(10,14,30)); d=ImageDraw.Draw(im)
    for k,s in enumerate(segs):
        n=int((s[3]+(s[4]-s[3])*.5)*HZ); ox,oy=250+k%3*500,225+k//3*450
        for p,c in zip(Pn[n],Cn[n]): x=ox-(p[0]-CENTER[0])*7.6; y=oy-(p[2]-CENTER[2])*7.6; d.ellipse([x-4,y-4,x+4,y+4],fill=tuple((c*255).astype(int)))
        d.text((ox-230,oy-215),s[0])
    im.save(sys.argv[-1])
sys.exit(0 if gap[air].min()>=MIN_GAP-.02 and speed<=MAX_SPEED and acc<=MAX_ACC else 'LIMITS EXCEEDED')
