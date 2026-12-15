from typing import Literal

from pydantic import BaseModel, Field

# Sectores y complejidades que aparecen en data/budgets_sample.json
# Si llega otro valor, la API responde 422
Sector = Literal["finance", "ecommerce", "healthcare", "industrial"]
Complexity = Literal["low", "medium", "high"]


class ClientMetadata(BaseModel):
    name: str
    sector: Sector
    country: str = Field(min_length=2, max_length=2)


# Un componente del presupuesto, con todos los campos del JSON
class BudgetComponent(BaseModel):
    component_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    tech_stack: list[str] = []
    estimated_hours: int = Field(ge=0)
    complexity: Complexity
    dependencies: list[str] = []


# Un presupuesto completo
class Budget(BaseModel):
    budget_id: str = Field(min_length=1)
    client_metadata: ClientMetadata
    project_summary: str = Field(min_length=1)
    main_technology: str
    year: int = Field(ge=2000, le=2100)
    total_estimated_hours: int = Field(ge=0)
    components: list[BudgetComponent] = Field(min_length=1)


# Un fragmento listo para mandar a la API de embeddings
# Solo "text" se vectoriza, la metadata viaja al lado para filtrar despues
class Chunk(BaseModel):
    chunk_id: str
    text: str
    metadata: dict
    token_count: int


# El mismo fragmento con su vector
class EmbeddedChunk(Chunk):
    embedding: list[float]


# Un presupuesto para guardar en la base (sesion 8)
class IngestRequest(BaseModel):
    source_path: str = Field(min_length=1)
    document_type: str = Field(min_length=1, max_length=50)
    # el JSON completo de un presupuesto, se valida con el schema Budget
    content: Budget


class IngestResponse(BaseModel):
    document_id: int
    chunks_created: int
    embedding_dimension: int
    ingestion_time_ms: int


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    k: int = Field(default=5, ge=1, le=50)
    # Session 10: "vector" (cosine only) or "hybrid" (vector + keywords fused with RRF)
    mode: Literal["vector", "hybrid"] = "vector"
    # Session 10: recall the top recall_k candidates and let the cross-encoder keep the best k
    rerank: bool = False


class SearchResult(BaseModel):
    chunk_id: int
    document_id: int
    chunk_type: str
    content: str
    distance: float
    metadata: dict


class SearchResponse(BaseModel):
    query: str
    k: int
    search_time_ms: int
    results: list[SearchResult]
