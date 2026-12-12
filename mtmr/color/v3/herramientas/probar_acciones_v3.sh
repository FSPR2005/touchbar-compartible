#!/bin/sh
# Prueba acciones.sh de la v3 SIN tocar nada: todas las corridas llevan TB_SIMULAR=1 (imprimen lo que harían; solo corren lecturas) y las pruebas de registro
# usan TB_USO_DATOS apuntando a una carpeta de prueba, nunca a datos/. No manda eventos a Terminal, Chrome, Spotify ni System Events.
#
# Uso: sh probar_acciones_v3.sh            (lo que imprime es el registro; guárdalo con > ../registro/acciones-simulacion.txt)
# Qué prueba:
#   1. que cada acción que ya existía en la v2 hace lo mismo en la v3 (misma salida y mismo código, comparadas una contra otra);
#   2. cada ranura (1, 2 y 3) en los tres modos: Terminal, Chrome y otra app (y con la app desconocida);
#   3. el candado de 1.5 s de /clear y Cierre (con TB_MODO_EDAD, en el límite exacto, y con archivos de verdad); las negativas de /effort, /model y Opus 5.5;
#   3c. el botón 🎯 Goal (claude-goal): pega prompts/goal.md con ⌘V y lo manda con Return, con las mismas revisiones que Cierre; las negativas del archivo (no existe, vacío, pasa de 8 KB);
#   3d. el portapapeles del botón 🎯 Goal: guarda todo (imágenes incluidas), pone el texto, 'pega' y devuelve todo como estaba, también si algo falla, y un solo pegado a la vez; se corre
#      de verdad el guion de pegar.applescript, pero con un portapapeles de prueba con nombre (el general no se toca) y sin mandar ⌘V ni Return a ninguna app;
#   4. cada acción nueva en los tres modos: ir-chrome, ir-terminal, sitio-instagram, claude-effort, claude-model, claude-opus, frente, forzar sin exec;
#   5. el registro de toques: registrar.py recibe el botón resuelto, la app, ok o fallo y el permiso; se lee la base de prueba con sqlite3 -readonly y se corre
#      uso/revisar-uso.py con universo-v3.json; datos/uso.sqlite real queda con la misma huella antes y después;
#   6. las variantes de armar_v3.py (perfil de Chrome fijado, Gmail, doble toque, 'va', refresco de 2 s).
set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
if [ "${PROBAR_V3_INTERNO:-}" != 1 ]; then   # se vuelve a llamar a sí mismo para quitar de la salida la ruta de la carpeta temporal de la prueba
  salida_tmp=$(/usr/bin/mktemp "${TMPDIR:-/tmp}/salida-acciones-v3-XXXXXX") || exit 1
  PROBAR_V3_INTERNO=1 /bin/sh "$0" "$@" > "$salida_tmp" 2>&1; codigo=$?
  /usr/bin/sed 's|[^ ]*/acciones-v3-[A-Za-z0-9]*|<carpeta de prueba>|g; s|touchbar-prueba-acciones-[0-9]*|<portapapeles de prueba>|g' "$salida_tmp"
  rm -f "$salida_tmp"
  exit "$codigo"
fi
aqui=$(cd "$(dirname "$0")" && pwd) || exit 1
v3=$(cd "$aqui/.." && pwd) || exit 1
tb=$(cd "$v3/../../.." && pwd) || exit 1
acc="$v3/acciones.sh"
v2acc="$v3/../v2/acciones.sh"
py="/usr/bin/python3 -I -S -B"
T=$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/acciones-v3-XXXXXX") || exit 1
datos="$T/datos"; estado="$T/estado"; claude="$T/claude-estado"
pb_nombre="touchbar-prueba-acciones-$$"   # el portapapeles DE PRUEBA con nombre; el general nunca se toca
trap 'rm -rf "$T"; /usr/bin/osascript -l JavaScript "$aqui/portapapeles_prueba_v3.js" liberar "$pb_nombre" >/dev/null 2>&1' EXIT
mkdir -m 700 "$estado" "$claude" || exit 1
fallos=0

# ---------------------------------------------------------------- utilidades
sim() {   # corre acciones.sh en simulación con lo que traigan las variables de entorno del llamador; NUNCA sin TB_SIMULAR
  env TB_SIMULAR=1 "$@"
}

caso() {   # $1 = descripción, resto = el comando (con env). Imprime la salida y el código
  _d=$1; shift
  printf '\n[%s]\n' "$_d"
  _o=$("$@" 2>&1); _rc=$?
  printf '%s\n' "$_o" | /usr/bin/sed 's/^/    /'
  printf '    -> sale con %s\n' "$_rc"
  ULTIMA=$_o; ULTIMO_RC=$_rc
}

espera() {   # $1 = descripción, $2 = texto que tiene que aparecer en la salida del último caso, $3 = código esperado (opcional)
  if printf '%s' "$ULTIMA" | /usr/bin/grep -qF -- "$2" && [ "${3:-$ULTIMO_RC}" = "$ULTIMO_RC" ]; then
    printf '    OK    %s\n' "$1"
  else
    printf '    ERROR %s (faltó "%s" o el código no es %s)\n' "$1" "$2" "${3:-$ULTIMO_RC}"; fallos=$((fallos + 1))
  fi
}

no_espera() {   # $1 = descripción, $2 = texto que NO debe aparecer en la salida del último caso
  if printf '%s' "$ULTIMA" | /usr/bin/grep -qF -- "$2"; then
    printf '    ERROR %s (apareció "%s")\n' "$1" "$2"; fallos=$((fallos + 1))
  else
    printf '    OK    %s\n' "$1"
  fi
}

TERMINAL=com.apple.Terminal; CHROME=com.google.Chrome; OTRA=com.apple.finder

# estados falsos de sesiones de Claude (el pid es el de este script: vivo)
sesion() {   # $1 = número, $2 = tty, $3 = estado, $4 = pid
  printf '{"tty": "%s", "estado": "%s", "pid": %s, "ambito": "personal"}\n' "$2" "$3" "$4" > "$claude/00000000-0000-4000-8000-00000000000$1.json"
}
sesion 1 ttys003 listo $$
sesion 2 ttys002 trabajando $$
sesion 3 ttys004 te-necesita $$
sesion 4 ttys005 listo 2000000   # proceso que no existe

echo "Pruebas de acciones.sh de la v3 en simulación (TB_SIMULAR=1)"
echo "acciones.sh: $(/usr/bin/shasum -a 256 "$acc" | /usr/bin/cut -c1-64)"
/bin/sh -n "$acc" && echo "sh -n: sintaxis correcta" || { echo "sh -n: ERROR"; fallos=$((fallos + 1)); }
huella_datos_antes=$(/usr/bin/shasum -a 256 "$tb/datos/uso.sqlite" 2>/dev/null | /usr/bin/cut -c1-64)
echo "datos/uso.sqlite real antes de las pruebas: ${huella_datos_antes:-no existe}"

