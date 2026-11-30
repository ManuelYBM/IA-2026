"""Chroma real; vectores y respuestas Google sintéticos, explícitos en cada prueba."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.chunk import ChunkConfig, chunk_document
from app.embed import GoogleEmbedder
from app.errors import ServiceError
from app.main import create_app
from app.settings import Settings
from app.store import VectorStore
from test_pilot_api import item, prepared_root  # Reutilizar el corpus sintético.


class SyntheticEmbedder:
    """Vector constante: prueba almacenamiento, nunca calidad de recuperación."""
    model_verified = False

    def __init__(self):
        self.document_calls = 0
        self.question_calls = 0
        self.fail_on_call = None

    def verify_model(self):
        pass

    def documents(self, texts):
        self.document_calls += 1
        if self.document_calls == self.fail_on_call:
            raise ServiceError("google_quota", "Fallo de cuota sintético.")
        return [[1.0] + [0.0] * 767 for _ in texts]

    def question(self, _):
        self.question_calls += 1
        return [1.0] + [0.0] * 767

    def close(self):
        pass


def sdk_double(monkeypatch, *, dimensions=3):
    calls = []

    def embed_content(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[3.0, 4.0, 0.0]) for _ in kwargs["contents"]])

    client = SimpleNamespace(models=SimpleNamespace(
        get=lambda **_: SimpleNamespace(supported_actions=["embedContent"]),
        embed_content=embed_content,
    ), close=lambda: None)
    monkeypatch.setattr("app.embed.genai.Client", lambda **_: client)
    embedder = GoogleEmbedder(Settings(google_api_key="synthetic-test-key", embedding_dimensions=dimensions))
    return embedder, calls, client


def test_google_adapter_uses_same_model_and_correct_document_query_tasks(monkeypatch):
    embedder, calls, _ = sdk_double(monkeypatch)
    vectors = embedder.documents(["texto uno", "texto dos"])
    question = embedder.question("pregunta")
    assert vectors == [[0.6, 0.8, 0.0], [0.6, 0.8, 0.0]] and question == vectors[0]
    assert {c["model"] for c in calls} == {"gemini-embedding-001"}
    assert [c["config"].task_type for c in calls] == ["RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"]
    assert embedder.model_verified is True  # Solo respuesta simulada en esta prueba.


def test_adapter_rejects_wrong_embedding_dimensions(monkeypatch):
    embedder, _, _ = sdk_double(monkeypatch, dimensions=768)
    with pytest.raises(ServiceError, match="dimensión"):
        embedder.documents(["texto"])


def test_adapter_sanitizes_network_error(monkeypatch):
    embedder, _, client = sdk_double(monkeypatch)

    def fail(**_):
        raise httpx.ConnectError("mensaje que contiene synthetic-test-key")

    client.models.get = fail
    with pytest.raises(ServiceError) as captured:
        embedder.documents(["texto"])
    assert captured.value.code == "google_network"
    assert "synthetic-test-key" not in str(captured.value)


def test_settings_load_only_project_env_and_hide_key_in_repr(tmp_path, monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    (tmp_path / ".env").write_text("GOOGLE_API_KEY=synthetic-test-key\nEMBEDDING_DIMENSIONS=768\n")
    settings = Settings.load(tmp_path)
    assert settings.google_api_key == "synthetic-test-key"
    assert "synthetic-test-key" not in repr(settings)
    monkeypatch.setenv("GOOGLE_API_KEY", "environment-test-key")
    assert Settings.load(tmp_path).google_api_key == "environment-test-key"


def test_missing_key_has_clear_error_and_empty_index_is_queryable(prepared_root, monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    client = TestClient(create_app(prepared_root))
    response = client.post("/ingest", json={"min_chunk_words": 1})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "missing_api_key"
    assert client.get("/models").status_code == 503
    response = client.post("/search", json={"question": "paso básico"})
    assert response.status_code == 200 and response.json()["state"] == "index_empty"


def test_chroma_real_upsert_query_and_subprocess_persistence(tmp_path):
    store = VectorStore(tmp_path)
    signature = "a" * 64
    metadata = {"signature": signature, "embedding_fingerprint": "synthetic-3d"}
    collection = store.collection(signature, metadata)
    chunks = chunk_document(item(), ChunkConfig(8, 3))
    store.upsert(collection, chunks, [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    store.activate(collection, {"signature": signature, "embedding_fingerprint": "synthetic-3d", "chunks": 2}, [c["id"] for c in chunks])
    hits = store.search(collection, [1.0, 0.0, 0.0], top_k=10)
    assert hits[0]["id"] == chunks[0]["id"] and hits[0]["score"] == pytest.approx(1.0)
    assert hits[0]["source_url"] == chunks[0]["source_url"]
    assert len(hits) == 2
    assert store.search(collection, [1.0, 0.0, 0.0], 3, youtube_id="zzzzzzzzzzz") == []
    command = (
        "import json,sys; from app.store import VectorStore; "
        "s=VectorStore(sys.argv[1]); r,c=s.active(); "
        "print(json.dumps({'chunks':r['chunks'],'hits':[h['id'] for h in s.search(c,[1.,0.,0.],1)]}))"
    )
    process = subprocess.run([sys.executable, "-c", command, str(tmp_path)], check=True, capture_output=True, text=True)
    persisted = json.loads(process.stdout)
    assert persisted == {"chunks": 2, "hits": [chunks[0]["id"]]}


def test_ingest_reuses_vectors_and_search_returns_original_metadata(prepared_root):
    embedder = SyntheticEmbedder()
    client = TestClient(create_app(prepared_root, embedder_factory=lambda _: embedder))
    first = client.post("/ingest", json={"min_chunk_words": 1})
    assert first.status_code == 200
    assert first.json()["chunks_embedded_now"] == 1
    assert first.json()["google_model_verified"] is False
    again = client.post("/ingest", json={"min_chunk_words": 1})
    assert again.json()["chunks_embedded_now"] == 0 and again.json()["chunks_reused"] == 1
    assert embedder.document_calls == 1
    result = client.post("/search", json={"question": "  paso básico  ", "top_k": 10})
    assert result.status_code == 200
    body = result.json()
    assert body["question"] == "paso básico" and body["generation_performed"] is False
    assert body["score_is_probability"] is False
    assert body["citations"][0]["youtube_id"] == "abcdefghijk"
    assert body["citations"][0]["timing_precision"] == "paragraph"
    assert client.post("/search", json={"question": "x", "youtube_id": "0123456789_"}).status_code == 409


def test_failed_ingest_preserves_old_index_and_resumes_missing_batches(prepared_root):
    path = prepared_root / "data/corpus/abcdefghijk.json"
    data = json.loads(path.read_text())
    for block in data["blocks"]:
        block["text"] = " ".join(f"palabra{n}" for n in range(20))
    path.write_text(json.dumps(data))
    manifest_path = prepared_root / "data/pilot/corpus_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["documents"][0]["json_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest))
    embedder = SyntheticEmbedder()
    client = TestClient(create_app(prepared_root, embedder_factory=lambda _: embedder))
    assert client.post("/ingest", json={"min_chunk_words": 1}).status_code == 200
    active_path = prepared_root / "chroma/active_index.json"
    previous = active_path.read_bytes()
    # Fragmentos de una palabra fuerzan varios lotes con la muestra pequeña.
    # Es configuración interna de prueba, no el mínimo de 50 palabras de la API.
    from app.corpus import load_corpus
    from app.retrieve import RetrievalService
    service = RetrievalService(prepared_root, Settings(), embedder)
    embedder.fail_on_call = 3  # Primera llamada previa, un lote nuevo, luego fallo.
    with pytest.raises(ServiceError, match="cuota"):
        service.ingest(load_corpus(prepared_root), ChunkConfig(1, 0), min_words=1)
    assert active_path.read_bytes() == previous
    resumed = service.ingest(load_corpus(prepared_root), ChunkConfig(1, 0), min_words=1)
    assert resumed["chunks_indexed"] == 40
    assert resumed["chunks_reused"] == 16 and resumed["chunks_embedded_now"] == 24


def test_config_change_and_stale_corpus_are_rejected(prepared_root, monkeypatch):
    embedder = SyntheticEmbedder()
    client = TestClient(create_app(prepared_root, embedder_factory=lambda _: embedder))
    client.post("/ingest", json={"min_chunk_words": 1}).raise_for_status()
    monkeypatch.setenv("EMBEDDING_DIMENSIONS", "1536")
    response = client.post("/search", json={"question": "paso"})
    assert response.status_code == 409 and response.json()["detail"]["code"] == "embedding_mismatch"
    monkeypatch.delenv("EMBEDDING_DIMENSIONS")
    path = prepared_root / "data/pilot/corpus_manifest.json"
    path.write_text(path.read_text() + "\n")
    response = client.post("/search", json={"question": "paso"})
    assert response.status_code == 409 and response.json()["detail"]["code"] == "stale_index"
    assert embedder.question_calls == 0


@pytest.mark.parametrize("payload", [{"question": "   "}, {"question": "x", "top_k": 0}, {"question": "x", "top_k": 11}])
def test_search_validation(prepared_root, payload):
    client = TestClient(create_app(prepared_root))
    assert client.post("/search", json=payload).status_code == 422
