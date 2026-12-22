#!/bin/zsh
# Maqueta web: exporta la casa desde Blender y la deja liviana para Three.js.
# Uso: ./maqueta.sh <carpeta salida> [publico]   → <salida>/casa.glb  (publico: sin modelos de BlenderKit)
set -e
SAL=${1:?carpeta de salida}; T=$(mktemp -d)
g(){ npx -y @gltf-transform/cli@4 "$@" 2>&1 | grep -v quantize | tail -3; }
/Applications/Blender.app/Contents/MacOS/Blender -b casa_niebla.blend -P exportar_glb.py -- $T/crudo.glb ${2:-} 2>&1 | grep -E "VEGETACION|OBJETOS|LISTO|Error"
g dedup $T/crudo.glb $T/1.glb
g draco $T/1.glb $SAL/casa.glb
/Applications/Blender.app/Contents/MacOS/Blender -b casa_niebla.blend -P hornear_suelo.py -- $T/suelo.png 2048 64 2>&1 | grep -E "LISTO|Error"
python3 -c "from PIL import Image;Image.open('$T/suelo.png').convert('RGB').save('$SAL/suelo.webp',quality=84,method=6)"
ls -la $SAL; rm -rf $T
