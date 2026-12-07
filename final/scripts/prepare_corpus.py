"""Prepara documentos legibles y bloques trazables sin reescribir subtítulos.

Conserva por separado segmentos dudosos, promoción y marcadores de música.
No llama a modelos ni cambia los archivos originales. El resultado es
provisional y mantiene pendiente el cotejo con audio.
"""

from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import unicodedata

from import_catalog import write_json


ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data/pilot"
CORPUS = ROOT / "data/corpus"
REVIEW = ROOT / "data/review"
MARKERS = re.compile(r"\[(?:música|music|aplausos|applause|risas|laughter)\]", re.IGNORECASE)
PROMOTION = re.compile(
    r"\b(?:patreon|suscrib\w*|suscri[bp]ci[oó]n\w*|redes sociales|"
    r"nuestro canal|nivel vip|dale like|s[ií]guenos)\b", re.IGNORECASE
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text_digest(path):
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def timestamp(seconds):
    milliseconds = round(seconds * 1000)
    minutes, rest = divmod(milliseconds, 60000)
    whole, decimal = divmod(rest, 1000)
    return f"{minutes:02}:{whole:02}.{decimal:03}"


def catalog_labels(record):
    def plain(text):
        return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))
    collections = plain(" ".join(record["collections"]))
    title = plain(record["catalog_title"])
    dances = [dance for dance in ("salsa", "bachata", "chachacha") if dance in collections + " " + title]
    levels = []
    level_source = None
    for text, origin in [(collections, "collection_name"), (title, "catalog_title")]:
        levels = [level for level in ("basico", "intermedio", "avanzado") if re.search(r"\b" + level + r"\b", text)]
        if not levels and re.search(r"\binter\.", text):
            levels = ["intermedio"]
        if levels:
            level_source = origin
            break
    return {"dances": dances, "levels": levels, "level_source": level_source,
            "basis": "Etiquetas derivadas de nombres del catálogo, sin validación oficial de nivel o contenido."}


def prepare_document(record, rows, rules):
    video_id = record["youtube_id"]
    holds = [r for r in rules["document_holds"] if r["video_id"] == video_id]
    flags = {r["segment_index"]: r for r in rules["segment_flags"] if r["video_id"] == video_id}
    by_index = {r["segment_index"]: r for r in rows}
    if len(by_index) != len(rows):
        raise ValueError(f"Índices repetidos en {video_id}.")
    for rule in holds + list(flags.values()):
        index = rule.get("anchor_segment", rule.get("segment_index"))
        if index not in by_index or by_index[index]["text"] != rule["expected_text"]:
            raise ValueError(f"La marca de revisión ya no coincide con la fuente: {video_id}, segmento {index}.")
    blocks, excluded, marker_changes = [], [], []
    current = []

    def flush():
        if not current:
            return
        indices = [r["segment_index"] for r, _ in current]
        start = min(r["start_seconds"] for r, _ in current)
        end = max(r["end_seconds"] for r, _ in current)
        blocks.append({
            "id": f"youtube:{video_id}:paragraph:{len(blocks):04}",
            "segment_indices": indices,
            "start_seconds": start,
            "end_seconds": end,
            "source_url": f"{record['url']}&t={int(start)}s",
            "text": " ".join(text for _, text in current),
            "review_status": "pending_audio_validation",
        })
        current.clear()

    for row in rows:
        reason = None
        category = None
        clean = " ".join(MARKERS.sub("", row["text"]).split())
        if holds:
            category, reason = "document_on_hold", holds[0]["reason"]
        elif row["segment_index"] in flags:
            category, reason = "uncertain_text", flags[row["segment_index"]]["reason"]
        elif not clean:
            category, reason = "nonverbal_or_empty", "Solo contiene marcadores no verbales o espacios."
        elif PROMOTION.search(row["text"]):
            category, reason = "promotion_candidate", "Coincidencia explícita con un patrón de promoción; clasificación provisional."
        if category:
            flush()  # No unir frases a través de segmentos retirados.
            excluded.append({**row, "category": category, "reason": reason})
            continue
        if MARKERS.search(row["text"]):
            marker_changes.append({"segment_index": row["segment_index"], "original_text": row["text"], "prepared_text": clean})
        words = sum(len(text.split()) for _, text in current) + len(clean.split())
        if current and (words > rules["max_paragraph_words"] or row["start_seconds"] - max(r["end_seconds"] for r, _ in current) > rules["paragraph_gap_seconds"]):
            flush()
        current.append((row, clean))
    flush()
    document = {
        "schema_version": 1,
        "id": f"youtube:{video_id}",
        "youtube_id": video_id,
        "title": record["catalog_title"],
        "youtube_title": record.get("youtube_title"),
        "source_url": record["url"],
        "collections": record["collections"],
        "catalog_labels": catalog_labels(record),
        "language": record["language_code"],
        "material_type": "automatic_transcript",
        "review_status": "pending_audio_validation",
        "redistribution_status": record["redistribution_status"],
        "retrieval_eligible": bool(blocks),
        "hold_reason": holds[0]["reason"] if holds else None,
        "input_jsonl": record["normalized_path"],
        "input_sha256": record["normalized_sha256"],
        "blocks": blocks,
    }
    review = {
        "youtube_id": video_id,
        "input_sha256": record["normalized_sha256"],
        "excluded_segments": excluded,
        "marker_changes": marker_changes,
        "limitations": "Clasificación textual provisional, sin escucha del audio. Promoción no detectada o errores adicionales pueden permanecer.",
    }
    return document, review


