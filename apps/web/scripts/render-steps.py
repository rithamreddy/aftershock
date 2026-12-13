# AFTERSHOCK six-step stage: the hero's sample building alone on a plinth, rendered in Cycles.
#   Blender -b -P render-steps.py -- test   (a few small stills)   |   -- full   (every frame the stage player uses)
# Output: apps/web/public/steps/*.jpg, composited onto the page colour #F9F8F7 so they sit on the page seamlessly.
# Axes: front facade at y=0 facing -y, z up, metres. Building centred on x=0.
import bpy, bmesh, sys, math, os
import numpy as np
from mathutils import Matrix, Vector

MODE = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else 'test'
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'public', 'steps'); os.makedirs(OUT, exist_ok=True)
TMP = os.path.join(HERE, '_tmp.png')
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1]

def mat(name, col, rough=0.5, coat=0.0, metal=0.0, alpha=1.0, emit=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = lin(col)
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = coat; b.inputs['Alpha'].default_value = alpha
    if emit: b.inputs['Emission Color'].default_value = lin(col); b.inputs['Emission Strength'].default_value = emit
    return m

def siding(m, scale=4.2):
    nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); w = N.new('ShaderNodeTexWave'); w.bands_direction = 'Z'; w.wave_profile = 'SAW'
    w.inputs['Scale'].default_value = scale; bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.6
    bump.inputs['Distance'].default_value = 0.02
    L.new(tc.outputs['Object'], w.inputs['Vector']); L.new(w.outputs['Fac'], bump.inputs['Height']); L.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m

M = {
    'wall': siding(mat('wall', '8FA9C9', 0.55)),
    'trim': mat('trim', 'F4F1EA', 0.35),
    'glass': mat('glass', '0B0F14', 0.03, coat=1.0),
    'blind': mat('blind', 'E9E2D2', 0.6, coat=1.0),
    'door': mat('door', '5A2E22', 0.4, coat=0.4),
    'roof': mat('roof', '3A3A3C', 0.85),
    'dark': mat('dark', '1E1F21', 0.9),
    'floor': mat('floor', 'B9B4AA', 0.8),
    'plinth': mat('plinth', 'E4E1DA', 0.7),
    'post': mat('post', 'F4F1EA', 0.4),
    'risk': mat('risk', 'E8590C', 0.45, emit=0.6),
    'steel': mat('steel', '3B5BDB', 0.35, metal=0.6),
    'paint': mat('paint', '2D3640', 0.25, coat=1.0),
    'tire': mat('tire', '141414', 0.8),
    'ghost': mat('ghost', 'DCE4EE', 0.3, alpha=0.16),
    'slab': mat('slab', '2C2C2B', 0.6),
    'paper': mat('paper', 'FFFFFF', 0.6, emit=0.35),
    'ink': mat('ink', '2C2C2B', 0.6),
    'faint': mat('faint', 'CFCDC8', 0.6),
}

class MB:
    def __init__(s): s.bm = bmesh.new(); s.mats = []
    def mi(s, m):
        if m not in s.mats: s.mats.append(m)
        return s.mats.index(m)
    def _tag(s, faces, m):
        i = s.mi(m)
        for f in faces: f.material_index = i
    def box(s, c, size, m, T=Matrix()):
        v = bmesh.ops.create_cube(s.bm, size=1.0)['verts']
        bmesh.ops.transform(s.bm, verts=v, matrix=T @ Matrix.Translation(c) @ Matrix.Diagonal((*size, 1)))
        s._tag({f for x in v for f in x.link_faces}, m)
    def extrude(s, pts, vec, m, T=Matrix()):
        a = [s.bm.verts.new(T @ Vector(p)) for p in pts]; b = [s.bm.verts.new(T @ (Vector(p) + Vector(vec))) for p in pts]
        fs = [s.bm.faces.new(a[::-1]), s.bm.faces.new(b)]
        for i in range(len(pts)): fs.append(s.bm.faces.new((a[i], a[(i + 1) % len(pts)], b[(i + 1) % len(pts)], b[i])))
        s._tag(fs, m)
    def done(s, name, bevel=0.012):
        bmesh.ops.recalc_face_normals(s.bm, faces=s.bm.faces)
        me = bpy.data.meshes.new(name); s.bm.to_mesh(me); s.bm.free()
        for m in s.mats: me.materials.append(m)
        ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob)
        if bevel:
            bv = ob.modifiers.new('bevel', 'BEVEL'); bv.width = bevel; bv.limit_method = 'ANGLE'
        return ob

