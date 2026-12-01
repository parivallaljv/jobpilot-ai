"""Profile knowledge base: section-aware chunking, content-hash embedding cache, ChromaDB retrieval."""
import hashlib
import re
from dataclasses import dataclass
from functools import lru_cache

from app.config import settings
from app.schemas.profile import ProfileData

CHUNK_CHARS = 2800  # ~700 tokens
OVERLAP_CHARS = 350  # ~90 tokens
COLLECTION = "profile"


@dataclass
class Chunk:
    id: str
    text: str
    section: str
    skills: list[str]


def get_embeddings():
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    return GoogleGenerativeAIEmbeddings(model=settings.embedding_model, google_api_key=settings.google_api_key)


@lru_cache
def _client(path: str):
    import chromadb

    return chromadb.PersistentClient(path=path)


def _collection():
    return _client(settings.chroma_dir).get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})


def _split(text: str) -> list[str]:
    if len(text) <= CHUNK_CHARS:
        return [text]
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    return RecursiveCharacterTextSplitter(chunk_size=CHUNK_CHARS, chunk_overlap=OVERLAP_CHARS).split_text(text)


def _skills_in(text: str, skills: list[str]) -> list[str]:
    low = text.lower()
    return [s for s in skills if re.search(rf"(?<![a-z0-9]){re.escape(s.lower())}(?![a-z0-9])", low)]


def chunks_from_profile(p: ProfileData) -> list[Chunk]:
    """One chunk per experience/project/education/skills block (split further only if long)."""
    blocks: list[tuple[str, str]] = []
    head = " ".join(x for x in [f"Summary: {p.summary}" if p.summary else "",
                                f"Skills: {', '.join(p.skills)}" if p.skills else "",
                                f"Total experience: {p.experience_years} years" if p.experience_years else ""] if x)
    if head:
        blocks.append(("skills", head))
    for e in p.experience:
        hl = "\n".join(f"- {h}" for h in e.highlights)
        blocks.append(("experience", f"Experience: {e.title} at {e.company} ({e.start} - {e.end})\n{hl}".strip()))
    for pr in p.projects:
        blocks.append(("project", f"Project: {pr.name}. {pr.description} Skills: {', '.join(pr.skills)}".strip()))
    if p.education:
        blocks.append(("education", "Education: " + "; ".join(f"{e.degree}, {e.institution} {e.year}" for e in p.education)))
    out: list[Chunk] = []
    for section, text in blocks:
        for part in _split(text):
            cid = hashlib.sha256(f"{section}|{part}".encode()).hexdigest()[:32]
            out.append(Chunk(cid, part, section, _skills_in(part, p.skills)))
    return out


def index_profile(p: ProfileData) -> dict:
    """Sync the vector store to the profile. Only new chunks are embedded; stale ones are removed."""
    col = _collection()
    chunks = {c.id: c for c in chunks_from_profile(p)}
    existing = set(col.get()["ids"])
    stale = list(existing - chunks.keys())
    if stale:
        col.delete(ids=stale)
    new = [c for cid, c in chunks.items() if cid not in existing]
    if new:
        vectors = get_embeddings().embed_documents([c.text for c in new])
        col.upsert(
            ids=[c.id for c in new], documents=[c.text for c in new], embeddings=vectors,
            metadatas=[{"section": c.section, "source": "resume", "owner": "user", "skills": ",".join(c.skills)} for c in new],
        )
    return {"added": len(new), "removed": len(stale), "total": len(chunks)}


def retrieve(query: str, k: int = 5, section: str | None = None) -> list[dict]:
    col = _collection()
    n = col.count()
    if not n or not query.strip():
        return []
    res = col.query(
        query_embeddings=[get_embeddings().embed_query(query)], n_results=min(k, n),
        where={"section": section} if section else None,
    )
    return [
        {"text": d, "section": m["section"], "skills": m["skills"], "relevance": round(1 - dist, 3)}
        for d, m, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0])
    ]
