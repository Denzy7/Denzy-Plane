# executed from build.py: the pilot (layer 'pil') and what stands around the parked plane (layer 'gnd'). Both end up in objects/extras.obj
XB, XR, XK, XG = I2+'electrical/battery_on[0]', F2+'engines/engine_is_burning_fuel[0]', I2+'controls/parking_brake_ratio', 'sim/flightmodel/position/groundspeed'
# parked: battery and engine off, parking brake on, standing still. Then the covers are on and nobody is in the seat
# the tablet can put them out or away by hand (1 / -1, see plugins/DenzyTablet). Without the plugin that is 0 and only the rules above count
HAND = lambda n: [show(.5, 1.5, 'denzy/ground/by_hand/'+n), hide(-1.5, -.5, 'denzy/ground/by_hand/'+n)]
AUTO = [show(-9, 9, XB), hide(1, 9, XB), hide(1, 9, XR), hide(-1, .5, XK), hide(.5, 9999, XG)]
CHK, TIE, PCO, PLU, TOW = (AUTO+HAND(n) for n in ('chocks', 'tiedowns', 'pitot_cover', 'inlet_plugs', 'towbar'))
ABOARD = [hide(-9, 9, XB), show(1, 9, XB), show(1, 9, XR), show(-1, .5, XK), show(.5, 9999, XG)]+HAND('pilot'); FACE = ABOARD+[trans([(0, (0, -500, 0)), (1, (0, 0, 0))], 'sim/graphics/view/view_is_external'), trans([(0, (0, 0, 0)), (1, (0, 500, 0))], 'denzy/ground/walking')]
# from the cockpit the body shows, but the head would be in the way: it goes far down, and back up when you walk around the plane (WalkAround)

# ================================================================= PILOT
def blob(name, parts, mat, vox=.010, it=6, ratio=.3, anim=(), cut=None, layer='pil', **k):
    """parts: ('c', a, b, ra, rb) tapered capsule, ('e', centre, radii, pitch deg) ellipsoid; melted into one smooth shape"""
    bm = bmesh.new(); S3 = lambda M: bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1, matrix=M)
    for p in parts:
        if p[0] == 'e':
            c, r_ = p[1], p[2]; S3(Matrix.Translation(B(c)) @ Matrix.Rotation(rad(p[3] if len(p) > 3 else 0), 4, 'X') @ Matrix.Diagonal((r_[0]*FT, r_[2]*FT, r_[1]*FT, 1)))
        else:
            a, b, ra, rb = B(p[1]), B(p[2]), p[3]*FT, p[4]*FT; d = b-a
            for c, r_ in ((a, ra), (b, rb)): S3(Matrix.Translation(c) @ Matrix.Scale(r_, 4))
            bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=ra, radius2=rb, depth=d.length, matrix=Matrix.Translation((a+b)/2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4())
    me = bpy.data.meshes.new('t'); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('t', me); sc_ = bpy.context.scene; sc_.collection.objects.link(o)
    m = o.modifiers.new('r', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = vox*FT/.3048 if False else vox
    m = o.modifiers.new('s', 'SMOOTH'); m.factor = .5; m.iterations = it
    m = o.modifiers.new('d', 'DECIMATE'); m.ratio = ratio
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); bm = bmesh.new(); bm.from_mesh(ev.to_mesh()); ev.to_mesh_clear(); bpy.data.objects.remove(o)
    if cut: bmesh.ops.delete(bm, geom=[f for f in bm.faces if cut(pm(f.calc_center_median()))], context='FACES')
    return finish(name, bm, mat, layer, sharp=180, recalc=False, anim=list(anim), **k)
HEAD = FACE+[rot((0, 1.05, 5.80), (0, 1, 0), [(-1, 32), (0, 0), (1, -32)], I2+'controls/yoke_roll_ratio'), rot((0, 1.05, 5.80), (0, 0, 1), [(-1, 7), (0, 0), (1, -7)], I2+'controls/yoke_roll_ratio'),
    rot((0, 1.05, 5.80), (0, 1, 0), [(0, 0), (4, 0), (4.7, 34), (6.4, 38), (7.2, 0), (11, 0), (11.8, -36), (13.6, -30), (14.4, 0), (19, 0)], 'sim/time/total_running_time_sec', 19),        # looks out left and right
    rot((0, 1.20, 5.72), (1, 0, 0), [(0, 0), (8.5, 0), (9, -13), (10.4, -13), (11, 0), (23, 0)], 'sim/time/total_running_time_sec', 23)]       # and down at the panel
