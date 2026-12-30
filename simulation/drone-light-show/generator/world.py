#!/usr/bin/env python3
"""Build the CMH Road rooftop world: web/world.glb, sky images and Gazebo models.
Frame: metres, X along the road (east), Y north, Z up. Origin = street level at the middle of the launch building front."""
import json, math, os, sys
import numpy as np
from PIL import Image
import textures as T, pbr
from meshkit import Mesh, write_glb
H=os.path.dirname(os.path.abspath(__file__)); R=os.path.dirname(H); rng=np.random.default_rng(42)
YAW=-0.0353                       # the road runs 2 degrees north of true east
def hexc(h): h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in(0,2,4)]; return tuple(round(v**2.2,4) for v in c)

# ---------- materials ----------
LEAF=dict(mango=(100,110,68),grey=(108,120,98),broad=(88,100,74),feather=(74,98,50),tulip=(96,96,76),olive=(122,112,74),bare=(120,110,102))
tex={}
def surf(k,maps):                                               # colour + _n normal + _r roughness
    tex[k]=(maps[0],'jpg'); tex[k+'_n']=(maps[1],'jpg'); tex[k+'_r']=(maps[2],'jpg')
for k,f in dict(plaster=lambda:pbr.plaster(1,.25),grime=lambda:pbr.plaster(8,1.),asphalt=pbr.asphalt,paving=pbr.paving,terrace=pbr.terrace,concrete=pbr.concrete,grass=pbr.grass,rooftile=lambda:pbr.rooftile(True),
 corr=pbr.corr,rattan=pbr.rattan,bark=pbr.bark,cloth=pbr.cloth,paint=pbr.paint,rust=pbr.rust,partop=pbr.parapet).items(): surf(k,f())
for k,c in LEAF.items(): tex['l_'+k]=(pbr.leaves(k,c),'png'); tex['core_'+k]=(pbr.leafcore(tex['l_'+k][0]),'jpg')
for i,k in enumerate(('shop','warm','room')): tex['i_'+k]=(pbr.shop(50+i,[(255,214,150),(255,176,96),(255,206,150)][i]),'jpg')
tex['i_cafe']=(pbr.cafe(),'jpg')
tex.update({'strip':(T.tilestrip(),'jpg'),'frond':(T.palmfrond(),'png'),'pine':(T.pinebranch(),'png'),
 's_tc':(T.photo_sign('tc'),'jpg'),'s_ylg':(T.photo_sign('ylg',1.4),'jpg'),'s_ub':(T.photo_sign('ub'),'jpg'),'s_best':(T.photo_sign('best',1.3),'jpg'),'s_clove':(T.photo_sign('clove',1.35),'jpg'),
 's_pix':(T.text_sign(512,220,(206,212,208),[('pixxel',256,100,150,(28,30,36),'Futura.ttc')]),'jpg'),
 's_sbx':(T.text_sign(1024,110,(38,30,28),[('STARBUCKS',250,55,72,(255,252,244),'Arial Bold.ttf')]),'jpg'),
 's_nb':(T.text_sign(1024,150,(22,30,72),[("Nature's Basket",512,72,96,(255,255,255),'Arial Bold.ttf')]),'jpg'),
 's_amg':(T.text_sign(96,640,(128,92,96),[(c,48,60+i*88,70,(206,160,160),'Arial Bold.ttf') for i,c in enumerate('AMG 72')]),'jpg')})
FAC=[((214,206,194),(62,72,84)),((196,186,172),(70,80,90)),((226,222,214),(56,64,76)),((206,184,166),(66,70,78)),((182,184,184),(58,72,88)),((222,204,176),(70,74,80))]
for i,(w,g) in enumerate(FAC):
    q=pbr.facade(20+i,w); surf(f'fac{i}',q); tex[f'fae{i}']=(q[3],'jpg')
M={'_tex':tex}
def mat(n,color='#ffffff',**k):
    t=k.get('tex')
    if t and t+'_n' in tex: k.setdefault('nrm',t+'_n'); k.setdefault('mr',t+'_r')
    M[n]=dict(color=hexc(color),**k)
mat('asphalt','#e6e2dc',tex='asphalt',rough=.95); mat('paving','#e8ddd0',tex='paving'); mat('terrace','#f6eee4',tex='terrace',rough=.6); mat('concrete','#f4ece0',tex='concrete'); mat('grass',tex='grass',rough=1)
mat('rooftile',tex='rooftile'); mat('maroon','#b08a90',tex='rooftile'); mat('corr',tex='corr',rough=.5,metal=.2); mat('corrblue','#6fa6bc',tex='corr',rough=.5)
for n,c in dict(white='#f2f0ea',cream='#eadfc8',mauve='#9a8d90',grey='#a4a8a4',tan='#c9b9a6',pink='#d8bcae',peach='#dcbc9c',greypaint='#a9a6a8',brickred='#a8614c',brown='#6b4a42',teal='#c2d8d0').items(): mat(n,c,tex='plaster')
mat('oldwhite','#e6e2d4',tex='grime'); mat('oldgrey','#aeb0b2',tex='grime'); mat('oldtan','#cdb79c',tex='grime'); mat('parapet','#a5a0a4',tex='grime')
mat('partop','#e9e6e6',tex='partop'); mat('fin','#a3786f',tex='paint',rk=.9,nk=.5); mat('alu','#b9b6b2',rough=.5,metal=.35); mat('steel','#8b8784',tex='paint',rough=.5,nk=.5); mat('rust','#7a5140',rough=.85,tex='rust'); mat('dark','#2c2c30'); mat('black','#17171a',rough=.5)
mat('glass','#68737c',rough=.05,metal=1); mat('frost','#b9beb6',rough=.22); mat('frostteal','#b4d0c8',rough=.3); mat('blind','#d3ded6'); mat('wood','#b8987a',tex='plaster')
mat('strip',tex='strip',rough=.4); mat('line','#e8e6de'); mat('kerb','#8c8a86',tex='concrete'); mat('umb','#2f7a63',tex='cloth',double=True); mat('umbfade','#cfd2cc',tex='cloth',double=True); mat('rattan',tex='rattan'); mat('tabletop','#f0eee8',rough=.35)
for n,c in dict(c_white='#eceef0',c_black='#1b1c20',c_red='#b3262c',c_silver='#b9bec4',c_green='#1f7a4a',c_yellow='#e0b23a',c_blue='#2f56b8',c_bin='#1fae74',c_basin='#2c6fae',c_purple='#6d3fb4',c_navy='#1d2a5c',c_cyan='#52b7da',c_orange='#e2763e').items(): mat(n,c,rough=.35,coat=.4)
for n,c in dict(p_white='#e9ebee',p_black='#15161a',p_red='#8e1d24',p_silver='#a9aeb4',p_navy='#1b2440',p_green='#1c7a48',p_yellow='#e2b02c').items(): mat(n,c,rough=.42,coat=1,double=True,metal=.25 if n in('p_silver','p_navy') else 0)
mat('tyre','#1c1c1e'); mat('clear','#dfe9ea',rough=.05,alpha=.38); mat('bark',tex='bark'); mat('canopy','#d8dccc',tex='core_feather',rough=1); mat('canopy2','#dcd6c8',tex='core_broad',rough=1); mat('haze','#93a3b4',rough=1)
for k in LEAF: mat('core_'+k,'#8a8a8a',tex='core_'+k,rough=1)
for k in('mango','grey','broad','feather','tulip','olive','bare'): mat('l_'+k,tex='l_'+k,mask=.4,double=True,rough=.72)
mat('frond',tex='frond',mask=.4,double=True); mat('pine',tex='pine',mask=.4,double=True)
for k in('tc','ylg','ub','best','clove','pix','amg'): mat('s_'+k,tex='s_'+k,rough=.6,emis=(.35,)*3,emis_tex='s_'+k)
for k in('sbx','nb'): mat('s_'+k,tex='s_'+k,emis=(1,)*3,emis_tex='s_'+k)
mat('em_warm','#403020',tex='i_warm',emis=(1.,)*3,emis_tex='i_warm',rough=.3); mat('em_shop','#605040',tex='i_shop',emis=(1.,)*3,emis_tex='i_shop',rough=.3); mat('em_amber','#8a5a2c',emis=(.62,.34,.13)); mat('em_lamp','#fff6e6',emis=(1.,.92,.78)); mat('em_purple','#6d3fb4',emis=(.30,.12,.62)); mat('em_cafe','#403020',tex='i_cafe',emis=(1.,)*3,emis_tex='i_cafe',rough=.3); mat('em_room','#6a6158',tex='i_room',emis=(.5,.5,.5),emis_tex='i_room',rough=.6); mat('em_red','#c02020',emis=(1.,.08,.05))
for i in range(6): mat(f'em_fac{i}',tex=f'fac{i}',emis=(1,)*3,emis_tex=f'fae{i}')

ground,home,south,north,city,trees,props,far=[Mesh() for _ in range(8)]
for q in(home,south,north): q.real=True
G={'ground':ground,'home':home,'south':south,'north':north,'city':city,'trees':trees,'props':props,'far':far}
def nface(m,mt,x0,x1,z0,z1,y,uv=((0,1),(1,1),(1,0),(0,0)),tile=None):   # faces north; viewer's left = east
    m.quad(mt,(x1,y,z0),(x0,y,z0),(x0,y,z1),(x1,y,z1),uv=None if tile else uv,tile=tile)
def sface(m,mt,x0,x1,z0,z1,y,uv=((0,1),(1,1),(1,0),(0,0)),tile=None):
    m.quad(mt,(x0,y,z0),(x1,y,z0),(x1,y,z1),(x0,y,z1),uv=None if tile else uv,tile=tile)
def railing(m,mt,a,b,h=1.05,n=None,r=.03,bars=True):
    a=np.array(a,float);b=np.array(b,float);L=np.linalg.norm(b-a);n=n or max(2,int(L/.14)); up=np.array([0,0,h])
    m.beam(mt,a+up,b+up,.07); m.beam(mt,a+up*.12,b+up*.12,.04)
    for i in range(n+1):
        p=a+(b-a)*i/n; big=i%12==0
        if big or bars: m.beam(mt,p,p+up,.06 if big else .022)
