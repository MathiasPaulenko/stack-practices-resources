# Rebase interactivo de Git — Demo de práctica

Código complementario de la receta de StackPractices:
https://stackpractices.com/es/recipes/git-rebase-interactive-tutorial/

## Qué contiene

| Archivo | Propósito |
|---|---|
| `demo.sh` | Construye un repo git de juguete (`rebase-demo/`) con el mismo historial desordenado de la receta y muestra el plan de reescritura. |
| `run-lab.sh` | Ejecuta los escenarios de reescritura, conflicto, recuperación, gate de tests con `exec` y autosquash en repos temporales. Regenera todos los transcripts. |
| `transcript-main.txt` | Evidencia completa del antes/después de la reescritura principal: split, squash, drop, reword y `range-diff`. |
| `transcript-recovery.txt` | Muestra por qué `ORIG_HEAD` no basta después de un split que usa `git reset HEAD^`, y cómo recuperar con el reflog. |
| `transcript-conflict.txt` | Conflicto real por reordenación, `git rebase --show-current-patch`, marcadores de conflicto y `--abort`. |
| `transcript-exec.txt` | Gate de tests con `exec` deteniendo la reproducción cuando un commit intermedio rompe la comprobación. |
| `transcript-autosquash.txt` | Todo list de autosquash e historial final para fixup normal, `--fixup=amend:` y `--fixup=reword:`. |

## Práctica manual

1. Ejecuta `./demo.sh` — crea `rebase-demo/` con este historial:

```text
Fix typo in endpoint
Add debug logging
WIP: endpoint tests
WIP: endpoint validation
Add user model and API endpoints
Initial project skeleton
```

2. Haz `cd rebase-demo` y ejecuta `git rebase -i HEAD~5`.
3. Usa el plan de todo list que imprime el script:
   - `edit` en el commit combinado de modelo/API, luego divídelo con `git reset HEAD^` y dos commits.
   - `squash` en los dos commits WIP del endpoint para fusionarlos con la parte del endpoint.
   - `drop` en el commit de depuración.
   - `reword` en el último commit como `Rename endpoint id parameter`.
4. Inspecciona la reescritura con `git range-diff <base> <punta-vieja> <punta-nueva>` antes de hacer force-push de una rama real.
5. `./demo.sh --cleanup` elimina el repo de práctica.

## Regenerar la evidencia

```bash
./run-lab.sh
```

El script construye repos temporales, ejecuta los escenarios de verdad, elimina los repos y reescribe los cinco archivos `transcript-*.txt` en este directorio. Las fechas están fijadas para que el ejercicio sea repetible.

Requisitos: git 2.32+ (para `--fixup=amend:` / `--fixup=reword:`), bash.
