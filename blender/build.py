"""Builds the DenzyPlane 2 cockpit + exterior and exports it for X-Plane 11.
   blender -b --factory-startup -P blender/build.py -- [--fast] [--nobake]
Sizes come from DenzyPlane2.acf (Plane Maker feet)."""
import bpy, bmesh, sys, os, math, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib import *
import lib
ROOT = os.path.dirname(HERE); OUT = ROOT+'/objects'; os.makedirs(OUT, exist_ok=True)
FAST = '--fast' in sys.argv; NOBAKE = '--nobake' in sys.argv
RES = 1024 if FAST else 2048          # interior; the exterior is twice that
bpy.ops.wm.read_factory_settings(use_empty=True)
rad = math.radians
I2 = 'sim/cockpit2/'; F2 = 'sim/flightmodel2/'; HAND = 'denzy/walkaround/turn/'      # HAND: moved with the mouse on the parked plane, see plugins/DenzyTablet/src/hands.h

# ================================================================= BODY LINES
Z  = [0, .4, .7, 1.1, 1.8, 2.6, 3.5, 5, 6, 6.5, 8, 9.5, 11.6, 12]
_W = pchip(Z, [.24, .40, .56, .66, .76, 1.0, 1.2, 1.2, 1.2, 1.2, .96, .69, .30, .05])
_T = pchip(Z, [.18, .36, .47, .54, .62, .82, .98, 1.02, 1.0, .97, .72, .64, .48, .12])
def keep(old, xs, ys):
    """old curve around the canopy (z 2.25-7.75), new nose and tail"""
    f = pchip(xs[:-6]+[2.25, 2.35]+[7.75, 7.85]+xs[-6:], ys[:-6]+[old(q) for q in (2.25, 2.35, 7.75, 7.85)]+ys[-6:])
    return lambda z: old(z) if 2.25 <= z <= 7.75 else f(z)
W_ = keep(_W, [0, .10, .25, .5, .9, 1.4, 1.9, 8.6, 9.6, 10.6, 11.4, 11.85, 12], [.262, .36, .45, .55, .655, .745, .82, .83, .64, .44, .27, .13, .03])
T_ = keep(_T, [0, .10, .25, .5, .9, 1.4, 1.9, 8.6, 9.6, 10.6, 11.4, 11.85, 12], [.212, .285, .345, .42, .505, .585, .655, .68, .62, .53, .41, .27, .13])
B_ = pchip([0, .10, .25, .5, .9, 1.4, 1.9, 2.6, 3.4, 4.4, 5.4, 6.4, 7.4, 8.4, 9.4, 10.4, 11.3, 11.85, 12],
           [-.312, -.44, -.55, -.68, -.82, -.94, -1.03, -1.14, -1.24, -1.30, -1.30, -1.22, -1.06, -.86, -.65, -.44, -.24, -.10, -.02])
CZ = -.05
def EX(z): return 2/2.5 if 1.6 <= z <= 7.9 else (1-.2*z/1.6 if z < 1.6 else min(.94, .8+.05*(z-7.9)))      # round at the spinner and tail
Zf, Zr, Zbow, Zaft = 2.25, 10.0, 4.28, 6.42          # glass from Zf to Zaft, then the rear deck runs down to Zr. The bow frame is far back so its top is above the pilot's view
_YC = pchip([Zf, 2.6, 3.0, 3.4, 4.1, 4.8, 5.4, 6.0, 6.5, 7.1, 7.7],
           [.735, .98, 1.24, 1.50, 1.88, 2.06, 2.09, 1.98, 1.75, 1.30, .78])
_YD = pchip([Zaft, 6.9, 7.5, 8.2, 8.9, 9.5, Zr], [_YC(Zaft), 1.51, 1.22, .98, .80, .685, T_(Zr)])
def YC(z): return _YC(z) if z <= Zaft else _YD(z)
def sstep(t): t = min(1, max(0, t)); return t*t*(3-2*t)
def spow(v, e): return math.copysign(abs(v)**e, v)
def body(z, th, ins=0):
    """point on the body section; th -90 bottom .. 90 top (right side)"""
    a = rad(th); w = W_(z)-ins; ex = EX(z)
    top, bot = T_(z)-ins, B_(z)+ins
    s = spow(math.sin(a), ex)
    return (w*abs(math.cos(a))**ex, CZ+(top-CZ)*s if s > 0 else CZ+(CZ-bot)*s, z)
def rail(z):
    """section angle of the cockpit opening"""
    if z <= Zf or z >= Zr: return 90
    if z > Zaft: r0 = rail(Zaft); return r0+(90-r0)*sstep((z-Zaft)/(Zr-Zaft))
    u = (z-Zf)/1.05 if z < Zf+1.05 else ((7.7-z)/1.5 if z > 6.2 else 1)
    return 90-55*math.sqrt(max(0, 1-(1-u)**2))
def canopy(z, t, ins=0):
    """t 0 = right rail, 90 = top, 180 = left rail"""
    p = body(z, rail(z)); a = rad(t)
    y1 = max(YC(z), p[1]+1e-4)
    q = (max(p[0]-ins, 0)*spow(math.cos(a), .86), p[1]+(y1-ins-p[1])*max(0, math.sin(a))**.86, z)
    k = sstep((z-Zaft)/1.1)
    if k <= 0: return q
    # behind the glass the section turns into a curve that leaves the body side without a crease
    u = 1-abs(1-t/90); sg = 1 if t <= 90 else -1; lo = body(z, rail(z)-2)
    tx, ty = p[0]-lo[0], p[1]-lo[1]; L = math.hypot(tx, ty) or 1; tx, ty = tx/L, max(ty/L, 0)
    dh = y1-p[1]; g = .5*min(math.hypot(p[0], dh), dh/max(ty, 1e-3))
    bez = lambda a0, a1, a2, a3: a0*(1-u)**3+3*a1*u*(1-u)**2+3*a2*u*u*(1-u)+a3*u**3
    bx, by = bez(p[0], p[0]+g*tx, .5*p[0], 0), bez(p[1], p[1]+g*ty, y1, y1)
    return (q[0]+(sg*bx-q[0])*k, q[1]+(by-q[1])*k, z)
def stations(a, b, n): return [a+(b-a)*i/n for i in range(n+1)]
def ease(a, b, n): return [a+(b-a)*(1-math.cos(math.pi/2*i/n)) for i in range(n+1)]
axis = lambda c: (0, -.05, c[2])

# ================================================================= EXTERIOR
NTH = 32
def ring(z, ins=0):
    r = rail(z); half = [body(z, -90+(r+90)*i/NTH, ins) for i in range(NTH+1)]
    return [(-x, y, zz) for x, y, zz in half[::-1]]+half[1:]
zs = [0, .03, .07, .12, .18, .26]+stations(.35, 2.1, 14)+ease(Zf, 3.3, 12)+stations(3.5, 6.2, 12)[0:] \
     + (DECK := stations(Zaft, Zr, 34))+stations(10.2, 11.4, 7)+[11.55, 11.7, 11.8, 11.88, 11.95, 12]
grid('body', [ring(z) for z in zs], 'fuse', 'ext', outward=axis, sharp=50)
poly('nose_plate', [(0, -.07, 0)]+ring(0), [(0, i+1, i+2) for i in range(2*NTH)], 'dark', 'ext', sharp=20)
poly('tail_plate', [(0, .05, 12)]+ring(12), [(0, i+1, i+2) for i in range(2*NTH)], 'dark', 'ext', sharp=20)
def cgrid(name, za, zb, n, mat, layer, ins=0, m=28, **k):
    return grid(name, [[canopy(z, 180*j/m, ins) for j in range(m+1)] for z in stations(za, zb, n)], mat, layer, **k)
cgrid('fairing', Zaft, Zr, 34, 'fuse', 'ext', outward=lambda c: (0, .4, c[2]), sharp=50)

OPEN = rot((1.0, .62, 4.9), (0, 0, 1), [(0, 0), (1, -78)], F2+'misc/canopy_open_ratio')
def hoop(name, za, zb, mat, layer, i0, i1, m=28, **k):
    rows = []
    for z, i in ((za, i0), (zb, i0), (zb, i1), (za, i1), (za, i0)):
        rows.append([canopy(z, 180*j/m, i) for j in range(m+1)])
    return grid(name, rows, mat, layer, outward=lambda c: (0, .4, c[2]) if False else (c[0]*.985, c[1]*.985, (za+zb)/2), **k)
hoop('bow_fixed', Zbow-.045, Zbow-.005, 'frame', 'ext', -.022, .03)
hoop('bow_moving', Zbow+.005, Zbow+.05, 'frame', 'ext', -.022, .03, anim=[OPEN])
hoop('aft_moving', Zaft-.09, Zaft-.005, 'frame', 'ext', -.022, .03, anim=[OPEN])
def railstrip(name, za, zb, sgn, mat, layer, io, ii, hgt, n=22, drop=.015, **k):
    rows = []
    for z in stations(za, zb, n):
        p = body(z, rail(z)); rows.append([(sgn*(p[0]-a), p[1]+b, z) for a, b in ((-io, -.015), (-io, hgt), (ii, hgt), (ii, -drop))])
    return grid(name, rows, mat, layer, closed=True, caps=True, **k)
for s in (-1, 1):
    railstrip('sill%d' % s, Zbow+.005, Zaft-.005, s, 'frame', 'ext', .015, .035, .05, anim=[OPEN])
    railstrip('wsill%d' % s, Zf+.01, 3.355, s, 'frame', 'ext', .008, .03, .03, drop=.11); railstrip('wsilb%d' % s, 3.355, Zbow-.005, s, 'frame', 'ext', .008, .03, .03, n=12)      # inner lip closes the gap down to the glareshield
def frontstrip():       # joins the two at the very front. Its ends are cut slanted, so they stay inside the strips
    rows = []
    for t in stations(-1, 1, 12):
        q = [body(z, rail(z)+(90-rail(z))*(1-abs(t))) for z in (Zf+.012, Zf+.042)]
        rows.append([(math.copysign(p[0], t) if t else 0, p[1]+dy, p[2]) for p, dy in ((q[0], -.11), (q[0], .026), (q[1], .026), (q[1], -.11))])
    grid('wsillf', rows, 'frame', 'ext', closed=True, caps=True)
frontstrip()
# glass, outer and inner skins
for lay, ins, ref in (('gout', 0, 'outward'), ('gin', .006, 'inward')):
    kw = {ref: lambda c: (0, .4, c[2])}
    cgrid('windshield_'+lay, Zf+.002, Zbow-.03, 26, 'lens', lay, ins, sharp=60, **kw)
    cgrid('hatch_'+lay, Zbow+.03, Zaft-.03, 20, 'lens', lay, ins, sharp=60, anim=[OPEN], **kw)

# ---- airfoils
def naca(m, p, t, n=22):
    xs = [.5*(1-math.cos(math.pi*i/n)) for i in range(n+1)]
    def y(x):
        yt = 5*t*(.2969*math.sqrt(x)-.1260*x-.3516*x*x+.2843*x**3-.1036*x**4)
        yc = 0 if not m else (m/p**2*(2*p*x-x*x) if x < p else m/(1-p)**2*(1-2*p+2*p*x-x*x))
        return yc+yt, yc-yt
    return xs, y
