# Nuestro proyecto BB8, explicado paso a paso

**Guía personal y didáctica en español, solicitada por el propietario.**
**Cobertura:** los nueve pasos del proyecto, hasta el informe final E9 y la
preparación analítica inicial del estudio de distancias E9S/S0.

Esta guía reúne la historia, explica las palabras técnicas y señala qué sabemos
y qué sigue abierto. Los informes enlazados contienen las definiciones exactas.
No cambia los criterios de los experimentos ni sus resultados.

La [guía anterior en español](GUIA_EN_ESPANOL_DEL_AVANCE.md) sigue siendo útil
para entender pulsos, fuga y memoria, pero termina en ML/SC. Sus frases como
«todavía no hemos calculado el fallo lógico con decodificación» describen
**aquella etapa histórica**, no el estado actual.

## Cómo leer esta guía

1. Lee primero el resumen y las cuatro distinciones básicas.
2. Recorre los nueve pasos: en cada uno explicamos la pregunta, lo que hicimos,
   lo que aprendimos y el problema pendiente.
3. Al final encontrarás un mapa de problemas, ejemplos para interpretar los
   números, un glosario y enlaces para profundizar.

---

## Resumen: ¿dónde estamos realmente?

**Ya conectamos una matriz electrostática nominal con una simulación cuántica
local, una interfaz de errores con coherencia y fuga, y una estimación del fallo
lógico después de decodificar un circuito BB8.** Además, comprobamos el circuito
y la estadística con métodos independientes.

Eso es un avance importante. Pero la cadena depende de hipótesis físicas y de
lectura que todavía no están calibradas en un dispositivo. Tampoco tenemos una
relación validada entre varias distancias reales y sus matrices de capacitancia.

Por tanto, hoy podemos decir:

> «Dentro de este modelo y de esta ventana del circuito, estas interacciones
> producen estos riesgos lógicos y estos contrastes».

Todavía no podemos decir:

> «Un chip fabricado con esta separación tendrá esa tasa de error» o
> «a partir de esta distancia el dispositivo es seguro».

### Los nueve pasos de un vistazo

| Paso | Pregunta sencilla | Situación actual |
|---|---|---|
| 1. Referencia BB8 | ¿El código y el circuito de comparación funcionan como esperamos? | Reproducidos y comprobados como referencia de software. |
| 2. Modelo físico | ¿Qué dispositivo concreto queremos representar? | Motivo local definido, con hipótesis explícitas. |
| 3. Geometría | ¿Podemos construir el diseño sin cambiar sus conexiones ni generar cortos? | Geometría local histórica reproducible; nuevas variantes analíticas también comprobadas. |
| 4. Electrostática | ¿Qué capacitancias produce el diseño y con qué precisión? | Matriz nominal aceptada; convergencia histórica no cerrada y sin serie C(distancia). |
| 5. Dinámica cuántica | ¿Qué hacen realmente los pulsos sobre esos transmons? | Controles muy mejorados y referencias numéricas comprobadas; metas de compuerta incumplidas. |
| 6. Descripción de errores | ¿Podemos resumir esa dinámica sin perder lo que importa? | Sí para una interfaz y observables concretos; varios resúmenes más simples fallaron. |
| 7. Integración | ¿Está ese proceso colocado correctamente dentro de BB8? | Validado para una inserción local, bajo las hipótesis declaradas; defecto de registros corregido. |
| 8. Riesgo y decodificadores | ¿Cuánto falla la información lógica y cómo cambia al variar interacciones? | Resultados condicionales, 2,6 millones de registros y comparación de decoders; diferencias estadísticas pequeñas no resueltas. |
| 9. Interpretación y distancia | ¿Podemos convertir los resultados en una recomendación física? | Informe/presentación entregados; distancia segura no establecida. Estudio espacial preparado en su etapa inicial. |

En el plan, **G1, G2, …** son criterios de aceptación de cada etapa. No son
compuertas cuánticas como H, CZ o CNOT. Un PASS siempre hay que leerlo junto
con su alcance: puede ser un PASS de software o de una comparación numérica,
sin ser una validación física completa.

## Cuatro distinciones que evitan casi todas las confusiones

### A. El código no es todo el dispositivo físico

BB **[[8,2,2]]** significa ocho qubits de datos, dos qubits lógicos y distancia
dos. Su realización es equivalente a un toric 2×2. El circuito usa además ocho
ancillas: **16 qubits en total**.

La simulación física detallada trata **cuatro transmons**, no los dieciséis a
la vez. El resto del circuito se continúa mediante operaciones y ruido
especificados. No hemos simulado físicamente todo un procesador.

