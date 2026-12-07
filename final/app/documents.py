"""Carga segura de TXT, Markdown y PDF y fragmentación para ingesta local."""

from dataclasses import dataclass
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re

from pypdf import PdfReader

from app.chunk import ChunkConfig
from app.errors import ServiceError


ALLOWED_SUFFIXES = {".txt", ".md", ".pdf"}
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_TOTAL_BYTES = 30 * 1024 * 1024
MAX_DOCUMENTS = 20


@dataclass(frozen=True)
class SourceDocument:
    name: str
    text: str
    sha256: str


def safe_name(name):
    candidate = Path(name or "documento.txt").name
    candidate = re.sub(r"[^A-Za-z0-9._ -]+", "_", candidate).strip(" .")
    return candidate or "documento.txt"


def extract_document(name, raw):
    name = safe_name(name)
    suffix = Path(name).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise ServiceError(
            "unsupported_document",
            f"{name}: solo se aceptan archivos .txt, .md y .pdf.",
            422,
        )
    if not raw:
        raise ServiceError("empty_document", f"{name}: el archivo está vacío.", 422)
    if len(raw) > MAX_FILE_BYTES:
        raise ServiceError(
            "document_too_large", f"{name}: supera el límite de 10 MB.", 413,
        )
    try:
        if suffix == ".pdf":
            reader = PdfReader(BytesIO(raw))
            text = "\n\n".join((page.extract_text() or "").strip() for page in reader.pages)
        else:
            text = raw.decode("utf-8-sig")
    except Exception as exc:
        raise ServiceError(
            "invalid_document", f"{name}: no se pudo extraer texto legible.", 422,
        ) from exc
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text.split()) < 20:
        raise ServiceError(
            "insufficient_document_text",
            f"{name}: contiene menos de 20 palabras extraíbles.",
            422,
        )
    return SourceDocument(name, text, hashlib.sha256(raw).hexdigest())


def load_paths(root, paths):
    """Solo permite rutas dentro de data/imports para no leer archivos arbitrarios."""
    imports = (Path(root) / "data/imports").resolve()
    documents = []
    for supplied in paths:
        path = (Path(root) / supplied).resolve() if not Path(supplied).is_absolute() else Path(supplied).resolve()
        if path != imports and imports not in path.parents:
            raise ServiceError(
                "path_not_allowed",
                "Las rutas de ingesta deben estar dentro de final/data/imports/.",
                422,
            )
        if not path.is_file():
            raise ServiceError("document_not_found", f"No existe el archivo: {supplied}", 404)
        documents.append(extract_document(path.name, path.read_bytes()))
    return documents


def persist_uploads(root, named_bytes):
    if not named_bytes or len(named_bytes) > MAX_DOCUMENTS:
        raise ServiceError(
            "invalid_document_count",
            f"Carga entre 1 y {MAX_DOCUMENTS} documentos.",
            422,
        )
    if sum(len(raw) for _, raw in named_bytes) > MAX_TOTAL_BYTES:
        raise ServiceError("uploads_too_large", "La carga total supera 30 MB.", 413)
    documents = [extract_document(name, raw) for name, raw in named_bytes]
    upload_dir = Path(root) / "data/uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    for document, (_, raw) in zip(documents, named_bytes):
        target = upload_dir / f"{document.sha256[:16]}_{safe_name(document.name)}"
        if not target.exists():
            target.write_bytes(raw)
    return documents


def chunk_documents(documents, config: ChunkConfig):
    chunks = []
    for document in documents:
        words = document.text.split()
        start = 0
        while start < len(words):
            end = min(start + config.words, len(words))
            text = " ".join(words[start:end])
            identity = json.dumps({
                "version": 1,
                "source_sha256": document.sha256,
                "start": start,
                "end": end,
                "words": config.words,
                "overlap": config.overlap,
            }, sort_keys=True)
            digest = hashlib.sha256(identity.encode()).hexdigest()
            chunks.append({
                "id": f"upload:{document.sha256[:24]}:chunk:{digest}",
                "youtube_id": "",
                "title": Path(document.name).stem,
                "source": document.name,
                "source_sha256": document.sha256,
                "source_url": document.name,
                "text": text,
                "word_count": end - start,
                "start_seconds": 0.0,
                "end_seconds": 0.0,
                "timing_precision": "document",
                "review_status": "uploaded_by_user",
                "spans": [{
                    "paragraph_id": f"{document.sha256}:text",
                    "word_start": start,
                    "word_end": end,
                    "start_seconds": 0.0,
                    "end_seconds": 0.0,
                    "segment_indices": [],
                }],
            })
            if end == len(words):
                break
            start = end - config.overlap
    return chunks


def stage_upload_manifest(root, documents):
    manifest = {
        "schema_version": 1,
        "documents": [
            {"name": item.name, "sha256": item.sha256, "words": len(item.text.split())}
            for item in documents
        ],
    }
    raw = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    path = Path(root) / "data/uploads/pending_manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest(), path


def activate_upload_manifest(root, staged_path):
    active = Path(root) / "data/uploads/active_manifest.json"
    os.replace(staged_path, active)


def upload_manifest_hash(root):
    path = Path(root) / "data/uploads/active_manifest.json"
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
