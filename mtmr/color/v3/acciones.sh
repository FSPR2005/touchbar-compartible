#!/bin/sh
# Acciones de la Touch Bar v3 (MTMR 0.27): el acciones.sh de la v2 (revisión 2) con lo nuevo de la v3. ESTE ARCHIVO LO ARMA
# herramientas/armar_v3.py desde herramientas/plantillas/acciones.sh.in: no se edita a mano (los parámetros están en armar_v3.py).
# Cada botón de items-v3.json llama:
#     /bin/sh __CASA__/touchbar/mtmr/color/v3/acciones.sh <acción> [argumento] <lugar>
# donde <lugar> es la barra o el panel del botón: barra, claudes, control, musica, mas o capturas (lo usa el contador de toques).
#
# Qué cambia respecto a la v2:
#   ranura N lugar      las tres ranuras de la barra principal: lo que hacen depende de la app que está al frente en ese momento
#   frente              la ranura 3 lo lanza (en segundo plano) cuando una app lleva ~3 s al frente: guarda el pid de Chrome y registra la app
#   ir-chrome, ir-terminal, sitio-instagram, claude-effort, claude-model, claude-opus, claude-goal
#   claude-goal         el botón 🎯 Goal del panel Claudes: pega el prompt guardado en prompts/goal.md (junto a este script; de varias líneas) en la pestaña
#                       de Claude que está al frente con ⌘V y lo manda con Return, con las mismas revisiones que claude-cierre. Usa el portapapeles pero lo
#                       deja como estaba (todos sus elementos y tipos, imágenes incluidas: pegar.applescript); se niega con aviso si el archivo no existe,
#                       está vacío o pasa de 8 KB
#   liberar             llama al ram.py de esta carpeta (la copia de la v3), no al original
#   claude-clear y claude-cierre, cuando salen de una ranura, piden además que el archivo de modo diga 'terminal' desde hace 1.5 s
#   musica-progreso y musica-titulo (los botones de progreso y de título): lo mismo que musica, con nombre propio para el contador
#   forzar ya no usa exec (para que el toque se registre); cada toque se registra con uso/registrar.py, en segundo plano
#
# Ningún toque queda mudo: si algo falla, avisa con una notificación de macOS. Cuando el error es de permisos
# (-1743 Automatización; -1719 o 1002 Accesibilidad) dice en palabras simples qué permiso falta y dónde se da.
# El texto del aviso viaja como argumento de osascript, nunca pegado dentro del guion.
#
# Donde se puede, usa programas que no piden permisos: open -a, pmset, networksetup, pgrep, kill, osascript con
# "set volume" (no manda eventos a otra app). Lo que manda teclas (System Events) necesita Accesibilidad para MTMR.
#
# Para probar sin tocar nada:  TB_SIMULAR=1 sh acciones.sh <acción> [argumento] <lugar>   (imprime lo que haría; solo corren las lecturas)
#                              TB_SIMULAR=1 TB_FALLA='texto' sh acciones.sh <acción>   (simula que falló con ese texto)
#   De la v2:                  TB_SPOTIFY=cerrado (Spotify no está abierto), TB_POS y TB_DUR (posición y duración para musica-saltar),
#                              TB_FRENTE (bundle id de la app al frente; por omisión com.apple.Terminal), TB_TTY, TB_TTY_AL_TECLEAR,
#                              TB_TTY_ANTES_DE_RETURN, TB_FALLA_TECLAS y CLAUDE_ESTADO_DIR (claude-clear y claude-cierre: ver abajo)
#   Solo en la v3:             TB_APP (nombre de la app al frente, para el contador), TB_MODO (lo que diría el archivo de modo; por omisión
#                              terminal) y TB_MODO_EDAD (hace cuántos s lo dice; por omisión 99) para el candado de las ranuras,
#                              TB_CHROME_PID y TB_CHROME_VIVO (si el Chrome de ir-chrome sigue vivo: si o no), TB_PID (pid de la app al frente
#                              para `frente`), TB_DOBLE_EDAD (hace cuántos s fue el primer toque del doble toque), TB_DIR_ESTADO (otra carpeta
#                              en lugar de /tmp/touchbar-<uid>), TB_USO_DATOS (carpeta de pruebas de registrar.py: sin ella, en simulación el
#                              registro solo se imprime y nunca se llama), TB_GOAL_ARCHIVO (otro archivo en lugar de prompts/goal.md, para
#                              probar sus negativas), TB_PORTAPAPELES (nombre de un portapapeles de prueba: con él, claude-goal corre de verdad el
#                              guardado y la devolución del portapapeles, pero en ese y nunca en el general; ver más abajo) y TB_ESTADO_ANTES_DE_RETURN
#                              (te-necesita o ninguna: el estado de la sesión que 'lee' claude-goal justo antes del Return)

set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
umask 077

casa=__CASA__
aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
v1=$(cd "$aqui/.." && pwd) || exit 1   # la carpeta de la v1: brillo.py y forzar.sh son los originales (con candado)
py="/usr/bin/python3 -I -S -X pycache_prefix=$casa/Library/Caches/com.apple.python"
registrar="$casa/touchbar/uso/registrar.py"
dir_estado="/tmp/touchbar-$(id -u)"
if [ "${TB_SIMULAR:-}" = 1 ] && [ -n "${TB_DIR_ESTADO:-}" ]; then dir_estado=$TB_DIR_ESTADO; fi
candado_s=1.5          # las ranuras que escriben (/clear, Cierre) piden que el modo 'terminal' lleve al menos esto (refresco + 0.5 s)
perfil_chrome=''   # carpeta del perfil personal de Chrome para Insta (vacío: avisa y no abre nada)
doble_toque=0            # 1: /clear y Cierre piden dos toques seguidos
doble_s=2                # ventana del doble toque, en segundos
accion=${1:-}
case $accion in
  ranura|ir-lugar|musica-saltar|estado) argumento=${2:-}; lugar=${3:-} ;;
  *) argumento=; lugar=${2:-} ;;
esac
case $lugar in barra|claudes|control|musica|mas|capturas) ;; *) lugar= ;; esac
salida=
fallo=0          # 1 si algún aviso de error salió durante el toque (el contador lo registra como 'fallo')
permiso=         # qué permiso faltó, si el aviso fue de permisos
sin_toque=0      # 1: no es un toque de botón (frente, estado) o no llegó a ejecutarse (primer toque del doble toque): no se registra
boton_accion=    # el nombre con que se registra el toque, si no es la acción tal cual (las ranuras: la acción que resolvieron)
boton_arg=

simulando() { [ "${TB_SIMULAR:-}" = 1 ]; }

notificar() {   # $1 = texto de la notificación
  if simulando; then printf 'AVISO: %s\n' "$1"; return 0; fi
  /usr/bin/osascript -e 'on run a' -e 'display notification (item 1 of a) with title "Touch Bar"' -e 'end run' "$1" >/dev/null 2>&1
}

informar() { notificar "$1"; }   # una noticia que no es un fallo (por ejemplo 'Wi-Fi encendido')

