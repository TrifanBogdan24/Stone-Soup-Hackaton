# Hackathon Service Overview

## What Is Implemented

- **API**: Python `FastAPI` service under `api/`.
- **Auth**: JWT token issuance at `POST /auth/token`; JWT required for protected endpoints through middleware.
- **Protected endpoints**:
  - `GET /whoami`
  - `GET /sleep?microseconds=...` (`0 < microseconds <= 10000`)
  - `GET /books` (supports filters and pagination)
- **Books query filters**:
  - `author` (fuzzy SQL match)
  - `title` (fuzzy SQL match)
  - `published_year_min`
  - `published_year_max`
  - `limit` / `offset`
- **Database**: PostgreSQL service in `docker-compose.yml` with persistent data at `./volumes/postgres`.
- **Seeder**: `db/seeder.py` creates the `books` table and loads data from `db/library_books.json`.
- **Seed data**: `db/library_books.json` contains **1024 unique books**.
- **Logging**: structured JSON logging via `structlog` for request lifecycle and endpoint operations; plain-text Uvicorn access logs are disabled.

## Runtime Topology (Docker Compose)

- `api`: FastAPI app (`uvicorn`) with live mount `./api:/app`.
- `postgres`: PostgreSQL with healthcheck (`select 25+12 | grep 37`).
- `db-seeder`: one-shot service that seeds the database, runs after Postgres is healthy.

## Configuration

- All services use `env_file: .env`.
- Database connection variables used by API and seeder:
  - `POSTGRES_USER`
  - `POSTGRES_PASSWORD`
  - `POSTGRES_DB`

## Typical Commands

- Start stack:
  - `docker compose up --build`
- Rerun seeder:
  - `docker compose run --rm --no-deps db-seeder`
  - 