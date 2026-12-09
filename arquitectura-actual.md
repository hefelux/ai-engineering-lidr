# Diagnóstico arquitectónico — Sesión 09 (pre-work)

Estimador de Hernán Feliu (`estimador-cag/`), rama `session-09`, sobre el estado de `session-08` (a58aed9). Las observaciones van en español; los comandos, payloads y nombres de campo, en inglés.

---

## 1. Diagrama de la arquitectura actual

Lo implementado termina en `POST /search`: devuelve los chunks más cercanos y ahí se corta. Nada conecta esa búsqueda con la generación de la estimación, que sigue siendo el CAG de las sesiones 2 a 5.

En este repo no hay carpetas con los nombres del curso. Todo vive en `estimador-cag/`. Lo que el curso llama `ingest/` es `POST /embeddings/ingest` (`app/embedding_pipeline/router.py`), `embedding_pipeline/` es el chunker y el embedder de la sesión 7, y `storage/` es `app/db.py`, los modelos SQLAlchemy (`app/embedding_pipeline/models.py`) y la migración de Alembic.

```mermaid
flowchart TB
    subgraph FE["Frontend"]
        ST["streamlit_app.py<br/>chat con memoria y adjuntos"]
    end

    subgraph BE["Backend de negocio"]
        NB["(no existe en este repo)"]
    end

    subgraph AI["Servicio IA · FastAPI (app/main.py)"]
        direction TB
        CAG["Estimación CAG · sesiones 2 a 5<br/>POST /api/v1/estimate<br/>POST /sessions · GET /sessions/{session_id}<br/>POST /sessions/{session_id}/estimate"]
        HEA["GET /health"]
        subgraph RET["Recuperación · sesiones 7 y 8"]
            ING["POST /embeddings/ingest<br/>(ingest)"]
            SRCH["POST /search<br/>top-k por coseno, sin umbral ni filtros"]
            subgraph EP["embedding_pipeline/"]
                CH["chunker.py<br/>JSONStructuralChunker"]
                EM["embedder.py<br/>OpenAIEmbedder · text-embedding-3-small"]
            end
            subgraph STO["storage"]
                DB["db.py · models.py · alembic/<br/>documents y chunks"]
            end
        end
        END_(["FIN DE LO IMPLEMENTADO:<br/>/search devuelve chunks y nadie los usa.<br/>Una transcripción entra por el CAG<br/>y nunca llega a /search"])
    end

    PG[("Postgres 16 + pgvector<br/>vector(1536), sin índice vectorial<br/>GIN sobre metadata")]
    OAI[["API de embeddings de OpenAI"]]
    LLM[["Proveedor LLM<br/>(LLM_PROVIDER / LLM_MODEL)"]]

    ST -->|"transcripción + adjuntos"| CAG
    CAG -->|"system prompt CAG + transcripción"| LLM
    ING -->|"1. corta el presupuesto"| CH
    ING -->|"2. vectoriza los chunks"| EM
    ING -->|"3. guarda document + chunks en una transacción"| DB
    EM -->|"textos, en lotes de hasta 100"| OAI
    SRCH -->|"query"| EM
    SRCH -->|"ORDER BY embedding <=> q LIMIT k"| DB
    DB --- PG
    SRCH -.-> END_
```

---

## 2. Trace anotado de `02_ambiguous.txt`

> Los comandos se corren desde `estimador-cag/` con la API en `http://localhost:8001`. La respuesta completa de
> cada llamada está en `estimador-cag/examples/trace_02_ambiguous.json`.

### Paso 1 — Embeber la transcripción completa

No hay un endpoint que devuelva el vector, así que se llama al mismo módulo que usa `/embeddings/ingest` (`OpenAIEmbedder`, sesión 7):

```bash
uv run python scripts/trace_s09.py --api http://localhost:8001
```

```text
model:      text-embedding-3-small
dimension:  1536
norm:       1.000350
first:      0.006248
last:       0.019028
tokens:     890 (2854 caracteres, US$ 0.000018)
```

_Comentario:_ Es un solo vector de 1536 números para toda la reunión (la norma da 1 porque el modelo lo entrega normalizado). Rubén habla de la tienda del padre, de puntos, de un panel, del pago con tarjeta, de correos y del primo en Francia, así que el vector es una mezcla de todo eso y no apunta con fuerza a ninguna necesidad concreta.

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

_Comentario:_ Los cinco son de `ecommerce`, que está bien, pero el más cercano queda a 0.608 (con `01_clear.txt` el primero queda a 0.415) y entre el 1.º y el 5.º hay solo 0.036. Lo que sirve y lo que no sirve llegan casi a la misma distancia: el portal de devoluciones entra pegado al catálogo.

### Paso 3 — Lectura de los chunks devueltos

