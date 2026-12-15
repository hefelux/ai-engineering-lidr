# Búsqueda híbrida y reranking: ¿compensan?

Cuatro configuraciones de `POST /search` medidas contra un golden set de 5 consultas. Los datos están en `results.json` (el top 5 de cada consulta y configuración) y las tablas salen de `uv run python scripts/evaluate_retrieval.py`.

## Cómo se corrió

| Parámetro | Valor |
|---|---|
| Corpus | 17 presupuestos de `data/budgets_sample.json`, 60 fragmentos (uno por componente) |
| Golden set | 5 consultas en `golden_set.json`, con 2 presupuestos relevantes cada una y el motivo |
| Acierto | un resultado cuenta si su presupuesto está anotado como relevante |
| Precisión | aciertos entre los 5 primeros ÷ 5, promedio de las 5 consultas |
| Latencia | medida desde el cliente, 10 corridas por consulta (50 por configuración), sin la primera carga del modelo |
| Reranker | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` en CPU, sobre 50 candidatos |
| API | local, con Postgres de docker-compose |

```
uv run python scripts/evaluate_retrieval.py --api http://localhost:8001
```

Las consultas: Q1 banca móvil, Q2 tienda online, Q3 telemedicina con FHIR, Q4 IoT industrial y Q5 marketplace. Están en inglés, como el corpus, y por eso la columna `content_tsv` usa la configuración `'english'`.

## Resultados

| Config | Búsqueda | Reranking | Precisión en los 5 primeros | Latencia mediana (ms) | Latencia máxima (ms) |
|---|---|---|---|---|---|
| A | vectorial | no | 0,84 | 409 | 1559 |
| B | híbrida | no | 0,88 | 416 | 807 |
| C | vectorial | sí | 0,84 | 1048 | 1626 |
| D | híbrida | sí | 0,84 | 1035 | 1436 |

Precisión por consulta:

| Config | Q1 | Q2 | Q3 | Q4 | Q5 |
|---|---|---|---|---|---|
| A | 1,0 | 0,8 | 0,8 | 0,8 | 0,8 |
| B | 0,8 | 1,0 | 1,0 | 0,8 | 0,8 |
| C | 0,8 | 1,0 | 1,0 | 0,8 | 0,6 |
| D | 0,8 | 1,0 | 1,0 | 0,8 | 0,6 |

Las cuatro configuraciones aciertan casi siempre en los primeros puestos. Las diferencias están en los últimos:

- Q2 y Q3: la híbrida saca el portal de devoluciones (`RET-001`) y los ensayos clínicos (`EDC-001`) y pone la tienda con recomendaciones (`RECO-003`) y el monitoreo remoto de pacientes (`CARE-003`). Los suben las palabras que comparten con la consulta: "product" y "cart" en Q2, "patient" en Q3.
- Q1: la híbrida trae la migración de un core bancario (`MONO-001`). En la búsqueda por palabras sale primera, porque comparte siete palabras con la consulta ("bank", "customer", "transfer", "balance", "API", "open" y "secure"), pero no sirve para estimar una app de banca móvil.
- Q4: la híbrida trae el monitoreo remoto de pacientes (`CARE-003`) por "dashboard" y "data".
- Q5: el reranking sube al tercer puesto el "Product list" del MVP de tienda (`MVP-002`), que no está anotado como relevante, y deja afuera el motor de pagos a vendedores (`PAYOUT-003`), que sí lo está.

La mediana de A es casi toda la llamada a OpenAI para vectorizar la consulta (unos 330 ms de mediana). La búsqueda por palabras tarda 0,5 ms dentro de Postgres (`EXPLAIN ANALYZE` con Q1), por eso A y B quedan prácticamente iguales. El cross-encoder tarda unos 600 ms por consulta (mediana de 594 ms en las últimas 100 líneas `reranker_scored` del log). La llamada a OpenAI varía mucho de una vez a otra (entre 318 y 474 ms en 6 llamadas seguidas con Q1), y con ella las latencias máximas. Con 3 corridas por consulta la diferencia entre A y B cambiaba de signo de una medición a otra, y por eso se usan 10.

## Conclusiones

Usaría la configuración B, búsqueda híbrida sin reranking. Fue la que más acertó: 22 de 25 resultados relevantes (0,88), contra 21 de 25 (0,84) de las otras tres. Y no se nota en el tiempo: la búsqueda por palabras tarda menos de 1 ms dentro de Postgres, y las dos quedan en unos 0,41 segundos por consulta, que son casi todos la llamada a OpenAI para vectorizar la consulta. Esa búsqueda ayudó cuando la consulta y el fragmento comparten palabras del dominio, como "product" y "cart" en la tienda online o "patient" en telemedicina. Pero también trae fragmentos que comparten muchas palabras sin servir: en la consulta de banca móvil, la migración de un core bancario salió primera en la búsqueda por palabras porque repite "bank", "customer" y "transfer". El reranking no justifica su latencia en este caso. Sobre la vectorial mejoró dos consultas y empeoró otras dos, y el promedio quedó igual. Sobre la híbrida no mejoró ninguna y empeoró la del marketplace. En cambio, sube el tiempo por consulta de unos 0,4 a 1,0 segundos, porque el modelo tarda unos 600 ms en volver a ordenar los 50 fragmentos que recibe. Como la base tiene solo 60 fragmentos, eso es reordenar casi todo, y el reranker tiene poco que aportar. Lo volvería a medir si la base creciera a cientos de presupuestos. Igual, son solo 5 consultas y la diferencia entre B y las demás es un solo resultado, así que lo tomo como una tendencia y no como algo demostrado.
