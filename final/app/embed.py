"""Embeddings reales de Google AI. Sin proveedor alternativo implícito."""

import math

import httpx

from google import genai
from google.genai import errors, types

from app.errors import ServiceError


class GoogleEmbedder:
    def __init__(self, settings):
        if not settings.google_api_key:
            raise ServiceError("missing_api_key", "Falta GOOGLE_API_KEY en final/.env. Configura la clave de Google AI Studio.")
        self.settings = settings
        self.client = genai.Client(
            api_key=settings.google_api_key,
            http_options=types.HttpOptions(timeout=30000, retry_options=types.HttpRetryOptions(attempts=1)),
        )
        self.model_verified = False

    def close(self):
        self.client.close()

    def _call(self, operation):
        try:
            return operation()
        except errors.APIError as exc:
            if exc.code == 429:
                raise ServiceError("google_quota", "Google AI informó un límite de cuota. El avance se conserva; inténtalo más tarde.") from exc
            if exc.code in (401, 403):
                raise ServiceError("google_access", "Google AI rechazó la clave o sus permisos. Revisa la configuración en AI Studio.") from exc
            if exc.code == 404:
                raise ServiceError("google_model_unavailable", "El modelo configurado no está disponible para esta clave. Consulta /models.") from exc
            raise ServiceError("google_error", "Google AI no pudo completar la operación. Revisa su disponibilidad y configuración.", 502) from exc
        except (TimeoutError, OSError, httpx.HTTPError) as exc:
            raise ServiceError("google_network", "No se pudo conectar con Google AI.", 502) from exc

    def available_models(self):
        return self._call(lambda: [
            {"name": m.name, "supported_actions": m.supported_actions or []}
            for m in self.client.models.list()
        ])

    def verify_model(self):
        if self.model_verified:
            return
        model = self._call(lambda: self.client.models.get(model=self.settings.embedding_model))
        actions = model.supported_actions or []
        if "embedContent" not in actions:
            raise ServiceError("google_model_not_embedding", "El modelo configurado no anuncia soporte para embedContent.")
        self.model_verified = True

    def _embed(self, texts, task):
        if not texts or any(not isinstance(t, str) or not t.strip() for t in texts):
            raise ValueError("Los textos a incrustar deben ser cadenas no vacías.")
        self.verify_model()
        response = self._call(lambda: self.client.models.embed_content(
            model=self.settings.embedding_model,
            contents=texts,
            config=types.EmbedContentConfig(
                task_type=task, output_dimensionality=self.settings.embedding_dimensions,
            ),
        ))
        embeddings = response.embeddings or []
        if len(embeddings) != len(texts):
            raise ServiceError("google_invalid_vectors", "Google AI devolvió una cantidad inesperada de vectores.", 502)
        vectors = []
        for embedding in embeddings:
            values = embedding.values or []
            if len(values) != self.settings.embedding_dimensions or not all(math.isfinite(v) for v in values):
                raise ServiceError("google_invalid_vectors", "Google AI devolvió vectores con dimensión o valores inválidos.", 502)
            norm = math.sqrt(sum(v * v for v in values))
            if norm <= 0:
                raise ServiceError("google_invalid_vectors", "Google AI devolvió un vector nulo.", 502)
            vectors.append([v / norm for v in values])
        return vectors

    def documents(self, texts):
        return self._embed(texts, "RETRIEVAL_DOCUMENT")

    def question(self, text):
        return self._embed([text], "RETRIEVAL_QUERY")[0]