avisar() {   # $1 = texto de un fallo: avisa y lo anota para el contador (y qué permiso faltó, si el aviso lo dice)
  fallo=1
  case $1 in
    *'permiso de Automatización'*) [ -n "$permiso" ] || permiso=automatizacion ;;
    *'permiso de Accesibilidad'*) [ -n "$permiso" ] || permiso=accesibilidad ;;
    *'permiso de archivos'*) [ -n "$permiso" ] || permiso=archivos ;;
  esac
  notificar "$1"
}

recortar() {   # $1 = texto, $2 = máximo de caracteres: una sola línea y sin partir a la mitad una letra con acento
  printf '%s' "$1" | /usr/bin/tr '\n' ' ' | LC_ALL=en_US.UTF-8 /usr/bin/cut -c1-"$2"
}

traducir() {   # $1 = lo que imprimió el comando al fallar. Imprime el texto del aviso
  case $1 in
    *-1743*)
      printf '%s' 'Falta el permiso de Automatización para MTMR. Actívalo en Configuración del Sistema → Privacidad y seguridad → Automatización.' ;;
    *-1719*|*'(1002)'*)
      printf '%s' 'Falta el permiso de Accesibilidad para MTMR. Actívalo en Configuración del Sistema → Privacidad y seguridad → Accesibilidad.' ;;
    *'Operation not permitted'*|*'Operación no permitida'*)
      printf '%s' 'Falta un permiso de archivos para MTMR. Actívalo en Configuración del Sistema → Privacidad y seguridad → Archivos y carpetas.' ;;
    '')
      printf '%s' "La acción '${accion}' falló sin dar detalles." ;;
    *)
      recortar "$1" 200 ;;
  esac
}

correr() {   # corre "$@"; si falla, avisa. Deja lo que imprimió en $salida y devuelve su código de salida
  if simulando; then
    if [ -n "${TB_FALLA:-}" ]; then avisar "$(traducir "$TB_FALLA")"; return 1; fi
    printf 'simulado:'
    for a in "$@"; do printf ' [%s]' "$a"; done
    printf '\n'
    salida=
    return 0
  fi
  salida=$("$@" 2>&1)
  rc=$?
  [ "$rc" -eq 0 ] || avisar "$(traducir "$salida")"
  return "$rc"
}

osa() { correr /usr/bin/osascript "$@"; }

tecla() {   # $1 = código de tecla; $2 = modificadores como en AppleScript, por ejemplo "{command down}" (o nada)
  if [ -n "${2:-}" ]; then
    osa -e "tell application \"System Events\" to key code $1 using $2"
  else
    osa -e "tell application \"System Events\" to key code $1"
  fi
}

# ---------------------------------------------------------------- Spotify
spotify_abierto() {
  if simulando; then [ "${TB_SPOTIFY:-abierto}" = abierto ]; else /usr/bin/pgrep -x Spotify >/dev/null 2>&1; fi
}

spotify() {   # $1 = orden de AppleScript para Spotify (texto fijo de este archivo)
  if spotify_abierto; then
    osa -e "tell application id \"com.spotify.client\" to $1"
  else
    avisar 'Spotify no está abierto. Toca el botón verde de música para abrirlo.'
    return 1
  fi
}

spotify_volumen() {   # $1 = 10 o -10
  if spotify_abierto; then
    if osa -e 'tell application id "com.spotify.client"' -e "set v to (sound volume) + ($1)" -e 'if v > 100 then set v to 100' \
           -e 'if v < 0 then set v to 0' -e 'set sound volume to v' -e 'return v' -e 'end tell'; then
      informar "Volumen de Spotify: $salida %"
    fi
  else
    avisar 'Spotify no está abierto. Toca el botón verde de música para abrirlo.'
    return 1
  fi
}

# ---------------------------------------------------------------- estado de 'No te duermas' (caffeinate propio)
preparar_estado() {
  [ -d "$dir_estado" ] || /bin/mkdir -m 700 "$dir_estado" 2>/dev/null
  [ -d "$dir_estado" ] && [ ! -L "$dir_estado" ] && [ -O "$dir_estado" ]
}

despierto_pid() {   # imprime el pid de NUESTRO caffeinate si sigue vivo (nunca toca los de otros, como los de Claude Code)
  preparar_estado || return 1
  p=$(/bin/cat "$dir_estado/despierto.pid" 2>/dev/null) || return 1
  case $p in ''|*[!0-9]*) return 1 ;; esac
  [ "$(/bin/ps -o comm= -p "$p" 2>/dev/null | /usr/bin/sed 's|.*/||')" = caffeinate ] || return 1
  printf '%s' "$p"
}

# ---------------------------------------------------------------- capturas
carpeta_capturas() {   # la carpeta de capturas del sistema; si no está definida, el Escritorio
  d=$(/usr/bin/defaults read com.apple.screencapture location 2>/dev/null) || d=
  case $d in '~'*) d=$casa${d#'~'} ;; esac
  [ -n "$d" ] && [ -d "$d" ] || d=$casa/Desktop
  printf '%s' "$d"
}

primera_captura() {   # $1 = nombres de archivo, el más nuevo primero. Imprime el primero que parezca una captura
  printf '%s\n' "$1" | while IFS= read -r n; do
    case $n in
      'Captura de pantalla'*|'Grabación de pantalla'*|Screenshot*|'Screen Recording'*|'Screen Shot'*) printf '%s' "$n"; break ;;
    esac
  done
}

# ---------------------------------------------------------------- marca para los botones de progreso de la música (v2)
# Los botones de progreso (guiones musica-progreso-*) leen este archivo en cada ejecución; si su contenido cambió desde la última vez
# le preguntan a Spotify enseguida, sin esperar sus 5 s. No lleva datos: solo un valor que cambia. Se deja después de cada acción de música.
marcar_musica() {
  if simulando; then echo 'simulado: dejaría la marca para los botones de progreso'; return 0; fi
  preparar_estado || return 0
  _t="$dir_estado/musica-salto.$$"
  { printf '%s.%s\n' "$(/bin/date +%s)" "$$" > "$_t" && /bin/mv -f "$_t" "$dir_estado/musica-salto"; } 2>/dev/null
  return 0
}

# ---------------------------------------------------------------- saltar en la canción (v2)
# musica-saltar <segundos>: un solo camino para todos los saltos. Los botones mandan -10, +10, -30 y +30; un gesto puede mandar cualquier entero.
#   Recibe: un entero con signo, de -3600 a 3600 (uno mayor se recorta a 3600). Es lo que se SUMA a player position.
#   Topes: nunca baja de 0 y nunca pasa de la duración menos 1 s (llegar justo a la duración haría que Spotify salte a la siguiente canción).
#   Avisa (notificación) si el número no es válido, si Spotify no está abierto, si no hay canción cargada, si no dice cuánto dura o si falta el
#   permiso de Automatización; si todo sale bien no avisa nada. Al terminar deja la marca para que los botones de progreso se actualicen.
#   duration of current track: el diccionario dice 'segundos' pero Spotify suele devolver milisegundos; un valor de 10000 o más que cabe como
#   milisegundos se toma así (misma regla que los botones de progreso).
SALTO_DEFS='on destino(pos, durS, delta)
	set n to pos + delta
	if n > durS - 1 then set n to durS - 1
	if n < 0 then set n to 0
	return n
end destino'

