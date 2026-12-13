# AFTERSHOCK hero: a San Francisco block rendered in Cycles. Run:
#   Blender -b -P scripts/render-street.py -- test (2 stills + scored) | -- full (writes public/street)
# Blender axes: facades at y=0 facing -y (the street), z up. Units are metres.
import bpy, bmesh, sys, math, random, os
from mathutils import Matrix, Vector

MODE = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else 'test'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'public', 'street')
os.makedirs(OUT, exist_ok=True)
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------------- materials ----------------
def lin(h):  # sRGB hex -> linear rgba
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1]

def mat(name, col, rough=0.5, coat=0.0, metal=0.0, emit=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = lin(col) if isinstance(col, str) else col
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = coat
    if emit: b.inputs['Emission Color'].default_value = lin(emit); b.inputs['Emission Strength'].default_value = 1.5
    return m

def textured(m, kind, scale, strength=0.3, var=0.08):
    """Adds object-space procedural detail: siding bands, stucco/asphalt noise or paving joints."""
    nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); base = b.inputs['Base Color'].default_value[:]
    noise = N.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 3; noise.inputs['Detail'].default_value = 8
    L.new(tc.outputs['Object'], noise.inputs['Vector'])
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    mix.inputs['Factor'].default_value = var; mix.inputs['A'].default_value = base
    L.new(noise.outputs['Color'], mix.inputs['B']); L.new(mix.outputs['Result'], b.inputs['Base Color'])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = strength; bump.inputs['Distance'].default_value = 0.02
    if kind == 'siding':  # horizontal clapboards
        w = N.new('ShaderNodeTexWave'); w.bands_direction = 'Z'; w.wave_profile = 'SAW'; w.inputs['Scale'].default_value = scale
        L.new(tc.outputs['Object'], w.inputs['Vector']); L.new(w.outputs['Fac'], bump.inputs['Height'])
    elif kind == 'paving':  # concrete slabs with joints
        br = N.new('ShaderNodeTexBrick'); br.offset = 0; br.inputs['Scale'].default_value = scale
        br.inputs['Mortar Size'].default_value = 0.004; br.inputs['Brick Width'].default_value = 1; br.inputs['Row Height'].default_value = 1
        br.inputs['Color1'].default_value = base; br.inputs['Color2'].default_value = base; br.inputs['Mortar'].default_value = (0.08, 0.08, 0.08, 1)
        L.new(tc.outputs['Object'], br.inputs['Vector']); mix.inputs['A'].default_value = (1, 1, 1, 1)
        m2 = N.new('ShaderNodeMix'); m2.data_type = 'RGBA'; m2.blend_type = 'MULTIPLY'; m2.inputs['Factor'].default_value = 1
        L.new(br.outputs['Color'], m2.inputs['A']); L.new(mix.outputs['Result'], m2.inputs['B']); L.new(m2.outputs['Result'], b.inputs['Base Color'])
        L.new(br.outputs['Fac'], bump.inputs['Height'])
    else:  # stucco / asphalt / shingles: fine noise bump
        n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = scale; n2.inputs['Detail'].default_value = 12
        L.new(tc.outputs['Object'], n2.inputs['Vector']); L.new(n2.outputs['Fac'], bump.inputs['Height'])
    L.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m

