#!/usr/bin/python3
"""Guardián de memoria para la Touch Bar. Solo informa, salvo `liberar`: ahí cierra algo únicamente si tú lo eliges.

"% libre" engaña porque macOS usa la RAM libre como caché; lo que importa es la presión y el swap.
Semáforo: el nivel de presión de macOS (el del Monitor de Actividad) y, si el ritmo de escritura a swap
pasa de 5 MB/s, rojo aunque la presión diga normal. Forma de correrlo y de medirlo: README.md.

  ram.py [--json]    título: 🟢 si todo va normal; si no, semáforo y lo que más pesa ("🟡 Claude ×4 1.7 GB");
                     la lista de apps se repite hasta 30 s para no correr ps en cada refresco
  ram.py detalle     nivel, swap en uso, ritmo de swap y las 3 apps que más pesan: lo imprime y lo muestra
                     como notificación de macOS (con RAM_SIMULAR_NOTIFICACION=1 no la muestra)
  ram.py top         solo las 3 apps que más pesan
  ram.py liberar     abre un diálogo con el swap de hoy y te deja cerrar una de las 3 apps normales que más pesan,
                     reiniciar la Mac o no hacer nada; la app se cierra de forma normal (te deja guardar), nunca a
                     la fuerza, y una notificación dice el swap y la memoria que quedaron. Una app con más de una
                     copia abierta (dos Chrome con perfiles distintos) no se ofrece: el diálogo dice que la cierres tú

Guarda lo que necesita entre corridas (muestra de swap y lista de apps) en /tmp/ram-guardian-<uid>/, carpeta
y archivos solo del usuario. Para ver cómo se ve cada caso sin esperar a que ocurra: RAM_SIMULAR_NIVEL=1|2|4
y RAM_SIMULAR_RITMO=<MB/s>; RAM_ESTADO_DIR=<carpeta> mueve esa carpeta (solo para pruebas).
RAM_SIMULAR_DIALOGO=app1|app2|app3|reiniciar|reiniciar-no|nada|cancelar no abre el diálogo ni cierra nada: imprime
qué diálogo mostraría y qué haría con esa opción. RAM_SIMULAR_PS=<archivo> y RAM_SIMULAR_APPS=<archivo> sustituyen
la salida de `ps` y de `lsappinfo list` (solo para pruebas).
"""
import json
import math
import os
import stat
import subprocess
import sys
import time

UMBRAL_RITMO = 5.0   # MB/s de swapouts a partir de los cuales el semáforo pasa a rojo
VENTANA_MIN = 10     # s: las escrituras a swap vienen a ráfagas; con menos tiempo entre muestras se repite el último ritmo
VENTANA_MAX = 300    # s: con una muestra más vieja el promedio ya no dice cómo va ahora
APPS_VIDA = 30       # s: el título repite la última lista de apps en vez de correr ps (~100 ms de CPU) en cada refresco
MB = 1024 * 1024
MAX_NOMBRE = 12
USO = "uso: ram.py [--json] | detalle | top | liberar"

# Solo para `liberar`.
MIN_LIBERA_KB = 100 * 1024   # una app que liberaría menos que esto no cambia nada: no se ofrece cerrarla
ESPERA_DIALOGO = 300         # s: sin respuesta, el diálogo se retira solo y no se hace nada
ESPERA_ORDEN = 150           # s: una orden a una app o a System Events puede esperar el permiso de macOS o el '¿guardar?' de la app
ESPERA_CIERRE = 20           # s: cuánto se espera a que la app desaparezca después de pedirle que cierre
ESPERA_ASENTAR = 4           # s: con la app ya cerrada, tiempo para que la memoria se acomode antes de medir
TITULO_DIALOGO = "Memoria"
TITULO_REINICIO = "Reiniciar la Mac"
ETIQUETA_REINICIAR = "Reiniciar la Mac (borra todo el swap)"
ETIQUETA_NADA = "Nada"
SIMULACIONES = ("app1", "app2", "app3", "reiniciar", "reiniciar-no", "nada", "cancelar")   # RAM_SIMULAR_DIALOGO

# Nunca se ofrece cerrar lo que sostiene las sesiones de trabajo (Claude y las terminales), el escritorio (Finder),
# la Touch Bar (MTMR) ni lo del sistema. Se mira el nombre del .app y su bundle id, y además solo se ofrecen las
# apps que macOS marca 'Foreground' (las que salen en el Dock): lo que no tiene interfaz ni se considera. Tampoco se
# ofrece una app con más de una copia Foreground abierta (dos Chrome con perfiles distintos): `quit` por bundle id le
# llegaría a una copia cualquiera y la RAM que se promete es la suma de las dos; el diálogo dice que las cierres tú.
NUNCA_NOMBRES = {"finder", "terminal", "mtmr", "iterm", "iterm2", "ghostty", "warp", "alacritty", "kitty", "wezterm", "hyper"}
NUNCA_PREFIJO_NOMBRE = ("claude",)
NUNCA_IDS = {"com.apple.finder", "com.apple.terminal", "toxblh.mtmr"}   # en minúsculas
NUNCA_PREFIJO_ID = ("com.anthropic.",)
RUTAS_SISTEMA = ("/System/Library/", "/Library/", "/usr/")

