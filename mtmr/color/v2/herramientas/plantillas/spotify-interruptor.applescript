-- Aleatorio / repetir de Spotify con luz verde si está activo; se pregunta cada 2 s, solo con el panel abierto.
property puesto : ""
set activo to false
try
	if application id "com.spotify.client" is running then
		with timeout of 2 seconds
			tell application id "com.spotify.client" to set activo to @PROPIEDAD@
		end timeout
	end if
end try
if activo then
	set etiqueta to "@ICONO@-on"
else
	set etiqueta to "@ICONO@-off"
end if
if etiqueta is puesto then return "@ROTULO@"
set puesto to etiqueta
return {"@ROTULO@", etiqueta}
