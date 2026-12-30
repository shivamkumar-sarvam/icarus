#!/usr/bin/env python3
"""Runs the swarm: coordinator + director + live page + MCP tools, all on 127.0.0.1. Start it with ./run_swarm.sh"""
import argparse, json, os, queue, re, sys, threading, time, traceback
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); WEB = os.path.join(HERE, '..', 'web')
from coordinator import Coordinator, PlanError, MODES, N, MIN_GAP
from director import Director, STOP
from link import GazeboLink
from shapes import SHAPES, COLOURS
num = lambda lo, hi, d: dict(type='number', minimum=lo, maximum=hi, description=d); obj = lambda req=(), **p: dict(type='object', properties=p, required=list(req), additionalProperties=False)
TOOLS = dict(
    swarm_status=('Are the drones ready? Positions, battery, wind they measure, closest gap.', obj()),
    plan_formation=('Work out one flight script per drone for a shape in the sky. Nothing moves yet.', obj(['shape'], shape=dict(type='string', enum=list(SHAPES)), size_m=num(8, 45, 'Width of the shape'), height_m=num(36, 65, 'Height of its centre above the street'), spin_period_s=num(8, 300, 'Seconds per turn; leave out for no spin'), colours=dict(type='array', items=dict(type='string', enum=list(COLOURS)), maxItems=6, description='Top to bottom'))),
    check_plan=('Check a plan at every moment: gaps, speed, height, area, battery. A plan that fails cannot fly.', obj(['plan'], plan=dict(type='string'))),
    fly_plan=('Send every drone its script and start. Only works after check_plan passed.', obj(['plan'], plan=dict(type='string'))),
    plan_land=('Plan the way back to the roof. Check and fly it like any plan.', obj()),
    hold_position=('Stop: every drone brakes and holds.', obj()), resume=('Carry on after hold_position.', obj()))
SIM_ONLY = dict(set_wind=('Simulator only: set the wind.', obj(['speed_mps'], speed_mps=num(0, 20, 'at 40 m height'), from_deg=num(0, 360, 'Compass direction it blows from'), turbulence=num(0, .4, 'Gustiness'))),
    gust=('Simulator only: one gust front.', obj(extra_mps=num(0, 12, 'Added speed'), seconds=num(1, 15, 'Length'))), set_adaptation=('Simulator only: let drones correct for wind, or not.', obj(['on'], on=dict(type='boolean'))))
def validate(name, a, table):
    if name not in table: raise PlanError(f'Unknown tool {name}')
    sc = table[name][1]; pr = sc['properties']
    if not isinstance(a, dict): raise PlanError('Arguments must be an object')
    for k in sc['required']:
        if k not in a: raise PlanError(f'{name} needs {k}')
    for k, v in a.items():
        if k not in pr: raise PlanError(f'{name} has no argument {k}')
        q = pr[k]; ty = q['type']
        if ty == 'number' and (isinstance(v, bool) or not isinstance(v, (int, float)) or not q['minimum'] <= v <= q['maximum']): raise PlanError(f"{k} must be between {q['minimum']} and {q['maximum']}")
        if ty == 'string' and (not isinstance(v, str) or 'enum' in q and v not in q['enum']): raise PlanError(f'{k} is not one of the allowed values')
        if ty == 'boolean' and not isinstance(v, bool): raise PlanError(f'{k} must be true or false')
        if ty == 'array' and (not isinstance(v, list) or len(v) > q['maxItems'] or any(x not in q['items']['enum'] for x in v)): raise PlanError(f'{k} has a value that is not allowed')
class Hub:
    def __init__(s): s.log = []; s.id = 0; s.lock = threading.Lock(); s.seq = threading.Condition(s.lock); s.jobs = queue.Queue(); s.busy = False
    def add(s, kind, text, **k):
        with s.lock: s.id += 1; e = dict(id=s.id, kind=kind, text=text, **k); s.log = s.log[-300:]+[e]; s.seq.notify_all()
        print(f'[{kind}] {text}'+(f"  -> {k['result']}" if 'result' in k else ''), flush=True); return e
