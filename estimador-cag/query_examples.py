import json
from pathlib import Path

import httpx

from app.config import settings

# Corpus de ejemplo del programa: un document por presupuesto
CORPUS_PATH = Path(__file__).resolve().parent / "data" / "budgets_sample.json"

# Cinco consultas que miran el corpus desde angulos distintos
QUERIES = [
    ("Componente directo conocido", "REST API development with JWT authentication for financial sector"),
    ("Reformulación semántica", "secure backend service with token-based access control for banking applications"),
    ("Dominio distinto", "mobile application for restaurant reservations"),
    ("Consulta ambigua", "integration with external system"),
    ("Consulta muy específica", "migration from monolith to microservices architecture using Kubernetes"),
]

TOP_K = 5
PREVIEW_CHARS = 120


# Guarda cada presupuesto del corpus. Los que ya estaban responden 409 y se saltan,
# asi el script se puede correr varias veces sin duplicar nada
def ingest_corpus(client):
    budgets = json.loads(CORPUS_PATH.read_text())
    created = 0
    for budget in budgets:
        response = client.post(
            "/embeddings/ingest",
            json={
                "source_path": f"data/budgets_sample.json::{budget['budget_id']}",
                "document_type": "historical_budget",
                "content": budget,
            },
        )
        if response.status_code == 200:
            created += 1
        elif response.status_code != 409:
            response.raise_for_status()
    print(f"Corpus: {len(budgets)} presupuestos ({created} nuevos, {len(budgets) - created} ya estaban)")


def print_results(number, label, query, body):
    print()
    print(f"[{number}/{len(QUERIES)}] {label}")
    print(f'    query: "{query}"')
    print(f"    search_time_ms: {body['search_time_ms']}")
    print(f"    {'chunk_id':>8}  {'distance':>8}  {'chunk_type':<18}  content")
    for result in body["results"]:
        # el contenido en una sola linea y cortado a ~120 caracteres
        content = " ".join(result["content"].split())[:PREVIEW_CHARS]
        print(f"    {result['chunk_id']:>8}  {result['distance']:>8.4f}  {result['chunk_type']:<18}  {content}")


def main():
    with httpx.Client(base_url=settings.api_url, timeout=60) as client:
        print(f"API: {settings.api_url}")
        ingest_corpus(client)

        for number, (label, query) in enumerate(QUERIES, start=1):
            response = client.post("/search", json={"query": query, "k": TOP_K})
            response.raise_for_status()
            print_results(number, label, query, response.json())


if __name__ == "__main__":
    main()
