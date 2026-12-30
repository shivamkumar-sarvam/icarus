// Ray-traced light baker: for every light-map texel, gathers sky, bounced sunlight, shop light and street lamps.
// Usage: bake scene.bin out.bin    (formats: see light.py)
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <thread>
#include <vector>
using namespace std;
struct V{float x,y,z;V(float a=0,float b=0,float c=0):x(a),y(b),z(c){}V operator+(V o)const{return{x+o.x,y+o.y,z+o.z};}V operator-(V o)const{return{x-o.x,y-o.y,z-o.z};}V operator*(float k)const{return{x*k,y*k,z*k};}V operator*(V o)const{return{x*o.x,y*o.y,z*o.z};}};
static float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}static V cross(V a,V b){return{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}static V norm(V a){float l=sqrt(dot(a,a));return l>0?a*(1/l):V(0,0,1);}
const int S=3;                                              // light sets: sunset, dusk, lamps
struct Mat{float alb[3],em[3];int32_t kind,mask;};            // kind 0 solid, 1 cut-out leaf, 2 lets light pass
struct Tri{V a,e1,e2;uint32_t i[3];int32_t m;};
struct Node{V lo,hi;int32_t l,n;};                            // n>0 leaf
struct Rng{uint64_t s;float f(){s^=s<<13;s^=s>>7;s^=s<<17;return (s>>40)*(1.f/16777216.f);}};
vector<V>P,Nn;vector<float>uv,px;vector<Mat>M;vector<Tri>T;vector<Node>B;vector<uint8_t>mask;int W,H,skyW,skyH,nl;vector<float>sky,lamps;V sund;float sunc[3];
template<class A>void rd(FILE*f,vector<A>&v,size_t n){v.resize(n);if(n&&fread(v.data(),sizeof(A),n,f)!=n){fprintf(stderr,"short read\n");exit(1);}}
int build(vector<int>&id,vector<V>&c,vector<V>&lo,vector<V>&hi,int a,int b){
  int me=B.size();B.push_back({});V l(1e9,1e9,1e9),h(-1e9,-1e9,-1e9),cl=l,ch=h;auto mn=[](V a,V b){return V(min(a.x,b.x),min(a.y,b.y),min(a.z,b.z));};auto mx=[](V a,V b){return V(max(a.x,b.x),max(a.y,b.y),max(a.z,b.z));};
  for(int i=a;i<b;i++){l=mn(l,lo[id[i]]);h=mx(h,hi[id[i]]);cl=mn(cl,c[id[i]]);ch=mx(ch,c[id[i]]);}
  int n=b-a;V d=ch-cl;int ax=d.x>d.y?(d.x>d.z?0:2):(d.y>d.z?1:2);float w=(&d.x)[ax];
  if(n<=4||w<1e-6f){B[me]={l,h,a,n};return me;}
  const int K=16;int cnt[K]={};V bl[K],bh[K];for(int k=0;k<K;k++){bl[k]=V(1e9,1e9,1e9);bh[k]=V(-1e9,-1e9,-1e9);}
  auto bin=[&](int i){return min(K-1,int(((&c[i].x)[ax]-(&cl.x)[ax])/w*K));};auto area=[](V l,V h){V d=h-l;return d.x<0?0.f:d.x*d.y+d.y*d.z+d.z*d.x;};
  for(int i=a;i<b;i++){int k=bin(id[i]);cnt[k]++;bl[k]=mn(bl[k],lo[id[i]]);bh[k]=mx(bh[k],hi[id[i]]);}
  float best=1e30;int bs=0;for(int s=1;s<K;s++){V l1(1e9,1e9,1e9),h1(-1e9,-1e9,-1e9),l2=l1,h2=h1;int n1=0,n2=0;for(int k=0;k<K;k++){if(k<s){l1=mn(l1,bl[k]);h1=mx(h1,bh[k]);n1+=cnt[k];}else{l2=mn(l2,bl[k]);h2=mx(h2,bh[k]);n2+=cnt[k];}}float q=area(l1,h1)*n1+area(l2,h2)*n2;if(n1&&n2&&q<best){best=q;bs=s;}}
  int m=partition(id.begin()+a,id.begin()+b,[&](int i){return bin(i)<bs;})-id.begin();if(m==a||m==b)m=(a+b)/2;
  build(id,c,lo,hi,a,m);int r=build(id,c,lo,hi,m,b);B[me]={l,h,r,0};return me;}
struct Hit{int t=-1;float d,u,v;bool back;};
bool leafy(const Tri&t,float u,float v){const Mat&m=M[t.m];if(m.kind==0)return true;if(m.kind==2)return false;float a=uv[t.i[0]*2]*(1-u-v)+uv[t.i[1]*2]*u+uv[t.i[2]*2]*v,b=uv[t.i[0]*2+1]*(1-u-v)+uv[t.i[1]*2+1]*u+uv[t.i[2]*2+1]*v;int x=int((a-floor(a))*256)&255,y=int((b-floor(b))*256)&255;return mask[m.mask*65536+y*256+x]>100;}
bool trace(V o,V d,float mxd,Hit&h,bool any){V inv(1/(fabs(d.x)<1e-8f?1e-8f:d.x),1/(fabs(d.y)<1e-8f?1e-8f:d.y),1/(fabs(d.z)<1e-8f?1e-8f:d.z));int st[96],sp=0,n=0;h.t=-1;h.d=mxd;
  auto box=[&](const Node&b){float a1=(b.lo.x-o.x)*inv.x,a2=(b.hi.x-o.x)*inv.x,b1=(b.lo.y-o.y)*inv.y,b2=(b.hi.y-o.y)*inv.y,c1=(b.lo.z-o.z)*inv.z,c2=(b.hi.z-o.z)*inv.z;float t0=max(max(min(a1,a2),min(b1,b2)),max(min(c1,c2),0.f)),t1=min(min(max(a1,a2),max(b1,b2)),min(max(c1,c2),h.d));return t0<=t1?t0:1e30f;};
  if(box(B[0])>1e29)return false;
  for(;;){const Node&b=B[n];if(b.n>0){for(int i=b.l;i<b.l+b.n;i++){const Tri&t=T[i];V p=cross(d,t.e2);float det=dot(t.e1,p);if(fabs(det)<1e-12f)continue;float id=1/det;V s=o-t.a;float u=dot(s,p)*id;if(u<0||u>1)continue;V q=cross(s,t.e1);float v=dot(d,q)*id;if(v<0||u+v>1)continue;float k=dot(t.e2,q)*id;if(k<=1e-4f||k>=h.d||!leafy(t,u,v))continue;h.d=k;h.t=i;h.u=u;h.v=v;h.back=det<0;if(any)return true;}
      if(!sp)break;n=st[--sp];}
    else{int l=n+1,r=b.l;float a=box(B[l]),c=box(B[r]);if(a>c){swap(a,c);swap(l,r);}if(a>1e29){if(!sp)break;n=st[--sp];}else{if(c<1e29)st[sp++]=r;n=l;}}}
  return h.t>=0;}
int main(int c,char**v){FILE*f=fopen(v[1],"rb");int32_t hd[10];if(!f||fread(hd,4,10,f)!=10)return 1;int nv=hd[0],nt=hd[1],nm=hd[2],nk=hd[3],spp=hd[8];W=hd[4];H=hd[5];skyW=hd[6];skyH=hd[7];nl=hd[9];
  vector<float>a;rd(f,a,nv*3);P.resize(nv);memcpy((void*)P.data(),a.data(),nv*12);rd(f,a,nv*3);Nn.resize(nv);memcpy((void*)Nn.data(),a.data(),nv*12);rd(f,uv,nv*2);rd(f,px,nv*2);vector<uint32_t>ix;rd(f,ix,nt*3);vector<int32_t>tm,tc;rd(f,tm,nt);rd(f,tc,nt);rd(f,M,nm);rd(f,mask,size_t(nk)*65536);rd(f,sky,skyW*skyH*6);rd(f,lamps,nl*4);float su[6];if(fread(su,4,6,f)!=6)return 1;sund=norm(V(su[0],su[1],su[2]));memcpy(sunc,su+3,12);fclose(f);
  size_t N=size_t(W)*H;vector<V>tp(N),tn(N);vector<int32_t>own(N,-1);vector<uint8_t>ok(N,0);
  // texels -> world points
  for(int t=0;t<nt;t++){uint32_t*i=&ix[t*3];float x0=px[i[0]*2],y0=px[i[0]*2+1],x1=px[i[1]*2],y1=px[i[1]*2+1],x2=px[i[2]*2],y2=px[i[2]*2+1];float A=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0);
    if(fabs(A)<1e-6f){int x=int(x0),y=int(y0);if(x<0||y<0||x>=W||y>=H)continue;size_t q=size_t(y)*W+x;if(!ok[q]){V s;V n;for(int k=0;k<3;k++){s=s+P[i[k]]*(1/3.f);n=n+Nn[i[k]];}tp[q]=s;tn[q]=norm(n);own[q]=tc[t];ok[q]=1;}continue;}
    int xa=max(0,int(floor(min({x0,x1,x2})-.5f))),xb=min(W-1,int(ceil(max({x0,x1,x2})))),ya=max(0,int(floor(min({y0,y1,y2})-.5f))),yb=min(H-1,int(ceil(max({y0,y1,y2}))));
    for(int y=ya;y<=yb;y++)for(int x=xa;x<=xb;x++){float X=x+.5f-x0,Y=y+.5f-y0,u=(X*(y2-y0)-(x2-x0)*Y)/A,w=((x1-x0)*Y-X*(y1-y0))/A;float e=2e-3f;if(u<-e||w<-e||u+w>1+e)continue;size_t q=size_t(y)*W+x;if(ok[q])continue;tp[q]=P[i[0]]*(1-u-w)+P[i[1]]*u+P[i[2]]*w;tn[q]=norm(Nn[i[0]]*(1-u-w)+Nn[i[1]]*u+Nn[i[2]]*w);own[q]=tc[t];ok[q]=1;}}
  vector<int>id(nt);vector<V>ce(nt),lo(nt),hi(nt);for(int t=0;t<nt;t++){id[t]=t;V p=P[ix[t*3]],q=P[ix[t*3+1]],r=P[ix[t*3+2]];lo[t]=V(min({p.x,q.x,r.x}),min({p.y,q.y,r.y}),min({p.z,q.z,r.z}));hi[t]=V(max({p.x,q.x,r.x}),max({p.y,q.y,r.y}),max({p.z,q.z,r.z}));ce[t]=(lo[t]+hi[t])*.5f;}
  B.reserve(nt*2);build(id,ce,lo,hi,0,nt);T.resize(nt);for(int k=0;k<nt;k++){int t=id[k];V p=P[ix[t*3]];T[k]={p,P[ix[t*3+1]]-p,P[ix[t*3+2]]-p,{ix[t*3],ix[t*3+1],ix[t*3+2]},tm[t]};}
  vector<size_t>L;for(size_t q=0;q<N;q++)if(ok[q])L.push_back(q);fprintf(stderr,"%d triangles, %zu texels\n",nt,L.size());
  vector<float>dir(N*S,0.f),cur(N*S,0.f),nxt(N*S,0.f);int K=max(1u,thread::hardware_concurrency()-2);
  auto par=[&](auto fn){atomic<size_t>at{0};vector<thread>th;for(int k=0;k<K;k++)th.emplace_back([&,k]{for(;;){size_t a=at.fetch_add(4096);if(a>=L.size())break;for(size_t j=a;j<min(a+4096,L.size());j++){Rng r{(L[j]+1)*0x9E3779B97F4A7C15ull^0x51ull};r.f();r.f();fn(L[j],r);}}});for(auto&t:th)t.join();};
  // direct light from sun and lamps
  par([&](size_t q,Rng&r){V n=tn[q],o=tp[q]+n*.015f;Hit h;float cs=dot(n,sund);if(cs>0){float s=0;for(int k=0;k<6;k++){V d=norm(sund+V(r.f()-.5f,r.f()-.5f,r.f()-.5f)*.03f);s+=!trace(o,d,1e4,h,true);}dir[q*S]=cs*s/6;}
    float lm=0;for(int k=0;k<nl;k++){V p(lamps[k*4],lamps[k*4+1],lamps[k*4+2]);V d=p-o;float d2=dot(d,d);if(d2>45*45)continue;float l=sqrt(d2);d=d*(1/l);float a=dot(n,d);if(a<=0||d.z<=0)continue;V j=p+V(r.f()-.5f,r.f()-.5f,0)*.4f-o;float jl=sqrt(dot(j,j));if(!trace(o,j*(1/jl),jl-.25f,h,true))lm+=lamps[k*4+3]*a*(d.z*.85f+.15f)/(d2+.3f);}dir[q*S+2]=lm;});
  // three channels per set
  vector<float>C(N*9,0.f),D(N*9,0.f);const float lampc[3]={1.f,.93f,.80f};
  auto pass=[&](int n){par([&](size_t q,Rng&r){r.s^=n*0x2545F4914F6CDD1Dull;for(int k=0;k<8;k++)r.f();V nn=tn[q],o=tp[q]+nn*.015f,t=norm(fabs(nn.z)<.9f?cross(nn,V(0,0,1)):cross(nn,V(1,0,0))),b=cross(nn,t);float s[9]={};int bad=0,g=max(1,int(sqrt(float(n)))),cnt=0;
      for(int iy=0;iy<g;iy++)for(int iu=0;iu<g;iu++){cnt++;float u=(iu+r.f())/g,ph=6.2831853f*(iy+r.f())/g,rr=sqrt(u);V d=t*(rr*cos(ph))+b*(rr*sin(ph))+nn*sqrt(max(0.f,1-u));Hit h;
        if(!trace(o,d,1e4,h,false)){int y=min(skyH-1,max(0,int((.5f-asin(min(1.f,max(-1.f,d.z)))/3.14159265f)*skyH))),x=int((atan2(-d.x,-d.y)/6.2831853f+.5f)*skyW)%skyW;float*p=&sky[(y*skyW+x)*6];for(int k=0;k<6;k++)s[k]+=p[k];continue;}
        const Tri&T0=T[h.t];const Mat&m=M[T0.m];if(h.back&&m.kind==0&&h.d<1.5f)bad++;float w=1-h.u-h.v,X=px[T0.i[0]*2]*w+px[T0.i[1]*2]*h.u+px[T0.i[2]*2]*h.v,Y=px[T0.i[0]*2+1]*w+px[T0.i[1]*2+1]*h.u+px[T0.i[2]*2+1]*h.v;if(X<0){for(int k=0;k<6;k++)s[k]+=m.alb[k%3]*(k<3?.45f:.05f);continue;}size_t e=size_t(min(H-1,int(Y)))*W+min(W-1,int(X));
        for(int k=0;k<9;k++)s[k]+=m.alb[k%3]*(C[e*9+k]+(k<3?dir[e*S]*sunc[k]:k>=6?dir[e*S+2]*lampc[k-6]:0));for(int k=0;k<3;k++)s[6+k]+=min(m.em[k],3.f);}
      for(int k=0;k<9;k++)D[q*9+k]=s[k]/cnt;ok[q]=bad*2>cnt?2:1;});C.swap(D);};
  pass(25);pass(25);pass(spp);
  // smooth the grain inside each chart, then spread into empty texels
  for(int it=0;it<2;it++){D=C;par([&](size_t q,Rng&){int x=q%W,y=q/W;float s[9]={},w=0;for(int j=-1-it;j<=1+it;j+=1+it)for(int i=-1-it;i<=1+it;i+=1+it){int X=x+i,Y=y+j;if(X<0||Y<0||X>=W||Y>=H)continue;size_t e=size_t(Y)*W+X;if(own[e]!=own[q]||ok[e]!=1||dot(tn[e],tn[q])<.8f)continue;float k=(i?1:2)*(j?1:2);w+=k;for(int z=0;z<9;z++)s[z]+=k*C[e*9+z];}if(w>0)for(int z=0;z<9;z++)D[q*9+z]=s[z]/w;});C.swap(D);}
  for(size_t q=0;q<N;q++)for(int k=0;k<3;k++)C[q*9+6+k]+=dir[q*S+2]*lampc[k];
  for(int it=0;it<24;it++){vector<size_t>fx;for(size_t q=0;q<N;q++){if(ok[q]==1)continue;int x=q%W,y=q/W;float s[9]={},w=0;for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){int X=x+i,Y=y+j;if(X<0||Y<0||X>=W||Y>=H)continue;size_t e=size_t(Y)*W+X;if(ok[e]!=1||(own[q]>=0&&own[e]!=own[q]))continue;w++;for(int z=0;z<9;z++)s[z]+=C[e*9+z];}if(w>0){for(int z=0;z<9;z++)C[q*9+z]=s[z]/w;fx.push_back(q);}}if(fx.empty())break;for(size_t q:fx)ok[q]=1;}
  f=fopen(v[2],"wb");fwrite(C.data(),4,N*9,f);vector<float>g(N*4,0);for(size_t q=0;q<N;q++)if(own[q]>=0){g[q*4]=tp[q].x;g[q*4+1]=tp[q].y;g[q*4+2]=tp[q].z;g[q*4+3]=tn[q].z+3;}fwrite(g.data(),4,N*4,f);fclose(f);}