def surf(name, secs, foil, c0, c1, mat, vertical=False, inc=0, **k):
    """loft between chord fractions c0..c1. secs = [(span x, y, z quarter chord, chord)]"""
    _, fy = foil; n = 16; rows = []
    u = [c0+(c1-c0)*.5*(1-math.cos(math.pi*i/n)) for i in range(n+1)]
    for sx, sy, sz, ch, *sq in secs:
        sq = sq[0] if sq else 1
        pts = [(x, fy(x)[0]*sq) for x in u]+[(x, fy(x)[1]*sq) for x in u[::-1]][(0 if c1 < .999 else 1):(-1 if c0 < .001 else None)]
        r = []
        for x, y in pts:
            dz, dy = (x-.25)*ch, y*ch
            ci, si = math.cos(rad(inc)), math.sin(rad(inc))
            dz, dy = dz*ci+dy*si, dy*ci-dz*si
            r.append((sx+dy, sy, sz+dz) if vertical else (sx, sy+dy, sz+dz))
        rows.append(r)
    return grid(name, rows, mat, 'ext', closed=True, caps=True, sharp=40, **k)
def lerp(a, b, t): return tuple(p+(q-p)*t for p, q in zip(a, b))
N24, N09 = naca(.02, .4, .12), naca(0, .4, .09)
def hinge(a, b, frac, inc):       # hinge line through chord fraction at two sections
    P = []
    for s in (a, b):
        d = (frac-.25)*s[3]; P.append((s[0], s[1]-d*math.sin(rad(inc)), s[2]+d*math.cos(rad(inc))))
    ax = [q-p for p, q in zip(*P)]
    if ax[0] < 0: ax = [-v for v in ax]
    L = math.sqrt(sum(v*v for v in ax)); return P[0], [v/L for v in ax]
TI = -2                  # tail tilt, same as _wing/16/_incidence in the .acf
D30 = lambda lim: [(-lim, -lim), (lim, lim)]
for s, i1, i2, ih in ((-1, 0, 2, 8), (1, 1, 3, 9)):
    R, M, T = (s*.71, -.65, 4.4, 3.0), (s*4.6922, -.3016, 4.5396, 2.1), (s*7.1822, -.0838, 4.6272, 1.3)
    root = (s*.80, -.9469, 4.403, 2.98)
    f0, f1 = lerp(R, M, 1/6), lerp(R, M, 5/6); a0, a1 = lerp(M, T, 1/6), lerp(M, T, 4/6)
    g = .006
    def cut(a, d): return (a[0]+s*d,)+tuple(a[1:])
    # glove that flares into the belly, then the plain wing
    def glove(x, ch, th):
        q = lerp(R, M, (x-.71)/3.9822); return (s*x, q[1], q[2]-.10*(ch-q[3])+0, ch, th)
    surf('wing_in%d' % s, [glove(.82, 3.50, 1.75), glove(.90, 3.36, 1.55), glove(.98, 3.23, 1.37), glove(1.07, 3.11, 1.21), glove(1.17, 3.01, 1.09), glove(1.27, 2.93, 1.02), f0], N24, 0, 1, 'wing', inc=2)
    surf('wing_flapbay%d' % s, [f0, lerp(f0, f1, .5), f1], N24, 0, .745, 'wing', inc=2)
    surf('wing_mid%d' % s, [f1, M, a0], N24, 0, 1, 'wing', inc=2)
    surf('wing_ailbay%d' % s, [a0, a1], N24, 0, .745, 'wing', inc=2)
    tip = [a1, T]+[(T[0]+s*.30*math.sin(rad(q)), T[1]+.05*(1-math.cos(rad(q))), T[2]+.34*(1-math.cos(rad(q))),
                    T[3]*(1-.50*(1-math.cos(rad(q)))), max(.10, math.cos(rad(q))**.8)) for q in (12, 24, 36, 48, 60, 70, 79, 86)]
    surf('wing_tip%d' % s, tip, N24, 0, 1, 'wing', inc=2)
    p, ax = hinge(f0, f1, .75, 2)
    surf('flap%d' % s, [cut(f0, g), cut(f1, -g)], N24, .752, 1, 'wing', inc=2,
         anim=[rot(p, ax, [(0, 0), (30, 30)], F2+'wing/flap1_deg[%d]' % i1)])
    p, ax = hinge(a0, a1, .75, 2)
    surf('aileron%d' % s, [cut(a0, g), cut(a1, -g)], N24, .752, 1, 'wing', inc=2,
         anim=[rot(p, ax, D30(30), F2+'wing/aileron1_deg[%d]' % i2), rot(p, ax, D30(30), HAND+('aileron_left' if s < 0 else 'aileron_right'))])
    HR, HT = (s*.30, 0, 10.0, 1.7), (s*3.1559, 0, 10.5036, 1.1)
    h1 = lerp(HR, HT, 1/9); hin = (s*.05, 0, 9.956, 1.75)
    surf('stab_root%d' % s, [hin, HR, h1], N09, 0, 1, 'tail', inc=TI)
    surf('stab%d' % s, [h1, HT], N09, 0, .645, 'tail', inc=TI)
    surf('stab_tip%d' % s, [HT]+[(HT[0]+s*.15*math.sin(rad(q)), HT[1], HT[2]+.20*(1-math.cos(rad(q))), HT[3]*(1-.45*(1-math.cos(rad(q)))), max(.10, math.cos(rad(q))**.8)) for q in (15, 30, 45, 58, 70, 80, 87)], N09, 0, 1, 'tail', inc=TI)
    p, ax = hinge(h1, HT, .65, TI)
    surf('elevator%d' % s, [cut(h1, g), cut(HT, -g)], N09, .652, 1, 'tail', inc=TI,
         anim=[rot(p, ax, D30(30), F2+'wing/elevator1_deg[%d]' % ih), rot(p, ax, D30(30), HAND+'elevator')])
VR, VT_ = (0, .5, 10.0, 2.0), (0, 2.9148, 10.6470, 1.0)
v1, v0 = lerp(VR, VT_, 1/8), (0, .25, 9.933, 2.1)
# dorsal fin: concave leading edge running from the canopy fairing up into the fin
surf('dorsal', [(0, y, le+.25*(10.25-le), 10.25-le, .16/(.09*(10.25-le))*k) for y, le, k in
     ((.55, 7.70, .9), (.82, 7.85, .9), (.96, 8.15, .9), (1.02, 8.45, .9), (1.09, 8.76, .92), (1.18, 9.05, .95), (1.30, 9.32, .98), (1.45, 9.57, 1), (1.62, 9.79, 1), (1.80, 9.972, .98))], N09, 0, 1, 'tail', vertical=True)
surf('fin_root', [v0, VR, v1], N09, 0, 1, 'tail', vertical=True)
cap = [VT_]+[(0, 2.9148+.13*math.sin(rad(q)), 10.647+.22*(1-math.cos(rad(q))), 1-.5*(1-math.cos(rad(q))), max(.10, math.cos(rad(q))**.8)) for q in (15, 30, 45, 58, 70, 80, 87)]
surf('fin', [v1, VT_], N09, 0, .645, 'tail', vertical=True)
surf('fin_cap', cap, N09, 0, 1, 'tail', vertical=True)
ha = [(0, a[1], a[2]+.40*a[3]) for a in (v1, VT_)]
ax = [q-p for p, q in zip(*ha)]; L = math.hypot(*ax); ax = [v/L for v in ax]
surf('rudder', [(0, v1[1]+.006)+v1[2:], (0, VT_[1]-.006)+VT_[2:]], N09, .652, 1, 'tail', vertical=True,
     anim=[rot(ha[0], ax, D30(30), F2+'wing/rudder1_deg[10]'), rot(ha[0], ax, D30(30), HAND+'rudder')])

# ---- propeller, spinner, cowl details
PROP_R = 1.35            # same as _wing/0/_semilen_SEG in the .acf
PIV = (0, -.05, -.4); SPIN = rot(PIV, (0, 0, 1), [(0, 0), (360, 360)], F2+'engines/prop_rotation_angle_deg[0]'); TURN = rot(PIV, (0, 0, 1), [(0, 0), (360, 360)], HAND+'prop')
lathe('spin_plate', (0, -.05, -.008), (0, 0, -1), [(0, .20), (0, .262), (.03, .264), (.036, .258)], 'metal', 'ext', n=40, anim=[SPIN, TURN], sharp=40)
lathe('spinner', (0, -.05, -.04), (0, 0, -1),
      [(0, .256)]+[(.80*t, .256*(1-t**1.9)**.80) for t in (.06, .13, .2, .28, .36, .45, .54, .63, .71, .79, .86, .92, .96, .985)]+[(.80, 0)],
      'chrome', 'ext', n=40, anim=[SPIN, TURN], sharp=60)
_, clark = naca(.035, .4, .12)
for b in range(3):
    rows = []
    for r, c, tw, th in ((.18, .13, 62, 2.6), (.30, .21, 60, 1.6), (.5, .30, 49, 1.15), (.75, .34, 38, 1), (1.0, .33, 31, .9),
                         (1.25, .28, 26, .8), (1.42, .20, 23, .75), (1.49, .10, 22, .7)):
        r, c = r*PROP_R/1.5, c*1.15
        n = 10; u = [.5*(1-math.cos(math.pi*i/n)) for i in range(n+1)]
        pts = [(x, clark(x)[0]*th) for x in u]+[(x, clark(x)[1]*th) for x in u[::-1]][1:-1]
        row = []
        for x, y in pts:
            # clockwise from the cockpit: at 12 o'clock the blade moves to +x, camber forward
            a, t = (.35-x)*c, y*c; ct, st = math.cos(rad(tw)), math.sin(rad(tw))
            px, pz = a*ct-t*st, -.4-(a*st+t*ct); q = rad(120*b)
            row.append((px*math.cos(q)+r*math.sin(q), -.05+r*math.cos(q)-px*math.sin(q), pz))
        rows.append(row)
    grid('blade%d' % b, rows, 'prop', 'ext', closed=True, caps=True, sharp=50,
         anim=[hide(1, 1, F2+'engines/prop_is_disc[0]'), SPIN, TURN])
def inlet(name, zc, tc, dz, dt, s, lip=.016, mat='black', lipmat='fuse', n=36, e=.8):
    """dark opening lying on the body skin with a raised lip"""
    P = []
    for i in range(n):
        a = 2*math.pi*i/n; p = body(zc+dz*spow(math.sin(a), e), tc+dt*spow(math.cos(a), e), -.004); P.append((s*p[0], p[1], p[2]))
    c = body(zc, tc, -.004); rows = [[tuple(cc+(q-cc)*k for cc, q in zip((s*c[0], c[1], c[2]), p)) for p in P] for k in (.02, .5, 1)]
    for r, k in zip(rows[:2], (.02, .5)):      # keep the inner rings on the skin too
        for i in range(n):
            a = 2*math.pi*i/n; p = body(zc+k*dz*spow(math.sin(a), e), tc+k*dt*spow(math.cos(a), e), -.004); r[i] = (s*p[0], p[1], p[2])
    grid(name, rows, mat, 'ext', closed=True, outward=axis)
    tube(name+'_lip', P+P[:2], lip, lipmat, 'ext', n=10, sharp=60)
for s in (-1, 1):
    inlet('intake%d' % s, .20, 2, .115, 26, s)
    inlet('gill%d' % s, 1.62, -20, .16, 5, s, lip=.009)
    tube('exhaust%d' % s, [(s*.40, -.62, 1.45), (s*.42, -.90, 1.62), (s*.43, -1.02, 1.80), (s*.43, -1.07, 2.02)], .048, 'exhaust', 'ext', n=16)