# ================================================================ 1. lo que ya existía en la v2
echo
echo "================ 1. cada acción de la v2 hace lo mismo en la v3 (misma salida, mismo código)"
comparar() {   # $1 = nombre, $2 = acción y argumento de la v2, $3 = lo mismo con el lugar de la v3 al final; resto: variables de entorno
  _n=$1; _a2=$2; _a3=$3; shift 3
  _s2=$(env TB_SIMULAR=1 "$@" /bin/sh "$v2acc" $_a2 2>&1); _r2=$?
  _s3=$(env TB_SIMULAR=1 "$@" /bin/sh "$acc" $_a3 2>&1); _r3=$?
  # lo único que cambia a propósito: ir-lugar llama a la copia de la v3 de claude-barra.py y liberar a la de ram.py, no a las de scripts/ (se compara con la ruta del original)
  _s3=$(printf '%s\n' "$_s3" | /usr/bin/grep -v '^simulado: registrar.py' | /usr/bin/sed 's|/mtmr/color/v3/claude-barra.py|/scripts/claude-barra.py|g; s|/mtmr/color/v3/ram.py|/scripts/ram.py|g'); _s2=$(printf '%s\n' "$_s2")
  if [ "$_s2" = "$_s3" ] && [ "$_r2" = "$_r3" ]; then
    printf '    igual    %-34s (código %s, %s líneas)\n' "$_n" "$_r3" "$(printf '%s\n' "$_s3" | /usr/bin/wc -l | /usr/bin/tr -d ' ')"
  else
    printf '    DISTINTO %-34s v2: código %s | v3: código %s\n' "$_n" "$_r2" "$_r3"
    printf '%s\n' "$_s2" | /usr/bin/sed 's/^/        v2: /'; printf '%s\n' "$_s3" | /usr/bin/sed 's/^/        v3: /'
    fallos=$((fallos + 1))
  fi
}
E="CLAUDE_ESTADO_DIR=$claude"
comparar "ir" "ir" "ir barra" $E
comparar "ir con fallo (TB_FALLA)" "ir" "ir barra" $E "TB_FALLA=algo (-1743)"
comparar "liberar" "liberar" "liberar barra" $E
comparar "ir-lugar 1" "ir-lugar 1" "ir-lugar 1 claudes" $E
comparar "ir-lugar no válido" "ir-lugar x" "ir-lugar x claudes" $E
comparar "musica" "musica" "musica barra" $E
comparar "musica con Spotify cerrado" "musica" "musica barra" $E TB_SPOTIFY=cerrado
comparar "musica-anterior" "musica-anterior" "musica-anterior barra" $E
comparar "musica-siguiente" "musica-siguiente" "musica-siguiente barra" $E
comparar "musica-saltar -10" "musica-saltar -10" "musica-saltar -10 barra" $E
comparar "musica-saltar 30 (TB_POS=200 TB_DUR=215)" "musica-saltar 30" "musica-saltar 30 musica" $E TB_POS=200 TB_DUR=215
comparar "musica-saltar no válido" "musica-saltar abc" "musica-saltar abc musica" $E
comparar "musica-saltar con Spotify cerrado" "musica-saltar -10" "musica-saltar -10 musica" $E TB_SPOTIFY=cerrado
comparar "musica-aleatorio" "musica-aleatorio" "musica-aleatorio musica" $E
comparar "musica-repetir" "musica-repetir" "musica-repetir musica" $E
comparar "musica-vol-menos" "musica-vol-menos" "musica-vol-menos musica" $E
comparar "musica-vol-mas" "musica-vol-mas" "musica-vol-mas musica" $E
comparar "musica-abrir" "musica-abrir" "musica-abrir musica" $E
comparar "claude-clear (sesión lista)" "claude-clear" "claude-clear claudes" $E TB_TTY=/dev/ttys003
comparar "claude-clear (sesión trabajando)" "claude-clear" "claude-clear claudes" $E TB_TTY=/dev/ttys002
comparar "claude-clear (te necesita)" "claude-clear" "claude-clear claudes" $E TB_TTY=/dev/ttys004
comparar "claude-clear (proceso muerto)" "claude-clear" "claude-clear claudes" $E TB_TTY=/dev/ttys005
comparar "claude-clear (Chrome al frente)" "claude-clear" "claude-clear claudes" $E TB_FRENTE=$CHROME
comparar "claude-clear (app desconocida)" "claude-clear" "claude-clear claudes" $E "TB_FRENTE="
comparar "claude-cierre (sesión trabajando)" "claude-cierre" "claude-cierre claudes" $E TB_TTY=/dev/ttys002
comparar "claude-cierre (sesión lista)" "claude-cierre" "claude-cierre claudes" $E TB_TTY=/dev/ttys003
comparar "claude-cierre (falla al teclear)" "claude-cierre" "claude-cierre claudes" $E TB_TTY=/dev/ttys003 "TB_FALLA_TECLAS=Not authorized (-1743)"
comparar "claude-cierre (cambia de pestaña)" "claude-cierre" "claude-cierre claudes" $E TB_TTY=/dev/ttys003 TB_TTY_AL_TECLEAR=/dev/ttys004
comparar "brillo-mas" "brillo-mas" "brillo-mas control" $E
comparar "brillo-menos" "brillo-menos" "brillo-menos control" $E
comparar "volumen-mas" "volumen-mas" "volumen-mas control" $E
comparar "volumen-menos" "volumen-menos" "volumen-menos control" $E
comparar "silencio" "silencio" "silencio control" $E
comparar "silencio con fallo de permiso" "silencio" "silencio control" $E "TB_FALLA=No se permite (-1743)"
comparar "pantalla" "pantalla" "pantalla mas" $E
comparar "mission-control" "mission-control" "mission-control mas" $E
comparar "launchpad" "launchpad" "launchpad mas" $E
comparar "protector" "protector" "protector mas" $E
comparar "wifi" "wifi" "wifi control" $E
comparar "despierto" "despierto" "despierto control" $E
comparar "dormir" "dormir" "dormir mas" $E
comparar "modo-oscuro" "modo-oscuro" "modo-oscuro control" $E
comparar "bloquear" "bloquear" "bloquear control" $E
comparar "escritorio" "escritorio" "escritorio mas" $E
comparar "emoji" "emoji" "emoji mas" $E
comparar "cap-area" "cap-area" "cap-area capturas" $E
comparar "cap-area-portapapeles" "cap-area-portapapeles" "cap-area-portapapeles capturas" $E
comparar "cap-ventana" "cap-ventana" "cap-ventana capturas" $E
comparar "cap-ventana-portapapeles" "cap-ventana-portapapeles" "cap-ventana-portapapeles capturas" $E
comparar "cap-pantalla" "cap-pantalla" "cap-pantalla capturas" $E
comparar "cap-pantalla-portapapeles" "cap-pantalla-portapapeles" "cap-pantalla-portapapeles capturas" $E
comparar "cap-grabar" "cap-grabar" "cap-grabar capturas" $E
comparar "cap-touchbar" "cap-touchbar" "cap-touchbar capturas" $E
comparar "cap-carpeta" "cap-carpeta" "cap-carpeta capturas" $E
comparar "medidor-color" "medidor-color" "medidor-color capturas" $E
comparar "estado wifi" "estado wifi" "estado wifi" $E
comparar "estado despierto" "estado despierto" "estado despierto" $E
comparar "estado oscuro" "estado oscuro" "estado oscuro" $E
comparar "estado desconocido" "estado otra" "estado otra" $E
comparar "acción desconocida" "no-existe" "no-existe barra" $E
# forzar: compara sin imprimir los nombres de las apps abiertas
f2=$(env TB_SIMULAR=1 /bin/sh "$v2acc" forzar 2>&1); r2=$?
f3=$(env TB_SIMULAR=1 /bin/sh "$acc" forzar mas 2>&1 | /usr/bin/grep -v '^simulado: registrar.py'); r3=$?
if [ "$f2" = "$f3" ]; then printf '    igual    %-34s (la lista de apps abiertas es la misma; %s líneas, no se imprimen sus nombres)\n' "forzar (sin exec en la v3)" "$(printf '%s\n' "$f3" | /usr/bin/wc -l | /usr/bin/tr -d ' ')"
else printf '    DISTINTO forzar\n'; fallos=$((fallos + 1)); fi

