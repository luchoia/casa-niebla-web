# Suelo de la maqueta web: el bosque (tierra, musgo, pasto, helechos) visto desde arriba en ortográfica,
# para usarlo como textura del terreno en Three.js. La casa y las plantas que van en 3D no salen.
# Uso: Blender -b casa_niebla.blend -P hornear_suelo.py -- <salida.png> <px> <muestras>
import bpy, os, sys

SAL, PX, MUESTRAS = sys.argv[sys.argv.index("--") + 1:][:3]
AQUI = os.path.dirname(bpy.data.filepath)
sys.argv = [sys.argv[0], "--", "/tmp", "8", MUESTRAS, "ninguna"]
exec(compile(open(os.path.join(AQUI, "plano3d.py")).read(), "plano3d.py", "exec"), {"__name__": "plano3d"})
sc = bpy.context.scene

# mismo recorte que exportar_glb.py: rectángulo de la casa + 22 m
X0, Y0, LADO = -39.0, -26.5, 66.0
EN_3D = ("sapling", "shrub", "rock", "stump", "roots", "branches", "boulder", "fir_tree", "pine_tree", "dead_tree")
for o in sc.objects:
    cols = {c.name for c in o.users_collection}
    n = o.instance_collection.name if o.instance_collection else o.name
    if cols & {"Arquitectura", "Muebles"} or any(k in n for k in EN_3D):
        o.hide_render = True

cam_d = bpy.data.cameras.new("Cam suelo"); cam_d.type = "ORTHO"; cam_d.ortho_scale = LADO; cam_d.clip_end = 200
cam = bpy.data.objects.new("Cam suelo", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (X0 + LADO / 2, Y0 + LADO / 2, 40); cam.rotation_euler = (0, 0, 0)
sc.render.resolution_x = sc.render.resolution_y = int(PX); sc.render.resolution_percentage = 100
sc.render.use_compositing = False  # sin viñeta ni distorsión de lente
sc.render.filepath = SAL
bpy.ops.render.render(write_still=True)
print("LISTO", SAL)
