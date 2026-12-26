# executed from build.py: cabin lamps for the night, sun visor, headset on its hook and the dancer on the glareshield
# ================================================================= LAMPS
# GLOW goes to the end of the cockpit .obj: real light, seen when X-Plane's visual effects are on high (HDR). RGB, dimmer, size, direction, cosine of half the cone
GLOW, WARM, FLD = [], '1 .74 .48', I2+'electrical/panel_brightness_ratio[1]'            # FLOOD knob
def glow(p, to, size, w, rgb=WARM, kind='panel', i=1): d = (Vector(to)-Vector(p)).normalized(); GLOW.append('LIGHT_PARAM airplane_%s_sp %s %s %d %g %.4f %.4f %.4f %g' % (kind, fm([c*FT for c in p]), rgb, i, size, *d, w))
for s in (-1, 1):
    # two eyeball lamps on the fixed bow, over the shoulders of the panel
    b = canopy(Zbow-.03, 90-s*27, .075); d = (Vector((s*.25, .12, ZP))-Vector(b)).normalized(); at_ = lambda t: tuple(Vector(b)+d*t)
    lathe('lamp%d' % s, b, tuple(d), [(-.050, 0), (-.048, .016), (-.036, .027), (-.015, .031), (.030, .031), (.034, .027), (.022, .023)], 'black', 'int', n=24, sharp=50, caps=False)
    lathe('lampl%d' % s, at_(.022), tuple(d), [(0, .024), (.004, .016), (.006, 0)], 'lens', 'int', n=20, light=FLD)
    t_ = canopy(Zbow-.03, 90-s*27, .030); cyl('lampf%d' % s, t_, b, .012, 'metal', 'int', n=12)
    glow(at_(.045), (s*.25, .05, ZP), 2.4, .50)
    # a strip under each sill lights the console
    box('strip%d' % s, (s*.992, .515, 4.55), (.034, .020, .90), 'black', 'int', bevel=.004); box('stripl%d' % s, (s*.990, .504, 4.55), (.018, .006, .86), 'lens', 'int', bevel=0, light=FLD)
    for z in (4.25, 4.85): glow((s*.970, .485, z), (s*.93, -1, z), .80, .15)
glow((0, -.36, 3.25), (0, -1, 3.45), .6, .10)                                            # feet
GLOW.append('ANIM_begin'); GLOW.append('ANIM_hide 0 0 %sswitches/avionics_power_on' % I2)       # the screens light the cabin a little
for s in (-1, 1): glow((s*.472, .33, ZP+.10), (s*.30, .20, 5), .55, .10, '.45 .60 1', 'inst')
GLOW.append('ANIM_end')

# ================================================================= SUN VISOR
SHD, SHP = 'denzy/cabin/shade', 'denzy/cabin/shade_pos'; HG = (0, 1.80, 4.42); m = tog(SHD, 'Sun visor')
A = [OPEN, rot(HG, (1, 0, 0), [(0, -95), (1, 6)], SHP)]; VW, VH = .78, .30            # stowed flat under the roof, rides on the canopy
def rim(w, h, r, n=5): return [(qx*(w/2-r)+r*math.cos(rad(a0+90*k/n)), HG[1]-.022-h/2+qy*(h/2-r)+r*math.sin(rad(a0+90*k/n))) for qx, qy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)) for k in range(n+1)]
R_ = rim(VW, VH, .05); tint = alloc(Image.new('RGBA', (24, 24), (10, 26, 18, 205)), Image.new('RGB', (24, 24)), key='visor')
for s in (1, -1):         # green tinted glass, seen from both sides
    bm = bmesh.new(); lay = bm.loops.layers.uv.new('UV'); f = bm.faces.new([bm.verts.new(B((x, y, HG[2]+s*.003))) for x, y in R_[::s]])
    for l in f.loops: l[lay].uv = ((tint[0]+tint[2])/2, (tint[1]+tint[3])/2)
    finish('visor%d' % s, bm, 'white', 'int', recalc=False, decal=True, anim=A, manip=m)
tube('visor_rim', [(x, y, HG[2]) for x, y in R_+R_[:1]], .007, 'black', 'int', n=8, anim=A, manip=m); cyl('visor_rod', (-.36, HG[1], HG[2]), (.36, HG[1], HG[2]), .009, 'metal', 'int', n=12, anim=[OPEN], manip=m)
for s in (-1, 1):
    box('visor_clip%d' % s, (s*.22, HG[1]-.010, HG[2]), (.05, .044, .026), 'black', 'int', bevel=.006, anim=A, manip=m)
    t_ = canopy(Zbow+.04, 90-s*17, .030); tube('visor_arm%d' % s, [t_, (s*.36, (t_[1]+HG[1])/2+.02, 4.36), (s*.36, HG[1], HG[2])], .010, 'metal', 'int', n=10, anim=[OPEN]); lathe('visor_foot%d' % s, (t_[0], t_[1]+.012, t_[2]), (0, -1, 0), [(0, .024), (.012, .024), (.016, .016)], 'metal', 'int', n=16, anim=[OPEN])