def prepare_catalog_document(choice, catalog_record):
    """Crea evidencia limitada y honesta cuando YouTube no entrega subtítulos."""
    video_id = choice["youtube_id"]
    title = catalog_record["title"]
    collections = catalog_record["collections"]
    collection_text = ", ".join(collections) or "sin colección declarada"
    text = (
        f"Clase del catálogo Astro titulada «{title}». "
        f"Aparece en las colecciones: {collection_text}. "
        f"Motivo de selección: {choice['reason']} "
        "No hay transcripción disponible para esta clase; este registro permite "
        "localizar el video por su tema declarado, pero no contiene ni respalda "
        "instrucciones técnicas de baile."
    )
    block = {
        "id": f"youtube:{video_id}:catalog-metadata",
        "segment_indices": [0],
        "start_seconds": 0,
        "end_seconds": 0,
        "source_url": catalog_record["url"],
        "text": text,
        "review_status": "catalog_metadata_only",
    }
    document = {
        "schema_version": 1,
        "id": f"youtube:{video_id}",
        "youtube_id": video_id,
        "title": title,
        "youtube_title": title,
        "source_url": catalog_record["url"],
        "collections": collections,
        "catalog_labels": catalog_labels({
            "collections": collections, "catalog_title": title,
        }),
        "language": "es",
        "material_type": "catalog_metadata",
        "review_status": "catalog_metadata_only",
        "redistribution_status": "catalog_metadata",
        "retrieval_eligible": True,
        "hold_reason": None,
        "blocks": [block],
    }
    review = {
        "youtube_id": video_id,
        "excluded_segments": [],
        "marker_changes": [],
        "limitations": (
            "Solo contiene metadatos del catálogo. No debe usarse para responder "
            "cómo ejecutar movimientos ni para atribuir explicaciones al instructor."
        ),
    }
    return document, review


def render_markdown(doc):
    parts = [f"# {doc['title']}", f"Video: {doc['source_url']}",
             f"Colecciones: {', '.join(doc['collections'])}",
             f"Título en YouTube: {doc['youtube_title'] or 'no registrado'}"]
    if doc["material_type"] == "catalog_metadata":
        parts.extend([
            "Fuente: metadatos del catálogo Astro; subtítulos no disponibles.",
            "Este documento permite localizar la clase, pero no respalda instrucciones técnicas.",
        ])
    else:
        parts.extend([
            "Fuente: subtítulos automáticos en español. Cotejo con audio pendiente.",
            "Los párrafos conservan el texto, salvo espacios y marcadores no verbales; no son instrucciones validadas por un instructor.",
        ])
    if doc["hold_reason"]:
        parts.append(f"Documento en revisión, fuera de recuperación: {doc['hold_reason']}")
    else:
        for index, block in enumerate(doc["blocks"], 1):
            interval = f"{timestamp(block['start_seconds'])}–{timestamp(block['end_seconds'])}"
            parts.extend([
                f"## Párrafo {index} · [{interval}]({block['source_url']})",
                block["text"],
            ])
    return "\n\n".join(parts) + "\n"