inlet('chin', .36, -88, .13, 26, 1, lip=.014)
tube('pitot', [(-5.6, -.24, 4.6), (-5.6, -.40, 4.55), (-5.6, -.42, 4.45), (-5.6, -.42, 4.1)], .014, 'metal', 'ext', n=8)
surf('antenna', [(0, -1.05-.42*t, 7.15+.26*t, .30-.17*t, 1.3) for t in (0, .5, 1)], N09, 0, 1, 'tail', vertical=True)
# ---- landing gear (drawn as it stands loaded). X-Plane hangs an unloaded wheel lower by the static deflection
#      and counts tire_vertical_deflection from there, so the legs do the same
with open(ROOT+'/DenzyPlane2.acf') as f_: SAG = {int(l.split('/')[1]): float(l.split()[2]) for l in f_ if l.startswith('P _gear/') and '/_stat_def ' in l}
def gear(i, x, y, z, lon, r, w, retr_axis, retr, leg=.5):
    o1 = leg-.26 if i == 0 else leg-.40            # end of the outer tube
    G = 'gear/%s['+str(i)+']'; piv = (x, y, z)
    d = (0, -math.cos(rad(lon)), -math.sin(rad(lon)))
    at = lambda t, ox=0, oz=0: (x+ox, y+d[1]*t, z+d[2]*t+oz)
    A = [rot(piv, retr_axis, [(0, retr), (.2, retr), (.85, 0), (1, 0)], F2+G % 'deploy_ratio')]      # doors open first and close last
    if i == 0: A.append(rot(piv, (0, d[1], d[2]), D30(45), F2+G % 'tire_steer_actual_deg'))
    cyl('oleo%d' % i, at(-.08), at(o1), .038 if i == 0 else .044, 'white', 'ext', anim=A)
    sag = SAG[i]; dfl = F2+G % 'tire_vertical_deflection_mtr'; up = lambda v: (0, v, v*math.tan(rad(lon)))      # along the leg
    C = A+[trans([(0, (0, 0, 0)), (.2, (0, 0, 0)), (.85, up(-sag)), (1, up(-sag))], F2+G % 'deploy_ratio'), trans([(0, (0, 0, 0)), (.1, up(.1/FT))], dfl)]
    cyl('piston%d' % i, at(o1-.34), at(leg-.16 if i == 0 else leg-.03), .024 if i == 0 else .028, 'metal', 'ext', anim=C)
    hw = w/2+.035; ax = at(leg)
    # scissor link behind the leg: two equal arms, hinged on the tube and on the axle end, folding as the leg moves
    t0, t1 = (leg-.34, leg-.16) if i == 0 else (o1+.02, leg-.08); s0 = (t1-t0); k_ = 1/math.cos(rad(lon)); arm = (s0+sag*k_)/2*1.03
    fold = lambda v: math.degrees(math.acos(min(1, (s0+(sag-v/FT)*k_)/2/arm)))      # v = deflection in metres
    fs_ = 1 if i == 0 else -1          # behind the nose leg, in front of the main ones: the wing is thicker there
    U, D_ = at(t0, 0, .035*fs_), at(t1, 0, .035*fs_); w_ = math.sqrt(arm**2-(s0/2)**2); E_ = tuple((p+q)/2+fs_*w_*n_ for p, q, n_ in zip(U, D_, (0, d[2], -d[1])))
    f0_ = fold(sag*FT); vs = [sag*FT*k/5 for k in range(9)]; vs = [v for v in vs if s0+(sag-v/FT)*k_ > .04]
    for q, (p_, sg, base) in enumerate(((U, -1, A), (D_, 1, C))):
        an = base+[rot(p_, (1, 0, 0), [(v, fs_*sg*(fold(v)-f0_)) for v in vs], dfl)]
        for h_ in (-.018, .018): cyl('link%d%d%d' % (i, q, h_ > 0), (x+h_, p_[1], p_[2]), (x+h_, E_[1], E_[2]), .008, 'metal', 'ext', n=8, anim=an)
        cyl('linkpin%d%d' % (i, q), (x-.03, p_[1], p_[2]), (x+.03, p_[1], p_[2]), .010, 'metal', 'ext', n=8, anim=base)
    if i == 0:
        box('forkT', at(leg-.17), (2*hw+.03, .035, .06), 'white', 'ext', anim=C, bevel=.01)
        for s in (-1, 1): cyl('fork%d' % s, at(leg-.17, s*hw), at(leg, s*hw), .017, 'white', 'ext', anim=C)
        cyl('axle0', (x-hw, ax[1], ax[2]), (x+hw, ax[1], ax[2]), .013, 'metal', 'ext', anim=C)
    else:
        s = -1 if x < 0 else 1; ox = s*.10
        cyl('axle%d' % i, (x, ax[1], ax[2]), (x+ox*1.2, ax[1], ax[2]), .02, 'metal', 'ext', anim=C)
    cx = x if i == 0 else x+(-1 if x < 0 else 1)*(w/2+.03)
    H = C+[rot((cx, ax[1], ax[2]), (1, 0, 0), [(0, 0), (360, -360)], F2+G % 'tire_rotation_angle_deg')]
    # tyre: beads, bulging side walls with a rib, round shoulders, three tread grooves
    c = (cx, ax[1], ax[2]); rr = .56*r; half = [(.36, rr-.006), (.43, rr+.004), (.485, rr+.030), (.50, rr+.052), (.515, rr+.058), (.50, rr+.066), (.485, r-.045), (.44, r-.024), (.37, r-.010)]
    tread = [(.27, r-.003), (.265, r-.013), (.215, r-.012), (.21, r-.001), (.06, r), (.055, r-.010)]
    prof = half+tread; prof = [(-t*w, q) for t, q in prof]+[(t*w, q) for t, q in prof[::-1]]
    lathe('tyre%d' % i, c, (1, 0, 0), prof, 'tyre', 'ext', n=48, anim=H, caps=False, sharp=35)
    for s in ((-1, 1) if i == 0 else (-1 if x < 0 else 1,)):         # a dished, spoked rim on each side one can see
        D = (s, 0, 0); b0 = 0 if i == 0 else -.30; pt = lambda t, q, a: (cx+s*t*w, ax[1]+q*math.cos(a), ax[2]+q*math.sin(a)); N = '%d%d' % (i, s)
        lathe('rim'+N, c, D, [(b0*w, 0), (b0*w, rr-.004), (.37*w, rr-.002), (.415*w, rr+.006), (.43*w, rr), (.415*w, rr-.012), (.36*w, rr-.018), (.06*w, rr-.026), (.05*w, 0)], 'metal', 'ext', n=40, anim=H, sharp=35)
        lathe('rimback'+N, c, D, [(.055*w, 0), (.055*w, rr-.030), (.075*w, rr-.031), (.076*w, 0)], 'dark', 'ext', n=32, anim=H, sharp=35)
        lathe('hub'+N, c, D, [(.07*w, .062), (.25*w, .058), (.30*w, .050), (.30*w, 0)], 'metal', 'ext', n=28, anim=H, sharp=35)
        lathe('cap'+N, c, D, [(.29*w, .030), (.37*w, .029), (.43*w, .021), (.455*w, .010), (.46*w, 0)], 'chrome', 'ext', n=24, anim=H, sharp=50)
        for k in range(6):
            a = math.pi/3*k; rows = []
            for q, hwid, t0, t1 in ((.045, .021, .08, .27), (.075, .016, .08, .26), (rr-.050, .015, .08, .23), (rr-.018, .024, .08, .26)):
                rows.append([(cx+s*t*w, ax[1]+q*math.cos(a)-h_*math.sin(a), ax[2]+q*math.sin(a)+h_*math.cos(a)) for t, h_ in ((t0, -hwid), (t1-.03, -hwid), (t1, -.6*hwid), (t1, .6*hwid), (t1-.03, hwid), (t0, hwid))])
            grid('spoke%s%d' % (N, k), rows, 'metal', 'ext', closed=True, caps=True, anim=H, sharp=35)
            a += math.pi/6; cyl('bolt%s%d' % (N, k), pt(.27, .041, a), pt(.335, .041, a), .0055, 'dark', 'ext', n=6, anim=H)
        cyl('valve'+N, pt(.10, rr-.034, .5), pt(.34, rr-.040, .5), .004, 'black', 'ext', n=6, anim=H)
    if i:
        s = -1 if x < 0 else 1
        lathe('disc%d' % i, c, (-s, 0, 0), [(.31*w, 0), (.31*w, .118), (.36*w, .122), (.40*w, .118), (.40*w, .060), (.44*w, .050), (.44*w, 0)], 'metal', 'ext', n=32, anim=H, sharp=35)
        box('caliper%d' % i, (cx-s*.40*w, ax[1]+.055, ax[2]-.082), (.050, .075, .060), 'dark', 'ext', anim=C, bevel=.008)
        tube('hose%d' % i, [(cx-s*.44*w, ax[1]+.09, ax[2]-.085), (cx-s*.50*w, ax[1]+.17, ax[2]-.085), (x+s*.03, ax[1]+.27, ax[2]-.055), (x, ax[1]+.36, ax[2]-.047)], .006, 'black', 'ext', n=6, anim=C)
GX = 2.40                # main leg; the tyre is .105 further out, that is _gear_x in the .acf (sync_acf.py)
gear(0, 0, -.90, 2.0, 25, .30, .13, (1, 0, 0), 100, .78)
gear(1, -GX, -.485, 5.5, 0, .30, .15, (0, 0, 1), 90, .965)
gear(2, GX, -.485, 5.5, 0, .30, .15, (0, 0, 1), -90, .965)
# ---- wheel bays: openings cut in the skin, a lined box behind them, and doors made from the skin that was cut out
def pm(v): return (v.x/FT, v.z/FT, -v.y/FT)
def carve(names, poly_, delete=True, grow=0):
    """cut a convex outline [(x, z)] through the downward skin of the named objects; returns the cut-out faces in feet"""
    cx, cz = (sum(q[k] for q in poly_)/len(poly_) for k in (0, 1)); out = []
    ar = sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(poly_, poly_[1:]+poly_[:1])); pl = poly_ if ar > 0 else poly_[::-1]
    for o in OBJS:
        if o.name not in names: continue
        bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update()
        for cap in (False, True):          # the closed ends where two wing pieces meet would stand across the bay
            fs = [f for f in bm.faces if (abs(f.normal.x) > .99 and abs(abs(f.calc_center_median().x/FT)-1.376) < .01 if cap else f.normal.z < -.15)]
            for a, b in zip(pl, pl[1:]+pl[:1]):
                if not fs: break
                n = Vector((b[1]-a[1], -(b[0]-a[0]), 0)).normalized(); co = Vector((a[0], a[1], 0))+n*grow      # outward, in x/z
                g = bmesh.ops.bisect_plane(bm, geom=list({v for f in fs for v in f.verts}|{e for f in fs for e in f.edges})+fs, dist=1e-6,
                                           plane_co=B((co.x, 0, co.y)), plane_no=Vector((n.x, -n.y, 0)))['geom']
                keep_ = []
                for f in g:
                    if isinstance(f, bmesh.types.BMFace):
                        c = pm(f.calc_center_median())
                        if (c[0]-co.x)*n.x+(c[2]-co.y)*n.y < 0: keep_.append(f)
                fs = keep_
            if not cap: out += [[pm(v.co) for v in f.verts] for f in fs]
            if delete: bmesh.ops.delete(bm, geom=fs, context='FACES')
        if delete: bm.to_mesh(o.data)
        bm.free()
    assert out, names; return out
def rim(faces):
    """edges that only one face uses"""
    k = lambda p: tuple(round(c, 3) for c in p); E = {}
    for f in faces:
        for a, b in zip(f, f[1:]+f[:1]):
            if k(a) != k(b): E.setdefault(frozenset((k(a), k(b))), []).append((a, b))
    joint = lambda e: all(abs(abs(q[0])-1.3737) < .002 for q in e)      # where two wing pieces meet, their points differ
    return [e[0] for e in E.values() if len(e) == 1 and not joint(e[0])]
