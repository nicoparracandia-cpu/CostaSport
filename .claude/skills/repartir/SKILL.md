---
name: repartir
description: Reparte una tarea de Costa Sport entre agentes. Opus planifica y espera aprobación, Explore lee, el escritor ejecuta paso a paso y el vigilador revisa al final. Úsala cuando el usuario escriba /repartir, pida repartir la tarea o pida un trabajo grande (varios archivos, varios pasos o más de una tarea).
---

# Repartir una tarea

Sigue estos pasos en orden. No te saltes la aprobación.

**En todos los encargos** (a Explore, al escritor y al vigilador):

- El agente no ve la conversación: dale todo lo que necesita (el pedido del usuario con sus palabras, el plan aprobado, las decisiones ya tomadas y qué no tocar).
- Termina el encargo pidiéndole que cierre su respuesta con una sección **"Aprendí"** de máximo tres líneas. Al vigilador pídele que la ponga después de su línea de veredicto.

## 1. Plan (lo haces tú)

- Si necesitas contexto para planificar, lee lo justo: uno o dos archivos directo. Si hay que revisar muchos, usa `Explore` antes de planificar.
- Escribe el plan en **pasos cortos y numerados**. Cada paso dice qué archivo se toca, qué cambia y cómo se comprueba que quedó bien.
- Muéstraselo al usuario y **espera su aprobación**. No avances hasta que la dé. Si pide cambios, ajusta el plan y vuelve a mostrarlo.

## 2. Lectura (Explore)

Con el plan aprobado, manda a `Explore` (Agent, subagent_type "Explore") a leer lo que falte para ejecutarlo: funciones, firmas, dónde se usa algo, formato de los datos.

- Pídele respuestas concretas con `ruta:línea`, no resúmenes generales.
- Si lo que ya sabes basta para dar instrucciones exactas, sáltate este paso y dilo.

## 3. Ejecución (escritor)

Dale **un paso a la vez** al `escritor` (Agent, subagent_type "escritor"). Cada encargo debe traer:

- el objetivo del paso y la parte del plan aprobado que le corresponde;
- los archivos y las ubicaciones exactas (`ruta:línea`) según lo que encontró Explore;
- qué cambiar, con el código o el texto esperado cuando sea posible;
- cómo validar: compilación, tests o lo que corresponda.

Después de cada paso, revisa su reporte (y el diff si hace falta) antes de seguir con el siguiente.

**Si un paso falla dos veces** (el escritor no puede cumplirlo, o los tests o la validación fallan después de un segundo intento), **detente**. Explícale al usuario qué paso falló, qué se intentó las dos veces, el error concreto y qué decisión necesitas de él. No sigas con los pasos siguientes.

## 4. Revisión (vigilador)

Cuando terminen todos los pasos, pasa todo por el `vigilador` (Agent, subagent_type "vigilador") con:

- el pedido del usuario, con sus palabras;
- el plan aprobado;
- los archivos cambiados y el resultado de los tests.

Si el vigilador marca algo como pendiente, corrígelo con el escritor (la regla de dos fallos también vale aquí) y vuelve a pedir su revisión una sola vez.

## 5. Entrega

Entrégale al usuario:

1. **Resultado**: qué se hizo, paso por paso, con los archivos cambiados y el resultado de los tests.
2. **Reporte del vigilador**: las tres secciones (quedó bien, falta o está mal, no pudo comprobar) y su veredicto.

Después, revisa los "Aprendí" de todos los agentes y anota en `APRENDIZAJES.md` solo lo que sirva para la próxima vez: decisiones, correcciones del usuario y errores que no hay que repetir. Una línea por aprendizaje, en su sección, sin repetir lo que ya está ahí ni en `CLAUDE.md`. Si el archivo pasa de una página (~50 líneas), propónle al usuario qué quitar.

No hagas commit, push ni PR como parte de esta skill. Eso se pregunta aparte, como siempre.