| # | Chunk | Presupuesto | Sector | Distancia | ¿Relevante para Casa Castaño? |
|---|---|---|---|---|---|
| 1 | BUD-2024-005::CATALOG-001 | BUD-2024-005 | ecommerce | 0.6083 | Sí, en parte. Rubén quiere que la gente vea los productos, pero esto es una API GraphQL con Elasticsearch y multimoneda, mucho más de lo que pide una tienda gourmet que empieza. |
| 2 | BUD-2024-005::CART-002 | BUD-2024-005 | ecommerce | 0.6138 | Sí. Carrito y checkout con el proveedor de pago, justo lo que le preocupa (que no se vayan en el último paso). El motor de promociones sobra. |
| 3 | BUD-2024-005::RECO-003 | BUD-2024-005 | ecommerce | 0.6373 | No. Nadie pidió recomendaciones personalizadas. |
| 4 | BUD-2024-005::STORE-004 | BUD-2024-005 | ecommerce | 0.6388 | En parte. Hace falta una web de tienda, pero no una PWA headless con SSR. |
| 5 | BUD-2024-008::RET-001 | BUD-2024-008 | ecommerce | 0.6444 | No. Es un portal de devoluciones de moda; Rubén no habló de devoluciones. |

Lo que no aparece: el panel de ventas y stock (`BUD-2024-003::DASH-004` queda en el puesto 12 con k=50), los correos de pedido (`BUD-2024-017::MVP-005`, puesto 20) y la fidelización, que no existe en el corpus (ningún presupuesto habla de loyalty ni de rewards). El MVP `BUD-2024-017` (160 horas, más cerca del tamaño de Casa Castaño que las 460 de `BUD-2024-005`) se queda fuera del top 5: sus chunks están en los puestos 7, 8, 9 y 11. Con k=50 las distancias van de 0.608 a 0.742 (el comando está en `estimador-cag/examples/trace_02_ambiguous.md` y la respuesta en `trace_02_ambiguous.json`).


---

## 3. Diagnóstico: cinco fallos identificados

### Fallo 1 — La transcripción entera se usa como consulta
- **Problema observado:** el vector del paso 1 mezcla seis temas y el mejor resultado del paso 2 queda a 0.608. Una consulta corta con lo mismo que pide Rubén baja a 0.450, y `01_clear.txt`, también en español pero ordenada, llega a 0.415. El problema no es el idioma, es la charla.
- **Causa probable:** `/search` vectoriza el texto tal como llega. No hay ningún paso que saque de la reunión qué se pide.
- **Propuesta de solución:** una etapa de reformulación antes de buscar, que convierta la transcripción en una lista corta de necesidades (tienda, pago, panel, correos, fidelización) con el sector.

### Fallo 2 — Siempre devuelve k resultados, aunque no sirvan
- **Problema observado:** `BUD-2024-008::RET-001` (devoluciones de moda) entra 5.º a 0.644, a solo 0.036 del primero. Para la fidelización no hay nada en el corpus y la respuesta no lo dice.
- **Causa probable:** la consulta es `ORDER BY embedding <=> q LIMIT k`, sin distancia máxima ni aviso de que no hay precedentes.
- **Propuesta de solución:** un umbral de distancia con soft-fail: si nada lo pasa, devolver "sin precedentes" para esa necesidad en vez de rellenar.

### Fallo 3 — Un presupuesto acapara el top 5 y otras necesidades se pierden
- **Problema observado:** 4 de los 5 chunks son de `BUD-2024-005`. El panel (`DASH-004`) está en el puesto 12 y los correos (`MVP-005`) en el 20, así que con k=5 no llegan.
- **Causa probable:** una sola búsqueda para todo y un top-k que no mira de qué presupuesto viene cada chunk.
- **Propuesta de solución:** una búsqueda por cada necesidad que salga de la reformulación y un tope de chunks por presupuesto al juntar los resultados.

### Fallo 4 — La metadata existe pero la búsqueda no la usa
- **Problema observado:** con k=50 se cuelan chunks de healthcare (puesto 10), finance (12) e industrial (14) entre los de ecommerce, por delante de `MVP-003` (11) y `MVP-005` (20). Tampoco se puede pedir proyectos de un tamaño parecido: el MVP de 160 horas queda detrás del proyecto de 460.
- **Causa probable:** `SearchRequest` solo acepta `query` y `k`. El índice GIN sobre `metadata` está creado pero ninguna consulta lo usa.
- **Propuesta de solución:** filtros por `client_sector` (y más adelante por tamaño) que lleguen desde la reformulación.

### Fallo 5 — Los chunks recuperados no llegan a la estimación
- **Problema observado:** el trace termina en el paso 3 con una lista de chunks. No hay ninguna llamada que los use: `/api/v1/estimate` y `/sessions/{id}/estimate` siguen estimando solo con el prompt CAG.
- **Causa probable:** falta todo lo que va después de recuperar: armar el contexto con los chunks y generar con ellos.
- **Propuesta de solución:** un ensamblador de contexto (cada chunk con su `budget_id` y sus horas) y una generación que estime apoyándose en esos precedentes y los cite.

