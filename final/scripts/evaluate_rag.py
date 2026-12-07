"""Evalúa recuperación, citas, abstención y latencia contra una API en ejecución."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import statistics
import time

import httpx


ROOT = Path(__file__).resolve().parents[1]
CITATION = re.compile(r"\[(\d+)\]")


def evaluate(api_url, dataset, timeout):
    rows = []
    with httpx.Client(base_url=api_url.rstrip("/"), timeout=timeout) as client:
        for case in dataset["questions"]:
            started = time.perf_counter()
            response = client.post("/query", json={"question": case["question"], "top_k": 3})
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            response.raise_for_status()
            body = response.json()
            sources = {item.get("youtube_id") for item in body["citations"]}
            expected_sources = set(case["expected_sources"])
            markers = {int(value) for value in CITATION.findall(body["answer"])}
            available = {item["citation_index"] for item in body["citations"]}
            rows.append({
                "id": case["id"], "category": case["category"],
                "latency_ms": latency_ms, "http_status": response.status_code,
                "abstained": body["abstained"],
                "abstention_correct": body["abstained"] == case["expected_abstained"],
                "source_hit_at_3": (not expected_sources) or bool(sources & expected_sources),
                "citations_valid": markers <= available and (
                    body["abstained"] or bool(markers)
                ),
                "retrieved_sources": sorted(source for source in sources if source),
            })
    count = len(rows)
    return {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "api_url": api_url, "questions": count,
        "metrics": {
            "source_hit_at_3": sum(row["source_hit_at_3"] for row in rows) / count,
            "valid_citations": sum(row["citations_valid"] for row in rows) / count,
            "correct_abstention": sum(row["abstention_correct"] for row in rows) / count,
            "latency_ms_median": statistics.median(row["latency_ms"] for row in rows),
            "latency_ms_mean": statistics.mean(row["latency_ms"] for row in rows),
        },
        "results": rows,
        "scope": "Métricas automáticas; no sustituyen la revisión técnica de instructores.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    parser.add_argument("--dataset", type=Path, default=ROOT / "data/evaluation/questions.json")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--timeout", type=float, default=120)
    args = parser.parse_args()
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    report = evaluate(args.api_url, dataset, args.timeout)
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
