# Mide el último cuadro con movimiento de cada clip (después la cámara ya está quieta).
# Ese número va en FIN de index.html: el scroll termina el clip ahí y no gasta tiempo en cuadros quietos.
# Uso: python3 fin.py assets/clip-*.mp4   (necesita ffmpeg y Pillow)
import subprocess, sys
from PIL import Image, ImageChops, ImageStat

fines = []
for f in sys.argv[1:]:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", f, "-vf", "scale=160:90,format=gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    n = len(raw) // 14400
    v = [Image.frombytes("L", (160, 90), raw[i * 14400:(i + 1) * 14400]) for i in range(n)]
    d = [ImageStat.Stat(ImageChops.difference(v[i], v[i + 1])).mean[0] for i in range(n - 1)]
    # último cuadro que todavía se mueve más del 12 % del pico, más 4 cuadros de llegada suave
    fin = min(n - 1, max(i for i, x in enumerate(d) if x > max(d) * 0.12) + 5)
    fines.append(fin)
    print(f, n, "cuadros, fin", fin)
print("const FIN=[" + ",".join(map(str, fines)) + "];")
