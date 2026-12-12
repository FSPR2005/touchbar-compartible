-- Botón de interruptor con luz: pregunta el estado a acciones.sh (cada 3 s, solo con el panel abierto).
property orden : "/bin/sh __CASA__/touchbar/mtmr/color/v3/acciones.sh estado wifi"
property puesto : ""
set s to "off"
try
	set s to do shell script orden
end try
if s is "on" then
	set etiqueta to "luz-on"
else
	set etiqueta to "luz-off"
end if
if etiqueta is puesto then return "Wi-Fi"
set puesto to etiqueta
return {"Wi-Fi", etiqueta}
