# Fog and frost on the glass, dirt and insects, rings around the sun in the scratched plastic, exhaust smoke (exec'ed by finish.py).
# plugins/DenzyTablet/src/looks.h decides how much of each there is and tells it in denzy/looks/*
LK = 'denzy/looks/'
def wsave(a, name): Image.fromarray((np.clip(a, 0, 1)*255+.5).astype(np.uint8)).save(OUT+'/'+name, compress_level=9)
def fbm(h, w, f, seed, oct_=4):
    r = np.random.default_rng(seed); a = np.zeros((h, w), np.float32); s = 0
    for i in range(oct_):
        n_ = r.random((max(2, int(f*2**i*h/w))+1, max(2, int(f*2**i))+1)).astype(np.float32)
        a += np.asarray(Image.fromarray(n_).resize((w, h), Image.BICUBIC))*.5**i; s += .5**i
    return a/s
class Obj:
    def __init__(o): o.V, o.I, o.B = [], [], []
    def mesh(o, P, N_, UV, F, uv=lambda u, v: (u, v)):
        b, s = len(o.V), len(o.I); o.V += ['VT %.4f %.4f %.4f %.3f %.3f %.3f %.4f %.4f' % (*[c*FT for c in p], *n_, *uv(*t)) for p, n_, t in zip(P, N_, UV)]
        for f in F: o.I += [b+f[0], b+f[2], b+f[1]]+([b+f[0], b+f[3], b+f[2]] if len(f) == 4 else [])
        o.B.append('TRIS %d %d' % (s, len(o.I)-s))
    def write(o, name, head): open(OUT+'/'+name, 'w').write('\n'.join(['A', '800', 'OBJ', '', *head, 'POINT_COUNTS %d 0 0 %d' % (len(o.V), len(o.I)), '']+o.V+['IDX %d' % i for i in o.I]+['']+o.B)+'\n')
def anim_open():
    p = [c*FT for c in OPEN[1]]; k = [-c for c in p]
    return ['ANIM_trans %s %s 0 0 none' % (fm(p), fm(p)), 'ANIM_rotate_begin %s %s' % (fm(OPEN[2]), OPEN[4])]+['ANIM_rotate_key %g %g' % tuple(q) for q in OPEN[3]]+['ANIM_rotate_end', 'ANIM_trans %s %s 0 0 none' % (fm(k), fm(k))]

# ---- fog and frost: the glass, unfolded from the roof line like for the rain. u across from sill to sill, v from the nose to the tail
def glass(za, zb, n_, m_, ins, out):
    S_ = stations(za, zb, n_); P = [[Vector(canopy(z, 180-180*j/m_, ins)) for j in range(m_+1)] for z in S_]; V_, N_, T_, F = [], [], [], []
    for i, r in enumerate(P):
        for j, p in enumerate(r):
            a = P[min(i+1, n_)][j]-P[max(i-1, 0)][j]; b = r[min(j+1, m_)]-r[max(j-1, 0)]; q = a.cross(b); q = q.normalized() if q.length > 1e-9 else Vector((0, 1, 0))
            if (q.dot(p-Vector((0, .4, p.z))) > 0) != out: q = -q
            V_.append(tuple(p)); N_.append(tuple(q)); T_.append((j/m_, 1-(S_[i]-Zf)/(Zaft-Zf)))
    for i in range(n_):
        for j in range(m_):
            q = [i*(m_+1)+j, i*(m_+1)+j+1, (i+1)*(m_+1)+j+1, (i+1)*(m_+1)+j]; c = (P[i][j+1]-P[i][j]).cross(P[i+1][j+1]-P[i][j]); f = P[i][j]-Vector((0, .4, P[i][j].z))
            F.append(q if (c.dot(f) > 0) == out else q[::-1])            # counterclockwise from the side it is seen, mesh() turns it for X-Plane
    return V_, N_, T_, F
# whatever is drawn later has to be nearer to the eye, or the glass before it hides it: insects, frost, fog. Inside they sit in front of the inner glass, outside on top of the outer one
def glasslevels(name, tex, n_, cols, dref, step):
    o = Obj(); rows = n_//cols; e = .002
    for k in range(n_):
        c, r = k % cols, k//cols; uv = lambda u, v: ((c+e+(1-2*e)*u)/cols, 1-(r+1-e-(1-2*e)*v)/rows); o.B += ['ANIM_begin', 'ANIM_hide -1 %d %s' % (k, LK+dref), 'ANIM_hide %d 99 %s' % (k+2, LK+dref)]
        for out in (False, True): o.mesh(*glass(Zf+.002, Zbow-.03, 26, 28, (-.002 if out else .006)+(-.003 if out else .003)*step, out), uv)
        o.B += ['ANIM_begin']+anim_open()
        for out in (False, True): o.mesh(*glass(Zbow+.03, Zaft-.03, 20, 28, (-.002 if out else .006)+(-.003 if out else .003)*step, out), uv)
        o.B += ['ANIM_end', 'ANIM_end']
    o.write(name, ['TEXTURE '+tex, 'GLOBAL_specular 0.0', 'GLOBAL_no_shadow'])
