# Piloto — Revisión textual de subtítulos

Fecha: 30 de noviembre de 2026.

## Obtención real

Se obtuvieron las pistas automáticas en español de las 10 clases seleccionadas,
con `youtube-transcript-api` 1.2.5. Se preservaron 1,782 segmentos y 11,847
ocurrencias de palabras, incluidos conteos, música y promoción. Los tiempos
proceden de los subtítulos, no de estimaciones realizadas por el proyecto.

El intento inicial de acceder directamente a la pista de `gfvrqz3RnkE`, con
su URL original y solicitando JSON3, devolvió HTTP 200 con cuerpo vacío. La
biblioteca de transcripciones sí obtuvo el texto. Las pistas anunciadas por
el reproductor y los resultados de descarga se registran por separado.

## Alcance de la revisión

Se leyeron tres muestras de dos segmentos por video: cerca de los 15 segundos,
del punto medio de los segmentos y de su cierre. Son 60 segmentos inspeccionados
textualmente. Además se analizaron los solapes y algunos patrones en los
1,782 segmentos.

No se escuchó el audio ni se validaron los movimientos con un instructor.
Estas observaciones detectan posibles problemas; no confirman errores de
transcripción ni evalúan la corrección técnica de las clases.

## Hallazgos para revisar

| Clase / instante | Observación textual | Tratamiento propuesto |
|---|---|---|
| [Salsa intermedia, 00:15](https://www.youtube.com/watch?v=pd0he6KVoy4&t=15s) | Aparece «enchufes chiquitito». Puede ser un nombre de figura mal reconocido. | Conservar el original y cotejar el nombre con audio. |
| [Salsa avanzada, 01:18](https://www.youtube.com/watch?v=jJ7fkqGKGBM&t=78s) | Aparecen «23» y «567» dentro de una secuencia. | Marcar como conteo ambiguo; no convertirlo automáticamente en una instrucción. |
| [Salsa avanzada, 00:16](https://www.youtube.com/watch?v=jJ7fkqGKGBM&t=16s) | «yo no quiero soy suficiente», junto a segmentos musicales. | Posible letra de canción; requiere audio para clasificarlo. |
| [Salsa On2, 07:52](https://www.youtube.com/watch?v=SdYwOasY_xs&t=472s) | «premio que no sólo acaba» resulta poco claro en el cierre. | Marcar como dudoso, sin proponer una corrección inventada. |
| [Coreografía, 06:19](https://www.youtube.com/watch?v=MnK74rUNwQc&t=379s) | La frase «o abusado la» queda aislada antes de una mención de musicalidad. | Revisar con segmentos vecinos y audio antes de citarla. |
| [Bachata intermedia, 05:18](https://www.youtube.com/watch?v=xL5HcDCHYww&t=318s) | El cierre menciona suscripciones y Patreon. | Clasificar como promoción; conservar el original y separarlo de las explicaciones del corpus. |

## Solapes y repeticiones

- 1,632 pares consecutivos tienen intervalos temporales que se solapan. Esto
  no significa que sus textos sean duplicados: deben conservarse como señales
  temporales del subtitulado original.
- Solo 4 límites consecutivos repiten al menos tres palabras entre el final
  del primer segmento y el principio del siguiente. La repetición puede ser
  parte del habla; no se elimina automáticamente.
- 88 segmentos contienen marcadores como `[Música]` o `[Aplausos]`. Un segmento
  puede incluir texto adicional; no se debe borrarlo entero solo por el marcador.

## Decisión para la siguiente etapa

El piloto contiene texto real suficiente para comenzar la preparación del
corpus. Primero hay que conservar una versión original y una versión preparada
por separado, mantener sus referencias temporales y marcar material dudoso.
Hasta cotejar las muestras, el estado de revisión se mantiene en `pending`.

Los documentos podrán describir lo que consta en el texto recuperado, con
su origen y limitaciones. El catálogo por sí solo sigue sin demostrar lo que
se enseña en cada clase. La presencia de subtítulos no equivale a permiso
para redistribuirlos en una entrega pública.
