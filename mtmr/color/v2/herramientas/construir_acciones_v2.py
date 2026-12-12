#!/usr/bin/python3
"""Arma acciones.sh de la v2 a partir de acciones.sh de la v1 (la instalada, con candado, no se toca): cambios puntuales, cada uno comprobado.

Uso: /usr/bin/python3 -I -S construir_acciones_v2.py <acciones.sh de la v1> <acciones.sh de la v2 (salida)>

Cambios respecto a la v1 (todo lo demás queda igual, línea por línea):
  1. el encabezado dice que es la copia de la v2 y la ruta que llaman los botones;
  2. `v1` = la carpeta de la v1: brillo.py y forzar.sh siguen siendo los originales (con candado), no se copian;
  3. spotify_abierto() es determinista al simular (TB_SPOTIFY=cerrado) y la simulación no depende de si Spotify está abierto de verdad;
  4. música: tras ⏯, ⏮, ⏭ y 'abrir' se deja una marca para que el botón de progreso le pregunte a Spotify enseguida;
  5. acciones nuevas: musica-saltar <segundos>, claude-clear y claude-cierre.
"""
import sys

v1_ruta, v2_ruta = sys.argv[1], sys.argv[2]
t = open(v1_ruta, encoding="utf-8").read()


def una_vez(viejo, nuevo):
    global t
    assert t.count(viejo) == 1, "se esperaba exactamente una vez: %r (hay %d)" % (viejo[:60], t.count(viejo))
    t = t.replace(viejo, nuevo)


# 1. encabezado
una_vez("""# Acciones de la Touch Bar a color (MTMR 0.27). Cada botón de items-color.json llama:
#     /bin/sh __CASA__/touchbar/mtmr/color/acciones.sh <acción> [argumento]
""", """# Acciones de la Touch Bar v2 (MTMR 0.27): la copia de la v2 de acciones.sh de la v1 (la instalada tiene candado y no se toca), con las
# acciones nuevas. Cada botón de items-v2.json llama:
#     /bin/sh __CASA__/touchbar/mtmr/color/v2/acciones.sh <acción> [argumento]
# Qué cambia respecto a la v1: ver la lista al principio de herramientas/construir_acciones_v2.py y la sección 'Acciones' de DISENO-V2.md.
""")
una_vez("""# Para probar sin tocar nada:  TB_SIMULAR=1 sh acciones.sh <acción>      (imprime lo que haría; solo corren las lecturas)
#                              TB_SIMULAR=1 TB_FALLA='texto' sh acciones.sh <acción>   (simula que falló con ese texto)
""", """# Para probar sin tocar nada:  TB_SIMULAR=1 sh acciones.sh <acción>      (imprime lo que haría; solo corren las lecturas)
#                              TB_SIMULAR=1 TB_FALLA='texto' sh acciones.sh <acción>   (simula que falló con ese texto)
#   Solo en la v2:             TB_SPOTIFY=cerrado (Spotify no está abierto), TB_POS y TB_DUR (posición y duración para musica-saltar),
#                              TB_FRENTE, TB_TTY, TB_TTY_AL_TECLEAR, TB_TTY_ANTES_DE_RETURN, TB_FALLA_TECLAS y CLAUDE_ESTADO_DIR
#                              (claude-clear y claude-cierre: ver abajo)
""")
# 2. carpeta de la v1
una_vez("""aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
""", """aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
v1=$(cd "$aqui/.." && pwd) || exit 1   # la carpeta de la v1: brillo.py y forzar.sh son los originales (con candado)
""")
una_vez('correr $py "$aqui/brillo.py" mas', 'correr $py "$v1/brillo.py" mas')
una_vez('correr $py "$aqui/brillo.py" menos', 'correr $py "$v1/brillo.py" menos')
una_vez('exec /bin/sh "$aqui/forzar.sh"', 'exec /bin/sh "$v1/forzar.sh"')
# 3. simulación determinista
una_vez("""spotify_abierto() { /usr/bin/pgrep -x Spotify >/dev/null 2>&1; }""",
        """spotify_abierto() {
  if simulando; then [ "${TB_SPOTIFY:-abierto}" = abierto ]; else /usr/bin/pgrep -x Spotify >/dev/null 2>&1; fi
}""")

NUEVAS_FUNCIONES = r'''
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
'''

# 4-5. las funciones nuevas van justo antes del `case`; las acciones, antes de la acción desconocida
una_vez("\ncase $accion in\n", NUEVAS_FUNCIONES + "\ncase $accion in\n")
una_vez("""  musica)
    # El botón verde: pausa o reanuda; si Spotify está cerrado, lo abre.
    if spotify_abierto; then spotify playpause; else correr /usr/bin/open -a Spotify; fi ;;
  musica-anterior)   spotify 'previous track' ;;
  musica-siguiente)  spotify 'next track' ;;
""", """  musica)
    # El botón verde: pausa o reanuda; si Spotify está cerrado, lo abre.
    if spotify_abierto; then spotify playpause; else correr /usr/bin/open -a Spotify; fi
    marcar_musica ;;
  musica-anterior)   spotify 'previous track'; marcar_musica ;;
  musica-siguiente)  spotify 'next track'; marcar_musica ;;
  musica-saltar)     saltar "${2:-}" ;;
""")
una_vez("  musica-abrir)      correr /usr/bin/open -a Spotify ;;\n", "  musica-abrir)      correr /usr/bin/open -a Spotify; marcar_musica ;;\n")
una_vez("""  # ------------------------------------------------------------ Control: lo que no pide permisos
""", """  # ------------------------------------------------------------ Claude: botones del panel Claudes
  claude-clear)      claude_teclear '/clear' si ;;
  claude-cierre)     claude_teclear 'kit de cierre' no ;;
  # ------------------------------------------------------------ Control: lo que no pide permisos
""")

open(v2_ruta, "w", encoding="utf-8").write(t)
print("escribí", v2_ruta, len(t), "caracteres")
