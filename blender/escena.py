# Casa Niebla: construye la escena completa en Blender (Cycles) y guarda casa_niebla.blend
# Uso: Blender -b --factory-startup -P escena.py
import bpy, bmesh, math, random, json, os
from mathutils import Vector, noise

RAIZ = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(RAIZ, "assets")
random.seed(11)
TANP = math.tan(math.radians(42))
SOL_AZ, SOL_EL = math.radians(-25), math.radians(24)   # sol bajo de mañana desde el este-sureste: roza la fachada y entra por las ventanas del este

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def coleccion(nombre, padre=None):
    c = bpy.data.collections.new(nombre)
    (padre or sc.collection).children.link(c)
    return c


C_ARQ, C_MUE, C_BOS, C_LUZ = (coleccion(n) for n in ("Arquitectura", "Muebles", "Bosque", "Luces"))

# ---------------------------------------------------------------- materiales
def img(ruta, dato=False):
    im = bpy.data.images.load(ruta, check_existing=True)
    if dato:
        im.colorspace_settings.name = "Non-Color"
    return im


def entrada(nodo, *nombres):
    for n in nombres:
        if n in nodo.inputs:
            return nodo.inputs[n]
    raise KeyError(nombres)


def pbr(nombre, tex, metros=2.0, rot=0, hsv=(0.5, 1, 1), tinte=None, rugosidad=(0, 1), normal=1.0, metal=0.0, extra=None):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]
    tc, mp = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / metros, 1 / metros, 1)
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(rot))
    L.new(tc.outputs["UV"], mp.inputs["Vector"])
    d = os.path.join(ASSETS, "tex", tex)

    def t(f, dato):
        n = N.new("ShaderNodeTexImage")
        n.image = img(os.path.join(d, f), dato)
        L.new(mp.outputs["Vector"], n.inputs["Vector"])
        return n

    h = N.new("ShaderNodeHueSaturation")
    h.inputs["Hue"].default_value, h.inputs["Saturation"].default_value, h.inputs["Value"].default_value = hsv
    L.new(t("Diffuse.jpg", False).outputs["Color"], h.inputs["Color"])
    sal = h.outputs["Color"]
    if tinte:
        vm = N.new("ShaderNodeVectorMath")
        vm.operation = "MULTIPLY"
        L.new(sal, vm.inputs[0])
        vm.inputs[1].default_value = tinte
        sal = vm.outputs["Vector"]
    L.new(sal, b.inputs["Base Color"])
    mr = N.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = rugosidad
    L.new(t("Rough.jpg", True).outputs["Color"], mr.inputs["Value"])
    L.new(mr.outputs["Result"], b.inputs["Roughness"])
    nm = N.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = normal
    L.new(t("nor_gl.jpg", True).outputs["Color"], nm.inputs["Color"])
    L.new(nm.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = metal
    for k, v in (extra or {}).items():
        entrada(b, k).default_value = v
    return m


def solido(nombre, color, rug=0.5, metal=0.0, **extra):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rug
    b.inputs["Metallic"].default_value = metal
    for k, v in extra.items():
        entrada(b, k).default_value = v
    return m


def emisor(nombre, color, fuerza):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    entrada(b, "Emission Color").default_value = (*color, 1)
    entrada(b, "Emission Strength").default_value = fuerza
    return m


def vidrio():
    # vidrio arquitectónico: refleja para la cámara, deja pasar sombras y luz difusa
    m = bpy.data.materials.new("Vidrio")
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    N.remove(N["Principled BSDF"])
    paso = N.new("ShaderNodeBsdfTransparent")
    val = N.new("ShaderNodeValue"); val.outputs[0].default_value = 0.9
    tono = N.new("ShaderNodeMix"); tono.data_type = "RGBA"; tono.blend_type = "MULTIPLY"; tono.inputs[0].default_value = 1.0
    tono.inputs[6].default_value = (0.95, 0.98, 0.97, 1)
    L.new(val.outputs[0], tono.inputs[7]); L.new(tono.outputs[2], paso.inputs["Color"])
    m["paso"] = val.name
    brillo = N.new("ShaderNodeBsdfGlossy"); brillo.inputs["Roughness"].default_value = 0.01
    fr = N.new("ShaderNodeFresnel"); fr.inputs["IOR"].default_value = 1.35
    b = N.new("ShaderNodeMixShader")
    L.new(fr.outputs[0], b.inputs[0]); L.new(paso.outputs[0], b.inputs[1]); L.new(brillo.outputs[0], b.inputs[2])
    tr = N.new("ShaderNodeBsdfTransparent")
    lp = N.new("ShaderNodeLightPath")
    mx = N.new("ShaderNodeMath")
    mx.operation = "MAXIMUM"
    L.new(lp.outputs["Is Shadow Ray"], mx.inputs[0])
    L.new(lp.outputs["Is Diffuse Ray"], mx.inputs[1])
    mix = N.new("ShaderNodeMixShader")
    L.new(mx.outputs[0], mix.inputs[0])
    L.new(b.outputs[0], mix.inputs[1])
    L.new(tr.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], N["Material Output"].inputs["Surface"])
    return m


def fuego():
    m = bpy.data.materials.new("Fuego")
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    N.remove(N["Principled BSDF"])
    tex = N.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 6
    tex.inputs["Detail"].default_value = 8
    rampa = N.new("ShaderNodeValToRGB")
    e = rampa.color_ramp.elements
    e[0].position, e[0].color = 0.35, (0.02, 0.004, 0, 1)
    e[1].position, e[1].color = 0.75, (1.0, 0.45, 0.08, 1)
    em = N.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 18
    L.new(tex.outputs["Fac"], rampa.inputs["Fac"])
    L.new(rampa.outputs["Color"], em.inputs["Color"])
    L.new(em.outputs[0], N["Material Output"].inputs["Surface"])
    return m


M = {
    "revest": pbr("Revestimiento negro", "black_painted_planks", 1.6, rot=90, hsv=(0.5, 0.6, 0.9), rugosidad=(0.45, 0.85)),
    "metal": solido("Metal negro techo", (0.035, 0.037, 0.04), 0.38, 0.85),
    "acero": solido("Acero negro", (0.02, 0.02, 0.022), 0.32, 0.9),
    "yeso": pbr("Yeso de cal", "beige_wall_001", 3.0, hsv=(0.5, 0.32, 1.42), tinte=(0.98, 0.96, 0.92), rugosidad=(0.82, 0.95), normal=0.5),
    "cielo": pbr("Tablas de hinoki", "hinoki_planks", 1.9, hsv=(0.5, 0.5, 1.9), rugosidad=(0.5, 0.75), normal=0.6),
    "roble": pbr("Roble", "oak_veneer_01", 1.8, hsv=(0.5, 0.85, 1.0), rugosidad=(0.35, 0.55), normal=0.4),
    "toalla": pbr("Toalla", "terry_cloth", 0.36, hsv=(0.5, 0.15, 1.2), tinte=(0.93, 0.9, 0.84), rugosidad=(0.9, 1.0), normal=1.2, extra={"Sheen Weight": 0.5}),
    "concreto": pbr("Roble de tablón ancho", "wood_floor", 1.7, rot=90, hsv=(0.5, 0.8, 0.92), rugosidad=(0.28, 0.55), normal=0.6),
    "zocalo": pbr("Concreto rugoso", "concrete_floor_02", 2.0, hsv=(0.5, 0.1, 0.75), rugosidad=(0.75, 0.95)),
    "nogal": pbr("Nogal", "walnut_veneer", 1.8, hsv=(0.5, 0.95, 0.72), rugosidad=(0.32, 0.5), normal=0.5),
    "nogal_h": pbr("Nogal horizontal", "walnut_veneer", 1.8, rot=90, hsv=(0.5, 0.95, 0.72), rugosidad=(0.32, 0.5), normal=0.5),
    "piedra": pbr("Concreto pulido claro", "smooth_concrete_floor", 2.0, hsv=(0.5, 0.25, 1.05), tinte=(0.95, 0.92, 0.87), rugosidad=(0.25, 0.45), normal=0.3),
    "pizarra": pbr("Pizarra", "slate_floor_02", 1.6, hsv=(0.5, 0.12, 0.55), rugosidad=(0.35, 0.7)),
    "microcemento": pbr("Microcemento", "smooth_concrete_floor", 2.0, hsv=(0.5, 0.2, 0.62), tinte=(0.95, 0.93, 0.9), rugosidad=(0.4, 0.6), normal=0.3),
    "deck": pbr("Deck", "wood_floor_deck", 1.8, hsv=(0.5, 0.5, 0.55), rugosidad=(0.55, 0.9)),
    "losa": pbr("Piedra con musgo", "mossy_rock", 1.4, hsv=(0.5, 0.8, 0.85), rugosidad=(0.6, 1.0), normal=1.2),
    "corteza": pbr("Corteza", "pine_bark", 1.0, rugosidad=(0.7, 1.0)),
    "lino": pbr("Bouclé crudo", "curly_teddy_natural", 0.34, hsv=(0.5, 0.7, 1.05), rugosidad=(0.85, 1.0), normal=1.2, extra={"Sheen Weight": 0.5}),
    "lino_blanco": pbr("Lino blanco", "rough_linen", 0.27, hsv=(0.5, 0.1, 1.25), tinte=(0.93, 0.91, 0.87), rugosidad=(0.85, 1.0), extra={"Sheen Weight": 0.4}),
    "lana_oxido": pbr("Lana óxido", "knitted_fleece", 0.27, hsv=(0.5, 0.2, 1.0), tinte=(0.55, 0.22, 0.1), rugosidad=(0.9, 1.0), normal=1.2, extra={"Sheen Weight": 0.6}),
    "lana_musgo": pbr("Lana musgo", "knitted_fleece", 0.27, hsv=(0.5, 0.2, 1.0), tinte=(0.24, 0.27, 0.16), rugosidad=(0.9, 1.0), normal=1.2, extra={"Sheen Weight": 0.6}),
    "alfombra": pbr("Alfombra de yute", "hessian_230", 0.5, hsv=(0.5, 0.7, 1.0), rugosidad=(0.9, 1.0), normal=1.5, extra={"Sheen Weight": 0.3}),
    "cuero": pbr("Cuero coñac", "brown_leather", 0.5, hsv=(0.5, 0.9, 0.8), rugosidad=(0.35, 0.6)),
    "porcelana": solido("Resina blanca", (0.85, 0.84, 0.8), 0.18),
    "espejo": solido("Espejo", (0.9, 0.9, 0.9), 0.02, 1.0),
    "vidrio": vidrio(),
    "fuego": fuego(),
    "brasa": emisor("Bombilla cálida", (1.0, 0.62, 0.32), 22),
    "lampara": emisor("Pantalla encendida", (1.0, 0.78, 0.55), 4),
    "agua": solido("Agua", (0.6, 0.66, 0.65), 0.02),
    "vitro": solido("Vitrocerámica", (0.01, 0.01, 0.01), 0.08),
    "veta": pbr("Veta de leña", "dark_wood", 0.3, hsv=(0.5, 0.5, 1.3), tinte=(1.0, 0.8, 0.6), rugosidad=(0.6, 0.9)),
}


# ---------------------------------------------------------------- geometría
def uv_mundo(me):
    capa = me.uv_layers.new(name="UV")
    for p in me.polygons:
        n = p.normal
        if abs(n.z) > 0.95:
            u, v = Vector((1, 0, 0)), Vector((0, 1, 0))
        else:
            u = Vector((-n.y, n.x, 0)).normalized()
            v = n.cross(u).normalized()
            if v.z < 0:
                v = -v
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            capa.data[li].uv = (co.dot(u), co.dot(v))


class Malla:
    """Acumula cajas y prismas en una sola malla con varios materiales."""

    def __init__(self, nombre, coll=C_ARQ):
        self.nombre, self.coll = nombre, coll
        self.v, self.f, self.mi, self.mats = [], [], [], []

    def _m(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def caja(self, x0, y0, z0, x1, y1, z1, mat, caras=None):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
        b = len(self.v)
        self.v += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        nombres = ["abajo", "arriba", "sur", "este", "norte", "oeste"]
        quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        for nom, q in zip(nombres, quads):
            self.f.append(tuple(b + i for i in q))
            self.mi.append(self._m((caras or {}).get(nom, mat)))

    def prisma(self, pts, extr, mat, lados=None, tapas=None):
        """pts: polígono 3D plano; extr: vector de extrusión. lados[i] = material del lado i."""
        n = len(pts)
        b = len(self.v)
        self.v += [tuple(p) for p in pts] + [tuple(Vector(p) + Vector(extr)) for p in pts]
        self.f.append(tuple(b + i for i in reversed(range(n)))); self.mi.append(self._m(tapas or mat))
        self.f.append(tuple(b + n + i for i in range(n))); self.mi.append(self._m(tapas or mat))
        for i in range(n):
            j = (i + 1) % n
            self.f.append((b + i, b + j, b + n + j, b + n + i))
            self.mi.append(self._m((lados or {}).get(i, mat)))

    def crear(self, bisel=0.004, suave=False):
        me = bpy.data.meshes.new(self.nombre)
        me.from_pydata(self.v, [], self.f)
        for p, i in zip(me.polygons, self.mi):
            p.material_index = i
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free()
        for m in self.mats:
            me.materials.append(m)
        uv_mundo(me)
        if suave:
            for p in me.polygons:
                p.use_smooth = True
        ob = bpy.data.objects.new(self.nombre, me)
        self.coll.objects.link(ob)
        if bisel:
            md = ob.modifiers.new("Bisel", "BEVEL")
            md.width, md.segments, md.limit_method = bisel, 2, "ANGLE"
        return ob


def caja(nombre, a, b, mat, coll=C_ARQ, bisel=0.004, suave=False, caras=None):
    m = Malla(nombre, coll)
    m.caja(*a, *b, mat, caras)
    return m.crear(bisel, suave)


def redonda(nombre, centro, tam, mat, radio=0.04, segs=4, coll=C_MUE, sub=0, rot=(0, 0, 0)):
    sx, sy, sz = (t / 2 for t in tam)
    ob = caja(nombre, (-sx, -sy, -sz), (sx, sy, sz), mat, coll, bisel=0, suave=True)
    md = ob.modifiers.new("Bisel", "BEVEL")
    md.width, md.segments, md.limit_method = min(radio, sx * 0.99, sy * 0.99, sz * 0.99), segs, "NONE"
    if sub:
        s = ob.modifiers.new("Sub", "SUBSURF")
        s.levels = s.render_levels = sub
    ob.location, ob.rotation_euler = centro, rot
    return ob


def cilindro(nombre, centro, r, h, mat, coll=C_MUE, segs=32, eje="Z", tapa=None):
    me = bpy.data.meshes.new(nombre)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=h)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    if tapa:
        me.materials.append(tapa)
        for p in me.polygons:
            if abs(p.normal.z) > 0.9:
                p.material_index = 1
    for p in me.polygons:
        p.use_smooth = abs(p.normal.z) < 0.9
    uv_mundo(me)
    ob = bpy.data.objects.new(nombre, me)
    coll.objects.link(ob)
    ob.location = centro
    if eje == "X":
        ob.rotation_euler = (0, math.radians(90), 0)
    elif eje == "Y":
        ob.rotation_euler = (math.radians(90), 0, 0)
    return ob


