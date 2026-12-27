# executed from build.py: unwrap, bake, paint, export, save .blend
import time; T0 = time.time()
def tick(s): print('[%5.1fs] %s' % (time.time()-T0, s), flush=True)
meta = lambda o: json.loads(o['x'])
sc = bpy.context.scene
PX = {k: v for k, v in MAT.items()}
def select(obs):
    for o in bpy.context.selected_objects: o.select_set(False)
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
def emit_mat(name, attr):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission')
    if attr == 'pos': s = nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    else: a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = attr; s = a.outputs['Color']
    if attr == 'pos':   # emission clamps negatives: shift into positive range
        v = nt.nodes.new('ShaderNodeVectorMath'); v.operation = 'ADD'; v.inputs[1].default_value = (10, 10, 10); nt.links.new(s, v.inputs[0]); s = v.outputs[0]
    nt.links.new(s, e.inputs[0]); nt.links.new(e.outputs[0], o.inputs[0]); return m
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.use_denoising = False
sc.render.bake.margin = 6; sc.render.bake.use_clear = True
if sc.world is None: sc.world = bpy.data.worlds.new('w')

def unwrap_bake(tag, layers, vlo, dist, RES):
    """joined copy -> smart UV in v range [vlo,1] -> bake id colour, position, AO"""
    src = [o for o in OBJS if meta(o)['layer'] in layers and not meta(o)['decal']]
    cp = []
    for o in src:
        c = o.copy(); c.data = o.data.copy(); sc.collection.objects.link(c)
        if o.name.startswith('well'): c.data.transform(Matrix.Translation((0, 0, -30)))      # hidden with the gear up: keep its shadow off the wing
        a = c.data.color_attributes.new('mc', 'FLOAT_COLOR', 'CORNER')
        a.data.foreach_set('color', list(PX[meta(o)['mat']]+(1,))*len(c.data.loops)); cp.append(c)
    select(cp); bpy.ops.object.join(); J = bpy.context.view_layer.objects.active; J.name = 'J_'+tag
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=rad(60), island_margin=.0012, area_weight=0)
    bpy.ops.object.mode_set(mode='OBJECT')
    ul = J.data.uv_layers.active; n = len(J.data.loops); uv = np.empty(2*n); ul.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    uv[:, 1] = vlo+uv[:, 1]*(1-vlo); ul.data.foreach_set('uv', uv.ravel())
    k = 0
    for o in src:                       # join keeps loop order, copy UVs back
        m = len(o.data.loops); l = o.data.uv_layers.new(name='UV') if not o.data.uv_layers else o.data.uv_layers[0]
        l.data.foreach_set('uv', uv[k:k+m].ravel()); k += m
    assert k == n
    tick('unwrapped '+tag)
    if NOBAKE: bpy.data.objects.remove(J); return None
    hid = [o for o in OBJS if not o.hide_render]
    for o in hid: o.hide_render = True
    out = {}
    for what in ('mc', 'pos', 'ao'):
        n_ = min(RES, 2048) if what == 'ao' else RES
        img = bpy.data.images.new(tag+what, n_, n_, float_buffer=True); img.colorspace_settings.name = 'Non-Color'
        m = emit_mat(tag+what, 'mc' if what == 'ao' else what); t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img; m.node_tree.nodes.active = t
        J.data.materials.clear(); J.data.materials.append(m)
        J.data.polygons.foreach_set('material_index', [0]*len(J.data.polygons))
        sc.cycles.samples = (12 if FAST else 40) if what == 'ao' else 1
        sc.world.light_settings.distance = dist
        select([J]); bpy.ops.object.bake(type='AO' if what == 'ao' else 'EMIT')
        a = np.empty(n_*n_*4, np.float32); img.pixels.foreach_get(a); a = a.reshape(n_, n_, 4)[::-1, :, :3]
        if what == 'ao':
            a = a[..., 0]
            if n_ != RES: a = np.asarray(Image.fromarray(a.copy()).resize((RES, RES), Image.BILINEAR))
        out[what] = a.copy(); del a
        bpy.data.images.remove(img); tick('baked %s %s' % (tag, what))
    bpy.data.objects.remove(J)
    for o in hid: o.hide_render = False
    p = (out['pos']-10)/FT; out['P'] = np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1); del out['pos']   # back to feet, PM axes
    return out

# ----------------------------------------------------------------- painting
lin2s = lambda c: np.where(c <= .0031308, c*12.92, 1.055*np.clip(c, 1e-6, None)**(1/2.4)-.055)
smooth = lambda e0, e1, x: np.clip((x-e0)/(e1-e0), 0, 1)
def noise(P, f, seed=1):
    r = np.random.default_rng(seed); v = 0
    for i in range(5):
        k = r.normal(size=3)*f*(1+.5*i); v = v+np.sin(P @ k+r.uniform(0, 6.3))
    return v/5
def mix(a, b, m): return a*(1-m[..., None])+np.array(b)*m[..., None]
STAMP = '/usr/share/fonts/TTF/OpenSans-BoldItalic.ttf'
def stamp(P, mask, text, u, v, h, px=160):
    """project text: u, v in feet from the lower-left corner; returns coverage"""
    try: f = ImageFont.truetype(STAMP, px)
    except OSError: f = lib.font(px)
    w = int(ImageDraw.Draw(Image.new('L', (4, 4))).textlength(text, font=f))+8
    im = Image.new('L', (w, int(px*1.2)), 0); ImageDraw.Draw(im).text((4, px*.6), text, 255, font=f, anchor='lm')
    t = np.asarray(im)/255.; s = px*.73/h
    c = (u*s).astype(int)+4; r = (px*.6+px*.365-v*s).astype(int)
    ok = mask & (c >= 0) & (c < w) & (r >= 0) & (r < t.shape[0]); o = np.zeros(u.shape); o[ok] = t[r[ok], c[ok]]; return o, w/s
