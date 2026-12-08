# Infraestructura de Base de Datos (PostgreSQL en Docker)

Este directorio pertenece a la capa de **infraestructura** (separada de los módulos de dominio y aplicación en `backend/modules/`).

## Estructura

- `docker-compose.yml` (raíz del proyecto): define el servicio `postgres` (`postgres:17-alpine`) con volumen persistente `mi_red_pgdata` y `healthcheck`.
- `infrastructure/database/postgres/init/`: scripts `.sql` opcionales que PostgreSQL ejecuta solo la primera vez que se inicializa el volumen.

## Comandos principales

```powershell
# Levantar PostgreSQL en segundo plano
docker compose up -d postgres

# Verificar estado
docker compose ps

# Detener (conservando los datos en el volumen)
docker compose stop postgres
```

## Variables por defecto (configurables en `.env` o `backend/.env`)

- `DB_NAME=mi_red`
- `DB_USER=postgres`
- `DB_PASSWORD=mi_red_local_123`
- `DB_HOST=127.0.0.1`
- `DB_PORT=5435`
- `DB_SSLMODE=disable`
