# Guía sencilla: de la capacitancia a los errores cuánticos

**Resumen personal en español, solicitado por el propietario del proyecto.**
Esta guía explica los resultados documentados de las campañas de dinámica,
calibración y modelos reducidos hasta `SC_2026-11-09_spectral-closure`.
Los informes técnicos enlazados al final contienen las precisiones y evidencias.

> **Lectura actualizada:** la [guía de los nueve pasos](GUIA_EN_ESPANOL_DE_LOS_9_PASOS.md)
> incluye los resultados posteriores de integración, decodificación, informe
> final y preparación del estudio de distancias. Esta guía conserva su alcance
> histórico hasta ML/SC; las tareas pendientes que menciona corresponden a ese
> momento del proyecto.

## 1. ¿Vamos bien?

**Sí, vamos bien como investigación: hemos aprendido cosas concretas, comprobado
la precisión de los cálculos y encontrado una herramienta útil para ciertas
predicciones.** Pero todavía no hemos demostrado que el dispositivo real
funcione así ni que proteja información mediante corrección de errores.

El avance no consiste solamente en conseguir un porcentaje alto. También
consiste en identificar qué errores aparecen, qué simplificaciones fallan y
qué podemos predecir de forma confiable dentro del modelo estudiado.

**Un resultado negativo bien comprobado también es un resultado científico.**
Por ejemplo, demostrar que una representación sencilla pierde efectos
importantes nos evita usarla después y sacar conclusiones equivocadas.

## 2. ¿Cuál es la pregunta del proyecto?

Queremos conectar estas dos cosas:

> ¿Cómo influye el diseño físico del dispositivo en los errores y qué efecto
> pueden tener esos errores sobre la corrección de errores cuánticos?

El recorrido es:

**Geometría → capacitancia → interacciones cuánticas → puertas → errores →
mediciones del código → protección de la información.**

El código estudiado es **BB [[8,2,2]]**. Tiene ocho qubits de datos y codifica
dos qubits lógicos. El circuito de referencia utiliza también ocho ancillas
para las comprobaciones. Nuestra simulación física detallada cubre un
**motivo local de cuatro transmons**, no todo el circuito físico a la vez.

## 3. El punto de partida: extrajimos la capacitancia

La simulación electromagnética produjo una **matriz de capacitancias**.
Relaciona las cargas y los voltajes de los conductores del diseño.

Podemos imaginarla como un mapa de las conexiones eléctricas, incluidas
conexiones que no buscamos intencionalmente.

En el motivo local estudiamos dos parejas:

```text
Pareja 1: X0 — D4       Pareja 2: X1 — D5
```

Las interacciones dentro de cada pareja son las previstas para las puertas.
Las interacciones adicionales entre parejas son los **acoplamientos parásitos**
de esta comparación.

**La capacitancia por sí sola no dice qué tan buena será una puerta cuántica.**
Necesitamos describir la evolución del dispositivo cuando aplicamos controles.

## 4. Construimos un modelo cuántico del dispositivo

Combinamos la capacitancia con los parámetros de las uniones Josephson para
construir el **Hamiltoniano**: las ecuaciones que describen las energías,
interacciones y respuesta a los pulsos.

Aquí, un **modelo** es una representación matemática que ejecutamos en la
computadora para predecir el comportamiento del dispositivo.

Un transmon tiene más de dos niveles de energía. Para usarlo como qubit elegimos
dos, llamados `|0⟩` y `|1⟩`, pero también existen `|2⟩`, `|3⟩` y otros.
Por eso incluimos varios niveles por transmon en la simulación.

Si al terminar una operación queda población fuera del espacio computacional
elegido, eso es **fuga**. En los cálculos usamos un espacio computacional
definido a partir de los estados del sistema acoplado en reposo; la imagen de
los niveles individuales sirve como explicación intuitiva.

## 5. Aplicamos pulsos para realizar puertas

Usamos dos clases de controles:

- **Microondas:** producen rotaciones de los qubits.
- **Flujo:** cambia temporalmente las energías y permite realizar las CZ.

