"""API de Astro AI: corpus, ingesta, recuperación y generación RAG."""

from pathlib import Path
from threading import RLock
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from starlette.datastructures import UploadFile as StarletteUploadFile

from app.chunk import ChunkConfig, chunk_document
from app.corpus import CorpusError, load_corpus
from app.documents import (
    activate_upload_manifest, chunk_documents, load_paths, persist_uploads,
    stage_upload_manifest, upload_manifest_hash,
)
from app.embed import GoogleEmbedder
from app.errors import ServiceError
from app.generate import ABSTENTION, GenerationRouter, threshold_abstention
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
    paths: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def validate_minimum(self):
        if self.min_chunk_words > self.chunk_words:
            raise ValueError("El mínimo de palabras no puede superar el tamaño de fragmento.")
        if any(not path.strip() for path in self.paths):
            raise ValueError("Las rutas no pueden estar vacías.")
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


class QueryRequest(SearchRequest):
    dance: Optional[str] = Field(default=None, max_length=50)
    level: Optional[str] = Field(default=None, max_length=50)
    role: Optional[str] = Field(default=None, max_length=50)
    purpose: Optional[str] = Field(default=None, max_length=50)

    @field_validator("dance", "level", "role", "purpose", mode="before")
    @classmethod
    def normalize_profile(cls, value):
        if value is None:
            return None
        value = value.strip() if isinstance(value, str) else value
        return value or None

    @property
    def profile(self):
        return {
            "baile": self.dance, "nivel": self.level,
            "rol": self.role, "propósito": self.purpose,
        }