La distancia dos tampoco promete corregir cualquier error arbitrario de un
qubit. Este es un código pequeño de estudio; no hay que atribuirle las garantías
de un código de distancia mayor.

### B. Una compuerta no es un experimento lógico completo

El overlap compara una operación física calculada con su objetivo ideal.
El riesgo lógico compara el resultado final, después de circuitos, ruido,
mediciones y decodificación, con lo que debería haberse obtenido.

**Overlap de 99% no equivale a éxito lógico de 99%.** Son preguntas diferentes.

### C. Simular con más detalle no es cambiar el dispositivo

Reducir el tamaño de los elementos de la malla o el paso temporal refina el
cálculo. Cambiar la separación de los conductores cambia la geometría física.
Los dos tipos de cambio deben estudiarse por separado.

### D. Un modelo numéricamente consistente no es un chip calibrado

Podemos resolver de forma muy consistente las ecuaciones de un modelo al que
le faltan cargas de lectura, decoherencia o una respuesta realista a la fuga.
Comprobar la solución de las ecuaciones y comprobar su correspondencia con un
dispositivo son tareas distintas.

---

## Paso 1. Construir una referencia BB8 confiable

### La pregunta

Antes de añadir física nueva: **¿funcionan correctamente el código, sus
comprobaciones, el orden de operaciones y el decodificador?**

Imagina que queremos medir el efecto de una carretera nueva. Primero hay que
verificar que el mapa y el contador de tráfico originales funcionan. Si fallan,
no podremos atribuir un cambio a la carretera.

### Qué hicimos

- Adoptamos la referencia BB8 corregida y preservamos sus archivos y procedencia.
- Reconstruimos el circuito dos veces y comparamos sus 17 artefactos de referencia.
- Verificamos parámetros del código, operadores lógicos, posiciones de ruido y
  respuestas a errores Pauli individuales.
- Reprodujimos seis ejecuciones de 20.000 muestras: **120.000 en esta etapa**.
- Fijamos el experimento principal: memoria X, tres rondas, SI1000 p=0,001 y
  BP+OSD. La memoria Z sirve como contexto de validación separado.

**Resultado: 13 comprobaciones aprobadas**, con coincidencia de los artefactos
y de los conteos históricos reproducidos.

### Qué problema queda

Aquí no hay un bloqueo principal de software para el estudio actual. El límite
es de interpretación: esta referencia contiene ruido abstracto de circuito,
no una descripción calibrada de nuestros transmons.

**Idea para recordar:** ya tenemos una regla de comparación confiable; eso no
significa que ya tengamos un dispositivo físico validado.

Fuente: [reproducción de la referencia](experiments/P1_2026-11-06_bb8-baseline-reproduction/note.md).

## Paso 2. Elegir qué dispositivo físico estamos imaginando

### La pregunta

Una CNOT dibujada en un circuito no dice qué metales, uniones, pulsos y materiales
la realizan. **¿Qué implementación concreta vamos a estudiar?**

### Qué hicimos

Elegimos un motivo local de cuatro transmons ajustables por flujo:

```text
Pareja prevista 1:    X0 ───── D4
                      ↕        ↕       También existen interacciones cruzadas.
Pareja prevista 2:    X1 ───── D5
```

Las dos interacciones horizontales son las buscadas. Las interacciones entre
parejas son los acoplamientos cruzados o «parásitos» de esta comparación.
El dibujo es conceptual, no un plano a escala.

Para realizar las operaciones usamos rotaciones por microondas y una CZ
controlada por flujo; la combinación H–CZ–H permite construir la CNOT prevista.

Después se seleccionó un stack con silicio, cubierta de vidrio genérico de
**2,2 µm** y un plano físico de tierra superior. Se mantienen explícitas varias
aproximaciones: cargas capacitivas de lectura/control nulas, capacitancia total
de unión CJ=0 y parámetros Josephson que son hipótesis del modelo.

### Qué problema queda

Definir un modelo no demuestra que represente un chip fabricado. El vidrio es
un proxy dieléctrico, no una caracterización criogénica de un material concreto.
Tampoco incluimos toda la infraestructura de lectura y control de un dispositivo.

**Idea para recordar:** elegimos las reglas físicas de nuestro experimento
numérico. Algunas tendrán que contrastarse con hardware para hacer predicciones
experimentales.

Fuentes: [contrato físico](HARDWARE_CONTRACT.md), [stack de vidrio](models/GLASS_TOP_GROUND_V1.md).

## Paso 3. Convertir ese modelo en una geometría reproducible

### La pregunta

**¿Podemos generar los conductores, huecos, tierras y terminales de manera
repetible, manteniendo las conexiones deseadas?**

