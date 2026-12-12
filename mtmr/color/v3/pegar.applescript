use AppleScript version "2.4"
use framework "Foundation"
use framework "AppKit"
use scripting additions

-- Pega un texto en la pestaña de Terminal que está al frente con ⌘V, lo manda con Return y deja el portapapeles como estaba: todos sus elementos y todos sus tipos, imágenes incluidas.
-- Lo llama acciones.sh (acción claude-goal) con osascript. Las demás acciones de Claude teclean; este texto es largo y de varias líneas, así que se pega.
-- Argumentos: 1 texto; 2 tty de la pestaña esperada (/dev/ttysN); 3 nombre del portapapeles (vacío: el general; solo las pruebas usan uno con nombre); 4 modo (real o simulado);
-- 5 y 6 (solo simulado) tty que se 'lee' antes de pegar y antes del Return; 7 (solo simulado) texto de un fallo al mandar las teclas; 8 el comando que da el estado de la sesión de Claude
-- de esa pestaña (el mismo sesion-claude.py que usó acciones.sh antes de pegar); 9 (solo simulado) el estado que se 'lee' antes del Return (vacío: se corre el comando de verdad).
-- Imprime '<resultado> <tipos que no volvieron> <tipos que no se pudieron devolver> <tipos guardados>'. Si algo falla después de cambiar el portapapeles, lo devuelve y repite el error.
-- Resultados: ok, no-guarde (no pudo guardar el portapapeles: no toca nada), no-terminal y otra-pestana (antes de pegar), otra-pestana-despues, no-terminal-despues, te-necesita-despues y
-- sin-sesion-despues (antes del Return: no lo manda) y portapapeles-distinto (solo simulado: a la hora de pegar el portapapeles no traía el texto).
-- En modo simulado no manda ⌘V ni Return a ninguna app y se niega a tocar el portapapeles general: solo corre el guardado, el cambio y la devolución en el portapapeles con nombre.
on run argv
	set texto to item 1 of argv
	set esperada to item 2 of argv
	set nombre to item 3 of argv
	set simulado to ((item 4 of argv) is "simulado")
	set ttyAntes to item 5 of argv
	set ttyDespues to item 6 of argv
	set falla to item 7 of argv
	set comandoEstado to item 8 of argv
	set estadoSimulado to item 9 of argv
	if simulado and nombre is "" then error "la simulacion nunca toca el portapapeles general" number 1
	set pb to my portapapeles(nombre)
	-- 1) guardar TODO lo que hay en el portapapeles; si no se puede, no se toca nada
	try
		set guardado to my guardar(pb)
	on error
		return "no-guarde 0 0 0"
	end try
	set copia to item 1 of guardado
	set sinLeer to item 2 of guardado
	set total to 0
	repeat with pares in copia
		set total to total + (count of pares)
	end repeat
	-- 2) revisar la pestaña, poner el texto, pegar y mandar; pase lo que pase, el portapapeles se devuelve abajo
	set resultado to my revisarAntes(simulado, esperada, ttyAntes)
	set cambiado to false
	set fallo to missing value
	if resultado is "ok" then
		try
			set cambiado to true
			my poner(pb, texto)
			set resultado to my pegarYMandar(pb, texto, esperada, simulado, ttyDespues, falla, comandoEstado, estadoSimulado)
		on error mensaje number numero
			set fallo to {mensaje, numero}
		end try
	end if
	-- 3) devolver el portapapeles (si no se llegó a cambiar, no se toca). Los tipos que no se pudieron leer solo cuentan como perdidos si no reaparecen:
	--    algunos los pone el sistema solo, como el texto sin formato de un texto con formato
	set devueltos to total
	set faltan to 0
	if cambiado then
		set devueltos to 0
		try
			set devueltos to my devolver(pb, copia)
		end try
		try
			set faltan to my cuantosFaltan(pb, sinLeer)
		on error
			set faltan to count of sinLeer -- si no se pudo comprobar, se cuentan como perdidos: mejor avisar de más
		end try
	end if
	if fallo is not missing value then
		set mensajeFallo to item 1 of fallo
		set numeroFallo to item 2 of fallo
		error mensajeFallo number numeroFallo
	end if
	return resultado & " " & faltan & " " & (total - devueltos) & " " & total
end run

on portapapeles(nombre)
	if nombre is "" then return current application's NSPasteboard's generalPasteboard()
	return current application's NSPasteboard's pasteboardWithName:nombre
end portapapeles