def tank(m,x,y,z,mt='black',r=.75,h=1.5): m.cyl(mt,(x,y,z),(x,y,z+h),r,seg=18); m.cyl(mt,(x,y,z+h),(x,y,z+h+.3),r,.25,seg=18)
def ac(m,x,y,z,face='n'):
    m.box('white',x-.45,x+.45,y-.16,y+.16,z,z+.65,tile=2); yy=y+.17 if face=='n' else y-.17
    m.cyl('dark',(x-.1,y,z+.33),(x-.1,yy,z+.33),.25,seg=14)
def dish(m,x,y,z): m.cyl('steel',(x,y,z),(x,y,z+.8),.04,seg=6); m.cyl('grey',(x,y,z+.9),(x-.2,y+.15,z+1.05),.12,.5,seg=16)
def lattice(m,x,y,z0,z1,w=.45,mt='rust'):
    c=[(x-w/2,y-w/2),(x+w/2,y-w/2),(x+w/2,y+w/2),(x-w/2,y+w/2)]
    for a,b in c: m.beam(mt,(a,b,z0),(a,b,z1),.06)
    k=0;z=z0
    while z<z1-.5:
        for i in range(4):
            a=c[i];b=c[(i+1)%4]; s=(a,b) if k%2 else (b,a); m.beam(mt,(*s[0],z),(*s[1],z+w*1.3),.035)
        z+=w*1.3;k+=1

# ---------- ground and road ----------
X0,X1=-230,230
[ground.box('grass',a,a+170,b,b+170,-.6,-.12,tile=31,faces='t') for a in range(-1700,1700,170) for b in range(-1700,1700,170)]
ground.box('asphalt',X0,X1,-22.3,-5.2,-.4,0,tile=4.3)
for y0,y1 in((-29.6,-22.3),(-5.2,1.6)): ground.box('paving',X0,X1,y0,y1,-.4,.16,tile=3.2,faces='tns')
ground.box('kerb',X0,X1,-14.5,-12.7,0,.22,tile=2); ground.box('grass',X0,X1,-14.3,-12.9,.2,.3,tile=2)
for y in(-22.1,-5.5): ground.box('line',X0,X1,y-.06,y+.06,0,.012,faces='t')
for x in range(X0,X1,9):
    for y in(-18.4,-8.9): ground.box('line',x,x+3,y-.06,y+.06,0,.012,faces='t')
for x in np.arange(-60,60,1.9):
    if abs((x%26)-13)>3: ground.cyl('dark',(x,-22.9,.16),(x,-22.9,.95),.09,seg=8); ground.cyl('dark',(x,-4.7,.16),(x,-4.7,.95),.09,seg=8)

# ---------- launch building: the rooftop the photos were taken from ----------
hx0,hx1,hy0,hy1,Z=-12.,12.,1.5,22.,17.
home.box('greypaint',hx0,hx1,hy0,hy1,0,Z,tile=5,top='terrace'); home.box('concrete',hx0,hx1,hy0+.3,9.5,Z,Z+.012,tile=2.4,faces='t')
def laid(m,mt,x0,x1,y0,y1,z,a=.6,gap=.004,seed=3):              # every tile sits at its own tiny tilt, so reflections break up the way real floors do
    r=np.random.default_rng(seed); V=[];N=[];U=[];S_=[];I=[]; nx,ny=int(math.ceil((x1-x0)/a)),int(math.ceil((y1-y0)/a))
    for i in range(nx):
        for j in range(ny):
            p,q=x0+i*a+gap,y0+j*a+gap; p2,q2=min(x0+(i+1)*a-gap,x1),min(y0+(j+1)*a-gap,y1); tx,ty=r.normal(0,.0035,2); dz=r.normal(0,.0012); k=len(V)
            for X,Y in((p,q),(p2,q),(p2,q2),(p,q2)): V.append((X,Y,z+dz+tx*(X-(p+p2)/2)+ty*(Y-(q+q2)/2))); U.append(((X-x0)/a/4,-(Y-y0)/a/4)); S_.append(((X-x0)/(x1-x0),(Y-y0)/(y1-y0))); n_=np.array([-tx,-ty,1]); N.append(n_/np.linalg.norm(n_))
            I+=[k,k+1,k+2,k,k+2,k+3]
    m.add(mt,V,N,U,I,S_,(x1-x0,y1-y0))
laid(home,'terrace',hx0+.35,hx1-.3,hy0+.38,9.3,Z+.02)
def coping(m,a,b,z0,z1,w,seed=1):                              # wall from a to b with worn, rounded top edges, pushed in and out by a height map
    a=np.array([*a,0.]);b=np.array([*b,0.]);L=np.linalg.norm(b-a);d=(b-a)/L;n=np.array([d[1],-d[0],0]);r=np.random.default_rng(seed);K=int(L/.05);from_=T.gaussian_filter
    e=.022; pr=[(w/2,z0),(w/2,z1-.5),(w/2,z1-e*3),(w/2-.004,z1-e),(w/2-e*.5,z1-e*.35),(w/2-e*1.3,z1),(w/4,z1+.002),(0,z1+.003),(-w/4,z1+.002),(-w/2+e*1.3,z1),(-w/2+e*.5,z1-e*.35),(-w/2+.004,z1-e),(-w/2,z1-e*3),(-w/2,z1-.5),(-w/2,z0)]
    J=len(pr); q=from_(r.standard_normal((J,K+1)),(1.2,2.)); q/=q.std(); chip=np.clip(from_(r.standard_normal(K+1),1.5)*4-1.6,0,1); D=q*.0016; P=np.zeros((J,K+1,3)); s_=np.linspace(0,L,K+1)
    for j,(o,z) in enumerate(pr):
        c_=chip*(.012 if j in(3,4,5) else 0); P[j]=a+d*s_[:,None]+n*(o+(np.sign(o)*(D[j]-c_) if abs(o)>w/4 else 0*c_))[:,None]; P[j][:,2]=z+(D[j]-c_ if 3<=j<=11 else 0)
    ac_=np.concatenate([[0],np.cumsum([math.dist(pr[i],pr[i+1]) for i in range(J-1)])]); f=slice(0,4),slice(3,12),slice(11,15)
    for sl,mt in zip(f,('parapet','partop','parapet')):
        G_=ac_[sl]; U=np.stack(np.meshgrid(s_/(2.5 if mt=='parapet' else 1.5),G_/(2.5 if mt=='parapet' else 1.5)),-1); U=U*[1,-1]; m.grid(mt,P[sl],U,(L,G_[-1]-G_[0]))

for k in range(4): home.box('glass',hx0+.6,hx1-.6,hy0-.04,hy0+.1,1+k*4.1,3.6+k*4.1,faces='s')
coping(home,(hx1,hy0+.19),(hx0,hy0+.19),Z,Z+1.02,.38); coping(home,(hx0+.17,hy0),(hx0+.17,9.5),Z,Z+1.02,.35,5); home.box('mauve',hx1-.3,hx1,hy0+.6,hy1,Z,Z+2.1,tile=3)
for x in np.arange(hx0+.5,hx1-.2,.62):                       # aluminium fins bolted outside the parapet
    home.beam('alu',(x,hy0+.02,Z+.80),(x,hy0-.62,Z+.80),.045,.11)
    home.box('fin',x-.09,x+.09,hy0-.98,hy0-.6,Z-3.4,Z+.95,tile=1,faces='nsew'); 
    home.box('dark',x-.075,x+.075,hy0-.96,hy0-.62,Z+.6,Z+.88,faces='t')
    for a,b,c,d in((x-.09,x+.09,hy0-.98,hy0-.955),(x-.09,x+.09,hy0-.625,hy0-.6),(x-.09,x-.07,hy0-.98,hy0-.6),(x+.07,x+.09,hy0-.98,hy0-.6)): home.box('alu',a-.004,b+.004,c-.004,d+.004,Z+.925,Z+.96)
    home.box('alu',x+.022,x+.034,hy0-.52,hy0-.38,Z+.715,Z+.885,tile=1); home.cyl('steel',(x+.03,hy0-.45,Z+.80),(x+.055,hy0-.45,Z+.80),.026,seg=8); home.cyl('alu',(x+.05,hy0-.45,Z+.80),(x+.075,hy0-.45,Z+.80),.013,seg=8)
P=Z+3.9                                                       # upper roof = launch pad
home.box('mauve',hx0,hx1,9.5,hy1,Z,P,tile=4,top='concrete')
home.box('oldgrey',hx0,hx1,9.3,9.55,P-.7,P+.3,tile=4)
railing(home,'steel',(hx0,9.42,P+.3),(hx1,9.42,P+.3)); railing(home,'steel',(hx0,hy1-.1,P),(hx1,hy1-.1,P)); railing(home,'steel',(hx0+.1,9.5,P),(hx0+.1,hy1,P)); railing(home,'steel',(hx1-.1,9.5,P),(hx1-.1,hy1,P))
home.beam('tan',(hx0,7.9,P-.75),(hx1,7.9,P-.75),.12,.32)
for x in np.arange(hx0,hx1+.1,1.6): home.beam('steel',(x,7.9,P-.75),(x,9.5,P-.75),.08,.22)
for a,b,m in((-11.5,-8.6,'em_room'),(-8.2,-5.2,'frostteal'),(-4.8,-2.6,'frostteal'),(-2.2,-.2,'glass'),(2.8,4.6,'frost')): sface(home,m,a,b,Z+.1,Z+2.75,9.46)
home.box('wood',5.2,7.0,8.7,9.45,Z,Z+2.25,tile=1.2); home.box('steel',6.09,6.11,8.68,8.7,Z+.1,Z+2.2)
for x in np.arange(7.5,9.5,.95): home.beam('tan',(x+1.2,7.2,Z),(x+1.2,7.2,P+1.4),.06)
for z in np.arange(Z+.5,P+1.2,.62): home.beam('tan',(8.7,7.2,z),(9.65,7.2,z),.05)
def umbrella(x,y,yaw=0,m='umb',s=1.75,h=2.55,cant=True):
    U=Mesh(); c=[(-s,-s),(s,-s),(s,s),(-s,s)]
    for i in range(4):
        a,b=c[i],c[(i+1)%4]; q=9; T_=np.linspace(0,1,q)[:,None]; J_=np.linspace(0,1,q)[None]; A_,B_,C_=[np.array(p) for p in((*a,h-.05),(*b,h-.05),(0,0,h+.75))]
        w_=(1-T_)[...,None]; P_=(A_*(1-J_[...,None])+B_*J_[...,None])*w_+C_*(1-w_); P_[...,2]-=(.17*4*J_*(1-J_)*(1-T_)+.06*np.sin(T_*math.pi)); U.grid(m,P_,np.stack([J_*2.9*(1-T_)+T_*1.45,1.6*(1-T_)+0*J_],-1),(3.5,2.));  U.quad(m,(*a,h-.3),(*b,h-.3),(*b,h-.05),(*a,h-.05),tile=1.2)
        a2,b2=[(p[0]*.38,p[1]*.38) for p in(a,b)]; U.tri(m,(*a2,h+.66),(*b2,h+.66),(0,0,h+1.02),1.2)
        U.beam('steel',(*a,h-.07),(0,0,h+.68),.03)
    if cant:
        U.beam('steel',(s+.35,0,0),(s+.25,0,h+1.1),.11); U.beam('steel',(s+.25,0,h+1.05),(0,0,h+1.0),.07); U.box('steel',s+.2,s+.42,-.12,.12,h-.55,h-.05)
        U.box('concrete',s-.25,s+.95,-.6,.6,0,.12); U.beam('steel',(s-.2,0,.16),(s+.9,0,.16),.08); U.beam('steel',(s+.35,-.55,.16),(s+.35,.55,.16),.08)
    else: U.cyl('rust',(0,0,0),(0,0,h+.7),.055,seg=8); U.cyl('rust',(0,0,0),(0,0,.05),.42,seg=18)
    home.merge(U.place(x,y,Z+.02,yaw))