Un dibujo que parece correcto puede contener un corto, un hueco mal definido
o una etiqueta que conecte el solver al conductor equivocado.

### Qué hicimos

Construimos geometrías a **80, 100, 120 y 160 µm** en la campaña E3 histórica,
con dos construcciones independientes por separación. Pasaron **552
comprobaciones** de esa campaña: geometría, identificadores, conectividad y
artefactos reproducibles.

Más adelante implementamos el stack de vidrio. Para el nuevo estudio espacial
E9S ya comprobamos cuatro candidatos **analíticos** con chip fijo y con los
mismos gaps y solapamientos de las parejas previstas.

### Qué problema queda

**Una geometría correcta no proporciona automáticamente una capacitancia.**
Las variantes históricas de E3 tampoco equivalen a cuatro extracciones EM
aceptadas para el stack actual. Y los nuevos candidatos E9S todavía no son
mallas tridimensionales resueltas.

**Idea para recordar:** sabemos dibujar y comprobar los diseños. Falta medir
numéricamente sus consecuencias eléctricas de forma comparable.

Fuentes: [E3 histórico](experiments/E3_2026-11-06_deterministic-motif/note.md),
[preflight espacial actual](experiments/E9S_2026-11-10_spacing-preflight/note.md).

## Paso 4. Extraer la matriz de capacitancias y evaluar su precisión

### La pregunta

**¿Qué relaciones eléctricas produce esa geometría? ¿Los cambios que vemos son
físicos o errores de discretización?**

La electrostática entrega una matriz C que relaciona cargas Q y voltajes V:

```text
Q = C V
```

Es un mapa eléctrico de los conductores. En la convención Maxwell usada aquí,
los términos fuera de la diagonal son negativos; la capacitancia mutua de
circuito correspondiente es −Cij.

### Qué hicimos y qué aprendimos

Ejecutamos extracciones con Palace, comprobaciones de energía, signos, simetría,
normalización de voltaje y comparaciones independientes. Investigamos también
diferencias entre estimaciones de carga y energía.

Es fundamental separar tres comprobaciones:

1. **Convergencia del solver:** resuelve bien las ecuaciones de la malla elegida.
2. **Convergencia de malla/orden:** refinar la representación espacial no cambia
   demasiado el resultado relevante.
3. **Sensibilidad al dominio:** alejar las fronteras artificiales no cambia
   demasiado ese resultado, manteniendo fijo el dispositivo físico.

La primera no garantiza las otras dos. Las campañas históricas no cerraron G4.
Posteriormente aceptaste como entrada nominal final la solución de vidrio
**h=2 µm, orden p=3**, con separación física nominal de **100 µm**.

### Los tres números que no hay que confundir

| Número | Qué significa |
|---|---|
| 2 µm | Longitud numérica de malla cerca de los bordes. |
| 2,2 µm | Espesor físico del vidrio en el modelo. |
| 100 µm | Separación física nominal entre filas de señales. |

### Qué problema queda

Aceptar la matriz como entrada permite continuar el estudio; **no demuestra
retroactivamente convergencia ni calibración experimental**. Tenemos una matriz
nominal aceptada, no una familia validada C(d).

Además, la precisión necesaria debe juzgarse por cuánto cambia la predicción
de interés: una diferencia pequeña en C puede importar mucho o poco para una
secuencia cuántica larga. No basta elegir un porcentaje universal de tolerancia.

**Idea para recordar:** tenemos un punto de partida eléctrico concreto, con
límites documentados. No tenemos todavía el mapa eléctrico de la distancia.

Fuentes: [matriz nominal](../data/em/bb8_glass_h2_p3_final.json),
[aceptación](experiments/GF_2026-11-07_h2-p3-rs02/owner_acceptance.json),
[problemas históricos de precisión](reviews/E4R_2026-11-06_precision-and-sensitivity/README.md).

## Paso 5. Convertir C en una evolución cuántica con pulsos

### La pregunta

La capacitancia no es una probabilidad de error. **¿Cómo evolucionan los
transmons cuando aplicamos las operaciones que queremos realizar?**

### Qué hicimos

Construimos el Hamiltoniano: la descripción matemática de energías,
interacciones y respuesta a los controles. Se usa C inversa, las energías
Josephson y operadores de carga/coseno multinivel, conservando las seis
interacciones entre los cuatro modos. No lo sustituimos por un modelo ZZ-only.

Un transmon tiene más de dos niveles. Los estados elegidos para la información
forman el espacio computacional; salir de él es **fuga**. Su definición precisa
en estos cálculos utiliza estados del sistema acoplado en reposo.