def tiles(fs, cols): return np.vstack([np.hstack(fs[i:i+cols]) for i in range(0, len(fs), cols)])
G = 512; gy, gx = np.mgrid[0:G, 0:G]/G; sill = np.minimum(gx, 1-gx)*2; front = 1-gy         # rows go from the tail (0, v=0 is the bottom) ... the picture is flipped: top row is v=1, the nose
nose = 1-gy; F_ = []
wet = .50*fbm(G, G, 4, 11, 2)+.10*fbm(G, G, 22, 12, 2)+.40*(1-np.exp(-((gx-.5)/.34)**2-(gy/.36)**2)); wet = np.argsort(np.argsort(wet, None)).reshape(G, G)/(G*G)       # the air from under the windshield clears the front first
for k in range(1, 9):
    a = smooth(.84-k/8, 1.20-k/8, wet); t = np.dstack([np.broadcast_to((.87, .90, .92), (G, G, 3)), a*(.28+.60*k/8)*(.92+.08*fbm(G, G, 120, 13, 1))]); F_.append(t)
wsave(tiles(F_, 4), 'fog.png'); glasslevels('fog.obj', 'fog.png', 8, 4, 'fog', 3)
G = 1024; gy, gx = np.mgrid[0:G, 0:G]/G; sill = np.minimum(gx, 1-gx)*2; bow = abs(gy-(Zbow-Zf)/(Zaft-Zf)); edge = np.minimum(np.minimum(sill*.9, bow*3.2), np.minimum(gy, 1-gy)*3.2)
rg = np.random.default_rng(5); im = Image.new('L', (G*2, G*2), 0); dr = ImageDraw.Draw(im)
def fern(x, y, a, L_, w):                                   # an ice feather: a stem with shorter and shorter twigs at 60 degrees
    x1, y1 = x+L_*math.cos(a), y+L_*math.sin(a); dr.line([(x, y), (x1, y1)], fill=int(110+90*w), width=max(1, round(w*2.4)))
    if L_ > 26:
        for t in np.arange(.12, .95, 13/L_):
            for s in (-1, 1): fern(x+(x1-x)*t, y+(y1-y)*t, a+s*1.05, L_*.42*(1-t)+4, w*.62)
for _ in range(620):
    x, y = rg.uniform(0, 2*G, 2); fern(x, y, rg.uniform(0, 6.283), rg.uniform(40, 170), 1)
ice = np.asarray(im.resize((G, G), Image.LANCZOS))/255.; F_ = []; cl = fbm(G, G, 7, 6); fine = fbm(G, G, 260, 7, 1)
for k, (lo, hi, top) in enumerate(((.02, .20, .55), (.10, .42, .68), (.30, .85, .80), (1.2, 2.2, .90))):
    m_ = 1-smooth(lo, hi, edge+.42*(cl-.5)); a = m_*(.30+.10*k+.55*ice+.12*(fine-.5)); F_.append(np.dstack([np.broadcast_to((.88, .92, .96), (G, G, 3))*(.80+.20*ice)[..., None], np.clip(a, 0, top)]))
wsave(tiles(F_, 2), 'frost.png'); glasslevels('frost.obj', 'frost.png', 4, 2, 'frost', 2)

# ---- dirt: thin shells over the paint. Left half of the picture is dust, right half insects; four steps, each on top of the one before: fuselage and wing/tail strips
HW, HH = 1024, 256; A = np.zeros((2048, 2048, 4), np.float32); yy, xx = np.mgrid[0:HH, 0:HW]; xx = xx/HW; yy = 1-yy/HH
def splats(seed, n_, dens, mx, my):
    """insects: small dark spots. dens(u, v) 0..1 where they hit; mx, my: mm in one picture dot"""
    r = np.random.default_rng(seed); q_ = 4; im = Image.new('RGBA', (HW*q_, HH*q_), (45, 36, 20, 0)); d = ImageDraw.Draw(im); k = 0
    while k < n_:
        u, v = r.random(2)
        if r.random() > dens(u, v): continue
        k += 1; x, y = u*HW*q_, (1-v)*HH*q_; c = [(52, 40, 20), (92, 78, 26), (30, 24, 18), (100, 86, 52)][r.integers(4)]; s = r.uniform(.9, 2.4)
        for _ in range(r.integers(2, 6)): q = r.normal(0, s*.9, 2); z_ = s*r.uniform(.4, 1); d.ellipse([x+(q[0]-z_)*q_/mx, y+(q[1]-z_)*q_/my, x+(q[0]+z_)*q_/mx, y+(q[1]+z_)*q_/my], fill=(*c, int(r.uniform(150, 240))))
    return np.asarray(im.resize((HW, HH), Image.BOX))/255.
