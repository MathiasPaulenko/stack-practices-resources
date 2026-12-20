# Patrón Saga — Archivos complementarios

Implementaciones ejecutables de saga orquestada en tres lenguajes. Cada una
corre el mismo flujo de reserva de viaje del artículo — reservar vuelo, reservar
hotel, cobrar el pago — donde el paso de pago siempre falla para que puedas ver
las transacciones compensatorias deshaciendo los pasos completados en orden
inverso.

Artículo origen: <https://stackpractices.com/es/patterns/saga-pattern/>

Las variantes de `extras/` cubren las dos necesidades de producción que un
orquestador mínimo en memoria deja fuera: coreografía dirigida por eventos y
estado de saga persistido con recuperación tras caída. Ambas se consolidaron
desde el companion retirado de la receta de saga e incluyen tests ejecutables.

## Archivos

| Archivo | Lenguaje | Notas |
|---------|----------|-------|
| `saga_orchestrator.py` | Python 3.8+ | `SagaOrchestrator` guarda los pasos completados y los recorre hacia atrás ejecutando `compensation` ante un fallo |
| `sagaOrchestrator.mjs` | Node.js 18+ | `execute`/`rollback` async, soporta acciones y compensaciones asíncronas |
| `SagaOrchestrator.java` | Java 11+ | pasos basados en `Consumer`; `main` corre la demo de reserva |
| `extras/choreography/saga_choreography.mjs` | Node.js 20+ | bus de eventos autocontenido con servicios de orden, inventario y pago; sin broker externo |
| `extras/choreography/saga_choreography.test.mjs` | Node.js 20+ | cobertura con `node:test` del camino feliz y de la compensación por pago fallido |
| `extras/persistent-orchestrator/persistent_saga.py` | Python 3.10+ | estado de saga en sqlite, auditoría por paso, compensación inversa y reanudación tras caída |
| `extras/persistent-orchestrator/test_persistent_saga.py` | Python 3.10+ | suite unittest para éxito, orden de compensación y recuperación tras caída |
| `extras/persistent-orchestrator/postgres-schema.sql` | PostgreSQL 14+ | esquema de referencia `saga_state`/`saga_steps` con forma de producción |

## Ejecutar

```bash
python saga_orchestrator.py            # sin dependencias
node sagaOrchestrator.mjs              # sin dependencias
javac SagaOrchestrator.java && java SagaOrchestrator

node extras/choreography/saga_choreography.mjs
node --test extras/choreography/saga_choreography.test.mjs
python extras/persistent-orchestrator/persistent_saga.py
cd extras/persistent-orchestrator && python -m unittest test_persistent_saga -v
```

Cada demo básica imprime el camino feliz de `reserve_flight` y `reserve_hotel`,
luego el fallo de `charge_payment` y las compensaciones corriendo en reversa
(`cancelHotel` → `cancelFlight`). La demo de coreografía imprime la cadena de
eventos y el orden de compensación; la demo persistente no deja archivo de base
de datos detrás.

## Para producción

Una lista de pasos en memoria lo pierde todo si el proceso muere a media saga.
En producción quieres un log de saga persistido y timeouts por paso — o un
framework que te dé ambos:

- **Temporal / Cadence**: workflows durables con manejadores de compensación
- **Axon Framework, Eventuate Tram** (Java): orquestación de sagas sobre mensajería
- **MassTransit** (.NET): máquinas de estado de saga con correlación de mensajes
- **AWS Step Functions**: los bloques `Catch` actúan como compensaciones
