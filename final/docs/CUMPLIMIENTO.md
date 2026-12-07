# Matriz de cumplimiento

Referencia académica: `inteligencia-artificial`, revisión `64c3260`, archivo
`RAG/Proyecto final/proyecto RAG.md`. La evidencia automatizada final está en
`evidencias/fase_final_pruebas.xml`; las integraciones históricas reales de
Google y Chroma están en `evidencias/fase8_google.json`.

| # | Requisito | Implementación | Prueba o evidencia | Estado |
|---:|---|---|---|---|
| 1 | `GET /health` | `app/main.py` | `test_health_corpus_preview_and_openapi` y `fase_final_api.json` | Cumple |
| 2 | `POST /ingest` con archivos o rutas | `app/main.py`, `app/documents.py` | `test_multipart_upload_is_extracted_indexed_and_queryable` | Cumple |
| 3 | `POST /query`: respuesta y citas | `app/main.py`, `app/generate.py` | pruebas `test_query_*` | Cumple |
| 4 | Fuera de dominio no causa 500 | respuesta general sin citas | `test_query_uses_general_answer_when_retrieval_score_is_low` | Cumple con adaptación funcional |
| 5 | CORS para Streamlit | middleware en `app/main.py` | inspección de aplicación y arranque HTTP | Cumple |
| 6 | Chroma persistente | `app/store.py`, carpeta local `chroma/` | `test_chroma_real_upsert_query_and_subprocess_persistence` | Cumple |
| 7 | Metadatos por chunk | `app/chunk.py`, `app/store.py` | pruebas de intervalos y metadatos | Cumple |
| 8 | top-k configurable | `SearchRequest`, `QueryRequest` | validación de búsqueda | Cumple |
| 9 | Mismo modelo de embeddings | `Settings.embedding_spec`, `GoogleEmbedder` | `test_google_adapter_uses_same_model_and_correct_document_query_tasks` | Cumple |
| 10 | Sin embeddings locales en producción | vectores explícitos Google → Chroma | adaptador y `embedding_function=None` | Cumple |
| 11 | Prompt numerado, español y anclado | `app/generate.py` | `test_google_generator_validates_structured_citations` | Cumple |
| 12 | Criterio de uso del corpus | `MIN_RELEVANCE_SCORE=0.65` + decisión de Gemini | prueba de score bajo y 8 búsquedas reales en `fase_final_google.json` | Adaptado a modo híbrido |
| 13 | Respuesta fuera del corpus | modo `general`, sin citas ni fragmentos irrelevantes | pruebas de respuesta general | Cumple con requisito funcional actual |
| 14 | UI para cargar e indexar | `ui/streamlit_app.py` | arranque HTTP 200 y prueba multipart de API | Cumple |
| 15 | Chat/pregunta contra `/query` | `ui/streamlit_app.py` | arranque Streamlit real | Cumple |
| 16 | Respuesta, citas, origen y score visibles | panel expandible de evidencia | inspección de UI; capturas pendientes del usuario | Cumple en código |
| 17 | Estados vacíos y errores visibles | sidebar, avisos y `api_error` | prueba de índice vacío y arranque sin clave | Cumple |
| 18 | Dependencias fijadas | `requirements*.txt` | instalación limpia en `.venv` con Python 3.14.7 | Cumple |
| 19 | Secreto fuera de Git | `.env.example`, `.gitignore` | `git status`; `.env` ausente | Cumple |
| 20 | README de instalación, API y UI | `README.md` | comandos ejecutados localmente | Cumple |

OpenAI es un respaldo operativo opcional. Google AI continúa en el camino
crítico de embeddings y Gemini sigue siendo el generador principal exigido; una
respuesta de respaldo expone `generation_provider: openai` y no se usa como
evidencia de cumplimiento del requisito Gemini.

## Criterios de aceptación

- Las cuatro piezas obligatorias están en el camino crítico: Streamlit llama a
  FastAPI; FastAPI solicita embeddings y generación a Google AI; Chroma persiste
  y recupera los fragmentos.
- El piloto contiene 10 documentos, 9 elegibles, 11,468 ocurrencias de palabras
  y 178 párrafos. Cumple el mínimo de cinco documentos.
- Los IDs de chunks son reproducibles y la activación del índice es atómica.
- La clave se validó y la integración real completó modelos, embeddings,
  recuperación y persistencia. Una prueba posterior con
  `gemini-3.5-flash-lite` produjo respuestas reales tanto en modo general como
  en modo documental con citas. Las capturas finales permanecen a cargo del autor.
