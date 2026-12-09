### Paso 1 — Embeber la transcripción completa

No hay un endpoint que devuelva el vector, así que se llama al mismo módulo que usa `/embeddings/ingest` (`OpenAIEmbedder`, sesión 7):

```bash
uv run python scripts/trace_s09.py
```

```text
model:      text-embedding-3-small
dimension:  1536
norm:       1.000350
first:      0.006248
last:       0.019028
tokens:     890 (2854 caracteres, US$ 0.000018)
```

_Comentario:_ (qué representa este vector, sabiendo lo que dice la transcripción)

### Paso 2 — Búsqueda semántica (top-5)

```bash
jq -Rs '{query: ., k: 5}' examples/transcripts/02_ambiguous.txt \
  | curl -s -X POST http://localhost:8001/search -H 'Content-Type: application/json' -d @- | jq
```

Respuesta:

```json
{
  "query": "Reunión exploratoria — sin título claro todavía\nCliente: Rubén Castaño (gerente, Casa Castaño — tienda de productos gourmet)\nConsultor: equipo de estimación\nFecha: primera toma de contacto\n\n[00:00:08] Consultor: Buenas, Rubén. Cuéntame, ¿qué os ronda por la cabeza?\n\n[00:00:15] Rubén: Pues mira, es que llevamos dándole vueltas un tiempo y no sé muy bien por dónde\nempezar, por eso os hemos llamado. Tenemos la tienda física de toda la vida, la de mi padre, llevamos\ncon ella desde el noventa y dos. Conservas, vinos, aceite, esas cosas. Y claro, vemos que el mundo va\npor otro lado y que hay que dar el salto, pero no tenemos ni idea de tecnología, ¿eh?, te lo digo ya.\n\n[00:01:02] Consultor: Sin problema, para eso estamos. ¿Qué te gustaría conseguir?\n\n[00:01:09] Rubén: A ver, lo ideal sería vender por internet, eso seguro. Que la gente entre, vea los\nproductos y compre, ¿no? Pero también... mira, mi sobrina, que de esto sabe más que yo, me dice que\nlo importante hoy es fidelizar. Que un cliente que repite vale más que diez que vienen una vez. Y yo\npienso, pues igual algo de puntos, o un club, no sé, que la gente acumule y luego canjee. Eso me\ngustaría. Aunque tampoco quiero liarlo mucho al principio, ¿eh?\n\n[00:02:05] Consultor: Vale. ¿Y cómo te imaginas el día a día gestionándolo?\n\n[00:02:12] Rubén: Pues eso es lo otro. Yo necesito ver qué se vende. Un panel, algo donde yo entre\npor la mañana con el café y vea los pedidos del día, lo que más se mueve, el stock... que ahora lo\nllevo en un cuaderno, te lo juro. Mi mujer me dice que parezco del siglo pasado. Algo visual, con sus\ngráficas, para tomar decisiones. Eso lo veo clarísimo, lo del panel de control.\n\n[00:03:01] Rubén: Ah, y oye, una cosa importante: que la gente pueda pagar con tarjeta, claro. Eso es\nfundamental, que el pago sea fácil y seguro, que no se me vayan en el último paso. He oído que mucha\ngente llena el carrito y luego no paga, y eso no puede ser.\n\n[00:03:40] Consultor: Totalmente. ¿Tenéis volumen previsto, mercados, algo de eso?\n\n[00:03:47] Rubén: Uf, pues no sabría decirte. España de momento, supongo. Aunque un primo en Francia\nme dice que allí los productos españoles se venden solos, así que quién sabe, igual más adelante.\nPero no me hagas mucho caso con eso. Y mira, también pensaba... no sé si es mucho pedir, pero estaría\nbien mandar un correo cuando alguien compra, para que sepa que va su pedido. Detalles, ¿sabes? Que el\ncliente se sienta atendido como en la tienda de siempre.\n\n[00:04:35] Rubén: En fin, que tampoco quiero marearos. Que sé que esto es un mundo. Lo que necesito\nes que me digáis vosotros, que sois los que sabéis, qué se puede hacer y más o menos cuánto cuesta.\nYo de presupuestos de software ni idea, ¿eh? Decidme un número y vemos.\n\n[00:05:02] Consultor: Tranquilo, Rubén, lo recogemos y te volvemos con una propuesta. Gracias.\n",
  "k": 5,
  "search_time_ms": 975,
  "results": [
    {
      "chunk_id": 16,
      "document_id": 5,
      "chunk_type": "budget_component",
      "content": "[Project: Headless e-commerce storefront with personalized recommendations]\n[Client sector: ecommerce | Year: 2024 | Main tech: node]\n\nComponent: Product catalog API\nDescription: GraphQL catalog API with faceted search, inventory availability and multi-currency pricing backed by Elasticsearch.\nTech stack: node, graphql, elasticsearch\nComplexity: medium\nEstimated hours: 150",
      "distance": 0.6083066308342473,
      "metadata": {
        "year": 2024,
        "budget_id": "BUD-2024-005",
        "complexity": "medium",
        "component_id": "CATALOG-001",
        "client_sector": "ecommerce",
        "estimated_hours": 150,
        "main_technology": "node"
      }
    },
    {
      "chunk_id": 17,
      "document_id": 5,
      "chunk_type": "budget_component",
      "content": "[Project: Headless e-commerce storefront with personalized recommendations]\n[Client sector: ecommerce | Year: 2024 | Main tech: node]\n\nComponent: Cart and checkout service\nDescription: Stateless cart service with promotion engine, tax calculation and a checkout orchestration that integrates the payment provider.\nTech stack: node, redis, postgresql\nComplexity: high\nEstimated hours: 140",
      "distance": 0.6138080716229155,
      "metadata": {
        "year": 2024,
        "budget_id": "BUD-2024-005",
        "complexity": "high",
        "component_id": "CART-002",
        "client_sector": "ecommerce",
        "estimated_hours": 140,
        "main_technology": "node"
      }
    },
    {
      "chunk_id": 18,
      "document_id": 5,
      "chunk_type": "budget_component",
      "content": "[Project: Headless e-commerce storefront with personalized recommendations]\n[Client sector: ecommerce | Year: 2024 | Main tech: node]\n\nComponent: Personalized recommendations\nDescription: Collaborative-filtering recommendations served from a feature store and exposed as a low-latency API for product and cart pages.\nTech stack: node, redis\nComplexity: medium\nEstimated hours: 110",
      "distance": 0.6372643160961534,
      "metadata": {
        "year": 2024,
        "budget_id": "BUD-2024-005",
        "complexity": "medium",
        "component_id": "RECO-003",
        "client_sector": "ecommerce",
        "estimated_hours": 110,
        "main_technology": "node"
      }
    },
    {
      "chunk_id": 19,
      "document_id": 5,
      "chunk_type": "budget_component",
      "content": "[Project: Headless e-commerce storefront with personalized recommendations]\n[Client sector: ecommerce | Year: 2024 | Main tech: node]\n\nComponent: Storefront PWA\nDescription: Progressive web app storefront consuming the headless APIs with server-side rendering for SEO.\nTech stack: next_js, react\nComplexity: low\nEstimated hours: 60",
      "distance": 0.6387523875679575,
      "metadata": {
        "year": 2024,
        "budget_id": "BUD-2024-005",
        "complexity": "low",
        "component_id": "STORE-004",
        "client_sector": "ecommerce",
        "estimated_hours": 60,
        "main_technology": "node"
      }
    },
    {
      "chunk_id": 27,
      "document_id": 8,
      "chunk_type": "budget_component",
      "content": "[Project: Fashion returns management and resale portal]\n[Client sector: ecommerce | Year: 2023 | Main tech: dotnet]\n\nComponent: Returns portal\nDescription: Self-service returns portal with label generation, reason capture and automatic restock or resale routing.\nTech stack: dotnet, sqlserver\nComplexity: medium\nEstimated hours: 140",
      "distance": 0.6443960372171129,
      "metadata": {
        "year": 2023,
        "budget_id": "BUD-2024-008",
        "complexity": "medium",
        "component_id": "RET-001",
        "client_sector": "ecommerce",
        "estimated_hours": 140,
        "main_technology": "dotnet"
      }
    }
  ]
}
```