WORN = HEAD+[hide(0, 0, 'denzy/cabin/headset')]
def arm(sh, el, wr, piv, keys, dref):
    """shoulder and elbow angles (about x) that keep the wrist on a lever turning about piv; keys: (value, lever degrees)"""
    v = lambda p: Vector((p[1], p[2])); S, E, W, P = map(v, (sh, el, wr, piv)); a, b = (E-S).length, (W-E).length
    an = lambda q: math.atan2(q.y, q.x); side = math.copysign(1, (E-S).cross(W-S)); up, lo = [], []
    for k, dg in keys:
        c, s = math.cos(rad(dg)), math.sin(rad(dg)); q = W-P; T_ = P+Vector((q.x*c-q.y*s, q.x*s+q.y*c)); d = T_-S; r = min(d.length, (a+b)*.999)
        t = an(d)-side*math.acos(max(-1, min(1, (a*a+r*r-b*b)/(2*a*r)))); e = S+Vector((math.cos(t), math.sin(t)))*a
        w = lambda x: math.degrees((x+math.pi) % (2*math.pi)-math.pi); u = w(t-an(E-S)); f = w(an(T_-e)-an(W-E)); up.append((k, u)); lo.append((k, f-u))
    U = [rot(sh, (1, 0, 0), up, dref)]; return U, U+[rot(el, (1, 0, 0), lo, dref)]
SHO, ELB, ELR = (.52, .74, 5.86), (.70, .06, 5.22), (.68, -.10, 5.36); mx = lambda p: (-p[0], p[1], p[2]); five = lambda lo, hi, a, b: [(lo+(hi-lo)*i/6, a+(b-a)*i/6) for i in range(7)]
RU, RF = arm(SHO, ELR, (0, -.25, 4.39), SP, five(-1, 1, -13, 13), I2+'controls/yoke_pitch_ratio'); SW = rot(SHO, (0, -.83, .56), [(-1, -5.6), (1, 5.6)], I2+'controls/yoke_roll_ratio'); RU = ABOARD+[SW]+RU; RF = ABOARD+[SW]+RF     # the whole arm swings sideways with the stick
THR_ = E_+'throttle_ratio[0]'
LU, LF = arm(mx(SHO), mx(ELB), (-1.045, .19, 4.10), (-1.045, YCN-.10, 4.10), five(0, 1, 28, -28), THR_); LU, LF = ABOARD+LU, ABOARD+LF
blob('p_body', [('e', (0, .46, 5.74), (.47, .44, .25), RC), ('e', (0, .02, 5.52), (.41, .46, .25), RC), ('e', (0, -.36, 5.36), (.40, .24, .28)), ('c', (-.45, .76, 5.88), (.45, .76, 5.88), .15, .15), ('c', (0, .72, 5.86), (0, .98, 5.82), .25, .16)], 'shirt', ratio=.22, anim=ABOARD)
for s, A, e in ((-1, LU, mx(ELB)), (1, RU, ELR)): blob('p_uarm%d' % s, [('c', (s*.52, .74, 5.86), e, .165, .125)], 'shirt', ratio=.22, anim=A)
# the feet stay on the pedals: the leg slides with them (the hips hide that), the knee does the rest
def leg(hip, knee, ank):
    v = lambda p: Vector((p[1], p[2])); S, E, W = map(v, (hip, knee, ank)); a, b = (E-S).length, (W-E).length; an = lambda q: math.atan2(q.y, q.x); side = math.copysign(1, (E-S).cross(W-S)); sl, up, lo = [], [], []
    for i in range(-4, 5):
        d_ = -math.copysign(1, hip[0])*PDT*i/4; S1 = S+Vector((0, d_*(1 if d_ < 0 else .9))); T_ = W+Vector((0, d_)); d = T_-S1; r = min(d.length, (a+b)*.9999)
        t = an(d)-side*math.acos(max(-1, min(1, (a*a+r*r-b*b)/(2*a*r)))); e = S1+Vector((math.cos(t), math.sin(t)))*a; w = lambda x: math.degrees((x+math.pi) % (2*math.pi)-math.pi); u = w(t-an(E-S)); f = w(an(T_-e)-an(W-E))
        sl.append((i/4, (0, 0, S1.y-S.y))); up.append((i/4, u)); lo.append((i/4, f-u))
    U = ABOARD+[trans(sl, PD), rot(hip, (1, 0, 0), up, PD)]; return U, U+[rot(knee, (1, 0, 0), lo, PD)]
