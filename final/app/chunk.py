"""Fragmentación por palabras con solape y referencias a los párrafos originales."""

from dataclasses import dataclass
import hashlib
import json

from app.corpus import CorpusItem


@dataclass(frozen=True)
class ChunkConfig:
    words: int = 300
    overlap: int = 60
    max_gap_seconds: float = 3

    def __post_init__(self):
        if self.words <= 0 or not 0 <= self.overlap < self.words or self.max_gap_seconds < 0:
            raise ValueError("El tamaño debe ser positivo y el solape menor que el tamaño.")


def chunk_document(item: CorpusItem, config: ChunkConfig):
    doc = item.document
    if not doc.retrieval_eligible:
        return []
    # No unir texto a través de segmentos apartados o pausas largas.
    groups = []
    for block in doc.blocks:
        if not groups:
            groups.append([])
        if groups[-1]:
            previous = groups[-1][-1]
            if (block.segment_indices[0] != previous.segment_indices[-1] + 1
                    or block.start_seconds - previous.end_seconds > config.max_gap_seconds):
                groups.append([])
        groups[-1].append(block)
    chunks = []
    for group_index, group in enumerate(groups):
        tokens = [(word, block_index, word_index)
                  for block_index, block in enumerate(group)
                  for word_index, word in enumerate(block.text.split())]
        start = 0
        while start < len(tokens):
            end = min(start + config.words, len(tokens))
            window = tokens[start:end]
            spans = []
            for block_index in dict.fromkeys(t[1] for t in window):
                block = group[block_index]
                positions = [t[2] for t in window if t[1] == block_index]
                spans.append({
                    "paragraph_id": block.id,
                    "word_start": min(positions), "word_end": max(positions) + 1,
                    "start_seconds": block.start_seconds, "end_seconds": block.end_seconds,
                    "segment_indices": block.segment_indices,
                })
            text = " ".join(t[0] for t in window)
            first_time = min(s["start_seconds"] for s in spans)
            last_time = max(s["end_seconds"] for s in spans)
            identity = json.dumps({
                "version": 1, "document_sha256": item.sha256,
                "config": {"words": config.words, "overlap": config.overlap, "max_gap_seconds": config.max_gap_seconds},
                "group": group_index, "start": start, "end": end,
            }, sort_keys=True)
            chunk_id = hashlib.sha256(identity.encode()).hexdigest()
            chunks.append({
                "id": f"youtube:{doc.youtube_id}:chunk:{chunk_id}",
                "youtube_id": doc.youtube_id, "title": doc.title,
                "source": item.source, "source_sha256": item.sha256,
                "source_url": f"{doc.source_url}&t={int(first_time)}s",
                "text": text, "word_count": len(window),
                "start_seconds": first_time, "end_seconds": last_time,
                "timing_precision": "paragraph",
                "review_status": doc.review_status,
                "spans": spans,
            })
            if end == len(tokens):
                break
            start = end - config.overlap
    return chunks