_Comentario:_

### Paso 3 — Lectura de los chunks devueltos

| # | Chunk | Presupuesto | Sector | Distancia | ¿Relevante para Casa Castaño? |
|---|---|---|---|---|---|
| 1 | BUD-2024-005::CATALOG-001 | BUD-2024-005 | ecommerce | 0.6083 | |
| 2 | BUD-2024-005::CART-002 | BUD-2024-005 | ecommerce | 0.6138 | |
| 3 | BUD-2024-005::RECO-003 | BUD-2024-005 | ecommerce | 0.6373 | |
| 4 | BUD-2024-005::STORE-004 | BUD-2024-005 | ecommerce | 0.6388 | |
| 5 | BUD-2024-008::RET-001 | BUD-2024-008 | ecommerce | 0.6444 | |

---

### Evidencia extra para el diagnóstico

**Las 50 distancias de la transcripción** (50 chunks devueltos): mínima 0.6083, máxima 0.7421, rango 0.1339, del 1.º al 5.º 0.0361.

```bash
jq -Rs '{query: ., k: 50}' examples/transcripts/02_ambiguous.txt \
  | curl -s -X POST http://localhost:8001/search -H 'Content-Type: application/json' -d @- | jq
```

Presupuestos distintos entre los 5 primeros: 2.

**Las otras dos transcripciones (top-5):**

- `01_clear.txt` (del 1.º al 5.º 0.0694):
  - BUD-2024-001::PSD2-002 · finance · 0.4149
  - BUD-2024-001::AUTH-001 · finance · 0.4275
  - BUD-2024-001::TXN-003 · finance · 0.4425
  - BUD-2024-001::NOTIF-004 · finance · 0.4684
  - BUD-2024-003::GATE-001 · finance · 0.4843
- `03_hard.txt` (del 1.º al 5.º 0.0983):
  - BUD-2024-009::VIDEO-003 · healthcare · 0.5175
  - BUD-2024-009::APPT-002 · healthcare · 0.5457
  - BUD-2024-009::FHIR-001 · healthcare · 0.5833
  - BUD-2024-009::CONSENT-004 · healthcare · 0.5944
  - BUD-2024-010::CARE-003 · healthcare · 0.6158

**Una consulta corta escrita a mano, en inglés como el corpus** (del 1.º al 5.º 0.0795):

> online store for a gourmet food shop with product catalog, cart and card payments, order confirmation emails, sales and stock dashboard, and a loyalty points program

- BUD-2024-005::CART-002 · ecommerce · 0.4500 · [Project: Headless e-commerce storefront with personalized recommendations] [Cli
- BUD-2024-005::CATALOG-001 · ecommerce · 0.4764 · [Project: Headless e-commerce storefront with personalized recommendations] [Cli
- BUD-2024-007::INV-003 · ecommerce · 0.5088 · [Project: Grocery delivery app with slot booking and route optimization] [Client
- BUD-2024-005::RECO-003 · ecommerce · 0.5273 · [Project: Headless e-commerce storefront with personalized recommendations] [Cli
- BUD-2024-005::STORE-004 · ecommerce · 0.5295 · [Project: Headless e-commerce storefront with personalized recommendations] [Cli
