import asyncio
import time

import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.embedding_pipeline.embedder import OpenAIEmbedder
from app.embedding_pipeline.models import Chunk
from app.embedding_pipeline.schemas import SearchRequest, SearchResponse, SearchResult

logger = structlog.get_logger()

router = APIRouter()


# Devuelve los k fragmentos mas cercanos a la consulta por distancia coseno
@router.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest, session: AsyncSession = Depends(get_session)):
    started = time.perf_counter()

    try:
        # el mismo modelo que se uso al ingestar (text-embedding-3-small)
        query_vector = await asyncio.to_thread(OpenAIEmbedder().embed_one, request.query)

        # sin indice vectorial: Postgres recorre todas las filas (sequential scan)
        distance = Chunk.embedding.cosine_distance(query_vector)
        stmt = (
            select(
                Chunk.id,
                Chunk.document_id,
                Chunk.chunk_type,
                Chunk.content,
                Chunk.meta,
                distance.label("distance"),
            )
            .order_by(distance)
            .limit(request.k)
        )
        rows = (await session.execute(stmt)).all()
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
    logger.info("search_done", k=request.k, results=len(results), search_time_ms=search_time_ms)
    return SearchResponse(
        query=request.query,
        k=request.k,
        search_time_ms=search_time_ms,
        results=results,
    )
