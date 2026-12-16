"""Embedding chunking tests that never load model weights."""

from app.services.embeddings import CHUNK_TOKEN_LIMIT, _split_into_chunks


class WordTokenizer:
    """Tiny deterministic tokenizer for chunk boundary tests."""

    def encode(self, text: str, add_special_tokens: bool = False) -> list[str]:
        return text.split()

    def decode(self, tokens: list[str]) -> str:
        return " ".join(tokens)


def test_chunking_preserves_sentences_and_limits_token_count() -> None:
    chunks = _split_into_chunks("one two. three four. five six", WordTokenizer(), 3)
    assert chunks == ["one two.", "three four.", "five six"]


def test_long_segment_is_hard_split_only_when_needed() -> None:
    chunks = _split_into_chunks("a b c d e", WordTokenizer(), 2)
    assert chunks == ["a b", "c d", "e"]
    assert CHUNK_TOKEN_LIMIT == 240