Los controles iniciales funcionaban mal. Las búsquedas numéricas de pulsos y
fases mejoraron mucho el resultado. También resolvimos problemas del método
de propagación y comparamos pasos temporales y números de niveles.

### Resultado de un bloque seleccionado

Un bloque realiza el motivo local previsto de dos CNOT y dura aproximadamente
**2,032 µs**. No es una ronda completa de corrección de errores.

| Medida | Modelo completo | Modelo nominal sin interacciones cruzadas | Meta existente |
|---|---:|---:|---:|
| Overlap medio con el objetivo | 98,97748% | 98,98531% | ≥99% |
| Fuga media final | 0,29733% | 0,20587% | ≤0,1% |
| Peor fuga entre entradas de la base computacional | 1,25405% | 0,86047% | ≤0,1% |

**Ninguna de las dos columnas cumple las tres metas.** La tercera fila no
pretende ser automáticamente el máximo sobre cualquier superposición posible.

### Qué problema queda

Hay una diferencia entre «calculamos consistentemente esta operación» y
«la operación cumple nuestras metas». Mejorar la precisión del cálculo no
mejora por sí solo el pulso físico modelado.

La columna sin interacciones cruzadas muestra que **eliminar esos términos del
Hamiltoniano nominal no basta para cumplir las metas**. No demuestra que ninguna
geometría pueda funcionar: cambiar realmente C(d) también cambia otros términos.
Sí nos impide prometer que simplemente alejar las parejas arreglará todo.

Y todo el ajuste descrito es calibración **en simulación**, no en laboratorio.

**Idea para recordar:** sabemos mucho mejor qué hacen nuestros pulsos, pero el
funcionamiento deseado sigue siendo un problema abierto.

Fuentes: [mejora de controles](reviews/NAVNIL_PC_2026-11-08/README.md),
[dinámica y memoria](experiments/ML_2026-11-09_coherent-memory-loop/note.md),
[comparación nominal actual](reviews/E9S_2026-11-10_spacing-readiness/README.md).

## Paso 6. Resumir los errores sin borrar su física importante

### La pregunta

Simular todos los niveles de todos los transmons durante todo BB8 sería muy
costoso. **¿Qué información podemos conservar en una descripción más pequeña
para obtener las predicciones que necesitamos?**

### Por qué no basta contar errores

Hay dos dificultades centrales:

- **Coherencia:** las amplitudes tienen fases y pueden interferir. Dos procesos
  con las mismas poblaciones no tienen necesariamente el mismo efecto posterior.
- **Memoria de fuga:** una parte de la población fugada puede regresar o influir
  en operaciones posteriores. No siempre es una pérdida irreversible.

Al repetir bloques observamos retornos de población. Fallaron descripciones
absorbentes de la fuga, reducciones Pauli simples y varios modelos que
intentaban reconstruir o reutilizar el estado reducido.

### Qué sí conseguimos

El desarrollo fue gradual: predictores restringidos de mediciones, instrumentos
de lectura/reset, una transferencia comprobada entre dos motivos y, finalmente,
una interfaz para una ventana del circuito real.

La interfaz utilizada después conserva coherencia en los bloques «vivos» y
etiquetas locales de fuga. Un **codec** es aquí la regla matemática que traduce
las coordenadas del cálculo físico a las coordenadas usadas por el circuito.
No es un pulso de laboratorio que hayamos demostrado implementar.

Para continuar fuera del bloque físico se declararon dos respuestas ideales:

- `dark`: se omite la interacción si participa un elemento fugado.
- `randomize`: si solo uno está fugado, se despolariza por completo el compañero
  que permanece vivo.

También se probó que una lectura fugada produzca un uno con probabilidad
0, 0,5 o 1, antes del ruido de medida ya definido. Son hipótesis de respuesta,
no mediciones experimentales. Dos respuestas por tres lecturas dan **seis
hipótesis por cada memoria X o Z**.

### Qué problema queda

La descripción está validada para **ciertas continuaciones y observables**,
no para reconstruir todo el estado ni para alimentar cualquier evolución
Hamiltoniana posterior. La coherencia descartada entre sectores podría volver
a ser relevante en otra operación.

Tampoco sabemos todavía qué codec, lectura y respuesta de fuga corresponden
a un dispositivo real. Por eso mantenemos varias hipótesis y no elegimos una
como si fuera la verdad del hardware.

**Idea para recordar:** conseguimos un resumen útil para una tarea concreta,
no un modelo universal de todos los errores del dispositivo.

