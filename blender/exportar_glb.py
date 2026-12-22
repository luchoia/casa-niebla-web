# Maqueta web: la casa real cortada a 2.2 m (mismo corte que plano3d.py) exportada a GLB para verla en vivo con Three.js.
# Uso: Blender -b casa_niebla.blend -P exportar_glb.py -- <archivo.glb>
# No renderiza: corta, limpia, aligera mallas y texturas, y exporta.
import bmesh, bpy, os, sys
import numpy as np

GLB = sys.argv[sys.argv.index("--") + 1]
PUBLICO = "publico" in sys.argv  # se lee antes de que plano3d cambie sys.argv
AQUI = os.path.dirname(bpy.data.filepath)

# 1) corte de muros, techos fuera y árboles que tapan: lo hace plano3d.py (vista "ninguna" = sin render)
sys.argv = [sys.argv[0], "--", "/tmp", "8", "1", "ninguna"]
exec(compile(open(os.path.join(AQUI, "plano3d.py")).read(), "plano3d.py", "exec"), {"__name__": "plano3d"})
sc = bpy.context.scene
vl = bpy.context.view_layer

# 2) qué se queda: arquitectura, muebles, sendero, terreno recortado y vegetación cercana
CASA = (-17.0, -3.0, 5.0, 16.0)  # rectángulo de la casa en metros


def fuera(p):
    """distancia en metros desde el punto hasta el rectángulo de la casa (0 si está dentro)."""
    dx = max(CASA[0] - p.x, 0, p.x - CASA[2]); dy = max(CASA[1] - p.y, 0, p.y - CASA[3])
    return (dx * dx + dy * dy) ** 0.5


VEGETACION = {  # tipo de asset: (distancia máxima a la casa, se queda 1 de cada N)
    # pasto, helechos y ortiga no van en 3D: salen en la textura del suelo (hornear_suelo.py)
    "shrub": (14, 1), "rock_moss": (14, 1), "dry_branches": (10, 1),
    "fir_sapling_medium": (16, 1), "tree_stump": (14, 1), "pine_roots": (12, 1), "boulder": (16, 1), "fir_tree_01_3": (20, 1),
}
# "publico": deja fuera los modelos de BlenderKit (su licencia no permite repartirlos en un repo público)
BLENDERKIT = ("sofa_curvo", "lampara_arco", "colgante_ratan", "sillon_william", "sofa_nube")
quedan, instancias = set(), []
for o in bpy.data.collections["Arquitectura"].all_objects:
    if o.type == "MESH" and not o.hide_render: quedan.add(o)
for o in bpy.data.collections["Muebles"].all_objects:
    if o.hide_render: continue
    if o.instance_collection:
        if PUBLICO and any(k in o.instance_collection.name for k in BLENDERKIT): continue
        instancias.append(o)
    elif o.type == "MESH": quedan.add(o)
cuenta = {}
for o in bpy.data.collections["Bosque"].all_objects:
    if o.hide_render: continue
    if o.type == "MESH": quedan.add(o)
    elif o.instance_collection:
        n = o.instance_collection.name
        tipo = next((k for k in VEGETACION if k in n), None)
        if tipo and fuera(o.matrix_world.translation) < VEGETACION[tipo][0]:
            cuenta[tipo] = cuenta.get(tipo, 0) + 1
            if cuenta[tipo] % VEGETACION[tipo][1] == 0: instancias.append(o)
print("VEGETACION", cuenta)

# instancias a objetos reales (comparten la malla: Three.js las vuelve InstancedMesh)
for o in vl.objects: o.select_set(False)
for o in instancias: o.select_set(True)
vl.objects.active = instancias[0]
antes = set(sc.objects)
bpy.ops.object.duplicates_make_real(use_base_parent=False, use_hierarchy=False)
for o in set(sc.objects) - antes:
    if o.type == "MESH": quedan.add(o)
bpy.ops.object.select_all(action="DESELECT")
for o in quedan:  # si el padre se borra, el hijo conserva su posición real
    if o.parent and o.parent not in quedan:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
for o in list(sc.objects):
    if o not in quedan: bpy.data.objects.remove(o, do_unlink=True)

# terreno: solo 22 m alrededor de la casa
suelo = bpy.data.objects["Suelo del bosque"]
bm = bmesh.new(); bm.from_mesh(suelo.data)
from mathutils import Vector
bmesh.ops.delete(bm, geom=[f for f in bm.faces if fuera(suelo.matrix_world @ f.calc_center_median()) > 22], context="FACES")
bm.to_mesh(suelo.data); bm.free()

# 3) mallas: hornea modificadores (subdivisión a 1 nivel) y baja polígonos, conservando mallas compartidas
dg = bpy.context.evaluated_depsgraph_get()
for o in quedan:
    for m in o.modifiers:
        if m.type == "SUBSURF": m.levels = m.render_levels = min(m.render_levels, 1)