H = Hub(); C = None
def call(name, **a):
    table = {**TOOLS, **SIM_ONLY}; shown = f"{name}({', '.join(f'{k}={json.dumps(v)}' for k, v in a.items())})"
    try: validate(name, a, table); r = getattr(C, name)(**a); ok = r.get('ok', True)
    except PlanError as e: r = dict(error=str(e)); ok = False
    except Exception: traceback.print_exc(); r = dict(error='That tool failed inside the coordinator'); ok = False
    H.add('tool', shown, result=brief(name, r), ok=bool(ok)); return r
def brief(n, r):
    if 'error' in r: return r['error']
    if n == 'swarm_status': return f"{r['flying']} of {r['drones']} flying · battery {r['battery_min']}%"+(f" · wind {r['wind_estimate_mps']} m/s" if r['wind_estimate_mps'] is not None else '')
    if n == 'plan_formation': return f"Plan {r['plan']} · {r['scripts']} flight scripts · {r['ready_in_s']:.0f} s"
    if n == 'plan_land': return f"Plan {r['plan']} · down in {r['down_in_s']:.0f} s"
    if n == 'check_plan': return ('Pass · ' if r['ok'] else 'Fail · '+'; '.join(r['problems'])+' · ')+f"closest gap {r['closest_gap_m']} m · top speed {r['top_speed_mps']} m/s"
    if n == 'fly_plan': return f"Sent {r['scripts_sent']} scripts, one shared start time"
    if n == 'set_wind': return f"Simulated wind {r['wind_mps']:g} m/s from {r['from_deg']:.0f}°"
    if n == 'gust': return f"A gust of {r['gust_mps']:g} m/s extra is on its way"
    if n == 'set_adaptation': return 'Drones correct for wind' if r['adaptation'] else 'Drones no longer correct for wind'
    if n == 'hold_position': return 'Every drone is braking' if r['holding'] else r['note']
    if n == 'resume': return 'Carrying on' if r['resumed'] else r['note']
    return ' · '.join(f'{k.replace("_", " ")} {v}' for k, v in r.items())
def worker(d):
    while True:
        t = H.jobs.get(); H.busy = True
        try: d.handle(t)
        except Exception: traceback.print_exc(); H.add('error', 'Something went wrong with that command. The drones keep their last safe script.')
        H.busy = False
def supervisor():
    last, warned = None, False
    while True:
        time.sleep(.5)
        try: C.supervise()
        except Exception: traceback.print_exc()
        t = C.tel.t if C.tel else None
        if t is not None and t == last and not warned: warned = True; H.add('error', 'No fresh data from Gazebo. It is paused or has stopped.')
        elif t != last and warned: warned = False; H.add('sys', 'Gazebo data is back.')
        last = t
def snapshot():
    t = C.tel
    if t is None: return None
    r = lambda a, d=2: [round(float(x), d) for x in a.ravel()]; s = C.stats
    return dict(t=round(t.t, 2), p=r(t.pos), q=r(t.quat, 3), f=[int(x) for x in t.flying], c=C.led(t.t), w=r(t.wind, 1), wt=C.wind_set, adapt=bool(t.adapt), gap=s['gap'] and round(s['gap'], 2), err=round(s['err'], 3), est=round(s['est'], 1), top=round(float((t.vel**2).sum(1).max()**.5), 1), load=round(s['load'], 2), lean=round(float(t.lean.mean())*57.3, 1), bat=round(float(t.battery.min())*100), state=C.state, mode=MODES[C.mode]['name'])
