#!/bin/sh
# vigia-mtmr.sh: mantiene MTMR (la barra de la Touch Bar) siempre abierta y la reinicia si su memoria se dispara.
#
# Lo corre el LaunchAgent local.vigia-mtmr al iniciar sesión y cada 600 s; también se puede correr a mano.
# En cada revisión, en este orden:
#   1. Si existe el archivo PAUSA junto a este script, no hace nada (MTMR se cerró a propósito).
#   2. Si MTMR no corre, la abre con LaunchServices en segundo plano: /usr/bin/open -g -a /Applications/MTMR.app
#      Nunca ejecuta su binario directo (AUDITORIA.md, sección 7.2).
#   3. Si corre y su memoria pasa del umbral, la cierra de forma normal (osascript quit; si a
#      los 5 s sigue viva, kill -TERM) y la vuelve a abrir. Es el remedio de la fuga de memoria
#      conocida de MTMR (issue 334 de Toxblh/MTMR). El osascript nombra la app por su ruta y no por
#      'MTMR': macOS tiene registradas otras copias de MTMR.app y por nombre podría elegir una que no corre.
#      La memoria se mide con `top -l 1 -pid PID -stats mem` (council 3, MV-1 y AD-1): es la huella de memoria del
#      proceso (man top: 'Physical memory footprint'), que cuenta lo comprimido; el RSS no lo cuenta, y MTMR tiene más
#      de la mitad comprimida, así que una fuga podría tardar en pasar el umbral. Si top falla, no contesta en
#      VIGIA_ESPERA_TOP s o no trae el dato, usa el RSS (`ps -o rss=`) y lo anota en el log: medida=rss motivo=...
#   4. Anota una línea por revisión en ~/Library/Logs/vigia-mtmr/vigia.log; si pasa de 1 MB lo rota a vigia.log.1.
#
# Defensa de AUDITORIA.md, sección 7.2: open le pasa su entorno a la app, y con BASH_ENV, ENV o DYLD_*
# alguien podría meterle código con el permiso de Accesibilidad de MTMR. Si el entorno trae alguna, el
# vigía no abre ni cierra nada (cerrarla sin poder reabrirla dejaría la Touch Bar sin MTMR).
#
# Variables, todas opcionales:
#   VIGIA_SIMULAR=1      solo imprime lo que haría: no abre, no cierra y no escribe el log
#   VIGIA_UMBRAL_MB=300  umbral de memoria, en MB
#   VIGIA_PROCESO=MTMR   nombre del proceso que busca
#   Solo para pruebas:   VIGIA_ESPERA (segundos, 5), VIGIA_ESPERA_TOP (segundos, 20), VIGIA_TOP, VIGIA_PAUSA,
#                        VIGIA_LOG_DIR, VIGIA_OPEN, VIGIA_OSASCRIPT, VIGIA_KILL
#
# Sale con 0 si todo salió bien (la pausa también), 1 si una acción falló y 3 si el entorno es sospechoso.

set -u
umask 022
PATH=/usr/bin:/bin:/usr/sbin:/sbin   # solo programas del sistema (launchd da un PATH mínimo)
export PATH
LC_ALL=C
export LC_ALL

APP=/Applications/MTMR.app
PROCESO=${VIGIA_PROCESO:-MTMR}
UMBRAL_MB=${VIGIA_UMBRAL_MB:-300}
ESPERA=${VIGIA_ESPERA:-5}   # segundos que se espera tras pedirle que cierre; tras abrir se espera el doble
ESPERA_TOP=${VIGIA_ESPERA_TOP:-20}   # segundos máximos que se espera a top (tarda cerca de 1 s, más con la Mac cargada y el vigía en segundo plano); pasado ese tiempo se usa el RSS
TOP=${VIGIA_TOP:-/usr/bin/top}
PAUSA=${VIGIA_PAUSA:-$HOME/touchbar/instalador/siempre/PAUSA}
LOG_DIR=${VIGIA_LOG_DIR:-$HOME/Library/Logs/vigia-mtmr}
LOG=$LOG_DIR/vigia.log
LOG_MAX=1048576             # 1 MB
OPEN=${VIGIA_OPEN:-/usr/bin/open}
OSASCRIPT=${VIGIA_OSASCRIPT:-/usr/bin/osascript}
KILL=${VIGIA_KILL:-/bin/kill}
case ${VIGIA_SIMULAR:-0} in 0) SIMULAR=0 ;; *) SIMULAR=1 ;; esac   # cualquier otro valor simula: ante la duda no toca nada
UID_ACTUAL=$(id -u)

