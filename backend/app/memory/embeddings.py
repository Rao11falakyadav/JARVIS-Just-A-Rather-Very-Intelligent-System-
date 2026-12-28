"""Pluggable lightweight embedding providers respecting 8 GB RAM constraints."""

from __future__ import annotations

import hashlib
import math
import re
from abc import ABC, abstractmethod
from collections import Counter

import numpy as np

from app.core.config import get_settings

TOKEN_RE = re.compile(r"[a-zA-Z0-9_]{2,}")
STOP_WORDS = {
    "the", "and", "for", "that", "this", "with", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "can", "will", "you", "your", "our",
    "into", "about", "what", "when", "where", "which", "who", "how", "all",
    "its", "also", "been", "more", "than", "then", "they", "them",
}


class EmbeddingProvider(ABC):
    name: str
    dim: int

    @abstractmethod
    def embed(self, texts: list[str]) -> np.ndarray:
        """Return float32 array of shape (len(texts), dim), L2-normalized."""


class HashingTfidfEmbeddingProvider(EmbeddingProvider):
    """Zero-extra-ML-RAM deterministic hashed n-gram embedding provider.

    Uses signed feature hashing (Weinberger et al.) over unigrams and bigrams
    with sublinear TF weighting and L2 normalization so FAISS IndexFlatIP computes
    exact cosine similarity with negligible CPU and memory footprint.
    """

    name = "tfidf_faiss"

    def __init__(self, dim: int = 512) -> None:
        self.dim = dim

    def _tokenize(self, text: str) -> list[str]:
        tokens = [t.lower() for t in TOKEN_RE.findall(text) if t.lower() not in STOP_WORDS]
        features = list(tokens)
        for i in range(len(tokens) - 1):
            features.append(f"{tokens[i]}_{tokens[i + 1]}")
        return features

    def _embed_one(self, text: str) -> np.ndarray:
        vec = np.zeros(self.dim, dtype=np.float32)
        features = self._tokenize(text)
        if not features:
            return vec
        counts = Counter(features)
        for feat, count in counts.items():
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % self.dim
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            weight = 1.0 + math.log(count)
            vec[idx] += sign * weight
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        return np.vstack([self._embed_one(t) for t in texts]).astype(np.float32)


class OllamaSyncEmbeddingProvider(EmbeddingProvider):
    """Optional Ollama embedding provider for deployments with an embedding model pulled."""

    name = "ollama"

    def __init__(self) -> None:
        self.dim = 768

    def embed(self, texts: list[str]) -> np.ndarray:
        import httpx

        settings = get_settings()
        base_url = settings.jarvis_ollama_base_url.rstrip("/")
        vectors: list[np.ndarray] = []
        with httpx.Client(timeout=settings.jarvis_ollama_timeout_seconds) as client:
            for text in texts:
                resp = client.post(
                    f"{base_url}/api/embeddings",
                    json={"model": settings.jarvis_ollama_embed_model, "prompt": text},
                )
                resp.raise_for_status()
                arr = np.array(resp.json()["embedding"], dtype=np.float32)
                norm = float(np.linalg.norm(arr))
                if norm > 0:
                    arr /= norm
                vectors.append(arr)
                self.dim = arr.shape[0]
        if not vectors:
            return np.zeros((0, self.dim), dtype=np.float32)
        return np.vstack(vectors).astype(np.float32)


_provider_singleton: EmbeddingProvider | None = None


def get_embedding_provider() -> EmbeddingProvider:
    global _provider_singleton
    desired = get_settings().jarvis_embedding_provider
    if _provider_singleton is not None and _provider_singleton.name == desired:
        return _provider_singleton
    if desired == "ollama":
        _provider_singleton = OllamaSyncEmbeddingProvider()
    else:
        _provider_singleton = HashingTfidfEmbeddingProvider(dim=512)
    return _provider_singleton