blob('p_hips', [('c', (-.16, -.43, 5.36), (.16, -.43, 5.36), .255, .255)], 'jeans', ratio=.25, anim=ABOARD)
for s in (-1, 1):
    HI, KN, AN = (s*.23, -.42, 5.30), (s*.47, -.49, 4.12), (s*.30, -.70, 2.86); AT, AS = leg(HI, KN, AN); PA = ABOARD+[trans([(-1, (0, 0, s*PDT)), (1, (0, 0, -s*PDT))], PD)]
    blob('p_thigh%d' % s, [('c', HI, KN, .215, .150)], 'jeans', ratio=.2, anim=AT); blob('p_shin%d' % s, [('c', KN, AN, .150, .10)], 'jeans', ratio=.2, anim=AS)
    blob('p_shoe%d' % s, [('c', (s*.30, -.80, 2.84), (s*.30, -.70, 2.88), .10, .10), ('c', (s*.30, -.85, 2.86), (s*.30, -.63, 2.66), .085, .10)], 'boots', vox=.009, ratio=.3, anim=PA)
blob('p_farmR', [('c', ELR, (.135, -.19, 4.56), .125, .088)], 'shirt', ratio=.3, anim=RF)
blob('p_farmL', [('c', (-.70, .06, 5.22), (-1.00, .20, 4.42), .125, .088)], 'shirt', ratio=.3, anim=LF)
def hand(name, wrist, palm, grip, s, anim):
    """closed hand: palm beside the grip, four fingers around it, thumb over the top"""
    P = [('c', wrist, palm, .066, .078)]
    for k in range(4):
        dy = .075-.052*k; g = lambda a, r_: (grip[0]+s*r_*math.cos(rad(a)), grip[1]+dy, grip[2]-r_*math.sin(rad(a)))
        P += [('c', g(10, .085), g(75, .080), .029, .028), ('c', g(75, .080), g(140, .074), .028, .025)]
    P.append(('c', (palm[0], palm[1]+.06, palm[2]), (grip[0]-s*.01, grip[1]+.125, grip[2]+.03), .034, .027))
    blob(name, P, 'skin', vox=.0045, it=4, ratio=.22, anim=anim)
hand('p_handR', (.20, -.17, 4.64), (.085, -.23, 4.44), (0, -.25, 4.39), 1, RF)
hand('p_handL', (-1.00, .20, 4.44), (-1.01, .215, 4.20), (-1.045, .19, 4.10), 1, LF)
hd = (0, 1.42, 5.70)
blob('p_neck', [('c', (0, .86, 5.84), (0, 1.22, 5.74), .165, .145)], 'skin', ratio=.3, anim=FACE)
blob('p_face', [('e', hd, (.245, .30, .305)), ('e', (0, 1.27, 5.60), (.190, .17, .215)), ('e', (0, 1.175, 5.485), (.100, .065, .085)), ('c', (0, 1.42, 5.405), (0, 1.315, 5.345), .024, .040),
                ('c', (-.030, 1.300, 5.370), (.030, 1.300, 5.370), .024, .024), ('c', (-.13, 1.475, 5.430), (.13, 1.475, 5.430), .032, .032), ('c', (-.045, 1.232, 5.405), (.045, 1.232, 5.405), .020, .020), ('c', (-.04, 1.205, 5.410), (.04, 1.205, 5.410), .020, .020)]
     +[('e', (s*.125, 1.325, 5.475), (.075, .065, .06)) for s in (-1, 1)], 'skin', vox=.0045, it=5, ratio=.16, anim=HEAD)