Fuentes: [modelos que fallaron y predictor restringido](reviews/NAVNIL_ML_SC_2026-11-09/README.md),
[transferencia entre motivos](reviews/NAVNIL_E6_TRANSFER_2026-11-09/README.md),
[ventana y límites físicos](reviews/NAVNIL_E6_WINDOW_2026-11-10/README.md).
Los números antiguos de registros de esa última revisión deben leerse con la
corrección del paso 7.

## Paso 7. Colocar el proceso en el lugar correcto de BB8

### La pregunta

**¿Qué ocurre al insertar ese proceso físico en el circuito, respetando las
mediciones, reinicios y demás operaciones?**

Mover un error de antes a después de una medida puede cambiar su efecto.
Contar dos veces el mismo ruido también falsea la comparación.

### Qué hicimos

Sustituimos únicamente dos CX locales de la primera capa: **8→4 y 9→5**.
Conservamos las otras tres capas, las mediciones reales y los resets en su
posición correcta, con el ruido SI1000 una sola vez.

El circuito completo tiene tres rondas, pero **el proceso físico detallado se
inserta una vez en esa ventana**, no en todas las compuertas de todas las rondas.

### Un error que detectamos y corregimos

Una comprobación independiente encontró que algunas consultas de resultados
mezclaban identificadores internos de distintos sectores de fuga. Al aparecer
fuga se asignaban registros internos adicionales.

La corrección identifica cada resultado por **qué medición física representa**,
no por un identificador interno que puede cambiar. Es parecido a enlazar una
respuesta con la pregunta correcta, en vez de asumir que siempre ocupa la misma
fila de una tabla.

Los números de detector/lectura de E6W2 afectados quedaron sustituidos por los
de **E7R corregido**. Los fallos originales siguen guardados. Después se probaron
todos los sectores de fuga y cambios de identificadores para que estados poco
frecuentes no escondieran otra vez el defecto.

### La comparación independiente correcta

Hay que distinguir tres procesos:

| Proceso | Para qué sirve |
|---|---|
| Completo | Incluye todas las interacciones del modelo. |
| Sin parásitos | Quita solo las cuatro interacciones cruzadas del Hamiltoniano. |
| Independiente emparejado | Construye canales independientes entre las dos parejas, conservando sus estados marginales de salida en la inserción para la preparación estudiada. |

El tercer proceso permite estudiar el papel de las correlaciones **sin cambiar
arbitrariamente el comportamiento de cada pareja por separado**. No promete
igualdad de todas las mediciones después de futuras interacciones, ni para
cualquier entrada. Cada brazo físico tiene su propio control emparejado.

### Qué problema queda

La inserción pasa las comprobaciones de su alcance condicional. Eso no autoriza
poner el mismo proceso en cualquier capa ni reutilizarlo con cualquier entrada
fugada. Tampoco elimina las hipótesis físicas del paso 6.

**Idea para recordar:** ya no estamos mirando solo puertas aisladas: sus efectos
llegan a un circuito BB8, con una interfaz comprobada y un alcance preciso.

Fuentes: [integración E7](reviews/NAVNIL_E7_2026-11-10/README.md),
[corrección de registros](E7_RECORD_ALIGNMENT_RECOVERY.md),
[auditoría de todos los sectores](experiments/E7C_2026-11-10_closure-audit/note.md).

## Paso 8. Medir el fallo lógico y comparar interacciones y decodificadores

### La pregunta

**¿Después de medir y decodificar, cuánto falla la información lógica y cómo
cambia ese resultado entre procesos?**

El decodificador interpreta los detectores para inferir una corrección o una
predicción lógica. El evento pL de este estudio es que **al menos uno de los dos
observables lógicos finales quede mal predicho** por experimento completo.

### Dos formas de calcular el resultado

1. **Muestreo Monte Carlo:** repetir experimentos simulados y contar fallos.
   La fracción observada fluctúa y necesita intervalos estadísticos.
2. **Expectativa del modelo finito:** sumar las probabilidades de fallo usando
   el proceso propagado, el circuito y la regla del decoder. Evita el ruido de
   un número finito de tiros, pero conserva los errores numéricos y las
   limitaciones físicas del modelo de entrada.

«Exacto en el modelo finito» no significa «exacto en un chip real».

### A. Resultados nominales

La cohorte principal contiene **52 brazos × 50.000 tiros = 2.600.000 registros**.
Se incluyeron las muestras con fuga: no se descartaron para mejorar el resultado.
Los 120.000 tiros del paso 1 y las muestras diagnósticas son conjuntos separados.

| Memoria | Referencia ideal de la ventana + SI1000 | Proceso físico completo, seis hipótesis |
|---|---:|---:|
| X, principal | 7,7375% | 8,1749–8,2514% |
| Z, validación | 7,7483% | 8,0541–8,0562% |

