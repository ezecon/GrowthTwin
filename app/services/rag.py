"""Evidence retrieval from Supabase pgvector. Returns [] when not configured or on any failure."""
import asyncio
import logging
from functools import lru_cache
from pathlib import Path
import hashlib

from ..core.config import get_settings
from ..core.db import get_supabase

log = logging.getLogger("growthtwin.rag")


@lru_cache
def _embedder():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(get_settings().embed_model)


_PROJECT_SOURCE = "GrowthTwin Project Knowledge Base v1"
_project_index_lock = asyncio.Lock()
_project_index_checked = False


def _project_chunks(text: str, size: int = 900, overlap: int = 150):
    text = " ".join(text.split())
    pos = 0
    while pos < len(text):
        end = min(pos + size, len(text))
        if end < len(text):
            cut = text.rfind(" ", pos + size - 120, end)
            if cut > pos:
                end = cut
        part = text[pos:end]
        if len(part) >= 80:
            yield part
        if end >= len(text):
            break
        pos = max(end - overlap, pos + 1)


async def _ensure_project_knowledge(client) -> None:
    """Idempotently add the bundled platform knowledge to the same Supabase RAG corpus."""
    global _project_index_checked
    if _project_index_checked:
        return
    async with _project_index_lock:
        if _project_index_checked:
            return
        try:
            path = Path(__file__).resolve().parents[2] / "books" / "growthtwin_project_knowledge.md"
            if not path.exists():
                _project_index_checked = True
                return
            def count_existing():
                return client.table("rag_chunks").select("id", count="exact").eq("source", _PROJECT_SOURCE).limit(1).execute().count or 0
            exists = await asyncio.to_thread(count_existing)
            if not exists:
                parts = list(_project_chunks(path.read_text(encoding="utf-8")))
                model = _embedder()
                vectors = await asyncio.to_thread(lambda: model.encode(["passage: " + x for x in parts], normalize_embeddings=True))
                rows = [{"source": _PROJECT_SOURCE, "page": None, "crop_id": None, "content": part, "embedding": vec.tolist()}
                        for part, vec in zip(parts, vectors)]
                for start in range(0, len(rows), 64):
                    batch = rows[start:start + 64]
                    await asyncio.to_thread(lambda batch=batch: client.table("rag_chunks").insert(batch).execute())
                log.info("Indexed %d GrowthTwin project knowledge chunks into Supabase RAG", len(rows))
            _project_index_checked = True
        except Exception as exc:
            # Keep the chat usable if Supabase is unavailable; retry on a later request.
            log.warning("GrowthTwin project RAG indexing unavailable: %s", exc)


def embed_query(text: str) -> list[float]:
    return _embedder().encode("query: " + text, normalize_embeddings=True).tolist()


async def retrieve(query: str, crop_id: str | None = None, k: int = 3) -> list[dict]:
    client = get_supabase()
    if client is None:
        return []
    try:
        await _ensure_project_knowledge(client)
        vec = await asyncio.to_thread(embed_query, query)
        res = await asyncio.to_thread(
            lambda: client.rpc(
                "match_rag_chunks",
                {"query_embedding": vec, "match_count": k, "filter_crop": crop_id},
            ).execute()
        )
        return [
            {"source": r["source"], "page": r.get("page"), "snippet": r["content"][:400],
             "similarity": round(r["similarity"], 3)}
            for r in res.data
            if r["similarity"] >= 0.75
        ]
    except Exception as e:
        log.warning("RAG retrieval failed: %s", e)
        return []
