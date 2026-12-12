"""Rompe a propósito SOLO lo que cambia la revisión 2 (la música) y comprueba que validar_v2.py lo rechaza. Escribe solo en una carpeta temporal.
Uso: VISTA_V2=<vista-v2 compilado> /usr/bin/python3 -I -S probar_validador_musica.py"""
import copy, json, os, subprocess, sys
import tempfile
TMP = tempfile.mkdtemp(prefix="validador-musica-")
V = os.path.expanduser("~/touchbar/mtmr/color/v2")
base = json.load(open(V + "/revisiones/rev-2/items-v2.json", encoding="utf-8"))
env = dict(os.environ)
if not env.get("VISTA_V2"):
    sys.exit("falta VISTA_V2=<programa compilado de herramientas/vista-v2.swift>")
def control(d): return next(x for x in d if x.get("title", "").endswith("Control ▸"))["items"]
def musica(d): return next(x for x in control(d) if x.get("title", "").endswith("Música ▸"))["items"]
def prog_principal(d): return d[-1]
def prog_panel(d): return musica(d)[-1]
def m1(d): prog_panel(d)["width"] += 10
def m2(d): prog_panel(d)["width"] -= 10
def m3(d): prog_principal(d)["width"] -= 10
def m4(d): prog_principal(d)["refreshInterval"] = 0.2
def m5(d): d[8].pop("image", None); d[8]["title"] = "🔙"          # el botón de −10 de la barra principal sin ícono y con solo un emoji
def m6(d): musica(d)[3]["actions"][0]["shellArguments"][2] = "-9"   # el botón −30 del panel llama otro número (se acepta: es un número válido; no debe fallar)
def m7(d): prog_principal(d)["source"]["inline"] = prog_principal(d)["source"]["inline"].replace("property tPregunta : missing value", "")   # sin la cuenta por reloj
def m8(d): musica(d)[2]["actions"][0]["shellArguments"][1] = "musica-saltar-todo"   # acción que no existe
def m9(d): del prog_principal(d)["width"]                                # el progreso sin width (MTMR lo encoge a su texto)
casos = [("progreso del panel se pasa 10 pt", m1, True), ("progreso del panel deja 10 pt de hueco", m2, True), ("progreso de la barra principal deja 10 pt de hueco", m3, True),
         ("progreso principal con refreshInterval 0.2 s", m4, True), ("−10 de la barra principal sin ícono y solo con emoji", m5, True),
         ("−30 del panel llama a musica-saltar con otro número (válido: no debe fallar)", m6, False),
         ("progreso sin la cuenta por reloj (property tPregunta)", m7, True), ("botón de salto con una acción que no existe", m8, True), ("progreso sin width", m9, True)]
malos = 0
for nombre, f, debe_fallar in casos:
    d = copy.deepcopy(base)
    f(d)
    ruta = TMP + "/musica-mutante.json"
    json.dump(d, open(ruta, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    r = subprocess.run(["/usr/bin/python3", "-I", "-S", V + "/herramientas/validar_v2.py", ruta, V + "/acciones.sh", V + "/escenario-vista.json"], capture_output=True, text=True, env=env)
    rechazado = r.returncode != 0
    ok = rechazado == debe_fallar
    primera = next((l for l in r.stdout.splitlines() if l.startswith("ERROR")), "")
    print("%s %-78s %s %s" % ("OK    " if ok else "FALLÓ ", nombre, "rechazado" if rechazado else "aceptado ", primera[:150]))
    malos += 0 if ok else 1
os.remove(TMP + "/musica-mutante.json")
os.rmdir(TMP)   # no deja carpetas temporales
print("%d de %d como se esperaba" % (len(casos) - malos, len(casos)))
sys.exit(1 if malos else 0)