M = {
    'trim': mat('trim', 'F4F1EA', 0.35),
    'glass': mat('glass', '0B0F14', 0.03, coat=1.0),
    'blind': mat('blind', 'E9E2D2', 0.6, coat=1.0),
    'door': mat('door', '5A2E22', 0.4, coat=0.4),
    'garage': textured(mat('garage', 'EEEAE0', 0.45), 'siding', 7, 0.15, 0.03),
    'roof': textured(mat('roof', '3A3A3C', 0.85), 'noise', 60, 0.4, 0.2),
    'concrete': textured(mat('concrete', 'B9B4AA', 0.8), 'paving', 0.55, 0.3, 0.15),
    'curb': textured(mat('curb', 'A8A398', 0.8), 'noise', 40, 0.2, 0.15),
    'asphalt': textured(mat('asphalt', '2E2F31', 0.9), 'noise', 90, 0.5, 0.35),
    'line': mat('line', 'E3B53A', 0.6),
    'dark': mat('dark', '17181A', 0.9),
    'tire': mat('tire', '141414', 0.8),
    'chrome': mat('chrome', 'CCCCCC', 0.15, metal=1.0),
    'wood': textured(mat('wood', '4B3A2C', 0.9), 'noise', 20, 0.5, 0.3),
    'wire': mat('wire', '121212', 0.5),
    'post': mat('post', 'F4F1EA', 0.4),
    'risk': mat('risk', 'E8590C', 0.45, emit='E8590C'),
    'awning': mat('awning', '2F4B3A', 0.7),
    'hills': textured(mat('hills', '9AA08A', 1.0), 'noise', 0.02, 0.0, 0.5),
}
SIDING = {c: textured(mat('siding_' + c, c, 0.55), 'siding', 4.2, 0.8, 0.06)
          for c in ['9FC1B4', '8FA9C9', 'E3C58A', 'C98F7A', 'D8C3A5', '6F8A9A', 'EDE8DD', 'B7A1C4', 'A9B98F']}
STUCCO = {c: textured(mat('stucco_' + c, c, 0.8), 'noise', 25, 0.25, 0.08) for c in ['E4D7BC', 'CFC3AA', 'E0BFA0']}

# ---------------- mesh builder: many boxes/prisms -> one object with material slots ----------------
class MB:
    def __init__(s): s.bm = bmesh.new(); s.mats = []
    def mi(s, m):
        if m not in s.mats: s.mats.append(m)
        return s.mats.index(m)
    def _tag(s, faces, m):
        i = s.mi(m)
        for f in faces: f.material_index = i
    def box(s, c, size, m, rz=0.0, T=Matrix()):
        v = bmesh.ops.create_cube(s.bm, size=1.0)['verts']
        bmesh.ops.transform(s.bm, verts=v, matrix=T @ Matrix.Translation(c) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Diagonal((*size, 1)))
        s._tag({f for x in v for f in x.link_faces}, m)
    def extrude(s, pts, vec, m, T=Matrix()):
        """Prism: polygon pts (3D, planar) swept by vec."""
        a = [s.bm.verts.new(T @ Vector(p)) for p in pts]
        b = [s.bm.verts.new(T @ (Vector(p) + Vector(vec))) for p in pts]
        fs = [s.bm.faces.new(a[::-1]), s.bm.faces.new(b)]
        n = len(pts)
        for i in range(n): fs.append(s.bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])))
        s._tag(fs, m)
    def cyl(s, c, r, h, m, axis='Z', seg=20):
        v = bmesh.ops.create_cone(s.bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=h)['verts']
        R = {'Z': Matrix(), 'Y': Matrix.Rotation(math.pi / 2, 4, 'X'), 'X': Matrix.Rotation(math.pi / 2, 4, 'Y')}[axis]
        bmesh.ops.transform(s.bm, verts=v, matrix=Matrix.Translation(c) @ R)
        s._tag({f for x in v for f in x.link_faces}, m)
    def done(s, name, bevel=0.012, segs=1, smooth=False):
        bmesh.ops.recalc_face_normals(s.bm, faces=s.bm.faces)
        me = bpy.data.meshes.new(name); s.bm.to_mesh(me); s.bm.free()
        for m in s.mats: me.materials.append(m)
        if smooth: me.shade_smooth()
        ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob)
        if bevel:
            bv = ob.modifiers.new('bevel', 'BEVEL'); bv.width = bevel; bv.segments = segs; bv.limit_method = 'ANGLE'
            bv.harden_normals = False
        return ob