def barra(nombre, p0, p1, r0, r1, mat, coll=C_MUE, segs=16):
    p0, p1 = Vector(p0), Vector(p1)
    me = bpy.data.meshes.new(nombre)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r0, radius2=r1, depth=(p1 - p0).length)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    for pl in me.polygons:
        pl.use_smooth = abs(pl.normal.z) < 0.9
    uv_mundo(me)
    ob = bpy.data.objects.new(nombre, me)
    coll.objects.link(ob)
    ob.location = (p0 + p1) / 2
    ob.rotation_euler = (p1 - p0).to_track_quat("Z", "Y").to_euler()
    return ob


def arco(nombre, centro, radio, a0, a1, ancho, alto, mat, coll=C_MUE, pasos=24):
    """listón curvo en planta (respaldo de silla): arco de a0 a a1 grados alrededor de 'centro'."""
    me = bpy.data.meshes.new(nombre)
    vs, fs = [], []
    for i in range(pasos + 1):
        a = math.radians(a0 + (a1 - a0) * i / pasos)
        for (dr, dz) in ((-ancho / 2, 0), (ancho / 2, 0), (ancho / 2, alto), (-ancho / 2, alto)):
            vs.append(((radio + dr) * math.cos(a), (radio + dr) * math.sin(a), dz))
    for i in range(pasos):
        for k in range(4):
            a_, b_ = i * 4 + k, i * 4 + (k + 1) % 4
            fs.append((a_, b_, b_ + 4, a_ + 4))
    fs += [(3, 2, 1, 0), tuple(pasos * 4 + k for k in range(4))]
    me.from_pydata(vs, [], fs)
    me.materials.append(mat)
    for pl in me.polygons:
        pl.use_smooth = True
    uv_mundo(me)
    ob = bpy.data.objects.new(nombre, me)
    coll.objects.link(ob)
    md = ob.modifiers.new("Bisel", "BEVEL"); md.width, md.segments = min(ancho, alto) * 0.35, 3
    ob.location = centro
    return ob


def torno(nombre, perfil, mat, loc, coll=C_MUE, segs=40):
    """pieza de revolución (jarrón, cuenco, frasco) a partir de un perfil [(radio, z), ...]."""
    me = bpy.data.meshes.new(nombre)
    vs, fs = [], []
    for (r, z) in perfil:
        for i in range(segs):
            a = 2 * math.pi * i / segs
            vs.append((r * math.cos(a), r * math.sin(a), z))
    for j in range(len(perfil) - 1):
        for i in range(segs):
            a_, b_ = j * segs + i, j * segs + (i + 1) % segs
            fs.append((a_, b_, b_ + segs, a_ + segs))
    fs.append(tuple(reversed(range(segs))))
    me.from_pydata(vs, [], fs)
    me.materials.append(mat)
    for pl in me.polygons:
        pl.use_smooth = True
    uv_mundo(me)
    ob = bpy.data.objects.new(nombre, me)
    coll.objects.link(ob)
    s_ = ob.modifiers.new("Sub", "SUBSURF"); s_.levels = s_.render_levels = 1
    ob.location = loc
    return ob


def grupo(nombre, partes, loc, yaw_deg=0):
    e = bpy.data.objects.new(nombre, None)
    C_MUE.objects.link(e)
    for p in partes:
        p.parent = e
    e.location, e.rotation_euler = loc, (0, 0, math.radians(yaw_deg))
    return e


# muro con vanos rectangulares: eje 'x' (corre en X, espesor en Y) o 'y'
def muro(m, eje, s0, s1, t0, t1, z0, z1, vanos, mat):
    def c(a0, a1, b0, b1):
        if a1 - a0 < 1e-4 or b1 - b0 < 1e-4:
            return
        if eje == "x":
            m.caja(a0, t0, b0, a1, t1, b1, mat)
        else:
            m.caja(t0, a0, b0, t1, a1, b1, mat)
    cur = s0
    for (a0, a1, b0, b1) in sorted(vanos):
        c(cur, a0, z0, z1)
        c(a0, a1, z0, b0)
        c(a0, a1, b1, z1)
        cur = a1
    c(cur, s1, z0, z1)


def forro(m, eje, a0, a1, b0, b1, t0, t1, mat, e=0.025):
    # marco metálico que forra el vano en todo el espesor del muro
    if eje == "x":
        m.caja(a0, t0, b0, a0 + e, t1, b1, mat); m.caja(a1 - e, t0, b0, a1, t1, b1, mat)
        m.caja(a0, t0, b0, a1, t1, b0 + e, mat); m.caja(a0, t0, b1 - e, a1, t1, b1, mat)
    else:
        m.caja(t0, a0, b0, t1, a0 + e, b1, mat); m.caja(t0, a1 - e, b0, t1, a1, b1, mat)
        m.caja(t0, a0, b0, t1, a1, b0 + e, mat); m.caja(t0, a0, b1 - e, t1, a1, b1, mat)


def ventana(m, eje, a0, a1, b0, b1, t, montantes=(), travesanos=(), perfil=0.05, prof=0.07):
    """vidrio + perfiles negros. t = posición del vidrio en el espesor."""
    g = M["vidrio"]
    if eje == "x":
        m.caja(a0, t - 0.006, b0, a1, t + 0.006, b1, g)
        P = lambda x0, x1, z0, z1: m.caja(x0, t - prof / 2, z0, x1, t + prof / 2, z1, M["acero"])
    else:
        m.caja(t - 0.006, a0, b0, t + 0.006, a1, b1, g)
        P = lambda x0, x1, z0, z1: m.caja(t - prof / 2, x0, z0, t + prof / 2, x1, z1, M["acero"])
    P(a0, a0 + perfil, b0, b1); P(a1 - perfil, a1, b0, b1)
    P(a0, a1, b0, b0 + perfil); P(a0, a1, b1 - perfil, b1)
    for s in montantes:
        P(s - perfil / 2, s + perfil / 2, b0, b1)
    for z in travesanos:
        P(a0, a1, z - perfil / 2, z + perfil / 2)


# ---------------------------------------------------------------- pabellones
def techo(nombre, xc, w, y0, y1, he, vuelo=0.55, vuelo_g=(0.8, 0.8), T=0.24):
    hr = he + w * TANP
    m = Malla(nombre)
    ya, yb = y0 - vuelo_g[0], y1 + vuelo_g[1]
    ext = (0, yb - ya, 0)
    zl = he - vuelo * TANP
    for lado in (-1, 1):
        xo = xc + lado * (w + vuelo)
        pts = [(xo, ya, zl), (xc, ya, hr), (xc, ya, hr + T), (xo, ya, zl + T)]
        # lado 0 = cara inferior (cielo de madera), 2 = cubierta metálica
        m.prisma(pts if lado < 0 else pts[::-1], ext, M["metal"], lados={0: M["cielo"]} if lado < 0 else {2: M["cielo"]})
    # costillas de junta alzada
    y = ya + 0.2
    while y < yb - 0.1:
        for lado in (-1, 1):
            xo = xc + lado * (w + vuelo)
            pts = [(xo, y, zl + T), (xc, y, hr + T), (xc, y, hr + T + 0.035), (xo, y, zl + T + 0.035)]
            m.prisma(pts, (0, 0.022, 0), M["metal"])
        y += 0.48
    m.caja(xc - 0.09, ya, hr + T - 0.02, xc + 0.09, yb, hr + T + 0.06, M["metal"])  # cumbrera
    ob = m.crear(bisel=0.003)
    return hr


def hastial(m, xc, w, y0, y1, he, mat, extra=0.12):
    # muro triangular superior del hastial (sobre el alero), metido en la losa del techo
    hr = he + w * TANP
    pts = [(xc - w, y0, he - 0.02), (xc + w, y0, he - 0.02), (xc, y0, hr + extra)]
    pts = [(xc - w, y0, he - 0.02), (xc + w, y0, he - 0.02), (xc + w, y0, he + extra), (xc, y0, hr + extra), (xc - w, y0, he + extra)]
    m.prisma(pts, (0, y1 - y0, 0), mat)


def vidrio_hastial(m, xc, w, y, he, piso=0.0, cada=1.33, travesano=2.7, abertura=None):
    """hastial completo de vidrio con perfiles verticales que siguen la pendiente."""
    hr = he + w * TANP
    alto = lambda x: he + (w - abs(x - xc)) * TANP
    # vidrio: rectángulo inferior + triángulo
    g = M["vidrio"]
    m.prisma([(xc - w, y, piso), (xc + w, y, piso), (xc + w, y, he), (xc, y, hr), (xc - w, y, he)], (0, 0.012, 0), g)
    perf = lambda x0, x1, z0, z1: m.caja(x0, y - 0.03, z0, x1, y + 0.042, z1, M["acero"])
    xs = [xc - w + i * cada for i in range(int(round(2 * w / cada)) + 1)]
    for x in xs:
        if abertura and abertura[0] - 0.03 < x < abertura[1] + 0.03:
            continue
        perf(x - 0.03, x + 0.03, piso, alto(x))
    if abertura:
        for x in abertura:
            perf(x - 0.03, x + 0.03, piso, travesano)
    perf(xc - w, xc + w, piso, piso + 0.06)
    perf(xc - w, xc + w, travesano - 0.03, travesano + 0.03)
    # perfiles inclinados bajo el techo
    for lado in (-1, 1):
        x0 = xc + lado * w
        m.prisma([(x0, y - 0.03, he - 0.05), (xc, y - 0.03, hr - 0.05), (xc, y - 0.03, hr + 0.05), (x0, y - 0.03, he + 0.05)][:: lado], (0, 0.072, 0), M["acero"])


ESP, REV = 0.3, 0.04  # espesor de muro y del revestimiento


def pabellon(nombre, xc, w, y0, y1, he, vanos_e, vanos_o, sur, norte):
    """sur/norte: ('muro', vanos) o ('vidrio', abertura)"""
    m = Malla(nombre)
    hm = he + ESP * TANP + 0.02
    xe, xo = xc + w, xc - w
    # muros largos: revestimiento exterior + núcleo con yeso
    for eje_x, signo, vanos in ((xe, 1, vanos_e), (xo, -1, vanos_o)):
        tr = sorted((eje_x, eje_x - signo * REV))
        tn = sorted((eje_x - signo * REV, eje_x - signo * ESP))
        muro(m, "y", y0, y1, *tr, 0, hm, vanos, M["revest"])
        muro(m, "y", y0, y1, *tn, 0, hm, vanos, M["yeso"])
        for (a0, a1, b0, b1, *_) in vanos:
            forro(m, "y", a0, a1, b0, b1, *sorted((eje_x, eje_x - signo * ESP)), M["acero"])
    for y, signo, (tipo, datos) in ((y0, 1, sur), (y1, -1, norte)):
        if tipo == "muro":
            tr = sorted((y, y + signo * REV)); tn = sorted((y + signo * REV, y + signo * ESP))
            muro(m, "x", xo, xe, *tr, 0, he, datos, M["revest"])
            muro(m, "x", xo, xe, *tn, 0, he, datos, M["yeso"])
            for (a0, a1, b0, b1) in datos:
                forro(m, "x", a0, a1, b0, b1, *sorted((y, y + signo * ESP)), M["acero"])
            # triángulo superior en dos capas
            hastial(m, xc, w, tr[0], tr[1], he, M["revest"])
            hastial(m, xc, w - REV, tn[0], tn[1], he, M["yeso"])
        else:
            yv = y + signo * 0.12
            vidrio_hastial(m, xc, w - 0.02, yv, he, abertura=datos)
    ob = m.crear()
    # losa y piso
    caja(nombre + " zócalo", (xo - 0.02, y0 - 0.02, -0.47), (xe + 0.02, y1 + 0.02, -0.012), M["zocalo"])
    caja(nombre + " piso", (xo + 0.05, y0 + 0.05, -0.012), (xe - 0.05, y1 - 0.05, 0), M["concreto"], bisel=0)
    hr = techo(nombre + " techo", xc, w, y0, y1, he)
    # viga de cumbrera y tensores
    caja(nombre + " viga", (xc - 0.1, y0, hr - 0.34), (xc + 0.1, y1, hr + 0.02), M["nogal_h"])
    return ob, hr


# Pabellón social A: x[-4,4] y[0,14]; puerta pivotante al sur; hastial norte de vidrio
HE_A, HE_B = 3.2, 3.0
_, HR_A = pabellon(
    "Pabellón social", 0, 4, 0, 14, HE_A,
    vanos_e=[(3.6, 8.0, 0.0, 2.75), (9.4, 12.8, 1.05, 2.25)],
    vanos_o=[(2.9, 3.7, 0.35, 2.75), (9.05, 10.95, 0.0, 2.7)],
    sur=("muro", [(-0.7, 0.7, 0.0, 2.6), (1.35, 2.05, 0.0, 2.75)]),
    norte=("vidrio", None),
)
# Pabellón de descanso B: x[-16,-10] y[3,15]; hastial sur de vidrio con corredera; norte vidrio (baño)
_, HR_B = pabellon(
    "Pabellón descanso", -13, 3, 3, 15, HE_B,
    vanos_e=[(4.1, 7.5, 0.55, 2.55), (9.05, 10.95, 0.0, 2.7)],
    vanos_o=[],
    sur=("vidrio", (-12.45, -10.95)),
    norte=("vidrio", None),
)

