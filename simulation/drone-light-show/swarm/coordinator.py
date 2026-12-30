"""The choreographer. One request -> a checked plan -> one flight script per drone -> live supervision that adapts to wind."""
import math, threading, time
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import pdist
from shapes import SHAPES, COLOURS
HZ = 10; N = 32; MIN_GAP = 2.0; PLAN_GAP = 2.3; MAX_SPEED = 5.0; MAX_UP = 2.5; MAX_DOWN = 1.5; MAX_ACC = 3.5; CRUISE = 4.5   # speeds from Icarus config/safety/v1.yaml
TAKEOFF_BATTERY = .50; HOME_BATTERY = .30; STALE_S = .5; DESCENT = 1.4; CLIMB_V = 2.3
AREA = np.array([(-32, -58, 19), (28, 24, 75)], float)                       # box the drones must stay inside
CLEAR = 33.0                                                                # lowest height once clear of the home roof
PAD = np.array([(-10.5+3*c, 11+3*r, 21.0) for r in range(4) for c in range(8)])
CENTRE = np.array([-2., -30., 47.]); STAGE_Z = 36.0; PARKED = (70, 70, 76); CLIMB = (215, 235, 255)
MODES = [dict(name='Calm', upto=7, rate=1., scale=1.), dict(name='Breezy', upto=10.5, rate=.6, scale=1.12), dict(name='Windy', upto=14, rate=.25, scale=1.25), dict(name='Too windy', upto=1e9, rate=0., scale=1.25)]
mj = lambda u: (lambda k: k*k*k*(10-15*k+6*k*k))(np.clip(u, 0, 1))
def assign(a, b, w=2.0): d = np.linalg.norm(a[:, None]-b[None], axis=2)**w; return linear_sum_assignment(d)[1]
def travel(a, b):
    d = np.linalg.norm(b-a, axis=1).max(); z = (b-a)[:, 2]; return max(3., 1.875*d/CRUISE, 1.875*max(0, z.max())/CLIMB_V, 1.875*max(0, -z.min())/DESCENT, math.sqrt(5.78*d/(MAX_ACC*.75)))
class PlanError(Exception): pass
class Plan:
    """phases: list of (duration, function u seconds -> (points, colours)). The last phase may be endless (duration None)."""
    def __init__(s, phases, info): s.phases, s.info, s.land = phases, info, info.get('land', False); s.form_t = sum(p[0] for p in phases if p[0]); s.endless = phases[-1][0] is None
    def at(s, tau):
        for d, f in s.phases:
            if d is None or tau <= d: return f(max(0, tau))
            tau -= d
        return s.phases[-1][1](s.phases[-1][0])