NAVY, TEAL, PEARL, BOOT = (.008, .022, .075), (.030, .125, .200), (.83, .835, .83), (.016, .017, .019)
SADDLE, CREAM = (.270, .118, .048), (.56, .49, .39)
curve = lambda xs, ys: (lambda f: (lambda T: (lambda q: np.interp(q, T[0], T[1])))((np.linspace(xs[0], xs[-1], 600), [f(v) for v in np.linspace(xs[0], xs[-1], 600)])))(pchip(xs, ys))
# the swoosh: a thin stripe at the nose that opens up into the fin
Y_UP = curve([0, 3, 5, 6.5, 7.6, 8.6, 9.4, 10.0, 10.6, 11.0, 11.4, 12], [-.030, .060, .105, .165, .270, .470, .780, 1.20, 1.86, 2.40, 3.05, 4.2])
Y_LO = curve([0, 3, 5, 6.5, 7.6, 8.6, 9.6, 10.6, 11.4, 12], [-.075, .000, .035, .065, .100, .160, .245, .330, .360, .370])
# (metalness, gloss) per plain material
PROP = dict(grass=(0, .25), shirt=(0, .14), shirt2=(0, .14), jeans=(0, .10), skin=(0, .34), hair=(0, .30), boots=(0, .40), shades=(0, .95), headset=(0, .50), safety=(0, .55), rope=(0, .08), cover=(0, .20), ribbon=(0, .22),
            bay=(0, .30), panel=(0, .38), bezel=(0, .50), key=(0, .42), tub=(0, .28), floor=(0, .06), dash=(0, .16), console=(0, .30), metal=(1, .74), dark=(0, .30), knob=(0, .55),
            black=(0, .35), red=(0, .70), blue=(0, .70), orange=(0, .60), white=(0, .65), grey=(0, .4), belt=(0, .18), tyre=(0, .16), prop=(0, .55), exhaust=(1, .42),
            chrome=(1, .93), frame=(0, .55), glassred=(0, .92), glassgreen=(0, .92), lens=(0, .94))
def band(c, d, lo, hi, col, e=.007): return mix(c, col, smooth(lo-e/2, lo+e/2, d)*(1-smooth(hi-e/2, hi+e/2, d)))
def rivets(d, s, pitch=.075, r=.0105): q = (s/pitch-np.round(s/pitch))*pitch; return np.exp(-(d*d+q*q)/(r*r))
def seam(d, w=.007): return np.exp(-(d/w)**2)
def swoosh(c, y, z):
    u, l = y-Y_UP(z), y-Y_LO(z); g = 1+.9*smooth(6.5, 10, z)
    c = band(c, u, .028*g, .052*g, TEAL); c = band(c, -l, .028*g, .052*g, TEAL)
    return mix(c, NAVY, smooth(-.004, .004, -u)*smooth(-.004, .004, l))
# ---- paint schemes. The first is the default, the others become liveries/<name>
def metalpanels(x):
    return np.broadcast_to(np.array((.70, .71, .73), np.float32), x.shape+(3,)).copy()
RED2, GOLD, IVORY = (.42, .018, .014), (.70, .36, .045), (.80, .735, .59)
def f_retro(c, y, z):
    d = y-RT(z); c = mix(c, GOLD, smooth(-.075, -.069, d)*(1-smooth(-.035, -.029, d))); c = mix(c, RED2, 1-smooth(-.110, -.104, d))
    a = np.degrees(np.arctan2(y-.42, z-8.75)); ray = (np.floor(a/7.5) % 2 == 0)*(y > .62+.25*np.clip(10.2-z, 0, 9))*(z > 8.3)        # sun rays up the fin
    return mix(c, RED2, ray*1.)
def f_kenya(c, y, z):
    lo, up = KL(z), KU(z); h = up-lo; t = (y-lo)/h; f = np.maximum(.06, .010/h)
    for a, b, q in ((0, 1, (.80, .80, .78)), (f, .333-f/2, (.0, .16, .035)), (.333+f/2, .667-f/2, (.50, .006, .010)), (.667+f/2, 1-f, (.008, .008, .009))): c = mix(c, q, (t >= a)*(t < b)*1.)
    # the shield and two spears on the fin
    v, u = (y-1.34)/.54, (z-10.36-.27*(y-1.34))/.25
    for s in (-1, 1):
        q = (u-s*v*1.15)*.25; sp = (np.abs(q) < .017)*(np.abs(v) < 1.12)+(np.abs(q) < .050*np.clip((1.42-v)/.30, 0, 1))*(v > 1.10)*(v < 1.42); c = mix(c, (.82, .82, .80), np.clip(sp, 0, 1)*1.)
    w = np.sqrt(np.clip(1-v*v, 0, 1)); e = np.abs(u)/np.maximum(w, 1e-3); ins = (np.abs(v) < 1)*(e < 1)
    c = mix(c, (.82, .82, .80), ((np.abs(v) < 1.07)*(np.abs(u) < 1.12*np.sqrt(np.clip(1-(v/1.07)**2, 0, 1))))*1.); c = mix(c, (.50, .006, .010), ins*1.); c = mix(c, (.008, .008, .009), ins*(e > .50)*1.); c = mix(c, (.82, .82, .80), ins*(np.abs(e-.50) < .07)*(np.abs(v) < .93)*1.)
    return mix(c, (.82, .82, .80), ins*((u/.20)**2+(v/.15)**2 < 1)*1.)
