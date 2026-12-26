# Objects for librain, which draws the rain on the glass (exec'ed by finish.py). They are not in Plane Maker: plugins/DenzyRain loads them.
# front, hatch: the glass, unfolded from the roof line onto the square where the water moves. x goes from the left sill to the right, y from the nose to the tail, 1 is the widest way around.
#               librain throws away faces that are mirrored on the square, and each glass costs frame rate
# mask: everything in the cabin that can hide a piece of glass from the pilot
os.makedirs(OUT+'/librain', exist_ok=True)
def rainglass(name, za, zb, n, m, moves):
    P = [[Vector(canopy(z, 180-180*j/m)) for j in range(m+1)] for z in stations(za, zb, n)]
    U = [[0]*(m+1) for _ in P]; W_ = [[0]*(m+1) for _ in P]
    for i, r in enumerate(P):
        for j in range(1, m+1): U[i][j] = U[i][j-1]+(r[j]-r[j-1]).length
        if i:
            for j in range(m+1): W_[i][j] = W_[i-1][j]+(r[j]-P[i-1][j]).length
        U[i] = [u-U[i][-1]/2 for u in U[i]]
    V, I = [], []
    for i in range(len(P)):
        for j in range(m+1):
            a = P[min(i+1, len(P)-1)][j]-P[max(i-1, 0)][j]; b = P[i][min(j+1, m)]-P[i][max(j-1, 0)]
            nn = a.cross(b); nn = nn.normalized() if nn.length > 1e-9 else Vector((0, 1, 0)); p = P[i][j]
            if nn.dot(p-Vector((0, .4, p.z))) > 0: nn = -nn         # facing the pilot
            V.append('VT %s %s %.5f %.5f' % (fm(p*FT), fm(nn), .5+U[i][j]/GW, W_[i][j]/GW))
    for i in range(len(P)-1):
        for j in range(m):
            q = [i*(m+1)+j, i*(m+1)+j+1, (i+1)*(m+1)+j+1, (i+1)*(m+1)+j]
            c = (P[i][j+1]-P[i][j]).cross(P[i+1][j+1]-P[i][j]); f = P[i][j]-Vector((0, .4, P[i][j].z))
            if c.dot(f) < 0: q = q[::-1]                         # clockwise as the pilot sees it
            I += [q[0], q[1], q[2], q[0], q[2], q[3]]
    us = [.5+u/GW for r in U for u in r]; ws = [w/GW for r in W_ for w in r]; print('  librain/%-8s %5d verts, x %.2f to %.2f, y %.2f to %.2f' % (name, len(V), min(us), max(us), min(ws), max(ws)))
    B_, E_ = [], []
    if moves:
        p = [c*FT for c in OPEN[1]]; k = [-c for c in p]
        B_ = ['ANIM_begin', 'ANIM_trans_begin sim/flightmodel2/misc/canopy_open_ratio', 'ANIM_trans_key 0 '+fm(p), 'ANIM_trans_key 1 '+fm(p), 'ANIM_trans_end', 'ANIM_rotate_begin %s %s' % (fm(OPEN[2]), OPEN[4])]
        B_ += ['ANIM_rotate_key %g %g' % tuple(q) for q in OPEN[3]]+['ANIM_rotate_end', 'ANIM_trans_begin sim/flightmodel2/misc/canopy_open_ratio', 'ANIM_trans_key 0 '+fm(k), 'ANIM_trans_key 1 '+fm(k), 'ANIM_trans_end']; E_ = ['ANIM_end']
    open(OUT+'/librain/%s.obj' % name, 'w').write('\n'.join(['A', '800', 'OBJ', '', 'POINT_COUNTS %d 0 0 %d' % (len(V), len(I)), '']+V+['IDX %d' % i for i in I]+['']+B_+['TRIS 0 %d' % len(I)]+E_)+'\n')
def around(z, n=60): q = [Vector(canopy(z, 180*j/n)) for j in range(n+1)]; return sum((q[j+1]-q[j]).length for j in range(n))
GW = max(around(z) for z in stations(Zf, Zaft, 30))*1.01
rainglass('front', Zf+.002, Zbow-.03, 26, 28, 0); rainglass('hatch', Zbow+.03, Zaft-.03, 20, 28, 1)

low = min(canopy(z, 0)[1] for z in stations(Zf, Zaft, 30))*FT-.03; M = []
still_ = ('canopy_open_ratio', 'denzy/cabin/shade', 'denzy/cabin/hula', 'denzy/tablet/', 'denzy/cabin/headset')
for o in by('int', 'ckp', 'pil')+[o for o in by('ext') if o.name.split('.')[0] in ('bow_fixed', 'bow_moving', 'aft_moving') or o.name.startswith(('sill', 'wsil'))]:
    x = json.loads(o['x'])
    if x['decal'] or any(not str(a).count('canopy_open_ratio') and not any(s in str(a) for s in still_) for a in x['anim']): continue
    if 'denzy/tablet/' not in o['x'] and max((o.matrix_world@v.co).z for v in o.data.vertices) < low: continue         # the tablet rests low, but comes up in the hand
    c = o.copy(); c.data = o.data.copy(); sc.collection.objects.link(c); TMP.append(c); M.append(c)
    c['x'] = json.dumps({**x, 'light': None, 'manip': None, 'layer': 'mask'})
export(OUT+'/librain/mask.obj', merge_static(M))
