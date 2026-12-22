# Descarga recursos CC0 de Poly Haven (texturas, modelos y HDRI) a blender/assets
import json, os, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
HDRI = {"misty_pines": "4k", "kloofendal_misty_morning_puresky": "4k"}
TEXTURAS = ["black_painted_planks", "smooth_concrete_floor", "white_plaster_rough_01",
            "hinoki_planks", "rosewood_veneer1", "slate_floor_02", "forest_ground_04",
            "forest_leaves_02", "wood_floor_deck", "rough_linen", "grey_stone_path",
            "metal_plate", "pine_bark", "concrete_floor_02", "dark_wood", "brown_leather",
            "wood_floor", "walnut_veneer", "oak_veneer_01", "beige_wall_001", "curly_teddy_natural",
            "hessian_230", "knitted_fleece", "forrest_ground_01", "forest_leaves_04", "mossy_rock",
            "smooth_concrete_floor", "terry_cloth", "black_walnut_veneer_01"]
MODELOS = ["fir_tree_01", "pine_tree_01", "fern_02", "rock_moss_set_01", "fir_sapling_medium",
           "tree_stump_01", "mid_century_lounge_chair", "modern_arm_chair_01",
           "modern_wooden_cabinet", "potted_plant_02", "potted_plant_04", "modern_ceiling_lamp_01",
           "Ottoman_01", "decorative_book_set_01", "ceramic_vase_02", "ceramic_vase_03",
           "wooden_bowl_01", "pachira_aquatica_01", "calathea_orbifolia_01", "desk_lamp_arm_01",
           "shrub_02", "planter_pot_clay",
           "ceramic_pot", "ceramic_vase_01", "ceramic_vase_04", "wooden_bowl_02", "carved_wooden_plate",
           "wooden_cutting_board", "wicker_basket_01", "food_apple_01", "croissant", "moss_01",
           "grass_medium_01", "grass_medium_02", "pine_roots", "dead_tree_trunk", "rock_moss_set_02",
           "boulder_01", "pine_sapling_medium", "dry_branches_medium_01", "nettle_plant", "potted_plant_01",
           "anthurium_botany_01", "fir_sapling", "tree_stump_02", "jug_01"]
MAPAS = ["Diffuse", "nor_gl", "Rough", "Displacement", "arm"]

def revisar(url):
    # solo los dos servidores de Poly Haven, por https, también en cada redirección
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" or (u.hostname or "").lower() not in ("api.polyhaven.com", "dl.polyhaven.org"):
        raise ValueError(f"descarga fuera de Poly Haven: {url}")

class Redireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        revisar(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

ABRIR = urllib.request.build_opener(Redireccion)

def get(url):
    revisar(url)
    with ABRIR.open(urllib.request.Request(url, headers={"User-Agent": "casa-niebla-build"})) as r:
        return r.read()

def guardar(url, ruta):
    # las rutas vienen de la API: solo se escribe dentro de assets/ (get revisa la URL)
    base = os.path.realpath(BASE)
    if os.path.commonpath([base, os.path.realpath(ruta)]) != base:
        raise ValueError(f"ruta fuera de assets/: {ruta}")
    if os.path.exists(ruta):
        return
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    data = get(url)
    with open(ruta, "wb") as f:
        f.write(data)

trabajos = []
for h, res in HDRI.items():
    info = json.loads(get(f"https://api.polyhaven.com/files/{h}"))
    trabajos.append((info["hdri"][res]["hdr"]["url"], f"{BASE}/hdri/{h}.hdr"))
for t in TEXTURAS:
    info = json.loads(get(f"https://api.polyhaven.com/files/{t}"))
    for m in MAPAS:
        if m in info and "2k" in info[m]:
            trabajos.append((info[m]["2k"]["jpg"]["url"], f"{BASE}/tex/{t}/{m}.jpg"))
for mo in MODELOS:
    info = json.loads(get(f"https://api.polyhaven.com/files/{mo}"))
    if "blend" not in info:
        print("sin blend:", mo); continue
    g = info["blend"]["1k"]["blend"]
    trabajos.append((g["url"], f"{BASE}/models/{mo}/{mo}.blend"))
    for rel, inc in g.get("include", {}).items():
        trabajos.append((inc["url"], f"{BASE}/models/{mo}/{rel}"))

with ThreadPoolExecutor(12) as ex:
    list(ex.map(lambda a: guardar(*a), trabajos))
print("listo", len(trabajos))