def f_metal(c, y, z):
    d = y-RT(z)*.5+.02; c = mix(c, RED2, smooth(-.03, -.024, d)*(1-smooth(.024, .03, d))*(z < 9.6)*(z > .62)); c = mix(c, RED2, (z < .33)*1.)
    ck = (np.floor((y-1.95)/.16)+np.floor((z-.27*y)/.16)) % 2; b = (y > 1.95)*(y < 2.59)*(z > 9.4); c = mix(c, (.86, .86, .84), b*1.); return mix(c, RED2, b*(ck > .5)+(y >= 2.59)*(z > 9.4)*1.)
def w_none(c, x, z, top): return c
def w_retro(c, x, z, top):
    X = np.abs(x); a = np.degrees(np.arctan2(X-.2, z-1.6)); return mix(c, RED2, top*(np.floor(a/6.5) % 2 == 0)*(X > 1.40)*1.)
def w_kenya(c, x, z, top):
    d = np.abs(x)+.16*(z-4.4); 
    for a, b, q in ((6.62, 6.72, (.0, .16, .035)), (6.75, 6.87, (.50, .006, .010))): c = mix(c, q, (d >= a)*(d < b)*1.)
    return c
def f_racer(c, y, z):
    d = y-RT(z); c = mix(c, (.80, .80, .78), smooth(-.10, -.094, d)*(1-smooth(.02, .026, d))*1.); c = mix(c, (.010, .010, .012), smooth(-.055, -.049, d)*(1-smooth(-.025, -.019, d))*1.); c = mix(c, (.80, .80, .78), (z < .33)*1.)
    r = np.hypot(z-10.42-.27*(y-1.45), y-1.45); c = mix(c, (.80, .80, .78), (r < .36)*(y > .8)*1.); return mix(c, (.010, .010, .012), (np.abs(r-.345) < .014)*(y > .8)*1.)
def f_trainer(c, y, z):
    c = mix(c, (.92, .20, .008), (z > 9.1)*(z < 11.9)*(y > .95)*(y < 2.3)*1.); c = mix(c, (.92, .20, .008), (z > .36)*(z < 1.05)*(y < .12)*1.); return mix(c, (.92, .20, .008), (z > 9.42)*(z < 9.95)*(y < .80)*1.)
def f_bush(c, y, z):
    d = y-RT(z); c = mix(c, (.020, .075, .032), 1-smooth(-.075, -.069, d)); c = mix(c, (.75, .24, .018), smooth(-.069, -.063, d)*(1-smooth(-.036, -.030, d)))
    s = np.sin(17*(z-10.4)+9*(y-1.4)+2.1*np.sin(3.1*y+1.7*z)+1.2*np.sin(6.3*z-2*y)); return mix(c, (.010, .010, .011), smooth(-.12, .12, s-.10)*(y > .55+.22*np.clip(10.4-z, 0, 9))*(z > 8.9))       # zebra fin
def w_racer(c, x, z, top): X = np.abs(x); return mix(c, (.80, .80, .78), ((X > 5.35)*(X < 5.95)+(X > 6.15)*(X < 6.35))*1.)
def w_trainer(c, x, z, top): return mix(c, (.92, .20, .008), (np.abs(x) > 5.3)*1.)
def w_bush(c, x, z, top): return mix(c, (.75, .24, .018), (np.abs(x) > 5.6)*(np.abs(x) < 6.1)*1.)
RT = curve([0, 1.5, 3, 5, 7, 8.5, 9.6, 10.6, 12], [.06, .085, .10, .115, .155, .27, .42, .56, .66])
KL = curve([0, 2, 5, 7, 8.6, 10, 12], [-.17, -.16, -.10, -.02, .06, .20, .37]); KU = curve([0, 2, 5, 6.5, 7.6, 8.6, 9.4, 10.0, 10.6, 11.0, 11.4, 12], [.10, .125, .185, .26, .36, .56, .87, 1.32, 1.98, 2.55, 3.2, 4.3])
SCH = {'': dict(base=PEARL, tip=NAVY, tip2=TEAL, reg=NAVY, wreg=NAVY, name=NAVY, fuse=None, wing=w_none, metal=False),
       'Sunburst': dict(base=IVORY, tip=RED2, tip2=GOLD, reg=IVORY, wreg=RED2, name=RED2, fuse=f_retro, wing=w_retro, metal=False),
       'Kenya': dict(base=PEARL, tip=(.008, .008, .009), tip2=(.80, .80, .78), reg=(.008, .008, .009), wreg=(.008, .008, .009), name=(.008, .008, .009), fuse=f_kenya, wing=w_kenya, metal=False),
       'Bare Metal': dict(base=(.70, .71, .73), tip=RED2, tip2=(.86, .86, .84), reg=(.012, .012, .014), wreg=(.012, .012, .014), name=(.012, .012, .014), fuse=f_metal, wing=w_none, metal=True),
       'Racer': dict(base=(.50, .010, .010), tip=(.010, .010, .012), tip2=(.80, .80, .78), reg=(.80, .80, .78), wreg=(.80, .80, .78), name=(.80, .80, .78), fuse=f_racer, wing=w_racer, metal=False, no='21'),
       'Trainer': dict(base=(.40, .425, .45), tip=(.92, .20, .008), tip2=(.92, .20, .008), reg=(.012, .012, .014), wreg=(.012, .012, .014), name=(.012, .012, .014), fuse=f_trainer, wing=w_trainer, metal=False, matt=.42),
       'Bush': dict(base=(.80, .755, .62), tip=(.020, .075, .032), tip2=(.75, .24, .018), reg=(.80, .755, .62), wreg=(.020, .075, .032), name=(.80, .755, .62), fuse=f_bush, wing=w_bush, metal=False)}
