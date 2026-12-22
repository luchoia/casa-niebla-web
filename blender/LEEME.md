# Blender: la casa en 3D

Estos scripts arman la casa en Blender 5 desde cero y sacan la maqueta para `plano.html`. No hace falta abrir Blender a mano: todo corre en la terminal.

```bash
cd blender
python3 descargar_assets.py      # modelos, texturas y cielo CC0 de Poly Haven
python3 bajar_blenderkit.py sofa_curvo=bac5b260-bda1-4817-b85a-dadf779d2d14 sillon_william=a92955a6-6c86-4952-b860-b56bd47c3a33 lampara_arco=3905adec-efc8-4c27-bd14-bb5735d6578f colgante_ratan=1714f648-c401-4f56-bf1f-e4c136c03fe4
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P escena.py   # crea casa_niebla.blend
./maqueta.sh ../assets/maqueta          # casa.glb y suelo.webp para la web (8 a 10 min)
```

| Script | Qué hace |
|---|---|
| `escena.py` | Construye la casa, los muebles, el bosque y la luz. Guarda `casa_niebla.blend`. |
| `plano3d.py` | Quita techos y corta los muros a 2.2 m. Renderiza el plano y cada cuarto desde arriba. |
| `exportar_glb.py` | El mismo corte, pero exportado a `.glb` liviano para Three.js. |
| `hornear_suelo.py` | Renderiza el bosque desde arriba como textura del piso de la maqueta. |
| `maqueta.sh` | Corre los dos anteriores y comprime el modelo con Draco. Con `publico`, deja fuera BlenderKit. |
| `ref_cuartos.py` | Renders a la altura de los ojos, como referencia para las fotos IA. |

Los modelos de BlenderKit son gratis, pero su licencia no permite repartirlos. Bájalos en tu compu y no subas un `.glb` que los traiga a un repo público: usa `./maqueta.sh <salida> publico`.
