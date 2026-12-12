-- Ranura 2 de la barra principal: una de las tres que cambian según la app que está al frente (DISENO-V3.md, sección 2).
-- Pregunta la app con path to frontmost application (Standard Additions: corre dentro de MTMR, sin permisos y sin lanzar procesos; 0.7 ms)
-- y devuelve el texto de esa app: Terminal 'Cierre'; Chrome (cualquier instancia) '@ETIQUETA_SITIO@'; cualquier otra 'Chrome'. Lo que hace al
-- tocarla lo decide acciones.sh con la app real de ese momento (acciones.sh ranura 2). Corre cada @REFRESCO_S@ s. Nunca devuelve texto vacío:
-- MTMR encogería el botón a ancho 0 (AppleScriptTouchBarItem.swift:52).
set t to "Chrome"
try
	set ruta to POSIX path of (path to frontmost application)
	if ruta ends with "/Terminal.app/" then
		set t to "Cierre"
	else if ruta ends with "/Google Chrome.app/" then
		set t to "@ETIQUETA_SITIO@"
	end if
end try
return t
