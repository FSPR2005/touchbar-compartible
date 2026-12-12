#!/bin/sh
# Prueba claude-clear y claude-cierre con TB_SIMULAR=1 (no teclea nada). Uso: sh probar_claude.sh <acciones.sh> <carpeta de estados falsos>
acc=$1; F=$2
caso() {   # $1 = tty, $2 = app al frente, $3 = descripción
  for a in claude-clear claude-cierre; do
    printf '\n[%s]  tty %s, al frente %s  ->  %s\n' "$3" "$1" "$2" "$a"
    TB_SIMULAR=1 TB_TTY="/dev/$1" TB_FRENTE="$2" CLAUDE_ESTADO_DIR="$F" /usr/bin/nice -n 15 /bin/sh "$acc" "$a" 2>&1 | /usr/bin/sed 's/^/    /'
  done
}
caso ttys003 com.apple.Terminal "sesión lista"
caso ttys002 com.apple.Terminal "sesión trabajando"
caso ttys004 com.apple.Terminal "sesión que te necesita"
caso ttys009 com.apple.Terminal "tty sin sesión"
caso ttys005 com.apple.Terminal "sesión con el proceso muerto"
caso ttys007 com.apple.Terminal "dos sesiones en la misma tty (una trabajando)"
caso ttys003 com.google.Chrome "al frente no es Terminal"
caso ttys003 "" "no se sabe qué app está al frente"
printf '\n[tty con forma rara]\n'
for r in '' '/dev/tty' '/dev/ttys003;touch x' 'ttys003 ' '/dev/ttys' '../ttys003'; do
  printf '  TB_TTY=[%s] -> ' "$r"
  TB_SIMULAR=1 TB_TTY="$r" CLAUDE_ESTADO_DIR="$F" /bin/sh "$acc" claude-cierre 2>&1
done
printf '\n[permisos que fallan]\n'
for f in 'execution error: Not authorized to send Apple events to Terminal. (-1743)' 'osascript no tiene permiso para controlar el equipo (-1719)' 'Operation not permitted' 'otro error cualquiera'; do
  printf '  falla al leer la tty: %s\n      -> ' "$f"
  TB_SIMULAR=1 TB_TTY=/dev/ttys003 CLAUDE_ESTADO_DIR="$F" TB_FALLA="$f" /bin/sh "$acc" claude-clear 2>&1
done
for f in 'System Events got an error: osascript is not allowed to send keystrokes. (1002)' 'Not authorized to send Apple events to System Events. (-1743)' 'texto raro sin código'; do
  printf '  falla al teclear: %s\n      -> ' "$f"
  TB_SIMULAR=1 TB_TTY=/dev/ttys003 CLAUDE_ESTADO_DIR="$F" TB_FALLA_TECLAS="$f" /bin/sh "$acc" claude-cierre 2>&1
done
printf '\n[cambio de pestaña entre la lectura de la tty y el tecleo]\n'
for caso in "al teclear|TB_TTY_AL_TECLEAR=/dev/ttys004" "al teclear, igual|TB_TTY_AL_TECLEAR=/dev/ttys003" "al teclear, no se pudo leer|TB_TTY_AL_TECLEAR=" \
            "antes del Return|TB_TTY_ANTES_DE_RETURN=/dev/ttys004" "antes del Return, igual|TB_TTY_ANTES_DE_RETURN=/dev/ttys003" \
            "las dos cambian|TB_TTY_AL_TECLEAR=/dev/ttys004 TB_TTY_ANTES_DE_RETURN=/dev/ttys005"; do
  desc=${caso%%|*}; var=${caso#*|}
  for a in claude-clear claude-cierre; do
    printf '  [%s] tty verificada ttys003, %s -> ' "$desc" "$a"
    env TB_SIMULAR=1 TB_TTY=/dev/ttys003 CLAUDE_ESTADO_DIR="$F" $var /bin/sh "$acc" "$a" 2>&1
  done
done
