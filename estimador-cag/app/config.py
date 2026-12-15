from pydantic_settings import BaseSettings, SettingsConfigDict

# Variables de entorno que usa la app (se leen del .env)
class Settings(BaseSettings):

    # Lee el archivo .env y si una variable esta vacia usa el valor por defecto
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True)

    # API keys de los proveedores
    openai_api_key: str = ""
    anthropic_api_key: str = ""

    # Proveedor y modelo a usar
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o-mini"

    # Donde corre la API (la usa el formulario de Streamlit)
    api_url: str = "http://localhost:8000"

    # Postgres con pgvector (en Docker la define docker-compose.yml)
    database_url: str = "postgresql+asyncpg://estimator:estimator@localhost:5432/estimator"

    # Turnos (pregunta + respuesta) que se guardan por sesion
    max_turns: int = 6

    # Retrieval (session 10)
    # Cross-encoder model for reranking
    reranker_model: str = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
    # Wide recall: candidates per branch and candidates sent to the reranker
    recall_k: int = 50
    # RRF smoothing constant (60 is the value from the original RRF paper)
    rrf_k: int = 60

    # Entorno y nivel de logs
    app_env: str = "development"
    log_level: str = "DEBUG"


# Instancia que se importa desde el resto del proyecto
settings = Settings()