def shell(name, faces, lift, mat, facing=None, **k):
    """the skin faces, a copy at lift(p) and the walls between; facing=-1: only the copy and the walls, seen from below"""
    top = [[lift(p) for p in f] for f in faces]; F = top+[[a, b, lift(b), lift(a)] for a, b in rim(faces)]+([] if facing else faces)
    bm = bmesh.new()
    for f in F:
        try: bm.faces.new([bm.verts.new(B(p)) for p in f])
        except ValueError: pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4); bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if facing:
        s = max((f for f in bm.faces if abs(f.normal.z) > .8), key=lambda f: f.calc_area())
        if s.normal.z*facing < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return finish(name, bm, mat, 'ext', recalc=False, sharp=40, **k)
def turn(p, piv, ax, deg): return tuple(Matrix.Rotation(rad(deg), 3, Vector(ax)) @ (Vector(p)-Vector(piv))+Vector(piv))
def door(name, faces, piv, ax, ang, i, mat, stays):
    """stays: open while the gear is down (drawn open), otherwise it closes again behind the leg (drawn closed)"""
    L_ = Vector(ax).length; ax = [c/L_ for c in ax]; dr = F2+'gear/deploy_ratio[%d]' % i; lift = lambda p: (p[0], p[1]+.014, p[2])
    if stays:
        keys = [(0, -ang), (.2, 0), (1, 0)]; ob = shell(name, faces, lift, mat, anim=[rot(piv, ax, keys, dr)])
        M_ = Matrix.Translation(B(piv)) @ Matrix.Rotation(rad(ang), 4, B(ax)) @ Matrix.Translation(-B(piv)); ob.data.transform(M_)
    else: ob = shell(name, faces, lift, mat, anim=[rot(piv, ax, [(0, 0), (.2, ang), (.85, ang), (1, 0)], dr)])
def wing_y(X, z, side_):
    q = lerp(R, M, (X-.71)/3.9822); ch = float(np.interp(X, [1.07, 1.17, 1.27, 1.376, 4.7], [3.11, 3.01, 2.93, 2.85, 2.1])); th = float(np.interp(X, [1.07, 1.17, 1.27, 1.376], [1.21, 1.09, 1.02, 1]))
    qz = q[2]-.10*max(0, ch-q[3]); f = (z-qz)/ch+.25; return q[1]+N24[1](min(max(f, 0), 1))[side_]*th*ch-(f-.25)*ch*math.sin(rad(2))
XW, ZW, RW = GX-.965, 5.5, .325          # centre of the stowed wheel
for s, i in ((-1, 1), (1, 2)):
    N_ = ('wing_in%d' % s, 'wing_flapbay%d' % s)
    arc = [(s*(XW+RW*math.cos(rad(q))), ZW+RW*math.sin(rad(q))) for q in range(-90, 91, 12)]
    WH = [(s*(XW-RW), ZW-.25), (s*(XW-.22), ZW-RW)]+arc+[(s*(XW-.22), ZW+RW), (s*(XW-RW), ZW+.25)]
    LG = [(s*(XW+.10), ZW-.24), (s*(GX+.07), ZW-.24), (s*(GX+.07), ZW+.13), (s*(XW+.10), ZW+.13)]
    dw = carve(N_, WH, False, -.004); cut_ = carve(N_, WH, True, .004); dl = carve(N_, LG, False, -.004); cut_ += carve(N_, LG)
    shell('well%d' % i, cut_, lambda p: (p[0], max(wing_y(abs(p[0]), p[2], 0)-.012, p[1]+.02), p[2]), 'bay', facing=-1)
    hx = XW-RW; door('wdoor%d' % i, dw, (s*hx, wing_y(hx, ZW, 1), ZW), (0, 0, 1), -88*s, i, 'wing', False)
    hx = GX+.066; door('ldoor%d' % i, dl, (s*hx, wing_y(hx, ZW, 1), ZW), (0, 0, 1), 103*s, i, 'wing', True)
def belly(x, z):
    a, b = -90, 0
    for _ in range(40):
        m_ = (a+b)/2
        if body(z, m_)[0] < x: a = m_
        else: b = m_
    return body(z, a)[1]