VERDE, AMARILLO, ROJO = "🟢", "🟡", "🔴"
NIVELES = {   # kern.memorystatus_vm_pressure_level
    1: (VERDE, "presión normal"),
    2: (AMARILLO, "presión en aviso"),
    4: (ROJO, "presión crítica"),
}
PREFIJOS = ("com.apple.", "Google ", "Microsoft ")   # para que "Google Chrome" salga "Chrome"

# Solo para --json (BetterTouchTool): fondo y texto de cada semáforo, en el "R,G,B,A" de BTT.
COLORES = {
    VERDE: ("46,125,50,255", "255,255,255,255"),
    AMARILLO: ("249,168,37,255", "33,33,33,255"),
    ROJO: ("198,40,40,255", "255,255,255,255"),
}

SYSCTL = ["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level", "vm.swapusage"]
VM_STAT = ["/usr/bin/vm_stat"]
PS = ["/bin/ps", "-Axo", "rss=,comm="]
SYSCTL_RAM = ["/usr/sbin/sysctl", "-n", "hw.memsize"]
LSAPPINFO = "/usr/bin/lsappinfo"
OSASCRIPT = "/usr/bin/osascript"

# Solo ASCII: el guion va por stdin y el texto por argumento, nunca dentro del texto del guion.
GUION_NOTIFICACION = """on run argv
    display notification (item 1 of argv) with title "Memoria"
end run
"""

# Los de `liberar`, con el mismo método (argumentos: título, texto y las filas). La lista devuelve el número de la fila
# elegida, o 0 si cancelan; así no depende de acentos ni de cómo vuelve el texto. La fila que queda marcada es la última, 'Nada'.
GUION_LISTA = """on run argv
    set filas to items 3 thru -1 of argv
    set elegida to choose from list filas with title (item 1 of argv) with prompt (item 2 of argv) default items {item -1 of filas} OK button name "Aceptar" cancel button name "Cancelar"
    if elegida is false then return 0
    repeat with i from 1 to count of filas
        if item i of filas is (item 1 of elegida) then return i
    end repeat
    return 0
end run
"""
# Segunda confirmación del reinicio: 'Cancelar' (y Esc) es lo predeterminado.
GUION_CONFIRMAR = """on run argv
    try
        display dialog (item 1 of argv) with title (item 2 of argv) buttons {"Cancelar", "Reiniciar"} default button "Cancelar" cancel button "Cancelar" with icon caution
    on error number -128
        return "cancelar"
    end try
    return "reiniciar"
end run
"""
# Cierre normal por bundle id (el nombre corto del título no sirve: 'Chrome' no es 'Google Chrome'); si la app tiene algo
# sin guardar, ella misma pregunta. Nunca kill. Si ya no está abierta, no la vuelve a abrir. Solo se usa con apps de una
# sola copia abierta (apps_cerrables): con dos, el bundle id no dice a cuál.
GUION_CERRAR = """on run argv
    set idApp to item 1 of argv
    if application id idApp is running then tell application id idApp to quit
end run
"""
GUION_REINICIAR = """tell application "System Events" to restart
"""


class Falla(Exception):
    """Algo que impide cumplir la orden; el mensaje va a stderr."""


def aviso(mensaje):
    sys.stderr.write("ram: %s\n" % mensaje)


def escribir(texto):
    """Una línea en UTF-8, sin depender del idioma del entorno."""
    sys.stdout.buffer.write((texto + "\n").encode("utf-8"))


def correr(comando, entrada=None, espera=10):
    """La salida de un comando; si falla o se cuelga (más de `espera` s), lo dice con su nombre."""
    try:
        resultado = subprocess.run(comando, input=entrada, capture_output=True, check=True, timeout=espera)
    except subprocess.CalledProcessError as error:
        raise Falla("%s falló: %s" % (comando[0], error.stderr.decode("utf-8", "replace").strip())) from error
    except subprocess.TimeoutExpired as error:
        raise Falla("%s tardó más de %d s" % (comando[0], espera)) from error
    return resultado.stdout.decode("utf-8", "replace")