def main():
    rules_path = PILOT / "corpus_rules.json"
    rules = read_json(rules_path)
    if rules["max_paragraph_words"] <= 0 or rules["paragraph_gap_seconds"] < 0:
        raise ValueError("Parámetros de párrafo inválidos.")
    downloads = read_json(PILOT / "transcription_results.json")["results"]
    selections = read_json(PILOT / "selection.json")["videos"]
    catalog = {record["youtube_id"]: record for record in read_json(ROOT / "data/catalog/videos.json")}
    downloaded_ids = {
        record["youtube_id"] for record in downloads if record["status"] == "downloaded"
    }
    prepared = []
    # Validar y preparar todas las entradas antes de modificar las salidas.
    for record in downloads:
        if record["status"] != "downloaded":
            continue
        check_path = PILOT / "checks" / f"{record['youtube_id']}.json"
        record = {**record, "youtube_title": read_json(check_path).get("youtube_title") if check_path.is_file() else None}
        path = ROOT / record["normalized_path"]
        if digest(path) != record["normalized_sha256"]:
            raise ValueError(f"La fuente cambió: {path.name}. Revisa su procedencia antes de regenerar.")
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        document, review = prepare_document(record, rows, rules)
        prepared.append((document, review, len(rows)))
    for choice in selections:
        video_id = choice["youtube_id"]
        if video_id in downloaded_ids:
            continue
        if video_id not in catalog:
            raise ValueError(f"El video seleccionado no existe en el catálogo: {video_id}")
        document, review = prepare_catalog_document(choice, catalog[video_id])
        prepared.append((document, review, 1))
    CORPUS.mkdir(parents=True, exist_ok=True)
    REVIEW.mkdir(parents=True, exist_ok=True)
    documents = []
    counts = Counter()
    for doc, review, source_segments in prepared:
        video_id = doc["youtube_id"]
        json_path, md_path = CORPUS / f"{video_id}.json", CORPUS / f"{video_id}.md"
        write_json(json_path, doc)
        md_path.write_bytes(render_markdown(doc).encode("utf-8"))
        write_json(REVIEW / f"{video_id}.json", review)
        words = sum(len(b["text"].split()) for b in doc["blocks"])
        counts.update(r["category"] for r in review["excluded_segments"])
        documents.append({
            "youtube_id": video_id, "title": doc["title"],
            "json_path": json_path.relative_to(ROOT).as_posix(), "json_sha256": digest(json_path),
            "markdown_path": md_path.relative_to(ROOT).as_posix(), "markdown_sha256": digest(md_path),
            "retrieval_eligible": doc["retrieval_eligible"],
            "source_segments": source_segments,
            "retained_segments": sum(len(b["segment_indices"]) for b in doc["blocks"]),
            "excluded_segments": len(review["excluded_segments"]),
            "paragraphs": len(doc["blocks"]), "word_occurrences": words,
        })
    manifest = {
        "schema_version": 1,
        "rules_path": rules_path.relative_to(ROOT).as_posix(), "rules_sha256": text_digest(rules_path),
        "summary": {
            "documents_prepared": len(documents),
            "documents_with_retrievable_text": sum(d["retrieval_eligible"] for d in documents),
            "documents_on_hold": sum(not d["retrieval_eligible"] for d in documents),
            "documents_metadata_only": sum(
                doc["material_type"] == "catalog_metadata" for doc, _, _ in prepared
            ),
            "source_segments": sum(d["source_segments"] for d in documents),
            "retained_segments": sum(d["retained_segments"] for d in documents),
            "excluded_segments_by_category": dict(counts),
            "paragraphs": sum(d["paragraphs"] for d in documents),
            "word_occurrences": sum(d["word_occurrences"] for d in documents),
            "review_status": "pending_audio_validation",
        },
        "documents": documents,
        "limitations": [
            "No se corrigen frases ni conteos; no se infieren movimientos visuales.",
            "Los filtros de promoción son conservadores y pueden dejar fragmentos promocionales sin identificar.",
            "Los párrafos son unidades de lectura, no los chunks definitivos del índice RAG.",
            "La API deberá ingerir solo blocks de los JSON elegibles; no archivos de revisión ni metadatos como evidencia.",
        ],
    }
    write_json(PILOT / "corpus_manifest.json", manifest)
    print(json.dumps(manifest["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