# ================================================================ 2. las ranuras en los tres modos
echo
echo "================ 2. ranuras: lo que hace cada una según la app al frente (TB_FRENTE = bundle id; sesión de Claude lista en ttys003)"
A="env TB_SIMULAR=1 TB_DIR_ESTADO=$estado CLAUDE_ESTADO_DIR=$claude TB_TTY=/dev/ttys003"
for r in 1 2 3; do
  for m in "$TERMINAL|Terminal" "$CHROME|Chrome" "$OTRA|otra app (Finder)"; do
    bundle=${m%%|*}; nombre=${m#*|}
    caso "ranura $r con $nombre al frente" $A TB_FRENTE=$bundle /bin/sh "$acc" ranura $r barra
  done
done
caso "ranura 1 con la app desconocida (lsappinfo no contesta)" $A "TB_FRENTE=" /bin/sh "$acc" ranura 1 barra
espera "sin app conocida cuenta como 'otra' y captura al portapapeles" "modo otra): cap-area-portapapeles"
caso "ranura 4 (no existe)" $A /bin/sh "$acc" ranura 4 barra
espera "avisa y sale con 2" "Ranura desconocida" 2
caso "ir-lugar 2 (lugar del panel Claudes): llama a la copia de la v3 de claude-barra.py, no al original de scripts/" $A /bin/sh "$acc" ir-lugar 2 claudes
espera "usa la copia de la v3" "/mtmr/color/v3/claude-barra.py] [ir] [2]" 0
no_espera "no usa el original" "/touchbar/scripts/claude-barra.py"
caso "liberar (el botón de la RAM): llama a la copia de la v3 de ram.py, no al original de scripts/" $A /bin/sh "$acc" liberar barra
espera "usa la copia de la v3" "/mtmr/color/v3/ram.py] [liberar]" 0
no_espera "no usa el original" "/touchbar/scripts/ram.py"

# ================================================================ 3. candado de 1.5 s y negativas
echo
echo "================ 3. candado de 1.5 s de /clear y Cierre (TB_MODO = lo que diría el archivo de modo; TB_MODO_EDAD = hace cuántos segundos lo dice)"
for edad in 0 0.5 1.4 1.49 1.5 1.51 3 99; do
  for r in 1 2; do
    caso "ranura $r en Terminal; modo 'terminal' desde hace $edad s" $A TB_FRENTE=$TERMINAL TB_MODO=terminal TB_MODO_EDAD=$edad /bin/sh "$acc" ranura $r barra
    if awk "BEGIN { exit !($edad >= 1.5) }"; then espera "pasa el candado y escribe" "simulado: escribiría" 0; else espera "el candado lo detiene" "Acabas de cambiar de app: vuelve a tocar." 1; no_espera "no escribe nada" "simulado: escribiría"; fi
  done
done
for modo in chrome otra ""; do
  caso "ranura 1 en Terminal con el archivo de modo diciendo '${modo}' desde hace 99 s" $A TB_FRENTE=$TERMINAL TB_MODO="$modo" TB_MODO_EDAD=99 /bin/sh "$acc" ranura 1 barra
  espera "el candado lo detiene (la etiqueta que se veía era de otra app)" "vuelve a tocar" 1
done
caso "ranura 1 en Chrome: el candado no estorba lo que no escribe (captura al portapapeles)" $A TB_FRENTE=$CHROME TB_MODO=chrome TB_MODO_EDAD=0 /bin/sh "$acc" ranura 1 barra
espera "captura sin esperar" "simulado: [/usr/bin/osascript]" 0
caso "ranura 3 en Terminal: ir a Chrome no escribe, tampoco lleva candado" $A TB_FRENTE=$TERMINAL TB_MODO_EDAD=0 /bin/sh "$acc" ranura 3 barra
espera "ir-chrome sin candado" "ir-chrome" 0
echo
echo "---- las revisiones de la v2 siguen detrás del candado (ranura en Terminal, modo ya viejo)"
for tty in ttys002 ttys004 ttys005 ttys009; do
  for r in 1 2; do
    caso "ranura $r en $tty" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/$tty TB_MODO=terminal TB_MODO_EDAD=99 /bin/sh "$acc" ranura $r barra
  done
done
echo
echo "---- el candado con archivos de verdad (las funciones edad_de y candado_modo de acciones.sh, sacadas tal cual y corridas con un archivo de modo de prueba)"
SUB=$( (
  dir_estado="$T/estado-real"; candado_s=1.5
  mkdir -m 700 "$dir_estado"
  eval "$(/usr/bin/sed -n '/^simulando() /p' "$acc")"
  eval "$(/usr/bin/sed -n '/^edad_de() {/,/^}/p' "$acc")"
  eval "$(/usr/bin/sed -n '/^candado_modo() {/,/^}/p' "$acc")"
  poner_edad() { $py -c "import os, sys, time; t = time.time() - float(sys.argv[2]); os.utime(sys.argv[1], (t, t))" "$dir_estado/modo" "$1"; }
  for edad in 0.2 1.0 1.3 1.8 3 30; do
    printf terminal > "$dir_estado/modo"; poner_edad "$edad"
    if candado_modo; then r="permite"; else r="bloquea"; fi
    printf '    modo "terminal" escrito hace %-4s s (medido %s s): %s\n' "$edad" "$(edad_de "$dir_estado/modo")" "$r"
  done
  printf chrome > "$dir_estado/modo"; poner_edad 30
  if candado_modo; then echo "    modo 'chrome' desde hace 30 s: permite  ERROR"; else echo "    modo 'chrome' desde hace 30 s: bloquea"; fi
  rm -f "$dir_estado/modo"
  if candado_modo; then echo "    sin archivo de modo: permite  ERROR"; else echo "    sin archivo de modo: bloquea"; fi
) )
printf '%s\n' "$SUB"
fallos=$((fallos + $(printf '%s\n' "$SUB" | /usr/bin/grep -c 'ERROR')))

echo
echo "================ 3b. /effort, /model y Opus 5.5: lo mismo que /clear (solo en una sesión de Claude) y se niegan si trabaja"
for a in claude-effort claude-model claude-opus; do
  caso "$a con sesión lista en Terminal" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 /bin/sh "$acc" $a claudes
  caso "$a con sesión trabajando (SUPUESTO 7: se niega)" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys002 /bin/sh "$acc" $a claudes
  espera "se niega" "Claude está trabajando" 1
  caso "$a con sesión que te necesita" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys004 /bin/sh "$acc" $a claudes
  espera "se niega" "respóndele primero" 1
  caso "$a en Chrome" $A TB_FRENTE=$CHROME /bin/sh "$acc" $a claudes
  espera "no escribe fuera de Terminal" "Abre la pestaña de Claude primero." 1
  caso "$a en otra app" $A TB_FRENTE=$OTRA /bin/sh "$acc" $a claudes
  espera "no escribe fuera de Terminal" "Abre la pestaña de Claude primero." 1
done
caso "claude-opus: el texto exacto que escribiría" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 /bin/sh "$acc" claude-opus claudes
espera "escribe el ID completo y no el alias" "\"/model claude-opus-5-5\""
caso "claude-model: el texto exacto" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 /bin/sh "$acc" claude-model claudes
espera "escribe /model" "\"/model\""
caso "claude-effort: el texto exacto" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 /bin/sh "$acc" claude-effort claudes
espera "escribe /effort" "\"/effort\""

# ================================================================ 3c. 🎯 Goal: el prompt guardado, pegado con ⌘V
echo
echo "================ 3c. 🎯 Goal: pega prompts/goal.md con ⌘V y lo manda con Return, con las mismas revisiones que Cierre; no teclea el texto"
goal=$v3/prompts/goal.md
goal_bytes=$(printf '%s' "$(/bin/cat "$goal")" | /usr/bin/wc -c | /usr/bin/tr -d ' ')
goal_lineas=$(printf '%s\n' "$(/bin/cat "$goal")" | /usr/bin/wc -l | /usr/bin/tr -d ' ')
goal_sha=$(printf '%s' "$(/bin/cat "$goal")" | /usr/bin/shasum -a 256 | /usr/bin/cut -c1-64)
echo "prompts/goal.md: $goal_bytes bytes (sin el salto de línea del final), $goal_lineas líneas, sha256 $goal_sha"
caso "claude-goal con sesión lista en Terminal (sin portapapeles de prueba: solo dice lo que haría y no toca ninguno)" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 /bin/sh "$acc" claude-goal claudes
espera "el texto es el de goal.md entero: sus bytes, sus líneas y su huella" "pondría el texto ($goal_bytes bytes, $goal_lineas líneas, sha256 $goal_sha)" 0
espera "guarda todo el portapapeles" "guardaría todo el portapapeles"
espera "pega con ⌘V, espera 0.5 s y manda Return" "pegaría con ⌘V en la pestaña ttys003 de Terminal (la sesión está listo), esperaría 0.5 s, mandaría Return"
espera "devuelve el portapapeles tal como estaba" "devolvería el portapapeles tal como estaba"
no_espera "no teclea el texto" "escribiría"
caso "claude-goal con la sesión trabajando (como Cierre: el texto queda en la cola de Claude)" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys002 /bin/sh "$acc" claude-goal claudes
espera "también pega" "(la sesión está trabajando)" 0
caso "claude-goal con una sesión que te necesita" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys004 /bin/sh "$acc" claude-goal claudes
espera "se niega: un Return contestaría su pregunta" "respóndele primero" 1
no_espera "no pega nada" "pegaría"
caso "claude-goal en una pestaña que no es una sesión de Claude" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys009 /bin/sh "$acc" claude-goal claudes
espera "se niega" "no es una sesión de Claude" 1
caso "claude-goal con el proceso de la sesión muerto" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys005 /bin/sh "$acc" claude-goal claudes
espera "se niega" "no es una sesión de Claude" 1
caso "claude-goal con Chrome al frente" $A TB_FRENTE=$CHROME /bin/sh "$acc" claude-goal claudes
espera "no pega fuera de Terminal" "Abre la pestaña de Claude primero." 1
caso "claude-goal con otra app al frente" $A TB_FRENTE=$OTRA /bin/sh "$acc" claude-goal claudes
espera "no pega fuera de Terminal" "Abre la pestaña de Claude primero." 1
caso "claude-goal cuando falla la lectura de la pestaña (permiso de Automatización)" $A TB_FRENTE=$TERMINAL "TB_FALLA=Not authorized to send Apple events to Terminal. (-1743)" /bin/sh "$acc" claude-goal claudes
espera "dice qué permiso falta" "Falta el permiso de Automatización para MTMR" 1
caso "claude-goal cuando falla al pegar (permiso de Accesibilidad)" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 "TB_FALLA_TECLAS=osascript is not allowed to send keystrokes. (1002)" /bin/sh "$acc" claude-goal claudes
espera "dice qué permiso falta" "Falta el permiso de Accesibilidad para MTMR" 1
no_espera "no pega" "pegaría"
caso "claude-goal con cambio de pestaña justo antes de pegar" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 TB_TTY_AL_TECLEAR=/dev/ttys004 /bin/sh "$acc" claude-goal claudes
espera "no pega" "Cambiaste de pestaña: no pegué nada." 1
caso "claude-goal con cambio de pestaña después de pegar, antes del Return" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 TB_TTY_ANTES_DE_RETURN=/dev/ttys004 /bin/sh "$acc" claude-goal claudes
espera "no manda el Return" "no mandé el Return" 1
caso "claude-goal cuando, entre el pegado y el Return, la sesión te pidió algo (TB_ESTADO_ANTES_DE_RETURN=te-necesita)" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 TB_ESTADO_ANTES_DE_RETURN=te-necesita /bin/sh "$acc" claude-goal claudes
espera "no manda el Return: contestaría su pregunta" "Claude te pidió algo mientras pegaba: no mandé el Return" 1
caso "claude-goal cuando, entre el pegado y el Return, la pestaña dejó de ser una sesión de Claude (TB_ESTADO_ANTES_DE_RETURN=ninguna)" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 TB_ESTADO_ANTES_DE_RETURN=ninguna /bin/sh "$acc" claude-goal claudes
espera "no manda el Return" "dejó de ser una sesión de Claude mientras pegaba: no mandé el Return" 1
echo
echo "---- el archivo del prompt (TB_GOAL_ARCHIVO = otro archivo, solo en simulación)"
G1="$T/goal-prueba.md"
caso "el archivo no existe" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 TB_GOAL_ARCHIVO="$T/no-existe.md" /bin/sh "$acc" claude-goal claudes
espera "se niega con aviso" "Falta el prompt del botón Goal (prompts/goal.md): no pegué nada." 1
no_espera "no pega" "pegaría"
: > "$G1"
caso "el archivo está vacío" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 TB_GOAL_ARCHIVO="$G1" /bin/sh "$acc" claude-goal claudes
espera "se niega con aviso" "está vacío: no pegué nada." 1
printf '  \n\t\n\n' > "$G1"
caso "el archivo solo tiene espacios y saltos de línea" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 TB_GOAL_ARCHIVO="$G1" /bin/sh "$acc" claude-goal claudes
espera "cuenta como vacío" "está vacío: no pegué nada." 1
printf 'x' > "$G1"; /bin/chmod 000 "$G1"
caso "el archivo no se puede leer" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 TB_GOAL_ARCHIVO="$G1" /bin/sh "$acc" claude-goal claudes
espera "se niega con aviso" "Falta el prompt del botón Goal" 1
/bin/chmod 600 "$G1"
$py -c "import sys; open(sys.argv[1], 'wb').write(b'a' * 8193)" "$G1"
caso "el archivo mide 8,193 bytes (pasa de 8 KB)" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 TB_GOAL_ARCHIVO="$G1" /bin/sh "$acc" claude-goal claudes
espera "se niega con aviso y dice cuánto mide" "pasa de 8 KB (8,192 bytes; tiene 8193): acórtalo. No pegué nada." 1
no_espera "no pega" "pegaría"
$py -c "import sys; open(sys.argv[1], 'wb').write(b'a' * 8191 + b'\n')" "$G1"
caso "el archivo mide 8,192 bytes justos (con el salto de línea del final)" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 TB_GOAL_ARCHIVO="$G1" /bin/sh "$acc" claude-goal claudes
espera "pasa: el límite es de más de 8,192" "pondría el texto (8191 bytes, 1 líneas" 0
$py -c "import sys; open(sys.argv[1], 'wb').write('línea uno\n\n  línea \"dos\" ñ\n\ntres'.encode('utf-8'))" "$G1"
caso "un texto de varias líneas, con acentos, comillas y líneas en blanco" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 TB_GOAL_ARCHIVO="$G1" /bin/sh "$acc" claude-goal claudes
espera "lo acepta tal cual (la huella es la del archivo)" "sha256 $(/usr/bin/shasum -a 256 "$G1" | /usr/bin/cut -c1-64))" 0
rm -f "$G1"
echo
echo "---- el aviso de cada resultado de pegar.applescript que no es 'ok' (aviso_pegado de acciones.sh, sacada tal cual; los resultados que solo salen con teclas de verdad no se pueden provocar aquí)"
SUB=$( (
  accion=claude-goal
  eval "$(/usr/bin/sed -n '/^recortar() {/,/^}/p' "$acc")"
  eval "$(/usr/bin/sed -n '/^traducir() {/,/^}/p' "$acc")"
  eval "$(/usr/bin/sed -n '/^aviso_pegado() {/,/^}/p' "$acc")"
  for c in no-guarde no-terminal otra-pestana otra-pestana-despues no-terminal-despues te-necesita-despues sin-sesion-despues portapapeles-distinto; do
    m=$(aviso_pegado "$c")
    if printf '%s' "$m" | /usr/bin/grep -qE 'no pegué nada|no mandé el Return'; then printf '    OK    %-22s %s\n' "$c" "$m"; else printf '    ERROR %-22s sin aviso útil: "%s"\n' "$c" "$m"; fi
  done
  m=$(aviso_pegado 'algo (-1743)')
  if printf '%s' "$m" | /usr/bin/grep -q 'Automatización'; then printf '    OK    %-22s %s\n' 'un error de permiso' "$m"; else printf '    ERROR un error de permiso sin traducir: "%s"\n' "$m"; fi
) )
printf '%s\n' "$SUB"
fallos=$((fallos + $(printf '%s\n' "$SUB" | /usr/bin/grep -c 'ERROR')))
echo
echo "---- no teclea el texto: lo único que manda pegar.applescript son ⌘V y Return (key code 36)"
teclas=$(/usr/bin/grep -v '^[[:space:]]*--' "$v3/pegar.applescript" | /usr/bin/grep -oE '(keystroke|key code) .*' | /usr/bin/sed 's/[[:space:]]*--.*$//' | /usr/bin/sort -u)
if [ "$teclas" = 'key code 36
keystroke "v" using command down' ]; then echo "    OK    las únicas teclas que manda son: keystroke \"v\" using command down y key code 36"; else echo "    ERROR manda otras teclas: $teclas"; fallos=$((fallos + 1)); fi
if /usr/bin/grep -E '^    claude-goal\)' "$acc" | /usr/bin/grep -q 'claude_pegar' && ! /usr/bin/grep -E '^    claude-goal\)' "$acc" | /usr/bin/grep -q 'claude_teclear'; then echo "    OK    claude-goal llama a claude_pegar y no a claude_teclear"; else echo "    ERROR claude-goal no llama a claude_pegar"; fallos=$((fallos + 1)); fi
if /usr/bin/osacompile -o "$T/pegar.scpt" "$v3/pegar.applescript" 2>"$T/osa-pegar.err"; then echo "    OK    pegar.applescript compila (osacompile, sin correrlo)"; else echo "    ERROR pegar.applescript no compila: $(cat "$T/osa-pegar.err")"; fallos=$((fallos + 1)); fi

# ================================================================ 3d. 🎯 Goal y el portapapeles, en un portapapeles de prueba con nombre
echo
echo "================ 3d. 🎯 Goal y el portapapeles: guarda TODO, pone el texto, 'pega' y lo devuelve todo como estaba (portapapeles de prueba con nombre; el general no se toca)"
JX() { /usr/bin/osascript -l JavaScript "$aqui/portapapeles_prueba_v3.js" "$@"; }
$py -c "import os, sys; open(sys.argv[1], 'wb').write(os.urandom(3000000))" "$T/grande.bin"
general_antes=$(JX cuenta-general)
G="env TB_SIMULAR=1 TB_DIR_ESTADO=$estado CLAUDE_ESTADO_DIR=$claude TB_TTY=/dev/ttys003 TB_FRENTE=$TERMINAL TB_PORTAPAPELES=$pb_nombre"
pb_caso() {   # $1 = lo que se siembra en el portapapeles de prueba; resto = variables de entorno extra para claude-goal. Deja el volcado de antes y de después en $T
  _c=$1; shift
  JX "sembrar-$_c" "$pb_nombre" "$T/grande.bin" >/dev/null || { echo "    ERROR no pude sembrar el portapapeles de prueba ($_c)"; fallos=$((fallos + 1)); return 1; }
  printf '\n---- portapapeles de prueba "%s" con lo que pesa:\n' "$_c"
  JX resumen "$pb_nombre" | /usr/bin/sed 's/^/    /'
  JX volcar "$pb_nombre" > "$T/antes.txt"
  caso "claude-goal con ese portapapeles${1:+ ($1)}" $G "$@" /bin/sh "$acc" claude-goal claudes
  JX volcar "$pb_nombre" > "$T/despues.txt"
}
igual() {   # $1 = descripción: el portapapeles de prueba quedó como estaba (todos sus elementos, todos sus tipos y todos sus datos iguales)
  if /usr/bin/cmp -s "$T/antes.txt" "$T/despues.txt"; then
    printf '    OK    %s: todos sus elementos, tipos y datos iguales (volcado de %s bytes, sha256 %s…)\n' "$1" "$(/usr/bin/wc -c < "$T/despues.txt" | /usr/bin/tr -d ' ')" "$(/usr/bin/shasum -a 256 < "$T/despues.txt" | /usr/bin/cut -c1-16)"
  else
    printf '    ERROR %s: el portapapeles cambió\n' "$1"; fallos=$((fallos + 1))
  fi
}
for c in imagen pesado legado texto vacio; do
  pb_caso "$c"
  espera "pega el texto de goal.md: a la hora de pegar el portapapeles tenía el texto (y su marca de transitorio)" "tuvo el texto ($goal_bytes bytes, $goal_lineas líneas, sha256 $goal_sha)" 0
  espera "lo devuelve" "y quedó como estaba"
  no_espera "no avisa de nada que falte" "volvió sin"
  igual "después de pegar, el portapapeles '${c}' quedó"
done
pb_caso imagen "TB_FALLA_TECLAS=Not authorized to send Apple events to System Events. (-1743)"
espera "el guion falla con el portapapeles ya cambiado y avisa del permiso" "Falta el permiso de Automatización para MTMR" 1
igual "tras fallar al pegar (Automatización), el portapapeles 'imagen' quedó"
pb_caso pesado "TB_FALLA_TECLAS=osascript is not allowed to send keystrokes. (1002)"
espera "avisa del permiso de Accesibilidad" "Falta el permiso de Accesibilidad para MTMR" 1
igual "tras fallar al pegar (Accesibilidad), el portapapeles 'pesado' quedó"
pb_caso imagen TB_TTY_AL_TECLEAR=/dev/ttys004
espera "no pega: cambiaste de pestaña antes" "Cambiaste de pestaña: no pegué nada." 1
igual "si no llegó a pegar, el portapapeles 'imagen' ni se tocó y quedó"
pb_caso imagen TB_TTY_ANTES_DE_RETURN=/dev/ttys004
espera "no manda el Return: cambiaste de pestaña después de pegar" "no mandé el Return" 1
igual "tras no mandar el Return, el portapapeles 'imagen' volvió"
pb_caso imagen TB_ESTADO_ANTES_DE_RETURN=te-necesita
espera "no manda el Return: la sesión te pidió algo después de pegar" "Claude te pidió algo mientras pegaba: no mandé el Return" 1
igual "tras no mandar el Return porque la sesión te necesita, el portapapeles 'imagen' volvió"
pb_caso imagen TB_ESTADO_ANTES_DE_RETURN=ninguna
espera "no manda el Return: la pestaña dejó de ser una sesión de Claude" "dejó de ser una sesión de Claude mientras pegaba: no mandé el Return" 1
igual "tras no mandar el Return porque la sesión ya no existe, el portapapeles 'imagen' volvió"
pb_caso pesado TB_TTY=/dev/ttys002
espera "con la sesión trabajando también pega (el texto queda en la cola de Claude)" "(la sesión está trabajando) y quedó como estaba" 0
igual "con la sesión trabajando, el portapapeles 'pesado' volvió"
pb_caso imagen TB_TTY=/dev/ttys004
espera "con una sesión que te necesita ni se toca el portapapeles" "respóndele primero" 1
igual "con una sesión que te necesita, el portapapeles 'imagen' ni se tocó y quedó"
pb_caso promesa
espera "avisa de lo que no volvió: un tipo de datos cuyos datos nadie entrega" "Tu portapapeles volvió sin 1 de sus tipos de datos" 0
espera "lo dice también al final" "volvió con 1 tipos de datos de menos"
if [ "$(/usr/bin/grep -v '|NIL$' "$T/antes.txt")" = "$(/usr/bin/grep -v '|NIL$' "$T/despues.txt")" ]; then echo "    OK    todo lo que se podía leer volvió idéntico; solo falta el tipo prometido (sus datos eran NIL)"; else echo "    ERROR volvió distinto lo que sí se podía leer"; fallos=$((fallos + 1)); fi
echo
echo "---- el estado de la sesión justo antes del Return se lee DE VERDAD con sesion-claude.py (pegar.applescript directo, en simulado, con el portapapeles de prueba; CLAUDE_ESTADO_DIR = las sesiones falsas)"
for par in "ttys003|ok|la sesión está lista" "ttys002|ok|la sesión trabaja (el texto queda en la cola)" "ttys004|te-necesita-despues|la sesión te necesita" "ttys005|sin-sesion-despues|el proceso de la sesión murió" "ttys009|sin-sesion-despues|esa pestaña nunca fue una sesión de Claude"; do
  _t=${par%%|*}; _resto=${par#*|}; _esperado=${_resto%%|*}; _desc=${_resto#*|}
  JX sembrar-texto "$pb_nombre" >/dev/null
  caso "pegar.applescript directo sobre /dev/$_t: $_desc" env CLAUDE_ESTADO_DIR="$claude" /usr/bin/osascript "$v3/pegar.applescript" "texto de prueba" "/dev/$_t" "$pb_nombre" simulado "/dev/$_t" "/dev/$_t" "" "$py $v3/sesion-claude.py $_t" ""
  espera "el resultado es '${_esperado}'" "$_esperado " 0
done
echo
echo "---- un solo pegado a la vez (carpeta goal.candado): un segundo toque mientras corre el primero guardaría como 'original' un portapapeles que ya trae el prompt"
if [ ! -e "$estado/goal.candado" ]; then echo "    OK    después de todos los pegados de arriba no quedó el candado goal.candado"; else echo "    ERROR quedó el candado goal.candado"; fallos=$((fallos + 1)); fi
mkdir -m 700 "$estado/goal.candado"
pb_caso imagen
espera "con el candado puesto (otro pegado en curso) se niega y avisa" "El botón Goal ya está pegando: espera un momento." 1
no_espera "ese toque no se registra: no llegó a ejecutarse" "registrar.py"
igual "el portapapeles 'imagen' ni se tocó y quedó"
$py -c "import os, sys, time; t = time.time() - 40; os.utime(sys.argv[1], (t, t))" "$estado/goal.candado"
pb_caso imagen
espera "con un candado de 40 s (de un guion que murió) lo ignora y pega" "y quedó como estaba" 0
igual "tras ignorar el candado viejo, el portapapeles 'imagen' quedó"
if [ ! -e "$estado/goal.candado" ]; then echo "    OK    y lo quita al terminar"; else echo "    ERROR quedó el candado"; fallos=$((fallos + 1)); fi
echo
echo "---- el general nunca: pegar.applescript en modo simulado y sin nombre de portapapeles (sería el general) se niega antes de tocar nada"
caso "pegar.applescript simulado sin nombre de portapapeles" /usr/bin/osascript "$v3/pegar.applescript" texto /dev/ttys003 "" simulado /dev/ttys003 /dev/ttys003 "" "$py $v3/sesion-claude.py ttys003" ""
espera "se niega" "la simulacion nunca toca el portapapeles general" 1
general_despues=$(JX cuenta-general)
if [ "$general_antes" = "$general_despues" ]; then echo "    OK    el contador de cambios del portapapeles general es el mismo antes y después de todas estas pruebas (no se leyó ni se tocó su contenido)"; else echo "    AVISO el contador del portapapeles general cambió durante las pruebas (¿copiaste algo mientras corrían?); las pruebas solo usan '${pb_nombre}'"; fi
JX liberar "$pb_nombre" >/dev/null

# ================================================================ 4. las acciones nuevas en los tres modos
echo
echo "================ 4. acciones nuevas llamadas directo, en los tres modos"
for m in "$TERMINAL|Terminal" "$CHROME|Chrome" "$OTRA|otra app"; do
  bundle=${m%%|*}; nombre=${m#*|}
  caso "ir-terminal con $nombre al frente (open -b, sin permisos)" $A TB_FRENTE=$bundle /bin/sh "$acc" ir-terminal barra
  espera "abre Terminal por su bundle id" "[/usr/bin/open] [-b] [com.apple.Terminal]" 0
  caso "ir-chrome con $nombre al frente; la última instancia (pid 4242) sigue viva" $A TB_FRENTE=$bundle TB_CHROME_PID=4242 TB_CHROME_VIVO=si /bin/sh "$acc" ir-chrome barra
  espera "activa esa instancia con System Events" "set frontmost of (first process whose unix id is (item 1 of a as integer))" 0
  caso "ir-chrome con $nombre al frente; esa instancia ya no existe" $A TB_FRENTE=$bundle TB_CHROME_PID=4242 TB_CHROME_VIVO=no /bin/sh "$acc" ir-chrome barra
  espera "abre Chrome por su bundle id" "[/usr/bin/open] [-b] [com.google.Chrome]" 0
  caso "ir-chrome con $nombre al frente; nunca se guardó un pid" $A TB_FRENTE=$bundle "TB_CHROME_PID=" /bin/sh "$acc" ir-chrome barra
  espera "abre Chrome por su bundle id" "[/usr/bin/open] [-b] [com.google.Chrome]" 0
  caso "sitio-instagram con $nombre al frente (sin perfil fijado: avisa y no abre nada)" $A TB_FRENTE=$bundle /bin/sh "$acc" sitio-instagram barra
  espera "avisa que falta el perfil" "no tiene fijado el perfil personal de Chrome: no abrí nada." 1
  no_espera "no abre Chrome" "[/usr/bin/open]"
  caso "frente con $nombre al frente (lo lanza la ranura 3 tras unos segundos; registra la app, no cuenta como toque)" $A TB_FRENTE=$bundle TB_PID=4242 /bin/sh "$acc" frente
  espera "registra la app" "simulado: registrar.py [app]" 0
  no_espera "no registra un toque" "[toque]"
done
caso "frente con Chrome al frente: guarda el pid" $A TB_FRENTE=$CHROME TB_PID=4242 /bin/sh "$acc" frente
espera "guarda el pid de Chrome" "guardaría el pid 4242 de Chrome"
caso "frente con Terminal al frente: no guarda ningún pid" $A TB_FRENTE=$TERMINAL /bin/sh "$acc" frente
no_espera "no toca el pid de Chrome" "pid"
caso "musica-progreso con Spotify abierto (lo mismo que musica, con nombre propio)" $A /bin/sh "$acc" musica-progreso barra
caso "musica-titulo con Spotify cerrado" $A TB_SPOTIFY=cerrado /bin/sh "$acc" musica-titulo musica
printf '\n[forzar mas: sin exec, y sale con el código de forzar.sh (la lista de apps abiertas no se imprime en este registro)]\n'
$A /bin/sh "$acc" forzar mas > "$T/forzar.out" 2>&1; rc_forzar=$?
printf '    %s líneas de salida; -> sale con %s\n' "$(/usr/bin/wc -l < "$T/forzar.out" | /usr/bin/tr -d ' ')" "$rc_forzar"
/usr/bin/grep -q '^simulado: registrar.py \[toque\] \[forzar.mas\]' "$T/forzar.out" && echo "    OK    el toque quedó por registrar (forzar.mas): sin exec, el registro corre después de forzar.sh" || { echo "    ERROR no se registró el toque de forzar"; fallos=$((fallos + 1)); }

# ================================================================ 5. el registro de toques
echo
echo "================ 5. el registro: registrar.py recibe el botón resuelto, la app, ok o fallo y el permiso (TB_USO_DATOS = carpeta de prueba)"
TB_USO_DATOS="$datos" /usr/bin/python3 -I -S -X "pycache_prefix=$HOME/Library/Caches/com.apple.python" "$tb/uso/registrar.py" iniciar | /usr/bin/sed "s|$T|<carpeta de prueba>|g"
R="env TB_SIMULAR=1 TB_USO_DATOS=$datos TB_DIR_ESTADO=$estado CLAUDE_ESTADO_DIR=$claude TB_TTY=/dev/ttys003"
echo
echo "---- sin TB_USO_DATOS, en simulación el registro solo se imprime (no se llama): "
caso "ranura 3 en Chrome, sin TB_USO_DATOS" env TB_SIMULAR=1 TB_DIR_ESTADO="$estado" TB_FRENTE=$CHROME /bin/sh "$acc" ranura 3 barra
espera "imprime lo que registraría" "simulado: registrar.py [toque] [ir-terminal.barra] [Google Chrome] [ok]" 0
echo
echo "---- una tanda de toques con TB_USO_DATOS de prueba"
R1() { $R "$@" >/dev/null 2>&1; }
R1 TB_FRENTE=$TERMINAL /bin/sh "$acc" ranura 1 barra          # claude-clear.barra, Terminal, ok
R1 TB_FRENTE=$TERMINAL /bin/sh "$acc" ranura 2 barra          # claude-cierre.barra
R1 TB_FRENTE=$TERMINAL /bin/sh "$acc" ranura 3 barra          # ir-chrome.barra
R1 TB_FRENTE=$CHROME /bin/sh "$acc" ranura 1 barra            # cap-area-portapapeles.barra, Google Chrome
R1 TB_FRENTE=$CHROME /bin/sh "$acc" ranura 2 barra            # sitio-instagram.barra (falla: sin perfil)
R1 TB_FRENTE=$CHROME /bin/sh "$acc" ranura 3 barra            # ir-terminal.barra
R1 TB_FRENTE=$OTRA /bin/sh "$acc" ranura 1 barra              # cap-area-portapapeles.barra, finder
R1 TB_FRENTE=$OTRA /bin/sh "$acc" ranura 2 barra              # ir-chrome.barra
R1 TB_FRENTE=$OTRA /bin/sh "$acc" ranura 3 barra              # ir-terminal.barra
R1 TB_FRENTE=$TERMINAL TB_MODO_EDAD=0.5 /bin/sh "$acc" ranura 1 barra   # candado: fallo sin permiso
R1 TB_FRENTE=$TERMINAL /bin/sh "$acc" ir-lugar 2 claudes      # ir-lugar:2.claudes
R1 TB_FRENTE=$TERMINAL /bin/sh "$acc" musica-saltar -10 musica   # musica-saltar:-10.musica
R1 TB_FRENTE=$TERMINAL /bin/sh "$acc" musica-progreso barra   # musica-progreso.barra
R1 TB_FRENTE=$TERMINAL /bin/sh "$acc" musica barra            # musica.barra (⏯)
R1 TB_FRENTE=$TERMINAL "TB_FALLA=Not authorized to send Apple events to System Events. (-1743)" /bin/sh "$acc" silencio control   # fallo, automatizacion
R1 TB_FRENTE=$TERMINAL "TB_FALLA=osascript is not allowed to send keystrokes. (1002)" /bin/sh "$acc" cap-pantalla capturas        # fallo, accesibilidad
R1 TB_FRENTE=$TERMINAL "TB_FALLA=Operation not permitted" /bin/sh "$acc" cap-carpeta capturas                                   # fallo, archivos
R1 TB_FRENTE=$TERMINAL "TB_FALLA=algo raro sin código" /bin/sh "$acc" pantalla mas                                               # fallo, otro
R1 TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys002 /bin/sh "$acc" claude-effort claudes   # fallo: trabajando (sin permiso)
R1 TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys003 /bin/sh "$acc" claude-goal claudes     # claude-goal.claudes, ok (sin TB_PORTAPAPELES: solo se imprime, no se toca ningún portapapeles)
R1 TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys004 /bin/sh "$acc" claude-goal claudes     # claude-goal.claudes, fallo: la sesión te necesita (sin permiso)
R1 TB_FRENTE=$TERMINAL TB_PID=1 /bin/sh "$acc" frente         # no es un toque: solo la app
R1 TB_FRENTE=$CHROME TB_PID=1 /bin/sh "$acc" frente          # no es un toque: solo la app
R1 TB_FRENTE=$OTRA /bin/sh "$acc" estado wifi                 # no se registra
R1 TB_FRENTE=$OTRA /bin/sh "$acc" no-existe barra             # acción desconocida: no se registra
R1 TB_FRENTE=$OTRA /bin/sh "$acc" ranura 9 barra              # ranura desconocida: no se registra
R1 TB_FRENTE=$OTRA /bin/sh "$acc" silencio                    # llamado sin lugar: se registra sin '.lugar'
echo "    (27 corridas)"
echo
echo "---- lo que quedó en la base de prueba (sqlite3 -readonly): toques"
/usr/bin/sqlite3 -readonly -header -column "$datos/uso.sqlite" "select boton, app, ok, ifnull(permiso, '-') as permiso from toques order by id"
echo
echo "---- y las apps registradas por frente (app_al_frente)"
/usr/bin/sqlite3 -readonly -header -column "$datos/uso.sqlite" "select app from app_al_frente order by id"
n_toques=$(/usr/bin/sqlite3 -readonly "$datos/uso.sqlite" "select count(*) from toques")
n_apps=$(/usr/bin/sqlite3 -readonly "$datos/uso.sqlite" "select count(*) from app_al_frente")
largos=$(/usr/bin/sqlite3 -readonly "$datos/uso.sqlite" "select count(*) from toques where length(boton) > 40")
verifica() {   # $1 = descripción, $2 = consulta que debe dar $3 (1 por omisión)
  if [ "$(/usr/bin/sqlite3 -readonly "$datos/uso.sqlite" "$2")" = "${3:-1}" ]; then printf '    OK    %s\n' "$1"; else printf '    ERROR %s\n' "$1"; fallos=$((fallos + 1)); fi
}
verifica "ranura 1 en Terminal quedó como claude-clear.barra, app Terminal, ok" "select count(*) from toques where boton='claude-clear.barra' and app='Terminal' and ok=1 and permiso is null"
verifica "ranura 2 en Terminal quedó como claude-cierre.barra" "select count(*) from toques where boton='claude-cierre.barra' and app='Terminal' and ok=1"
verifica "ranura 3 en Terminal quedó como ir-chrome.barra" "select count(*) from toques where boton='ir-chrome.barra' and app='Terminal' and ok=1"
verifica "ranura 1 en Chrome quedó como cap-area-portapapeles.barra, app Google Chrome" "select count(*) from toques where boton='cap-area-portapapeles.barra' and app='Google Chrome' and ok=1"
verifica "ranura 2 en Chrome quedó como sitio-instagram.barra y falló (sin perfil), sin permiso" "select count(*) from toques where boton='sitio-instagram.barra' and app='Google Chrome' and ok=0 and permiso is null"
verifica "ranura 3 en Chrome quedó como ir-terminal.barra" "select count(*) from toques where boton='ir-terminal.barra' and app='Google Chrome' and ok=1"
verifica "ranura 2 en otra app quedó como ir-chrome.barra, app finder" "select count(*) from toques where boton='ir-chrome.barra' and app='finder' and ok=1"
verifica "el toque dentro del candado quedó como claude-clear.barra, fallo, sin permiso" "select count(*) from toques where boton='claude-clear.barra' and app='Terminal' and ok=0 and permiso is null"
verifica "ir-lugar:2.claudes" "select count(*) from toques where boton='ir-lugar:2.claudes' and ok=1"
verifica "musica-saltar:-10.musica" "select count(*) from toques where boton='musica-saltar:-10.musica' and ok=1"
verifica "musica-progreso.barra y musica.barra son botones distintos" "select count(distinct boton) from toques where boton in ('musica-progreso.barra', 'musica.barra')" 2
verifica "un fallo de Automatización (-1743) queda con permiso automatizacion" "select count(*) from toques where boton='silencio.control' and ok=0 and permiso='automatizacion'"
verifica "un fallo de Accesibilidad (1002) queda con permiso accesibilidad" "select count(*) from toques where boton='cap-pantalla.capturas' and ok=0 and permiso='accesibilidad'"
verifica "un fallo de archivos queda con permiso archivos" "select count(*) from toques where boton='cap-carpeta.capturas' and ok=0 and permiso='archivos'"
verifica "un fallo sin código de permiso queda como fallo sin permiso" "select count(*) from toques where boton='pantalla.mas' and ok=0 and permiso is null"
verifica "claude-effort con la sesión trabajando quedó como fallo sin permiso" "select count(*) from toques where boton='claude-effort.claudes' and ok=0 and permiso is null"
verifica "claude-goal con la sesión lista quedó como claude-goal.claudes, app Terminal, ok" "select count(*) from toques where boton='claude-goal.claudes' and app='Terminal' and ok=1 and permiso is null"
verifica "claude-goal con una sesión que te necesita quedó como claude-goal.claudes, fallo, sin permiso" "select count(*) from toques where boton='claude-goal.claudes' and app='Terminal' and ok=0 and permiso is null"
verifica "una llamada sin lugar se registra sin '.lugar' (silencio)" "select count(*) from toques where boton='silencio' and ok=1"
verifica "las dos apps de frente quedaron registradas (Terminal y Google Chrome)" "select count(*) from app_al_frente where app in ('Terminal', 'Google Chrome')" 2
[ "$n_toques" = 22 ] && echo "    OK    22 toques registrados (ni frente, ni estado, ni la acción desconocida, ni la ranura 9)" || { echo "    ERROR se esperaban 22 toques y hay $n_toques"; fallos=$((fallos + 1)); }
[ "$n_apps" = 2 ] && echo "    OK    2 filas de app_al_frente (Terminal y Google Chrome)" || { echo "    ERROR se esperaban 2 filas de app_al_frente y hay $n_apps"; fallos=$((fallos + 1)); }
[ "$largos" = 0 ] && echo "    OK    ningún nombre de botón pasa de 40 caracteres" || { echo "    ERROR hay nombres de más de 40 caracteres"; fallos=$((fallos + 1)); }
echo
echo "---- el camino de producción (sin TB_SIMULAR) de las piezas del registro, sin mandar nada a ninguna app"
SUB=$( (
  eval "$(/usr/bin/sed -n '/^simulando() /p' "$acc")"
  # registrar_py en producción: va en segundo plano (vuelve enseguida) y con los argumentos exactos
  printf '%s\n' 'sleep 1' 'for a in "$@"; do printf "[%s]" "$a"; done > "$STUB_LOG"' > "$T/stub.sh"
  py="/bin/sh $T/stub.sh"; registrar=/ruta/registrar.py; export STUB_LOG="$T/stub.log"
  eval "$(/usr/bin/sed -n '/^registrar_py() {/,/^}/p' "$acc")"
  ini=$(/usr/bin/perl -MTime::HiRes=time -e 'printf "%.2f", time')
  registrar_py toque "ir-chrome.barra" "Terminal" fallo automatizacion
  fin=$(/usr/bin/perl -MTime::HiRes=time -e 'printf "%.2f", time')
  if awk "BEGIN { exit !($fin - $ini < 0.5) }"; then echo "    OK    registrar_py vuelve en menos de 0.5 s aunque el registro tarde 1 s (va en segundo plano)"; else echo "    ERROR registrar_py esperó al registro"; fi
  sleep 1.6
  if [ "$(cat "$STUB_LOG" 2>/dev/null)" = "[/ruta/registrar.py][toque][ir-chrome.barra][Terminal][fallo][automatizacion]" ]; then echo "    OK    el registro recibió: registrar.py toque ir-chrome.barra Terminal fallo automatizacion"; else echo "    ERROR argumentos del registro: $(cat "$STUB_LOG" 2>/dev/null)"; fi
  # leer_frente en producción: lsappinfo (solo lectura); no se imprime el nombre de la app
  eval "$(/usr/bin/sed -n '/^leer_frente() {/,/^}/p' "$acc")"
  eval "$(/usr/bin/sed -n '/^modo_de() {/,/^}/p' "$acc")"
  leer_frente
  largo_b=$(printf '%s' "$F_BUNDLE" | wc -c | tr -d ' '); largo_n=$(printf '%s' "$F_NOMBRE" | wc -c | tr -d ' '); modo_real=$(modo_de "$F_BUNDLE")
  if [ "$largo_b" -gt 0 ] && [ -z "$(printf '%s' "$F_BUNDLE" | tr -d 'A-Za-z0-9._-')" ]; then
    echo "    OK    leer_frente (lsappinfo) sacó un bundle id válido ($largo_b caracteres) y un nombre de $largo_n caracteres; modo de la app al frente: $modo_real"
  else
    echo "    ERROR leer_frente no sacó un bundle id válido"
  fi
) )
printf '%s\n' "$SUB"
fallos=$((fallos + $(printf '%s\n' "$SUB" | /usr/bin/grep -c 'ERROR')))
bundle_real=$(/usr/bin/lsappinfo info -only bundleid "$(/usr/bin/lsappinfo front)" 2>/dev/null)
case $bundle_real in
  *com.google.Chrome*) echo "    (frente en producción no se corre: Chrome está al frente y dejaría su pid en /tmp/touchbar-<uid>)" ;;
  *)
    antes=$(/usr/bin/sqlite3 -readonly "$datos/uso.sqlite" "select count(*) from app_al_frente")
    TB_USO_DATOS="$datos" /bin/sh "$acc" frente; /bin/sleep 1.5
    despues=$(/usr/bin/sqlite3 -readonly "$datos/uso.sqlite" "select count(*) from app_al_frente")
    nombre_esperado=$(/usr/bin/lsappinfo info -only name "$(/usr/bin/lsappinfo front)" 2>/dev/null | /usr/bin/sed -n 's/^"LSDisplayName"="\(.*\)"$/\1/p')
    if [ "$despues" -ge "$antes" ] && [ -n "$nombre_esperado" ]; then echo "    OK    acciones.sh frente en producción (sin TB_SIMULAR, con TB_USO_DATOS de prueba): terminó y la base de prueba pasó de $antes a $despues filas de app_al_frente"; else echo "    ERROR frente en producción no dejó nada"; fallos=$((fallos + 1)); fi ;;
esac
echo
echo "---- uso/revisar-uso.py con universo-v3.json sobre la base de prueba (--datos): los nombres coinciden con los del universo"
/usr/bin/python3 -I -S -B "$tb/uso/revisar-uso.py" --preset "$v3/universo-v3.json" --datos "$datos" --dias 1 2>&1 | /usr/bin/sed -n '/^### Los más tocados/,/^## 3/p' | /usr/bin/sed 's/^/    /' | /usr/bin/head -45
n_universo=$(/usr/bin/python3 -I -S -B -c "import json,sys; print(len(json.load(open(sys.argv[1]))))" "$v3/universo-v3.json")
sin_tocar=$(/usr/bin/python3 -I -S -B "$tb/uso/revisar-uso.py" --preset "$v3/universo-v3.json" --datos "$datos" --dias 1 2>&1 | /usr/bin/grep -o 'En la ventana, [0-9]* de [0-9]* botones')
echo "    $sin_tocar sin un solo toque (el universo trae $n_universo nombres)"
huella_datos_despues=$(/usr/bin/shasum -a 256 "$tb/datos/uso.sqlite" 2>/dev/null | /usr/bin/cut -c1-64)
[ "$huella_datos_antes" = "$huella_datos_despues" ] && echo "    OK    datos/uso.sqlite real quedó con la misma huella: ${huella_datos_despues:-no existe}" || { echo "    ERROR datos/uso.sqlite cambió"; fallos=$((fallos + 1)); }

# ================================================================ 6. variantes del generador
echo
echo "================ 6. variantes: armar_v3.py en una carpeta aparte (la de verdad no se toca) y acciones.sh de cada una"
V="$T/variantes"
variante() {   # $1 = nombre, resto = opciones de armar_v3.py
  _n=$1; shift
  mkdir -p "$V/$_n"
  /usr/bin/python3 -B -I "$aqui/armar_v3.py" --salida "$V/$_n" "$@" >/dev/null 2>"$V/$_n/error.txt" || { echo "    ERROR armar_v3.py $* falló: $(cat "$V/$_n/error.txt")"; fallos=$((fallos + 1)); }
  cp "$v3/sesion-claude.py" "$V/$_n/sesion-claude.py"
  /bin/sh -n "$V/$_n/acciones.sh" || { echo "    ERROR sh -n de la variante $_n"; fallos=$((fallos + 1)); }
}
variante perfil --perfil-chrome "Profile 99"
caso "perfil fijado (uno de ejemplo, Profile 99): ranura 2 con Chrome al frente abre Instagram en esa carpeta de perfil" $A TB_FRENTE=$CHROME /bin/sh "$V/perfil/acciones.sh" ranura 2 barra
espera "open -na con --profile-directory" "[/usr/bin/open] [-na] [Google Chrome] [--args] [--profile-directory=Profile 99] [https://www.instagram.com/]" 0
variante gmail --perfil-chrome Default --chrome-ranura2 Gmail
caso "Gmail: ranura 2 con Chrome al frente abre Gmail" $A TB_FRENTE=$CHROME /bin/sh "$V/gmail/acciones.sh" ranura 2 barra
espera "abre mail.google.com en el perfil Default" "[--profile-directory=Default] [https://mail.google.com/]" 0
echo "    la etiqueta de la ranura 2 en esa variante: '$($py -c "import json,sys; d=json.load(open(sys.argv[1])); print([e for b in d['barras'] for e in b['botones'] if e['clave']=='principal/ranura2'][0]['por_modo']['chrome']['texto'])" "$V/gmail/modelo-v3.json")'"
if /usr/bin/python3 -B -I "$aqui/armar_v3.py" --salida "$V/mala" --perfil-chrome "Profile 99; rm -rf x" >/dev/null 2>"$V/error-mala.txt"; then echo "    ERROR aceptó un perfil con caracteres raros"; fallos=$((fallos + 1)); else echo "    OK    un perfil con caracteres raros se rechaza: $(cat "$V/error-mala.txt")"; fi
variante doble --doble-toque
caso "doble toque: primer toque de /clear (nadie lo había tocado antes)" $A TB_FRENTE=$TERMINAL /bin/sh "$V/doble/acciones.sh" ranura 1 barra
espera "solo avisa" "Toca otra vez en 2 s para '/clear'." 0
no_espera "no escribe" "simulado: escribiría"
caso "doble toque: segundo toque 0.8 s después" $A TB_FRENTE=$TERMINAL TB_DOBLE_EDAD=0.8 /bin/sh "$V/doble/acciones.sh" ranura 1 barra
espera "ahora sí escribe" "simulado: escribiría \"/clear\"" 0
caso "doble toque: segundo toque 2 s exactos después" $A TB_FRENTE=$TERMINAL TB_DOBLE_EDAD=2 /bin/sh "$V/doble/acciones.sh" ranura 2 barra
espera "todavía cuenta (límite incluido)" "simulado: escribiría \"kit de cierre\"" 0
caso "doble toque: segundo toque 2.5 s después (ya pasó la ventana)" $A TB_FRENTE=$TERMINAL TB_DOBLE_EDAD=2.5 /bin/sh "$V/doble/acciones.sh" ranura 1 barra
espera "cuenta como primer toque otra vez" "Toca otra vez" 0
caso "doble toque: el primer toque no se registra" env TB_SIMULAR=1 TB_USO_DATOS="$datos" TB_DIR_ESTADO="$estado" CLAUDE_ESTADO_DIR="$claude" TB_TTY=/dev/ttys003 TB_FRENTE=$TERMINAL /bin/sh "$V/doble/acciones.sh" ranura 2 barra
no_espera "no llama a registrar.py" "registrar.py [toque]"
echo
echo "---- el doble toque con archivos de verdad (confirmar_doble sacada tal cual de la variante)"
SUB=$( (
  dir_estado="$T/estado-doble"; doble_toque=1; doble_s=2; sin_toque=0
  mkdir -m 700 "$dir_estado"
  eval "$(/usr/bin/sed -n '/^simulando() /p' "$V/doble/acciones.sh")"
  eval "$(/usr/bin/sed -n '/^preparar_estado() {/,/^}/p' "$V/doble/acciones.sh")"
  eval "$(/usr/bin/sed -n '/^edad_de() {/,/^}/p' "$V/doble/acciones.sh")"
  eval "$(/usr/bin/sed -n '/^confirmar_doble() {/,/^}/p' "$V/doble/acciones.sh")"
  informar() { echo "    AVISO: $1"; }
  if confirmar_doble claude-clear '/clear'; then echo "    primer toque: ejecuta  ERROR"; else echo "    primer toque: no ejecuta (sin_toque=$sin_toque)"; fi
  sin_toque=0
  if confirmar_doble claude-clear '/clear'; then echo "    segundo toque enseguida: ejecuta"; else echo "    segundo toque enseguida: no ejecuta  ERROR"; fi
  if confirmar_doble claude-clear '/clear'; then echo "    tercer toque (el segundo ya gastó el primero): ejecuta  ERROR"; else echo "    tercer toque (el segundo ya gastó el primero): vuelve a pedir otro"; fi
  $py -c "import os, sys, time; t = time.time() - 3; os.utime(sys.argv[1], (t, t))" "$dir_estado/doble-claude-clear"
  if confirmar_doble claude-clear '/clear'; then echo "    toque 3 s después del primero: ejecuta  ERROR"; else echo "    toque 3 s después del primero: ya pasó la ventana, pide otro"; fi
) )
printf '%s\n' "$SUB"
fallos=$((fallos + $(printf '%s\n' "$SUB" | /usr/bin/grep -c 'ERROR')))
variante va --va claudes
caso "'va' en Claudes (siempre con doble toque): primer toque" $A TB_FRENTE=$TERMINAL /bin/sh "$V/va/acciones.sh" claude-va claudes
espera "solo avisa" "Toca otra vez en 2 s para 'va'." 0
caso "'va' en Claudes: segundo toque 1 s después, sesión lista" $A TB_FRENTE=$TERMINAL TB_DOBLE_EDAD=1 /bin/sh "$V/va/acciones.sh" claude-va claudes
espera "escribe va y Return" "simulado: escribiría \"va\" y Return" 0
caso "'va' en Claudes: segundo toque, pero la sesión te necesita (no escribe: un Return aprobaría su pregunta)" $A TB_FRENTE=$TERMINAL TB_TTY=/dev/ttys004 TB_DOBLE_EDAD=1 /bin/sh "$V/va/acciones.sh" claude-va claudes
espera "se niega" "respóndele primero" 1
caso "la acción claude-va no existe en la versión sin 'va'" $A /bin/sh "$acc" claude-va claudes
espera "avisa acción desconocida" "Acción desconocida" 2
variante dos --refresco 2
caso "refresco 2 s (candado de 2.5 s): modo terminal desde hace 2.4 s" $A TB_FRENTE=$TERMINAL TB_MODO_EDAD=2.4 /bin/sh "$V/dos/acciones.sh" ranura 1 barra
espera "todavía lo detiene" "vuelve a tocar" 1
caso "refresco 2 s: modo terminal desde hace 2.5 s" $A TB_FRENTE=$TERMINAL TB_MODO_EDAD=2.5 /bin/sh "$V/dos/acciones.sh" ranura 1 barra
espera "ya escribe" "simulado: escribiría \"/clear\"" 0
variante carpeta --nombres-sesiones carpeta
caso "nombres de las sesiones = carpeta (como hoy): ir-lugar llama al claude-barra.py original de scripts/" $A /bin/sh "$V/carpeta/acciones.sh" ir-lugar 2 claudes
espera "llama al original" "/touchbar/scripts/claude-barra.py] [ir] [2]" 0
no_espera "no llama a la copia" "v3/claude-barra.py"
if /usr/bin/python3 -B -I "$aqui/armar_v3.py" --salida "$V/clear-cierre" --clear-cierre-en-claudes >/dev/null 2>"$V/error-clear-cierre.txt"; then echo "    ERROR armó /clear y Cierre en el panel Claudes junto al botón 🎯 Goal (ya no caben)"; fallos=$((fallos + 1)); else echo "    OK    /clear y Cierre en el panel Claudes se rechazan con su motivo (con 🎯 Goal ya no caben): $(/usr/bin/cut -c1-170 "$V/error-clear-cierre.txt")"; fi
caso "/clear llamado directo (sin ranura, como lo llamaría un botón del panel Claudes): sin candado de modo" $A TB_FRENTE=$TERMINAL TB_MODO_EDAD=0 /bin/sh "$acc" claude-clear claudes
espera "escribe: el candado es solo de las ranuras" "simulado: escribiría \"/clear\"" 0

echo
echo "---- osascript de ir-chrome: el texto compila (osacompile, sin correrlo; no se guarda nada)"
printf '%s\n' 'on run a' 'tell application "System Events" to set frontmost of (first process whose unix id is (item 1 of a as integer)) to true' 'end run' > "$T/ir-chrome.applescript"
if /usr/bin/osacompile -o "$T/ir-chrome.scpt" "$T/ir-chrome.applescript" 2>"$T/osa.err"; then echo "    OK    compila"; else echo "    ERROR no compila: $(cat "$T/osa.err")"; fallos=$((fallos + 1)); fi

echo
if [ "$fallos" -eq 0 ]; then echo "RESULTADO: todas las comprobaciones pasaron (0 errores)"; else echo "RESULTADO: $fallos error(es)"; fi
exit "$fallos"
