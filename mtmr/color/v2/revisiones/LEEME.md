# Revisiones de la v2 (2026-10-24, actualizado a las 13:55)

- La raíz de `v2/` tiene la **revisión 1.1**: botones /clear y Cierre en Claudes, Control sin volumen ni brillo, barras llenas e íconos
  en lugar de emoji solos. Revisada; se aplica con `../actualizar-a-v2.sh --aplicar` (items-v2.json 3a72686a…).
  Ojo: `../DISENO-V2.md` y `../ENSAYO.md` de la raíz son borradores del ayudante D que ya describen la música; los buenos están en `rev-2/`.
- `rev-1.1/`: copia de la 1.1 que dejó el ayudante D.
- `rev-2/`: la **revisión 2** (música: tiempo y barra de avance en la barra principal; −30, −10, +10 y +30 en el panel Música; el título y el
  ecualizador pasan al panel). D la publicó a las 12:48 y se detuvo; el ayudante D2 la revisó y corrigió (13:27-13:48): items-v2.json
  2a627758…, actualizar-a-v2.sh 89d5df5f…, regresar-a-v1.sh 4e002b9d…; acciones.sh 70b66bbc… y sesion-claude.py 18148f80… son los mismos
  de la raíz. Se aplica desde la v1 o como actualización de la 1.1 con `rev-2/actualizar-a-v2.sh --aplicar`, y se regresa con
  `rev-2/regresar-a-v1.sh --aplicar` (el de la raíz se niega con la 2 puesta). Detalle y lo que falta probar en vivo: `rev-2/LEEME.md`.
