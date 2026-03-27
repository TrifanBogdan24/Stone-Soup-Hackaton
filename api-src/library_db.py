import os
from contextlib import contextmanager
from typing import Iterator

import psycopg


def _connection_string() -> str:
    user = os.environ["POSTGRES_USER"]
    password = os.environ["POSTGRES_PASSWORD"]
    dbname = os.environ["POSTGRES_DB"]
    # Host/port are fixed by compose networking.

    host = os.environ.get("DATABASE_HOST", "postgres")
    port = os.environ.get("DATABASE_PORT", "5432")

    return f"postgresql://{user}:{password}@{host}:{port}/{dbname}"


@contextmanager
def get_db_connection() -> Iterator[psycopg.Connection]:
    conn = psycopg.connect(_connection_string())
    try:
        yield conn
    finally:
        conn.close()