def paint(o, kind, scheme=''):
    """colour + (height ft, metal, gloss) from the baked id colour and position"""
    PQ = SCH[scheme]; NAVY, TEAL, PEARL = PQ['tip'], PQ['tip2'], PQ['base']; swoosh_ = PQ['fuse'] or swoosh
    mc, P, ao = o['mc'], o['P'], o['ao']; R = mc.shape[0]
    col = mc.copy(); H = np.zeros((R, R), np.float32); MT = np.zeros((R, R), np.float32); GL = np.full((R, R), .4, np.float32)
    for k, (m_, g_) in PROP.items():
        q = np.abs(mc-np.array(MAT[k], np.float32)).max(-1) < .004; MT[q] = m_; GL[q] = g_
        if k in ('metal', 'chrome'): col[q] = (.74, .745, .76) if k == 'metal' else (.86, .865, .88)
        if k == 'prop': pr = q & (abs(np.hypot(P[..., 0], P[..., 1]+.05)-1.36*PROP_R/1.5) < .05); col[pr] = (.8, .8, .78)
    key = (mc[..., 0] > .99) & (mc[..., 1] < .01)
    reg = lambda b: (lambda m: (m, *(P[m].T.astype(np.float32))))(key & (abs(mc[..., 2]-b) < .1))
    base = lambda x: np.broadcast_to(np.array(PEARL, np.float32), x.shape+(3,)).copy()
    T1 = np.ones(1, bool)
    m, x, y, z = reg(1)                                                       # ---- fuselage
    if len(x):
        c = swoosh_(base(x), y, z); th = np.arctan2(y+.05, np.abs(x)); X = np.abs(x)
        for s in (-1, 1):
            k = x*s > .02
            a, _ = stamp(None, k, '5Y-DEN', (z-7.95) if s < 0 else (9.22-z), y+.33, .27); c = mix(c, PQ['reg'], a)
            a, _ = stamp(None, k, 'DenzyPlane 2', (z-3.72) if s < 0 else (4.72-z), y-.245, .098); c = mix(c, PQ['name'], a)
        h = 0; ln = 0
        for q in (.62, 2.06, 8.0, 9.35, 10.75): ln = ln+seam(z-q)
        for q in (2.06, 8.0, 9.35, 10.75):
            for o_ in (-.04, .04): h = h+rivets(z-q-o_, th*1.0)
        ln = ln+seam(y+.10)*(z > .62)*(z < 2.06)+seam(th+.95, .009)*(z > 2.06)*(z < 9.35)
        for q in np.arange(.74, 2.0, .24): h = h+1.6*np.exp(-(((z-q)**2+(y+.145)**2)/.016**2))      # cowl fasteners
        h = h+rivets((th+.95)*1.0-.04, z)*(z > 2.1)*(z < 9.3)
        # oil door and fuel cap
        rd = np.maximum(np.abs(z-1.15)/.15, np.abs(x-.24)/.10); ln = ln+seam((rd-1)*.1, .008)*(y > .2)
        c = c*(1-.30*np.clip(ln, 0, 1))[:, None]; col[m] = c; H[m] = .0016*h-.0045*np.clip(ln, 0, 1); GL[m] = .90
    m, x, y, z = reg(.75)                                                     # ---- wing
    if len(x):
        X = np.abs(x); c = base(x); qc = 4.4+.0349*(X-.71); ch = np.where(X < 4.7076, 3-.2251*(X-.71), 2.1-.32*(X-4.7076)); f = (z-qc)/ch+.25
        d = X-7.02+.16*(z-4.4); c = band(c, d, -.115, -.080, TEAL); c = mix(c, NAVY, smooth(-.004, .004, d+.03))
        yw = -.65+(X-.71)*.0875; top = y > yw; c = PQ['wing'](c, x, z, top)
        a, _ = stamp(None, ~top & (x < 0), '5Y-DEN', X-2.0, 5.08-z, .56); c = mix(c, PQ['wreg'], a)
        ln = 0; h = 0
        for q in (1.376, 2.7, 4.04, 4.71): ln = ln+seam(X-q)*(f > .06)
        for q in (1.376, 2.04, 2.7, 3.37, 4.04, 4.71, 5.6, 6.4): h = h+rivets(X-q-.04, z)*(f > .09)*(f < .73)*(X < 6.7)
        for q in (.30, .66): h = h+rivets((f-q)*ch, X)*(X > 1.4)*(X < 6.7)
        rd = np.hypot(X-3.0, z-4.55); ln = ln+seam(rd-.10, .008)*top; cap = (rd < .055)*top
        c = c*(1-.26*np.clip(ln, 0, 1))[:, None]; g = np.full(x.shape, .90, np.float32); mt = np.zeros(x.shape, np.float32)
        c[cap] = (.74, .745, .76); mt[cap] = 1; g[cap] = .75
        walk = (X < 1.36)*(z > 4.35)*(z < 6.45)*top; c[walk] = (.030, .031, .034); g[walk] = .10
        bt = (X > 1.52)*(X < 6.86)*(f < .062); c[bt] = BOOT; g[bt] = .45
        h = h*(~bt)*(~walk); col[m] = c; MT[m] = mt; GL[m] = g
        H[m] = .0016*h-.0045*np.clip(ln, 0, 1)+.004*bt+walk*.0012*np.random.default_rng(4).random(x.shape)
    m, x, y, z = reg(.5)                                                      # ---- tail
    if len(x):
        X = np.abs(x); fin = (y > .2) & (X < .2); c = base(x); g = np.full(x.shape, .90, np.float32)
        cf = swoosh_(c, y, z); d = X-3.02+.16*(z-10.2); cs = band(c, d, -.10, -.070, TEAL); cs = mix(cs, NAVY, smooth(-.004, .004, d+.03))
        c = np.where(fin[:, None], cf, cs)
        if PQ.get('no'):
            for s in (-1, 1):
                k = fin & (x*s > 0); u_ = z-10.42-.27*(y-1.45); a, _ = stamp(None, k, PQ['no'], (u_ if s < 0 else -u_)+.235, y-1.27, .36); c = mix(c, (.010, .010, .012), a)
        fs = (z-(10+.1763*(X-.3)))/(1.7-.21*(X-.3))+.25; ff = (z-(10+.268*(y-.5)))/(2-.4141*(y-.5))+.25
        bt = np.where(fin, (ff < .070)*(y > 1.90)*(y < 2.85), (fs < .075)*(X > .62)*(X < 3.05)).astype(bool)
        c[bt] = BOOT; g[bt] = .45
        h = np.where(fin, rivets((ff-.60)*1.5, y)*(y > .9)*(y < 2.85)+rivets(y-1.62, z)*(ff > .1)*(ff < .6), rivets((fs-.60)*1.4, X)*(X > .5)*(X < 3.0)+rivets((fs-.30)*1.4, X)*(X > .6)*(X < 3.0))
        ln = np.where(fin, 0, seam(X-.617)); c = c*(1-.26*ln)[:, None]; col[m] = c; GL[m] = g; H[m] = .0016*h*(~bt)-.0045*ln+.004*bt
    if PQ.get('matt'):                                                        # dull paint, black in front of the pilot
        q = key & (mc[..., 2] > .4) & (GL > .8); GL[q] = PQ['matt']; X = np.abs(P[..., 0]); ag = key & (abs(mc[..., 2]-1) < .1) & (P[..., 2] < 2.4) & (P[..., 2] > .42) & (P[..., 1] > .12) & (X < .22+.17*P[..., 2]); col[ag] = (.014, .014, .015); GL[ag] = .18
    if PQ['metal']:                                                           # bare aluminium wherever no paint went on
        q = key & (mc[..., 2] > .4) & (np.ptp(col, axis=-1) < .035) & (col.mean(-1) > .35) & (col.mean(-1) < .78)
        X = np.abs(P[..., 0]); pn = (np.sin(np.floor(P[..., 2]/.93)*12.9+np.floor(X/.66)*7.3+np.floor(P[..., 1]*1.3)*3.1)*.5+.5); col[q] *= (1.02-.13*pn[q])[:, None]; MT[q] = 1; GL[q] = .80-.07*pn[q]
        ag = key & (abs(mc[..., 2]-1) < .1) & (P[..., 2] < 2.4) & (P[..., 2] > .42) & (P[..., 1] > .12) & (X < .22+.17*P[..., 2]); col[ag] = (.030, .036, .028); MT[ag] = 0; GL[ag] = .22       # no glare in the pilot's eyes
    rb = np.abs(mc-np.array(MAT['ribbon'], np.float32)).max(-1) < .004
    if kind == 'xtr' and rb.any():
        x, y, z = P[rb].T.astype(np.float32); X0 = np.array([-5.6, -5.0, 5.0]); a = np.zeros(x.shape)
        for x0, y0, z0 in [(-5.6, -.445, 4.14)]+[(s*5.0, -.43, 4.62) for s in (-1, 1)]+[(s*(body(.20, 2, -.055)[0]+.045), body(.20, 2)[1]-.03, .20) for s in (-1, 1)]:
            k = (np.abs(x-x0) < .06) & (np.abs(z-z0) < .12); out_ = (x-x0-.012*np.sin(6*np.clip((y0-y)/(.675 if x0 == -5.6 else .52 if abs(x0) > 4 else .57), 0, 1))) > 0
            tt = np.clip((y0-y)/(.675 if x0 == -5.6 else .52 if abs(x0) > 4 else .57), 0, 1); dz = z-z0-.02*tt*np.sin(4*tt)
            a += stamp(None, k, 'REMOVE BEFORE FLIGHT', y0-y-(.03 if x0 == -5.6 else .085 if abs(x0) > 4 else .03), np.where(out_, -dz, dz)+(.019 if x0 == -5.6 else .0145), .038 if x0 == -5.6 else .026, 80)[0]
        col[rb] = mix(col[rb], (.9, .9, .88), np.clip(a, 0, 1))
    m, x, y, z = reg(.25)                                                     # ---- leather
    if len(x):
        X = np.abs(x); c = np.broadcast_to(np.array(SADDLE, np.float32), x.shape+(3,)).copy()
        side = X > .72; bx = np.interp(y, [-.70, -.35, .20, .75], [.315, .290, .272, .235]); d = X-bx; seat = ~side & (y < .77) & ~((y > .68) & (z < 6.2))
        c = mix(c, np.array(SADDLE)*.72, (seat & (d < 0))*1.); pipe = seam(d, .008)*seat; c = mix(c, CREAM, np.clip(pipe*1.3, 0, 1))
        ty = .162; c = mix(c, CREAM, (side & (y > ty))*1.)
        st = lambda d_, s_: seam(d_, .0045)*(np.sin(s_*2*math.pi/.030) > -.2)
        stitch = seat*(st(d-.024, y+z)+st(d+.024, y+z))+side*(st(y-ty-.045, z)+st(y-ty+.045, z)); c = mix(c, (.70, .62, .50), np.clip(stitch, 0, 1)*.8)
        c = c*(1+.10*noise(np.stack([x, y, z], -1), 9, 3))[:, None]; col[m] = c; GL[m] = .36; H[m] = .004*pipe+.0015*stitch
    if kind == 'int':
        q = (np.abs(mc-np.array(MAT['tub'], np.float32)).max(-1) < .004) & (P[..., 1] < -.86); col[q] = (.045, .046, .052); GL[q] = .05      # carpet
        rg = np.random.default_rng(2); n1 = rg.normal(size=(R, R)).astype(np.float32); g_ = (n1+np.roll(n1, 1, 0)+np.roll(n1, 1, 1)+np.roll(n1, (1, 1), (0, 1)))/2     # leather / vinyl grain
        soft = (GL < .37) & (MT < .5); H += g_*.00042*soft; col *= (1+.035*g_*soft)[..., None]
        shade = .34+.66*np.clip(ao, 0, 1)**1.1
    else: shade = .62+.38*np.clip(ao, 0, 1)
    rgb = np.clip(lin2s(np.clip(col*shade[..., None], 0, 1)), 0, 1).astype(np.float32); del col
    # tangent space normal (green up), blue = metalness, alpha = gloss
    N = np.empty((R, R, 4), np.float32); g = []
    for ax, sg in ((1, 1), (0, -1)):
        dP = np.roll(P, -1, ax)-np.roll(P, 1, ax); L = np.sqrt((dP**2).sum(-1)); del dP
        md = np.median(L[::8, ::8][(mc[::8, ::8].sum(-1) > 0)]); ok = (L > .3*md) & (L < 2.2*md) & (L > 0)
        g.append(np.where(ok, sg*(np.roll(H, -1, ax)-np.roll(H, 1, ax))/np.maximum(L, 1e-6), 0).clip(-1, 1))
    q = 1/np.sqrt(g[0]**2+g[1]**2+1); N[..., 0] = .5-.5*g[0]*q; N[..., 1] = .5-.5*g[1]*q; N[..., 2] = MT; N[..., 3] = GL
    return rgb, N
