"""Ingesta reanudable y recuperación persistente de evidencia."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from app.chunk import chunk_document
from app.errors import ServiceError
from app.store import VectorStore


def manifest_hash(root):
    return hashlib.sha256((Path(root) / "data/pilot/corpus_manifest.json").read_bytes()).hexdigest()


class RetrievalService:
    def __init__(self, root, settings, embedder):
        self.root = root
        self.settings = settings
        self.embedder = embedder
        self.store = VectorStore(root)

    def ingest(self, items, config, min_words=20):
        all_chunks = [c for item in items for c in chunk_document(item, config)]
        return self.ingest_chunks(
            all_chunks,
            corpus_hash=manifest_hash(self.root),
            corpus_kind="prepared_astro",
            config=config,
            min_words=min_words,
        )

    def ingest_chunks(self, all_chunks, corpus_hash, corpus_kind, config, min_words=20):
        chunks = [c for c in all_chunks if c["word_count"] >= min_words]
        if not chunks:
            raise ServiceError("empty_corpus", "No hay fragmentos que cumplan el mínimo de palabras.", 409)
        signature_data = {
            "corpus_manifest_sha256": corpus_hash,
            "corpus_kind": corpus_kind,
            "embedding_spec": self.settings.embedding_spec,
            "chunk_ids": [c["id"] for c in chunks], "min_words": min_words,
        }
        signature = hashlib.sha256(json.dumps(signature_data, sort_keys=True).encode()).hexdigest()
        metadata = {
            "signature": signature, "embedding_fingerprint": self.settings.embedding_fingerprint,
            "corpus_manifest_sha256": corpus_hash,
            "corpus_kind": corpus_kind,
        }
        collection = self.store.collection(signature, metadata)
        existing = set(collection.get(include=[])["ids"])
        missing = [c for c in chunks if c["id"] not in existing]
        # La verificación de modelo debe ocurrir incluso si se reutilizan vectores.
        self.embedder.verify_model()
        for start in range(0, len(missing), 16):
            batch = missing[start:start + 16]
            vectors = self.embedder.documents([c["text"] for c in batch])
            self.store.upsert(collection, batch, vectors)
        record = {
            "signature": signature, "corpus_manifest_sha256": corpus_hash,
            "corpus_kind": corpus_kind,
            "embedding_fingerprint": self.settings.embedding_fingerprint,
            "embedding_spec": self.settings.embedding_spec,
            "google_model_verified": self.embedder.model_verified,
            "chunks": len(chunks), "documents": len({c["youtube_id"] for c in chunks}),
            "chunk_words": config.words, "overlap_words": config.overlap,
            "min_chunk_words": min_words,
            "activated_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        self.store.activate(collection, record, [c["id"] for c in chunks])
        return {
            "documents_indexed": record["documents"], "chunks_indexed": len(chunks),
            "chunks_embedded_now": len(missing), "chunks_reused": len(chunks) - len(missing),
            "short_chunks_skipped": len(all_chunks) - len(chunks),
            "embedding_spec": self.settings.embedding_spec,
            "google_model_verified": self.embedder.model_verified,
        }

    def search(self, question, top_k=3, youtube_id=None, current_corpus_hash=None):
        record, collection = self.store.active()
        if record is None:
            return {"citations": [], "state": "index_empty", "message": "Primero ingesta el corpus con POST /ingest."}
        if record["embedding_fingerprint"] != self.settings.embedding_fingerprint:
            raise ServiceError("embedding_mismatch", "El modelo o dimensión cambió. Ingesta de nuevo antes de consultar.", 409)
        actual_hash = current_corpus_hash if current_corpus_hash is not None else manifest_hash(self.root)
        if record["corpus_manifest_sha256"] != actual_hash:
            raise ServiceError("stale_index", "El corpus cambió. Ingesta su nueva versión antes de consultar.", 409)
        vector = self.embedder.question(question)
        citations = self.store.search(collection, vector, top_k, youtube_id)
        return {
            "citations": citations, "state": "retrieved", "question": question,
            "score_metric": "cosine_similarity", "score_is_probability": False,
            "generation_performed": False,
        }
