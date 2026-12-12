-- Ranura 3 de la barra principal: lleva a la otra app (Terminal o Chrome) y muestra su ícono (DISENO-V3.md, sección 2).
-- Corre cada 1 s y hace tres cosas, todas dentro de MTMR (casi nunca lanza un proceso):
--   1) pregunta la app al frente (path to frontmost application: sin permisos, 0.7 ms) y elige el ícono: con Terminal al frente, el de
--      Chrome; con cualquier otra app, el de Terminal. Solo devuelve el ícono cuando cambia; el texto es U+200B porque un botón de
--      AppleScript no puede devolver "" (MTMR lo encogería a ancho 0);
--   2) escribe el modo (terminal, chrome u otra) en /tmp/touchbar-501/modo solo cuando cambia: lo lee acciones.sh para el candado de /clear y Cierre;
--   3) cuando la misma app lleva 3 ejecuciones seguidas (unos 3 s) y no es la última que registró, lanza en segundo plano
--      acciones.sh frente (guarda el pid de Chrome y registra la app para el contador): como mucho uno cada 3 s.
property puesto : ""
property escrito : ""
property ruta0 : ""
property seguidas : 0
property registrada : ""
set ruta to ""
try
	set ruta to POSIX path of (path to frontmost application)
end try
set modo to "otra"
if ruta ends with "/Terminal.app/" then set modo to "terminal"
if ruta ends with "/Google Chrome.app/" then set modo to "chrome"
if modo is not escrito then
	set f to POSIX file "/tmp/touchbar-501/modo"
	try
		set h to open for access f with write permission
		set eof h to 0
		write modo to h as «class utf8»
		close access h
		set escrito to modo
	on error -- carpeta aún sin crear o escritura fallida: cierra el archivo y reintenta en la siguiente ejecución
		try
			close access f
		end try
	end try
end if
if ruta is ruta0 then
	if seguidas < 100 then set seguidas to seguidas + 1
else
	set ruta0 to ruta
	set seguidas to 1
end if
if seguidas is 3 and ruta is not registrada then
	set registrada to ruta
	try
		do shell script "/bin/sh __CASA__/touchbar/mtmr/color/v3/acciones.sh frente >/dev/null 2>&1 &"
	end try
end if
set icono to "ir-terminal"
if modo is "terminal" then set icono to "ir-chrome"
if icono is puesto then return character id 8203
set puesto to icono
return {character id 8203, icono}