Combinamos estas operaciones para construir una secuencia de dos CNOT.
Después preguntamos si la evolución calculada coincide con la operación ideal.

### Las dos medidas que hay que distinguir

| Medida | Pregunta que responde |
|---|---|
| Solapamiento medio con la operación ideal | ¿Qué tanto se parece la operación calculada a la que queríamos? |
| Fuga final | ¿Cuánta población termina fuera del espacio computacional? |

La **fuga media** promedia las entradas computacionales consideradas.
La **peor fuga** que reportamos es la mayor entre las entradas de la base
computacional; no es automáticamente el máximo sobre todas las superposiciones.

**Tener poca fuga no garantiza una puerta correcta:** también puede haber
rotaciones o fases equivocadas. Tampoco debe interpretarse un solapamiento del
99 % como una probabilidad universal de que cualquier cálculo funcione.

## 6. Calibramos los pulsos en simulación

Los primeros pulsos produjeron mucha fuga y una evolución muy alejada del
objetivo. Ajustamos sus amplitudes, frecuencias, duraciones, formas y fases.

También usamos **DRAG**, una modificación del pulso que puede reducir
transiciones no deseadas hacia niveles adicionales.

Los resultados mejoraron mucho:

- Las CNOT estudiadas por pareja superaron el **99 % de solapamiento**.
- La secuencia completa de cuatro modos quedó cerca del **98,98 %**.
- Un loop local posterior seleccionó **añadir 1 ns a la permanencia de la
  primera CZ**, junto con las correcciones de fase registradas.

Ese último ajuste redujo la peor fuga del modelo completo de aproximadamente
**1,480 % a 1,254 %**, a cambio de un pequeño descenso del solapamiento.
El resultado confirmado fue aproximadamente **98,977 %** de solapamiento y
**0,297 %** de fuga media.

**Fue una mejora del equilibrio entre error y fuga, no una mejora de todas las
medidas simultáneamente.** Las pruebas locales de la segunda CZ no mejoraron
el criterio registrado y se conservaron los controles anteriores.

Todo esto es **calibración numérica**, no calibración experimental de un chip.
Las búsquedas fueron acotadas y no demuestran que hayamos encontrado los mejores
pulsos posibles.

## 7. Comprobamos la precisión del cálculo

Una simulación avanza mediante pequeños **pasos temporales**. Reducirlos permite
seguir con más detalle los cambios rápidos, pero requiere más cálculos.

Por ejemplo, un pulso de 80 ns necesita aproximadamente:

- 80 pasos si el paso temporal es de 1 ns.
- 8.000 pasos si es de 0,01 ns.

**Un paso menor no acorta la puerta física:** solamente refina el cálculo.

Repetimos las simulaciones con pasos más pequeños y más niveles por transmon.
Las comparaciones finales de la secuencia y de sus repeticiones **pasaron las
tolerancias de trabajo registradas**.

Esto da evidencia de consistencia numérica del modelo finito. No demuestra
que estén incluidos todos los efectos de un dispositivo real.

## 8. Separamos el efecto de los acoplamientos parásitos

Comparamos los mismos controles en dos versiones del Hamiltoniano:

1. **Completa:** conserva todas las interacciones.
2. **Sin parásitos entre parejas:** elimina solamente esas interacciones.

Encontramos que los parásitos aumentan la fuga, pero no explican por sí solos
todo el error de la secuencia.

Esta comparación aísla un cambio del Hamiltoniano. **No es todavía la comparación
final de ruido correlacionado contra ruido independiente con las mismas tasas
individuales**, necesaria para estudiar el impacto lógico de las correlaciones.

## 9. Repetimos la secuencia sin reiniciar el estado

Una computadora cuántica necesita muchas operaciones. Por eso ejecutamos tres
bloques consecutivos, conservando el estado multinivel completo entre ellos.

Cada bloque contiene la secuencia local de dos CNOT y dura aproximadamente
**2,032 microsegundos** con los controles seleccionados.

