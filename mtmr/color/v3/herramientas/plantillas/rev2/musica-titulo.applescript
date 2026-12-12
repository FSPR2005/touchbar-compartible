-- Botón de música: barras de ecualizador y 'canción – artista' que se desplaza mientras Spotify suena; quieto en pausa.
-- La canción va primero: quieto o en pausa el texto se corta a 12 letras y así se ve el nombre de la canción, no solo el artista.
-- MTMR vuelve a pintar el botón en cada ejecución si el guion devuelve una lista (cambia el ícono, con una imagen nueva) y
-- casi no gasta nada si devuelve solo el texto y es igual al anterior (medido con AppKit). Por eso solo se devuelve el
-- ícono cuando cambia: en reposo el botón cuesta casi cero y la animación cuesta solo mientras algo se mueve.
-- Corre cada 0.5 s. A Spotify solo se le pregunta cada 7 ejecuciones (3.5 s); lo demás es aritmética en proceso.
property cuadro : 0
property espera : 0
property estado : "cerrado"
property linea : ""
property pos : -4
property ventana : 13
property puesto : ""

set cuadro to cuadro + 1
if cuadro > 4 then set cuadro to 1
if espera <= 0 then
	set espera to 7
	-- [SPOTIFY-INICIO]
	try
		if application id "com.spotify.client" is not running then
			set estado to "cerrado"
			set linea to ""
		else
			with timeout of 2 seconds
				tell application id "com.spotify.client"
					set parado to (player state is stopped)
					set suena to (player state is playing)
					if parado then
						set nueva to ""
					else
						set nueva to (name of current track) & " " & (character id 8211) & " " & (artist of current track)
					end if
				end tell
			end timeout
			if suena then
				set estado to "suena"
			else
				set estado to "pausa"
			end if
			if nueva is not linea then
				set linea to nueva
				set pos to -4
			end if
		end if
	on error errMsg number errNum
		if errNum is -1743 then
			set estado to "permiso"
		else
			set estado to "cerrado"
		end if
		set linea to ""
	end try
	-- [SPOTIFY-FIN]
end if
set espera to espera - 1
if estado is "permiso" then return my salida("Dar permiso", "eq-play")
if linea is "" then return my salida("Spotify", "eq-play")
set largo to count characters of linea
if largo <= ventana then
	set vista to linea
else if estado is "suena" then
	set base to linea & "     "
	set pos to pos + 1
	if pos >= (count characters of base) then set pos to -4
	set p to pos
	if p < 0 then set p to 0
	if p is 0 then
		set rotada to base
	else
		set rotada to (text (p + 1) thru -1 of base) & (text 1 thru p of base)
	end if
	set vista to text 1 thru ventana of rotada
else
	set vista to (text 1 thru (ventana - 1) of linea) & (character id 8230)
end if
if estado is "suena" then return my salida(vista, "eq-" & cuadro)
return my salida(vista, "eq-pausa")

on salida(t, etiqueta)
	if etiqueta is puesto then return t
	set puesto to etiqueta
	return {t, etiqueta}
end salida