def create_app(project_root=None, embedder_factory=GoogleEmbedder, generator_factory=GenerationRouter):
    root = Path(project_root) if project_root is not None else Path(__file__).resolve().parents[1]
    api = FastAPI(
        title="Astro AI — API RAG", version="1.0.0",
        description=("RAG con embeddings de Google AI, ChromaDB persistente y "
                     "respuestas Gemini ancladas a evidencia del corpus."),
    )
    api.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
        allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
    )
    index_lock = RLock()

    @api.exception_handler(ServiceError)
    def service_error_handler(_, exc):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": {"code": exc.code, "message": str(exc)}},
        )

    def current_corpus_hash(record):
        if record.get("corpus_kind", "prepared_astro") == "uploads":
            return upload_manifest_hash(root)
        path = root / "data/pilot/corpus_manifest.json"
        return manifest_hash(root) if path.is_file() else None

    def index_status():
        status = VectorStore(root).status()
        settings = Settings.load(root)
        if status["state"] == "ready":
            actual_hash = current_corpus_hash(status)
            if status["embedding_fingerprint"] != settings.embedding_fingerprint:
                status["state"] = "configuration_changed"
            elif not actual_hash or status["corpus_manifest_sha256"] != actual_hash:
                status["state"] = "stale"
        return status

    def corpus_or_error():
        try:
            return load_corpus(root)
        except CorpusError as exc:
            raise HTTPException(
                status_code=409, detail={"state": exc.state, "message": str(exc)},
            ) from exc

    def with_retrieval(operation):
        settings = Settings.load(root)
        embedder = embedder_factory(settings)
        try:
            return operation(RetrievalService(root, settings, embedder))
        finally:
            embedder.close()

    def validate_video_filter(youtube_id):
        if not youtube_id:
            return
        selected = [item for item in corpus_or_error() if item.document.youtube_id == youtube_id]
        if not selected:
            raise HTTPException(status_code=404, detail="La clase no está en el corpus.")
        if not selected[0].document.retrieval_eligible:
            raise HTTPException(status_code=409, detail="La clase está en revisión y fuera de recuperación.")

    def retrieve(request):
        status = index_status()
        if status["state"] == "empty":
            return {"citations": [], "state": "index_empty",
                    "message": "Primero ingesta el corpus con POST /ingest.",
                    "generation_performed": False}
        if status["state"] == "configuration_changed":
            raise ServiceError(
                "embedding_mismatch",
                "El modelo o dimensión cambió. Ingesta de nuevo antes de consultar.", 409,
            )
        if status["state"] == "stale":
            raise ServiceError(
                "stale_index",
                "El corpus cambió. Ingesta su nueva versión antes de consultar.", 409,
            )
        if status["state"] != "ready":
            raise ServiceError(
                "index_not_ready",
                "El índice no coincide con el corpus o la configuración; ejecuta /ingest.", 409,
            )
        if request.youtube_id and status.get("corpus_kind", "prepared_astro") != "prepared_astro":
            raise HTTPException(status_code=409, detail="El filtro de clase solo está disponible para el corpus Astro.")
        validate_video_filter(request.youtube_id)
        return with_retrieval(lambda service: service.search(
            request.question, request.top_k, request.youtube_id,
            current_corpus_hash(status),
        ))

    async def parse_ingest_request(request):
        content_type = request.headers.get("content-type", "").lower()
        uploads = []
        try:
            if content_type.startswith("multipart/form-data"):
                form = await request.form()
                uploads = [
                    (value.filename, await value.read())
                    for value in form.getlist("files")
                    if isinstance(value, StarletteUploadFile)
                ]
                values = {}
                for key in ("chunk_words", "overlap_words", "min_chunk_words"):
                    if form.get(key) not in (None, ""):
                        values[key] = int(form[key])
                payload = IngestRequest.model_validate(values)
            else:
                payload = IngestRequest.model_validate(await request.json())
        except (ValidationError, ValueError, TypeError) as exc:
            errors = exc.errors() if isinstance(exc, ValidationError) else [{
                "type": "value_error", "loc": ("body",), "msg": str(exc), "input": None,
            }]
            raise RequestValidationError(errors) from exc
        return payload, uploads

    @api.get("/health", summary="Estado de API, corpus, índice y generación")
    def health():
        corpus = {"state": "ready"}
        try:
            items = load_corpus(root)
            corpus.update({"documents": len(items),
                           "eligible_documents": sum(item.document.retrieval_eligible for item in items)})
            if not items or not any(item.document.retrieval_eligible for item in items):
                corpus["state"] = "empty"
        except CorpusError as exc:
            corpus = {"state": exc.state, "message": str(exc)}
        try:
            settings = Settings.load(root)
            index = index_status()
            key_configured = bool(settings.google_api_key)
            generation_model = settings.generation_model
            openai_key_configured = bool(settings.openai_api_key)
            generation_provider = settings.generation_provider
            chroma_connected = True
        except ServiceError as exc:
            index = {"state": "unavailable", "code": exc.code}
            key_configured = False
            generation_model = None
            openai_key_configured = False
            generation_provider = None
            chroma_connected = False
        return {
            "status": "ok", "stage": "complete_rag", "corpus": corpus,
            "google_key_configured": key_configured, "index": index,
            "embeddings_connected": key_configured and index.get("google_model_verified", False) and index["state"] == "ready",
            "vector_index_connected": chroma_connected,
            "generation_configured": (
                (generation_provider in ("auto", "google") and key_configured)
                or (generation_provider in ("auto", "openai") and openai_key_configured)
            ),
            "generation_provider": generation_provider,
            "generation_model": generation_model,
            "openai_key_configured": openai_key_configured,
            "openai_generation_model": settings.openai_generation_model if generation_provider else None,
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
        return {"documents": [{
            "youtube_id": item.document.youtube_id, "title": item.document.title,
            "source": item.source, "source_url": item.document.source_url,
            "retrieval_eligible": item.document.retrieval_eligible,
            "review_status": item.document.review_status, "paragraphs": len(item.document.blocks),
        } for item in corpus_or_error()]}

    @api.post("/chunks/preview", summary="Ver fragmentos con texto, origen y tiempos")
    def preview(request: PreviewRequest):
        items = corpus_or_error()
        if request.youtube_id:
            items = [item for item in items if item.document.youtube_id == request.youtube_id]
            if not items:
                raise HTTPException(status_code=404, detail="La clase no está en el corpus del piloto.")
            if not items[0].document.retrieval_eligible:
                raise HTTPException(status_code=409, detail="Esta clase está en revisión y fuera de recuperación.")
        config = ChunkConfig(request.chunk_words, request.overlap_words)
        chunks = [chunk for item in items for chunk in chunk_document(item, config)]
        return {
            "documents_used": sum(item.document.retrieval_eligible for item in items),
            "total_chunks": len(chunks),
            "config": {"chunk_words": config.words, "overlap_words": config.overlap,
                       "max_gap_seconds": config.max_gap_seconds},
            "offset": request.offset,
            "chunks": chunks[request.offset:request.offset + request.limit],
        }

    @api.post(
        "/ingest", summary="Ingestar el corpus Astro, rutas permitidas o archivos",
        openapi_extra={"requestBody": {"content": {
            "application/json": {"schema": IngestRequest.model_json_schema()},
            "multipart/form-data": {"schema": {"type": "object", "properties": {
                "files": {"type": "array", "items": {"type": "string", "format": "binary"}},
                "chunk_words": {"type": "integer", "default": 300},
                "overlap_words": {"type": "integer", "default": 60},
                "min_chunk_words": {"type": "integer", "default": 20},
            }, "required": ["files"]}},
        }}},
    )
    async def ingest(request: Request):
        payload, uploads = await parse_ingest_request(request)
        config = ChunkConfig(payload.chunk_words, payload.overlap_words)
        with index_lock:
            if uploads or payload.paths:
                documents = persist_uploads(root, uploads) if uploads else load_paths(root, payload.paths)
                chunks = chunk_documents(documents, config)
                corpus_hash, staged_manifest = stage_upload_manifest(root, documents)
                try:
                    result = with_retrieval(lambda service: service.ingest_chunks(
                        chunks, corpus_hash=corpus_hash, corpus_kind="uploads",
                        config=config, min_words=payload.min_chunk_words,
                    ))
                    activate_upload_manifest(root, staged_manifest)
                    return result
                finally:
                    staged_manifest.unlink(missing_ok=True)
            return with_retrieval(lambda service: service.ingest(
                corpus_or_error(), config, payload.min_chunk_words,
            ))

    @api.post("/search", summary="Recuperar evidencia sin generar una respuesta")
    def search(request: SearchRequest):
        with index_lock:
            return retrieve(request)

    @api.post("/query", summary="Responder únicamente con evidencia del corpus")
    def query(request: QueryRequest):
        with index_lock:
            result = retrieve(request)
            citations = result.get("citations", [])
            settings = Settings.load(root)
            for index_value, citation in enumerate(citations, 1):
                citation["citation_index"] = index_value
                citation["used_in_answer"] = False
            abstention = threshold_abstention(settings, citations)
            if abstention:
                return {
                    **abstention, "question": request.question,
                    "citations": citations, "generation_performed": False,
                    "score_threshold": settings.min_relevance_score,
                    "score_metric": "cosine_similarity",
                    "score_is_probability": False,
                }
            generator = generator_factory(settings)
            try:
                try:
                    generated = generator.answer(
                        request.question, citations, request.profile,
                    )
                except ServiceError as exc:
                    if exc.code != "invalid_generation":
                        raise
                    generated = {
                        "answer": ABSTENTION,
                        "abstained": True,
                        "cited_indices": [],
                        "generation_model": None,
                        "generation_provider": None,
                        "generation_mode": "abstained",
                        "reason": "generation_not_grounded",
                    }
            finally:
                generator.close()
            cited_indices = set(generated["cited_indices"])
            for citation in citations:
                citation["used_in_answer"] = citation["citation_index"] in cited_indices
            return {
                **generated, "question": request.question, "citations": citations,
                "generation_performed": True,
                "score_threshold": settings.min_relevance_score,
                "score_metric": "cosine_similarity", "score_is_probability": False,
            }

    return api


app = create_app()
