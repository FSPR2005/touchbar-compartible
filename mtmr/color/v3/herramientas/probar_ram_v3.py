#!/usr/bin/python3
"""Prueba la copia de la v3 de ram.py (DISENO-V3.md §10.1: 'Liberar' también cierra procesos que no se usan) con salidas FALSAS de ps,
lsof, launchctl y de los estados de Claude.

Uso: /usr/bin/python3 -B -I herramientas/probar_ram_v3.py [--carpeta <v3>] > registro/ram-pruebas.txt

Nada de esto toca procesos reales. Cada corrida de ram.py lleva variables RAM_SIMULAR_* (así nunca manda señales ni abre diálogos ni
muestra notificaciones) y va dentro de un gancho de auditoría de Python que corta y reporta cualquier llamada a os.kill u os.killpg
ANTES de que llegue al sistema; las pruebas en proceso reemplazan os.kill por una trampa. HOME, la carpeta del guardián
(RAM_ESTADO_DIR), los estados de Claude y la base del contador (TB_USO_DATOS) son de una carpeta temporal: nunca se toca datos/ ni
/tmp/claude-estado-*. Los nombres 'de la empresa' se arman al correr con los términos de uso/uso_nucleo.py (importado: su lista no
se copia aquí) y esta salida nunca imprime uno.

Comprueba:
  1. cada regla de candidato (huérfano de cada familia, sesión de Claude lista desde hace 12 h o más) y cada regla de 'nunca' (root,
     otro usuario, /System, /usr/libexec, /usr/sbin, /Applications y ~/Applications, caffeinate, MTMR y lo que lanza, el vigía, la
     alarma de swap, los hijos de una sesión de Claude viva, un huérfano en su carpeta, con terminal, launchd, shells interactivos,
     zombis), en proceso y en el informe de `ram.py basura`;
  2. las revisiones de 'no se usa' (CPU, TCP, edad, estado) y que un fallo de lsof, launchctl o ps nunca cuenta como 'nada';
  3. 'Liberar': la fila 'Cerrar procesos que no se usan (N, X MB)', la lista con los huérfanos marcados y las sesiones sin marcar, la
     segunda revisión (lo que usó CPU, abrió una conexión, cambió de pid, se fue, su sesión se usó o pasó al frente entre la lista y
     el cierre se salta y se avisa), SIGTERM solo a lo que pasa, la espera y lo que no se cerró;
  4. que nunca se manda SIGKILL ni se llega a os.kill en prueba (gancho de auditoría, trampa en proceso con pid reales, y el código
     fuente revisado con ast), y que el camino de verdad solo manda SIGTERM (con os.kill reemplazado por una grabadora);
  5. el contador: 'simulado: registrar.py [toque] [ram-limpiar.barra] [<app>] [ok|fallo]' y, con TB_USO_DATOS, la fila en una base
     de prueba;
  6. que sin procesos que ofrecer el título, `detalle`, `top` y `liberar` salen igual que en el original, y cuánto cuesta el título.
"""
import ast
import atexit
import contextlib
import importlib.util
import io
import json
import os
import re
import resource
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(AQUI)
TB = os.path.dirname(os.path.dirname(os.path.dirname(V3)))
ORIGINAL = os.path.join(TB, "scripts", "ram.py")
USO = os.path.join(TB, "uso")
PY = ["/usr/bin/python3", "-I", "-S", "-X", "pycache_prefix=" + os.path.expanduser("~/Library/Caches/com.apple.python")]
UID = os.getuid()
FASES = ("inicio", "lista", "cierre", "despues")
CLAUDE = "/usr/local/lib/claude-code/versiones/2.1.304/claude"
NODE = "/usr/local/bin/node"
PYTHON_CLT = "/Library/Developer/CommandLineTools/Library/Frameworks/Python3.framework/Versions/3.9/Resources/Python.app/Contents/MacOS/Python"
FT = "__CASA__/touchbar"
resultados = []
auditorias = []   # (argumentos, stderr) de cada corrida en la que el gancho vio os.kill u os.killpg
# Términos de empresa FICTICIOS para estas pruebas: la lista real vive en config-local.json, fuera del repo, y las pruebas nunca
# la leen (TB_USO_CONFIG apunta a este archivo temporal, también en los procesos que lanzan). El segundo lleva un espacio.
TERMINOS_PRUEBA = ["contoso", "acme corp", "acmecorp", "globex", "initech", "chrome-trabajo"]
_CONFIG_PRUEBA = tempfile.NamedTemporaryFile("w", suffix=".json", prefix="config-prueba-", delete=False, encoding="utf-8")
json.dump({"empresa": TERMINOS_PRUEBA}, _CONFIG_PRUEBA)
_CONFIG_PRUEBA.close()
os.environ["TB_USO_CONFIG"] = _CONFIG_PRUEBA.name
atexit.register(os.unlink, _CONFIG_PRUEBA.name)

spec = importlib.util.spec_from_file_location("uso_nucleo", os.path.join(USO, "uso_nucleo.py"))
nucleo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nucleo)
TERMINOS = list(nucleo.EMPRESA)

# El gancho de auditoría: corre ram.py como __main__ y corta cualquier os.kill / os.killpg antes de que llegue al sistema.
ENVOLTURA = r'''
import runpy, sys
def gancho(evento, argumentos):
    if evento in ("os.kill", "os.killpg", "signal.pthread_kill"):
        sys.stderr.write("AUDITORIA: %s %r\n" % (evento, argumentos))
        sys.stderr.flush()
        raise RuntimeError("la prueba no deja llamar a " + evento)
sys.addaudithook(gancho)
ruta = sys.argv[1]
sys.argv = sys.argv[1:]
runpy.run_path(ruta, run_name="__main__")
'''


def seguro(texto):
    return "<texto que menciona un término de la empresa: no se imprime>" if nucleo.menciona_empresa(texto) else texto


def chequea(nombre, condicion, detalle=""):
    resultados.append((bool(condicion), nombre, seguro(str(detalle))[:1500]))


def esperar_carga(antes_de):
    """La Mac tiene 8 GB y hoy se atascó: si la carga del último minuto pasa de 8, espera (hasta 10 min)."""
    for _ in range(40):
        carga = os.getloadavg()[0]
        if carga <= 8:
            print("carga %.2f antes de %s" % (carga, antes_de))
            return
        print("carga %.2f (más de 8): espero 15 s antes de %s" % (carga, antes_de))
        time.sleep(15)


# ------------------------------------------------------------------------------------------------ datos falsos
def etime(segundos):
    s = int(segundos)
    d, r = divmod(s, 86400)
    h, r = divmod(r, 3600)
    m, r = divmod(r, 60)
    if d:
        return "%02d-%02d:%02d:%02d" % (d, h, m, r)
    if h:
        return "%02d:%02d:%02d" % (h, m, r)
    return "%02d:%02d" % (m, r)


def tiempo_cpu(segundos):
    m, r = divmod(round(segundos * 100) / 100.0, 60)
    return "%d:%05.2f" % (m, r)


class Sim:
    """Un proceso simulado. `edad` y `cpu` son los de la fase inicio; la edad sube 5 s por fase. `cpu_en`, `args_en` y `edad_en`
    cambian lo que se ve desde esa fase en adelante; `fases` dice en qué fases existe."""

    def __init__(self, pid, args, ppid=1, uid=UID, tty="??", stat="Ss", edad=3 * 3600, cpu=1.0, mb=50, fases=FASES,
                 cpu_en=None, args_en=None, edad_en=None):
        self.pid, self.args, self.ppid, self.uid, self.tty, self.stat = pid, args, ppid, uid, tty, stat
        self.edad, self.cpu, self.mb, self.fases = edad, cpu, mb, fases
        self.cpu_en, self.args_en, self.edad_en = cpu_en or {}, args_en or {}, edad_en or {}

    def linea(self, fase):
        i = FASES.index(fase)
        cpu, args, edad = self.cpu, self.args, self.edad + 5 * i
        for f in FASES[:i + 1]:
            cpu = self.cpu_en.get(f, cpu)
            args = self.args_en.get(f, args)
            if f in self.edad_en:
                edad = self.edad_en[f] + 5 * (i - FASES.index(f))
        return "%5d %5d %5d %-8s %-4s %11s %10s %7d %s" % (self.pid, self.ppid, self.uid, self.tty, self.stat, etime(edad),
                                                          tiempo_cpu(cpu), self.mb * 1024, args)