| Bloques consecutivos, modelo completo | Solapamiento con el objetivo acumulado | Fuga media final | Peor fuga final entre entradas computacionales |
|---|---:|---:|---:|
| 1 | 98,977 % | 0,297 % | 1,254 % |
| 2 | 97,602 % | 0,537 % | 3,499 % |
| 3 | 94,862 % | 1,007 % | 7,048 % |

**La calidad de una sola ejecución no basta para predecir la calidad de muchas
ejecuciones.** Los errores y la fuga pueden acumularse.

Estos bloques repetidos **no son por sí mismos rondas completas de corrección
de errores**. Los contextos de circuito BB8 se analizaron por separado.

### La fuga también puede regresar

Para algunas entradas, parte de la población fuera del espacio computacional
regresó entre bloques: se observaron recuperaciones de hasta aproximadamente
**0,60 puntos porcentuales** en el modelo completo.

Esto no contradice que la fuga media aumente: unas entradas pueden recuperar
población mientras otras empeoran.

La consecuencia es importante: una descripción que diga «lo que se fugó queda
perdido para siempre» no puede reproducir todos estos resultados.

## 10. Buscamos modelos más pequeños

El modelo completo es costoso. Queríamos resumirlo sin perder la información
necesaria para las predicciones de interés.

Probamos varias representaciones reducidas. Aprendimos que:

- Descartar las fases e interferencias —la **coherencia**— puede cambiar mucho
  las probabilidades de medición.
- Tratar la fuga como si fuera igual para todas las entradas también puede fallar.
- Representar bien unos estados guardados no garantiza reproducir correctamente
  la evolución posterior.

Los primeros modelos reducidos fallaron. Después probamos una base construida
con información de las energías y de cómo los controles actúan sobre el sistema.

## 11. El resultado útil: un predictor de ciertas mediciones finales

Los nuevos modelos **tampoco reprodujeron todo el estado cuántico con la precisión
exigida**, pero sus predicciones sí pasaron las comprobaciones de los
**16 contextos BB8 registrados: 1.456 comparaciones de eventos y contexto**.

Estos eventos incluyen activaciones individuales y conjuntas de detectores y
ciertas paridades lógicas brutas. Una paridad es una comprobación de si un
conjunto de resultados contiene un número par o impar de unos.

La mayor diferencia de probabilidad frente a la referencia fue aproximadamente:

**0,0000292 = 0,00292 puntos porcentuales**, frente a una tolerancia de
**0,001 = 0,1 puntos porcentuales**.

Las comprobaciones relativas del contraste entre modelos también pasaron en
esos contextos. Se conservaron **cinco fallos relativos en pruebas más generales**
de entradas locales; no todo pasó.

### ¿Cómo puede acertar las mediciones y fallar el estado completo?

Una medición no observa todos los detalles del estado cuántico. Dos estados
diferentes pueden dar probabilidades muy parecidas para una medición concreta.

Es como un mapa: puede representar correctamente los caminos que necesitas
sin dibujar todos los árboles y edificios.

Por eso lo llamamos **predictor restringido de resultados finales**, no
simulador universal del dispositivo.

### Límites importantes del resultado

- Mismos controles nominales y ventanas de uno o tres bloques comprobadas.
- Contextos específicos y una lectura instrumentada que distingue retorno al
  espacio computacional de una señal de fuga.
- El predictor conserva evolución continua durante los bloques; no equivale a
  borrar el estado fugado entre operaciones.
- No autoriza extrapolar a cualquier entrada, duración, control o medición.
- El acuerdo es con la simulación completa, no con mediciones de un chip real.

## 12. ¿Qué hemos comprobado y qué falta?

| Pregunta | Situación |
|---|---|
| ¿Podemos pasar de la capacitancia a una dinámica cuántica del motivo local? | Sí, bajo las hipótesis del modelo. |
| ¿Mejoramos los pulsos iniciales? | Sí, considerablemente. |
| ¿Los cálculos finales pasan las comparaciones numéricas registradas? | Sí. |
| ¿Las puertas cumplen todas las metas originales? | No. |
| ¿Importan los parásitos, la coherencia y la fuga dependiente de la entrada? | Sí, en los experimentos estudiados. |
| ¿Los modelos reducidos reconstruyen correctamente todo el estado? | No. |
| ¿Tenemos un predictor útil para las mediciones BB8 específicas probadas? | Sí, dentro de sus límites. |
| ¿Demostramos una tasa de fallo lógico después de decodificar? | No. |
| ¿Validamos experimentalmente un dispositivo real? | No. |

