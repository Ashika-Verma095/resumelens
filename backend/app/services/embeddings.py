"""Lazy CPU sentence embeddings with boundary-aware chunking."""

from __future__ import annotations

from functools import lru_cache
import re
from typing import Protocol, Any

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
# Keep input below MiniLM's 256-token limit, leaving room for special tokens.
CHUNK_TOKEN_LIMIT = 240


class Embedder(Protocol):
    """Small injectable interface used by scoring and tests."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one vector per input text."""


@lru_cache(maxsize=1)
def _load_model() -> Any:
    """Load the transformer on first real embedding request, on CPU."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME, device="cpu")


class SentenceTransformerEmbedder:
    """Embed text, averaging chunk vectors so long input is not truncated."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return CPU embeddings and merge chunks for each source text."""
        model = _load_model()
        grouped = [_split_into_chunks(text, model.tokenizer, CHUNK_TOKEN_LIMIT) for text in texts]
        flat = [chunk for chunks in grouped for chunk in chunks]
        if not flat:
            return [[] for _ in texts]
        vectors = model.encode(flat, normalize_embeddings=False, convert_to_numpy=True)
        results: list[list[float]] = []
        offset = 0
        for chunks in grouped:
            if not chunks:
                results.append([])
                continue
            selected = vectors[offset:offset + len(chunks)]
            offset += len(chunks)
            results.append([float(sum(row[index] for row in selected) / len(selected))
                            for index in range(len(selected[0]))])
        return results


def _split_into_chunks(text: str, tokenizer: Any, max_tokens: int) -> list[str]:
    """Split at paragraphs/sentences, hard-splitting only oversized segments."""
    if not text.strip():
        return []
    segments = [piece.strip() for piece in re.split(r"(?<=[.!?])\s+|\n\s*\n", text) if piece.strip()]
    chunks: list[str] = []
    current: list[str] = []
    current_size = 0
    for segment in segments:
        tokens = tokenizer.encode(segment, add_special_tokens=False)
        pieces = [segment]
        if len(tokens) > max_tokens:
            pieces = [tokenizer.decode(tokens[index:index + max_tokens])
                      for index in range(0, len(tokens), max_tokens)]
        for piece in pieces:
            size = len(tokenizer.encode(piece, add_special_tokens=False))
            if current and current_size + size > max_tokens:
                chunks.append(" ".join(current))
                current, current_size = [], 0
            current.append(piece)
            current_size += size
    if current:
        chunks.append(" ".join(current))
    return chunks
