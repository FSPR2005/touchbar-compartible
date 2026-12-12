property n : 0
property espera : 0
property texto : "inicio"
set n to n + 1
if espera ≤ 0 then
	set espera to 3
	set texto to "tick" & n
end if
set espera to espera - 1
set faro to character id 128994
return {texto & " " & faro & " " & (length of faro), "frame-" & n}
