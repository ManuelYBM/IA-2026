"""Carga solo documentos del manifiesto, verificando procedencia y exclusiones."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError, model_validator


class CorpusError(Exception):
    def __init__(self, state, message):
        super().__init__(message)
        self.state = state


class Paragraph(BaseModel):
    id: str
    segment_indices: list[int] = Field(min_length=1)
    start_seconds: float = Field(ge=0, allow_inf_nan=False)
    end_seconds: float = Field(ge=0, allow_inf_nan=False)
    source_url: str
    text: str = Field(min_length=1)
    review_status: str

    @model_validator(mode="after")
    def validate_interval(self):
        if self.end_seconds < self.start_seconds:
            raise ValueError("Intervalo temporal invertido.")
        if self.segment_indices != sorted(set(self.segment_indices)) or self.segment_indices[0] < 0:
            raise ValueError("Índices de segmento inválidos.")
        if not self.text.strip():
            raise ValueError("Párrafo vacío.")
        return self


class Document(BaseModel):
    id: str
    youtube_id: str
    title: str
    source_url: str
    collections: list[str]
    language: str
    material_type: str
    review_status: str
    redistribution_status: str
    retrieval_eligible: bool
    blocks: list[Paragraph]

    @model_validator(mode="after")
    def validate_blocks(self):
        if self.retrieval_eligible != bool(self.blocks):
            raise ValueError("Estado de recuperación inconsistente.")
        indices = [i for b in self.blocks for i in b.segment_indices]
        if indices != sorted(set(indices)):
            raise ValueError("Segmentos repetidos o fuera de orden.")
        if len({b.id for b in self.blocks}) != len(self.blocks):
            raise ValueError("Párrafos repetidos.")
        return self


@dataclass(frozen=True)
class CorpusItem:
    document: Document
    source: str
    sha256: str


def load_corpus(project_root):
    """No lee Markdown, revisiones ni archivos ajenos al manifiesto."""
    root = Path(project_root).resolve()
    manifest_path = root / "data/pilot/corpus_manifest.json"
    if not manifest_path.is_file():
        raise CorpusError("not_prepared", "Falta preparar el corpus: ejecuta scripts/prepare_corpus.py.")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["schema_version"] != 1:
            raise ValueError("Versión de manifiesto no soportada.")
        items = []
        seen = set()
        corpus_dir = (root / "data/corpus").resolve()
        for entry in manifest["documents"]:
            path = (root / entry["json_path"]).resolve()
            if path.parent != corpus_dir or path.suffix != ".json":
                raise ValueError("El manifiesto apunta fuera de los documentos del corpus.")
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if digest != entry["json_sha256"]:
                raise ValueError("El corpus cambió después de generar el manifiesto.")
            doc = Document.model_validate_json(raw)
            if doc.youtube_id != entry["youtube_id"] or doc.retrieval_eligible != entry["retrieval_eligible"]:
                raise ValueError("El documento no coincide con el manifiesto.")
            if doc.youtube_id in seen:
                raise ValueError("Clases duplicadas en el manifiesto.")
            seen.add(doc.youtube_id)
            items.append(CorpusItem(doc, str(path.relative_to(root)), digest))
        return items
    except (OSError, ValueError, KeyError, TypeError, ValidationError) as exc:
        raise CorpusError("invalid", "El corpus está incompleto o no coincide con su manifiesto. Revisa y regenera scripts/prepare_corpus.py.") from exc
