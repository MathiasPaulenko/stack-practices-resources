# Saga Pattern — Companion Files

Runnable orchestrated saga implementations in three languages. Each one runs
the same travel-booking flow from the article — reserve a flight, reserve a
hotel, charge the payment — where the payment step always fails so you can
watch the compensating transactions undo the completed steps in reverse order.

Source article: <https://stackpractices.com/patterns/saga-pattern/>

The `extras/` variants cover the two production concerns a minimal in-memory
orchestrator leaves out: event-driven choreography and persisted saga state
with crash recovery. Both were consolidated from the retired saga recipe
companion and include executable tests.

## Files

| File | Language | Notes |
|------|----------|-------|
| `saga_orchestrator.py` | Python 3.8+ | `SagaOrchestrator` keeps the completed steps and walks them backwards through `compensation` on failure |
| `sagaOrchestrator.mjs` | Node.js 18+ | async `execute`/`rollback`, supports async actions and compensations |
| `SagaOrchestrator.java` | Java 11+ | `Consumer`-based steps; `main` runs the booking demo |
| `extras/choreography/saga_choreography.mjs` | Node.js 20+ | self-contained event bus plus order, inventory, and payment services; no broker dependency |
| `extras/choreography/saga_choreography.test.mjs` | Node.js 20+ | `node:test` coverage for the happy path and payment-failure compensation |
| `extras/persistent-orchestrator/persistent_saga.py` | Python 3.10+ | sqlite-backed saga state, per-step audit rows, reverse compensation, and resume after a crash |
| `extras/persistent-orchestrator/test_persistent_saga.py` | Python 3.10+ | unittest suite for success, compensation order, and crash recovery |
| `extras/persistent-orchestrator/postgres-schema.sql` | PostgreSQL 14+ | production-shaped `saga_state`/`saga_steps` reference schema |

## Run

```bash
python saga_orchestrator.py            # no dependencies
node sagaOrchestrator.mjs              # no dependencies
javac SagaOrchestrator.java && java SagaOrchestrator

node extras/choreography/saga_choreography.mjs
node --test extras/choreography/saga_choreography.test.mjs
python extras/persistent-orchestrator/persistent_saga.py
cd extras/persistent-orchestrator && python -m unittest test_persistent_saga -v
```

Each basic demo prints the happy path for `reserve_flight` and `reserve_hotel`,
then the `charge_payment` failure and the compensations running in reverse
(`cancelHotel` → `cancelFlight`). The choreography demo prints the event chain
and the compensation order; the persistent demo leaves no database file behind.

## For production

An in-memory step list loses everything if the process dies mid-saga. In
production you want a persisted saga log and timeouts per step — or a framework
that gives you both:

- **Temporal / Cadence**: durable workflows with compensation handlers
- **Axon Framework, Eventuate Tram** (Java): saga orchestration over messaging
- **MassTransit** (.NET): saga state machines with message correlation
- **AWS Step Functions**: `Catch` blocks act as compensations
