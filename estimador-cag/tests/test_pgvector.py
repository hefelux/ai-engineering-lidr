import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import asyncpg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import settings
from app.db import get_session
from app.embedding_pipeline import router as router_module
from app.embedding_pipeline import search as search_module
from app.embedding_pipeline.embedder import OpenAIEmbedder
from app.embedding_pipeline.models import Base, Chunk, Document
from app.main import app

# Estas pruebas usan una base aparte (estimator_test) en el Postgres de docker-compose
# Antes de correrlas: docker compose up -d postgres
BASE_URL = settings.database_url.rsplit("/", 1)[0]
TEST_DATABASE_URL = BASE_URL + "/estimator_test"

BUDGETS = json.loads(Path("data/budgets_sample.json").read_text())


async def create_test_database():
    # asyncpg habla directo con Postgres, sin el "+asyncpg" de SQLAlchemy
    admin = await asyncpg.connect(BASE_URL.replace("+asyncpg", "") + "/estimator")
    exists = await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = 'estimator_test'")
    if not exists:
        await admin.execute("CREATE DATABASE estimator_test")
    await admin.close()


async def reset_tables(engine):
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)


def postgres_running():
    try:
        asyncio.run(create_test_database())
        return True
    except (OSError, asyncpg.PostgresError):
        return False


pytestmark = pytest.mark.skipif(
    not postgres_running(), reason="Postgres no esta corriendo (docker compose up -d postgres)"
)


# Vector falso que depende del texto: el mismo texto da el mismo vector
def fake_vector(text_value):
    return [float(ord(text_value[i % len(text_value)])) for i in range(1536)]


class FakeEmbeddings:
    def __init__(self, fail=False):
        self.calls = 0
        self.fail = fail

    def create(self, model, input):
        self.calls += 1
        if self.fail:
            raise RuntimeError("la API de embeddings no responde")
        data = [SimpleNamespace(embedding=fake_vector(t)) for t in input]
        return SimpleNamespace(data=data, usage=SimpleNamespace(total_tokens=10 * len(input)))


@pytest.fixture
def db(monkeypatch):
    # NullPool: cada sesion abre su propia conexion (TestClient usa otro event loop)
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    asyncio.run(reset_tables(engine))
    TestSession = async_sessionmaker(engine, expire_on_commit=False)

    async def test_session():
        async with TestSession() as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    yield TestSession
    app.dependency_overrides.clear()


def use_fake_embedder(monkeypatch, fail=False):
    fake = FakeEmbeddings(fail)
    embedder = OpenAIEmbedder(client=SimpleNamespace(embeddings=fake))
    monkeypatch.setattr(router_module, "OpenAIEmbedder", lambda: embedder)
    monkeypatch.setattr(search_module, "OpenAIEmbedder", lambda: embedder)
    return fake


def ingest_body(budget, source_path=None):
    return {
        "source_path": source_path or f"data/budgets_sample.json::{budget['budget_id']}",
        "document_type": "historical_budget",
        "content": budget,
    }


def count_rows(TestSession, model):
    async def run():
        async with TestSession() as session:
            return await session.scalar(select(func.count()).select_from(model))

    return asyncio.run(run())


def test_ingest_guarda_el_documento_y_sus_chunks(db, monkeypatch):
    fake = use_fake_embedder(monkeypatch)
    budget = BUDGETS[0]

    response = TestClient(app).post("/embeddings/ingest", json=ingest_body(budget))

    assert response.status_code == 200
    body = response.json()
    assert body["chunks_created"] == len(budget["components"])
    assert body["embedding_dimension"] == 1536
    assert body["ingestion_time_ms"] >= 0
    assert fake.calls == 1  # una sola llamada con todos los textos
    assert count_rows(db, Document) == 1
    assert count_rows(db, Chunk) == len(budget["components"])


def test_ingest_409_si_el_documento_ya_existe(db, monkeypatch):
    use_fake_embedder(monkeypatch)
    client = TestClient(app)

    first = client.post("/embeddings/ingest", json=ingest_body(BUDGETS[0]))
    second = client.post("/embeddings/ingest", json=ingest_body(BUDGETS[0]))

    assert second.status_code == 409
    assert second.json() == {"detail": "Document already ingested", "document_id": first.json()["document_id"]}
    assert count_rows(db, Document) == 1


def test_si_falla_el_embedder_no_queda_documento_huerfano(db, monkeypatch):
    use_fake_embedder(monkeypatch, fail=True)

    response = TestClient(app).post("/embeddings/ingest", json=ingest_body(BUDGETS[0]))

    assert response.status_code == 500
    assert response.json() == {"detail": "No se pudo guardar el documento."}
    assert count_rows(db, Document) == 0
    assert count_rows(db, Chunk) == 0


