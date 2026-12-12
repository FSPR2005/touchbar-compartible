#!/bin/sh
# Acciones de la Touch Bar v2 (MTMR 0.27): la copia de la v2 de acciones.sh de la v1 (la instalada tiene candado y no se toca), con las
# acciones nuevas. Cada botón de items-v2.json llama:
#     /bin/sh __CASA__/touchbar/mtmr/color/v2/acciones.sh <acción> [argumento]
# Qué cambia respecto a la v1: ver la lista al principio de herramientas/construir_acciones_v2.py y la sección 'Acciones' de DISENO-V2.md.
#
# Ningún toque queda mudo: si algo falla, avisa con una notificación de macOS. Cuando el error es de permisos
# (-1743 Automatización; -1719 o 1002 Accesibilidad) dice en palabras simples qué permiso falta y dónde se da.
# El texto del aviso viaja como argumento de osascript, nunca pegado dentro del guion.
#
# Donde se puede, usa programas que no piden permisos: open -a, pmset, networksetup, pgrep, kill, osascript con
# "set volume" (no manda eventos a otra app). Lo que manda teclas (System Events) necesita Accesibilidad para MTMR.
#
# Para probar sin tocar nada:  TB_SIMULAR=1 sh acciones.sh <acción>      (imprime lo que haría; solo corren las lecturas)
#                              TB_SIMULAR=1 TB_FALLA='texto' sh acciones.sh <acción>   (simula que falló con ese texto)
#   Solo en la v2:             TB_SPOTIFY=cerrado (Spotify no está abierto), TB_POS y TB_DUR (posición y duración para musica-saltar),
#                              TB_FRENTE, TB_TTY, TB_TTY_AL_TECLEAR, TB_TTY_ANTES_DE_RETURN, TB_FALLA_TECLAS y CLAUDE_ESTADO_DIR
#                              (claude-clear y claude-cierre: ver abajo)

set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
umask 077

casa=__CASA__
aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
v1=$(cd "$aqui/.." && pwd) || exit 1   # la carpeta de la v1: brillo.py y forzar.sh son los originales (con candado)
py="/usr/bin/python3 -I -S -X pycache_prefix=$casa/Library/Caches/com.apple.python"
dir_estado="/tmp/touchbar-$(id -u)"
accion=${1:-}
salida=

simulando() { [ "${TB_SIMULAR:-}" = 1 ]; }

