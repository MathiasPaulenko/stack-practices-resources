# Montaje de ConfigMaps y Secrets — Laboratorio Kubernetes verificado

Laboratorio companion de la receta de StackPractices
[Montar ConfigMaps y Secrets en Pods de Kubernetes](https://stackpractices.com/es/recipes/kubernetes-configmap-secret-mounting/).

Esto no es una colección de manifiestos ilustrativos. Es un laboratorio
ejecutable que produce la evidencia sobre la que se construye la receta: qué
recibe realmente el contenedor con cada patrón de inyección, cómo se propaga
la edición de un ConfigMap y qué aspecto tienen los modos de fallo desde
dentro del cluster. Todo lo que hay en `evidence/` lo generaron los scripts de
`scripts/` contra un cluster kind real.

## Estructura

| Ruta | Qué es |
|------|--------|
| `demo-app/` | Imagen mínima basada en busybox con archivos integrados en `/etc/app` y un bucle que imprime lo que ve el contenedor cada segundo |
| `base/` | Objetos compartidos: ConfigMap `app-config`, Secret `app-secrets`, `frozen-config` inmutable (`tls-secret` se genera localmente — ver Notas) |
| `patterns/` | Un Deployment por patrón de inyección: env, volumen ConfigMap, volumen Secret, proyectado, TLS, subPath, inmutable — más el pod `probe` de 4 vías y el `probe-fleet` de 5 réplicas |
| `failures/` | Pods que fallan a propósito: clave ausente, objeto ausente, contrastes con `optional: true` para ambos, prueba de escritura read-only por diseño, shadowing del montaje sobre `/etc/app` |
| `scripts/` | `run-lab.sh` orquesta; `capture-layout.sh`, `measure-propagation.sh`, `capture-failures.sh` son fases independientes |
| `evidence/` | Salidas verbatim de la corrida descrita en `evidence/cluster-info.txt` |

## Ejecútalo tú mismo

Requisitos: Docker, kubectl, kind. Bash (Git Bash en Windows funciona — los
scripts resuelven las conversiones de ruta).

```bash
kind create cluster --name cm-secret-lab

# corrida completa: construye la imagen demo, la carga, captura toda la evidencia
KIND_BIN=/ruta/a/kind ./scripts/run-lab.sh

# o reutiliza la imagen ya cargada en el cluster
./scripts/run-lab.sh --skip-build
```

`run-lab.sh` reescribe todo lo que hay en `evidence/` — los archivos
commiteados son una foto de una corrida, no un objetivo móvil. Declara las
versiones de tu propia corrida con `evidence/cluster-info.txt`.

Si kind no está en tu PATH, define `KIND_BIN`. Si tu contexto difiere, define
`KUBE_CONTEXT` (por defecto `kind-cm-secret-lab`).

Para reproducir la grabación, construye `Dockerfile.capture` y ejecútalo contra
la red docker del cluster con un kubeconfig aplanado — los pasos exactos están
en los comentarios al inicio de `Dockerfile.capture`. El contenedor reejecuta
la medición completa, la graba, reescribe `evidence/propagation*` y renderiza
el GIF de una sola vez.

## Qué muestra la evidencia

- `layout-*.txt` — cada clave se convierte en una cadena de symlinks (`file → ..data/file → ..2026_…/file`); los montajes `subPath` son archivos normales; `stat` sin `-L` lee 777 del symlink diga lo que diga `defaultMode`; un volumen ConfigMap aquí se apoya en el disco ext4 del nodo mientras que los volúmenes Secret/proyectado son tmpfs.
- `propagation-*.txt` + `propagation.csv` — una clave consumida de cuatro formas en un mismo pod, editada tres veces: env y subPath no se mueven nunca, volumen y proyectado saltan juntos tras un sync del kubelet; dispersión en cinco réplicas.
- `failure-*.txt` — `CreateContainerConfigError` por una clave ausente con el `optional: false` por defecto, el pod corriendo que obtienes con `optional: true`, `FailedMount` por un objeto ausente, el rechazo del API al editar un ConfigMap inmutable, `Read-only file system` dentro de un montaje, y los archivos de la imagen ocultados por un montaje.

## Notas

- `base/tls-secret.yaml` **no está commiteado** — commitearlo sería publicar una clave privada.
  Los scripts generan un certificado autofirmado desechable para `demo.internal` en la primera
  corrida (`ensure_tls_secret` en `scripts/lib.sh`). Para cualquier uso real, crea el secret con
  `kubectl create secret tls tls-secret --cert=server.crt --key=server.key`.
- Las credenciales falsas de `base/secret.yaml` son valores de laboratorio a propósito:
  la evidencia de env existe para mostrar lo visibles que son.
- External Secrets Operator y Sealed Secrets quedan fuera de este laboratorio —
  son herramientas de ciclo de vida, no mecánica de montaje. La
  [guía de gestión de configuración en Kubernetes](https://stackpractices.com/es/guides/complete-guide-kubernetes-config-management/) los cubre.