def window(mb, T, w, h, hood=True, k=0):
    g = M['blind'] if k % 3 == 1 else M['glass']
    mb.box((w / 2, -0.01, h / 2), (w, 0.04, h), g, T=T)
    mb.box((w / 2, -0.04, h * 0.55), (w, 0.07, 0.06), M['trim'], T=T)
    for x in (-0.07, w + 0.07): mb.box((x, -0.05, h / 2 + 0.05), (0.14, 0.1, h + 0.3), M['trim'], T=T)
    mb.box((w / 2, -0.1, -0.05), (w + 0.4, 0.2, 0.09), M['trim'], T=T)
    if hood:
        mb.box((w / 2, -0.09, h + 0.16), (w + 0.5, 0.18, 0.26), M['trim'], T=T)
        mb.box((w / 2, -0.15, h + 0.33), (w + 0.62, 0.3, 0.08), M['trim'], T=T)

def bay(mb, x0, w, z0, h, floors):
    p = 0.75; wf = w - 2 * p; fh = h / floors
    mb.extrude([(x0, 0, z0), (x0 + w, 0, z0), (x0 + p + wf, -p, z0), (x0 + p, -p, z0)], (0, 0, h), M['wall'])
    faces = [((x0, 0), -math.pi / 4, p * math.sqrt(2)), ((x0 + p, -p), 0, wf), ((x0 + p + wf, -p), math.pi / 4, p * math.sqrt(2))]
    for f in range(floors):
        z = z0 + f * fh
        for n, ((fx, fy), th, fw) in enumerate(faces):
            ww = fw - 0.36 if fw < 1.5 else fw - 0.7
            T = Matrix.Translation((fx, fy, z)) @ Matrix.Rotation(th, 4, 'Z')
            window(mb, T @ Matrix.Translation(((fw - ww) / 2, 0, fh * 0.2)), ww, fh * 0.6, hood=False, k=f + n)
        mb.extrude([(x0 - 0.05, 0.01, z + fh - 0.12), (x0 + w + 0.05, 0.01, z + fh - 0.12), (x0 + p + wf + 0.07, -p - 0.08, z + fh - 0.12), (x0 + p - 0.07, -p - 0.08, z + fh - 0.12)], (0, 0, 0.24), M['trim'])
    mb.extrude([(x0 - 0.12, 0.01, z0 + h), (x0 + w + 0.12, 0.01, z0 + h), (x0 + p + wf + 0.15, -p - 0.2, z0 + h), (x0 + p - 0.15, -p - 0.2, z0 + h)], (0, 0, 0.35), M['trim'])

# ---------------- the sample building (same design as the hero) ----------------
SW, DP, FH = 7.6, 14.0, 3.0
SX = -SW / 2
LEVELS = [0, 3, 6, 9, 12]
up = MB()
up.box((0, DP / 2, FH * 2.5), (SW, DP, FH * 3), M['wall'])
up.box((0, DP / 2, FH - 0.15), (SW, DP, 0.3), M['floor'])
bay(up, SX + 0.4, 4.2, FH + 0.25, 3 * FH - 0.25, 3)
for f in range(3):
    x = SX + 0.4 + 4.2 + (SW - 4.2 - 0.8) / 2 - 0.475 + 0.2
    window(up, Matrix.Translation((x, 0, FH + f * FH + 0.55)), 0.95, 1.9, k=f)
    if f: up.box((0, -0.05, FH + f * FH), (SW, 0.1, 0.18), M['trim'])
    for j in range(4):  # side windows on the right wall
        T = Matrix.Translation((SX + SW, 1.6 + j * 3.2, FH + f * FH + 0.55)) @ Matrix.Rotation(math.pi / 2, 4, 'Z')
        window(up, T, 1.0, 1.8, k=f + j)
