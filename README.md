# Casa Niebla · web de recorrido

Una web donde bajas con el scroll y caminas por una casa: del bosque a la puerta, de la sala a la cocina, del dormitorio al baño, hasta el anochecer.

Hecha con Claude Code, fotos IA y clips de video IA. HTML, CSS y JavaScript, sin frameworks.

![Recorrido: dormitorio](capturas/tour-dormitorio.jpg)

## Qué trae

- **La casa** (`index.html`): el recorrido con scroll. El video avanza cuadro por cuadro con tu dedo o tu rueda.
- **Interiores** (`interiores.html`): cada espacio con foto, metros y materiales.
- **Plano** (`plano.html`): una maqueta 3D que giras con el mouse (Three.js).
- **Ubicación** (`ubicacion.html`): un mapa topográfico hecho con código y un formulario que agenda la visita por WhatsApp.
- Un menú común con transiciones entre páginas.

![Plano 3D](capturas/maqueta3d-general.jpg)
![Ubicación](capturas/ubicacion-mapa.jpg)

## Verla en tu compu

```bash
git clone https://github.com/luchoia/casa-niebla-web
cd casa-niebla-web
python3 -m http.server 8787
```

Abre http://localhost:8787 en Chrome.

## Hacer la tuya con Claude Code

La carpeta `skill/pagina-recorrido` es una skill. Le enseña a Claude Code a hacer una web como esta para tu propio lugar: tu casa, tu cabaña de Airbnb, el hotel o el restaurante de un cliente.

1. Copia la skill:
   ```bash
   cp -r skill/pagina-recorrido ~/.claude/skills/
   ```
2. Abre Claude Code en una carpeta nueva y pídele: *"Hazme una web de recorrido como Casa Niebla para mi cabaña"*.

Claude te pregunta los espacios, los datos y el WhatsApp. Después genera las fotos, los clips y las 4 páginas.

## Cómo se hizo

| Parte | Herramienta |
|---|---|
| Fotos de cada espacio (`fotos/`) | Generador de imágenes de Codex (`$imagegen`) |
| Clips entre fotos (`assets/clip-*.mp4`) | Muse Video 2 en APIMart, con cuadro inicial y final: `muse.py` |
| Clips gratis de prueba | `hacer_clips.py`: acercamiento y fundido, sin IA |
| Recorrido con scroll | Motor de Alpine Tower Ride (licencia MIT) |
| Maqueta 3D | Escena de Blender (`blender/`) exportada a `.glb` y vista con Three.js |
| Mapa de ubicación | Curvas de nivel calculadas en el navegador (marching squares) |

Para generar clips con Muse necesitas tu propia llave de APIMart. Cada clip gasta créditos:

```bash
APIMART_KEY="tu-llave" python3 muse.py 4   # rehace solo el clip 4
```

## Datos de ejemplo

Casa Niebla no existe. Los metros, los lugares cercanos y los tiempos son de ejemplo. Antes de usar la plantilla con un cliente, cambia todo por datos reales.

## Créditos y licencias

- Motor del recorrido: Alpine Tower Ride de MotionSites, licencia MIT (`LICENSE-alpine-tower-ride.txt`).
- Modelos 3D, texturas y cielo de la maqueta: [Poly Haven](https://polyhaven.com), CC0.
- La maqueta del repo no trae el sofá, el sillón ni las lámparas de BlenderKit, porque su licencia no permite repartirlos. `blender/bajar_blenderkit.py` los baja en tu compu.
- Fuentes: Playfair Display y Montserrat (SIL Open Font License).

Hecho por **Lucho Code**.
