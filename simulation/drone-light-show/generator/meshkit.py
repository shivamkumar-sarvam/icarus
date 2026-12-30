"""Tiny mesh kit: build Z-up geometry grouped by material and write GLB files."""
import json, math, struct, io
import numpy as np

class Mesh:
    real=False
    def __init__(s): s.g = {}
    def add(s, mat, v, n, uv, idx, st=None, size=None, chart=None, sizes=None):
        """st + size: this piece is one light-map chart, st in 0..1 across size metres. Left out, the whole piece shares one light value."""
        v=np.asarray(v,np.float32); g=s.g.setdefault(mat,[[],[],[],[],0,[],[],0])
        g[0].append(v); g[1].append(np.asarray(n,np.float32)); g[2].append(np.asarray(uv,np.float32))
        g[3].append(np.asarray(idx,np.uint32).ravel()+g[4]); g[4]+=len(v)
        if chart is None:
            c=np.zeros((len(v),3),np.float32); sizes=np.array([size or (0,0)],np.float32)
            if st is not None: c[:,1:]=st
        else: c=chart.copy()
        c[:,0]+=g[7]; g[5].append(c); g[6].append(sizes); g[7]+=len(sizes)
    def flat(s, m): g=s.g[m]; return [np.concatenate(q) for q in (g[0],g[1],g[2],g[3],g[5],g[6])]
    def merge(s, o):
        for m in o.g:
            v,n,u,i,c,z=o.flat(m); s.add(m,v,n,u,i,chart=c,sizes=z)
    def grid(s, mat, P, U, size, flip=False, N=None):
        """A bent or displaced sheet of points P[i,j]; normals follow the shape. i runs up, j runs right."""
        P=np.asarray(P,float); r,c=P.shape[:2]
        if N is None:
            a=np.gradient(P,axis=1); b=np.gradient(P,axis=0); N=np.cross(a,b); N/=np.maximum(np.linalg.norm(N,axis=-1,keepdims=True),1e-9); N=-N if flip else N
        q=(np.arange(r-1)[:,None]*c+np.arange(c-1)[None]).ravel(); I=np.stack([q,q+1,q+c+1,q,q+c+1,q+c],1)
        if flip: I=I[:,::-1]
        A,B=np.meshgrid(np.linspace(0,1,c),np.linspace(0,1,r)); s.add(mat,P.reshape(-1,3),N.reshape(-1,3),np.asarray(U,float).reshape(-1,2),I.ravel(),np.stack([A,B],-1).reshape(-1,2),size)
    def tileface(s, mat, a, b, c, d, tile=1.6):
        """Roof slope a-b (eave) to d-c (ridge) built from real overlapping clay tiles."""
        a,b,c,d=[np.array(p,float) for p in (a,b,c,d)]; x=b-a; W=np.linalg.norm(x); x/=W; n=np.cross(b-a,d-a); 
        if np.linalg.norm(n)<1e-6: n=np.cross(b-a,c-a)
        n/=np.linalg.norm(n); y=np.cross(n,x); hh=(d-a)@y; tw,th=tile/5,tile/4.4; k=max(1,round(hh/th)); th=hh/k; kc=max(1,round(W/tw)); tw=W/kc; J=np.linspace(0,W,kc*4+1); rows=[]; 
        for i in range(k): rows+=[(i*th,1.),((i+1)*th-1e-3,0.)]
        P=[];U=[];l1,r1=(d-a)@x,(c-a)@x
        for v,h in rows:
            t=v/hh; X=np.clip(J,l1*t,W+(r1-W)*t); arch=np.abs(np.sin(X/tw*math.pi)); z=.012+h*.035+arch*.045
            P.append(a+X[:,None]*x+v*y+z[:,None]*n); U.append(np.stack([X/tw/12,0*X+1-(v/th*.999)/8],1))
        s.grid(mat,P,U,(W,hh))
    def quad(s, mat, a,b,c,d, uv=None, tile=None):
        """a,b,c,d counter-clockwise from outside. tile = metres per texture repeat."""
        a,b,c,d=[np.array(p,float) for p in (a,b,c,d)]
        n=np.cross(b-a,d-a); n/= (np.linalg.norm(n) or 1)
        if uv is None:
            t=tile or 1.0; w=np.linalg.norm(b-a)/t; h=np.linalg.norm(d-a)/t
            uv=[(0,h),(w,h),(w,0),(0,0)]
        s.add(mat,[a,b,c,d],[n]*4,uv,[0,1,2,0,2,3],[(0,0),(1,0),(1,1),(0,1)],(np.linalg.norm(b-a),np.linalg.norm(d-a)))
    def tri(s, mat, a,b,c, tile=1.0):
        a,b,c=[np.array(p,float) for p in (a,b,c)]
        n=np.cross(b-a,c-a); n/=(np.linalg.norm(n) or 1); w=np.linalg.norm(b-a)/tile
        s.add(mat,[a,b,c],[n]*3,[(0,1),(w,1),(w/2,0)],[0,1,2],[(0,0),(1,0),(.5,1)],(np.linalg.norm(b-a),np.linalg.norm((c-(a+b)/2))))
    def box(s, mat, x0,x1,y0,y1,z0,z1, tile=2.0, top=None, faces='nsewt', bottom=False):
        p=lambda x,y,z:(x,y,z)
        if 's' in faces: s.quad(mat,p(x0,y0,z0),p(x1,y0,z0),p(x1,y0,z1),p(x0,y0,z1),tile=tile)
        if 'n' in faces: s.quad(mat,p(x1,y1,z0),p(x0,y1,z0),p(x0,y1,z1),p(x1,y1,z1),tile=tile)
        if 'e' in faces: s.quad(mat,p(x1,y0,z0),p(x1,y1,z0),p(x1,y1,z1),p(x1,y0,z1),tile=tile)
        if 'w' in faces: s.quad(mat,p(x0,y1,z0),p(x0,y0,z0),p(x0,y0,z1),p(x0,y1,z1),tile=tile)
        if 't' in faces: s.quad(top or mat,p(x0,y0,z1),p(x1,y0,z1),p(x1,y1,z1),p(x0,y1,z1),tile=tile)
        if bottom: s.quad(mat,p(x0,y1,z0),p(x1,y1,z0),p(x1,y0,z0),p(x0,y0,z0),tile=tile)
    def beam(s, mat, a, b, w, h=None, tile=1.0):
        """Rectangular bar from a to b."""
        a=np.array(a,float); b=np.array(b,float); d=b-a; L=np.linalg.norm(d)
        if L<1e-6: return
        d/=L; up=np.array([0,0,1.]) if abs(d[2])<.95 else np.array([1.,0,0])
        r=np.cross(d,up); r/=np.linalg.norm(r); u=np.cross(r,d); h=h or w
        c=[(-1,-1),(1,-1),(1,1),(-1,1)]
        A=[a+r*w/2*i+u*h/2*j for i,j in c]; B=[b+r*w/2*i+u*h/2*j for i,j in c]
        for i in range(4):
            j=(i+1)%4; s.quad(mat,A[j],A[i],B[i],B[j],tile=tile)
        s.quad(mat,A[0],A[1],A[2],A[3],tile=tile); s.quad(mat,B[3],B[2],B[1],B[0],tile=tile)
    def cyl(s, mat, a, b, r0, r1=None, seg=12, caps=True, tile=1.0):
        a=np.array(a,float); b=np.array(b,float); r1=r0 if r1 is None else r1
        d=b-a; L=np.linalg.norm(d); d/=L
        up=np.array([0,0,1.]) if abs(d[2])<.95 else np.array([1.,0,0])
        x=np.cross(up,d); x/=np.linalg.norm(x); y=np.cross(d,x)
        th=np.linspace(0,2*math.pi,seg+1); dirs=np.outer(np.cos(th),x)+np.outer(np.sin(th),y)
        V=np.concatenate([a+dirs*r0,b+dirs*r1]); N=np.concatenate([dirs,dirs])
        w=2*math.pi*max(r0,r1)/tile
        U=np.concatenate([np.stack([th/(2*math.pi)*w,np.full(seg+1,L/tile)],1),np.stack([th/(2*math.pi)*w,np.zeros(seg+1)],1)])
        I=[]; k=seg+1
        for i in range(seg): I+=[i,i+1,k+i+1,i,k+i+1,k+i]
        sj=np.linspace(0,1,k); s.add(mat,V,N,U,I,np.concatenate([np.stack([sj,0*sj],1),np.stack([sj,0*sj+1],1)]),(2*math.pi*max(r0,r1),L))
        if caps:
            for c,r,sg in((a,r0,-1),(b,r1,1)):
                if r<1e-3: continue
                V=np.concatenate([[c],c+dirs*r]); N=np.tile(d*sg,(seg+2,1)); U=np.concatenate([[(.5,.5)],np.stack([.5+np.cos(th)/2,.5+np.sin(th)/2],1)])
                I=[]
                for i in range(seg): I+= [0,1+i,2+i] if sg>0 else [0,2+i,1+i]
                s.add(mat,V,N,U,I,U,(2*r,2*r))
    def ball(s, mat, c, r, seg=16, rings=10, jitter=0, rng=None, uvs=1.0, bottom=-90):
        c=np.array(c,float); r=np.array(r if np.ndim(r) else (r,r,r),float)
        ph=np.radians(np.linspace(bottom,90,rings+1)); th=np.linspace(0,2*math.pi,seg+1)
        P,T=np.meshgrid(ph,th,indexing='ij'); N=np.stack([np.cos(P)*np.cos(T),np.cos(P)*np.sin(T),np.sin(P)],-1)
        k=np.ones(P.shape)
        if jitter:
            k+= jitter*(rng.random(P.shape)-.5)*2; k[:,-1]=k[:,0]; k[0]=k[0,0]; k[-1]=k[-1,0]
        V=c+N*r*k[...,None]; U=np.stack([T/(2*math.pi)*uvs*2,(1-(P+math.pi/2)/math.pi)*uvs],-1); I=[]; w=seg+1
        for i in range(rings):
            for j in range(seg):
                q=i*w+j; I+=[q,q+1,q+w+1,q,q+w+1,q+w]
        s.add(mat,V.reshape(-1,3),N.reshape(-1,3),U.reshape(-1,2),I,np.stack([T/(2*math.pi),(P-ph[0])/(ph[-1]-ph[0])],-1).reshape(-1,2),(4*r.max(),3*r.max()))
    def gable(s, mat, x0,x1,y0,y1,z,h, axis='x', over=.6, wall=None, tile=1.6, t=.12, soffit=None):
        """Pitched roof with ridge along axis."""
        def P(u,v,w): return (u,v,w) if axis=='x' else (v,u,w)
        if axis=='x': a0,a1,b0,b1=x0-over,x1+over,y0-over,y1+over
        else: a0,a1,b0,b1=y0-over,y1+over,x0-over,x1+over
        m=(b0+b1)/2; zz=z-over*h/((b1-b0)/2-over+1e-6)
        q1=[P(a0,b0,zz),P(a1,b0,zz),P(a1,m,z+h),P(a0,m,z+h)]; q2=[P(a1,b1,zz),P(a0,b1,zz),P(a0,m,z+h),P(a1,m,z+h)]
        for q in (q1,q2):
            if axis=='y': q=[q[1],q[0],q[3],q[2]]
            s.tileface(mat,*q) if s.real and mat in('rooftile','maroon') else s.quad(mat,*q,tile=tile*1.9)
            lo=[(x,y,k-t) for x,y,k in q]; s.quad(soffit or 'dark',lo[1],lo[0],lo[3],lo[2],tile=1)
            for i in range(4): j=(i+1)%4; s.quad(soffit or 'white',lo[i],lo[j],q[j],q[i],tile=1)
        if wall:
            bb0,bb1=(y0,y1) if axis=='x' else (x0,x1); aa=(x0,x1) if axis=='x' else (y0,y1)
            for k,a in enumerate(aa):
                T=[P(a,bb0,z),P(a,bb1,z),P(a,m,z+h-.05)]
                if (k==0)==(axis=='x'): T=[T[1],T[0],T[2]]
                s.tri(wall,*T)
    def hip(s, mat, x0,x1,y0,y1,z,h, over=.6, ridge=.4, tile=1.6, soffit='dark'):
        x0-=over;x1+=over;y0-=over;y1+=over; cx=(x0+x1)/2; cy=(y0+y1)/2
        if x1-x0>=y1-y0: r=(x1-x0)*ridge/2; A=(cx-r,cy,z+h);B=(cx+r,cy,z+h)
        else: r=(y1-y0)*ridge/2; A=(cx,cy-r,z+h);B=(cx,cy+r,z+h)
        c=[(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)]
        if s.real and mat in('rooftile','maroon'):
            F=[(c[0],c[1],B,A),(c[2],c[3],A,B),(c[1],c[2],B,B),(c[3],c[0],A,A)] if x1-x0>=y1-y0 else [(c[1],c[2],B,A),(c[3],c[0],A,B),(c[0],c[1],A,A),(c[2],c[3],B,B)]
            for f in F: s.tileface(mat,*f)
            for p,q in ((c[0],A),(c[1],B if x1-x0>=y1-y0 else A),(c[2],B),(c[3],A if x1-x0>=y1-y0 else B),(A,B)): s.cyl(mat,(p[0],p[1],p[2]+.05),(q[0],q[1],q[2]+.05),.11,seg=8,caps=False)
        elif x1-x0>=y1-y0:
            s.quad(mat,c[0],c[1],B,A,tile=tile); s.quad(mat,c[2],c[3],A,B,tile=tile); s.tri(mat,c[1],c[2],B,tile); s.tri(mat,c[3],c[0],A,tile)
        else:
            s.quad(mat,c[1],c[2],B,A,tile=tile); s.quad(mat,c[3],c[0],A,B,tile=tile); s.tri(mat,c[0],c[1],A,tile); s.tri(mat,c[2],c[3],B,tile)
        s.quad(soffit,c[3],c[2],c[1],c[0],tile=1)
    def tris(s): return sum(sum(len(i) for i in g[3]) for g in s.g.values())//3
    def transformed(s, fn):
        o=Mesh()
        for m in s.g:
            v,n,u,i,c,z=s.flat(m); V,N=fn(v,n); o.add(m,V,N,u,i,chart=c,sizes=z)
        return o
    def place(s, x,y,z=0,yaw=0,scale=1):
        c,q=math.cos(yaw),math.sin(yaw); R=np.array([[c,-q,0],[q,c,0],[0,0,1]])
        return s.transformed(lambda v,n:(v@R.T*scale+(x,y,z), n@R.T))

