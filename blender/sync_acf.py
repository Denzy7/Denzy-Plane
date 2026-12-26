"""Makes the Plane Maker model in DenzyPlane2.acf follow the 3D model: fuselage sections from the body lines in
build.py, and the resting height and pitch from the gear.   python3 blender/sync_acf.py [--write]"""
import math, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ACF = os.path.join(os.path.dirname(HERE), 'DenzyPlane2.acf')
def between(path, a, b):
    t = open(os.path.join(HERE, path)).read(); i = t.index(a); return t[i:t.index(b, i)]
exec(between('lib.py', 'def pchip', '# -----'))
rad = math.radians
exec(between('build.py', 'Z  = [', '# ====='))
raw = open(ACF, newline='').read(); L = {m[1]: m[2] for m in re.finditer(r'^P (\S+) ([^\r\n]*)', raw, re.M)}
new = {}
num = lambda k: float(L[k])

# ---- fuselage: 20 stations of 18 points, top centre down the right side, then up the left
ST = [0, .10, .30, .7, 1.3, 2.0, 2.6, 3.1, 3.6, 4.2, 4.9, 5.6, 6.2, 6.8, 7.5, 8.3, 9.2, 10.3, 11.4, 12]
def side(z):
    """right half of the outline, evenly spaced points from top to bottom"""
    r = rail(z); p = [canopy(z, 90*(1-i/60)) for i in range(60)] if Zf < z < Zr else []
    p = np.array([q[:2] for q in p+[body(z, r-(r+90)*i/60) for i in range(61)]])
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    return [(float(np.interp(t, d, p[:, 0])), float(np.interp(t, d, p[:, 1]))) for t in np.linspace(0, d[-1], 9)]
area = lambda P: abs(sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(P, P[1:]+P[:1])))/2
B = '_part/56/'
def old_area():
    s, r = int(L[B+'_s_dim']), int(L[B+'_r_dim'])
    return max(area([(num(B+f'_geo_xyz/{i},{j},0'), num(B+f'_geo_xyz/{i},{j},1')) for j in range(r)]) for i in range(s))
big = 0
for i, z in enumerate(ST):
    h = side(z); P = h+[(-x, y) for x, y in h[::-1]]; big = max(big, area(P))
    for j, (x, y) in enumerate(P):
        for k, v in enumerate((x, y, z)): new[B+f'_geo_xyz/{i},{j},{k}'] = f'{v:.9f}'
new[B+'_s_dim'], new[B+'_r_dim'] = '20', '18'
# the drag figure was tuned in flight for the frontal area it had: keep area times coefficient
cd = num(B+'_part_cd')*old_area()/big; new[B+'_part_cd'] = f'{cd:.9f}'
print(f'frontal area {old_area():.2f} -> {big:.2f} sq ft, cd {num(B+"_part_cd"):.4f} -> {cd:.4f}')

# ---- gear: at full weight the wheels stand where the leg lengths put them (X-Plane adds the static deflection to an unloaded leg)
for i, xw, sw in ((0, 0, .065), (1, -2.505, .075), (2, 2.505, .075)): new[f'_gear/{i}/_gear_x'] = f'{xw:.9f}'; new[f'_gear/{i}/_tire_swidth'] = f'{sw:.9f}'      # tyres as drawn by gear() in build.py
def gear(i):
    g = lambda n: num(f'_gear/{i}/_{n}'); a = rad(g('lonE')); return g('gear_y')-g('leg_len')*math.cos(a)-g('tire_radius'), g('gear_z')-g('leg_len')*math.sin(a), g('scon')
(a, nz, ns), (b, mz, ms) = gear(0), gear(1); W, cy, cz = num('acf/_m_max'), num('acf/_cgY'), num('acf/_cgZ')
th = math.atan((b-a)/(mz-nz)); s = lambda y, z: z*math.cos(th)+y*math.sin(th); fn = (s(b, mz)-s(cy, cz))/(s(b, mz)-s(a, nz))
h = (cy-a-(b-a)*(cz-nz)/(mz-nz))*math.cos(th)
new['acf/_h_eqlbm'], new['acf/_the_eqlbm'] = f'{h:.9f}', f'{math.degrees(th):.9f}'
for i in range(3): new[f'_gear/{i}/_stat_def'] = f'{(1-fn)/2*W/ms if i else fn*W/ns:.9f}'; new[f'_gear/{i}/_gear_load_fraction'] = f'{(1-fn)/2 if i else fn:.9f}'
print(f'rests {h:.3f} ft high, nose {"up" if th > 0 else "down"} {abs(math.degrees(th)):.2f} deg, nose wheel carries {fn:.0%}')

if '--write' in sys.argv:
    seen = set()
    def sub(m):
        if m[1] in new: seen.add(m[1]); return f'P {m[1]} {new[m[1]]}'
        return m[0]
    raw = re.sub(r'^P (\S+) ([^\r\n]*)', sub, raw, flags=re.M); assert seen == set(new), set(new)-seen
    open(ACF, 'w', newline='').write(raw); print('written')
