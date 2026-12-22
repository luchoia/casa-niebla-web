# Hace las fotos WebP y los clips provisionales (acercamiento + fundido) sin IA de video.
# ponytail: clips provisionales; se cambian por clips de video IA con el mismo nombre.
import subprocess
from pathlib import Path
from PIL import Image

AQUI = Path(__file__).parent
W, H, FPS, N = 1920, 1080, 25, 100
FOTOS = ["exterior", "entrada", "sala", "cocina", "anochecer"]
# punto (u, v) de cada foto hacia donde camina la cámara
FOCO = [(0.45, 0.55), (0.46, 0.50), (0.87, 0.50), (0.68, 0.47)]

img = [Image.open(AQUI / "fotos" / f"{n}.png").convert("RGB").resize((W, H), Image.LANCZOS) for n in FOTOS]
for n, im in zip(FOTOS, img):
    im.save(AQUI / "assets" / f"{n}.webp", quality=88)

def zoom(im, z, u, v):
    # recorte de tamaño W/z centrado en (u, v), sin salir del borde
    cw, ch = W / z, H / z
    x = min(max(u * W - cw / 2, 0), W - cw)
    y = min(max(v * H - ch / 2, 0), H - ch)
    return im.transform((W, H), Image.Transform.EXTENT, (x, y, x + cw, y + ch), Image.BICUBIC)

ease = lambda x: x * x * (3 - 2 * x)
for c, (u, v) in enumerate(FOCO):
    a, b = img[c], img[c + 1]
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow",
                           "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                           str(AQUI / "assets" / f"clip-{c + 1}.mp4")], stdin=subprocess.PIPE)
    for i in range(N):
        p = i / (N - 1)
        fa = zoom(a, 1 + 0.9 * ease(min(p / 0.75, 1)), u, v)          # A: entra hacia el foco
        fb = zoom(b, 1 + 0.25 * (1 - ease(max((p - 0.55) / 0.45, 0))), 0.5, 0.5)  # B: termina en 1.0
        k = min(max((p - 0.55) / 0.2, 0), 1)                          # fundido entre 55 % y 75 %
        ff.stdin.write(Image.blend(fa, fb, ease(k)).tobytes())
    ff.stdin.close(); ff.wait()
    print("clip", c + 1, "listo")
