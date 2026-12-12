"""Rompe a propósito el preset de la v2 de varias maneras y comprueba que validar_v2.py rechaza cada una.
Uso: python3 -I -S probar_validador_v2.py <items-v2.json> <acciones.sh> <escenario.json> <validar_v2.py> <vista-v2>"""
import copy, json, os, subprocess, sys, tempfile
items_ruta, acc, esc, validador, vista = sys.argv[1:6]
base = json.load(open(items_ruta, encoding="utf-8"))
def principal(d, i): return d[i]
def claudes(d): return next(x for x in d if x.get("title", "").endswith("Claudes ▸"))["items"]
def control(d): return next(x for x in d if x.get("title", "").endswith("Control ▸"))["items"]
def capturas(d): return next(x for x in d if x.get("title", "").endswith("Capturas ▸"))["items"]
def mas(d): return next(x for x in control(d) if x.get("title") == "Más ▸")["items"]
def m_emoji_solo(d): claudes(d)[6]["title"] = "🧹"
def m_termina_emoji(d): mas(d)[7]["title"] = "Dormir 😴"
def m_se_pasa(d): claudes(d)[6]["width"] += 10
def m_hueco(d): capturas(d)[2]["width"] -= 10
def m_grupo_sin_width(d): del next(x for x in d if x.get("title", "").endswith("Claudes ▸"))["width"]
def m_ancho_chico(d): mas(d)[2]["width"] = 100
def m_accion_falsa(d): claudes(d)[6]["actions"][0]["shellArguments"][1] = "claude-borrar-todo"
def m_accion_otro_script(d): claudes(d)[6]["actions"][0]["shellArguments"][0] = "__CASA__/touchbar/mtmr/color/acciones.sh"
def m_intervalo(d): claudes(d)[2]["refreshInterval"] = 0.2
def m_vacio_con_width(d): s = claudes(d)[2]["source"]; s["inline"] = s["inline"].replace("return {\"libre\", \"vacio\"}", "return \"\"")
def m_sin_close(d): claudes(d).pop(1)
def m_salir_afuera(d): d.append({"type": "exitTouchbar", "title": "Salir", "width": 60, "align": "left"})
def m_ruta_externa(d): claudes(d)[2]["source"]["inline"] += "\n-- /Users/alguien/otra/carpeta"
casos = [("título solo con emoji", m_emoji_solo, True), ("título que termina en emoji", m_termina_emoji, True), ("se pasa del ancho (+10 pt)", m_se_pasa, True),
         ("queda hueco (−10 pt)", m_hueco, True), ("un ▸ sin width", m_grupo_sin_width, True), ("botón demasiado angosto (solo aviso de holgura; el hueco sí falla)", m_ancho_chico, True),
         ("acción que no existe en acciones.sh", m_accion_falsa, True), ("acción por el acciones.sh de la v1", m_accion_otro_script, True),
         ("refreshInterval de 0.2 s", m_intervalo, True), ("lugar que puede devolver texto vacío con width", m_vacio_con_width, True),
         ("panel sin ✕", m_sin_close, True), ("Salir fuera de Control > Más", m_salir_afuera, True), ("ruta fuera de touchbar/", m_ruta_externa, True)]
env = dict(os.environ, VISTA_V2=vista)
mal = 0
for nombre, f, debe_fallar in casos:
    d = copy.deepcopy(base)
    f(d)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(validador))) as carpeta:
        ruta = os.path.join(carpeta, "items.json")
        json.dump(d, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
        r = subprocess.run(["/usr/bin/nice", "-n", "15", "/usr/bin/python3", "-I", "-B", validador, ruta, acc, esc, "--permite-hueco", "control/musica"], capture_output=True, text=True, env=env)
    fallo = r.returncode != 0
    primera = next((l for l in r.stdout.splitlines() if l.startswith("ERROR")), "")
    print("%-70s %s  %s" % (nombre, "rechazado" if fallo else "ACEPTADO", primera[:110]))
    if fallo != debe_fallar:
        mal += 1
print("%d de %d variantes rotas fueron rechazadas" % (len(casos) - mal, len(casos)))
sys.exit(1 if mal else 0)