H = 4 * FH
up.box((0, -0.04, H - 0.4), (SW, 0.08, 0.8), M['trim'])
up.box((0, -0.32, H + 0.12), (SW + 0.2, 0.64, 0.24), M['trim'])
up.box((SX + SW + 0.25, DP / 2, H + 0.12), (0.5, DP, 0.24), M['trim'])
up.box((0, DP / 2, H + 0.02), (SW - 0.1, DP - 0.1, 0.06), M['roof'])
for i in range(8): up.box((SX + 0.25 + i * (SW - 0.5) / 7, -0.2, H - 0.12), (0.14, 0.4, 0.32), M['trim'])
upper = up.done('upper')

gr = MB()  # ground storey: open front (the garage), solid sides and back
gr.box((0, DP / 2, 0.02), (SW, DP, 0.04), M['floor'])
gr.box((0, DP - 0.1, FH / 2), (SW, 0.2, FH), M['wall'])
gr.box((SX + 0.1, DP / 2, FH / 2), (0.2, DP, FH), M['dark'])
gr.box((SX + SW - 0.1, DP / 2 + 0.6, FH / 2), (0.2, DP - 1.2, FH), M['wall'])
gr.box((0, 0.6, FH / 2), (SW - 0.3, 0.02, FH), M['dark'])            # shadowed interior behind the opening
gr.box((0, -0.05, FH), (SW, 0.1, 0.22), M['trim'])                     # belt course
ground = gr.done('ground', bevel=0)

POSTX = [SX + 0.15, SX + SW / 3, SX + 2 * SW / 3, SX + SW - 0.15]
pm = MB()
for px in POSTX: pm.box((px, -0.15, FH / 2), (0.3, 0.3, FH), M['post'])
posts = pm.done('posts')

bm = MB()  # retrofit: steel X-braces in the three garage bays
for a, b in zip(POSTX, POSTX[1:]):
    for z0, z1 in ((0.2, FH - 0.2), (FH - 0.2, 0.2)):
        L = math.hypot(b - a - 0.3, z1 - z0); ang = math.atan2(z1 - z0, b - a - 0.3)
        T = Matrix.Translation(((a + b) / 2, -0.2, FH / 2)) @ Matrix.Rotation(-ang, 4, 'Y')
        bm.box((0, 0, 0), (L, 0.12, 0.12), M['steel'], T=T)
    bm.box(((a + b) / 2, -0.2, 0.15), (b - a, 0.14, 0.14), M['steel'])
    bm.box(((a + b) / 2, -0.2, FH - 0.15), (b - a, 0.14, 0.14), M['steel'])
braces = bm.done('braces')

sm = MB()  # model view: one slab per floor (the lumped masses)
for z in LEVELS[1:]: sm.box((0, DP / 2, z), (SW + 0.3, DP + 0.3, 0.35), M['slab'])
slabs = sm.done('slabs')

cm = MB()  # the car parked in the garage
T = Matrix.Translation((0, 3.0, 0)) @ Matrix.Rotation(math.pi / 2, 4, 'Z')
side = lambda pts, w, m: cm.extrude([(x_, -w / 2, z_) for x_, z_ in pts], (0, w, 0), m, T=T)
side([(-2.25, 0.3), (2.25, 0.3), (2.3, 0.72), (2.1, 0.92), (1.0, 0.98), (-1.6, 1.0), (-2.2, 0.95)], 1.8, M['paint'])
side([(0.95, 0.97), (0.4, 1.4), (-0.95, 1.42), (-1.55, 0.99)], 1.62, M['glass'])
for px in (-1.45, 1.45):
    for py in (-0.84, 0.84): cm.box((px, py, 0.33), (0.66, 0.24, 0.66), M['tire'], T=T)
car = cm.done('car', bevel=0.05)

pl = MB(); pl.box((0, DP / 2 - 1.5, -0.2), (SW + 5, DP + 6, 0.4), M['plinth']); plinth = pl.done('plinth', bevel=0.04)
catcher = bpy.data.objects.new('catcher', bpy.data.meshes.new('c')); scene.collection.objects.link(catcher)
cb = bmesh.new(); bmesh.ops.create_grid(cb, x_segments=1, y_segments=1, size=80); cb.to_mesh(catcher.data); cb.free()
catcher.location.z = -0.4; catcher.is_shadow_catcher = True

