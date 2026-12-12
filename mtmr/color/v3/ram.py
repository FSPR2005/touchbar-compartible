#!/usr/bin/python3
"""Guardián de memoria para la Touch Bar. Solo informa, salvo `liberar`: ahí cierra algo únicamente si tú lo eliges.

COPIA DE LA V3 de scripts/ram.py (el original tiene candado y la huella ea3601a9…: no se toca). Lo nuevo es la sección 10.1 de
DISENO-V3.md: 'Liberar' también ofrece cerrar procesos que no se usan, y `ram.py basura` los enseña sin cerrar nada (sección
'procesos que no se usan', más abajo: qué es un candidato, qué nunca lo es y cómo se revisa). El título, `detalle`, `top` y las
opciones que ya tenía `liberar` salen igual que en el original. Un comando que se cuelga recibe SIGTERM: este archivo nunca manda
SIGKILL, ni a lo que cierra ni a sus propios comandos.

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
                     copia abierta (dos Chrome con perfiles distintos) no se ofrece: el diálogo dice que la cierres tú.
                     v3: si hay procesos que no se usan, el diálogo trae además 'Cerrar procesos que no se usan (N, X MB)':
                     abre una lista para elegir varios (los huérfanos vienen marcados; las sesiones de Claude, no), vuelve a
                     revisar justo antes de cerrar, cierra con SIGTERM, espera hasta 5 s, comprueba, nunca usa SIGKILL y
                     avisa con una notificación; cada uso queda en el contador como `ram-limpiar.barra`
  ram.py basura      (v3) los candidatos con pid, familia, RSS, edad, razón y el resultado de cada revisión de 'no se usa',
                     las sesiones de Claude abiertas y lo que nunca se ofrece; tarda 5 s (la muestra de CPU). Solo lee:
                     no cierra nada ni le pregunta a Terminal cuál es la pestaña al frente

Guarda lo que necesita entre corridas (muestra de swap y lista de apps) en /tmp/ram-guardian-<uid>/, carpeta
y archivos solo del usuario. Para ver cómo se ve cada caso sin esperar a que ocurra: RAM_SIMULAR_NIVEL=1|2|4
y RAM_SIMULAR_RITMO=<MB/s>; RAM_ESTADO_DIR=<carpeta> mueve esa carpeta (solo para pruebas).
RAM_SIMULAR_DIALOGO=app1|app2|app3|procesos|reiniciar|reiniciar-no|nada|cancelar no abre el diálogo ni cierra nada: imprime
qué diálogo mostraría y qué haría con esa opción. RAM_SIMULAR_PS=<archivo> y RAM_SIMULAR_APPS=<archivo> sustituyen
la salida de `ps` y de `lsappinfo list` (solo para pruebas).

Solo para pruebas, v3 (procesos que no se usan). Con CUALQUIER variable RAM_SIMULAR_* no se manda ninguna señal (os.kill no se
llama), no se abre la lista ni sale la notificación del cierre (se imprimen) y el contador solo se imprime; con TB_USO_DATOS=<carpeta
de prueba> además se escribe ahí, como en acciones.sh.
  RAM_SIMULAR_PS       además de las líneas 'RSS ruta' de antes, acepta bloques '#ps inicio', '#ps lista', '#ps cierre' y
                       '#ps despues' con la salida de `ps -Axww -o pid=,ppid=,uid=,tty=,stat=,etime=,time=,rss=,args=` en cada
                       momento (una fase sin bloque repite la anterior; una línea '!falla <texto>' hace fallar a ps) y '#launchd'
                       con los pid que lanzó launchd. La ruta del ejecutable es la primera palabra de args; el reloj avanza 5 s por
                       fase y no se espera de verdad. Sin líneas 'RSS ruta', la lista de apps sale del bloque '#ps inicio'
  RAM_SIMULAR_LSOF     bloques '#tcp inicio|lista|cierre' y '#cwd' con la salida de `lsof -F` (p<pid>, f<fd>, n<nombre>)
  RAM_SIMULAR_ESTADOS  carpeta con estados de Claude falsos (los de su subcarpeta cierre/ valen al cerrar)
  RAM_SIMULAR_PESTANA  la tty de la pestaña al frente de Terminal en inicio|lista|cierre (vacío: ninguna; falla: no se pudo leer)
  RAM_SIMULAR_LISTA    marcados (lo que viene marcado; es lo que se usa si falta), todos, cancelar o números de fila como 1,3
  RAM_SIMULAR_FRENTE   la app al frente que va al contador (si falta: Terminal)
  RAM_SIMULAR_APPS     también dice si Terminal está abierta (antes de preguntarle por la pestaña al frente)
  RAM_USO_DIR          la carpeta de uso_nucleo.py (el filtro de la empresa)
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
USO = "uso: ram.py [--json] | detalle | top | liberar | basura"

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
SIMULACIONES = ("app1", "app2", "app3", "procesos", "reiniciar", "reiniciar-no", "nada", "cancelar")   # RAM_SIMULAR_DIALOGO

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


def ejecutar(comando, entrada=None, espera=10, codigos=(0,)):
    """(código, salida, errores) de un comando. Un código fuera de `codigos` es una Falla con lo que dijo en stderr. Si se cuelga
    más de `espera` s le manda SIGTERM, le da 2 s y lo dice; nunca SIGKILL (v3: subprocess.run, el del original, sí lo mandaría)."""
    proceso = subprocess.Popen(comando, stdin=None if entrada is None else subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        salida, errores = proceso.communicate(entrada, timeout=espera)
    except subprocess.TimeoutExpired as error:
        proceso.terminate()   # SIGTERM
        try:
            proceso.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            pass   # sigue vivo y así se queda: nunca SIGKILL
        raise Falla("%s tardó más de %d s" % (comando[0], espera)) from error
    if proceso.returncode not in codigos:
        raise Falla("%s falló: %s" % (comando[0], errores.decode("utf-8", "replace").strip()))
    return proceso.returncode, salida.decode("utf-8", "replace"), errores.decode("utf-8", "replace")


def correr(comando, entrada=None, espera=10):
    """La salida de un comando; si falla o se cuelga (más de `espera` s), lo dice con su nombre."""
    return ejecutar(comando, entrada, espera)[1]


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
    salida = correr(PS) if simulado is None else texto_ps_de_apps(simulado)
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


def texto_dialogo(nivel, swap_mb, ram_mb, pesadas, nota, copias=(), linea_procesos=None):
    """El texto del diálogo, en palabras simples; `nota` es lo que dice la última línea si no hay apps que ofrecer y
    `copias` las apps con más de una copia abierta, que no se ofrecen: [(nombre, copias)]. v3: `linea_procesos` (si la hay) va
    antes de la pregunta; sin ella el texto es el del original."""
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
    if linea_procesos:
        lineas += [linea_procesos, ""]
    lineas.append(nota or "¿Qué hago? (La cifra de cada app es la RAM que ocupa hoy.)")
    return "\n".join(lineas)


def texto_confirmacion(swap_mb):
    """El texto de la segunda confirmación del reinicio."""
    borra = "no hay swap que borrar" if swap_mb < 1 else "se borra todo el swap (hoy %s)" % formato_mb(swap_mb)
    return ("¿Reiniciar la Mac ahora?\n\nAl reiniciar %s, pero se cierran todas las apps y todas las sesiones abiertas, "
            "como las de Claude Code. Si algo no está guardado, macOS te lo preguntará." % borra)


def filas_dialogo(cerrables, opcion_procesos=None):
    """Las filas de la lista: una por app que se puede cerrar, luego (v3) la de los procesos que no se usan si la hay, reiniciar
    y, al final, nada."""
    return (["Cerrar %s (libera ~%s)" % (a[0], formato_tamano(a[2])) for a in cerrables]
            + ([opcion_procesos] if opcion_procesos else []) + [ETIQUETA_REINICIAR, ETIQUETA_NADA])


def decidir(fila, cerrables, con_procesos=False):
    """(acción, app) de la fila elegida: 1 es la primera; 0 (Cancelar) o una fila que no existe no hacen nada. v3: con la fila
    de los procesos que no se usan, esa va justo después de las apps."""
    if 1 <= fila <= len(cerrables):
        return "cerrar", cerrables[fila - 1]
    fila -= len(cerrables)
    if con_procesos:
        if fila == 1:
            return "procesos", None
        fila -= 1
    if fila == 1:
        return "reiniciar", None
    return "nada", None


def simular_dialogo(valor, texto, filas, cerrables, swap_mb, ram_mb, ronda=None, frente="-"):
    """RAM_SIMULAR_DIALOGO: cuenta qué diálogo saldría y qué se haría con `valor`, sin abrir ni cerrar nada. v3: `ronda` es la
    revisión de procesos que no se usan cuando el diálogo trae esa opción (None si no la trae)."""
    if valor not in SIMULACIONES:
        raise Falla("RAM_SIMULAR_DIALOGO debe ser " + ", ".join(SIMULACIONES))
    con_procesos = ronda is not None
    if valor.startswith("app"):
        fila = int(valor[3:])
        if fila > len(cerrables):
            raise Falla("no hay una %s en la lista (hay %d)" % (valor, len(cerrables)))
    elif valor == "procesos":
        if not con_procesos:
            raise Falla("no hay la opción de procesos en la lista: no encontré procesos que no se usen")
        fila = len(cerrables) + 1
    elif valor.startswith("reiniciar"):
        fila = len(cerrables) + 1 + con_procesos
    else:
        fila = 0 if valor == "cancelar" else len(cerrables) + 2 + con_procesos
    escribir("simulado: mostraría el diálogo '%s' con este texto:" % TITULO_DIALOGO)
    for linea in texto.split("\n"):
        escribir("  | " + linea)
    escribir("simulado: y esta lista (Intro elige '%s'; el botón Cancelar es como Nada):" % ETIQUETA_NADA)
    for etiqueta in filas:
        escribir("  - " + etiqueta)
    escribir("simulado: con la opción '%s':" % valor)
    accion, app = decidir(fila, cerrables, con_procesos)
    if accion == "procesos":
        limpiar_procesos(ronda, ram_mb, frente)   # con RAM_SIMULAR_DIALOGO todo lo de ahí se simula: no manda señales ni abre la lista
    elif accion == "cerrar":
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
    """El botón 'liberar': muestra el swap de hoy y deja cerrar una app, cerrar procesos que no se usan (v3), reiniciar o no
    hacer nada."""
    nivel, swap_mb = leer_sysctl()
    ram_mb = leer_ram_total()
    frente = app_al_frente()   # para el contador: la app que estaba al frente al tocar, antes de que salga el diálogo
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
    ronda, opcion, linea = revision_para_liberar()
    texto = texto_dialogo(nivel, swap_mb, ram_mb, pesadas, nota, copias, linea)
    filas = filas_dialogo(cerrables, opcion)
    simulado = os.environ.get("RAM_SIMULAR_DIALOGO")
    if simulado is not None:
        simular_dialogo(simulado, texto, filas, cerrables, swap_mb, ram_mb, ronda if opcion else None, frente)
        return 0
    accion, app = decidir(preguntar_lista(texto, filas), cerrables, opcion is not None)
    if accion == "cerrar":
        cerrar_y_avisar(app, ram_mb)
    elif accion == "procesos":
        limpiar_procesos(ronda, ram_mb, frente)
    elif accion == "reiniciar":
        reiniciar(swap_mb)
    else:
        escribir("No hice nada.")
    return 0


# --- procesos que no se usan (v3, DISENO-V3.md §10.1) -----------------------------------------------------------------------
# Candidatos (solo procesos de este usuario):
#   1. Huérfano: su padre ya murió (PPID 1), no tiene terminal, no es un trabajo que launchd lanzó a propósito (`launchctl list`) y
#      es de una familia de trabajo (FAMILIAS; un sh, bash o zsh solo si no es interactivo). En la lista viene marcado.
#   2. Sesión de Claude sin uso: un claude con terminal cuyo archivo de estado (/tmp/claude-estado-<uid>/) dice 'listo' y no cambia
#      desde hace HORAS_SESION h o más, que no es la pestaña al frente de Terminal. En la lista no viene marcada. Cerrarla no borra
#      nada: la conversación queda guardada y se retoma con `claude --resume`.
# Nunca (se reporta la primera regla que aplica): ram.py y quien lo lanzó; zombis; caffeinate; el vigía, la alarma de swap, MTMR y
#   lo que lanzan (y lo que trae en sus argumentos la carpeta de la Touch Bar), con sus hijos; /System, /usr/libexec y /usr/sbin;
#   apps de /Applications y ~/Applications; los hijos de una sesión de Claude viva; cualquier proceso con terminal que no sea claude;
#   lo que lanzó launchd; un huérfano cuya carpeta está dentro de la de una sesión de Claude viva (macOS no deja leer el entorno de
#   otro proceso, así que no hay otra forma de saber si salió de esa sesión: se protege por si acaso) o dentro de la carpeta de la
#   Touch Bar (pruebas y guiones del proyecto que pudo dejar una sesión que sigue viva); y lo que usa CPU. Lo que no
#   se pudo revisar (launchd, su carpeta, sus conexiones, la pestaña al frente) tampoco se ofrece: un fallo nunca cuenta como 'nada'.
# Revisión de 'no se usa', justo antes de enseñar la lista y otra vez justo antes de cerrar: tiempo de CPU sin cambio en una muestra de
#   MUESTRA_CPU_S s o más (en 'Liberar', la primera va del primer vistazo hasta que eliges la opción y la segunda de la lista al
#   cierre: si tardas más, la muestra es más larga, nunca más corta); sin conexiones TCP establecidas (`lsof -a -p <pid> -i TCP -s
#   TCP:ESTABLISHED`); vivo desde hace EDAD_MIN_S s o más; y, en las sesiones, el estado y la hora del archivo. Si algo cambió entre la
#   lista y el cierre (usó CPU, abrió una conexión, su sesión se usó, su pid ya es de otro proceso), se salta y se avisa.
# Se cierra con SIGTERM (mandar_senal: la única llamada a os.kill de este archivo), se espera hasta ESPERA_TERM_S s y se comprueba con
#   ps; lo que siga abierto se reporta y nunca se fuerza con SIGKILL.

FAMILIAS = ("node", "python", "ffmpeg", "sh", "bash", "zsh", "osascript", "sleep", "tail", "npm", "npx", "uv", "bun", "deno", "claude")
SHELLS = ("sh", "bash", "zsh")
HORAS_SESION = 12          # h: una sesión 'lista' sin cambios desde hace esto o más es candidata (parámetro del diseño)
EDAD_MIN_S = 600           # s: lo que lleva menos de 10 min abierto no se ofrece
MUESTRA_CPU_S = 5          # s: duración mínima de cada muestra de CPU
CPU_MAX_PCT = 0.0          # % de un núcleo durante la muestra; 0 = 'tiempo de CPU sin cambio', como dice el diseño
CPU_MAX_PCT_SESION = 0.0   # lo mismo para las sesiones de Claude (ojo: aun 'listas', hoy gastan algo de CPU; ver las notas de la v3)
TCP_SESION = True          # las sesiones también deben estar sin conexiones TCP establecidas (diseño; hoy todas tienen alguna)
ESPERA_TERM_S = 5          # s: tras SIGTERM, cuánto se espera a que se cierre; lo que siga abierto se reporta, nunca se fuerza
REVISA_TERM_S = 0.5        # s: cada cuánto se revisa mientras tanto
MAX_CARPETA = 12           # letras de la carpeta de una sesión, como en el panel Claudes
TB = "__CASA__/touchbar"   # rutas absolutas, como las demás del proyecto
MARCA_TB = "/touchbar/"                       # quien la trae en sus argumentos es de la Touch Bar
VIGIA = "/instalador/siempre/vigia-mtmr.sh"
ALARMA = "/swap/aviso-swap.sh"
RUTAS_SISTEMA_PROC = ("/System/", "/usr/libexec/", "/usr/sbin/")
PY_REGISTRAR = ["/usr/bin/python3", "-I", "-S", "-X", "pycache_prefix=__CASA__/Library/Caches/com.apple.python",
                TB + "/uso/registrar.py"]   # el mismo $py y el mismo registrar.py que usa v3/acciones.sh
BOTON_LIMPIAR = "ram-limpiar.barra"
TITULO_PROCESOS = "Procesos que no se usan"
ETIQUETA_PROCESOS = "Cerrar procesos que no se usan (%d, %s)"
ESTADOS_CLAUDE = ("trabajando", "te-necesita", "error", "listo")
FASES = ("inicio", "lista", "cierre", "despues")
PASO_SIMULADO = 5          # s que avanza el reloj simulado de una fase a la siguiente (con RAM_SIMULAR_PS)
COLUMNAS_PS = "pid=,ppid=,uid=,tty=,stat=,etime=,time=,rss=,args="
PS_FOTO = ["/bin/ps", "-Axww", "-o", COLUMNAS_PS]
PS_PIDS = ["/bin/ps", "-ww", "-o", COLUMNAS_PS, "-p"]
LSOF = "/usr/sbin/lsof"
LAUNCHCTL = "/bin/launchctl"
SIN_TERMINAL = ("??", "-", "")

MOTIVOS = {
    "propio": "es ram.py o quien lo lanzó",
    "zombi": "zombi: ya terminó",
    "sin-ruta": "no pude leer su ejecutable",
    "caffeinate": "caffeinate: alguien lo puso a propósito",
    "vigia": "el vigía de MTMR o lo que lanza",
    "alarma": "la alarma de swap o lo que lanza",
    "touchbar": "la Touch Bar: MTMR, sus guiones y lo que lanzan",
    "sistema": "del sistema (/System, /usr/libexec o /usr/sbin)",
    "app": "de una app de /Applications",
    "hijo-claude": "hijo de una sesión de Claude viva",
    "carpeta-claude": "huérfano dentro de la carpeta de una sesión de Claude viva (puede ser suyo)",
    "carpeta-touchbar": "huérfano dentro de la carpeta de la Touch Bar (pruebas y guiones del proyecto)",
    "terminal": "tiene terminal y no es claude",
    "launchd": "lo lanzó launchd a propósito",
    "sin-launchd": "no pude revisar si lo lanzó launchd",
    "sin-carpeta": "no pude revisar su carpeta",
    "interactivo": "shell interactivo",
    "padre-vivo": "su padre sigue vivo: no es huérfano",
    "familia": "no es de una familia de trabajo",
    "sesion-sin-estado": "sin un archivo de estado de Claude que coincida",
    "sesion-ocupada": "su estado no es 'listo'",
    "sesion-reciente": "lista desde hace menos de %d h" % HORAS_SESION,
    "sesion-al-frente": "es la pestaña al frente de Terminal",
    "sesion-sin-pestana": "no pude saber qué pestaña tienes al frente",
}

# Solo ASCII, como los de arriba. La tty de la pestaña al frente de Terminal; 'ninguna' si no hay ventana con pestañas. Los errores de
# permiso (-1743, -1744) y de tiempo (-1712) sí salen como error: así no se confunden con 'ninguna'.
GUION_PESTANA = """on run
    try
        tell application "Terminal" to return tty of selected tab of front window
    on error mensaje number numero
        if numero is -1743 or numero is -1744 or numero is -1712 then error mensaje number numero
        return "ninguna"
    end try
