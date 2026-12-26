"""Helpers for build.py.  Everything is authored in Plane Maker space:
feet, x = right, y = up, z = aft.  Blender gets metres, Z up."""
import bpy, bmesh, math, json
import numpy as np
from mathutils import Vector, Matrix
from PIL import Image, ImageDraw, ImageFont

FT = 0.3048
def B(p): return Vector((p[0]*FT, -p[2]*FT, p[1]*FT))

def pchip(xs, ys):
    """monotone cubic interpolation (Fritsch-Carlson)"""
    xs = np.array(xs, float); ys = np.array(ys, float)
    h = np.diff(xs); d = np.diff(ys)/h
    m = np.zeros(len(xs)); m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(xs)-1):
        if d[i-1]*d[i] > 0:
            a, b = 2*h[i]+h[i-1], h[i]+2*h[i-1]
            m[i] = (a+b)/(a/d[i-1]+b/d[i])
    def f(x):
        x = min(max(x, xs[0]), xs[-1])
        i = min(max(int(np.searchsorted(xs, x))-1, 0), len(h)-1)
        t = (x-xs[i])/h[i]
        return float((1+2*t)*(1-t)**2*ys[i] + t*(1-t)**2*h[i]*m[i]
                     + t*t*(3-2*t)*ys[i+1] + t*t*(t-1)*h[i]*m[i+1])
    return f

# ---------------------------------------------------------------- materials
# key colours (r=1,g=0) are painted by position in the texture step
MAT = dict(
    fuse=(1, 0, 1), wing=(1, 0, .75), tail=(1, 0, .5), fabric=(1, 0, .25),
    panel=(.095, .10, .108), bezel=(.028, .029, .032), key=(.075, .077, .082),
    tub=(.50, .455, .385), floor=(.050, .050, .055), dash=(.030, .030, .032),
    console=(.070, .071, .076), metal=(.52, .53, .55), dark=(.02, .02, .022),
    knob=(.05, .05, .055), black=(.012, .012, .013), red=(.62, .035, .03),
    blue=(.03, .10, .5), orange=(.85, .27, .03), white=(.8, .8, .78),
    grey=(.3, .31, .33), belt=(.045, .046, .052), tyre=(.028, .028, .03),
    prop=(.045, .045, .05), exhaust=(.40, .365, .33), chrome=(.80, .805, .82), frame=(.11, .115, .125),
    bay=(.27, .33, .17),
    grass=(.36, .37, .075), shirt=(.21, .29, .40), shirt2=(.17, .24, .34), jeans=(.045, .058, .095), skin=(.34, .185, .11), hair=(.014, .011, .010), boots=(.115, .058, .030), shades=(.010, .010, .015),
    headset=(.14, .16, .15), safety=(.80, .46, .015), rope=(.52, .44, .30), cover=(.55, .016, .018), ribbon=(.70, .020, .022), glassred=(.8, .03, .03), glassgreen=(.02, .6, .12), lens=(.85, .87, .9))

OBJS = []
def finish(name, bm, mat, layer, sharp=35, bevel=0, seg=2, subsurf=0, recalc=True,
           anim=None, manip=None, light=None, decal=False):
    if recalc: bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects: o.select_set(False)
    ob.select_set(True)
    if bevel:
        m = ob.modifiers.new('b', 'BEVEL'); m.width = bevel*FT; m.segments = seg
        m.limit_method = 'ANGLE'; m.angle_limit = math.radians(40)
    if subsurf:
        m = ob.modifiers.new('s', 'SUBSURF'); m.levels = subsurf
    for m in list(ob.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    me = ob.data
    for p in me.polygons: p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(sharp))
    ob['x'] = json.dumps(dict(mat=mat, layer=layer, anim=anim or [], manip=manip,
                              light=light, decal=decal))
    OBJS.append(ob)
    return ob

def poly(name, verts, faces, mat, layer, **k):
    bm = bmesh.new(); vs = [bm.verts.new(B(v)) for v in verts]
    for f in faces:
        try: bm.faces.new([vs[i] for i in f])
        except ValueError: pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    return finish(name, bm, mat, layer, **k)