def test_ingest_422_si_el_presupuesto_no_es_valido(db):
    budget = json.loads(json.dumps(BUDGETS[0]))
    budget["client_metadata"]["sector"] = "gaming"

    response = TestClient(app).post("/embeddings/ingest", json=ingest_body(budget))
    assert response.status_code == 422


def test_search_devuelve_los_k_mas_cercanos_ordenados(db, monkeypatch):
    use_fake_embedder(monkeypatch)
    client = TestClient(app)
    for budget in BUDGETS[:3]:
        client.post("/embeddings/ingest", json=ingest_body(budget))

    # la consulta es el texto exacto de un chunk: tiene que salir primero con distancia 0
    async def first_chunk():
        async with db() as session:
            return (await session.execute(select(Chunk).order_by(Chunk.id).limit(1))).scalar_one()

    target = asyncio.run(first_chunk())

    response = client.post("/search", json={"query": target.content, "k": 4})

    assert response.status_code == 200
    body = response.json()
    assert body["query"] == target.content
    assert body["k"] == 4
    assert body["search_time_ms"] >= 0
    assert len(body["results"]) == 4
    first = body["results"][0]
    assert first["chunk_id"] == target.id
    assert first["distance"] == pytest.approx(0.0, abs=1e-6)
    assert set(first) == {"chunk_id", "document_id", "chunk_type", "content", "distance", "metadata"}
    assert first["chunk_type"] == "budget_component"
    distances = [r["distance"] for r in body["results"]]
    assert distances == sorted(distances)


def test_search_422_si_k_no_es_valido(db):
    response = TestClient(app).post("/search", json={"query": "api", "k": 0})
    assert response.status_code == 422


# --- Session 10: full-text column, hybrid search and reranking ---


def ingest_first_budgets(monkeypatch, how_many=3):
    use_fake_embedder(monkeypatch)
    client = TestClient(app)
    for budget in BUDGETS[:how_many]:
        client.post("/embeddings/ingest", json=ingest_body(budget))
    return client


def test_content_tsv_is_generated_by_postgres(db, monkeypatch):
    ingest_first_budgets(monkeypatch, how_many=1)

    async def tsv_of_first_chunk():
        async with db() as session:
            return await session.scalar(select(Chunk.content_tsv).order_by(Chunk.id).limit(1))

    tsv = asyncio.run(tsv_of_first_chunk())
    # 'english' stems the words: "authentication" is stored as "authent"
    assert "'authent'" in tsv


def test_hybrid_search_brings_up_the_exact_keyword(db, monkeypatch):
    client = ingest_first_budgets(monkeypatch)

    response = client.post("/search", json={"query": "PSD2", "k": 4, "mode": "hybrid"})

    assert response.status_code == 200
    results = response.json()["results"]
    # only the 4 chunks of BUD-2024-001 say "PSD2" (in the project header).
    # They are in both rankings, so RRF puts them above the vector-only chunks
    assert [r["metadata"]["budget_id"] for r in results] == ["BUD-2024-001"] * 4


def test_vector_is_still_the_default_mode(db, monkeypatch):
    client = ingest_first_budgets(monkeypatch)

    default = client.post("/search", json={"query": "PSD2", "k": 3}).json()
    vector = client.post("/search", json={"query": "PSD2", "k": 3, "mode": "vector"}).json()

    assert [r["chunk_id"] for r in default["results"]] == [r["chunk_id"] for r in vector["results"]]


def test_search_422_if_mode_is_unknown(db):
    response = TestClient(app).post("/search", json={"query": "api", "mode": "magic"})
    assert response.status_code == 422


class FakeReranker:
    """Scores a chunk by how many times it says "ledger"; records what it got."""

    def __init__(self):
        self.candidates_seen = 0

    def rerank(self, query, candidates, top_n):
        self.candidates_seen = len(candidates)
        ordered = sorted(candidates, key=lambda row: row.content.count("ledger"), reverse=True)
        return ordered[:top_n]


def test_rerank_gets_the_wide_recall_and_returns_k(db, monkeypatch):
    client = ingest_first_budgets(monkeypatch)
    fake = FakeReranker()
    monkeypatch.setattr(search_module, "reranker", fake)

    response = client.post("/search", json={"query": "anything", "k": 2, "rerank": True})

    assert response.status_code == 200
    results = response.json()["results"]
    assert len(results) == 2
    # 3 budgets ingested = 12 chunks, all of them fit in the top-50 recall
    assert fake.candidates_seen == 12
    assert "ledger" in results[0]["content"]


def test_rerank_off_does_not_call_the_reranker(db, monkeypatch):
    client = ingest_first_budgets(monkeypatch)
    fake = FakeReranker()
    monkeypatch.setattr(search_module, "reranker", fake)

    client.post("/search", json={"query": "anything", "k": 2, "mode": "hybrid"})

    assert fake.candidates_seen == 0
