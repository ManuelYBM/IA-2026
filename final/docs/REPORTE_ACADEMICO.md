# Reporte académico — Astro AI

Astro AI es un sistema RAG para consultar clases autorizadas de salsa y bachata
de la academia Astro. El piloto parte de 60 videos: 59 documentos son elegibles
para recuperación y uno permanece en revisión. Diez videos cuentan con
subtítulos y 50 aportan únicamente metadatos verificables del catálogo, con una
advertencia que impide usarlos como instrucciones técnicas. El corpus conserva
1,701 segmentos o registros, 228 párrafos y 14,362 ocurrencias de palabras. Los subtítulos
son automáticos y su cotejo completo con audio sigue pendiente; por eso el
sistema no los presenta como material validado por instructores.

La partición usa hasta 300 palabras con 60 de solape. Se corta ante segmentos
apartados o pausas mayores de tres segundos para no unir explicaciones que no
son continuas. Cada fragmento conserva clase, origen, URL con tiempo real,
intervalo y referencias a los párrafos. Se omiten por defecto chunks menores de
20 palabras porque las pruebas iniciales mostraron 59 unidades muy cortas con
poca información; el corpus piloto deja 120 fragmentos candidatos.

`gemini-embedding-001`, con 768 dimensiones y normalización L2, produce los
vectores de documentos y preguntas con tareas complementarias. ChromaDB los
persiste y consulta con distancia coseno. El score expuesto es `1 - distancia`:
un valor mayor indica más similitud, pero no es una probabilidad de corrección.
Los IDs estables permiten reanudar una ingesta sin volver a generar vectores ya
guardados.

La consulta usa abstención estricta. Si el mejor score supera 0.65, Gemini recibe
la pregunta, el perfil opcional y los fragmentos numerados; debe responder en
español y citar `[n]`. La API valida que cada cita exista. Si el score es bajo,
el contexto no cubre la pregunta o la salida no valida sus citas, el sistema se
abstiene y no usa conocimiento paramétrico.

Google AI realiza dos funciones distintas: embeddings para recuperar y Gemini
para redactar. ChromaDB almacena y busca vectores; no genera texto. RAG no
reentrena Gemini: incorpora conocimiento en tiempo de consulta. Streamlit es
solo un cliente HTTP y nunca accede directamente a Google o Chroma.

La suite local ejecutó 39 pruebas: chunking, integridad, metadatos, configuración,
errores, citas, abstención, carga de archivos y persistencia real de Chroma entre
procesos. La integración inicial verificó 70 embeddings reales, reutilización
completa del índice, tres búsquedas del dominio y cinco ajenas; el umbral 0.65
separó las ocho muestras. Una prueba posterior con `gemini-3.5-flash-lite`
activó 120 chunks: Japón produjo abstención, bachata una respuesta con tres citas
y la clase de cajita se localizó mediante metadatos con una cita. La validación por instructores sigue
requiriendo revisión humana y no se sustituye con datos simulados.

Para mantener el sistema operativo durante saturaciones de Google se añadió un
respaldo OpenAI opcional. `auto` intenta primero Gemini y cambia únicamente ante
indisponibilidad temporal; los embeddings siguen siendo de Google y la respuesta
declara proveedor y modelo. Este respaldo no sustituye la demostración académica
obligatoria con Gemini.
