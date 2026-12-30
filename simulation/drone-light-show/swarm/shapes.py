"""Formations as points around their own centre: X along the road, Y away from the audience, Z up."""
import numpy as np
from math import pi, sin, cos
from scipy.spatial.distance import pdist
def _along(poly, n, closed=True):
    p = np.array(list(poly)+([poly[0]] if closed else []), float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    def pick(o): s = np.linspace(0, d[-1], n, endpoint=not closed)+o; return np.stack([np.interp(s % d[-1] if closed else s, d, p[:, k]) for k in range(3)], 1)
    return max((pick(o*d[-1]/n/24) for o in range(24 if closed else 1)), key=lambda q: pdist(q).min())      # slide the points along the outline to the roomiest fit
def cube(n):
    h = [-.5, -1/6, 1/6, .5]; return np.array([(x, y, z) for x in h for y in h for z in h if sum(abs(abs(v)-.5) < 1e-6 for v in (x, y, z)) >= 2])       # 8 corners + 2 on each of 12 edges = 32
def sphere(n): i = np.arange(n)+.5; z = 1-2*i/n; a = pi*(1+5**.5)*i; r = np.sqrt(1-z*z); return np.stack([r*np.cos(a), r*np.sin(a), z], 1)*.5
def pyramid(n):
    b = [(-.5, -.5, -.4), (.5, -.5, -.4), (.5, .5, -.4), (-.5, .5, -.4)]; top = (0, 0, .45); e = _along(b, 16); up = [np.array(c)+(np.array(top)-c)*k for c in b for k in (.25, .5, .75)]
    return np.array([*e, *up, top, (0, 0, -.4), (-.2, 0, -.4), (.2, 0, -.4)])
def heart(n): a = np.linspace(0, 2*pi, 400, endpoint=False); return _along([(16*sin(t)**3/33, 0, (13*cos(t)-5*cos(2*t)-2*cos(3*t)-cos(4*t)+2.5)/33) for t in a], n)
def star(n):
    v = [np.array(((.55 if k % 2 == 0 else .235)*sin(k*pi/5), 0, (.55 if k % 2 == 0 else .235)*cos(k*pi/5))) for k in range(10)]
    return np.array([v[k]+(v[(k+1) % 10]-v[k])*f for k in range(10) for f in (0, 1/3, 2/3)]+[(-.08, 0, 0), (.08, 0, 0)])
def chakra(n): return np.array([(.55*cos(2*pi*k/20), 0, .55*sin(2*pi*k/20)) for k in range(20)]+[(.25*cos(2*pi*k/8+.2), 0, .25*sin(2*pi*k/8+.2)) for k in range(8)]+[(.4*cos(2*pi*k/4+pi/4), 0, .4*sin(2*pi*k/4+pi/4)) for k in range(4)])
def helix(n): return np.array([(.28*cos(a+s*pi), .28*sin(a+s*pi), -.6+1.2*k/(n//2-1)) for s in (0, 1) for k in range(n//2) for a in [k*2*pi*1.25/(n//2-1)]])
def ring(n): a = np.arange(n)*2*pi/n; return np.stack([.55*np.cos(a), .55*np.sin(a), 0*a], 1)
def grid(n): return np.array([(x/7-.5, y/7-1.5/7, 0) for x in range(8) for y in range(4)])
# name: (points, default size m, spin axis, facing audience)
SHAPES = dict(cube=(cube, 15, 'z'), sphere=(sphere, 16, 'z'), pyramid=(pyramid, 18, 'z'), heart=(heart, 33, 'z'), star=(star, 28, 'z'), chakra=(chakra, 20, 'y'), helix=(helix, 18, 'z'), ring=(ring, 27, 'z'), wave=(grid, 26, 'z'))
COLOURS = dict(saffron=(255, 120, 20), orange=(255, 120, 20), white=(235, 240, 255), green=(20, 210, 60), navy=(30, 60, 235), blue=(30, 90, 255), red=(255, 35, 30), pink=(255, 60, 150), purple=(160, 60, 255), yellow=(255, 205, 30), gold=(255, 180, 40), cyan=(30, 220, 240))