def save(a, name): Image.fromarray((np.clip(a, 0, 1)*255+.5).astype(np.uint8)).save(OUT+'/'+name, compress_level=4)

XT = unwrap_bake('xtr', ('pil', 'gnd'), 0, .20, 1024)
IN = unwrap_bake('int', ('int', 'ckp'), .25, .22, RES); EXB = unwrap_bake('ext', ('ext',), 0, .45, RES*2)
def lit_mats(o):
    l = np.zeros(o['mc'].shape, np.float32)
    for k, v in (('glassred', (1, .10, .08)), ('glassgreen', (.1, 1, .3)), ('lens', (1, .97, .88))): l[np.abs(o['mc']-np.array(MAT[k], np.float32)).max(-1) < .02] = v
    return l
DX = (RES, RES//4)
if not NOBAKE:
    a, nr = paint(IN, 'int'); a4 = np.dstack([a, np.ones(a.shape[:2])]); d = np.asarray(lib.dec_img.resize(DX, Image.LANCZOS))/255.; a4[-DX[1]:] = d
    nr[-DX[1]:] = (.5, .5, 0, .30); save(a4, 'interior.png'); save(nr, 'interior_NRM.png')
    l = lit_mats(IN); l[-DX[1]:] = np.asarray(lib.dec_lit.resize(DX, Image.LANCZOS))/255.; save(l, 'interior_LIT.png'); tick('painted int')
    save(lit_mats(EXB)[::4, ::4], 'exterior_LIT.png'); a, nr = paint(EXB, 'ext'); save(a, 'exterior.png'); save(nr, 'exterior_NRM.png'); del a, nr; tick('painted ext')
    for n_ in [k for k in SCH if k]:
        q = ROOT+'/liveries/'+n_+'/objects'; os.makedirs(q, exist_ok=True); a, nr = paint(EXB, 'ext', n_); save(a, '../liveries/'+n_+'/objects/exterior.png')
        if SCH[n_]['metal'] or SCH[n_].get('matt'): save(nr, '../liveries/'+n_+'/objects/exterior_NRM.png')
        del a, nr; tick('painted '+n_)
    a, nr = paint(XT, 'xtr'); save(a, 'extras.png'); save(nr, 'extras_NRM.png')
# glass: faint blue-grey with a tinted band toward the top; prop disc: radial streaks
g = np.zeros((64, 64, 4)); g[..., :3] = (.30, .40, .46); g[..., 3] = .10; save(g, 'glass_out.png'); g[..., 3] = .045; save(g, 'glass_in.png')
n = 512; yy, xx = np.mgrid[0:n, 0:n]; rr = np.hypot(xx-n/2+.5, yy-n/2+.5)/(n/2); d = np.zeros((n, n, 4)); d[..., :3] = .10
tipb = (rr > .90) & (rr < .97); d[tipb, :3] = (.8, .8, .78); d[..., 3] = np.where(rr < .985, .13*np.clip(rr*3, 0, 1)*(1-.45*rr)+.05*tipb, 0); save(d, 'prop_disc.png')

# ----------------------------------------------------------------- export
by = lambda *l: [o for o in OBJS if meta(o)['layer'] in l]
stat = lambda L: sorted(L, key=lambda o: (meta(o)['decal'], bool(meta(o)['light']), bool(meta(o)['manip']), bool(meta(o)['anim'])))
def merge_static(L):
    """join objects without animation / manipulator into one batch per group"""
    g = {}; out = []
    for o in L:
        x = meta(o)
        k = o.name if x['light'] else json.dumps([x['anim'], x['manip'], x['decal'], x['layer']])
        g.setdefault(k, []).append(o)
    for k, v in g.items():
        if len(v) == 1: out.append(v[0]); continue
        cp = []
        for o in v: c = o.copy(); c.data = o.data.copy(); sc.collection.objects.link(c); cp.append(c)
        select(cp); bpy.ops.object.join(); c = bpy.context.view_layer.objects.active; c['x'] = v[0]['x']; TMP.append(c); out.append(c)
    return stat(out)
TMP = []
PBR = lambda t: ['TEXTURE_NORMAL '+t.replace('../', ''), 'GLOBAL_specular 1.0', 'NORMAL_METALNESS']
IB = I2+'electrical/instrument_brightness_ratio_manual[0]'
# X-Plane only makes manipulators clickable in the _cockpit.obj, so the whole interior goes there
export(ROOT+'/DenzyPlane2_cockpit.obj', merge_static(by('int', 'ckp')), 'objects/interior.png', 'objects/interior_LIT.png', PBR('../objects/interior_NRM.png'), base_light=IB, tail=GLOW)
export(OUT+'/exterior.obj', merge_static(by('ext')), 'exterior.png', 'exterior_LIT.png', PBR('exterior_NRM.png'), base_light=F2+'lights/nav_lights_brightness_ratio[0]')
export(OUT+'/extras.obj', merge_static(by('pil', 'gnd')), 'extras.png', None, PBR('extras_NRM.png'))
export(OUT+'/glass_out.obj', by('gout'), 'glass_out.png', None, ['GLOBAL_specular 1.0', 'BLEND_GLASS'])
export(OUT+'/glass_in.obj', by('gin'), 'glass_in.png', None, ['GLOBAL_specular 0.6', 'BLEND_GLASS'])
# screens: raw because of ATTR_cockpit_device
V, I_, C = [], [], []
for k, (t, dev) in enumerate((('n1', 'G1000_PFD1'), ('n3', 'G1000_MFD'))):
    o = by('scr_'+t)[0]; me = o.data
    for l, uv in zip(me.polygons[0].loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))):
        V.append('VT %s 0 0 1 %g %g' % (fm(xp(me.vertices[me.loops[l].vertex_index].co)), *uv))
    I_ += [4*k+i for i in (0, 2, 1, 0, 3, 2)]; C += ['ATTR_cockpit_device %s 1 1 1' % dev, 'TRIS %d 6' % (6*k)]
