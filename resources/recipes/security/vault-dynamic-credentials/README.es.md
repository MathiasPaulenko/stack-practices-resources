# Credenciales en Vivo de Base de Datos con HashiCorp Vault

Companion ejecutable de la receta de StackPractices
[Credenciales en Vivo de Base de Datos con HashiCorp Vault](https://stackpractices.com/es/recipes/vault-dynamic-credentials/).

## Contenido

| Archivo | Qué hace |
|---|---|
| `vault-setup.sh` | Habilita el database secrets engine, conecta Vault con PostgreSQL, crea roles de solo-lectura/lectura-escritura/migración y rota la contraseña root de Vault. |
| `vault_client.py` | Cliente `hvac` con auth AppRole: solicitar, renovar y revocar leases de base de datos. Incluye helper de auth por service account de Kubernetes. |
| `connection_pool.mjs` | Pool de `node-vault` + `pg` que se reconstruye antes de que expire el lease, usa credenciales cacheadas como fallback y revoca el lease en `SIGTERM`. |
| `docker-compose.yml` | Servidor Vault en modo dev + PostgreSQL para pruebas locales. |

## Inicio rápido

```bash
docker compose up -d
export VAULT_ADDR=http://localhost:8200
export VAULT_TOKEN=dev-root-token
./vault-setup.sh

# Node
npm install && npm start

# Python (AppRole — configura un AppRole primero; ver la receta)
pip install -r requirements.txt
VAULT_ROLE_ID=... VAULT_SECRET_ID=... python vault_client.py
```

El modo dev hace de Vault un punto único de fallo — corre en HA con almacenamiento Raft para cualquier entorno real.
