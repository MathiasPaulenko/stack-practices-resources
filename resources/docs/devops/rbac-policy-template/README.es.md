# Plantilla de Política RBAC — Recursos Companion

Artefactos descargables para el documento [Plantilla de Política RBAC](https://stackpractices.com/es/docs/rbac-policy-template/) de StackPractices.

La unidad útil no es solo el documento de política. Es el ciclo completo: matriz de roles → política → artefactos de enforcement → salida de validación.

## Archivos

### Matriz y validación

| Archivo | Qué es |
|---------|--------|
| `rbac-matrix.blank.csv` | Matriz de roles en blanco con las columnas requeridas. Empieza aquí. Se abre directo en Excel o Google Sheets. |
| `rbac-matrix.quickstart.csv` | La matriz en blanco con las tres primeras filas ya rellenas, para comparar una fila vacía con una terminada antes de escribir las tuyas. |
| `rbac-matrix.example.csv` | Matriz rellenada para una SaaS ficticia de 40 personas. Es el fixture correcto. |
| `rbac-matrix.bad.csv` | La misma matriz con fallos intencionados: aprobador ausente, excepción expirada, cuenta de servicio sin dueño y concentración alta de admin. |
| `rbac-matrix.schema.json` | JSON Schema que describe los campos de la matriz. |
| `sod-conflicts.csv` | Pares de separación de deberes usados por el validador. |
| `actual-access.csv` | Export toy de acceso real con desvíos deliberados. |
| `validate_rbac_matrix.py` | Validador Python de calidad de matriz, excepciones expiradas, concentración de admin, concesiones inesperadas, asignaciones sin uso y conflictos de separación de deberes. No requiere dependencias externas. |
| `validation-report.example.txt` | Salida capturada de la matriz correcta comparada con el export con desvíos. |
| `validation-report.bad.txt` | Salida capturada de la matriz rota intencionadamente. |

### Política y registros de evidencia

| Archivo | Qué es |
|---------|--------|
| `rbac-policy-template.md` | Plantilla standalone del documento de política derivada de la matriz. |
| `access-register.example.csv` | Entradas de ejemplo del registro de acceso para la empresa ficticia. |
| `exception-register.example.csv` | Registro de excepciones con controles compensatorios y fechas de expiración. |

### Artefactos de enforcement

| Archivo | Qué es |
|---------|--------|
| `kubernetes-rbac.yaml` | Namespaces de prueba más Roles, RoleBindings, ClusterRole y ClusterRoleBinding de Kubernetes derivados de filas de la matriz. |
| `aws-iam-boundary-policy.json` | Permissions boundary de AWS: máximo de permisos para el rol operator, no una concesión por sí mismo. |
| `aws-iam-operator-identity-policy.json` | Política identity-based para el rol operator. El acceso efectivo es la intersección con el boundary. |
| `aws-iam-role-trust-policy.json` | Trust policy de ejemplo para crear el rol operator. Reemplaza el ARN del principal antes de usarla. |
| `opa-prevent-privilege-escalation.yaml` | ConstraintTemplate completo de Gatekeeper más constraint que bloquea bindings privilegiados prohibidos. |
| `opa-rolebinding-validation.rego` | Fuente Rego standalone de la regla de Gatekeeper. |
| `opa-test-input-denied.json` / `opa-test-input-allowed.json` | Inputs con forma de admission review usados para probar la regla Rego localmente. |
| `validation-report.opa.txt` | Salida capturada de `opa eval`: binding de contractor denegado, conjunto de violaciones vacío para el grupo de seguridad permitido. |
| `kubectl-verify-output.txt` | Transcripción de la verificación live en clúster kind (`kubectl apply` más comprobaciones `auth can-i`), capturada el 2026-12-08. |
| `generate_evidence_svgs.py` | Genera los SVG del heatmap de la matriz y del gráfico de desvíos incrustados en el artículo desde los CSV reales, reutilizando la lógica del validador. Ejecuta con `python generate_evidence_svgs.py --output-dir out`. |

## Ejecutar el validador

```bash
python validate_rbac_matrix.py rbac-matrix.example.csv --actual actual-access.csv --today 2026-12-08
python validate_rbac_matrix.py rbac-matrix.bad.csv --today 2026-12-08
```

El primer comando sale con código distinto de cero porque `actual-access.csv` contiene desvíos intencionados. El segundo también porque `rbac-matrix.bad.csv` contiene filas rotas intencionadamente. Usa `--today` para reproducir los reportes capturados; omítelo para evaluar contra la fecha actual.

Prueba la regla OPA localmente con un binario o contenedor de OPA:

```bash
opa eval -i opa-test-input-denied.json -d opa-rolebinding-validation.rego --format pretty 'data.k8srequiredrolebindings.violation'
opa eval -i opa-test-input-allowed.json -d opa-rolebinding-validation.rego --format pretty 'data.k8srequiredrolebindings.violation'
```

## Cómo usarlo

1. Copia `rbac-matrix.blank.csv` como `rbac-matrix.csv` y rellena una fila por cada concesión rol/sistema/entorno/nivel.
2. Define los pares prohibidos en `sod-conflicts.csv`.
3. Copia `rbac-policy-template.md` en tu repositorio de políticas y reemplaza los marcadores.
4. Adapta los artefactos de Kubernetes y AWS para que implementen filas de tu matriz, no ejemplos genéricos.
5. Exporta las asignaciones reales desde tu IdP o plataforma con la forma de `actual-access.csv`.
6. Ejecuta el validador antes de cada revisión trimestral y guarda la salida junto con la evidencia de atestación.

## Relacionados

- Documento: https://stackpractices.com/es/docs/rbac-policy-template/
- Receta: https://stackpractices.com/es/recipes/implement-rbac/
- Documento (EN): https://stackpractices.com/docs/rbac-policy-template/
