"""Two small models that run on our own CPU. Nothing is sent anywhere.

The first turns text into a vector, so that texts with a similar meaning are close to each
other. The second reads a question and a passage together and says how well they match. It is
better but slower, so it only sees the best candidates.

They need about 250 MB, so they are loaded when needed and removed after a quiet time.
"""

import gc
import threading
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any

from app.core.config import get_demo_settings, get_search_settings

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
RANKING_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"
DIMENSIONS = 384
PLAIN_FOLDER = "embedding"  # See download.py.
THREADS = 4
BATCH = 4  # Larger batches need much more memory and are not faster on a CPU.
QUIET_SECONDS = 600

_lock = threading.Lock()
_loaded: dict[str, Any] = {}
_timer: threading.Timer | None = None


def embed_passages(texts: list[str]) -> list[list[float]]:
    return [vector.tolist() for vector in _embedder().embed(texts, batch_size=BATCH)]


def embed_question(text: str) -> list[float]:
    return next(iter(_embedder().query_embed(text))).tolist()


def count_tokens(text: str) -> int:
    return _embedder().token_count([text])


def rate(question: str, passages: list[str], max_seconds: float) -> list[float] | None:
    """How well each passage answers the question. None if the computer is too busy or small."""
    if get_demo_settings().demo_mode:
        return None
    ranker = _ranker()  # Loading it takes a few seconds, but only the first time.
    deadline = time.monotonic() + max_seconds
    scores: list[float] = []
    for start in range(0, len(passages), BATCH):
        if time.monotonic() > deadline:
            return None
        part = passages[start : start + BATCH]
        scores += [float(score) for score in ranker.rerank(question, part, batch_size=BATCH)]
    return scores


def compare(question: str, texts: list[str]) -> list[float]:
    """How close each text is to the question in meaning, at most 1. Less exact than "rate"."""
    if not texts:
        return []
    import numpy as np  # Loaded together with the models.

    wanted, vectors = np.array(embed_question(question)), np.array(embed_passages(texts))
    lengths = np.linalg.norm(vectors, axis=1) * np.linalg.norm(wanted)
    return (vectors @ wanted / lengths).tolist()


def unload() -> None:
    with _lock:
        _loaded.clear()
    gc.collect()


def _embedder():
    from fastembed import TextEmbedding  # A slow import, and only needed here.

    return _get(EMBEDDING_MODEL, partial(TextEmbedding, EMBEDDING_MODEL))


def _ranker():
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    return _get(RANKING_MODEL, partial(TextCrossEncoder, RANKING_MODEL))


def _get(name: str, load: Callable[..., Any]) -> Any:
    global _timer
    with _lock:
        if name not in _loaded:
            folder = get_search_settings().search_models_dir
            # Downloaded when the image is built, so the app never needs the internet for it.
            options: dict[str, Any] = {"cache_dir": folder, "local_files_only": True}
            plain = Path(folder or "") / PLAIN_FOLDER
            if name == EMBEDDING_MODEL and folder and plain.is_dir():
                options["specific_model_path"] = str(plain)
            _loaded[name] = load(threads=THREADS, **options)
        if get_demo_settings().demo_mode:  # Its server stops by itself when nobody comes.
            return _loaded[name]
        if _timer:
            _timer.cancel()
        _timer = threading.Timer(QUIET_SECONDS, unload)
        _timer.daemon = True
        _timer.start()
        return _loaded[name]
