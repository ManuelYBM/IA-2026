"""Pruebas con corpus sintético: no simulan integración con Gemini ni Chroma."""

import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.chunk import ChunkConfig, chunk_document
from app.corpus import CorpusItem, Document
from app.main import create_app


def document(video_id="abcdefghijk", eligible=True):
    return {
        "id": f"youtube:{video_id}", "youtube_id": video_id,
        "title": "Clase de prueba", "source_url": f"https://www.youtube.com/watch?v={video_id}",
        "collections": ["Colección de prueba"], "language": "es",
        "material_type": "automatic_transcript", "review_status": "pending_audio_validation",
        "redistribution_status": "not_verified", "retrieval_eligible": eligible,
        "blocks": [{
            "id": f"{video_id}:p{index}", "segment_indices": [index],
            "start_seconds": start, "end_seconds": end,
            "source_url": f"https://www.youtube.com/watch?v={video_id}&t={start}s",
            "text": " ".join(f"{prefix}{n}" for n in range(6)),
            "review_status": "pending_audio_validation",
        } for index, (prefix, start, end) in enumerate([("a", 0, 10), ("b", 8, 20)])] if eligible else [],
    }


def item(data=None):
    return CorpusItem(Document.model_validate(data or document()), "data/corpus/test.json", "example-hash")


@pytest.fixture
def prepared_root(tmp_path):
    corpus_dir = tmp_path / "data/corpus"
    corpus_dir.mkdir(parents=True)
    entries = []
    for data in [document(), document("0123456789_", eligible=False)]:
        path = corpus_dir / f"{data['youtube_id']}.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        entries.append({
            "youtube_id": data["youtube_id"], "retrieval_eligible": data["retrieval_eligible"],
            "json_path": str(path.relative_to(tmp_path)),
            "json_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        })
    pilot = tmp_path / "data/pilot"
    pilot.mkdir()
    (pilot / "corpus_manifest.json").write_text(json.dumps({"schema_version": 1, "documents": entries}), encoding="utf-8")
    return tmp_path


def test_overlap_covers_all_words_and_preserves_source_intervals():
    chunks = chunk_document(item(), ChunkConfig(words=8, overlap=3))
    assert len(chunks) == 2
    assert chunks[0]["text"] == "a0 a1 a2 a3 a4 a5 b0 b1"
    assert chunks[1]["text"] == "a5 b0 b1 b2 b3 b4 b5"
    assert chunks[0]["text"].split()[-3:] == chunks[1]["text"].split()[:3]
    assert {w for c in chunks for w in c["text"].split()} == {f"{p}{n}" for p in "ab" for n in range(6)}
    # El intervalo es el de los párrafos tocados, no un tiempo inventado por palabra.
    assert all((c["start_seconds"], c["end_seconds"]) == (0, 20) for c in chunks)
    assert chunks[1]["spans"][0]["word_start"] == 5
    assert all(c["timing_precision"] == "paragraph" for c in chunks)


@pytest.mark.parametrize("kind", ["excluded_segment", "long_pause"])
def test_no_overlap_or_join_across_removed_segments_or_long_pauses(kind):
    data = document()
    if kind == "excluded_segment":
        data["blocks"][1]["segment_indices"] = [2]
    else:
        data["blocks"][1].update(start_seconds=14, end_seconds=20)
    chunks = chunk_document(item(data), ChunkConfig(words=8, overlap=3))
    assert [c["text"] for c in chunks] == [b["text"] for b in data["blocks"]]
    assert all(len(c["spans"]) == 1 for c in chunks)


def test_ids_are_stable_and_change_with_source_or_configuration():
    original = item()
    chunks = chunk_document(original, ChunkConfig(8, 3))
    assert chunks == chunk_document(original, ChunkConfig(8, 3))
    assert chunks[0]["id"] != chunk_document(original, ChunkConfig(9, 3))[0]["id"]
    changed = CorpusItem(original.document, original.source, "updated-source-hash")
    assert chunks[0]["id"] != chunk_document(changed, ChunkConfig(8, 3))[0]["id"]


def test_health_corpus_preview_and_openapi(prepared_root):
    client = TestClient(create_app(prepared_root))
    health = client.get("/health").json()
    assert health["corpus"] == {"state": "ready", "documents": 2, "eligible_documents": 1}
    assert health["embeddings_connected"] is False
    docs = client.get("/corpus").json()["documents"]
    assert len(docs) == 2
    preview = client.post("/chunks/preview", json={}).json()
    assert preview["documents_used"] == 1 and preview["total_chunks"] == 1
    assert preview["chunks"][0]["youtube_id"] == "abcdefghijk"
    assert client.get("/docs").status_code == 200
    assert set(client.get("/openapi.json").json()["paths"]) == {
        "/health", "/corpus", "/chunks/preview", "/models", "/index", "/ingest", "/search", "/query",
    }


def test_explicit_request_for_held_or_missing_class(prepared_root):
    client = TestClient(create_app(prepared_root))
    assert client.post("/chunks/preview", json={"youtube_id": "0123456789_"}).status_code == 409
    assert client.post("/chunks/preview", json={"youtube_id": "zzzzzzzzzzz"}).status_code == 404


@pytest.mark.parametrize("payload", [
    {"chunk_words": 50, "overlap_words": 50},
    {"chunk_words": 0}, {"overlap_words": -1}, {"limit": 101},
    {"offset": -1}, {"chunk_words": True}, {"unexpected": "field"},
])
def test_invalid_chunk_configuration_is_rejected(prepared_root, payload):
    client = TestClient(create_app(prepared_root))
    assert client.post("/chunks/preview", json=payload).status_code == 422


def test_missing_corpus_keeps_api_alive_and_explains_preparation(tmp_path):
    client = TestClient(create_app(tmp_path))
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["corpus"]["state"] == "not_prepared"
    assert client.post("/chunks/preview", json={}).status_code == 409


def test_changed_document_is_not_silently_ingested(prepared_root):
    path = prepared_root / "data/corpus/abcdefghijk.json"
    data = json.loads(path.read_text())
    data["blocks"][0]["text"] = "contenido cambiado"
    path.write_text(json.dumps(data))
    client = TestClient(create_app(prepared_root))
    assert client.get("/health").json()["corpus"]["state"] == "invalid"
    assert client.post("/chunks/preview", json={}).status_code == 409


def test_manifest_cannot_point_at_review_files(prepared_root):
    path = prepared_root / "data/pilot/corpus_manifest.json"
    data = json.loads(path.read_text())
    data["documents"][0]["json_path"] = "data/review/abcdefghijk.json"
    path.write_text(json.dumps(data))
    client = TestClient(create_app(prepared_root))
    assert client.post("/chunks/preview", json={}).status_code == 409


def test_catalog_only_video_is_searchable_but_explicitly_not_technical(monkeypatch):
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    from prepare_corpus import prepare_catalog_document

    doc, review = prepare_catalog_document(
        {"youtube_id": "abcdefghijk", "reason": "Fundamentos de bachata: cajita."},
        {
            "youtube_id": "abcdefghijk",
            "title": "Fundamentos de Bachata: Cajita",
            "url": "https://www.youtube.com/watch?v=abcdefghijk",
            "collections": ["Bachata en Parejas Básico"],
        },
    )
    validated = Document.model_validate(doc)
    assert validated.material_type == "catalog_metadata"
    assert validated.review_status == "catalog_metadata_only"
    assert validated.retrieval_eligible is True
    text = validated.blocks[0].text
    assert "No hay transcripción disponible" in text
    assert "no contiene ni respalda instrucciones técnicas" in text
    assert "Solo contiene metadatos" in review["limitations"]
