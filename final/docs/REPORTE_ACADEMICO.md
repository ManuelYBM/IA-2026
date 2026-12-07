# Reporte académico — Astro AI

Astro AI es un sistema RAG para consultar clases autorizadas de salsa y bachata
de la academia Astro. El piloto parte de 10 videos: 9 documentos son elegibles
para recuperación y uno permanece en revisión. El corpus preparado conserva
1,651 segmentos, 178 párrafos y 11,468 ocurrencias de palabras. Los subtítulos
son automáticos y su cotejo completo con audio sigue pendiente; por eso el
sistema no los presenta como material validado por instructores.

La partición usa hasta 300 palabras con 60 de solape. Se corta ante segmentos
apartados o pausas mayores de tres segundos para no unir explicaciones que no
son continuas. Cada fragmento conserva clase, origen, URL con tiempo real,
intervalo y referencias a los párrafos. Se omiten por defecto chunks menores de
20 palabras porque las pruebas iniciales mostraron 59 unidades muy cortas con
poca información; el corpus piloto deja 70 fragmentos candidatos.

`gemini-embedding-001`, con 768 dimensiones y normalización L2, produce los
vectores de documentos y preguntas con tareas complementarias. ChromaDB los
persiste y consulta con distancia coseno. El score expuesto es `1 - distancia`:
un valor mayor indica más similitud, pero no es una probabilidad de corrección.
Los IDs estables permiten reanudar una ingesta sin volver a generar vectores ya
guardados.

La consulta opera en dos modos. Si el mejor score supera 0.65, Gemini recibe la
pregunta, el perfil opcional y los fragmentos numerados; debe responder en
español y citar `[n]`. La API valida que cada cita exista. Si el score es bajo,
el contexto no cubre la pregunta o la salida documental no valida sus citas,
el sistema cambia a una respuesta general sin atribuirla al corpus y sin mostrar
fragmentos irrelevantes.

Google AI realiza dos funciones distintas: embeddings para recuperar y Gemini
para redactar. ChromaDB almacena y busca vectores; no genera texto. RAG no
reentrena Gemini: incorpora conocimiento en tiempo de consulta. Streamlit es
solo un cliente HTTP y nunca accede directamente a Google o Chroma.

La suite local ejecutó 37 pruebas: chunking, integridad, metadatos, configuración,
errores, citas, modo general, carga de archivos y persistencia real de Chroma entre
procesos. La integración final verificó 70 embeddings reales, reutilización
completa del índice, tres búsquedas del dominio y cinco ajenas; el umbral 0.65
separó las ocho muestras. Una prueba posterior con `gemini-3.5-flash-lite`
produjo una respuesta general para «Hola» y una respuesta documental con tres
citas para una consulta sobre bachata. La validación por instructores sigue
requiriendo revisión humana y no se sustituye con datos simulados.

Para mantener el sistema operativo durante saturaciones de Google se añadió un
respaldo OpenAI opcional. `auto` intenta primero Gemini y cambia únicamente ante
indisponibilidad temporal; los embeddings siguen siendo de Google y la respuesta
declara proveedor y modelo. Este respaldo no sustituye la demostración académica
obligatoria con Gemini.