# ventanas de los muros largos y del hastial sur de A
v = Malla("Ventanas")
for (a0, a1, b0, b1, mont, tra) in [(3.6, 8.0, 0.0, 2.75, (5.07, 6.53), ()), (9.4, 12.8, 1.05, 2.25, (11.1,), ())]:
    ventana(v, "y", a0, a1, b0, b1, 3.86, mont, tra)
ventana(v, "y", 2.9, 3.7, 0.35, 2.75, -3.86)
ventana(v, "y", 4.1, 7.5, 0.55, 2.55, -10.14, (5.8,))
ventana(v, "x", 1.35, 2.05, 0.0, 2.75, 0.12)
# galería de vidrio entre pabellones
ventana(v, "x", -10.0, -4.0, 0.0, 2.72, 9.08, (-8.5, -7.0, -5.5))
ventana(v, "x", -10.0, -4.0, 0.0, 2.72, 10.92, (-8.5, -7.0, -5.5))
v.crear(bisel=0.002)
caja("Galería losa", (-10.05, 8.95, -0.47), (-3.95, 11.05, -0.012), M["zocalo"])
caja("Galería piso", (-10.1, 9.0, -0.012), (-3.9, 11.0, 0), M["concreto"], bisel=0)
caja("Galería techo", (-10.1, 8.8, 2.72), (-3.95, 11.2, 2.98), M["metal"], caras={"abajo": M["cielo"]})

# puerta pivotante de nogal (se anima)
pm = Malla("Puerta pivotante")
pm.caja(-0.35, -0.03, 0.005, 1.05, 0.03, 2.595, M["nogal"])
pm.caja(0.85, -0.07, 0.9, 0.88, 0.07, 1.7, M["acero"])  # tirador
puerta = pm.crear(bisel=0.003)
puerta.location = (-0.35, 0.15, 0)

# corredera del dormitorio (se anima)
cm = Malla("Corredera")
ventana(cm, "x", 0, 1.5, 0.0, 2.7, 0)
corredera = cm.crear(bisel=0.002)
corredera.location = (-12.45, 3.06, 0)

# porche: descanso y escalones
caja("Descanso", (-1.9, -1.7, -0.47), (1.9, 0.0, 0.0), M["zocalo"])
caja("Escalón 1", (-1.9, -2.05, -0.47), (1.9, -1.7, -0.15), M["zocalo"])
caja("Escalón 2", (-1.9, -2.4, -0.47), (1.9, -2.05, -0.30), M["zocalo"])
# deck de la terraza
dk = Malla("Deck")
x = -16.6
while x < -9.4:
    dk.caja(x, -0.6, -0.04, x + 0.135, 3.0, 0.0, M["deck"])
    x += 0.145
dk.caja(-16.6, -0.6, -0.47, -9.4, 3.0, -0.04, M["acero"])
dk.crear(bisel=0.003)

# chimenea de la estufa
cilindro("Chimenea", (-3.2, 5.6, 3.3), 0.09, 4.2, M["acero"], C_ARQ)
# aplique exterior junto a la puerta
caja("Aplique", (1.0, -0.09, 2.05), (1.12, 0.0, 2.45), M["acero"])
caja("Aplique luz", (1.01, -0.085, 2.04), (1.11, -0.005, 2.05), M["brasa"], bisel=0)

# ---------------------------------------------------------------- interiores
def mueble_caja(nombre, a, b, mat, **kw):
    return caja(nombre, a, b, mat, C_MUE, **kw)


# Recibidor: muro de guardado de nogal con puertas y banca
g = Malla("Guardado recibidor", C_MUE)
g.caja(-3.7, 2.4, 0, -0.8, 2.85, 2.75, M["nogal"])
x = -3.7
while x < -0.85:
    g.caja(x + 0.003, 2.385, 0.12, x + 0.577, 2.4, 2.6, M["nogal"])
    x += 0.58
g.crear(bisel=0.002)
mueble_caja("Banca", (3.25, 0.7, 0.42), (3.7, 2.2, 0.47), M["nogal_h"])
for yy in (0.8, 2.05):
    mueble_caja("Pata banca", (3.3, yy, 0), (3.65, yy + 0.05, 0.42), M["acero"])
mueble_caja("Tapete", (-1.0, 0.45, 0), (1.4, 1.9, 0.012), M["alfombra"])

# Sala: estufa, leña, sofá, mesa, alfombra
mueble_caja("Hogar", (-3.7, 4.6, 0), (-2.6, 6.6, 0.22), M["piedra"])
mueble_caja("Estufa", (-3.5, 5.3, 0.22), (-2.95, 5.9, 1.15), M["acero"])
mueble_caja("Estufa vidrio", (-2.955, 5.38, 0.4), (-2.945, 5.82, 0.95), M["vidrio"], bisel=0)
mueble_caja("Fuego", (-3.35, 5.4, 0.42), (-3.3, 5.8, 0.9), M["fuego"], bisel=0)
cilindro("Tubo estufa", (-3.2, 5.6, 1.4), 0.09, 0.5, M["acero"])
lena = Malla("Leña", C_MUE)
lena.caja(-3.7, 6.9, 0, -3.25, 6.94, 2.3, M["acero"]); lena.caja(-3.7, 8.06, 0, -3.25, 8.1, 2.3, M["acero"])
lena.caja(-3.7, 6.9, 2.26, -3.25, 8.1, 2.3, M["acero"])
lena.crear(bisel=0.002)
z = 0.08
while z < 2.2:
    y = 6.97 + random.uniform(0, 0.04)
    while y < 8.0:
        r = random.uniform(0.055, 0.085)
        if y + r > 8.04:
            break
        cilindro("Leño", (-3.47 + random.uniform(-0.02, 0.02), y + r, z + r), r, 0.42, M["corteza"], segs=12, eje="X", tapa=M["veta"])
        y += 2 * r + 0.005
    z += 0.15

def mullido(ob, fuerza=0.012, escala=0.35):
    """deforma un poco la tela para que no sea un bloque perfecto."""
    tx = bpy.data.textures.get("Mullido") or bpy.data.textures.new("Mullido", "CLOUDS")
    tx.noise_scale = escala
    d = ob.modifiers.new("Mullido", "DISPLACE"); d.texture, d.strength, d.mid_level = tx, fuerza, 0.5
    s_ = next((m for m in ob.modifiers if m.type == "SUBSURF"), None)
    if s_:
        s_.levels = s_.render_levels = 2
    return ob


def sofa():
    p = [mueble_caja("Sofá zócalo", (-1.45, -0.4, 0), (1.45, 0.4, 0.06), M["nogal"])]
    p.append(mullido(redonda("Sofá base", (0, 0, 0.22), (3.0, 1.0, 0.32), M["lino"], 0.09, segs=5, sub=1), 0.008))
    for i in (-1, 0, 1):
        p.append(mullido(redonda("Cojín asiento", (i * 0.925, 0.1, 0.46), (0.93, 0.8, 0.18), M["lino"], 0.085, segs=5, sub=1)))
        p.append(mullido(redonda("Cojín respaldo", (i * 0.925, -0.34, 0.7), (0.93, 0.26, 0.5), M["lino"], 0.12, segs=5, sub=1, rot=(math.radians(-10), 0, 0)), 0.015))
    for s in (-1, 1):
        p.append(mullido(redonda("Brazo", (s * 1.39, 0, 0.5), (0.24, 1.0, 0.34), M["lino"], 0.11, segs=5, sub=1)))
    p.append(redonda("Cojín óxido", (-1.05, -0.15, 0.68), (0.5, 0.16, 0.45), M["lana_oxido"], 0.07, sub=2, rot=(math.radians(-15), 0, math.radians(10))))
    p.append(redonda("Cojín musgo", (1.05, -0.15, 0.68), (0.5, 0.16, 0.45), M["lana_musgo"], 0.07, sub=2, rot=(math.radians(-15), 0, math.radians(-12))))
    p.append(redonda("Manta", (0.6, 0.25, 0.545), (0.7, 0.5, 0.03), M["lana_oxido"], 0.012, sub=1, rot=(0, 0, 0.2)))
    return p

mueble_caja("Alfombra sala", (-2.6, 3.7, 0), (0.6, 7.6, 0.014), M["alfombra"])
mt = [mueble_caja("Mesa centro", (-0.6, -0.4, 0.3), (0.6, 0.4, 0.36), M["nogal_h"])]
for s in (-1, 1):
    mt.append(mueble_caja("Patín", (s * 0.5 - 0.02, -0.35, 0), (s * 0.5 + 0.02, 0.35, 0.3), M["acero"]))
grupo("Mesa de centro", mt, (-1.6, 5.6, 0), 90)

def lampara_pie(loc):
    p = [cilindro("Base lámpara", (0, 0, 0.01), 0.16, 0.02, M["acero"]),
         cilindro("Vara lámpara", (0, 0, 0.75), 0.012, 1.5, M["acero"]),
         cilindro("Pantalla", (0, 0, 1.5), 0.22, 0.32, M["lino_blanco"], segs=40),
         cilindro("Bombilla", (0, 0, 1.45), 0.05, 0.08, M["brasa"])]
    return grupo("Lámpara de pie", p, loc)


# Cocina
k = Malla("Cocina", C_MUE)
k.caja(3.1, 8.8, 0.1, 3.7, 13.4, 0.88, M["nogal"])
k.caja(3.15, 8.8, 0, 3.7, 13.4, 0.1, M["acero"])
y = 8.8
while y < 13.39:
    k.caja(3.095, y + 0.003, 0.12, 3.1, y + 0.597, 0.86, M["nogal"])
    y += 0.6
k.caja(3.05, 8.78, 0.88, 3.72, 13.42, 0.92, M["piedra"])
k.caja(3.2, 10.6, 0.92, 3.6, 11.4, 0.925, M["vitro"])
k.caja(3.1, 13.4, 0, 3.7, 13.68, 2.75, M["nogal"])  # columna despensa
# isla
k.caja(1.4, 9.5, 0.1, 2.3, 12.1, 0.88, M["nogal"])
k.caja(1.45, 9.55, 0, 2.25, 12.05, 0.1, M["acero"])
k.caja(1.3, 9.4, 0.88, 2.4, 12.2, 0.92, M["piedra"])
k.crear(bisel=0.002)
grifo = [cilindro("Grifo", (0, 0, 0.2), 0.014, 0.4, M["acero"]), mueble_caja("Caño", (-0.014, 0, 0.385), (0.014, 0.2, 0.41), M["acero"])]
grupo("Grifo", grifo, (3.6, 9.7, 0.92), 90)
def banco():
    t = [redonda("Asiento banco", (0, 0, 0.665), (0.36, 0.36, 0.035), M["roble"], 0.17, segs=10)]
    for k in range(4):
        a = math.radians(45 + 90 * k)
        arriba, abajo = (0.11 * math.cos(a), 0.11 * math.sin(a), 0.65), (0.17 * math.cos(a), 0.17 * math.sin(a), 0)
        t.append(barra("Pata banco", abajo, arriba, 0.016, 0.019, M["roble"]))
        b = math.radians(45 + 90 * (k + 1))
        t.append(barra("Travesaño", (0.152 * math.cos(a), 0.152 * math.sin(a), 0.24), (0.152 * math.cos(b), 0.152 * math.sin(b), 0.24), 0.009, 0.009, M["roble"]))
    return t

for i, yy in enumerate((9.9, 10.8, 11.7)):
    grupo("Banco", banco(), (1.05, yy, 0), 20 * i)

# Comedor
def mesa_comedor():
    p = [mueble_caja("Cubierta", (-1.4, -0.5, 0.71), (1.4, 0.5, 0.76), M["nogal_h"])]
    for s in (-1, 1):
        p.append(mueble_caja("Caballete", (s * 1.0 - 0.03, -0.38, 0), (s * 1.0 + 0.03, 0.38, 0.04), M["acero"]))
        p.append(mueble_caja("Caballete", (s * 1.0 - 0.03, -0.03, 0), (s * 1.0 + 0.03, 0.03, 0.71), M["acero"]))
    return p

def silla(nombre, loc, yaw):
    p = [redonda("Asiento", (0, 0, 0.445), (0.46, 0.43, 0.03), M["roble"], 0.03, segs=6),
         redonda("Cojín silla", (0, 0.01, 0.474), (0.41, 0.38, 0.03), M["cuero"], 0.014, sub=1)]
    for sx in (-0.19, 0.19):
        p.append(barra("Pata delantera", (sx * 1.08, 0.2, 0), (sx, 0.18, 0.43), 0.014, 0.019, M["roble"]))
        p.append(barra("Pata trasera", (sx * 1.08, -0.22, 0), (sx * 0.98, -0.2, 0.43), 0.014, 0.019, M["roble"]))
        p.append(barra("Poste", (sx * 0.98, -0.2, 0.43), (sx * 0.95, -0.25, 0.74), 0.016, 0.012, M["roble"]))
        p.append(barra("Travesaño lateral", (sx * 1.03, 0.19, 0.17), (sx * 1.03, -0.21, 0.17), 0.008, 0.008, M["roble"]))
    p.append(arco("Respaldo", (0, 0.12, 0.69), 0.38, 236, 304, 0.022, 0.075, M["roble"]))
    return grupo(nombre, p, loc, yaw)

grupo("Mesa comedor", mesa_comedor(), (-1.2, 12.5, 0))
for xx in (-2.1, -1.2, -0.3):
    silla("Silla", (xx, 11.85, 0), 0)
    silla("Silla", (xx, 13.15, 0), 180)

