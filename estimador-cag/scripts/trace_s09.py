"""Trace de la sesion 9: lo que hace el sistema de hoy con una transcripcion cruda.

No agrega nada al servicio. Es un cliente que:
1. Vectoriza la transcripcion completa con el mismo modulo que usa /embeddings/ingest
   (no hay un endpoint que devuelva el vector, por eso se llama al modulo).
2. Llama a POST /search con la transcripcion como query y k = 5.
3. Deja una tabla con cada chunk devuelto para anotar si sirve.
Ademas guarda evidencia para el diagnostico: la misma busqueda con k = 50 (como se
reparten las distancias), las otras dos transcripciones y una consulta corta escrita
a mano, para comparar.

Uso, con la API levantada:
    uv run python scripts/trace_s09.py
    uv run python scripts/trace_s09.py --api http://localhost:8001

Escribe examples/trace_02_ambiguous.md (los tres pasos del trace) y
examples/trace_02_ambiguous.json (las respuestas crudas completas).
"""

import argparse
import json
import math
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import settings  # noqa: E402
from app.embedding_pipeline.embedder import OpenAIEmbedder, estimate_cost  # noqa: E402

TRANSCRIPTS = ROOT / "examples" / "transcripts"
TARGET = "02_ambiguous.txt"
OUT_MD = ROOT / "examples" / "trace_02_ambiguous.md"
OUT_JSON = ROOT / "examples" / "trace_02_ambiguous.json"

# Una consulta corta escrita a mano con lo que pide Ruben, en el idioma del corpus.
# No es un reformulador: es solo un punto de comparacion para el diagnostico.
MANUAL_QUERY = (
    "online store for a gourmet food shop with product catalog, cart and card payments, "
    "order confirmation emails, sales and stock dashboard, and a loyalty points program"
)

CURL = (
    "jq -Rs '{{query: ., k: {k}}}' examples/transcripts/{name} \\\n"
    "  | curl -s -X POST {api}/search -H 'Content-Type: application/json' -d @- | jq"
)


def search(client, query, k):
    response = client.post("/search", json={"query": query, "k": k})
    response.raise_for_status()
    return response.json()


def label(result):
    meta = result["metadata"]
    if meta.get("budget_id") and meta.get("component_id"):
        return f"{meta['budget_id']}::{meta['component_id']}"
    return f"chunk {result['chunk_id']}"


def budget_of(result):
    meta = result["metadata"]
    return meta.get("budget_id") or label(result).split("::")[0]


def sector_of(result):
    return result["metadata"].get("client_sector", "?")


def spread(body):
    distances = [r["distance"] for r in body["results"]]
    return {
        "min": min(distances),
        "max": max(distances),
        "range": max(distances) - min(distances),
        "gap_1_to_5": distances[min(4, len(distances) - 1)] - distances[0],
    }


def first_line(text, chars=110):
    return " ".join(text.split())[:chars]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default=settings.api_url, help="URL de la API (por defecto API_URL)")
    args = parser.parse_args()
    api = args.api.rstrip("/")

    transcript = (TRANSCRIPTS / TARGET).read_text()
    raw = {"api": api, "transcript": TARGET}

    # Paso 1. El vector de la transcripcion entera, con el modulo de la sesion 7
    embedder = OpenAIEmbedder()
    vectors, tokens = embedder._call_api([transcript])
    vector = vectors[0]
    norm = math.sqrt(sum(v * v for v in vector))
    raw["step1"] = {
        "model": embedder.model,
        "dimension": len(vector),
        "norm": norm,
        "first": vector[0],
        "last": vector[-1],
        "tokens": tokens,
        "chars": len(transcript),
    }

    with httpx.Client(base_url=api, timeout=60) as client:
        # Paso 2. La busqueda con la transcripcion como query
        top5 = search(client, transcript, 5)
        raw["step2"] = top5
        # Evidencia extra para el diagnostico
        wide = search(client, transcript, 50)
        raw["wide_k50"] = wide
        others = {
            name: search(client, (TRANSCRIPTS / name).read_text(), 5)
            for name in ("01_clear.txt", "03_hard.txt")
        }
        raw["others"] = others
        manual = search(client, MANUAL_QUERY, 5)
        raw["manual_query"] = {"query": MANUAL_QUERY, "response": manual}

    OUT_JSON.write_text(json.dumps(raw, indent=2, ensure_ascii=False))

    s1 = raw["step1"]
    lines = [
        "### Paso 1 — Embeber la transcripción completa",
        "",
        "No hay un endpoint que devuelva el vector, así que se llama al mismo módulo que usa "
        "`/embeddings/ingest` (`OpenAIEmbedder`, sesión 7):",
        "",
        "```bash",
        "uv run python scripts/trace_s09.py",
        "```",
        "",
        "```text",
        f"model:      {s1['model']}",
        f"dimension:  {s1['dimension']}",
        f"norm:       {s1['norm']:.6f}",
        f"first:      {s1['first']:.6f}",
        f"last:       {s1['last']:.6f}",
        f"tokens:     {s1['tokens']} ({s1['chars']} caracteres, US$ {estimate_cost(s1['tokens']):.6f})",
        "```",
        "",
        "_Comentario:_ (qué representa este vector, sabiendo lo que dice la transcripción)",
        "",
        "### Paso 2 — Búsqueda semántica (top-5)",
        "",
        "```bash",
        CURL.format(k=5, name=TARGET, api=api),
        "```",
        "",
        "Respuesta:",
        "",
        "```json",
        json.dumps(top5, indent=2, ensure_ascii=False),
        "```",
        "",
        "_Comentario:_",
        "",
        "### Paso 3 — Lectura de los chunks devueltos",
        "",
        "| # | Chunk | Presupuesto | Sector | Distancia | ¿Relevante para Casa Castaño? |",
        "|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(top5["results"], start=1):
        lines.append(
            f"| {i} | {label(r)} | {budget_of(r)} | {sector_of(r)} | {r['distance']:.4f} | |"
        )
    w = spread(wide)
    lines += [
        "",
        "---",
        "",
        "### Evidencia extra para el diagnóstico",
        "",
        f"**Las 50 distancias de la transcripción** ({len(wide['results'])} chunks devueltos): "
        f"mínima {w['min']:.4f}, máxima {w['max']:.4f}, rango {w['range']:.4f}, "
        f"del 1.º al 5.º {w['gap_1_to_5']:.4f}.",
        "",
        "```bash",
        CURL.format(k=50, name=TARGET, api=api),
        "```",
        "",
        "Presupuestos distintos entre los 5 primeros: "
        f"{len({budget_of(r) for r in top5['results']})}.",
        "",
        "**Las otras dos transcripciones (top-5):**",
        "",
    ]
    for name, body in others.items():
        s = spread(body)
        lines.append(f"- `{name}` (del 1.º al 5.º {s['gap_1_to_5']:.4f}):")
        for r in body["results"]:
            lines.append(f"  - {label(r)} · {sector_of(r)} · {r['distance']:.4f}")
    s = spread(manual)
    lines += [
        "",
        "**Una consulta corta escrita a mano, en inglés como el corpus** "
        f"(del 1.º al 5.º {s['gap_1_to_5']:.4f}):",
        "",
        f"> {MANUAL_QUERY}",
        "",
    ]
    for r in manual["results"]:
        lines.append(f"- {label(r)} · {sector_of(r)} · {r['distance']:.4f} · {first_line(r['content'], 80)}")
    lines.append("")
    OUT_MD.write_text("\n".join(lines))

    print("\n".join(lines))
    print(f"\nEscrito: {OUT_MD.relative_to(ROOT)} y {OUT_JSON.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
