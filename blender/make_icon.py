"""Renders the X-Plane 11 menu icons in the stock style: nose to the right, prop spinning, reflection on the ground.
   blender -b blender/DenzyPlane2.blend -P blender/make_icon.py      (run build.py first)
   Makes the icons of the default paint and of every livery. Names after -- pick some: -- default Kenya"""
import bpy, math, os, sys, tempfile
import numpy as np
from mathutils import Vector, Matrix
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); FT = .3048
B = lambda x, y, z: Vector((x*FT, -z*FT, y*FT))                     # Plane Maker feet -> Blender
EYE, AIM = (27, 13.5, -33), (0, .2, 5.2)                             # far away with a long lens
sc = bpy.context.scene; EXTRA = {o.name for n in ('Pilot', 'Parked') for o in bpy.data.collections[n].objects}
for o in sc.objects:
    if o.name.startswith('blade') or o.name in EXTRA: o.hide_render = True
# spinning prop
n = 64; V = [B(0, -.05, -.4)]+[B(1.35*math.cos(2*math.pi*i/n), -.05+1.35*math.sin(2*math.pi*i/n), -.4) for i in range(n)]
me = bpy.data.meshes.new('disc'); me.from_pydata(V, [], [(0, 1+i, 1+(i+1) % n) for i in range(n)]); uv = me.uv_layers.new()
for l in me.loops:
    k = l.vertex_index-1; uv.data[l.index].uv = (.5, .5) if k < 0 else (.5+.5*math.cos(2*math.pi*k/n), .5+.5*math.sin(2*math.pi*k/n))
m = bpy.data.materials.new('disc'); m.use_nodes = True; nt = m.node_tree; b = next(q for q in nt.nodes if q.type == 'BSDF_PRINCIPLED')
# three smeared blades on a faint dark disc
q = 512; yy, xx = np.mgrid[0:q, 0:q]; dx, dy = (xx+.5)/q*2-1, (yy+.5)/q*2-1; rr = np.hypot(dx, dy); th = (np.arctan2(dx, dy)+math.pi/9) % (2*math.pi/3); th = np.minimum(th, 2*math.pi/3-th)
px = np.zeros((q, q, 4), np.float32); px[..., :3] = .02; px[..., 3] = (.13+.62*np.exp(-(th/.17)**2)+.12*np.exp(-(th/.45)**2))*np.clip((1-rr)/.10, 0, 1)
im = bpy.data.images.new('blur', q, q, alpha=True); im.pixels.foreach_set(px.ravel()); im.pack()
t = nt.nodes.new('ShaderNodeTexImage'); t.image = im; nt.links.new(t.outputs[0], b.inputs['Base Color'])
g = nt.nodes.new('ShaderNodeMath'); g.operation = 'MULTIPLY'; g.inputs[1].default_value = 1; nt.links.new(t.outputs[1], g.inputs[0]); nt.links.new(g.outputs[0], b.inputs['Alpha'])
me.materials.append(m); sc.collection.objects.link(bpy.data.objects.new('disc', me))
# stand it on its wheels: nose wheel bottom y -1.907 at z 1.67, main wheels y -1.75 at z 5.5
tilt = Matrix.Rotation(-math.atan2(1.75-1.907, 5.5-1.67), 4, 'X'); piv = Matrix.Translation(B(0, -1.75, 5.5))
for o in sc.objects:
    if o.parent is None: o.matrix_world = piv @ tilt @ piv.inverted() @ o.matrix_world
GROUND = -1.75
w = sc.world or bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = next(q for q in w.node_tree.nodes if q.type == 'BACKGROUND')
bg.inputs[0].default_value = (.80, .87, 1, 1); bg.inputs[1].default_value = .55
s = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); s.data.energy = 3.0; s.data.angle = .05; s.rotation_euler = B(-14, -26, 22).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(s)
c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(c); sc.camera = c; c.data.lens = 78
r = sc.render; r.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 5; sc.cycles.transparent_max_bounces = 12
r.film_transparent = True; r.resolution_x, r.resolution_y = 1920, 1440; r.resolution_percentage = 100; sc.view_settings.view_transform = 'Standard'
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'
def shot(mirror):
    f = (lambda p: (p[0], 2*GROUND-p[1], p[2])) if mirror else (lambda p: p)
    e, a = B(*f(EYE)), B(*f(AIM)); c.location = e; c.rotation_euler = (a-e).to_track_quat('-Z', 'Y').to_euler()
    p = os.path.join(tempfile.gettempdir(), 'dp2_icon_%d_%d.png' % (os.getpid(), mirror)); r.filepath = p; bpy.ops.render.render(write_still=True)
    im = Image.open(p).convert('RGBA'); im.load(); os.remove(p); return im.transpose(Image.FLIP_TOP_BOTTOM) if mirror else im
LIV = ROOT+'/liveries'; names = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['default']+sorted(os.listdir(LIV))
TEX = [i for i in bpy.data.images if os.path.basename(i.filepath) in ('exterior.png', 'exterior_NRM.png')]
for livery in names:
    out = ROOT if livery == 'default' else LIV+'/'+livery
    for i in TEX:
        f = '/objects/'+os.path.basename(i.filepath); i.filepath = out+f if os.path.exists(out+f) else ROOT+f; i.reload()
    plane, refl = shot(False), shot(True)          # the reflection is the view from below the ground, flipped
    box = lambda im: Image.fromarray((np.asarray(im)[..., 3] > 40).astype(np.uint8)*255).getbbox()
    a = np.asarray(refl).astype(np.float32); y0, y1 = box(plane)[3], box(refl)[3]; top = box(refl)[1]
    fade = np.clip(1-(np.arange(a.shape[0])-top)/(y1-top), 0, 1)[:, None]; a[..., 3] *= .10+.22*fade
    full = Image.alpha_composite(Image.fromarray(a.astype(np.uint8)), plane)
    b0, b1 = box(plane), box(refl); bb = (min(b0[0], b1[0]), b0[1], max(b0[2], b1[2]), max(b0[3], b1[3])); art = full.crop(bb)
    def fit(W, H, w, h, name):
        k = min(w/art.width, h/art.height); q = art.resize((round(art.width*k), round(art.height*k)), Image.LANCZOS)
        o = Image.new('RGBA', (W, H)); o.paste(q, ((W-q.width)//2, (H-q.height)//2)); o.save(out+'/DenzyPlane2_icon11'+name); print(out, name, q.size)
    fit(800, 450, 620, 390, '.png'); fit(174, 107, 146, 92, '_thumb.png')
