Goal de la sesión. Ayúdame a fijar el objetivo de esta sesión y a dárselo a un subagente sin inventar nada. Sigue estos pasos en orden, sin saltarte ninguno.

1. Junta lo que ya se sabe.
- Lee esta conversación completa y los archivos de estado de la carpeta de trabajo que existan (CONTINUAR.md, DECISIONES.md, HANDOFF.md o el que use el proyecto).
- Haz dos listas. En la primera va lo que yo dije o está escrito, con mis palabras o con el archivo y la línea. En la segunda va lo que tú supones. Nada de la segunda lista entra al objetivo hasta que yo lo confirme.

2. Pregúntame todo lo que haga falta para no adivinar.
- No hay límite de preguntas. Sigue preguntando hasta que puedas escribir el objetivo sin ninguna suposición.
- Pregunta en tandas de 3 como máximo. En cada pregunta pon lo que ya sabes y tu propuesta de respuesta, para que yo solo diga "sí" o la corrija.
- Cubre lo que no esté claro: qué quiero lograr, para quién es, qué entrega espero y dónde va a vivir, cómo vamos a saber que quedó, qué no se puede tocar, qué ya se decidió, fechas y límites de dinero, de tiempo o de uso.
- Si algo lo puedes averiguar tú (leyendo archivos, con un comando que solo lea o buscando en la conversación), averígualo en vez de preguntarme, y dime de dónde lo sacaste.
- Si una respuesta mía choca con algo escrito antes, enséñame las dos versiones y pregúntame cuál vale.

3. Escribe el objetivo.
- Una frase con el objetivo y otra con cómo sabremos que está terminado, de forma que se pueda comprobar: un comando, un archivo, una foto o algo que yo pueda ver.
- Enséñamelo y espera a que diga que está bien.

4. Arma el prompt para el subagente.
El subagente no ve esta conversación, así que el prompt tiene que traer todo lo que necesita:
- el objetivo y cómo se comprueba que está terminado;
- el contexto y las rutas exactas (archivos, carpetas y comandos) y qué leer primero;
- las decisiones ya tomadas, que no se reabren;
- las reglas de este perfil que aplican: ámbitos, confidencialidad, qué necesita mi OK, push y cuidado de los recursos de la Mac;
- qué no debe tocar;
- qué debe entregar, dónde y en qué formato;
- que compruebe su trabajo antes de decir que terminó, y que marque lo que no pudo comprobar en vez de inventarlo;
- que si le falta un dato se detenga y lo diga, en lugar de suponerlo.
Escoge el modelo según las reglas del perfil y dime cuál y por qué, en una línea.

5. Revísalo conmigo.
- Enséñame el prompt completo y la lista de supuestos que quedaron. Debería estar vacía; si no lo está, vuelve al paso 2.
- No lances nada hasta que yo diga "va".

6. Lanza y verifica.
- Con mi "va", lanza un subagente con ese prompt.
- Cuando termine, revisa tú lo que entregó contra el criterio de terminado: abre los archivos y corre los comandos. Luego dime en pocas líneas qué hizo, qué comprobaste y qué falta.
