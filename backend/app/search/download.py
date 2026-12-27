"""Download the search model while Vercel builds the backend of the online demo.

Docker does the same in its own file. Vercel limits the size of an app, so this only gets the
model that the demo needs, and saves plain files instead of the library's cache with links.
"""

import shutil
import tempfile
from pathlib import Path

from fastembed import TextEmbedding

from app.search.local_models import EMBEDDING_MODEL, PLAIN_FOLDER

if __name__ == "__main__":
    target = Path("models") / PLAIN_FOLDER
    with tempfile.TemporaryDirectory() as cache:
        TextEmbedding(EMBEDDING_MODEL, cache_dir=cache)
        [model] = Path(cache).glob("**/snapshots/*/*.onnx")
        shutil.copytree(model.parent, target, dirs_exist_ok=True)
    for file in target.iterdir():
        file.chmod(0o644)  # The app runs as another user than the build.
    print(f"Saved the search model in {target}")