for k in range(4):
    r0 = k*512; dirt = np.array((.34, .235, .15)); n1 = fbm(HH, HW, 9, 20+k); n2 = fbm(HH, HW, 90, 40+k, 3)
    # fuselage: u nose to tail, v 0 belly .. 1 top. Thrown up behind the nose wheel (z 2) and by the main wheels (z 5.5)
    z = xx*12; low = 1-smooth(.02, .52+.10*k*.3, yy+.22*(n1-.5)); th = .45+.55*smooth(1.7, 2.6, z); a = low*th*(.35+.65*smooth(.30, .75, n2))
    A[r0:r0+HH, :HW] = np.dstack([np.broadcast_to(dirt, (HH, HW, 3))*(.8+.4*n1)[..., None], np.clip(a*.40, 0, 1)])
    # wings: u root to tip, v 0..1 round from the lower back edge over the front (.5) to the upper back edge
    wh = np.exp(-((xx*7.5-2.55)/1.1)**2); under = 1-smooth(.40, .52, yy); a = under*(.25+.9*wh*(1-smooth(.12, .42, yy)))*(.3+.7*smooth(.3, .75, n2))+(1-under)*.16*smooth(.35, .75, n1)
    A[r0+HH:r0+512, :HW] = np.dstack([np.broadcast_to(dirt, (HH, HW, 3))*(.8+.4*n1)[..., None], np.clip(a*.45, 0, 1)])
    A[r0:r0+HH, HW:] = splats(60+k, 45+20*k, lambda u, v: math.exp(-(u/.30)**2)*(1 if v > .12 else .4), 1.5, 3.7)            # fuselage and windshield: u 0..1 is the first 5 ft
    A[r0+HH:r0+512, HW:] = splats(80+k, 80+35*k, lambda u, v: math.exp(-((v-.5)/.06)**2), 2.2, 3.2)
wsave(A, 'dirt.png'); D_ = Obj(); T2 = bpy.context.evaluated_depsgraph_get()
def shells(kind):
    """copies of the painted parts, 1.5 mm off the paint: points, normals, picture places, faces. kind 0 fuselage, 1 wing and tail"""
    for ob in by('ext'):
        x = meta(ob)
        if x['anim'] or x['decal'] or x['mat'] not in (('fuse',), ('wing', 'tail'))[kind]: continue
        me = ob.data; me.calc_loop_triangles(); cn = me.corner_normals; yield ob, me, cn, [pm(v.co) for v in me.vertices]
def wingplace(p, tail):
    X = abs(p[0])
    if tail and X < .25 and p[1] > .35: s = p[1]; le = 9.5+.268*(s-.5)+.1035*(s-.5); ch = 2-.4141*(s-.5); side = .5+.5*(1 if p[0] > 0 else -1)*max(0, (p[2]-le)/max(ch, .3)); return s/7.5, side      # fin: both sides
    if tail: le = 10+.1763*(X-.3)-.25*(1.7-.21*(X-.3)); ch = 1.7-.21*(X-.3); mid = .10
    else: ch = 3-.2251*(X-.71) if X < 4.7076 else 2.1-.32*(X-4.7076); le = 4.4+.0349*(X-.71)-.25*ch; mid = -.62+(X-.71)*.0875
    f = min(1, max(0, (p[2]-le)/max(ch, .3))); return X/7.5, .5+(.5 if p[1] > mid else -.5)*f
