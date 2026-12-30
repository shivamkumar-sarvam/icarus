#!/usr/bin/env python3
"""Can the swarm always get home? Plans a landing from every shape at many moments and sizes. No Gazebo needed; about a minute."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace as NS
import numpy as np, coordinator as K
def one(shape):
    bad = []; gaps = []; n = 0
    for scale, rate in ((1., 1.), (1.06, .6), (1.12, .6), (1.12, .25), (1.25, .25)):
        c = K.Coordinator(lambda f: NS(script=lambda *a: None, cmd=lambda x: None), lambda *a, **k: None); N = K.N
        c.tel = NS(t=0., flying=np.zeros(N, bool), battery=np.ones(N), pos=K.PAD.copy(), ref=K.PAD.copy())
        
        ok = [p for big in (1, 1.1, 1.2, 1.35, 1.5) for sp in (20, 30, 45, 70, None) for p in [c.plan_formation(shape, size_m=K.SHAPES[shape][1]*big, spin_period_s=sp)['plan']] if c.check_plan(p)['ok'] and c.check_plan(p, scale, rate)['ok']]
        if not ok: continue                                                      # the safety check would not let this fly
        c.cur = c.plans[ok[0]]; c.t0 = c.tau0 = 0.; c.rate = (1., 1.); c.scale = (scale, scale); c.tel.flying[:] = True
        for dt in np.arange(1, 25, 2.4):
            c.t0, c.tau0, c.rate = c.cur.form_t, c.cur.form_t, (rate, rate); c.tel.t = c.cur.form_t+dt/rate; p = c.plan_land()['plan']; r = c.check_plan(p, need_gap=K.MIN_GAP+.05); n += 1; gaps.append(r['closest_gap_m'])
            if not r['ok']: bad.append((scale, round(dt, 1), r['problems']))
    return shape, n, min(gaps, default=9), sum(g < K.PLAN_GAP for g in gaps), bad
if __name__ == '__main__':
    F = 0
    with ProcessPoolExecutor(6) as ex:
        for s, n, g, m, bad in ex.map(one, K.SHAPES): F += len(bad); print(f'{s:8} {n-len(bad)}/{n} landings possible · tightest {g:.2f} m · {m} used the margin', *bad[:3])
    sys.exit(bool(F))