Son expectativas condicionales del modelo finito. Los rangos de la última
columna son **variación entre hipótesis**, no intervalos de confianza.

Además, completo-menos-independiente emparejado es positivo en X y negativo en Z
en los contextos nominales estudiados. Las correlaciones no perjudican de manera
universal. Que ese contraste sea favorable en Z tampoco significa que todos
los efectos de añadir las interacciones cruzadas sean favorables.

Los contrastes Monte Carlo pequeños siguen **no resueltos con las bandas
simultáneas**. No sustituimos esa conclusión por el signo de una fluctuación.

### B. Barrido de coeficientes físicos, no de distancia

En E8A variamos un coeficiente adimensional **a=0; 0,25; 0,5; 0,75; 1**:

```text
H(a) = H(sin parásitos) + a × [H(completo) − H(sin parásitos)]
```

Se mantuvieron modos, términos diagonales, interacciones previstas, preparación
y controles. Los nuevos puntos interiores se propagaron con el Hamiltoniano;
no se obtuvieron mezclando probabilidades de los extremos.

- Pasaron **120 comprobaciones numéricas** de las tasas.
- Las razones respecto al cero físico de cada curva quedaron entre
  **0,990992 y 1,021549**.
- No hubo un punto registrado donde el riesgo se duplicara respecto a ese cero.
- **29/120** contrastes cumplieron la regla de resolución de trabajo;
  **91/120** quedaron por debajo del piso declarado, incluidos los contrastes cero.

Ese cero es un control Hamiltoniano, no el circuito ideal ni una distancia
infinita. Tampoco se estableció qué sucede entre puntos o fuera del intervalo.

### C. BP+OSD frente a BP+LSD

Aplicamos ambos decoders a **los mismos registros**, con los mismos priors de
ruido de referencia y sin darles etiquetas de fuga adicionales. Es una
comparación pareada: cada muestra sirve para comprobar ambos métodos.

Una primera llamada de LSD sobre síndromes imposibles mostró una limitación de
dominio. La recuperación comprobó cuáles son válidos: **32.768 palabras de
16 bits**, con rango 15. Se conservaron los 16 detectores y todas las muestras.

**Los 52 intervalos pareados simultáneos incluyeron cero y no hubo rechazos
después del ajuste Holm.** Las decisiones sí pueden ser distintas; simplemente
no demostramos superioridad estadística con esta cohorte. Las diferencias de
expectativa exacta fueron pequeñas frente al piso de contraste declarado.

### Qué problema queda

Tenemos resultados lógicos, pero no una medición de hardware ni una superioridad
universal de un decoder. Aumentar los tiros podría reducir incertidumbre
estadística; no validaría por sí solo el modelo físico, las compuertas o C(d).

**Idea para recordar:** llegamos hasta el resultado decodificado. Ahora sabemos
separar lo que predice el modelo, lo que resuelve la muestra y lo que todavía
depende de hipótesis físicas.

Fuentes: [riesgo nominal](reviews/NAVNIL_E7_2026-11-10/README.md),
[barrido E8A](reviews/NAVNIL_E8_2026-11-10/README.md),
[comparación de decoders](reviews/NAVNIL_E8_DECODERS_2026-11-10/README.md).

## Paso 9. Reunir la evidencia y preguntar por una distancia física

### La pregunta

**¿Podemos convertir lo aprendido en una recomendación de separación?**

El recorrido que falta cerrar es:

```text
distancia d → geometría comparable → C(d) → H(d) y controles
            → funcionamiento de las compuertas → riesgo lógico pL(d)
```

### Qué ya entregamos

Un informe, una presentación de 12 diapositivas, figuras, tablas, fuentes,
hashes y herramientas de reconstrucción. Cada resultado importante se conecta
con su evidencia y con sus límites.

**Terminar el informe no significa cerrar todas las preguntas físicas.**

### Por qué todavía no hay una distancia segura

Tenemos una matriz nominal aceptada a 100 µm. Las otras geometrías no vienen
acompañadas de una serie aceptada y comparable de matrices del stack actual.
Refinar la malla de una sola geometría no crea nuevas muestras de distancia.

Tampoco podemos asignar directamente distancias al coeficiente a de E8: una
geometría real puede cambiar las capacitancias propias y los acoplamientos
buscados, no solo los cuatro términos cruzados.

Y si pL no es monótono, ni siquiera una curva espacial bien calculada garantiza
que exista una única separación a partir de la cual todo funcione mejor.

