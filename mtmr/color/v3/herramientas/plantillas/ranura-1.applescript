-- Ranura 1 de la barra principal: una de las tres que cambian según la app que está al frente (DISENO-V3.md, sección 2).
-- Pregunta la app con path to frontmost application (Standard Additions: corre dentro de MTMR, sin permisos y sin lanzar procesos; 0.7 ms)
-- y devuelve el texto de esa app: con Terminal al frente '/clear'; con cualquier otra, '📋 Área'. Lo que hace al tocarla lo decide
-- acciones.sh con la app real de ese momento (acciones.sh ranura 1). Corre cada @REFRESCO_S@ s. Nunca devuelve texto vacío: MTMR encogería
-- el botón a ancho 0 (AppleScriptTouchBarItem.swift:52).
set t to (character id 128203) & " Área"
try
	if (POSIX path of (path to frontmost application)) ends with "/Terminal.app/" then set t to "/clear"
end try
return t