saltar() {   # $1 = segundos
  _d=$1
  if ! printf '%s' "$_d" | /usr/bin/grep -Eq '^[+-]?[0-9]{1,6}$'; then
    avisar "Salto no válido: '$(recortar "$_d" 20)'. Usa un número entero de segundos, por ejemplo -10 o 30."
    return 2
  fi
  _d=${_d#+}
  _n=${_d#-}
  [ "$_n" -le 3600 ] || case $_d in -*) _d=-3600 ;; *) _d=3600 ;; esac
  if ! spotify_abierto; then
    avisar 'Spotify no está abierto. Toca el botón verde de música para abrirlo.'
    return 1
  fi
  if simulando; then
    if [ -n "${TB_FALLA:-}" ]; then avisar "$(traducir "$TB_FALLA")"; return 1; fi
    # solo la cuenta del destino, con el mismo texto de AppleScript que usa el camino de verdad; no se habla con Spotify
    _p=${TB_POS:-83.7}; _l=${TB_DUR:-215}
    _r=$(printf '%s\n' "$SALTO_DEFS" 'on run argv' \
         'return my destino((item 1 of argv) as real, (item 2 of argv) as real, (item 3 of argv) as integer)' 'end run' \
         | /usr/bin/osascript - "$_p" "$_l" "$_d" 2>&1) || { avisar "$(traducir "$_r")"; return 1; }
    printf 'simulado: saltar %s s desde %s s en una canción de %s s: destino %s s\n' "$_d" "$_p" "$_l" "$_r"
    marcar_musica
    return 0
  fi
  _r=$(printf '%s\n' "$SALTO_DEFS" 'on run argv' \
       'set delta to (item 1 of argv) as integer' \
       'with timeout of 2 seconds' \
       'tell application id "com.spotify.client"' \
       'if player state is stopped then return "parado"' \
       'set pos to player position' \
       'set d to duration of current track' \
       'end tell' \
       'end timeout' \
       'if d >= 10000 and pos <= (d / 1000) + 2 then set d to d / 1000' \
       'if d < 2 then return "sin-duracion"' \
       'set n to my destino(pos, d, delta)' \
       'with timeout of 2 seconds' \
       'tell application id "com.spotify.client" to set player position to n' \
       'end timeout' \
       'return "ok " & (round n)' \
       'end run' | /usr/bin/osascript - "$_d" 2>&1)
  _rc=$?
  if [ "$_rc" -ne 0 ]; then avisar "$(traducir "$_r")"; return 1; fi
  case $_r in
    parado) avisar 'Spotify no tiene una canción cargada.'; return 1 ;;
    sin-duracion) avisar 'Spotify no dice cuánto dura esta canción: no puedo saltar.'; return 1 ;;
    ok\ *) marcar_musica; return 0 ;;
    *) avisar "$(traducir "$_r")"; return 1 ;;
  esac
}

# ---------------------------------------------------------------- la app al frente, el modo de las ranuras y el registro de toques (v3)
leer_frente() {   # deja en F_BUNDLE el bundle id y en F_NOMBRE el nombre de la app al frente (lsappinfo no manda eventos a ninguna app)
  [ -z "${F_LEIDO:-}" ] || return 0
  F_LEIDO=1; F_ASN=; F_BUNDLE=; F_NOMBRE=
  if simulando; then
    F_BUNDLE=${TB_FRENTE-com.apple.Terminal}
    case $F_BUNDLE in
      com.apple.Terminal) _n=Terminal ;;
      com.google.Chrome) _n='Google Chrome' ;;
      '') _n= ;;
      *) _n=${F_BUNDLE##*.} ;;
    esac
    F_NOMBRE=${TB_APP-$_n}
    return 0
  fi
  F_ASN=$(/usr/bin/lsappinfo front 2>/dev/null) || return 0
  _i=$(/usr/bin/lsappinfo info -only bundleid -only name "$F_ASN" 2>/dev/null) || return 0
  F_BUNDLE=$(printf '%s\n' "$_i" | /usr/bin/sed -n 's/^"CFBundleIdentifier"="\(.*\)"$/\1/p')
  F_NOMBRE=$(printf '%s\n' "$_i" | /usr/bin/sed -n 's/^"LSDisplayName"="\(.*\)"$/\1/p')
}

modo_de() {   # $1 = bundle id de la app al frente. Imprime el modo de las ranuras: terminal, chrome u otra (también si no se sabe cuál es)
  case $1 in
    com.apple.Terminal) printf terminal ;;
    com.google.Chrome) printf chrome ;;
    *) printf otra ;;
  esac
}

edad_de() {   # $1 = archivo. Imprime hace cuántos segundos (con decimales) se escribió por última vez; nada si no se puede saber
  _t=$(/usr/bin/stat -f %Fm "$1" 2>/dev/null) || return 0
  _n=$(/usr/bin/perl -MTime::HiRes=time -e 'printf "%.3f", time' 2>/dev/null) || _n=
  if [ -n "$_n" ]; then
    /usr/bin/awk -v a="$_n" -v b="$_t" 'BEGIN { printf "%.3f", a - b }'
    return 0
  fi
  _s=$(/bin/date +%s)
  _i=$(/usr/bin/stat -f %m "$1" 2>/dev/null) || return 0
  printf '%s' $((_s - _i - 1))   # sin perl: la hora entera se queda corta hasta 1 s, así que se resta 1 para no pasarse de optimista
}

candado_modo() {   # 0 si el archivo de modo dice 'terminal' desde hace $candado_s segundos o más (lo escribe la ranura 3 al cambiar de app)
  if simulando; then
    _m=${TB_MODO-terminal}
    _e=${TB_MODO_EDAD:-99}
  else
    _m=$(/bin/cat "$dir_estado/modo" 2>/dev/null) || _m=
    _e=$(edad_de "$dir_estado/modo")
  fi
  [ "$_m" = terminal ] || return 1
  /usr/bin/awk -v e="$_e" -v c="$candado_s" 'BEGIN { exit !(e != "" && e + 0 >= c + 0) }'
}

confirmar_doble() {   # $1 = acción, $2 = cómo se llama en el aviso, $3 = 'forzar' para pedirlo aunque doble_toque sea 0
  [ "$doble_toque" = 1 ] || [ "${3:-}" = forzar ] || return 0
  if simulando; then
    _e=${TB_DOBLE_EDAD-}
  else
    preparar_estado || return 0
    _e=$(edad_de "$dir_estado/doble-$1")
  fi
  if [ -n "$_e" ] && /usr/bin/awk -v e="$_e" -v c="$doble_s" 'BEGIN { exit !(e + 0 <= c + 0) }'; then
    simulando || /bin/rm -f "$dir_estado/doble-$1"
    return 0
  fi
  simulando || : > "$dir_estado/doble-$1"
  sin_toque=1
  informar "Toca otra vez en $doble_s s para '$2'."
  return 1
}

registrar_py() {   # corre registrar.py con estos argumentos, sin estorbar: siempre sale con 0 y en producción va en segundo plano
  if simulando; then
    printf 'simulado: registrar.py'
    for a in "$@"; do printf ' [%s]' "$a"; done
    printf '\n'
    [ -n "${TB_USO_DATOS:-}" ] || return 0   # sin una carpeta de pruebas, en simulación no se llama: nunca toca datos/
    $py "$registrar" "$@" </dev/null >/dev/null 2>&1
    return 0
  fi
  ( $py "$registrar" "$@" >/dev/null 2>&1 </dev/null & )
}

