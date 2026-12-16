# Patrón MVC — Código complementario

Ejemplos ejecutables de Modelo-Vista-Controlador y experimentos de sincronización. Fuente:
<https://stackpractices.com/es/patterns/mvc-pattern/>

## Archivos

| Archivo | Qué muestra |
| --- | --- |
| `mvc.py` | MVC de modelo activo en Python: una mutación actualiza dos vistas mediante suscriptores |
| `mvc.js` | La misma implementación de modelo activo en JavaScript plano |
| `UserMvc.java` | La misma implementación de modelo activo en Java |
| `experiments/passive_web_flow.py` | MVC web pasivo: el controlador actualiza el modelo y después elige el render |
| `experiments/active_flow.js` | Flujo activo instrumentado con `controller.update`, `model.change`, `model.notify` y dos renders de vista |
| `experiments/notification_flood.js` | Cuenta renders después de 1.000 actualizaciones del modelo con vistas naive y batching |
| `experiments/burst_scaling.js` | Repite el conteo con las actualizaciones repartidas en 1, 10, 100 o 1.000 ráfagas síncronas; los renders con batching escalan con las ráfagas, no con las actualizaciones |
| `experiments/flood_visual.js` | Demo en vivo y pausada de los contadores del flood para verla en terminal o grabarla; `--lang es` cambia las etiquetas |
| `layer_placement.py` | Ejemplo antes/después de validación duplicada entre interfaces y movida después al modelo |
| `run_all.py` | Regenera todos los outputs en `outputs/` |
| `tests/test_companion.py` | Ejecuta los ejemplos y comprueba su output exacto |

## Ejecutar

```bash
python mvc.py
node mvc.js
java UserMvc.java
python experiments/passive_web_flow.py
node experiments/active_flow.js
node experiments/notification_flood.js
node experiments/burst_scaling.js
node experiments/flood_visual.js
python layer_placement.py
```

Regenera los archivos de evidencia:

```bash
python run_all.py
```

Ejecuta la suite de tests:

```bash
python -m unittest discover -s tests -v
```

La suite espera Python, Node.js y un JDK 11+ en `PATH`. Las clases Java se compilan en un directorio temporal, así que el repositorio no acumula archivos `.class`.

## Outputs

- `outputs/active-python.txt`, `outputs/active-node.txt` y `outputs/active-java.txt` muestran la misma mutación renderizada por dos vistas en tres lenguajes.
- `outputs/passive-flow-python.txt` muestra el flujo pasivo de request/response.
- `outputs/active-flow-node.txt` muestra el flujo activo con observadores.
- `outputs/notification-flood-node.csv` contiene los conteos de renders usados en la página.
- `outputs/burst-scaling-node.csv` muestra que los renders con batching crecen con el número de ráfagas síncronas, no con el número de actualizaciones.
- `outputs/layer-placement-python.txt` muestra la duplicación corregida cuando la normalización del email se mueve al modelo.
