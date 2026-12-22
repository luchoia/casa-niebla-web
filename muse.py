# Genera los clips entre fotos con Muse Video 2 (APIMart), cuadro inicial y final.
# Uso: APIMART_KEY=... python3 muse.py [números de clip, por defecto 1 a 6]
import base64, io, json, os, sys, time, uuid, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image

AQUI = Path(__file__).parent
SALIDA = AQUI / "fotos" / "muse"; SALIDA.mkdir(exist_ok=True)
KEY = os.environ["APIMART_KEY"].strip()
API = "https://api.apimart.ai/v1"
FOTOS = ["exterior", "entrada", "sala", "cocina", "dormitorio", "bano", "anochecer"]
BASE = " Steady gimbal camera, one continuous shot, no cuts, no people, photorealistic, consistent architecture."
PROMPTS = [
    "Smooth forward dolly walking along the stone path through the misty pine forest toward the black timber cabin, ending in a close view of the oak front door.",
    "Smooth forward camera move through the open doorway into the bright living room, revealing the curved boucle sofa and tall windows onto the misty forest.",
    "Smooth camera glide from the living room turning right into the kitchen, ending facing the oak island under two rattan pendant lamps.",
    "Smooth camera glide from the kitchen along a glass-walled wooden hallway into the bedroom, ending facing the oak platform bed with the tall forest window on the left.",
    "Smooth camera move from the bedroom through a wide doorway into the bathroom, ending facing the white freestanding tub in front of the floor-to-ceiling window onto the misty forest.",
    "Smooth camera move toward the bathroom window and out into the forest, turning back to reveal the cabin from outside at blue hour with warm glowing windows.",
]

def data_url(nombre):
    b = io.BytesIO()
    Image.open(AQUI / "fotos" / f"{nombre}.png").convert("RGB").resize((1280, 720), Image.LANCZOS).save(b, "JPEG", quality=92)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()

def pedir(metodo, ruta, cuerpo=None):
    req = urllib.request.Request(API + ruta, method=metodo, data=json.dumps(cuerpo).encode() if cuerpo else None,
                                 headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json",
                                          "Idempotency-Key": str(uuid.uuid4())})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)

def clip(n):
    r = pedir("POST", "/videos/generations", {
        "model": "muse-video-2-ext", "prompt": PROMPTS[n - 1] + BASE,
        "negative_prompt": "people, text, watermark, cuts, warping, distortion, flicker",
        "generation_type": "first_last", "first_frame_image": data_url(FOTOS[n - 1]),
        "last_frame_image": data_url(FOTOS[n]), "duration": 5, "aspect_ratio": "16:9",
        "resolution": "720p", "generate_audio": False})
    tid = r["data"][0]["task_id"]; print(f"clip {n}: tarea {tid}", flush=True)
    while True:
        time.sleep(10)
        d = pedir("GET", f"/tasks/{tid}")["data"]
        if d["status"] == "completed":
            url = d["result"]["videos"][0]["url"][0]
            urllib.request.urlretrieve(url, SALIDA / f"clip-{n}.mp4"); print(f"clip {n}: listo", flush=True); return
        if d["status"] == "failed":
            print(f"clip {n}: falló: {d.get('error')}", flush=True); return

nums = [int(x) for x in sys.argv[1:]] or [1, 2, 3, 4, 5, 6]
with ThreadPoolExecutor(4) as ex:
    list(ex.map(clip, nums))
