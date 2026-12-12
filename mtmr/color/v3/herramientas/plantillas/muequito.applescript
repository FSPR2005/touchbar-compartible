-- Muñequito de Claude: resumen de todas las sesiones, animado por cuadros.
-- MTMR compila este guion una vez y lo vuelve a ejecutar cada 0.5 s (AppleScriptTouchBarItem.swift:28,57,74),
-- así que las propiedades guardan el cuadro y el último estado leído.
-- MTMR vuelve a pintar el botón en cada ejecución si el guion devuelve una lista (cambia el ícono, con una imagen nueva) y
-- casi no gasta nada si devuelve solo el texto y es igual al anterior (medido con AppKit). Por eso solo se devuelve el
-- ícono cuando cambia: en reposo el botón cuesta casi cero y la animación cuesta solo mientras algo se mueve.
-- claude-barra.py solo corre cuando `espera` llega a 0: cada @ESPERA@ ejecuciones, o sea cada @SEGUNDOS@ s (la v2 lo corría cada 5 s).
-- {{si P1}}
-- P-1: antes de lanzar Python mira qué app está al frente (path to frontmost application: 0.8 ms, sin permisos ni procesos) y, si es la
-- ventana de inicio de sesión (pantalla bloqueada) o el protector de pantalla, no lo lanza: nadie mira la barra. Al volver, el resumen se
-- pone al día en @SEGUNDOS@ s como mucho.
-- {{fin}}
-- {{si CLAUDES}}
-- Cada @MINUTOS_CLAUDES@ min deja en la base de uso cuántas sesiones hay por ámbito y estado (registrar.py claudes, en segundo plano).
-- {{fin}}
-- Cadencia: 'trabajando' y 'listo' cambian de cuadro cada 1 s (el guion corre cada 0.5 s y avanza un cuadro cada 2 ejecuciones);
-- 'te necesita' y 'error' cada 0.5 s, para que se noten.
property orden : "@PY@ @BARRA@ resumen"
property cuadro : 0
property espera : 0
property texto : ""
property estado : "listo"
property puesto : ""
-- {{si CLAUDES}}
property esperaClaudes : 0
property ordenClaudes : "@PY@ @REGISTRAR@ claudes >/dev/null 2>&1 &"
-- {{fin}}

set cuadro to cuadro + 1
if cuadro > 8 then set cuadro to 1
if espera <= 0 then
	set espera to @ESPERA@
-- {{si P1}}
	if my sinMirar() is false then
-- {{fin}}
-- {{indentar si P1}}
	try
		set s to do shell script orden as «class utf8»
		set aviso to (character id 9888) & (character id 65039)
		if s is "" then
			set texto to "Sin sesiones"
			set estado to "listo"
		else
			set texto to s
			set estado to "listo"
			if s contains (character id 10043) then set estado to "trabajando"
			if (s contains aviso) or (s contains (character id 9888)) then set estado to "error"
			if s contains (character id 9995) then set estado to "te-necesita"
		end if
	on error
		set texto to "error"
		set estado to "error"
	end try
-- {{fin}}
-- {{si P1}}
	end if
-- {{fin}}
end if
set espera to espera - 1
-- {{si CLAUDES}}
set esperaClaudes to esperaClaudes - 1
if esperaClaudes <= 0 then
	set esperaClaudes to @ESPERA_CLAUDES@
	try
		do shell script ordenClaudes
	end try
end if
-- {{fin}}
if estado is "listo" or estado is "trabajando" then
	set n to ((cuadro - 1) div 2) mod 4 + 1
else
	set n to ((cuadro - 1) mod 4) + 1
end if
set etiqueta to estado & "-" & n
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
