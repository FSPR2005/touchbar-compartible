-- Progreso de Spotify en un botón: '1:23 ▮▮▮▮▯▯▯▯'. En el panel Música lleva también el total: '1:23 ▮▮▮▮▮▮▯▯▯▯▯▯ 3:45'.
--
-- La hora del botón sale del reloj del sistema: entre una pregunta y otra no se le manda nada a Spotify. Se le pregunta cada 5 s (por reloj,
-- no por cuenta de ejecuciones) y enseguida si hubo un salto o un cambio desde un botón (archivo de marca) o si, según el reloj, la canción
-- acaba de terminar (entonces ya empezó la que sigue: se vuelve a preguntar cada segundo hasta verla, no hasta 5 s después). Al preguntar se
-- ve si cambió la canción, si cambió el estado (suena, pausa) o si la posición real se aparta más de 2 s de la calculada (así el contador no
-- se mueve por un desfase de 1 s). Un cambio hecho en la app de Spotify a media canción (pausa, otra canción, mover la barra) se nota en la
-- siguiente pregunta: hasta 5 s después.
-- Corre cada 0.7 s: menos de 1 s para que ningún segundo se salte aunque otra ejecución de la misma cola lo retrase unas décimas (cada una de
-- las pocas que lanzan Python tarda unos 90 ms). Cada ejecución cuesta CPU en MTMR aunque el texto no cambie (CustomButtonTouchBarItem.swift:89-94
-- pone imagePosition y el título en cada refresco), por eso no es más rápido; el texto cambia una vez por segundo.
--
-- Nombres exactos del diccionario de Spotify (Spotify.sdef), en 'application id "com.spotify.client"':
--   player state     enumeración ePlS: stopped, playing, paused                    (línea 28)  solo lectura
--   player position  real, en SEGUNDOS                                             (línea 31)  se lee y se escribe
--   current track    → duration (entero), id (texto), name, artist                 (líneas 22 y 47-79)
-- duration: el diccionario dice 'en segundos' (línea 59) pero Spotify suele devolver milisegundos: sin poder comprobarlo (no se manda
-- ningún evento a Spotify al diseñar esto) el guion acepta las dos; un valor de 10000 o más que cabe como milisegundos se toma así.
-- Nunca devuelve texto vacío: MTMR encoge a ancho 0 un botón de AppleScript cuyo guion devuelve "" (AppleScriptTouchBarItem.swift:52).
property ancho : 116
property conTotal : false
property marcaRuta : "/tmp/touchbar-501/musica-salto"
-- Ancho en pt de cada carácter a 15 pt, medido con AppKit (herramientas/medir-glifos): ▮ y ▯ (Menlo) miden lo mismo; las cifras de la letra del sistema
-- miden distinto, así que cada una lleva detrás los espacios finos que la igualan a la más ancha (el 4): el texto no baila al cambiar los números.
property celda : 9.0308
property dig : 9.4189
property dosp : 4.2188
property sepJuega : 6.6797
property sepTotal : 3.9844

property estado : "cerrado"
property pos0 : 0
property t0 : missing value
property dur : 0
property pista : ""
property marcaVista : "?"
property tPregunta : missing value
property rellenos : missing value
property figura : ""
property espFino : ""
property espPelo : ""
property nCeldas : 8
property mdig : 1
property conHoras : false
property etqTotal : ""
property ultimoS : -1
property ultimoEstado : ""
property ultimoLlenas : -1
property ultimoTexto : "Spotify"
property barraLlenas : -1
property barraTexto : ""
property esperaMarca : 0

if rellenos is missing value then my preparar()
set ahora to (current date) -- [RELOJ]
if tPregunta is missing value then set tPregunta to ahora - 100
set marca to my leerMarca()
set forzar to (marca is not marcaVista)
-- el reloj dice que la canción terminó: la siguiente ya empezó; se pregunta cada segundo (no cada 5 s) hasta verla o hasta que cambie el estado
set alFinal to (estado is "suena" and dur > 0 and (my posicionAhora(ahora)) ≥ dur)
if forzar or ((ahora - tPregunta) ≥ 5) or (alFinal and (ahora - tPregunta) ≥ 1) then
	set marcaVista to marca
	set tPregunta to ahora
	set qEstado to "cerrado"
	set qPos to 0
	set qDur to 0
	set qPista to ""
	-- [SPOTIFY-INICIO]
	try
		if application id "com.spotify.client" is running then
			with timeout of 2 seconds
				tell application id "com.spotify.client"
					set estadoSp to player state
					if estadoSp is stopped then
						set qEstado to "parado"
					else
						set qPos to player position
						set qDur to duration of current track
						set qPista to id of current track
						if estadoSp is playing then
							set qEstado to "suena"
						else
							set qEstado to "pausa"
						end if
					end if
				end tell
			end timeout
		end if
	on error errMsg number errNum
		if errNum is -1743 then
			set qEstado to "permiso"
		else
			set qEstado to "cerrado"
		end if
	end try
	-- [SPOTIFY-FIN]
	if qDur ≥ 10000 and qPos ≤ (qDur / 1000) + 2 then set qDur to qDur / 1000
	if qEstado is "suena" or qEstado is "pausa" then
		-- la posición que daba el reloj hasta ahora, para no mover el contador por un desfase menor de 2 s
		set calculada to my posicionAhora(ahora)
		if forzar or (qPista is not pista) or (qEstado is not estado) or (qPos - calculada) > 2 or (calculada - qPos) > 2 then
			set pos0 to qPos
			set t0 to ahora
		end if
		if qPista is not pista or qDur is not dur then
			set pista to qPista
			set dur to qDur
			my fijarFormato()
		end if
	end if
	set estado to qEstado