def grid(name, rows, mat, layer, closed=False, outward=None, inward=None, caps=False, **k):
    """rows: list of equal-length point lists. outward/inward: f(center)->reference point"""
    n = len(rows[0]); V = [p for r in rows for p in r]; F = []
    for i in range(len(rows)-1):
        for j in range(n if closed else n-1):
            a, b = i*n+j, i*n+(j+1) % n
            F.append((a, b, b+n, a+n))
    if caps: F += [tuple(range(n))[::-1], tuple(range((len(rows)-1)*n, len(rows)*n))]
    if outward is None and inward is None: return poly(name, V, F, mat, layer, **k)
    bm = bmesh.new(); vs = [bm.verts.new(B(v)) for v in V]
    for f in F: bm.faces.new([vs[i] for i in f])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    ref = outward or inward
    bm.normal_update()
    s = 0
    for f in bm.faces:
        c = f.calc_center_median(); q = B(ref((c.x/FT, c.z/FT, -c.y/FT)))
        s += (1 if f.normal.dot(c-q) > 0 else -1)*f.calc_area()
    # neighbouring faces share one winding, so flip the sheet as a whole
    if (s > 0) != (outward is not None): bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return finish(name, bm, mat, layer, recalc=False, **k)

def box(name, c, s, mat, layer, rot=None, bevel=.008, **k):
    x, y, z = s[0]/2, s[1]/2, s[2]/2
    V = [Vector((a*x, b*y, d*z)) for a in (-1, 1) for b in (-1, 1) for d in (-1, 1)]
    if rot: V = [Matrix.Rotation(math.radians(rot[1]), 3, Vector(rot[0])) @ v for v in V]
    V = [tuple(v+Vector(c)) for v in V]
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return poly(name, V, F, mat, layer, bevel=bevel, **k)

def basis(d):
    d = Vector(d).normalized()
    a = Vector((0, 1, 0)) if abs(d.y) < .9 else Vector((1, 0, 0))
    u = d.cross(a).normalized(); return u, d.cross(u).normalized(), d

def lathe(name, base, d, prof, mat, layer, n=24, knurl=0, caps=True, **k):
    """revolve [(dist along d, radius)...] around axis d from base"""
    u, v, d = basis(d); base = Vector(base); rows = []
    for t, r in prof:
        r = max(r, 1e-5)
        rows.append([tuple(base+d*t+(u*math.cos(a)+v*math.sin(a))*r*(1-(knurl if i % 2 else 0)))
                     for i in range(n) for a in [2*math.pi*i/n]])
    return grid(name, rows, mat, layer, closed=True, caps=caps, **k)

def cyl(name, a, b, r, mat, layer, r2=None, n=16, **k):
    a, b = Vector(a), Vector(b)
    return lathe(name, a, b-a, [(0, r), ((b-a).length, r if r2 is None else r2)], mat, layer, n=n, **k)

def tube(name, pts, r, mat, layer, n=12, **k):
    pts = [Vector(p) for p in pts]; rows = []
    for i, p in enumerate(pts):
        d = (pts[min(i+1, len(pts)-1)]-pts[max(i-1, 0)])
        u, v, _ = basis(d)
        rows.append([tuple(p+(u*math.cos(a)+v*math.sin(a))*r) for a in np.linspace(0, 2*math.pi, n, False)])
    return grid(name, rows, mat, layer, closed=True, caps=True, **k)