Por eso los resultados mantienen **`safe_spacing_um=null`**. No significa cero
micrómetros, infinito ni «ninguna distancia sirve»: significa **no establecido**.

### Qué empezamos después del informe: E9S

Ya registramos un estudio espacial y ejecutamos su etapa **S0**, analítica:

- Cuatro separaciones: 80/100/120/160 µm.
- Chip fijo de 2920×3000 µm; mismo stack y fronteras primarias.
- Gaps previstos de 20 µm y solapamientos de 30 µm conservados.
- Política principal de pulsos nominales fijos; recalibración por separado.
- Criterios explícitos de funcionamiento y de variación numérica del contraste.

La regla prospectiva de trabajo limita el exceso de riesgo por correlaciones
a **4×10⁻⁴**, con margen observado EM+dinámica de como máximo **8×10⁻⁵** y
admisión separada de compuerta/interfaz. Es una regla de diseño condicional,
no una especificación experimental de fabricación.

S0 comprobó los polígonos y cómo responde C inversa a perturbaciones de C.
**No calculó nuevas matrices C(d), no generó nuevas mallas ni ejecutó dinámica.**
La sensibilidad de C inversa tampoco equivale a la sensibilidad de pL.

Lo siguiente es preparar el adaptador de mallado por separación, reproducir las
dependencias de los controles nominales, revisar su viabilidad y registrar
costes reales de cómputo. Después se decidirá qué pilotos físicos se admiten.

**Idea para recordar:** el informe está terminado; la traducción a ingeniería
espacial sigue abierta y ahora tiene un plan concreto de trabajo.

Fuentes: [informe final](final/BB8_FINAL_2026-11-10/REPORT.md),
[evaluación espacial](final/BB8_FINAL_2026-11-10/SPACING_ASSESSMENT.md),
[nuevo protocolo E9S](PART_9_PHYSICAL_SPACING_STUDY.md),
[situación del siguiente estudio](reviews/E9S_2026-11-10_spacing-readiness/README.md).

---

## ¿Dónde están los problemas, ordenados por tipo?

| Problema | Lo que observamos | Consecuencia práctica |
|---|---|---|
| Precisión electrostática | G4 histórico no cerrado; nominal aceptado por decisión explícita. | La matriz se usa con su condición de entrada nominal, no con una incertidumbre física certificada. |
| Funcionamiento de compuertas | Overlap y fugas no cumplen metas, incluso sin términos cruzados nominales. | Revisar viabilidad de controles; no vender separación como solución automática. |
| Coherencia y memoria | Hay interferencia y retorno de fuga; varios modelos reducidos fallan. | Conservar los mecanismos necesarios y no usar reducciones rechazadas. |
| Lectura e interfaz física | Codec, respuestas a entradas fugadas y lectura no calibrados en hardware. | Mantener hipótesis separadas; no emitir una única tasa de chip. |
| Alcance temporal y espacial | Una inserción local comprobada, no todas las operaciones del dispositivo. | Validar de nuevo antes de extender a otras ventanas o reutilizaciones físicas. |
| Resolución estadística | Contrastes pequeños no resueltos; ninguna ventaja pareada de decoder establecida. | Reportar intervalos y límites; más tiros solo resuelven la parte estadística. |
| Transferencia a distancia | Falta C(d) comparable para el stack actual. | No calcular una distancia segura ni invertir el barrido de coeficientes. |
| Recursos del siguiente estudio | El problema nominal h2/p3 tiene unos 44,45 millones de grados de libertad H1. | Medir tiempo, memoria y almacenamiento antes de admitir la serie completa. |

No todos los problemas son errores de programación. Algunos son limitaciones
de un modelo, otros son incertidumbre numérica o estadística y otros son
preguntas físicas que aún no se han estudiado.

El defecto de registros del paso 7, por ejemplo, **sí se corrigió**. La falta de
C(d), en cambio, no se arregla cambiando un índice ni escribiendo más tests.

## Cómo interpretar bien los números

### Probabilidad, porcentaje y puntos porcentuales

```text
0,08 como probabilidad = 8%.
Un cambio de 8% a 8,1% = 0,1 puntos porcentuales.
Ese mismo cambio es un aumento relativo de 1,25%.
4×10⁻⁴ como probabilidad = 0,04 puntos porcentuales.
```

Una razón de riesgo 1,02 significa 2% más **relativo a su referencia**; no dos
puntos porcentuales más. Siempre hay que preguntar cuál es esa referencia.

### SI1000 p=0,001 frente a pL≈0,08

