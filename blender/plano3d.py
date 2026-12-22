# Plano 3D: la casa real sin techos y con los muros cortados (maqueta vista desde arriba).
# Uso: Blender -b casa_niebla.blend -P plano3d.py -- <carpeta salida> <ancho> <muestras> [vistas...]
# Vistas: plano y cada cuarto. Escribe <vista>.png y plano.json (polígonos de cada cuarto en la imagen del plano).
import bmesh, bpy, json, math, os, sys
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

args = sys.argv[sys.argv.index("--") + 1:]
SALIDA, ANCHO, MUESTRAS = args[0], int(args[1]), int(args[2])
VISTAS = args[3:] or None
os.makedirs(SALIDA, exist_ok=True)
sc = bpy.context.scene
sc.frame_set(186)  # luz de día de la sala
CORTE = 2.2

# GPU
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = "METAL"; pr.get_devices()
for d in pr.devices: d.use = True
sc.cycles.device = "GPU"
sc.cycles.samples, sc.cycles.adaptive_threshold = MUESTRAS, 0.02
sc.render.use_persistent_data = False
sc.render.image_settings.file_format = "PNG"

# fuera techos, vigas y cables; luces invisibles para la cámara
for o in sc.objects:
    n = o.name.lower()
    if any(k in n for k in ("techo", "viga", "cable")):
        o.hide_render = True
    if o.type == "LIGHT":
        o.visible_camera = False

# material del corte de muro: yeso claro, como maqueta
corte = bpy.data.materials.new("Corte maqueta"); corte.use_nodes = True
bs = corte.node_tree.nodes["Principled BSDF"]
bs.inputs["Base Color"].default_value = (0.82, 0.8, 0.76, 1); bs.inputs["Roughness"].default_value = 0.9

# caja que corta todo lo de arquitectura por encima de CORTE
bpy.ops.mesh.primitive_cube_add(size=1, location=(-6, 6, CORTE + 25))
caja = bpy.context.active_object; caja.name = "Cortador"; caja.scale = (80, 80, 50)
caja.data.materials.append(corte); caja.hide_render = True; caja.display_type = "WIRE"
arq = bpy.data.collections["Arquitectura"]
cortados = 0
for o in list(arq.all_objects):
    if o.type != "MESH" or o.hide_render or o == caja:
        continue
    zs = [(o.matrix_world @ Vector(c)).z for c in o.bound_box]
    if max(zs) <= CORTE or min(zs) > CORTE:
        if min(zs) > CORTE: o.hide_render = True
        continue
    if corte.name not in [s.material.name for s in o.material_slots if s.material]:
        o.data.materials.append(corte)
    # corte horizontal: borra todo lo de arriba y tapa los huecos con el material de maqueta
    bm = bmesh.new(); bm.from_mesh(o.data)
    M3 = o.matrix_world.to_3x3()
    res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5,
                                 plane_co=o.matrix_world.inverted() @ Vector((0, 0, CORTE)),
                                 plane_no=(M3.transposed() @ Vector((0, 0, 1))).normalized(), clear_outer=True)
    borde = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge) and e.is_boundary]
    nuevas = bmesh.ops.holes_fill(bm, edges=borde, sides=0)["faces"]
    ic = [s.material.name if s.material else "" for s in o.material_slots].index(corte.name)
    for f in nuevas:
        f.material_index = ic
    bm.to_mesh(o.data); bm.free()
    cortados += 1
print("CORTADOS", cortados)

# vidrio: desde arriba se ve casi transparente (si no, refleja negro y tapa los cuartos)
vd = bpy.data.materials["Vidrio"]; Nv, Lv = vd.node_tree.nodes, vd.node_tree.links
sal = next(n for n in Nv if n.bl_idname == "ShaderNodeOutputMaterial")
antes = sal.inputs["Surface"].links[0].from_socket
mz, tr = Nv.new("ShaderNodeMixShader"), Nv.new("ShaderNodeBsdfTransparent")
mz.inputs[0].default_value = 0.8
Lv.new(antes, mz.inputs[1]); Lv.new(tr.outputs[0], mz.inputs[2]); Lv.new(mz.outputs[0], sal.inputs["Surface"])

# árboles: fuera los que tapan la casa
HUELLA = (-19.0, -5.0, 7.0, 18.0)
for o in bpy.data.collections["Bosque"].all_objects:
    p = o.matrix_world.translation
    if HUELLA[0] < p.x < HUELLA[2] and HUELLA[1] < p.y < HUELLA[3] and any(k in o.name for k in ("tree", "sapling")):
        o.hide_render = True

# niebla: empieza lejos, para que la casa se vea limpia y el bosque del fondo con neblina
for nd in bpy.data.node_groups["Niebla"].nodes:
    if nd.bl_idname == "ShaderNodeMath" and nd.operation == "SUBTRACT" and abs(nd.inputs[1].default_value - 12.0) < 1e-6:
        nd.inputs[1].default_value = 70.0

# espacios (mismas coordenadas que el plano 2D)
CUARTOS = {
    "porche": (-1.9, -2.4, 1.9, 0), "recibidor": (-4, 0, 4, 2.6), "sala": (-4, 2.6, 4, 8.6),
    "cocina": (-4, 8.6, 4, 14), "galeria": (-10, 9, -4, 11), "dormitorio": (-16, 3, -10, 8.5),
    "bano": (-16, 11.5, -10, 15), "terraza": (-16.6, -0.6, -9.4, 3),
}
cam_d = bpy.data.cameras.new("Cam plano"); cam = bpy.data.objects.new("Cam plano", cam_d)
sc.collection.objects.link(cam); sc.camera = cam
cam_d.dof.use_dof = False; cam_d.clip_end = 500

def apuntar(centro, dist, elev, azim, lente):
    """cámara mirando al centro desde el sur girada azim grados, elevada elev grados."""
    e, a = math.radians(elev), math.radians(azim)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = Vector(centro) + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam_d.lens = lente

def render(nombre, ancho, alto):
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = ancho, alto, 100
    sc.render.filepath = os.path.join(SALIDA, nombre + ".png")
    bpy.ops.render.render(write_still=True)
    print("LISTO", nombre)

if not VISTAS or "plano" in VISTAS:
    apuntar((-6.3, 6.3, 0), 62, 58, 18, 72)
    W, H = ANCHO, int(ANCHO * 0.75)
    sc.render.resolution_x, sc.render.resolution_y = W, H
    bpy.context.view_layer.update()
    pol = {}
    for k, (x0, y0, x1, y1) in CUARTOS.items():
        pts = []
        for (x, y) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            v = world_to_camera_view(sc, cam, Vector((x, y, 0.02)))
            pts.append([round(v.x, 4), round(1 - v.y, 4)])
        pol[k] = pts
    json.dump({"ancho": W, "alto": H, "cuartos": pol}, open(os.path.join(SALIDA, "plano.json"), "w"), indent=1)
    render("plano", W, H)

for k, (x0, y0, x1, y1) in CUARTOS.items():
    if VISTAS and k not in VISTAS:
        continue
    tam = max(x1 - x0, y1 - y0)
    apuntar(((x0 + x1) / 2, (y0 + y1) / 2, 0.4), 7 + tam * 1.6, 55, 18, 35)
    render(k, ANCHO, int(ANCHO * 0.5625))
