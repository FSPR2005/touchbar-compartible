-- Guardián de memoria con un chip que cambia de color (verde, ámbar, rojo) y parpadea en rojo.
-- MTMR vuelve a pintar el botón en cada ejecución si el guion devuelve una lista (cambia el ícono, con una imagen nueva) y
-- casi no gasta nada si devuelve solo el texto y es igual al anterior (medido con AppKit). Por eso solo se devuelve el
-- ícono cuando cambia: en reposo el botón cuesta casi cero y la animación cuesta solo mientras algo se mueve.
-- Corre cada 1 s; ram.py solo se llama cada @ESPERA@ ejecuciones (@SEGUNDOS@ s; la v2 lo llamaba cada 10 s): el chip tarda hasta @SEGUNDOS@ s en cambiar de color.
-- {{si P1}}
-- P-1: antes de lanzar Python mira qué app está al frente (path to frontmost application: 0.8 ms, sin permisos ni procesos) y, si es la
-- ventana de inicio de sesión (pantalla bloqueada) o el protector de pantalla, no lo lanza: nadie mira la barra. La alarma de swap por
-- hora es aparte y no cambia.
-- {{fin}}
-- En ámbar y en rojo el texto es 'Liberar': el chip ya dice la gravedad y el texto dice qué pasa al tocarlo (abre el diálogo de
-- ram.py liberar). Lo que más pesa y el swap salen en ese diálogo, no en la barra.
property orden : "@PY@ @RAM@"
property cuadro : 0
property espera : 0
property texto : "RAM OK"
property nivel : "ok"
property puesto : ""

set cuadro to cuadro + 1
if cuadro > 2 then set cuadro to 1
if espera <= 0 then
	set espera to @ESPERA@
-- {{si P1}}
	if my sinMirar() is false then
-- {{fin}}
-- {{indentar si P1}}
	try
		set s to do shell script orden as «class utf8»
		if s starts with (character id 128308) then
			set nivel to "rojo"
			set texto to "Liberar"
		else if s starts with (character id 128993) then
			set nivel to "aviso"
			set texto to "Liberar"
		else
			set nivel to "ok"
			set texto to "RAM OK"
		end if
	on error
		set nivel to "aviso"
		set texto to "RAM sin datos"
	end try
-- {{fin}}
-- {{si P1}}
	end if
-- {{fin}}
end if
set espera to espera - 1
if nivel is "rojo" then
	set etiqueta to "chip-rojo-" & cuadro
else
	set etiqueta to "chip-" & nivel
end if
if etiqueta is puesto then return texto
set puesto to etiqueta
return {texto, etiqueta}
-- {{si P1}}

-- P-1: ¿nadie está mirando la barra? Con la pantalla bloqueada o con el protector, la app al frente es loginwindow o ScreenSaverEngine.
on sinMirar()
	try
		set r to POSIX path of (path to frontmost application)
		if r ends with "/loginwindow.app/" or r ends with "/ScreenSaverEngine.app/" then return true
	end try
	return false
end sinMirar
-- {{fin}}
