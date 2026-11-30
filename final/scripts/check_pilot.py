"""Comprueba acceso y pistas de subtítulos del piloto usando páginas de YouTube.

No descarga videos ni transcripciones. No utiliza cuentas, cookies de sesión,
Patreon ni mecanismos para superar restricciones. Guarda resultados por video
para reanudar; --refresh repite las consultas.
"""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from import_catalog import write_json


ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data" / "pilot"


def player_response(html):
    assignment = re.search(r"(?:var\s+)?ytInitialPlayerResponse\s*=\s*", html)
    if not assignment:
        raise ValueError("La página no expone ytInitialPlayerResponse; acceso y subtítulos sin verificar.")
    value, _ = json.JSONDecoder().raw_decode(html, assignment.end())
    return value


def extract_status(player):
    playability = player.get("playabilityStatus", {})
    details = player.get("videoDetails", {})
    microformat = player.get("microformat", {}).get("playerMicroformatRenderer", {})
    status = playability.get("status", "UNKNOWN")
    reason = playability.get("reason", "")
    if status == "OK":
        access = "available"
    elif details.get("isPrivate") or any(word in reason.casefold() for word in ["private", "privado"]):
        access = "private"
    else:
        access = "restricted_or_unavailable"
    unlisted = microformat.get("isUnlisted")
    visibility = "unknown"
    if access == "private":
        visibility = "private"
    elif access == "available" and isinstance(unlisted, bool):
        visibility = "unlisted" if unlisted else "public"
    tracks = player.get("captions", {}).get("playerCaptionsTracklistRenderer", {}).get("captionTracks", [])
    captions = []
    for track in tracks:
        name = track.get("name", {})
        label = name.get("simpleText") or "".join(run.get("text", "") for run in name.get("runs", []))
        captions.append({
            "language": track.get("languageCode"),
            "name": label,
            "kind": "automatic" if track.get("kind") == "asr" else "provided",
        })
    return {
        "access_status": access,
        "visibility": visibility,
        "player_status": status,
        "reason": reason,
        "youtube_title": details.get("title"),
        "duration_seconds": int(details["lengthSeconds"]) if details.get("lengthSeconds") else None,
        "caption_status": (
            "tracks_reported" if captions else
            "no_tracks_reported" if access == "available" else "not_verified"
        ),
        "caption_tracks": captions,
        "transcript_downloaded": False,
    }


def check(video, choice):
    url = video["url"] + "&hl=es"
    result = {
        "youtube_id": video["youtube_id"],
        "catalog_title": video["title"],
        "collections": video["collections"],
        "selection_reason": choice["reason"],
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "method": "youtube_watch_page_player_response",
        "url": url,
    }
    request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "es"})
    try:
        with urlopen(request, timeout=25) as response:
            html = response.read().decode("utf-8")
        player = player_response(html)
        if player.get("videoDetails", {}).get("videoId") not in (None, video["youtube_id"]):
            raise ValueError("La respuesta pertenece a otro video.")
        result.update(extract_status(player))
        result["title_differs_from_catalog"] = (
            result["youtube_title"].casefold().strip() != video["title"].casefold().strip()
            if result["youtube_title"] else None
        )
    except (OSError, URLError, ValueError) as exc:
        result.update({
            "access_status": "not_verified",
            "visibility": "unknown",
            "caption_status": "not_verified",
            "caption_tracks": [],
            "transcript_downloaded": False,
            "error": str(exc),
        })
        if isinstance(exc, HTTPError):
            result["http_status"] = exc.code
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Repetir consultas ya guardadas.")
    args = parser.parse_args()
    selection = json.loads((PILOT / "selection.json").read_text(encoding="utf-8"))
    catalog = json.loads((ROOT / "data/catalog/videos.json").read_text(encoding="utf-8"))
    by_id = {v["youtube_id"]: v for v in catalog}
    choices = selection["videos"]
    ids = [v["youtube_id"] for v in choices]
    if len(ids) != len(set(ids)) or any(i not in by_id for i in ids):
        parser.error("La selección debe contener IDs únicos presentes en el catálogo.")
    checks_dir = PILOT / "checks"
    checks_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for choice in choices:
        video_id = choice["youtube_id"]
        path = checks_dir / f"{video_id}.json"
        cached = path.exists() and not args.refresh
        result = json.loads(path.read_text(encoding="utf-8")) if cached else check(by_id[video_id], choice)
        if not cached:
            write_json(path, result)
        results.append(result)
        print(f"{video_id}: {result['access_status']}, {result['caption_status']}" + (" (guardado)" if cached else ""), flush=True)
        if result.get("http_status") in (403, 429):
            print("YouTube restringió las consultas; se detiene la comprobación.", flush=True)
            break
    summary = {
        "selected": len(choices),
        "checked_or_cached": len(results),
        "access_statuses": dict(Counter(r["access_status"] for r in results)),
        "visibility": dict(Counter(r["visibility"] for r in results)),
        "caption_statuses": dict(Counter(r["caption_status"] for r in results)),
        "with_automatic_spanish": sum(
            any(t["language"] == "es" and t["kind"] == "automatic" for t in r["caption_tracks"])
            for r in results
        ),
        "transcripts_downloaded": 0,
    }
    write_json(PILOT / "results.json", {
        "summary": summary,
        "limitations": [
            "Resultado observado desde esta conexión y sin iniciar sesión; puede cambiar.",
            "Las pistas reportadas todavía no se han descargado ni revisado.",
            "No se clasifica como sin subtítulos un video cuyo acceso no se pudo verificar.",
            "no_tracks_reported significa que la página no expuso pistas, no una ausencia definitiva.",
            "No se verificó permiso para redistribuir las transcripciones.",
        ],
        "results": results,
    })
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