# everything that belongs to the building hangs off one pivot at the base, so the rise can scale it
BUILDING = [upper, ground, posts, braces, slabs, car]
pivot = bpy.data.objects.new('pivot', None); scene.collection.objects.link(pivot); pivot.location = (0, DP / 2, 0)
bpy.context.view_layer.update()
for o in BUILDING: o.parent = pivot; o.matrix_parent_inverse = pivot.matrix_world.inverted()
BASE = {}
for o in (upper, ground, posts, braces, slabs):
    a = np.empty(len(o.data.vertices) * 3, dtype=np.float32); o.data.vertices.foreach_get('co', a); BASE[o.name] = a.reshape(-1, 3)

def sway(u):
    """Shear every storey: u = horizontal displacement (x) at levels 0, 3, 6, 9, 12 m; above the roof it stays at u[4]."""
    for o in (upper, ground, posts, braces, slabs):
        b = BASE[o.name]; c = b.copy(); c[:, 0] += np.interp(b[:, 2], LEVELS, u); o.data.vertices.foreach_set('co', c.ravel()); o.data.update()

def look(kind, risk=False):
    """solid / xray / fix: which parts show and how the shell is shaded."""
    for o in BUILDING: o.hide_render = False
    braces.hide_render = kind != 'fix'; slabs.hide_render = kind != 'xray'; car.hide_render = kind == 'xray'
    for i in range(len(upper.data.materials)): upper.data.materials[i] = M['ghost'] if kind == 'xray' else up.mats[i]
    for i in range(len(ground.data.materials)): ground.data.materials[i] = M['ghost'] if kind == 'xray' else gr.mats[i]
    posts.data.materials[0] = M['risk'] if (risk or kind == 'xray') else M['post']

# ---------------- source papers for the address step ----------------
DOCS = ['ASSESSOR\nROLL', 'SOFT-STORY\nLIST', 'PERMITS', 'FOOTPRINTS', 'FLOOR\nPLAN', 'GROUND\nMOTION']
papers = []
for i, label in enumerate(DOCS):
    root = bpy.data.objects.new(f'doc{i}', None); scene.collection.objects.link(root)
    pm2 = MB(); pw, ph = 3.0, 3.8
    pm2.box((0, 0, 0), (pw, 0.04, ph), M['paper'])
    pm2.extrude([(pw / 2 - 0.45, -0.025, ph / 2), (pw / 2, -0.025, ph / 2 - 0.45), (pw / 2, -0.025, ph / 2)], (0, -0.01, 0), M['faint'])
    for k in range(5): lw = 1.7 if k % 2 else 2.3; pm2.box((-pw / 2 + 0.3 + lw / 2, -0.03, -0.2 - k * 0.42), (lw, 0.01, 0.13), M['faint'])
    sheet = pm2.done(f'sheet{i}', bevel=0.01); sheet.parent = root
    cu = bpy.data.curves.new(f't{i}', 'FONT'); cu.body = label; cu.size = 0.42; cu.space_line = 1.0
    tx = bpy.data.objects.new(f'txt{i}', cu); scene.collection.objects.link(tx); tx.data.materials.append(M['ink'])
    tx.parent = root; tx.location = (-pw / 2 + 0.3, -0.035, ph / 2 - 0.75); tx.rotation_euler = (math.pi / 2, 0, 0)
    c = root.constraints.new('TRACK_TO'); c.track_axis = 'TRACK_NEGATIVE_Y'; c.up_axis = 'UP_Z'
    sheet.visible_shadow = False; tx.visible_shadow = False
    papers.append(root)

def docs(phi, R=10.0, s=1.0, show=True):
    for i, p in enumerate(papers):
        a = phi + i * 2 * math.pi / len(papers)
        p.location = (R * math.cos(a), DP / 2 + R * math.sin(a), 6.5); p.scale = (s, s, s)
        for ch in p.children: ch.hide_render = not show

# ---------------- light, camera, render ----------------
sl = bpy.data.lights.new('sun', 'SUN'); sl.energy = 4.2; sl.angle = math.radians(4); sl.color = (1.0, 0.96, 0.9)
so = bpy.data.objects.new('sun', sl); scene.collection.objects.link(so)
so.rotation_euler = Vector((0.72, 0.38, -0.62)).normalized().to_track_quat('-Z', 'Y').to_euler()
world = bpy.data.worlds.new('w'); scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes['Background']; bg.inputs['Color'].default_value = lin('F3F1EC'); bg.inputs['Strength'].default_value = 0.9

cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scene.collection.objects.link(cam); scene.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 31
target = Vector((0.6, DP / 2 - 1.0, 6.2)); d = Vector((1.0, -1.25, 0.78)).normalized()
cam.location = target + d * 80; cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler(); cam.data.clip_end = 300
for p in papers: p.constraints[0].target = cam

r = scene.render; c = scene.cycles
r.engine = 'CYCLES'; c.device = 'GPU'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'METAL'; prefs.get_devices()
for dv in prefs.devices: dv.use = True
c.use_adaptive_sampling = True; c.adaptive_threshold = 0.03; c.use_denoising = True; c.samples = 40
c.max_bounces = 6; c.transparent_max_bounces = 16
r.film_transparent = True; r.use_persistent_data = True
r.resolution_x, r.resolution_y = 1064, 924
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'
for vt, lk in (('AgX', 'AgX - Base Contrast'), ('AgX', 'Base Contrast'), ('AgX', 'None')):
    try: scene.view_settings.view_transform = vt; scene.view_settings.look = lk; break
    except TypeError: pass
scene.view_settings.exposure = -0.2

PAGE = np.array([0xF9, 0xF8, 0xF7], dtype=np.float32) / 255
def shot(name):
    r.filepath = TMP; bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(TMP); w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    a = px[..., 3:4]; px[..., :3] = px[..., :3] * a + PAGE * (1 - a); px[..., 3] = 1  # straight alpha over the page colour
    out = bpy.data.images.new('o', w, h); out.pixels.foreach_set(px.ravel())
    out.filepath_raw = os.path.join(OUT, name); out.file_format = 'JPEG'; out.save(quality=86)  # raw save: no second view transform
    bpy.data.images.remove(im); bpy.data.images.remove(out); print('wrote', name, flush=True)

PHI = [0, 0.811, 0.913, 0.974, 1.0]; AMP = 0.95   # first-mode shape; roof displacement drawn at 0.95 m (exaggerated)
POSES = 13                                         # a = -1 .. 1

def rest(): pivot.scale = (1, 1, 1); docs(0, show=False); sway([0] * 5)

if MODE == 'test':
    r.resolution_x, r.resolution_y = 532, 462; c.samples = 24
    rest(); look('solid'); shot('test_solid.jpg')
    look('xray'); sway([AMP * p for p in PHI]); shot('test_xray.jpg')
    look('fix'); sway([0] * 5); shot('test_fix.jpg')
    look('solid'); pivot.scale = (0.001, 0.001, 0.001); docs(0.4); shot('test_docs.jpg')
else:
    # address: one full orbit (36 frames, 10 degrees apart), a collapse to the centre (6), the rise (16)
    look('solid'); pivot.scale = (0.001, 0.001, 0.001)
    for i in range(36): docs(i * math.radians(10)); shot(f'orbit{i:02d}.jpg')
    for i in range(6):
        k = (i + 1) / 6; docs(math.radians(30) * k, R=10 * (1 - k) ** 1.5, s=max(0.05, 1 - k)); shot(f'pop{i}.jpg')
    docs(0, show=False)
    for i in range(16):
        k = (i + 1) / 16; s = 0.15 + 0.85 * (1 + 2.6 * (k - 1) ** 3 + 1.6 * (k - 1) ** 2)
        pivot.scale = (s, s, s); shot(f'rise{i:02d}.jpg')
    rest()
    look('solid'); shot('solid.jpg')
    look('xray'); shot('xray.jpg')
    for j in range(POSES):
        a = -1 + 2 * j / (POSES - 1)
        look('xray'); sway([AMP * a * p for p in PHI]); shot(f'mode{j:02d}.jpg')
        look('solid', risk=abs(a) > 0.45); sway([AMP * a * p for p in PHI]); shot(f'shake{j:02d}.jpg')
    look('solid', risk=True); sway([0, 0.85, 0.89, 0.92, 0.94]); shot('scored.jpg')   # permanent lean over the ground storey
    look('fix'); sway([0] * 5); shot('fix.jpg')
