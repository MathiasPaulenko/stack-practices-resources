# Workflows reutilizables de GitHub Actions — contrato verificado

Código companion de la recipe de StackPractices:
https://stackpractices.com/es/recipes/github-actions-reusable-workflows/

Este companion no es un catálogo de ejemplos parecidos a la documentación. Es un laboratorio pequeño del contrato: el workflow reusable de Node CI es ejecutable, el repositorio caller es independiente y los casos límite se prueban contra runs reales de GitHub Actions.

## Artefactos canónicos

| Archivo | Propósito |
|---|---|
| `.github/workflows/reusable-node-ci.yml` | Contrato reusable de Node CI con inputs tipados, un secret obligatorio, permissions reducidos y dos outputs de workflow |
| `.github/workflows/caller-ci.yml` | Caller cross-repository fijado al SHA de commit verificado |
| `fixture/` | Proyecto npm mínimo usado por el repositorio caller |

El workflow reusable también existe en la raíz del repositorio como `.github/workflows/contract-node-ci.yml`. GitHub Actions solo ejecuta workflows desde esa ubicación. La copia del recurso es byte a byte idéntica y es el artefacto canónico que copia la recipe.

## Probes del contrato

Los archivos de `harness/` definen los escenarios del lado caller usados para verificar comportamientos que la prosa suele describir sin evidencia:

| Escenario | Pregunta |
|---|---|
| `contract-happy-path.yml` | ¿Inputs, secrets, outputs, contexto de checkout y URLs de artifacts cruzan la frontera como documenta GitHub? |
| `contract-missing-input.yml` | ¿Qué pasa cuando falta un input obligatorio? |
| `contract-wrong-type.yml` | ¿Qué pasa cuando un input boolean recibe un string? |
| `contract-secret-omitted.yml` | ¿Qué pasa cuando falta el mapping de un secret obligatorio? |
| `contract-secret-empty.yml` | ¿Un secret mapeado pero inexistente equivale a omitir el mapping? |
| `contract-environment.yml` | ¿Qué secret gana cuando repository y environment usan el mismo nombre? |
| `contract-matrix-outputs.yml` | ¿Qué celda de matrix escribe el único output agregado? |
| `contract-permissions.yml` | ¿Puede un workflow llamado ampliar permissions denegados por el caller? |
| `contract-permissions-allowed.yml` | ¿El mismo probe de permissions funciona cuando el caller concede `actions: read`? |
| `contract-rerun.yml` | ¿Qué revisión del reusable usa re-run failed jobs y re-run all jobs? |

Los workflows probe del lado callee viven en la raíz del repositorio porque esa es la única ubicación que GitHub Actions ejecuta. Las copias en `harness/` reflejan esas fuentes; el JSON de evidencia registra las revisiones fijadas y los intentos exactos usados por el experimento.

## Evidencia

`evidence/workflow-call-contract-runs.json` registra los run IDs públicos, conclusiones, extractos relevantes de logs, SHAs de commit y comandos de reproducción. `evidence/matrix-timing.json` se recolecta desde la API pública de jobs de GitHub Actions con `collect-matrix-timing.py`. Los SVG de la matrix contractual se generan desde el primer JSON; los gráficos temporales se generan desde el segundo. Ninguno se dibuja a mano.

## Reproducir

1. Crea un repositorio consumer público e independiente.
2. Copia `fixture/` y el workflow caller deseado desde `harness/caller-workflows/`.
3. Fija la referencia `uses:` a un SHA de commit de `MathiasPaulenko/stack-practices-resources`.
4. Crea el secret sintético `CONTRACT_TOKEN` para el happy path. Para el probe de environments, crea un environment `staging` y los secrets sentinel de repository/environment descritos en el JSON de evidencia.
5. Ejecuta el caller con `gh workflow run` e inspecciona el run con `gh run view --log`.

El escenario de re-run también necesita control sobre la ref del callee. Para reproducirlo en vez de inspeccionar el run público, copia el probe a un repositorio que controles, apunta el caller a esa copia, restablece la ref al contenido v1, ejecuta el caller, avanza la ref al contenido v2 y después compara re-run failed jobs con re-run all jobs.

No uses credenciales reales en este laboratorio. Los valores secretos son sentinels cuyos hashes SHA-256 están integrados en el probe de environment.
