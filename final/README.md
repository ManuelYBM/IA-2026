# Astro AI — Proyecto final de Inteligencia Artificial

Asistente RAG completo sobre clases de Astro. Importa el catálogo y prepara un
piloto de 60 videos: 10 con subtítulos y 50 con metadatos de catálogo claramente
limitados. Indexa 59 documentos elegibles con embeddings de Google AI y
ChromaDB, recupera evidencia y pide a Gemini una respuesta en español con citas
verificadas. Si el corpus no cubre la consulta, el sistema se abstiene sin usar
conocimiento externo. Incluye API FastAPI,
interfaz Streamlit, carga de TXT/Markdown/PDF, evaluación, reporte y
guía de defensa. Una clase permanece en revisión y fuera de recuperación.

El cotejo completo de subtítulos con audio y la validación técnica por
instructores siguen pendientes y se muestran como limitaciones, no como
resultados completados. La integración real verificó 120 fragmentos con Google,
una respuesta citada y una abstención fuera de dominio.

## Fuentes de referencia

- Enunciado: `RAG/Proyecto final/proyecto RAG.md` del repositorio del profesor,
  revisión `64c3260`.
- Notebooks revisadas: `RAG/Notebooks/01` a `04`, en la misma revisión.
- Catálogo: [Astro Videos](https://github.com/losquenocuentan567/losquenocuentan567.github.io),
  revisión `656f42367ababe1b35cb579bb8b613811ec8e041`.
- Indicaciones adicionales: PDF `Superprompt_Astro_AI.pdf` suministrado
  por el usuario. El avance se revisa con el usuario en cada etapa.

## Estructura

| Carpeta | Uso |
|---|---|
| `app/` | API, corpus, carga de documentos, chunking, Google AI, ChromaDB y generación citada |
| `ui/` | Interfaz Streamlit; cliente HTTP sin acceso directo a Google o Chroma |
| `scripts/` | Catálogo, comprobaciones de acceso, subtítulos y preparación del corpus |
| `data/catalog/` | Catálogo normalizado, incidencias y manifiesto de fuentes |
| `data/pilot/` | Selección de 10 clases y comprobaciones reales de YouTube |
| `data/raw/transcripts/` | Respuesta original de subtítulos; excluida de Git |
| `data/transcripts/` | Segmentos JSONL con tiempos originales; excluidos de Git |
| `data/corpus/` | Documentos Markdown legibles y JSON con bloques trazables; excluidos de Git |
| `data/review/` | Segmentos apartados y registro de marcadores retirados; excluidos de Git |
| `tests/` | Pruebas de API, fragmentación, adaptador Google simulado y ChromaDB real con vectores sintéticos |
| `docs/` | Revisión del corpus, matriz de requisitos, reporte y guía de defensa |
| `evidencias/` | Pruebas, ejecuciones HTTP e integraciones reales; capturas finales pendientes |

## Importar el catálogo

Desde esta carpeta, con Python 3, sin instalar dependencias:

```bash
python3 scripts/import_catalog.py
```

Descarga únicamente `videos-data.js` de la revisión fijada. Lee el objeto
JSON sin ejecutar JavaScript. No visita Patreon ni descarga videos.
También puede procesar una copia local:

```bash
python3 scripts/import_catalog.py --source /ruta/videos-data.js
```

La salida contiene:

- `videos.json`: una entrada por ID de YouTube, con todos sus registros y
  colecciones de origen. Los enlaces se reconstruyen como URLs de YouTube.
- `pending.json`: registros sin identificador válido, conservados para revisión.
- `duplicates.json`: registros que compartían un ID de YouTube.
- `manifest.json`: procedencia, SHA-256 del archivo original, conteos y límites.

La importación reemplaza estos cuatro archivos y es reproducible con la
misma fuente. No modifica los repositorios de origen.

## Resultado de esta etapa

El catálogo contiene 289 registros en 7 colecciones: 284 registros con ID
válido, correspondientes a 282 videos únicos, y 5 registros sin ID.
Se agrupan 2 registros duplicados, sin perder sus colecciones ni sus títulos.
Las 289 descripciones son iguales a sus títulos: no constituyen
transcripciones ni justifican consejos técnicos atribuidos a los instructores.

Los estados de `data/catalog/` describen la importación original, sin
comprobaciones de acceso. Las observaciones posteriores se guardan por
separado en `data/pilot/`; no se atribuyen al resto del catálogo.

## Piloto: acceso y subtítulos

Se seleccionaron 10 clases por sus títulos y colecciones: salsa básica,
intermedia y avanzada, pasos libres, On2, bachata básica e intermedia y
coreografía. La selección está en `data/pilot/selection.json`, con un motivo
por clase. No se infieren explicaciones de musicalidad a partir de On2.

Para comprobar las páginas de YouTube:

```bash
python3 scripts/check_pilot.py
```

Consulta la información del reproductor incluida en la página pública de
cada video. No ejecuta JavaScript ni descarga videos o transcripciones.
Conserva las comprobaciones en `data/pilot/checks/`, incluyendo fecha UTC,
título del catálogo, título de YouTube, estado del reproductor, visibilidad,
duración y pistas de subtítulos. La salida conjunta es `data/pilot/results.json`.
No guarda cookies, URLs temporales de subtítulos ni enlaces de streaming.

Una ejecución posterior reutiliza los resultados guardados. Para consultar
de nuevo los 10 videos:

```bash
python3 scripts/check_pilot.py --refresh
```

Resultado de la comprobación del 30 de noviembre de 2026:

- 10 videos accesibles según el estado `OK` del reproductor, sin iniciar sesión.
- 7 públicos y 3 no listados según los metadatos de YouTube.
- Los 10 reportaron una pista automática en español.
- 0 transcripciones descargadas; todavía no se comprobó la descarga ni
  la calidad de los subtítulos.

Estos resultados corresponden a la conexión y momento de la consulta, y no
demuestran acceso permanente ni permiso para redistribuir las transcripciones.
Un video no verificado se mantiene como tal; la falta de pistas en la página
se registra como `no_tracks_reported`, sin afirmar su ausencia definitiva.
Los títulos originales y los de YouTube se conservan aunque sean distintos.

## Obtener subtítulos del piloto

Desde esta carpeta:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-corpus.txt
python scripts/fetch_transcripts.py
```

`requirements-corpus.txt` contiene las herramientas del corpus. La primera
descarga se hizo con Python 3.9.6; el entorno actual del proyecto usa Python
3.12.16. Si `.venv` ya existe, basta activarlo e instalar las dependencias.
En Windows, activa el entorno con `.venv\Scripts\Activate.ps1`.

La descarga directa del enlace de subtítulos de la página devolvió HTTP 200
con cuerpo vacío en la prueba inicial. `youtube-transcript-api` 1.2.5 sí pudo
obtener las pistas de las 10 clases, sin cuentas, proxies ni descarga de video.

Por clase se guardan la respuesta original (`data/raw/transcripts/`) y los
segmentos normalizados (`data/transcripts/ID.jsonl`). Cada segmento conserva
índice, texto, inicio y duración originales; su final se calcula sumando
inicio y duración. No se corrigen nombres ni se inventan marcas temporales.
Los solapes originales se conservan.

El script verifica hashes antes de reutilizar una descarga exitosa. Los
fallos se registran por tipo, separados de la ausencia de subtítulos. Para
volver a intentar los fallidos, ejecuta:

```bash
python scripts/fetch_transcripts.py --retry-failed
```

La evidencia de descarga se guarda en `data/pilot/transcript_checks/` y
`data/pilot/transcription_results.json`, independiente de la comprobación
histórica de acceso. Los archivos de texto completos están excluidos de Git
mientras se determina qué material se puede redistribuir.

Resultado: 10 transcripciones descargadas, 1,782 segmentos y 11,847
ocurrencias de palabras, contando repeticiones del habla y los subtítulos.
Esto todavía no es un corpus limpio ni una medición de exactitud.
La revisión de muestras y sus límites están en `docs/REVISION_SUBTITULOS.md`.

El cotejo de las muestras con audio sigue pendiente; la preparación provisional
se describe a continuación.

## Preparar documentos del corpus

Después de obtener los subtítulos:

```bash
python3 scripts/prepare_corpus.py
```

Este paso usa únicamente la biblioteca estándar de Python. Comprueba los
hashes de las transcripciones y aplica `data/pilot/corpus_rules.json`.
Genera un Markdown por clase para lectura y un JSON equivalente con metadatos
y bloques para la futura ingesta. Conserva título del catálogo, título de
YouTube, colecciones, enlace, idioma y procedencia. Las etiquetas de baile y
nivel se derivan de nombres del catálogo y se identifican como tales.

Los párrafos tienen hasta 120 palabras, sin partir segmentos; también se
separan ante pausas mayores de 3 segundos o material apartado. Cada bloque
conserva los índices de sus segmentos y el intervalo desde el inicio mínimo
al final máximo de esos segmentos, además de un enlace temporal al video.
Son unidades de lectura, no los chunks definitivos del índice RAG.

Se unen espacios y se retiran marcadores de música, aplausos o risas. Si un
segmento también contiene palabras, se conservan. Los segmentos únicamente
no verbales se apartan. No se reescriben frases ni se corrigen conteos;
tampoco se eliminan repeticiones del habla automáticamente.

Los patrones de promoción apartan solo los segmentos que coinciden de forma
explícita. La clasificación es provisional: puede permanecer promoción sin
detectar. Tres segmentos marcados como dudosos se apartaron para cotejo.
La clase avanzada `jJ7fkqGKGBM` se mantiene completa en revisión por varios
pasajes poco claros; su documento tiene `retrieval_eligible: false` y ningún
bloque para indexar. Cambiar esa decisión requiere revisar el audio y ajustar
las reglas, no inventar una transcripción corregida.

Resultado de esta preparación:

- 60 documentos preparados: 59 recuperables y 1 en revisión.
- 10 videos tienen subtítulos; 50 usan solo título, colección, enlace y una
  advertencia explícita de que no respaldan instrucciones técnicas.
- 228 párrafos y 14,362 ocurrencias de palabras en total.
- De los 1,782 segmentos originales, se retienen 1,651 y se apartan 131:
  87 solo no verbales o vacíos, 3 dudosos, 5 posibles promociones y los 36
  de la clase avanzada.

Los archivos `data/review/ID.json` conservan el texto y los tiempos de todo lo
apartado, con su motivo. `data/pilot/corpus_manifest.json` registra conteos,
rutas y hashes. Los originales permanecen sin cambios. Los documentos y
archivos de revisión completos se mantienen locales, excluidos de Git.

### Contrato para la siguiente etapa

La futura API leerá los documentos enumerados en el manifiesto. Solo indexará
`blocks` de documentos con `retrieval_eligible: true`; los metadatos, documentos
en revisión y archivos `data/review/` no son evidencia para responder.
Los bloques mantienen `review_status: pending_audio_validation`, incluso
cuando el texto es candidato para recuperación: todavía puede contener errores
de reconocimiento. No se presentará como material validado por un instructor.

## API del piloto y fragmentación

La API usa el corpus local preparado en los pasos anteriores. Desde esta carpeta:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

El entorno actual fue probado con Python 3.12.16. Si `.venv` ya existe,
empieza por activarlo. Para detener el servidor usa `Ctrl+C`.
La API se puede ejecutar desde otra carpeta si se añade
`--app-dir /ruta/IA-2026/final`; el corpus se localiza respecto al código.

Documentación interactiva: <http://127.0.0.1:8000/docs>.

| Ruta | Función implementada |
|---|---|
| `GET /health` | Comprueba que la API vive e informa si el corpus está disponible y es íntegro |
| `GET /corpus` | Lista clases, fuentes, párrafos y estado de revisión |
| `POST /chunks/preview` | Devuelve fragmentos con texto, origen, intervalos y referencias a sus párrafos |

En otra terminal, por ejemplo:

```bash
curl http://127.0.0.1:8000/health
curl -X POST http://127.0.0.1:8000/chunks/preview \
  -H 'Content-Type: application/json' \
  -d '{"chunk_words":300,"overlap_words":60,"youtube_id":"gfvrqz3RnkE","limit":2}'
```

`youtube_id` es opcional. `offset` y `limit` permiten paginar los resultados.
Los parámetros se validan: el solape debe ser menor que el tamaño. Se rechazan
clases desconocidas (404) y clases en revisión (409). Si faltan documentos o
sus hashes cambiaron, `/health` lo informa y la previsualización responde 409.
La API sigue viva aunque el corpus no esté preparado.

### Cómo se crean los fragmentos

- Hasta 300 palabras por fragmento y 60 palabras de solape por defecto.
- La continuidad se corta ante segmentos apartados o pausas mayores de 3 segundos.
- Solo entra el texto de `blocks` de documentos elegibles del manifiesto.
- Los identificadores son reproducibles e incluyen la configuración y el hash
  del documento. El título y otros metadatos no se mezclan con el texto.
- `spans` registra qué palabras de cada párrafo se usaron; `word_end` es exclusivo.
  Se conservan los índices de los segmentos asociados a esos párrafos.
- Los tiempos abarcan los párrafos tocados: `timing_precision: paragraph`.
  No se inventan tiempos por palabra. Un intervalo puede ser más amplio que
  el fragmento cuando solo se utiliza parte de un párrafo.

El piloto produjo 129 fragmentos de 9 clases. Se verificó la cobertura de las
11,468 posiciones de palabra originales, reconstruyendo cada fragmento desde
sus párrafos. Hay fragmentos de 1 a 300 palabras: los cortes conservadores
pueden producir fragmentos muy cortos, cuya utilidad se evaluará al implementar
la recuperación. Todavía no se ha evaluado la calidad semántica de la búsqueda.

`/health` distingue la configuración de la clave, el estado del índice y la
verificación previa del modelo para el índice activo. No llama a Google para
comprobar disponibilidad en cada petición. Esta fue la base sobre la que se
añadieron `/query` y Streamlit en la fase final descrita más adelante.

### Validación realizada

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

En la fase inicial pasaron 16 pruebas con datos sintéticos: solape y cobertura, conservación de
intervalos, cortes ante material apartado, IDs reproducibles, documentos en
revisión, integridad del corpus, configuración inválida y API sin corpus.
No simulan una integración con Google AI o ChromaDB.

Además se levantó Uvicorn y se consultaron las rutas por HTTP con el corpus
real. El registro de esa ejecución está en `evidencias/fase7_api.json`.
Se usaron las guías oficiales de [primeros pasos](https://fastapi.tiangolo.com/tutorial/first-steps/)
y [pruebas de FastAPI](https://fastapi.tiangolo.com/tutorial/testing/).

## Embeddings y búsqueda persistente — fase 8

### Configurar la clave

Crea `final/.env` a partir de `.env.example` si todavía no existe y completa
`GOOGLE_API_KEY` con una clave de [Google AI Studio](https://aistudio.google.com/apikey).
La clave se mantiene local; `.env` y `chroma/` están excluidos de Git.
El servidor relee la configuración por petición, así que no hace falta
reiniciarlo después de guardar la clave.

Configuración del conector:

```dotenv
GOOGLE_API_KEY=
EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMENSIONS=768
```

Se eligió provisionalmente el modelo de texto del ejemplo del profesor,
que sigue documentado en la [guía oficial de embeddings](https://ai.google.dev/gemini-api/docs/embeddings).
Antes de incrustar, el código consulta los metadatos del modelo con la clave
configurada y verifica que admita `embedContent`. Esta verificación con la
cuenta real ya se completó para `gemini-embedding-001`. `/models` permite consultar los modelos
que Google devuelve para esa cuenta. El adaptador actual admite
`gemini-embedding-001`; usar otro requiere revisar también su contrato de lotes
y tareas, no solo sustituir su nombre.

Documentos y preguntas usan el mismo modelo y dimensión, con tareas
complementarias `RETRIEVAL_DOCUMENT` y `RETRIEVAL_QUERY`. Se valida cada vector
y se normaliza a longitud 1. No se usa el embedder local predeterminado de Chroma.

### Ingesta y recuperación

| Ruta | Función |
|---|---|
| `GET /models` | Consulta real de modelos de Google; requiere clave |
| `GET /index` | Estado, configuración y conteos del índice activo |
| `POST /ingest` | Ingesta del corpus preparado del piloto, con embeddings Google |
| `POST /search` | Recupera fragmentos con texto, origen, tiempos y score; no genera respuestas |

Con el servidor levantado y la clave configurada:

```bash
curl http://127.0.0.1:8000/models
curl -X POST http://127.0.0.1:8000/ingest \
  -H 'Content-Type: application/json' \
  -d '{"chunk_words":300,"overlap_words":60,"min_chunk_words":20}'
curl -X POST http://127.0.0.1:8000/search \
  -H 'Content-Type: application/json' \
  -d '{"question":"¿Cómo practico el paso básico de bachata?","top_k":3}'
```

La ingesta inicial aceptaba el corpus ya preparado. La fase final conserva ese
flujo y añade archivos TXT, Markdown y PDF con texto, además de rutas limitadas
a `data/imports/`. Los documentos en revisión permanecen fuera del índice.

Como punto de partida, `min_chunk_words=20` aparta 59 fragmentos muy cortos y
deja 70 candidatos de las 9 clases. Es una heurística provisional, no una
calibración de relevancia. Puede cambiarse entre 1 y el tamaño del fragmento;
los textos originales y la vista previa completa permanecen disponibles.

Se envían a Google los textos de los fragmentos en lotes de hasta 16 y, al
consultar, la pregunta. Chroma guarda localmente textos, metadatos y vectores
en `chroma/`. `/query` envía después a Gemini únicamente la pregunta, el perfil
opcional y los fragmentos recuperados numerados.

El índice usa distancia coseno. La respuesta expone `distance` y
`score = 1 - distance`, aproximadamente entre -1 y 1: un score mayor indica
mayor similitud y no es una probabilidad de que el consejo sea correcto.
`top_k` tiene valor predeterminado 3 y máximo 10. Puede filtrarse por `youtube_id`.
`/search` devuelve candidatos sin generar. `/query` aplica el criterio de
abstención y la validación de citas de la fase final.

### Persistencia y reanudación

- Los IDs estables permiten reutilizar vectores al repetir la misma ingesta.
- Cada lote terminado se guarda; un fallo de cuota permite reanudar los faltantes.
- Una colección nueva se activa solo después de completar todos sus fragmentos.
  Hasta entonces se conserva el índice activo anterior.
- La firma incluye corpus, configuración de embeddings y fragmentación. Si el
  corpus o la configuración cambian, la búsqueda pide volver a ingestar en lugar
  de mezclar espacios vectoriales o consultar contenido obsoleto.
- El piloto usa un solo proceso de Uvicorn; las operaciones de ingesta y búsqueda
  se serializan. No está diseñado todavía para múltiples procesos concurrentes.

Se usa el [cliente persistente de Chroma](https://docs.trychroma.com/docs/run-chroma/clients),
con vectores [suministrados explícitamente](https://docs.trychroma.com/docs/collections/add-data).
Las colecciones anteriores se conservan localmente; esta etapa no las borra.

### Qué se probó y qué falta

Pasaron 28 pruebas. ChromaDB se ejecutó de verdad con vectores sintéticos,
incluida una consulta desde un proceso nuevo para verificar persistencia.
También se probó reanudación tras un fallo de cuota simulado, conservación del
índice anterior, reutilización de vectores, cambios de configuración, errores
de red, clave ausente y validación de parámetros.

Las respuestas del SDK Google en las pruebas automatizadas son simuladas.
Después se ejecutó una integración real: se verificó `gemini-embedding-001`,
se generaron los embeddings de los 70 fragmentos y se guardaron en ChromaDB.
Tres preguntas sobre pausas de salsa, paso básico de bachata y posición de
palmas recuperaron las fuentes esperadas entre los tres primeros resultados.
Son comprobaciones iniciales, no una medición exhaustiva de calidad.

- `evidencias/fase8_pruebas.xml`: resultado de las pruebas.
- `evidencias/fase8_api.json`: estado real de API y configuración durante la revisión.
- `evidencias/fase8_google.json`: integración real, resultados de las tres
  preguntas y verificación de persistencia con los vectores reales desde un
  proceso nuevo. La evidencia anterior a configurar la clave se conserva
  como registro histórico.

## Sistema completo — fase final

### Arquitectura

```mermaid
flowchart TB
    USER[Usuario] <--> UI[Streamlit<br/>puerto 8501]
    UI <-->|HTTP JSON| API[FastAPI<br/>puerto 8000]

    subgraph INGESTA[Preparación e ingesta]
        CAT[Catálogo Astro] --> TRANS[Transcripciones autorizadas]
        TRANS --> DOCS[Documentos con metadatos]
        CAT --> DOCS
        UPLOAD[TXT / Markdown / PDF] --> DOCS
        DOCS --> CHUNK[Chunking<br/>300 palabras + solape]
        CHUNK --> EMB_DOC[Google AI<br/>embeddings de documentos]
        EMB_DOC --> VECTOR[(ChromaDB persistente<br/>120 fragmentos)]
    end

    API -->|POST /ingest| DOCS
    API -->|Pregunta| EMB_QUERY[Google AI<br/>embedding de consulta]
    EMB_QUERY --> VECTOR
    VECTOR -->|Top-k, texto, metadatos y score| DECISION{¿La evidencia<br/>cubre la pregunta?}

    DECISION -->|Sí| RAG[Prompt RAG<br/>pregunta + fragmentos numerados]
    DECISION -->|No| ABSTAIN[Abstención explícita<br/>sin llamar al generador]
    RAG --> ROUTER[Router de generación]

    ROUTER -->|Principal| GEMINI[Gemini<br/>gemini-3.5-flash-lite]
    ROUTER -.->|Respaldo opcional| OPENAI[OpenAI Responses API]
    GEMINI --> VALIDATE[Salida estructurada<br/>y validación de citas]
    OPENAI --> VALIDATE
    VALIDATE -->|Modo grounded: citas válidas| API
    VALIDATE -->|Contexto insuficiente| ABSTAIN
    ABSTAIN --> API
```

RAG no reentrena Gemini. El conocimiento permanece en documentos y vectores
locales; los fragmentos relevantes se incorporan como contexto al consultar.
Google AI genera embeddings y redacta la respuesta. ChromaDB persiste y busca
vectores. Streamlit solo consume FastAPI por HTTP. La configuración local puede
fijar `GENERATION_PROVIDER=google`; el router conserva OpenAI únicamente como
respaldo opcional cuando se usa `auto` y existe una clave con crédito.

### Configuración e instalación

Se probó la instalación completa con Python 3.14.7 en Windows. Los mismos
comandos generales sirven en macOS/Linux cambiando la activación del entorno:

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux
source .venv/bin/activate

python -m pip install -r requirements-dev.txt -r requirements-corpus.txt
cp .env.example .env
```

Completa `GOOGLE_API_KEY` en `.env`. De forma opcional, crea una clave separada
en [OpenAI API Keys](https://platform.openai.com/api-keys) y colócala en
`OPENAI_API_KEY`. La suscripción de ChatGPT no incluye uso de API: la
facturación de la plataforma es independiente.

```dotenv
GOOGLE_API_KEY=
EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMENSIONS=768
GENERATION_MODEL=gemini-3.5-flash-lite
MIN_RELEVANCE_SCORE=0.65
GENERATION_PROVIDER=google
OPENAI_API_KEY=
OPENAI_GENERATION_MODEL=gpt-6.2-sol
```

`.env`, `chroma/`, transcripciones y cargas locales están excluidos de Git.
Con `GENERATION_PROVIDER=google`, la ruta académica usa exclusivamente Gemini.
El valor `auto` mantiene Gemini como proveedor principal y solo intenta OpenAI
si Google devuelve indisponibilidad temporal; los valores `google` y
`openai` fuerzan un proveedor. Cada respuesta informa `generation_provider` y
`generation_model`, por lo que el respaldo nunca se presenta como Gemini.
La API consulta `/models` para ver qué modelos permite la cuenta. Si Google
retira el modelo generativo, actualiza `GENERATION_MODEL` por uno que anuncie
`generateContent`; no cambies el modelo de embeddings de un índice existente
sin volver a ingerir.

### Preparar el piloto y ejecutar

Los textos completos no se distribuyen en Git. Se regeneran desde las pistas
autorizadas y después se levantan API y UI en terminales distintas:

```bash
python scripts/fetch_transcripts.py
python scripts/prepare_corpus.py

# Terminal 1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2
python -m streamlit run ui/streamlit_app.py --server.port 8501
```

Si YouTube bloquea temporalmente una actualización pero ya existen descargas
locales verificables, se reconstruyen los JSONL y manifiestos sin consultar la
red mediante `python scripts/fetch_transcripts.py --recover-local`. Un
`--refresh` fallido conserva el último resultado válido.

Abre <http://127.0.0.1:8501>. En **Ingestar**, indexa el corpus Astro. FastAPI
queda documentado en <http://127.0.0.1:8000/docs>.

También puede indexarse una lista de rutas, siempre dentro de
`final/data/imports/`:

```bash
curl -X POST http://127.0.0.1:8000/ingest \
  -H 'Content-Type: application/json' \
  -d '{"paths":["data/imports/apuntes.md"],"chunk_words":300,"overlap_words":60}'
```

La UI permite cargar hasta 20 archivos `.txt`, `.md` o `.pdf`, 10 MB por
archivo y 30 MB en total. Un PDF escaneado sin texto se rechaza. Indexar cargas
activa un índice independiente; no modifica el corpus Astro original.

### Consultar con generación y citas

```bash
curl -X POST http://127.0.0.1:8000/query \
  -H 'Content-Type: application/json' \
  -d '{"question":"¿Cómo practico el paso básico de bachata?","top_k":3,"level":"Básico"}'
```

La respuesta contiene `answer`, `citations`, `abstained`, el modelo y el umbral.
Cada evidencia recibe `citation_index`; `used_in_answer` indica cuáles citó el
modelo generativo. La API rechaza una salida que cite índices inexistentes o que
omita las marcas `[n]` declaradas. Ambos proveedores usan salida estructurada.

La consulta funciona con una política RAG estricta. Si la evidencia supera el
umbral y cubre la pregunta, la respuesta queda anclada al corpus y usa citas
`[n]`. Si el score es bajo, la evidencia no cubre la pregunta o la salida no
puede validar sus citas, responde «No tengo evidencia suficiente en el corpus
de Astro para responder esa pregunta». Nunca completa con conocimiento
paramétrico. Una falla de clave, cuota, red o modelo sigue siendo un error
separado.

### Pruebas y evaluación

```bash
python -m pytest -q --junitxml=evidencias/fase_final_pruebas.xml
python scripts/evaluate_rag.py --output evidencias/evaluacion_final.json
```

La suite final ejecutó **39 pruebas** con éxito. Usa ChromaDB real y proveedores
Google simulados de forma explícita en las pruebas automatizadas. La ejecución
del 7 de diciembre de 2026 verificó por HTTP Uvicorn, `/docs`, `/query` con
índice vacío y Streamlit; está en `evidencias/fase_final_api.json`. No había
`GOOGLE_API_KEY`, por lo que no se declara una integración final de generación.

Una ejecución posterior con clave válida generó y activó 120 embeddings para 59
documentos. La pregunta «¿Cuál es la capital de Japón?» obtuvo score 0.533 y se
abstuvo sin llamar al generador; una consulta sobre el básico de bachata respondió
con tres citas, y una consulta de catálogo localizó la clase de cajita con una
cita. La evidencia está en `evidencias/fase_final_expansion.json`.

`data/evaluation/questions.json` define 24 preguntas antes de evaluar: técnica,
biblioteca, secuencias, ambigüedad y fuera de dominio. El script mide hit@3 de
fuente esperada, citas válidas, abstención y latencia. Sus resultados solo deben
guardarse después de una ejecución real; no sustituyen la revisión de baile por
instructores.

Documentos de entrega:

- `docs/CUMPLIMIENTO.md`: requisito → archivo → prueba → evidencia.
- `docs/REPORTE_ACADEMICO.md`: reporte breve solicitado.
- `docs/GUIA_DEFENSA.md`: recorrido de una consulta y explicación de módulos.
- `docs/REVISION_SUBTITULOS.md`: calidad y límites del material.

### Limitaciones y evidencia pendiente

- Los subtítulos automáticos siguen pendientes de cotejo integral con audio.
- La clase avanzada retenida no se usa para responder.
- No se implementó el validador opcional de secuencias: faltan transiciones
  confirmadas y no se inventaron aristas por intuición.
- Las capturas requeridas deben tomarse durante una ejecución real con la clave
  del evaluador: Streamlit con citas/scores, la misma pregunta en `/docs` y una
  pregunta fuera de dominio con abstención explícita.