# ---------------- facade parts ----------------
def window(mb, T, w, h, hood=True):
    """Double-hung window; local frame: x along the wall, -y outward, z up, origin bottom-left."""
    g = M['blind'] if random.random() < 0.3 else M['glass']
    mb.box((w / 2, -0.01, h / 2), (w, 0.04, h), g, T=T)
    mb.box((w / 2, -0.04, h * 0.55), (w, 0.07, 0.06), M['trim'], T=T)          # meeting rail
    for x in (-0.07, w + 0.07): mb.box((x, -0.05, h / 2 + 0.05), (0.14, 0.1, h + 0.3), M['trim'], T=T)
    mb.box((w / 2, -0.1, -0.05), (w + 0.4, 0.2, 0.09), M['trim'], T=T)       # sill
    if hood:
        mb.box((w / 2, -0.09, h + 0.16), (w + 0.5, 0.18, 0.26), M['trim'], T=T)
        mb.box((w / 2, -0.15, h + 0.33), (w + 0.62, 0.3, 0.08), M['trim'], T=T)

def bay(mb, x0, w, z0, h, floors, wall):
    """Three-sided slanted bay, 45-degree sides, windows on every face of every floor."""
    p = 0.75; wf = w - 2 * p; fh = h / floors
    mb.extrude([(x0, 0, z0), (x0 + w, 0, z0), (x0 + p + wf, -p, z0), (x0 + p, -p, z0)], (0, 0, h), wall)
    faces = [((x0, 0), -math.pi / 4, p * math.sqrt(2)), ((x0 + p, -p), 0, wf), ((x0 + p + wf, -p), math.pi / 4, p * math.sqrt(2))]
    for f in range(floors):
        z = z0 + f * fh
        for (fx, fy), th, fw in faces:
            ww = fw - 0.36 if fw < 1.5 else fw - 0.7
            T = Matrix.Translation((fx, fy, z)) @ Matrix.Rotation(th, 4, 'Z')
            window(mb, T @ Matrix.Translation(((fw - ww) / 2, 0, fh * 0.2)), ww, fh * 0.6, hood=False)
        mb.extrude([(x0 - 0.05, 0.01, z + fh - 0.12), (x0 + w + 0.05, 0.01, z + fh - 0.12), (x0 + p + wf + 0.07, -p - 0.08, z + fh - 0.12), (x0 + p - 0.07, -p - 0.08, z + fh - 0.12)], (0, 0, 0.24), M['trim'])
    # bay cap
    mb.extrude([(x0 - 0.12, 0.01, z0 + h), (x0 + w + 0.12, 0.01, z0 + h), (x0 + p + wf + 0.15, -p - 0.2, z0 + h), (x0 + p - 0.15, -p - 0.2, z0 + h)], (0, 0, 0.35), M['trim'])

def cornice(mb, x0, w, H, gable=False, D=16):
    mb.box((x0 + w / 2, -0.04, H - 0.4), (w, 0.08, 0.8), M['trim'])               # frieze
    mb.box((x0 + w / 2, -0.32, H + 0.12), (w + 0.2, 0.64, 0.24), M['trim'])        # crown
    n = max(3, int(w / 0.9))
    for i in range(n):
        x = x0 + 0.25 + i * (w - 0.5) / (n - 1)
        mb.box((x, -0.2, H - 0.12), (0.14, 0.4, 0.32), M['trim'])                   # brackets
    if gable:
        r = w * 0.38
        mb.extrude([(x0 - 0.1, -0.02, H + 0.24), (x0 + w + 0.1, -0.02, H + 0.24), (x0 + w / 2, -0.02, H + 0.24 + r)], (0, D, 0), M['roof'])
        mb.extrude([(x0 + 0.2, -0.05, H + 0.36), (x0 + w - 0.2, -0.05, H + 0.36), (x0 + w / 2, -0.05, H + 0.2 + r * 0.9)], (0, 0.04, 0), M['trim'])

