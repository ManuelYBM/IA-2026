"""Interfaz de Astro AI. Solo se comunica con FastAPI por HTTP."""

import os
import time

import httpx
import streamlit as st


st.set_page_config(page_title="Astro AI", page_icon="💃", layout="wide")
st.markdown("""
<style>
  :root { --astro: #6f2dbd; --astro2: #ff5d8f; }
  .stApp { background: linear-gradient(135deg, #fff 0%, #faf6ff 60%, #fff1f6 100%); }
  .astro-hero { padding: 1.3rem 1.6rem; border-radius: 18px; color: white;
    background: linear-gradient(115deg, var(--astro), var(--astro2)); margin-bottom: 1rem; }
  .astro-hero h1 { margin: 0; font-size: 2.1rem; }
  .source-card { border-left: 4px solid var(--astro); padding-left: .8rem; }
</style>
<div class="astro-hero"><h1>Astro AI</h1>
<p>Pregunta sobre clases de salsa y bachata y comprueba la evidencia usada.</p></div>
""", unsafe_allow_html=True)


def api_error(response):
    try:
        detail = response.json().get("detail", response.text)
        if isinstance(detail, dict):
            return detail.get("message") or detail.get("state") or str(detail)
        return str(detail)
    except (ValueError, AttributeError):
        return response.text or f"HTTP {response.status_code}"


def request(method, path, **kwargs):
    base = st.session_state.api_url.rstrip("/")
    try:
        response = httpx.request(method, base + path, timeout=120, **kwargs)
        if response.is_error:
            raise RuntimeError(api_error(response))
        return response.json()
    except httpx.RequestError as exc:
        raise RuntimeError("No se pudo conectar con FastAPI. Comprueba que Uvicorn esté activo.") from exc


if "api_url" not in st.session_state:
    st.session_state.api_url = os.environ.get("ASTRO_API_URL", "http://127.0.0.1:8000")
