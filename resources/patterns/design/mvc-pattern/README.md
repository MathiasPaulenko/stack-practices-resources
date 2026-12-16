# MVC Pattern — Companion Code

Runnable Model-View-Controller examples and synchronization experiments. Source:
<https://stackpractices.com/patterns/mvc-pattern/>

## Files

| File | What it shows |
| --- | --- |
| `mvc.py` | Active-model MVC in Python: one mutation updates two views through subscribers |
| `mvc.js` | The same active-model implementation in vanilla JavaScript |
| `UserMvc.java` | The same active-model implementation in Java |
| `experiments/passive_web_flow.py` | Passive web MVC: the controller updates the model and then chooses the render |
| `experiments/active_flow.js` | Instrumented active flow showing `controller.update`, `model.change`, `model.notify`, and two view renders |
| `experiments/notification_flood.js` | Counts renders after 1,000 model updates with naive and batched views |
| `experiments/burst_scaling.js` | Repeats the count with updates split into 1, 10, 100, or 1,000 synchronous bursts; batched renders scale with bursts, not updates |
| `experiments/flood_visual.js` | Paced live demo of the flood counters for terminal watching or recording; `--lang es` switches the labels |
| `layer_placement.py` | Small before/after example showing validation duplicated across interfaces, then moved into the model |
| `run_all.py` | Regenerates every output in `outputs/` |
| `tests/test_companion.py` | Executes the examples and checks their exact output |

## Run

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

Regenerate the evidence files:

```bash
python run_all.py
```

Run the test suite:

```bash
python -m unittest discover -s tests -v
```

The suite expects Python, Node.js, and a JDK 11+ on `PATH`. Java classes are compiled into a temporary directory, so the repository does not collect `.class` files.

## Outputs

- `outputs/active-python.txt`, `outputs/active-node.txt`, and `outputs/active-java.txt` show the same mutation rendered by two views in three languages.
- `outputs/passive-flow-python.txt` shows the passive request/response flow.
- `outputs/active-flow-node.txt` shows the active observer flow.
- `outputs/notification-flood-node.csv` contains the render counts used on the page.
- `outputs/burst-scaling-node.csv` shows that batched renders grow with the number of synchronous bursts, not with the number of updates.
- `outputs/layer-placement-python.txt` shows the duplication fixed when email normalization moves into the model.
