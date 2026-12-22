# Referencias a la altura de los ojos para las fotos de interiores (dormitorio y baño).
# Uso: Blender -b casa_niebla.blend -P ref_cuartos.py -- <carpeta> <muestras>
import bpy, math, os, sys
from mathutils import Vector
SAL, MUESTRAS = sys.argv[sys.argv.index("--") + 1:][:2]
sc = bpy.context.scene; sc.frame_set(186)
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = "METAL"; pr.get_devices()
for d in pr.devices: d.use = True
sc.cycles.device = "GPU"; sc.cycles.samples = int(MUESTRAS)
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1280, 720, 100
VISTAS = {  # ojo, punto al que mira
    "dormitorio": ((-10.6, 8.1, 1.45), (-15.0, 4.2, 0.8)),
    "bano": ((-12.0, 11.8, 1.5), (-14.6, 14.8, 0.8)),
}
cd = bpy.data.cameras.new("Cam ref"); cam = bpy.data.objects.new("Cam ref", cd); sc.collection.objects.link(cam); sc.camera = cam
cd.lens = 20; cd.dof.use_dof = False
for k, (ojo, mira) in VISTAS.items():
    if len(sys.argv[sys.argv.index("--") + 1:]) > 2 and k not in sys.argv[sys.argv.index("--") + 3:]: continue
    cam.location = ojo
    cam.rotation_euler = (Vector(mira) - Vector(ojo)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(SAL, k + ".png")
    bpy.ops.render.render(write_still=True); print("LISTO", k)