# Galería: banca
mueble_caja("Banca galería", (-8.6, 10.35, 0.4), (-6.2, 10.8, 0.45), M["nogal_h"])
for xx in (-8.4, -6.45):
    mueble_caja("Pata", (xx, 10.4, 0), (xx + 0.05, 10.75, 0.4), M["acero"])

# Pabellón descanso: tabiques
t = Malla("Tabiques descanso")
for (y0_, y1_, puerta_x) in ((8.4, 8.6, (-12.45, -11.3)), (11.4, 11.6, (-13.6, -12.2))):
    muro(t, "x", -15.7, -10.3, y0_, y1_, 0, HE_B, [(puerta_x[0], puerta_x[1], 0, 2.4)], M["yeso"])
    hastial(t, -13, 2.7, y0_, y1_, HE_B, M["yeso"], extra=0.4)
    forro(t, "x", puerta_x[0], puerta_x[1], 0, 2.4, y0_, y1_, M["nogal"], e=0.02)
t.crear()

# Baño
b = Malla("Baño revestimientos", C_MUE)
b.caja(-15.7, 11.6, 0.0, -10.3, 14.75, 0.006, M["pizarra"])
b.caja(-15.7, 11.6, 0.0, -15.68, 14.75, 2.4, M["microcemento"])
b.caja(-10.32, 11.6, 0.0, -10.3, 14.75, 2.4, M["microcemento"])
b.caja(-15.7, 11.6, 0.0, -13.6, 11.62, 2.4, M["microcemento"])
b.caja(-12.2, 11.6, 0.0, -10.3, 11.62, 2.4, M["microcemento"])
b.caja(-15.68, 12.0, 0.75, -15.18, 13.6, 0.85, M["nogal_h"])  # tocador
b.caja(-15.675, 12.1, 1.15, -15.66, 13.5, 2.15, M["espejo"])
b.caja(-15.68, 12.06, 1.11, -15.672, 13.54, 2.19, M["acero"])
b.caja(-11.5, 11.62, 0, -11.49, 13.0, 2.1, M["vidrio"])  # mampara
b.caja(-11.52, 11.62, 2.08, -11.47, 13.0, 2.11, M["acero"])
b.crear(bisel=0.0015)

def tina(nombre, centro, tam, pared, mat, radio):
    me = bpy.data.meshes.new(nombre)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=tam, verts=bm.verts)
    arriba = [f for f in bm.faces if f.normal.z > 0.9]
    bmesh.ops.inset_region(bm, faces=arriba, thickness=pared)
    r = bmesh.ops.extrude_face_region(bm, geom=arriba)
    vs = [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, -tam[2] + pared), verts=vs)
    bmesh.ops.delete(bm, geom=arriba, context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    uv_mundo(me)
    ob = bpy.data.objects.new(nombre, me)
    C_MUE.objects.link(ob)
    md = ob.modifiers.new("Bisel", "BEVEL")
    md.width, md.segments = radio, 6
    ob.location = centro
    return ob

tina("Tina", (-13.0, 13.85, 0.29), (1.75, 0.82, 0.58), 0.07, M["porcelana"], 0.12)
for yy in (12.45, 13.2):
    tina("Lavabo", (-15.42, yy, 0.92), (0.38, 0.38, 0.14), 0.012, M["porcelana"], 0.05)
    grupo("Grifo", [cilindro("Grifo", (0, 0, 0.15), 0.01, 0.3, M["acero"]), mueble_caja("Caño", (-0.01, 0, 0.28), (0.01, 0.14, 0.3), M["acero"])], (-15.66, yy, 0.85), -90)
cilindro("Regadera", (-10.9, 12.3, 2.25), 0.15, 0.012, M["acero"])
cilindro("Brazo regadera", (-10.6, 12.3, 2.3), 0.01, 0.6, M["acero"], eje="X")

# Dormitorio
def cama():
    p = [mueble_caja("Cama zócalo", (-0.95, -0.95, 0), (0.95, 0.95, 0.12), M["acero"]),
         mueble_caja("Cama base", (-1.08, -1.05, 0.12), (1.08, 1.05, 0.32), M["nogal_h"]),
         redonda("Colchón", (0, 0, 0.44), (1.84, 1.96, 0.24), M["lino_blanco"], 0.05),
         redonda("Edredón", (0, 0.2, 0.56), (1.98, 1.66, 0.08), M["lino_blanco"], 0.04, sub=2),
         redonda("Manta pies", (0, 0.66, 0.61), (2.02, 0.42, 0.04), M["lana_oxido"], 0.02, sub=1)]
    for s in (-0.45, 0.45):
        p.append(redonda("Almohada", (s, -0.75, 0.66), (0.72, 0.42, 0.16), M["lino_blanco"], 0.08, sub=2, rot=(math.radians(-25), 0, 0)))
    p.append(redonda("Almohada musgo", (0.25, -0.55, 0.65), (0.5, 0.15, 0.36), M["lana_musgo"], 0.07, sub=2, rot=(math.radians(-20), 0, 0.15)))
    return p

grupo("Cama", cama(), (-14.55, 5.85, 0), -90)
mueble_caja("Cabecero", (-15.7, 4.2, 0), (-15.6, 7.5, 1.25), M["nogal"])
mueble_caja("Alfombra dormitorio", (-15.4, 3.9, 0), (-12.3, 7.8, 0.014), M["alfombra"])
for yy in (4.45, 7.25):
    mueble_caja("Buró", (-15.6, yy - 0.25, 0.42), (-15.15, yy + 0.25, 0.62), M["nogal_h"])
    cilindro("Cable", (-15.3, yy, 2.05), 0.004, 1.9, M["acero"])
    cilindro("Foco", (-15.3, yy, 1.08), 0.07, 0.1, M["brasa"], segs=24)
mueble_caja("Banca pie", (-13.25, 5.1, 0.38), (-12.85, 6.6, 0.44), M["nogal_h"])
for yy in (5.15, 6.5):
    mueble_caja("Pata", (-13.22, yy, 0), (-12.88, yy + 0.04, 0.38), M["acero"])
# consola del pasillo
mueble_caja("Consola", (-15.7, 9.4, 0.78), (-15.35, 10.6, 0.82), M["nogal_h"])
mueble_caja("Consola pata", (-15.68, 9.45, 0), (-15.65, 10.55, 0.78), M["acero"])

# ---------------------------------------------------------------- modelos de Poly Haven
_cache = {}


def asset(nombre, filtro=None):
    """carga un .blend de Poly Haven como colección instanciable (no enlazada a la escena)."""
    clave = (nombre, filtro)
    if clave in _cache:
        return _cache[clave]
    ruta = os.path.join(ASSETS, "models", nombre, nombre + ".blend")
    if not os.path.exists(ruta):   # modelos gratis de BlenderKit (bajar_blenderkit.py)
        ruta = os.path.join(ASSETS, "blenderkit", nombre, nombre + ".blend")
    with bpy.data.libraries.load(ruta, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if (filtro(n) if filtro else True)]
    col = bpy.data.collections.new("asset_" + nombre + ("" if not filtro else "_" + str(len(_cache))))
    objs = [o for o in dst.objects if o is not None]
    for o in objs:
        col.objects.link(o)
        if o.type != "MESH":
            o.hide_render = True
    mallas = [o for o in objs if o.type == "MESH"]
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in mallas for c in o.bound_box]
    col.instance_offset = ((min(p.x for p in pts) + max(p.x for p in pts)) / 2,
                           (min(p.y for p in pts) + max(p.y for p in pts)) / 2, min(p.z for p in pts))
    _cache[clave] = col
    return col


def poner(col, loc, yaw=0, escala=1.0, coll=C_MUE, nombre=None):
    e = bpy.data.objects.new(nombre or col.name, None)
    e.instance_type = "COLLECTION"
    e.instance_collection = col
    e.location, e.rotation_euler, e.scale = loc, (0, 0, math.radians(yaw)), (escala,) * 3
    coll.objects.link(e)
    return e


poner(asset("mid_century_lounge_chair"), (-1.7, 3.95, 0), -45)
# sofá curvo de bouclé y lámpara de arco: modelos gratis de BlenderKit
poner(asset("sofa_curvo"), (0.0, 5.6, 0), -90, 1.2, nombre="Sofá")
manta = redonda("Manta", (-0.25, 6.35, 0.47), (0.55, 0.75, 0.03), M["lana_oxido"], 0.012, sub=1, rot=(0, 0, 0.25))
mullido(manta, 0.02, 0.4)
poner(asset("lampara_arco"), (1.0, 7.2, 0), -90, 1.0, nombre="Lámpara de arco")
for yy in (10.2, 11.4):
    poner(asset("colgante_ratan"), (1.85, yy, 1.62), 0, 0.75, nombre="Colgante ratán")
    barra("Cable", (1.85, yy, 2.25), (1.85, yy, 4.7), 0.004, 0.004, M["acero"])
poner(asset("sillon_william"), (-1.8, 7.35, 0), 200)
poner(asset("modern_arm_chair_01"), (-11.3, 4.3, 0), 120)
poner(asset("Ottoman_01"), (-2.4, 3.3, 0), 30, 0.8)
PACHIRA = asset("pachira_aquatica_01", lambda n: n.endswith("_a"))
poner(asset("potted_plant_02"), (3.35, 0.75, 0.47), 0, 0.8)
poner(asset("calathea_orbifolia_01", lambda n: n == "calathea_orbifolia_01_a"), (-10.9, 7.9, 0), 0, 1.1)
poner(asset("potted_plant_04"), (1.85, 11.6, 0.92), 0)
poner(asset("modern_wooden_cabinet"), (-3.45, 12.2, 0), -90, 0.95)
poner(asset("ceramic_vase_02"), (-1.6, 5.9, 0.36), 0, 0.9)
poner(asset("wooden_bowl_01"), (-1.6, 5.3, 0.36), 0)
poner(asset("wooden_bowl_01"), (1.85, 10.4, 0.92), 0, 1.2)
poner(asset("ceramic_vase_03"), (-15.52, 10.2, 0.82), 0)
poner(asset("ceramic_vase_02"), (-3.45, 11.6, 0.65), 0, 0.8)
for xx in (-2.0, -1.2, -0.4):
    poner(asset("modern_ceiling_lamp_01"), (xx, 12.5, 1.55), 0, 0.9)
    cilindro("Cable", (xx, 12.5, 4.4), 0.004, 4.4, M["acero"])


