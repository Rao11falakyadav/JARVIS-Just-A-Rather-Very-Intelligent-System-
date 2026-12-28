"""Persistent FAISS vector store (IndexIDMap2 over IndexFlatIP) with numpy fallback."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

import numpy as np

from app.core.config import get_settings

logger = logging.getLogger("jarvis.memory.vector_store")

try:
    import faiss  # type: ignore

    FAISS_AVAILABLE = True
except Exception as exc:  # pragma: no cover
    faiss = None
    FAISS_AVAILABLE = False
    logger.warning("faiss-cpu unavailable (%s); falling back to numpy cosine store", exc)


class VectorStore:
    def __init__(self, index_dir: Path | None = None, dim: int = 512) -> None:
        self._lock = threading.Lock()
        self.dim = dim
        base_dir = index_dir or (get_settings().data_path / "faiss_index")
        base_dir.mkdir(parents=True, exist_ok=True)
        self.index_dir = base_dir
        self.faiss_path = base_dir / "jarvis.faiss"
        self.np_path = base_dir / "jarvis_fallback.npz"
        self._index = None
        self._np_ids = np.zeros((0,), dtype=np.int64)
        self._np_vecs = np.zeros((0, dim), dtype=np.float32)
        self.backend = "faiss" if FAISS_AVAILABLE else "numpy"
        self._load()

    def _create_empty_faiss(self, dim: int):
        base = faiss.IndexFlatIP(dim)
        return faiss.IndexIDMap2(base)

    def _load(self) -> None:
        with self._lock:
            if FAISS_AVAILABLE:
                if self.faiss_path.exists():
                    try:
                        loaded = faiss.read_index(str(self.faiss_path))
                        if loaded.d == self.dim:
                            self._index = loaded
                            return
                        logger.warning(
                            "FAISS index dim mismatch (%s vs %s); recreating index",
                            loaded.d,
                            self.dim,
                        )
                    except Exception as exc:
                        logger.warning("Failed to load FAISS index (%s); recreating", exc)
                self._index = self._create_empty_faiss(self.dim)
            else:
                if self.np_path.exists():
                    try:
                        data = np.load(self.np_path)
                        if data["vecs"].shape[1] == self.dim:
                            self._np_ids = data["ids"]
                            self._np_vecs = data["vecs"]
                            return
                    except Exception:
                        pass
                self._np_ids = np.zeros((0,), dtype=np.int64)
                self._np_vecs = np.zeros((0, self.dim), dtype=np.float32)

    def _persist_locked(self) -> None:
        if FAISS_AVAILABLE and self._index is not None:
            tmp = self.faiss_path.with_suffix(".tmp")
            faiss.write_index(self._index, str(tmp))
            tmp.replace(self.faiss_path)
        else:
            tmp = self.np_path.with_suffix(".tmp.npz")
            np.savez(tmp, ids=self._np_ids, vecs=self._np_vecs)
            tmp.replace(self.np_path)

    def add(self, ids: list[int], vectors: np.ndarray) -> None:
        if not ids or vectors.shape[0] == 0:
            return
        vecs = np.ascontiguousarray(vectors, dtype=np.float32)
        id_arr = np.ascontiguousarray(np.array(ids, dtype=np.int64))
        with self._lock:
            if vecs.shape[1] != self.dim:
                self.dim = vecs.shape[1]
                if FAISS_AVAILABLE:
                    self._index = self._create_empty_faiss(self.dim)
                else:
                    self._np_ids = np.zeros((0,), dtype=np.int64)
                    self._np_vecs = np.zeros((0, self.dim), dtype=np.float32)
            if FAISS_AVAILABLE and self._index is not None:
                self._index.remove_ids(id_arr)
                self._index.add_with_ids(vecs, id_arr)
            else:
                if self._np_ids.size > 0:
                    mask = ~np.isin(self._np_ids, id_arr)
                    self._np_ids = self._np_ids[mask]
                    self._np_vecs = self._np_vecs[mask]
                self._np_ids = np.concatenate([self._np_ids, id_arr])
                self._np_vecs = np.vstack([self._np_vecs, vecs]) if self._np_vecs.size else vecs
            self._persist_locked()

    def remove(self, ids: list[int]) -> int:
        if not ids:
            return 0
        id_arr = np.ascontiguousarray(np.array(ids, dtype=np.int64))
        with self._lock:
            if FAISS_AVAILABLE and self._index is not None:
                removed = int(self._index.remove_ids(id_arr))
                self._persist_locked()
                return removed
            if self._np_ids.size == 0:
                return 0
            mask = ~np.isin(self._np_ids, id_arr)
            removed = int(self._np_ids.size - mask.sum())
            self._np_ids = self._np_ids[mask]
            self._np_vecs = self._np_vecs[mask]
            self._persist_locked()
            return removed

    def search(self, query_vec: np.ndarray, top_k: int = 5) -> list[tuple[int, float]]:
        q = np.ascontiguousarray(query_vec.reshape(1, -1), dtype=np.float32)
        with self._lock:
            if FAISS_AVAILABLE and self._index is not None:
                if self._index.ntotal == 0:
                    return []
                k = min(top_k, int(self._index.ntotal))
                scores, ids = self._index.search(q, k)
                results: list[tuple[int, float]] = []
                for vid, score in zip(ids[0], scores[0]):
                    if int(vid) >= 0 and float(score) > 0.0:
                        results.append((int(vid), round(float(score), 4)))
                return results
            if self._np_ids.size == 0:
                return []
            sims = self._np_vecs @ q[0]
            order = np.argsort(-sims)[:top_k]
            return [
                (int(self._np_ids[i]), round(float(sims[i]), 4))
                for i in order
                if float(sims[i]) > 0.0
            ]

    @property
    def count(self) -> int:
        with self._lock:
            if FAISS_AVAILABLE and self._index is not None:
                return int(self._index.ntotal)
            return int(self._np_ids.size)


_vector_store: VectorStore | None = None


def get_vector_store(reset_dir: Path | None = None) -> VectorStore:
    global _vector_store
    if reset_dir is not None:
        _vector_store = VectorStore(index_dir=reset_dir, dim=512)
        return _vector_store
    if _vector_store is None:
        _vector_store = VectorStore(dim=512)
    return _vector_store