def ground_story(mb, x0, w, fh):
    gw = min(2.7, w * 0.42)
    mb.box((x0 + 0.5 + gw / 2, -0.03, 1.15), (gw, 0.06, 2.3), M['garage'])
    mb.box((x0 + 0.5 + gw / 2, -0.06, 2.42), (gw + 0.3, 0.12, 0.2), M['trim'])
    dx = x0 + w - 1.5                                                              # entry: steps, door, transom
    mb.box((dx + 0.5, -0.02, 0.45 + 1.1), (1.0, 0.05, 2.2), M['door'])
    mb.box((dx + 0.5, -0.02, 2.85), (1.0, 0.05, 0.4), M['glass'])
    for x in (dx - 0.1, dx + 1.1): mb.box((x, -0.08, 1.7), (0.2, 0.16, 2.6), M['trim'])
    for i in range(3): mb.box((dx + 0.5, -0.35 * (3 - i) + 0.1, 0.15 * (i + 1) / 2 + 0.15), (1.4, 0.35 * (3 - i), 0.15 * (i + 1)), M['concrete'])
    mb.box((x0 + w / 2, -0.03, 0.2), (w, 0.06, 0.4), M['curb'])                    # foundation band
    mb.box((x0 + w / 2, -0.05, fh), (w, 0.1, 0.22), M['trim'])                     # belt course

def house(x0, w, kind, D=16):
    mb = MB()
    if kind == 'mid':
        floors, fh = 5, 3.1; H = floors * fh; wall = random.choice(list(STUCCO.values()))
        mb.box((x0 + w / 2, D / 2, H / 2), (w, D, H), wall)
        mb.box((x0 + w / 2, -0.02, 1.6), (w - 1.6, 0.04, 2.6), M['glass'])         # storefront
        mb.box((x0 + w / 2, -0.7, 3.0), (w - 1.0, 1.4, 0.12), M['awning'])
        cols = int(w / 2.6)
        for f in range(1, floors):
            for c in range(cols):
                ww = 1.3; x = x0 + (c + 0.5) * w / cols - ww / 2
                window(mb, Matrix.Translation((x, 0, f * fh + 0.7)), ww, 1.7)
        mb.box((x0 + w / 2, -0.25, H + 0.15), (w + 0.2, 0.5, 0.3), M['trim'])
        return mb.done(f'house_{x0:.0f}')
    floors = 2 if kind == 'row' else 3; fh = 3.2; H = 3.0 + (floors - 1) * fh
    wall = random.choice(list(STUCCO.values())) if kind == 'row' else random.choice(list(SIDING.values()))
    mb.box((x0 + w / 2, D / 2, H / 2), (w, D, H), wall)
    ground_story(mb, x0, w, 3.0)
    upper_floors(mb, x0, w, 3.0, floors - 1, fh, wall, kind)
    cornice(mb, x0, w, H, gable=(kind == 'vic'), D=D)
    return mb.done(f'house_{x0:.0f}')

def upper_floors(mb, x0, w, z0, n, fh, wall, kind):
    bw = min(4.2, w * 0.55)
    bay(mb, x0 + 0.4, bw, z0 + 0.25, n * fh - 0.25, n, wall)
    rest = w - bw - 0.8
    cols = 1 if rest < 3 else 2
    for f in range(n):
        for c in range(cols):
            ww = 0.95; x = x0 + 0.4 + bw + (c + 0.5) * rest / cols - ww / 2 + 0.2
            window(mb, Matrix.Translation((x, 0, z0 + f * fh + 0.55)), ww, 1.9)
        if f: mb.box((x0 + w / 2, -0.05, z0 + f * fh), (w, 0.1, 0.18), M['trim'])

