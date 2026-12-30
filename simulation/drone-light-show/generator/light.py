"""Packs every surface into one light map, runs the ray tracer (bake.cc) and adds weathering."""
import os, struct, subprocess, sys, tempfile
import numpy as np
from PIL import Image
import textures as T
H=os.path.dirname(os.path.abspath(__file__)); W=4096
DENS=dict(home=13,south=5.5,ground=4,props=7,north=3.2,trees=2,city=.8,far=.22)   # light-map pixels per metre
SCALE=dict(sunset=1.0,dusk=.35)                                                   # brightest value each map can hold
def lin(im): return (np.asarray(im.convert('RGB')).astype(np.float32)/255)**2.2
def pack(G):
    """Each surface becomes a rectangle; each (group, material) pair gets its own block so Gazebo can use a cut-out."""
    blocks=[]
    for g,m in G.items():
        for n in m.g:
            z=np.concatenate(m.g[n][6]); k=(z.max(1)>0); d=DENS[g]; d=.45 if n=='grass' else 5 if n=='greypaint' and g=='home' else d; wh=np.ones((len(z),2),int); wh[k]=np.clip(np.ceil(z[k]*d).astype(int)+1,2,1400)
            o=np.lexsort((-wh[:,0],-wh[:,1])); area=wh.prod(1).sum(); bw=max(int(wh[:,0].max()),int(np.ceil(np.sqrt(area*1.08)/4)*4)); bw=min(bw,W); pos=np.zeros((len(z),2),int); x=y=h=0
            for i in o:
                w_,h_=wh[i]
                if x+w_>bw: x=0; y+=h; h=0
                pos[i]=(x,y); x+=w_; h=max(h,h_)
            blocks.append([g,n,wh,pos,bw,y+h,0,0])
    tot={}
    for b in blocks: tot[b[0]]=tot.get(b[0],0)+b[4]*b[5]
    print('light-map pixels:',{k:f'{v/1e6:.2f}M' for k,v in tot.items()}, [(b[0],b[1],f'{b[4]*b[5]/1e6:.2f}M') for b in sorted(blocks,key=lambda b:-b[4]*b[5])[:7]])
    blocks.sort(key=lambda b:-b[5]); x=y=h=0
    for b in blocks:
        if x+b[4]>W: x=0; y+=h; h=0
        b[6],b[7]=x,y; x+=b[4]; h=max(h,b[5])
    return blocks,int(np.ceil((y+h)/64)*64)