def profile(v0, v1, ramp): return lambda t: v0+(v1-v0)*float(mj(t/ramp))
class Coordinator:
    def __init__(s, link_factory, log):
        s.log = log; s.tel = None; s.hist = []; s.plans = {}; s.k = 0; s.lock = threading.RLock(); s.cur = None; s.mode = 0; s.mode_t = -1e9; s.sent_until = 0; s.state = 'On the roof'; s.stats = dict(gap=None, err=0, est=0, load=0); s.hold = False
        s.t0 = 0; s.tau0 = 0; s.rate = (1., 1.); s.scale = (1., 1.); s.gap_min = 99; s.home_reason = None; s.wind_set = (0., 250.); s.calm_since = None; s.home_try = -99.; s.link = link_factory(s.on_tel)
    # ---- telemetry
    def on_tel(s, t):
        s.tel = t; f = t.flying
        if f.any():
            p = t.pos[f]; e = np.linalg.norm(t.pos-t.ref, axis=1)[f]; s.stats.update(gap=float(pdist(p).min()) if f.sum() > 1 else None, err=float(e.mean()), worst=float(e.max()), est=float(np.hypot(*t.wind_est[f].mean(0))), load=float(np.sort(t.load[f])[-4:].mean()))
            if s.stats['gap']: s.gap_min = min(s.gap_min, s.stats['gap'])
            s.hist.append((t.t, s.stats['est'], s.stats['err'], float(e.max()), s.stats['load'])); s.hist = s.hist[-400:]
        else: s.stats.update(gap=None, err=0, worst=0, est=0, load=0)
    # ---- the show clock: spin and motion slow down, and the shape grows, without re-planning who goes where
    def clock(s, t):
        a, b = s.rate; x = max(0., t-s.t0); R = 3.; k = min(x/R, 1.)
        return s.tau0+a*x+(b-a)*(R*(k**6-3*k**5+2.5*k**4)+max(0., x-R))
    def size(s, t): a, b = s.scale; return a+(b-a)*float(mj((t-s.t0)/6.))
    def sample(s, t):
        p, c = s.cur.at(s.clock(t)); g = s.cur.info.get('grow')
        if g is not None: k = float(mj((s.clock(t)-g[0])/max(.1, g[1]))) if g[1] else 1.; m = s.cur.info['centre']; p = m+(p-m)*(1+(s.size(t)-1)*k)
        return p, c
    def upload(s, start, horizon=60.):
        """Send every drone its own script. All scripts share one start time."""
        n = int(horizon*HZ)+1; land = False
        if not s.cur.endless:
            left = s.cur.form_t-s.clock(start)
            if s.rate[1] > .99 and s.rate[0] > .99: n = max(3, min(n, int(math.ceil(left*HZ))+2)); land = s.cur.land and n < int(horizon*HZ)+1
        X = [s.sample(start+k/HZ) for k in range(n)]; P = np.array([x[0] for x in X]); C = np.array([x[1] for x in X])
        for i in range(N): s.link.script(i, start, HZ, P[:, i], C[:, i], land)
        s.sent_until = start+(n-1)/HZ; return P
    def led(s, t):
        if s.cur is None: return [70, 70, 76]*N
        return [int(v) for v in np.asarray(s.sample(max(t, s.t0))[1]).ravel()]
    # ---- tools
    def swarm_status(s):
        t = s.tel
        if t is None: raise PlanError('No telemetry from Gazebo yet')
        return dict(drones=N, flying=int(t.flying.sum()), state=s.state, battery_min=round(float(t.battery.min())*100), wind_estimate_mps=round(s.stats['est'], 1) if t.flying.any() else None, wind_mode=MODES[s.mode]['name'], formation=s.cur.info['name'] if s.cur else None, closest_gap_m=round(s.stats['gap'], 1) if s.stats['gap'] else None)
    def start_points(s, t):
        if s.cur and s.tel.flying.any(): return s.sample(t)[0]
        return s.on_pads()
    def on_pads(s):
        """The pad each drone is really on: a landing sends drones to the nearest pads, not back to their own."""
        a = PAD[assign(s.tel.pos, PAD)]; off = np.linalg.norm((s.tel.pos-a)[:, :2], axis=1)
        if off.max() > .8: raise PlanError(f'Drone {int(off.argmax())} is {off.max():.1f} m off its pad, too far to take off safely')
        return a
    def plan_formation(s, shape, size_m=None, height_m=None, spin_period_s=None, colours=None):
        with s.lock:
            if s.tel is None: raise PlanError('No telemetry from Gazebo yet')
            if shape not in SHAPES: raise PlanError(f'Unknown shape {shape}. Known: '+', '.join(SHAPES))
            fn, d0, axis = SHAPES[shape]; size = float(size_m or d0); m = CENTRE.copy()
            base = fn(N)*size; m[2] = float(height_m) if height_m else max(m[2], CLEAR+1.5-base[:, 2].min()); cols = [COLOURS[c] for c in (colours or ['saffron', 'white', 'green']) if c in COLOURS] or [COLOURS['white']]
            w = 0 if not spin_period_s else 2*math.pi/float(spin_period_s); flying = bool(s.tel.flying.any()); ph = []
            if shape == 'wave': turn = lambda q, u: q+np.stack([0*q[:, 0], 0*q[:, 0], 1.8*float(mj(u/4))*np.sin(q[:, 0]*.33-u*.75)], 1)
            else:
                def turn(q, u):
                    a = w*(u*u/8 if u < 4 else u-2); c, z = math.cos(a), math.sin(a); x, y, h = q.T
                    return np.stack([x*c-y*z, x*z+y*c, h], 1) if axis == 'z' else np.stack([x*c-h*z, y, x*z+h*c], 1)
            stop = 3.0 if flying and s.cur else 0.
            now = s.tel.t+(1.0 if stop else 0)
            if stop:                                                         # brake along the current path, then leave from rest
                old, old_t = s.freeze(now), now; a = old(stop)[0]; ph.append((stop, old))
            else: a = s.on_pads()
            c0 = np.array([CLIMB]*N, float)
            if not flying:
                st = a.copy(); st[:, 2] = STAGE_Z; T = travel(a, st); a0 = a
                ph.append((T, lambda u, a0=a0, st=st, T=T: (a0+(st-a0)*mj(u/T), PARKED+(c0-PARKED)*min(1, u)))); ph.append((.5, lambda u, st=st: (st, c0))); a = st
            else: c0 = np.array(old(stop)[1], float)
            best = None
            for e in (2., 1.5, 3., 1.2, 4.):                                 # try several ways of matching drones to places, keep the one with most room
                j = assign(a, m+base, e); b = (m+base)[j]; T = travel(a, b); gap = min(pdist(a+(b-a)*k).min() for k in np.linspace(0, 1, 41))
                if best is None or gap > best[0]+.05: best = (gap, j, b, T)
                if gap >= 2.4: break
            _, j, b, T = best; q = base[j]; band = np.clip(((q[:, 2]-q[:, 2].min())/max(1e-6, np.ptp(q[:, 2]))*-1+1)*len(cols), 0, len(cols)-1e-6).astype(int) if np.ptp(q[:, 2]) > 1 else (np.arange(N)*len(cols)//N)
            c1 = np.array(cols, float)[band]; tf = sum(x[0] for x in ph)
            ph.append((T, lambda u: (a+(b-a)*mj(u/T), c0+(c1-c0)*mj(u/T)))); ph.append((None, lambda u: (m+turn(q, u), c1)))
            s.k += 1; pid = f'p{s.k}'; s.plans[pid] = Plan(ph, dict(id=pid, name=shape, size=size, height=float(m[2]), spin=spin_period_s, centre=m, grow=(tf, T), at=now if stop else None, t_plan=time.time()))
            return dict(plan=pid, drones=N, scripts=N, ready_in_s=round(float(tf+T), 1))
    def freeze(s, now):
        """Current motion with its clock easing to a stop over 3 s."""
        def f(u):
            u = min(u, 3.); k = u/3; tt = now+3*(k-(k**6-3*k**5+2.5*k**4)); return s_sample(tt)
        cur, t0, tau0, rate, scale = s.cur, s.t0, s.tau0, s.rate, s.scale; snap = Coordinator.__new__(Coordinator); snap.cur, snap.t0, snap.tau0, snap.rate, snap.scale = cur, t0, tau0, rate, scale; s_sample = snap.sample
        return f
    def plan_land(s):
        with s.lock:
            if not s.tel.flying.any(): raise PlanError('The drones are already on the roof')
            now = s.tel.t+1.0; old = s.freeze(now); a, c0 = old(3.); c0 = np.array(c0, float); st = PAD.copy(); st[:, 2] = STAGE_Z; best = None; a0 = a; mid = a.mean(0)
            for wide in (1., 1.2, 1.4):                                      # if the way home is tight, spread the shape out first
                a = mid+(a0-mid)*wide
                if wide > 1 and (a[:, 2].min() < CLEAR or (a < AREA[0]).any() or (a > AREA[1]).any()): a[:, 2] += max(0., CLEAR+.2-a[:, 2].min()); a = np.clip(a, AREA[0]+.2, AREA[1]-.2)
                if wide > 1 and pdist(a).min() < PLAN_GAP: continue
                for e in (2., 1.5, 3., 1.2, 4.):
                    b = st[assign(a, st, e)]; gap = min(pdist(a+(b-a)*k).min() for k in np.linspace(0, 1, 41))
                    if best is None or gap > best[0]+.05: best = (gap, b, a)
                    if gap >= 2.4: break
                if best[0] >= PLAN_GAP+.05: break
            _, b, a = best; g = b.copy(); g[:, 2] = PAD[0, 2]; low = g.copy(); low[:, 2] += 1.2; T, T2 = travel(a, b), travel(b, low); cl = np.array([CLIMB]*N, float); off = np.array([PARKED]*N, float)
            T0 = travel(a0, a) if a is not a0 and np.abs(a-a0).max() > .01 else 0
            ph = [(3., old)]+([(T0, lambda u: (a0+(a-a0)*mj(u/T0), c0))] if T0 else [])+[(T, lambda u: (a+(b-a)*mj(u/T), c0+(cl-c0)*mj(u/T))), (1., lambda u: (b, cl)), (T2, lambda u: (b+(low-b)*mj(u/T2), cl)), (5., lambda u: (low+(g-low)*mj(u/5.), cl+(off-cl)*mj(u/4)))]
            s.k += 1; pid = f'p{s.k}'; s.plans[pid] = Plan(ph, dict(id=pid, name='landing', land=True, at=now, centre=CENTRE, grow=None, t_plan=time.time())); return dict(plan=pid, drones=N, down_in_s=round(float(sum(x[0] for x in ph)), 1))
    def check_plan(s, plan, scale=1., rate=1., need_gap=PLAN_GAP):
        """Look at the whole show, five times a second, before anything moves."""
        with s.lock:
            if plan not in s.plans: raise PlanError(f'No plan called {plan}')
            p = s.plans[plan]; T = p.form_t+(44 if p.endless else 0); keep = (s.cur, s.t0, s.tau0, s.rate, s.scale)
            try: s.cur, s.t0, s.tau0, s.rate, s.scale = p, 0., 0., (1., 1.), (scale, scale); X = np.array([s.sample(k/HZ)[0] for k in range(int(T*HZ))])
            finally: s.cur, s.t0, s.tau0, s.rate, s.scale = keep
            gap = min(pdist(x).min() for x in X[::2]); v = np.linalg.norm(np.diff(X, axis=0), axis=2)*HZ; acc = np.linalg.norm(np.diff(X, 2, axis=0), axis=2)*HZ*HZ; bad = []
            if rate < 1: k = int(p.form_t*HZ)+1; v[k:] *= rate; acc[k:] *= rate*rate               # slowed once formed
            home = (X[..., 1] > 8.5)
            if gap < need_gap: bad.append(f'closest gap {gap:.2f} m, needs {need_gap:.1f} m')
            if v.max() > MAX_SPEED: bad.append(f'top speed {v.max():.1f} m/s, limit {MAX_SPEED:.0f}')
            vz = np.diff(X[..., 2], axis=0)*HZ
            if rate < 1: vz[int(p.form_t*HZ)+1:] *= rate
            if vz.max() > MAX_UP*1.02: bad.append(f'climbs at {vz.max():.1f} m/s, limit {MAX_UP}')
            if -vz.min() > MAX_DOWN*1.02 : bad.append(f'descends at {-vz.min():.1f} m/s, limit {MAX_DOWN}')
            if acc.max() > MAX_ACC*1.25: bad.append(f'acceleration {acc.max():.1f} m/s2, limit {MAX_ACC*1.25:.1f}')
            if (X < AREA[0]).any() or (X > AREA[1]).any(): bad.append('leaves the show area')
            if (X[..., 2][~home] < CLEAR).any(): bad.append(f'below {CLEAR:.0f} m over the street')
            need = HOME_BATTERY+.05 if s.tel.flying.any() else TAKEOFF_BATTERY
            if s.tel.battery.min() < need and not p.land: bad.append(f'battery {s.tel.battery.min()*100:.0f}%, needs {need*100:.0f}%')
            p.info['ok'] = not bad; r = dict(ok=not bad, closest_gap_m=round(float(gap), 2), top_speed_mps=round(float(v.max()), 1), battery_min=round(float(s.tel.battery.min())*100))
            if bad: r['problems'] = bad
            return r
    def fly_plan(s, plan, forced=False):
        with s.lock:
            p = s.plans.get(plan)
            if p is None: raise PlanError(f'No plan called {plan}')
            if not p.info.get('ok'): raise PlanError('This plan has not passed its check')
            if not p.land and s.mode == 3: raise PlanError(f"Wind is about {s.stats['est']:.0f} m/s, too strong to start a formation")
            now = s.tel.t; at = p.info['at']
            if at is not None and now > at-.15: raise PlanError('The plan is out of date, plan it again')
            s.cur, s.t0, s.tau0 = p, at if at is not None else now+.6, 0.; r = 1. if p.land else MODES[s.mode]['rate']; k = 1. if p.land else MODES[s.mode]['scale']
            s.rate = (1., 1.); s.scale = (k, k); s.hold = False; s.pending_rate = r; s.gap_min = 99; s.upload(s.t0, max(60., p.form_t+20) if p.endless else p.form_t+2); s.state = 'Coming home' if p.land else f"Forming the {p.info['name']}"; s.plans = {plan: p}
            return dict(started=True, scripts_sent=N)
    def retime(s, rate=None, scale=None):
        """Change pace or size smoothly from half a second from now."""
        if not s.cur or s.cur.land or not s.tel.flying.any(): return
        t = s.tel.t+.5; tau, sz = s.clock(t), s.size(t); x = t-s.t0; a, b = s.rate; k = min(max(x, 0)/3., 1.); r_now = a+(b-a)*float(mj(k)); s.t0, s.tau0 = t, tau; s.rate = (r_now, s.rate[1] if rate is None else rate); s.scale = (sz, s.scale[1] if scale is None else scale); s.upload(t)
    def hold_position(s):
        """Straight from the stop button to every drone. No AI involved."""
        with s.lock:
            if not s.cur or not s.tel.flying.any(): return dict(holding=False, note='The drones are on the roof')
            if s.cur.land and s.clock(s.tel.t) > s.cur.form_t-10: return dict(holding=False, note='Already in the last metres of landing')
            t = s.tel.t+.15; tau, sz = s.clock(t), s.size(t); a, b = s.rate; r = a+(b-a)*float(mj(min(max(t-s.t0, 0)/3., 1.))); s.t0, s.tau0, s.rate, s.scale = t, tau, (r, 0.), (sz, sz); s.upload(t); s.hold = True; s.state = 'Holding position'; return dict(holding=True)
    def resume(s):
        with s.lock:
            if not s.hold: return dict(resumed=False, note='Not on hold')
            s.hold = False
            if s.cur.land: s.t0, s.tau0, s.rate = s.tel.t+.5, s.clock(s.tel.t+.5), (0., 1.); s.upload(s.t0, 90.); s.state = 'Coming home'
            else: s.retime(rate=MODES[s.mode]['rate']); s.state = s.cur.info['name'].capitalize()
            return dict(resumed=True)
    def set_wind(s, speed_mps, from_deg=None, turbulence=.15): from_deg = s.wind_set[1] if from_deg is None else from_deg; s.wind_set = (float(speed_mps), float(from_deg)); s.link.cmd(f'wind {float(speed_mps)} {float(from_deg)} {float(turbulence)}'); return dict(wind_mps=float(speed_mps), from_deg=float(from_deg))
    def gust(s, extra_mps=6, seconds=5): s.link.cmd(f'gust {float(extra_mps)} {float(seconds)}'); return dict(gust_mps=float(extra_mps))
    def set_adaptation(s, on): s.link.cmd(f'adapt {int(bool(on))}'); return dict(adaptation=bool(on))
    # ---- twice a second: compare what the drones report with what was planned
    def supervise(s):
        with s.lock:
            t = s.tel
            if t is None or s.cur is None: return
            if not t.flying.any():
                if s.cur.land and t.t > s.t0+s.cur.form_t and not s.hold: s.state = 'On the roof'; s.log('sys', f'All {N} drones are back on the roof. Closest gap while landing {s.gap_min:.1f} m.'); s.cur = None; s.mode = 0
                return
            tau = s.clock(t.t)
            if not s.cur.land and not s.hold and s.state.startswith('Forming') and tau > s.cur.form_t+.3 and s.stats['err'] < 1:
                i = s.cur.info; e = np.linalg.norm(t.pos-t.ref, axis=1); s.state = i['name'].capitalize(); s.log('receipt', f"{int((e < 1.0).sum())} of {N} in place · closest gap on the way {s.gap_min:.1f} m · average position error {s.stats['err']*100:.0f} cm")
                if s.rate[1] != MODES[s.mode]['rate']: s.retime(rate=MODES[s.mode]['rate'])
            if s.cur.endless and s.sent_until-t.t < 25 : s.upload_more(t.t+.5)
            elif s.cur.land and not s.hold and s.rate[0] < 1 and t.t > s.t0+4: s.tau0 = s.clock(t.t+.5); s.t0 = t.t+.5; s.rate = (1., 1.); s.upload(s.t0, s.cur.form_t+2)
            if s.cur.land or s.hold: return
            h = [x for x in s.hist if x[0] > t.t-3]
            if len(h) < 40: return
            est = float(np.mean([x[1] for x in h])); err = float(np.mean([x[2] for x in h])); load = float(np.mean([x[4] for x in h])); m = next(i for i, x in enumerate(MODES) if est < x['upto'])
            if load > .93 or err > 2.: m = 3
            if t.battery.min() < HOME_BATTERY: s.go_home(f'battery is down to {t.battery.min()*100:.0f}%'); return
            if m > s.mode: s.set_mode(m, est, err)
            elif m < s.mode and t.t-s.mode_t > 8 and est < MODES[m]['upto']-.8:
                s.set_mode(m, est, err)
    def upload_more(s, t): tau, sz = s.clock(t), s.size(t); a, b = s.rate; r = a+(b-a)*float(mj(min(max(t-s.t0, 0)/3., 1.))); s.t0, s.tau0, s.rate, s.scale = t, tau, (r, b), (sz, s.scale[1]); s.upload(t)
    def set_mode(s, m, est, err):
        up = m > s.mode; s.mode = m; s.mode_t = s.tel.t; x = MODES[m]
        if m == 3: s.go_home(f'the drones measure {est:.0f} m/s of wind' if est >= MODES[2]['upto'] else f'the drones are struggling to hold position ({err:.1f} m off)'); return
        k = next((k for k in (x['scale'], (1+x['scale'])/2, 1.) if s.check_plan(s.cur.info['id'], k, x['rate'])['ok']), 1.)                 # grow only as far as the safety check allows
        formed = not s.state.startswith('Forming'); s.retime(rate=x['rate'] if formed else None, scale=k)
        what = f"{'Spreading the shape to %.0f%% and slowing it' % (k*100) if k > 1.01 else 'Slowing the show'} to {x['rate']*100:.0f}% speed." if m else 'Back to full speed and normal size.'
        s.log('adapt', f'Drones measure {est:.1f} m/s of wind. {what}')
    def go_home(s, why):
        first = t_ - s.home_try > 5 if (t_ := s.tel.t) else True; s.home_try = t_                   # retries twice a second; say so once
        if first: s.log('adapt', f'Bringing the swarm home: {why}.')
        try:
            p = s.plan_land()['plan']; c = s.check_plan(p, need_gap=MIN_GAP+.05)             # must come home: give up the planning margin, never the 2 m rule
            if not c['ok']: raise PlanError('; '.join(c['problems']))
            s.fly_plan(p)
        except PlanError as e:
            if first: s.log('error', f'Could not start the landing yet ({e}). Still trying.')
            s.mode = 2
