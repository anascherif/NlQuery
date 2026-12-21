"""
Shared sentence-transformers model.

Loading the model takes seconds and hundreds of MB of RAM, so it is loaded
once per process and shared by schema filtering and back-translation.
"""

import logging
import threading
from typing import Optional

import numpy as np

from config import settings

logger = logging.getLogger(__name__)

_model = None
_failed = False
_lock = threading.Lock()


def get_embedding_model():
    """Return the shared SentenceTransformer, or None if it cannot be loaded."""
    global _model, _failed
    if _model is not None or _failed:
        return _model
    with _lock:
        if _model is None and not _failed:
            try:
                from sentence_transformers import SentenceTransformer
                _model = SentenceTransformer(settings.embedding_model)
                logger.info(f"Loaded embedding model: {settings.embedding_model}")
            except Exception as e:
                _failed = True
                logger.error(f"Embedding model unavailable, using fallbacks: {e}")
    return _model


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine similarity of two vectors, safe for zero vectors."""
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


def text_similarity(a: str, b: str) -> Optional[float]:
    """Semantic similarity of two texts in [0, 1], or None without a model."""
    model = get_embedding_model()
    if model is None:
        return None
    vectors = model.encode([a, b], show_progress_bar=False)
    return max(0.0, min(1.0, cosine_similarity(vectors[0], vectors[1])))