dg.update()
horneadas = {}
for o in [o for o in sc.objects if o.type == "MESH" and o.modifiers]:
    clave = (o.data.name, tuple(m.type for m in o.modifiers))
    if clave not in horneadas:
        horneadas[clave] = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o.modifiers.clear(); o.data = horneadas[clave]


def limite(o):
    n = o.name
    if any(k in n for k in ("grass", "fern", "nettle", "fir_", "sapling", "shrub")): return 10 ** 9  # hojas en tarjetas: reducirlas las rompe
    if any(k in n for k in ("roots", "stump", "rock", "boulder", "branches")): return 6000
    return 30000


tmp = bpy.data.objects.new("tmp", None)
hechas = set()
for o in [o for o in sc.objects if o.type == "MESH"]:
    me = o.data
    if me.name in hechas: continue
    hechas.add(me.name)
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    if tris <= limite(o): continue
    t = bpy.data.objects.new("tmp_dec", me); sc.collection.objects.link(t)
    d = t.modifiers.new("dec", "DECIMATE"); d.ratio = limite(o) / tris
    dg.update()
    nueva = bpy.data.meshes.new_from_object(t.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    bpy.data.objects.remove(t)
    me.user_remap(nueva); hechas.add(nueva.name)
    print("DECIMADA", o.name, tris, "->", limite(o))

# 4) texturas: máximo 1024 px y el tinte (matiz/saturación/multiplicar) horneado en la imagen
import re
for im in bpy.data.images:  # color hasta 1024 px; relieve y rugosidad hasta 512 (casi no se notan a esta distancia)
    tope = 512 if re.search(r"nor|rough|disp|spec|metal|ao", im.name, re.I) else 1024
    if im.users and im.source == "FILE" and max(im.size) > tope:
        f = tope / max(im.size); im.scale(int(im.size[0] * f), int(im.size[1] * f))


def hornear_tinte(m):
    b = next((n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if not b or not b.inputs["Base Color"].links: return
    n, cadena = b.inputs["Base Color"].links[0].from_node, []
    while n.bl_idname in ("ShaderNodeHueSaturation", "ShaderNodeVectorMath", "ShaderNodeMix"):
        if n.bl_idname == "ShaderNodeMix":  # mezcla con un grupo (desgaste): se queda la rama de la textura
            ent = next((i for i in n.inputs if i.type == "RGBA" and i.links and i.links[0].from_node.bl_idname
                        in ("ShaderNodeHueSaturation", "ShaderNodeVectorMath", "ShaderNodeTexImage")), None)
            if not ent: return
            n = ent.links[0].from_node; continue
        cadena.append(n)
        ent = n.inputs["Color"] if n.bl_idname == "ShaderNodeHueSaturation" else n.inputs[0]
        if not ent.links: return
        n = ent.links[0].from_node
    if n.bl_idname != "ShaderNodeTexImage" or not cadena or not n.image: return
    im = n.image; w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape(-1, 4)
    c = px[:, :3]
    for nd in reversed(cadena):  # del nodo más cercano a la textura al más lejano
        if nd.bl_idname == "ShaderNodeHueSaturation":
            sat, val = nd.inputs["Saturation"].default_value, nd.inputs["Value"].default_value
            v = c.max(axis=1, keepdims=True)
            c = np.clip(v - (v - c) * sat, 0, 1) * val ** (1 / 2.2)  # imagen en sRGB, el nodo opera en lineal
        elif nd.operation == "MULTIPLY":
            c = c * np.array(nd.inputs[1].default_value[:3], dtype=np.float32) ** (1 / 2.2)
    px[:, :3] = np.clip(c, 0, 1)
    nueva = bpy.data.images.new(f"{im.name}_{m.name}", w, h, alpha=False)
    nueva.pixels[:] = px.ravel(); nueva.pack()
    n.image = nueva
    m.node_tree.links.new(n.outputs["Color"], b.inputs["Base Color"])


for m in bpy.data.materials:
    if m.users and m.use_nodes: hornear_tinte(m)

tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in sc.objects if o.type == "MESH")
print("OBJETOS", len(sc.objects), "MALLAS", len({o.data.name for o in sc.objects if o.type == 'MESH'}), "TRIS_ESCENA", tris)

# 5) exportar
os.makedirs(os.path.dirname(GLB), exist_ok=True)
bpy.ops.export_scene.gltf(
    filepath=GLB, export_format="GLB", export_apply=False, export_yup=True,
    export_image_format="WEBP", export_image_quality=82, export_lights=False, export_cameras=False,
    export_extras=False, use_selection=False)
print("LISTO", GLB, os.path.getsize(GLB) // 1024, "KB")
