#!/bin/sh
# Solo lee: mide cuánta CPU gasta el proceso MTMR (el real, con la v1 puesta) en ventanas de 30 s, con ps (tiempo de CPU acumulado).
P=$(pgrep -x MTMR | head -1)
[ -n "$P" ] || { echo "MTMR no corre"; exit 1; }
t() { ps -o cputime= -p "$P" | awk -F'[:.]' '{ if (NF==3) print $1*60+$2+$3/100; else print $1*3600+$2*60+$3+$4/100 }'; }
a=$(t); sleep 30; b=$(t); sleep 30; c=$(t); sleep 30; d=$(t); sleep 30; e=$(t)
echo "ventanas de 30 s: $(echo "$a $b" | awk '{printf "%.2f", ($2-$1)/30*100}') %  $(echo "$b $c" | awk '{printf "%.2f", ($2-$1)/30*100}') %  $(echo "$c $d" | awk '{printf "%.2f", ($2-$1)/30*100}') %  $(echo "$d $e" | awk '{printf "%.2f", ($2-$1)/30*100}') %  (de un núcleo)"
echo "promedio de 2 min: $(echo "$a $e" | awk '{printf "%.2f", ($2-$1)/120*100}') %"