def escribir(ruta, lineas):
    with open(ruta, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    return ruta


def escribir_ps(ruta, procesos, launchd=(), legacy=(), fallas=None):
    fallas = fallas or {}
    lineas = list(legacy)
    for fase in FASES:
        lineas.append("#ps " + fase)
        if fase in fallas:
            lineas.append("!falla " + fallas[fase])
            continue
        lineas += [p.linea(fase) for p in procesos if fase in p.fases]
    lineas.append("#launchd")
    if "launchd" in fallas:
        lineas.append("!falla " + fallas["launchd"])
    lineas += [str(pid) for pid in launchd]
    return escribir(ruta, lineas)


def escribir_lsof(ruta, tcp=None, cwd=None, fallas=None):
    tcp, cwd, fallas = tcp or {}, cwd or {}, fallas or {}
    lineas = []
    for fase in ("inicio", "lista", "cierre"):
        lineas.append("#tcp " + fase)
        if "tcp " + fase in fallas:
            lineas.append("!falla " + fallas["tcp " + fase])
            continue
        for pid, n in sorted(tcp.get(fase, {}).items()):
            lineas += ["p%d" % pid] + ["f%d" % (20 + k) for k in range(n)]
    lineas.append("#cwd")
    if "cwd" in fallas:
        lineas.append("!falla " + fallas["cwd"])
    for pid, carpeta in sorted(cwd.items()):
        lineas += ["p%d" % pid, "fcwd", "n" + carpeta]
    return escribir(ruta, lineas)


def escribir_estados(carpeta, sesiones):
    """sesiones: [(pid, tty, estado, horas atrás, carpeta de la sesión, ámbito)]; la hora del archivo también se pone (cuenta)."""
    assert not carpeta.startswith("/tmp/claude-estado"), "las pruebas nunca escriben en los estados reales"
    os.makedirs(carpeta, exist_ok=True)
    ahora = time.time()
    for pid, tty, estado, horas, nombre, ambito in sesiones:
        t = int(ahora - horas * 3600)
        ruta = os.path.join(carpeta, "%08x-0000-4000-8000-%012x.json" % (pid, pid))
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump({"estado": estado, "pid": pid, "tty": tty, "carpeta": nombre, "ambito": ambito, "desde": t,
                       "actualizado": t, "pide": ""}, f, ensure_ascii=False)
        os.utime(ruta, (t, t))
    return carpeta


def escribir_apps(ruta, apps):
    """apps: [(nombre, bundle id, ruta del .app, pid, tipo)] como los imprime `lsappinfo list`."""
    lineas = []
    for i, (nombre, ident, bundle, pid, tipo) in enumerate(apps, 1):
        lineas += [' %d) "%s" ASN:0x0-0x%x:' % (i, nombre, 1000 + i), '    bundleID="%s"' % ident, '    bundle path="%s"' % bundle,
                   '    pid = %d type="%s" flavor=3' % (pid, tipo)]
    return escribir(ruta, lineas)


APPS = [("Terminal", "com.apple.Terminal", "/System/Applications/Utilities/Terminal.app", 1246, "Foreground"),
        ("Google Chrome", "com.google.Chrome", "/Applications/Google Chrome.app", 1300, "Foreground"),
        ("Spotify", "com.spotify.client", "/Applications/Spotify.app", 1400, "Foreground"),
        ("Finder", "com.apple.finder", "/System/Library/CoreServices/Finder.app", 500, "Foreground")]
LEGACY = ["512000 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
          "256000 /Applications/Google Chrome.app/Contents/Frameworks/Google Chrome Framework.framework/Helpers/Google Chrome Helper.app/Contents/MacOS/Google Chrome Helper",
          "300000 /Applications/Spotify.app/Contents/MacOS/Spotify",
          "150000 /usr/local/lib/claude-code/versiones/2.1.304/claude",
          "90000 /System/Library/CoreServices/Finder.app/Contents/MacOS/Finder"]


# ------------------------------------------------------------------------------------------------ correr ram.py
def entorno(tmp, **extra):
    env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": os.path.join(tmp, "home"), "RAM_ESTADO_DIR": os.path.join(tmp, "guardian"),
           "RAM_SIMULAR_NOTIFICACION": "1", "TB_USO_CONFIG": os.environ["TB_USO_CONFIG"]}
    env.update({k: v for k, v in extra.items() if v is not None})
    return env


def correr_ram(script, argumentos, env):
    """Corre ram.py dentro del gancho de auditoría (sin límite de tiempo: la prueba nunca le manda señales a lo que lanza)."""
    r = subprocess.run(PY + ["-c", ENVOLTURA, script] + argumentos, capture_output=True, env=env)
    salida, error = r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
    if "AUDITORIA:" in error:
        auditorias.append((argumentos, error))
    return salida, error, r.returncode


