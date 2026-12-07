"""Importa el catálogo de Astro sin ejecutar JavaScript ni acceder a videos.

Usa solo la biblioteca estándar de Python. Los títulos describen el catálogo;
no se convierten en explicaciones técnicas ni en transcripciones.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.request import urlopen


SOURCE_COMMIT = "656f42367ababe1b35cb579bb8b613811ec8e041"
SOURCE_URL = (
    "https://raw.githubusercontent.com/losquenocuentan567/"
    f"losquenocuentan567.github.io/{SOURCE_COMMIT}/videos-data.js"
)
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "data" / "catalog"


def parse_catalog(raw):
    """Lee únicamente el objeto JSON asignado a window.VIDEO_LIBRARY."""
    text = raw.decode("utf-8-sig")
    assignment = re.match(
        r"\s*(?://[^\n]*\n\s*)*window\.VIDEO_LIBRARY\s*=\s*", text
    )
    if not assignment:
        raise ValueError("No se encontró la asignación JSON de VIDEO_LIBRARY.")
    data, end = json.JSONDecoder().raw_decode(text, assignment.end())
    if text[end:].strip() not in ("", ";"):
        raise ValueError("Hay contenido inesperado después del catálogo JSON.")
    if not isinstance(data, dict) or not isinstance(data.get("collections"), list):
        raise ValueError("El catálogo debe contener una lista de colecciones.")
    return data


def normalize(data):
    videos, pending = {}, []
    collections = []
    records = 0
    repeated_descriptions = 0
    records_with_id = 0
    for collection_index, collection in enumerate(data["collections"]):
        name = collection["name"]
        if not isinstance(name, str) or not isinstance(collection.get("videos"), list):
            raise ValueError("Cada colección debe tener nombre y lista de videos.")
        collections.append({"name": name, "records": len(collection["videos"])})
        for row_index, row in enumerate(collection["videos"]):
            records += 1
            title = row.get("title") or ""
            description = row.get("description") or ""
            if not isinstance(title, str) or not isinstance(description, str):
                raise ValueError("Título y descripción deben ser texto.")
            repeated_descriptions += int(title == description)
            record = {
                "collection": name,
                "collection_index": collection_index,
                "row_index": row_index,
                "title": title.strip(),
                "description": description.strip(),
            }
            youtube_id = row.get("youtubeId")
            if not youtube_id:
                pending.append({**record, "reason": "missing_youtube_id"})
                continue
            if not isinstance(youtube_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}", youtube_id):
                pending.append({**record, "reason": "invalid_youtube_id", "value": youtube_id})
                continue
            records_with_id += 1
            if youtube_id not in videos:
                videos[youtube_id] = {
                    "id": f"youtube:{youtube_id}",
                    "youtube_id": youtube_id,
                    "title": title.strip(),
                    "description": description.strip(),
                    "url": f"https://www.youtube.com/watch?v={youtube_id}",
                    "collections": [],
                    "records": [],
                    "material_type": "catalog_entry",
                    "access_status": "not_checked",
                    "transcript_status": "not_checked",
                    "review_status": "pending",
                    "redistribution_status": "not_verified",
                }
            video = videos[youtube_id]
            if name not in video["collections"]:
                video["collections"].append(name)
            video["records"].append(record)
    normalized = list(videos.values())
    duplicates = [
        {"youtube_id": v["youtube_id"], "records": v["records"]}
        for v in normalized if len(v["records"]) > 1
    ]
    summary = {
        "collections": collections,
        "total_collections": len(collections),
        "total_records": records,
        "records_with_valid_youtube_id": records_with_id,
        "unique_youtube_ids": len(videos),
        "duplicate_records": records_with_id - len(videos),
        "pending_records": len(pending),
        "descriptions_identical_to_title": repeated_descriptions,
        "access_checked": False,
        "transcriptions_obtained": 0,
    }
    return normalized, pending, duplicates, summary


def write_json(path, value):
    path.write_bytes((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="videos-data.js local; por defecto descarga la revisión fijada.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        if args.source:
            raw = args.source.read_bytes()
            source = {"kind": "local_file", "filename": args.source.name}
        else:
            with urlopen(SOURCE_URL, timeout=30) as response:
                raw = response.read()
            source = {"kind": "repository", "url": SOURCE_URL, "commit": SOURCE_COMMIT}
        videos, pending, duplicates, summary = normalize(parse_catalog(raw))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"No se pudo importar el catálogo: {exc}\n")
    manifest = {
        "schema_version": 1,
        "source": {**source, "sha256": hashlib.sha256(raw).hexdigest()},
        "summary": summary,
        "limitations": [
            "Los metadatos no demuestran qué se explica en cada clase.",
            "No se verificó acceso, subtítulos ni permiso de redistribución de los videos.",
            "El catálogo se mantiene separado del corpus de transcripciones.",
            "Baile y nivel se conservan en los nombres originales; todavía no se normalizan.",
        ],
    }
    args.output.mkdir(parents=True, exist_ok=True)
    for filename, value in [
        ("videos.json", videos), ("pending.json", pending),
        ("duplicates.json", duplicates), ("manifest.json", manifest),
    ]:
        write_json(args.output / filename, value)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Archivos guardados en: {args.output}")


if __name__ == "__main__":
    main()
