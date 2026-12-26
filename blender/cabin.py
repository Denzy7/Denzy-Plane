# executed from build.py: cabin lamps for the night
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