NW, Z0, Z1, Z2 = .155, .87, 1.70, 2.20          # nose bay: half width, front, door split, back
quad_ = lambda x0, x1, z0, z1: [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
nd = [(s, k, carve(('body',), quad_(*sorted((s*.0, s*NW)), z0, z1), False, -.003)) for s in (-1, 1) for k, z0, z1 in ((0, Z0, Z1), (1, Z1, Z2))]
cut_ = carve(('body',), quad_(-NW, NW, Z0, Z2)); shell('well0', cut_, lambda p: (p[0], -.11 if p[2] < 1.90 else -.11-(p[2]-1.90)*1.9, p[2]), 'bay', facing=-1)
for s, k, f_ in nd:
    z0, z1 = (Z0, Z1) if k == 0 else (Z1, Z2); y0, y1 = belly(NW, z0), belly(NW, z1)
    door('ndoor%d%d' % (s, k), f_, (s*NW, y0, z0), (0, y1-y0, z1-z0), 94*s, 0, 'fuse', k == 1)
for k, z in enumerate((1.02, 1.36, 1.70)):          # frames in the nose bay
    for s in (-1, 1): box('wellrib%d%d' % (s, k), (s*(NW-.007), -.42, z), (.012, .56, .035), 'bay', 'ext', bevel=.003)
# ---- light lenses
for s, m in ((-1, 'glassred'), (1, 'glassgreen')):
    lathe('nav%d' % s, (s*7.32, -.066, 4.42), (s*.62, 0, -.78), [(0, .045), (.03, .042), (.055, .028), (.066, 0)], m, 'ext', n=14,
          light=F2+'lights/nav_lights_brightness_ratio[0]')
    lathe('landing%d' % s, (s*.27, -.445, .33), (s*.12, -.12, -1), [(0, .080), (.035, .080), (.050, .064), (.058, 0)], 'lens', 'ext', n=24,
          light=F2+'lights/%s_lights_brightness_ratio[0]' % ('landing' if s < 0 else 'taxi'))
lathe('beacon', (0, 3.03, 10.80), (0, 1, 0), [(0, .045), (.05, .04), (.085, .02), (.095, 0)], 'glassred', 'ext', n=14,
      light=F2+'lights/beacon_brightness_ratio[0]')
lathe('taillight', (0, .05, 11.98), (0, 0, 1), [(0, .04), (.04, .03), (.05, 0)], 'lens', 'ext', n=12,
      light=F2+'lights/nav_lights_brightness_ratio[0]')

# ================================================================= INTERIOR
FLOOR = -1.0; INS = .055
def tubring(z):
    r = rail(z) if z > Zf else 90; h = []
    for i in range(23):
        p = body(z, -90+(r+90)*i/22, INS)
        h.append((p[0], max(p[1], FLOOR), z))
    return [(-x, y, q) for x, y, q in h[::-1]]+h[1:]
Zfw, Zbk = 2.215, 6.42
grid('tub', [tubring(z) for z in [Zfw]+ease(Zf, 3.3, 10)+stations(3.5, Zbk, 14)], 'tub', 'int', inward=lambda c: (0, 0, c[2]), sharp=45)
def wall(name, z, face, pts, mat='tub'):
    return grid(name, [[(0, 0, z)]*len(pts), pts], mat, 'int', sharp=20, **{face[0]: lambda c: (c[0], c[1], face[1])})
wall('firewall', Zfw, ('outward', -9), tubring(Zfw), 'floor')
bk = tubring(Zbk); wall('bulkhead', Zbk, ('outward', 99), bk, 'floor')
wall('bulkhead_up', Zbk, ('outward', 99), [bk[-1]]+[canopy(Zbk, 180*j/28, .02) for j in range(29)]+[bk[0]], 'floor')
# inside of the canopy frame
hoop('ibow_fixed', Zbow-.05, Zbow-.005, 'frame', 'int', .012, .038)
hoop('ibow_moving', Zbow+.005, Zbow+.055, 'frame', 'int', .012, .038, anim=[OPEN])
hoop('iaft_moving', Zaft-.095, Zaft-.005, 'frame', 'int', .012, .055, anim=[OPEN])
for s in (-1, 1):
    railstrip('isill%d' % s, Zbow+.01, Zaft-.01, s, 'frame', 'int', -.012, .06, .055, anim=[OPEN], bevel=.006)
    railstrip('icoam%d' % s, 3.36, Zaft, s, 'console', 'int', -.01, .085, -.02 if False else .0, sharp=30)

# ---- dash + glareshield
ZP = 3.30                                     # panel face
def dash_y(x, z):
    p = body(z, rail(z), INS); w = max(p[0], .02); k = min(1, max(0, (z-Zf)/(ZP-Zf)))
    return p[1]-.01+.20*k**.8*max(0, 1-(x/w)**8)
def dashrow(z, zz=None, dy=0):
    w = max(body(z, rail(z), INS)[0]+.03, .02)
    return [(w*(-1+2*j/24), dash_y(w*(-1+2*j/24), z)+dy, zz or z) for j in range(25)]
rows = [dashrow(z) for z in ease(Zf+.01, 3.3, 10)]+[dashrow(3.34), dashrow(3.375, dy=-.008), dashrow(3.388, dy=-.024), dashrow(3.375, dy=-.040),
        dashrow(3.30, dy=-.038)]
grid('glareshield', rows, 'dash', 'int', sharp=60, outward=lambda c: (c[0], .3, 2.9))
def panel_outline(n=20):
    top = []
    for j in range(n+1):
        x = 1.02*(-1+2*j/n); top.append((x, min(dash_y(x, ZP)-.04, .9)))
    lo = -.30
    # sides follow the tub wall down to the bottom edge
    side = [(body(ZP, t, INS)[0]-.004, body(ZP, t, INS)[1]) for t in range(int(rail(ZP)), -60, -4)]
    side = [p for p in side if lo < p[1] < top[-1][1]]
    k = .18
    return top+side+[(side[-1][0]-.02, lo), (.42, lo), (.36, lo+.04), (-.36, lo+.04), (-.42, lo), (-side[-1][0]+.02, lo)]+[(-x, y) for x, y in side[::-1]]
ol = panel_outline(); n = len(ol)
poly('panel', [(x, y, ZP) for x, y in ol]+[(x, y, ZP-.05) for x, y in ol],
     [tuple(range(n)), tuple(range(n, 2*n))]+[(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)], 'panel', 'int', sharp=30)

def cmdk(cur, a, b, tip): return 'ATTR_manip_command_knob %s %s %s %s' % (cur, a, b, tip)
def cmdb(c, tip): return 'ATTR_manip_command button %s %s' % (c, tip)
def tog(d, tip): return 'ATTR_manip_toggle button 1 0 %s %s' % (d, tip)
def press(c, d=.010): return [trans([(0, (0, 0, 0)), (1, (0, 0, -d))], 'CMND='+c)]
def knob(name, x, y, z, r, h, mat='knob', **k):
    return lathe(name, (x, y, z), (0, 0, 1), [(0, r*1.12), (.012, r*1.12), (.014, r), (h-.006, r*.95), (h, r*.86)], mat, 'int', n=28, knurl=.06, sharp=30, **k)

# ---- G1000: two units
BW, BH, SW, SH, YG = .935, .635, .680, .510, .314       # 4:3 screens
def g1000(tag, dev, cx):
    G = 'sim/GPS/g1000%s_' % tag; f = ZP+.040; T = 'G1000 %s: ' % dev
    sy = YG+.022
    # bezel frame with a real recess for the screen
    def loop(w, h, z, r, cy):
        P = []
        for qx, qy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
            for a in (0, 30, 60, 90): P.append((cx+qx*(w/2-r)+r*math.cos(rad(a0+a)), cy+qy*(h/2-r)+r*math.sin(rad(a0+a)), z))
        return P
    grid('bezel_'+tag, [loop(BW, BH, ZP, .02, YG), loop(BW, BH, f-.008, .02, YG), loop(BW-.012, BH-.012, f, .018, YG),
                        loop(SW+.02, SH+.02, f, .008, sy), loop(SW, SH, f-.022, .004, sy)], 'bezel', 'int', closed=True, sharp=30)
    q = quad('scr_'+tag, (cx, sy, f-.020), *AFT, SW, SH, (0, 0, 1, 1), 'scr_'+tag)
    lx, rx = cx-(BW+SW)/4-.004, cx+(BW+SW)/4+.004
    top = YG+BH/2
    label('GARMIN' if False else 'DENZY  G1000', (cx, top-.014, f+.001), .015, px=18)
    def dual(x, y, up, a, b, push, tip, txt, inner=None):
        o, i = a, b
        knob('ko_%s_%s' % (tag, o), x, y, f, .036, .045, manip=cmdk('rotate_large', G+o+'_up', G+o+'_down', T+tip+' (outer)'))
        knob('ki_%s_%s' % (tag, i), x, y, f+.045, .024, .035, 'key', manip=inner or cmdk('rotate_small', G+i+'_up', G+i+'_down', T+tip+' (inner)'))
        if push: lathe('kp_%s_%s' % (tag, push), (x, y, f+.080), (0, 0, 1), [(0, .013), (.008, .012), (.010, 0)], 'grey', 'int', n=14,
                       anim=press(G+push), manip=cmdb(G+push, T+tip+' (push)'))
        label(txt, (x, y+.050, f+.001), .014)
    def key(x, y, w, h, t, c, tip=None):
        nm = 'key_%s_%s' % (tag, c); mn = cmdb(G+c, T+(tip or t)); an = press(G+c)
        box(nm, (x, y, f+.009), (w, h, .022), 'key', 'int', bevel=.004, anim=an, manip=mn)
        if t: label(t, (x, y, f+.0212), .0125 if len(t) > 3 else .0145, px=18, anim=an, manip=mn)
    def vol(x, y, c, t):
        knob('kv_%s_%s' % (tag, c), x, y, f, .019, .03, manip=cmdk('rotate_medium', G+c+'_up', G+c+'_dn', T+t+' volume'))
        label(t+' VOL', (x, y+.030, f+.001), .012, px=18)
    # left column
    vol(lx-.030, top-.062, 'nvol', 'NAV'); key(lx+.032, top-.062, .040, .024, '<->', 'nav_ff', 'NAV flip-flop')
    dual(lx, top-.158, 0, 'nav_outer', 'nav_inner', 'nav12', 'NAV frequency', 'NAV')
    knob('hdg_'+tag, lx, top-.262, f, .027, .035, manip=cmdk('rotate_small', G+'hdg_up', G+'hdg_down', T+'heading bug'))
    lathe('hdgp_'+tag, (lx, top-.262, f+.035), (0, 0, 1), [(0, .012), (.008, .011), (.010, 0)], 'grey', 'int', n=14, anim=press(G+'hdg_sync'), manip=cmdb(G+'hdg_sync', T+'heading sync'))
    label('HDG', (lx, top-.224, f+.001), .014)
    for k, (t, c, tip) in enumerate((('AP', 'ap', 'autopilot'), ('FD', 'fd', 'flight director'), ('HDG', 'hdg', 'heading mode'), ('ALT', 'alt', 'altitude hold'),
                       ('NAV', 'nav', 'nav mode'), ('VNV', 'vnv', 'vertical nav'), ('APR', 'apr', 'approach mode'), ('BC', 'bc', 'back course'),
                       ('VS', 'vs', 'vertical speed'), ('UP', 'nose_up', 'nose up'), ('FLC', 'flc', 'flight level change'), ('DN', 'nose_down', 'nose down'))):
        key(lx+(-.029 if k % 2 == 0 else .029), top-.318-.033*(k//2), .050, .025, t, c, tip)
    dual(lx, top-.572, 0, 'alt_outer', 'alt_inner', None, 'selected altitude', 'ALT',        # X-Plane's own alt_inner_up does nothing, so turn the altitude itself
         'ATTR_manip_axis_knob rotate_small 0 50000 100 100 %sautopilot/altitude_dial_ft %sselected altitude (inner)' % (I2, T))
    # right column
    key(rx-.032, top-.062, .040, .024, '<->', 'com_ff', 'COM flip-flop'); vol(rx+.030, top-.062, 'cvol', 'COM')
    dual(rx, top-.158, 0, 'com_outer', 'com_inner', 'com12', 'COM frequency', 'COM')
    knob('baro_'+tag, rx, top-.262, f, .036, .035, manip=cmdk('rotate_large', G+'baro_up', G+'baro_down', T+'altimeter setting'))
    knob('crs_'+tag, rx, top-.262, f+.035, .024, .03, 'key', manip=cmdk('rotate_small', G+'crs_up', G+'crs_down', T+'course'))
    label('CRS BARO', (rx, top-.213, f+.001), .013, px=18)
    knob('rng_'+tag, rx, top-.362, f, .026, .04, manip=cmdk('rotate_medium', G+'range_up', G+'range_down', T+'map range'))
    lathe('pan_'+tag, (rx, top-.362, f+.04), (0, 0, 1), [(0, .012), (.012, .011), (.015, 0)], 'grey', 'int', n=14, anim=press(G+'pan_push'), manip=cmdb(G+'pan_push', T+'pan'))
    label('RANGE', (rx, top-.322, f+.001), .013, px=18)
    for k, (t, c) in enumerate((('D->', 'direct'), ('MENU', 'menu'), ('FPL', 'fpl'), ('PROC', 'proc'), ('CLR', 'clr'), ('ENT', 'ent'))):
        key(rx+(-.029 if k % 2 == 0 else .029), top-.418-.036*(k//2), .050, .027, t, c)
    dual(rx, top-.572, 0, 'fms_outer', 'fms_inner', 'cursor', 'FMS', 'FMS')
    for k in range(12): key(cx-SW/2+SW/12*(k+.5), YG-BH/2+.024, .042, .022, '^', 'softkey%d' % (k+1), 'softkey %d' % (k+1))
g1000('n1', 'PFD', -.472); g1000('n3', 'MFD', .472)

# ---- annunciators on the glareshield lip
def annun(t, x, y, col, dref):
    im, li = text_img(t, 22, (60, 60, 62), (14, 14, 15), pad=6, lit=col)
    uv = alloc(im, li, key=('a', t))
    quad('ann_'+t, (x, y, ZP+.0125), *AFT, .118, .034, uv, 'int', light=dref)
RED_, AMB, GRN = (255, 40, 25), (255, 165, 20), (40, 255, 90)
box('ann_box', (0, .728, ZP), (.80, .042, .022), 'bezel', 'int', bevel=.005)
for k, (t, c, d) in enumerate((('STALL', RED_, 'stall_warning'), ('GEAR', RED_, 'gear_warning'), ('OIL P', RED_, 'oil_pressure_low[0]'),
                 ('FUEL P', RED_, 'fuel_pressure_low[0]'), ('GEN', AMB, 'generator_off[0]'), ('FUEL', AMB, 'fuel_quantity'))):
    annun(t, -.325+.13*k, .728, c, I2+'annunciators/'+d)

# ---- standby instruments
def face(draw, px=250):
    im = Image.new('RGBA', (px*2, px*2), (10, 10, 11, 255)); draw(ImageDraw.Draw(im), px)
    im = im.resize((px, px), Image.LANCZOS); return alloc(im, im)
def P(px, a, r): return (px+px*r*math.sin(rad(a)), px-px*r*math.cos(rad(a)))
WHT = (235, 235, 230, 255)
asi = lambda v: 25+(v-40)*310/180
def asi_face(d, px):
    def arc(a, b, r, w, c): d.arc((px-px*r, px-px*r, px+px*r, px+px*r), asi(a)-90, asi(b)-90, c, w)
    arc(65, 150, .93, 18, (40, 170, 70, 255)); arc(150, 190, .93, 18, (235, 190, 40, 255)); arc(60, 100, .82, 10, WHT)
    d.line((P(px, asi(190), .72), P(px, asi(190), .97)), (230, 40, 30, 255), 9)
    for v in range(40, 221, 10):
        d.line((P(px, asi(v), .82 if v % 20 == 0 else .88), P(px, asi(v), .97)), WHT, 5 if v % 20 == 0 else 3)
        if v % 20 == 0: d.text(P(px, asi(v), .66), str(v), WHT, font=font(36), anchor='mm')
    d.text((px, px*1.28), 'KNOTS', WHT, font=font(26), anchor='mm')
def alt_face(d, px):
    for k in range(50): d.line((P(px, k*7.2, .84 if k % 5 == 0 else .91), P(px, k*7.2, .97)), WHT, 6 if k % 5 == 0 else 3)
    for k in range(10): d.text(P(px, k*36, .74), str(k), WHT, font=font(48), anchor='mm')
    d.text((px*1.40, px*1.25), 'IN', WHT, font=font(20), anchor='mm'); d.text((px*1.325, px*1.49), 'HPA', WHT, font=font(17), anchor='mm')
GR = .102; YS = -.125; F = ZP+.012
def gauge_ring(nm, x):
    lathe('ring_'+nm, (x, YS, ZP), (0, 0, 1), [(0, GR+.018), (.05, GR+.018), (.058, GR+.010), (.058, GR+.002), (.012, GR-.002)], 'bezel', 'int', n=40, caps=False)
def needle(nm, x, L, w, keys, d, dz, mat='white', tailL=.03):
    c = (x, YS, F+dz)
    poly(nm, [(x-w, YS-tailL, F+dz), (x+w, YS-tailL, F+dz), (x+w, YS+L*.75, F+dz), (x, YS+L, F+dz), (x-w, YS+L*.75, F+dz), (x, YS, F+dz-.004)],
         [(0, 1, 2, 3, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (4, 3, 5), (0, 4, 5)], mat, 'int', sharp=20, anim=[rot(c, (0, 0, -1), keys, d)])
xs = (-.265, 0, .265)
gauge_ring('asi', xs[0]); radial_uv('f_asi', (xs[0], YS, F), GR, face(asi_face), 'int')
needle('n_asi', xs[0], .082, .0045, [(0, 0), (40, asi(40)), (220, asi(220))], I2+'gauges/indicators/airspeed_kts_pilot', .012)
gauge_ring('alt', xs[2]); radial_uv('f_alt', (xs[2], YS, F), GR, face(alt_face), 'int')
ALT = I2+'gauges/indicators/altitude_ft_pilot'
poly('n_alt1', [(xs[2]+a, YS+b, F+.006) for a, b in ((-.0065, .062), (.0065, .062), (0, .094))], [(0, 1, 2)], 'orange', 'int', recalc=False, anim=[rot((xs[2], YS, F), (0, 0, -1), [(0, 0), (50000, 18000)], ALT)])      # on the rim, clear of the numbers
# number drums behind the face: each is a ten-sided roller and only its front side comes through
def digit(t, hi):
    im = Image.new('RGBA', (30, 44), (30, 31, 34, 255)); ImageDraw.Draw(im).text((15, 23), t, WHT, font=font(38), anchor='mm'); return alloc(im, im, key=('drum', t))
def drum(nm, x, y, h, keys, loop, d):
    a = h/2/math.tan(rad(18)); R_ = h/2/math.sin(rad(18)); w = h*.66; c = (x, y, F+.0016-a); bm = bmesh.new(); lay = bm.loops.layers.uv.new('UV')
    for k in range(10):
        uv = digit(str(k), 0); q = []
        for s, e in ((-1, -18), (1, -18), (1, 18), (-1, 18)): b = rad(36*k+e); q.append(bm.verts.new(B((x+s*w/2, y+R_*math.sin(b), c[2]+R_*math.cos(b)))))
        for l, t in zip(bm.faces.new(q).loops, ((uv[0], uv[1]), (uv[2], uv[1]), (uv[2], uv[3]), (uv[0], uv[3]))): l[lay].uv = t
    finish(nm, bm, 'white', 'int', sharp=10, recalc=False, decal=True, anim=[rot(c, (1, 0, 0), [(v, 36*n) for v, n in keys], d, loop)])
def carry(unit, a, b):      # shows its digit and rolls on while the one to the right goes from a to b, as a part of unit
    return [(0, 0)]+[(unit*(n+q), n+(q == b)) for n in range(10) for q in (a, b)]+([(10*unit, 10)] if b < 1 else [])
AX, AY = xs[2], YS+.034
drum('dr_a0', AX+.0165, AY, .021, [(0, 0), (100, 10)], 100, ALT)
for k, u in enumerate((100, 1000, 10000)): drum('dr_a%d' % (k+1), AX+.0020-.0145*k, AY, .021, carry(u, 1-10/u, 1), 10*u, ALT)
uv = digit('0', 0); quad('dr_a', (AX+.0310, AY, F+.0016), *AFT, .021*.66, .021, uv, 'int')
QN = I2+'gauges/actuators/barometer_setting_in_hg_pilot'; HP = 1/33.8638867
for k, (u, x) in enumerate(((.01, .0215), (.1, .0075), (1, -.0110), (10, -.0250))):        # 29.92
    drum('dr_q%d' % k, AX+x, YS-.0255, .020, [(0, 0), (.1, 10)] if not k else carry(u, 1-.01/u, 1), 10*u, QN)
quad('dr_dot', (AX-.0018, YS-.0325, F+.0016), *AFT, .0035, .0035, alloc(Image.new('RGBA', (6, 6), WHT), Image.new('RGBA', (6, 6), WHT), key='dot'), 'int')
for k, u in enumerate((1, 10, 100, 1000)):                                                  # 1013, whole numbers only
    drum('dr_h%d' % k, AX+.0165-.0125*k, YS-.0500, .018, [(v*HP, n) for v, n in carry(u, 1-.6/u, 1-.4/u)], 10*u*HP, QN)
for x in (xs[0],): lathe('hub%g' % x, (x, YS, F), (0, 0, 1), [(0, .012), (.026, .011), (.028, 0)], 'black', 'int', n=16)
knob('baro_s', xs[2]-.10, YS-.105, ZP, .016, .06, manip=cmdk('rotate_small', 'sim/instruments/barometer_up', 'sim/instruments/barometer_down', 'Altimeter setting'))
gauge_ring('ai', 0)
def ball_tex():
    w, h = 480, 240; im = Image.new('RGBA', (w, h), (40, 110, 190, 255)); d = ImageDraw.Draw(im)
    d.rectangle((0, h/2, w, h), (105, 65, 32, 255)); d.rectangle((0, h/2-2, w, h/2+1), WHT)
    for deg in (-30, -20, -10, 10, 20, 30):
        y = h/2-deg*h/180; hw = 20 if deg % 20 == 0 else 13
        d.line((w/2-hw, y, w/2+hw, y), WHT, 2)
    return alloc(im, Image.eval(im.convert('RGB'), lambda v: int(v*.8)))
uvb = ball_tex()
bm = bmesh.new(); lay = bm.loops.layers.uv.new('UV'); r = .112; c = (0, YS, ZP-.050); NU, NV = 36, 24
bv = [[bm.verts.new(B((c[0]+r*math.cos(rad(-90+180*j/NV))*math.sin(2*math.pi*(i/NU-.5)), c[1]+r*math.sin(rad(-90+180*j/NV)),
       c[2]+r*math.cos(rad(-90+180*j/NV))*math.cos(2*math.pi*(i/NU-.5))))) for i in range(NU+1)] for j in range(1, NV)]
for j in range(NV-2):
    for i in range(NU):
        fc = bm.faces.new((bv[j][i], bv[j][i+1], bv[j+1][i+1], bv[j+1][i]))
        for l, (a, b) in zip(fc.loops, ((i, j+1), (i+1, j+1), (i+1, j+2), (i, j+2))):
            l[lay].uv = (uvb[0]+(uvb[2]-uvb[0])*a/NU, uvb[1]+(uvb[3]-uvb[1])*b/NV)
AIA = [rot(c, (0, 0, 1), [(-180, -180), (180, 180)], I2+'gauges/indicators/roll_electric_deg_pilot'),
       rot(c, (1, 0, 0), [(-90, -90), (90, 90)], I2+'gauges/indicators/pitch_electric_deg_pilot')]
finish('ai_ball', bm, 'white', 'int', sharp=180, recalc=False, decal=True, anim=AIA)
for s in (-1, 1): box('ai_bar%d' % s, (s*.045, YS, ZP+.064), (.042, .007, .004), 'orange', 'int', bevel=0)
box('ai_dot', (0, YS, ZP+.064), (.009, .009, .004), 'orange', 'int', bevel=0)
# ---- switches
def switch(x, t, dref, tip, y=-.115):
    m = tog(dref, tip); A = [rot((x, y, ZP), (1, 0, 0), [(0, 22), (1, -22)], dref)]
    lathe('swb_'+t, (x, y, ZP), (0, 0, 1), [(0, .020), (.012, .020), (.014, .013)], 'metal', 'int', n=6, manip=m)
    lathe('sw_'+t, (x, y, ZP+.006), (0, 0, 1), [(0, .008), (.055, .010), (.070, .012), (.076, .006)], 'white', 'int', n=12, anim=A, manip=m)
    label(t, (x, y-.062, ZP+.002), .0165); label('ON', (x, y+.050, ZP+.002), .012, px=18)
IGN = I2+'engine/actuators/ignition_key[0]'
kx = -.915
m = cmdk('rotate_large', 'sim/ignition/ignition_up_1', 'sim/ignition/ignition_down_1', 'Ignition key: OFF / R / L / BOTH / START')
lathe('key_base', (kx, -.115, ZP), (0, 0, 1), [(0, .042), (.012, .040), (.018, .034)], 'metal', 'int', n=28, manip=m)
box('key_blade', (kx, -.115, ZP+.05), (.014, .058, .075), 'metal', 'int', manip=m, anim=[rot((kx, -.115, ZP), (0, 0, -1), [(0, -60), (4, 60)], IGN)])
for i, t in enumerate(('OFF', 'R', 'L', 'BOTH', 'START')):
    a = rad(-60+30*i); label(t, (kx+.066*math.sin(a), -.115+.066*math.cos(a), ZP+.002), .011, px=18)
label('IGNITION', (kx, -.177, ZP+.002), .0165)
for x, t, d, tip in ((-.80, 'BATT', I2+'electrical/battery_on[0]', 'Battery master'), (-.71, 'ALT', I2+'electrical/generator_on[0]', 'Alternator'),
                     (-.62, 'AVION', I2+'switches/avionics_power_on', 'Avionics master'), (-.53, 'FUEL P', I2+'engine/actuators/fuel_pump_on[0]', 'Fuel pump'),
                     (-.44, 'PITOT', I2+'ice/ice_pitot_heat_on_pilot', 'Pitot heat'),
                     (.565, 'BCN', I2+'switches/beacon_on', 'Beacon'), (.635, 'NAV', I2+'switches/navigation_lights_on', 'Nav lights'),
                     (.705, 'STRB', I2+'switches/strobe_lights_on', 'Strobes'), (.775, 'TAXI', I2+'switches/taxi_light_on', 'Taxi light'),
                     (.845, 'LAND', I2+'switches/landing_lights_on', 'Landing light')): switch(x, t, d, tip)
m = cmdb('sim/starters/engage_starter_1', 'Starter: press and hold')
lathe('start_ring', (-.715, -.232, ZP), (0, 0, 1), [(0, .030), (.012, .030), (.014, .024)], 'metal', 'int', n=24, manip=m)
lathe('start_btn', (-.715, -.232, ZP+.010), (0, 0, 1), [(0, .022), (.018, .022), (.022, .018), (.023, 0)], 'red', 'int', n=24, manip=m, anim=press('sim/starters/engage_starter_1'))
label('START', (-.715, -.275, ZP+.002), .0145)
# ---- gear handle + three greens
GD = I2+'controls/gear_handle_down'; gx = .465      # next to the altimeter, clear of the right console
box('gear_slot', (gx, -.130, ZP+.003), (.05, .100, .012), 'dark', 'int', bevel=.004)
A = [rot((gx, -.130, ZP-.03), (1, 0, 0), [(0, -14), (1, 20)], GD)]; m = tog(GD, 'Landing gear')
cyl('gear_arm', (gx, -.130, ZP-.02), (gx, -.130, ZP+.11), .009, 'metal', 'int', anim=A, manip=m)
lathe('gear_wheel', (gx-.018, -.130, ZP+.13), (1, 0, 0), [(0, .028), (.004, .035), (.032, .035), (.036, .028)], 'white', 'int', n=20, anim=A, manip=m)
label('GEAR', (gx, -.202, ZP+.002), .0165)
def grn(x, y, i):
    im = Image.new('RGBA', (40, 40), (12, 26, 14, 255)); li = Image.new('RGB', (40, 40), GRN)
    quad('green%d' % i, (x, y, ZP+.0155), *AFT, .024, .024, alloc(im, li, key='grn'), 'int', light=F2+'gear/deploy_ratio[%d]' % i)
    box('greenb%d' % i, (x, y, ZP+.007), (.032, .032, .016), 'bezel', 'int', bevel=.003)
grn(gx, -.060, 0); grn(gx-.036, -.060, 1); grn(gx+.036, -.060, 2)
def dimmer(x, i, t):
    d = I2+'switches/instrument_brightness_ratio[%d]' % i if i < 9 else I2+'switches/panel_brightness_ratio[1]'
    lathe('dim_'+t, (x, -.232, ZP), (0, 0, 1), [(0, .020), (.03, .018), (.034, .012)], 'knob', 'int', n=20, knurl=.08, manip='ATTR_manip_axis_knob rotate_medium 0 1 0.05 0.2 %s %s lighting' % (d, t.capitalize()),
          anim=[rot((x, -.232, ZP), (0, 0, -1), [(0, -140), (1, 140)], d)])
    label(t, (x, -.268, ZP+.002), .013, px=18)
dimmer(-.62, 0, 'PANEL'); dimmer(-.53, 1, 'AVIONICS'); dimmer(-.44, 10, 'FLOOD')
label('5Y-DEN', (.62, -.225, ZP+.002), .032, px=30)
for k, t in enumerate(('Vne 190   Vfe 100   Vlo 120', 'ROTATE 65-70   APP 75-80')): label(t, (.62, -.256-.0165*k, ZP+.002), .0115, px=18)

# ---- sidewall ribs and map pockets
for s in (-1, 1):
    rows = []
    for z in stations(3.50, 6.30, 40):
        e = min(1, (z-3.50)/.10, (6.30-z)/.10); r = []
        for k in range(15):
            a = -8+30*k/14; f = min(1, k/1.5, (14-k)/1.5); p = body(z, a, INS+.004+.034*math.sqrt(max(0, min(e, f)))); r.append((s*p[0], p[1], z))
        rows.append(r)
    grid('sidepad%d' % s, rows, 'fabric', 'int', inward=lambda c: (0, 0, c[2]), sharp=60)
    strip('sidetrim%d' % s, [(s*(body(z, 9.5, INS+.040)[0]), body(z, 9.5, INS)[1], z) for z in stations(3.62, 6.18, 24)], .030, .010, (0, 1, 0), 'metal', 'int', sharp=50)
# ---- consoles
YCN = -.10
def console(s):
    pts = []
    for z in stations(3.42, 6.41, 16):
        xo = max(body(z, t, INS)[0] for t in (-6, 0, 6))+.01
        pts.append([(s*.76, FLOOR, z), (s*.76, YCN-.012, z), (s*.772, YCN, z), (s*xo, YCN, z)])
    return grid('console%d' % s, pts, 'console', 'int', sharp=40, outward=lambda c: (s*1.1, -.8, c[2]))
console(-1); console(1)
# power quadrant: throttle, prop, mixture. forward = more
box('quad_body', (-.955, YCN+.045, 4.10), (.27, .10, .60), 'bezel', 'int', bevel=.025, seg=3)
E_ = I2+'engine/actuators/'
for x, t, d, mt, tip in ((-1.045, 'THR', E_+'throttle_ratio[0]', 'black', 'Throttle'), (-.955, 'PROP', E_+'prop_rotation_speed_rad_sec[0]', 'blue', 'Propeller'),
                         (-.865, 'MIX', E_+'mixture_ratio[0]', 'red', 'Mixture')):
    lo, hi = (188.5, 277.5) if t == 'PROP' else (0, 1)      # prop lever asks for 1800-2650 rpm (_RSC_mingov / _RSC_redline in the .acf)
    pv = (x, YCN-.10, 4.10); A = [rot(pv, (1, 0, 0), [(lo, 28), (hi, -28)], d)]
    m = 'ATTR_manip_drag_axis hand 0 0 -0.105 %g %g %s %s' % (lo, hi, d, tip)
    box('slot'+t, (x, YCN+.0945, 4.10), (.022, .004, .47), 'black', 'int', bevel=0)
    box('lev'+t, (x, YCN+.11, 4.10), (.014, .34, .04), 'metal', 'int', bevel=.004, anim=A, manip=m)
    if t == 'THR': cyl('grip'+t, (x-.036, YCN+.30, 4.10), (x+.036, YCN+.30, 4.10), .036, mt, 'int', n=20, bevel=.008, anim=A, manip=m)
    else: lathe('grip'+t, (x, YCN+.265, 4.10), (0, 1, 0), [(0, .016), (.012, .030), (.045, .034), (.068, .028), (.078, .010)], mt, 'int', n=20, knurl=.1 if t == 'MIX' else 0, anim=A, manip=m)
    label(t, (x, YCN+.097, 4.365), .020, face=UP)
# flaps lever
FL = I2+'controls/flap_ratio'; pv = (-.955, YCN-.06, 4.78); m = 'ATTR_manip_drag_axis hand 0 0 0.07 0 1 %s Flaps' % FL
box('flap_body', (-.955, YCN+.012, 4.78), (.13, .03, .40), 'bezel', 'int', bevel=.01); box('flap_slot', (-.955, YCN+.0275, 4.78), (.02, .004, .32), 'black', 'int', bevel=0)
A = [rot(pv, (1, 0, 0), [(0, -30), (1, 30)], FL)]
box('flap_arm', (-.955, YCN+.07, 4.78), (.013, .24, .03), 'metal', 'int', bevel=.004, anim=A, manip=m)
box('flap_grip', (-.955, YCN+.20, 4.78), (.075, .028, .055), 'white', 'int', bevel=.010, anim=A, manip=m)
for z, t in ((4.655, 'UP'), (4.785, '15'), (4.915, '30')): label(t, (-.912, YCN+.0285, z), .018, face=UP)
label('FLAPS', (-.955, YCN+.002, 5.010), .020, face=UP)
# pitch trim wheel
TR = I2+'controls/elevator_trim'
lathe('trim_wheel', (-.975, YCN+.0, 5.30), (1, 0, 0), [(0, .125), (.005, .135), (.035, .135), (.04, .125)], 'knob', 'int', n=40, knurl=.05,
      anim=[rot((-.955, YCN, 5.30), (1, 0, 0), [(-1, 200), (1, -200)], TR)], manip=cmdk('rotate_large', 'sim/flight_controls/pitch_trim_up', 'sim/flight_controls/pitch_trim_down', 'Pitch trim'))
box('trim_ind', (-.885, YCN+.006, 5.30), (.03, .012, .24), 'dark', 'int', bevel=.003)
box('trim_mark', (-.885, YCN+.015, 5.30), (.026, .008, .012), 'orange', 'int', bevel=0, anim=[trans([(-1, (0, 0, -.1)), (1, (0, 0, .1))], TR)])
label('NOSE DN', (-.90, YCN+.002, 5.150), .016, face=UP); label('NOSE UP', (-.90, YCN+.002, 5.455), .016, face=UP)
# right console: fuel, parking brake, radio volume, breakers
FS = I2+'fuel/fuel_tank_selector'; fc = (.955, YCN, 3.98)
lathe('fuel_plate', fc, (0, 1, 0), [(0, .115), (.010, .112), (.012, .10)], 'bezel', 'int', n=32)
A = [rot(fc, (0, -1, 0), [(0, 180), (1, -60), (2, 0), (3, 60), (4, 0)], FS)]
m = 'ATTR_manip_command_switch_left_right left_right %s %s Fuel selector: left / both / right'
box('fuel_h', (fc[0], YCN+.030, fc[2]-.018), (.030, .040, .135), 'red', 'int', bevel=.010, anim=A, manip='ATTR_manip_command_knob rotate_large sim/fuel/fuel_selector_rgt sim/fuel/fuel_selector_lft Fuel tank: turn left / right')
lathe('fuel_c', (fc[0], YCN+.050, fc[2]), (0, 1, 0), [(0, .020), (.012, .018), (.014, 0)], 'metal', 'int', n=16, anim=A, manip=cmdb('sim/fuel/fuel_selector_all', 'Fuel tank: BOTH'))
fy = YCN+.0135
for dx, dz, t in ((-.080, -.050, 'L'), (0, -.093, 'BOTH'), (.080, -.050, 'R'), (0, .088, 'OFF')): label(t, (fc[0]+dx, fy, fc[2]+dz), .015, face=UP)
label('FUEL', (.955, YCN+.002, 4.135), .020, face=UP)
box('fuel_off', (.955, YCN+.012, 4.21), (.075, .024, .045), 'red', 'int', bevel=.006, manip=cmdb('sim/fuel/fuel_selector_none', 'Fuel shut off'))
label('CUT OFF', (.955, YCN+.0245, 4.21), .0135, face=UP, px=18, manip=cmdb('sim/fuel/fuel_selector_none', 'Fuel shut off'))
PB = I2+'controls/parking_brake_ratio'; m = cmdb('sim/flight_controls/brakes_toggle_max', 'Parking brake')
box('pb_base', (.955, YCN+.010, 4.52), (.06, .022, .22), 'bezel', 'int', bevel=.006)
A = [rot((.955, YCN+.01, 4.60), (1, 0, 0), [(0, 0), (1, 40)], PB)]
box('pb_arm', (.955, YCN+.035, 4.52), (.022, .022, .20), 'metal', 'int', bevel=.005, anim=A, manip=m); box('pb_grip', (.955, YCN+.036, 4.44), (.036, .034, .08), 'red', 'int', bevel=.010, anim=A, manip=m)
label('PARK BRAKE', (.955, YCN+.002, 4.665), .017, face=UP)
VO = 'sim/operation/sound/radio_volume_ratio'
lathe('vol', (.955, YCN, 4.80), (0, 1, 0), [(0, .034), (.035, .030), (.040, .022)], 'knob', 'int', n=24, knurl=.08, manip='ATTR_manip_axis_knob rotate_medium 0 1 0.05 0.2 %s Radio volume' % VO,
      anim=[rot((.955, YCN, 4.80), (0, -1, 0), [(0, -140), (1, 140)], VO)])
label('RADIO VOL', (.955, YCN+.002, 4.875), .017, face=UP)
box('cb_plate', (.955, YCN+.004, 5.22), (.26, .010, .46), 'bezel', 'int', bevel=.004)
for r_ in range(4):
    for c_ in range(4):
        lathe('cb%d%d' % (r_, c_), (.955-.09+.06*c_, YCN+.009, 5.05+.105*r_), (0, 1, 0), [(0, .017), (.008, .017), (.010, .011), (.026, .011), (.028, .006)], 'black' if (r_+c_) % 3 else 'grey', 'int', n=12)
for r_, t in enumerate(('GEAR FLAP TRIM PITOT', 'NAV STRB LAND TAXI', 'PFD MFD AHRS ADC', 'COM1 COM2 XPDR AP')):
    for c_, q in enumerate(t.split()): label(q, (.955-.09+.06*c_, YCN+.0105, 5.085+.105*r_), .0115, face=UP, px=18)
# canopy handle, on the left sill
CO = I2+'switches/canopy_open'; m = 'ATTR_manip_command hand sim/flight_controls/canopy_toggle Canopy open / close'
p0 = body(4.3, rail(4.3), INS); hx = -p0[0]+.05
box('can_base', (hx, p0[1]-.075, 4.30), (.03, .05, .18), 'metal', 'int', bevel=.008, manip=m)
box('can_handle', (hx+.03, p0[1]-.075, 4.235), (.026, .034, .20), 'red', 'int', bevel=.010, manip=m, anim=[rot((hx+.02, p0[1]-.075, 4.33), (1, 0, 0), [(0, 0), (1, 70)], CO)])
label('CANOPY', (hx+.017, p0[1]-.120, 4.30), .017, face=((0, 0, -1), (0, 1, 0)))

# ---- seat
RC = 26                                           # recline
def sb(name, c, s, mat='fabric', r=0, bev=.035): return box(name, c, s, mat, 'int', rot=((1, 0, 0), r) if r else None, bevel=bev, seg=4)
bc = Vector((0, -.70, 5.62)); bd = Vector((0, math.cos(rad(RC)), math.sin(rad(RC))))
at = lambda t, x=0, o=0: tuple(bc+bd*t+Vector((x, o*math.sin(rad(RC)), -o*math.cos(rad(RC)))))
prof = [(4.56, -.99), (4.52, -.86), (4.55, -.75), (4.64, -.685), (4.80, -.665), (5.05, -.69), (5.28, -.715), (5.44, -.70), (5.545, -.62), (5.62, -.48), (5.72, -.27), (5.84, -.03), (5.97, .24), (6.09, .50), (6.16, .66), (6.205, .735), (6.25, .755), (6.31, .72)]
L_ = [0]
for a, b in zip(prof, prof[1:]): L_.append(L_[-1]+math.hypot(b[0]-a[0], b[1]-a[1]))
pz, py = pchip(L_, [p[0] for p in prof]), pchip(L_, [p[1] for p in prof]); rows = []
for t in [L_[-1]*i/64 for i in range(65)]:
    z, y = pz(t), py(t); d = Vector((0, py(t+.01)-py(t-.01), pz(t+.01)-pz(t-.01))).normalized(); nr = Vector((0, d.z, -d.y))     # up / forward
    back = smst = min(1, max(0, (t-1.15)/.35)); hw = .535-.045*back-.10*max(0, (t-2.2)/.7)
    end = min(1, t/.28, (L_[-1]-t)/.25); r = []
    for j in range(57):
        u = -1+2*j/56; au = abs(u); b = min(1, max(0, (au-.56)/.20)); b = b*b*(3-2*b)
        o = (.075+.045*back)*b*end-(0 if au < .86 else .20*(1-math.sqrt(max(0, 1-((au-.86)/.14)**2))))
        if au < .58:       # soft lengthwise pleats
            o += .016*abs(math.cos(math.pi*u*4.31))**.45*end-.012
        r.append(tuple(Vector((u*hw, y, z))+nr*o))
    rows.append(r)
grid('seat', rows, 'fabric', 'int', sharp=70, outward=lambda c: (0, -.9, 5.9))
box('shell', at(.75, 0, -.10), (.94, 1.50, .05), 'dark', 'int', rot=((1, 0, 0), RC), bevel=.02)
box('pan_shell', (0, -.95, 5.10), (1.06, .12, 1.06), 'dark', 'int', bevel=.02)
sb('headrest', at(1.70, 0, .01), (.42, .25, .15), r=RC, bev=.06)
for s in (-1, 1): cyl('hr%d' % s, at(1.42, s*.10, -.02), at(1.62, s*.10, -.02), .012, 'metal', 'int')
for s in (-1, 1):
    strip('shoulder%d' % s, [at(1.50, s*.13, .02), at(1.40, s*.13, .115), at(1.0, s*.14, .125), at(.6, s*.12, .125), at(.3, s*.07, .16), (s*.03, -.60, 5.30)], .085, .010, (1, 0, 0), 'belt', 'int', sharp=60)
    strip('lap%d' % s, [(s*.55, -.60, 5.45), (s*.42, -.585, 5.42), (s*.2, -.615, 5.35), (s*.03, -.60, 5.30)], .085, .010, (0, .25, 1), 'belt', 'int', sharp=60)
lathe('buckle', (0, -.605, 5.30), (0, 1, .25), [(0, .055), (.03, .055), (.036, .045), (.040, 0)], 'metal', 'int', n=24)

# ---- floor bits, pedals
for s in (-1, 1): box('heel%d' % s, (s*.26, FLOOR+.012, 3.3), (.32, .02, 1.7), 'dark', 'int', bevel=.004)
PD, PDT = I2+'controls/total_heading_ratio', .16          # the travel of the pedals, the pilot's feet go with them (extras.py)
for s in (-1, 1):
    A = [trans([(-1, (0, 0, s*PDT)), (1, (0, 0, -s*PDT))], PD)]
    box('pedal%d' % s, (s*.30, -.70, 2.52), (.24, .30, .025), 'metal', 'ckp', rot=((1, 0, 0), -18), bevel=.008, anim=A)
    for q in range(4): box('tread%d%d' % (s, q), (s*.30, -.80+.065*q, 2.565-.0212*q), (.21, .022, .02), 'dark', 'ckp', rot=((1, 0, 0), -18), bevel=.004, anim=A)
    cyl('pedarm%d' % s, (s*.30, -.72, 2.50), (s*.30, -.96, 2.42), .018, 'grey', 'ckp', anim=A)
# ---- stick
SP = (0, -.95, 4.28)
A = [rot(SP, (1, 0, 0), [(-1, -13), (1, 13)], I2+'controls/yoke_pitch_ratio'), rot(SP, (0, 0, 1), [(-1, 15), (1, -15)], I2+'controls/yoke_roll_ratio')]
m = 'ATTR_manip_drag_xy four_arrows 0.2 0.2 -1 1 1 -1 %scontrols/yoke_roll_ratio %scontrols/yoke_pitch_ratio Control stick' % (I2, I2)
lathe('boot', (0, FLOOR, 4.28), (0, 1, 0), [(0, .17), (.02, .17), (.05, .13), (.075, .135), (.10, .09), (.125, .095), (.16, .045)], 'black', 'ckp', n=28, sharp=60)
tube('stick', [(0, -.93, 4.28), (0, -.70, 4.28), (0, -.52, 4.31), (0, -.40, 4.35)], .026, 'metal', 'ckp', anim=A, manip=m)
rows = []
for t, rx_, rz in ((0, .032, .036), (.02, .040, .046), (.07, .038, .050), (.13, .036, .043), (.19, .038, .046), (.24, .044, .054), (.285, .044, .056), (.31, .032, .042)):
    cy, cz = -.42+t*.97, 4.345+t*.24
    rows.append([(rx_*math.cos(q), cy, cz+rz*math.sin(q)) for q in np.linspace(0, 2*math.pi, 20, False)])
grid('grip', rows, 'black', 'ckp', closed=True, caps=True, sharp=60, anim=A, manip=m)
cyl('trimhat', (0, -.135, 4.44), (0, -.110, 4.455), .015, 'metal', 'ckp', anim=A, manip='ATTR_manip_command_switch_up_down up_down sim/flight_controls/pitch_trim_down sim/flight_controls/pitch_trim_up Pitch trim')
cyl('apdisc', (-.022, -.165, 4.478), (-.024, -.160, 4.492), .011, 'red', 'ckp', anim=A, manip=cmdb('sim/autopilot/servos_off_any', 'Autopilot disconnect'))
# ---- compass on the glareshield
cx, cy, cz = 0, dash_y(0, 3.05)+.075, 3.05
box('comp_foot', (cx, cy-.062, cz), (.10, .04, .10), 'bezel', 'int', bevel=.01)
box('comp_top', (cx, cy+.050, cz), (.13, .022, .12), 'bezel', 'int', bevel=.008); box('comp_bot', (cx, cy-.045, cz), (.13, .020, .12), 'bezel', 'int', bevel=.008)
box('comp_back', (cx, cy, cz-.055), (.13, .10, .012), 'bezel', 'int', bevel=.004)
for s in (-1, 1): box('comp_s%d' % s, (cx+s*.060, cy, cz), (.010, .10, .12), 'bezel', 'int', bevel=.003)
im = Image.new('RGBA', (1080, 64), (12, 12, 13, 255)); d = ImageDraw.Draw(im)
for h in range(0, 360, 10):
    X = ((-h+180) % 360)*3; d.line((X, 44 if h % 30 else 36, X, 64), WHT, 3)
    if h % 30 == 0:
        t = {0: 'N', 90: 'E', 180: 'S', 270: 'W'}.get(h, str(h//10))
        for o in (-1080, 0, 1080): d.text((X+o, 18), t, WHT, font=font(32), anchor='mm')
uv = alloc(im, im); bm = bmesh.new(); lay = bm.loops.layers.uv.new('UV'); N = 48; r = .048
V = [[bm.verts.new(B((cx+r*math.sin(2*math.pi*(i/N-.5)), cy+dy, cz+r*math.cos(2*math.pi*(i/N-.5))))) for i in range(N+1)] for dy in (-.026, .032)]
for i in range(N):
    fc = bm.faces.new((V[0][i], V[0][i+1], V[1][i+1], V[1][i]))
    for l, (a, b) in zip(fc.loops, ((i, 0), (i+1, 0), (i+1, 1), (i, 1))): l[lay].uv = (uv[0]+(uv[2]-uv[0])*a/N, uv[1]+(uv[3]-uv[1])*b)
finish('comp_card', bm, 'white', 'int', sharp=180, recalc=False, decal=True, anim=[rot((cx, cy, cz), (0, 1, 0), [(0, 0), (360, 360)], I2+'gauges/indicators/compass_heading_deg_mag')])
box('comp_lub', (cx, cy, cz+.055), (.003, .08, .003), 'orange', 'int', bevel=0)

# ---- tablet on an arm over the right knee, plugins/DenzyTablet draws the picture. Held up in front of the pilot when denzy/tablet/held is 1
DT = 'denzy/tablet/'; EYE = Vector((0, 1.40, 5.20)); TC, TH = Vector((.36, -.17, 3.83)), Vector((.05, 1.10, 3.92)); TSW, TSH = .62, .434
def facing(c):
    d = (EYE-c).normalized(); r = Vector((0, 1, 0)).cross(d).normalized(); return Matrix((r, d.cross(r), d)).transposed()        # columns: right, up, towards the eye
R0 = facing(TC); q = (facing(TH) @ R0.transposed()).to_quaternion(); ax, an = q.axis, math.degrees(q.angle)
IN = [hide(0, 0, DT+'working'), hide(1, 1, DT+'away')]; ARM_ = [hide(0, 0, DT+'working')]; HELD = IN+[trans([(0, (0, 0, 0)), (1, tuple(TH-TC))], DT+'held'), rot(tuple(TC), tuple(ax), [(0, 0), (1, an)], DT+'held')]
tb = lambda x, y, z: tuple(TC+R0 @ Vector((x, y, z)))
def slab(name, w, h, prof, r, mat, dx=0, **k):
    rows = []
    for z, ins in prof:
        row = []
        for qx, qy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
            for a in (0, 22, 45, 68, 90): row.append(tb(dx+qx*(w/2-r)+(r-ins)*math.cos(rad(a0+a)), qy*(h/2-r)+(r-ins)*math.sin(rad(a0+a)), z))
        rows.append(row)
    return grid(name, rows, mat, 'int', closed=True, caps=True, sharp=40, **k)
m = cmdb(DT+'hold', 'Tablet: hold it up / put it back')
slab('tab_case', .74, .50, [(-.020, .014), (-.014, .003), (-.010, 0), (.008, 0), (.013, .003), (.014, .008)], .035, 'black', dx=.012, anim=HELD, manip=m)
lathe('tab_btn', tb(.349, 0, .013), tuple(R0 @ Vector((0, 0, 1))), [(0, .019), (.004, .018), (.005, .014), (.003, 0)], 'metal', 'int', n=24, anim=HELD, manip=m)
quad('tab_scr', tb(0, 0, .0148), tuple(R0.col[0]), tuple(R0.col[1]), TSW, TSH, (0, 0, 800/1024, 560/1024), 'int', light=DT+'brightness', anim=HELD)
# holder and arm stay on the console
slab('tab_plate', .20, .16, [(-.036, .006), (-.032, 0), (-.022, 0)], .02, 'dark', anim=ARM_)
slab('tab_dock', .22, .18, [(-.022, .004), (-.018, 0), (-.012, 0), (-.008, .004)], .02, 'black', anim=ARM_+[hide(0, 0, DT+'away')], manip=cmdb(DT+'remove', 'Put the tablet back'))      # the empty holder
lathe('tab_ball', tb(0, 0, -.062), tuple(R0 @ Vector((0, 0, 1))), [(0, 0), (.003, .014), (.012, .022), (.022, .014), (.028, .018)], 'metal', 'int', n=20, anim=ARM_)
tube('tab_arm', [tb(0, 0, -.058), tb(.02, -.03, -.11), (.53, -.30, 3.79), (.66, -.27, 3.84), (.735, -.20, 3.86), (.775, -.13, 3.86), (.80, YCN+.02, 3.86)], .016, 'black', 'int', n=12, anim=ARM_)
box('tab_clamp', (.79, YCN+.012, 3.86), (.075, .024, .10), 'dark', 'int', bevel=.006, anim=ARM_); cyl('tab_screw', (.79, YCN+.022, 3.86), (.79, YCN+.045, 3.86), .016, 'metal', 'int', n=12, anim=ARM_)

exec(open(HERE+'/extras.py').read())
exec(open(HERE+'/cabin.py').read())
exec(open(HERE+'/finish.py').read())
