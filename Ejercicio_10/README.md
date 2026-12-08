# Ejercicio 10 — Visión computacional con YOLOv8

[![Abrir en Google Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/ManuelYBM/IA-2026/blob/main/Ejercicio_10/13_YOLO_ultralytics_Ejercicio_10.ipynb)

Entrega del ejercicio **“Cambiar la imagen de predicción en YOLO”**. Se conserva
el modelo `yolov8n.pt`, el dataset `coco128.yaml` y el entrenamiento de 3 épocas.
La única sustitución en las predicciones es la fuente original por
`elephant.jpeg`, usada tanto desde la CLI como mediante `model(...)`.

## Contenido

- `13_YOLO_ultralytics_Ejercicio_10.ipynb`: notebook lista para Google Colab.
- `elephant.jpeg`: imagen nueva, distinta de `zidane.jpg` y `bus.jpg`.
- `reporte.md`: comparación y respuestas solicitadas.
- `resultados.json`: detecciones y métricas observadas durante la validación.

## Resultado principal

| Predicción | Resultado |
|---|---|
| Zidane, original | 2 `person`, 1 `tie` |
| Autobús, después del entrenamiento | 1 `bus`, 4 `person` |
| Elefante, CLI | 1 `elephant`, confianza 0.9058 |
| Elefante, Python | 1 `elephant`, confianza 0.9247 |

Las dos vías detectaron el mismo objeto principal. El ave pequeña que aparece
sobre el elefante no superó el umbral de detección.

## Validación realizada

La solución fue comprobada con Ultralytics 8.4.230 y YOLOv8n. Además de las
predicciones, se ejecutó el entrenamiento completo de 3 épocas sobre COCO128.
La validación local terminó con `mAP50 = 0.685` y `mAP50-95 = 0.508`.
