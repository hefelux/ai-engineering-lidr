import asyncio
import time

import structlog
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.embedding_pipeline.chunker import JSONStructuralChunker
from app.embedding_pipeline.embedder import OpenAIEmbedder
from app.embedding_pipeline.models import Chunk, Document
from app.embedding_pipeline.schemas import IngestRequest, IngestResponse

logger = structlog.get_logger()

router = APIRouter()

# Todos los fragmentos de un presupuesto son de este tipo
CHUNK_TYPE = "budget_component"


# Guarda un presupuesto como un document con sus chunks y sus vectores
# Si el body no cumple los schemas, FastAPI responde 422 solo
@router.post(
    "/ingest",
    response_model=IngestResponse,
    responses={409: {"description": "Document already ingested"}},
)
async def ingest(request: IngestRequest, session: AsyncSession = Depends(get_session)):
    started = time.perf_counter()

    try:
        # Todo va en una sola transaccion: si algo falla antes del commit,
        # se deshace entero y no queda un document sin sus chunks
        async with session.begin():
            # 1. Si ya existe un document con ese source_path, no se repite
            existing_id = await session.scalar(
                select(Document.id).where(Document.source_path == request.source_path)
            )
            if existing_id is not None:
                return JSONResponse(
                    status_code=409,
                    content={"detail": "Document already ingested", "document_id": existing_id},
                )

            # 2. La fila del document. flush la manda a la base para tener su id
            budget = request.content
            document = Document(
                source_path=request.source_path,
                document_type=request.document_type,
                meta={
                    "budget_id": budget.budget_id,
                    "client_sector": budget.client_metadata.sector,
                    "main_technology": budget.main_technology,
                    "year": budget.year,
                },
            )
            session.add(document)
            await session.flush()

            # 3. Chunker estructural: un componente = un fragmento
            chunks = JSONStructuralChunker().chunk([budget])

            # 4. Embeddings por lotes: una llamada con todos los textos
            # El cliente de OpenAI no es async, por eso corre en otro hilo
            embedded = await asyncio.to_thread(OpenAIEmbedder().embed_many, chunks)

            # 5. Todas las filas de chunks de una vez
            session.add_all(
                [
                    Chunk(
                        document_id=document.id,
                        chunk_type=CHUNK_TYPE,
                        content=chunk.text,
                        embedding=chunk.embedding,
                        meta=chunk.metadata,
                    )
                    for chunk in embedded
                ]
            )
        # 6. Al salir del "async with" se hace el commit
    except Exception as e:
        # el detalle queda en los logs, al cliente le llega un mensaje generico
        logger.error("ingest_failed", source_path=request.source_path, error=repr(e))
        raise HTTPException(status_code=500, detail="No se pudo guardar el documento.")

    ingestion_time_ms = round((time.perf_counter() - started) * 1000)
    logger.info(
        "document_ingested",
        document_id=document.id,
        chunks=len(embedded),
        ingestion_time_ms=ingestion_time_ms,
    )
    return IngestResponse(
        document_id=document.id,
        chunks_created=len(embedded),
        embedding_dimension=len(embedded[0].embedding),
        ingestion_time_ms=ingestion_time_ms,
    )