def ring_v(p): return (math.degrees(math.atan2(p[1]+.05, abs(p[0])))+90)/180
for side_, dref in ((0, 'dust'), (1, 'bugs')):
    for k in range(4):
        o = D_; o.B += ['ANIM_begin', 'ANIM_hide -1 %d %s' % (k, LK+dref)]; r0 = k*.25; first = len(o.B)
        for kind in (0, 1):
            Pn, Nn, Tn, Fn, ID_ = [], [], [], [], {}
            for ob, me, cn, co in shells(kind):
                tail = meta(ob)['mat'] == 'tail'
                for t in me.loop_triangles:
                    q = [co[me.loops[l].vertex_index] for l in t.loops]; PL_ = []
                    if kind == 0: PL_ = [((p[2]/5 if side_ else p[2]/12), ring_v(p)) for p in q]
                    else: PL_ = [wingplace(p, tail) for p in q]
                    if side_ and (min(p[2] for p in q) > 4.6 if kind == 0 else min(abs(a[1]-.5) for a in PL_) > .14): continue       # insects only in front
                    if not side_ and kind == 0 and min(a[1] for a in PL_) > .75: continue
                    if side_ and kind == 1: PL_ = [(a, .5+(b-.5)*2.2) for a, b in PL_]        # the front edge gets the whole strip
                    f = []
                    for l, p, a in zip(t.loops, q, PL_):
                        nr_ = xp(cn[l].vector); key = (*[round(c, 5) for c in p], *[round(c, 3) for c in nr_], round(a[0], 4), round(a[1], 4))
                        if key not in ID_: ID_[key] = len(Pn); Pn.append([c+n_*.005 for c, n_ in zip(p, nr_)]); Nn.append(nr_); Tn.append(a)
                        f.append(ID_[key])
                    Fn.append(f)
            uv = lambda u, v, kd=kind: ((side_+min(.998, max(.002, u)))/2, 1-(r0+.125*kd+.125*(1-min(.99, max(.01, v)))))
            o.mesh(Pn, Nn, Tn, Fn, uv)
        if side_:
            for out in (True, False):
                P_, N_, PL_, F = glass(Zf+.002, Zbow-.03, 26, 28, -.005 if out else .009, out); o.mesh(P_, N_, [((p[2]-2.0)/5, .15+.8*t[0]) for p, t in zip(P_, PL_)], F, lambda u, v: ((1+min(.998, max(.002, u)))/2, 1-(r0+.125*(1-v))))
        o.B.append('ANIM_end')
D_.write('dirt.obj', ['TEXTURE dirt.png', 'GLOBAL_specular 0.05', 'GLOBAL_no_shadow'])

# ---- rings of light in the scratches: a disc 1.3 m from the eye toward the sun
n = 1024; yy, xx = np.mgrid[0:n, 0:n]; xx = (xx-n/2+.5)/(n/2); yy = (yy-n/2+.5)/(n/2); rr = np.hypot(xx, yy); im = Image.new('L', (n*2, n*2), 0); dr = ImageDraw.Draw(im); rg = np.random.default_rng(9)
for _ in range(1500):       # scratches run every way, only the bits that lie across the light shine: short arcs around the sun
    r_ = n*(.05+.93*rg.random()**.8); a = rg.uniform(0, 360); L_ = rg.uniform(3, 22)*(1-.6*r_/n); cx, cy = rg.normal(n, 6, 2); dr.arc([cx-r_, cy-r_, cx+r_, cy+r_], a, a+L_, fill=int(rg.uniform(40, 220)), width=1)
arc = np.asarray(im.resize((n, n), Image.LANCZOS))/255.; fall = np.exp(-(rr/.24)**1.2)*(1-smooth(.85, .99, rr)); a = np.clip(arc*fall*.55+.10*np.exp(-(rr/.20)**1.5)*(1-smooth(.8, .98, rr)), 0, 1)
wsave(np.dstack([np.ones((n, n, 3)), a]), 'sunring.png'); wsave(np.broadcast_to((1, .95, .84), (n, n, 3)), 'sunring_LIT.png')
o = Obj(); R_ = .80/FT; o.B += ['ANIM_begin', 'ANIM_hide -1 0.01 '+LK+'glare', 'ATTR_light_level 0 1 '+LK+'glare']
for i, c in enumerate('xyz'): o.B += ['ANIM_trans_begin %sglare_%s' % (LK, c)]+['ANIM_trans_key %d %s' % (v, fm([v*(i == j) for j in range(3)])) for v in (-9, 9)]+['ANIM_trans_end']
o.B += ['ANIM_rotate_begin 0 1 0 '+LK+'glare_heading', 'ANIM_rotate_key -180 180', 'ANIM_rotate_key 180 -180', 'ANIM_rotate_end', 'ANIM_rotate_begin 1 0 0 '+LK+'glare_pitch', 'ANIM_rotate_key -90 -90', 'ANIM_rotate_key 90 90', 'ANIM_rotate_end']
o.mesh([(-R_, -R_, 0), (R_, -R_, 0), (R_, R_, 0), (-R_, R_, 0)], [(0, 0, 1)]*4, [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2, 3)]); o.B.append('ANIM_end')
o.write('sunring.obj', ['TEXTURE sunring.png', 'TEXTURE_LIT sunring_LIT.png', 'GLOBAL_specular 0.0', 'GLOBAL_no_shadow'])