open(OUT+'/screens.obj', 'w').write('\n'.join(['A', '800', 'OBJ', '', 'TEXTURE screens.png', 'GLOBAL_specular 0.3', 'POINT_COUNTS 8 0 0 12', '']+V+['IDX %d' % i for i in I_]+['']+C)+'\n')
save(np.zeros((16, 16, 3)), 'screens.png')
# prop disc
V = []; I_ = []; N = 48; R_ = PROP_R*FT
for s in (1, -1):
    b = len(V); V.append('VT 0 %g %g 0 0 %d .5 .5' % (-.05*FT, -.4*FT, s))
    for i in range(N+1):
        a = 2*math.pi*i/N; V.append('VT %f %f %f 0 0 %d %f %f' % (R_*math.cos(a), -.05*FT+R_*math.sin(a), -.4*FT, s, .5+.5*math.cos(a), .5+.5*math.sin(a)))
    for i in range(N): I_ += [b, b+2+i, b+1+i] if s > 0 else [b, b+1+i, b+2+i]
open(OUT+'/prop_disc.obj', 'w').write('\n'.join(['A', '800', 'OBJ', '', 'TEXTURE prop_disc.png', 'POINT_COUNTS %d 0 0 %d' % (len(V), len(I_)), '']+V+['IDX %d' % i for i in I_]
    + ['', 'ATTR_no_shadow' if False else '', 'ANIM_begin', 'ANIM_hide 0 0 %sengines/prop_is_disc[0]' % F2, 'TRIS 0 %d' % len(I_), 'ANIM_end'])+'\n')