def cargar_ram(ruta):
    especificacion = importlib.util.spec_from_file_location("ram_v3_prueba", ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


class Captura:
    def __init__(self):
        self.bytes = io.BytesIO()
        self.texto = io.TextIOWrapper(self.bytes, encoding="utf-8", write_through=True)
        self.errores = io.StringIO()

    def salida(self):
        return self.bytes.getvalue().decode("utf-8", "replace")


@contextlib.contextmanager
def en_proceso(ram, env):
    """Corre código de ram.py en este proceso con ese entorno (y sus cachés en cero), capturando lo que escribe."""
    guardado, viejo_out, viejo_err = dict(os.environ), sys.stdout, sys.stderr
    os.environ.clear()
    os.environ.update(env)
    ram._bloques.clear()
    del ram._reloj[:]
    captura = Captura()
    sys.stdout, sys.stderr = captura.texto, captura.errores
    try:
        yield captura
    finally:
        sys.stdout, sys.stderr = viejo_out, viejo_err
        os.environ.clear()
        os.environ.update(guardado)


@contextlib.contextmanager
def trampa_kill(registro, grabar=False):
    """Reemplaza os.kill y os.killpg: anota cada llamada. Sin `grabar` la corta con un error; con `grabar` solo la anota. En ningún
    caso llega al sistema."""
    viejo_kill, viejo_killpg = os.kill, os.killpg

    def falso_kill(pid, senal):
        registro.append(("kill", pid, senal))
        if not grabar:
            raise AssertionError("os.kill(%r, %r) en una prueba" % (pid, senal))

    def falso_killpg(grupo, senal):
        registro.append(("killpg", grupo, senal))
        raise AssertionError("os.killpg en una prueba")

    os.kill, os.killpg = falso_kill, falso_killpg
    try:
        yield
    finally:
        os.kill, os.killpg = viejo_kill, viejo_killpg


# ------------------------------------------------------------------------------------------------ leer el informe de basura
def leer_basura(texto):
    """{candidatos: {pid: [familia, veredicto, revisiones]}, grupos: {texto del motivo: [(familia, pid)]}, sesiones: {pid: (etiqueta, dice)}}."""
    candidatos, grupos, sesiones, actual = {}, {}, {}, None
    for linea in texto.splitlines():
        m = re.match(r"^  pid (\d+) · (\S+) · ", linea)
        if m:
            actual = int(m.group(1))
            candidatos[actual] = [m.group(2), "", ""]
            continue
        if actual is not None and linea.startswith("      ") and "  →  " in linea:
            candidatos[actual][2], candidatos[actual][1] = linea.strip().split("  →  ", 1)
            actual = None
            continue
        m = re.match(r"^  (ttys\d+) · (.+?) · pid (\d+) · .* → (.+)$", linea)
        if m:
            sesiones[int(m.group(3))] = (m.group(2), m.group(4), linea)
            continue
        m = re.match(r"^  (.+) \((\d+)\): (.+?)( y \d+ más)?$", linea)
        if m:
            grupos[m.group(1)] = [(fam, int(pid)) for fam, pid in re.findall(r"(\S+) (\d+)", m.group(3))]
    return {"candidatos": candidatos, "grupos": grupos, "sesiones": sesiones}


# ------------------------------------------------------------------------------------------------ escenario: reglas
def escenario_reglas(tmp):
    """Un poco de todo: un candidato de cada familia, cada regla de 'nunca', las revisiones que fallan y sesiones de cada tipo."""
    home = os.path.join(tmp, "home")
    viejo, vivo = "/Users/x/viejo", "/Users/x/proyecto-vivo"
    t0, t1, t2 = TERMINOS[0], TERMINOS[1], TERMINOS[2]
    p = [
        # una sesión de Claude viva (trabajando) con sus hijos
        Sim(999, "login -pf x", ppid=1, tty="ttys002"),
        Sim(1099, "-zsh", ppid=999, tty="ttys002", edad=2 * 86400),
        Sim(1100, CLAUDE, ppid=1099, tty="ttys002", stat="S+", edad=2 * 86400, mb=400),
        Sim(1101, "/bin/zsh -c source x && eval 'npm run dev'", ppid=1100),
        Sim(1102, NODE + " " + vivo + "/node_modules/.bin/vite", ppid=1101),
        Sim(1103, "/usr/bin/caffeinate -i -t 300", ppid=1100, tty="ttys002"),
        # huérfanos de cada familia (candidatos)
        Sim(2001, NODE + " " + viejo + "/server.js", mb=80),
        Sim(2002, PYTHON_CLT + " " + viejo + "/tarea.py", mb=40),
        Sim(2003, "/opt/homebrew/bin/ffmpeg -i entrada.mov salida.mp4"),
        Sim(2004, "/bin/sh -c sleep 9999"),
        Sim(2005, "/bin/bash " + viejo + "/correr.sh"),
        Sim(2006, "/bin/zsh " + viejo + "/tarea.zsh"),
        Sim(2007, '/usr/bin/osascript -e display dialog "hola"'),
        Sim(2008, "/bin/sleep 86400", mb=20),
        Sim(2009, "/usr/bin/tail -f " + viejo + "/registro.log"),
        Sim(2010, "/usr/local/bin/npm run dev"),
        Sim(2011, "/usr/local/bin/npx serve"),
        Sim(2012, "/Users/x/.local/bin/uv run app.py"),
        Sim(2013, "/Users/x/.bun/bin/bun run index.ts"),
        Sim(2014, "/opt/homebrew/bin/deno run main.ts"),
        Sim(2015, CLAUDE + " -p resumen"),
        Sim(2016, NODE + " /usr/local/lib/node_modules/npm/bin/npm-cli.js run build"),
        Sim(2017, "/usr/local/bin/redis-server *:6379"),                                    # no es de una familia de trabajo
        Sim(2020, NODE + " /Users/x/%s-tools/sync.js" % t1),                               # sus argumentos son de la empresa
        Sim(2021, "/usr/bin/python3 limpiar.py"),                                           # su carpeta es de la empresa
        # sesiones de Claude
        Sim(3001, CLAUDE, ppid=999, tty="ttys009", stat="S+", edad=3 * 86400, mb=300),    # lista hace 13 h: candidata
        Sim(3011, CLAUDE, ppid=999, tty="ttys010", stat="S+", edad=86400, cpu_en={"lista": 1.15}),   # trabajando (y gasta CPU)
        Sim(3021, CLAUDE, ppid=999, tty="ttys011", stat="S+", edad=86400),                 # lista hace 3 h
        Sim(3031, CLAUDE, ppid=999, tty="ttys012", stat="S+", edad=86400),                 # sin archivo de estado
        Sim(3041, CLAUDE, ppid=999, tty="ttys013", stat="S+", edad=86400),                 # su archivo dice otra tty
        Sim(3051, CLAUDE, ppid=999, tty="ttys014", stat="S+", edad=86400),                 # te necesita (hace 20 h)
        Sim(3061, CLAUDE, ppid=999, tty="ttys015", stat="S+", edad=86400, mb=250),         # carpeta de la empresa, lista hace 14 h
        Sim(3071, CLAUDE, ppid=999, tty="ttys016", stat="S+", edad=86400),                 # ámbito 'empresa', trabajando
        # nunca
        Sim(4001, NODE + " /root/x.js", uid=0),
        Sim(4002, PYTHON_CLT + " y.py", uid=502),
        Sim(4003, "/System/Library/PrivateFrameworks/Prueba.framework/Versions/A/Resources/node x.js"),
        Sim(4004, "/usr/libexec/prueba/python3 x.py"),
        Sim(4005, "/usr/sbin/bash x.sh"),
        Sim(4006, "/Applications/Editor.app/Contents/Resources/node x.js"),
        Sim(4007, home + "/Applications/Otra.app/Contents/MacOS/python3 x.py"),
        Sim(4008, "/usr/bin/caffeinate -i -s"),
        Sim(4010, "/Applications/MTMR.app/Contents/MacOS/MTMR", mb=120),
        Sim(4011, "/bin/sh " + FT + "/mtmr/color/v3/acciones.sh ranura 3 barra", ppid=4010),
        Sim(4012, '/usr/bin/osascript -e tell application "System Events"', ppid=4011),
        Sim(4013, "/usr/bin/python3 -I -S " + FT + "/uso/registrar.py toque x - ok"),
        Sim(4020, "/bin/sh " + FT + "/instalador/siempre/vigia-mtmr.sh"),
        Sim(4021, "/bin/sleep 5", ppid=4020),
        Sim(4030, "/bin/zsh " + FT + "/swap/aviso-swap.sh"),
        Sim(4031, "/usr/bin/tail -n 3 /x/registro.csv", ppid=4030),
        Sim(4040, NODE + " " + vivo + "/server.js"),                                       # huérfano dentro de la carpeta de 1100
        Sim(4041, "/usr/bin/python3 -B -I herramientas/probar_algo.py"),                    # huérfano dentro de la carpeta de la Touch Bar
        Sim(4049, "-zsh", ppid=999, tty="ttys005"),
        Sim(4050, NODE + " repl.js", ppid=4049, tty="ttys005"),
        Sim(4060, "/opt/homebrew/bin/python3 servicio.py"),                                 # lo lanzó launchd
        Sim(4070, "-zsh"),
        Sim(4071, "/bin/zsh -i"),
        Sim(4072, "/bin/bash -l -c x"),
        Sim(4080, NODE + " muerto.js", stat="Z"),
        Sim(4089, "/opt/homebrew/bin/python3 jefe.py"),                                     # lo lanzó launchd
        Sim(4090, NODE + " trabajador.js", ppid=4089),                                      # su padre sigue vivo
        # candidatos que no pasan las revisiones
        Sim(5001, NODE + " " + viejo + "/cpu.js", cpu_en={"lista": 1.2}),                  # usa CPU entre inicio y lista
        Sim(5002, NODE + " " + viejo + "/red.js"),                                          # conexiones TCP
        Sim(5003, "/bin/sleep 30", edad=300),                                               # 5 min
        Sim(5004, PYTHON_CLT + " " + viejo + "/se-va.py", fases=("inicio",)),              # se va antes de la lista
        Sim(5005, NODE + " " + viejo + "/reusado.js", args_en={"lista": NODE + " otro.js"}, edad_en={"lista": 3}),  # pid reusado
    ]
    estados = [(1100, "ttys002", "trabajando", 0.01, "proyecto-vivo", "personal"),
               (3001, "ttys009", "listo", 13, "notas", "personal-separado"),
               (3011, "ttys010", "trabajando", 0.02, "otra", "personal"),
               (3021, "ttys011", "listo", 3, "otra", "personal"),
               (3041, "ttys099", "listo", 30, "otra", "personal"),
               (3051, "ttys014", "te-necesita", 20, "otra", "personal"),
               (3061, "ttys015", "listo", 14, "%s-contexto" % t0, "personal-separado"),
               (3071, "ttys016", "trabajando", 0.05, "carpeta-neutra", "empresa")]
    cwd = {pid: viejo for pid in list(range(2001, 2017)) + [2017, 2020, 5001, 5002, 5003, 5004, 5005, 4070, 4071, 4072]}
    cwd.update({1100: vivo, 4040: vivo + "/api", 4041: FT + "/mtmr/color/v3", 2021: "/Users/x/%s/scripts" % t2})
    return p, estados, cwd, [4020, 4030, 4060, 4089]


ESPERADO_REGLAS = {
    999: ("fuera", "familia"), 1099: ("nunca", "terminal"), 1100: ("fuera", "sesion-ocupada"), 1101: ("nunca", "hijo-claude"),
    1102: ("nunca", "hijo-claude"), 1103: ("nunca", "caffeinate"),
    2017: ("fuera", "familia"),
    3001: ("sesion", ""), 3011: ("fuera", "sesion-ocupada"), 3021: ("fuera", "sesion-reciente"), 3031: ("fuera", "sesion-sin-estado"),
    3041: ("fuera", "sesion-sin-estado"), 3051: ("fuera", "sesion-ocupada"), 3061: ("sesion", ""), 3071: ("fuera", "sesion-ocupada"),
    4003: ("nunca", "sistema"), 4004: ("nunca", "sistema"), 4005: ("nunca", "sistema"), 4006: ("nunca", "app"), 4007: ("nunca", "app"),
    4008: ("nunca", "caffeinate"), 4010: ("nunca", "touchbar"), 4011: ("nunca", "touchbar"), 4012: ("nunca", "touchbar"),
    4013: ("nunca", "touchbar"), 4020: ("nunca", "vigia"), 4021: ("nunca", "vigia"), 4030: ("nunca", "alarma"), 4031: ("nunca", "alarma"),
    4040: ("nunca", "carpeta-claude"), 4041: ("nunca", "carpeta-touchbar"), 4049: ("nunca", "terminal"), 4050: ("nunca", "terminal"), 4060: ("nunca", "launchd"),
    4070: ("nunca", "interactivo"), 4071: ("nunca", "interactivo"), 4072: ("nunca", "interactivo"), 4080: ("nunca", "zombi"),
    4089: ("nunca", "launchd"), 4090: ("fuera", "padre-vivo"),
}
for _pid in list(range(2001, 2017)) + [2020, 2021, 5001, 5002, 5003, 5004, 5005]:
    ESPERADO_REGLAS[_pid] = ("huerfano", "")
FAMILIA_ESPERADA = {2001: "node", 2002: "python", 2003: "ffmpeg", 2004: "sh", 2005: "bash", 2006: "zsh", 2007: "osascript", 2008: "sleep",
                    2009: "tail", 2010: "npm", 2011: "npx", 2012: "uv", 2013: "bun", 2014: "deno", 2015: "claude", 2016: "npm"}
OFRECIDOS_REGLAS = set(range(2001, 2017)) | {2020, 2021, 3001, 3061}
NO_PASAN = {5001: "usó CPU", 5002: "tiene 2 conexiones TCP establecidas", 5003: "lleva menos de 10 min", 5004: "ya no está",
            5005: "ya no es el mismo proceso"}
NUNCA_DIBUJADOS = {4003, 4004, 4005, 4006, 4007, 4008, 4011, 4012, 4013, 4020, 4021, 4030, 4031, 4040, 4041, 4050, 4060, 4070, 4071,
                   4072, 4080, 4089, 4090, 1101, 1102, 1103}


def probar_reglas(ram, script, tmp):
    procesos, estados, cwd, launchd = escenario_reglas(tmp)
    d = os.path.join(tmp, "reglas")
    os.makedirs(d)
    env = entorno(tmp, RAM_SIMULAR_PS=escribir_ps(os.path.join(d, "ps.txt"), procesos, launchd=launchd),
                  RAM_SIMULAR_LSOF=escribir_lsof(os.path.join(d, "lsof.txt"), tcp={"inicio": {}, "lista": {5002: 2, 3021: 3}}, cwd=cwd),
                  RAM_SIMULAR_ESTADOS=escribir_estados(os.path.join(d, "estados"), estados),
                  RAM_SIMULAR_APPS=escribir_apps(os.path.join(d, "apps.txt"), APPS))
    # en proceso: la clase de cada pid y la familia de cada huérfano
    registro_kill = []
    with trampa_kill(registro_kill), en_proceso(ram, env):
        ronda = ram.Ronda(para_cerrar=False)
        ronda.inicio()
        ronda.lista()
    malos = [(pid, ronda.m0.clases.get(pid), esperado) for pid, esperado in sorted(ESPERADO_REGLAS.items())
             if ronda.m0.clases.get(pid) != esperado]
    chequea("reglas, en proceso: cada uno de los %d pid de prueba cae en la clase y el motivo esperados (huérfano de cada familia, sesión "
            "lista hace 12 h o más, y cada 'nunca')" % len(ESPERADO_REGLAS), not malos, malos)
    chequea("root (uid 0) y otro usuario (uid 502) ni se clasifican: solo se cuentan como 'de otros usuarios o de root'",
            4001 not in ronda.m0.clases and 4002 not in ronda.m0.clases and ronda.m0.otros >= 2, ronda.m0.otros)
    familias = {pid: ronda.m0.foto.por_pid[pid].fam for pid in FAMILIA_ESPERADA}
    chequea("cada familia de trabajo se reconoce por su ejecutable (el python de /usr/bin corre como …/Python.app/…/Python; npm también "
            "por npm-cli.js; claude sin terminal)", familias == FAMILIA_ESPERADA, familias)
    malos = []
    for pid in sorted(ronda.revs1):
        ok = ram.aprobado(ronda.revs1[pid], True)
        if pid in OFRECIDOS_REGLAS and not ok:
            malos.append((pid, ram.motivo_de(ronda.revs1[pid])))
        if pid in NO_PASAN and (ok or NO_PASAN[pid] not in ram.motivo_de(ronda.revs1[pid])):
            malos.append((pid, ram.motivo_de(ronda.revs1[pid])))
    chequea("revisiones de 'no se usa', en proceso: los %d candidatos limpios pasan; el que usó CPU, el que tiene conexiones TCP, el de "
            "5 min, el que se fue y el de pid reusado no pasan, cada uno con su motivo" % len(OFRECIDOS_REGLAS), not malos, malos)
    chequea("en proceso no se llegó a os.kill", not registro_kill, registro_kill)
    etiquetas = {pid: ronda.m0.etiquetas.get(pid) for pid in (3001, 3061, 2020, 2021, 2001)}
    chequea("nombres: la sesión de una carpeta normal muestra la carpeta; la de una carpeta de la empresa, 'trabajo·15'; un huérfano con "
            "argumentos o carpeta de la empresa, 'trabajo'; los demás, el archivo que corren",
            etiquetas == {3001: "notas", 3061: "trabajo·15", 2020: "trabajo", 2021: "trabajo", 2001: "server.js"}, etiquetas)
    # el informe de basura, en otro proceso y con el gancho de auditoría
    salida, error, rc = correr_ram(script, ["basura"], env)
    informe = leer_basura(salida)
    candidatos = informe["candidatos"]
    ofrecidos = {pid for pid, (_, veredicto, _) in candidatos.items() if veredicto.startswith("se ofrecería")}
    chequea("basura sale con 0 y sin avisos de error", rc == 0 and not error.strip(), error)
    chequea("basura: candidatos = los huérfanos de cada familia, las dos sesiones listas y los que no pasan (%d)"
            % (len(OFRECIDOS_REGLAS) + len(NO_PASAN)), set(candidatos) == OFRECIDOS_REGLAS | set(NO_PASAN), sorted(set(candidatos) ^ (OFRECIDOS_REGLAS | set(NO_PASAN))))
    chequea("basura: 'se ofrecería' exactamente en los %d que pasan; los huérfanos 'marcado' y las sesiones 'sin marcar'" % len(OFRECIDOS_REGLAS),
            ofrecidos == OFRECIDOS_REGLAS and all(("sin marcar" in candidatos[pid][1]) == (pid in (3001, 3061))
                                                  and ("marcado" in candidatos[pid][1]) == (pid not in (3001, 3061)) for pid in ofrecidos),
            sorted(ofrecidos ^ OFRECIDOS_REGLAS))
    malos = [(pid, candidatos.get(pid)) for pid, motivo in NO_PASAN.items() if pid not in candidatos or motivo not in candidatos[pid][1]]
    chequea("basura: cada uno de los que no pasan dice por qué (usó CPU, TCP, menos de 10 min, ya no está, otro proceso)", not malos, malos)
    dibujados = {pid for lista in informe["grupos"].values() for _, pid in lista}
    chequea("basura: cada 'nunca' de las familias de trabajo sale en su grupo con su motivo (%d pid)" % len(NUNCA_DIBUJADOS),
            NUNCA_DIBUJADOS <= dibujados and all(any(pid == q and ram.MOTIVOS[ESPERADO_REGLAS[pid][1]] == motivo
                                                     for motivo, lista in informe["grupos"].items() for _, q in lista) for pid in NUNCA_DIBUJADOS),
            sorted(NUNCA_DIBUJADOS - dibujados))
    prohibidos = {4001, 4002, 4003, 4004, 4005, 4006, 4007, 4008, 4010, 4011, 4012, 4013, 4020, 4021, 4030, 4031, 1101, 1102, 1103}
    chequea("basura: root, otro usuario, /System, /usr/libexec, /usr/sbin, /Applications, ~/Applications, caffeinate, MTMR y lo que lanza, "
            "el vigía, la alarma de swap y los hijos de la sesión viva nunca salen como candidatos", not prohibidos & set(candidatos),
            sorted(prohibidos & set(candidatos)))
    sesiones = informe["sesiones"]
    chequea("basura: las 9 sesiones con terminal salen con su motivo; la de la empresa como 'trabajo·15' y la de ámbito empresa como 'trabajo·16'",
            len(sesiones) == 9 and sesiones.get(3061, ("",))[0] == "trabajo·15" and sesiones.get(3071, ("",))[0] == "trabajo·16"
            and "está 'trabajando'" in sesiones.get(1100, ("", ""))[1] and "se ofrece desde las 12 h" in sesiones.get(3021, ("", ""))[1]
            and "sin un archivo de estado" in sesiones.get(3031, ("", ""))[1] and "candidata" in sesiones.get(3001, ("", ""))[1], sesiones)
    chequea("basura: cada sesión dice su CPU en la muestra y sus conexiones TCP aunque no sea candidata (3011: 'CPU +0.15 s en 5 s'; "
            "3021: 'TCP: 3'; 3001: 'CPU +0.00 s en 5 s · TCP: 0')", "CPU +0.15 s en 5 s" in sesiones.get(3011, ("", "", ""))[2]
            and "TCP: 3 " in sesiones.get(3021, ("", "", ""))[2] and "CPU +0.00 s en 5 s · TCP: 0 " in sesiones.get(3001, ("", "", ""))[2],
            [sesiones.get(pid, ("", "", ""))[2] for pid in (3001, 3011, 3021)])
    chequea("basura no menciona ningún término de la empresa (salida ni avisos)", not nucleo.menciona_empresa(salida + error))
    chequea("basura no le pregunta a Terminal: las sesiones candidatas dicen 'pestaña al frente: sin revisar'",
            all("pestaña al frente: sin revisar" in candidatos.get(pid, ["", "", ""])[2] for pid in (3001, 3061)))
    return salida


# ------------------------------------------------------------------------------------------------ escenarios de 'Liberar'
def feliz(tmp, nombre, lista="marcados", pestana="ttys001", datos_uso=None, quedan=()):
    """Tres huérfanos y una sesión lista hace 13 h; en 'despues' se fueron los huérfanos (salvo `quedan`)."""
    d = os.path.join(tmp, nombre)
    os.makedirs(d)
    procesos = [Sim(2001, NODE + " /Users/x/viejo/server.js", mb=80, fases=FASES if 2001 in quedan else FASES[:3]),
                Sim(2002, PYTHON_CLT + " /Users/x/viejo/tarea.py", mb=40, fases=FASES if 2002 in quedan else FASES[:3]),
                Sim(2008, "/bin/sleep 86400", mb=20, fases=FASES if 2008 in quedan else FASES[:3]),
                Sim(999, "login -pf x", tty="ttys009"),
                Sim(3001, CLAUDE, ppid=999, tty="ttys009", stat="S+", edad=3 * 86400, mb=300)]
    return entorno(tmp, RAM_SIMULAR_PS=escribir_ps(os.path.join(d, "ps.txt"), procesos, legacy=LEGACY),
                   RAM_SIMULAR_LSOF=escribir_lsof(os.path.join(d, "lsof.txt"), cwd={2001: "/Users/x/viejo", 2002: "/Users/x/viejo", 2008: "/"}),
                   RAM_SIMULAR_ESTADOS=escribir_estados(os.path.join(d, "estados"), [(3001, "ttys009", "listo", 13, "notas", "personal")]),
                   RAM_SIMULAR_APPS=escribir_apps(os.path.join(d, "apps.txt"), APPS), RAM_SIMULAR_DIALOGO="procesos",
                   RAM_SIMULAR_LISTA=lista, RAM_SIMULAR_PESTANA=pestana, TB_USO_DATOS=datos_uso)


def segunda_revision(tmp, nombre):
    """Entre la lista y el cierre: uno usa CPU, otro abre una conexión, otro cambia de pid, otro se va, una sesión se usa, otra pasa al
    frente y otra se pone a trabajar. Solo dos pasan: uno se cierra y el otro sigue abierto tras el SIGTERM."""
    d = os.path.join(tmp, nombre)
    os.makedirs(os.path.join(d, "estados", "cierre"))
    viejo = "/Users/x/viejo"
    procesos = [Sim(6001, NODE + " " + viejo + "/a.js", cpu_en={"cierre": 1.3}),
                Sim(6002, NODE + " " + viejo + "/b.js"),
                Sim(6003, PYTHON_CLT + " " + viejo + "/c.py", args_en={"cierre": NODE + " nuevo.js"}, edad_en={"cierre": 2}),
                Sim(6004, "/bin/sleep 7777", fases=FASES[:2]),
                Sim(6005, "/usr/bin/tail -f " + viejo + "/x.log", fases=FASES[:3]),
                Sim(6006, '/usr/bin/osascript -e display dialog "x"'),
                Sim(999, "login -pf x", tty="ttys020"),
                Sim(3101, CLAUDE, ppid=999, tty="ttys021", stat="S+", edad=86400 * 2),
                Sim(3111, CLAUDE, ppid=999, tty="ttys022", stat="S+", edad=86400 * 2),
                Sim(3121, CLAUDE, ppid=999, tty="ttys023", stat="S+", edad=86400 * 2)]
    estados = [(3101, "ttys021", "listo", 13, "uno", "personal"), (3111, "ttys022", "listo", 14, "dos", "personal"),
               (3121, "ttys023", "listo", 15, "tres", "personal")]
    escribir_estados(os.path.join(d, "estados"), estados)
    escribir_estados(os.path.join(d, "estados", "cierre"), [(3101, "ttys021", "listo", 12.5, "uno", "personal"), estados[1],
                                                            (3121, "ttys023", "trabajando", 0.01, "tres", "personal")])
    return entorno(tmp, RAM_SIMULAR_PS=escribir_ps(os.path.join(d, "ps.txt"), procesos, legacy=LEGACY),
                   RAM_SIMULAR_LSOF=escribir_lsof(os.path.join(d, "lsof.txt"), tcp={"cierre": {6002: 1}},
                                                  cwd={pid: viejo for pid in range(6001, 6007)}),
                   RAM_SIMULAR_ESTADOS=os.path.join(d, "estados"), RAM_SIMULAR_APPS=escribir_apps(os.path.join(d, "apps.txt"), APPS),
                   RAM_SIMULAR_DIALOGO="procesos", RAM_SIMULAR_LISTA="todos", RAM_SIMULAR_PESTANA="ttys001|ttys001|ttys022")


def senales(salida):
    return [int(x) for x in re.findall(r"simulado: mandaría SIGTERM a (\d+)", salida)]


def probar_liberar(ram, script, tmp):
    # ---- el camino feliz, con el contador escribiendo en una base de prueba
    datos = os.path.join(tmp, "datos-prueba")
    r = subprocess.run(PY + [os.path.join(USO, "registrar.py"), "iniciar"], capture_output=True,
                       env={"PATH": "/usr/bin:/bin", "HOME": os.path.join(tmp, "home"), "TB_USO_DATOS": datos, "TB_USO_CONFIG": os.environ["TB_USO_CONFIG"]})
    chequea("la base de prueba del contador se creó en la carpeta temporal (nunca en datos/)", os.path.exists(os.path.join(datos, "uso.sqlite")),
            r.stdout.decode("utf-8", "replace"))
    env = feliz(tmp, "feliz", datos_uso=datos)
    salida, error, rc = correr_ram(script, ["liberar"], env)
    chequea("feliz: sale con 0 y sin avisos", rc == 0 and not error.strip(), error)
    chequea("feliz: el diálogo trae 'Cerrar procesos que no se usan (4, 440 MB)' entre las apps y 'Reiniciar', y una línea que lo explica",
            "  - Cerrar Chrome (libera ~750 MB)\n  - Cerrar Spotify (libera ~293 MB)\n  - Cerrar procesos que no se usan (4, 440 MB)\n  - Reiniciar la Mac" in salida
            and "  | Hay 4 procesos que no se usan (440 MB)" in salida, salida[:1500])
    filas = re.findall(r"^  \[(x| )\] (.+)$", salida, re.M)
    chequea("feliz: la lista trae los 3 huérfanos marcados (de mayor a menor RAM) y la sesión sin marcar, cada uno con su razón",
            filas == [("x", "node 2001 (server.js) · huérfano, abierto hace 3 h · 80 MB"), ("x", "python 2002 (tarea.py) · huérfano, abierto hace 3 h · 40 MB"),
                      ("x", "sleep 2008 · huérfano, abierto hace 3 h · 20 MB"), (" ", "claude 3001 (notas) · sesión de Claude lista desde hace 13 h · 300 MB")], filas)
    chequea("feliz: con 'marcados' manda SIGTERM (simulado) solo a los 3 huérfanos, una vez a cada uno; a la sesión no",
            senales(salida) == [2001, 2002, 2008], senales(salida))
    chequea("feliz: la notificación dice qué cerró y cuánto ocupaba ('Cerré 3 (≈ 140 MB): …') y la memoria de antes y de ahora",
            re.search(r"simulado: mostraría la notificación 'Cerré 3 \(≈ 140 MB\): node 2001 \(server\.js\), python 2002 \(tarea\.py\), sleep 2008\. "
                      r"Memoria usada [\d.]+ (GB|MB) de 8 GB \(antes [\d.]+ (GB|MB)\)\.'", salida), salida[-600:])
    chequea("feliz: el contador se imprime como en acciones.sh: 'simulado: registrar.py [toque] [ram-limpiar.barra] [Terminal] [ok]'",
            "simulado: registrar.py [toque] [ram-limpiar.barra] [Terminal] [ok]\n" in salida)
    con = sqlite3.connect("file:%s?mode=ro" % os.path.join(datos, "uso.sqlite"), uri=True)
    filas_db = con.execute("SELECT boton, app, ok, permiso FROM toques").fetchall()
    con.close()
    chequea("feliz: con TB_USO_DATOS la base de PRUEBA tiene la fila ('ram-limpiar.barra', 'Terminal', ok=1)",
            filas_db == [("ram-limpiar.barra", "Terminal", 1, None)], filas_db)
    transcripcion = salida
    # ---- la sesión elegida a mano y la app al frente que va al contador
    env = feliz(tmp, "feliz-todos", lista="todos")
    env["RAM_SIMULAR_FRENTE"] = "Google Chrome"
    salida, error, rc = correr_ram(script, ["liberar"], env)
    chequea("con 'todos' también se le manda SIGTERM a la sesión de Claude; el contador lleva la app al frente (Google Chrome) y 'fallo' "
            "porque la sesión sigue abierta (sin bloque 'despues' propio, sigue ahí)",
            senales(salida) == [2001, 2002, 2008, 3001] and "Siguen abiertos tras 5 s y no los fuerzo: claude 3001 (notas)" in salida
            and "[toque] [ram-limpiar.barra] [Google Chrome] [fallo]" in salida, salida[-700:])
    # ---- cancelar la lista
    salida, error, rc = correr_ram(script, ["liberar"], feliz(tmp, "cancelar", lista="cancelar"))
    chequea("cancelar la lista no cierra nada ('No cerré nada.'), no manda señales y el contador dice ok",
            "No cerré nada.\n" in salida and not senales(salida) and "[ram-limpiar.barra] [Terminal] [ok]" in salida, salida[-400:])
    # ---- lista por números
    salida, error, rc = correr_ram(script, ["liberar"], feliz(tmp, "numeros", lista="3,1"))
    chequea("elegir filas por número (3,1) cierra solo esas, en el orden de la lista", senales(salida) == [2001, 2008], senales(salida))
    salida, error, rc = correr_ram(script, ["liberar"], feliz(tmp, "fuera-de-rango", lista="9"))
    chequea("una fila que no existe es un error (sale con 1, no manda nada) y el contador dice fallo",
            rc == 1 and not senales(salida) and "[fallo]" in salida and "no existe" in error, error)
    # ---- la pestaña al frente
    salida, error, rc = correr_ram(script, ["liberar"], feliz(tmp, "al-frente", pestana="ttys009"))
    chequea("la sesión que es la pestaña al frente no se ofrece: '(3, 140 MB)' y la lista sin ella",
            "Cerrar procesos que no se usan (3, 140 MB)" in salida and "claude 3001" not in salida, salida[:1200])
    env = feliz(tmp, "sin-pestana")
    del env["RAM_SIMULAR_PESTANA"]
    salida, error, rc = correr_ram(script, ["liberar"], env)
    chequea("si no se sabe qué pestaña está al frente, ninguna sesión se ofrece (los huérfanos sí)",
            "Cerrar procesos que no se usan (3, 140 MB)" in salida and "claude 3001" not in salida, salida[:1200])
    salida, error, rc = correr_ram(script, ["liberar"], feliz(tmp, "pestana-falla", pestana="falla"))
    chequea("si leer la pestaña falla, tampoco", "Cerrar procesos que no se usan (3, 140 MB)" in salida, salida[:1200])
    env = feliz(tmp, "sin-terminal")
    env["RAM_SIMULAR_APPS"] = escribir_apps(os.path.join(tmp, "sin-terminal", "apps2.txt"), APPS[1:])
    salida, error, rc = correr_ram(script, ["liberar"], env)
    chequea("con Terminal cerrada no hay pestaña al frente: la sesión sí se ofrece (4, 440 MB)", "Cerrar procesos que no se usan (4, 440 MB)" in salida, salida[:1200])
    # ---- la segunda revisión
    salida, error, rc = correr_ram(script, ["liberar"], segunda_revision(tmp, "segunda"))
    esperados = {6001: "usó CPU (+0.30 s en 5 s)", 6002: "tiene 1 conexión TCP establecida", 6003: "ya no es el mismo proceso",
                 6004: "ya no está", 3101: "su sesión se usó desde la lista", 3111: "es la pestaña al frente de Terminal",
                 3121: "está 'trabajando'"}
    malos = [(pid, motivo) for pid, motivo in esperados.items() if not re.search(r"^No cierro \S+ %d.*: .*%s" % (pid, re.escape(motivo)), salida, re.M)]
    chequea("segunda revisión: lo que cambió entre la lista y el cierre se salta y se avisa, cada uno con su motivo (CPU, TCP, pid reusado, "
            "se fue, su sesión se usó, pasó al frente, se puso a trabajar)", not malos, malos)
    chequea("segunda revisión: SIGTERM (simulado) solo a los dos que pasan (tail 6005 y osascript 6006)", senales(salida) == [6005, 6006], senales(salida))
    chequea("segunda revisión: el que no se cerró en 5 s se reporta ('Siguen abiertos tras 5 s y no los fuerzo: osascript 6006') y el "
            "que sí, también ('Cerré 1')", "Cerré 1 (≈ 50 MB): tail 6005" in salida and "Siguen abiertos tras 5 s y no los fuerzo: osascript 6006" in salida,
            salida[-900:])
    chequea("segunda revisión: el contador dice fallo (algo no se cerró); lo que se saltó por haber cambiado no es un fallo",
            "[ram-limpiar.barra] [Terminal] [fallo]" in salida)
    chequea("ninguna salida habla de SIGKILL ni de forzar (salvo 'no los fuerzo')", "SIGKILL" not in salida and "kill -9" not in salida)
    transcripcion_segunda = salida
    # ---- nada que cerrar al llegar a la lista
    d = os.path.join(tmp, "se-uso")
    os.makedirs(d)
    env = entorno(tmp, RAM_SIMULAR_PS=escribir_ps(os.path.join(d, "ps.txt"), [Sim(7001, NODE + " /x/a.js", cpu_en={"lista": 2.0})], legacy=LEGACY),
                  RAM_SIMULAR_LSOF=escribir_lsof(os.path.join(d, "lsof.txt"), cwd={7001: "/x"}),
                  RAM_SIMULAR_APPS=escribir_apps(os.path.join(d, "apps.txt"), APPS), RAM_SIMULAR_DIALOGO="procesos")
    salida, error, rc = correr_ram(script, ["liberar"], env)
    chequea("si lo único que había usa CPU al llegar a la lista, avisa 'No quedó ningún proceso sin uso para cerrar' y no cierra nada",
            "No quedó ningún proceso sin uso para cerrar (node 7001 (a.js): usó CPU" in salida and not senales(salida) and "[ok]" in salida,
            salida[-500:])
    # ---- ps falla justo antes de cerrar
    d = os.path.join(tmp, "ps-falla")
    os.makedirs(d)
    env = entorno(tmp, RAM_SIMULAR_PS=escribir_ps(os.path.join(d, "ps.txt"), [Sim(7101, NODE + " /x/a.js")], legacy=LEGACY,
                                                  fallas={"cierre": "se colgó"}),
                  RAM_SIMULAR_LSOF=escribir_lsof(os.path.join(d, "lsof.txt"), cwd={7101: "/x"}),
                  RAM_SIMULAR_APPS=escribir_apps(os.path.join(d, "apps.txt"), APPS), RAM_SIMULAR_DIALOGO="procesos")
    salida, error, rc = correr_ram(script, ["liberar"], env)
    chequea("si ps falla justo antes de cerrar: sale con 1, no manda ninguna señal y el contador dice fallo",
            rc == 1 and not senales(salida) and "[fallo]" in salida and "ps falló" in error, error)
    return transcripcion, transcripcion_segunda


def probar_fallas(ram, tmp):
    """Un fallo de lsof, launchctl o ps nunca cuenta como 'nada': lo que no se pudo revisar no se ofrece."""
    d = os.path.join(tmp, "fallas")
    os.makedirs(d)
    procesos = [Sim(8001, NODE + " /x/a.js"), Sim(8002, "/bin/sleep 999"), Sim(999, "login", tty="ttys030"),
                Sim(3201, CLAUDE, ppid=999, tty="ttys031", stat="S+", edad=86400 * 2)]
    estados = escribir_estados(os.path.join(d, "estados"), [(3201, "ttys031", "listo", 20, "z", "personal")])
    casos = [("lsof de TCP falla", {"tcp inicio": "sin permiso"}, {}, {8001: "no pude revisar sus conexiones", 3201: "no pude revisar sus conexiones"}),
             ("lsof de carpetas falla", {"cwd": "se colgó"}, {}, {8001: "no pude revisar su carpeta"}),
             ("launchctl falla", {}, {"launchd": "no responde"}, {8001: "no pude revisar si lo lanzó launchd"})]
    for nombre, fallas_lsof, fallas_ps, esperado in casos:
        ruta_ps = escribir_ps(os.path.join(d, "ps-%d.txt" % len(nombre)), procesos, fallas=fallas_ps)
        ruta_lsof = escribir_lsof(os.path.join(d, "lsof-%d.txt" % len(nombre)), cwd={8001: "/x", 8002: "/"}, fallas=fallas_lsof)
        env = entorno(tmp, RAM_SIMULAR_PS=ruta_ps, RAM_SIMULAR_LSOF=ruta_lsof, RAM_SIMULAR_ESTADOS=estados, RAM_SIMULAR_PESTANA="ttys001")
        with en_proceso(ram, env) as captura:
            ronda = ram.Ronda(para_cerrar=True)
            ronda.inicio()
        textos = {pid: ram.motivo_de(ronda.revisiones(pid, None, ronda.m0)) if ronda.m0.clases.get(pid, ("", ""))[0] in ("huerfano", "sesion")
                  else ram.texto_motivo(ronda.m0.clases.get(pid, ("", "?"))[1], ronda.m0, pid) for pid in esperado}
        malos = {pid: textos[pid] for pid, motivo in esperado.items() if motivo not in textos[pid]}
        chequea("%s: no se ofrece y lo dice ('%s'); el aviso va a stderr" % (nombre, "', '".join(sorted(set(esperado.values())))),
                not malos and not any(pid in ronda.preliminar for pid in esperado) and captura.errores.getvalue().startswith("ram: "), malos)


def probar_mapeo(ram, script, tmp):
    """Con la fila de procesos, las demás opciones siguen haciendo lo mismo; sin ella, todo sale igual que en el original."""
    d = os.path.join(tmp, "mapeo")
    os.makedirs(d)
    apps = escribir_apps(os.path.join(d, "apps.txt"), APPS)
    con = entorno(tmp, RAM_SIMULAR_PS=escribir_ps(os.path.join(d, "ps.txt"), [Sim(7201, NODE + " /x/a.js", mb=64)], legacy=LEGACY),
                  RAM_SIMULAR_LSOF=escribir_lsof(os.path.join(d, "lsof.txt"), cwd={7201: "/x"}), RAM_SIMULAR_APPS=apps)
    sin = entorno(tmp, RAM_SIMULAR_PS=escribir(os.path.join(d, "legacy.txt"), LEGACY), RAM_SIMULAR_APPS=apps)

    def con_opcion(valor, base):
        env = dict(base)
        env["RAM_SIMULAR_DIALOGO"] = valor
        return env

    numeros = lambda texto: re.sub(r"\d+(\.\d+)? (GB|MB)", "<n>", texto)
    for valor, frase in (("app1", "  cerraría Chrome con `tell application id \"com.google.Chrome\" to quit`"),
                         ("reiniciar", "  al confirmar, pediría `tell application \"System Events\" to restart`"),
                         ("reiniciar-no", "  al cancelar, no reiniciaría ni cerraría nada"), ("nada", "  no cerraría ni reiniciaría nada"),
                         ("cancelar", "  no cerraría ni reiniciaría nada")):
        salida, error, rc = correr_ram(script, ["liberar"], con_opcion(valor, con))
        chequea("con la fila de procesos, '%s' hace lo mismo que antes (%s)" % (valor, frase.strip()[:60]),
                rc == 0 and frase in salida and not senales(salida) and "registrar.py" not in salida, error or salida[-300:])
        original = correr_ram(ORIGINAL, ["liberar"], con_opcion(valor, sin))
        copia = correr_ram(script, ["liberar"], con_opcion(valor, sin))
        chequea("sin procesos que ofrecer, 'liberar' con '%s' sale igual que en el original (salvo las cifras de memoria del momento)" % valor,
                (numeros(original[0]), original[2]) == (numeros(copia[0]), copia[2]), (original[0][-300:], copia[0][-300:]))
    salida, error, rc = correr_ram(script, ["liberar"], con_opcion("procesos", sin))
    chequea("sin procesos que ofrecer, RAM_SIMULAR_DIALOGO=procesos es un error claro (sale con 1)", rc == 1 and "no hay la opción de procesos" in error, error)
    # decidir y las filas, en proceso
    cerr = [("Chrome", 2, 768000, "com.google.Chrome")]
    tabla = [(f, ram.decidir(f, cerr, True)[0]) for f in range(0, 6)]
    chequea("decidir con la fila de procesos: 1 cerrar, 2 procesos, 3 reiniciar, 4 nada; 0 (Cancelar) y una fila de más, nada",
            tabla == [(0, "nada"), (1, "cerrar"), (2, "procesos"), (3, "reiniciar"), (4, "nada"), (5, "nada")], tabla)
    chequea("decidir sin la fila de procesos da lo mismo que el original (1 cerrar, 2 reiniciar, 3 nada)",
            [ram.decidir(f, cerr)[0] for f in range(0, 5)] == ["nada", "cerrar", "reiniciar", "nada", "nada"])
    chequea("sin línea de procesos, texto_dialogo es el del original", ram.texto_dialogo(1, 3000, 8192, [], None) ==
            cargar_ram(ORIGINAL).texto_dialogo(1, 3000, 8192, [], None))


def probar_regresion(script, tmp):
    """El título, `detalle` y `top` salen igual que en el original con las mismas entradas simuladas."""
    d = os.path.join(tmp, "regresion")
    os.makedirs(d)
    legacy = escribir(os.path.join(d, "legacy.txt"), LEGACY)
    casos = [(["top"], {}), ([], {"RAM_SIMULAR_NIVEL": "2", "RAM_SIMULAR_RITMO": "7"}), (["--json"], {"RAM_SIMULAR_NIVEL": "4", "RAM_SIMULAR_RITMO": "1"}),
             ([], {"RAM_SIMULAR_NIVEL": "1", "RAM_SIMULAR_RITMO": "0"}), (["detalle"], {"RAM_SIMULAR_NIVEL": "2", "RAM_SIMULAR_RITMO": "3"}),
             (["basuras"], {}), (["liberar", "--json"], {})]
    numeros = lambda texto: re.sub(r"swap \d+ MB", "swap <n> MB", texto)
    for argumentos, extra in casos:
        resultados_par = []
        for cual in (ORIGINAL, script):
            env = entorno(tmp, RAM_SIMULAR_PS=legacy, **extra)
            env["RAM_ESTADO_DIR"] = os.path.join(d, "guardian-%d" % (cual == script))
            resultados_par.append(correr_ram(cual, argumentos, env))
        (a, ae, arc), (b, be, brc) = resultados_par
        mismo = (numeros(a), arc) == (numeros(b), brc) and (ae == be or "uso:" in ae)
        chequea("'ram.py %s' (%s) sale igual que en el original" % (" ".join(argumentos) or "(título)", ", ".join("%s=%s" % kv for kv in extra.items()) or "sin variables"),
                mismo, (a, ae, b, be))


def probar_seguridad(ram, script, tmp):
    """Nunca SIGKILL; en prueba nunca se llega a os.kill, ni con pid reales; el camino de verdad solo manda SIGTERM."""
    # 1. pid reales como 'candidatos' simulados: este proceso y su padre
    reales = [os.getpid(), os.getppid()]
    d = os.path.join(tmp, "reales")
    os.makedirs(d)
    procesos = [Sim(reales[0], NODE + " /x/yo.js"), Sim(reales[1], "/bin/sleep 1234")]
    env = entorno(tmp, RAM_SIMULAR_PS=escribir_ps(os.path.join(d, "ps.txt"), procesos, legacy=LEGACY),
                  RAM_SIMULAR_LSOF=escribir_lsof(os.path.join(d, "lsof.txt"), cwd={reales[0]: "/x", reales[1]: "/"}),
                  RAM_SIMULAR_APPS=escribir_apps(os.path.join(d, "apps.txt"), APPS), RAM_SIMULAR_DIALOGO="procesos", RAM_SIMULAR_LISTA="todos")
    salida, error, rc = correr_ram(script, ["liberar"], env)
    chequea("con pid REALES como candidatos simulados (esta prueba y su padre), ram.py llega hasta 'mandaría SIGTERM' y el gancho de "
            "auditoría no ve ningún os.kill", sorted(senales(salida)) == sorted(reales) and "AUDITORIA" not in error, error[-300:])
    registro = []
    with trampa_kill(registro), en_proceso(ram, env) as captura:
        ram.liberar()
    chequea("lo mismo en proceso, con os.kill reemplazado por una trampa: cero llamadas; y como aquí el pid de la prueba es el de ram.py, la "
            "regla 'es ram.py o quien lo lanzó' lo saca y solo queda el padre", not registro and senales(captura.salida()) == [reales[1]],
            (registro, senales(captura.salida())))
    # 2. el camino de verdad (en_prueba() falso) con os.kill grabando, sin mandar nada
    env = segunda_revision(tmp, "verdad")
    registro, toques, pausas = [], [], []
    originales = (ram.en_prueba, ram.registrar_toque, ram.pestana_al_frente, time.sleep)
    ram.en_prueba = lambda: False
    ram.registrar_toque = lambda app, ok: toques.append((app, ok))
    ram.pestana_al_frente = lambda fase: ({"inicio": "ttys001", "lista": "ttys001"}.get(fase, "ttys022"), True)
    time.sleep = lambda s: pausas.append(s)
    try:
        with trampa_kill(registro, grabar=True), en_proceso(ram, env) as captura:
            ronda = ram.Ronda(para_cerrar=True)
            ronda.inicio()
            ram.limpiar_procesos(ronda, 8192, "Terminal")
    finally:
        ram.en_prueba, ram.registrar_toque, ram.pestana_al_frente, time.sleep = originales
    chequea("camino de verdad (os.kill grabando, sin mandar nada): os.kill solo con SIGTERM, una vez, y solo a los dos que pasan la "
            "segunda revisión (6005, 6006); a los que cambiaron, nada", registro == [("kill", 6005, signal.SIGTERM), ("kill", 6006, signal.SIGTERM)], registro)
    chequea("camino de verdad: el que sigue abierto tras la espera se reporta y no recibe una segunda señal (ni SIGKILL); el contador "
            "recibe fallo", "Siguen abiertos tras 5 s y no los fuerzo: osascript 6006" in captura.salida() and toques == [("Terminal", False)]
            and all(s == signal.SIGTERM for _, _, s in registro), (toques, captura.salida()[-400:]))
    chequea("camino de verdad: la notificación sale por mostrar_detalle (con RAM_SIMULAR_NOTIFICACION=1 solo se imprime) y espera 4 s a que "
            "la memoria se acomode", "simulado: mostraría la notificación 'Cerré 1" in captura.salida() and pausas == [4], pausas)
    # 3. un comando que se cuelga recibe SIGTERM, nunca SIGKILL (os.kill grabando: el sleep sigue y termina solo)
    registro = []
    with trampa_kill(registro, grabar=True):
        try:
            ram.ejecutar(["/bin/sleep", "3"], espera=1)
            colgado = "no falló"
        except ram.Falla as falla:
            colgado = str(falla)
    chequea("un comando que se cuelga (sleep 3 con espera de 1 s): ejecutar le manda SIGTERM, nunca SIGKILL, y dice 'tardó más de 1 s'",
            [s for _, _, s in registro] == [signal.SIGTERM] and "tardó más de 1 s" in colgado, (registro, colgado))
    # 4. el código fuente, con ast
    fuente = open(script, encoding="utf-8").read()
    arbol = ast.parse(fuente)
    funcion_de = {}
    for funcion in ast.walk(arbol):
        if isinstance(funcion, ast.FunctionDef):
            for nodo in ast.walk(funcion):
                funcion_de.setdefault(id(nodo), funcion.name)
    kills, problemas, terminates = [], [], []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Attribute) and nodo.attr in ("SIGKILL", "killpg", "pthread_kill", "system"):
            problemas.append(nodo.attr)
        if isinstance(nodo, ast.Name) and nodo.id == "SIGKILL":
            problemas.append("SIGKILL")
        if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str) and re.search(r"(^|/)kill$|kill -9|-KILL", nodo.value):
            problemas.append(nodo.value)
        if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute):
            nombre, dueno = nodo.func.attr, nodo.func.value
            if nombre == "kill" and isinstance(dueno, ast.Name) and dueno.id == "os":
                kills.append((funcion_de.get(id(nodo)), ast.dump(nodo.args[1]) if len(nodo.args) > 1 else "?"))
            elif nombre in ("kill", "send_signal"):
                problemas.append("%s()" % nombre)
            elif nombre == "terminate":
                terminates.append(funcion_de.get(id(nodo)))
            elif isinstance(dueno, ast.Name) and dueno.id == "subprocess" and nombre in ("run", "call", "check_call", "check_output"):
                problemas.append("subprocess.%s (manda SIGKILL al vencer su tiempo)" % nombre)
    chequea("código: una sola llamada a os.kill, dentro de mandar_senal y con signal.SIGTERM", kills == [("mandar_senal", ast.dump(ast.parse("signal.SIGTERM").body[0].value))], kills)
    chequea("código: ni SIGKILL, ni killpg, ni .kill(), ni send_signal, ni `kill` como comando, ni subprocess.run (que manda SIGKILL al "
            "vencer su tiempo), ni os.system", not problemas, problemas)
    chequea("código: terminate() (SIGTERM) solo en ejecutar, para un comando propio que se colgó", terminates == ["ejecutar"], terminates)