-- {lista de elementos (cada uno, una lista de {tipo, datos}), nombres de los tipos cuyos datos no se pudieron leer}
on guardar(pb)
	set copia to {}
	set sinLeer to {}
	set elementos to pb's pasteboardItems()
	if elementos is missing value then return {copia, sinLeer}
	repeat with i from 1 to (elementos's |count|())
		set elemento to (elementos's objectAtIndex:(i - 1))
		set pares to {}
		set tipos to elemento's |types|()
		repeat with j from 1 to (tipos's |count|())
			set tipo to (tipos's objectAtIndex:(j - 1))
			set datos to (elemento's dataForType:tipo)
			if datos is missing value then
				set end of sinLeer to (tipo as text)
			else
				set end of pares to {tipo, datos}
			end if
		end repeat
		if (count of pares) > 0 then set end of copia to pares
	end repeat
	return {copia, sinLeer}
end guardar

-- el texto lleva la marca de 'transitorio' (org.nspasteboard.TransientType) para que los gestores de historial del portapapeles no lo guarden
on poner(pb, texto)
	pb's clearContents()
	if not ((pb's setString:texto forType:"public.utf8-plain-text") as boolean) then error "no pude poner el texto en el portapapeles" number 2
	(pb's setString:"" forType:"org.nspasteboard.TransientType")
end poner

-- cuántos tipos (con sus datos) se volvieron a poner; cada elemento vuelve como un elemento aparte, con sus tipos en el orden en que estaban
on devolver(pb, copia)
	pb's clearContents()
	if (count of copia) is 0 then return 0
	set nuevos to current application's NSMutableArray's alloc()'s init()
	set devueltos to 0
	repeat with pares in copia
		set nuevo to current application's NSPasteboardItem's alloc()'s init()
		repeat with par in pares
			if ((nuevo's setData:(item 2 of par) forType:(item 1 of par)) as boolean) then set devueltos to devueltos + 1
		end repeat
		(nuevos's addObject:nuevo)
	end repeat
	if not ((pb's writeObjects:nuevos) as boolean) then return 0
	return devueltos
end devolver

-- de los tipos que no se pudieron leer, cuántos no están en el portapapeles ya devuelto
on cuantosFaltan(pb, sinLeer)
	if (count of sinLeer) is 0 then return 0
	set presentes to {}
	set elementos to pb's pasteboardItems()
	if elementos is not missing value then
		repeat with i from 1 to (elementos's |count|())
			set tipos to ((elementos's objectAtIndex:(i - 1))'s |types|())
			repeat with j from 1 to (tipos's |count|())
				set end of presentes to ((tipos's objectAtIndex:(j - 1)) as text)
			end repeat
		end repeat
	end if
	set faltan to 0
	repeat with nombre in sinLeer
		if presentes does not contain (contents of nombre) then set faltan to faltan + 1
	end repeat
	return faltan
end cuantosFaltan

on revisarAntes(simulado, esperada, ttyAntes)
	if simulado then
		if ttyAntes is not esperada then return "otra-pestana"
		return "ok"
	end if
	-- con el portapapeles ya guardado y a punto de cambiar, ninguna llamada a otra app puede quedarse colgada: a los 5 s falla y el portapapeles se devuelve
	with timeout of 5 seconds
		tell application "System Events"
			if (name of first application process whose frontmost is true) is not "Terminal" then return "no-terminal"
		end tell
		if my ttyAlFrente() is not esperada then return "otra-pestana"
	end timeout
	return "ok"
end revisarAntes

on pegarYMandar(pb, texto, esperada, simulado, ttyDespues, falla, comandoEstado, estadoSimulado)
	if simulado then
		-- sin teclas: solo lo que se puede comprobar sin mandarle nada a ninguna app (a la hora de pegar, el portapapeles trae el texto y su marca de transitorio)
		if ((pb's stringForType:"public.utf8-plain-text") as text) is not texto then return "portapapeles-distinto"
		if (pb's |types|() as list) does not contain "org.nspasteboard.TransientType" then return "portapapeles-distinto"
		if falla is not "" then error falla number -1
		if ttyDespues is not esperada then return "otra-pestana-despues"
		return my revisarSesion(comandoEstado, estadoSimulado)
	end if
	with timeout of 5 seconds
		tell application "System Events" to keystroke "v" using command down
		delay 0.5 -- a que Terminal lea el portapapeles
		if my ttyAlFrente() is not esperada then return "otra-pestana-despues"
		set motivo to my revisarSesion(comandoEstado, "")
		if motivo is not "ok" then return motivo
		tell application "System Events"
			if (name of first application process whose frontmost is true) is not "Terminal" then return "no-terminal-despues"
			key code 36
		end tell
	end timeout
	delay 0.3 -- el portapapeles sigue con el texto un poco más, por si Terminal tardara en leerlo
	return "ok"
end pegarYMandar

-- justo antes del Return (que contestaría una pregunta o aprobaría un permiso): la sesión de Claude de esa pestaña sigue viva y no te necesita.
-- El estado lo da el comando de acciones.sh (sesion-claude.py: trabajando, te-necesita, error, listo o ninguna); en simulado puede venir ya 'leído'.
on revisarSesion(comando, simulada)
	set estado to simulada
	if estado is "" then
		try
			set estado to do shell script comando
		on error
			set estado to "ninguna"
		end try
	end if
	if estado is "te-necesita" then return "te-necesita-despues"
	if estado is not in {"trabajando", "error", "listo"} then return "sin-sesion-despues"
	return "ok"
end revisarSesion

on ttyAlFrente()
	try
		tell application "Terminal"
			return tty of selected tab of front window
		end tell
	on error
		return "ninguna"
	end try
end ttyAlFrente
