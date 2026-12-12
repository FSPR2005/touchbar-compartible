-- Muñequito de una sesión de Claude (lugar 3 del panel Claudes), animado por cuadros.
-- Mismo mecanismo que el resumen: se compila una vez y corre cada 0.5 s; claude-barra.py solo corre cada 6 ejecuciones (3 s).
-- MTMR vuelve a pintar el botón en cada ejecución si el guion devuelve una lista (cambia el ícono, con una imagen nueva) y
-- casi no gasta nada si devuelve solo el texto y es igual al anterior (medido con AppKit). Por eso solo se devuelve el
-- ícono cuando cambia: en reposo el botón cuesta casi cero y la animación cuesta solo mientras algo se mueve.
-- Si el lugar está libre devuelve 'libre' con el ícono apagado (en la v1 devolvía texto vacío y MTMR escondía el botón).
-- Cadencia: 'trabajando' y 'listo' cambian de cuadro cada 1 s (el guion corre cada 0.5 s y avanza un cuadro cada 2 ejecuciones);
-- 'te necesita' y 'error' cada 0.5 s, para que se noten.
property orden : "/usr/bin/python3 -I -S -X pycache_prefix=__CASA__/Library/Caches/com.apple.python __CASA__/touchbar/mtmr/color/v3/claude-barra.py slot 3"
property cuadro : 0
property espera : 0
property texto : ""
property estado : "listo"
property puesto : ""

set cuadro to cuadro + 1
if cuadro > 8 then set cuadro to 1
if espera <= 0 then
	set espera to 6
	try
		set s to do shell script orden as «class utf8»
		set aviso to (character id 9888) & (character id 65039)
		if s is "" then
			set texto to ""
		else
			set texto to s
			set estado to "listo"
			if s starts with (character id 10043) then set estado to "trabajando"
			if (s starts with aviso) or (s starts with (character id 9888)) then set estado to "error"
			if s starts with (character id 9995) then set estado to "te-necesita"
		end if
	on error
		set texto to "error"
		set estado to "error"
	end try
end if
set espera to espera - 1
if texto is "" then
	-- lugar libre: el botón conserva su ancho fijo (MTMR encoge a ancho 0 un botón de AppleScript cuyo guion devuelve "": AppleScriptTouchBarItem.swift:52)
	if puesto is "vacio" then return "libre"
	set puesto to "vacio"
	return {"libre", "vacio"}
end if
if estado is "listo" or estado is "trabajando" then
	set n to ((cuadro - 1) div 2) mod 4 + 1
else
	set n to ((cuadro - 1) mod 4) + 1
end if
set etiqueta to estado & "-" & n
if etiqueta is puesto then return texto
set puesto to etiqueta
return {texto, etiqueta}
