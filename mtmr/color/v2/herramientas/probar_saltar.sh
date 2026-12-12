#!/bin/sh
acc=$1
c() {   # $1 = descripción; el resto = entorno y argumentos
  d=$1; shift
  printf '%-58s -> ' "$d"
  env TB_SIMULAR=1 "$@" /usr/bin/nice -n 15 /bin/sh "$acc" musica-saltar 2>&1 | /usr/bin/tr '\n' ' '; echo
}
s() { d=$1; shift; printf '%-58s -> ' "$d"; env TB_SIMULAR=1 "$@" 2>&1 | /usr/bin/tr '\n' ' '; echo; }
echo "== destinos (posición 83.7 s, canción de 215 s)"
s "-10"            TB_POS=83.7 TB_DUR=215 /bin/sh "$acc" musica-saltar -10
s "+10"            TB_POS=83.7 TB_DUR=215 /bin/sh "$acc" musica-saltar +10
s "10 (sin signo)" TB_POS=83.7 TB_DUR=215 /bin/sh "$acc" musica-saltar 10
s "-30"            TB_POS=83.7 TB_DUR=215 /bin/sh "$acc" musica-saltar -30
s "+30"            TB_POS=83.7 TB_DUR=215 /bin/sh "$acc" musica-saltar +30
echo "== topes"
s "-10 cerca del principio (3.5 s)"         TB_POS=3.5 TB_DUR=215 /bin/sh "$acc" musica-saltar -10
s "-30 en el segundo 0"                     TB_POS=0 TB_DUR=215 /bin/sh "$acc" musica-saltar -30
s "+30 cerca del final (200 s de 215)"      TB_POS=200 TB_DUR=215 /bin/sh "$acc" musica-saltar +30
s "+10 justo en 214.5 s"                    TB_POS=214.5 TB_DUR=215 /bin/sh "$acc" musica-saltar +10
s "+1 desde 213 s (214 es el último permitido)" TB_POS=213 TB_DUR=215 /bin/sh "$acc" musica-saltar +1
s "-5000 (se recorta a -3600)"              TB_POS=500 TB_DUR=900 /bin/sh "$acc" musica-saltar -5000
s "+5000 (se recorta a +3600) en 215 s"     TB_POS=83.7 TB_DUR=215 /bin/sh "$acc" musica-saltar +5000
s "-0"                                      TB_POS=83.7 TB_DUR=215 /bin/sh "$acc" musica-saltar -0
echo "== argumentos que no valen"
s "(sin argumento)"       TB_POS=83.7 TB_DUR=215 /bin/sh "$acc" musica-saltar
s "abc"                   TB_POS=83.7 TB_DUR=215 /bin/sh "$acc" musica-saltar abc
s "2.5 (decimales no)"    TB_POS=83.7 TB_DUR=215 /bin/sh "$acc" musica-saltar 2.5
s "10; touch x"           TB_POS=83.7 TB_DUR=215 /bin/sh "$acc" musica-saltar '10; touch x'
s "9999999 (7 cifras)"    TB_POS=83.7 TB_DUR=215 /bin/sh "$acc" musica-saltar 9999999
s "--10"                  TB_POS=83.7 TB_DUR=215 /bin/sh "$acc" musica-saltar --10
echo "== Spotify cerrado y permiso"
s "Spotify cerrado"       TB_SPOTIFY=cerrado /bin/sh "$acc" musica-saltar -10
s "falta Automatización"  TB_FALLA='Not authorized to send Apple events to Spotify. (-1743)' /bin/sh "$acc" musica-saltar -10
echo "== las otras acciones de música dejan la marca"
s "musica (⏯)"           /bin/sh "$acc" musica
s "musica-anterior"      /bin/sh "$acc" musica-anterior
s "musica-siguiente"     /bin/sh "$acc" musica-siguiente
s "musica-abrir"         /bin/sh "$acc" musica-abrir
s "Spotify cerrado + ⏯"  TB_SPOTIFY=cerrado /bin/sh "$acc" musica