# ================================================================= HEADSET on a hook, right wall
hx_, hy_, hz_ = .985, .47, 4.70
wx = body(hz_, 22, INS)[0]; wy = body(hz_, 22, INS)[1]
DH = 'denzy/cabin/headset'; HS = [hide(1, 1, DH)]; m = cmdb('denzy/cabin/wear_headset', 'Headset on / back on its hook')         # the pilot wears it when this is 1
lathe('hook_plate', (wx-.002, wy+.01, hz_), (-1, 0, 0), [(0, .085), (.008, .085), (.014, .076), (.015, 0)], 'metal', 'int', n=32, sharp=40, manip=m)         # wide enough to click when the hook is empty
tube('hook', [(wx, wy+.01, hz_), (hx_, hy_-.035, hz_), (hx_-.055, hy_-.038, hz_), (hx_-.075, hy_-.010, hz_)], .012, 'metal', 'int', n=12, manip=m); lathe('hook_end', (hx_-.075, hy_-.030, hz_), (0, 1, 0), [(0, 0), (.006, .016), (.020, .022), (.034, .016), (.040, 0)], 'knob', 'int', n=16, manip=m)
sw = lambda a: (hx_, hy_-.225+.215*math.sin(a), hz_+.185*math.cos(a))
tube('hs_band', [sw(a) for a in np.linspace(-.10, math.pi+.10, 25)], .013, 'headset', 'int', n=10, anim=HS, manip=m)
strip('hs_pad', [sw(a) for a in np.linspace(math.pi/2-.55, math.pi/2+.55, 11)], .070, .034, (1, 0, 0), 'black', 'int', sharp=60, anim=HS, manip=m)
for s in (-1, 1):
    c = (hx_, hy_-.275, hz_+s*.150)
    lathe('hs_cup%d' % s, c, (0, 0, s), [(-.030, .050), (-.028, .074), (-.004, .078), (0, .066)], 'black', 'int', n=28, sharp=50, anim=HS, manip=m)          # soft seal, inside
    lathe('hs_shell%d' % s, c, (0, 0, s), [(0, .070), (.020, .072), (.042, .058), (.054, .030), (.056, 0)], 'headset', 'int', n=28, sharp=60, anim=HS, manip=m)
tube('hs_mic', [(hx_-.02, hy_-.31, hz_+.200), (hx_-.05, hy_-.38, hz_+.16), (hx_-.055, hy_-.42, hz_+.06), (hx_-.05, hy_-.42, hz_-.01)], .006, 'black', 'int', n=8, anim=HS, manip=m)
blob('hs_foam', [('e', (hx_-.05, hy_-.42, hz_-.03), (.020, .020, .032))], 'black', vox=.0012, ratio=.4, layer='int', anim=HS, manip=m)
tube('hs_cord', [(hx_, hy_-.35, hz_-.17), (hx_+.01, hy_-.44, hz_-.19), (hx_+.02, hy_-.52, hz_-.27), (hx_+.02, YCN+.012, hz_-.36), (hx_+.01, YCN+.010, hz_-.50), (hx_+.03, YCN+.012, hz_-.60)], .007, 'black', 'int', n=8, anim=HS, manip=m)