if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.header("Conexión")
    st.session_state.api_url = st.text_input("URL de FastAPI", st.session_state.api_url)
    try:
        health = request("GET", "/health")
        st.success("API conectada")
        st.caption(f"Índice: {health['index']['state']} · Corpus: {health['corpus']['state']}")
        if not health.get("google_key_configured"):
            st.warning("Falta GOOGLE_API_KEY en el backend.")
    except RuntimeError as exc:
        health = None
        st.error(str(exc))
    st.divider()
    st.header("Perfil opcional")
    dance = st.selectbox("Baile", ["", "Salsa", "Bachata", "Chachachá", "Otro"])
    level = st.selectbox("Nivel", ["", "Básico", "Intermedio", "Avanzado"])
    role = st.selectbox("Rol", ["", "Guía", "Seguidor/a", "Ambos"])
    purpose = st.selectbox("Propósito", ["", "Social", "Coreográfico"])
    if st.button("Nueva conversación", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

chat_tab, ingest_tab, corpus_tab = st.tabs(["💬 Consultar", "📥 Ingestar", "📚 Corpus"])

with chat_tab:
    st.caption("Las respuestas técnicas deben incluir citas [n]. Los fragmentos aparecen debajo.")

    def render_message(message):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("error"):
                st.caption("No se pudo completar esta respuesta. Puedes intentarlo otra vez.")
            elif message.get("provider"):
                mode = "documentos y citas" if message.get("mode") == "grounded" else "respuesta general"
                latency = f" · {message['latency']:.1f} s" if message.get("latency") is not None else ""
                st.caption(
                    f"{mode} · {message['provider']} · {message.get('model', 'modelo no informado')}"
                    f"{latency}"
                )
            for citation in message.get("citations", []):
                label = (f"[{citation['citation_index']}] {citation['title']} · "
                         f"score {citation['score']:.3f}")
                with st.expander(label):
                    st.markdown(f"<div class='source-card'>{citation['text']}</div>", unsafe_allow_html=True)
                    if citation.get("source_url", "").startswith("http"):
                        st.link_button("Abrir fuente", citation["source_url"])
                    st.caption(f"Origen: {citation['source']} · El score coseno no es una probabilidad.")

    chat_history = st.container(height=520, border=False)
    with chat_history:
        if not st.session_state.messages:
            st.info("Escribe una pregunta para comenzar la conversación.")
        for message in st.session_state.messages:
            render_message(message)

    question = st.chat_input("Ejemplo: ¿Cómo practico el paso básico de bachata?")
    if question:
        user_message = {"role": "user", "content": question}
        st.session_state.messages.append(user_message)
        with chat_history:
            render_message(user_message)
            with st.chat_message("assistant"):
                started = time.perf_counter()
                with st.spinner("Astro está buscando evidencia y preparando la respuesta…"):
                    try:
                        result = request("POST", "/query", json={
                            "question": question, "top_k": 3,
                            "dance": dance or None, "level": level or None,
                            "role": role or None, "purpose": purpose or None,
                        })
                        visible = [
                            c for c in result["citations"] if c.get("used_in_answer")
                        ]
                        assistant_message = {
                            "role": "assistant",
                            "content": result["answer"],
                            "citations": visible,
                            "provider": result.get("generation_provider"),
                            "model": result.get("generation_model"),
                            "mode": result.get("generation_mode"),
                            "latency": time.perf_counter() - started,
                        }
                        st.session_state.messages.append(assistant_message)
                        st.markdown(assistant_message["content"])
                        mode = (
                            "documentos y citas"
                            if assistant_message["mode"] == "grounded"
                            else "respuesta general"
                        )
                        st.caption(
                            f"{mode} · {assistant_message['provider']} · "
                            f"{assistant_message['model']} · {assistant_message['latency']:.1f} s"
                        )
                        for citation in visible:
                            label = (
                                f"[{citation['citation_index']}] {citation['title']} · "
                                f"score {citation['score']:.3f}"
                            )
                            with st.expander(label):
                                st.write(citation["text"])
                                if citation.get("source_url", "").startswith("http"):
                                    st.link_button("Abrir fuente", citation["source_url"])
                    except RuntimeError as exc:
                        assistant_message = {
                            "role": "assistant", "content": str(exc), "error": True,
                        }
                        st.session_state.messages.append(assistant_message)
                        st.error(str(exc))
                        st.caption("No se pudo completar esta respuesta. Puedes intentarlo otra vez.")

with ingest_tab:
    st.subheader("Corpus preparado de Astro")
    st.write("Indexa las transcripciones autorizadas preparadas por los scripts del proyecto.")
    if st.button("Indexar corpus Astro", type="primary", use_container_width=True):
        with st.spinner("Generando embeddings y guardando en ChromaDB…"):
            try:
                result = request("POST", "/ingest", json={
                    "chunk_words": 300, "overlap_words": 60, "min_chunk_words": 20,
                })
                st.success(f"{result['documents_indexed']} documentos y {result['chunks_indexed']} fragmentos indexados.")
            except RuntimeError as exc:
                st.error(str(exc))

    st.divider()
    st.subheader("Documentos propios")
    st.warning("Al indexar archivos propios se reemplaza el índice activo, no los originales del corpus Astro.")
    uploads = st.file_uploader(
        "Carga hasta 20 archivos TXT, Markdown o PDF con texto",
        type=["txt", "md", "pdf"], accept_multiple_files=True,
    )
    c1, c2 = st.columns(2)
    chunk_words = c1.number_input("Palabras por fragmento", 50, 600, 300, 10)
    overlap_words = c2.number_input("Solape", 0, 200, 60, 10)
    if st.button("Indexar archivos", disabled=not uploads, use_container_width=True):
        if overlap_words >= chunk_words:
            st.error("El solape debe ser menor que el tamaño del fragmento.")
        else:
            files = [("files", (item.name, item.getvalue(), item.type)) for item in uploads]
            try:
                result = request("POST", "/ingest", files=files, data={
                    "chunk_words": str(chunk_words), "overlap_words": str(overlap_words),
                    "min_chunk_words": "20",
                })
                st.success(f"{result['documents_indexed']} documentos y {result['chunks_indexed']} fragmentos indexados.")
            except RuntimeError as exc:
                st.error(str(exc))

with corpus_tab:
    st.subheader("Clases del piloto")
    if st.button("Actualizar lista") or health:
        try:
            documents = request("GET", "/corpus")["documents"]
            for document in documents:
                icon = "✅" if document["retrieval_eligible"] else "🟡"
                st.markdown(f"{icon} **{document['title']}**")
                st.caption(f"{document['paragraphs']} párrafos · {document['review_status']}")
        except RuntimeError as exc:
            st.error(str(exc))
