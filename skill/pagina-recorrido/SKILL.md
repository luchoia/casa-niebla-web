---
name: pagina-recorrido
description: Crea una web inmersiva de recorrido con scroll para un lugar real (casa, cabaña de Airbnb, hotel, restaurante, oficina, clínica, inmobiliaria), como la plantilla Casa Niebla. El scroll mueve un video entre fotos de cada espacio, con botones de parada, etiquetas de materiales, un menú común con transiciones entre páginas, una página de interiores, un mapa de ubicación con formulario a WhatsApp y una maqueta 3D opcional con Three.js. Úsala siempre que el usuario pida "una web como Casa Niebla", "un recorrido con scroll", "un tour virtual de mi negocio", "una landing inmersiva para una propiedad", "que al bajar se camine por la casa", "una web para vender o alquilar una casa o cabaña", o quiera mostrar un espacio físico con fotos y video IA, aunque no nombre la skill.
---

# Página de recorrido

Construyes una web de 4 páginas que lleva al visitante a caminar por un lugar real:

1. **La casa** (`index.html`): el scroll avanza un video entre fotos de cada espacio, de afuera hacia adentro.
2. **Interiores** (`interiores.html`): cada espacio con su foto, sus metros y sus materiales.
3. **Plano** (`plano.html`): una maqueta 3D que se gira con el mouse. Es opcional.
4. **Ubicación** (`ubicacion.html`): un mapa topográfico hecho con código, los lugares cercanos y un formulario que agenda la visita por WhatsApp.

No empieces de cero. La plantilla ya resuelve lo difícil: el motor que decodifica el video cuadro por cuadro, el menú con transiciones entre páginas y el mapa. Tu trabajo es cambiar contenido, fotos y clips.

## Paso 0: entiende el negocio

Antes de generar nada, pregunta lo que falte de esta lista. Con esto llenas todas las páginas:

- Nombre del lugar y una frase de lo que es ("Cabaña en el bosque", "Hotel boutique frente al mar").
- Los espacios en el orden en que alguien camina: exterior, entrada, sala, cocina, cuartos, baño, terraza. Entre 5 y 8 paradas funcionan bien.
- Para cada espacio: metros cuadrados y 2 o 3 materiales o detalles que se vean en la foto.
- Ubicación: 3 o 4 lugares cercanos con su tiempo ("Playa, 5 min a pie").
- Número de WhatsApp con código de país, sin `+` ni espacios.
- ¿Hay fotos reales del lugar? Si existen, úsalas. Una web que muestra el lugar real vende más y no promete algo que no existe.

No inventes cifras, precios ni direcciones. Si falta un dato, pon un ejemplo claro y dile al usuario dónde cambiarlo.

## Paso 1: copia la plantilla

```bash
git clone https://github.com/luchoia/casa-niebla-web mi-recorrido
cd mi-recorrido && python3 -m http.server 8787
```

Abre http://localhost:8787. Sirve siempre con un servidor: con `file://` el navegador bloquea la carga de los clips.

## Paso 2: las fotos

Cada parada es una foto 16:9 en `fotos/<nombre>.png`. La web usa la versión de `assets/<nombre>.webp` a 1920×1080.

Las fotos tienen que parecer del mismo lugar. Si cada foto cambia la luz o los materiales, el recorrido se siente falso. Para lograrlo:

- Usa la misma luz en todas (por ejemplo, mañana con niebla) y cambia a noche solo en la última, que es el cierre.
- Repite en cada prompt los mismos materiales: "roble claro, madera quemada negra, vidrio de piso a techo".
- Pon la cámara a la altura de los ojos, a unos 1.5 m, mirando hacia donde camina la persona.
- Pide "sin personas, sin texto, fotografía realista, 16:9".
- Si tienes una foto o un render del lugar, pásalo como referencia. Así el modelo copia la forma real.

Genera con la herramienta de imagen que tenga el usuario (por ejemplo, `$imagegen` de Codex o ChatGPT). Después convierte:

```bash
python3 -c "
from PIL import Image
for n in ['exterior','entrada','sala']:  # tus nombres
    Image.open(f'fotos/{n}.png').convert('RGB').resize((1920,1080),Image.LANCZOS).save(f'assets/{n}.webp',quality=84)"
```

Mira cada foto antes de seguir. Una foto mala hace un clip malo.

## Paso 3: los clips entre fotos

Cada clip va de la foto N a la foto N+1. Usa un modelo de video con **cuadro inicial y cuadro final**. Si el clip empieza o termina en otra imagen, se nota un salto en la parada.

Hay dos caminos:

- **Con IA (se ve real):** `muse.py` usa Muse Video 2 en APIMart, con 5 s a 720p. Cada clip gasta créditos: avísale al usuario cuántos clips vas a generar antes de correrlo. Edita `FOTOS` y `PROMPTS` en `muse.py` y corre `APIMART_KEY="..." python3 muse.py`. Los clips quedan en `fotos/muse/`; cópialos a `assets/clip-N.mp4`.
- **Gratis (provisional):** `hacer_clips.py` hace un acercamiento con fundido entre fotos, sin IA. Sirve para armar la web y probarla antes de gastar.

Patrón de prompt que funciona: un solo movimiento de cámara que nombra lo que se ve al final. Ejemplo: "Smooth camera glide from the kitchen along a glass hallway into the bedroom, ending facing the oak bed." Agrega siempre: "Steady gimbal camera, one continuous shot, no cuts, no people, photorealistic."

Revisa cada clip con una tira de cuadros antes de usarlo:

```bash
ffmpeg -loglevel error -y -i assets/clip-4.mp4 -vf "select='not(mod(n\,15))',scale=320:180,tile=8x1" -frames:v 1 tira.jpg
```

Después mide dónde para la cámara en cada clip. Ese número va en `FIN`:

```bash
python3 scripts/fin.py assets/clip-*.mp4
```

## Paso 4: conecta las paradas en `index.html`

La línea de tiempo usa números que dependen de cuántas fotos hay. No los calcules a mano: corre el script con tus fotos en orden y copia lo que imprime.

```bash
python3 scripts/linea.py exterior entrada sala cocina dormitorio bano anochecer
```

Lee `references/linea-de-tiempo.md`. Ahí está cada lugar de `index.html` que cambia y por qué. Lo que pones a mano:

- `BOTON`: el texto de cada botón ("IR A LA COCINA").
- Las etiquetas `.tag`: el texto y su punto en la foto (`data-u` y `data-v` van de 0 a 1, de izquierda a derecha y de arriba a abajo).
- El texto de abajo a la izquierda (`#info`) y el cierre (`#finale`).

## Paso 5: las otras páginas

Lee `references/paginas.md`. En resumen:

- **Interiores:** edita `ESPACIOS` y `MATERIALES`. Cada espacio enlaza a su parada (`p`) y a su cuarto del plano.
- **Ubicación:** edita `WHATSAPP`, `DATOS` y `LUGARES`. El mapa se dibuja solo con curvas de nivel.
- **Plano 3D:** necesita un modelo `.glb` del lugar. Sin modelo, quita la página del menú. No dejes una página rota.
- **Menú:** `assets/comun.js` lista las páginas en `PAGINAS`. Cada página repite el mismo `<nav class="main">`, con `class="on"` en el link actual. Así la transición entre páginas mantiene el menú quieto y desliza la raya dorada.

## Paso 6: estilo

Mantén un solo sistema en las 4 páginas. Eso hace que pasar de página a página se sienta como un solo lugar:

- Letras: Playfair Display para títulos y Montserrat para texto. Están en `assets/fuentes/`.
- Color de acento: `--oak` (#c9a27a) sobre fondo oscuro #141618.
- Títulos en mayúsculas con punto final ("LOS INTERIORES."). Arriba de cada título va una línea corta en serif ("Dos pabellones").
- Sin textos de ayuda debajo de los títulos. Cada título se explica solo.

Para otra marca, cambia `--oak` y las fuentes en `assets/comun.css` y en el `:root` de cada página.

## Paso 7: verifica

Prueba cada página en escritorio y móvil antes de decir que está lista:

```bash
node scripts/verificar.mjs http://localhost:8787/interiores.html capturas/
node scripts/verificar.mjs http://localhost:8787/interiores.html capturas/ movil
```

El script guarda capturas arriba, al bajar y con el menú abierto. También lista errores de consola y archivos 404. Mira las capturas. Revisa estos puntos:

- Cada parada del recorrido llega a su foto. El botón dice a dónde va la siguiente.
- Ningún texto tapa otro: nav, riel de puntos, etiquetas.
- El menú ☰ abre y cierra.
- El formulario arma el mensaje de WhatsApp con nombre, fecha y personas.

## Errores conocidos

- **El clip salta al llegar a la parada.** El cuadro final del clip no es la foto. Vuelve a generar con cuadro inicial y final, o ajusta `FIN` con `scripts/fin.py`.
- **La página muestra la versión vieja.** El navegador guarda los clips. Recarga con Cmd+Shift+R.
- **El recorrido se ve solo con fotos.** El navegador no tiene `VideoDecoder` (navegadores viejos). La web cae a fotos con zoom a propósito, así no se rompe.
- **Un modelo 3D de una tienda de assets.** Revisa su licencia antes de publicar el `.glb`. Muchos modelos "gratis" no permiten repartirlos. Los de Poly Haven son CC0 y sí se pueden compartir.