# ================================================================= DANCER
DB, U_ = (.47, dash_y(.47, 3.02)-.004, 3.02), .37; HL, HH = 'denzy/cabin/hula_lean', 'denzy/cabin/hula_hips'; m = cmdb('denzy/cabin/hula', 'Tap the dancer')
h = lambda x, y, z=0: (DB[0]+x*U_, DB[1]+y*U_, DB[2]+z*U_); el = lambda x, y, z, a, b, c: ('e', h(x, y, z), (a*U_, b*U_, c*U_)); cp_ = lambda a, b, r, q: ('c', h(*a), h(*b), r*U_, q*U_)
K0 = [rot(h(0, .04), (0, 0, 1), [(-1, 15), (0, 0), (1, -15)], HL)]                             # she leans on the spring
KH = K0+[rot(h(0, .08), (0, 0, 1), [(-1, 9), (0, 0), (1, -9)], HH), rot(h(0, .4), (0, 1, 0), [(-1, 24), (0, 0), (1, -24)], HH)]          # the hips swing,
wst = math.tan(rad(9))*.50*U_; KT = K0+[trans([(-1, (-wst, 0, 0)), (1, (wst, 0, 0))], HH), rot(h(0, .56), (0, 0, 1), [(-1, -8), (0, 0), (1, 8)], HH)]        # shoulders and head stay level
o_ = dict(layer='int', manip=m, vox=.0011, it=3)
lathe('hu_base', h(0, 0), (0, 1, 0), [(0, .19*U_), (.030*U_, .19*U_), (.048*U_, .165*U_), (.050*U_, 0)], 'knob', 'int', n=32, manip=m)
tube('hu_spring', [h(.045*math.cos(a), .048+.040*a/(6*math.pi), .045*math.sin(a)) for a in np.linspace(0, 6*math.pi, 40)], .006*U_, 'metal', 'int', n=6, manip=m)
blob('hu_legs', [q for s in (-1, 1) for q in (cp_((s*.045, .10, .03), (s*.045, .11, 0), .022, .026), cp_((s*.045, .12, 0), (s*.052, .30, .012), .026, .036), cp_((s*.052, .30, .012), (s*.045, .54, 0), .036, .055))], 'skin', ratio=.3, anim=KH, **o_)
for k, (y0, r0, r1, n_) in enumerate(((.585, .078, .165, 40), (.590, .082, .140, 34))):       # grass skirt, two layers
    y1 = .17+.09*k; rows = []
    for t in np.linspace(0, 1, 7): r = r0+(r1-r0)*t**.7; rows.append([h(r*(1-(.13*t+.03 if i % 2 else 0))*math.cos(2*math.pi*i/(2*n_)), y0+(y1-y0)*t-(.02*t if i % 4 == 0 else 0), .82*r*(1-(.13*t+.03 if i % 2 else 0))*math.sin(2*math.pi*i/(2*n_))) for i in range(2*n_)])
    grid('hu_skirt%d' % k, rows, 'grass', 'int', closed=True, caps=False, outward=lambda c: (DB[0], c[1], DB[2]), sharp=80, anim=KH, manip=m)
tube('hu_belt', [h(.084*math.cos(a), .588, .070*math.sin(a)) for a in np.linspace(0, 2*math.pi, 25)], .014*U_, 'ribbon', 'int', n=8, anim=KH, manip=m)
blob('hu_body', [el(0, .62, 0, .066, .075, .050), el(0, .73, 0, .078, .075, .052), cp_((-.075, .785, 0), (.075, .785, 0), .026, .026), cp_((0, .79, 0), (0, .86, .003), .026, .024)], 'skin', ratio=.35, anim=KT, **o_)
blob('hu_top', [el(0, .722, .003, .086, .048, .062)], 'ribbon', ratio=.3, anim=KT, **o_)
blob('hu_arms', [cp_((.085, .785, 0), (.200, .715, .03), .024, .019), cp_((.200, .715, .03), (.325, .775, .06), .019, .014), cp_((.325, .775, .06), (.375, .790, .062), .017, .010),
                 cp_((-.085, .785, 0), (-.185, .865, .01), .024, .019), cp_((-.185, .865, .01), (-.115, .985, .02), .019, .014), cp_((-.115, .985, .02), (-.085, 1.025, .02), .017, .010)], 'skin', ratio=.35, anim=KT, **o_)
blob('hu_head', [el(0, .925, .008, .052, .066, .055), el(0, .905, .058, .010, .012, .010)], 'skin', ratio=.4, anim=KT, **o_)
blob('hu_hair', [el(0, .938, -.014, .060, .066, .058), cp_((0, .92, -.045), (0, .72, -.062), .046, .030)], 'hair', ratio=.35, anim=KT, **o_)
for s in (-1, 1): blob('hu_eye%d' % s, [el(s*.020, .932, .058, .007, .006, .005)], 'black', ratio=.6, anim=KT, layer='int', manip=m, vox=.0006, it=1)
blob('hu_mouth', [el(0, .885, .054, .012, .005, .005)], 'red', ratio=.6, anim=KT, layer='int', manip=m, vox=.0006, it=1)
for k in range(5): a = 2*math.pi*k/5; blob('hu_petal%d' % k, [el(.058+.004, .955+.017*math.cos(a), .020+.017*math.sin(a), .008, .013, .013)], 'white', ratio=.4, anim=KT, layer='int', manip=m, vox=.0008, it=1)
for k in range(16):       # a lei of flowers round her neck
    a = 2*math.pi*k/16; blob('hu_lei%d' % k, [el(.058*math.cos(a), .800-.038*max(0, math.sin(a))**1.5, .010+.062*math.sin(a), .017, .015, .017)], ('orange', 'white', 'ribbon')[k % 3], ratio=.35, anim=KT, layer='int', manip=m, vox=.0010, it=1)
