from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings

# Conexion a Postgres con el driver async (asyncpg)
engine = create_async_engine(settings.database_url)

# Fabrica de sesiones. expire_on_commit=False deja leer los objetos despues del commit
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


# FastAPI la usa con Depends: abre una sesion por peticion y la cierra al terminar
async def get_session():
    async with SessionLocal() as session:
        yield session