def table(x,y,r=.42):
    home.cyl('tabletop',(x,y,Z+.72),(x,y,Z+.76),r,seg=22); home.cyl('tabletop',(x,y,Z+.03),(x,y,Z+.72),.05,.03,seg=8); home.cyl('tabletop',(x,y,Z+.02),(x,y,Z+.06),.26,.2,seg=16)
def chair(x,y,yaw):
    C=Mesh(); th=np.linspace(-.72*math.pi,.72*math.pi,23)+math.pi/2; k=np.clip((np.cos(th-math.pi/2)+.35)/1.1,0,1); top=.60+.24*k**1.3
    def ring(r0,r1,z0,z1): f=np.linspace(0,1,6)[:,None]; R_=r0+(r1-r0)*f**.7; return np.stack([np.cos(th)*R_*1.02,np.sin(th)*R_*.95,z0+(z1-z0)*f],-1)
    U=np.stack(np.meshgrid(th*.36/.42,np.linspace(1.9,0,6)),-1); C.grid('rattan',ring(.29,.375,.0,top),U,(1.7,.75)); C.grid('rattan',ring(.25,.335,.02,top-.005),U,(1.7,.75),flip=True)
    P_=np.stack([np.stack([np.cos(th)*q,np.sin(th)*q*.95,top+.012*math.sin(e)],-1) for q,e in((.375,0),(.368,1.2),(.348,1.9),(.335,3.1))]); C.grid('rattan',P_,np.stack(np.meshgrid(th*.8,np.linspace(0,.1,4)),-1),(1.7,.06)); 
    for s_ in(0,-1): p=(math.cos(th[s_]),math.sin(th[s_])); C.beam('rattan',(p[0]*.27,p[1]*.26,0),(p[0]*.355,p[1]*.34,top[s_]),.055,.05,tile=.42)
    C.cyl('rattan',(0,.0,.1),(0,.0,.40),.27,.30,seg=20,tile=.42); C.ball('dark',(0,0,.40),(.28,.27,.05),18,4,bottom=0)
    home.merge(C.place(x,y,Z+.02,yaw))
for i,(x,y) in enumerate(((-9.6,6.6),(-6.4,6.9),(-3.0,6.7),(.6,6.9),(3.9,6.6))):
    umbrella(x,y,yaw=(i%2)*math.pi,m='umbfade' if i==2 else 'umb',cant=i!=1)
    for tx,ty in((x-.7,y-.5),(x+.8,y+.4)):
        table(tx,ty)
        for a in(0,2.1,4.2): 
            a+=i; chair(tx+math.cos(a)*.8,ty+math.sin(a)*.8,a-math.pi/2)
