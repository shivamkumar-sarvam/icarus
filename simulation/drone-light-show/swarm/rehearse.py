#!/usr/bin/env python3
"""Flies a whole demo through the same web address the page uses, and prints what happened. Needs ./run_swarm.sh running."""
import json, sys, threading, time, urllib.request as U
B = 'http://127.0.0.1:8780'; T = []; L = []
def post(p, **a): return json.load(U.urlopen(U.Request(B+p, json.dumps(a).encode(), {'Content-Type': 'application/json'}), timeout=10))
def listen():
    ev = None
    for l in U.urlopen(B+'/events'):
        l = l.decode().strip()
        if l.startswith('event:'): ev = l[7:]
        elif l.startswith('data:'):
            d = json.loads(l[6:]); (L if ev == 'log' else T).append(d)
            if ev == 'log': print(f"{T[-1]['t'] if T else 0:6.1f}  [{d['kind']}] {d['text']}"+(f"  -> {d['result']}" if 'result' in d else ''), flush=True)
            ev = None
threading.Thread(target=listen, daemon=True).start(); time.sleep(1.5)
def until(f, s):
    t = time.time()
    while time.time()-t < s:
        if T and f(T[-1]): return True
        time.sleep(.2)
    print('   !! timed out'); return False
def report(name, sec):
    a = len(T); time.sleep(sec); X = [x for x in T[a:] if any(x['f'])]
    if X: print(f"   == {name}: off position {100*sum(x['err'] for x in X)/len(X):.0f} cm avg, {100*max(x['err'] for x in X):.0f} cm peak | closest gap {min(x['gap'] for x in X):.2f} m | wind measured {X[-1]['est']} real {(X[-1]['w'][0]**2+X[-1]['w'][1]**2)**.5:.1f} | lean {X[-1]['lean']} deg | {X[-1]['mode']}", flush=True)
PART = sys.argv[1] if len(sys.argv) > 1 else 'wind'                      # wind: one cube through changing wind; home: heart, stop, then too much wind
t0, s0 = time.time(), T[-1]['t']
if PART == 'wind':
    post('/say', text='Drones se ek cube banao aur use ghumao'); until(lambda x: x['state'] == 'Cube', 60); report('calm cube', 6)
    post('/sim', tool='set_wind', speed_mps=8); report('8 m/s', 12); post('/sim', tool='gust', extra_mps=5, seconds=5); report('gust', 10)
    post('/sim', tool='set_adaptation', on=False); time.sleep(3); report('8 m/s, no correction', 5); post('/sim', tool='set_adaptation', on=True); time.sleep(3); report('correction back on', 4)
    post('/sim', tool='set_wind', speed_mps=3); report('wind drops', 13);
else:
    post('/say', text='ab ek heart banao, red'); until(lambda x: x['state'] == 'Heart', 60); report('heart', 4)
    post('/say', text='ruko'); report('stop', 4); post('/say', text='continue'); time.sleep(3)
    post('/sim', tool='set_wind', speed_mps=17); until(lambda x: x['state'] == 'Coming home', 30); post('/sim', tool='set_wind', speed_mps=10); until(lambda x: not any(x['f']), 90); time.sleep(3)
print(f"simulation speed {(T[-1]['t']-s0)/(time.time()-t0):.2f}x real time | closest gap of all {min(x['gap'] for x in T if x['gap']):.2f} m | battery {T[-1]['bat']}%")
from math import dist
if PART != 'wind': print('landed within', round(max(min(dist(T[-1]['p'][i*3:i*3+2], (-10.5+3*c, 11+3*r)) for c in range(8) for r in range(4)) for i in range(32)), 2), 'm of a pad')
