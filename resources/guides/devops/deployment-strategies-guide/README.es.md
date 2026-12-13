# Estrategias de Despliegue — Recursos complementarios

Companion ejecutable de [Estrategias de Despliegue: Blue-Green, Canary y Rolling](https://stackpractices.com/es/guides/deployment-strategies-guide/).

El artefacto principal es un experimento reproducible de Kubernetes: el mismo servicio stateless, el mismo tráfico y la misma release defectuosa pasan por tres control loops: rolling, blue-green y canary automatizado. El runner guarda logs crudos de requests, muestras de pods, agregados CSV/JSON y gráficos SVG. Los ejemplos anteriores de Flagger, Argo y Terraform se conservan como puntos de partida de implementación, pero no son la fuente de las mediciones.

## Qué mide el experimento

- Porcentaje máximo de requests respondidas por la versión defectuosa, medido como la mayor fracción de v2 en un intervalo de un segundo con al menos 10 respuestas
- Requests totales y fallidas servidas por esa versión
- Tiempo desde activar la release hasta la primera respuesta defectuosa
- Tiempo desde el primer error observado hasta la detección
- Tiempo desde el rollback/abort hasta la última respuesta defectuosa
- Pico de pods y capacidad asignada durante la release, normalizada contra el baseline de servicio de cada brazo

La versión defectuosa devuelve HTTP 500 en una de cada tres requests en cada pod malo. El generador de carga se ejecuta dentro del clúster y envía 30 requests por segundo por defecto.

## Requisitos

- Docker ejecutándose localmente
- `kubectl`
- kind v0.33.x en `PATH` o pasado con `--kind-bin`
- Python 3.11 o superior
- Acceso a red en el primer setup para descargar el nodo de kind, Prometheus y los manifiestos/imágenes de Argo Rollouts

No hace falta ningún paquete de Python fuera de la biblioteca estándar.

## Ejecutar el experimento

Desde este directorio:

```bash
python scripts/run_experiment.py --runs 10
python scripts/build_charts.py
```

Si `kind` no está en `PATH`:

```bash
python scripts/run_experiment.py --runs 10 --kind-bin /ruta/a/kind
python scripts/teardown.py --kind-bin /ruta/a/kind
```

Variantes útiles:

```bash
# Una corrida smoke de un solo brazo
python scripts/run_experiment.py --runs 1 --arms canary --output results/smoke

# Reutilizar el clúster y la imagen existentes
python scripts/run_experiment.py --runs 10 --skip-setup --skip-build

# Eliminar el clúster del laboratorio
python scripts/teardown.py
```

La primera ejecución crea el clúster kind `deployment-strategies-lab`, compila `deployment-lab-app:1.0.0`, instala Prometheus e instala Argo Rollouts v1.10.2. Argo se aplica con server-side apply porque las anotaciones de sus CRD superan el límite de client-side apply.

## Salidas

| Ruta | Contenido |
|------|-----------|
| `results/deployment-strategies-measurements.json` | Metadata, mediciones por corrida y resumen con mediana/media/mín/máx/cuartiles |
| `results/deployment-strategies-measurements.csv` | Tabla plana por corrida |
| `results/raw/deployment-strategies-measurements-*-run-*.log` | Una fila CSV por request HTTP: timestamp, status, versión, latencia |
| `results/raw/deployment-strategies-measurements-*-run-*-pods.json` | Muestras de cantidad de pods durante la corrida |
| `results/charts/deployment-control-loop-*.svg` | Gráficos localizados desktop y mobile generados desde el resumen JSON |
| `results/charts/deployment-traffic-timeline-*.svg` | Gráficos localizados de tráfico segundo a segundo, construidos desde logs crudos de requests para corridas medianas representativas |
| `results/charts/deployment-capacity-timeline-*.svg` | Gráficos localizados de capacidad en el tiempo, construidos desde muestras crudas de pods para las mismas corridas representativas |
| `results/captures/deployment-canary-abort.mp4` | Captura terminal recortada de la corrida canary 10 |

## Evidencia de la captura terminal

`results/captures/deployment-canary-abort.mp4` es la captura recortada de la corrida 10 del dataset publicado. La salida de terminal combina estado real de `kubectl` con contadores acumulados de requests/errores v2 leídos del log del generador de carga; no es un replay ni una terminal simulada. En esa corrida Argo marca el análisis como fallido, deja el rollout en estado degraded y aborta después de 82 respuestas v2 y 27 errores v2. Esos contadores coinciden con `deployment-strategies-measurements-canary-run-10.log` y con la fila JSON del canary de la corrida 10.

`scripts/canary-abort.tape` es el tape de VHS usado para esa captura. Se inició cuando el batch empezaba el canary de la corrida 10, por eso usa `--observe-existing --run-index 10`. Para grabar una corrida independiente nueva, ejecuta:

```bash
python scripts/capture_canary_demo.py
```

El MP4 publicado se recortó con ffmpeg para eliminar frames estáticos del final. VHS 2.0 escribe la grabación fuente; ffmpeg solo se usa para recortar duración y producir H.264 compatible con la web.

## Probar el harness

Desde este directorio:

```bash
python -m unittest discover -s tests -p 'test_*.py'
cd app
python -m unittest test_app.py
```

## Metodología y límites

El experimento es deliberadamente pequeño para poder ejecutarse en una laptop. Esa también es su frontera.

- Rolling usa cuatro réplicas, `maxSurge: 1` y `maxUnavailable: 0`.
- Blue-green mantiene dos réplicas blue sirviendo v1 y dos réplicas green ya ejecutando la v2 defectuosa. El disparo cambia el selector del Service a green; el rollback lo devuelve a blue.
- Canary usa Argo Rollouts sin traffic routing de mesh. Con cuatro réplicas, el primer paso del 25% aproxima el split como un pod canary y tres pods stable. Al ser un canary básico, Argo redistribuye las mismas cuatro réplicas en lugar de mantener cuatro stable más una canary extra. Un canary con traffic routing tiene otra cuenta de capacidad.
- Rolling y blue-green no incluyen un mecanismo de aborto a nivel controlador en este harness. El runner aplica la misma regla de decisión desde fuera: evalúa la tasa de éxito de las respuestas v2 en una ventana de cinco segundos cada dos segundos y revierte tras dos ventanas consecutivas por debajo del 90%.
- El canary usa la misma ventana rate de cinco segundos en Prometheus, intervalo de evaluación de dos segundos y umbral del 90%. `failureLimit: 1` significa que Argo tolera una medición fallida y aborta en la segunda.
- La expresión de análisis trata una serie vacía de Prometheus como éxito para no fallar el rollout antes del primer scrape de v2. Esa simplificación de arranque está visible en `manifests/canary.yaml`; un análisis de producción debería distinguir "todavía no hay tráfico" de "el pipeline de monitorización está roto".
- Los tiempos del canary incluyen el camino real de observabilidad: scrape de la aplicación, ventana rate de Prometheus, intervalo de medición de Argo y reconciliación del controlador. La dispersión entre las diez corridas es parte del resultado, no ruido que haya que promediar y esconder.
- El rollback de rolling y blue-green se ejecuta por script inmediatamente después de la detección. Trata esos tiempos como un límite técnico inferior del control plane, no como una estimación de respuesta humana a incidentes.
- Los valores negativos pequeños de `rollback_start_to_last_v2_s` significan que la última respuesta v2 y el timestamp de aborto están dentro de la resolución de reloj/orden de eventos del laboratorio. Trátalos como aproximadamente cero; los valores crudos quedan preservados en el dataset.
- kind no reproduce propagación de load balancers cloud, DNS público, ráfagas reales de tráfico, noisy neighbors, bases de datos, writes, colas ni redes multi-zona.
- El servicio es stateless. La compatibilidad de esquema y los side effects irreversibles quedan deliberadamente fuera del control loop medido.

Usa los números para comparar mecanismos bajo estas condiciones declaradas. No los cites como tiempos de producción.

## Ejemplos de implementación

| Archivo | Qué es | Requisitos |
|---------|--------|------------|
| `flagger-canary.yaml` | Canary automatizado para un `Deployment` de Kubernetes con análisis de métricas y rollback automático | [Flagger](https://flagger.app/) instalado en el clúster, Prometheus para métricas |
| `rollout-canary.yaml` | Ejemplo independiente de `Rollout` + `AnalysisTemplate` | Controlador de [Argo Rollouts](https://argoproj.github.io/rollouts/), Prometheus |
| `alb-bluegreen.tf` | Blue-green detrás de un ALB de AWS: dos target groups, regla de listener ponderada y variable `live_target` para cambio/rollback | Terraform ≥1.5, provider de AWS |

```bash
kubectl apply -f flagger-canary.yaml
kubectl apply -f rollout-canary.yaml
terraform plan -var 'live_target=green'
terraform plan -var 'live_target=blue'
```

`Rollout` y `AnalysisTemplate` pertenecen a Argo Rollouts, no a Argo CD. Blue-green duplica capacidad a nivel de aplicación; mantén una única base de datos compartida y haz los cambios de esquema con expand-contract. Los umbrales estáticos del canary son puntos de partida, no valores universales de producción.
