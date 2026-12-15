"""Measure the four retrieval configurations against the golden set.

    A: vector search, no reranking
    B: hybrid search, no reranking
    C: vector search + reranking
    D: hybrid search + reranking

For each configuration and each golden query it calls POST /search (k=5),
computes precision@5 and measures the latency seen by the client.

Run it with the API up (from estimador-cag/):

    uv run python scripts/evaluate_retrieval.py
    uv run python scripts/evaluate_retrieval.py --api http://localhost:8001

The tables are printed and the raw data is saved in
evals/retrieval/results.json. The written analysis is in evals/retrieval/REPORT.md.
"""

import argparse
import json
import statistics
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_SET_PATH = ROOT / "evals" / "retrieval" / "golden_set.json"
RESULTS_JSON_PATH = ROOT / "evals" / "retrieval" / "results.json"

K = 5
# Each query runs several times per configuration to get a stable latency
RUNS_PER_QUERY = 10

CONFIGURATIONS = [
    {"name": "A", "mode": "vector", "rerank": False, "label": "Vector"},
    {"name": "B", "mode": "hybrid", "rerank": False, "label": "Hybrid (RRF)"},
    {"name": "C", "mode": "vector", "rerank": True, "label": "Vector + rerank"},
    {"name": "D", "mode": "hybrid", "rerank": True, "label": "Hybrid + rerank"},
]


def search(client, query, configuration):
    body = {"query": query, "k": K, "mode": configuration["mode"], "rerank": configuration["rerank"]}
    started = time.perf_counter()
    response = client.post("/search", json=body)
    latency_ms = (time.perf_counter() - started) * 1000
    response.raise_for_status()
    return response.json()["results"], latency_ms


def precision_at_k(results, relevant_budgets):
    relevant = [r for r in results[:K] if r["metadata"]["budget_id"] in relevant_budgets]
    return len(relevant) / K


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000", help="Base URL of the API")
    args = parser.parse_args()

    golden_set = json.loads(GOLDEN_SET_PATH.read_text())
    queries = golden_set["queries"]
    client = httpx.Client(base_url=args.api, timeout=120)

    # Warm-up: the first rerank loads the cross-encoder (tens of seconds).
    # That one-off cost is not part of the query latency.
    print("Warming up (loads the reranker model)...")
    for configuration in CONFIGURATIONS:
        search(client, queries[0]["query"], configuration)

    summary = []
    details = []
    for configuration in CONFIGURATIONS:
        precisions = []
        latencies = []
        for item in queries:
            for run in range(RUNS_PER_QUERY):
                results, latency_ms = search(client, item["query"], configuration)
                latencies.append(latency_ms)
            # the ranking is the same on every run, the last one is kept
            precision = precision_at_k(results, item["relevant_budgets"])
            precisions.append(precision)
            details.append(
                {
                    "configuration": configuration["name"],
                    "query_id": item["id"],
                    "precision_at_5": precision,
                    "top_5_budgets": [r["metadata"]["budget_id"] for r in results],
                    "top_5_components": [r["metadata"]["component_id"] for r in results],
                }
            )
        summary.append(
            {
                "configuration": configuration["name"],
                "label": configuration["label"],
                "precision_at_5": statistics.mean(precisions),
                "precision_by_query": precisions,
                "median_latency_ms": statistics.median(latencies),
                "max_latency_ms": max(latencies),
            }
        )
        print(f"{configuration['name']} done")

    lines = [
        "| Config | Search | Rerank | Precision@5 (mean) | Median latency (ms) | Max latency (ms) |",
        "|---|---|---|---|---|---|",
    ]
    for row, configuration in zip(summary, CONFIGURATIONS):
        lines.append(
            f"| {row['configuration']} | {configuration['mode']} | "
            f"{'yes' if configuration['rerank'] else 'no'} | {row['precision_at_5']:.2f} | "
            f"{row['median_latency_ms']:.0f} | {row['max_latency_ms']:.0f} |"
        )

    lines += ["", "Precision@5 by query:", ""]
    lines.append("| Config | " + " | ".join(item["id"] for item in queries) + " |")
    lines.append("|---" * (len(queries) + 1) + "|")
    for row in summary:
        values = " | ".join(f"{p:.1f}" for p in row["precision_by_query"])
        lines.append(f"| {row['configuration']} | {values} |")

    table = "\n".join(lines)
    print()
    print(table)

    RESULTS_JSON_PATH.write_text(
        json.dumps({"summary": summary, "details": details}, indent=2, ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    main()
