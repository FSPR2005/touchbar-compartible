"""Saca del guion de progreso (con Spotify de mentira) los textos de los seis estados de las vistas previas y los guarda como JSON para vista-v2 chips.
Uso: /usr/bin/python3 -I -S estados_reales.py <guion .applescript> <carpeta de trabajo> <clave del botón, por ejemplo principal#12> <salida.json>"""
import os
import json, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "probar_progreso.py"), encoding="utf-8").read()
idx = src.index("# ---------------------------------------------------------------- 1.")
guion, trabajo, clave, salida = sys.argv[1:5]
sys.argv = ["x", guion, trabajo]
exec(compile(src[:idx], "probar_progreso_inicio", "exec"))
def texto(mundo):
    return correr(escenario(mundo, 0.7, 0.0))[0][2]     # un solo tick
estados = [
    texto(Mundo(4.0, 215, "A")),
    texto(Mundo(107.0, 215, "A")),
    texto(Mundo(107.0, 215, "A").en(0.0, "modo", "pausa")),
    texto(Mundo(211.0, 215, "A")),
    texto(Mundo().en(0.0, "modo", "cerrado")),
    texto(Mundo().en(0.0, "modo", "permiso")),
]
json.dump([{clave: {"titulo": t}} for t in estados], open(salida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for t in estados:
    print(repr(limpio(t)))