# ---------------------------------------------------------------- decoración (lo que hace que se vea habitado)
def ceramica(nombre, color, rug=0.35, var=0.12):
    """esmalte cerámico con variación suave de tono."""
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    N_, L_ = m.node_tree.nodes, m.node_tree.links
    b = N_["Principled BSDF"]
    ru = N_.new("ShaderNodeTexNoise"); ru.inputs["Scale"].default_value = 9; ru.inputs["Detail"].default_value = 8
    rp = N_.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].color = tuple(max(c * (1 - var), 0) for c in color) + (1,)
    rp.color_ramp.elements[1].color = tuple(min(c * (1 + var), 1) for c in color) + (1,)
    L_.new(ru.outputs["Fac"], rp.inputs["Fac"]); L_.new(rp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rug
    entrada(b, "Coat Weight").default_value = 0.25 if rug < 0.5 else 0.0
    return m


CER = {"arena": ceramica("Cerámica arena", (0.55, 0.47, 0.36), 0.42), "carbon": ceramica("Cerámica carbón", (0.04, 0.04, 0.038), 0.6, 0.3),
       "salvia": ceramica("Cerámica salvia", (0.36, 0.40, 0.31), 0.3), "hueso": ceramica("Cerámica hueso", (0.78, 0.74, 0.66), 0.28, 0.06),
       "oxido": ceramica("Cerámica óxido", (0.42, 0.17, 0.08), 0.5)}
TAPAS = [solido(f"Tapa libro {i}", c, 0.75) for i, c in enumerate([(0.45, 0.4, 0.32), (0.12, 0.13, 0.12), (0.62, 0.58, 0.5),
                                                                     (0.3, 0.12, 0.07), (0.22, 0.26, 0.2), (0.7, 0.68, 0.62)])]
PAPEL = solido("Papel", (0.78, 0.75, 0.68), 0.85)

PERFILES = {
    "jarron": [(0.0, 0.0), (0.07, 0.0), (0.11, 0.06), (0.125, 0.15), (0.1, 0.26), (0.055, 0.33), (0.05, 0.38), (0.058, 0.4), (0.05, 0.4), (0.043, 0.36), (0.0, 0.36)],
    "botella": [(0.0, 0.0), (0.06, 0.0), (0.075, 0.05), (0.075, 0.2), (0.04, 0.27), (0.018, 0.33), (0.022, 0.36), (0.0, 0.36)],
    "cuenco": [(0.0, 0.0), (0.05, 0.0), (0.12, 0.04), (0.16, 0.09), (0.152, 0.09), (0.11, 0.045), (0.0, 0.02)],
    "frasco": [(0.0, 0.0), (0.06, 0.0), (0.065, 0.01), (0.065, 0.16), (0.055, 0.17), (0.0, 0.17)],
    "plato": [(0.0, 0.0), (0.09, 0.0), (0.13, 0.018), (0.125, 0.02), (0.0, 0.008)],
    "tarro": [(0.0, 0.0), (0.08, 0.0), (0.095, 0.03), (0.1, 0.14), (0.085, 0.2), (0.06, 0.22), (0.0, 0.22)],
}


def pieza(tipo, loc, cer, esc=1.0):
    ob = torno(tipo.capitalize(), [(r * esc, z * esc) for r, z in PERFILES[tipo]], CER[cer], loc)
    return ob


def libros(loc, n, yaw=0, apilados=True):
    """pila de libros (o fila de pie) con tamaños y tapas distintas."""
    partes, z, y = [], 0.0, 0.0
    for i in range(n):
        an, la, gr = random.uniform(0.15, 0.2), random.uniform(0.21, 0.27), random.uniform(0.018, 0.04)
        m = random.choice(TAPAS)
        if apilados:
            o = redonda("Libro", (random.uniform(-0.012, 0.012), random.uniform(-0.012, 0.012), z + gr / 2), (la, an, gr), m, 0.003, segs=2,
                        rot=(0, 0, math.radians(random.uniform(-6, 6))))
            partes.append(o)
            partes.append(redonda("Hojas", (o.location.x + 0.004, o.location.y, z + gr / 2), (la - 0.012, an - 0.006, gr - 0.006), PAPEL, 0.001, segs=1, rot=o.rotation_euler))
            z += gr
        else:
            partes.append(redonda("Libro", (0, y + gr / 2, la / 2), (an, gr, la), m, 0.003, segs=2))
            y += gr + 0.002
    return grupo("Libros", partes, loc, yaw)


RAMAS_JARRON = {}


def ramas(loc, esc=1.0, yaw=0, v="a"):
    if v not in RAMAS_JARRON:
        col = asset("dry_branches_medium_01", lambda n, v=v: n == f"dry_branches_medium_01_{v}")
        pts = [o.matrix_world @ Vector(b_) for o in col.objects for b_ in o.bound_box]
        col.instance_offset = (col.instance_offset.x, min(p_.y for p_ in pts), (min(p_.z for p_ in pts) + max(p_.z for p_ in pts)) / 2)
        RAMAS_JARRON[v] = col
    e = poner(RAMAS_JARRON[v], loc, 0, esc)
    e.rotation_euler = (math.radians(80), 0, math.radians(yaw))
    return e


# texturas de cuadros: abstractos en tonos de tierra pintados por código (no con IA)
def cuadro_img(nombre, w, h, paleta, semilla):
    rng = np.random.default_rng(semilla)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    yy, xx = yy / h, xx / w
    def ruido(esc):
        f = np.zeros((h, w))
        for k in range(5):
            fx, fy, ph = rng.uniform(1, 3) * esc * (k + 1), rng.uniform(1, 3) * esc * (k + 1), rng.uniform(0, 6.28)
            f += np.sin(xx * fx * 6.28 + ph) * np.sin(yy * fy * 6.28 + ph * 1.3) / (k + 1)
        return f
    img_ = np.ones((h, w, 3)) * np.array(paleta[0])
    # dos o tres campos rectangulares con bordes deshilachados (pintura a capas)
    y0 = 0.1
    for k, col in enumerate(paleta[1:]):
        alto = rng.uniform(0.22, 0.38)
        borde = 0.02 + 0.015 * ruido(3)
        dx = np.minimum(xx - 0.1, 0.9 - xx); dy = np.minimum(yy - y0, y0 + alto - yy)
        m_ = np.clip(np.minimum(dx, dy) / borde + 0.5, 0, 1)[..., None]
        trazo = 1 + 0.06 * ruido(12)[..., None] + 0.04 * np.sin(xx * 300 + ruido(2) * 5)[..., None]
        img_ = img_ * (1 - m_) + np.array(col) * trazo * m_
        y0 += alto + rng.uniform(0.04, 0.08)
        if y0 > 0.8:
            break
    lienzo = 0.025 * np.sin(xx * w * 1.6)[..., None] * np.sin(yy * h * 1.6)[..., None] + rng.normal(0, 0.012, (h, w, 1))
    img_ = np.clip(img_ + lienzo, 0, 1)
    im = bpy.data.images.new(nombre, w, h)
    rgba = np.concatenate([img_ ** 2.2, np.ones((h, w, 1))], 2)[::-1].astype(np.float32)
    im.pixels.foreach_set(rgba.ravel())
    im.pack()
    return im


def cuadro(nombre, loc, w, h, yaw, paleta, semilla):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    N_, L_ = m.node_tree.nodes, m.node_tree.links
    t = N_.new("ShaderNodeTexImage"); t.image = cuadro_img(nombre, 640, int(640 * h / w), paleta, semilla)
    L_.new(t.outputs["Color"], N_["Principled BSDF"].inputs["Base Color"])
    N_["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    ma = Malla(nombre, C_MUE)
    ma.caja(-w / 2, -0.02, -h / 2, w / 2, 0.0, h / 2, M["roble"], caras={"sur": m})
    ob = ma.crear(bisel=0.003)
    # UV del lienzo: proyectar la cara frontal completa a 0..1
    uv = ob.data.uv_layers.active.data
    for pl in ob.data.polygons:
        if pl.material_index == ob.data.materials.find(nombre):
            for li in pl.loop_indices:
                co = ob.data.vertices[ob.data.loops[li].vertex_index].co
                uv[li].uv = (co.x / w + 0.5, co.z / h + 0.5)
    ob.location, ob.rotation_euler = loc, (0, 0, math.radians(yaw))
    return ob


def cortina(nombre, x, y0, y1, z0, z1, plis=0.11, prof=0.06):
    """cortina de lino translúcida con pliegues (en un muro que corre en Y)."""
    me = bpy.data.meshes.new(nombre)
    ny, nz = max(8, int((y1 - y0) / 0.02)), 24
    vs = []
    for j in range(nz + 1):
        z = z0 + (z1 - z0) * j / nz
        for i in range(ny + 1):
            y = y0 + (y1 - y0) * i / ny
            dx = prof * math.sin(2 * math.pi * (y - y0) / plis) * (0.8 + 0.2 * noise.noise(Vector((y * 3, z * 0.5, 0))))
            vs.append((x + dx, y, z))
    fs = [(j * (ny + 1) + i, j * (ny + 1) + i + 1, (j + 1) * (ny + 1) + i + 1, (j + 1) * (ny + 1) + i) for j in range(nz) for i in range(ny)]
    me.from_pydata(vs, [], fs)
    me.materials.append(M["velo"])
    for pl in me.polygons:
        pl.use_smooth = True
    uv_mundo(me)
    ob = bpy.data.objects.new(nombre, me)
    C_MUE.objects.link(ob)
    return ob


velo = bpy.data.materials.new("Lino translúcido")
velo.use_nodes = True
Nv, Lv = velo.node_tree.nodes, velo.node_tree.links
bv = Nv["Principled BSDF"]
bv.inputs["Base Color"].default_value = (0.86, 0.84, 0.78, 1)
bv.inputs["Roughness"].default_value = 0.9
entrada(bv, "Sheen Weight").default_value = 0.4
tl = Nv.new("ShaderNodeBsdfTranslucent"); tl.inputs["Color"].default_value = (0.9, 0.87, 0.8, 1)
tr_ = Nv.new("ShaderNodeBsdfTransparent")
m1 = Nv.new("ShaderNodeMixShader"); m1.inputs[0].default_value = 0.45
Lv.new(bv.outputs[0], m1.inputs[1]); Lv.new(tl.outputs[0], m1.inputs[2])
m2 = Nv.new("ShaderNodeMixShader"); m2.inputs[0].default_value = 0.35
Lv.new(m1.outputs[0], m2.inputs[1]); Lv.new(tr_.outputs[0], m2.inputs[2])
Lv.new(m2.outputs[0], Nv["Material Output"].inputs["Surface"])
M["velo"] = velo

import numpy as np
TIERRA = [(0.83, 0.79, 0.71), (0.55, 0.3, 0.17), (0.25, 0.22, 0.19)]
NIEBLA_P = [(0.8, 0.79, 0.75), (0.36, 0.39, 0.34), (0.14, 0.14, 0.13), (0.62, 0.56, 0.46)]

for (px_, py_, yaw_, e_) in ((3.2, 3.3, 0, 1.0), (-3.2, 13.25, 140, 0.9)):
    torno("Maceta", [(0.0, 0.0), (0.17, 0.0), (0.2, 0.05), (0.21, 0.4), (0.19, 0.42), (0.17, 0.4), (0.0, 0.38)], CER["carbon"], (px_, py_, 0))
    poner(PACHIRA, (px_, py_, 0.36), yaw_, e_)

# recibidor: cojín en la banca, cesto, ganchos con manta, consola con ramas
redonda("Cojín banca", (3.47, 1.45, 0.5), (0.4, 1.4, 0.06), M["lino"], 0.025, sub=1)
poner(asset("wicker_basket_01"), (3.45, 1.85, 0.0), 10, 0.85)
for yy in (0.95, 1.35, 1.75):
    barra("Gancho", (3.7, yy, 1.72), (3.62, yy, 1.75), 0.008, 0.008, M["roble"])
redonda("Manta colgada", (3.63, 1.35, 1.35), (0.06, 0.34, 0.75), M["lana_musgo"], 0.025, sub=2, rot=(0, math.radians(4), 0))
pieza("jarron", (3.45, 0.95, 0.5), "carbon", 0.9)

# sala: libros, cuencos, mesa auxiliar, cortinas, cuadro y plantas
libros((-1.85, 5.35, 0.36), 3, 15)
pieza("cuenco", (-1.45, 5.95, 0.36), "hueso", 0.9)
mesa_aux = [cilindro("Mesa auxiliar", (0, 0, 0.5), 0.24, 0.03, M["nogal_h"]), cilindro("Pie auxiliar", (0, 0, 0.25), 0.04, 0.5, M["nogal"]),
            cilindro("Base auxiliar", (0, 0, 0.01), 0.17, 0.02, M["nogal"])]
grupo("Mesa auxiliar", mesa_aux, (-2.5, 4.55, 0))
libros((-2.5, 4.55, 0.515), 2, -20)
pieza("botella", (-2.42, 4.45, 0.58), "salvia", 0.7)
for (y0_, y1_) in ((3.62, 4.15), (7.45, 7.98)):
    cortina("Cortina sala", 3.62, y0_, y1_, 0.01, 2.95)
barra("Riel cortina", (3.64, 3.6, 2.97), (3.64, 8.0, 2.97), 0.01, 0.01, M["acero"])
cuadro("Cuadro sala", (-3.68, 4.3, 1.65), 0.55, 0.75, 90, TIERRA, 3)
poner(asset("potted_plant_01"), (-3.25, 8.62, 0), 30, 1.0)
pieza("tarro", (-3.5, 4.75, 0.22), "oxido", 1.1)
ramas((-3.5, 4.75, 0.42), 0.55, 60, "b")

# cocina: tabla con pan, frutero con manzanas, frascos, tarro con cucharas, jarrón con ramas
poner(asset("wooden_cutting_board"), (1.8, 10.95, 0.92), 80, 0.9)
poner(asset("croissant"), (1.78, 11.0, 0.945), 30, 1.0)
for k in range(5):
    poner(asset("food_apple_01"), (1.85 + 0.06 * math.cos(k * 1.3), 10.4 + 0.06 * math.sin(k * 1.3), 0.95 + 0.03 * (k % 2)), k * 70, 0.85)
for k, (yy, c) in enumerate(((12.55, "hueso"), (12.72, "hueso"), (12.9, "arena"))):
    pieza("frasco", (3.45, yy, 0.92), c, 1.0 - 0.15 * k)
pieza("tarro", (3.45, 9.25, 0.92), "carbon", 0.8)
for k in range(4):
    a = k * 1.6
    barra("Cuchara", (3.45 + 0.02 * math.cos(a), 9.25 + 0.02 * math.sin(a), 0.95), (3.45 + 0.07 * math.cos(a), 9.25 + 0.07 * math.sin(a), 1.25), 0.006, 0.008, M["roble"])
pieza("jarron", (1.9, 9.75, 0.92), "arena", 1.1)
ramas((1.9, 9.75, 1.3), 0.7, 20)
pieza("plato", (3.42, 10.0, 0.92), "salvia", 1.0)

# comedor: camino de lino, jarrones con ramas, cuencos y cuadro
mueble_caja("Camino de mesa", (-2.45, 12.33, 0.76), (0.05, 12.67, 0.764), M["lino_blanco"], bisel=0.001)
pieza("jarron", (-1.55, 12.5, 0.764), "carbon", 1.0)
ramas((-1.55, 12.5, 1.1), 0.8, 0)
pieza("botella", (-0.9, 12.48, 0.764), "salvia", 0.8)
for xx in (-2.1, -0.3):
    pieza("plato", (xx, 12.2, 0.764), "hueso", 1.0)
    pieza("plato", (xx, 12.8, 0.764), "hueso", 1.0)
cuadro("Cuadro comedor", (-3.68, 12.2, 1.75), 1.2, 0.9, 90, NIEBLA_P, 7)
pieza("cuenco", (-3.45, 12.75, 0.65), "oxido", 0.8)

# dormitorio: libros en los burós, manta, cuadro sobre la cabecera, cortinas
libros((-15.4, 4.45, 0.62), 3, 10)
pieza("botella", (-15.4, 7.3, 0.62), "hueso", 0.6)
libros((-15.42, 7.15, 0.62), 2, -15)
cuadro("Cuadro dormitorio", (-15.68, 5.85, 1.85), 1.3, 0.7, 90, TIERRA, 11)
for (y0_, y1_) in ((4.12, 4.6), (7.0, 7.48)):
    cortina("Cortina dormitorio", -10.38, y0_, y1_, 0.01, 2.75)
poner(asset("anthurium_botany_01", lambda n: n == "anthurium_botany_01_a"), (-15.3, 3.65, 0), 0, 1.0)

# baño: toallas, frascos, planta
redonda("Toalla tina", (-13.85, 13.45, 0.6), (0.34, 0.08, 0.5), M["toalla"], 0.03, sub=1)
redonda("Toallas dobladas", (-15.4, 13.7, 0.86), (0.3, 0.26, 0.1), M["toalla"], 0.03, sub=1)
pieza("botella", (-15.5, 12.8, 0.85), "carbon", 0.55)
pieza("frasco", (-15.5, 12.95, 0.85), "hueso", 0.6)
poner(asset("potted_plant_04"), (-11.0, 14.3, 0), 40, 1.3)

# ---------------------------------------------------------------- recorrido de cámara
# nodos: (x, y, yaw, pitch, nombre_capitulo | None, espera, z_abs | None, exposición, día)
NODOS = [
    (5.0, -14.0, 106, 4, "Llegada", 0, None, 0.0, 1),
    (2.4, -9.0, 98, 1, None, 0, None, 0.0, 1),
    (0.25, -4.7, 90, 3, "Porche", 0, None, 0.0, 1),
    (0.25, -3.5, 90, 2, None, 4.0, None, 0.4, 1),
    (0.25, -1.0, 90, 0, None, 0, None, 1.2, 1),
    (0.3, 1.2, 96, -2, "Recibidor", 0, None, 1.3, 1),
    (1.8, 3.6, 95, 0, None, 0, None, 1.3, 1),
    (1.9, 8.3, 140, 0, None, 0, None, 1.3, 1),
    (-1.4, 8.6, -50, -4, "Sala", 0, None, 1.3, 1),
    (-1.6, 10.4, -4, -3, "Cocina y comedor", 0, None, 1.2, 1),
    (-2.2, 9.8, 140, 0, None, 0, None, 1.2, 1),
    (-3.0, 10.0, 180, 0, None, 0, None, 1.1, 1),
    (-5.0, 10.0, 180, 0, "Galería", 0, None, 1.0, 1),
    (-9.4, 10.0, 180, 0, None, 0, None, 1.2, 1),
    (-11.9, 10.2, 122, -2, None, 0, None, 1.3, 1),
    (-12.9, 10.85, 100, -4, None, 0, None, 1.3, 1),
    (-12.9, 12.0, 128, -12, "Baño", 0, None, 1.1, 1),
    (-12.95, 11.95, 200, -4, None, 0, None, 1.3, 1),
    (-12.9, 11.0, 262, -2, None, 0, None, 1.3, 1),
    (-11.9, 9.6, 270, -2, None, 0, None, 1.3, 1),
    (-11.87, 8.5, 262, -4, None, 0, None, 1.3, 1),
    (-11.8, 7.3, 212, -8, "Dormitorio", 0, None, 1.3, 1),
    (-11.7, 4.7, 262, -2, None, 2.0, None, 1.3, 1),
    (-11.7, 3.05, 270, 0, None, 0, None, 0.8, 1),
    (-11.6, 1.0, 318, -7, "Terraza", 0, None, 0.3, 1),
    (-14.0, -3.2, 62, -3, None, 0, 2.3, 0.6, 0.45),
    (-19.5, -10.5, 48, -4, "Anochecer", 0, 3.8, 1.4, 0.0),
]
FPM = 4.6       # cuadros por metro
GRADO = 0.035   # metros equivalentes por grado de giro


def suelo_z(x, y):
    if -4 <= x <= 4 and 0 <= y <= 14: return 0.0
    if -10 <= x <= -4 and 9 <= y <= 11: return 0.0
    if -16 <= x <= -10 and 3 <= y <= 15: return 0.0
    if -16.6 <= x <= -9.4 and -0.6 <= y <= 3: return 0.0
    if -1.9 <= x <= 1.9:
        if -1.7 <= y <= 0: return 0.0
        if -2.05 <= y < -1.7: return -0.15
        if -2.4 <= y < -2.05: return -0.30
    return terreno(x, y)


def dist_casa(x, y):
    rects = [(-4, 0, 4, 14), (-10, 9, -4, 11), (-16, 3, -10, 15), (-16.6, -0.6, -9.4, 3), (-1.9, -2.4, 1.9, 0)]
    d = 1e9
    for (a, b, c, e) in rects:
        dx = max(a - x, 0, x - c); dy = max(b - y, 0, y - e)
        d = min(d, math.hypot(dx, dy))
    return d


def terreno(x, y):
    d = dist_casa(x, y)
    k = min(max((d - 3) / 12, 0), 1)
    k = k * k * (3 - 2 * k)
    return -0.45 + k * (0.9 * noise.noise(Vector((x * 0.045, y * 0.045, 0.3))) + 0.25 * noise.noise(Vector((x * 0.2, y * 0.2, 1.7))))


def catmull(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)


def recorrido():
    n = len(NODOS)
    costo = [0.0]
    for i in range(1, n):
        a, b = NODOS[i - 1], NODOS[i]
        dz = abs((b[6] or 1.65) - (a[6] or 1.65))
        d = math.hypot(b[0] - a[0], b[1] - a[1], dz) + abs(b[2] - a[2]) * GRADO + abs(b[3] - a[3]) * GRADO * 0.5 + b[5]
        costo.append(costo[-1] + d)
    anclas = [i for i, nd in enumerate(NODOS) if nd[4]]
    cuadros = []  # (u)
    caps = []
    for k in range(len(anclas) - 1):
        i, j = anclas[k], anclas[k + 1]
        nf = max(30, round((costo[j] - costo[i]) * FPM))
        caps.append((NODOS[i][4], len(cuadros)))
        for f in range(nf):
            t = f / nf
            s = t - 0.55 * math.sin(2 * math.pi * t) / (2 * math.pi)
            cuadros.append(costo[i] + s * (costo[j] - costo[i]))
    caps.append((NODOS[anclas[-1]][4], len(cuadros)))
    cuadros.append(costo[-1])
    # evaluar cada canal con Catmull-Rom sobre el parámetro de costo
    canales = [[nd[0] for nd in NODOS], [nd[1] for nd in NODOS], [nd[2] for nd in NODOS], [nd[3] for nd in NODOS],
               [nd[7] for nd in NODOS], [nd[8] for nd in NODOS],
               [(nd[6] if nd[6] is not None else -99) for nd in NODOS]]
    estados = []
    for u in cuadros:
        j = max(0, min(n - 2, next((i for i in range(n - 1) if costo[i + 1] >= u), n - 2)))
        t = (u - costo[j]) / max(costo[j + 1] - costo[j], 1e-6)
        idx = [max(j - 1, 0), j, j + 1, min(j + 2, n - 1)]
        val = [catmull(*[c[i] for i in idx], t) for c in canales[:6]]
        za, zb = canales[6][j], canales[6][j + 1]
        zabs = None
        if za > -99 or zb > -99:
            zabs = (za if za > -99 else None, zb if zb > -99 else None, t)
        estados.append({"u": u, "seg": j, "t": t, "x": val[0], "y": val[1], "yaw": val[2], "pitch": val[3], "ev": val[4], "dia": min(max(val[5], 0), 1), "zabs": zabs})
    # altura de ojos: suelo + 1.65, suavizada
    zs = [suelo_z(e["x"], e["y"]) + 1.55 for e in estados]
    zsuave = []
    for i in range(len(zs)):
        ventana_ = zs[max(0, i - 5): i + 6]
        zsuave.append(sum(ventana_) / len(ventana_))
    for i, e in enumerate(estados):
        z = zsuave[i]
        if e["zabs"]:
            za, zb, t = e["zabs"]
            za = za if za is not None else z
            zb = zb if zb is not None else z
            s = t * t * (3 - 2 * t)
            z = za + (zb - za) * s
        e["z"] = z
        del e["zabs"]
    return estados, caps


ESTADOS, CAPS = recorrido()
NF = len(ESTADOS)
print("CUADROS", NF, CAPS)

# ---------------------------------------------------------------- bosque
def distancia_camino(x, y, margen):
    for e in ESTADOS[::2]:
        if (e["x"] - x) ** 2 + (e["y"] - y) ** 2 < margen * margen:
            return True
    return False


VISUALES = [((5.0, -14.0), p) for p in [(4, 0), (0, 0), (-4, 0), (-10, 3), (-16, 3), (-13, 9), (4, 14)]] + \
           [((0.5, 8.5), p) for p in [(-3, 24), (0, 26), (3, 24)]] + [((-13, 12.5), p) for p in [(-15, 24), (-11, 24)]] + \
           [((-12, 7), p) for p in [(-15, -6), (-11, -6)]] + \
           [((-19.5, -10.5), p) for p in [(-16, 3), (-10, 3), (-4, 0), (4, 0), (-13, 15), (0, 14)]] + \
           [((-11.6, 1.0), p) for p in [(-4, -3), (0, -6)]]


# corredores de sol: sin árboles entre el sol y los hastiales de vidrio del norte y las ventanas del este
SOL_H = (math.cos(SOL_AZ), math.sin(SOL_AZ))
CORREDORES = [((px_, py_), (px_ + SOL_H[0] * 45, py_ + SOL_H[1] * 45)) for (px_, py_) in
             [(-3, 14), (0, 14), (3, 14), (4, 10.5), (4, 12.3), (3.7, 4.5), (3.7, 6), (3.7, 7.5), (-15, 15), (-12.5, 15), (-10.5, 15), (-10, 6)]]


def bloquea_visual(x, y, margen, lineas=None):
    for (a, b) in (lineas or VISUALES):
        ax, ay = a; bx, by = b
        dx, dy = bx - ax, by - ay
        t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        if math.hypot(ax + t * dx - x, ay + t * dy - y) < margen:
            return True
    return False


suelo = Malla("Suelo del bosque", C_BOS)
R, PASO = 110, 1.0
n = int(2 * R / PASO)
verts = []
for j in range(n + 1):
    for i in range(n + 1):
        x, y = -R + i * PASO - 6, -R + j * PASO + 2
        verts.append((x, y, terreno(x, y) - 0.005))
faces = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
me = bpy.data.meshes.new("Suelo")
me.from_pydata(verts, [], faces)
mat_suelo = bpy.data.materials.new("Suelo bosque")
mat_suelo.use_nodes = True
Nn, Ll = mat_suelo.node_tree.nodes, mat_suelo.node_tree.links
a1 = pbr("tmp1", "forrest_ground_01", 2.0, hsv=(0.5, 1.0, 0.85), rugosidad=(0.55, 1.0), normal=1.4)
a2 = pbr("tmp2", "forest_leaves_04", 1.5, hsv=(0.5, 0.85, 0.75), rugosidad=(0.5, 0.95), normal=1.4)
# combinar dos materiales en uno: copiar los árboles de nodos con un grupo sencillo
for nombre_, src in (("A", a1), ("B", a2)):
    gtree = bpy.data.node_groups.new("Suelo" + nombre_, "ShaderNodeTree")
    out = gtree.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    nodos = {}
    for nd in src.node_tree.nodes:
        if nd.bl_idname == "ShaderNodeOutputMaterial":
            continue
        c = gtree.nodes.new(nd.bl_idname)
        for attr in ("operation", "image", "data_type"):
            if hasattr(nd, attr):
                setattr(c, attr, getattr(nd, attr))
        for k_, inp in enumerate(nd.inputs):
            if hasattr(inp, "default_value") and not inp.is_linked:
                try:
                    c.inputs[k_].default_value = inp.default_value
                except Exception:
                    pass
        nodos[nd.name] = c
    for lk in src.node_tree.links:
        if lk.to_node.bl_idname == "ShaderNodeOutputMaterial":
            go = gtree.nodes.new("NodeGroupOutput")
            gtree.links.new(nodos[lk.from_node.name].outputs[lk.from_socket.identifier], go.inputs[0])
            continue
        gtree.links.new(nodos[lk.from_node.name].outputs[lk.from_socket.identifier], nodos[lk.to_node.name].inputs[lk.to_socket.identifier])
    gn = Nn.new("ShaderNodeGroup"); gn.node_tree = gtree; gn.name = nombre_
Nn.remove(Nn["Principled BSDF"])
ruido = Nn.new("ShaderNodeTexNoise"); ruido.inputs["Scale"].default_value = 0.08; ruido.inputs["Detail"].default_value = 6
rp = Nn.new("ShaderNodeMapRange"); rp.inputs["From Min"].default_value = 0.42; rp.inputs["From Max"].default_value = 0.58
mx = Nn.new("ShaderNodeMixShader")
Ll.new(ruido.outputs["Fac"], rp.inputs["Value"]); Ll.new(rp.outputs["Result"], mx.inputs[0])
Ll.new(Nn["A"].outputs[0], mx.inputs[1]); Ll.new(Nn["B"].outputs[0], mx.inputs[2])
Ll.new(mx.outputs[0], Nn["Material Output"].inputs["Surface"])
bpy.data.materials.remove(a1); bpy.data.materials.remove(a2)
me.materials.append(mat_suelo)
uv_mundo(me)
for p in me.polygons:
    p.use_smooth = True
ob_suelo = bpy.data.objects.new("Suelo del bosque", me)
C_BOS.objects.link(ob_suelo)

# piedras del sendero siguiendo el recorrido exterior
k_fin = next(i for i, e in enumerate(ESTADOS) if e["y"] > -2.6)
acum, prev = 0, None
for e in ESTADOS[:k_fin]:
    if prev:
        acum += math.hypot(e["x"] - prev[0], e["y"] - prev[1])
    prev = (e["x"], e["y"])
    if acum >= 0.82:
        acum = 0
        ang = math.radians(e["yaw"])
        z = terreno(e["x"], e["y"])
        pz = Malla("Losa sendero", C_BOS)
        a_, b_ = random.uniform(0.26, 0.36), random.uniform(0.45, 0.6)
        pz.caja(-a_, -b_, -0.1, a_, b_, random.uniform(0.02, 0.05), M["losa"])
        ob = pz.crear(bisel=0.035)
        ob.location = (e["x"] + random.uniform(-0.05, 0.05), e["y"], z)
        ob.rotation_euler = (0, 0, ang + random.uniform(-0.06, 0.06))

ARBOLES = [asset("fir_tree_01", lambda n, v=v: n == f"fir_tree_01_{v}_LOD1") for v in "abc"] + \
          [asset("pine_tree_01", lambda n, v=v: n == f"pine_tree_01_{v}_LOD2") for v in "ab"]
ARBOLES_LEJOS = [asset("fir_tree_01", lambda n, v=v: n == f"fir_tree_01_{v}_LOD2") for v in "abc"]
ARBOLITOS = [asset("fir_sapling_medium", lambda n, v=v: n == f"fir_sapling_medium_{v}_LOD1") for v in "abc"]
HELECHOS = [asset("fern_02", lambda n, v=v: n == f"fern_02_{v}") for v in "abcd"]
ROCAS = [asset("rock_moss_set_01", lambda n, v=v: n == f"rock_moss_set_01_rock0{v}") for v in "123456"]
ARBUSTOS = [asset("shrub_02", lambda n, v=v: n == f"shrub_02_{v}_LOD1") for v in "abcd"]
TOCON = asset("tree_stump_01")

puestos = []


def libre(x, y, sep):
    return all((x - a) ** 2 + (y - b) ** 2 >= (sep + s) ** 2 for a, b, s in puestos)


intentos = 0
arboles = 0
while arboles < 520 and intentos < 40000:
    intentos += 1
    r = 6 + (random.random() ** 0.8) * 85
    a = random.uniform(0, 2 * math.pi)
    x, y = -6 + r * math.cos(a), 4 + r * math.sin(a)
    if dist_casa(x, y) < 4.5 or distancia_camino(x, y, 2.6) or bloquea_visual(x, y, 2.2) or bloquea_visual(x, y, 5.0, CORREDORES):
        continue
    if not libre(x, y, 1.6):
        continue
    puestos.append((x, y, 1.6))
    lejos = math.hypot(x + 6, y - 4) > 35
    col = random.choice(ARBOLES_LEJOS if lejos else ARBOLES)
    ob_a = poner(col, (x, y, terreno(x, y) - 0.15), random.uniform(0, 360), random.uniform(0.75, 1.45), C_BOS)
    ob_a.rotation_euler.x, ob_a.rotation_euler.y = random.gauss(0, 0.03), random.gauss(0, 0.03)
    arboles += 1
print("ARBOLES", arboles)


def esparcir(cols, cantidad, rmin, rmax, sep_casa, sep_cam, esc, zoff=0.0, sep=0.0, mancha=None):
    hechos = 0
    for _ in range(cantidad * 40):
        if hechos >= cantidad:
            break
        r = rmin + random.random() * (rmax - rmin)
        a = random.uniform(0, 2 * math.pi)
        x, y = -6 + r * math.cos(a), 4 + r * math.sin(a)
        if dist_casa(x, y) < sep_casa or distancia_camino(x, y, sep_cam) or (esc[1] > 0.6 and cols is not HELECHOS and bloquea_visual(x, y, 2.6)) or \
                ((cols is ARBOLITOS or cols is globals().get("PINOS_JOVENES")) and bloquea_visual(x, y, 4.0, CORREDORES)):
            continue
        if mancha and noise.noise(Vector((x * mancha[0], y * mancha[0], mancha[2]))) < mancha[1] + random.uniform(-0.12, 0.12):
            continue
        if sep and not libre(x, y, sep):
            continue
        if sep:
            puestos.append((x, y, sep))
        poner(random.choice(cols), (x, y, terreno(x, y) + zoff), random.uniform(0, 360), random.uniform(*esc), C_BOS)
        hechos += 1


esparcir(ROCAS, 26, 8, 45, 3.0, 2.5, (0.35, 0.9), -0.25, sep=1.2)
esparcir([TOCON], 10, 7, 40, 3.0, 2.0, (0.8, 1.2), -0.05, sep=0.8)
esparcir(ARBOLITOS, 90, 5, 60, 2.2, 1.8, (0.6, 1.1), 0, sep=0.9)
esparcir(ARBUSTOS, 80, 3, 40, 0.8, 1.0, (0.6, 1.0))
esparcir(HELECHOS, 4200, 1.0, 55, 0.35, 0.7, (0.9, 1.8), mancha=(0.09, -0.05, 3.1))
var = lambda base, vs, sufijo="": [asset(base, lambda n, v=v: n == f"{base}_{v}{sufijo}") for v in vs]
PASTO = var("grass_medium_01", ["large_a", "large_b", "mid_a", "mid_b", "mid_c"], "_LOD1") + var("grass_medium_02", "abcde")
PINITOS = var("fir_sapling", "abc")
PINOS_JOVENES = var("pine_sapling_medium", "abc", "_LOD1")
ORTIGAS = var("nettle_plant", ["medium_a", "medium_b", "small_a", "tall_a"], "_LOD1")
RAMAS_SUELO = var("dry_branches_medium_01", "abc")
ROCAS2 = var("rock_moss_set_02", ["rock07", "rock08", "rock09", "rock10", "rock11", "rock12", "rock13"])
esparcir(PASTO, 2600, 1.0, 45, 0.3, 0.55, (1.8, 3.0), -0.02, mancha=(0.07, 0.0, 1.9))
# alfombra de pasto cerca de la casa y del camino de llegada: el suelo no se ve pelado
esparcir(PASTO, 16000, 1.0, 30, 0.3, 0.45, (2.4, 4.2), -0.02, mancha=(0.12, -0.25, 7.3))
esparcir(ORTIGAS, 420, 2.0, 40, 0.8, 1.0, (2.5, 4.0), mancha=(0.1, 0.15, 4.4))
esparcir(PINITOS, 140, 3.0, 50, 1.5, 1.2, (0.7, 1.4), sep=0.6)
esparcir(PINOS_JOVENES, 40, 8.0, 60, 6.0, 3.0, (0.5, 0.9), sep=1.5)
esparcir(RAMAS_SUELO, 160, 2.0, 40, 1.0, 0.9, (0.8, 1.4), -0.03)
esparcir(ROCAS2, 70, 4.0, 45, 2.0, 1.5, (0.6, 1.4), -0.08, sep=0.7)
esparcir([asset("dead_tree_trunk")], 9, 8, 40, 3.5, 2.5, (0.8, 1.1), -0.05, sep=2.5)
esparcir([asset("boulder_01", lambda n: n == "boulder_01_LOD1")], 7, 9, 45, 4.0, 3.0, (0.5, 0.9), -0.35, sep=2.5)
esparcir([asset("tree_stump_02")], 8, 6, 40, 3.0, 2.0, (0.8, 1.2), -0.05, sep=0.8)
# raíces al pie de los árboles cercanos
RAICES = var("pine_roots", "ab")
for (x, y, s_) in puestos[:160]:
    if 6 < dist_casa(x, y) < 30 and s_ == 1.6 and random.random() < 0.45:
        poner(random.choice(RAICES), (x, y, terreno(x, y) - 0.05), random.uniform(0, 360), random.uniform(0.8, 1.2), C_BOS)

# ---------------------------------------------------------------- luz, mundo y niebla
w = bpy.data.worlds.new("Bosque con niebla")
sc.world = w
w.use_nodes = True
Nw, Lw = w.node_tree.nodes, w.node_tree.links
env = Nw.new("ShaderNodeTexEnvironment")
env.image = img(os.path.join(ASSETS, "hdri", "kloofendal_misty_morning_puresky.hdr"))
# sol de mañana: entra bajo desde el noreste por los hastiales de vidrio y atraviesa la neblina
hacia_sol = Vector((math.cos(SOL_EL) * math.cos(SOL_AZ), math.cos(SOL_EL) * math.sin(SOL_AZ), math.sin(SOL_EL)))
# girar el HDRI para que su sol coincida con la lámpara de sol
import numpy as np
W_, H_ = env.image.size
px = np.empty(W_ * H_ * 4, dtype=np.float32)
env.image.pixels.foreach_get(px)
k_max = int(px.reshape(-1, 4)[:, :3].sum(1).argmax())
az_hdri = -2 * math.pi * (k_max % W_) / W_   # acimut del sol en el HDRI (u = 1 - az / 2π)
mpw, tcw = Nw.new("ShaderNodeMapping"), Nw.new("ShaderNodeTexCoord")
mpw.inputs["Rotation"].default_value = (0, 0, az_hdri - SOL_AZ)
Lw.new(tcw.outputs["Generated"], mpw.inputs["Vector"]); Lw.new(mpw.outputs["Vector"], env.inputs["Vector"])
Lw.new(env.outputs["Color"], Nw["Background"].inputs["Color"])
fondo = Nw["Background"]
fondo.inputs["Strength"].default_value = 1.0

sol_d = bpy.data.lights.new("Sol", "SUN")
SOL_E = 10.0
sol_d.energy, sol_d.angle, sol_d.color = SOL_E, math.radians(1.2), (1.0, 0.86, 0.68)
sol = bpy.data.objects.new("Sol", sol_d)
C_LUZ.objects.link(sol)
sol.rotation_euler = (-hacia_sol).to_track_quat("-Z", "Y").to_euler()

# gobo de follaje: plano invisible que solo proyecta sombra de hojas sobre las ventanas del este
gobo = bpy.data.materials.new("Gobo hojas")
gobo.use_nodes = True
Ng, Lg = gobo.node_tree.nodes, gobo.node_tree.links
Ng.remove(Ng["Principled BSDF"])
vor = Ng.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 2.2
ru = Ng.new("ShaderNodeTexNoise"); ru.inputs["Scale"].default_value = 0.35; ru.inputs["Detail"].default_value = 3
mezc = Ng.new("ShaderNodeMath"); mezc.operation = "MULTIPLY_ADD"
Lg.new(vor.outputs["Distance"], mezc.inputs[0]); mezc.inputs[1].default_value = 0.8; Lg.new(ru.outputs["Fac"], mezc.inputs[2])
umb = Ng.new("ShaderNodeMapRange"); umb.inputs["From Min"].default_value = 0.62; umb.inputs["From Max"].default_value = 0.7
Lg.new(mezc.outputs[0], umb.inputs["Value"])
trans, difu = Ng.new("ShaderNodeBsdfTransparent"), Ng.new("ShaderNodeBsdfDiffuse")
difu.inputs["Color"].default_value = (0.02, 0.03, 0.015, 1)
mg = Ng.new("ShaderNodeMixShader")
Lg.new(umb.outputs["Result"], mg.inputs[0]); Lg.new(difu.outputs[0], mg.inputs[1]); Lg.new(trans.outputs[0], mg.inputs[2])
Lg.new(mg.outputs[0], Ng["Material Output"].inputs["Surface"])
if True:   # plano vertical al este, entre el sol y las ventanas del este
    gm = Malla("Gobo", C_LUZ)
    gm.caja(11.0, -12.0, -0.5, 11.01, 22.0, 13.0, gobo)
    ob_g = gm.crear(bisel=0)
    for attr in ("visible_camera", "visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter"):
        setattr(ob_g, attr, False)

# niebla en el shader: solo para rayos de cámara y solo en materiales exteriores (el interior queda limpio).
# Es la neblina de "Casa Niebla": crece con la distancia y no cuesta tiempo de render.
NIEBLA_MAX, NIEBLA_K, NIEBLA_INI = 0.8, 0.0105, 12.0
gn_ = bpy.data.node_groups.new("Niebla", "ShaderNodeTree")
gn_.interface.new_socket("Fac", in_out="OUTPUT", socket_type="NodeSocketFloat")
gn_.interface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
Gn, Gl = gn_.nodes, gn_.links
cd_, lp_ = Gn.new("ShaderNodeCameraData"), Gn.new("ShaderNodeLightPath")
def op(o, a=None, b=None):
    n_ = Gn.new("ShaderNodeMath"); n_.operation = o
    for k__, v__ in ((0, a), (1, b)):
        if isinstance(v__, (int, float)):
            n_.inputs[k__].default_value = v__
        elif v__ is not None:
            Gl.new(v__, n_.inputs[k__])
    return n_.outputs[0]
d_ = op("MAXIMUM", op("SUBTRACT", cd_.outputs["View Distance"], NIEBLA_INI), 0.0)
f_ = op("MULTIPLY", op("SUBTRACT", 1.0, op("EXPONENT", op("MULTIPLY", d_, -NIEBLA_K))), NIEBLA_MAX)
f_ = op("MULTIPLY", f_, lp_.outputs["Is Camera Ray"])
go_ = Gn.new("NodeGroupOutput")
Gl.new(f_, go_.inputs["Fac"])
DIA_NIEBLA = Gn.new("ShaderNodeValue"); DIA_NIEBLA.outputs[0].default_value = 1.0
col_ = Gn.new("ShaderNodeMix"); col_.data_type = "RGBA"; col_.blend_type = "MULTIPLY"; col_.inputs[0].default_value = 1.0
col_.inputs[6].default_value = (0.9, 0.86, 0.78, 1)   # niebla iluminada por el sol: blanco cálido
Gl.new(DIA_NIEBLA.outputs[0], col_.inputs[7])
# contraluz: la niebla brilla más cuando la cámara mira hacia el sol (como en una foto real)
geo_ = Gn.new("ShaderNodeNewGeometry")
dot_ = Gn.new("ShaderNodeVectorMath"); dot_.operation = "DOT_PRODUCT"
dot_.inputs[1].default_value = (-math.cos(SOL_EL) * math.cos(SOL_AZ), -math.cos(SOL_EL) * math.sin(SOL_AZ), -math.sin(SOL_EL))
Gl.new(geo_.outputs["Incoming"], dot_.inputs[0])
halo_ = op("ADD", op("MULTIPLY", op("POWER", op("MAXIMUM", dot_.outputs["Value"], 0.0), 6.0), 1.4), 1.0)
esc_ = Gn.new("ShaderNodeVectorMath"); esc_.operation = "SCALE"
Gl.new(col_.outputs[2], esc_.inputs[0]); Gl.new(halo_, esc_.inputs["Scale"])
Gl.new(esc_.outputs["Vector"], go_.inputs["Color"])


def con_niebla(arbol, vistos=None):
    """Mete la neblina en cada Principled del árbol (y de sus grupos): base más oscura y emisión del color de niebla."""
    vistos = vistos if vistos is not None else set()
    if arbol is None or arbol.name in vistos:
        return
    vistos.add(arbol.name)
    N_, L_ = arbol.nodes, arbol.links
    for nd in list(N_):
        if nd.bl_idname == "ShaderNodeGroup":
            con_niebla(nd.node_tree, vistos)
        if nd.bl_idname != "ShaderNodeBsdfPrincipled":
            continue
        g = N_.new("ShaderNodeGroup"); g.node_tree = gn_
        base = nd.inputs["Base Color"]
        mx_ = N_.new("ShaderNodeMix"); mx_.data_type = "RGBA"
        if base.is_linked:
            L_.new(base.links[0].from_socket, mx_.inputs[6])
        else:
            mx_.inputs[6].default_value = base.default_value
        mx_.inputs[7].default_value = (0, 0, 0, 1)
        L_.new(g.outputs["Fac"], mx_.inputs[0])
        L_.new(mx_.outputs[2], base)
        L_.new(g.outputs["Color"], entrada(nd, "Emission Color"))
        L_.new(g.outputs["Fac"], entrada(nd, "Emission Strength"))


EXTERIORES = [M[k] for k in ("revest", "metal", "zocalo", "deck", "losa")]
for o_ in C_BOS.objects:   # todo lo que está en el bosque (mallas y modelos instanciados)
    fuentes = o_.instance_collection.objects if o_.instance_collection else [o_]
    for f__ in fuentes:
        EXTERIORES += [sl.material for sl in getattr(f__, "material_slots", []) if sl.material]
for m_ in set(EXTERIORES):
    con_niebla(m_.node_tree)
# cielo: la neblina también lo cubre (vista directa de la cámara)
fn_ = Nw.new("ShaderNodeGroup"); fn_.node_tree = gn_
lpw = Nw.new("ShaderNodeLightPath")
mxw = Nw.new("ShaderNodeMix"); mxw.data_type = "RGBA"
Lw.new(env.outputs["Color"], mxw.inputs[6]); Lw.new(fn_.outputs["Color"], mxw.inputs[7])
fw = Nw.new("ShaderNodeMath"); fw.operation = "MULTIPLY"; fw.inputs[1].default_value = 0.85
Lw.new(lpw.outputs["Is Camera Ray"], fw.inputs[0]); Lw.new(fw.outputs[0], mxw.inputs[0])
Lw.new(mxw.outputs[2], Nw["Background"].inputs["Color"])

# postproducción fotográfica: halo de luces, dispersión de lente, viñeta y gradación cálida
ct = bpy.data.node_groups.new("Composición", "CompositorNodeTree")
sc.compositing_node_group = ct
ct.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
rl = ct.nodes.new("CompositorNodeRLayers")
halo = ct.nodes.new("CompositorNodeGlare")
halo.inputs["Type"].default_value = "Bloom"
halo.inputs["Threshold"].default_value = 1.2
halo.inputs["Strength"].default_value = 0.35
halo.inputs["Size"].default_value = 0.6
ct.links.new(rl.outputs["Image"], halo.inputs["Image"])
lente = ct.nodes.new("CompositorNodeLensdist")
lente.inputs["Distortion"].default_value = -0.008
lente.inputs["Dispersion"].default_value = 0.012
ct.links.new(halo.outputs[0], lente.inputs["Image"])
elipse = ct.nodes.new("CompositorNodeEllipseMask")
elipse.inputs["Size"].default_value = (0.95, 0.85)
difusa = ct.nodes.new("CompositorNodeBlur")
difusa.inputs["Size"].default_value = (420, 420)
ct.links.new(elipse.outputs[0], difusa.inputs["Image"])
vin = ct.nodes.new("ShaderNodeMapRange"); vin.inputs["To Min"].default_value = 0.62
ct.links.new(difusa.outputs[0], vin.inputs["Value"])
vineta = ct.nodes.new("ShaderNodeMix"); vineta.data_type = "RGBA"; vineta.blend_type = "MULTIPLY"
vineta.inputs[0].default_value = 1.0
ct.links.new(lente.outputs[0], vineta.inputs[6]); ct.links.new(vin.outputs["Result"], vineta.inputs[7])
grado = ct.nodes.new("CompositorNodeColorBalance")
grado.inputs["Type"].default_value = "Offset/Power/Slope (ASC-CDL)"
grado.inputs["Factor"].default_value = 1.0
color_de = lambda nodo, nombre: next(i for i in nodo.inputs if i.name == nombre and i.type == "RGBA")
color_de(grado, "Slope").default_value = (1.03, 1.0, 0.95, 1)
color_de(grado, "Offset").default_value = (-0.002, 0.0, 0.004, 1)
ct.links.new(vineta.outputs[2], grado.inputs["Image"])
salida = ct.nodes.new("NodeGroupOutput")
ct.links.new(grado.outputs[0], salida.inputs[0])


def luz(nombre, tipo, loc, energia, color=(1.0, 0.72, 0.45), tam=0.05, rot=None):
    d = bpy.data.lights.new(nombre, tipo)
    d.energy, d.color = energia, color
    if tipo == "POINT":
        d.shadow_soft_size = tam
    if tipo == "AREA":
        d.size = tam
    o = bpy.data.objects.new(nombre, d)
    o.location = loc
    if rot:
        o.rotation_euler = rot
    if tipo == "AREA":
        o.visible_camera = False
        o.visible_glossy = False
        o.visible_transmission = False
    C_LUZ.objects.link(o)
    return o


luz("Fuego", "POINT", (-3.25, 5.6, 0.7), 60, (1.0, 0.45, 0.12), 0.15)
for xx in (-2.0, -1.2, -0.4):
    luz("Colgante", "POINT", (xx, 12.5, 1.72), 18, tam=0.06)
luz("Lámpara pie", "POINT", (0.36, 7.2, 1.62), 25, tam=0.08)
for yy in (4.45, 7.25):
    luz("Foco cama", "POINT", (-15.3, yy, 1.08), 10, tam=0.07)
luz("Aplique", "SPOT", (1.06, -0.1, 2.03), 15, rot=(0, 0, 0))
luz("Nicho baño", "AREA", (-13.0, 14.3, 2.6), 20, tam=1.2)
luz("Consola", "POINT", (-15.4, 10.0, 1.4), 8, tam=0.1)
for yy in (10.2, 11.4):
    luz("Ratán", "POINT", (1.85, yy, 1.85), 14, tam=0.04)
# relleno suave invisible para la cámara (simula rebote de luz natural)
RELLENO = 0.15   # poco relleno: el contraste lo da el sol
for (cx, cy, sx, sy, wv, zz) in [(0, 1.4, 6.5, 2.2, 140, 2.9), (0, 5.6, 6.8, 5.5, 320, 3.1), (0, 11.2, 6.8, 5.0, 260, 3.1),
                                (-7, 10, 5.5, 1.6, 50, 2.6), (-13, 10, 4.8, 2.4, 50, 2.9), (-13, 13.3, 4.8, 2.8, 110, 2.9),
                                (-13, 5.8, 4.8, 4.6, 190, 2.9)]:
    o = luz("Relleno", "AREA", (cx, cy, zz), wv * RELLENO, (1.0, 0.93, 0.86), tam=1)
    o.data.shape, o.data.size, o.data.size_y = "RECTANGLE", sx, sy
    # rebote del piso hacia el cielo de madera (en una foto real el techo recibe la luz que rebota del piso)
    o = luz("Rebote", "AREA", (cx, cy, 0.35), wv * 0.35, (1.0, 0.86, 0.7), tam=1, rot=(math.pi, 0, 0))
    o.data.shape, o.data.size, o.data.size_y = "RECTANGLE", sx * 0.9, sy * 0.9


def portal(loc, rot, sx, sy):
    o = luz("Portal", "AREA", loc, 0, tam=1, rot=rot)
    o.data.shape, o.data.size, o.data.size_y = "RECTANGLE", sx, sy
    for obj in (o.data, getattr(o.data, "cycles", None)):
        if obj is not None and hasattr(obj, "is_portal"):
            obj.is_portal = True


r90 = math.radians(90)
portal((0, 13.6, 2.5), (r90, 0, 0), 7.6, 5)          # hastial norte A (mira hacia -y)
portal((3.6, 5.8, 1.4), (0, -r90, 0), 4.4, 2.75)     # ventanal este sala
portal((-13, 3.3, 2.2), (-r90, 0, 0), 5.6, 4.2)      # hastial sur B
portal((-13, 14.6, 2.2), (r90, 0, 0), 5.6, 4.2)      # hastial norte B

# ---------------------------------------------------------------- cámara y animación
cam_d = bpy.data.cameras.new("Cámara")
cam_d.lens, cam_d.sensor_width, cam_d.clip_start, cam_d.clip_end = 24, 36, 0.05, 400
cam = bpy.data.objects.new("Cámara", cam_d)
sc.collection.objects.link(cam)
sc.camera = cam
sc.frame_start, sc.frame_end = 0, NF - 1

PASO_VIDRIO = M["vidrio"].node_tree.nodes[M["vidrio"]["paso"]].outputs[0]
cam_d.dof.use_dof, cam_d.dof.aperture_fstop, cam_d.dof.aperture_blades = True, 4.0, 7
GRAFO = bpy.context.evaluated_depsgraph_get()
FOCOS = []


def foco(e):
    """distancia a lo que hay en el centro del cuadro (atraviesa vidrio y planos invisibles)."""
    yaw, pit = math.radians(e["yaw"]), math.radians(e["pitch"])
    d = Vector((math.cos(yaw) * math.cos(pit), math.sin(yaw) * math.cos(pit), math.sin(pit)))
    o, total = Vector((e["x"], e["y"], e["z"])), 0.0
    for _ in range(6):
        hit, loc, _n, _i, ob, _m = sc.ray_cast(GRAFO, o, d, distance=60)
        if not hit:
            return 30.0
        total += (loc - o).length
        mats = [sl.material for sl in ob.material_slots if sl.material]
        if any(m_ is M["vidrio"] for m_ in mats) or ob.users_collection[0] is C_LUZ:
            o = loc + d * 0.02
            continue
        return min(max(total, 0.8), 30.0)
    return 30.0
# cámara adentro (0..1), suavizada para que el cruce de la puerta no salte
def adentro(x, y):
    return any(a <= x <= c and b <= y <= d for (a, b, c, d) in [(-4, 0.15, 4, 14), (-10, 9, -4, 11), (-16, 3.1, -10, 15)])
crudo = [1.0 if adentro(e["x"], e["y"]) else 0.0 for e in ESTADOS]
DENTRO_K = [sum(crudo[max(0, i - 6): i + 7]) / len(crudo[max(0, i - 6): i + 7]) for i in range(len(crudo))]

for f, e in enumerate(ESTADOS):
    cam.location = (e["x"], e["y"], e["z"])
    # foto de arquitectura: la cámara queda nivelada y el cabeceo se hace con desplazamiento de lente
    cam.rotation_euler = (math.radians(90), 0, math.radians(e["yaw"] - 90))
    cam_d.shift_y = cam_d.lens * math.tan(math.radians(e["pitch"])) / cam_d.sensor_width
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)
    cam_d.keyframe_insert("shift_y", frame=f)
    FOCOS.append(foco(e))
    # puerta pivotante: abre en el tramo Porche -> nodo 4
    ap = 0.0
    if e["seg"] >= 4:
        ap = 1.0
    elif e["seg"] == 3:
        ap = e["t"] * e["t"] * (3 - 2 * e["t"])
    puerta.rotation_euler = (0, 0, math.radians(92 * ap))
    puerta.keyframe_insert("rotation_euler", frame=f)
    # corredera: abre en el tramo Dormitorio -> nodo 23
    co = 1.0 if e["seg"] >= 23 else (e["t"] * e["t"] * (3 - 2 * e["t"]) if e["seg"] == 22 else 0.0)
    corredera.location = (-12.45 - 1.42 * co, 3.06 + 0.07 * co, 0)
    corredera.keyframe_insert("location", frame=f)
    sc.view_settings.exposure = e["ev"]
    sc.view_settings.keyframe_insert("exposure", frame=f)
    fondo.inputs["Strength"].default_value = 0.1 + 0.9 * e["dia"]
    fondo.inputs["Strength"].keyframe_insert("default_value", frame=f)
    sol_d.energy = SOL_E * e["dia"] ** 2
    sol_d.keyframe_insert("energy", frame=f)
    # jalón de ventana: con la cámara adentro, el vidrio baja el exterior 0.8 pasos (como una foto HDR de interiorismo)
    DIA_NIEBLA.outputs[0].default_value = 0.04 + 0.96 * e["dia"]
    DIA_NIEBLA.outputs[0].keyframe_insert("default_value", frame=f)
    PASO_VIDRIO.default_value = 0.9 - 0.33 * DENTRO_K[f]
    PASO_VIDRIO.keyframe_insert("default_value", frame=f)

# el foco se mueve suave, como un autofoco que no salta: mediana y promedio de ±5 cuadros
med = [sorted(FOCOS[max(0, i - 5): i + 6])[len(FOCOS[max(0, i - 5): i + 6]) // 2] for i in range(len(FOCOS))]
for f in range(len(med)):
    ven = med[max(0, f - 5): f + 6]
    cam_d.dof.focus_distance = sum(ven) / len(ven)
    cam_d.dof.keyframe_insert("focus_distance", frame=f)

for ob in (cam, puerta, corredera):
    for fc in ob.animation_data.action.fcurves if hasattr(ob.animation_data.action, "fcurves") else []:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"

# ---------------------------------------------------------------- render
sc.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "METAL"
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type != "CPU"
sc.cycles.device = "GPU"
sc.cycles.samples = 40
sc.cycles.adaptive_threshold = 0.03
sc.cycles.use_denoising = True
sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.cycles.denoising_prefilter = "ACCURATE"
sc.cycles.max_bounces = 8
sc.cycles.diffuse_bounces = 4
sc.cycles.glossy_bounces = 3
sc.cycles.transmission_bounces = 6
sc.cycles.transparent_max_bounces = 12
sc.cycles.volume_bounces = 1
sc.cycles.sample_clamp_indirect = 8
sc.cycles.blur_glossy = 1.0
sc.cycles.caustics_reflective = False
sc.cycles.caustics_refractive = False
sc.render.use_persistent_data = True
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1280, 720, 100
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.render.use_overwrite = False
sc.render.use_placeholder = True
sc.render.filepath = os.path.join(RAIZ, "render", "f_")
sc.view_settings.view_transform = "AgX"
try:
    sc.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass

# ---------------------------------------------------------------- datos para la web
plano = {
    "cuadros": NF,
    "capitulos": [{"nombre": n, "cuadro": c} for n, c in CAPS],
    "camino": [[round(e["x"], 2), round(e["y"], 2), round(e["yaw"], 1)] for e in ESTADOS],
}
os.makedirs(os.path.join(RAIZ, "render"), exist_ok=True)
with open(os.path.join(RAIZ, "recorrido.json"), "w") as fh:
    json.dump(plano, fh)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RAIZ, "casa_niebla.blend"))
print("ESCENA LISTA", NF)