end if

if estado is "permiso" then return "Dar permiso"
if estado is "cerrado" or estado is "parado" or dur ≤ 0 then return "Spotify"

set s to (my posicionAhora(ahora)) div 1
if s > (dur div 1) then set s to dur div 1
if s < 0 then set s to 0
set llenas to round ((s / dur) * nCeldas)
if llenas > nCeldas then set llenas to nCeldas
if llenas < 0 then set llenas to 0
-- si nada cambió desde el último cuadro se devuelve el mismo texto y MTMR no repinta
if s is ultimoS and estado is ultimoEstado and llenas is ultimoLlenas then return ultimoTexto
if llenas is not barraLlenas then
	-- la barra solo se rehace cuando cambia el número de celdas llenas (cada unos segundos)
	set barraTexto to ""
	repeat with i from 1 to nCeldas
		if i ≤ llenas then
			set barraTexto to barraTexto & (character id 9646)
		else
			set barraTexto to barraTexto & (character id 9647)
		end if
	end repeat
	set barraLlenas to llenas
end if
if estado is "pausa" then
	set sep to character id 8214
else
	set sep to " " & espFino & espPelo
end if
set texto to (my etiqueta(s)) & sep & barraTexto
if conTotal then set texto to texto & " " & etqTotal
set ultimoS to s
set ultimoEstado to estado
set ultimoLlenas to llenas
set ultimoTexto to texto
return texto

on preparar()
	set espFino to character id 8201
	set espPelo to character id 8202
	set figura to character id 8199
	set rellenos to {"", espFino & espPelo, espPelo, "", "", "", "", espPelo, "", ""}
end preparar

on leerMarca()
	-- [MARCA-INICIO]
	if esperaMarca > 0 then
		set esperaMarca to esperaMarca - 1
		return marcaVista
	end if
	try
		return (read POSIX file marcaRuta as «class utf8»)
	on error
		-- todavía no hay archivo de marca (lo crea la primera acción de música): un intento fallido cuesta 0.7 ms, así que no se repite en 10 ejecuciones
		set esperaMarca to 10
		return marcaVista
	end try
	-- [MARCA-FIN]
end leerMarca

on posicionAhora(ahora)
	if estado is "suena" and t0 is not missing value then return pos0 + (ahora - t0)
	return pos0
end posicionAhora

-- cuántas cifras llevan los minutos, si hay horas y cuántas celdas caben; solo cambia con la canción
on fijarFormato()
	set conHoras to (dur ≥ 3600)
	set k to 1
	if conTotal then set k to 2
	if conHoras then
		set nDig to (count characters of ((dur div 3600) as text)) + 4
		set nDos to 2
	else
		set mdig to count characters of ((dur div 60) as text)
		set nDig to mdig + 2
		set nDos to 1
	end if
	set libre to ancho - ((nDig * dig + nDos * dosp) * k) - sepJuega
	if conTotal then set libre to libre - sepTotal
	set nCeldas to libre div celda
	if nCeldas < 2 then set nCeldas to 2
	set etqTotal to my etiqueta(dur div 1)
	set ultimoS to -1
	set barraLlenas to -1
end fijarFormato

on etiqueta(seg)
	if conHoras then
		-- camino general (canciones de una hora o más: casi nunca): se compensa carácter por carácter
		set h to seg div 3600
		set m to (seg mod 3600) div 60
		set sc to seg mod 60
		return my compensar((h as text) & ":" & (text -2 thru -1 of ("0" & m)) & ":" & (text -2 thru -1 of ("0" & sc)))
	end if
	-- camino rápido: cada cifra con sus espacios finos, sin recorrer el texto
	set m to seg div 60
	set sc to seg mod 60
	set d1 to sc div 10
	set d2 to sc mod 10
	set cola to ":" & (d1 as text) & (item (d1 + 1) of rellenos) & (d2 as text) & (item (d2 + 1) of rellenos)
	if mdig is 1 then return ((m as text) & (item (m + 1) of rellenos)) & cola
	set d0 to m div 10
	set u0 to m mod 10
	if d0 is 0 then return figura & (u0 as text) & (item (u0 + 1) of rellenos) & cola
	return (d0 as text) & (item (d0 + 1) of rellenos) & (u0 as text) & (item (u0 + 1) of rellenos) & cola
end etiqueta

-- después de cada cifra, los espacios finos que la igualan a la más ancha
on compensar(t)
	set r to ""
	repeat with i from 1 to (count characters of t)
		set ch to character i of t
		set r to r & ch
		set k to offset of ch in "0123456789"
		if k > 0 then set r to r & (item k of rellenos)
	end repeat
	return r
end compensar