Los análisis de contextos incluyeron circuitos y un ruido de referencia definidos,
pero **no hubo un experimento Monte Carlo con decodificación para demostrar
riesgo lógico**. Tampoco se ha cerrado la validación general del canal, G6.

## 13. ¿Hacia dónde vamos?

El objetivo final sigue siendo conectar los errores del dispositivo con la
capacidad del código para proteger información.

Para avanzar de manera sólida hay que:

1. Definir exactamente dónde y cómo se usará la descripción de errores en el
   circuito, con sus mediciones, reinicios y tratamiento de la fuga.
2. Validarla para ese uso, especialmente si hay más repeticiones o intervenciones.
3. Comparar errores correlacionados con un control independiente que conserve
   las tasas individuales relevantes.
4. Evaluar el fallo lógico con decodificación y la incertidumbre apropiada.

Mejorar las puertas puede seguir siendo útil, pero **alcanzar el 99 % no sustituye
estos pasos ni garantiza el éxito de la corrección de errores**.

## 14. Glosario rápido

| Término | Explicación sencilla |
|---|---|
| Transmon | Elemento superconductor con varios niveles de energía; usamos dos para representar un qubit. |
| Capacitancia | Relación eléctrica entre carga y voltaje; su matriz describe las relaciones del diseño. |
| Hamiltoniano | Ecuaciones de energías e interacciones que determinan la evolución cuántica. |
| Puerta | Operación que queremos aplicar a uno o más qubits. |
| Pulso | Señal de control con la que intentamos realizar una puerta. |
| Calibración numérica | Ajustar controles usando simulaciones. |
| Acoplamiento parásito | Interacción que no buscamos para la operación prevista. |
| Paso temporal | Intervalo con el que el cálculo avanza en el tiempo. |
| Coherencia | Relaciones de fase que permiten interferencia cuántica. |
| Fuga | Población fuera del espacio computacional elegido. |
| Memoria de fuga | El estado fuera del espacio computacional puede influir en operaciones posteriores y regresar. |
| Modelo reducido | Representación más pequeña que intenta conservar las predicciones relevantes. |
| Detector | Comprobación construida con mediciones del circuito que indica una inconsistencia respecto al comportamiento esperado. |
| Qubit lógico | Información codificada de forma distribuida para intentar protegerla. |
| Decodificador | Procedimiento que interpreta las comprobaciones para inferir errores o correcciones. |

## 15. La idea que hay que recordar

> **Antes teníamos las conexiones eléctricas del diseño. Ahora tenemos una
> descripción comprobada numéricamente de ciertas operaciones y sus errores,
> y un predictor útil para algunas mediciones BB8. Todavía falta demostrar
> cómo esos errores afectan la protección de la información.**

## Informes y evidencia

- [Dinámica y pulsos iniciales](experiments/E5_2026-11-08_nominal-dynamics-02/note.md).
- [Calibración autónoma de pulsos](experiments/PC_2026-11-08_autonomous-calibration/note.md).
- [Confirmación de controles y composición](experiments/VC_2026-11-08_frozen-controls/note.md).
- [Protocolo del loop local de la primera CZ](CZ_LOCAL_LOOP_PROTOCOL.md).
- Resultado de ese loop: `results/pulse_calibration/CL_2026-11-09_first-CZ-local-loop/review.json`.
- [Repeticiones, retorno de fuga y modelos que fallaron](experiments/ML_2026-11-09_coherent-memory-loop/note.md).
- [Predictor final restringido y sus límites](experiments/SC_2026-11-09_spectral-closure/note.md).
- [Resumen preparado para revisión](reviews/NAVNIL_ML_SC_2026-11-09/README.md).
