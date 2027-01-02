# Guía Completa de Indexación en MongoDB — Laboratorio medido

Evidencia companion de:
<https://stackpractices.com/es/guides/complete-guide-mongodb-indexing/>

Este repositorio no se limita a mostrar sintaxis de índices. `mongodb_lab.py` levanta un contenedor desechable de MongoDB 8.0, siembra colecciones deterministas, ejecuta experimentos del planner, mide coste de escritura, exporta JSON/CSV, renderiza gráficos y verifica el resultado con oráculos pytest.

## Requisitos

- Docker con permiso para descargar y ejecutar `mongo:8.0`
- Python 3.11+
- No hace falta instalar un servidor MongoDB ni mongosh para el laboratorio Python

Instala las dependencias:

```bash
python -m pip install -r requirements.txt
```

## Ejecutarlo todo

```bash
python run_all.py
```

Una corrida completa usa 80.000 pedidos para el experimento ESR y 100.000 inserts más 50.000 updates de campos indexados por ronda de benchmark. Termina con `all steps passed` cuando el laboratorio y los oráculos pasan.

Opciones útiles durante iteraciones:

```bash
python run_all.py --documents 10000 --rounds 1 --skip-tests
python -m pytest tests -q
```

El comando reducido es solo un smoke test. No compares sus tiempos de escritura con el dataset canónico: las corridas cortas quedan dominadas por ruido del cliente y del scheduler.

## Qué midió la corrida canónica

MongoDB `8.0.40`, servidor Docker `29.10.1`, medido el `2027-01-02` con seed `20270102`:

- El orden ESR redujo claves más documentos examinados de `12.394` a `655` para la misma query paginada; el plan sin índice escaneó `80.000` documentos.
- Una proyección cubierta sin `_id` examinó `0` documentos; al añadir `_id`, la misma query tuvo que leer `4.500` documentos.
- El índice parcial solo se usó cuando el filtro garantizaba `status: "active"`; la query de email sin esa garantía cayó a `COLLSCAN`.
- MongoDB rechazó la violación compound multikey con código `171`: `cannot index parallel arrays [categories] [tags]`.
- Ocultar `status_lookup` cambió el plan de `FETCH -> IXSCAN` a `COLLSCAN`; al restaurarlo volvió el plan indexado.
- El lag de borrado TTL midió de `32,2` a `60,2` segundos en ocho grupos de expiración escalonados (mediana `46,2`s): todos los documentos esperaron a un barrido del sweeper en vez de desaparecer en su `expireAt`.
- El tamaño del índice multikey escaló con la cardinalidad del array en colecciones idénticas: `11,5` bytes por documento para arrays de un elemento, `46,3` para cinco, `165,1` para veinte. En el corpus de atributos compartido, el índice wildcard costó `90,9` bytes por documento frente a `7,4` del compound dirigido de dos claves.
- El throughput de updates de campos indexados bajó de `51.480` a `24.305` updates/s al pasar de cero a seis índices secundarios. Los inserts orientativos bajaron de `136.261` a `53.568` inserts/s, pero los vecinos con pocos índices son sensibles al ruido en este harness local. El almacenamiento de índices creció de `0,60` a `4,68` MB para la colección benchmark de 100.000 documentos.

Estas cifras son evidencia de forma en una corrida local de Docker, no capacidad de producción. Dataset, medianas, rondas, caveats y filas crudas están versionados en `outputs/`.

## Archivos

| Archivo | Propósito |
| --- | --- |
| `mongodb_lab.py` | Ciclo Docker, seeds deterministas, experimentos del planner y benchmark de escritura |
| `run_all.py` | Reproducción en un comando: laboratorio, gráficos, resúmenes y oráculos pytest |
| `make_charts.py` | SVG localizados desktop/móvil derivados solo de outputs medidos |
| `summarize_outputs.py` | Excerpts de texto compactos usados inline en la guía |
| `tests/test_output_contract.py` | Oráculos de etapas del planner, cobertura, partial, multikey, hideIndex, lag de borrado TTL, datasets y gráficos |
| `indexes.js` | Patrones copiables de creación de índices para una base MongoDB de pruebas |
| `explain_plan.js` | Helper mongosh para leer etapas anidadas y executionStats |
| `index_audit.js` | `$indexStats`, tamaños y comandos de hide-before-drop |
| `workload-shape.example.json` | Ejemplo de forma filter/sort/projection/limit que conviene capturar antes de elegir índice |
| `examples/` | Snippets copiables independientes para la query ESR, la proyección cubierta, el predicado partial y el ensayo hide-before-drop |
| `outputs/` | JSON medido, CSV, excerpts de texto y gráficos SVG canónicos |

## Notas de reproducción

- El contenedor es efímero, escucha solo en localhost en un puerto libre aleatorio y se elimina al salir.
- `methodology.json` congela fecha de medición y versiones. No tiene un timestamp volátil `generatedAt` a propósito.
- Los tiempos son medianas de cinco rondas por configuración. Pueden cambiar en otra máquina; los oráculos de etapas del planner son la parte estable de la evidencia.
- El benchmark actualiza campos indexados buscando por `_id`. Es deliberado: filtrar por un campo no indexado mediría scans de colección, no mantenimiento de índices.
- El experimento TTL sondea cada 2 segundos hasta 180 segundos mientras el monitor barre los documentos expirados. Es el experimento más lento de la corrida; `--skip-ttl` lo omite para iterar más rápido.
- Los SVG se generan en inglés y español, en variante desktop y móvil, a partir de la misma corrida medida.