entero() {   # imprime $1 sin ceros a la izquierda ($(( )) los leería como octal); falla si no son de 1 a 9 dígitos
  case $1 in ''|*[!0-9]*) return 1 ;; esac
  [ ${#1} -le 9 ] || return 1
  _e=$1
  while [ ${#_e} -gt 1 ]; do case $_e in 0*) _e=${_e#0} ;; *) break ;; esac; done
  printf '%s' "$_e"
}
if _v=$(entero "$UMBRAL_MB"); then UMBRAL_MB=$_v
else echo "vigia-mtmr: VIGIA_UMBRAL_MB='$UMBRAL_MB' no es un número entero de MB; uso 300" >&2; UMBRAL_MB=300; fi
if _v=$(entero "$ESPERA"); then ESPERA=$_v
else echo "vigia-mtmr: VIGIA_ESPERA='$ESPERA' no es un número entero de segundos; uso 5" >&2; ESPERA=5; fi
if _v=$(entero "$ESPERA_TOP"); then ESPERA_TOP=$_v
else echo "vigia-mtmr: VIGIA_ESPERA_TOP='$ESPERA_TOP' no es un número entero de segundos; uso 20" >&2; ESPERA_TOP=20; fi

ahora() { date '+%Y-%m-%d %H:%M:%S'; }
sim() { [ "$SIMULAR" = 1 ] && printf 'SIMULADO: %s\n' "$*"; return 0; }

buscar_pid() { pgrep -U "$UID_ACTUAL" -x "$PROCESO" 2>/dev/null | head -n 1; }
rss_kb() { ps -o rss= -p "$1" 2>/dev/null | tr -d ' '; }   # el respaldo: solo se usa si top falla (ver mem_top)
# La memoria se mide en décimas de MB (263 = 26.3 MB): es lo que se muestra y con lo que se decide.
decimas_mb() { echo $(( $1 * 10 / 1024 )); }
texto_mb() { printf '%s.%sMB' $(( $1 / 10 )) $(( $1 % 10 )); }

# Nombres (nunca valores) de BASH_ENV, ENV o DYLD_* que traiga el entorno, separados por comas.
entorno_sucio() {
  env | sed -n -e 's/^\(DYLD_[A-Za-z0-9_]*\)=.*/\1/p' -e 's/^\(BASH_ENV\)=.*/\1/p' -e 's/^\(ENV\)=.*/\1/p' |
    tr '\n' ',' | sed 's/,$//'
}

# Anota la línea (con hora) en el log, rotándolo si pasa de 1 MB, y la imprime. Simulando, solo dice qué haría.
registrar() {
  linea="$(ahora) $1"
  if [ "$SIMULAR" = 1 ]; then
    sim "anotaría en $LOG: $linea"
    if [ -f "$LOG" ] && [ "$(wc -c < "$LOG" | tr -d ' ')" -gt "$LOG_MAX" ]; then
      sim "rotaría $LOG a $LOG.1 (pesa más de $LOG_MAX bytes)"
    fi
    return 0
  fi
  printf '%s\n' "$linea"
  mkdir -p "$LOG_DIR" 2>/dev/null || { echo "vigia-mtmr: no pude crear $LOG_DIR" >&2; return 1; }
  if [ -f "$LOG" ] && [ "$(wc -c < "$LOG" | tr -d ' ')" -gt "$LOG_MAX" ]; then mv -f "$LOG" "$LOG.1"; fi
  printf '%s\n' "$linea" >> "$LOG" || echo "vigia-mtmr: no pude escribir en $LOG" >&2
}

esperar_fin() {   # $1 = pid, $2 = segundos máximos. Devuelve 0 si el proceso terminó a tiempo.
  _t=0
  while kill -0 "$1" 2>/dev/null; do
    [ "$_t" -lt "$2" ] || return 1
    sleep 1
    _t=$((_t + 1))
  done
  return 0
}

# La memoria de un proceso según top, en décimas de MB. $1 = pid. Devuelve 0 y deja el valor en $mem_top_d; si no, devuelve 1 y deja
# en $motivo_top por qué: sin-top (no existe $TOP), top-colgado (no terminó en $ESPERA_TOP s: se le mata), top-fallo (salió con error)
# o top-sin-dato (no trae la fila de MEM: el pid ya no existe o el formato cambió). top va a un archivo temporal que se borra
# siempre (también en simulado: medir solo lee) y en segundo plano, para que un top colgado no deje al vigía esperando para siempre.
# `top -l 1 -stats mem` imprime un encabezado largo y al final 'MEM' y una fila como '836K', '18M', '1.5G' (a veces con + o - pegado).
mem_top() {
  mem_top_d=; motivo_top=
  [ -x "$TOP" ] || { motivo_top=sin-top; return 1; }
  _tmp=$(mktemp "${TMPDIR:-/tmp}/vigia-top.XXXXXX") || { motivo_top=top-fallo; return 1; }
  "$TOP" -l 1 -pid "$1" -stats mem >"$_tmp" 2>/dev/null &
  _tp=$!
  if ! esperar_fin "$_tp" "$ESPERA_TOP"; then
    # Se le mata y, si murió en 2 s, se recoge (wait) para que el shell no imprima su aviso 'Terminated'; si no murió, se sigue sin esperarlo.
    { kill "$_tp"; esperar_fin "$_tp" 2 && wait "$_tp"; } 2>/dev/null
    rm -f "$_tmp"
    motivo_top=top-colgado
    return 1
  fi
  if ! wait "$_tp"; then rm -f "$_tmp"; motivo_top=top-fallo; return 1; fi
  _v=$(awk '
    /^[ \t]*[0-9]+(\.[0-9]+)?[BKMGT][+-]?[ \t]*$/ {
      s = $0
      gsub(/[ \t+-]/, "", s)
      u = substr(s, length(s))
      n = substr(s, 1, length(s) - 1) + 0
      f = 1048576                                  # T, en MB
      if (u == "B") f = 1 / 1048576
      else if (u == "K") f = 1 / 1024
      else if (u == "M") f = 1
      else if (u == "G") f = 1024
      r = int(n * f * 10)                          # décimas de MB
    }
    END { if (r != "") print r }' "$_tmp" 2>/dev/null)
  rm -f "$_tmp"
  if _v=$(entero "$_v"); then mem_top_d=$_v; return 0; fi
  motivo_top=top-sin-dato
  return 1
}

# Cierra MTMR. $1 = pid. Deja en $cierre cómo salió: osascript, kill-TERM o no-cerro. Devuelve 0 si ya no corre.
cerrar_mtmr() {
  if [ "$SIMULAR" = 1 ]; then
    sim "cerraría MTMR de forma normal con: $OSASCRIPT -e 'tell application \"$APP\" to quit'"
    sim "si a los $ESPERA s sigue viva (pid $1): $KILL -TERM $1"
    cierre=simulado
    return 0
  fi
  "$OSASCRIPT" -e "tell application \"$APP\" to quit" >/dev/null 2>&1 &
  _osa=$!
  if esperar_fin "$1" "$ESPERA"; then
    cierre=osascript
  else
    "$KILL" -TERM "$1" 2>/dev/null
    if esperar_fin "$1" "$ESPERA"; then cierre=kill-TERM; else cierre=no-cerro; fi
  fi
  kill "$_osa" 2>/dev/null   # si osascript quedó colgado esperando respuesta, no se deja vivo (sin wait: no se arriesga a quedarse esperando)
  [ "$cierre" != no-cerro ]
}

# Abre MTMR con LaunchServices. Deja en $resultado: ok, fallo, no-aparecio o simulado (y rc, msg, pid_nuevo).
# Devuelve 0 solo si quedó corriendo.
abrir_mtmr() {
  rc=0; msg=; pid_nuevo=
  if [ "$SIMULAR" = 1 ]; then
    sim "abriría MTMR con: $OPEN -g -a $APP"
    resultado=simulado
    return 0
  fi
  _salida=$("$OPEN" -g -a "$APP" 2>&1); rc=$?
  if [ "$rc" -ne 0 ]; then
    resultado=fallo
    msg=$(printf '%s' "$_salida" | head -n 1 | cut -c 1-100)
    return 1
  fi
  _t=0
  while :; do
    pid_nuevo=$(buscar_pid)
    if [ -n "$pid_nuevo" ]; then resultado=ok; return 0; fi
    [ "$_t" -lt $((ESPERA * 2)) ] || break
    sleep 1
    _t=$((_t + 1))
  done
  resultado=no-aparecio
  return 1
}

# Agrega al final de la línea de log lo que dejó abrir_mtmr, y marca el fallo si lo hubo.
detalle_apertura() {
  extra="$extra resultado=$resultado"
  case $resultado in
    ok) extra="$extra pid_nuevo=$pid_nuevo" ;;
    fallo) extra="$extra rc=$rc msg=$msg" ;;
  esac
  [ "$resultado" = ok ] || [ "$resultado" = simulado ] || salida=1
}

# ---- una revisión ----
pid=$(buscar_pid)
mem=-          # la memoria que se muestra y se anota en el log (la de top; si top falló, el RSS)
mem_d=0        # la misma, en décimas de MB: con esta se decide
medida=        # vacío si salió de top; si no, lo que se anota en el log: ' medida=rss motivo=...'
if [ -n "$pid" ]; then
  if mem_top "$pid"; then
    mem_d=$mem_top_d
  else
    _kb=$(rss_kb "$pid")
    if [ -n "$_kb" ]; then mem_d=$(decimas_mb "$_kb"); medida=" medida=rss motivo=$motivo_top"; else pid=; fi   # se fue entre las dos lecturas
  fi
  [ -z "$pid" ] || mem=$(texto_mb "$mem_d")
fi
if [ -z "$pid" ]; then sim "no hay un proceso '$PROCESO' corriendo"
elif [ -n "$medida" ]; then sim "$PROCESO corre (pid $pid), memoria $mem medida con el RSS porque top falló ($motivo_top), umbral ${UMBRAL_MB}MB"
else sim "$PROCESO corre (pid $pid), memoria $mem según top, umbral ${UMBRAL_MB}MB"; fi

if [ -e "$PAUSA" ]; then necesita=pausa
elif [ -z "$pid" ]; then necesita=abrir
elif [ "$mem_d" -gt $((UMBRAL_MB * 10)) ]; then necesita=reiniciar
else necesita=ninguna; fi

accion=$necesita
extra=
salida=0
case $necesita in
  pausa)
    sim "existe $PAUSA: no hago nada"
    ;;
  ninguna)
    sim "la memoria está bajo el umbral: nada que hacer"
    ;;
  *)
    _sucias=$(entorno_sucio)
    if [ -n "$_sucias" ]; then
      accion=bloqueada
      extra=" motivo=entorno-con($_sucias)"
      salida=3
      sim "el entorno trae $_sucias: no abro ni cierro nada"
    elif [ "$necesita" = abrir ]; then
      sim "MTMR no corre: la abriría"
      abrir_mtmr
      detalle_apertura
    else
      sim "la memoria $mem pasa del umbral de ${UMBRAL_MB}MB: reiniciaría MTMR"
      if cerrar_mtmr "$pid"; then
        extra=" cierre=$cierre"
        abrir_mtmr
        detalle_apertura
      else
        extra=" cierre=$cierre resultado=fallo"
        salida=1
      fi
    fi
    ;;
esac

registrar "pid=${pid:--} mem=$mem$medida umbral=${UMBRAL_MB}MB accion=$accion$extra"
exit "$salida"
