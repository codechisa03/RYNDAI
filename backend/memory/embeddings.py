"""Memory, preferences, and vector retrieval for RYNDAI."""

from __future__ import annotations

import hashlib
import numpy as np


def compute_local_embedding(text: str, dims: int = 64) -> list[float]:
    """Deterministic lightweight n-gram embedding for offline semantic similarity."""
    vec = np.zeros(dims, dtype=np.float32)
    normalized = text.lower().strip()
    if not normalized:
        return vec.tolist()
    for i in range(len(normalized)):
        gram = normalized[i : i + 3]
        idx = int(hashlib.blake2b(gram.encode("utf-8"), digest_size=4).hexdigest(), 16) % dims
        vec[idx] += 1.0
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return vec.tolist()


def cosine_similarity(a: list[float], b: list[float]) -> float:
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    return float(np.dot(va, vb) / denom) if denom > 0 else 0.0