def bake(G,M,sun,fast=False):
    exe=os.path.join(tempfile.gettempdir(),'cmh_bake'); src=f'{H}/bake.cc'
    if not os.path.exists(exe) or os.path.getmtime(exe)<os.path.getmtime(src): subprocess.check_call(['c++','-std=c++20','-O3','-march=native','-ffast-math',src,'-o',exe])
    blocks,Hh=pack(G); names=sorted({b[1] for b in blocks}); mi={n:i for i,n in enumerate(names)}; masks=[]; mats=b''
    avg={k:lin(v[0]).reshape(-1,3).mean(0) for k,v in M['_tex'].items() if not k.endswith(('_n','_r'))}
    for n in names:
        m=M[n]; a=np.array(m['color'][:3])*(avg[m['tex']] if m.get('tex') else 1); e=np.array(m.get('emis',(0,0,0)),float); kind=0; mk=0
        if m.get('emis_tex'): e=e*avg[m['emis_tex']]*2.2
        if m.get('mask'):
            al=np.asarray(M['_tex'][m['tex']][0])[...,3]; c=lin(M['_tex'][m['tex']][0])[al>100]; a=np.array(m['color'][:3])*c.mean(0); kind=1; mk=len(masks); masks.append(np.asarray(Image.fromarray(al).resize((256,256))))
        if m.get('alpha',1)<1: kind=2
        if n=='em_lamp': e*=0
        if n=='glass': a=a*0+.05
        mats+=struct.pack('<6f2i',*np.clip(a,0,.85),*e,kind,mk)
    P=[];N=[];U=[];X=[];I=[];TM=[];TC=[];o=co=0; out={}
    for g,n,wh,pos,bw,bh,bx,by in blocks:
        v,nr,u,i,c,z=G[g].flat(n); k=c[:,0].astype(int); px=np.array([bx,by])+pos[k]+.5+c[:,1:].clip(0,1)*(wh[k]-1); P.append(v);N.append(nr);U.append(u);X.append(px);I.append(i+o);TM.append(np.full(len(i)//3,mi[n]));TC.append(k[i[::3]]+co); o+=len(v); co+=len(z)
        out.setdefault(g,{})[n]=(px/[W,Hh]).astype(np.float32)
    lamps=[]
    for g,m in G.items():                                        # lamp heads become small light sources
        if 'em_lamp' in m.g and g=='props':
            q=m.flat('em_lamp')[0].reshape(-1,24,3) if len(m.flat('em_lamp')[0])%24==0 else []
            for b in q: lamps.append((*b.mean(0)-(0,0,.12),11.))
    S=[lin(T.sky(k,512)) for k in('sunset','dusk')]; sky=np.concatenate(S,-1).astype('<f4')
    t=tempfile.mkdtemp(); f=open(f'{t}/s','wb'); I=np.concatenate(I).astype('<u4'); P=np.concatenate(P); f.write(struct.pack('<10i',len(P),len(I)//3,len(names),len(masks),W,Hh,512,256,36 if fast else 196,len(lamps)))
    for a in(P,np.concatenate(N),np.concatenate(U),np.concatenate(X)): f.write(a.astype('<f4').tobytes())
    f.write(I.tobytes()); f.write(np.concatenate(TM).astype('<i4').tobytes()); f.write(np.concatenate(TC).astype('<i4').tobytes()); f.write(mats); f.write(np.stack(masks).tobytes()); f.write(sky.tobytes()); f.write(np.array(lamps,'<f4').tobytes()); f.write(struct.pack('<6f',*sun,1.5,.92,.52)); f.close()
    print(f'light map {W} x {Hh}, {len(lamps)} lamps'); sys.stdout.flush(); subprocess.check_call([exe,f'{t}/s',f'{t}/o']); raw=np.fromfile(f'{t}/o','<f4'); os.remove(f'{t}/s'); os.remove(f'{t}/o'); q=W*Hh
    L=raw[:q*9].reshape(Hh,W,9); D=raw[q*9:].reshape(Hh,W,4); p=D[...,:3]; on=D[...,3]>0
    # weathering: broad stains everywhere, darker damp corners, wheel tracks on the road
    w=np.zeros((Hh,W),np.float32); pp=p[on]; w[on]=T.fbm3(pp*[.21,.21,.13]+7,91,[(1,1),(2.7,.6),(7.1,.35)])/1.2; k=1+.075*np.clip(w,-2,2)
    sk=L[...,3:6].mean(-1); op=np.median(sk[on]); k*=1-.16*np.exp(-(sk/(op*.55+1e-6))**2)
    top=np.percentile(L[on][::20],90,axis=0)
    for g,n,wh,pos,bw,bh,bx,by in blocks:
        s=(slice(by,by+bh),slice(bx,bx+bw))
        if n.startswith(('l_','core_')): L[s]+=top*(.20 if n[0]=='l' else .45)         # light that filters through leaves
        if n.startswith(('l_','em_','s_','glass','core','canopy','frond','pine')): k[s]=1
        if n=='asphalt': y=p[s][...,1]; lane=np.minimum(abs(y+20.2),np.minimum(abs(y+16.5),np.minimum(abs(y+10.9),abs(y+7.1)))); k[s]*=1.05-.13*np.exp(-((lane-.0)/.35)**2)-.07*np.exp(-((lane-.8)/.25)**2)
    L=L*k[...,None]; r=dict(uv=out,blocks=blocks,size=(W,Hh)); r['lin']=dict(sunset=L[...,:3],dusk=L[...,3:6]*1.15+L[...,6:9]*.75)
    enc=lambda a,s:Image.fromarray((np.clip(a/s,0,1)**(1/2.2)*255+.5).astype(np.uint8))
    for t in('sunset','dusk'): r[t]=enc(r['lin'][t],SCALE[t]); print(t,'median light',np.round(np.median(r['lin'][t][on],0),3),'99.5%',np.round(np.percentile(r['lin'][t][on][::50],99.5),2))
    return r
def grade(L,t):
    """The page does this on the GPU; Gazebo gets it baked in: calmer colour, lifted shadows (as a phone camera does), exposure, soft top end."""
    g=L@np.array([.3,.59,.11],np.float32); k=.55 if t=='sunset' else .4; tn=np.array([1.05,1,.95] if t=='sunset' else [1.03,.99,1.05],np.float32); L=L*(1-k)+g[...,None]*tn*k
    r=.30 if t=='sunset' else .055; L=L*(1+1.1*np.exp(-g/r*2.2))[...,None]*(2.3 if t=='sunset' else 9.); return np.where(L<.6,L,.6+.4*(1-np.exp(-(L-.6)/.4)))
def for_gazebo(r,g,t,M,mesh):
    """Cut each material's own piece out of the light map. Self-lit materials get their daylight mixed into the glow instead."""
    W_,H_=r['size']; uv={};pics={};mm={k:dict(v) for k,v in M.items() if k!='_tex'}; mm['_tex']=dict(M['_tex'])
    if 'full' not in r: r['full']={q:grade(r['lin'][q],q) for q in('sunset','dusk')}
    mm['glass'].update(metal=0,rough=.08,color=(.02,.024,.03),emis=(.040,.048,.056) if t=='sunset' else (.012,.016,.034)); mm['frost'].update(rough=.4)
    lum=.25 if t=='sunset' else 1.
    for G_,n,wh,pos,bw,bh,bx,by in r['blocks']:
        if G_!=g: continue
        L=r['full'][t][by:by+bh,bx:bx+bw]
        if n=='glass' or M[n].get('alpha',1)<1: continue
        if M[n].get('emis'):
            md=np.median(L.reshape(-1,3),0); a=(lin(M['_tex'][M[n]['tex']][0]) if M[n].get('tex') else 1)*np.array(M[n]['color'][:3],np.float32); e=lin(M['_tex'][M[n]['emis_tex']][0]) if M[n].get('emis_tex') else 1
            if n.startswith(('em_fac','s_','em_shop','em_warm','em_cafe','em_room')): q=(a*md+e*np.array(M[n]['emis'],np.float32)*(lum if not n.startswith('s_') else lum*.8)).clip(0,1)**(1/2.2); mm['_tex'][n+t]=(Image.fromarray((q*255).astype(np.uint8)),'jpg'); mm[n].update(emis_tex=n+t,emis=(1,1,1),color=(0,0,0),tex=None,nrm=None)
            else: mm[n]['emis']=tuple(float(v) for v in np.clip(a*md+np.array(M[n]['emis'])*max(lum,.4),0,1))
            continue
        uv[n]=((r['uv'][g][n]*[W_,H_]-[bx,by])/[bw,bh]).astype(np.float32); pics[n]=Image.fromarray((L.clip(0,1)**(1/2.2)*255+.5).astype(np.uint8))
    if g in('home','props'): return mesh,mm,False,uv,pics
    # Gazebo has no fog: beyond 95 m, mix the colour of the sky behind into each surface, in steps of distance and direction
    from meshkit import Mesh
    sk=lin(T.sky(t,512)); row=sk[int((.5-(.05 if t=='sunset' else .10)/np.pi)*256)]; sun=np.arctan2(T.SUN[1],T.SUN[0]); o=Mesh(); nu={}; seen={}
    L_={n:np.median(r['full'][t][by:by+bh,bx:bx+bw].reshape(-1,3),0) for G_,n,wh,pos,bw,bh,bx,by in r['blocks'] if G_==g}; ed=[95,130,175,235,310,420,520,680,900,1e9]
    for n in mesh.g:
        v,nr,u,i,c,z=mesh.flat(n); tri=i.reshape(-1,3); m=v[tri].mean(1); d=np.hypot(m[:,0],m[:,1]); az=np.abs((np.arctan2(m[:,1],m[:,0])-sun+np.pi)%(2*np.pi)-np.pi); b=np.digitize(d,ed)*3+(np.digitize(az,[.6,1.5])); b[d<ed[0]]=0
        for q in np.unique(b):
            ids,inv=np.unique(tri[b==q],return_inverse=True); nn=n if q==0 else f'{n}~{q}'; o.add(nn,v[ids],nr[ids],u[ids],inv.ravel())
            if q==0:
                if n in uv: nu[n]=uv[n][ids]
                continue
            dd=[0,112,152,205,272,365,470,600,790,1150][q//3]; h=.93*(1-np.exp(-(dd-14)*(.0021 if t=='sunset' else .0017))); a=[0,1.05,2.4][q%3]; x=np.array([(np.arctan2(-np.cos(sun+s*a),-np.sin(sun+s*a))/(2*np.pi)+.5)*512 for s in(-1,1)]).astype(int)%512; hz=row[x].mean(0)*.9
            k=mm[n]; M0=M[n]; col=np.array(M0['color'][:3],np.float32); lit=n.startswith('em_fac')
            key=M0.get('tex'); im=None
            if key:
                if key not in seen: P=M['_tex'][key][0]; seen[key]=lin(P.convert('RGB').resize((256,256)))
                im=seen[key]*col*L_[n]
            else: im=np.ones((8,8,3),np.float32)*col*L_[n]
            if g=='far' and q//3>=8: im=im*.45                             # towers on the skyline stay darker than the sky
            if lit: im=im+lin(M['_tex'][M0['emis_tex']][0].resize((256,256)))*lum*(1. if t=='dusk' else .5)
            e=Image.fromarray(((im*(1-h)+hz*h).clip(0,1)**(1/2.2)*255).astype(np.uint8)); mm['_tex'][nn+t]=(e,'jpg'); mm[nn]=dict(color=(0,0,0),rough=1,emis=(1,1,1),emis_tex=nn+t,double=k.get('double'),mask=k.get('mask'),tex=key if k.get('mask') else None)
    return o,mm,False,nu,pics
