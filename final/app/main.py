"""API del piloto: corpus, ingesta Google AI y búsqueda en ChromaDB."""

from pathlib import Path
from typing import Optional
from threading import RLock

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.chunk import ChunkConfig, chunk_document
from app.corpus import CorpusError, load_corpus
from app.embed import GoogleEmbedder
from app.errors import ServiceError
from app.retrieve import RetrievalService, manifest_hash
from app.settings import Settings
from app.store import VectorStore


class ChunkParameters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chunk_words: int = Field(default=300, ge=50, le=600, strict=True)
    overlap_words: int = Field(default=60, ge=0, le=200, strict=True)

    @model_validator(mode="after")
    def validate_overlap(self):
        if self.overlap_words >= self.chunk_words:
            raise ValueError("El solape debe ser menor que el tamaño del fragmento.")
        return self


class PreviewRequest(ChunkParameters):
    youtube_id: Optional[str] = Field(default=None, pattern=r"^[A-Za-z0-9_-]{11}$")
    offset: int = Field(default=0, ge=0, strict=True)
    limit: int = Field(default=3, ge=1, le=100, strict=True)


class IngestRequest(ChunkParameters):
    min_chunk_words: int = Field(default=20, ge=1, le=300, strict=True)

    @model_validator(mode="after")
    def validate_minimum(self):
        if self.min_chunk_words > self.chunk_words:
            raise ValueError("El mínimo de palabras no puede superar el tamaño de fragmento.")
        return self


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=2000, strict=True)
    top_k: int = Field(default=3, ge=1, le=10, strict=True)
    youtube_id: Optional[str] = Field(default=None, pattern=r"^[A-Za-z0-9_-]{11}$")

    @field_validator("question", mode="before")
    @classmethod
    def strip_question(cls, value):
        return value.strip() if isinstance(value, str) else value


def create_app(project_root=None, embedder_factory=GoogleEmbedder):
    root = Path(project_root) if project_root is not None else Path(__file__).resolve().parents[1]
    api = FastAPI(
        title="Astro AI — API del piloto", version="0.2.0",
        description="Embeddings de Google AI y búsqueda persistente en ChromaDB. Generación Gemini pendiente.",
    )
    api.add_middleware(
        CORSMiddleware, allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
        allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
    )
    index_lock = RLock()

    @api.exception_handler(ServiceError)
    def service_error_handler(_, exc):
        return JSONResponse(status_code=exc.status_code, content={"detail": {"code": exc.code, "message": str(exc)}})

    def index_status():
        status = VectorStore(root).status()
        settings = Settings.load(root)
        if status["state"] == "ready":
            if status["embedding_fingerprint"] != settings.embedding_fingerprint:
                status["state"] = "configuration_changed"
            elif not (root / "data/pilot/corpus_manifest.json").is_file() or status["corpus_manifest_sha256"] != manifest_hash(root):
                status["state"] = "stale"
        return status

    def with_retrieval(operation):
        settings = Settings.load(root)
        embedder = embedder_factory(settings)
        try:
            return operation(RetrievalService(root, settings, embedder))
        finally:
            embedder.close()

    def corpus_or_error():
        try:
            return load_corpus(root)
        except CorpusError as exc:
            raise HTTPException(status_code=409, detail={"state": exc.state, "message": str(exc)}) from exc

    @api.get("/health", summary="Estado de la API y disponibilidad del corpus")
    def health():
        corpus = {"state": "ready"}
        try:
            items = load_corpus(root)
            corpus.update({
                "documents": len(items),
                "eligible_documents": sum(i.document.retrieval_eligible for i in items),
            })
            if not items or not any(i.document.retrieval_eligible for i in items):
                corpus["state"] = "empty"
        except CorpusError as exc:
            corpus = {"state": exc.state, "message": str(exc)}
        try:
            settings = Settings.load(root)
            index = index_status()
            key_configured = bool(settings.google_api_key)
            chroma_connected = True
        except ServiceError as exc:
            index = {"state": "unavailable", "code": exc.code}
            key_configured = False
            chroma_connected = False
        return {
            "status": "ok", "stage": "retrieval", "corpus": corpus,
            "google_key_configured": key_configured, "index": index,
            "embeddings_connected": key_configured and index.get("google_model_verified", False) and index["state"] == "ready",
            "vector_index_connected": chroma_connected,
            "generation_connected": False,
        }

    @api.get("/index", summary="Estado y configuración del índice persistente")
    def index():
        with index_lock:
            return index_status()

    @api.get("/models", summary="Consultar modelos disponibles con la clave de Google")
    def models():
        embedder = embedder_factory(Settings.load(root))
        try:
            return {"models": embedder.available_models()}
        finally:
            embedder.close()

    @api.get("/corpus", summary="Clases disponibles y estado de revisión")
    def corpus():
        items = corpus_or_error()
        return {"documents": [{
            "youtube_id": i.document.youtube_id, "title": i.document.title,
            "source": i.source, "source_url": i.document.source_url,
            "retrieval_eligible": i.document.retrieval_eligible,
            "review_status": i.document.review_status,
            "paragraphs": len(i.document.blocks),
        } for i in items]}

    @api.post("/chunks/preview", summary="Ver fragmentos con texto, origen y tiempos")
    def preview(request: PreviewRequest):
        items = corpus_or_error()
        if request.youtube_id:
            items = [i for i in items if i.document.youtube_id == request.youtube_id]
            if not items:
                raise HTTPException(status_code=404, detail="La clase no está en el corpus del piloto.")
            if not items[0].document.retrieval_eligible:
                raise HTTPException(status_code=409, detail="Esta clase está en revisión y fuera de recuperación.")
        config = ChunkConfig(request.chunk_words, request.overlap_words)
        chunks = [c for item in items for c in chunk_document(item, config)]
        return {
            "documents_used": sum(i.document.retrieval_eligible for i in items),
            "total_chunks": len(chunks),
            "config": {"chunk_words": config.words, "overlap_words": config.overlap, "max_gap_seconds": config.max_gap_seconds},
            "offset": request.offset,
            "chunks": chunks[request.offset:request.offset + request.limit],
        }

    @api.post("/ingest", summary="Ingestar el corpus preparado del piloto con Google AI")
    def ingest(request: IngestRequest):
        with index_lock:
            items = corpus_or_error()
            return with_retrieval(lambda service: service.ingest(
                items, ChunkConfig(request.chunk_words, request.overlap_words), request.min_chunk_words,
            ))

    @api.post("/search", summary="Recuperar evidencia con embeddings de Google y ChromaDB")
    def search(request: SearchRequest):
        with index_lock:
            items = corpus_or_error()
            if request.youtube_id:
                selected = [i for i in items if i.document.youtube_id == request.youtube_id]
                if not selected:
                    raise HTTPException(status_code=404, detail="La clase no está en el corpus.")
                if not selected[0].document.retrieval_eligible:
                    raise HTTPException(status_code=409, detail="La clase está en revisión y fuera de recuperación.")
            if index_status()["state"] == "empty":
                return {"citations": [], "state": "index_empty", "generation_performed": False}
            return with_retrieval(lambda service: service.search(request.question, request.top_k, request.youtube_id))

    return api


app = create_app()