blob('p_hair', [('e', (0, 1.42, 5.765), (.258, .255, .270))], 'hair', vox=.007, ratio=.4, anim=HEAD)
rows = []
for k in range(15):         # cap: from the rim up to the button
    r = []
    for j in range(40):
        a = 2*math.pi*j/40; lo = 0
        for _ in range(12): lo = math.asin(max(-1, min(1, (1.535+.10*(5.4-(5.705-.325*math.cos(lo)*math.cos(a)))-1.445)/.315)))
        f = lo+(math.pi/2-.02-lo)*max(0, k-1)/13; g = 1 if k else .955; r.append((.272*g*math.cos(f)*math.sin(a), 1.445+.315*math.sin(f), 5.705-.325*g*math.cos(f)*math.cos(a)))
    rows.append(r)
grid('p_cap', rows, 'cover', 'pil', closed=True, caps=True, sharp=60, anim=HEAD, outward=lambda c: (0, 1.4, 5.705)); lathe('p_button', (0, 1.755, 5.705), (0, 1, 0), [(0, .024), (.010, .020), (.014, 0)], 'cover', 'pil', n=12, anim=HEAD)
rows = []
for k in range(9):
    t = k/8; r = []
    for j in range(17):
        a = rad(-62+124*j/16); r_ = .290+.24*t*max(0, math.cos(a))**.6; r.append((.80*r_*math.sin(a), 1.555-.10*t-.05*(math.sin(a))**2, 5.705-r_*math.cos(a)))
    rows.append(r)
grid('p_brim', [*rows, *[[(x, y-.012, z) for x, y, z in r] for r in rows[::-1]]], 'cover', 'pil', sharp=60, anim=HEAD, outward=lambda c: (0, 1.5, 5.3))
for s in (-1, 1):
    blob('p_lens%d' % s, [('e', (s*.098, 1.405, 5.405), (.082, .062, .024))], 'shades', vox=.0045, it=3, ratio=.35, anim=HEAD); cyl('p_templ%d' % s, (s*.168, 1.420, 5.420), (s*.250, 1.420, 5.62), .009, 'black', 'pil', n=6, anim=HEAD)
    lathe('p_cup%d' % s, (s*.225, 1.385, 5.70), (s, 0, 0), [(0, .10), (.02, .125), (.055, .125), (.085, .105), (.10, .06), (.104, 0)], 'headset', 'pil', n=24, anim=WORN, sharp=50)
    blob('p_ear%d' % s, [('e', (s*.245, 1.40, 5.69), (.030, .070, .045))], 'skin', vox=.003, it=2, ratio=.4, anim=HEAD)
cyl('p_bridge', (-.03, 1.425, 5.392), (.03, 1.425, 5.392), .010, 'black', 'pil', n=6, anim=HEAD)
tube('p_band', [(.300*math.cos(a), 1.40+.385*math.sin(a), 5.70) for a in np.linspace(0, math.pi, 21)], .020, 'headset', 'pil', n=8, anim=WORN)
tube('p_mic', [(-.31, 1.31, 5.66), (-.27, 1.22, 5.48), (-.16, 1.195, 5.375), (-.05, 1.200, 5.345)], .009, 'black', 'pil', n=6, anim=WORN); lathe('p_micb', (-.06, 1.200, 5.345), (1, 0, 0), [(0, .004), (.012, .024), (.05, .024), (.062, .004)], 'black', 'pil', n=12, anim=WORN)
# collar, buttons and shoulder boards make it a shirt
for s in (-1, 1): strip('p_collar%d' % s, [(s*.035, .800, 5.565), (s*.12, .905, 5.600), (s*.185, .965, 5.72), (s*.17, .985, 5.86), (0, .985, 5.985)], .12, .014, (s*.45, 1, -.15), 'shirt2', 'pil', sharp=60, anim=ABOARD)
# belts lie on the shirt
from mathutils.bvhtree import BVHTree
bo = next(o for o in OBJS if o.name == 'p_body'); tr = BVHTree.FromPolygons([v.co for v in bo.data.vertices], [p.vertices[:] for p in bo.data.polygons])
def ontop(x, z):
    h = tr.ray_cast(B((x, 3, z)), Vector((0, 0, -1)))[0]; return pm(h+Vector((0, 0, .008)))
