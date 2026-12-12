"""Mide cuánto tarda en verse la canción nueva cuando la anterior termina sola (con reloj y Spotify de mentira; ver probar_progreso.py).
Uso: /usr/bin/python3 -I -S fin_de_cancion.py <guion .applescript de producción> <carpeta de trabajo>"""
import os
import sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "probar_progreso.py"), encoding="utf-8").read()
idx = src.index("# ---------------------------------------------------------------- 1.")
sys.argv = ["x", sys.argv[1], sys.argv[2]]
exec(compile(src[:idx], "probar_progreso_inicio", "exec"))
print("fin de una canción de 215 s que termina a los T s de reloj real (próxima pregunta por reloj a los 5, 10, 15 s...):")
peor = 0
for fin_r in (10.4, 11.2, 12.0, 13.5, 14.4):
    for frac in (0.0, 0.5):
        m = Mundo(215 - fin_r, 215, "A").en(fin_r, "pista", ("B", 262))
        filas = correr(escenario(m, 30, frac))
        # cuánto tiempo (real) muestra la canción vieja detenida al final, desde que termina hasta que aparece la nueva
        lat = None
        for f in filas:
            r = frac + 0.7 * (f[0] - 1)
            s = segundos(f[2])
            if r >= fin_r and s is not None and s < 30:
                lat = r - fin_r; break
        peor = max(peor, lat or 0)
        print("  termina a los %.1f s, fase %.1f: la canción nueva se ve a los %.1f s de haber terminado la vieja" % (fin_r, frac, lat if lat is not None else -1))
print("peor caso medido: %.1f s" % peor)
