import logging

from fastapi import FastAPI

from app.config import settings
from app.embedding_pipeline import router as embedding_router
from app.embedding_pipeline import search as search_router
from app.routers import estimations, sessions

# Nivel de logs segun el LOG_LEVEL del .env
logging.basicConfig(level=settings.log_level)

app = FastAPI(
    title="Estimador CAG",
    description="Recibe la transcripción de una reunión y devuelve una estimación de software generada con un LLM.",
)

# Agrega el router de estimaciones con el prefijo /api/v1
app.include_router(estimations.router, prefix="/api/v1")

# Sesiones de conversacion (memoria y adjuntos), en /sessions como pide el enunciado
app.include_router(sessions.router)

# Pipeline de embeddings: POST /embeddings/ingest guarda en Postgres (sesion 8)
app.include_router(embedding_router.router, prefix="/embeddings")

# Busqueda semantica: POST /search (sesion 8)
app.include_router(search_router.router)


# Endpoint para revisar que el servicio esta arriba
@app.get("/health")
def health():
    return {"status": "ok", "env": settings.app_env}