def onshirt(x, y):
    h = tr.ray_cast(B((x, y, 3.5)), Vector((0, -1, 0)))[0]; return pm(h+Vector((0, .009, 0))) if h else None
q = [onshirt(0, y) for y in np.linspace(-.30, .78, 14)]; strip('p_placket', [p for p in q if p], .075, .008, (1, 0, 0), 'shirt2', 'pil', sharp=60, anim=ABOARD)
for y in (-.15, .05, .25, .45, .65): q = onshirt(0, y); lathe('p_btn%d' % (y*100), (q[0], q[1], q[2]-.003), (0, .4, -1), [(0, .013), (.007, .012), (.009, 0)], 'white', 'pil', n=8, anim=ABOARD)
for s in (-1, 1): strip('p_epau%d' % s, [ontop(s*(.25+.27*t), 5.875) for t in np.linspace(0, 1, 6)], .11, .02, (0, 0, 1), 'jeans', 'pil', sharp=60, anim=ABOARD); strip('p_bar%d' % s, [ontop(s*(.42+.03*t), 5.875) for t in (0, 1)], .114, .012, (0, 0, 1), 'white', 'pil', anim=ABOARD)
for s in (-1, 1):
    q = [onshirt(s*(.05+.21*sstep((y+.40)/1.1)), y) for y in np.linspace(-.40, .80, 15)]; q = [p for p in q if p]+[ontop(s*.26, z) for z in (5.78, 5.84, 5.90, 5.97)]+[(s*.22, .88, 6.12)]
    strip('p_sh%d' % s, q, .085, .012, (1, 0, 0), 'belt', 'pil', sharp=60, anim=ABOARD)
    q = [onshirt(s*x, -.40-.05*x) for x in (.02, .12, .22, .32)]; strip('p_lap%d' % s, [p for p in q if p]+[(s*.44, -.46, 5.42), (s*.50, -.60, 5.50)], .09, .012, (0, 1, .2), 'belt', 'pil', sharp=60, anim=ABOARD)
q = onshirt(0, -.40); lathe('p_buckle', (q[0], q[1], q[2]+.01), (0, .1, -1), [(0, .055), (.03, .055), (.038, .042), (.040, 0)], 'metal', 'pil', n=20, anim=ABOARD)