home.cyl('rust',(7.6,2.55,Z),(7.6,2.55,Z+2.45),.05,seg=8); home.cyl('rust',(7.6,2.55,Z),(7.6,2.55,Z+.05),.42,seg=18); table(6.75,2.75,.62)   # mug table by the bare pole
for i in range(18):
    x,y=6.33+(i%5)*.17+.05*(i//5),2.42+(i//5)*.17; home.cyl('black',(x,y,Z+.76),(x,y,Z+.87),.05,seg=12)
for i in range(12): x,y=6.95+(i%4)*.11,3.08-(i//4)*.12; home.cyl('clear',(x,y,Z+.76),(x,y,Z+.9),.04,seg=10)
home.cyl('c_bin',(11.0,3.0,Z),(11.0,3.0,Z+.85),.27,.33,seg=18); home.ball('c_bin',(11.0,3.0,Z+.85),(.34,.34,.3),bottom=0)
home.box('c_blue',10.9,11.6,4.2,5.1,Z,Z+.42); home.cyl('c_basin',(10.3,2.45,Z),(10.3,2.45,Z+.32),.24,.34,seg=16); home.cyl('white',(9.7,2.4,Z),(9.7,2.4,Z+.2),.3,.36,seg=16)
for a,b in(((7.6,2.55,Z+2.45),(12,16,P+3)),((-11.9,9.4,P),(12,-4,Z+5.5)),((7.6,2.55,Z+2.45),(-11.8,9.4,P+.8))): home.beam('dark',a,b,.018)
tank(home,-10.8,20.6,P,'white',.95,1.7); tank(home,-8.6,20.6,P,'white',.95,1.7)
home.quad('c_yellow',(-9.6,10.45,P+.02),(9.6,10.45,P+.02),(9.6,10.55,P+.02),(-9.6,10.55,P+.02)); home.quad('c_yellow',(-9.6,19.45,P+.02),(9.6,19.45,P+.02),(9.6,19.55,P+.02),(-9.6,19.55,P+.02))
home.quad('c_yellow',(-9.65,10.45,P+.02),(-9.55,10.45,P+.02),(-9.55,19.55,P+.02),(-9.65,19.55,P+.02)); home.quad('c_yellow',(9.55,10.45,P+.02),(9.65,10.45,P+.02),(9.65,19.55,P+.02),(9.55,19.55,P+.02))

# ---------- south side: Starbucks building ----------
F=-29.5
def starbucks(m):
    x0,x1,b=-9.5,4.,-51.
    m.box('tan',x0,x1,b,F-5,0,16.6,tile=4,faces='nsew'); m.box('tan',x0,x0+.35,F-5,F,0,16.6,tile=4); m.box('tan',x1-.35,x1,F-5,F,0,16.6,tile=4); m.box('concrete',x0,x1,b,F-.1,16.05,16.1,tile=4)
    for a,c in((6.9,7.7),(9.9,10.7),(12.75,13.6),(15.7,16.75)):
        m.box('tan',x0,x1,F-5,F+.12,a,c,tile=4,bottom=True)
        for x in np.arange(x0+1.35,x1,1.35): nface(m,'steel',x-.012,x+.012,a,c,F+.125)
    m.box('glass',x0+.3,x1-.3,F-.3,F-.12,7.7,9.9); m.box('tan',.2,1.6,F-.3,F+.05,7.7,9.9,tile=4); m.box('glass',x0+.2,x1-.2,F-.3,F-.12,10.7,12.75)
    for z0,z1 in((7.7,9.9),(10.7,12.75)):
        for x in np.arange(x0+1.7,x1-.3,1.7): m.box('dark',x-.03,x+.03,F-.14,F-.08,z0,z1)
        m.box('dark',x0+.3,x1-.3,F-.14,F-.08,z0+.75,z0+.8)
    nface(m,'em_shop',-6.4,-5.6,11.7,11.85,F-.1); nface(m,'em_lamp',-7.9,-7.1,11.8,12.05,F-.1)
    m.box('terrace',x0+.3,x1-.3,F-5,F,13.6,13.62,tile=2); nface(m,'em_room',x0+.3,x1-.3,13.6,15.7,F-4.95)       # open lounge with blinds and bean bags
    for a,c,z in((1.1,3.6,14.7),(-.1,1.0,14.0),(-2.2,-.2,15.1),(-6.1,-4.8,14.8),(-9.1,-6.2,14.4)): m.box('blind',a,c,F-.12,F-.06,z,15.7)
    for x in(3.65,1.05,-.15,-4.75,-9.1): m.box('steel',x-.04,x+.04,F-.12,F-.02,13.6,15.7)
    nface(m,'clear',x0+.3,x1-.3,13.6,14.6,F-.04)
    for x,c in((-.9,'c_cyan'),(-2.1,'grey'),(-3.6,'c_yellow'),(2.2,'c_orange')): m.ball(c,(x,F-1.4,13.9),(.55,.5,.4),bottom=-40)
    m.cyl('white',(-3.1,F-3,13.6),(-3.1,F-3,15.7),.3,seg=14); m.box('tabletop',-7.8,-6.6,F-1.6,F-1.0,14.35,14.4)
    m.box('dark',x0,x1,F-5,F-.3,4.4,6.9,faces='n'); m.box('white',x0+.1,1.7,F-.25,F+.2,4.75,6.75); nface(m,'s_clove',-7.0,1.55,4.85,6.65,F+.22); m.box('c_orange',x0+.1,1.7,F-.2,F+.24,4.62,4.78)
    m.box('peach',-9.2,-7.1,F+.2,F+.23,4.85,6.65,tile=2); m.box('brown',x0,x1,F-.3,F+1.7,3.85,4.35,tile=2,bottom=True)
    nface(m,'s_sbx',-3.2,3.6,3.88,4.32,F+1.72); nface(m,'em_lamp',-5.6,-3.6,3.95,4.25,F+1.72)
    nface(m,'em_cafe',x0+.4,x1-.4,.2,3.6,F-3.5); m.box('wood',x0+.3,x1-.3,F-3.5,F-.1,.1,.2); m.box('brown',x0+.3,x1-.3,F-2.9,F-2.3,.2,1.25,tile=2)
    for x in np.arange(x0+.4,x1,2.25): m.box('dark',x-.06,x+.06,F-.1,F+.02,.1,3.85)
    m.box('tan',x0+.1,x0+3.7,-42,-36,16.6,19.4,tile=4); m.box('white',x0-.1,x0+4.1,-42.2,-35.6,19.4,19.6)
    m.cyl('steel',(-7.5,-37,19.6),(-7.5,-37,21.1),.03,seg=6)
    for x in(3.2,2.4,1.1,.4): ac(m,x,-31.5,16.75)
    m.beam('dark',(-5.8,-33,18.),(.5,-33,17.5),.02)
    for i,c in enumerate(('black','c_navy','white','white','dark','black','c_navy')): nface(m,c,-5.4+i*.85,-4.7+i*.85,17.0,17.75-.05*i,-33)
    m.cyl('white',(2,-32.5,16.6),(2,-32.5,18.9),.11,seg=8)
def pixxel(m):
    x0,x1,b=4.35,16.8,-52.
    m.box('grey',x0,x1,b,F,4.4,13.4,tile=5,top='concrete'); m.box('grey',x0,x1,b,F-4,0,4.4,tile=5); m.box('grey',13.9,x1,F-4,F,0,4.4,tile=5)
    m.box('grey',13.7,x1,F-1,F+.35,3,14.3,tile=5); m.box('grey',x0,x1,F-.3,F+.05,13.4,13.9,tile=5)
    gx0,gx1,g0,g1=5.0,13.6,4.7,13.0; cw=(gx1-gx0)/4; rh=(g1-g0)/4
    for r in range(4):
        for c in range(4):
            a=gx1-(c+1)*cw; z=g1-(r+1)*rh; mt='frost'
            nface(m,mt,a,a+cw,z,z+rh,F+.06)
            if r==1 and c in(0,1,3): nface(m,'glass',a+.08,a+cw-.08,z+.1,z+rh-.7,F+.08); [m.ball('canopy',(a+.4+.55*q,F-.0,z+.35),(.2,.12,.25),8,6) for q in range(3)]
            if r==1 and c==2: nface(m,'glass',a+.08,a+cw*.4,z+rh*.45,z+rh-.1,F+.08)
            if r==2 and c==1: nface(m,'glass',a,a+cw,z+1.6,z+rh,F+.08); nface(m,'s_pix',a+.05,a+cw-.05,z+.35,z+1.55,F+.09)
            if r==3 and c in(1,3): nface(m,'glass',a+.08,a+cw-.08,z+.1,z+rh-.3,F+.08)
            if r==3 and c==2: nface(m,'em_lamp',a+.5,a+1.5,z+1.1,z+1.5,F+.09); nface(m,'glass',a+cw*.45,a+cw,z+.1,z+rh*.5,F+.08)
    for c in range(5): m.box('white',gx0+c*cw-.05,gx0+c*cw+.05,F,F+.14,g0,g1)
    for r in range(5): m.box('white',gx0,gx1,F,F+.14,g0+r*rh-.05,g0+r*rh+.05)
    nface(m,'s_amg',14.6,15.2,6.8,10.4,F+.37); nface(m,'pink',14.1,16.4,12.4,13.0,F+.37)
    nface(m,'em_shop',5.2,13.6,.6,4.2,F-3.9); m.quad('em_amber',(13.4,F+.9,.7),(9.2,F+.2,.7),(9.2,F+.2,4.6),(12.6,F+.7,4.2)); m.box('white',5.4,8.6,F-3,F-2.4,.6,1.7)
    for i in range(6): m.box('paving',5.,9.2,F-.2,F+2.4-i*.38,.16,.3+i*.13,tile=3)
    m.beam('steel',(9.4,F+2.4,1.0),(9.4,F,1.9),.05); m.cyl('white',(7,F+1.5,.2),(5.6,F-.2,4.5),.06,seg=6)
    m.box('grey',9.8,16.6,-41,-36.5,13.4,17.1,tile=5); m.box('grey',4.6,16.9,-42,-35.4,17.1,17.6,tile=5); m.box('grey',4.6,5.6,-42,-36,13.4,17.1,tile=5); m.box('brown',7.9,9.0,-36.9,-36.45,13.4,16.0,tile=2); nface(m,'dark',8.9,9.6,13.4,16.1,-36.4)
    railing(m,'steel',(x0+.1,F-.2,13.9),(x1-.2,F-.2,13.9),.7,bars=False,n=14); railing(m,'steel',(x0+.1,F-.2,13.9),(x0+.1,-36,13.9),.7,bars=False,n=8); railing(m,'steel',(4.8,-36,17.6),(16.6,-36,17.6),.9,bars=False,n=12)
    for x in(5.2,7.1): tank(m,x,-40,17.6,'cream',.85,1.6)
    m.cyl('steel',(x0+.2,F-1,5),(x0+.2,F-1,18.6),.12,seg=8); m.box('c_red',9.2,10.9,-34.8,-34.4,13.4,13.75); ac(m,15.9,F-1.4,13.9)
def redhouse(m):
    x0,x1,b=17.9,32.2,-52.
    m.box('white',x0,x1,b,F-2.2,0,13.6,tile=5,top='concrete'); L=[(3.9,7.2),(7.2,10.5),(10.5,13.6)]
    for z0,z1 in L: m.box('brickred',x0-.05,x1+.05,F-2.3,F+.15,z0-.35,z0+.05,tile=3,bottom=True); m.box('white',x0-.05,x1+.05,F-2.3,F+.2,z0+.05,z0+.14)
    m.box('brickred',x0-.1,x1+.1,F-2.3,F+.2,13.25,13.6,tile=3,bottom=True); m.box('white',x0-.1,x1+.1,F-2.3,F+.3,13.6,13.75)
    for z0,z1 in L[1:]:
        for x in np.arange(x0+1.6,x1-1,2.9): 
            nface(m,'glass',x-.75,x+.75,z0+.2,z1-.75,F-2.17); 
            for d in(-.78,-.26,.26,.78): m.box('white',x+d-.035,x+d+.035,F-2.2,F-2.1,z0+.2,z1-.75)
            for q in(.2,.9,1.6,2.35): m.box('white',x-.78,x+.78,F-2.2,F-2.1,z0+q,z0+q+.05)
        railing(m,'dark',(x0+.2,F+.05,z0+.1),(x1-.2,F+.05,z0+.1),.95,n=70)
        for x in np.linspace(x0+.4,x1-.4,5): m.cyl('white',(x,F-.1,z0),(x,F-.1,z1-.3),.17,seg=10)
    m.box('brickred',x0,x0+1.1,F-2.3,F+.1,0,13.4,tile=3); m.box('em_purple',x0+1.1,x1,F-.1,F+.22,4.3,6.4); nface(m,'em_lamp',24,27,5.2,5.6,F+.24)
    m.box('c_navy',x0+1.1,x1,F-.1,F+.6,2.95,3.75); nface(m,'s_nb',19.6,25,3.0,3.72,F+.62); nface(m,'em_lamp',26.6,29.8,3.2,3.55,F+.62)
    nface(m,'em_shop',x0+1.3,x1-.3,.9,2.95,F-2.1)
    for x in(19.6,22.2,25.6,28.6): m.box('c_navy',x-.35,x+.35,F-.4,F+.1,.1,3)
    for i in range(6): m.box('paving',22.6,25.2,F-.2,F+2.6-i*.4,.16,.3+i*.14,tile=3); 
    for x in(22.5,25.3): m.beam('wood',(x,F+2.6,1.1),(x,F,2.0),.08)
    # roof terrace: brick pillars under a tiled roof
    railing(m,'dark',(x0+.1,F-.0,13.7),(x1-.1,F-.0,13.7),1.0,n=80)
    for x in(x0+.55,(x0+x1)/2,x1-.55):
        m.box('brickred',x-.42,x+.42,F-.75,F+.05,13.6,17.0,tile=2.4); m.box('white',x-.5,x+.5,F-.83,F+.13,17.0,17.15)
    for x in np.linspace(x0+1.9,x1-1.9,6): m.box('white',x-.2,x+.2,F-.2,F+.15,13.6,14.85); 
    m.box('white',x0+.3,x1-.3,-42,-33.6,13.6,17.1,tile=5)
    for x in(19.7,21.4,26.0,28.4,30.4): nface(m,'glass',x-.5,x+.5,14.3,16.2,-33.55); [m.box('white',x+d-.03,x+d+.03,-33.58,-33.5,14.3,16.2) for d in(-.5,0,.5)]
    m.box('dark',23.3,24.7,-33.6,-33.5,13.6,16.6)
    for i in range(7): table_x=19.5+i*1.8; m.box('dark',table_x-.3,table_x+.3,-31.6,-31.,13.7,14.6)
    m.hip('rooftile',x0+.2,x1-.2,-42,F-.1,17.15,1.75,over=.8,ridge=.55)
def tiledhouse(m):
    x0,x1,b=33.2,45.4,-50.
    m.box('teal',x0,x1,b,F-.6,0,13.2,tile=5,top='concrete'); m.box('glass',x0+.4,x1-.4,F-.7,F-.55,9.8,12.6)
    for x in np.arange(x0+.4,x1,1.9): m.box('teal',x-.08,x+.08,F-.6,F-.48,9.8,12.6)
    m.box('brickred',x0-.2,x1+.2,F-3,F-.2,12.7,15.0,tile=3); 
    for z in np.arange(12.85,15,.24): m.box('brown',x0-.22,x1+.22,F-.2,F-.16,z,z+.05)
    for x in np.arange(x0,x1,2.4): m.box('steel',x-.05,x+.05,F-1,F-.9,15,16.4)
    m.hip('rooftile',x0+.3,x1-.3,-41.5,F-.8,16.3,3.9,over=.9,ridge=.42); m.box('dark',x0+1,x1-1,-41,F-1.5,15,16.3); m.gable('rooftile',37.6,40.8,-37.4,-32.6,18.6,1.9,axis='y',over=.5,wall='brown')
    m.box('oldwhite',x0,x1,-50,-42,13.2,15.8,tile=5)
    for z in(3.2,6.6): m.box('frostteal',x0+.6,x1-.6,F-.62,F-.5,z,z+2.2)
    nface(m,'em_shop',x0+.5,x1-.5,.3,2.7,F-.55)
def thomascook(m):
    x0,x1,b=-23.8,-11.1,-51.
    m.box('oldwhite',x0,x1,b,F,0,6.7,tile=5,top='concrete')
    for a in((x0,x1,F-.25,F+.02),(x0,x1,b,b+.25),(x0,x0+.25,b,F),(x1-.25,x1,b,F),(x0,x1,-39.4,-39.1)): m.box('oldwhite',*a,6.7,7.5,tile=4)
    m.box('white',-14.2,-12.1,-33,-30.2,6.7,9.6,tile=4); m.box('concrete',-14.4,-11.9,-33.2,-30,9.6,9.75,bottom=True); m.box('oldwhite',-23.2,-22.4,-33.6,-31,6.7,9.4,tile=4)
    m.box('white',-17.3,x1+.1,F,F+.35,5.5,6.95); nface(m,'s_ylg',-17.2,x1,5.55,6.9,F+.37); m.box('c_cyan',x0-.9,-17.3,F+.1,F+.75,5.3,7.0); nface(m,'s_tc',x0-.85,-17.35,5.35,6.95,F+.77)
    for a,c in((-15.9,-13.9),(-13.6,-11.9),(-22.6,-19.2)): nface(m,'glass',a,c,4.0,5.1,F+.04)
    m.box('c_blue',-18.4,-17.5,F,F+.06,3.4,5.3)
    m.box('c_red',-16.5,-13.2,F+.05,F+.4,2.55,3.85); nface(m,'s_ub',-16.45,-13.25,2.58,3.82,F+.42); m.box('white',-23.9,-17.9,F+.2,F+.55,2.5,4.0); nface(m,'s_best',-23.8,-18,2.55,3.95,F+.57)
    m.box('c_red',-22,-18.4,F+.05,F+.3,1.75,2.35); m.box('dark',-22.6,-18.2,F-.02,F+.05,.1,1.7); m.box('dark',-16.6,-14.6,F-.02,F+.05,.1,2.2); m.box('steel',-17,-13,F,F+1.8,2.3,2.42)
    for a in(-17.9,-14.3): m.box('white',a-.5,a+.5,F+3.2,F+3.7,.16,3.3); [m.box(c,a-.42,a+.42,F+3.7,F+3.72,z,z+.18) for c,z in(('c_red',1.),('c_blue',.6),('c_navy',2.2))]
    m.box('white',-18.4,-13.8,F+3.2,F+3.7,3.3,4.0); nface(m,'s_ylg',-16,-15.9,3.4,3.5,F+3.0)
    for s in(0,1): m.beam('c_basin',(-24.6+s*1.3,F+3.4,.2),(-23.2+s*1.3-1.2,F+.4,3.9),.12,.25)
    for i in range(12): z=.35+i*.3; y=F+3.3-i*.25; m.box('steel',-25.2,-23.9,y-.13,y+.13,z,z+.04)
    railing(m,'c_basin',(-24.6,F+.3,3.9),(-18,F+.3,3.9),.9,bars=False,n=9); m.box('steel',-24.6,-18,F,F+.9,3.85,3.95)
    # roof clutter: generator, mast, solar heater, black tank
    lattice(m,-19.4,-46.5,6.7,23.6); m.box('c_cyan',-21.4,-18.2,-48.4,-47,6.75,8.3); m.box('concrete',-20.4,-18.4,-44,-42.2,6.7,6.95); m.cyl('white',(-24,-46.8,8.0),(-21.6,-46.8,8.0),.32,seg=14)
    m.quad('glass',(-24,-45,6.8),(-21.7,-45,6.8),(-21.7,-46.6,7.9),(-24,-46.6,7.9)); tank(m,-23,-49.6,8.2,'black',.8,1.7); m.box('steel',-23.7,-22.3,-50.3,-48.9,6.7,8.2,faces='nsew')
    m.box('steel',-13.2,-12.4,-31.5+.2,-31,.1,.2); m.box('oldwhite',-11.0,-9.6,-50,-33,0,8.6,tile=5); m.gable('rooftile',-11.3,-9.4,-37.5,-32.6,6.2,1.2,axis='y',over=.4); m.box('cream',-13.3,-9.5,-49.8,-46.2,8.6,9.9,tile=3)
    m.box('dark',-11.05,-9.55,F-.4,F-.2,0,6); nface(m,'pink',-11,-9.7,3.4,6.2,F-.15)
for f in(starbucks,pixxel,redhouse,tiledhouse,thomascook): f(south)
def rest_south(m):
    m.box('pink',-36,-20.5,-72,-55,0,11.6,tile=5,top='concrete'); m.box('pink',-31,-25,-66,-60,11.6,14.4,tile=5)
    for z in(3.,6.4,9.6): m.box('cream',-36.2,-20.3,-55.0,-54.4,z+1.6,z+1.8); [nface(m,'glass',x,x+1.3,z,z+1.5,-54.95) for x in np.arange(-35,-21.5,2.3)]
    dish(m,-23,-56,11.6); dish(m,-34,-57,11.6)
    m.box('white',-37.8,-26.2,-51,-34,0,8.0,tile=5); m.gable('rooftile',-37.8,-26.4,-46,-34,8.0,3.6,axis='x',over=.9,wall='white'); m.box('white',-27.4,-26.6,-38,F-.5,0,7.2,tile=4)
    for i in range(14): a=i/13; m.box('white',-37.5+a*10,-36.7+a*10,F-1.2,F-.6,0,3.2+3.6*(1-(2*a-1)**2)**.5,tile=4)
    m.box('cream',-54,-39.5,-54,-33,0,8.6,tile=5); m.gable('maroon',-54,-39.5,-54,-33,8.6,4.4,axis='y',over=1.0,wall='cream'); m.box('white',-34,-24,-66,-55,11,11.2)
    m.box('white',-48,-39,-70,-58,0,14.4,tile=5); m.box('oldwhite',-46,-41,-66,-61,14.4,17,tile=5); tank(m,-43,-60,17,'grey',1.,1.8); m.gable('maroon',-38,-29,-64,-54,13,2.8,axis='x',over=.7,wall='cream')
    m.box('white',-74,-56,-58,-32,0,12.5,tile=5,top='concrete'); m.box('white',-76,-55,-60,-31,12.5,13.2,top='corr')
    for z in(3.4,7.2,10.4): nface(m,'glass',-73,-57,z,z+1.4,-31.95)
    # white house with rooftop pavilion behind Pixxel
    m.box('oldwhite',15,34,-72,-54,0,17.2,tile=5,top='concrete'); m.box('white',27,33,-68,-58,17.2,20.4,tile=5); m.box('white',16.2,19.2,-66,-58,17.2,20.8,tile=5)
    for x in(20.2,25.8): m.box('white',x-.4,x+.4,-55.2,-54.4,17.2,20.0)
    m.box('peach',20,26.4,-62,-58,17.2,19.9,tile=4); m.hip('rooftile',19.6,26.6,-62,-54.6,20.0,1.7,over=.5); railing(m,'steel',(15,-54.2,17.2),(34,-54.2,17.2),.9,bars=False,n=16)
    tank(m,17,-60,20.8,'black',.8,1.6); tank(m,18.6,-60.8,20.8,'black',.8,1.6); [dish(m,x,-57,20.4) for x in(32,30.6,28)]
    for x in(20,23.5,29,31.5): nface(m,'glass',x-.6,x+.6,13.6,15.6,-53.95); 
    ac(m,30,-53.7,14)
rest_south(south)

# ---------- north side neighbours ----------
def northside(m):
    m.box('oldtan',12.9,24.4,3.6,23,0,20.4,tile=5,top='concrete'); m.box('oldtan',14.6,18.5,9,15,20.4,22.6,tile=5)     # blank wall beyond the terrace end
    for z in(18.0,15.2): m.box('white',12.8,12.95,9.0,11.2,z,z+1.5); m.box('glass',12.76,12.85,9.2,11.0,z+.15,z+1.35)
    m.box('cream',12.6,24.6,-.4,3.6,0,15.4,tile=5); m.box('frost',13,24.2,-.46,-.38,11.4,14.6); m.box('white',12.5,24.8,-.6,3.6,15.4,17.0,tile=4); m.box('steel',12.6,24.6,-.4,3.8,19.8,19.95,bottom=True); [ac(m,x,2.2,17.05,'s') for x in(14,15.4,18)]
    m.box('cream',12.55,12.65,.2,3.4,11.4,14.8)
    # white block to the west with the blue and amber tiled corner
    m.box('oldwhite',-29.6,-16.2,4.4,16,0,16.2,tile=6,top='concrete'); m.box('oldwhite',-26.5,-16.6,7.4,16,16.2,19.6,tile=6,top='concrete'); m.box('oldwhite',-22.2,-18.4,10,16,19.6,23.4,tile=6)
    m.quad('strip',(-16.18,1.4,0),(-16.18,4.4,0),(-16.18,4.4,16.0),(-16.18,1.4,16.0),uv=((0,2),(1,2),(1,0),(0,0))); m.box('oldwhite',-29.6,-16.2,1.4,4.4,0,16,tile=6,faces='wt'); m.quad('strip',(-29.6,1.4,0),(-16.18,1.4,0),(-16.18,1.4,16),(-29.6,1.4,16),uv=((0,2),(4,2),(4,0),(0,0)))
    for z in(1.4,6.2,11.2):
        for y in(6.2,7.7): m.box('white',-16.25,-16.1,y-.62,y+.62,z,z+2.9); m.box('glass',-16.15,-16.06,y-.5,y+.5,z+.12,z+2.75)
    for y in(8.7,11.0,14.2): m.box('glass',-16.62,-16.55,y-.4,y+.4,17.4,18.6); m.quad('rooftile',(-15.9,y-.75,18.65),(-15.9,y+.75,18.65),(-16.6,y+.75,19.05),(-16.6,y-.75,19.05),tile=1)
    for y in(9.2,10.9,13.9): m.cyl('white',(-16.05,y,0),(-16.05,y,15),.07,seg=6)
    m.beam('dark',(-16.1,4.4,15.8),(-16.05,7.4,12.4),.05); m.beam('dark',(-16.05,6.6,15.9),(-16.05,7.5,12.5),.05)
    for i in range(3): ac(m,-27+i*1.4,4.9,17.4,'s'); ac(m,-28.2+i*1.4,4.9,16.4,'s')
    m.box('corr',-29.5,-24,6,15,16.2,18.0,tile=2); tank(m,-24,6,16.2,'dark',.9,1.2); m.box('wood',-21.8,-19.6,5,7.4,16.2,18.2); m.gable('rooftile',-22,-19.4,5,7.6,18.2,.7,over=.2)
    for x in(-25.5,-22.8): lattice(m,x,20,16,25.5,.25,'steel')
    m.box('oldwhite',-28,-18,18,28,0,18.5,tile=6)
    m.gable('rooftile',-16,-12.4,2.0,9.5,9.6,2.2,axis='y',over=.0,wall='concrete'); m.box('concrete',-15.8,-12.4,10,14,0,12.2,tile=3); m.box('corrblue',-16.1,-12.2,-1.6,2,4.2,4.4,tile=2); m.box('white',-16.1,-12.2,-.6,2,0,4.2,tile=4)
    # grey blocks and the telecom tower behind
    m.box('oldgrey',-15.5,-4,25,38,0,16.4,tile=6,top='concrete'); [m.box('dark',x-.3,x+.3,24.93,25.02,z,z+.7) for x in(-13,-11,-8.6) for z in(5,9,13.4)]
    m.box('oldwhite',-13.5,-5,28,38,16.4,19,tile=6); m.gable('corr',-13,8,28,40,19.0,1.8,axis='x',over=.6,wall='white',tile=3)
    m.box('oldgrey',-3,11,26,40,0,15,tile=6,top='concrete'); m.box('white',2,9,26,30,15,18.4,tile=5); m.box('dark',4,6.5,25.95,26.02,15.6,17.4); tank(m,-14.5,33,16.4,'c_basin',1.,2.2); tank(m,-14.5,35.6,16.4,'c_basin',1.,2.2)
    cx,cy=-8.5,31.5
    for a in(.5,2.6,4.7): m.beam('steel',(cx+2.4*math.cos(a),cy+2.4*math.sin(a),18.6),(cx,cy,26.5),.12)
    m.cyl('steel',(cx,cy,18.6),(cx,cy,33),.14,.08,seg=8); [m.box('white',cx-.7+q*.55,cx-.35+q*.55,cy-.5,cy-.25,z,z+1.7) for q in range(3) for z in(29.,)]; [m.box('grey',cx-.3,cx+.3,cy-.4,cy,z,z+.8) for z in(22,24.5,27)]
    m.cyl('alu',(-11.2,23.2,0),(-11.2,23.2,28),.55,seg=20)                       # polished kitchen flue
    for z in(6,12,18,24): m.cyl('steel',(-11.2,23.2,z),(-11.2,23.2,z+.06),.57,seg=20)
northside(north)

# ---------- the rest of the block, from OpenStreetMap outlines ----------
La,Lo=12.978657,77.6452907; kx=111320*math.cos(math.radians(La)); cr,sr=math.cos(YAW),math.sin(YAW)
def loc(p):
    x,y=(p['lon']-Lo)*kx,(p['lat']-La)*111320; return x*cr-y*sr+31, x*sr+y*cr
n=0
for e in json.load(open(f'{H}/osm_cmh_road.json'))['elements']:
    if 'building' not in e.get('tags',{}): continue
    g=[loc(p) for p in e['geometry']][:-1]; cx=sum(p[0] for p in g)/len(g); cy=sum(p[1] for p in g)/len(g)
    if (-76<cx<46 and -53<cy<-28) or (-31<cx<25 and 0<cy<41) or (-49<cx<35 and -75<cy<-53): continue
    a,b=np.array(g[0]),np.array(g[1]); w=np.linalg.norm(b-a); d=np.linalg.norm(np.array(g[2])-b); yaw=math.atan2(*(b-a)[::-1])
    r=np.random.default_rng(e['id']); lv=int(e['tags'].get('building:levels') or r.integers(3,5)); h=lv*3.35; k=int(r.integers(6)); B=Mesh(); w=max(w-1.1,4);d=max(d-1.1,4)
    B.box(f'em_fac{k}',-w/2,w/2,-d/2,d/2,0,h,tile=3.35*4,top='concrete',faces='nsew'); B.box('concrete',-w/2,w/2,-d/2,d/2,h-.05,h,faces='t',tile=4)
    wl=['white','cream','tan','pink','grey','peach'][k]
    for q in((-w/2,w/2,-d/2,-d/2+.2),(-w/2,w/2,d/2-.2,d/2),(-w/2,-w/2+.2,-d/2,d/2),(w/2-.2,w/2,-d/2,d/2)): B.box(wl,*q,h,h+.9,tile=4)
    sx=r.uniform(-w/4,w/4); B.box(wl,sx-1.7,sx+1.7,-2,2,h,h+2.7,tile=4)
    tank(B,sx+2.8,1,h,['black','white','c_basin'][int(r.integers(3))])
    if r.random()<.3: B.hip('rooftile',-w/2,w/2,-d/2,d/2,h+.9,2.2)
    if r.random()<.5: dish(B,-w/3,-d/3,h)
    city.merge(B.place(cx,cy,0,yaw)); n+=1
def generic(x,y,w,d,h,yaw=0,m=city):
    k=int(rng.integers(6)); B=Mesh(); B.box(f'em_fac{k}',-w/2,w/2,-d/2,d/2,0,h,tile=13.4,faces='nsew'); B.box('concrete',-w/2,w/2,-d/2,d/2,h-.05,h,faces='t',tile=4); B.box(['white','cream','tan','pink','grey','peach'][k],-1.7,1.7,-2,2,h,h+2.6,tile=4); tank(B,3,0,h); m.merge(B.place(x,y,0,yaw)); 
for x in list(range(-215,-80,17))+list(range(84,215,17)):
    for y,s in((-41,1),(12,1)):
        if rng.random()<.86 and not(y>0 and -80<x<90): generic(x+rng.uniform(-1.5,1.5),y+rng.uniform(-2,2),rng.uniform(11,14.5),rng.uniform(17,22),3.4*rng.integers(3,6))
for _ in range(150):
    a=rng.uniform(0,2*math.pi); q=rng.uniform(120,330); x,y=q*math.cos(a),q*math.sin(a)
    if abs(y+13)<42 or (abs(x)<150 and -155<y<-84 and rng.random()<.6): continue
    generic(x,y,rng.uniform(10,17),rng.uniform(10,18),3.4*rng.integers(2,6),rng.uniform(-.1,.1))
for _ in range(46):                                            # hazy skyline
    a=rng.uniform(0,2*math.pi) if rng.random()<.5 else rng.normal(math.pi-.05,.12); q=rng.uniform(1100,1500); w=rng.uniform(16,30); h=rng.uniform(26,58)
    x,y=q*math.cos(a),q*math.sin(a); far.box('haze',x-w/2,x+w/2,y-w/2,y+w/2,0,h,tile=50)

# ---------- trees ----------
CS=dict(l_tulip=1.35,l_broad=1.3,l_feather=1.2)
def cards(m,mt,c,r,n,size,flat=.0,rg=rng,up=.35):
    """Leaf cards over an ellipsoid with soft outward normals."""
    c=np.array(c,float); r=np.array(r,float); size=size*CS.get(mt,1.)
    for _ in range(n):
        d=rg.standard_normal(3); d/=np.linalg.norm(d); d[2]=d[2]*(1-flat); 
        if d[2]<-.55: d[2]*=-.6
        p=c+d*r*rg.uniform(.72,1.04); nn=d+rg.normal(0,.55,3); nn/=np.linalg.norm(nn); t=np.cross(nn,rg.standard_normal(3)); t/=np.linalg.norm(t); b=np.cross(nn,t); s=size*rg.uniform(.75,1.25)/2
        N=d*.9+np.array([0,0,up]); N/=np.linalg.norm(N); k=int(rg.integers(4)); u0,v0=k%2*.5+.004,k//2*.5+.004; e=.492; nn=nn if nn@d>0 else -nn        # each card shows one of 4 real leaf clusters, slightly domed
        q=[(u0,v0+e),(u0+e,v0+e),(u0+e,v0),(u0,v0)]; z=int(rg.integers(4)); q=q[z:]+q[:z]; m.add(mt,[p-t*s-b*s,p+t*s-b*s,p+t*s+b*s,p-t*s+b*s,p+nn*s*.42],[N]*5,q+[(u0+e/2,v0+e/2)],[0,1,4,1,2,4,2,3,4,3,0,4])
def tree(x,y,h,R,kind,trunk=.42,dens=1.,size=1.55,core='core',squash=.62,blobs=9,seed=0):
    near=abs(x)<46 and -30<y<0; size,dens=(size*.80,dens*1.55) if near else (size,dens); g=np.random.default_rng(int(seed or abs(x*31+y*17)*10+1)); m=trees; ht=h*(1-squash*.95); lean=g.normal(0,.4,2); top=np.array([x+lean[0],y+lean[1],ht]); m.cyl('bark',(x,y,-.1),top,.26*trunk/.42,.18*trunk/.42,seg=8,caps=False)
    cz=(h+ht)/2; rz=(h-ht)/2
    for i in range(blobs):
        a=2.4*i+g.uniform(-.3,.3); q=R*(.12+.62*math.sqrt(i/blobs)); br=R*g.uniform(.40,.52); lift=(1-(q/R)**2)*rz*.55
        c=np.array([top[0]+q*math.cos(a),top[1]+q*math.sin(a),cz-rz*.25+lift+g.uniform(-.25,.35)*rz]); rr=np.array([br,br,min(br*.8,rz*.62)])
        m.cyl('bark',top-(0,0,.2),c,.11,.035,seg=5,caps=False)
        m.ball('core_'+kind,c,rr*(.70 if core else .5),11,7,jitter=.22,rng=g,uvs=1.5)
        cards(m,'l_'+kind,c,rr,int(66*dens*(br/2)**1.2),size,rg=g); cards(m,'l_'+kind,c,rr*1.16,int(16*dens*(br/2)**1.2),size*.72,rg=g)
def bare(x,y,h,R,seed): 
    g=np.random.default_rng(seed)
    def br(p,d,L,r,k):
        q=p+d*L; trees.cyl('bark',p,q,r,r*.6,seg=5,caps=False)
        if k==0: cards(trees,'l_bare',q,(R*.2,)*3,3,1.7,rg=g); return
        for _ in range(3): e=d+g.normal(0,.55,3)*[1,1,.5]; e[2]=abs(e[2])*.6+.18; e/=np.linalg.norm(e); br(q,e,L*.68,r*.58,k-1)
    br(np.array([x,y,0.]),np.array([0,0,1.]),h*.36,.26,4)
S=-24.2; Nn=-3.4
# opposite pavement, matching the photos from west to east
tree(-10.6,S-.2,10.6,3.3,'broad',squash=.86,blobs=13,size=1.3); tree(-20.6,S+.6,7.6,4.6,'olive',core='coreolive',squash=.62,blobs=11,size=1.25)
tree(4.6,S+.1,12.8,3.9,'olive',core='coreolive',squash=.74,blobs=12,size=1.35); tree(-.6,S+2.6,9.8,5.2,'feather',squash=.6,blobs=13,size=1.75)
tree(21.6,S+.4,14.6,6.6,'tulip',core=None,squash=.56,blobs=17,dens=1.15,size=1.6); tree(29.5,S,13.2,5.6,'tulip',core=None,squash=.55,blobs=13,size=1.6); tree(38.6,S,12.2,5.2,'tulip',squash=.6,blobs=11)
tree(-29,S-.6,9.8,4.4,'mango',core='coreolive',blobs=10); tree(-36,S-.4,11.8,5.2,'mango',core='coreolive',blobs=12); tree(-45,S,12.5,5.4,'broad',blobs=12); tree(-54,S,12,5,'mango',blobs=11); tree(-64,S,13.5,5.8,'tulip',blobs=12)
# our side of the road, below the terrace
tree(14.6,Nn-.4,13.4,4.3,'mango',squash=.72,blobs=13,size=1.35); tree(20.8,Nn-.6,14.2,4.6,'broad',squash=.72,blobs=13,size=1.3); tree(8.3,Nn-.6,11.6,3.9,'grey',squash=.68,blobs=12,size=1.35); tree(3.6,Nn-.9,9.6,3.2,'grey',squash=.66,blobs=10,size=1.3)
tree(-8.4,Nn-.7,8.4,3.0,'olive',core='coreolive',squash=.66,blobs=9,size=1.2); tree(28,Nn,13.5,4.8,'broad',blobs=12); tree(-20,Nn-.8,14.6,4.6,'tulip',core=None,squash=.6,blobs=12); tree(-29,Nn,13,4.6,'broad',blobs=11)
for i,x in enumerate(list(range(48,215,9))+list(range(-215,-70,9))+[-38,-47,-56,37]):
    for y in(S,Nn):
        if y==S and -66<x<44: continue
        if 44<x<80 and rng.random()<.55: bare(x+rng.uniform(-2,2),y,rng.uniform(13,16),5,int(x*7+y)); continue
        far_=abs(x)>100; k=['mango','broad','tulip','feather'][int(rng.integers(4))]; tree(x+rng.uniform(-2,2),y+rng.uniform(-.6,.6),rng.uniform(11.5,16),rng.uniform(4.6,6.2),k,dens=.35 if far_ else .7,blobs=7 if far_ else 10,size=2.4 if far_ else 1.8,seed=int(1000+x*3+y))
for x,y,h in((-25.6,-37,8),(-27.2,-39,9),(-29,-41,8.4)): tree(x,y,h,1.3,'mango',squash=.86,blobs=6,size=1.0)
for x,y,h,rr in((-14,-58,16,4.6),(-9,-62,17,5),(-3,-60,15.5,4.5),(12,-60,18.5,6.5),(36,-60,14,5),(-52,-62,14,6)): tree(x,y,h,rr,'broad',blobs=10,dens=.7,size=1.9)
for i in range(64):                                           # the dense green belt behind the shops
    x=rng.uniform(-150,150); y=rng.uniform(-150,-88); tree(x,y,rng.uniform(13,18.5),rng.uniform(5,7),['broad','mango','feather'][i%3],dens=.34,blobs=8,size=2.5,seed=5000+i)
def norfolk(x,y,h,seed):
    g=np.random.default_rng(seed); trees.cyl('bark',(x,y,0),(x,y,h),.32,.04,seg=7,caps=False); z=h*.16
    while z<h-.3:
        f=1-(z/h); L=.7+3.5*f**.75; k=10
        for i in range(k):
            a=2*math.pi*i/k+g.uniform(-.45,.45); e=-.10+.45*(1-f)+g.normal(0,.10); d=np.array([math.cos(a),math.sin(a),e]); s=np.array([-math.sin(a),math.cos(a),0]); p=np.array([x,y,z+g.normal(0,.16)]); l=L*g.uniform(.68,1.12); W=l*.30
            for tw in(0,1):                                  # branch sweeps out, then turns up at the tip
                ss=s if tw==0 else np.array([0,0,1.])*.7; m_=p+d*l*.6; t_=p+d*l+np.array([0,0,l*.13]); N=np.array([d[0]*.7,d[1]*.7,.55]); trees.add('pine',[p-ss*W,m_-ss*W,t_-ss*W*.8,t_+ss*W*.8,m_+ss*W,p+ss*W],[N/np.linalg.norm(N)]*6,[(0,1),(.6,1),(1,1),(1,0),(.6,0),(0,0)],[0,1,4,0,4,5,1,2,3,1,3,4])
        z_=np.array([x,y,z]); cards(trees,'l_broad',z_,(L*.62,L*.62,.3),7,.7+.8*f,rg=g)
        z+=.31+.27*f
norfolk(9.5,-66,30,1); norfolk(2.6,-68,27,2); norfolk(.4,-70,27.4,3)
for i in range(4): norfolk(-190-i*9,-34+i*3,27+i%2*2,10+i)
def palm(x,y,h,seed,nf=22,L=5.0):
    g=np.random.default_rng(seed); p=np.array([x,y,0.]); 
    for i in range(10): q=p+[.09*math.sin(i*.6),.05,h/10]; trees.cyl('bark',p,q,.2-.008*i,.192-.008*i,seg=8,caps=False); p=q
    for i in range(nf):
        a=i*2.399; el=1.15-1.75*(i/nf)+g.uniform(-.1,.1); d=np.array([math.cos(a)*math.cos(el),math.sin(a)*math.cos(el),math.sin(el)]); c=p.copy(); s=np.array([-math.sin(a),math.cos(a),0]); K=6; LL=L*g.uniform(.85,1.1); V=[];U=[];N=[];I=[]
        for j in range(K+1):
            t=j/K; W=.95; V+=[c-s*W-(0,0,.35),c,c+s*W-(0,0,.35)]; U+=[(t,1),(t,.5),(t,0)]; N+=[(-s[0]*.4,-s[1]*.4,.9),(0,0,1),(s[0]*.4,s[1]*.4,.9)]
            c=c+d*LL/K; d=d-np.array([0,0,.30]); d/=np.linalg.norm(d)
            if j<K:
                b=j*3
                for q in(0,1): I+=[b+q,b+q+3,b+q+4,b+q,b+q+4,b+q+1]
        trees.add('frond',V,N,U,I)
    for i in range(7): trees.ball('core_olive',p+[.35*math.cos(i),.35*math.sin(i),-.35],.17,6,5)
palm(-26.4,-33.2,18.2,5); palm(-34,-36,15.5,6); palm(-60,-30,15,7); palm(-66,-26,16,8)
for x in np.arange(-70,70,.75):                                # median planting
    if rng.random()<.86: cards(trees,'l_broad',(x,-13.6,.55),(.35,.35,.38),3,.8)
for _ in range(330):                                          # soft tree cover to the horizon
    a=rng.uniform(0,2*math.pi); q=rng.uniform(90,410)**1; x,y=q*math.cos(a),q*math.sin(a)
    if abs(y+13)<34: continue
    r=rng.uniform(5,9); z=rng.uniform(5,9.5); far.ball('canopy' if rng.random()<.6 else 'canopy2',(x,y,z),(r,r,r*.75),12,8,jitter=.18,rng=rng,uvs=3); cards(far,'l_'+['feather','broad','mango'][_%3],(x,y,z),(r,r,r*.75),46 if q<230 else 26,3.6 if q<230 else 5.2)
for q0,h in((430,12),(560,13),(760,15),(980,18)):
    K=int(130+q0*.2)
    for i in range(K):
        a=2*math.pi*i/K+rng.uniform(-.01,.01); r=q0*.032; far.ball('canopy' if rng.random()<.6 else 'canopy2',(q0*math.cos(a),q0*math.sin(a),h*.25),(r*rng.uniform(.8,1.6),)*2+(h*rng.uniform(.5,1.0),),10,5,jitter=.2,rng=rng,uvs=3,bottom=0)

# ---------- vehicles and street furniture ----------
def car(x,y,yaw,col,suv=False):
    C=Mesh(); L,W=(4.5,1.82) if suv else (3.8,1.66); hb=.98 if suv else .88; H_=1.70 if suv else 1.50; w=W/2; col=col.replace('c_','p_')
    st=[(-.5,.0,.45,.60),(-.5,.80,.34,.70),(-.485,.93,.26,.88),(-.44,.985,.22,.97),(-.30,1.,.2,1.),(-.1,1.,.2,1.),(.12,1.,.2,.99),(.27,.99,.2,.965),(.38,.975,.21,.90),(.455,.94,.24,.80),(.488,.86,.30,.68),(.5,.74,.36,.60),(.5,.0,.45,.52)]
    def half(p): p=np.array(p,float); return np.concatenate([p*[1,1],(p*[-1,1])[-2::-1]])
    G_=[]
    for a,k,z0,bz in st:
        z=hb*bz; k*=w; G_.append([(a*L,y_,z_) for y_,z_ in half([(-k*.96,z0),(-k,z0+.12),(-k*1.0,(z0+z)*.5),(-k*.985,z-.10),(-k*.955,z-.035),(-k*.86,z),(-k*.45,z+.025),(0,z+.032)])])
    C.grid(col,np.array(G_).transpose(1,0,2),np.zeros((15,len(st),2)),(L,3.))
    gh=[(-.475,.02),(-.425,.52),(-.35,.90),(-.24,.985),(-.08,1.),(.03,.98),(.10,.86),(.19,.42),(.275,.0)]; up_=H_-hb; Q=[]
    for a,k in gh:
        z=hb+up_*k-.02; g_=1-.20*k; Q.append([(a*L,y_,z_) for y_,z_ in half([(-w*.93,hb-.05),(-w*.93*(1-.10*k),hb+up_*k*.5-.02),(-w*.93*g_,z-.05*k),(-w*.88*g_,z-.012*k),(-w*.45*g_,z+.012*k),(0,z+.02*k)])])
    Q=np.array(Q).transpose(1,0,2); C.grid('glass',Q,np.zeros((11,len(gh),2)),(L*.75,2.4)); R_=Q[2:9,2:6]+[0,0,.014]; C.grid(col,R_,np.zeros((7,4,2)),(1.6,1.2))
    for sd in(0,1):
        e=(lambda i,j:Q[i,j]*[1,1.012,1]+[0,0,.006]) if sd==0 else (lambda i,j:Q[10-i,j]*[1,1.012,1]+[0,0,.006])
        for j0 in(1,4,6): C.beam(col,e(0,j0+(1 if j0==6 else 0)),e(2,j0 if j0!=1 else 2),.075,.035)
        C.beam(col,e(2,2),e(2,6),.05,.05); C.beam('black',(-.44*L,(-1)**(sd+1)*w*.99,.26),(.44*L,(-1)**(sd+1)*w*.99,.26),.06,.12)
        C.ball(col,(.17*L,(-1)**(sd+1)*(w+.09),hb+.05),(.07,.10,.07),10,6)
    r=.34 if suv else .30
    for sx in(-1,1):
        for sy in(-1,1):
            X=sx*L*.315; C.cyl('black',(X,sy*(w-.3),r+.02),(X,sy*(w+.004),r+.02),r+.055,seg=22); C.cyl('tyre',(X,sy*(w-.2),r),(X,sy*(w+.02),r),r,seg=22); C.cyl('alu',(X,sy*w,r),(X,sy*(w+.028),r),r*.62,r*.56,seg=20)
            for q in range(5): a=q*1.2566; C.beam('black',(X+math.cos(a+.6)*r*.2,sy*(w+.03),r+math.sin(a+.6)*r*.2),(X+math.cos(a+.6)*r*.5,sy*(w+.03),r+math.sin(a+.6)*r*.5),.05,.008)
    for s_ in(-1,1): C.ball('em_red',(-.475*L,s_*w*.74,hb*.80),(.09,.17,.08),10,6); C.ball('alu',(.468*L,s_*w*.70,hb*.70),(.11,.19,.075),10,6)
    C.box('black',.49*L,.503*L,-w*.45,w*.45,.36,.52); C.box('white',-.506*L,-.49*L,-.25,.25,.52,.63); C.box('white',.5*L,.508*L,-.25,.25,.32,.42)
    props.merge(C.place(x,y,0,yaw))
def auto(x,y,yaw):
    C=Mesh(); half=lambda p:np.concatenate([np.array(p,float),(np.array(p,float)*[-1,1])[-2::-1]])
    def loft(mt,secs): P=np.array([[(a,q[0],q[1]) for q in half(p)] for a,p in secs]).transpose(1,0,2); C.grid(mt,P,np.zeros((*P.shape[:2],2)),(2.6,2.6))
    # lower body: round nose, open doorway, box at the back
    loft('p_green',[(-1.32,[(0,.5),(0,.6)]),(-1.32,[(-.60,.34),(-.62,.86)]),(-1.2,[(-.66,.30),(-.67,.90)]),(-.35,[(-.67,.28),(-.67,.90)]),(-.30,[(-.67,.28),(-.67,.42)]),(.42,[(-.62,.28),(-.62,.42)]),(.48,[(-.60,.28),(-.60,.92)]),(.85,[(-.50,.30),(-.52,.98)]),(1.12,[(-.30,.36),(-.34,.92)]),(1.26,[(-.13,.44),(-.15,.74)]),(1.28,[(0,.5),(0,.6)])])
    # canvas hood, rounded at the edges
    def hood(k,z): return [(-.67*k,.88),(-.68*k,z-.22),(-.62*k,z-.06),(-.45*k,z),(0,z+.03)]
    loft('p_yellow',[(-1.33,[(q[0]*0,1.2) for q in hood(1,1.5)]),(-1.33,hood(.95,1.58)),(-1.22,hood(1,1.70)),(-.62,hood(1,1.75))])
    top=[(-.69,1.62),(-.62,1.70),(-.45,1.755),(0,1.785)]; loft('p_yellow',[(-.64,top),(0,[(a,b+.02) for a,b in top]),(.45,top),(.72,[(a*.95,b-.07) for a,b in top]),(.78,[(a*.94,b-.14) for a,b in top])])
    C.grid('glass',np.array([[(1.0,-.44,.97),(1.04,0,.97),(1.0,.44,.97)],[(.80,-.55,1.55),(.84,0,1.58),(.80,.55,1.55)]]),np.zeros((2,3,2)),(1,.6),flip=False)
    C.box('black',-1.0,-.45,-.56,.56,.55,.70); C.box('black',-1.08,-.92,-.56,.56,.6,1.2); C.box('black',.05,.4,-.3,.3,.55,.68); C.beam('black',(.66,-.26,1.05),(.66,.26,1.05),.04)
    for s_ in(-1,1): C.beam('black',(.98,s_*.45,.95),(.78,s_*.57,1.62),.045); C.beam('black',(-.02,s_*.66,.42),(-.02,s_*.66,1.64),.035); C.ball('em_red',(-1.33,s_*.5,.72),(.04,.07,.06),8,5)
    C.ball('alu',(1.24,0,.80),(.09,.11,.10),12,8)
    for p in((-.86,-.58),(-.86,.58),(1.0,0)): C.cyl('tyre',(p[0],p[1]-.06,.23),(p[0],p[1]+.06,.23),.23,seg=18); C.cyl('alu',(p[0],p[1]-.065,.23),(p[0],p[1]+.065,.23),.11,seg=14)
    props.merge(C.place(x,y,0,yaw))
def bike(x,y,yaw,c):
    C=Mesh(); [C.cyl('tyre',(a,-.06,.28),(a,.06,.28),.28,seg=12) for a in(-.6,.65)]; C.beam(c,(-.75,0,.62),(.1,0,.55),.28,.3); C.beam('black',(-.75,0,.84),(.0,0,.82),.26,.1); C.beam(c,(.35,0,.45),(.5,0,1.0),.3,.12); C.beam('black',(.47,-.36,1.05),(.47,.36,1.05),.05); C.beam('steel',(.65,0,.3),(.47,0,1.05),.07)
    props.merge(C.place(x,y,0,yaw))
car(-13.4,-20.9,math.pi,'c_black'); car(-20.6,-20.8,math.pi,'c_white',True); car(-29.4,-20.9,math.pi,'c_silver'); car(27,-20.8,math.pi,'c_black'); car(39.5,-20.8,math.pi,'c_silver'); car(47,-20.6,math.pi,'c_white'); car(53,-20.6,math.pi,'c_white')
auto(17.6,-19.9,math.pi+.12); car(5.4,-6.6,0,'c_red'); car(-7,-6.7,0,'c_white',True); car(-19.6,-6.6,0,'c_white'); car(-26,-6.6,0,'c_silver'); car(-31.6,-6.6,0,'c_white',True); car(-38,-20.8,math.pi,'c_black',True); auto(-33.5,-17.6,math.pi); auto(-46,-17.5,math.pi)
auto(-3.4,-17.5,math.pi); car(33,-9.6,0,'c_red'); bike(3.2,-8.6,0,'c_red'); bike(12.4,-16.9,math.pi,'c_white'); car(-55,-9.8,0,'c_silver')
for i in range(8): bike(19.6+i*.95,-21.4,math.pi/2+.35+rng.uniform(-.08,.08),['c_black','c_red','c_black','c_silver','c_navy'][i%5])
for i in range(7): bike(4.2+i*.95,-21.5,math.pi/2+.3,['c_black','c_white','c_red'][i%3])
for i in range(6): bike(30.5+i*.95,-21.4,math.pi/2+.3,['c_black','c_navy','c_red'][i%3])
bike(-16.7,-21.6,math.pi/2,'c_black')
for i in range(26):
    x=rng.uniform(60,210)*rng.choice([-1,1]); s=rng.random()<.5; car(x,-20.7 if s else -6.7,math.pi if s else 0,['c_white','c_silver','c_black','c_red'][int(rng.integers(4))],rng.random()<.4)
for x in(-68,-41,-14.5,8.6,31,56,82,-95):                       # twin-arm lamps on the median
    props.cyl('steel',(x,-13.6,0),(x,-13.6,9.0),.09,.06,seg=8)
    for s in(-1,1): props.beam('steel',(x,-13.6,8.9),(x,-13.6+s*2.4,9.7),.07); props.beam('white',(x,-13.6+s*2.3,9.68),(x,-13.6+s*3.0,9.85),.22,.09); props.box('em_lamp',x-.09,x+.09,-13.6+s*2.65-.28,-13.6+s*2.65+.28,9.66,9.69,bottom=True)
for x in np.arange(-66,70,33):
    for y in(-23.4,): props.cyl('concrete',(x+3,y,0),(x+3,y,8),.12,.09,seg=8)
    props.beam('dark',(x+3,-23.4,7.8),(x+36,-23.4,7.5),.025)
props.box('c_red',24.2,24.9,-27.5,-26.8,.16,1.3); props.box('grey',26.8,27.7,-24.6,-24,.16,1.6)

if __name__=='__main__':
    import light
    allm=Mesh(); tot=0
    for k,m in G.items(): print(f'{k:8s}{m.tris():9,d} triangles'); tot+=m.tris()
    LM=light.bake(G,M,T.SUN,'--fast' in sys.argv)                # ray-traced light for every surface, sunset and dusk
    for k,m in G.items(): allm.merge(m)
    uv={n:np.concatenate([LM['uv'][k][n] for k in G if n in G[k].g]) for n in allm.g}
    used=set(allm.g); mats={k:v for k,v in M.items() if k=='_tex' or k in used}
    sz=write_glb(f'{R}/web/world.glb',allm,mats,True,uv); print(f'web/world.glb {sz/1e6:.1f} MB, {tot:,} triangles, {len(used)} materials, {n} mapped buildings')
    for k in('sunset','dusk'): LM[k].save(f'{R}/web/light_{k}.webp',lossless=True,quality=70,method=4); T.sky(k).save(f'{R}/web/sky_{k}.jpg',quality=92)
    if '--web' in sys.argv: sys.exit()
    for k,m in G.items():
        d=f'{R}/gazebo/models/cmh_{k}/meshes'; os.makedirs(d,exist_ok=True)
        for t in('sunset','dusk'): write_glb(f'{d}/{k}_{t}.glb',*light.for_gazebo(LM,k,t,M,m))
        if os.path.exists(f'{d}/{k}.glb'): os.remove(f'{d}/{k}.glb')