def car(x, y, col, rz=0.0):
    mb = MB(); paint = mat('paint_' + col, col, 0.25, coat=1.0)
    T = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(rz, 4, 'Z')
    side = lambda pts, w, m: mb.extrude([(x_, -w / 2, z_) for x_, z_ in pts], (0, w, 0), m, T=T)
    side([(-2.25, 0.3), (2.25, 0.3), (2.3, 0.72), (2.1, 0.92), (1.0, 0.98), (-1.6, 1.0), (-2.2, 0.95)], 1.8, paint)   # body
    side([(0.95, 0.97), (0.4, 1.4), (-0.95, 1.42), (-1.55, 0.99)], 1.62, M['glass'])                                  # greenhouse
    side([(0.42, 1.38), (-0.95, 1.40), (-0.95, 1.47), (0.38, 1.45)], 1.64, paint)                                      # roof
    for px in (-1.45, 1.45):
        for py in (-0.84, 0.84):
            v = bmesh.ops.create_cone(mb.bm, cap_ends=True, segments=24, radius1=0.33, radius2=0.33, depth=0.24)['verts']
            bmesh.ops.transform(mb.bm, verts=v, matrix=T @ Matrix.Translation((px, py, 0.33)) @ Matrix.Rotation(math.pi / 2, 4, 'X'))
            mb._tag({f for q in v for f in q.link_faces}, M['tire'])
    for px in (-2.26, 2.26): mb.box((px, 0, 0.55), (0.06, 1.7, 0.14), M['chrome'], T=T)
    return mb.done('car', bevel=0.05, segs=3)

# ---------------- the block ----------------
D = 16
plan = [('row', 6.6), ('vic', 7.6), ('edw', 7.9), ('mid', 15.0), ('vic', 7.4), ('edw', 8.4), ('row', 6.8), ('vic', 7.8)]
x = -12.0
for kind, w in plan: house(x, w, kind, D); x += w
GAP = 0.55
SX, SW, FH = x + GAP, 7.6, 3.0                  # sample building: 4 stories, open garage at grade
upper = MB(); wall = SIDING['8FA9C9']
upper.box((SX + SW / 2, 10, FH * 1.5 + FH), (SW, 20, FH * 3), wall)
upper.box((SX + SW / 2, 10, FH - 0.15), (SW, 20, 0.3), M['curb'])               # second-floor slab, seen from below
upper_floors(upper, SX, SW, FH, 3, FH, wall, 'edw')
cornice(upper, SX, SW, FH * 4)
upper_ob = upper.done('sample_upper')
gr = MB()
gr.box((SX + SW / 2, 10, -0.02), (SW, 20, 0.04), M['concrete'])
gr.box((SX + SW / 2, 7.0, FH / 2), (SW, 0.2, FH), M['dark'])                     # back of the garage
for xx in (SX, SX + SW):
    gr.box((xx, 3.6, FH / 2), (0.05, 7, FH), M['dark'])                         # dim side walls (party walls)
gr.done('sample_garage', bevel=0)
posts = []
for i, px in enumerate([0.15, SW / 3, 2 * SW / 3, SW - 0.15]):
    pm = MB(); pm.box((0, 0, FH / 2), (0.3, 0.3, FH), M['post'])
    ob = pm.done(f'post{i}'); ob.location = (SX + px, -0.15, 0); posts.append(ob)
car(SX + SW / 2, 3.2, '2D3640', rz=math.pi / 2)                                  # parked inside the garage
x = SX + SW + GAP
for kind, w in [('edw', 8.2), ('vic', 7.6), ('row', 6.6), ('edw', 7.9)]: house(x, w, kind, D); x += w
END_X = x

# ---------------- street ----------------
st = MB()
st.box(((END_X - 40) / 2, -1.6, 0.075), (END_X + 120, 3.2, 0.15), M['concrete'])
st.box(((END_X - 40) / 2, -3.25, 0.075), (END_X + 120, 0.18, 0.15), M['curb'])
st.done('sidewalk', bevel=0.02)
rd = MB(); rd.box(((END_X - 40) / 2, -30, -0.05), (END_X + 160, 54, 0.1), M['asphalt'])
for yy in (-9.0, -9.25): rd.box(((END_X - 40) / 2, yy, 0.003), (END_X + 160, 0.11, 0.01), M['line'])
rd.done('road', bevel=0)

clear = lambda t, m: t < SX - m or t > SX + SW + m
for cx, col in [(-6, 'B8BDC2'), (4.5, '7A1E1E'), (16, 'E6E4DF'), (27.5, '1F2A3A'), (40, '5D6B5A'), (SX + SW + 6, '9AA3AB'), (SX + SW + 18, '2B2B2B')]:
    if clear(cx, 3.5): car(cx, -4.35, col)

