from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path

from dotenv import dotenv_values

from app.errors import ServiceError


@dataclass(frozen=True)
class Settings:
    google_api_key: str = field(default="", repr=False)
    embedding_model: str = "gemini-embedding-001"
    embedding_dimensions: int = 768
    generation_model: str = "gemini-3.5-flash-lite"
    min_relevance_score: float = 0.65
    openai_api_key: str = field(default="", repr=False)
    openai_generation_model: str = "gpt-6.2-sol"
    generation_provider: str = "google"

    @classmethod
    def load(cls, root):
        path = Path(root) / ".env"
        local = dotenv_values(path) if path.exists() else {}

        def value(name, default=""):
            return os.environ.get(name, local.get(name) or default).strip()

        try:
            dimensions = int(value("EMBEDDING_DIMENSIONS", "768"))
            if dimensions not in (768, 1536, 3072):
                raise ValueError
        except ValueError as exc:
            raise ServiceError("invalid_configuration", "EMBEDDING_DIMENSIONS debe ser 768, 1536 o 3072.") from exc
        model = value("EMBEDDING_MODEL", "gemini-embedding-001").removeprefix("models/")
        if model != "gemini-embedding-001":
            raise ServiceError("unsupported_model", "Esta integración usa gemini-embedding-001. Consulta /models para verificar su disponibilidad.")
        generation_model = value("GENERATION_MODEL", "gemini-3.5-flash-lite").removeprefix("models/")
        openai_model = value("OPENAI_GENERATION_MODEL", "gpt-6.2-sol")
        provider = value("GENERATION_PROVIDER", "google").lower()
        if provider not in ("auto", "google", "openai"):
            raise ServiceError(
                "invalid_configuration",
                "GENERATION_PROVIDER debe ser auto, google u openai.",
            )
        try:
            min_score = float(value("MIN_RELEVANCE_SCORE", "0.65"))
            if not -1 <= min_score <= 1:
                raise ValueError
        except ValueError as exc:
            raise ServiceError(
                "invalid_configuration",
                "MIN_RELEVANCE_SCORE debe estar entre -1 y 1.",
            ) from exc
        return cls(
            google_api_key=value("GOOGLE_API_KEY"),
            embedding_model=model,
            embedding_dimensions=dimensions,
            generation_model=generation_model,
            min_relevance_score=min_score,
            openai_api_key=value("OPENAI_API_KEY"),
            openai_generation_model=openai_model,
            generation_provider=provider,
        )

    @property
    def embedding_spec(self):
        return {
            "provider": "google_ai", "model": self.embedding_model,
            "dimensions": self.embedding_dimensions,
            "document_task": "RETRIEVAL_DOCUMENT", "query_task": "RETRIEVAL_QUERY",
            "normalization": "l2", "distance": "cosine", "adapter_version": 1,
        }

    @property
    def embedding_fingerprint(self):
        return hashlib.sha256(json.dumps(self.embedding_spec, sort_keys=True).encode()).hexdigest()
