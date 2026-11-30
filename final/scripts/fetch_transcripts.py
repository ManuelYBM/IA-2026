"""Obtiene subtítulos en español del piloto y conserva texto y tiempos originales.

No descarga audio ni video, no traduce, no usa proxies ni credenciales. Guarda
cada resultado para reanudar. Las transcripciones quedan pendientes de revisión.
"""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path

from requests import Session
from youtube_transcript_api import IpBlocked, RequestBlocked, YouTubeTranscriptApi

from import_catalog import write_json


ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data/pilot"
RAW = ROOT / "data/raw/transcripts"
NORMALIZED = ROOT / "data/transcripts"
CHECKS = PILOT / "transcript_checks"


class TimedSession(Session):
    def request(self, *args, **kwargs):
        kwargs.setdefault("timeout", 25)
        return super().request(*args, **kwargs)


def normalize_segments(snippets, video_id):
    """Conserva solapes y repeticiones ASR; valida sin inventar tiempos."""
    result = []
    previous_start = -1
    for index, snippet in enumerate(snippets):
        start, duration, text = snippet["start"], snippet["duration"], snippet["text"]
        if (not isinstance(text, str) or not isinstance(start, (int, float))
                or not isinstance(duration, (int, float))
                or not math.isfinite(start) or not math.isfinite(duration)
                or start < 0 or duration < 0 or start < previous_start):
            raise ValueError("Texto o tiempos de subtítulos inválidos.")
        result.append({
            "video_id": video_id,
            "segment_index": index,
            "start_seconds": start,
            "duration_seconds": duration,
            "end_seconds": start + duration,
            "text": text,
            "review_status": "pending",
        })
        previous_start = start
    if not result or not any(s["text"].strip() for s in result):
        raise ValueError("La transcripción está vacía.")
    return result


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def complete(record):
    if record["status"] != "downloaded":
        return False
    for field in ("raw", "normalized"):
        path = ROOT / record[field + "_path"]
        if not path.is_file() or sha256(path) != record[field + "_sha256"]:
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retry-failed", action="store_true")
    args = parser.parse_args()
    choices = json.loads((PILOT / "selection.json").read_text(encoding="utf-8"))["videos"]
    catalog = {v["youtube_id"]: v for v in json.loads((ROOT / "data/catalog/videos.json").read_text(encoding="utf-8"))}
    for directory in (RAW, NORMALIZED, CHECKS):
        directory.mkdir(parents=True, exist_ok=True)
    results = []
    with TimedSession() as session:
        api = YouTubeTranscriptApi(http_client=session)
        for choice in choices:
            video_id = choice["youtube_id"]
            path = CHECKS / f"{video_id}.json"
            if path.exists():
                saved = json.loads(path.read_text(encoding="utf-8"))
                if complete(saved) or (saved["status"] != "downloaded" and not args.retry_failed):
                    results.append(saved)
                    print(f"{video_id}: {saved['status']} (guardado)", flush=True)
                    continue
            record = {
                "youtube_id": video_id,
                "catalog_title": catalog[video_id]["title"],
                "collections": catalog[video_id]["collections"],
                "url": catalog[video_id]["url"],
                "attempted_at_utc": datetime.now(timezone.utc).isoformat(),
                "method": "youtube-transcript-api",
                "review_status": "pending",
                "redistribution_status": "not_verified",
            }
            blocked = False
            try:
                transcript = api.fetch(video_id, languages=["es"], preserve_formatting=True)
                original = transcript.to_raw_data()
                segments = normalize_segments(original, video_id)
                raw_path = RAW / f"{video_id}.json"
                normalized_path = NORMALIZED / f"{video_id}.jsonl"
                write_json(raw_path, {
                    "video_id": video_id,
                    "language": transcript.language,
                    "language_code": transcript.language_code,
                    "is_generated": transcript.is_generated,
                    "snippets": original,
                })
                normalized_path.write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in segments), encoding="utf-8")
                record.update({
                    "status": "downloaded",
                    "language_code": transcript.language_code,
                    "is_generated": transcript.is_generated,
                    "segments": len(segments),
                    "word_occurrences": sum(len(s["text"].split()) for s in segments),
                    "raw_path": str(raw_path.relative_to(ROOT)),
                    "raw_sha256": sha256(raw_path),
                    "normalized_path": str(normalized_path.relative_to(ROOT)),
                    "normalized_sha256": sha256(normalized_path),
                })
            except Exception as exc:
                # No guardar mensajes que pudieran contener URLs firmadas o cookies.
                record.update({"status": "failed", "error_type": type(exc).__name__})
                blocked = isinstance(exc, (IpBlocked, RequestBlocked))
            write_json(path, record)
            results.append(record)
            print(f"{video_id}: {record['status']}" + (f" ({record['error_type']})" if 'error_type' in record else f" ({record['segments']} segmentos)"), flush=True)
            if blocked:
                print("YouTube bloqueó las consultas; se conserva el avance y se detiene.", flush=True)
                break
    write_json(PILOT / "transcription_results.json", {
        "summary": {
            "selected": len(choices),
            "attempted_or_cached": len(results),
            "statuses": dict(Counter(r["status"] for r in results)),
            "segments": sum(r.get("segments", 0) for r in results),
            "word_occurrences": sum(r.get("word_occurrences", 0) for r in results),
            "reviewed_against_audio": 0,
        },
        "limitations": [
            "Texto automático pendiente de cotejo con audio; no validado por instructores.",
            "Se conservan solapes y repeticiones originales; el conteo de palabras incluye estas repeticiones.",
            "No se deducen movimientos visuales a partir de los subtítulos.",
        ],
        "results": results,
    })


if __name__ == "__main__":
    main()
