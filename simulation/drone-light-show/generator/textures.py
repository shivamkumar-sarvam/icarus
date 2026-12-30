"""Procedural textures plus sign textures straightened from the site photos."""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance
from scipy.ndimage import gaussian_filter
H=os.path.dirname(os.path.abspath(__file__)); rng=np.random.default_rng(7)
F='/System/Library/Fonts/Supplemental/'
def font(n,s):
    for p in (F+n,'/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p,s)
    return ImageFont.load_default(s)
def noise(n,octs,seed=0):
    r=np.random.default_rng(seed); o=np.zeros((n,n)); 
    for sg,w in octs: 
        a=gaussian_filter(r.standard_normal((n,n)),sg,mode='wrap'); o+=w*a/a.std()
    return o
def tone(base,o,amp): return Image.fromarray(np.clip(np.array(base)[None,None]*(1+amp*o[...,None]),0,255).astype(np.uint8))
def plaster(seed,streak=.007,amp=.016):
    n=512;o=noise(n,[(1,.4),(12,.7),(50,1)],seed)*amp
    r=np.random.default_rng(seed+1); st=gaussian_filter(r.standard_normal((n,n)),(60,1.5),mode='wrap'); o+=streak*st/st.std()
    return Image.fromarray((np.clip(.93+o,0,1)[...,None]*[255,255,255]).astype(np.uint8))
def asphalt():
    o=noise(512,[(.7,1),(20,.7),(70,.9)],3); return tone((88,88,94),o,.055)
def paving():
    im=tone((158,150,146),noise(512,[(.8,.7),(25,1)],5),.05); d=ImageDraw.Draw(im)
    for r in range(16):
        d.line([(0,r*32),(512,r*32)],fill=(124,117,114),width=2)
        for c in range(9): x=c*64+(r%2)*32; d.line([(x,r*32),(x,r*32+32)],fill=(126,119,116),width=2)
    return im
def terrace():
    im=tone((176,172,172),noise(512,[(1,.4),(30,1),(80,1)],6),.035); d=ImageDraw.Draw(im)
    for i in range(0,513,256): d.line([(i,0),(i,512)],fill=(128,125,126),width=3); d.line([(0,i),(512,i)],fill=(128,125,126),width=3)
    return im
def concrete(): return tone((172,166,158),noise(512,[(1,.5),(10,.5),(60,1)],9),.035)
def grass(): return tone((84,92,54),noise(512,[(1,1),(8,.8),(50,1)],10),.14)
def rooftile():
    n=512; y,x=np.mgrid[0:n,0:n]; row=(y%64)/64; col=((x+0)%43)/43
    sh=.78+.28*np.sin(col*math.pi)-.33*np.exp(-row*9)+.04*noise(n,[(1,.5),(20,1)],12)
    rr=np.random.default_rng(4).uniform(.88,1.1,(8,12)); v=rr[(y//64),(x//43)%12]
    return Image.fromarray(np.clip(np.array([190,112,86])[None,None]*(sh*v)[...,None],0,255).astype(np.uint8))
def corrugated(): 
    n=256; x=np.arange(n); s=.85+.15*np.sin(x/n*2*math.pi*16); return Image.fromarray((np.tile(s[None,:,None],(n,1,3))*[235,240,245]).clip(0,255).astype(np.uint8))
def rattan():
    n=256;y,x=np.mgrid[0:n,0:n]; k=((x//16+y//16)%2); s=.55+.45*np.where(k,np.sin((x%16)/16*math.pi),np.sin((y%16)/16*math.pi))
    return Image.fromarray((s[...,None]*[92,86,88]).astype(np.uint8))
def bark(): return tone((112,96,82),noise(256,[(1,.6),(4,1)],15),.17)
def cloth():
    return tone((255,255,255),np.minimum(noise(256,[(1,.3),(30,1)],16),1),.03)
def leaves(col,shape,n=512,count=170,flowers=None,seed=0):
    """Leaf-cluster card with cut-out alpha."""
    r=np.random.default_rng(seed); S=2; m=n*S; bg=tuple(int(c*.62) for c in col)
    im=Image.new('RGB',(m,m),bg); a=Image.new('L',(m,m),0); d=ImageDraw.Draw(im); da=ImageDraw.Draw(a)
    def leaf(cx,cy,L,W,ang,c):
        t=np.linspace(0,math.pi,9); ux,uy=math.cos(ang),math.sin(ang)
        pts=[(cx+ux*L*(1-math.cos(q))/2-uy*W*math.sin(q)/2, cy+uy*L*(1-math.cos(q))/2+ux*W*math.sin(q)/2) for q in t]
        pts+=[(cx+ux*L*(1-math.cos(q))/2+uy*W*math.sin(q)/2, cy+uy*L*(1-math.cos(q))/2-ux*W*math.sin(q)/2) for q in t[::-1]]
        d.polygon(pts,fill=c); da.polygon(pts,fill=255)
        d.line([(cx,cy),(cx+ux*L*.95,cy+uy*L*.95)],fill=tuple(int(q*.82) for q in c),width=2)
    for k in range(count):
        q=r.random()**.6*m*.40; th=r.uniform(0,2*math.pi); cx,cy=m/2+q*math.cos(th),m/2+q*math.sin(th)
        sh=.62+.55*(k/count)+r.uniform(-.12,.12); c=tuple(int(min(255,v*sh*r.uniform(.93,1.07))) for v in col)
        if shape=='mango':
            for j in range(5): leaf(cx,cy,m*.13,m*.028,th+(j-2)*.55+r.uniform(-.2,.2),c)
        elif shape=='broad': leaf(cx,cy,m*.10,m*.055,th+r.uniform(-1,1),c)
        elif shape=='feather':
            ang=th+r.uniform(-.7,.7); L=m*.2
            for j in range(9):
                p=j/9*L; 
                for sg in(-1,1): leaf(cx+math.cos(ang)*p,cy+math.sin(ang)*p,m*.05,m*.02,ang+sg*1.1,c)
    if flowers:
        for k in range(flowers[1]):
            q=r.random()**.5*m*.38; th=r.uniform(0,6.28); cx,cy=m/2+q*math.cos(th),m/2+q*math.sin(th)
            for j in range(6):
                c=tuple(int(min(255,v*r.uniform(.8,1.1))) for v in flowers[0]); e=m*.022
                ox,oy=cx+r.uniform(-1,1)*m*.02,cy+r.uniform(-1,1)*m*.02
                d.ellipse([ox-e,oy-e,ox+e,oy+e],fill=c); da.ellipse([ox-e,oy-e,ox+e,oy+e],fill=255)
    im.putalpha(a); return im.resize((n,n),Image.LANCZOS)
def palmfrond(col=(120,126,78)):
    im=Image.new('RGBA',(1024,384),tuple(int(c*.6) for c in col)+(0,)); d=ImageDraw.Draw(im); r=np.random.default_rng(1)
    for i in range(150):
        t=i/150; x=60+t*900; L=175*math.sin(min(1,t*1.5+.25)*math.pi*.62)*(1-.35*t)
        for sg in(-1,1):
            c=tuple(int(v*r.uniform(.75,1.2)) for v in col)+(255,); tx=x+70+r.uniform(-14,14)
            d.polygon([(x-3,192),(x+4,192),(tx,192+sg*(L+r.uniform(-14,8)))],fill=c)
    d.line([(0,192),(1000,192)],fill=(150,140,92,255),width=9); return im
def pinebranch(col=(56,70,58)):
    im=Image.new('RGBA',(512,256),tuple(int(c*.7) for c in col)+(0,)); d=ImageDraw.Draw(im); r=np.random.default_rng(2)
    for i in range(26):
        t=i/26;x=t*470;L=120*(1-t*.75)
        for sg in(-1,1):
            ex,ey=x+46,128+sg*L
            for k in range(14):
                q=k/14; px,py=x+46*q,128+sg*L*q
                c=tuple(int(v*r.uniform(.7,1.3)) for v in col)+(255,); d.ellipse([px-7,py-7,px+7,py+7],fill=c)
    d.line([(0,128),(490,128)],fill=(70,58,48,255),width=9); return im
def facade(seed,wall,glass=(62,72,84),cols=4,rows=4,lit=.0,emis=False):
    r=np.random.default_rng(seed); n=512; im=Image.new('RGB',(n,n),(0,0,0) if emis else wall); d=ImageDraw.Draw(im)
    if not emis:
        im=tone(wall,noise(n,[(1,.3),(40,1)],seed),.03); d=ImageDraw.Draw(im)
    cw,rh=n/cols,n/rows; style=seed%3
    for i in range(rows):
        if not emis: d.rectangle([0,i*rh,n,i*rh+7],fill=tuple(int(c*.82) for c in wall))
        for j in range(cols):
            x0,y0=j*cw+cw*(.08 if style==0 else .22),i*rh+rh*.25; x1,y1=(j+1)*cw-cw*(.08 if style==0 else .22),i*rh+rh*(.8 if style!=2 else .95)
            on=r.random()<lit
            if emis:
                if on: c=[(255,196,120),(255,222,170),(220,232,255)][r.integers(3)]; d.rectangle([x0+3,y0+3,x1-3,y1-3],fill=tuple(int(v*r.uniform(.45,.9)) for v in c))
            else:
                d.rectangle([x0-5,y0-5,x1+5,y1+5],fill=tuple(int(min(255,c*1.1)) for c in wall)); k=r.uniform(.6,1.25)
                d.rectangle([x0,y0,x1,y1],fill=tuple(int(c*k) for c in glass)); d.line([((x0+x1)/2,y0),((x0+x1)/2,y1)],fill=(196,196,196),width=4)
                if style==1: d.rectangle([x0-10,y0-14,x1+10,y0-6],fill=(150,96,78))
    return im
def text_sign(w,h,bg,items):
    im=Image.new('RGB',(w,h),bg); d=ImageDraw.Draw(im)
    for t,x,y,s,c,f in items: d.text((x,y),t,font=font(f,s),fill=c,anchor='mm')
    return im
def photo_sign(k,gain=1.25):
    im=Image.open(f'{H}/signs/{k}.png').convert('RGB'); im=im.resize((im.width*2,im.height*2),Image.LANCZOS)
    return ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(gain)).enhance(1.15).filter(ImageFilter.UnsharpMask(3,90,2))
def tilestrip():
    """White, blue and amber tiled facade of the building next door."""
    im=tone((190,194,192),noise(512,[(1,.3),(50,1)],31),.03); d=ImageDraw.Draw(im)
    for y0,y1,c in((60,82,(38,84,134)),(190,262,(206,140,40)),(396,424,(38,84,134))): d.rectangle([0,y0,512,y1],fill=c)
    for i in range(0,513,128): d.line([(i,0),(i,512)],fill=(86,90,92),width=5)
    for i in range(0,513,43): d.line([(0,i),(512,i)],fill=(96,100,102),width=3)
    return im
def carbox():
    im=Image.new('RGB',(64,64),(255,255,255)); return im
def fbm3(p,seed,octs):
    from scipy.ndimage import map_coordinates
    r=np.random.default_rng(seed); g=gaussian_filter(r.standard_normal((48,48,48)),.8,mode='wrap'); g/=g.std(); o=0
    for f,w in octs: o=o+w*map_coordinates(g,[(p[...,i]*f)%48 for i in range(3)],order=1,mode='grid-wrap')
    return o
def sky(kind,W=4096):
    """Equirectangular sky. u=0.5 faces -Y (south, over the show); west (sunset) is to the right."""
    Hh=W//2; el=(0.5-(np.arange(Hh)+.5)/Hh)*math.pi; az=((np.arange(W)+.5)/W-.5)*2*math.pi
    A,E=np.meshgrid(az,el); D=np.stack([-np.cos(E)*np.sin(A),-np.cos(E)*np.cos(A),np.sin(E)],-1)
    sun=np.array(SUN); sun=sun/np.linalg.norm(sun); cs=(D@sun).clip(-1,1); up=np.clip(D[...,2],0,1)
    hz=D.copy(); hz[...,2]=0; hz/=np.linalg.norm(hz,axis=-1,keepdims=True); toward=(hz@(sun*[1,1,0]/np.linalg.norm(sun[:2]))+1)/2
    P={'sunset':dict(zen=(128,162,204),mid=(178,202,222),low=(236,205,180),lowW=(250,190,118),glow=(255,196,120),cl=(250,232,214),amt=.62),
       'dusk':dict(zen=(17,27,58),mid=(38,56,98),low=(108,92,112),lowW=(214,122,84),glow=(236,128,72),cl=(116,96,118),amt=.35)}[kind]
    c=lambda k:np.array(P[k],float)
    t=np.clip(up/.62,0,1)[...,None]**.75; col=c('mid')*(1-t)+c('zen')*t
    lo=c('low')*(1-toward[...,None]**2)+c('lowW')*toward[...,None]**2
    w=np.exp(-(up/.17)**1.25)[...,None]; col=col*(1-w)+lo*w
    # wispy cirrus: project on a high plane and stretch along the wind
    z=np.maximum(up,.02)+.09; q=np.stack([D[...,0]/z,D[...,1]/z],-1); an=.42
    u=q[...,0]*math.cos(an)+q[...,1]*math.sin(an); v=-q[...,0]*math.sin(an)+q[...,1]*math.cos(an)
    wv=fbm3(np.stack([u*.5,v*.5,np.full_like(u,3.)],-1),5,[(1,1)])
    f=fbm3(np.stack([u*.45+wv*.25,v*2.1+wv*.7,np.full_like(u,9.)],-1),11,[(1,1),(2.1,.55),(4.3,.34),(9,.22),(19,.14),(41,.09),(83,.05)])
    big=fbm3(np.stack([u*.28,v*.42,np.full_like(u,20.)],-1),17,[(1,1)])
    cl=np.clip((f*.55+big*.72-.10)/1.9,0,1)**1.45*P['amt']*np.clip(up/.05,0,1); cl=cl[...,None]
    cc=c('cl')*(1-.45*toward[...,None]**3)+np.array([255,226,170.])*(1 if kind=='sunset' else .7)*.45*toward[...,None]**3
    col=col*(1-cl)+cc*cl
    ang=np.arccos(cs); g=np.exp(-(ang/.42)**1.0)[...,None]*(.75 if kind=='sunset' else .4)*np.exp(-up*2.2)[...,None]; col=col*(1-g)+c('glow')*g
    if kind=='sunset':
        g=np.exp(-(ang/.075)**1.3)[...,None]; col=col*(1-g)+np.array([255,244,214.])*g
    else:
        r=np.random.default_rng(3)
        for _ in range(260 if W>1000 else 0):
            e=math.asin(r.uniform(.18,1)); a=r.uniform(-math.pi,math.pi); i=int((.5-e/math.pi)*Hh); j=int((a/(2*math.pi)+.5)*W)
            b=r.uniform(.15,.75)**2.4; col[i,j]+= (255-col[i,j])*b*(1-.7*toward[i,j])
    b=np.clip(-D[...,2]*8,0,1)[...,None]; col=col*(1-b)+c('low')*.55*b
    col+=np.random.default_rng(1).uniform(-1,1,col.shape)
    return Image.fromarray(np.clip(col,0,255).astype(np.uint8))
SUN=(-math.cos(math.radians(17)),-math.sin(math.radians(17)),.055)