def tree(tx, ty, s=1.0):
    tm = MB(); tm.cyl((0, 0, 1.6 * s), 0.11 * s, 3.2 * s, M['wood']); t = tm.done('trunk', bevel=0); t.location = (tx, ty, 0)
    cm = MB()  # canopy: clusters of jittered blobs, denser at the core
    for _ in range(190):
        r = random.uniform(0.18, 0.42) * s
        c = Vector((random.gauss(0, 0.8), random.gauss(0, 0.65), random.gauss(0, 0.7))) * s
        v = bmesh.ops.create_icosphere(cm.bm, subdivisions=1, radius=r)['verts']
        for q in v: q.co = q.co * random.uniform(0.8, 1.15) + c + Vector((0, 0, 4.6 * s))
        cm._tag({f for q in v for f in q.link_faces}, LEAF)
    t2 = cm.done('canopy', bevel=0, smooth=True); t2.location = (tx, ty, 0)

LEAF = bpy.data.materials.new('leafmat'); LEAF.use_nodes = True
lb = LEAF.node_tree.nodes['Principled BSDF']; lb.inputs['Base Color'].default_value = lin('4E6B34'); lb.inputs['Roughness'].default_value = 0.6
lb.inputs['Subsurface Weight'].default_value = 0.2
textured(LEAF, 'noise', 30, 2.0, 0.6)
for t in range(-8, int(END_X) + 10, 17):
    if clear(t, 3): tree(t + random.uniform(-1, 1), -2.3, random.uniform(0.85, 1.1))

pole_x = [x for x in range(-20, int(END_X) + 30, 33)]
tops = []
for px in pole_x:
    pm = MB(); pm.cyl((0, 0, 5.6), 0.14, 11.2, M['wood'], seg=12); pm.box((0, 0, 10.4), (0.12, 2.4, 0.14), M['wood'])
    p = pm.done('pole', bevel=0); p.location = (px, -2.95, 0); tops.append(px)