def leer_simulado(archivo):
    """El texto de un archivo de prueba (RAM_SIMULAR_PS, RAM_SIMULAR_APPS)."""
    try:
        with open(archivo, encoding="utf-8") as f:
            return f.read()
    except OSError as error:
        raise Falla("no pude leer %s: %s" % (archivo, error)) from error


def leer_sysctl():
    """(nivel de presión, MB de swap en uso)."""
    lineas = correr(SYSCTL).splitlines()
    try:
        nivel = int(lineas[0])
        partes = lineas[1].split()   # total = 5120.00M  used = 4315.25M  free = 804.75M  (encrypted)
        swap_mb = float(partes[partes.index("used") + 2].rstrip("M"))
    except (IndexError, ValueError) as error:
        raise Falla("no entendí la salida de sysctl: %r" % lineas) from error
    simulado = os.environ.get("RAM_SIMULAR_NIVEL")
    if simulado is not None:
        if simulado not in ("1", "2", "4"):
            raise Falla("RAM_SIMULAR_NIVEL debe ser 1, 2 o 4")
        nivel = int(simulado)
    if nivel not in NIVELES:
        raise Falla("nivel de presión desconocido: %d" % nivel)
    return nivel, swap_mb


def leer_swapouts():
    """(Swapouts acumulados desde el arranque, bytes por página), según vm_stat."""
    lineas = correr(VM_STAT).splitlines()
    try:
        pagina = int(lineas[0].split("page size of")[1].split()[0])
        swapouts = next(int(l.split(":")[1].strip().rstrip(".")) for l in lineas if l.startswith("Swapouts:"))
    except (IndexError, ValueError, StopIteration) as error:
        raise Falla("no entendí la salida de vm_stat") from error
    return swapouts, pagina


def no_negativo(valor):
    return type(valor) in (int, float) and math.isfinite(valor) and valor >= 0


def carpeta_privada():
    """La carpeta de la muestra, solo para este usuario; si ya existe y es de otro, no se usa."""
    ruta = os.environ.get("RAM_ESTADO_DIR") or "/tmp/ram-guardian-%d" % os.getuid()   # la variable: solo para pruebas
    try:
        os.mkdir(ruta, 0o700)
    except FileExistsError:
        pass
    info = os.lstat(ruta)   # lstat: un enlace simbólico plantado ahí no se sigue
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise Falla("%s no es una carpeta de este usuario" % ruta)
    if info.st_mode & 0o077:
        os.chmod(ruta, 0o700)
    return ruta


def leer_json(archivo, es_valido):
    """El JSON de un archivo de la carpeta privada, o None si no hay o no sirve (si no sirve, lo avisa)."""
    nombre = os.path.basename(archivo)
    try:
        with open(archivo, encoding="utf-8") as f:
            datos = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        aviso("%s ilegible (%s); lo reemplazo" % (nombre, error))
        return None
    if not es_valido(datos):
        aviso("%s con formato inesperado; lo reemplazo" % nombre)
        return None
    return datos


def muestra_valida(datos):
    return (isinstance(datos, dict) and no_negativo(datos.get("t")) and type(datos.get("swapouts")) is int
            and datos["swapouts"] >= 0 and (datos.get("ritmo") is None or no_negativo(datos["ritmo"])))


def apps_validas(datos):
    return (isinstance(datos, dict) and no_negativo(datos.get("t")) and isinstance(datos.get("apps"), list)
            and all(isinstance(a, list) and len(a) == 3 and isinstance(a[0], str) and type(a[1]) is int
                    and a[1] > 0 and type(a[2]) is int and a[2] >= 0 for a in datos["apps"]))


