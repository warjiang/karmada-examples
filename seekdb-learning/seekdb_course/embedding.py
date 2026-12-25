"""Offline text helpers for chapters 07, 08 and 13.

DeterministicEmbedder is a *stand-in* embedding model: it hashes token counts
into a fixed-size vector so the whole pipeline can run without network, API keys
or model downloads. It is NOT a semantic model and must not be used to judge
retrieval quality. Swap in a real embedding provider behind the same
``embed(text) -> list[float]`` interface when you have one.
"""

from __future__ import annotations

import hashlib
import math
import re

TOKEN_RE = re.compile(r"[a-z0-9_]+|[\u4e00-\u9fff]")


def tokenize(text: str) -> list[str]:
    """Lower-case ASCII words/numbers plus single CJK characters."""
    return TOKEN_RE.findall(text.lower())


class DeterministicEmbedder:
    """Hash-based bag-of-tokens embedder used only to exercise the pipeline."""

    def __init__(self, dim: int = 16):
        if dim <= 0:
            raise ValueError("dim must be positive")
        self.dim = dim

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        for token in tokenize(text):
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[bucket] += sign
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [round(value / norm, 6) for value in vector]


def chunk_text(text: str, size: int = 120, overlap: int = 30) -> list[str]:
    """Split text into character windows with optional overlap."""
    if size <= 0:
        raise ValueError("size must be positive")
    if overlap < 0 or overlap >= size:
        raise ValueError("overlap must be in [0, size)")
    text = text.strip()
    if not text:
        return []
    chunks = []
    step = size - overlap
    for start in range(0, len(text), step):
        chunk = text[start : start + size].strip()
        if chunk:
            chunks.append(chunk)
        if start + size >= len(text):
            break
    return chunks