for a, b in zip(tops, tops[1:]):
    for dy, z in [(-1.0, 10.55), (0.0, 10.55), (1.0, 10.55), (0.0, 8.6)]:
        cu = bpy.data.curves.new('wire', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.012
        sp = cu.splines.new('POLY'); n = 16; sp.points.add(n - 1)
        for i in range(n):
            t = i / (n - 1); sp.points[i].co = (a + (b - a) * t, -2.95 + dy, z - 0.7 * 4 * t * (1 - t), 1)
        ob = bpy.data.objects.new('wire', cu); cu.materials.append(M['wire']); scene.collection.objects.link(ob)

# distant hills: a displaced strip far behind the block
hb = bmesh.new()
nx = 140
for i in range(nx + 1):
    xx = -900 + i * 1800 / nx
    h = 55 + 40 * abs(math.sin(xx / 210)) + 22 * math.sin(xx / 95 + 1) + 8 * math.sin(xx / 31)
    hb.verts.new((xx, 650, -5)); hb.verts.new((xx, 650 + 60 * math.sin(xx / 170), h))
hb.verts.ensure_lookup_table()
for i in range(nx): hb.faces.new((hb.verts[2 * i], hb.verts[2 * i + 2], hb.verts[2 * i + 3], hb.verts[2 * i + 1]))
hm = bpy.data.meshes.new('hills'); hb.to_mesh(hm); hm.materials.append(M['hills'])
hills = bpy.data.objects.new('hills', hm); scene.collection.objects.link(hills)

# ---------------- light, sky, camera, render ----------------
sun_dir = Vector((0.85, 0.42, -0.5)).normalized()                              # late-afternoon light raking the facades
sl = bpy.data.lights.new('sun', 'SUN'); sl.energy = 8.0; sl.angle = math.radians(0.6); sl.color = (1.0, 0.95, 0.88)
so = bpy.data.objects.new('sun', sl); scene.collection.objects.link(so)
so.rotation_euler = sun_dir.to_track_quat('-Z', 'Y').to_euler()
world = bpy.data.worlds.new('w'); scene.world = world; world.use_nodes = True
sky = world.node_tree.nodes.new('ShaderNodeTexSky')
types = [i.identifier for i in sky.bl_rna.properties['sky_type'].enum_items]
sky.sky_type = next(t for t in ('MULTIPLE_SCATTERING', 'NISHITA', 'SINGLE_SCATTERING', 'HOSEK_WILKIE') if t in types)
for k, v in (('sun_disc', False), ('sun_elevation', math.asin(-sun_dir.z)), ('sun_rotation', math.atan2(-sun_dir.x, -sun_dir.y) + math.pi), ('air_density', 1.2), ('aerosol_density', 2.0)):
    if hasattr(sky, k): setattr(sky, k, v)
bg = world.node_tree.nodes['Background']; bg.inputs['Strength'].default_value = 0.22
world.node_tree.links.new(sky.outputs['Color'], bg.inputs['Color'])

cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scene.collection.objects.link(cam); scene.camera = cam
cam.data.lens = 35; cam.data.sensor_width = 36; cam.rotation_euler = (math.radians(90), 0, 0)
cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = 5.6

r = scene.render; c = scene.cycles
r.engine = 'CYCLES'; c.device = 'GPU'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'METAL'; prefs.get_devices()
for d in prefs.devices: d.use = True
c.use_adaptive_sampling = True; c.adaptive_threshold = 0.02; c.use_denoising = True
c.max_bounces = 6; c.glossy_bounces = 3; c.transparent_max_bounces = 8
r.use_persistent_data = True
r.image_settings.file_format = 'JPEG'; r.image_settings.quality = 84
for vt, look in (('AgX', 'AgX - Medium High Contrast'), ('AgX', 'Medium High Contrast')):
    try: scene.view_settings.view_transform = vt; scene.view_settings.look = look; break
    except TypeError: pass
scene.view_settings.exposure = -0.8

SAMPLE_CX = SX + SW / 2
def pose(p):
    """p in [0,1]: truck along the block, then dolly toward the sample building (last 25%)."""
    x0, x1 = 6.0, SAMPLE_CX - 5.2
    k = min(1, max(0, (p - 0.75) / 0.25)); k = k * k * (3 - 2 * k)
    q = min(1, p / 0.75); q = q * q * (3 - 2 * q) * 0.35 + q * 0.65            # ease-in at the start only
    cx = x0 + (x1 - x0) * q
    cam.location = (cx, -30 + 8 * k, 6.0 - 1.4 * k)
    cam.data.dof.focus_distance = 30 - 8 * k

def lean(d, scored=False):
    upper_ob.location.x = d
    for p in posts:
        p.rotation_euler.y = math.atan2(d, FH)
        p.data.materials[0] = M['risk'] if scored else M['post']

def shot(path):
    scene.render.filepath = os.path.join(OUT, path); bpy.ops.render.render(write_still=True); print('wrote', path, flush=True)

if MODE == 'test':
    OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'render-test'); os.makedirs(OUT, exist_ok=True)  # keep stills out of public/
    r.resolution_x, r.resolution_y = 960, 540; c.samples = 48
    for p in (0.0, 1.0): pose(p); lean(0); shot(f'test_{int(p * 100):03d}.jpg')
    pose(1.0); lean(0.42, True); shot('test_scored.jpg')
else:
    r.resolution_x, r.resolution_y = 1600, 900; c.samples = 40
    N = 72
    for i in range(N):
        pose(i / (N - 1)); lean(0); shot(f'f{i:03d}.jpg')
    pose(1.0)
    T1 = 0.615; S = 12                          # one period of the first mode, drawing exaggerated ~7x
    for j in range(S): lean(0.42 * math.sin(2 * math.pi * j / S)); shot(f's{j:02d}.jpg')
    lean(0.42, True); shot('scored.jpg')
