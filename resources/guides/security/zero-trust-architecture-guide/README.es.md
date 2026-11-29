# Arquitectura Zero Trust — Archivos complementarios

Ejemplos ejecutables de la [guía de Arquitectura Zero Trust](https://stackpractices.com/es/guides/zero-trust-architecture-guide/): evaluación continua de acceso, identidad mutua TLS estilo SPIFFE/SPIRE y una política de OPA escrita en Rego.

## Archivos

- `access_policy.rego` — política de autorización deny-by-default para OPA: lecturas de admin en producción, actualizaciones por equipo condicionadas al trust score del dispositivo.
- `risk_evaluator.py` — evaluación continua de acceso que puntúa el contexto de la solicitud y devuelve `allow`, `step-up` o `deny`.
- `spiffe_mtls.py` — simulación de autenticación mutua SPIFFE/SPIRE: las cargas de trabajo presentan SVIDs y los verifican contra un trust bundle compartido.

## Ejecutar

```bash
python risk_evaluator.py   # imprime allow / step-up / deny para contextos de ejemplo
python spiffe_mtls.py      # imprime True para un par confiable, False para un servicio rogue
```

`access_policy.rego` se puede evaluar con el [CLI de OPA](https://www.openpolicyagent.org/docs/latest/cli/):

```bash
opa eval -d access_policy.rego -i input.json 'data.zerotrust.access.allow'
```

Sin dependencias Python de terceros — alcanza con Python 3.10+.
