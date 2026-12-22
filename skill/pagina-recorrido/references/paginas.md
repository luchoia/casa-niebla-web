# Las otras páginas

Todas comparten `assets/comun.css` (fuentes, transiciones y menú) y `assets/comun.js` (menú a pantalla completa y precarga). Cambia el contenido en los arreglos de arriba de cada script. No toques el HTML a mano si el arreglo ya lo genera.

## Menú y transiciones (`assets/comun.js`)

```js
const PAGINAS=[['La casa','index.html','assets/exterior.webp'],['Interiores','interiores.html','assets/sala.webp'], ...];
```

- Cada entrada es nombre, archivo y la foto que aparece al pasar el mouse en el menú ☰.
- Cada página tiene el mismo `<nav class="main">`, con los mismos links en el mismo orden. El link de la página actual lleva `class="on"`.
- La transición entre páginas usa View Transitions entre documentos. El menú se queda quieto y la raya dorada se desliza al link nuevo. Si cambias el nav en una página y no en las otras, la transición salta.
- Si quitas una página (por ejemplo, el plano), quítala de `PAGINAS` y del nav de las 4 páginas.

## Interiores (`interiores.html`)

```js
const ESPACIOS=[
  {k:'sala',n:'Sala',m2:48,foto:'sala',p:2,plano:'sala',t:'Un ventanal de piso a techo pone el bosque dentro de la sala.',chips:['Sofá curvo de bouclé','Ventanal al bosque','Techo de hinoki']},
];
const MATERIALES=[['roble','Roble de tablón','PISOS'], ...];
```

- `foto`: el nombre en `assets/` sin `.webp`. Usa la misma foto del recorrido.
- `p`: la parada del recorrido (1 = la primera después del exterior). Sin `p`, no sale "VER EN EL RECORRIDO".
- `plano`: el cuarto del plano 3D (`k` de `CUARTOS` en `plano.html`).
- `t`: una frase. Di qué se siente estar ahí, no una lista de cosas.
- `MATERIALES`: archivo de `assets/materiales/` (480 px, webp), nombre y dónde se usa. Para una muestra, recorta un pedazo plano de una foto o una textura CC0 de Poly Haven.
- Los metros de la portada salen de sumar `m2`. Pon metros reales.

## Ubicación (`ubicacion.html`)

```js
const WHATSAPP='573001234567';
const DATOS=[['1,2 ha','TERRENO'],['2.100 m','ALTITUD'],['25 min','AL PUEBLO']];
const LUGARES=[{n:'Laguna',t:'20 MIN A PIE',x:300,y:255,ruta:'M520 400C...'}, ...];
const CASA={x:520,y:400};
```

- `WHATSAPP`: código de país y número, sin `+`. Vacío, WhatsApp le pide al visitante elegir el contacto.
- El formulario arma este mensaje: "Hola, soy {nombre}. Quiero visitar {lugar} el {fecha}, con {n} personas." Cambia el nombre del lugar en el texto.
- El mapa mide 1000×750. `x`, `y` es la posición de cada lugar. `ruta` es un camino SVG desde la casa hasta el lugar.
- Un lugar con `borde:true` está fuera del mapa: sale como una flecha en el borde.
- `CERROS` da la forma del terreno: `[x, y, altura, ancho]`. Una altura negativa hace un valle o una laguna. Mueve los cerros para que el mapa se parezca al lugar real.
- Es un mapa ilustrado, no un mapa real. Si el cliente necesita la dirección exacta, agrega un link "CÓMO LLEGAR" a Google Maps con la dirección que te den.

## Plano 3D (`plano.html`)

Necesita `assets/maqueta/casa.glb` (el modelo), `suelo.webp` (el piso) y `cielo.hdr` (la luz).

- `CUARTOS`: un rectángulo por cuarto, en metros, en las coordenadas del modelo: `{k:'sala',r:[x0,y0,x1,y1],n:'Sala',p:2}`. Al hacer clic, la cámara vuela al cuarto. `p` enlaza al recorrido.
- El modelo sale de Blender con `blender/exportar_glb.py` y se comprime con `blender/maqueta.sh` (gltf-transform con Draco). Un modelo de 15 a 20 MB carga en unos 2 s en local.
- Antes de publicar un `.glb`, revisa la licencia de cada modelo que trae. Los modelos "royalty free" de tiendas casi nunca permiten repartirlos. `maqueta.sh <salida> publico` deja fuera los modelos de BlenderKit.
- Sin modelo 3D, quita la página. Un plano roto se ve peor que no tener plano.
