"""Generación anclada con Gemini y respaldo OpenAI; siempre valida sus citas."""

import json
import re

import httpx
import openai
from google import genai
from google.genai import errors, types
from openai import OpenAI
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.errors import ServiceError


ABSTENTION = "No tengo evidencia suficiente en el corpus de Astro para responder esa pregunta."
_CITATION = re.compile(r"\[(\d+)\]")


class GeneratedAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str = Field(min_length=1, max_length=5000)
    abstained: bool
    cited_indices: list[int] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_answer(self):
        if self.abstained and self.cited_indices:
            raise ValueError("Una abstención no debe citar evidencia.")
        if not self.abstained and not self.cited_indices:
            raise ValueError("Una respuesta necesita al menos una cita.")
        if len(self.cited_indices) != len(set(self.cited_indices)):
            raise ValueError("Las citas no deben repetirse.")
        return self


class GeneralAnswer(BaseModel):
    """Respuesta conversacional cuando el corpus no contiene la solución."""

    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=1, max_length=5000)


def _validated_payload(result, citations, model, provider):
    available = set(range(1, len(citations) + 1))
    cited = set(result.cited_indices)
    markers = {int(value) for value in _CITATION.findall(result.answer)}
    if not result.abstained and (not cited <= available or markers != cited):
        raise ServiceError(
            "invalid_generation",
            f"{provider} devolvió citas ausentes o que no corresponden a la evidencia.",
            502,
        )
    if result.abstained:
        return {
            "answer": ABSTENTION,
            "abstained": True,
            "cited_indices": [],
            "generation_model": model,
            "generation_provider": provider,
        }
    return {
        **result.model_dump(),
        "generation_model": model,
        "generation_provider": provider,
        "generation_mode": "grounded",
    }


