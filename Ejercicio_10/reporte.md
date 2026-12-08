# Reporte breve — Detección de objetos con YOLOv8

## Objetivo

Se ejecutó la notebook de YOLOv8 conservando `yolov8n.pt`, el entrenamiento de
3 épocas y `coco128.yaml`. Después se reemplazaron `zidane.jpg` y `bus.jpg` por
la misma imagen nueva, `elephant.jpeg`, en las predicciones CLI y Python.

## Resultados

En la fotografía de Zidane, YOLO detectó dos instancias de `person` y una
`tie`. En la fotografía del autobús, después del entrenamiento corto, detectó
un `bus` y cuatro instancias de `person`. En la imagen nueva, las dos formas de
predicción identificaron un `elephant`: la CLI obtuvo una confianza de 0.9058
y `model(...)` obtuvo 0.9247.

La imagen también contiene un ave sobre el lomo del elefante, pero no fue
etiquetada. `bird` sí es una clase de COCO; la explicación más probable es que
el ave ocupa una región muy pequeña, tiene pocos detalles útiles a la resolución
de inferencia y su confianza quedó debajo del umbral predeterminado.

Las predicciones de la CLI y de Python coinciden en la clase y la caja general
del objeto principal. La confianza cambia ligeramente porque la CLI usa el
modelo preentrenado, mientras que el objeto `model` de Python acaba de completar
las 3 épocas indicadas en la notebook.

## Conclusión

Cambiar únicamente la fuente fue suficiente para aplicar el mismo detector a
una escena distinta. El resultado muestra que YOLO generaliza bien para un
objeto grande de COCO, pero también que un objeto evidente para una persona
puede omitirse cuando es pequeño o no supera el umbral de confianza.
