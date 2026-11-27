# Rollback Recipe: `feature/form-updates`

If you need to roll back the `feature/form-updates` upgrade on the `refugee-registry` stack:

## 1. Pre-Upgrade Reference
- **Previous commit**: `1610c5b` (`feature/no-household-photo` / `develop`)
- **Pre-upgrade locally built images**:
  - `refugee-registry-staff-api:latest`: `1a35432c85ee`
  - `refugee-registry-celery-worker:latest`: `fda4e180d1d2`
  - `refugee-registry-celery-beat:latest`: `dfdb6d67db47`
- **Backup timestamp**: `20261127_155816` in `~/backups/`
  - `~/backups/refugee_registry_db.20261127_155816.sql`
  - `~/backups/refugee_master_data_db.20261127_155816.sql`
  - `~/backups/iam_staff.20261127_155816.sql`
  - `~/backups/awe.20261127_155816.sql`
  - `~/backups/refugee-registry-env.20261127_155816`

## 2. Restore Steps (Run Only If Rolling Back)

```bash
cd /home/vilbertraj/work/REFUGEE-PROJECT/Refugee-Registry

# 1. Stop application services that hold DB connections (do NOT run down -v)
docker compose stop staff-api celery-worker celery-beat master-data-api iam-staff-api awe

# 2. Restore the 4 PostgreSQL databases from the 20261127_155816 dumps
TS=20261127_155816
for db in refugee_registry_db refugee_master_data_db iam_staff awe; do
  docker exec -i refugee-registry-postgres-1 psql -U postgres -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$db' AND pid <> pg_backend_pid();"
  docker exec -i refugee-registry-postgres-1 psql -U postgres -d postgres -c "DROP DATABASE IF EXISTS \"$db\";"
  docker exec -i refugee-registry-postgres-1 psql -U postgres -d postgres -c "CREATE DATABASE \"$db\";"
  docker exec -i refugee-registry-postgres-1 psql -U postgres -d "$db" < ~/backups/${db}.${TS}.sql
done

# 3. Restore .env if needed
cp ~/backups/refugee-registry-env.${TS} .env
chmod 600 .env

# 4. Check out the previous commit and rebuild/restart the 3 extension services + dependent APIs
git checkout 1610c5b
docker compose up -d --build staff-api celery-worker celery-beat
docker compose up -d master-data-api iam-staff-api awe
```
