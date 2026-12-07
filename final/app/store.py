"""Chroma persistente con embeddings explícitos y activación tras ingesta completa."""

import json
import os
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.errors import ServiceError


class VectorStore:
    def __init__(self, root):
        self.path = Path(root) / "chroma"
        try:
            self.client = chromadb.PersistentClient(
                path=str(self.path.resolve()), settings=ChromaSettings(anonymized_telemetry=False),
            )
            self.client.heartbeat()
        except Exception as exc:
            raise ServiceError("chroma_unavailable", "No se pudo abrir el índice local de ChromaDB.") from exc

    def collection(self, signature, metadata):
        name = "astro_" + signature[:32]
        collection = self.client.get_or_create_collection(
            name=name, metadata=metadata, embedding_function=None,
            configuration={"hnsw": {"space": "cosine"}},
        )
        if collection.metadata != metadata or collection.configuration["hnsw"]["space"] != "cosine":
            raise ServiceError("index_configuration_mismatch", "La colección existente tiene otra configuración.", 409)
        return collection

    def active(self):
        path = self.path / "active_index.json"
        if not path.exists():
            return None, None
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            collection = self.client.get_collection(record["collection"], embedding_function=None)
            if collection.count() != record["chunks"]:
                raise ValueError("Índice incompleto.")
            if any(collection.metadata.get(key) != record.get(key) for key in
                   ("signature", "embedding_fingerprint", "corpus_manifest_sha256", "corpus_kind")):
                raise ValueError("Firma inconsistente.")
            if collection.configuration["hnsw"]["space"] != "cosine":
                raise ValueError("La métrica del índice cambió.")
            return record, collection
        except Exception as exc:
            raise ServiceError("invalid_index", "El índice activo está incompleto o no coincide con su registro.", 409) from exc

    def activate(self, collection, record, expected_ids):
        existing = set(collection.get(include=[])["ids"])
        if existing != set(expected_ids):
            raise ServiceError("incomplete_ingest", "La ingesta está incompleta; se conserva el índice activo anterior.", 409)
        path = self.path / "active_index.json"
        temporary = self.path / "active_index.tmp"
        temporary.write_text(json.dumps({**record, "collection": collection.name}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, path)

    def status(self):
        record, _ = self.active()
        return {"state": "ready", **record} if record else {"state": "empty", "chunks": 0}

    @staticmethod
    def upsert(collection, chunks, vectors):
        if len(chunks) != len(vectors):
            raise ServiceError("invalid_vectors", "La cantidad de vectores no coincide con los fragmentos.", 502)
        collection.upsert(
            ids=[c["id"] for c in chunks],
            documents=[c["text"] for c in chunks],
            embeddings=vectors,
            metadatas=[{
                "source": c["source"], "source_sha256": c["source_sha256"],
                "youtube_id": c["youtube_id"], "title": c["title"],
                "source_url": c["source_url"], "start_seconds": c["start_seconds"],
                "end_seconds": c["end_seconds"], "word_count": c["word_count"],
                "timing_precision": c["timing_precision"], "review_status": c["review_status"],
                "spans_json": json.dumps(c["spans"], ensure_ascii=False),
            } for c in chunks],
        )

    @staticmethod
    def search(collection, vector, top_k, youtube_id=None):
        where = {"youtube_id": youtube_id} if youtube_id else None
        count = len(collection.get(where=where, include=[])["ids"]) if where else collection.count()
        if not count:
            return []
        result = collection.query(
            query_embeddings=[vector], n_results=min(top_k, count), where=where,
            include=["documents", "metadatas", "distances"],
        )
        citations = []
        for chunk_id, text, metadata, distance in zip(result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]):
            citations.append({
                "id": chunk_id, "text": text, **{k: v for k, v in metadata.items() if k != "spans_json"},
                "spans": json.loads(metadata["spans_json"]),
                "distance": distance, "score": max(-1.0, min(1.0, 1.0 - distance)),
            })
        return citations
