import asyncio
import time

import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_session
from app.embedding_pipeline.embedder import OpenAIEmbedder
from app.embedding_pipeline.schemas import SearchRequest, SearchResponse, SearchResult
from app.generation.rag.retrieval.hybrid import hybrid_search, vector_search
from app.generation.rag.retrieval.reranker import CrossEncoderReranker

logger = structlog.get_logger()

router = APIRouter()

# One reranker for the whole app: the model loads on the first rerank request
reranker = CrossEncoderReranker.from_settings()


# Returns the k best chunks for the query: vector or hybrid search, with optional reranking
@router.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest, session: AsyncSession = Depends(get_session)):
    started = time.perf_counter()

    try:
        # el mismo modelo que se uso al ingestar (text-embedding-3-small)
        query_vector = await asyncio.to_thread(OpenAIEmbedder().embed_one, request.query)

        # With rerank, recall a wide set (recall_k) and let the cross-encoder cut it to k
        if request.rerank:
            candidates = settings.recall_k
        else:
            candidates = request.k

        if request.mode == "hybrid":
            rows = await hybrid_search(
                session,
                request.query,
                query_vector,
                limit=candidates,
                branch_limit=settings.recall_k,
                rrf_k=settings.rrf_k,
            )
        else:
            # sin indice vectorial: Postgres recorre todas las filas (sequential scan)
            rows = await vector_search(session, query_vector, candidates)

        if request.rerank:
            # the model runs on CPU, so it goes to a thread to not block the event loop
            rows = await asyncio.to_thread(reranker.rerank, request.query, rows, top_n=request.k)
    except Exception as e:
        logger.error("search_failed", error=repr(e))
        raise HTTPException(status_code=500, detail="No se pudo hacer la búsqueda.")

    results = [
        SearchResult(
            chunk_id=row.id,
            document_id=row.document_id,
            chunk_type=row.chunk_type,
            content=row.content,
            distance=row.distance,
            metadata=row.meta,
        )
        for row in rows
    ]
    search_time_ms = round((time.perf_counter() - started) * 1000)
    logger.info(
        "search_done",
        k=request.k,
        mode=request.mode,
        rerank=request.rerank,
        results=len(results),
        search_time_ms=search_time_ms,
    )
    return SearchResponse(
        query=request.query,
        k=request.k,
        search_time_ms=search_time_ms,
        results=results,
    )
