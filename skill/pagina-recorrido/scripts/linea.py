# Calcula la línea de tiempo de index.html para N fotos en orden.
# Uso: python3 linea.py exterior entrada sala cocina anochecer
# Cada foto ocupa 2.2 unidades de tiempo: entra, se queda quieta (parada) y el clip lleva a la siguiente.
import sys

fotos = sys.argv[1:]
n = len(fotos)
assert n >= 3, "hacen falta al menos 3 fotos: exterior, un espacio y el cierre"
X = [0, 2.2] + [round(2.2 * k - 0.2, 2) for k in range(2, n)]  # momento en que cada foto queda completa
ult = X[-1]
T_END = round(ult + 1.4, 2)
r = lambda v: round(v, 2)

K = [f" 0:[[0,1,1,0,0],[1.0,1,1,0,0],[1.8,1,1.35,0,0],[2.2,0,1.45,0,0]]"]
for k in range(1, n - 1):
    x, sig = X[k], X[k + 1]  # la foto se queda hasta que arranca el clip y se va cuando llega la siguiente
    K.append(f" {k}:[[{r(x-.4)},0,1.15,0,0],[{x},1,1,0,0],[{r(sig-1.2)},1,1,0,0],[{r(sig-.4)},1,1.3,0,0],[{sig},0,1.4,0,0]]")
K.append(f" {n-1}:[[{r(ult-.4)},0,1.15,0,0],[{ult},1,1,0,0],[{T_END},1,1,0,0]]")

spans = [[r(X[c] - 1.2), X[c]] for c in range(1, n)]
paradas = [0] + [r(X[k] + .3) for k in range(1, n - 1)] + [r(T_END - .4)]
cortes = [r(X[k + 1] - .6) for k in range(1, n - 1)]  # el riel y los guiones cambian de espacio aquí
nombres = [f.upper() for f in fotos]

print("// capas (una por foto, en este orden)")
for k, f in enumerate(fotos):
    print(f'  <div class="layer" data-k="{k}"><img alt="" src="assets/{f}.webp"></div>')
print(f'\n// guiones: {n} <i></i> dentro de #dashes')
print(f"\n#scroller{{height:{round(104 * T_END)}vh}}")
print(f"\nconst T_END={T_END};")
print("const K={\n" + ",\n".join(K) + "\n};")
print("\nconst CLIP_URLS=[" + ",".join(f'"assets/clip-{c}.mp4"' for c in range(1, n)) + "]...")
print("const SPANS=" + str(spans).replace(" ", "") + ";")
print(f"const HOLD_END={r(ult + .3)};")
print(f"const FIN=[...];  // {n-1} números, uno por clip: python3 fin.py assets/clip-*.mp4")
print("const PARADAS=" + str(paradas).replace(" ", "") + ";")
print(f"BOTON: {n} textos; el primero vacío y el último lleva al cierre. Escribe los nombres con tildes: BAÑO, no BANO")
print(f"\n// en drawFlight: const fade=t<{ult}?1:Math.max(0,1-(t-{ult})/0.3);")
print(f"// en mapPoint: (flightOn&&k!={n-1})")
print(f"// next, info y dashes se muestran con: t>=1.5&&t<{r(ult + .3)}")
st = "t<1.6?0:" + "".join(f"t<{c}?{i+1}:" for i, c in enumerate(cortes)) + f"{n-1}"
print(f"const st={st};")
lab = "t<1.5?['01','']:" + "".join(f"t<{c}?['{nombres[i+1]}','small']:" for i, c in enumerate(cortes)) + f"t<{r(ult+.3)}?['{nombres[-1]}','small']:['01','']"
print(f"const lab={lab};")
print(f"finale.classList.toggle('fin-on',t>={r(ult + .4)});")
print(f"// en irA: D2=P>{ult}?1800:1000")
print("\n// ventanas de las etiquetas .tag (data-in / data-out) por foto")
for k in range(1, n - 1):
    print(f"//   {fotos[k]}: data-k=\"{k}\" data-in=\"{r(X[k]+.05)}\" (segunda: {r(X[k]+.2)}) data-out=\"{r(X[k+1]-1.25)}\"")
print(f"\n// carga de clips: de 2 en 2 → loadClip(0..{n-2})")
