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
- `capturas/`: salidas reales con cajas, etiquetas y gráfica del entrenamiento.

## Resultado principal

| Predicción | Resultado |
|---|---|
| Zidane, original | 2 `person`, 1 `tie` |
| Autobús, después del entrenamiento | 1 `bus`, 4 `person` |
| Elefante, CLI | 1 `elephant`, confianza 0.9058 |
| Elefante, Python | 1 `elephant`, confianza 0.9247 |

Las dos vías detectaron el mismo objeto principal. El ave pequeña que aparece
sobre el elefante no superó el umbral de detección.

## Abrir y ejecutar en Colab

1. Abre el botón **Abrir en Google Colab**.
2. Selecciona **Entorno de ejecución → Cambiar tipo de entorno → T4 GPU**.
3. Ejecuta **Entorno de ejecución → Ejecutar todo**.
4. Espera a que terminen las 3 épocas.
5. Guarda una copia en Drive y comparte el enlace con permisos de lectura.
6. Toma una captura donde se vea Colab y la GPU; esa evidencia depende de la
   cuenta de Google del estudiante y no puede generarse desde GitHub.

## Evidencias

### Predicciones originales

![Predicción sobre Zidane](capturas/zidane_original.jpg)

![Predicción sobre el autobús después del entrenamiento](capturas/bus_entrenado.jpg)

### Misma imagen nueva en CLI y Python

![Predicción CLI sobre el elefante](capturas/elephant_cli.jpg)

![Predicción Python sobre el elefante](capturas/elephant_python.jpg)

### Entrenamiento de 3 épocas

![Métricas del entrenamiento](capturas/entrenamiento_3_epocas.png)

## Validación realizada

La solución fue comprobada con Ultralytics 8.4.230 y YOLOv8n. Además de las
predicciones, se ejecutó el entrenamiento completo de 3 épocas sobre COCO128.
La validación local terminó con `mAP50 = 0.685` y `mAP50-95 = 0.508`.

> La consigna exige evidencia de Colab. El código y las salidas ya están listos,
> pero la captura auténtica del entorno T4 debe tomarse al ejecutar la notebook
> desde la cuenta de Google del estudiante.