class GoogleGenerator:
    """Adaptador pequeño y comprobable para la generación de respuestas."""

    def __init__(self, settings):
        if not settings.google_api_key:
            raise ServiceError(
                "missing_api_key",
                "Falta GOOGLE_API_KEY en final/.env. Configura la clave de Google AI Studio.",
            )
        self.settings = settings
        self.client = genai.Client(
            api_key=settings.google_api_key,
            http_options=types.HttpOptions(
                timeout=30000,
                retry_options=types.HttpRetryOptions(
                    attempts=4, initial_delay=0.5, max_delay=4, jitter=0.5,
                ),
            ),
        )
        self.model_verified = False

    def close(self):
        self.client.close()

    def _call(self, operation):
        try:
            return operation()
        except errors.APIError as exc:
            if exc.code == 429:
                raise ServiceError(
                    "google_quota",
                    "Google AI informó un límite de cuota; inténtalo más tarde.",
                ) from exc
            if exc.code in (401, 403):
                raise ServiceError(
                    "google_access",
                    "Google AI rechazó la clave o sus permisos.",
                ) from exc
            if exc.code == 404:
                raise ServiceError(
                    "google_generation_model_unavailable",
                    "El modelo generativo configurado no está disponible. Consulta /models.",
                ) from exc
            if exc.code in (500, 502, 503, 504):
                raise ServiceError(
                    "google_unavailable",
                    "El modelo de Google AI está temporalmente saturado o no disponible; inténtalo de nuevo.",
                    503,
                ) from exc
            raise ServiceError(
                "google_generation_error",
                "Google AI no pudo generar la respuesta.",
                502,
            ) from exc
        except (TimeoutError, OSError, httpx.HTTPError) as exc:
            raise ServiceError(
                "google_network", "No se pudo conectar con Google AI.", 502,
            ) from exc

    def verify_model(self):
        if self.model_verified:
            return
        model = self._call(
            lambda: self.client.models.get(model=self.settings.generation_model)
        )
        actions = model.supported_actions or []
        if "generateContent" not in actions:
            raise ServiceError(
                "google_model_not_generative",
                "El modelo configurado no anuncia soporte para generateContent.",
            )
        self.model_verified = True

    @staticmethod
    def _prompt(question, citations, profile):
        evidence = "\n\n".join(
            f"[{index}] Fuente: {item['title']}\n"
            f"URL: {item['source_url']}\n"
            f"Evidencia: {item['text']}"
            for index, item in enumerate(citations, 1)
        )
        preferences = ", ".join(
            f"{key}: {value}" for key, value in profile.items() if value
        ) or "sin preferencias adicionales"
        return f"""Pregunta del alumno: {question}
Perfil declarado: {preferences}

EVIDENCIA RECUPERADA
{evidence}

Responde en español y únicamente con afirmaciones sustentadas por la evidencia.
Cada consejo o afirmación técnica debe llevar una o más citas como [1] o [2].
No uses conocimiento externo, no inventes pasos visuales, minutos, prerrequisitos ni
recomendaciones oficiales. Distingue una inferencia prudente de una indicación
explícita del instructor. Si la evidencia no cubre la pregunta, abstente y usa
exactamente este mensaje: {ABSTENTION}
Devuelve cited_indices con los números realmente citados en answer.
"""

    def answer(self, question, citations, profile=None):
        self.verify_model()
        response = self._call(lambda: self.client.models.generate_content(
            model=self.settings.generation_model,
            contents=self._prompt(question, citations, profile or {}),
            config=types.GenerateContentConfig(
                temperature=0.1,
                max_output_tokens=900,
                response_mime_type="application/json",
                response_json_schema=GeneratedAnswer.model_json_schema(),
                system_instruction=(
                    "Eres Astro AI, un asistente RAG. La evidencia numerada es tu "
                    "única fuente. No completes huecos con memoria paramétrica."
                ),
            ),
        ))
        try:
            result = GeneratedAnswer.model_validate_json(response.text or "")
        except (ValidationError, ValueError, TypeError, json.JSONDecodeError) as exc:
            raise ServiceError(
                "invalid_generation",
                "Gemini devolvió una respuesta que no cumple el contrato de citas.",
                502,
            ) from exc

        return _validated_payload(
            result, citations, self.settings.generation_model, "google_ai",
        )

    def answer_general(self, question, profile=None):
        """Responde normalmente, sin atribuir la respuesta al corpus."""
        self.verify_model()
        preferences = ", ".join(
            f"{key}: {value}" for key, value in (profile or {}).items() if value
        ) or "sin preferencias adicionales"
        response = self._call(lambda: self.client.models.generate_content(
            model=self.settings.generation_model,
            contents=(
                f"Pregunta del usuario: {question}\n"
                f"Perfil opcional: {preferences}\n\n"
                "Responde de forma útil, clara y concisa en español. Esta respuesta "
                "es de conocimiento general: no inventes citas ni afirmes que procede "
                "del corpus de Astro."
            ),
            config=types.GenerateContentConfig(
                temperature=0.3,
                max_output_tokens=900,
                response_mime_type="application/json",
                response_json_schema=GeneralAnswer.model_json_schema(),
                system_instruction=(
                    "Eres Astro AI. Cuando el corpus no cubre la consulta, ayudas "
                    "con conocimiento general y reconoces la incertidumbre cuando aplique."
                ),
            ),
        ))
        try:
            result = GeneralAnswer.model_validate_json(response.text or "")
        except (ValidationError, ValueError, TypeError, json.JSONDecodeError) as exc:
            raise ServiceError(
                "invalid_generation",
                "Gemini devolvió una respuesta general no utilizable.",
                502,
            ) from exc
        return {
            "answer": result.answer,
            "abstained": False,
            "cited_indices": [],
            "generation_model": self.settings.generation_model,
            "generation_provider": "google_ai",
            "generation_mode": "general",
        }


