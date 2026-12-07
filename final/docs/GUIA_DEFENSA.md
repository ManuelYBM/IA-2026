# Guía breve para defender Astro AI

## Explicación en 60 segundos

Astro AI no es un chat que pregunta directamente a Gemini. Primero prepara
transcripciones autorizadas, las divide en fragmentos trazables y pide a Google
sus embeddings. ChromaDB guarda esos vectores. Cuando llega una pregunta, usa
el mismo modelo para vectorizarla, recupera los fragmentos más similares y solo
entonces pide a Gemini redactar una respuesta en español con citas. Si la
evidencia no basta, se abstiene. Streamlit muestra tanto la respuesta como los
fragmentos, sus fuentes y scores.

## Ejemplo de extremo a extremo

Pregunta: «¿Cómo se desplaza el paso básico de bachata y cómo se marca la
puntita?».

1. Streamlit envía la pregunta y el perfil opcional a `POST /query`.
2. `GoogleEmbedder` genera el vector con tarea `RETRIEVAL_QUERY`.
3. Chroma devuelve top-3; en la comprobación previa apareció la clase
   `w3aW1csfFqs` entre los primeros resultados.
4. FastAPI numera los fragmentos `[1]`, `[2]`, `[3]`.
5. Gemini recibe solo esos fragmentos y redacta en español.
6. `GoogleGenerator` valida que las marcas citadas existan.
7. Streamlit deja abrir la fuente de YouTube en el minuto recuperado.

## Qué hace cada módulo

- `corpus.py`: carga únicamente documentos incluidos en el manifiesto y valida
  hashes; evita incorporar revisiones o archivos ajenos.
- `chunk.py`: crea fragmentos con solape, tiempos e IDs estables.
- `embed.py`: verifica el modelo y obtiene embeddings de Google AI.
- `store.py`: persiste en Chroma y consulta por similitud coseno.
- `retrieve.py`: coordina ingesta reanudable y búsqueda.
- `generate.py`: construye el prompt anclado, llama a Gemini y valida citas.
- `main.py`: expone FastAPI y separa errores de corpus, índice y proveedor.
- `streamlit_app.py`: experiencia de chat, ingesta y evidencia; solo usa HTTP.

## Preguntas frecuentes del profesor

**¿RAG reentrena a Gemini?** No. Los documentos se guardan como embeddings y
se añaden como contexto en cada consulta.

**¿Por qué no es una probabilidad el score?** Es similitud coseno derivada de la
distancia de Chroma; mide cercanía vectorial, no verdad ni corrección técnica.

**¿Cómo evitan alucinaciones?** Umbral previo, prompt limitado a evidencia,
salida estructurada y validación de cada `[n]`. Además, un documento dudoso está
fuera del índice.

**¿Qué ocurre al reiniciar?** Chroma y `active_index.json` permanecen en disco.
La API verifica firma de corpus y configuración antes de consultar.

**¿Qué limitación principal existe?** Los subtítulos automáticos no equivalen a
validación del instructor. Las respuestas ayudan a localizar y resumir evidencia,
pero no sustituyen la revisión técnica de baile.
