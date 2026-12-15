# Máster AI Engineering - LIDR

Repositorio con los entregables de cada sesión del curso.

## Ramas por sesión

Listado de ramas de entregables de cada sesión siempre que se requiera.

- session-01: notebook de Colab con las primeras llamadas a la API de Anthropic (carpeta session-01)
- session-02: scaffolding del proyecto, una API con FastAPI que genera estimaciones de software usando CAG (carpeta estimador-cag)
- session-03: chat con Streamlit para el estimador, con streaming
- session-04: el chat pasa a ser un formulario y el prompt vive en plantillas de Jinja2 versionadas, con sus tests
- session-05: el estimador pasa a ser una conversación con memoria (historial con ventana deslizante y project_metadata aparte) y acepta adjuntos PDF y Word
- session-06: pruebas de carga del CAG. Cada turno deja un evento turn_observed, y un runner corre tres conversaciones de 20 turnos con adjuntos de hasta 100 KB. El reporte está en estimador-cag/evals/stress/REPORT.md
- session-07: pipeline de embeddings. Corta los presupuestos JSON en fragmentos (un componente = un fragmento), los vectoriza con text-embedding-3-small de OpenAI y los devuelve en POST /embeddings/ingest. Incluye scripts/compare.py y el sanity check en estimador-cag/app/embedding_pipeline/SANITY_CHECK.md
- session-08: búsqueda semántica con pgvector. Postgres con pgvector en docker-compose, migración Alembic con las tablas documents y chunks, POST /embeddings/ingest que guarda cada presupuesto en una sola transacción (409 si ya existe) y POST /search con los k fragmentos más cercanos por distancia coseno. Incluye query_examples.py, output_examples.txt y la justificación del esquema en el README del estimador
- session-09: diagnóstico arquitectónico del RAG actual. arquitectura-actual.md en la raíz con el diagrama del estado al cierre de la sesión 8, el trace de 02_ambiguous.txt contra POST /search, cinco fallos y la propuesta de evolución. El trace se repite con estimador-cag/scripts/trace_s09.py
- session-10: búsqueda híbrida y reranking medidos. Migración con la columna tsvector y su índice GIN, POST /search con mode (vector o hybrid, fusionadas con RRF) y rerank (cross-encoder sobre 50 candidatos), golden set de 5 consultas y la tabla de las configuraciones A, B, C y D con sus conclusiones en estimador-cag/evals/retrieval/REPORT.md
