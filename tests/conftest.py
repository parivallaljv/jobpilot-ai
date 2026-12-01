import hashlib
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
os.environ.setdefault("DATABASE_URL", "sqlite://")


class FakeEmbeddings:
    """Deterministic bag-of-words hash embeddings (offline tests)."""
    DIM = 64

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self.DIM
        for w in re.findall(r"[a-z0-9+#.]+", text.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % self.DIM] += 1.0
        return v

    def embed_documents(self, texts):
        self.calls = getattr(self, "calls", 0) + len(texts)
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)


@pytest.fixture(autouse=True)
def isolated_rag(tmp_path, monkeypatch):
    from app.ai import rag
    from app.config import settings

    monkeypatch.setattr(settings, "chroma_dir", str(tmp_path / "chroma"))
    fake = FakeEmbeddings()
    monkeypatch.setattr(rag, "get_embeddings", lambda: fake)
    rag._client.cache_clear()
    yield fake
    rag._client.cache_clear()
