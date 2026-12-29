# GitOps en producción, medido: laboratorio Argo CD vs Flux

Repositorio companion de la guía de StackPractices *GitOps en producción: Argo CD vs Flux, medidos*.

Esto no es una colección de YAML de ejemplo. Es el laboratorio reproducible detrás de cada número de la guía: un cluster kind local donde Argo CD y Flux gestionan cargas de trabajo idénticas lado a lado, más el harness que muta, commitea, cronometra y registra lo que cada controlador hace realmente.

## Qué puedes reproducir aquí

| Drill | Script | Pregunta que responde |
| --- | --- | --- |
| Drift / self-heal | `run_drills.py` | ¿Cuántos segundos hasta que un `kubectl scale` manual se revierte? |
| Mutaciones repetidas | `run_drills.py` | ¿Qué pasa cuando alguien sigue peleando con el controlador: la escalera de backoff por mismo SHA |
| Commit-to-converge | `run_drills.py` | Segundos desde `git push` hasta la nueva versión corriendo |
| Rollback | `run_drills.py` | Qué hace una release con readiness rota y qué tan rápido recupera `git revert` |
| Secretos | `run_secrets_drill.py` | Desencriptado SOPS de Flux de punta a punta, y dónde vive el plaintext en Argo CD |
| Captura de evidencia | `capture_secret_transcripts.py`, `capture_argocd_ui.py` | El canario plaintext visible en Redis, y la UI durante la supresión por mismo SHA |

El dataset medido está versionado en [`lab/results/`](lab/results/): CSV/JSON crudos, transcripts de logs de los controladores, metodología y versiones. Nada en la guía es una afirmación sin un archivo detrás.

## Requisitos

- Docker (Desktop o Engine) corriendo
- CLIs `kubectl`, `kind` y `flux` en PATH —o suelta los binarios en `lab/.work/bin/`
- Python 3.11+
- Unos GB libres para imágenes; el cluster es local y efímero

Todo está pineado: kind v0.33.0, `kindest/node:v1.37.0`, Argo CD v3.6.7, Flux v2.10.x. Consulta [`lab/results/methodology.json`](lab/results/methodology.json) para las versiones exactas y el tuning de controladores usado en las mediciones publicadas.

## Inicio rápido

```bash
cd lab/scripts

# 1. construir el laboratorio (idempotente, ~5-10 min la primera vez)
python setup_lab.py

# 2. correr los drills medidos (~20 min, escribe lab/results/*.csv|json)
python run_drills.py

# 3. drill de secretos: encriptado sops/age para flux, inspección de redis para argocd
python run_secrets_drill.py
python capture_secret_transcripts.py

# 4. manifiesto de metodología + regenerar las figuras SVG desde el dataset
python collect_methodology.py
python render_figures.py

# 5. derribar todo
python teardown_lab.py
```

## Cómo está cableado el laboratorio

```
host                                red kind
┌─────────────────┐                 ┌──────────────────────────────────┐
│ lab/.work/      │   bind mount    │  contenedor gitops-state-githttp │
│  state-repo.git ├────────────────►│  servidor git smart-HTTP (python)│
└─────────────────┘                 └──────────────▲───────────────────┘
                                                   │ git fetch cada 10s
              ┌────────────────────────────────────┴─────────────────┐
              │ cluster kind (kubernetes v1.37)                      │
              │  namespace argocd     ──► apps/argocd ──► gitops-argo│
              │  namespace flux-system ─► apps/flux   ──► gitops-flux│
              └──────────────────────────────────────────────────────┘
```

Ambos controladores observan el **mismo repositorio git**, paths distintos, cargas de trabajo idénticas (3 réplicas de un pequeño servidor HTTP en Python). Ambos están ajustados a una cadencia de reconcile/poll de 10 segundos para que la comparación aísle el comportamiento del pipeline en vez de los intervalos por defecto. Los ajustes y las razones están documentados en `methodology.json` —los números absolutos se mueven con el intervalo, la forma de la diferencia no.

Por qué un servidor git propio: los controladores deben alcanzar el repositorio desde dentro del cluster, Docker Desktop no enruta puertos del host hacia la red kind en Windows, y Flux solo acepta URLs remotas `http|https|ssh`. `lab/git-http/` es un pequeño servidor smart-HTTP delante de `git-http-backend`; `lab/app/` es la carga de trabajo demo con un endpoint `/health`, construida en tres versiones donde `1.2.0` falla readiness a propósito.

## Límites honestos

kind no es producción. Sin networking de nube, sin cadena de admission de Kubernetes gestionado, sin escala, sin vecinos ruidosos, los fetches de git son rápidos de LAN. La guía trata estos números como *evidencia de mecanismo* —qué está diseñado para hacer cada controlador— no como promesas de latencia para tu entorno. Si re-ejecutas el laboratorio y obtienes números absolutos distintos con la misma forma, ese es el resultado esperado.

## Estructura

```
lab/
  app/                 carga de trabajo demo (3 versiones, una con readiness rota)
  git-http/            servidor git smart-HTTP usado dentro de la red docker
  sops-tools/          imagen de tooling age+sops para el drill de secretos
  desired-state/       contenido inicial del repositorio gitops (ambos controladores)
  controllers/         plantillas argocd Application / flux GitRepository+Kustomization
  scripts/             setup / drills / captura / render_figures / teardown
  results/             dataset medido, transcripts, capturas de UI, metodología (versionado)
  .work/               generado: clon del repo de estado, binarios (gitignored)
```

## Nota de licencia

Los valores de secretos canario son falsos por diseño (`canary-*`). No aparece ninguna credencial real en este repositorio —la clave age que generas durante el drill de secretos es descartable y vive solo en tu cluster local.