def write_glb(path, mesh, mats, y_up, uv1=None, lightmaps=None):
    """mats[name] = dict(color, rough, metal, tex, nrm, mr = names in mats['_tex'], mask, alpha, emis, emis_tex, double, coat).
    uv1[name] = light-map coordinates. lightmaps[name] = picture, stored as the occlusion texture: Gazebo reads that slot as baked light."""
    buf=bytearray(); bv=[];acc=[];prims=[];mj=[];imgs=[];tex=[];cache={};ext=set()
    def view(b,target=None):
        while len(buf)%4: buf.append(0)
        o=len(buf); buf.extend(b); d={'buffer':0,'byteOffset':o,'byteLength':len(b)}
        if target: d['target']=target
        bv.append(d); return len(bv)-1
    def texture(key,im=None,fmt='png',smp=0):
        if key in cache: return cache[key]
        if im is None: im,fmt=mats['_tex'][key]
        f=io.BytesIO(); webp=y_up and fmt=='png' and im.mode=='RGBA'
        if webp: im.save(f,'WEBP',quality=88,method=5,exact=True)
        elif fmt=='jpg': im.save(f,'JPEG',quality=90,subsampling=0 if key.endswith('_n') else 2)
        else: im.save(f,'PNG',optimize=y_up)
        imgs.append({'bufferView':view(f.getvalue()),'mimeType':'image/webp' if webp else 'image/jpeg' if fmt=='jpg' else 'image/png','name':key})
        t={'sampler':smp}; 
        if webp: t['extensions']={'EXT_texture_webp':{'source':len(imgs)-1}}; ext.add('EXT_texture_webp')
        else: t['source']=len(imgs)-1
        tex.append(t); cache[key]=len(tex)-1; return cache[key]
    for name in sorted(mesh.g):
        v,n,u,i=mesh.flat(name)[:4]
        if y_up:
            v=np.stack([v[:,0],v[:,2],-v[:,1]],1); n=np.stack([n[:,0],n[:,2],-n[:,1]],1)
        v=v.astype('<f4');n=n.astype('<f4');u=u.astype('<f4')
        k=len(acc)
        acc.append({'bufferView':view(v.tobytes(),34962),'componentType':5126,'count':len(v),'type':'VEC3','min':v.min(0).tolist(),'max':v.max(0).tolist()})
        if y_up:                                  # web file: pack normals into bytes (KHR_mesh_quantization)
            q=np.zeros((len(n),4),np.int8); q[:,:3]=np.round(n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-6)*127)
            bn=view(q.tobytes(),34962); bv[bn]['byteStride']=4; acc.append({'bufferView':bn,'componentType':5120,'normalized':True,'count':len(v),'type':'VEC3'})
        else: acc.append({'bufferView':view(n.tobytes(),34962),'componentType':5126,'count':len(v),'type':'VEC3'})
        acc.append({'bufferView':view(u.tobytes(),34962),'componentType':5126,'count':len(v),'type':'VEC2'})
        A={'POSITION':k,'NORMAL':k+1,'TEXCOORD_0':k+2}
        if uv1 is not None and name in uv1:
            w=uv1[name]; A['TEXCOORD_1']=len(acc)
            if y_up: acc.append({'bufferView':view(np.round(w*65535).astype('<u2').tobytes(),34962),'componentType':5123,'normalized':True,'count':len(v),'type':'VEC2'})
            else: acc.append({'bufferView':view(w.astype('<f4').tobytes(),34962),'componentType':5126,'count':len(v),'type':'VEC2'})
        acc.append({'bufferView':view(i.astype('<u4').tobytes(),34963),'componentType':5125,'count':len(i),'type':'SCALAR'}); ix=len(acc)-1
        m=mats[name]; c=list(m.get('color',(1,1,1)))
        pbr={'baseColorFactor':c+[m.get('alpha',1)] if len(c)==3 else c,'metallicFactor':m.get('metal',0),'roughnessFactor':m.get('rough',.9)}
        if m.get('tex'): pbr['baseColorTexture']={'index':texture(m['tex'])}
        if m.get('mr') and y_up: pbr['metallicRoughnessTexture']={'index':texture(m['mr'])}; pbr['roughnessFactor']=m.get('rk',1); pbr['metallicFactor']=0
        j={'name':name,'pbrMetallicRoughness':pbr}
        if m.get('nrm'): j['normalTexture']={'index':texture(m['nrm']),'scale':m.get('nk',1)}
        if m.get('mask'): j['alphaMode']='MASK'; j['alphaCutoff']=m['mask']
        if m.get('alpha',1)<1: j['alphaMode']='BLEND'
        if m.get('alpha',1)<1 and not y_up: j['extensions']={'KHR_materials_transmission':{'transmissionFactor':1-m['alpha']}}; ext.add('KHR_materials_transmission')   # the field Gazebo reads for see-through
        if m.get('double'): j['doubleSided']=True
        if m.get('emis'): j['emissiveFactor']=list(m['emis'])
        if m.get('emis_tex'): j['emissiveTexture']={'index':texture(m['emis_tex'])}
        if m.get('coat') and y_up: j['extensions']={'KHR_materials_clearcoat':{'clearcoatFactor':m['coat'],'clearcoatRoughnessFactor':.06}}; ext.add('KHR_materials_clearcoat')
        if lightmaps and name in lightmaps: j['occlusionTexture']={'index':texture('lm_'+name,lightmaps[name],'png',1),'texCoord':1}
        mj.append(j); prims.append({'attributes':A,'indices':ix,'material':len(mj)-1})
    meshes=[{'name':mj[p['material']]['name'],'primitives':[p]} for p in prims]
    N=len(meshes)
    doc={'asset':{'version':'2.0','generator':'drone-light-show'},'scene':0,'scenes':[{'nodes':list(range(N))}],
         'nodes':[{'mesh':i,'name':meshes[i]['name']} for i in range(N)],'meshes':meshes,'materials':mj,'accessors':acc,'bufferViews':bv,'buffers':[{'byteLength':len(buf)}]}
    if y_up: ext.add('KHR_mesh_quantization'); doc['extensionsRequired']=['KHR_mesh_quantization']
    if ext: doc['extensionsUsed']=sorted(ext)
    if tex: doc.update(textures=tex,images=imgs,samplers=[{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497},{'magFilter':9729,'minFilter':9729,'wrapS':33071,'wrapT':33071}])
    while len(buf)%4: buf.append(0)
    doc['buffers'][0]['byteLength']=len(buf)
    js=json.dumps(doc,separators=(',',':')).encode(); js+=b' '*(-len(js)%4)
    with open(path,'wb') as f:
        f.write(struct.pack('<III',0x46546C67,2,28+len(js)+len(buf))); f.write(struct.pack('<II',len(js),0x4E4F534A)); f.write(js)
        f.write(struct.pack('<II',len(buf),0x004E4942)); f.write(buf)
    return 28+len(js)+len(buf)