def strip(name, pts, w, t, side, mat, layer, **k):
    """flat strap following pts; side = width direction"""
    s = Vector(side).normalized(); pts = [Vector(p) for p in pts]; rows = []
    for i, p in enumerate(pts):
        d = pts[min(i+1, len(pts)-1)]-pts[max(i-1, 0)]; nrm = d.cross(s).normalized()
        rows.append([tuple(p+s*a*w/2+nrm*b*t/2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    return grid(name, rows, mat, layer, closed=True, caps=True, **k)

# ---------------------------------------------------------------- decals
DW, DH = 2048, 512
dec_img = Image.new('RGBA', (DW, DH), (0, 0, 0, 0))
dec_lit = Image.new('RGB', (DW, DH), (0, 0, 0))
_sh = [0, 0, 0]
_cache = {}
FONT = '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf'
def font(px):
    for f in (FONT, '/usr/share/fonts/liberation/LiberationSans-Bold.ttf'):
        try: return ImageFont.truetype(f, px)
        except OSError: pass
    return ImageFont.load_default(px)

def alloc(img, lit=None, key=None):
    """place an RGBA image in the decal strip, return uv rect"""
    if key in _cache: return _cache[key]
    w, h = img.size
    if _sh[0]+w+4 > DW: _sh[0] = 0; _sh[1] += _sh[2]+4; _sh[2] = 0
    x, y = _sh[0], _sh[1]
    assert y+h <= DH, 'decal strip full'
    dec_img.paste(img, (x, y))
    if lit is not None: dec_lit.paste(lit.convert('RGB'), (x, y))
    _sh[0] += w+4; _sh[2] = max(_sh[2], h)
    r = (x/DW, (1-(y+h)/DH)*.25, (x+w)/DW, (1-y/DH)*.25)
    if key: _cache[key] = r
    return r

def text_img(t, px, fg=(225, 228, 230), bg=None, pad=3, lit=None):
    f = font(px); d = ImageDraw.Draw(Image.new('L', (4, 4)))
    lines = t.split('\n'); w = max(int(d.textlength(s, font=f)) for s in lines)+2*pad
    h = int(px*1.15)*len(lines)+2*pad
    im = Image.new('RGBA', (w, h), (bg+(255,)) if bg else fg+(0,))
    li = Image.new('RGB', (w, h))
    for i, s in enumerate(lines):
        p = (w/2, pad+int(px*1.15)*(i+.5))
        ImageDraw.Draw(im).text(p, s, fg+(255,), font=f, anchor='mm')
        ImageDraw.Draw(li).text(p, s, lit or fg, font=f, anchor='mm')
    return im, li

def quad(name, c, right, up, w, h, uv, layer, **k):
    c, r, u = Vector(c), Vector(right).normalized()*w/2, Vector(up).normalized()*h/2
    bm = bmesh.new(); lay = bm.loops.layers.uv.new('UV')
    vs = [bm.verts.new(B(p)) for p in (c-r-u, c+r-u, c+r+u, c-r+u)]
    f = bm.faces.new(vs)
    for l, t in zip(f.loops, ((uv[0], uv[1]), (uv[2], uv[1]), (uv[2], uv[3]), (uv[0], uv[3]))): l[lay].uv = t
    return finish(name, bm, 'white', layer, recalc=False, decal=True, **k)

AFT = ((1, 0, 0), (0, 1, 0)); UP = ((1, 0, 0), (0, 0, -1))
def label(t, c, h, layer='int', face=AFT, px=20, fg=(225, 228, 230), bg=None, **k):
    """text decal, h = height in ft of one line"""
    im, li = text_img(t, px, fg, bg)
    uv = alloc(im, li, key=('t', t, px, fg, bg))
    s = h/px
    return quad('lbl_'+t[:12], c, face[0], face[1], im.size[0]*s, im.size[1]*s, uv, layer, **k)

def radial_uv(name, base, r, uv, layer, n=40, **k):
    """disc facing aft with a square texture"""
    bm = bmesh.new(); lay = bm.loops.layers.uv.new('UV')
    A = [2*math.pi*i/n for i in range(n)]
    f = bm.faces.new([bm.verts.new(B((base[0]+r*math.cos(a), base[1]+r*math.sin(a), base[2]))) for a in A])
    for l, a in zip(f.loops, A):
        l[lay].uv = (uv[0]+(uv[2]-uv[0])*(.5+.5*math.cos(a)), uv[1]+(uv[3]-uv[1])*(.5+.5*math.sin(a)))
    return finish(name, bm, 'white', layer, recalc=False, decal=True, **k)

# ---------------------------------------------------------------- animation ops
def rot(pivot, axis, keys, dref, loop=None): return ['rot', list(pivot), list(axis), [list(k) for k in keys], dref]+([loop] if loop else [])
def trans(keys, dref): return ['trans', [[v, list(d)] for v, d in keys], dref]
def hide(a, b, dref): return ['hide', a, b, dref]
def show(a, b, dref): return ['show', a, b, dref]

# ---------------------------------------------------------------- OBJ8 export
def xp(p): return (p[0], p[2], -p[1])          # blender metres -> X-Plane metres
def fm(v): return ' '.join('%.6f' % (0 if abs(a) < 5e-7 else a) for a in v)

def export(path, objs, tex=None, lit=None, header=(), base_light=None, uvs=None, flip=False, tail=()):
    VT, ID, idx, body = [], {}, [], []
    cur = dict(manip=None, light=base_light, any=False)
    def geo(ob):
        me = ob.data; me.calc_loop_triangles(); s = len(idx)
        uvl = me.uv_layers.active.data if me.uv_layers.active else None
        cn = me.corner_normals
        for t in me.loop_triangles:
            for li in (t.loops if flip else reversed(t.loops)):
                p = me.vertices[me.loops[li].vertex_index].co; n = Vector(cn[li].vector)
                if flip: n = -n
                uv = uvl[li].uv if uvl else (0, 0)
                key = fm(xp(p))+' '+fm(xp(n))+' %.5f %.5f' % (uv[0], uv[1])
                if key not in ID: ID[key] = len(VT); VT.append('VT '+key)
                idx.append(ID[key])
        return s, len(idx)-s
    if base_light: body.append('ATTR_light_level 0 1 '+base_light)
    for ob in objs:
        x = json.loads(ob['x']); s, n = geo(ob)
        if x['light'] != cur['light'] and (x['light'] or base_light):
            body.append('ATTR_light_level 0 1 '+(x['light'] or base_light)); cur['light'] = x['light']
            if not x['light']: cur['light'] = None
        scr = ob.name.startswith('tab_scr')       # the tablet shows a piece of the plane's panel texture
        if x['manip'] != cur['manip'] and not scr:
            body.append(x['manip'] or 'ATTR_manip_none'); cur['manip'] = x['manip']
        if x['anim']: body.append('ANIM_begin')
        for a in x['anim']:
            if a[0] == 'rot':       # tiny angles become 0: X-Plane reads 1e-06 as 1
                p = [c*FT for c in a[1]]; q = [-c for c in p]
                body.append('ANIM_trans %s %s 0 0 none' % (fm(p), fm(p)))
                body.append('ANIM_rotate_begin %s %s' % (fm(a[2]), a[4]))
                body += ['ANIM_rotate_key %g %g' % tuple(0 if abs(q) < 1e-4 else q for q in k) for k in a[3]]+(['ANIM_keyframe_loop %.8g' % a[5]] if len(a) > 5 else [])+['ANIM_rotate_end']
                body.append('ANIM_trans %s %s 0 0 none' % (fm(q), fm(q)))
            elif a[0] == 'trans':
                body.append('ANIM_trans_begin '+a[2])
                body += ['ANIM_trans_key %g %s' % (v, fm([c*FT for c in d])) for v, d in a[1]]+['ANIM_trans_end']
            else: body.append('ANIM_%s %g %g %s' % tuple(a))
        if scr: body.append('ATTR_cockpit'); cur['manip'] = 'x'        # no manipulator, not even _none: X-Plane would not tell where the mouse is on it
        body += ['TRIS %d %d' % (s, n)]+['ATTR_no_cockpit']*scr
        if x['anim']: body.append('ANIM_end')
    L = ['A', '800', 'OBJ', '']
    if tex: L.append('TEXTURE '+tex)
    if lit: L.append('TEXTURE_LIT '+lit)
    L += list(header)+['POINT_COUNTS %d 0 0 %d' % (len(VT), len(idx)), '']+VT+['']
    i = 0
    while i+10 <= len(idx): L.append('IDX10 '+' '.join(map(str, idx[i:i+10]))); i += 10
    L += ['IDX %d' % j for j in idx[i:]]+['']+body+list(tail)
    open(path, 'w').write('\n'.join(L)+'\n')
    print('  %-28s %6d verts %6d tris' % (path.split('/')[-1], len(VT), len(idx)//3))