### Otros
- Nadie marca lo que el cliente no definió: volumen, mercado ("España de momento… igual Francia") ni alcance ("tampoco quiero liarlo mucho"). Ningún paso lo convierte en preguntas para la siguiente reunión.
- No hay endpoint que devuelva el vector de un texto; para el paso 1 hubo que llamar directamente al módulo `OpenAIEmbedder`.
- `chunks` no tiene índice vectorial. Con 60 filas no se nota, pero con un corpus real sí.


---

## 4. Propuesta de evolución arquitectónica

Lo nuevo va en verde y con la palabra NUEVO. Lo que ya existe y tiene que cambiar va en amarillo con la palabra CAMBIA. Lo que queda igual, en gris.

```mermaid
flowchart TB
    subgraph FE["Frontend"]
        ST["CAMBIA: streamlit_app.py<br/>llama al endpoint nuevo"]
    end

    subgraph BE["Backend de negocio"]
        NB["(sigue sin existir en este repo)"]
    end

    subgraph AI["Servicio IA · FastAPI (app/main.py)"]
        direction TB
        ORQ["NUEVO: POST /sessions/{session_id}/estimate-rag<br/>orquestador"]
        REF["NUEVO: Reformulador<br/>transcripción a necesidades + sector + huecos"]
        CAG["Estimación CAG · sesiones 2 a 5<br/>POST /api/v1/estimate<br/>POST /sessions · GET /sessions/{session_id}<br/>POST /sessions/{session_id}/estimate"]
        HEA["GET /health"]
        subgraph RET["Recuperación · sesiones 7 y 8"]
            BUS["NUEVO: Búsqueda por necesidad<br/>filtro client_sector · umbral · tope por presupuesto"]
            ING["POST /embeddings/ingest<br/>(ingest)"]
            SRCH["CAMBIA: POST /search<br/>top-k por coseno + filtro por metadata"]
            subgraph EP["embedding_pipeline/"]
                CH["chunker.py<br/>JSONStructuralChunker"]
                EM["embedder.py<br/>OpenAIEmbedder · text-embedding-3-small"]
            end
            subgraph STO["storage"]
                DB["db.py · models.py · alembic/<br/>documents y chunks"]
            end
        end
        ENS["NUEVO: Ensamblador de contexto<br/>chunks con budget_id y horas"]
        GEN["NUEVO: Generación con citas<br/>estimación + precedentes usados"]
        HUE["NUEVO: Preguntas pendientes<br/>huecos sin precedente o sin definir"]
    end

    PG[("Postgres 16 + pgvector")]
    OAI[["API de embeddings de OpenAI"]]
    LLM[["Proveedor LLM"]]

    ST -->|"transcripción"| ORQ
    ST -.->|"sigue disponible"| CAG
    ORQ -->|"transcripción"| REF
    REF -->|"necesidades en inglés + sector"| BUS
    BUS -->|"una consulta por necesidad + client_sector"| SRCH
    ING -->|"1. corta el presupuesto"| CH
    ING -->|"2. vectoriza los chunks"| EM
    ING -->|"3. guarda document + chunks en una transacción"| DB
    EM -->|"textos, en lotes de hasta 100"| OAI
    SRCH -->|"query"| EM
    SRCH -->|"ORDER BY embedding <=> q LIMIT k"| DB
    DB --- PG
    BUS -->|"chunks que pasan el umbral"| ENS
    BUS -->|"necesidades sin precedente"| HUE
    REF -->|"volumen, mercado y alcance sin definir"| HUE
    ENS -->|"contexto con fuentes"| GEN
    REF --> LLM
    GEN --> LLM
    CAG --> LLM
    GEN -->|"estimación + citas"| ORQ
    HUE -->|"preguntas para el cliente"| ORQ
    ORQ -->|"respuesta"| ST

    classDef nuevo fill:#d4f7d4,stroke:#2e7d32,stroke-width:2px
    classDef viejo fill:#eeeeee,stroke:#999999
    classDef cambia fill:#fff3c4,stroke:#b8860b,stroke-width:2px
    class ORQ,REF,BUS,ENS,GEN,HUE nuevo
    class NB,CAG,HEA,ING,CH,EM,DB viejo
    class ST,SRCH cambia
```

El **reformulador** lee la transcripción y devuelve una lista corta de necesidades en el idioma del corpus, el sector y lo que el cliente dejó sin definir.
La **búsqueda por necesidad** hace una consulta por cada necesidad con filtro de sector, descarta lo que no pasa el umbral y limita los chunks por presupuesto.
Lo que queda va al **ensamblador**, que arma el contexto con cada chunk, su `budget_id` y sus horas.
La **generación** estima con ese contexto y cita los precedentes que usó.
Las necesidades sin precedente (la fidelización) y los huecos (volumen, Francia) van a **preguntas pendientes** en vez de inventarse.
El **orquestador** une todo detrás de un endpoint nuevo y deja el CAG actual como está.
La pieza que atacaría primero es el reformulador: en el trace, con la misma búsqueda y solo cambiando la entrada, la distancia baja de 0.608 a 0.450.
Si la entrada no mejora, el umbral y los filtros trabajan sobre resultados malos.