abrir_sitio() {   # $1 = dirección (texto fijo de este archivo). Abre Chrome en el perfil personal; sin perfil fijado avisa y no abre nada
  if [ -z "$perfil_chrome" ]; then
    avisar 'Este botón no tiene fijado el perfil personal de Chrome: no abrí nada.'
    return 1
  fi
  correr /usr/bin/open -na 'Google Chrome' --args "--profile-directory=$perfil_chrome" "$1"
}

ir_chrome() {   # lleva a la última instancia de Chrome que estuvo ~3 s al frente (su pid lo dejó `frente`); si ya no existe, abre Chrome
  _p=
  _vivo=no
  if simulando; then
    _p=${TB_CHROME_PID-}
    _vivo=${TB_CHROME_VIVO:-si}
  else
    _p=$(/bin/cat "$dir_estado/chrome.pid" 2>/dev/null) || _p=
    case $_p in ''|*[!0-9]*) _p= ;; esac
    if [ -n "$_p" ] && [ "$(/bin/ps -o comm= -p "$_p" 2>/dev/null | /usr/bin/sed 's|.*/||')" = 'Google Chrome' ]; then _vivo=si; fi
  fi
  if [ -n "$_p" ] && [ "$_vivo" = si ]; then
    osa -e 'on run a' -e 'tell application "System Events" to set frontmost of (first process whose unix id is (item 1 of a as integer)) to true' \
        -e 'end run' "$_p"
  else
    correr /usr/bin/open -b com.google.Chrome
  fi
}

# ---------------------------------------------------------------- botones de Claude
# claude-clear y claude-cierre escriben en la pestaña de Terminal que está al frente, y solo si esa pestaña es una sesión de Claude:
#   1) la app al frente debe ser Terminal (se pregunta con lsappinfo, que no manda eventos a ninguna app); si no, avisa y no escribe nada;
#   2) la tty de la pestaña al frente (tell application "Terminal" ... tty of selected tab of front window, como hace claude-barra.py);
#      solo vale '/dev/ttys' + dígitos;
#   3) esa tty tiene que estar en /tmp/claude-estado-<uid>/*.json con un pid vivo (sesion-claude.py); si no, avisa y no escribe nada;
#   4) si la sesión está 'te-necesita' no escribe (un Return contestaría su pregunta o aprobaría su permiso), y /clear tampoco si está
#      'trabajando' (borraría la sesión a media tarea);
#   5) escribe el texto y Return con System Events, en el mismo guion que vuelve a comprobar que Terminal sigue al frente.
# Nunca teclea en otra app. Si hay texto a medias en el renglón de Claude, el comando se le pega: no se borra el renglón por no adivinar atajos.
# Pruebas sin teclear nada: TB_SIMULAR=1 con TB_FRENTE=<bundle id> (por omisión com.apple.Terminal), TB_TTY=<ruta de la tty> (por omisión
# /dev/ttys003), CLAUDE_ESTADO_DIR=<carpeta con estados falsos>, TB_FALLA='texto' (falla la lectura de la tty), TB_FALLA_TECLAS='texto'
# (falla al teclear), TB_TTY_AL_TECLEAR=<ruta> (la tty que se lee justo antes de teclear; por omisión la misma) y TB_TTY_ANTES_DE_RETURN=<ruta>
# (la que se lee entre el texto y el Return; por omisión la misma).
#   6) Entre la lectura de la tty (paso 2) y el tecleo pasan unos 150 ms (lo que tarda en arrancar el segundo osascript): si en ese tiempo se
#      cambia de pestaña, el texto iría a otra sesión. Por eso el guion que teclea vuelve a leer la tty de Terminal justo antes de escribir y otra
#      vez antes del Return, y si cambió no sigue.
# claude-goal usa las mismas revisiones (claude_revisar) pero pega con el portapapeles en vez de teclear: ver su sección, más abajo.
frente_bundle() {   # imprime el bundle id de la app al frente (la que se leyó al empezar el toque)
  leer_frente
  printf '%s' "$F_BUNDLE"
}

aviso_permiso() {   # $1 = lo que imprimió el comando; $2 = la(s) app(s) a las que MTMR no pudo hablar, con sus comillas (sale en el aviso de Automatización)
  case $1 in
    *-1743*) printf '%s' "$(traducir "$1") Busca MTMR y activa $2." ;;
    *) traducir "$1" ;;
  esac
}

aviso_fallo_tty() {   # $1 = lo que imprimió osascript al leer la tty
  case $1 in
    *-1743*|*-1719*|*'(1002)'*|*'Operation not permitted'*|*'Operación no permitida'*) avisar "$(aviso_permiso "$1" '"Terminal"')" ;;
    *) avisar 'La pestaña al frente no es una sesión de Claude: no escribí nada.' ;;   # sin ventana, o una ventana sin pestañas
  esac
}

claude_revisar() {   # $1 = si | no  (si: se niega cuando la sesión está trabajando). Las revisiones de antes de escribir o de pegar en la pestaña al frente (los pasos 1 a 4 de arriba):
                     # deja en $_tty la tty de la pestaña y en $_estado el estado de su sesión de Claude; si algo no cuadra avisa y devuelve 1 (y no se escribe ni se pega nada)
  if [ "$(frente_bundle)" != com.apple.Terminal ]; then
    avisar 'Abre la pestaña de Claude primero.'
    return 1
  fi
  if simulando; then
    if [ -n "${TB_FALLA:-}" ]; then aviso_fallo_tty "$TB_FALLA"; return 1; fi
    _ruta=${TB_TTY-/dev/ttys003}
  else
    _ruta=$(/usr/bin/osascript -e 'tell application "Terminal" to return tty of selected tab of front window' 2>&1)
    _rc=$?
    if [ "$_rc" -ne 0 ]; then aviso_fallo_tty "$_ruta"; return 1; fi
  fi
  _tty=${_ruta#/dev/}
  if ! printf '%s' "$_tty" | /usr/bin/grep -Eq '^ttys[0-9]+$'; then
    avisar 'La pestaña al frente no es una sesión de Claude: no escribí nada.'
    return 1
  fi
  _estado=$($py "$aqui/sesion-claude.py" "$_tty" 2>/dev/null) || _estado=
  case $_estado in
    trabajando|te-necesita|error|listo) ;;
    *) avisar 'La pestaña al frente no es una sesión de Claude: no escribí nada.'; return 1 ;;
  esac
  if [ "$_estado" = te-necesita ]; then
    avisar 'Claude te está pidiendo algo: respóndele primero (no escribí nada).'
    return 1
  fi
  if [ "$1" = si ] && [ "$_estado" = trabajando ]; then
    case $_texto in
      /clear) avisar 'Claude está trabajando: /clear borraría la sesión a media tarea.' ;;
      *) avisar "Claude está trabajando: no escribí '${_texto}' (un comando en cola podría llegar como texto)." ;;
    esac
    return 1
  fi
  return 0
}