# ---- exhaust smoke
n = 256; yy, xx = np.mgrid[0:n, 0:n]; rr = np.hypot(xx-n/2+.5, yy-n/2+.5)/(n/2); a = np.clip((1-rr)*1.5, 0, 1)**1.4*np.clip(.25+1.3*(fbm(n, n, 5, 3, 5)-.18), 0, 1); wsave(np.dstack([np.ones((n, n, 3)), a]), 'smoke.png')
def curve_(name, keys, mode='LINEAR', slots=()): return [name]+sum([[('SLOT %d' % sl) if sl else None, 'INTERP_MODE '+md]+['\t'+'\t'.join('%.6f' % v for v in q) for q in ks] for sl, md, ks in ([(0, mode, keys)]+list(slots))], [])+['END_KEYFRAME_TABLE']
two = lambda *v: [(0, *v), (1, *v)]; dref = LK+'smoke'
PS = ['A', '1000', 'PARTICLE_SYSTEM', '', ' TEXTURE smoke.png', 'PARTICLE', ' NAME puff', ' MAX_PARTICLES 1500', ' BILLBOARD_MODE BILLBOARD', ' BLEND_MODE BLEND', ' TEX_CELLS_X 1', ' TEX_CELLS_Y 1', ' ANIM_CELL_START 0', ' ANIM_CELL_COUNT 1', ' ANIM_CELL_REPEAT 1', ' ANIM_CELL_RANDOM 0']
PS += curve_('ANIM_CELL_KF', [(0, 0), (1, 1)])+curve_('SIZE_CURVE', [(0, .12), (.2, .45), (1, 1.7)])+curve_('ALPHA_CURVE', [(0, 0), (.04, 1), (.35, .55), (1, 0)])+curve_('LENGTH_CURVE', two(0))+[' DIFFUSE 0.900000', ' AMBIENT 0.600000']
PS += curve_('EMISSIVE', two(.01))+curve_('TINT', [(0, .80, .83, .90), (1, .92, .94, .97)])+curve_('GRAVITY_CURVE', two(-.03))+curve_('TURBULENCE', [(0, .02), (1, .12)])+curve_('DRAG_CURVE', [(0, .5), (1, .9)])+curve_('SPIN_CURVE', two(.1))+curve_('ELASTICITY', two(0))+[' COLLISION_MODE NONE', 'END_PARTICLE']
PS += ['EMITTER', ' NAME exhaust_puff', ' EMIT_MODE STREAM', 'SUB_EMITTER', ' PARTICLE_TYPE 0', 'EMIT_RATE', 'SLOT 1', 'INTERP_MODE LINEAR', '\t0.000000\t0.000000\t0.000000', '\t0.030000\t8.000000\t12.000000', '\t1.000000\t80.000000\t110.000000', 'END_KEYFRAME_TABLE']
PS += curve_('INITIAL_SPEED', two(2.0, 3.5))+curve_('ROTATION_SPEED', two(-20, 20))+curve_('INITIAL_HEADING', two(-9, 9))+curve_('INITIAL_PITCH', two(-9, 9))
for k in ('DX', 'DY', 'DZ', 'DLON', 'DLAT'): PS += curve_(k, two(0, 0))
PS += curve_('INITIAL_ROTATION', two(-180, 180))+curve_('INITIAL_SIZE', two(.8, 1.5))+['INITIAL_ALPHA', 'SLOT 1', 'INTERP_MODE LINEAR', '\t0.000000\t0.200000\t0.300000', '\t1.000000\t1.600000\t2.200000', 'END_KEYFRAME_TABLE']+curve_('TIME_TO_LIVE', two(1.6, 3.2))+['END_SUB_EMITTER', 'DATAREFS 2', 'DREF ', 'DREF '+dref, 'END_EMITTER', 'DATAREFS 2', 'DREF ', 'DREF '+dref, 'END_PARTICLE_SYSTEM']
open(OUT+'/smoke.pss', 'w').write('\n'.join(l for l in PS if l is not None)+'\n')
open(OUT+'/smoke.obj', 'w').write('\n'.join(['A', '800', 'OBJ', '', 'TEXTURE', 'PARTICLE_SYSTEM smoke.pss', 'POINT_COUNTS 0 0 0 0', '']+['EMITTER exhaust_puff %s 180 -30 0 %d' % (fm([c*FT for c in (s*.43, -1.09, 2.05)]), i) for i, s in enumerate((-1, 1))])+'\n')