def probar_filtro(script, tmp):
    """Sin uso_nucleo.py no se sabe qué es de la empresa: no se muestra ninguna carpeta ni nombre de archivo."""
    procesos, estados, cwd, launchd = escenario_reglas(tmp)
    d = os.path.join(tmp, "sin-filtro")
    os.makedirs(os.path.join(d, "uso-vacio"))
    env = entorno(tmp, RAM_SIMULAR_PS=escribir_ps(os.path.join(d, "ps.txt"), procesos, launchd=launchd),
                  RAM_SIMULAR_LSOF=escribir_lsof(os.path.join(d, "lsof.txt"), tcp={"lista": {5002: 2}}, cwd=cwd),
                  RAM_SIMULAR_ESTADOS=escribir_estados(os.path.join(d, "estados"), estados), RAM_USO_DIR=os.path.join(d, "uso-vacio"))
    salida, error, rc = correr_ram(script, ["basura"], env)
    sesiones = leer_basura(salida)["sesiones"]
    chequea("sin el filtro (uso_nucleo.py no carga): las sesiones salen 'sesión·<terminal>', ningún huérfano lleva nombre de archivo y el "
            "aviso va a stderr", rc == 0 and sesiones.get(3001, ("",))[0] == "sesión·9" and sesiones.get(3061, ("",))[0] == "sesión·15"
            and "server.js" not in salida and "no pude cargar el filtro de la empresa" in error and not nucleo.menciona_empresa(salida + error),
            (sesiones.get(3001), error[:200]))


