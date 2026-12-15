"""Vector search, keyword search and the hybrid search that fuses both.

The vector branch finds chunks with a similar meaning (cosine distance).
The keyword branch finds chunks that share exact words with the query
(Postgres full-text search over chunks.content_tsv, migration 0002).
Reciprocal Rank Fusion (RRF) merges both rankings into a single one.
"""

from sqlalchemy import Text, cast, func, select
from sqlalchemy.dialects.postgresql import TSQUERY

from app.embedding_pipeline.models import Chunk

# Same configuration as the generated column (the corpus is in English)
TEXT_SEARCH_CONFIG = "english"


def reciprocal_rank_fusion(rankings, k=60):
    """Fuse several rankings of chunk ids into one.

    Each chunk gets 1 / (k + position) from every ranking it appears in
    (position starts at 1). Only positions matter, not the raw scores, so a
    cosine distance and a ts_rank can be combined without normalizing them.
    k smooths the curve: a bigger k gives less weight to the first positions.
    """
    scores = {}
    for ranking in rankings:
        for position, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1 / (k + position)

    # sorted() is stable: on a tie, the chunk seen first keeps its place
    return sorted(scores, key=lambda chunk_id: scores[chunk_id], reverse=True)


def _chunk_columns(query_vector):
    distance = Chunk.embedding.cosine_distance(query_vector)
    columns = [
        Chunk.id,
        Chunk.document_id,
        Chunk.chunk_type,
        Chunk.content,
        Chunk.meta,
        distance.label("distance"),
    ]
    return columns, distance


def _any_word_query(query):
    # plainto_tsquery joins the words with AND (&). A long project description
    # almost never has all its words in one chunk, so AND is swapped for OR (|)
    # and ts_rank decides which chunks share more words.
    all_words = func.plainto_tsquery(TEXT_SEARCH_CONFIG, query)
    return cast(func.replace(cast(all_words, Text), "&", "|"), TSQUERY)


async def vector_search(session, query_vector, limit):
    columns, distance = _chunk_columns(query_vector)
    stmt = select(*columns).order_by(distance).limit(limit)
    return (await session.execute(stmt)).all()


async def keyword_search(session, query, query_vector, limit):
    # query_vector is only used to return the same "distance" field as the
    # vector branch, it does not change the keyword ranking
    columns, _distance = _chunk_columns(query_vector)
    ts_query = _any_word_query(query)
    rank = func.ts_rank(Chunk.content_tsv, ts_query)
    stmt = (
        select(*columns)
        .where(Chunk.content_tsv.op("@@")(ts_query))
        .order_by(rank.desc(), Chunk.id)
        .limit(limit)
    )
    return (await session.execute(stmt)).all()


async def hybrid_search(session, query, query_vector, limit, branch_limit=50, rrf_k=60):
    """Run both branches (branch_limit results each) and keep the first `limit` after RRF."""
    vector_rows = await vector_search(session, query_vector, branch_limit)
    keyword_rows = await keyword_search(session, query, query_vector, branch_limit)

    rows_by_id = {row.id: row for row in vector_rows + keyword_rows}
    fused_ids = reciprocal_rank_fusion(
        [[row.id for row in vector_rows], [row.id for row in keyword_rows]],
        k=rrf_k,
    )
    return [rows_by_id[chunk_id] for chunk_id in fused_ids[:limit]]