def guardar_json(archivo, datos):
    """Escribe el archivo entero o nada: a un temporal solo del usuario y luego lo renombra."""
    temporal = "%s.%d" % (archivo, os.getpid())
    try:
        with os.fdopen(os.open(temporal, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump(datos, f)
        os.replace(temporal, archivo)
    except OSError:
        try:
            os.unlink(temporal)
        except FileNotFoundError:
            pass   # ya no estaba: el fallo fue al crearlo
        raise


def medir_ritmo(archivo, swapouts, pagina):
    """MB/s escritos a swap desde la muestra anterior; None si todavía no se puede medir."""
    ahora = time.time()
    previa = leer_json(archivo, muestra_valida)
    ritmo = None
    if previa is not None:
        edad = ahora - previa["t"]
        if 0 <= edad < VENTANA_MIN:
            return previa["ritmo"]   # ventana muy corta: se repite el último ritmo y se conserva la muestra
        # una muestra de más de VENTANA_MAX, un reloj atrasado o un contador menor (se reinició la Mac) no miden nada
        if VENTANA_MIN <= edad <= VENTANA_MAX and swapouts >= previa["swapouts"]:
            ritmo = (swapouts - previa["swapouts"]) * pagina / MB / edad
    guardar_json(archivo, {"t": ahora, "swapouts": swapouts, "ritmo": ritmo})
    return ritmo


def ritmo_swap():
    simulado = os.environ.get("RAM_SIMULAR_RITMO")
    if simulado is not None:
        try:
            ritmo = float(simulado)
        except ValueError:
            ritmo = -1.0
        if not no_negativo(ritmo):
            raise Falla("RAM_SIMULAR_RITMO debe ser un número de MB/s, 0 o más")
        return ritmo
    try:   # el ritmo es secundario: si no se puede medir, el semáforo sale igual, sin él
        swapouts, pagina = leer_swapouts()
        return medir_ritmo(os.path.join(carpeta_privada(), "muestra.json"), swapouts, pagina)
    except (Falla, OSError) as error:
        aviso("sin ritmo de swap: %s" % error)
        return None


def familia(ruta):
    """Nombre corto de la app o del servicio de un ejecutable: todos los Helper de Chrome son "Chrome"."""
    dentro = ruta.find(".app/")
    if dentro != -1:
        nombre = ruta[ruta.rfind("/", 0, dentro) + 1:dentro]   # la primera .app del camino: la más externa
    else:
        nombre = ruta.rpartition("/")[2].lstrip("-")           # sin .app, el ejecutable ("-zsh" es zsh)
    for prefijo in PREFIJOS:
        if nombre.startswith(prefijo):
            nombre = nombre[len(prefijo):]
    return (nombre[:1].upper() + nombre[1:]) or "?"


def leer_procesos():
    """[(KB, ruta del ejecutable)] de todos los procesos, según ps (con RAM_SIMULAR_PS, la salida guardada en ese archivo)."""
    simulado = os.environ.get("RAM_SIMULAR_PS")
    salida = correr(PS) if simulado is None else leer_simulado(simulado)
    lista = []
    for linea in salida.splitlines():
        rss, _, ruta = linea.strip().partition(" ")
        try:
            kb = int(rss)
        except ValueError as error:
            raise Falla("no entendí una línea de ps: %r" % linea) from error
        lista.append((kb, ruta.strip()))
    return lista


def apps_por_ram(lista=None):
    """[(nombre, procesos, KB)] de mayor a menor RSS, sumando los procesos de cada familia."""
    familias = {}
    for kb, ruta in (leer_procesos() if lista is None else lista):
        total = familias.setdefault(familia(ruta), [0, 0])
        total[0] += 1
        total[1] += kb
    return sorted(((n, c, kb) for n, (c, kb) in familias.items()), key=lambda f: -f[2])


def apps_o_vacio():
    """Las apps por RAM; si ps falla, lo avisa y el semáforo sale igual, sin ellas."""
    try:
        return apps_por_ram()
    except (Falla, OSError) as error:
        aviso("sin lista de apps: %s" % error)
        return []


def apps_del_titulo():
    """Las 3 apps del título: la lista guardada si tiene menos de APPS_VIDA s; si no, ps y se guarda."""
    try:
        archivo = os.path.join(carpeta_privada(), "apps.json")
    except (Falla, OSError) as error:
        aviso("sin lista de apps guardada: %s" % error)
        return apps_o_vacio()[:3]
    ahora = time.time()
    guardada = leer_json(archivo, apps_validas)
    if guardada is not None and 0 <= ahora - guardada["t"] < APPS_VIDA:
        return [tuple(a) for a in guardada["apps"]]
    apps = apps_o_vacio()[:3]
    if apps:
        try:
            guardar_json(archivo, {"t": ahora, "apps": apps})
        except OSError as error:
            aviso("no pude guardar la lista de apps: %s" % error)
    return apps


def formato_tamano(kb):
    mb = kb / 1024
    return "%.1f GB" % (mb / 1024) if round(mb) >= 1024 else "%d MB" % round(mb)


def formato_app(nombre, procesos, kb, ancho=MAX_NOMBRE):
    cuenta = " ×%d" % procesos if procesos > 1 else ""
    return "%s%s %s" % (nombre[:ancho], cuenta, formato_tamano(kb))


def formato_ritmo(ritmo):
    return ("%.0f MB/s" if ritmo >= 10 else "%.1f MB/s") % ritmo


def semaforo(nivel, ritmo):
    return ROJO if ritmo is not None and ritmo > UMBRAL_RITMO else NIVELES[nivel][0]


def texto_compacto(icono, ritmo, apps):
    if icono == VERDE:
        return icono
    partes = []
    if icono == ROJO and ritmo is not None:
        partes.append("swap " + formato_ritmo(ritmo))
    if apps:
        partes.append(formato_app(*apps[0]))
    return " ".join(filter(None, [icono, " · ".join(partes)]))


def texto_detalle(icono, nivel, swap_mb, ritmo, apps):
    ritmo_texto = "—" if ritmo is None else formato_ritmo(ritmo) + (" (alto)" if ritmo > UMBRAL_RITMO else "")
    partes = ["%s %s" % (icono, NIVELES[nivel][1]), "swap %d MB" % round(swap_mb), "ritmo " + ritmo_texto]
    if apps:
        partes.append(", ".join(formato_app(*a) for a in apps[:3]))
    return " · ".join(partes)


def json_btt(texto, icono):
    """El JSON que BetterTouchTool acepta de un widget de script: texto y colores del semáforo."""
    fondo, color_texto = COLORES[icono]
    return json.dumps({"text": texto, "BTTTouchBarButtonColor": fondo, "BTTTouchBarFontColor": color_texto},
                      ensure_ascii=False)


def mostrar_detalle(texto):
    """Imprime el detalle y lo muestra como notificación (el texto va por argumento, no dentro del guion)."""
    if os.environ.get("RAM_SIMULAR_NOTIFICACION") == "1":
        escribir("simulado: mostraría la notificación '%s'" % texto)
        return
    escribir(texto)
    correr(["/usr/bin/osascript", "-", texto], entrada=GUION_NOTIFICACION.encode("ascii"))


# --- liberar ---------------------------------------------------------------------------------------------------
# Por qué no hay un 'borrar el swap', y por eso las opciones son cerrar una app o reiniciar: el swap es memoria de los
# programas que el núcleo pasó al disco, y ningún comando de usuario la vacía. Se libera cuando se cierra el programa
# dueño o cuando algo vuelve a leerla, no porque baje la presión (puede haber presión normal y GB de swap). `purge` solo
# vacía la caché de archivos del disco, no esa memoria (man purge), y pide sudo: no se usa. Reiniciar la deja en cero.


def leer_ram_total():
    """MB de RAM de la Mac."""
    salida = correr(SYSCTL_RAM).strip()
    try:
        return int(salida) / MB
    except ValueError as error:
        raise Falla("no entendí hw.memsize: %r" % salida) from error


def leer_memoria_usada():
    """MB de memoria usada, como la cuenta el Monitor de Actividad: app (anónimas menos purgables) + cableada + comprimida."""
    lineas = correr(VM_STAT).splitlines()

    def paginas(nombre):
        return next(int(l.split(":")[1].strip().rstrip(".")) for l in lineas if l.startswith(nombre + ":"))

    try:
        pagina = int(lineas[0].split("page size of")[1].split()[0])
        usadas = (paginas("Anonymous pages") - paginas("Pages purgeable")
                  + paginas("Pages wired down") + paginas("Pages occupied by compressor"))
    except (IndexError, ValueError, StopIteration) as error:
        raise Falla("no entendí la salida de vm_stat") from error
    return usadas * pagina / MB


def foto_memoria():
    """(nivel de presión, MB de swap en uso, MB de memoria usada) de este momento."""
    nivel, swap_mb = leer_sysctl()
    return nivel, swap_mb, leer_memoria_usada()


def bundle_externo(ruta):
    """La carpeta de la .app más externa de un ejecutable ("/Applications/Spotify.app"), o None si no está dentro de una."""
    dentro = ruta.find(".app/")
    return ruta[:dentro + 4] if dentro != -1 else None


def apps_abiertas():
    """{ruta del .app: [(bundle id, tipo), ...]} de lo que macOS tiene abierto, según `lsappinfo list`: una pareja por cada
    copia abierta (dos Chrome con perfiles distintos son dos, cada una con su pid).
    El tipo es Foreground (sale en el Dock), UIElement (solo barra de menús) o BackgroundOnly (sin interfaz)."""
    simulado = os.environ.get("RAM_SIMULAR_APPS")
    texto = correr([LSAPPINFO, "list"]) if simulado is None else leer_simulado(simulado)
    abiertas, actual = {}, {}
    for linea in texto.splitlines() + [" 0) fin"]:   # la última fila cierra el último bloque
        fila = linea.strip()
        if fila.partition(") ")[0].isdigit():       # ` 14) "Finder" ASN:0x0-0x2d02d:` abre el bloque de una app
            if len(actual) == 3:
                abiertas.setdefault(actual["ruta"], []).append((actual["id"], actual["tipo"]))
            actual = {}
        elif fila.startswith('bundleID="'):
            actual["id"] = fila[len('bundleID="'):].partition('"')[0]
        elif fila.startswith('bundle path="'):
            actual["ruta"] = fila[len('bundle path="'):].partition('"')[0]
        elif fila.startswith("pid = ") and ' type="' in fila:
            actual["tipo"] = fila.partition(' type="')[2].partition('"')[0]
    if texto.strip() and not abiertas:
        raise Falla("no entendí la salida de lsappinfo")
    return abiertas


def protegida(bundle, bundle_id):
    """True si esa app nunca se ofrece cerrar (ver NUNCA_NOMBRES y las demás listas)."""
    nombre = bundle.rpartition("/")[2][:-4].lower()   # "/Applications/Terminal.app" -> "terminal"
    ident = bundle_id.lower()
    return (nombre in NUNCA_NOMBRES or nombre.startswith(NUNCA_PREFIJO_NOMBRE)
            or ident in NUNCA_IDS or ident.startswith(NUNCA_PREFIJO_ID)
            or bundle.startswith(RUTAS_SISTEMA))


def apps_cerrables(lista):
    """([(nombre, procesos, KB, bundle id)], [(nombre, copias)]), las dos de mayor a menor RAM.
    La primera: solo apps normales con interfaz (Foreground) y una sola copia abierta, sin las protegidas y sin las que
    liberarían menos de MIN_LIBERA_KB; los procesos se suman por .app, como hace apps_por_ram.
    La segunda: las apps que cumplirían todo eso pero tienen más de una copia Foreground abierta (por ejemplo dos Chrome con
    perfiles distintos). No se ofrecen: `quit` por bundle id le llegaría a una copia cualquiera, y el diálogo le dice al
    usuario que las cierre él."""
    grupos = {}
    for kb, ruta in lista:
        bundle = bundle_externo(ruta)
        if bundle is not None:
            grupo = grupos.setdefault(bundle, [familia(ruta), 0, 0])
            grupo[1] += 1
            grupo[2] += kb
    if not grupos:
        return [], []
    abiertas = apps_abiertas()
    cerrables, con_copias = [], []
    for bundle, (nombre, cuenta, kb) in grupos.items():
        ids = [ident for ident, tipo in abiertas.get(bundle, []) if tipo == "Foreground"]   # una por copia que sale en el Dock
        if not ids or not ids[0] or kb < MIN_LIBERA_KB or protegida(bundle, ids[0]):
            continue
        if len(ids) > 1:
            con_copias.append((kb, nombre, len(ids)))
        else:
            cerrables.append((nombre, cuenta, kb, ids[0]))
    return (sorted(cerrables, key=lambda a: -a[2]),
            [(nombre, copias) for _, nombre, copias in sorted(con_copias, key=lambda a: -a[0])])


def formato_mb(mb):
    return formato_tamano(mb * 1024)


def formato_ram(mb):
    return "%g GB" % round(mb / 1024, 1)


def texto_dialogo(nivel, swap_mb, ram_mb, pesadas, nota, copias=()):
    """El texto del diálogo, en palabras simples; `nota` es lo que dice la última línea si no hay apps que ofrecer y
    `copias` las apps con más de una copia abierta, que no se ofrecen: [(nombre, copias)]."""
    swap = "no usa swap" if swap_mb < 1 else "tiene %s de swap en uso" % formato_mb(swap_mb)
    lineas = [
        "Tu Mac %s (%s)." % (swap, NIVELES[nivel][1]),
        "",
        "El swap es memoria que macOS pasó al disco porque los %s de RAM no alcanzan: si crece mucho, la Mac se pone "
        "lenta y el SSD se desgasta." % formato_ram(ram_mb),
        "No se puede borrar a mano: baja al cerrar las apps que lo usan y queda en cero al reiniciar.",
        "",
    ]
    if pesadas:
        lineas += ["Lo que más pesa hoy: %s." % ", ".join(formato_app(*a, ancho=40) for a in pesadas), ""]   # aquí sí caben los nombres enteros
    if copias:
        lineas += ["%s tiene %d copias abiertas: ciérralas tú." % (nombre[:40], cuenta) for nombre, cuenta in copias] + [""]
    lineas.append(nota or "¿Qué hago? (La cifra de cada app es la RAM que ocupa hoy.)")
    return "\n".join(lineas)


def texto_confirmacion(swap_mb):
    """El texto de la segunda confirmación del reinicio."""
    borra = "no hay swap que borrar" if swap_mb < 1 else "se borra todo el swap (hoy %s)" % formato_mb(swap_mb)
    return ("¿Reiniciar la Mac ahora?\n\nAl reiniciar %s, pero se cierran todas las apps y todas las sesiones abiertas, "
            "como las de Claude Code. Si algo no está guardado, macOS te lo preguntará." % borra)


def filas_dialogo(cerrables):
    """Las filas de la lista: una por app que se puede cerrar, luego reiniciar y, al final, nada."""
    return (["Cerrar %s (libera ~%s)" % (a[0], formato_tamano(a[2])) for a in cerrables]
            + [ETIQUETA_REINICIAR, ETIQUETA_NADA])


def decidir(fila, cerrables):
    """(acción, app) de la fila elegida: 1 es la primera; 0 (Cancelar) o una fila que no existe no hacen nada."""
    if 1 <= fila <= len(cerrables):
        return "cerrar", cerrables[fila - 1]
    if fila == len(cerrables) + 1:
        return "reiniciar", None
    return "nada", None


def simular_dialogo(valor, texto, filas, cerrables, swap_mb, ram_mb):
    """RAM_SIMULAR_DIALOGO: cuenta qué diálogo saldría y qué se haría con `valor`, sin abrir ni cerrar nada."""
    if valor not in SIMULACIONES:
        raise Falla("RAM_SIMULAR_DIALOGO debe ser " + ", ".join(SIMULACIONES))
    if valor.startswith("app"):
        fila = int(valor[3:])
        if fila > len(cerrables):
            raise Falla("no hay una %s en la lista (hay %d)" % (valor, len(cerrables)))
    elif valor.startswith("reiniciar"):
        fila = len(cerrables) + 1
    else:
        fila = 0 if valor == "cancelar" else len(cerrables) + 2
    escribir("simulado: mostraría el diálogo '%s' con este texto:" % TITULO_DIALOGO)
    for linea in texto.split("\n"):
        escribir("  | " + linea)
    escribir("simulado: y esta lista (Intro elige '%s'; el botón Cancelar es como Nada):" % ETIQUETA_NADA)
    for etiqueta in filas:
        escribir("  - " + etiqueta)
    escribir("simulado: con la opción '%s':" % valor)
    accion, app = decidir(fila, cerrables)
    if accion == "cerrar":
        nombre, _, _, bundle_id = app
        escribir("  cerraría %s con `tell application id \"%s\" to quit`: cierre normal, que te deja guardar; nunca kill"
                 % (nombre, bundle_id))
        escribir("  esperaría hasta %d s a que se cierre y %d s más; luego mostraría la notificación con el swap y la memoria "
                 "de entonces (hoy: swap %s, memoria usada %s de %s)"
                 % (ESPERA_CIERRE, ESPERA_ASENTAR, formato_mb(swap_mb), formato_mb(leer_memoria_usada()), formato_ram(ram_mb)))
    elif accion == "reiniciar":
        escribir("  mostraría la segunda confirmación '%s', con Cancelar como botón predeterminado, y este texto:" % TITULO_REINICIO)
        for linea in texto_confirmacion(swap_mb).split("\n"):
            escribir("  | " + linea)
        if valor == "reiniciar":
            escribir("  al confirmar, pediría `tell application \"System Events\" to restart`; macOS pregunta por lo que no esté guardado")
        else:
            escribir("  al cancelar, no reiniciaría ni cerraría nada")
    else:
        escribir("  no cerraría ni reiniciaría nada")


def preguntar_lista(texto, filas):
    """El número de la fila que eligen (1 es la primera), o 0 si cancelan."""
    salida = correr([OSASCRIPT, "-", TITULO_DIALOGO, texto] + filas,
                    entrada=GUION_LISTA.encode("ascii"), espera=ESPERA_DIALOGO).strip()
    try:
        return int(salida)
    except ValueError as error:
        raise Falla("no entendí la respuesta del diálogo: %r" % salida) from error


def reiniciar(swap_mb):
    """Segunda confirmación y, si la dan, pide el reinicio; macOS pregunta por lo que no esté guardado."""
    respuesta = correr([OSASCRIPT, "-", texto_confirmacion(swap_mb), TITULO_REINICIO],
                       entrada=GUION_CONFIRMAR.encode("ascii"), espera=ESPERA_DIALOGO).strip()
    if respuesta != "reiniciar":
        escribir("Reinicio cancelado: no hice nada.")
        return
    correr([OSASCRIPT, "-"], entrada=GUION_REINICIAR.encode("ascii"), espera=ESPERA_ORDEN)
    escribir("Pedí el reinicio: macOS preguntará si hay algo sin guardar.")


def sigue_abierta(bundle_id):
    return "ASN:" in correr([LSAPPINFO, "find", "bundleid=" + bundle_id])


def esperar_cierre(bundle_id, segundos):
    """True si la app ya no está abierta: la revisa cada segundo hasta `segundos`; si se cerró, espera ESPERA_ASENTAR s más."""
    limite = time.monotonic() + segundos
    while sigue_abierta(bundle_id):
        if time.monotonic() >= limite:
            return False
        time.sleep(1)
    time.sleep(ESPERA_ASENTAR)
    return True


def texto_resultado(nombre, cerro, error, antes, ahora, ram_mb):
    """La notificación de después de cerrar: qué pasó con la app y el swap y la memoria de antes y de ahora."""
    if cerro:
        cabeza = "%s cerrada." % nombre
    elif error:
        razon = "la app no respondió"                       # -1712: se acabó el tiempo
        if "-1743" in error:
            razon = "falta el permiso de Automatización"
        elif "-128" in error:
            razon = "cancelaste el cierre"                  # dijeron Cancelar en el '¿guardar?' de la app
        cabeza = "No pude cerrar %s (%s)." % (nombre, razon)
    else:
        cabeza = "%s sigue abierta: quizá te pregunta si guardas algo." % nombre
    return "%s Swap %s (antes %s). Memoria usada %s de %s (antes %s). %s." % (
        cabeza, formato_mb(ahora[1]), formato_mb(antes[1]), formato_mb(ahora[2]), formato_ram(ram_mb),
        formato_mb(antes[2]), NIVELES[ahora[0]][1].capitalize())


def cerrar_y_avisar(app, ram_mb):
    """Cierra la app de forma normal, espera a que se vaya y avisa con el swap y la memoria de antes y de ahora."""
    nombre, _, _, bundle_id = app
    antes = foto_memoria()
    error = None
    try:
        correr([OSASCRIPT, "-", bundle_id], entrada=GUION_CERRAR.encode("ascii"), espera=ESPERA_ORDEN)
    except Falla as falla:
        error = str(falla)
        aviso(error)
    try:
        cerro = esperar_cierre(bundle_id, 0 if error else ESPERA_CIERRE)
        texto = texto_resultado(nombre, cerro, error, antes, foto_memoria(), ram_mb)
    except (Falla, OSError) as falla:
        texto = "Pedí cerrar %s, pero no pude comprobar el resultado: %s" % (nombre, falla)
    mostrar_detalle(texto)


def liberar():
    """El botón 'liberar': muestra el swap de hoy y deja cerrar una app, reiniciar o no hacer nada."""
    nivel, swap_mb = leer_sysctl()
    ram_mb = leer_ram_total()
    pesadas, cerrables, copias = [], [], []
    try:
        lista = leer_procesos()
        pesadas = apps_por_ram(lista)[:3]
        cerrables, copias = apps_cerrables(lista)
        cerrables, copias = cerrables[:3], copias[:3]
        nota = None if cerrables else (
            "No hay %sapps normales que pesen más de %s para cerrar. ¿Qué hago?"
            % ("otras " if copias else "", formato_tamano(MIN_LIBERA_KB)))
    except (Falla, OSError) as error:
        aviso("sin lista de apps: %s" % error)
        nota = "No pude revisar qué apps tienes abiertas. ¿Qué hago?"
    texto = texto_dialogo(nivel, swap_mb, ram_mb, pesadas, nota, copias)
    filas = filas_dialogo(cerrables)
    simulado = os.environ.get("RAM_SIMULAR_DIALOGO")
    if simulado is not None:
        simular_dialogo(simulado, texto, filas, cerrables, swap_mb, ram_mb)
        return 0
    accion, app = decidir(preguntar_lista(texto, filas), cerrables)
    if accion == "cerrar":
        cerrar_y_avisar(app, ram_mb)
    elif accion == "reiniciar":
        reiniciar(swap_mb)
    else:
        escribir("No hice nada.")
    return 0


def analizar(argv):
    """(modo, como_json) o None si los argumentos no son válidos."""
    como_json = argv[-1:] == ["--json"]
    args = argv[:-1] if como_json else argv
    if args == []:
        return "compacto", como_json
    if len(args) == 1 and args[0] in ("detalle", "top", "liberar") and not como_json:
        return args[0], False
    return None


def main(argv):
    pedido = analizar(argv)
    if pedido is None:
        aviso(USO)
        return 2
    modo, como_json = pedido
    try:
        if modo == "top":
            escribir(", ".join(formato_app(*a) for a in apps_por_ram()[:3]))
            return 0
        if modo == "liberar":
            return liberar()
        nivel, swap_mb = leer_sysctl()
        ritmo = ritmo_swap()
        icono = semaforo(nivel, ritmo)
        if modo == "detalle":
            mostrar_detalle(texto_detalle(icono, nivel, swap_mb, ritmo, apps_o_vacio()))
        else:
            texto = texto_compacto(icono, ritmo, [] if icono == VERDE else apps_del_titulo())
            escribir(json_btt(texto, icono) if como_json else texto)
    except (Falla, OSError) as error:
        aviso(str(error))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