end run
"""
# La lista de procesos (argumentos: título, texto, cuántas filas vienen marcadas al abrir y las filas; las marcadas son las
# primeras). Devuelve los números de las filas elegidas separados por espacios, o nada si cancelan. Cada fila lleva el pid, así
# que no hay dos iguales.
GUION_VARIOS = """on run argv
    set marcadas to (item 3 of argv) as integer
    set filas to items 4 thru -1 of argv
    if marcadas > 0 then
        set elegidas to choose from list filas with title (item 1 of argv) with prompt (item 2 of argv) default items (items 1 thru marcadas of filas) OK button name "Cerrar" cancel button name "Cancelar" with multiple selections allowed
    else
        set elegidas to choose from list filas with title (item 1 of argv) with prompt (item 2 of argv) OK button name "Cerrar" cancel button name "Cancelar" with multiple selections allowed
    end if
    if elegidas is false then return ""
    set salida to ""
    repeat with i from 1 to count of filas
        if elegidas contains {item i of filas} then set salida to salida & i & " "
    end repeat
    return salida
end run
"""


def en_prueba():
    """True con cualquier variable RAM_SIMULAR_*: entonces no se manda ninguna señal, no se abre la lista, no sale la notificación
    del cierre y el contador solo se imprime."""
    return any(clave.startswith("RAM_SIMULAR_") for clave in os.environ)


def datos_simulados():
    """True si los procesos vienen de RAM_SIMULAR_PS: entonces el reloj es simulado y no se espera de verdad."""
    return os.environ.get("RAM_SIMULAR_PS") is not None


_bloques = {}


def bloques_de(archivo):
    """{clave: [líneas]} de un archivo de prueba con bloques '#clave' ('#ps inicio', '#tcp lista', '#cwd'...); lo de antes del
    primer bloque va en la clave ''."""
    if archivo not in _bloques:
        bloques, actual = {"": []}, ""
        for linea in leer_simulado(archivo).splitlines():
            if linea.startswith("#"):
                actual = " ".join(linea[1:].split())
                bloques.setdefault(actual, [])
            else:
                bloques[actual].append(linea)
        _bloques[archivo] = bloques
    return _bloques[archivo]


def bloque_de_fase(bloques, tipo, fase, con_fase=False):
    """Las líneas de '#<tipo> <fase>'; si esa fase no tiene bloque, las de la última fase anterior que lo tenga; None si ninguna.
    Con `con_fase`, (líneas, fase del bloque que se usó)."""
    for anterior in reversed(FASES[:FASES.index(fase) + 1]):
        lineas = bloques.get("%s %s" % (tipo, anterior))
        if lineas is not None:
            return (lineas, anterior) if con_fase else lineas
    return (None, fase) if con_fase else None


def revisar_falla(lineas, que):
    """En un bloque de prueba, una línea '!falla <texto>' hace fallar a ese comando."""
    for linea in lineas:
        if linea.startswith("!falla"):
            raise Falla("%s falló (simulado): %s" % (que, linea[6:].strip()))


def texto_ps_de_apps(archivo):
    """El texto 'RSS ruta' que lee leer_procesos de un RAM_SIMULAR_PS: el archivo entero si no tiene bloques (como en el original);
    si los tiene, las líneas de antes del primero o, si no hay, las del bloque '#ps inicio' (RSS y la primera palabra de args)."""
    bloques = bloques_de(archivo)
    if len(bloques) == 1:
        return leer_simulado(archivo)
    if any(linea.strip() for linea in bloques[""]):
        return "\n".join(bloques[""])
    lineas = bloque_de_fase(bloques, "ps", "inicio") or []
    revisar_falla(lineas, "ps")
    salida = []
    for linea in lineas:
        if linea.strip():
            p = proceso_de_linea(linea)
            salida.append("%d %s" % (p.kb, p.args.split(None, 1)[0] if p.args else "?"))
    return "\n".join(salida)


class Proceso:
    """Un proceso según ps; `ruta` (el ejecutable de verdad) y `fam` solo se llenan en los de este usuario."""
    __slots__ = ("pid", "ppid", "uid", "tty", "stat", "edad", "cpu", "kb", "args", "ruta", "fam", "arranque")

    def __init__(self, pid, ppid, uid, tty, stat, edad, cpu, kb, args):
        self.pid, self.ppid, self.uid, self.tty, self.stat = pid, ppid, uid, tty, stat
        self.edad, self.cpu, self.kb, self.args = edad, cpu, kb, args
        self.ruta = self.fam = self.arranque = None


def segundos_etime(texto):
    """Segundos de un '[[dd-]hh:]mm:ss' de ps (etime)."""
    dias, _, resto = texto.rpartition("-")
    partes = [int(parte) for parte in resto.split(":")]
    if len(partes) == 2:
        partes = [0] + partes
    if len(partes) != 3:
        raise ValueError(texto)
    return (int(dias) if dias else 0) * 86400 + partes[0] * 3600 + partes[1] * 60 + partes[2]


def segundos_cpu(texto):
    """Segundos de un tiempo de CPU de ps (time): 'mm:ss.ss', con horas y días si hacen falta."""
    dias, _, resto = texto.rpartition("-")
    partes = resto.split(":")
    if not 1 <= len(partes) <= 3:
        raise ValueError(texto)
    total = float(partes[-1])
    for i, parte in enumerate(reversed(partes[:-1])):
        total += int(parte) * (60, 3600)[i]
    return (int(dias) if dias else 0) * 86400 + total


def proceso_de_linea(linea):
    """Un Proceso de una línea de `ps -o pid=,ppid=,uid=,tty=,stat=,etime=,time=,rss=,args=`."""
    partes = linea.split(None, 8)
    try:
        if len(partes) < 8:
            raise ValueError("faltan columnas")
        return Proceso(int(partes[0]), int(partes[1]), int(partes[2]), partes[3], partes[4], segundos_etime(partes[5]),
                       segundos_cpu(partes[6]), int(partes[7]), partes[8].strip() if len(partes) > 8 else "")
    except ValueError as error:
        raise Falla("no entendí una línea de ps: %r" % linea[:120]) from error


_libproc = []


def ruta_ejecutable(pid):
    """La ruta real del ejecutable (proc_pidpath de libproc: ps solo da el nombre con que lo llamaron, 'node' o 'sleep'), o None."""
    if not _libproc:
        try:
            import ctypes
            biblioteca = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
            biblioteca.proc_pidpath.argtypes = (ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32)
            biblioteca.proc_pidpath.restype = ctypes.c_int
            _libproc.append((biblioteca.proc_pidpath, ctypes.create_string_buffer(4096)))
        except (ImportError, OSError, AttributeError) as error:
            aviso("sin libproc (%s): no sé el ejecutable de ningún proceso, así que no ofrezco ninguno" % error)
            _libproc.append(None)
    if _libproc[0] is None:
        return None
    funcion, memoria = _libproc[0]
    return memoria.value.decode("utf-8", "surrogateescape") if funcion(pid, memoria, 4096) > 0 else None


def familia_proceso(ruta, args):
    """La familia de trabajo de un proceso (FAMILIAS), 'caffeinate' o None. El python de /usr/bin corre como '…/Python.app/…/Python';
    '-zsh' es zsh (en prueba la ruta es la primera palabra de args)."""
    base = ruta.rpartition("/")[2].lstrip("-").lower()
    if base == "claude":
        return "claude"
    if base.startswith("python"):
        return "python"
    if base == "node":
        if "@anthropic-ai/claude-code/" in args:
            return "claude"
        primero = args.split(None, 1)[0].rpartition("/")[2].lower() if args else ""
        for nombre in ("npm", "npx"):
            if primero == nombre or "/%s-cli.js" % nombre in args:
                return nombre
        return "node"
    if base in FAMILIAS or base == "caffeinate":
        return base
    return None


def interactivo(args):
    """True si un sh, bash o zsh es interactivo o de inicio de sesión ('-zsh', -i, -l, --login)."""
    partes = args.split()
    if not partes or partes[0].startswith("-"):
        return True
    for parte in partes[1:]:
        if not parte.startswith("-"):
            break   # lo que sigue ya es el guion o el comando
        if parte == "--login" or (not parte.startswith("--") and ("i" in parte[1:] or "l" in parte[1:])):
            return True
    return False


_reloj = []


def reloj(fase):
    """La hora de una foto: la de verdad o, con RAM_SIMULAR_PS, una que avanza PASO_SIMULADO s por fase."""
    if not datos_simulados():
        return time.time()
    if not _reloj:
        _reloj.append(time.time())
    return _reloj[0] + FASES.index(fase) * PASO_SIMULADO


def completar_muestra(desde):
    """Espera lo que falte para que pasen MUESTRA_CPU_S s desde `desde` (la hora de la foto anterior). Simulado: no espera."""
    if datos_simulados():
        return
    falta = MUESTRA_CPU_S - (time.time() - desde)
    if falta > 0:
        time.sleep(falta)


def lineas_ps(fase, pids=None):
    """(líneas de ps de una fase, segundos que hay que sumarle a la edad de cada proceso): todos los procesos o solo `pids`. En prueba,
    el bloque '#ps <fase>' de RAM_SIMULAR_PS; si esa fase no tiene bloque se repite el anterior con los procesos 5 s más viejos por
    fase (siguen ahí, sin gastar CPU)."""
    if datos_simulados():
        lineas, de_fase = bloque_de_fase(bloques_de(os.environ["RAM_SIMULAR_PS"]), "ps", fase, con_fase=True)
        lineas = lineas or []
        revisar_falla(lineas, "ps")
        return lineas, (FASES.index(fase) - FASES.index(de_fase)) * PASO_SIMULADO
    if pids is None:
        return correr(PS_FOTO).splitlines(), 0
    if not pids:
        return [], 0
    codigo, salida, errores = ejecutar(PS_PIDS + [",".join(str(pid) for pid in sorted(pids))], codigos=(0, 1))
    if codigo != 0 and errores.strip():   # 1 sin nada en stderr: ninguno de esos pid sigue vivo
        raise Falla("ps falló: %s" % errores.strip())
    return salida.splitlines(), 0


class Foto:
    """Los procesos de un momento, según ps."""

    def __init__(self, procesos, t):
        self.t = t
        self.por_pid = {p.pid: p for p in procesos}
        self.hijos = {}
        for p in procesos:
            if p.pid != p.ppid:
                self.hijos.setdefault(p.ppid, []).append(p.pid)

    def descendientes(self, raices):
        """Los pid que cuelgan (hijos, nietos...) de alguno de `raices`, sin las raíces."""
        raices = set(raices)
        vistos, pendientes = set(), list(raices)
        while pendientes:
            for hijo in self.hijos.get(pendientes.pop(), ()):
                if hijo not in vistos and hijo not in raices:
                    vistos.add(hijo)
                    pendientes.append(hijo)
        return vistos

    def con_descendientes(self, raices):
        raices = set(raices)
        return raices | self.descendientes(raices)

    def ancestros(self, pid):
        """El pid y los de su cadena de padres, sin launchd."""
        cadena = set()
        while pid > 1 and pid not in cadena:
            cadena.add(pid)
            p = self.por_pid.get(pid)
            if p is None:
                break
            pid = p.ppid
        return cadena


def leer_foto(fase, pids=None, con_rutas=True):
    """La foto de una fase: todos los procesos (o solo `pids`) y, con `con_rutas`, el ejecutable y la familia de los de este
    usuario (en prueba, el ejecutable es la primera palabra de args)."""
    t = reloj(fase)
    procesos = []
    lineas, desfase = lineas_ps(fase, pids)
    for linea in lineas:
        if linea.strip():
            p = proceso_de_linea(linea)
            if pids is None or p.pid in pids:
                p.edad += desfase
                p.arranque = t - p.edad
                procesos.append(p)
    if con_rutas:
        mi_uid, simulado = os.getuid(), datos_simulados()
        for p in procesos:
            if p.uid == mi_uid:
                p.ruta = (p.args.split(None, 1)[0] if p.args else None) if simulado else ruta_ejecutable(p.pid)
                p.fam = familia_proceso(p.ruta, p.args) if p.ruta else None
    return Foto(procesos, t)


def mismo_proceso(a, b):
    """True si `b` (de una foto posterior) es el mismo proceso que `a`: mismo pid, padre, usuario y argumentos, y arrancó a la misma
    hora (±2 s). Así un pid que macOS ya le dio a otro proceso no se confunde."""
    return (a.pid == b.pid and a.ppid == b.ppid and a.uid == b.uid and a.args == b.args
            and abs(a.arranque - b.arranque) <= 2)


def pids_launchd():
    """Los pid de los trabajos que launchd lanzó a propósito (`launchctl list`; en prueba, el bloque '#launchd' de RAM_SIMULAR_PS)."""
    if datos_simulados():
        lineas = bloques_de(os.environ["RAM_SIMULAR_PS"]).get("launchd", [])
        revisar_falla(lineas, "launchctl")
        return {int(linea) for linea in lineas if linea.strip()}
    pids = set()
    for linea in correr([LAUNCHCTL, "list"]).splitlines()[1:]:
        primero = linea.split("\t", 1)[0].strip()
        if primero.isdigit():
            pids.add(int(primero))
    return pids


def leer_lsof_f(texto):
    """{pid: [cuántos f<fd>, [n<nombre>...]]} de una salida de `lsof -F`."""
    resultado, actual = {}, None
    for linea in texto.splitlines():
        if linea[:1] == "p" and linea[1:].isdigit():
            actual = resultado.setdefault(int(linea[1:]), [0, []])
        elif actual is not None and linea[:1] == "f":
            actual[0] += 1
        elif actual is not None and linea[:1] == "n":
            actual[1].append(linea[1:])
    return resultado


def correr_lsof(argumentos, pids, tipo, fase):
    """La salida -F de lsof para esos pid; en prueba, la de RAM_SIMULAR_LSOF (bloques '#tcp <fase>' y '#cwd'). Si lsof falla, Falla:
    un fallo nunca se toma como 'ninguna conexión'. lsof sale con 1 cuando no encuentra nada o algún pid ya no existe: eso no es
    un fallo; lo que escribe en stderr (con -w no avisa de lo menor), sí."""
    simulado = os.environ.get("RAM_SIMULAR_LSOF")
    if simulado is not None:
        bloques = bloques_de(simulado)
        lineas = (bloque_de_fase(bloques, "tcp", fase) if tipo == "tcp" else bloques.get(tipo)) or []
        revisar_falla(lineas, "lsof")
        return "\n".join(lineas)
    if datos_simulados():
        return ""   # procesos simulados sin RAM_SIMULAR_LSOF: nunca se le pregunta a lsof por pid que pueden ser de procesos reales
    _, salida, errores = ejecutar([LSOF, "-n", "-P", "-w", "-a", "-p", ",".join(str(pid) for pid in sorted(pids))] + argumentos,
                                  espera=30, codigos=(0, 1))
    if errores.strip():
        raise Falla("lsof falló: %s" % " ".join(errores.split())[:200])
    return salida


def con_tcp(pids, fase):
    """{pid: conexiones TCP establecidas} de los de `pids` que tienen alguna."""
    if not pids:
        return {}
    datos = leer_lsof_f(correr_lsof(["-i", "TCP", "-s", "TCP:ESTABLISHED", "-F", "p"], pids, "tcp", fase))
    return {pid: max(cuenta, 1) for pid, (cuenta, _) in datos.items() if pid in pids}


def carpetas(pids, fase):
    """{pid: carpeta actual (cwd)} de los de `pids`."""
    if not pids:
        return {}
    datos = leer_lsof_f(correr_lsof(["-d", "cwd", "-F", "n"], pids, "cwd", fase))
    return {pid: nombres[0] for pid, (_, nombres) in datos.items() if pid in pids and nombres}


def dentro_de(ruta, base):
    return ruta == base or ruta.startswith(base.rstrip("/") + "/")


def nombre_de_sesion(nombre):
    """True si el archivo se llama como los de Claude Code: <uuid en minúsculas>.json (lo único que cuenta, como en claude-barra.py)."""
    if len(nombre) != 41 or not nombre.endswith(".json"):
        return False
    for i, c in enumerate(nombre[:-5]):
        if i in (8, 13, 18, 23):
            if c != "-":
                return False
        elif c not in "0123456789abcdef":
            return False
    return True


def leer_estados(fase):
    """{pid: estado} de los archivos de estado de Claude (solo se leen): estado, tty, carpeta, ámbito y 'ultima', la hora más reciente
    entre la del archivo, 'actualizado' y 'desde'. En prueba, los de RAM_SIMULAR_ESTADOS (al cerrar, los de su subcarpeta cierre/)."""
    carpeta = os.environ.get("RAM_SIMULAR_ESTADOS")
    if carpeta is not None:
        if fase in ("cierre", "despues") and os.path.isdir(os.path.join(carpeta, "cierre")):
            carpeta = os.path.join(carpeta, "cierre")
    elif datos_simulados():
        return {}   # procesos simulados sin estados simulados: los de verdad no corresponden a esos pid
    else:
        carpeta = "/tmp/claude-estado-%d" % os.getuid()
    try:
        nombres = sorted(n for n in os.listdir(carpeta) if nombre_de_sesion(n))
    except FileNotFoundError:
        return {}
    estados = {}
    for nombre in nombres:
        ruta = os.path.join(carpeta, nombre)
        try:
            with open(ruta, encoding="utf-8") as f:
                datos = json.load(f)
            hora_archivo = os.stat(ruta).st_mtime
        except (OSError, ValueError):
            continue   # la sesión terminó justo ahora o el archivo no se entiende: no cuenta
        pid = datos.get("pid") if isinstance(datos, dict) else None
        if (type(pid) is not int or not 0 < pid < 2 ** 31 or datos.get("estado") not in ESTADOS_CLAUDE
                or not isinstance(datos.get("tty"), str)):
            continue
        horas = [hora_archivo] + [datos[k] for k in ("actualizado", "desde") if type(datos.get(k)) in (int, float)]
        estados[pid] = {"estado": datos["estado"], "tty": datos["tty"], "ultima": max(horas),
                        "carpeta": datos["carpeta"] if isinstance(datos.get("carpeta"), str) else "",
                        "ambito": datos["ambito"] if isinstance(datos.get("ambito"), str) else ""}
    return estados


def terminal_abierta():
    """True si Terminal está abierta (lsappinfo no le manda eventos; en prueba, si RAM_SIMULAR_APPS la trae)."""
    if os.environ.get("RAM_SIMULAR_APPS") is not None:
        return any(ident.lower() == "com.apple.terminal" for copias in apps_abiertas().values() for ident, _ in copias)
    if en_prueba():
        return True
    return sigue_abierta("com.apple.Terminal")


def pestana_al_frente(fase):
    """(tty de la pestaña al frente de Terminal o None si no hay, True si se pudo saber). Solo se pregunta si Terminal está abierta
    (`tell application` la abriría). En prueba, RAM_SIMULAR_PESTANA (inicio|lista|cierre); sin ella, no se sabe."""
    if en_prueba():
        valor = os.environ.get("RAM_SIMULAR_PESTANA")
        if valor is None:
            return None, False
        partes = valor.split("|")
        valor = partes[min(FASES.index(fase), len(partes) - 1)].strip()
        if valor == "falla":
            return None, False
        if not terminal_abierta():
            return None, True
        valor = valor[5:] if valor.startswith("/dev/") else valor
        return valor or None, True
    try:
        if not terminal_abierta():
            return None, True
        salida = correr([OSASCRIPT, "-"], entrada=GUION_PESTANA.encode("ascii"), espera=ESPERA_ORDEN).strip()
    except (Falla, OSError) as error:
        aviso("no pude saber qué pestaña tienes al frente: %s" % error)
        return None, False
    if salida == "ninguna":
        return None, True
    tty = salida[5:] if salida.startswith("/dev/") else salida
    if tty.startswith("ttys") and tty[4:].isdigit():
        return tty, True
    aviso("Terminal dio una pestaña rara: %r" % salida[:40])
    return None, False


def app_al_frente():
    """El nombre de la app al frente, para el contador (lsappinfo, como acciones.sh); '-' si no se sabe. En prueba, RAM_SIMULAR_FRENTE."""
    if en_prueba():
        return os.environ.get("RAM_SIMULAR_FRENTE", "Terminal")
    try:
        asn = correr([LSAPPINFO, "front"]).strip()
        info = correr([LSAPPINFO, "info", "-only", "name", asn]) if asn else ""
    except (Falla, OSError):
        return "-"
    for linea in info.splitlines():
        if linea.startswith('"LSDisplayName"="'):
            return linea[len('"LSDisplayName"="'):].rpartition('"')[0] or "-"
    return "-"


_filtro = []


def filtro_empresa():
    """uso/uso_nucleo.py (el filtro de 'empresa' del contador), importado una sola vez como en v3/claude-barra.py: su lista no se
    copia aquí. None si no se puede cargar (entonces no se muestra ninguna carpeta ni nombre de archivo)."""
    if not _filtro:
        try:
            sys.path.append(os.path.abspath(os.environ.get("RAM_USO_DIR") or TB + "/uso"))   # al final: no tapa a la biblioteca estándar
            import uso_nucleo
            if not (callable(uso_nucleo.menciona_empresa) and callable(uso_nucleo._ambito)):
                raise TypeError("uso_nucleo no trae el filtro")
            _filtro.append(uso_nucleo)
        except Exception as error:   # no carga: no se muestra nada que pueda ser de la empresa
            aviso("no pude cargar el filtro de la empresa (%s); no muestro carpetas ni nombres de archivo" % type(error).__name__)
            _filtro.append(None)
    return _filtro[0]


def carpeta_corta(carpeta):
    """Una sola línea, sin caracteres de control y con el acento en un solo carácter, de MAX_CARPETA letras (como claude-barra.py)."""
    import unicodedata
    limpia = "".join(c for c in " ".join(carpeta.split()) if c.isprintable())
    return unicodedata.normalize("NFC", limpia)[:MAX_CARPETA].rstrip()


def numero_tty(tty):
    return str(int(tty[4:])) if tty.startswith("ttys") and tty[4:].isdigit() else "?"


def nombre_sesion(estado, tty):
    """Cómo se nombra una sesión, como en el panel Claudes de la v3: su carpeta (máx. 12 letras), 'trabajo·<terminal>' si la carpeta
    o el ámbito son de la empresa, o 'sesión·<terminal>' si el filtro no carga."""
    numero = numero_tty(tty)
    filtro = filtro_empresa()
    if filtro is None:
        rotulo = "sesión"
    elif filtro.menciona_empresa(estado["carpeta"]) or filtro._ambito(estado["ambito"]) == "empresa":
        rotulo = "trabajo"
    else:
        return carpeta_corta(estado["carpeta"]) or "sesión·" + numero
    return rotulo[:MAX_CARPETA - len(numero) - 1] + "·" + numero


def pista(proceso, carpeta):
    """Un nombre corto para reconocer un huérfano: el archivo que corre ('server.js'). 'trabajo' si sus argumentos o su carpeta son de
    la empresa; nada si el filtro no carga."""
    filtro = filtro_empresa()
    if filtro is None:
        return ""
    if filtro.menciona_empresa(proceso.args) or (carpeta and filtro.menciona_empresa(carpeta)):
        return "trabajo"
    for parte in proceso.args.split()[1:]:
        if parte.startswith("-"):
            continue
        base = parte.rstrip("/").rpartition("/")[2]
        if "." in base or "/" in parte:
            return "".join(c for c in base if c.isprintable())[:24]
        break
    return ""


def formato_edad(segundos):
    s = max(0, int(segundos))
    if s < 3600:
        return "%d min" % (s // 60)
    if s < 86400:
        return "%d h" % (s // 3600)
    return "%d d" % (s // 86400)


def rutas_apps():
    return ("/Applications/", os.path.expanduser("~/Applications/"))


def regla_fija(p, propios, vigia, alarma, touchbar, hijos_claude, apps):
    """(clase, motivo) de un proceso de este usuario con lo que dice la foto: 'nunca' o 'fuera' con su motivo, o 'huerfano?' y
    'sesion?' si todavía faltan las revisiones de fuera de ps (launchd, carpeta, estado de Claude, pestaña al frente)."""
    if p.pid in propios:
        return "nunca", "propio"
    if "Z" in p.stat:
        return "nunca", "zombi"
    if not p.ruta:
        return "nunca", "sin-ruta"
    if p.fam == "caffeinate":
        return "nunca", "caffeinate"
    if p.pid in vigia:
        return "nunca", "vigia"
    if p.pid in alarma:
        return "nunca", "alarma"
    if p.pid in touchbar:
        return "nunca", "touchbar"
    if p.ruta.startswith(RUTAS_SISTEMA_PROC):
        return "nunca", "sistema"
    if p.ruta.startswith(apps):
        return "nunca", "app"
    if p.pid in hijos_claude:
        return "nunca", "hijo-claude"
    if p.fam not in FAMILIAS:
        return "fuera", "familia"
    if p.tty not in SIN_TERMINAL:
        return ("sesion?", "") if p.fam == "claude" else ("nunca", "terminal")
    if p.ppid != 1:
        return "fuera", "padre-vivo"
    if p.fam in SHELLS and interactivo(p.args):
        return "nunca", "interactivo"
    return "huerfano?", ""


def texto_motivo(motivo, m, pid):
    p = m.foto.por_pid.get(pid)
    if motivo == "propio" and p is not None and p.fam == "claude":
        return "es la sesión desde la que corre ram.py"
    if motivo == "sesion-ocupada":
        return "está '%s'" % m.estados[pid]["estado"]
    if motivo == "sesion-reciente":
        return "lista desde hace %s; se ofrece desde las %d h" % (formato_edad(m.t - m.estados[pid]["ultima"]), HORAS_SESION)
    return MOTIVOS.get(motivo, motivo)


def aprobado(revisiones, pendientes=False):
    """True si pasan todas las revisiones (con `pendientes`, las que todavía no se pueden hacer no cuentan en contra)."""
    return all(ok is True or (pendientes and ok is None) for _, ok, _, _ in revisiones)


def motivo_de(revisiones):
    return "; ".join(motivo for _, ok, _, motivo in revisiones if ok is False or ok == "falla") or "sin motivo"


def hubo_falla(revisiones):
    return any(ok == "falla" for _, ok, _, _ in revisiones)


class Momento:
    """Lo que se vio en una fase: la foto, la clase de cada proceso de este usuario y lo que se revisó fuera de ps."""

    def __init__(self, fase, foto):
        self.fase, self.foto, self.t = fase, foto, foto.t
        self.clases = {}               # pid: (clase, motivo); clase: huerfano o sesion (candidatos), nunca o fuera
        self.otros = 0                 # procesos de otros usuarios o de root
        self.tcp = {}                  # pid: conexiones TCP establecidas (los candidatos que tienen); None si lsof falló
        self.tcp_error = ""
        self.estados = {}              # pid: estado de Claude
        self.pestana = (None, False)   # (tty de la pestaña al frente o None, si se pudo saber)
        self.etiquetas = {}            # pid: cómo se nombra (nunca dice nada de la empresa)


class Ronda:
    """Una revisión de procesos que no se usan: el primer vistazo (inicio), la lista (con la muestra de CPU) y, al cerrar, otra vez."""

    def __init__(self, para_cerrar):
        self.para_cerrar = para_cerrar   # True en liberar (pregunta la pestaña al frente); False en basura (no le habla a Terminal)
        self.m0 = self.m1 = self.m2 = None
        self.preliminar, self.revs1 = [], {}

    def revisar(self, fase):
        """La foto de una fase y la clase de cada proceso de este usuario."""
        foto = leer_foto(fase)
        m = Momento(fase, foto)
        mi_uid = os.getuid()
        mios = [p for p in foto.por_pid.values() if p.uid == mi_uid]
        m.otros = len(foto.por_pid) - len(mios)
        propios = foto.ancestros(os.getpid())
        claudes = {p.pid for p in mios if p.fam == "claude"}
        vigia = foto.con_descendientes(p.pid for p in mios if VIGIA in p.args)
        alarma = foto.con_descendientes(p.pid for p in mios if ALARMA in p.args)
        touchbar = foto.con_descendientes(p.pid for p in mios if MARCA_TB in p.args
                                          or (p.ruta and (p.ruta.rpartition("/")[2] == "MTMR" or "/MTMR.app/" in p.ruta)))
        touchbar -= vigia | alarma
        hijos_claude = foto.descendientes(claudes)
        apps = rutas_apps()
        for p in mios:
            m.clases[p.pid] = regla_fija(p, propios, vigia, alarma, touchbar, hijos_claude, apps)
        self._huerfanos(m, claudes)
        self._sesiones(m, claudes)
        candidatos = {pid for pid, (clase, _) in m.clases.items() if clase in ("huerfano", "sesion")}
        if not self.para_cerrar:   # basura también enseña las conexiones de cada sesión con terminal, aunque no sea candidata
            candidatos |= {pid for pid in claudes if m.foto.por_pid[pid].tty not in SIN_TERMINAL}
        if candidatos:
            try:
                m.tcp = con_tcp(candidatos, fase)
            except (Falla, OSError) as error:
                aviso("no pude revisar las conexiones TCP: %s" % error)
                m.tcp, m.tcp_error = None, str(error)
        return m

    def _huerfanos(self, m, claudes):
        """Lo que falta de los huérfanos: que no los haya lanzado launchd y que su carpeta no sea la de una sesión de Claude viva."""
        pendientes = [pid for pid, (clase, _) in m.clases.items() if clase == "huerfano?"]
        if not pendientes:
            return
        try:
            lanzados = pids_launchd()
        except (Falla, OSError, ValueError) as error:
            aviso("no pude revisar qué lanzó launchd: %s" % error)
            lanzados = None
        siguen = []
        for pid in pendientes:
            if lanzados is None:
                m.clases[pid] = ("nunca", "sin-launchd")
            elif pid in lanzados:
                m.clases[pid] = ("nunca", "launchd")
            else:
                siguen.append(pid)
        if not siguen:
            return
        vivas = {pid for pid in claudes if m.foto.por_pid[pid].ppid != 1 or m.foto.por_pid[pid].tty not in SIN_TERMINAL}
        try:
            cwd = carpetas(set(siguen) | vivas, m.fase)
        except (Falla, OSError) as error:
            aviso("no pude revisar la carpeta de los procesos: %s" % error)
            cwd = None
        bases = [cwd[pid] for pid in vivas if cwd is not None and pid in cwd]
        for pid in siguen:
            carpeta = cwd.get(pid) if cwd is not None else None
            if carpeta is None:
                m.clases[pid] = ("nunca", "sin-carpeta")
            elif any(dentro_de(carpeta, base) for base in bases):
                m.clases[pid] = ("nunca", "carpeta-claude")
            elif dentro_de(carpeta, TB):   # p. ej. una prueba del proyecto que dejó una sesión (su padre murió, la sesión quizá no)
                m.clases[pid] = ("nunca", "carpeta-touchbar")
            else:
                m.clases[pid] = ("huerfano", "")
            m.etiquetas[pid] = pista(m.foto.por_pid[pid], carpeta)

    def _sesiones(self, m, claudes):
        """Los estados de Claude (si hay alguna sesión con terminal) y lo que falta de las sesiones: estado, hora y pestaña al frente."""
        con_terminal = [pid for pid in claudes if m.foto.por_pid[pid].tty not in SIN_TERMINAL]
        if not con_terminal:
            return
        m.estados = leer_estados(m.fase)
        listas = []
        for pid in con_terminal:
            p, st = m.foto.por_pid[pid], m.estados.get(pid)
            coincide = st is not None and st["tty"] == p.tty
            m.etiquetas[pid] = nombre_sesion(st, p.tty) if coincide else "sesión·" + numero_tty(p.tty)
            if m.clases[pid][0] != "sesion?":
                continue
            if not coincide:
                m.clases[pid] = ("fuera", "sesion-sin-estado")
            elif st["estado"] != "listo":
                m.clases[pid] = ("fuera", "sesion-ocupada")
            elif m.t - st["ultima"] < HORAS_SESION * 3600:
                m.clases[pid] = ("fuera", "sesion-reciente")
            else:
                listas.append(pid)
        if listas and self.para_cerrar:
            m.pestana = pestana_al_frente(m.fase)   # solo si hace falta: casi siempre no se le habla a Terminal
        tty, sabida = m.pestana
        for pid in listas:
            if self.para_cerrar and not sabida:
                m.clases[pid] = ("fuera", "sesion-sin-pestana")
            elif sabida and tty == m.foto.por_pid[pid].tty:
                m.clases[pid] = ("fuera", "sesion-al-frente")
            else:
                m.clases[pid] = ("sesion", "")

    def candidatos(self, m):
        """Los candidatos de un momento: primero los huérfanos y luego las sesiones, de mayor a menor RAM."""
        return sorted((pid for pid, (clase, _) in m.clases.items() if clase in ("huerfano", "sesion")),
                      key=lambda pid: (m.clases[pid][0] != "huerfano", -m.foto.por_pid[pid].kb, pid))

    def revisiones(self, pid, previo, actual, al_cerrar=False):
        """[(revisión, ok, texto, motivo)] de un candidato: ok es True, False, None (pendiente) o 'falla' (no se pudo revisar).
        `previo` (o None) da la muestra de CPU; al cerrar, además, el estado de la sesión no debe haber cambiado desde la lista."""
        p = actual.foto.por_pid.get(pid)
        if p is None:
            return [("vivo", False, "ya no está", "ya no está")]
        antes = previo.foto.por_pid.get(pid) if previo is not None else None
        if previo is not None and (antes is None or not mismo_proceso(antes, p)):
            return [("identidad", False, "su pid ya es de otro proceso", "ya no es el mismo proceso")]
        clase, motivo = actual.clases.get(pid, ("fuera", "familia"))
        if clase not in ("huerfano", "sesion"):
            texto = texto_motivo(motivo, actual, pid)
            return [("regla", False, texto, texto)]
        sesion = clase == "sesion"
        revs = []
        ok = p.edad >= EDAD_MIN_S
        revs.append(("edad", ok, "edad %s%s" % (formato_edad(p.edad), "" if ok else " (menos de %d min)" % (EDAD_MIN_S // 60)),
                     "lleva menos de %d min" % (EDAD_MIN_S // 60)))
        if antes is None:
            revs.append(("cpu", None, "CPU: falta la segunda muestra", ""))
        else:
            delta, ventana = p.cpu - antes.cpu, max(actual.t - previo.t, 0.001)
            pct, limite = delta / ventana * 100, (CPU_MAX_PCT_SESION if sesion else CPU_MAX_PCT)
            quieto = delta < 0.005   # ps da centésimas de segundo
            ok = quieto if limite <= 0 else (quieto or pct <= limite)
            texto = ("CPU sin cambio en %d s" % round(ventana) if quieto
                     else "CPU +%.2f s en %d s (%.1f %%)" % (delta, round(ventana), pct))
            revs.append(("cpu", ok, texto, "usó CPU (+%.2f s en %d s)" % (delta, round(ventana))))
        if sesion and not TCP_SESION:
            revs.append(("tcp", True, "TCP: no se revisa en las sesiones", ""))
        elif actual.tcp is None:
            revs.append(("tcp", "falla", "TCP: no pude revisar (%s)" % actual.tcp_error, "no pude revisar sus conexiones"))
        else:
            n = actual.tcp.get(pid, 0)
            revs.append(("tcp", n == 0, "TCP: ninguna establecida" if n == 0 else "TCP: %d establecida%s" % (n, "s" if n != 1 else ""),
                         "tiene 1 conexión TCP establecida" if n == 1 else "tiene %d conexiones TCP establecidas" % n))
        if sesion:
            st = actual.estados[pid]
            revs.append(("estado", True, "estado 'listo' desde hace %s" % formato_edad(actual.t - st["ultima"]), ""))
            if al_cerrar:
                st0 = previo.estados.get(pid)
                igual = st0 is not None and (st0["estado"], st0["ultima"]) == (st["estado"], st["ultima"])
                revs.append(("sin-cambio", igual, "su archivo de estado %s desde la lista" % ("no cambió" if igual else "cambió"),
                             "su sesión se usó desde la lista"))
            if self.para_cerrar:
                revs.append(("pestana", True, "no es la pestaña al frente", ""))   # si lo fuera, la regla ya la habría quitado
            else:
                revs.append(("pestana", None, "pestaña al frente: sin revisar (basura no le pregunta a Terminal)", ""))
        return revs

    def inicio(self):
        """El primer vistazo: lo que ya pasa todo menos la muestra de CPU (para la fila del diálogo de 'Liberar')."""
        self.m0 = self.revisar("inicio")
        self.preliminar = [pid for pid in self.candidatos(self.m0) if aprobado(self.revisiones(pid, None, self.m0), True)]

    def lista(self):
        """La segunda foto, cuando ya pasaron MUESTRA_CPU_S s o más desde el vistazo: las revisiones de cada candidato del vistazo
        (lo que apareció después no tiene muestra de CPU y no cuenta)."""
        completar_muestra(self.m0.t)
        self.m1 = self.revisar("lista")
        self.revs1 = {pid: self.revisiones(pid, self.m0, self.m1) for pid in self.candidatos(self.m0)}

    def cierre(self, elegidos):
        """Justo antes de cerrar, otra foto (la muestra de CPU va de la lista al cierre): ([pid que se cierran], [(pid, motivo) de los
        que se saltan], True si alguna revisión no se pudo hacer)."""
        completar_muestra(self.m1.t)
        self.m2 = self.revisar("cierre")
        cerrar, saltados, falla = [], [], False
        for pid in elegidos:
            revs = self.revisiones(pid, self.m1, self.m2, al_cerrar=True)
            if aprobado(revs):
                cerrar.append(pid)
            else:
                saltados.append((pid, motivo_de(revs)))
                falla |= hubo_falla(revs)
        return cerrar, saltados, falla

    def nombre(self, pid):
        """'node 4242 (server.js)' o 'claude 30110 (trabajo·6)', con lo último que se sepa de ese pid."""
        for m in (self.m2, self.m1, self.m0):
            if m is not None and pid in m.foto.por_pid:
                p, etiqueta = m.foto.por_pid[pid], m.etiquetas.get(pid, "")
                return "%s %d" % (p.fam or "proceso", pid) + (" (%s)" % etiqueta if etiqueta else "")
        return "pid %d" % pid

    def fila(self, m, pid):
        """Una fila de la lista: 'node 4242 (server.js) · huérfano, abierto hace 3 h · 85 MB'."""
        p = m.foto.por_pid[pid]
        if m.clases[pid][0] == "sesion":
            razon = "sesión de Claude lista desde hace %s" % formato_edad(m.t - m.estados[pid]["ultima"])
        else:
            razon = "huérfano, abierto hace %s" % formato_edad(p.edad)
        return "%s · %s · %s" % (self.nombre(pid), razon, formato_tamano(p.kb))

    def motivos(self, pares, maximo=4):
        """'node 4242: usó CPU (+0.05 s en 5 s); sh 99: ya no está' (los primeros `maximo`)."""
        textos = ["%s: %s" % (self.nombre(pid), motivo) for pid, motivo in pares[:maximo]]
        return "; ".join(textos) + (" y %d más" % (len(pares) - maximo) if len(pares) > maximo else "")

    def nombres(self, pids, maximo=4):
        return ", ".join(self.nombre(pid) for pid in pids[:maximo]) + (" y %d más" % (len(pids) - maximo) if len(pids) > maximo else "")

    def informe(self):
        """Las líneas de `ram.py basura`."""
        m0, m1 = self.m0, self.m1
        kb = lambda m, pids: sum(m.foto.por_pid[pid].kb for pid in pids)
        lineas = [
            "ram.py basura · %s · solo lee: no cierra nada ni le pregunta a Terminal cuál es la pestaña al frente"
            % time.strftime("%Y-%m-%d %H:%M:%S"),
            "Candidatos: huérfanos (su padre murió, sin terminal y no los lanzó launchd) de %s; y sesiones de Claude 'listo' sin "
            "cambios desde hace %d h o más." % (", ".join(FAMILIAS), HORAS_SESION),
            "'No se usa': CPU sin cambio en una muestra de %d s o más, ninguna conexión TCP establecida, vivo desde hace %d min o "
            "más y, en las sesiones, el estado y la hora de su archivo." % (MUESTRA_CPU_S, EDAD_MIN_S // 60),
            "",
        ]
        candidatos = self.candidatos(m0)
        pasan = [pid for pid in candidatos if aprobado(self.revs1[pid], True)]
        if candidatos:
            lineas.append("Candidatos: %d (%s). Pasan todas las revisiones: %d (%s); son los que 'Liberar' ofrecería."
                          % (len(candidatos), formato_tamano(kb(m0, candidatos)), len(pasan), formato_tamano(kb(m0, pasan))))
        else:
            lineas.append("Candidatos: ninguno.")
        for pid in candidatos:
            p, clase, etiqueta = m0.foto.por_pid[pid], m0.clases[pid][0], m0.etiquetas.get(pid, "")
            if clase == "huerfano":
                razon = "huérfano: su padre murió y no tiene terminal" + (" · %s" % etiqueta if etiqueta else "")
            else:
                razon = "sesión de Claude %s, 'listo' desde hace %s" % (etiqueta, formato_edad(m0.t - m0.estados[pid]["ultima"]))
            lineas.append("  pid %d · %s · %s · %s" % (pid, p.fam, formato_tamano(p.kb), razon))
            revs = self.revs1[pid]
            if aprobado(revs, True):
                veredicto = "se ofrecería, %s" % ("marcado" if clase == "huerfano" else "sin marcar, si no es la pestaña al frente")
            else:
                veredicto = "no se ofrecería: " + motivo_de(revs)
            lineas.append("      %s  →  %s" % (" · ".join(texto for _, _, texto, _ in revs), veredicto))
        mi_uid = os.getuid()
        sesiones = sorted((pid for pid, p in m1.foto.por_pid.items()
                           if p.uid == mi_uid and p.fam == "claude" and p.tty not in SIN_TERMINAL),
                          key=lambda pid: (int(numero_tty(m1.foto.por_pid[pid].tty)) if numero_tty(m1.foto.por_pid[pid].tty) != "?"
                                           else sys.maxsize, pid))
        lineas += ["", "Sesiones de Claude con terminal: %d (%s). Su CPU en la muestra y sus conexiones TCP, aunque no sean candidatas:"
                   % (len(sesiones), formato_tamano(kb(m1, sesiones)))]
        for pid in sesiones:
            p, st, antes = m1.foto.por_pid[pid], m1.estados.get(pid), m0.foto.por_pid.get(pid)
            estado = ("sin archivo de estado" if st is None or st["tty"] != p.tty
                      else "'%s' desde hace %s" % (st["estado"], formato_edad(m1.t - st["ultima"])))
            cpu = ("CPU +%.2f s en %d s" % (max(p.cpu - antes.cpu, 0.0), round(m1.t - m0.t))
                   if antes is not None and mismo_proceso(antes, p) else "CPU: sin muestra")
            tcp = "TCP: no pude revisar" if m1.tcp is None else "TCP: %d" % m1.tcp.get(pid, 0)
            clase, motivo = m1.clases[pid]
            dice = "candidata (arriba)" if clase == "sesion" else "no es candidata: " + texto_motivo(motivo, m1, pid)
            lineas.append("  %s · %s · pid %d · %s · %s · %s · %s → %s" % (p.tty, m1.etiquetas.get(pid, "?"), pid, formato_tamano(p.kb),
                                                                     estado, cpu, tcp, dice))
        grupos, resto = {}, 0
        for pid, (clase, motivo) in m1.clases.items():
            p = m1.foto.por_pid[pid]
            if p.fam is None or motivo == "familia":
                resto += 1
            elif clase in ("nunca", "fuera") and not (p.fam == "claude" and p.tty not in SIN_TERMINAL):
                grupos.setdefault(motivo, []).append(pid)
        if grupos:
            lineas += ["", "De las familias de trabajo (y caffeinate), lo que no se ofrece y por qué:"]
            for motivo in MOTIVOS:
                if motivo in grupos:
                    pids = sorted(grupos[motivo])
                    lista = ", ".join("%s %d" % (m1.foto.por_pid[pid].fam, pid) for pid in pids[:12])
                    lineas.append("  %s (%d): %s%s" % (MOTIVOS[motivo], len(pids), lista,
                                                      " y %d más" % (len(pids) - 12) if len(pids) > 12 else ""))
        plural = "" if resto == 1 else "s"
        lineas += ["", "Además, nunca se ofrecen: %d proceso%s tuyo%s de fuera de las familias de trabajo (apps, servicios del "
                   "sistema...) y %d de otros usuarios o de root." % (resto, plural, plural, m1.otros)]
        return lineas


def revision_para_liberar():
    """(ronda, fila del diálogo o None, línea del texto o None) de los procesos que no se usan, para el diálogo de 'Liberar'. Si la
    revisión falla, el diálogo sale como el del original más una línea que lo dice: lo nuevo nunca rompe lo de antes."""
    try:
        ronda = Ronda(para_cerrar=True)
        ronda.inicio()
    except Exception as error:
        aviso("sin revisión de procesos: %s: %s" % (type(error).__name__, error))
        return None, None, "No pude revisar si hay procesos que no se usan."
    if not ronda.preliminar:
        return ronda, None, None
    n = len(ronda.preliminar)
    total = formato_tamano(sum(ronda.m0.foto.por_pid[pid].kb for pid in ronda.preliminar))
    if n == 1:
        linea = "Hay 1 proceso que no se usa (%s): con 'Cerrar procesos que no se usan' decides si lo cierras." % total
    else:
        linea = "Hay %d procesos que no se usan (%s): con 'Cerrar procesos que no se usan' eliges cuáles." % (n, total)
    return ronda, ETIQUETA_PROCESOS % (n, total), linea


def elegir_procesos(texto, filas, marcadas):
    """Los números de fila (1 = la primera) que eligen en la lista; [] si cancelan. Las primeras `marcadas` vienen marcadas.
    En prueba nunca se abre: RAM_SIMULAR_LISTA (marcados si falta)."""
    valor = os.environ.get("RAM_SIMULAR_LISTA")
    if valor is None and en_prueba():
        valor = "marcados"
    if valor is None:
        salida = correr([OSASCRIPT, "-", TITULO_PROCESOS, texto, str(marcadas)] + filas,
                        entrada=GUION_VARIOS.encode("ascii"), espera=ESPERA_DIALOGO).strip()
        try:
            numeros = [int(parte) for parte in salida.split()]
        except ValueError as error:
            raise Falla("no entendí la respuesta de la lista: %r" % salida[:80]) from error
    else:
        escribir("simulado: mostraría la lista '%s' (se pueden elegir varias) con este texto:" % TITULO_PROCESOS)
        for linea in texto.split("\n"):
            escribir("  | " + linea)
        escribir("simulado: y estas filas ([x] = marcada al abrir; 'Cerrar' cierra las elegidas, 'Cancelar' no hace nada):")
        for i, fila in enumerate(filas, 1):
            escribir("  [%s] %s" % ("x" if i <= marcadas else " ", fila))
        if valor == "marcados":
            numeros = list(range(1, marcadas + 1))
        elif valor == "todos":
            numeros = list(range(1, len(filas) + 1))
        elif valor in ("cancelar", "ninguno"):
            numeros = []
        else:
            try:
                numeros = [int(parte) for parte in valor.replace(",", " ").split()]
            except ValueError as error:
                raise Falla("RAM_SIMULAR_LISTA debe ser marcados, todos, cancelar o números de fila como 1,3") from error
        escribir("simulado: con la elección '%s': %s" % (valor, ", ".join("fila %d" % n for n in numeros) or "nada (Cancelar)"))
    if any(not 1 <= n <= len(filas) for n in numeros):
        raise Falla("la lista devolvió una fila que no existe: %r" % numeros)
    return sorted(set(numeros))


def mandar_senal(proceso):
    """Le pide a un proceso que se cierre con SIGTERM (cierre normal): la única señal y la única llamada a os.kill de este archivo;
    nunca SIGKILL. None si se mandó (o ya no estaba); si no, por qué. En prueba (cualquier RAM_SIMULAR_*) no manda nada: lo dice."""
    import signal
    if en_prueba():
        escribir("simulado: mandaría SIGTERM a %d (%s); no mandé nada" % (proceso.pid, proceso.fam))
        return None
    if proceso.pid <= 1 or proceso.pid == os.getpid() or proceso.uid != os.getuid():
        return "no es un proceso que se pueda cerrar"
    try:
        os.kill(proceso.pid, signal.SIGTERM)
    except ProcessLookupError:
        return None   # se cerró solo justo ahora: la espera lo confirma
    except OSError as error:
        return "no pude mandarle la señal (%s)" % (error.strerror or error)
    return None


def esperar_que_cierren(ronda, pids):
    """Los pid que siguen abiertos (el mismo proceso) después de hasta ESPERA_TERM_S s, revisando con ps cada REVISA_TERM_S s.
    Nunca manda nada más: lo que no se cierra se reporta. En prueba, una sola foto: la del bloque '#ps despues'."""
    vivos = {pid: ronda.m2.foto.por_pid[pid] for pid in pids}
    limite = time.monotonic() + ESPERA_TERM_S
    while vivos:
        foto = leer_foto("despues", set(vivos), con_rutas=False)
        for pid in list(vivos):
            otro = foto.por_pid.get(pid)
            if otro is None or not mismo_proceso(vivos[pid], otro):
                del vivos[pid]
        if not vivos or datos_simulados() or time.monotonic() >= limite:
            break
        time.sleep(REVISA_TERM_S)
    return sorted(vivos)


def notificar(texto):
    """El aviso del cierre: lo imprime y lo muestra como notificación de macOS; en prueba solo lo imprime."""
    if en_prueba():
        escribir("simulado: mostraría la notificación '%s'" % texto)
        return
    try:
        mostrar_detalle(texto)
    except (Falla, OSError) as error:
        aviso("no pude mostrar la notificación: %s" % error)


def registrar_toque(app, ok):
    """El uso de 'Cerrar procesos que no se usan' en el contador, como v3/acciones.sh: `registrar.py toque ram-limpiar.barra <app|->
    ok|fallo`, en segundo plano y sin estorbar. En prueba solo se imprime, y con TB_USO_DATOS=<carpeta de prueba> además se escribe
    ahí; sin ella nunca se llama (nunca toca datos/)."""
    argumentos = ["toque", BOTON_LIMPIAR, app or "-", "ok" if ok else "fallo"]
    if en_prueba():
        escribir("simulado: registrar.py" + "".join(" [%s]" % a for a in argumentos))
        if os.environ.get("TB_USO_DATOS"):
            try:
                ejecutar(PY_REGISTRAR + argumentos, entrada=b"", espera=30)
            except (Falla, OSError) as error:
                aviso("registrar.py (prueba): %s" % error)
        return
    try:
        subprocess.Popen(PY_REGISTRAR + argumentos, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as error:
        aviso("no pude anotar el uso en el contador: %s" % error)


def limpiar_procesos(ronda, ram_mb, frente):
    """La opción 'Cerrar procesos que no se usan'. Pase lo que pase, el uso queda en el contador (ok o fallo)."""
    ok = False
    try:
        ok = cerrar_procesos(ronda, ram_mb)
    finally:
        registrar_toque(frente, ok)


def cerrar_procesos(ronda, ram_mb):
    """La segunda foto y la lista para elegir, otra revisión justo antes de cerrar, SIGTERM, hasta ESPERA_TERM_S s de espera y la
    notificación. True si todo salió bien: lo que se saltó por haber cambiado no es un fallo; lo que no se cerró o no se pudo
    revisar, sí."""
    ronda.lista()
    m1 = ronda.m1
    ofrecidos = [pid for pid in ronda.preliminar if aprobado(ronda.revs1[pid])]
    quitados = [(pid, motivo_de(ronda.revs1[pid])) for pid in ronda.preliminar if pid not in ofrecidos]
    falla = any(hubo_falla(ronda.revs1[pid]) for pid in ronda.preliminar)
    if not ofrecidos:
        notificar("No quedó ningún proceso sin uso para cerrar (%s). No cerré nada." % ronda.motivos(quitados))
        return not falla
    texto = ("Elige qué cerrar. Se cierran de forma normal (SIGTERM), nunca a la fuerza, y justo antes vuelvo a revisar que no se "
             "usen. Los huérfanos vienen marcados; las sesiones de Claude, no: cerrar una no borra nada y se retoma con 'claude --resume'.")
    if quitados:
        texto += "\n\n%s: %s." % ("Quité 1 que cambió mientras tanto" if len(quitados) == 1 else
                                  "Quité %d que cambiaron mientras tanto" % len(quitados), ronda.motivos(quitados))
    marcadas = sum(1 for pid in ofrecidos if m1.clases[pid][0] == "huerfano")   # los huérfanos van primero
    elegidas = elegir_procesos(texto, [ronda.fila(m1, pid) for pid in ofrecidos], marcadas)
    if not elegidas:
        escribir("No cerré nada.")
        return not falla
    a_cerrar, saltados, falla_cierre = ronda.cierre([ofrecidos[n - 1] for n in elegidas])
    for pid, motivo in saltados:
        escribir("No cierro %s: %s." % (ronda.nombre(pid), motivo))
    antes = memoria_o_nada()
    enviados, sin_senal = [], []
    for pid in a_cerrar:
        error = mandar_senal(ronda.m2.foto.por_pid[pid])
        if error:
            sin_senal.append((pid, error))
        else:
            enviados.append(pid)
    if en_prueba() and not datos_simulados():
        escribir("simulado: no mandé ninguna señal, así que no hay nada que comprobar; de verdad esperaría hasta %d s revisando "
                 "con ps cada %.1f s (aquí supongo que todos se cierran)" % (ESPERA_TERM_S, REVISA_TERM_S))
        siguen = []
    else:
        siguen = esperar_que_cierren(ronda, enviados)
    cerrados = [pid for pid in enviados if pid not in siguen]
    if cerrados and not en_prueba():
        time.sleep(ESPERA_ASENTAR)   # que la memoria se acomode antes de medir
    ahora = memoria_o_nada()
    partes = []
    if cerrados:
        partes.append("Cerré %d (≈ %s): %s." % (len(cerrados), formato_tamano(sum(ronda.m2.foto.por_pid[pid].kb for pid in cerrados)),
                                                ronda.nombres(cerrados)))
    if siguen:
        partes.append("Siguen abiertos tras %d s y no los fuerzo: %s." % (ESPERA_TERM_S, ronda.nombres(siguen)))
    if saltados or sin_senal:
        partes.append("%s: %s." % ("No cerré" if cerrados or siguen else "No cerré nada", ronda.motivos(saltados + sin_senal)))
    if not partes:
        partes.append("No cerré nada.")
    if antes is not None and ahora is not None:
        partes.append("Memoria usada %s de %s (antes %s)." % (formato_mb(ahora[2]), formato_ram(ram_mb), formato_mb(antes[2])))
    notificar(" ".join(partes))
    return not (falla or falla_cierre or siguen or sin_senal)


def memoria_o_nada():
    """foto_memoria(), o None si no se pudo leer: ya con señales mandadas, que falle la medida no debe tapar qué se cerró."""
    try:
        return foto_memoria()
    except (Falla, OSError) as error:
        aviso("no pude medir la memoria: %s" % error)
        return None


def basura():
    """`ram.py basura`: los candidatos y cada revisión de 'no se usa', las sesiones de Claude y lo que nunca se ofrece. Solo lee:
    no cierra nada, no manda señales y no le pregunta nada a Terminal (tarda MUESTRA_CPU_S s: la muestra de CPU)."""
    ronda = Ronda(para_cerrar=False)
    ronda.inicio()
    ronda.lista()
    for linea in ronda.informe():
        escribir(linea)
    return 0


def analizar(argv):
    """(modo, como_json) o None si los argumentos no son válidos."""
    como_json = argv[-1:] == ["--json"]
    args = argv[:-1] if como_json else argv
    if args == []:
        return "compacto", como_json
    if len(args) == 1 and args[0] in ("detalle", "top", "liberar", "basura") and not como_json:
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
        if modo == "basura":
            return basura()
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