claude_teclear() {   # $1 = texto que se escribe; $2 = si | no  (si: se niega cuando la sesión está trabajando)
  _texto=$1
  claude_revisar "$2" || return 1
  if simulando; then
    if [ -n "${TB_FALLA_TECLAS:-}" ]; then avisar "$(aviso_permiso "$TB_FALLA_TECLAS" '"Terminal" y "System Events"')"; return 1; fi
    if [ "${TB_TTY_AL_TECLEAR-/dev/$_tty}" != "/dev/$_tty" ]; then avisar 'Cambiaste de pestaña: no escribí nada.'; return 1; fi
    if [ "${TB_TTY_ANTES_DE_RETURN-/dev/$_tty}" != "/dev/$_tty" ]; then
      avisar 'Cambiaste de pestaña mientras escribía: dejé el texto sin enviar en la pestaña anterior.'
      return 1
    fi
    printf 'simulado: escribiría "%s" y Return en la pestaña %s de Terminal (la sesión está %s)\n' "$_texto" "$_tty" "$_estado"
    return 0
  fi
  _r=$(printf '%s\n' \
       'on run argv' \
       'set texto to item 1 of argv' \
       'set esperada to item 2 of argv' \
       'tell application "System Events"' \
       'if (name of first application process whose frontmost is true) is not "Terminal" then return "no-terminal"' \
       'end tell' \
       'if my ttyAlFrente() is not esperada then return "otra-pestana"' \
       'tell application "System Events" to keystroke texto' \
       'delay 0.2' \
       'if my ttyAlFrente() is not esperada then return "otra-pestana-despues"' \
       'tell application "System Events"' \
       'if (name of first application process whose frontmost is true) is not "Terminal" then return "no-terminal-despues"' \
       'key code 36' \
       'end tell' \
       'return "ok"' \
       'end run' \
       'on ttyAlFrente()' \
       'try' \
       'tell application "Terminal"' \
       'return tty of selected tab of front window' \
       'end tell' \
       'on error' \
       'return "ninguna"' \
       'end try' \
       'end ttyAlFrente' | /usr/bin/osascript - "$_texto" "/dev/$_tty" 2>&1)
  _rc=$?
  if [ "$_rc" -ne 0 ]; then avisar "$(aviso_permiso "$_r" '"Terminal" y "System Events"')"; return 1; fi
  case $_r in
    ok) return 0 ;;
    no-terminal) avisar 'Terminal dejó de estar al frente: no escribí nada.'; return 1 ;;
    otra-pestana) avisar 'Cambiaste de pestaña: no escribí nada.'; return 1 ;;
    otra-pestana-despues) avisar 'Cambiaste de pestaña mientras escribía: dejé el texto sin enviar en la pestaña anterior.'; return 1 ;;
    no-terminal-despues) avisar 'Cambiaste de app mientras escribía: dejé el texto sin enviar.'; return 1 ;;
    *) avisar "$(traducir "$_r")"; return 1 ;;
  esac
}

# ---------------------------------------------------------------- 🎯 Goal: el prompt guardado, pegado con el portapapeles (v3)
# claude-goal pega en la pestaña de Claude que está al frente el texto de prompts/goal.md (junto a este script; de una o varias líneas; se cambia sin tocar el
# preset) y lo manda con Return. Es el único botón que usa el portapapeles: el texto es largo y tiene saltos de línea, y teclearlo letra por letra tardaría
# y cada salto sería un Return. Para no borrarte lo que hayas copiado lo hace pegar.applescript (junto a este script), en un solo proceso:
#   1) guarda TODO lo que hay en el portapapeles (todos sus elementos y todos sus tipos, imágenes incluidas; AppleScriptObjC sobre NSPasteboard); si no
#      lo puede guardar, no toca nada y no pega;
#   2) con las mismas revisiones que claude-cierre (aquí, claude_revisar: Terminal al frente, pestaña de una sesión de Claude viva y nada si 'te necesita';
#      y en el guion, justo antes de pegar: Terminal sigue al frente y es la misma pestaña; y otra vez justo antes del Return, que tarda más que al teclear
#      porque antes pasa el pegado: la misma pestaña, Terminal al frente y la sesión sigue viva y sin 'te necesita', con el mismo sesion-claude.py) pone el
#      texto, pega con ⌘V, espera 0.5 s a que Terminal lo lea y manda Return (si la sesión trabaja, el texto queda en la cola de Claude);
#   3) devuelve el portapapeles tal como estaba, también si algo falló después de cambiarlo (el error se repite ya con el portapapeles devuelto). Si no
#      vuelve todo, avisa cuántos tipos de datos faltan.
# Un solo pegado a la vez (tomar_candado_goal): un segundo toque mientras corre el primero guardaría como 'original' el portapapeles que ya trae el prompt y
# lo dejaría ahí para siempre. El segundo toque solo avisa 'ya está pegando' y no se registra (no llegó a ejecutarse).
# Antes de todo, leer_goal revisa el archivo y, si no sirve, avisa por qué y no toca nada: no existe o no se puede leer; está vacío (o solo tiene blancos);
# o pasa de $goal_max_bytes bytes (8 KB).
# Pruebas: TB_SIMULAR=1 a secas no toca ningún portapapeles y solo imprime lo que haría. Con TB_PORTAPAPELES=<nombre> el guion corre de verdad (guarda, pone el
# texto, comprueba que está, devuelve) pero en el portapapeles de prueba con ese nombre (el general nunca: el guion se niega) y sin mandar ⌘V ni Return a ninguna app.
# TB_FALLA_TECLAS, TB_TTY_AL_TECLEAR y TB_TTY_ANTES_DE_RETURN simulan un fallo al pegar y un cambio de pestaña antes de pegar o antes del Return, como en claude_teclear;
# TB_ESTADO_ANTES_DE_RETURN=te-necesita|ninguna simula que justo antes del Return la sesión te pidió algo o dejó de existir (sin él, con TB_PORTAPAPELES, se corre de verdad sesion-claude.py).
goal_max_bytes=8192

leer_goal() {   # deja el texto del prompt en $goal_texto (sin los saltos de línea del final); si el archivo no sirve, avisa por qué y devuelve 1 (en simulación, TB_GOAL_ARCHIVO pone otro archivo)
  goal_texto=
  _f=$aqui/prompts/goal.md
  if simulando && [ -n "${TB_GOAL_ARCHIVO:-}" ]; then _f=$TB_GOAL_ARCHIVO; fi
  if [ ! -f "$_f" ] || [ ! -r "$_f" ]; then
    avisar 'Falta el prompt del botón Goal (prompts/goal.md): no pegué nada.'
    return 1
  fi
  _bytes=$(/usr/bin/wc -c < "$_f" | /usr/bin/tr -d ' ')
  if [ -z "$(LC_ALL=C /usr/bin/tr -d ' \t\r\n' < "$_f" | /usr/bin/head -c 1)" ]; then
    avisar 'El prompt del botón Goal (prompts/goal.md) está vacío: no pegué nada.'
    return 1
  fi
  if [ "$_bytes" -gt "$goal_max_bytes" ]; then
    avisar "El prompt del botón Goal (prompts/goal.md) pasa de 8 KB (8,192 bytes; tiene $_bytes): acórtalo. No pegué nada."
    return 1
  fi
  goal_texto=$(/bin/cat "$_f")
}