class OpenAIGenerator:
    """Respaldo de generación mediante Responses API y Structured Outputs."""

    def __init__(self, settings):
        if not settings.openai_api_key:
            raise ServiceError(
                "missing_openai_api_key",
                "Falta OPENAI_API_KEY en final/.env.",
            )
        self.settings = settings
        self.client = OpenAI(
            api_key=settings.openai_api_key,
            timeout=30,
            max_retries=3,
        )

    def close(self):
        self.client.close()

    @staticmethod
    def _call(operation):
        try:
            return operation()
        except openai.RateLimitError as exc:
            raise ServiceError(
                "openai_quota",
                "OpenAI informó un límite de cuota o falta de crédito.",
                503,
            ) from exc
        except (openai.AuthenticationError, openai.PermissionDeniedError) as exc:
            raise ServiceError(
                "openai_access",
                "OpenAI rechazó la clave o sus permisos.",
                503,
            ) from exc
        except openai.NotFoundError as exc:
            raise ServiceError(
                "openai_model_unavailable",
                "El modelo de OpenAI configurado no está disponible para esta cuenta.",
                503,
            ) from exc
        except (openai.APIConnectionError, openai.APITimeoutError) as exc:
            raise ServiceError(
                "openai_network", "No se pudo conectar con OpenAI.", 502,
            ) from exc
        except openai.APIStatusError as exc:
            status = getattr(exc, "status_code", 502)
            if status in (500, 502, 503, 504):
                raise ServiceError(
                    "openai_unavailable",
                    "OpenAI está temporalmente saturado o no disponible.",
                    503,
                ) from exc
            raise ServiceError(
                "openai_generation_error", "OpenAI no pudo generar la respuesta.", 502,
            ) from exc

    def answer(self, question, citations, profile=None):
        response = self._call(lambda: self.client.responses.parse(
            model=self.settings.openai_generation_model,
            input=[
                {
                    "role": "developer",
                    "content": (
                        "Eres Astro AI, un asistente RAG. La evidencia numerada "
                        "es tu única fuente. No completes huecos con memoria paramétrica."
                    ),
                },
                {
                    "role": "user",
                    "content": GoogleGenerator._prompt(
                        question, citations, profile or {},
                    ),
                },
            ],
            text_format=GeneratedAnswer,
            reasoning={"effort": "low"},
            store=False,
        ))
        result = response.output_parsed
        if not isinstance(result, GeneratedAnswer):
            raise ServiceError(
                "invalid_generation",
                "OpenAI no devolvió una respuesta estructurada utilizable.",
                502,
            )
        return _validated_payload(
            result, citations, self.settings.openai_generation_model, "openai",
        )

    def answer_general(self, question, profile=None):
        preferences = ", ".join(
            f"{key}: {value}" for key, value in (profile or {}).items() if value
        ) or "sin preferencias adicionales"
        response = self._call(lambda: self.client.responses.parse(
            model=self.settings.openai_generation_model,
            input=[
                {
                    "role": "developer",
                    "content": (
                        "Eres Astro AI. Responde en español con conocimiento general; "
                        "no inventes citas ni atribuyas la respuesta al corpus."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Pregunta: {question}\nPerfil opcional: {preferences}",
                },
            ],
            text_format=GeneralAnswer,
            reasoning={"effort": "low"},
            store=False,
        ))
        result = response.output_parsed
        if not isinstance(result, GeneralAnswer):
            raise ServiceError(
                "invalid_generation",
                "OpenAI no devolvió una respuesta general utilizable.",
                502,
            )
        return {
            "answer": result.answer,
            "abstained": False,
            "cited_indices": [],
            "generation_model": self.settings.openai_generation_model,
            "generation_provider": "openai",
            "generation_mode": "general",
        }


class GenerationRouter:
    """Selecciona proveedor y usa OpenAI solo como respaldo explícito."""

    def __init__(self, settings):
        self.settings = settings

    def close(self):
        pass

    def _run(self, method, question, citations=None, profile=None):
        provider = self.settings.generation_provider
        if provider == "openai":
            choices = [OpenAIGenerator]
        elif provider == "google":
            choices = [GoogleGenerator]
        else:
            choices = [GoogleGenerator]
            if self.settings.openai_api_key:
                choices.append(OpenAIGenerator)

        last_error = None
        for index, generator_type in enumerate(choices):
            generator = generator_type(self.settings)
            try:
                if method == "answer_general":
                    return generator.answer_general(question, profile)
                return generator.answer(question, citations, profile)
            except ServiceError as exc:
                last_error = exc
                can_fallback = (
                    provider == "auto"
                    and index + 1 < len(choices)
                    and exc.code in {"google_unavailable", "google_network"}
                )
                if not can_fallback:
                    raise
            finally:
                generator.close()
        raise last_error

    def answer(self, question, citations, profile=None):
        return self._run("answer", question, citations, profile)

    def answer_general(self, question, profile=None):
        return self._run("answer_general", question, profile=profile)


def threshold_abstention(settings, citations):
    """Regla previa a Gemini: evita generar si ningún resultado supera el umbral."""
    if not citations or citations[0]["score"] < settings.min_relevance_score:
        return {
            "answer": ABSTENTION,
            "abstained": True,
            "cited_indices": [],
            "generation_model": None,
            "generation_provider": None,
            "reason": "insufficient_retrieval_score",
        }
    return None
