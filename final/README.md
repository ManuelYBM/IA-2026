# 💃 Astro AI

> Un asistente RAG para aprender el estilo de salsa, bachata y chachachá enseñado
> por la academia Astro, con respuestas sustentadas en evidencia, citas visibles
> y abstención estricta cuando el corpus no contiene la respuesta.

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.128-009688?logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.52-FF4B4B?logo=streamlit&logoColor=white)
![Gemini](https://img.shields.io/badge/Google%20Gemini-RAG-4285F4?logo=google&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-vector%20store-6F2DBD)
![Tests](https://img.shields.io/badge/tests-39%20passed-brightgreen)

---

## Contenido

- [La problemática](#la-problemática)
- [La propuesta](#la-propuesta)
- [Video de demostración](#video-de-demostración)
- [Qué puede hacer](#qué-puede-hacer)
- [Arquitectura](#arquitectura)
- [Cómo funciona el RAG](#cómo-funciona-el-rag)
- [Estado del corpus](#estado-del-corpus)
- [Instalación desde cero](#instalación-desde-cero)
- [Cómo levantar el proyecto](#cómo-levantar-el-proyecto)
- [Cómo usar Astro AI](#cómo-usar-astro-ai)
- [API](#api)
- [Pruebas](#pruebas)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Seguridad y privacidad](#seguridad-y-privacidad)
- [Limitaciones](#limitaciones)
- [Solución de problemas](#solución-de-problemas)
- [Trabajo futuro](#trabajo-futuro)

---

## La problemática

La motivación de Astro AI nace de una situación muy común al aprender salsa:
**no existe una única forma universal de nombrar, enseñar o ejecutar todos los
pasos**.

La salsa es una familia de estilos relativamente reciente si se compara con
tradiciones altamente codificadas como el ballet. Su crecimiento ocurrió en
distintas ciudades, países, academias y comunidades. Como resultado, hoy
conviven variantes como:

- salsa cubana o casino;
- salsa en línea;
- salsa caleña;
- salsa On1 y On2;
- estilos, nombres y técnicas propias de cada región o academia.

Un mismo movimiento puede recibir nombres diferentes, y dos pasos con el mismo
nombre pueden enseñarse de manera distinta. Para alguien que comienza, buscar
en Internet puede producir más confusión que claridad: hay material disperso,
videos sin contexto, explicaciones incompletas y pocas rutas gratuitas que
mantengan una metodología consistente.

Astro AI no intenta declarar que una variante es “la única correcta”. Su objetivo
es más concreto y honesto: **ayudar a consultar y aprender el estilo que se
enseña en la academia Astro**, usando como evidencia las clases publicadas por la
propia academia.

## La propuesta

Astro AI convierte las clases de Astro en un corpus consultable. Una persona
puede hacer una pregunta en lenguaje natural y recibir:

1. una respuesta en español basada únicamente en el corpus;
2. citas `[1]`, `[2]`, `[3]` asociadas a fragmentos visibles;
3. enlaces a las clases de origen;
4. scores de similitud para inspeccionar la recuperación;
5. una abstención clara cuando no existe evidencia suficiente.

El sistema **no reemplaza a un instructor**, no corrige automáticamente los
subtítulos y no usa el conocimiento general de Gemini para completar huecos.
Primero recupera evidencia; solo después permite que el modelo redacte.

## Video de demostración

> [!IMPORTANT]
> **Video de presentación y demostración:** [Ver Astro AI en funcionamiento](https://youtu.be/2CcUjFO51uM).

En el video se recomienda mostrar:

1. la problemática que inspiró Astro AI;
2. por qué se eligieron las clases de la academia Astro;
3. el diagrama de arquitectura;
4. cómo se levantan FastAPI y Streamlit;
5. una pregunta de baile respondida con citas;
6. una consulta de catálogo, por ejemplo sobre “cajita” o “pachanga”;
7. una pregunta fuera del dominio, como la capital de Japón, donde Astro se
   abstiene;
8. las limitaciones actuales y el trabajo futuro.

## Qué puede hacer

| Funcionalidad | Comportamiento |
|---|---|
| Consultar clases | Recupera los fragmentos más cercanos mediante búsqueda vectorial. |
| Responder con evidencia | Gemini redacta exclusivamente con los fragmentos numerados. |
| Mostrar citas | Cada afirmación técnica debe señalar `[n]` y su fuente visible. |
| Abstenerse | Si el score es bajo o el contexto no basta, no inventa una respuesta. |
| Filtrar el perfil | La UI permite indicar baile, nivel, rol y propósito. |
| Localizar clases | Los metadatos permiten encontrar videos por tema, colección o nivel. |
| Cargar documentos | Acepta TXT, Markdown y PDF con texto para crear un índice local. |
| Persistir el índice | ChromaDB conserva los vectores al reiniciar la API. |
| Inspeccionar la API | FastAPI publica documentación interactiva en `/docs`. |

### Ejemplos

Preguntas que el corpus puede responder o relacionar con una clase:

```text
¿Cómo practico el paso básico de bachata?
¿Qué pausa se hace en el paso básico de salsa?
¿Cómo coloco las palmas al bailar salsa en pareja?
¿Qué clases del catálogo hablan de cajita en bachata?
¿Hay una clase sobre pachanga?
```

Pregunta fuera del dominio:

```text
¿Cuál es la capital de Japón?
```

Respuesta esperada:

```text
No tengo evidencia suficiente en el corpus de Astro para responder esa pregunta.
```

---

## Arquitectura

```mermaid
flowchart TB
    USER[Usuario] <--> UI[Streamlit<br/>localhost:8501]
    UI <-->|HTTP + JSON| API[FastAPI<br/>localhost:8000]

    subgraph PREP[1 · Preparación del corpus]
        CATALOG[Catálogo Astro<br/>60 videos]
        CAPTIONS[10 transcripciones<br/>con tiempos]
        META[50 registros<br/>metadata_only]
        UPLOADS[TXT · Markdown · PDF]
        CATALOG --> CAPTIONS
        CATALOG --> META
        CAPTIONS --> DOCS[Documentos trazables]
        META --> DOCS
        UPLOADS --> DOCS
        DOCS --> CHUNKS[Chunking<br/>300 palabras + solape]
    end

    subgraph INDEX[2 · Índice vectorial]
        CHUNKS --> EMBED_DOC[Google AI<br/>gemini-embedding-001]
        EMBED_DOC --> CHROMA[(ChromaDB persistente<br/>120 chunks)]
    end

    API -->|POST /ingest| DOCS

    subgraph QUERY[3 · Consulta RAG estricta]
        API --> QUESTION[Pregunta]
        QUESTION --> EMBED_Q[Embedding de consulta]
        EMBED_Q --> CHROMA
        CHROMA -->|Top-k + score coseno| GATE{¿Hay evidencia<br/>suficiente?}
        GATE -->|No| ABSTAIN[Abstención explícita<br/>sin conocimiento externo]
        GATE -->|Sí| PROMPT[Pregunta + perfil +<br/>fragmentos numerados]
        PROMPT --> GEMINI[Gemini<br/>gemini-3.5-flash-lite]
        GEMINI --> VALIDATE{¿Salida estructurada<br/>y citas válidas?}
        VALIDATE -->|No| ABSTAIN
        VALIDATE -->|Sí| ANSWER[Respuesta grounded<br/>con citas]
    end

    ANSWER --> API
    ABSTAIN --> API
```

### Responsabilidad de cada componente

| Componente | Responsabilidad |
|---|---|
| Streamlit | Interfaz, conversación, perfiles, carga de archivos y fuentes. |
| FastAPI | Validación, endpoints, coordinación del flujo RAG y manejo de errores. |
| Google AI Embeddings | Convierte documentos y preguntas al mismo espacio vectorial. |
| ChromaDB | Persiste vectores y recupera los vecinos más cercanos. |
| Gemini | Redacta una respuesta solo cuando recibe evidencia suficiente. |
| Validador de citas | Rechaza índices inexistentes, citas omitidas o salidas no estructuradas. |

## Cómo funciona el RAG

RAG significa **Retrieval-Augmented Generation**. No es entrenamiento ni
fine-tuning de Gemini. El conocimiento permanece en documentos y se incorpora
al prompt únicamente durante la consulta.

### 1. Preparación

- Se seleccionan videos del catálogo Astro.
- Las transcripciones disponibles conservan texto, tiempos y procedencia.
- Los segmentos no verbales, dudosos o promocionales se apartan.
- Los videos sin subtítulos se registran como `catalog_metadata_only`.
- Cada documento conserva título, colección, URL y estado de revisión.

### 2. Fragmentación

Los documentos se dividen en chunks de hasta 300 palabras, con 60 palabras de
solape. No se unen fragmentos separados por pausas largas o segmentos retirados.
Los IDs son deterministas, por lo que una ingesta interrumpida puede reanudarse.

### 3. Embeddings e índice

Documentos y preguntas usan el mismo modelo:

```text
Modelo: gemini-embedding-001
Dimensiones: 768
Documentos: RETRIEVAL_DOCUMENT
Preguntas: RETRIEVAL_QUERY
Normalización: L2
Distancia: coseno
```

### 4. Recuperación y abstención

ChromaDB devuelve los chunks top-k. El score mostrado es `1 - distancia`; sirve
para ordenar similitud, pero **no es una probabilidad de que la respuesta sea
correcta**.

La regla inicial usa:

```dotenv
MIN_RELEVANCE_SCORE=0.65
```

Si el mejor resultado queda por debajo del umbral, la API se abstiene antes de
llamar a Gemini. Si supera el umbral, Gemini todavía puede abstenerse cuando los
fragmentos no cubren realmente la pregunta.

### 5. Generación validada

El modelo recibe evidencia numerada y devuelve una estructura con:

- `answer`;
- `abstained`;
- `cited_indices`.

La API comprueba que todas las marcas `[n]` existan y coincidan exactamente con
`cited_indices`. Una salida inválida nunca se presenta como respuesta grounded.

---

## Estado del corpus

| Métrica | Valor |
|---|---:|
| Videos seleccionados | 60 |
| Documentos elegibles | 59 |
| Video retenido para revisión | 1 |
| Videos con transcripción automática | 10 |
| Videos con metadatos de catálogo | 50 |
| Párrafos o registros preparados | 228 |
| Ocurrencias de palabras | 14,362 |
| Chunks activos | 120 |

### Diferencia entre transcripción y metadatos

- `automatic_transcript`: contiene fragmentos de subtítulos y puede sustentar
  explicaciones dentro de sus limitaciones.
- `catalog_metadata`: solo confirma título, colección, enlace y motivo de
  selección. Puede ayudar a encontrar una clase, pero **no respalda cómo ejecutar
  un movimiento**.

YouTube permitió detectar subtítulos para los videos nuevos, pero bloqueó su
descarga con `HTTP 429 Too Many Requests`. No se usaron proxies ni se inventaron
transcripciones. Los documentos metadata-only incluyen esta advertencia tanto
en el texto recuperado como en la interfaz.

> [!WARNING]
> Los subtítulos automáticos siguen pendientes de cotejo integral con audio y de
> validación por instructores. Las respuestas no sustituyen una clase presencial.

---

## Instalación desde cero

### Requisitos

- Windows, macOS o Linux;
- Python 3.12 o superior;
- Git;
- una clave de Google AI Studio;
- conexión a Internet para Google AI y, opcionalmente, para obtener subtítulos.

La instalación fue probada con Python 3.14 en Windows.

### 1. Clonar el repositorio

```powershell
git clone https://github.com/ManuelYBM/IA-2026.git
cd "IA-2026\final"
```

### 2. Crear el entorno virtual

```powershell
py -m venv .venv
```

No es obligatorio activar el entorno: los siguientes comandos invocan su Python
directamente y funcionan aunque PowerShell bloquee `Activate.ps1`.

### 3. Instalar dependencias

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install `
  -r requirements.txt `
  -r requirements-dev.txt `
  -r requirements-corpus.txt
```

En macOS o Linux cambia `.\.venv\Scripts\python.exe` por
`./.venv/bin/python`.

### 4. Configurar la clave

Crea una clave en [Google AI Studio](https://aistudio.google.com/apikey).

```powershell
Copy-Item .env.example .env
notepad .env
```

Configuración recomendada para la entrega académica:

```dotenv
GOOGLE_API_KEY=pega_aqui_tu_clave
EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMENSIONS=768
GENERATION_MODEL=gemini-3.5-flash-lite
MIN_RELEVANCE_SCORE=0.65
GENERATION_PROVIDER=google
```

Nunca pegues la clave en el chat, en capturas o en un commit.

### 5. Preparar el corpus

En esta computadora el corpus ya está preparado. Para reconstruirlo desde una
instalación nueva:

```powershell
.\.venv\Scripts\python.exe scripts\fetch_transcripts.py --retry-failed
.\.venv\Scripts\python.exe scripts\prepare_corpus.py
```

Si YouTube devuelve `429`, el script conserva lo descargado. Los videos sin
subtítulos se preparan como metadatos limitados, no como texto inventado.

---

## Cómo levantar el proyecto

Se necesitan **dos terminales abiertas**: una para FastAPI y otra para
Streamlit.

### Terminal 1 — FastAPI

```powershell
cd "C:\Users\yahir\Documents\LCC\SEMESTRE 9\ia\IA-2026\final"
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 127.0.0.1 `
  --port 8000
```

Comprueba:

- salud: <http://127.0.0.1:8000/health>;
- documentación interactiva: <http://127.0.0.1:8000/docs>.

### Terminal 2 — Streamlit

```powershell
cd "C:\Users\yahir\Documents\LCC\SEMESTRE 9\ia\IA-2026\final"
.\.venv\Scripts\python.exe -m streamlit run ui\streamlit_app.py `
  --server.address 127.0.0.1 `
  --server.port 8501
```

Abre <http://127.0.0.1:8501>.

### Primera ingesta o corpus actualizado

Con FastAPI encendido:

```powershell
$body = @{
  chunk_words = 300
  overlap_words = 60
  min_chunk_words = 20
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/ingest" `
  -Method Post `
  -ContentType "application/json" `
  -Body $body
```

Resultado esperado para el corpus actual:

```text
documents_indexed: 59
chunks_indexed: 120
```

La ingesta es reanudable. Si Google limita temporalmente la cuota, vuelve a
ejecutarla después del tiempo indicado; los vectores ya creados se reutilizan.

### Apagar el proyecto

Presiona `Ctrl + C` en cada terminal.

---

## Cómo usar Astro AI

1. Abre <http://127.0.0.1:8501>.
2. Confirma en la barra lateral: `API conectada`, `Índice: ready` y
   `Corpus: ready`.
3. Opcionalmente selecciona baile, nivel, rol y propósito.
4. Escribe una pregunta.
5. Abre las fuentes citadas para inspeccionar el texto y el video original.

La pestaña **Ingestar** permite reconstruir el corpus Astro o cargar documentos
propios. La pestaña **Corpus** muestra las clases preparadas y su estado.

### Documentos propios

La UI acepta:

- `.txt`;
- `.md`;
- `.pdf` con texto extraíble.

Límites:

- hasta 20 archivos;
- máximo 10 MB por archivo;
- máximo 30 MB en conjunto.

Los PDF escaneados sin una capa de texto se rechazan. Indexar documentos propios
activa un índice independiente y no modifica los originales del corpus Astro.

---

## API

| Método | Ruta | Uso |
|---|---|---|
| `GET` | `/health` | Estado del corpus, índice, claves y modelos. |
| `GET` | `/corpus` | Lista de documentos preparados. |
| `GET` | `/models` | Modelos disponibles para la clave configurada. |
| `GET` | `/index` | Metadatos del índice activo. |
| `POST` | `/chunks/preview` | Vista previa del chunking sin generar embeddings. |
| `POST` | `/ingest` | Crea o reanuda el índice vectorial. |
| `POST` | `/search` | Recupera evidencia sin generar respuesta. |
| `POST` | `/query` | Recupera, valida el umbral y responde con citas o abstención. |

### Consulta desde PowerShell

```powershell
$body = @{
  question = "¿Cómo practico el paso básico de bachata?"
  top_k = 3
  level = "Básico"
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/query" `
  -Method Post `
  -ContentType "application/json; charset=utf-8" `
  -Body $body
```

La respuesta incluye:

```json
{
  "answer": "... [1]",
  "abstained": false,
  "citations": [],
  "generation_provider": "google_ai",
  "generation_model": "gemini-3.5-flash-lite",
  "score_threshold": 0.65
}
```

---

## Pruebas

Con los servicios apagados:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Resultado actual:

```text
39 passed
```

La suite cubre, entre otros casos:

- chunking y solape;
- integridad y hashes del corpus;
- persistencia real de ChromaDB;
- reanudación de ingesta;
- consistencia del modelo de embeddings;
- salida estructurada y citas;
- abstención antes de generar;
- metadatos limitados para videos sin transcripción;
- carga de TXT, Markdown y PDF;
- estados y conversación de Streamlit;
- sanitización de errores y claves.

Evidencias principales:

- [`evidencias/fase_final_pruebas.xml`](evidencias/fase_final_pruebas.xml);
- [`evidencias/fase_final_expansion.json`](evidencias/fase_final_expansion.json);
- [`docs/CUMPLIMIENTO.md`](docs/CUMPLIMIENTO.md);
- [`docs/REPORTE_ACADEMICO.md`](docs/REPORTE_ACADEMICO.md);
- [`docs/GUIA_DEFENSA.md`](docs/GUIA_DEFENSA.md);
- [`README_Astro_AI.pdf`](README_Astro_AI.pdf).

---

## Estructura del proyecto

```text
final/
├── app/
│   ├── main.py              # FastAPI y endpoints
│   ├── settings.py          # Configuración segura desde .env
│   ├── corpus.py            # Validación del manifiesto y documentos
│   ├── chunk.py             # Fragmentación reproducible
│   ├── embed.py             # Embeddings de Google AI
│   ├── store.py             # ChromaDB persistente
│   ├── retrieve.py          # Ingesta y recuperación
│   ├── generate.py          # Gemini, citas y abstención
│   └── documents.py         # Carga segura de documentos propios
├── ui/
│   └── streamlit_app.py     # Interfaz web
├── scripts/
│   ├── import_catalog.py
│   ├── fetch_transcripts.py
│   ├── prepare_corpus.py
│   └── evaluate_rag.py
├── data/
│   ├── catalog/             # Catálogo Astro
│   ├── pilot/               # Selección, reglas y manifiesto
│   └── evaluation/          # Preguntas definidas antes de evaluar
├── tests/                   # 39 pruebas automatizadas
├── docs/                    # Reporte, defensa y cumplimiento
├── evidencias/              # Resultados verificables
├── .env.example
├── requirements.txt
└── README.md
```

Los directorios `.env`, `.venv/`, `chroma/`, transcripciones, cargas y corpus
materializado están excluidos de Git.

---

## Seguridad y privacidad

- `.env` nunca se sube al repositorio.
- Las claves se ocultan en representaciones y errores.
- Los mensajes de proveedores se sanitizan antes de llegar a la UI.
- Las cargas tienen límites de cantidad y tamaño.
- Las rutas proporcionadas por el usuario deben permanecer dentro de
  `data/imports/`.
- El índice nuevo se activa únicamente después de una ingesta completa.
- Si una ingesta falla, el índice anterior permanece disponible.
- La configuración académica usa `GENERATION_PROVIDER=google`.

## Limitaciones

1. Los subtítulos automáticos pueden contener errores y necesitan revisión con
   audio.
2. Cincuenta videos nuevos contienen solo metadatos debido al bloqueo 429 de
   YouTube; no sustentan instrucciones técnicas.
3. Un score alto significa similitud, no verdad.
4. Gemini y Google Embeddings dependen de disponibilidad y cuota externa.
5. La validación automática de citas no sustituye la revisión de un instructor.
6. El sistema cubre el estilo documentado por Astro, no todas las variantes de
   salsa existentes.
7. No se implementó el validador opcional de secuencias coreográficas porque no
   existen transiciones suficientemente verificadas.

## Solución de problemas

| Problema | Causa probable | Solución |
|---|---|---|
| `No se pudo conectar con FastAPI` | Uvicorn está apagado. | Inicia la Terminal 1 en el puerto 8000. |
| Streamlit no abre | El puerto 8501 está apagado u ocupado. | Inicia la Terminal 2 o cambia el puerto. |
| `missing_api_key` | Falta `GOOGLE_API_KEY`. | Revisa `final/.env` sin compartir su contenido. |
| `google_quota` / HTTP 429 | Límite temporal de Google. | Espera el tiempo indicado y repite; la ingesta se reanuda. |
| HTTP 503 de Gemini | Alta demanda temporal. | Espera unos segundos e intenta otra vez. |
| HTTP 429 de YouTube | Bloqueo temporal de subtítulos por IP. | Espera, cambia de conexión legítima o importa subtítulos propios. |
| `stale_index` | Cambió el corpus. | Ejecuta nuevamente `POST /ingest`. |
| `embedding_mismatch` | Cambió modelo o dimensión. | Reingesta todo el corpus. |
| Texto o UI anterior | Caché del navegador. | Presiona `Ctrl + F5`. |
| La pregunta externa no se responde | Comportamiento correcto del RAG. | Consulta solo temas respaldados por el corpus. |

## Trabajo futuro

- Reintentar legalmente los subtítulos de los 50 videos metadata-only.
- Cotejar todas las transcripciones con audio.
- Validar técnica y terminología con instructores de Astro.
- Calibrar `MIN_RELEVANCE_SCORE` con más preguntas etiquetadas.
- Incorporar retroalimentación de estudiantes.
- Añadir capturas y el video de demostración a este README.
- Evaluar un validador de secuencias cuando existan reglas confirmadas.

---

## Contexto académico

Proyecto final de la materia de Inteligencia Artificial. La implementación sigue
el enunciado `RAG/Proyecto final/proyecto RAG.md`: Streamlit, FastAPI, ChromaDB,
Google AI Embeddings y Gemini están en el camino crítico; las respuestas usan
citas y las preguntas sin evidencia producen abstención explícita.

Las clases, nombres y enlaces pertenecen a sus respectivas fuentes. Antes de
redistribuir transcripciones o material audiovisual se deben revisar permisos y
derechos correspondientes.

---

<p align="center">
  <strong>Astro AI</strong><br/>
  Aprende con evidencia. Consulta la fuente. Reconoce los límites.
</p>
