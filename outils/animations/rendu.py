"""Scène Blender (Cycles) : mannequin, matériel, lumière, caméra."""
import bpy, math
import numpy as np
from mathutils import Vector


def scene(w, h, ech=48):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = ech
    sc.cycles.use_denoising = True; sc.cycles.max_bounces = 3
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.film_transparent = True
    sc.view_settings.view_transform = 'Standard'
    wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True
    wd.node_tree.nodes['Background'].inputs[0].default_value = (.93, .96, 1, 1)
    wd.node_tree.nodes['Background'].inputs[1].default_value = .55
    return sc


def lampe(pos, vers, force, taille, coul=(1, 1, 1)):
    d = bpy.data.lights.new('l', 'AREA'); d.energy = force; d.size = taille; d.color = coul
    o = bpy.data.objects.new('l', d); bpy.context.scene.collection.objects.link(o)
    o.location = pos; o.rotation_euler = (Vector(vers) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()


def camera(vers, az, el, hauteur, dist=7., ortho=False, w_h=1.):
    """az : 0 = de face, 90 = depuis la gauche du mannequin, 180 = de dos. hauteur : mètres visibles verticalement."""
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); bpy.context.scene.collection.objects.link(o)
    v = Vector(vers); o.location = v + d * dist; o.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    c.sensor_fit = 'VERTICAL'
    if ortho: c.type = 'ORTHO'; c.ortho_scale = hauteur * (1 if w_h <= 1 else 1)
    else: c.sensor_height = 24; c.lens = 24 * dist / hauteur
    bpy.context.scene.camera = o
    return o, d


def lin(hexa):
    c = [int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)


_m = {}


def mat(nom, coul, rug=.5, metal=0., spec=.4):
    m = bpy.data.materials.new(nom); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = lin(coul); b.inputs['Roughness'].default_value = rug
    b.inputs['Metallic'].default_value = metal; b.inputs['Specular IOR Level'].default_value = spec
    return m


def maille(nom, V, Q, m=None, lisse=True):
    me = bpy.data.meshes.new(nom)
    V = np.asarray(V, np.float32)
    if isinstance(Q, np.ndarray):
        me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel())
        me.loops.add(Q.size); me.loops.foreach_set('vertex_index', Q.ravel().astype(np.int32))
        me.polygons.add(len(Q)); me.polygons.foreach_set('loop_start', np.arange(0, Q.size, Q.shape[1], dtype=np.int32))
        me.update(calc_edges=True)
    else: me.from_pydata(V.tolist(), [], Q)
    if lisse: me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    o = bpy.data.objects.new(nom, me); bpy.context.scene.collection.objects.link(o)
    if m: me.materials.append(m)
    return o


def corps(V, Q, attr, pouce=False):
    """Mannequin : attr contient les distances signées calculées par Peinture.peindre."""
    o = maille('corps', V, Q)
    for k, v in attr.items():
        a = o.data.attributes.new(k, 'FLOAT', 'POINT'); a.data.foreach_set('value', np.asarray(v, np.float32))
    m = mat('peau', '#dfe3e8', .5, spec=.28); nt = m.node_tree; N = nt.nodes; L = nt.links

    def at(k): x = N.new('ShaderNodeAttribute'); x.attribute_name = k; return x.outputs['Fac']

    def rampe(e, a, b, c=0., d=1.):
        x = N.new('ShaderNodeMapRange'); x.interpolation_type = 'SMOOTHSTEP'
        for i, w in enumerate((a, b, c, d)): x.inputs[i + 1].default_value = w
        L.new(e, x.inputs[0]); return x.outputs[0]

    def mul(a, b): x = N.new('ShaderNodeMath'); x.operation = 'MULTIPLY'; L.new(a, x.inputs[0]); L.new(b, x.inputs[1]); return x.outputs[0]

    def mel(f, a, b):
        x = N.new('ShaderNodeMix'); x.data_type = 'RGBA'; L.new(f, x.inputs[0])
        for s, w in ((6, a), (7, b)):
            if isinstance(w, tuple): x.inputs[s].default_value = w
            else: L.new(w, x.inputs[s])
        return x.outputs[2]
    c = lin('#ccd3dc'); f = at('fib')
    t = rampe(at('dg'), -.0035, 0); t2 = rampe(at('dg'), 0, .0035, 1, 0)       # muscles au repos : simple trait
    c = mel(mul(t, t2), c, lin('#a3adba'))
    c = mel(rampe(at('short'), -.0006, .0006), c, lin('#5d6a7c'))
    c = mel(rampe(at('chev'), -.0008, .0008), c, lin('#465062'))
    for k, clair, fonce, bord in (('ds', '#f7ab78', '#e88a52', '#b85a2a'), ('dp', '#e8343c', '#c41f2a', '#7d0f18')):
        d = at(k); mus = mel(f, lin(fonce), lin(clair)); mus = mel(rampe(d, .0008, .004), lin(bord), mus)
        c = mel(rampe(d, -.0006, .0006), c, mus)
    if pouce: c = mel(rampe(at('pouce'), -.03, .03), c, lin('#2f7fe0'))
    L.new(c, N['Principled BSDF'].inputs['Base Color'])
    o.data.materials.append(m)
    return o


def tube(pts, r, m, res=20):
    cu = bpy.data.curves.new('t', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = res // 4; cu.use_fill_caps = True
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts): p.co = (*q, 1)
    o = bpy.data.objects.new('t', cu); bpy.context.scene.collection.objects.link(o); cu.materials.append(m)
    return o


def cylindre(a, b, r, m, biseau=.004, seg=48):
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=(b - a).length, location=(a + b) / 2, rotation=(b - a).to_track_quat('Z', 'Y').to_euler())
    return _fini(m, biseau)


def boite(c, dim, m, R=None, biseau=.01):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c); o = bpy.context.object
    from mathutils import Matrix
    if R is not None: o.rotation_euler = Matrix(np.asarray(R).tolist()).to_euler()
    o.scale = dim; bpy.context.view_layer.update()
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _fini(m, biseau)


def _fini(m, biseau):
    o = bpy.context.object; o.data.materials.append(m)
    if biseau:
        b = o.modifiers.new('b', 'BEVEL'); b.width = biseau; b.segments = 3; b.limit_method = 'ANGLE'
    for p in o.data.polygons: p.use_smooth = True
    bpy.ops.object.modifier_add(type='WEIGHTED_NORMAL') if False else None
    e = o.modifiers.new('e', 'EDGE_SPLIT'); e.split_angle = math.radians(40)
    return o


def rendre(f):
    bpy.context.scene.render.filepath = f; bpy.ops.render.render(write_still=True)


def projette(p):
    """Point 3D -> fraction (x, y) de l'image, origine en haut à gauche."""
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    q = world_to_camera_view(bpy.context.scene, bpy.context.scene.camera, Vector([float(x) for x in p])); return [round(q.x, 4), round(1 - q.y, 4)]
