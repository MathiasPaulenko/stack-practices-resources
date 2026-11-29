# Motores de workflows — Recursos companion

Proyecto companion de la [receta de motores de workflow](https://stackpractices.com/es/recipes/workflow-engine/) en StackPractices — un workflow de pedido en Temporal con compensación, un registro de versiones independiente y una máquina de estados en Python.

## Contenido

- `order-workflow.ts` — workflow Temporal: email → cobro → envío, con `refundPayment` como compensación cuando el envío falla. Las activities van con reintentos y timeout de 30 s.
- `activities.ts` — implementaciones stub de las activities; reemplázalas con tus integraciones reales.
- `workflow-registry.ts` — registro de versiones ejecutable que migra el estado guardado entre definiciones de workflow (`npm start` muestra una migración v1.0.0 → v1.1.0).
- `order-state-machine.py` — máquina de estados ligera para procesos de un solo servicio (`pip install transitions`, luego `python order-state-machine.py`).
- `package.json` — dependencias y scripts.

## Uso

```bash
npm install
npm start               # ejecuta la demo de migración del registro
```

El workflow de Temporal necesita un servidor Temporal y un worker para ejecutarse — el archivo es la definición del workflow; regístralo en un worker (`Worker.create({ workflowsPath: require.resolve('./order-workflow') })`) al integrarlo en un servicio real.