# lights (metres)
m = lambda x, y, z: '%.4f %.4f %.4f' % (x*FT, y*FT, z*FT)
L = ['A', '800', 'OBJ', '', 'TEXTURE', 'POINT_COUNTS 0 0 0 0', '',
     'LIGHT_PARAM airplane_nav_left_size %s 0.5 -0.4' % m(-7.375, -.06, 4.36), 'LIGHT_PARAM airplane_nav_right_size %s 0.5 0.4' % m(7.375, -.06, 4.36),
     'LIGHT_PARAM airplane_nav_tail_size %s 0.5 0.4' % m(0, .05, 12.05), 'LIGHT_PARAM airplane_beacon_rotate %s 0.6 0' % m(0, 3.14, 10.80)]
for s in (-1, 1): L += ['LIGHT_PARAM airplane_strobe_dir %s 0 0 0 0 1.6 %g 0 0 0.48' % (m(s*7.475, -.06, 4.75), s*.51),
                        'LIGHT_PARAM airplane_strobe_sp %s 1 1 1 0 5.5 %d 0 0 1' % (m(s*7.475, -.06, 4.75), s)]
for k, x, d, cone in (('landing', -.30, 300, .95), ('taxi', .30, 200, .93)):
    q = m(x*.9, -.45, .25); L += ['LIGHT_PARAM airplane_%s_core %s 0 0 -1 0 0.2' % (k, q), 'LIGHT_PARAM airplane_%s_flare %s 0 0 -1 0 2.5' % (k, q),
                              'LIGHT_PARAM airplane_%s_glow %s 0 0 -1 0 0.4' % (k, q), 'LIGHT_PARAM airplane_%s_sp %s 1 1 1 0 %d %g' % (k, q, d, cone)]