avisar() {   # $1 = texto de la notificación
  if simulando; then printf 'AVISO: %s\n' "$1"; return 0; fi
  /usr/bin/osascript -e 'on run a' -e 'display notification (item 1 of a) with title "Touch Bar"' -e 'end run' "$1" >/dev/null 2>&1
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
      avisar "Volumen de Spotify: $salida %"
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

# ---------------------------------------------------------------- botones de Claude (panel Claudes)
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
frente_bundle() {   # imprime el bundle id de la app al frente
  if simulando; then printf '%s' "${TB_FRENTE-com.apple.Terminal}"; return 0; fi
  _f=$(/usr/bin/lsappinfo front 2>/dev/null) || return 1
  /usr/bin/lsappinfo info -only bundleid "$_f" 2>/dev/null | /usr/bin/sed -n 's/^"CFBundleIdentifier"="\(.*\)"$/\1/p'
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

claude_teclear() {   # $1 = texto que se escribe; $2 = si | no  (si: se niega cuando la sesión está trabajando)
  _texto=$1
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
  if [ "$2" = si ] && [ "$_estado" = trabajando ]; then
    avisar 'Claude está trabajando: /clear borraría la sesión a media tarea.'
    return 1
  fi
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

case $accion in
  # ------------------------------------------------------------ barra principal
  ir)
    # Si hay otra sesión que te necesita, `ir` te lleva ahí sin imprimir un error. Si no hay, imprime 'Ningún otro Claude
    # te necesita ahorita.': eso también se muestra como aviso (antes no se veía nada).
    if simulando; then
      if [ -n "${TB_FALLA:-}" ]; then avisar "$(traducir "$TB_FALLA")"; else avisar 'Ningún otro Claude te necesita ahorita.'; fi
      exit 0
    fi
    o=$(/usr/local/bin/ir 2>&1); rc=$?
    if [ "$rc" -ne 0 ]; then
      avisar "$(traducir "$o")"
    else
      case $o in *'Ningún otro Claude'*) avisar 'Ningún otro Claude te necesita ahorita.' ;; esac
    fi
    ;;
  liberar) correr $py "$casa/touchbar/scripts/ram.py" liberar ;;
  ir-lugar)
    # El toque de un lugar del panel Claudes: salta a la pestaña de Terminal de esa sesión (claude-barra.py ir N).
    case ${2:-} in ''|*[!0-9]*) avisar 'Lugar de sesión no válido.'; exit 2 ;; esac
    correr $py "$casa/touchbar/scripts/claude-barra.py" ir "$2" ;;
  forzar)  exec /bin/sh "$v1/forzar.sh" ;;
  # ------------------------------------------------------------ música
  musica)
    # El botón verde: pausa o reanuda; si Spotify está cerrado, lo abre.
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
  claude-clear)      claude_teclear '/clear' si ;;
  claude-cierre)     claude_teclear 'kit de cierre' no ;;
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
      *) avisar "No pude leer el estado del Wi-Fi: $(recortar "$estado" 160)"; exit 1 ;;
    esac
    if [ "$nuevo" = off ]; then
      # apagarlo corta Internet (también a las sesiones de Claude que estén trabajando): pide confirmar; encenderlo, no
      if simulando; then echo 'simulado: diálogo "¿Apagar el Wi-Fi?" y, si aceptas, networksetup -setairportpower en0 off'; exit 0; fi
      r=$(/usr/bin/osascript -e 'on run a' -e 'activate' \
          -e 'display dialog (item 1 of a) buttons {"Cancelar", "Apagar"} default button "Cancelar" cancel button "Cancelar" with icon caution' \
          -e 'end run' '¿Apagar el Wi-Fi? Se corta Internet y las sesiones de Claude que estén trabajando se detienen.' 2>&1); rc=$?
      case $r in
        *'button returned:Apagar'*) ;;
        *-128*) exit 0 ;;
        *) [ "$rc" -eq 0 ] || avisar "$(traducir "$r")"; exit 0 ;;
      esac
    fi
    if correr /usr/sbin/networksetup -setairportpower en0 "$nuevo"; then
      if [ "$nuevo" = on ]; then avisar 'Wi-Fi encendido.'; else avisar 'Wi-Fi apagado.'; fi
    fi ;;
  despierto)
    if p=$(despierto_pid); then
      if simulando; then printf 'simulado: kill %s (apaga "No te duermas")\n' "$p"; exit 0; fi
      kill "$p" 2>/dev/null
      /bin/rm -f "$dir_estado/despierto.pid"
      avisar '"No te duermas" apagado: el Mac vuelve a dormirse solo.'
    else
      preparar_estado || { avisar "No pude preparar $dir_estado."; exit 1; }
      if simulando; then echo 'simulado: caffeinate -i -s en segundo plano, con su pid en el archivo de estado'; exit 0; fi
      /usr/bin/nohup /usr/bin/caffeinate -i -s >/dev/null 2>&1 &
      p=$!
      /bin/sleep 0.3
      if kill -0 "$p" 2>/dev/null; then
        echo "$p" > "$dir_estado/despierto.pid"
        avisar '"No te duermas" encendido: el Mac no se dormirá hasta que lo apagues (la pantalla sí puede apagarse).'
      else
        avisar 'No pude encender "No te duermas": caffeinate se cerró al arrancar.'
      fi
    fi ;;
  dormir)
    if simulando; then echo 'simulado: diálogo "¿Dormir el Mac ahora?" y, si aceptas, pmset sleepnow'; exit 0; fi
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
    if ! lista=$(/bin/ls -t "$d" 2>&1); then avisar "$(traducir "$lista")"; exit 1; fi
    f=$(primera_captura "$lista")
    if [ -n "$f" ]; then correr /usr/bin/open "$d/$f"; else avisar "No encontré capturas en $d."; fi ;;
  medidor-color) correr /usr/bin/open -a 'Digital Color Meter' ;;
  # ------------------------------------------------------------ lo que leen los botones con luz (solo lecturas)
  estado)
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
    exit 2 ;;
esac