def probar_partes(ram):
    """Las piezas sueltas: tiempos de ps, lsof -F, familias, shells interactivos e identidad de un proceso."""
    chequea("segundos_etime: 05:07 = 307, 03:07:41 = 11261, 05-01:55:53 = 438953",
            (ram.segundos_etime("05:07"), ram.segundos_etime("03:07:41"), ram.segundos_etime("05-01:55:53")) == (307, 11261, 438953))
    chequea("segundos_cpu: 144:59.67 = 8699.67, 0:00.01 = 0.01, 1:02:03.45 = 3723.45",
            [round(ram.segundos_cpu(x), 2) for x in ("144:59.67", "0:00.01", "1:02:03.45")] == [8699.67, 0.01, 3723.45])
    p = ram.proceso_de_linea("72056 72051   501 ttys002  S+   13-21:22:26  205:28.26 300000 /usr/local/lib/claude-code/versiones/2.1.293/claude --resume")
    chequea("proceso_de_linea entiende una línea de ps de verdad (args con espacios incluidos)",
            (p.pid, p.ppid, p.uid, p.tty, p.edad, round(p.cpu, 2), p.kb, p.args) ==
            (72056, 72051, 501, "ttys002", 13 * 86400 + 21 * 3600 + 22 * 60 + 26, 12328.26, 300000, "/usr/local/lib/claude-code/versiones/2.1.293/claude --resume"))
    try:
        ram.proceso_de_linea("esto no es ps")
        mala = False
    except ram.Falla:
        mala = True
    chequea("una línea de ps que no se entiende es una Falla (no se adivina)", mala)
    datos = ram.leer_lsof_f("p19376\nf8\nf10\np30110\nfcwd\nn/Users/x/carpeta con espacios\n")
    chequea("leer_lsof_f: cuenta los f<fd> de cada p<pid> y junta sus n<nombre>", datos == {19376: [2, []], 30110: [1, ["/Users/x/carpeta con espacios"]]}, datos)
    familias = [ram.familia_proceso(r, a) for r, a in (
        (PYTHON_CLT, PYTHON_CLT + " x.py"), ("/opt/homebrew/bin/python3.12", ""), (NODE, NODE + " /usr/local/lib/node_modules/@anthropic-ai/claude-code/cli.js"),
        (NODE, "npx serve"), ("/bin/zsh", "-zsh"), ("-zsh", "-zsh"), ("/usr/bin/caffeinate", ""), ("/Applications/MTMR.app/Contents/MacOS/MTMR", ""),
        ("/usr/local/bin/ffprobe", ""))]
    chequea("familia_proceso: Python.app es python, python3.12 también, node con claude-code es claude, 'npx serve' es npx, -zsh es zsh, "
            "caffeinate se reconoce, MTMR y ffprobe no son de ninguna familia",
            familias == ["python", "python", "claude", "npx", "zsh", "zsh", "caffeinate", None, None], familias)
    interactivos = [ram.interactivo(a) for a in ("-zsh", "/bin/zsh -i", "/bin/bash -l -c x", "/bin/zsh -lc x", "/bin/sh -c sleep 9",
                                                 "/bin/bash x.sh", "/bin/zsh --login", "/bin/sh -e x.sh")]
    chequea("interactivo: -zsh, -i, -l, -lc y --login sí; 'sh -c …', 'bash x.sh' y 'sh -e x.sh' no",
            interactivos == [True, True, True, True, False, False, True, False], interactivos)
    a = ram.Proceso(10, 1, 501, "??", "S", 3600, 1.0, 1000, "node a.js")
    a.arranque = 1000.0
    b = ram.Proceso(10, 1, 501, "??", "S", 3605, 1.0, 1000, "node a.js")
    b.arranque = 1000.4
    c = ram.Proceso(10, 1, 501, "??", "S", 3, 0.0, 1000, "node a.js")
    c.arranque = 4602.0
    chequea("mismo_proceso: mismo pid y argumentos con la misma hora de arranque sí; un pid que se reusó (arrancó después) no",
            ram.mismo_proceso(a, b) and not ram.mismo_proceso(a, c))
    chequea("las rutas del sistema que nunca salen son las del diseño", ram.RUTAS_SISTEMA_PROC == ("/System/", "/usr/libexec/", "/usr/sbin/"))
    # la lista de verdad, con `choose from list` cambiado por una elección fija: solo cuentas, sin ventana ni eventos a otra app
    filas = ["node 4242 (server.js) · huérfano, abierto hace 3 h · 85 MB", "sleep 77 · huérfano, abierto hace 2 d · 1 MB",
             "python 9 (tarea.py) · huérfano, abierto hace 15 min · 6 MB", "claude 30110 (trabajo·6) · sesión de Claude lista desde hace 13 h · 300 MB"]
    salidas = []
    for eleccion in ("{item 2 of filas, item 4 of filas}", "false", "{item 1 of filas}"):
        guion = re.sub(r"set elegidas to choose from list .*", "set elegidas to " + eleccion, ram.GUION_VARIOS)
        guion = guion.replace("if marcadas > 0 then", "set paraMarcar to items 1 thru marcadas of filas\n    if marcadas > 0 then")
        r = subprocess.run(["/usr/bin/osascript", "-", ram.TITULO_PROCESOS, "texto\n\ncon acentos: 'sí'", "3"] + filas,
                           input=guion.encode("ascii"), capture_output=True)
        salidas.append((r.returncode, r.stdout.decode("utf-8").strip(), r.stderr.decode("utf-8").strip()[:120]))
    chequea("el guion de la lista (con la elección fija, sin ventana): devuelve los números de las filas elegidas ('2 4'), nada si "
            "cancelan, y las filas con acentos y '·' llegan enteras", salidas == [(0, "2 4", ""), (0, "", ""), (0, "1", "")], salidas)