aviso_pegado() {   # $1 = lo que devolvió pegar.applescript (o la simulación) cuando no pegó o no mandó el Return; imprime el aviso
  case $1 in
    no-guarde) printf '%s' 'No pude guardar lo que tienes en el portapapeles: no pegué nada.' ;;
    no-terminal) printf '%s' 'Terminal dejó de estar al frente: no pegué nada.' ;;
    otra-pestana) printf '%s' 'Cambiaste de pestaña: no pegué nada.' ;;
    otra-pestana-despues) printf '%s' 'Cambiaste de pestaña mientras pegaba: no mandé el Return (el texto pudo quedar pegado, sin enviar, en otra pestaña).' ;;
    no-terminal-despues) printf '%s' 'Cambiaste de app mientras pegaba: no mandé el Return (el texto pudo quedar pegado, sin enviar).' ;;
    te-necesita-despues) printf '%s' 'Claude te pidió algo mientras pegaba: no mandé el Return (el texto pudo quedar pegado, sin enviar).' ;;
    sin-sesion-despues) printf '%s' 'La pestaña dejó de ser una sesión de Claude mientras pegaba: no mandé el Return (el texto pudo quedar pegado, sin enviar).' ;;
    portapapeles-distinto) printf '%s' 'A la hora de pegar, el portapapeles no traía el texto del prompt: no mandé el Return.' ;;
    *) traducir "$1" ;;
  esac
}

goal_candado_s=30   # un candado más viejo que esto es de un guion que murió: se ignora (un pegado normal tarda 2 s; con 5 s de tope por llamada a otra app, nunca pasa de unos 17 s)

tomar_candado_goal() {   # 0 si es el único pegado en curso (deja la carpeta goal.candado en la de estado y la quita al salir); 1 si ya hay otro (avisa y el toque no se registra)
  preparar_estado || return 0   # sin carpeta de estado no hay dónde ponerlo: sigue sin candado
  _c=$dir_estado/goal.candado
  if ! /bin/mkdir "$_c" 2>/dev/null; then
    _e=$(edad_de "$_c")
    if [ -n "$_e" ] && /usr/bin/awk -v e="$_e" -v c="$goal_candado_s" 'BEGIN { exit !(e + 0 > c + 0) }'; then
      /bin/rm -rf "$_c"
      /bin/mkdir "$_c" 2>/dev/null || { sin_toque=1; informar 'El botón Goal ya está pegando: espera un momento.'; return 1; }
    else
      sin_toque=1
      informar 'El botón Goal ya está pegando: espera un momento.'
      return 1
    fi
  fi
  trap '/bin/rm -rf "$dir_estado/goal.candado"' EXIT
  return 0
}

claude_pegar() {   # $1 = texto (de una o varias líneas) que se pega en la pestaña de Claude al frente y se manda con Return; el portapapeles queda como estaba
  _texto=$1
  claude_revisar no || return 1
  _modo=real; _pb=; _s_antes=; _s_despues=; _s_falla=; _s_estado=
  _cmd_estado="$py $aqui/sesion-claude.py $_tty"   # lo que corre el guion justo antes del Return para ver si la sesión sigue viva y sin 'te necesita' ($_tty ya pasó el filtro ttysN)
  if simulando; then
    _n=$(printf '%s' "$_texto" | /usr/bin/wc -c | /usr/bin/tr -d ' ')
    _l=$(printf '%s\n' "$_texto" | /usr/bin/wc -l | /usr/bin/tr -d ' ')
    _h=$(printf '%s' "$_texto" | /usr/bin/shasum -a 256 | /usr/bin/cut -c1-64)
    if [ -z "${TB_PORTAPAPELES:-}" ]; then   # sin portapapeles de prueba no se toca ninguno: solo se imprime lo que haría
      if [ -n "${TB_FALLA_TECLAS:-}" ]; then avisar "$(aviso_permiso "$TB_FALLA_TECLAS" '"Terminal" y "System Events"')"; return 1; fi
      if [ "${TB_TTY_AL_TECLEAR-/dev/$_tty}" != "/dev/$_tty" ]; then avisar "$(aviso_pegado otra-pestana)"; return 1; fi
      if [ "${TB_TTY_ANTES_DE_RETURN-/dev/$_tty}" != "/dev/$_tty" ]; then avisar "$(aviso_pegado otra-pestana-despues)"; return 1; fi
      if [ "${TB_ESTADO_ANTES_DE_RETURN:-}" = te-necesita ]; then avisar "$(aviso_pegado te-necesita-despues)"; return 1; fi
      if [ "${TB_ESTADO_ANTES_DE_RETURN:-}" = ninguna ]; then avisar "$(aviso_pegado sin-sesion-despues)"; return 1; fi
      printf 'simulado: guardaría todo el portapapeles, pondría el texto (%s bytes, %s líneas, sha256 %s), pegaría con ⌘V en la pestaña %s de Terminal (la sesión está %s), esperaría 0.5 s, mandaría Return y devolvería el portapapeles tal como estaba\n' \
        "$_n" "$_l" "$_h" "$_tty" "$_estado"
      return 0
    fi
    _modo=simulado; _pb=$TB_PORTAPAPELES
    _s_antes=${TB_TTY_AL_TECLEAR-/dev/$_tty}; _s_despues=${TB_TTY_ANTES_DE_RETURN-/dev/$_tty}; _s_falla=${TB_FALLA_TECLAS:-}; _s_estado=${TB_ESTADO_ANTES_DE_RETURN:-}
  fi
  tomar_candado_goal || return 1
  _r=$(/usr/bin/osascript "$aqui/pegar.applescript" "$_texto" "/dev/$_tty" "$_pb" "$_modo" "$_s_antes" "$_s_despues" "$_s_falla" "$_cmd_estado" "$_s_estado" 2>&1)
  _rc=$?
  if [ "$_rc" -ne 0 ]; then avisar "$(aviso_permiso "$_r" '"Terminal" y "System Events"')"; return 1; fi
  _linea=$(printf '%s\n' "$_r" | /usr/bin/tail -n 1)   # el resultado es lo último que imprime (antes pudo salir algún aviso de AppKit)
  _cod=$(printf '%s' "$_linea" | /usr/bin/cut -d' ' -f1)
  _a=$(printf '%s' "$_linea" | /usr/bin/cut -d' ' -f2)
  _b=$(printf '%s' "$_linea" | /usr/bin/cut -d' ' -f3)
  case $_a$_b in ''|*[!0-9]*) _a=0; _b=0 ;; esac
  _faltan=$((_a + _b))   # tipos de datos que no volvieron al portapapeles (no se pudieron guardar o devolver)
  if [ "$_faltan" -gt 0 ]; then informar "Tu portapapeles volvió sin $_faltan de sus tipos de datos (no pude guardarlos o devolverlos); lo demás sí volvió."; fi
  if [ "$_cod" != ok ]; then avisar "$(aviso_pegado "$_cod")"; return 1; fi
  if simulando; then
    if [ "$_faltan" -eq 0 ]; then _fin='quedó como estaba'; else _fin="volvió con $_faltan tipos de datos de menos"; fi
    printf 'simulado: el portapapeles de prueba "%s" tuvo el texto (%s bytes, %s líneas, sha256 %s) a la hora de pegar con ⌘V en la pestaña %s de Terminal (la sesión está %s) y %s\n' \
      "$_pb" "$_n" "$_l" "$_h" "$_tty" "$_estado" "$_fin"
  fi
  return 0
}

