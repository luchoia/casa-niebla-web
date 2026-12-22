# Línea de tiempo de `index.html`

El recorrido no usa el tiempo del reloj. Usa un tiempo `t` que sale del scroll: arriba `t = 0` y al final `t = T_END`. Todo lo que se ve depende de `t`: qué foto está, qué cuadro del clip se dibuja, qué botón aparece.

## Cómo se arma

Cada foto `k` tiene un momento `X[k]` en el que queda completa en pantalla:

```
foto 0 (exterior) ──clip 1──> foto 1 ──clip 2──> foto 2 ... ──clip N-1──> foto N-1 (cierre)
```

- Antes de `X[k]`, el clip `k` corre: el canvas dibuja sus cuadros según el scroll.
- En `X[k] + 0.3` está la **parada**: ahí frenan los botones.
- La foto se queda quieta hasta que arranca el clip siguiente. Ahí el canvas tapa la foto.
- La última foto es el cierre (`#finale`): el canvas se funde con ella y aparece el texto final.

`scripts/linea.py` calcula todos los números. Copia su salida en estos lugares de `index.html`:

| Qué | Dónde está | Por qué |
|---|---|---|
| Capas `.layer` | `<div id="stage">` | Una foto por parada, en orden. `data-k` es el índice. |
| Guiones | `<div class="dashes">` | Un `<i></i>` por foto. Marcan en qué espacio vas. |
| `#scroller{height}` | CSS | La altura del scroll. Unos 104 vh por unidad de `t`, para que cada tramo se sienta igual. |
| `T_END` y `K` | inicio del script | `K` dice opacidad y zoom de cada foto en cada momento. |
| `CLIP_URLS` | motor de clips | Un clip por tramo: `clip-1.mp4` va de la foto 0 a la 1. |
| `SPANS` y `HOLD_END` | motor de clips | Cuándo corre cada clip. Después de `HOLD_END` ya no se dibuja video. |
| `FIN` | motor de clips | El último cuadro con movimiento de cada clip (`scripts/fin.py`). |
| Carga de clips | `(async()=>{await Promise.all([loadClip(0),loadClip(1)]);...` | De 2 en 2, en orden. Así el primer tramo está listo rápido. |
| `fade` | `drawFlight` | El canvas se funde con la foto del cierre. |
| `k!=N` | `mapPoint` | La foto del cierre no está tapada por el canvas. |
| `PARADAS` y `BOTON` | después de `mapPoint` | Dónde frena cada botón y qué texto lleva. |
| `t<HOLD_END` (3 veces) | `render` | Muestran el botón, el texto de abajo y los guiones durante el recorrido. |
| `st` y `lab` | `render` | El guion activo y la palabra del riel derecho. |
| `fin-on` | `render` | Cuándo aparece el texto del cierre. |
| `D2=P>...` | `irA` | La llegada al cierre es más lenta (1.8 s) que a las otras paradas. |

## Etiquetas

Cada `.tag` señala un detalle en la foto:

```html
<div class="tag" data-k="4" data-u=".60" data-v=".62" data-in="8.65" data-out="9.55"><span>CAMA DE ROBLE</span><i></i><b></b></div>
```

- `data-k`: la foto.
- `data-u`, `data-v`: el punto del detalle, de 0 a 1 en la foto de 1920×1080. Mídelo en la foto, no lo adivines.
- `data-in`, `data-out`: cuándo aparece y cuándo se va. Usa los que da `linea.py`. Dos etiquetas por foto como máximo; con más, la foto se llena.

## Otras cosas del motor

- `?parada=N` en la URL entra caminando desde la parada anterior hasta la N. Interiores y el plano usan esto en "VER EN EL RECORRIDO".
- `?t=4.5` fija el tiempo. Sirve para capturas de prueba.
- Si el navegador no tiene `VideoDecoder`, el canvas no aparece y se ven solo las fotos con zoom. Es a propósito.
- Si `drawFlight` no tiene el cuadro exacto, dibuja el más cercano y lo repinta cuando llega el real. No lo cambies: sin eso, una parada puede quedarse con un cuadro viejo.