p es un parámetro del modelo de ruido aplicado a operaciones del circuito.
pL es un evento lógico al final de **todo** el experimento, con muchas
operaciones y dos observables lógicos. No tienen el mismo denominador ni la
misma interpretación. No podemos comparar 0,1% y 8% como si fueran dos tasas
por una misma compuerta.

### Cuatro clases de «incertidumbre» que no deben mezclarse

| Clase | Ejemplo | ¿Más tiros Monte Carlo la elimina? |
|---|---|---|
| Estadística | Variación de una fracción de fallos entre muestras. | La reduce, con diseño adecuado. |
| Numérica | Cambios al refinar malla, tiempo o niveles retenidos. | No; requiere comparaciones numéricas relevantes. |
| De hipótesis | Diferencias entre `dark` y `randomize`. | No; falta caracterizar la respuesta física. |
| De transferencia | No saber qué C corresponde a otra distancia. | No; requiere geometrías/extracciones comparables. |

Que un intervalo de una diferencia incluya cero significa que esa comparación
no resolvió el signo con el procedimiento elegido. **No demuestra igualdad.**
Tampoco la expectativa exacta del modelo vuelve falsas las fluctuaciones de
una muestra: responden preguntas distintas.

### ¿Por qué no descartamos los tiros con fuga?

Porque forman parte de los fallos que el dispositivo podría producir. Quitarlos
respondería otra pregunta: «¿cómo funciona cuando no ocurre fuga?». No sería el
riesgo incondicional del experimento simulado que registramos.

## Lo que no debemos concluir

- «Todos los pasos están completamente validados porque el informe está terminado».
- «137 tests de software prueban que el chip funciona».
- «La matriz nominal aceptada convierte G4 histórico en PASS».
- «Modelo sin parásitos = distancia física infinita».
- «Barrido de coeficientes = barrido de distancias».
- «Overlap de una operación = probabilidad de éxito lógico».
- «Las correlaciones siempre empeoran el resultado».
- «Intervalos que incluyen cero demuestran que los decoders son equivalentes».
- «Podemos reutilizar el canal en cualquier ronda porque funcionó en una ventana».
- «Más muestras solucionarán las hipótesis físicas que aún no hemos validado».

## Glosario para releer los informes

| Palabra | Significado en este proyecto |
|---|---|
| Baseline o referencia | Caso fijo contra el que comparamos los cambios. |
| Ancilla | Qubit auxiliar que participa en las comprobaciones del código. |
| Motivo local | Parte pequeña del dispositivo físico: aquí, cuatro transmons. |
| Terminal | Conductor identificado al que se aplica o mide una condición eléctrica. |
| Malla | División espacial usada para aproximar la solución electrostática. |
| Orden p | Grado de la aproximación del campo en los elementos; no es la probabilidad p de SI1000. |
| Hamiltoniano | Operador que describe energías, interacciones y evolución cuántica. |
| Overlap | Medida registrada de semejanza con la operación objetivo. |
| Fuga | Población fuera del espacio computacional definido. |
| Coherencia | Relaciones de fase que permiten interferencias. |
| Canal | Regla que transforma un estado de entrada en un estado de salida. |
| Instrumento | Descripción de transformación del estado junto con posibles resultados clásicos. |
| Flag o etiqueta de fuga | Registro del sector en el modelo; no implica un sensor experimental validado. |
| Codec | Convención matemática de traducción entre las coordenadas físicas y las del circuito. |
| Marginal | Descripción de una parte del sistema al dejar de observar el resto. |
| Detector | Comprobación construida a partir de mediciones que revela una inconsistencia. |
| Síndrome | Patrón de resultados de comprobación que interpreta el decoder. |
| Decoder | Algoritmo que usa esas comprobaciones para inferir errores o una predicción lógica. |
| Brazo o arm | Una condición concreta del experimento comparativo. |
| Shot o tiro | Una realización muestreada del experimento completo. |
| pL | Probabilidad del evento de fallo lógico definido para ese experimento. |
| Condicional al modelo | Válido bajo las ecuaciones, preparación, lectura y alcance declarados. |
| Hash | Huella digital para identificar los bytes exactos de un archivo. |

## En una frase: qué logramos y qué falta

> **Ya construimos una cadena reproducible desde una entrada eléctrica nominal
> hasta resultados lógicos decodificados de un modelo BB8 local. Lo pendiente
> es cerrar la viabilidad de las compuertas, la respuesta física de lectura/fuga
> y el mapa geometría–capacitancia para convertirla en una recomendación real
> de separación.**

Para navegar por la evidencia completa: [plan del proyecto](../PROJECT_PLAN.md),
[registro de experimentos](experiments/INDEX.md),
[paquete final](final/BB8_FINAL_2026-11-10/README.md).
