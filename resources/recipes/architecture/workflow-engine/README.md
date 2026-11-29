# Workflow Engines — Companion Resources

Companion project for the [workflow engines recipe](https://stackpractices.com/recipes/workflow-engine/) on StackPractices — a Temporal order workflow with compensation, a standalone version registry, and a Python state machine.

## Contents

- `order-workflow.ts` — Temporal workflow: email → charge → ship, with `refundPayment` as compensation when shipping fails. Activities are proxied with retries and a 30 s timeout.
- `activities.ts` — stub activity implementations; replace with real integrations.
- `workflow-registry.ts` — runnable version registry that migrates stored state across workflow definitions (`npm start` demos a v1.0.0 → v1.1.0 migration).
- `order-state-machine.py` — lightweight state machine for single-service processes (`pip install transitions`, then `python order-state-machine.py`).
- `package.json` — dependencies and start scripts.

## Usage

```bash
npm install
npm start               # runs the registry migration demo
```

The Temporal workflow needs a Temporal server and worker to execute — the file is the workflow definition; register it in a worker (`Worker.create({ workflowsPath: require.resolve('./order-workflow') })`) when wiring it into a real service.