# ================================================================= PARKED
GY = lambda z: -1.907+(z-1.67)*(1.907-1.75)/3.83          # ground under the plane as it stands loaded
def ride(i): return [trans([(0, (0, -SAG[i], 0)), (.1, (0, -SAG[i]+.1/FT, 0))], F2+'gear/tire_vertical_deflection_mtr[%d]' % i)]      # stay on the ground when a lighter plane stands higher
def ribbon(name, x, y0, y1, z, anim):
    rows = [[(x+a*.004+.012*math.sin(6*t), y0+(y1-y0)*t, z+b*.055+.02*t*math.sin(4*t)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for t in np.linspace(0, 1, 9)]
    grid(name, rows, 'ribbon', 'gnd', closed=True, caps=True, sharp=50, anim=anim)
for s, i in ((-1, 1), (1, 2)):
    x = s*(GX+.105); A = CHK+ride(i)
    for e in (-1, 1):       # yellow chocks, one in front of and one behind each main wheel
        r = [(5.5+e*.135, GY(5.5)-.004), (5.5+e*.40, GY(5.5)-.004), (5.5+e*.30, GY(5.5)+.165), (5.5+e*.262, GY(5.5)+.165)]
        grid('chock%d%d' % (s, e), [[(x+h, y, z) for z, y in r] for h in (-.27, .27)], 'safety', 'gnd', closed=True, caps=True, sharp=30, anim=A)
        tube('chockeye%d%d' % (s, e), [(x+s*(.27+.03*math.sin(a)), GY(5.5)+.075+.03*math.cos(a), 5.5+e*.29) for a in np.linspace(0, math.pi, 7)], .007, 'metal', 'gnd', n=6, anim=A)
    tube('chockrope%d' % s, [(x+s*(.30+.07*math.sin(math.pi*t)), GY(5.5)+.075-.068*min(1, 6*min(t, 1-t)), 5.5-.29+.58*t) for t in np.linspace(0, 1, 15)], .011, 'rope', 'gnd', n=8, anim=A)
    # wing tie-down: ring, rope, knot, peg
    x, z = s*5.0, 4.62; y = -.275-.055; g = (s*5.45, GY(4.0), 4.0)
    tube('ring%d' % s, [(x, y-.035-.035*math.cos(a), z+.035*math.sin(a)) for a in np.linspace(0, 2*math.pi, 15)], .008, 'metal', 'gnd', n=6, anim=TIE)
    T_l = [tuple(p+(q-p)*t for p, q in zip((x, y-.065, z), (g[0], g[1]+.06, g[2]))) for t in np.linspace(0, 1, 12)]
    tube('rope%d' % s, [(a, b-.05*math.sin(math.pi*k/11), c) for k, (a, b, c) in enumerate(T_l)], .016, 'rope', 'gnd', n=8, anim=TIE)
    lathe('knot%d' % s, (x+s*.012, y-.115, z-.018), (0, -1, 0), [(0, .010), (.02, .036), (.06, .036), (.08, .010)], 'rope', 'gnd', n=10, anim=TIE)
    cyl('peg%d' % s, (g[0]+s*.03, g[1]+.12, g[2]-.05), (g[0]-s*.05, g[1]-.25, g[2]+.08), .018, 'metal', 'gnd', n=10, anim=TIE)
    ribbon('flag%d' % s, x, y-.10, y-.62, z, TIE)
    # plugs in the cooling inlets
    rows = [[(s*p[0], p[1], p[2]) for a in np.linspace(0, 2*math.pi, 28, False) for p in [body(.20+k*.105*math.sin(a), 2+k*24*math.cos(a), -h)]] for k, h in ((.03, .055), (.5, .055), (.86, .050), (.98, .030), (1, -.004))]
    grid('plug%d' % s, rows, 'cover', 'gnd', closed=True, caps=False, outward=axis, sharp=50, anim=PLU)
    p = body(.20, 2, -.055); tube('plugloop%d' % s, [(s*(p[0]+.05*math.sin(a)), p[1]+.05*math.cos(a), p[2]) for a in np.linspace(0, math.pi, 9)], .009, 'belt', 'gnd', n=6, anim=PLU); ribbon('plugflag%d' % s, s*(p[0]+.045), p[1]-.03, p[1]-.60, .20, PLU)
y = B_(10.9); tube('ringT', [(0, y-.03-.035*math.cos(a), 10.9+.035*math.sin(a)) for a in np.linspace(0, 2*math.pi, 15)], .008, 'metal', 'gnd', n=6, anim=TIE)
tube('ropeT', [(0, y-.06+(GY(11.7)+.06-y+.06)*t-.03*math.sin(math.pi*t), 10.9+.8*t) for t in np.linspace(0, 1, 12)], .016, 'rope', 'gnd', n=8, anim=TIE); cyl('pegT', (0, GY(11.7)+.12, 11.75), (0, GY(11.7)-.25, 11.6), .018, 'metal', 'gnd', n=10, anim=TIE)
lathe('pcover', (-5.6, -.42, 4.44), (0, 0, -1), [(0, .030), (.02, .036), (.36, .032), (.40, .022), (.41, 0)], 'cover', 'gnd', n=16, anim=PCO, sharp=50); ribbon('pflag', -5.6, -.445, -1.12, 4.14, PCO)
# tow bar on the nose wheel
A = TOW+ride(0); ny, nz = -.90-.78*math.cos(rad(25)), 2-.78*math.sin(rad(25)); hz_ = -1.75; hy = GY(hz_)+.035
for s in (-1, 1): tube('tow%d' % s, [(s*.105, ny, nz), (s*.15, ny-.01, nz-.03), (s*.15, ny-.04, nz-.34), (s*.03, ny-.07, nz-.50)], .016, 'safety', 'gnd', n=8, anim=A)
tube('towbar', [(0, ny-.07, nz-.47), (0, hy, hz_)], .020, 'cover', 'gnd', n=10, anim=A); tube('towgrip', [(-.24, hy, hz_), (.24, hy, hz_)], .024, 'black', 'gnd', n=10, anim=A)