despachar() {   # $1 = la acción, $2 = su argumento. Las ranuras vuelven a llamarla con la acción que resolvieron
  case $1 in
    # ------------------------------------------------------------ barra principal
    ir)
      # Si hay otra sesión que te necesita, `ir` te lleva ahí sin imprimir un error. Si no hay, imprime 'Ningún otro Claude
      # te necesita ahorita.': eso también se muestra como aviso (antes no se veía nada).
      if simulando; then
        if [ -n "${TB_FALLA:-}" ]; then avisar "$(traducir "$TB_FALLA")"; else informar 'Ningún otro Claude te necesita ahorita.'; fi
        return 0
      fi
      o=$(/usr/local/bin/ir 2>&1); rc=$?
      if [ "$rc" -ne 0 ]; then
        avisar "$(traducir "$o")"
      else
        case $o in *'Ningún otro Claude'*) informar 'Ningún otro Claude te necesita ahorita.' ;; esac
      fi
      ;;
    liberar) correr $py "$aqui/ram.py" liberar ;;   # la copia de la v3, junto a este script (el ram.py original tiene candado y no se usa)
    ir-lugar)
      # El toque de un lugar del panel Claudes: salta a la pestaña de Terminal de esa sesión (claude-barra.py ir N).
      case ${2:-} in ''|*[!0-9]*) avisar 'Lugar de sesión no válido.'; return 2 ;; esac
      correr $py "$aqui/claude-barra.py" ir "$2" ;;
    forzar)  /bin/sh "$v1/forzar.sh" ;;   # sin exec (en la v2 sí): así queda el toque por registrar
    # ------------------------------------------------------------ música
    musica|musica-progreso|musica-titulo)
      # El botón verde: pausa o reanuda; si Spotify está cerrado, lo abre. El de progreso y el del título hacen lo mismo y solo
      # cambian de nombre para que el contador de toques los distinga.
      if spotify_abierto; then spotify playpause; else correr /usr/bin/open -a Spotify; fi
      marcar_musica ;;
    musica-anterior)   spotify 'previous track'; marcar_musica ;;
    musica-siguiente)  spotify 'next track'; marcar_musica ;;
    musica-saltar)     saltar "${2:-}" ;;
    musica-aleatorio)  spotify 'set shuffling to not shuffling' ;;
    musica-repetir)    spotify 'set repeating to not repeating' ;;
    musica-vol-menos)  spotify_volumen -10 ;;
    musica-vol-mas)    spotify_volumen 10 ;;
    musica-abrir)      correr /usr/bin/open -a Spotify; marcar_musica ;;
    # ------------------------------------------------------------ Claude: botones del panel Claudes
    claude-clear)      if confirmar_doble claude-clear '/clear'; then claude_teclear '/clear' si; fi ;;
    claude-cierre)     if confirmar_doble claude-cierre 'Cierre'; then claude_teclear 'kit de cierre' no; fi ;;
    claude-effort)     claude_teclear '/effort' si ;;      # abre el selector de esfuerzo; se niega si la sesión trabaja (un comando en cola podría llegar como texto)
    claude-model)      claude_teclear '/model' si ;;       # abre el selector de modelo
    claude-opus)       claude_teclear '/model claude-opus-5-5' si ;;   # el ID completo: el alias 'opus' cae a 4.8
    claude-goal)       leer_goal && claude_pegar "$goal_texto" ;;   # 🎯 Goal: pega el prompt de prompts/goal.md y lo manda; como Cierre, también con la sesión trabajando (queda en la cola de Claude)
    # ------------------------------------------------------------ las tres ranuras de la barra principal (v3) y lo que usan
    ranura)
      # La ranura N hace una cosa u otra según la app que está al frente AHORA (no según lo que diga su etiqueta, que puede ir atrasada
      # hasta 1 s). Terminal: /clear · Cierre · ir a Chrome. Chrome: 📋 Área · Insta · ir a Terminal. Otra app: 📋 Área · Chrome · ir a Terminal.
      leer_frente
      _modo=$(modo_de "$F_BUNDLE")
      case $argumento:$_modo in
        1:terminal) _res=claude-clear ;;
        1:chrome|1:otra) _res=cap-area-portapapeles ;;
        2:terminal) _res=claude-cierre ;;
        2:chrome) _res=sitio-instagram ;;
        2:otra) _res=ir-chrome ;;
        3:terminal) _res=ir-chrome ;;
        3:chrome|3:otra) _res=ir-terminal ;;
        *) avisar "Ranura desconocida de la Touch Bar: '$(recortar "$argumento" 20)'."; sin_toque=1; return 2 ;;
      esac
      boton_accion=$_res   # el toque se registra con la acción que resolvió, también si el candado lo detiene
      accion=$_res
      if simulando; then printf 'simulado: ranura %s con %s al frente (modo %s): %s\n' "$argumento" "${F_BUNDLE:-ninguna app}" "$_modo" "$_res"; fi
      case $_res in
        claude-clear|claude-cierre)
          # lo que escribe lleva candado: el archivo de modo tiene que decir 'terminal' desde hace $candado_s s o más; si no, la etiqueta
          # que se veía pudo ser la de la app anterior
          if ! candado_modo; then
            avisar 'Acabas de cambiar de app: vuelve a tocar.'
            return 1
          fi ;;
      esac
      despachar "$_res" ""
      return $? ;;
    frente)
      # Lo lanza la ranura 3, en segundo plano, cuando una app lleva ~3 s al frente: deja el pid de Chrome (para ir-chrome) y registra la app.
      # No es un toque de botón.
      sin_toque=1
      leer_frente
      simulando || preparar_estado
      if [ "$F_BUNDLE" = com.google.Chrome ]; then
        if simulando; then
          printf 'simulado: guardaría el pid %s de Chrome en %s/chrome.pid\n' "${TB_PID:-4242}" "$dir_estado"
        else
          _p=$(/usr/bin/lsappinfo info -only pid "$F_ASN" 2>/dev/null | /usr/bin/sed -n 's/^"pid"=\([0-9]*\)$/\1/p')
          if [ -n "$_p" ] && [ -d "$dir_estado" ]; then
            _t="$dir_estado/chrome.pid.$$"
            { printf '%s\n' "$_p" > "$_t" && /bin/mv -f "$_t" "$dir_estado/chrome.pid"; } 2>/dev/null
          fi
        fi
      fi
      [ -z "$F_NOMBRE" ] || registrar_py app "$F_NOMBRE" ;;
    ir-chrome)   ir_chrome ;;
    ir-terminal) correr /usr/bin/open -b com.apple.Terminal ;;
    sitio-instagram) abrir_sitio 'https://www.instagram.com/' ;;   # Chrome con el perfil personal; sin perfil fijado avisa y no abre nada
    # ------------------------------------------------------------ Control: lo que no pide permisos
    brillo-mas)    correr $py "$v1/brillo.py" mas ;;
    brillo-menos)  correr $py "$v1/brillo.py" menos ;;
    volumen-mas)
      osa -e 'set v to (output volume of (get volume settings)) + 6' -e 'if v > 100 then set v to 100' \
          -e 'set volume output volume v' -e 'set volume without output muted' ;;
    volumen-menos)
      osa -e 'set v to (output volume of (get volume settings)) - 6' -e 'if v < 0 then set v to 0' -e 'set volume output volume v' ;;
    silencio) osa -e 'set volume output muted (not (output muted of (get volume settings)))' ;;
    pantalla) correr /usr/bin/pmset displaysleepnow ;;
    mission-control) correr /usr/bin/open -a 'Mission Control' ;;
    launchpad)       correr /usr/bin/open -a Launchpad ;;
    protector)       correr /usr/bin/open -a ScreenSaverEngine ;;
    wifi)
      estado=$(/usr/sbin/networksetup -getairportpower en0 2>&1)
      case $estado in
        *': On')  nuevo=off ;;
        *': Off') nuevo=on ;;
        *) avisar "No pude leer el estado del Wi-Fi: $(recortar "$estado" 160)"; return 1 ;;
      esac
      if [ "$nuevo" = off ]; then
        # apagarlo corta Internet (también a las sesiones de Claude que estén trabajando): pide confirmar; encenderlo, no
        if simulando; then echo 'simulado: diálogo "¿Apagar el Wi-Fi?" y, si aceptas, networksetup -setairportpower en0 off'; return 0; fi
        r=$(/usr/bin/osascript -e 'on run a' -e 'activate' \
            -e 'display dialog (item 1 of a) buttons {"Cancelar", "Apagar"} default button "Cancelar" cancel button "Cancelar" with icon caution' \
            -e 'end run' '¿Apagar el Wi-Fi? Se corta Internet y las sesiones de Claude que estén trabajando se detienen.' 2>&1); rc=$?
        case $r in
          *'button returned:Apagar'*) ;;
          *-128*) return 0 ;;
          *) [ "$rc" -eq 0 ] || avisar "$(traducir "$r")"; return 0 ;;
        esac
      fi
      if correr /usr/sbin/networksetup -setairportpower en0 "$nuevo"; then
        if [ "$nuevo" = on ]; then informar 'Wi-Fi encendido.'; else informar 'Wi-Fi apagado.'; fi
      fi ;;
    despierto)
      if p=$(despierto_pid); then
        if simulando; then printf 'simulado: kill %s (apaga "No te duermas")\n' "$p"; return 0; fi
        kill "$p" 2>/dev/null
        /bin/rm -f "$dir_estado/despierto.pid"
        informar '"No te duermas" apagado: el Mac vuelve a dormirse solo.'
      else
        preparar_estado || { avisar "No pude preparar $dir_estado."; return 1; }
        if simulando; then echo 'simulado: caffeinate -i -s en segundo plano, con su pid en el archivo de estado'; return 0; fi
        /usr/bin/nohup /usr/bin/caffeinate -i -s >/dev/null 2>&1 &
        p=$!
        /bin/sleep 0.3
        if kill -0 "$p" 2>/dev/null; then
          echo "$p" > "$dir_estado/despierto.pid"
          informar '"No te duermas" encendido: el Mac no se dormirá hasta que lo apagues (la pantalla sí puede apagarse).'
        else
          avisar 'No pude encender "No te duermas": caffeinate se cerró al arrancar.'
        fi
      fi ;;
    dormir)
      if simulando; then echo 'simulado: diálogo "¿Dormir el Mac ahora?" y, si aceptas, pmset sleepnow'; return 0; fi
      r=$(/usr/bin/osascript -e 'on run a' -e 'activate' \
          -e 'display dialog (item 1 of a) buttons {"Cancelar", "Dormir"} default button "Cancelar" cancel button "Cancelar" with icon note' \
          -e 'end run' '¿Dormir el Mac ahora? Se pausan tus sesiones de Claude y las descargas.' 2>&1); rc=$?
      case $r in
        *'button returned:Dormir'*) correr /usr/bin/pmset sleepnow ;;
        *-128*) : ;;
        *) [ "$rc" -eq 0 ] || avisar "$(traducir "$r")" ;;
      esac ;;
    # ------------------------------------------------------------ Control: lo que manda teclas o controla otra app
    modo-oscuro) osa -e 'tell application "System Events" to tell appearance preferences to set dark mode to not dark mode' ;;
    bloquear)    tecla 12 '{control down, command down}' ;;
    escritorio)  tecla 103 ;;
    emoji)       tecla 49 '{control down, command down}' ;;
    # ------------------------------------------------------------ Capturas
    cap-area)                tecla 21 '{shift down, command down}' ;;
    cap-area-portapapeles)   tecla 21 '{control down, shift down, command down}' ;;
    cap-ventana)
      osa -e 'tell application "System Events"' -e 'key code 21 using {shift down, command down}' -e 'delay 0.5' -e 'key code 49' -e 'end tell' ;;
    cap-ventana-portapapeles)
      osa -e 'tell application "System Events"' -e 'key code 21 using {control down, shift down, command down}' -e 'delay 0.5' -e 'key code 49' -e 'end tell' ;;
    cap-pantalla)            tecla 20 '{shift down, command down}' ;;
    cap-pantalla-portapapeles) tecla 20 '{control down, shift down, command down}' ;;
    cap-grabar)              tecla 23 '{shift down, command down}' ;;
    cap-touchbar)            tecla 22 '{shift down, command down}' ;;
    cap-carpeta) correr /usr/bin/open "$(carpeta_capturas)" ;;
    cap-ultima)
      d=$(carpeta_capturas)
      if ! lista=$(/bin/ls -t "$d" 2>&1); then avisar "$(traducir "$lista")"; return 1; fi
      f=$(primera_captura "$lista")
      if [ -n "$f" ]; then correr /usr/bin/open "$d/$f"; else avisar "No encontré capturas en $d."; fi ;;
    medidor-color) correr /usr/bin/open -a 'Digital Color Meter' ;;
    # ------------------------------------------------------------ lo que leen los botones con luz (solo lecturas)
    estado)
      sin_toque=1
      case ${2:-} in
        wifi)
          case $(/usr/sbin/networksetup -getairportpower en0 2>/dev/null) in *': On') echo on ;; *) echo off ;; esac ;;
        despierto)
          if despierto_pid >/dev/null; then echo on; else echo off; fi ;;
        oscuro)
          if [ "$(/usr/bin/defaults read -g AppleInterfaceStyle 2>/dev/null)" = Dark ]; then echo on; else echo off; fi ;;
        *) echo off ;;
      esac ;;
    *)
      avisar "Acción desconocida de la Touch Bar: '${accion}'."
      sin_toque=1
      return 2 ;;
  esac
}

# ---------------------------------------------------------------- el toque
# La app al frente se lee al empezar (después de la acción pudo haber cambiado: ir-chrome, por ejemplo, la cambia). Las lecturas de las luces (estado)
# y `frente` no son toques y no la necesitan aquí.
case $accion in estado|frente) ;; *) leer_frente ;; esac
case $accion in ir-lugar|musica-saltar) boton_arg=$argumento ;; esac
despachar "$accion" "$argumento"
rc=$?
if [ "$sin_toque" != 1 ]; then
  _b=${boton_accion:-$accion}
  [ -z "$boton_arg" ] || _b="$_b:$boton_arg"
  [ -z "$lugar" ] || _b="$_b.$lugar"
  if [ "$fallo" = 1 ] || [ "$rc" -ne 0 ]; then _r=fallo; else _r=ok; fi
  registrar_py toque "$_b" "${F_NOMBRE:--}" "$_r" ${permiso:+"$permiso"}
fi
exit "$rc"