def costo(script, tmp):
    """CPU del título (lo que corre MTMR cada 30 s) con el original y con la copia, en rondas alternadas."""
    env = entorno(tmp, RAM_SIMULAR_NIVEL="1", RAM_SIMULAR_RITMO="0")
    del env["RAM_SIMULAR_NOTIFICACION"]
    gasto, n, rondas = {ORIGINAL: 0.0, script: 0.0}, 10, 4
    for _ in range(rondas):
        for cual in (ORIGINAL, script):
            r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
            for _ in range(n):
                subprocess.run(PY + [cual], capture_output=True, env=env)
            r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
            gasto[cual] += (r1.ru_utime + r1.ru_stime) - (r0.ru_utime + r0.ru_stime)
    return gasto[ORIGINAL] / (n * rondas) * 1000, gasto[script] / (n * rondas) * 1000, n * rondas


def main(argv):
    carpeta_v3 = argv[1] if argv[:1] == ["--carpeta"] else V3
    script = os.path.join(carpeta_v3, "ram.py")
    ram = cargar_ram(script)
    print("probar_ram_v3.py · %s · ram.py de %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), script))
    with tempfile.TemporaryDirectory(prefix="ram-v3-") as tmp:
        os.makedirs(os.path.join(tmp, "home"))
        esperar_carga("las piezas y las reglas")
        probar_partes(ram)
        informe = probar_reglas(ram, script, tmp)
        probar_fallas(ram, tmp)
        esperar_carga("'Liberar'")
        transcripcion, transcripcion_segunda = probar_liberar(ram, script, tmp)
        esperar_carga("el mapeo y la regresión")
        probar_mapeo(ram, script, tmp)
        probar_regresion(script, tmp)
        probar_filtro(script, tmp)
        esperar_carga("la seguridad")
        probar_seguridad(ram, script, tmp)
        chequea("el gancho de auditoría no vio ninguna llamada a os.kill u os.killpg en ninguna corrida de ram.py", not auditorias, auditorias[:2])
        esperar_carga("el costo")
        original_ms, copia_ms, llamadas = costo(script, tmp)
    print("\n--- informe de `ram.py basura` con el escenario de reglas (simulado) ---")
    print(seguro(informe))
    print("--- 'Liberar' → 'Cerrar procesos que no se usan', camino feliz (simulado) ---")
    print(seguro(transcripcion))
    print("--- la segunda revisión (simulado) ---")
    print(seguro(transcripcion_segunda))
    print("costo del título (%d llamadas de cada uno, en rondas alternadas, CPU de usuario + sistema): original %.1f ms, copia %.1f ms (%+.1f ms); "
          "con el guardián cada 30 s, %+.2f ms/s" % (llamadas, original_ms, copia_ms, copia_ms - original_ms, (copia_ms - original_ms) / 30))
    malos = 0
    print()
    for ok, nombre, detalle in resultados:
        print("%-5s %s" % ("OK" if ok else "ERROR", nombre))
        if not ok:
            print("        %s" % detalle)
            malos += 1
    print("\n%d comprobaciones, %d con error" % (len(resultados), malos))
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
