"""Mide con AppKit (medir-glifos) el ancho de los 598 textos de un guion de progreso (una canción de 599 s, un segundo por vez) y de los mismos sin los espacios finos.
Uso: MEDIR_GLIFOS=<medir-glifos compilado> /usr/bin/python3 -I -S anchos_etiquetas.py <guion .applescript> <carpeta de trabajo>"""
import os
import subprocess, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "probar_progreso.py"), encoding="utf-8").read()
idx = src.index("# ---------------------------------------------------------------- 1.")
sys.argv = ["x", sys.argv[1], sys.argv[2]]
exec(compile(src[:idx], "probar_progreso_inicio", "exec"))
MEDIR = os.environ.get("MEDIR_GLIFOS") or sys.exit("falta MEDIR_GLIFOS=<programa compilado de herramientas/medir-glifos.swift>")
# una canción de 599 s que suena desde 0: un tick por segundo exacto; se mide el texto completo (la barra cambia de celdas llenas, pero cada celda mide lo mismo)
m = Mundo(0.0, 599, "A")
filas = correr(escenario(m, 598, 0.0, intervalo=1.0))
textos = [f[2] for f in filas]
ancho = {}
# se miden en tandas de 100 (argumentos de la línea de comandos)
for i in range(0, len(textos), 100):
    lote = textos[i:i + 100]
    r = subprocess.run([MEDIR] + lote, capture_output=True, text=True)
    for t, linea in zip(lote, r.stdout.strip().split("\n")):
        ancho[t] = float(linea.split("pt")[0])
anchos = [ancho[t] for t in textos]
import statistics
saltos = [abs(b - a) for a, b in zip(anchos, anchos[1:])]
print("textos medidos: %d; ancho mínimo %.3f pt, máximo %.3f pt, diferencia total %.3f pt" % (len(anchos), min(anchos), max(anchos), max(anchos) - min(anchos)))
print("cambio de un segundo al siguiente: máximo %.3f pt, promedio %.3f pt; centrado: se mueve la mitad: máximo %.3f pt" % (max(saltos), statistics.mean(saltos), max(saltos) / 2))
# el mismo conteo con las cifras sin compensar (texto plano m:ss + barra con 8 celdas)
plano = []
for i, t in enumerate(textos):
    s = limpio(t)
    plano.append(s.replace(" ", ""))
wp = []
for i in range(0, len(plano), 100):
    lote = plano[i:i + 100]
    r = subprocess.run([MEDIR] + lote, capture_output=True, text=True)
    wp += [float(l.split("pt")[0]) for l in r.stdout.strip().split("\n")]
sp = [abs(b - a) for a, b in zip(wp, wp[1:])]
print("SIN las compensaciones de espacio fino (mismos textos sin ellas): diferencia total %.3f pt; cambio máximo entre segundos %.3f pt (centrado: %.3f pt)" % (max(wp) - min(wp), max(sp), max(sp) / 2))
