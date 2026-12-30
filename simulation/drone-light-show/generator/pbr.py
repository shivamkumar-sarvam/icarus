"""Surface materials: colour, height (turned into a normal map) and roughness, tileable. Leaves come from the site photos."""
import math, os
import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter, zoom
from textures import noise, H
def lin(c): return (np.asarray(c)/255.)**2.2
def img(a): return Image.fromarray(np.clip(a,0,255).astype(np.uint8))
def normal(h,strength):
    """h in texture pixels of height -> glTF (OpenGL style) normal map"""
    dx=(np.roll(h,-1,1)-np.roll(h,1,1))/2*strength; dy=(np.roll(h,-1,0)-np.roll(h,1,0))/2*strength
    n=np.stack([-dx,dy,np.ones_like(h)],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True); return img((n*.5+.5)*255)
def rough(r): r=np.clip(r,.03,1); return img(np.stack([np.ones_like(r),r,np.zeros_like(r)],-1)*255)      # G = roughness, B = metal
def big(n,octs,seed):                                         # wide blurs done at quarter size
    return zoom(noise(n//4,[(max(s/4,.5),w) for s,w in octs],seed),4,order=1,mode='grid-wrap',grid_mode=True)
def ramp(x,a,b): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def tint(base,v): return np.array(base,float)[None,None]*v[...,None]
N=1024
def plaster(seed,dirt):
    fine=noise(N,[(.8,.5),(2.5,.7),(7,.5)],seed); trowel=big(N,[(24,1),(70,.6)],seed+1); r=np.random.default_rng(seed+2)
    st=gaussian_filter(r.standard_normal((N//2,N//2)),(70,1.2),mode='wrap'); st=zoom(st/st.std(),2,order=1,mode='grid-wrap',grid_mode=True)
    blot=ramp(big(N,[(40,1),(12,.5)],seed+3),.6,2.4); crack=np.exp(-(np.abs(big(N,[(60,1),(20,.35)],seed+5))/.012)**2)*ramp(big(N,[(90,1)],seed+6),.3,1.2)
    v=.94+.012*fine+.02*trowel-dirt*(.10*ramp(st,.6,2.6)+.12*blot)-.25*dirt*crack
    c=tint((255,255,255),v); c-=(dirt*(.05*ramp(st,.6,2.6)+.05*blot))[...,None]*np.array([0,18,46]); h=fine*.55+trowel*1.4-crack*2.5
    return img(c),normal(h,.55),rough(.86+.05*trowel-.1*blot)
def asphalt():
    g=noise(N,[(.9,1),(2.2,.7)],3); w=big(N,[(30,.6),(110,1)],4); crack=np.exp(-(np.abs(big(N,[(80,1),(18,.3)],8))/.010)**2)*ramp(big(N,[(100,1)],9),.5,1.4)
    stone=ramp(g,.9,2.3); v=.40+.035*g+.035*w+.12*stone-.18*crack; return img(tint((222,222,230),v)),normal(g*1.3-crack*4,.9),rough(.88+.05*g-.10*ramp(w,1,2.4))
def tiles(nx,ny,base,joint,var,seed,gap=5,offset=0.,stain=.10,rgh=.62,grain=.02):
    y,x=np.mgrid[0:N,0:N]; th,tw=N/ny,N/nx; row=(y//th).astype(int); X=(x+(row%2)*offset*tw)%N; col=(X//tw).astype(int); r=np.random.default_rng(seed)
    dx=np.minimum(X%tw,tw-X%tw); dy=np.minimum(y%th,th-y%th); e=np.minimum(dx,dy); j=1-ramp(e,gap*.4,gap)
    tone=r.normal(1,var,(ny,nx))[row,col]; hue=r.normal(0,var*.14,(ny,nx,3))[row,col]; f=noise(N,[(.8,.8),(3,.7)],seed+1); s=big(N,[(34,1),(12,.5),(100,.8)],seed+2); wet=ramp(s,.7,2.1); edge=np.exp(-e/16)
    v=tone*(1+grain*f-stain*wet-.10*edge); c=tint(base,v)*(1+hue); c=c*(1-j[...,None])+np.array(joint,float)*(1+.05*f[...,None])*j[...,None]
    tl=r.normal(0,1,(2,ny,nx)); hh=(tl[0][row,col]*((X%tw)/tw-.5)+tl[1][row,col]*((y%th)/th-.5))*1.6
    return img(c),normal(hh*(1-j)-j*4+f*.35,.6),rough(rgh+.05*f-.20*wet*(1-j)+.25*j)
def terrace(): return tiles(4,4,(186,177,168),(112,106,102),.030,6,gap=4)
def paving(): return tiles(8,16,(164,152,143),(98,90,86),.075,5,gap=4,offset=.5,rgh=.84,grain=.05)
def concrete(seed=9):
    f=noise(N,[(.8,.7),(3,.8)],seed); w=big(N,[(18,.7),(70,1)],seed+1); pit=ramp(noise(N,[(2.0,1)],seed+2),2.1,3.2); wet=ramp(w,.8,2.4)
    return img(tint((180,174,166),.93+.022*f+.05*w-.22*pit-.12*wet)),normal(f*.7+w-pit*5,.7),rough(.88+.05*f-.12*wet)
def grass():
    f=noise(N,[(1,1),(2.5,.8)],10); w=big(N,[(20,.8),(80,1)],11); c=tint((92,98,58),1+.17*f+.14*w); c+=ramp(w,.4,2)[...,None]*np.array([34,18,8]); return img(c),normal(f*2,.9),rough(.95+0*f)
def rooftile(displaced=False):
    """8 courses of 12 clay tiles. The displaced version leaves the shape to the real geometry."""
    y,x=np.mgrid[0:N,0:N]; th,tw=N/8,N/12; row=(y//th).astype(int); col=(x//tw).astype(int); r=np.random.default_rng(4); q=(y%th)/th; p=(x%tw)/tw
    f=noise(N,[(1,.7),(4,.8)],12); w=big(N,[(16,1),(60,1)],13); moss=ramp(w,.5,2.2); lichen=ramp(noise(N,[(3,1)],14),1.7,2.6)
    tone=r.normal(1,.10,(8,12))[row,col]; hue=r.normal(0,.05,(8,12))[row,col]; v=tone*(1+.045*f-.28*moss)*(1-.38*np.exp(-q*14))*(.84+.2*np.sin(p*math.pi))
    c=tint((178,104,78),v); c[...,0]*=1+hue; c[...,2]*=1-hue; c=c*(1-.35*lichen[...,None])+np.array([168,160,146.])*.35*lichen[...,None]
    h=0*q if displaced else np.sin(p*math.pi)*12+q*9; return img(c),normal(h+f*.7,.55),rough(.86+.04*f)
def corr():
    n=512; y,x=np.mgrid[0:n,0:n]; h=np.sin(x/n*2*math.pi*16)*4; w=noise(n,[(8,.6),(50,1)],41); rust=ramp(noise(n,[(3,.6),(18,1)],42),1.0,2.3)
    c=tint((206,212,216),.93+.03*w)*(1-.55*rust[...,None])+np.array([136,88,58.])*.55*rust[...,None]; return img(c),normal(h,1.),rough(.45+.4*rust)
def rattan():
    n=512; y,x=np.mgrid[0:n,0:n]; s=16; k=((x//s+y//s)%2)==1; a,b=(x%s)/s,(y%s)/s; h=np.where(k,np.sin(a*math.pi)*(.7+.3*np.sin(b*math.pi)),np.sin(b*math.pi)*(.7+.3*np.sin(a*math.pi)))
    return img(tint((84,78,80),.35+.7*h)),normal(h*5,.9),rough(.62-.1*h)
def bark():
    n=512; r=np.random.default_rng(15); a=gaussian_filter(r.standard_normal((n,n)),(9,1.6),mode='wrap'); a/=a.std(); f=noise(n,[(1,.6),(3,.8)],16); cr=ramp(-a,.2,1.7)
    return img(tint((124,108,94),1+.10*f-.5*cr)),normal(a*4+f,.8),rough(.95+0*f)
def cloth():
    n=512; y,x=np.mgrid[0:n,0:n]; h=np.sin(x*math.pi/2)*np.sin(y*math.pi/2); w=noise(n,[(20,.6),(60,1)],17); d=ramp(w,.7,2.3); return img(tint((255,255,255),.96+.03*w-.12*d)),normal(h*.5+w*3,.5),rough(.85+.05*w)
def paint():                                                  # brushed or sprayed metal: slight waviness and dirt
    n=512; w=noise(n,[(3,.3),(30,1)],22); d=ramp(noise(n,[(2,.5),(14,1)],23),1.2,2.8); return img(tint((255,255,255),.97+.02*w-.18*d)),normal(w*1.2,.35),rough(.42+.06*w+.3*d)
def rust():
    n=512; w=noise(n,[(1.2,.6),(9,1)],24); return img(tint((255,255,255),.82+.13*w)),normal(w*1.6,.7),rough(.86+.08*w)
def parapet():
    """Grey paint flaking off old concrete, like the parapet top in the site photos."""
    a=big(N,[(46,1),(14,.55),(5,.22)],61); f=noise(N,[(.8,.7),(3,.6)],62); w=big(N,[(100,1),(30,.5)],63); fl=ramp(a,.95,1.02); edge=np.exp(-((a-.98)/.05)**2); fl2=ramp(big(N,[(20,1),(6,.5)],64),1.45,1.52)
    c=tint((206,205,207),.95+.013*f+.035*w)*(1-fl[...,None])+tint((172,169,166),.95+.05*f+.05*w)*fl[...,None]; c=c*(1-.10*fl2[...,None])*(1-.13*edge[...,None]); c-=np.clip(w-.4,0,2)[...,None]*np.array([7,8,11.])
    return img(c),normal(f*.13-fl*2.2-fl2*.9+w,.7),rough(.62+.24*fl+.05*f-.08*np.clip(w,0,2))
def leaves(kind,col,cut=.0):
    """A sheet of 4 real leaf clusters. Light is evened out; the dark gaps between leaves become see-through toward the edge."""
    src=np.asarray(Image.open(f'{H}/photo/leaf_{kind}.jpg').convert('RGB').filter(ImageFilter.UnsharpMask(5,110,2))).astype(float); o=np.zeros((1024,1024,4)); r=np.random.default_rng(len(kind)); y,x=np.mgrid[0:512,0:512]/255.5-1
    for i in range(4):
        s=(slice(i//2*512,i//2*512+512),slice(i%2*512,i%2*512+512)); a=src[s]; L=a.mean(-1); lo=gaussian_filter(L,60); k=L/np.maximum(lo,12); kk=gaussian_filter(k,1.5)
        th=np.arctan2(y,x); wob=sum(r.normal(0,.055)*np.cos(m*th+r.uniform(0,6.28)) for m in range(2,9)); q=np.hypot(x,y)+wob
        t=np.interp(q,[0,.35,.72,.90,.97],[.30,.52,.98,1.5,9])+cut; sat=(a.max(-1)-a.min(-1))/np.maximum(a.max(-1),1); bad=((L>178)&(sat<.13))|((a[...,2]>a[...,1]*1.12)&(a[...,0]>a[...,1]*.95)); bad=gaussian_filter(bad.astype(float),5)>.12
        o[s][...,3]=ramp(kk,t-.09,t+.09)*255*(np.hypot(x,y)<.97)*~bad
        c=a/np.maximum(L,1)[...,None]; m=c.mean((0,1)); c=1+(c/m-1)*.8; c=c*(np.array(col,float)/np.mean(col)); o[s][...,:3]=np.clip(np.mean(col)*c*np.clip(k,.18,2.0)[...,None]**1.05,0,255)
    return Image.fromarray(o.astype(np.uint8),'RGBA')
def leafcore(sheet): return img(np.asarray(sheet)[:,:,:3].astype(float)*.62).resize((512,512),Image.LANCZOS)
def facade(seed,wall,glass=(40,46,54),lit=.34):
    """4x4 bays of ordinary shophouse wall: recessed windows, sills, grilles, curtains, damp streaks, a few lit rooms."""
    r=np.random.default_rng(seed); n=N; fine=noise(n,[(1,.6),(4,.6)],seed); w=big(n,[(20,.6),(80,1)],seed+1); v=1+.02*fine+.035*w; h=fine*.4; g=np.zeros((n,n)); C=np.ones((n,n,3))*np.array(wall,float); E=np.zeros((n,n,3)); s=n//4; st=seed%3
    y,x=np.mgrid[0:n,0:n]
    for i in range(4):
        C[i*s:i*s+16]*=.86; h[i*s:i*s+16]+=9; v[i*s+16:i*s+60]*=np.linspace(.86,1,44)[:,None]
        for j in range(4):
            a=.08 if st==0 else .22; x0,x1=int((j+a)*s),int((j+1-a)*s); y0,y1=int((i+.26)*s),int((i+(.80 if st!=2 else .95))*s)
            C[y0-7:y1+7,x0-7:x1+7]=np.minimum(np.array(wall,float)*1.1,250); W=np.ones((y1-y0,x1-x0,3))*np.array(glass,float)*r.uniform(.6,1.2); wy,wx=np.mgrid[0:1:(y1-y0)*1j,0:1:(x1-x0)*1j]
            on=r.random()<lit; col=np.array([(255,190,112),(255,216,160),(214,228,255)][r.integers(3)],float)*r.uniform(.4,.95); cur=r.random()
            if cur<.55:                                       # curtains, open by different amounts
                op=r.uniform(.1,.42); m=np.abs(wx-.5)>op; fold=.75+.25*np.sin(wx*(x1-x0)*.5+r.uniform(0,6)); cc=np.array([(196,176,150),(168,160,164),(150,118,104),(206,200,188)][r.integers(4)],float); W[m]=(cc*.55*fold[...,None])[m]; litm=np.where(m,.55*fold,1.)
            elif cur<.75: m=wy<r.uniform(.2,.7); W[m]=np.array([176,176,168.])*.7; litm=np.where(m,.7,1.)
            else: litm=.6+.4*wy
            if on: E[y0:y1,x0:x1]=col*litm[...,None]*(.75+.25*np.sin(wy*3)[...,None])
            for q in((.0,.03),(.485,.515),(.97,1.)): m=(wx>=q[0])&(wx<=q[1]); W[m]=(188,186,180); E[y0:y1,x0:x1][m]=0
            for q in((.0,.035),(.965,1.)): m=(wy>=q[0])&(wy<=q[1]); W[m]=(188,186,180); E[y0:y1,x0:x1][m]=0
            if r.random()<.45: m=(np.abs((wx*7)%1-.5)>.46)|(np.abs((wy*4)%1-.5)>.47); W[m]=(70,66,64); E[y0:y1,x0:x1][m]*=.1
            C[y0:y1,x0:x1]=W; v[y0:y1,x0:x1]=1; h[y0:y1,x0:x1]=-14; g[y0:y1,x0:x1]=1
            y2=min(n,y1+int(.18*s)); d=np.linspace(1,0,y2-y1)[:,None]*np.clip(gaussian_filter(r.standard_normal(x1-x0),2)*2+.4,0,1)[None]; v[y1:y2,x0:x1]*=1-.28*d; C[y1:y1+9,x0-12:x1+12]*=.93; h[y1:y1+9,x0-12:x1+12]+=10
            if st==1: C[y0-20:y0-8,x0-14:x1+14]=(142,92,76); h[y0-20:y0-8,x0-14:x1+14]+=14
    return img(C*v[...,None]),normal(h,.35),rough(np.where(g>0,.16,.88)),img(E)
def shop(seed,warm=(255,196,120)):
    """What you see through a lit shop front: shelves, goods, ceiling spots."""
    r=np.random.default_rng(seed); h,w=512,2048; y,x=np.mgrid[0:h,0:w]; a=np.ones((h,w,3))*np.array(warm,float)*.50*(1.15-.6*(y/h))[...,None]; X=0
    while X<w:
        q=int(r.uniform(120,300)); k=r.random()
        if k<.62:
            for sy in range(int(h*.22),int(h*.9),62):
                a[sy+50:sy+58,X+6:X+q-6]*=.45; px_=X+10
                while px_<X+q-16: g=int(r.uniform(7,20)); hh=int(r.uniform(22,44)); c=np.array([r.uniform(60,255),r.uniform(50,220),r.uniform(30,170)])*r.uniform(.35,.95); a[sy+50-hh:sy+50,px_:px_+g-1]=c; px_+=g
        elif k<.82: a[:,X:X+q]*=.42
        else: a[int(h*.3):int(h*.8),X+10:X+q-10]=np.array(warm)*1.0
        X+=q
    a[int(h*.86):]*=.5
    for _ in range(46): cx,cy=r.uniform(0,w),r.uniform(h*.03,h*.14); d=np.hypot(x-cx,(y-cy)*1.4); a+=np.array([255,236,205.])*(np.exp(-(d/7)**2)*1.6+np.exp(-d/46)*.24)[...,None]
    return img(gaussian_filter(a,(1.6,1.6,0)))
def cafe():
    """The Starbucks room: dark wood, pendant lamps, a lit counter and menu boards."""
    r=np.random.default_rng(77); h,w=512,2048; y,x=np.mgrid[0:h,0:w]; a=tint((92,62,40),.75+.25*np.sin(x/9)*.3+.1*gaussian_filter(r.standard_normal((h,w)),(30,2))*20); a*=(1.2-.8*y/h)[...,None]
    for X in(520,760,1000): a[70:170,X:X+200]=(30,27,25); a[84:92,X+20:X+150]=(210,200,180); [a.__setitem__((slice(104+q*14,107+q*14),slice(X+20,X+60+int(r.uniform(30,110)))),(150,142,128)) for q in range(4)]
    a[300:392,470:1300]=(150,104,66); a[318:372,500:900]=(255,226,170); a[318:372,500:900]*=(.7+.3*np.sin(x[318:372,500:900]/13))[...,None]; a[392:]*=.45
    for _ in range(26): X=int(r.uniform(0,w)); Y=int(r.uniform(300,400)); ww=int(r.uniform(16,40)); a[Y-int(r.uniform(30,70)):Y+80,X:X+ww]*=r.uniform(.25,.6)
    for _ in range(22): cx,cy=r.uniform(20,w-20),r.uniform(60,190); d=np.hypot(x-cx,y-cy); a+=np.array([255,206,140.])*(np.exp(-(d/8)**2)*1.5+np.exp(-d/60)*.34)[...,None]
    return img(gaussian_filter(a,(2,2,0)))
