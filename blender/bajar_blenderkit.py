# Baja modelos GRATIS de BlenderKit (sin cuenta) a assets/blenderkit/<nombre>/<nombre>.blend
# Uso: python3 bajar_blenderkit.py nombre=assetBaseId ...
import json, sys, os, uuid, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0"}
leer = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
DEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "blenderkit")
for par in sys.argv[1:]:
    nombre, base = par.split("=")
    ruta = os.path.join(DEST, nombre, nombre + ".blend")
    if os.path.exists(ruta):
        print("ya está", nombre); continue
    q = urllib.parse.urlencode({"query": f"asset_base_id:{base}"})
    r = json.loads(leer("https://www.blenderkit.com/api/v1/search/?" + q))["results"][0]
    assert r.get("isFree"), nombre + " no es gratis"
    f = next(f for f in r["files"] if f["fileType"] == "blend")
    info = json.loads(leer(f["downloadUrl"] + "?" + urllib.parse.urlencode({"scene_uuid": str(uuid.uuid4())})))
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    open(ruta, "wb").write(leer(info["filePath"]))
    print("bajado", nombre, r["name"], r.get("license"), os.path.getsize(ruta) // 1024, "KB")
