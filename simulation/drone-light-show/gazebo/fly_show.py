#!/usr/bin/env python3
"""Swarm controller: flies the choreographed show in Gazebo.

    python3 fly_show.py              fly the whole show
    python3 fly_show.py --loop       repeat until stopped
    python3 fly_show.py --dry-run    check the show data without Gazebo

While it runs, type a command and press Enter: p pause/resume, n next pattern, b previous, 1-8 go to a chapter, q quit.
Poses go out as one batch per tick on /world/cmh_show/set_pose_vector, LED colours on /world/cmh_show/material_color.
To drive real drones or a flight stack instead, replace the Gazebo class: it only needs send(poses) and colour(index, rgb).
"""
import argparse, array, importlib, json, math, os, select, sys, time
HERE=os.path.dirname(os.path.abspath(__file__))
class Show:
    def __init__(s,d):
        s.m=json.load(open(f'{d}/show.json')); s.n,s.k,s.hz=s.m['drones'],s.m['samples'],s.m['hz']; b=open(f'{d}/show.bin','rb').read(); c=s.n*s.k*3
        s.p=array.array('h'); s.p.frombytes(b[:c*2]); s.c=b[c*2:c*3]
        if sys.byteorder=='big': s.p.byteswap()
        assert len(s.p)==c and len(s.c)==c, 'show.bin does not match show.json'
    def at(s,t):
        """[(x,y,z, ax,ay,az)] in metres at show time t: smooth curve through the samples."""
        x=min(max(t*s.hz,0),s.k-1.001); i=int(x); f=x-i; r=[max(0,i-1),i,min(s.k-1,i+1),min(s.k-1,i+2)]; w=s.n*3; out=[]
        for d in range(s.n):
            q=[]; a=[]
            for k in range(3):
                p0,p1,p2,p3=(s.p[j*w+d*3+k]/100 for j in r); q.append(p1+.5*f*(p2-p0+f*(2*p0-5*p1+4*p2-p3+f*(3*(p1-p2)+p3-p0)))); a.append(((p2-2*p1+p0)*(1-f)+(p3-2*p2+p1)*f)*s.hz**2)
            out.append((*q,*a))
        return out
    def rgb(s,t): i=min(max(int(round(t*s.hz)),0),s.k-1)*s.n*3; return [tuple(s.c[i+d*3:i+d*3+3]) for d in range(s.n)]
def attitude(ax,ay,az,yaw=-math.pi/2):
    """Lean into the acceleration like a real multicopter. Returns quaternion w,x,y,z."""
    z=(ax,ay,az+9.81); n=math.sqrt(sum(v*v for v in z)); z=[v/n for v in z]; w=1+z[2]; q=(w,-z[1],z[0],0.); n=math.sqrt(sum(v*v for v in q)); a,b,c,_=(v/n for v in q); cy,sy=math.cos(yaw/2),math.sin(yaw/2)
    return (a*cy,b*cy+c*sy,c*cy-b*sy,a*sy)
class Gazebo:
    def __init__(s,world):
        err=None
        for t,m in(('gz.transport13','gz.msgs10'),('gz.transport14','gz.msgs11'),('gz.transport15','gz.msgs12'),('gz.transport','gz.msgs')):
            try: s.T=importlib.import_module(t); s.V=importlib.import_module(m+'.pose_v_pb2').Pose_V; s.B=importlib.import_module(m+'.boolean_pb2').Boolean; s.M=importlib.import_module(m+'.material_color_pb2').MaterialColor; break
            except ImportError as e: err=e
        else: sys.exit(f'Gazebo Python bindings not found ({err}). Run this with the Python that came with Gazebo.')
        s.node=s.T.Node(); s.srv=f'/world/{world}/set_pose_vector'; s.pub=s.node.advertise(f'/world/{world}/material_color',s.M); time.sleep(1); s.miss=0
    def send(s,poses):
        v=s.V()
        for i,(x,y,z,ax,ay,az) in enumerate(poses):
            p=v.pose.add(); p.name=f'drone_{i:03d}'; p.position.x,p.position.y,p.position.z=x,y,z; q=attitude(ax,ay,az); p.orientation.w,p.orientation.x,p.orientation.y,p.orientation.z=q
        ok,_=s.node.request(s.srv,v,s.V,s.B,1000); s.miss=0 if ok else s.miss+1
        if s.miss==5: sys.exit('Gazebo is not answering. Start the world first (./run_gazebo.sh).')
    def colour(s,i,rgb):
        m=s.M(); m.entity.name=f'drone_{i:03d}::link::led'; r,g,b=((v/255)**1.6 for v in rgb)
        for c,k in((m.ambient,0),(m.diffuse,0),(m.specular,0),(m.emissive,1)): c.r,c.g,c.b,c.a=r*k,g*k,b*k,1.
        s.pub.publish(m)
def main():
    a=argparse.ArgumentParser(); a.add_argument('--data',default=f'{HERE}/../web'); a.add_argument('--world',default='cmh_show'); a.add_argument('--rate',type=float,default=30); a.add_argument('--speed',type=float,default=1); a.add_argument('--start',type=float,default=0); a.add_argument('--loop',action='store_true'); a.add_argument('--dry-run',action='store_true'); o=a.parse_args(); s=Show(o.data); ch=s.m['chapters']; D=s.m['duration']
    print(f"{s.n} drones, {D:.0f} s: "+', '.join(f"{i+1} {c['name']}" for i,c in enumerate(ch)))
    if o.dry_run:
        lo=1e9; t0=time.time(); k=0
        for t in range(0,int(D),2):
            p=s.at(t); k+=1; s.rgb(t); [attitude(*q[3:]) for q in p]
            if 14<t<D-14: lo=min(lo,min(math.dist(p[i][:3],p[j][:3]) for i in range(s.n) for j in range(i)))
        print(f'data OK, closest pair at the checked moments {lo:.2f} m'); return
    gz=Gazebo(o.world); t=o.start; run=True; last=time.time(); seen=[None]*s.n; cur=None; tick=0
    while True:
        now=time.time(); t+=(now-last)*o.speed*run; last=now
        if t>D:
            if not o.loop: gz.send(s.at(D)); print('Landed.'); return
            t=0
        if sys.stdin.isatty() and select.select([sys.stdin],[],[],0)[0]:
            k=sys.stdin.readline().strip().lower(); i=max(j for j,c in enumerate(ch) if t>=c['t'])
            if k=='q': return
            elif k=='p': run=not run; print('running' if run else 'holding position')
            elif k in('n','b'): t=ch[min(len(ch)-1,max(0,i+(1 if k=='n' else -1)))]['t']
            elif k.isdigit() and 1<=int(k)<=len(ch): t=ch[int(k)-1].get('full',ch[int(k)-1]['t'])
        nm=[c['name'] for c in ch if t>=c['t']][-1]
        if nm!=cur: cur=nm; print(f'{t:6.1f} s  {nm}',flush=True)
        gz.send(s.at(t)); c=s.rgb(t)
        for i in range(tick%5,s.n,5):                       # a fifth of the LEDs each tick keeps message traffic low
            if seen[i] is None or max(abs(x-y) for x,y in zip(c[i],seen[i]))>6: gz.colour(i,c[i]); seen[i]=c[i]
        tick+=1; time.sleep(max(0,1/o.rate-(time.time()-now)))
if __name__=='__main__':
    try: main()
    except KeyboardInterrupt: pass