open(OUT+'/lights.obj', 'w').write('\n'.join(L)+'\n')
exec(open(HERE+'/rain.py').read())
exec(open(HERE+'/weather.py').read())
for o in TMP: bpy.data.objects.remove(o)
tick('exported')

# ----------------------------------------------------------------- .blend with viewable materials
def vmat(name, tex, alpha=None, rough=.5, coat=0, nrm=None):
    mt = bpy.data.materials.new(name); mt.use_nodes = True; nt = mt.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Roughness'].default_value = rough; b.inputs['Coat Weight'].default_value = coat
    if tex:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(OUT+'/'+tex); nt.links.new(t.outputs[0], b.inputs['Base Color'])
        if alpha == 'tex': nt.links.new(t.outputs[1], b.inputs['Alpha'])
    if nrm:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(OUT+'/'+nrm); t.image.colorspace_settings.name = 'Non-Color'; t.image.alpha_mode = 'CHANNEL_PACKED'
        sp = nt.nodes.new('ShaderNodeSeparateColor'); cb = nt.nodes.new('ShaderNodeCombineColor'); nm = nt.nodes.new('ShaderNodeNormalMap'); iv = nt.nodes.new('ShaderNodeInvert')
        cb.inputs[2].default_value = 1; nt.links.new(t.outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[0], cb.inputs[0]); nt.links.new(sp.outputs[1], cb.inputs[1])
        nt.links.new(cb.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], b.inputs['Normal']); nt.links.new(sp.outputs[2], b.inputs['Metallic'])
        nt.links.new(t.outputs[1], iv.inputs['Color']); nt.links.new(iv.outputs[0], b.inputs['Roughness'])
    if isinstance(alpha, float): b.inputs['Alpha'].default_value = alpha; b.inputs['Base Color'].default_value = (.6, .72, .8, 1)
    return mt
if not os.path.exists(OUT+'/interior.png'): save(np.ones((8, 8, 3))*.5, 'interior.png'); save(np.ones((8, 8, 3))*.5, 'exterior.png')
vm = dict(int=vmat('Interior', 'interior.png', 'tex', nrm='interior_NRM.png'), ext=vmat('Exterior', 'exterior.png', nrm='exterior_NRM.png'), gout=vmat('Canopy', None, .10, .02))
vm['pil'] = vm['gnd'] = vmat('Extras', 'extras.png', nrm='extras_NRM.png'); vm['ckp'] = vm['int']; vm['gin'] = vm['gout']; scr = vmat('Screen', None, None, .1)
next(n for n in scr.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.01, .012, .02, 1)
cols = {}
for o in OBJS:
    l = meta(o)['layer']; o.data.materials.clear(); o.data.materials.append(scr if o.name.startswith('tab_scr') else vm.get(l, scr))
    c = cols.get(l[:3]) or cols.setdefault(l[:3], bpy.data.collections.new({'int': 'Interior', 'ckp': 'Controls', 'ext': 'Exterior', 'pil': 'Pilot', 'gnd': 'Parked', 'gou': 'Glass outer', 'gin': 'Glass inner', 'scr': 'Screens'}[l[:3]]))
    c.objects.link(o); sc.collection.objects.unlink(o)
for c in cols.values(): sc.collection.children.link(c)
for i in [i for i in bpy.data.images if i.users == 0]: bpy.data.images.remove(i)
bpy.ops.wm.save_as_mainfile(filepath=HERE+'/DenzyPlane2.blend', relative_remap=True); tick('saved')