class Handler(SimpleHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def __init__(s, *a, **k): super().__init__(*a, directory=WEB, **k)
    def log_message(s, *a): pass
    def local(s):                                                            # only this computer, and only this page
        port = s.server.server_port; h = s.headers.get('Host', ''); o = s.headers.get('Origin'); return h in (f'127.0.0.1:{port}', f'localhost:{port}') and (o is None or o in (f'http://127.0.0.1:{port}', f'http://localhost:{port}'))
    def send_json(s, o, code=200): b = json.dumps(o).encode(); s.send_response(code); s.send_header('Content-Type', 'application/json'); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b)
    def do_GET(s):
        if not s.local(): return s.send_json(dict(error='local only'), 403)
        if s.path == '/': s.path = '/live.html'
        if s.path == '/events': return s.events()
        if s.path == '/mcp': return s.send_json(dict(error='POST only'), 405)
        return super().do_GET()
    def events(s):
        s.send_response(200); s.send_header('Content-Type', 'text/event-stream'); s.send_header('Cache-Control', 'no-store'); s.send_header('Connection', 'close'); s.end_headers(); s.close_connection = True; seen = 0; last = None
        try:
            while True:
                with H.lock: new = [e for e in H.log if e['id'] > seen]
                for e in new: s.wfile.write(f'event: log\ndata: {json.dumps(e)}\n\n'.encode()); seen = e['id']
                x = snapshot()
                if x and x['t'] != last: s.wfile.write(f'data: {json.dumps(x)}\n\n'.encode()); last = x['t']
                s.wfile.flush(); time.sleep(.05)
        except OSError: pass
    def do_POST(s):
        if not s.local() or 'application/json' not in s.headers.get('Content-Type', ''): return s.send_json(dict(error='local JSON requests only'), 403)
        n = int(s.headers.get('Content-Length', 0))
        if n > 65536: return s.send_json(dict(error='too large'), 413)
        try: a = json.loads(s.rfile.read(n) or b'{}')
        except ValueError: return s.send_json(dict(error='bad JSON'), 400)
        if s.path == '/say':
            t = str(a.get('text', '')).strip()[:400]
            if not t: return s.send_json(dict(error='empty'), 400)
            H.add('you', t)
            if re.search(STOP, t.lower()): C_stop()
            else: H.jobs.put(t)
            return s.send_json(dict(ok=True))
        if s.path == '/stop': C_stop(); return s.send_json(dict(ok=True))
        if s.path == '/sim':
            r = call(a.pop('tool', ''), **a) if a.get('tool') in SIM_ONLY else dict(error='unknown'); return s.send_json(r)
        if s.path == '/mcp': return s.mcp(a)
        s.send_json(dict(error='not found'), 404)
    def mcp(s, m):                                                           # Model Context Protocol over HTTP, plain JSON replies
        k, i = m.get('method'), m.get('id'); ok = lambda r: s.send_json(dict(jsonrpc='2.0', id=i, result=r))
        if i is None: s.send_response(202); s.send_header('Content-Length', '0'); s.end_headers(); return
        if k == 'initialize': return ok(dict(protocolVersion=m.get('params', {}).get('protocolVersion', '2025-03-26'), capabilities=dict(tools={}), serverInfo=dict(name='icarus-swarm', version='0.1')))
        if k == 'ping': return ok({})
        if k == 'tools/list': return ok(dict(tools=[dict(name=n, description=d, inputSchema=c) for n, (d, c) in TOOLS.items()]))
        if k == 'tools/call':
            p = m.get('params', {}); n = p.get('name')
            r = call(n, **(p.get('arguments') or {})) if n in TOOLS else dict(error=f'Unknown tool {n}'); return ok(dict(content=[dict(type='text', text=json.dumps(r))], isError='error' in r))
        s.send_json(dict(jsonrpc='2.0', id=i, error=dict(code=-32601, message='Method not found')))
def C_stop(): r = call('hold_position'); H.add('say', 'All drones are holding.' if r.get('holding') else r.get('note', r.get('error', '')))
if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--port', type=int, default=8780); o = a.parse_args(); C = Coordinator(GazeboLink, H.add); d = Director(call, lambda t: H.add('say', t))
    H.add('sys', f'{N} drones on the roof. Every plan keeps them at least {MIN_GAP:.0f} m apart.'); threading.Thread(target=worker, args=(d,), daemon=True).start(); threading.Thread(target=supervisor, daemon=True).start()
    print(f'Live page: http://127.0.0.1:{o.port}', flush=True); srv = ThreadingHTTPServer(('127.0.0.1', o.port), Handler); srv.daemon_threads = True
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
