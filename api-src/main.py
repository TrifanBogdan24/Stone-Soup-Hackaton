import logging
import time
import uuid
from typing import Callable

import psycopg
import structlog
from fastapi import Body, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware

from auth import authenticate_user, create_access_token, validate_token
from config import ACCESS_TOKEN_EXPIRE_MINUTES
from library_db import get_db_connection

log = structlog.get_logger(__name__)

PUBLIC_PATHS: frozenset[str] = frozenset(
    {
        "/",
        "/health",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/favicon.ico",
    }
)
PUBLIC_PREFIXES: tuple[str, ...] = ("/auth/",)


def _is_public_path(path: str) -> bool:
    if path in PUBLIC_PATHS:
        return True
    return any(path.startswith(p) for p in PUBLIC_PREFIXES)


def configure_logging() -> None:
    logging.basicConfig(format="%(message)s", level=logging.INFO)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso", key="timestamp"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


configure_logging()


class AuthMiddleware(BaseHTTPMiddleware):
    """Runs before route handlers; skips JWT for public paths."""

    async def dispatch(self, request: Request, call_next: Callable):
        path = request.url.path
        if _is_public_path(path):
            return await call_next(request)

        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            log.warning("auth_missing", path=path, method=request.method)
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Missing or invalid Authorization header"},
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = auth_header.removeprefix("Bearer ").strip()
        subject = validate_token(token)
        if subject is None:
            log.warning("auth_rejected", path=path, method=request.method)
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Invalid or expired token"},
                headers={"WWW-Authenticate": "Bearer"},
            )

        request.state.user_sub = subject
        return await call_next(request)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Outer middleware: bind request context and log lifecycle."""

    async def dispatch(self, request: Request, call_next: Callable):
        structlog.contextvars.clear_contextvars()
        rid = str(uuid.uuid4())
        structlog.contextvars.bind_contextvars(request_id=rid)
        query_params = dict(request.query_params)
        client_ip = request.client.host if request.client else None

        log.info(
            "request_started",
            method=request.method,
            path=request.url.path,
            query_params=query_params,
            client_ip=client_ip,
        )
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("request_failed", method=request.method, path=request.url.path)
            raise

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        log.info(
            "request_finished",
            method=request.method,
            path=request.url.path,
            query_params=query_params,
            client_ip=client_ip,
            status_code=response.status_code,
            duration_ms=duration_ms,
            user_sub=getattr(request.state, "user_sub", None),
        )
        response.headers["X-Request-ID"] = rid
        return response


app = FastAPI(
    title="Interview API",
    description="JWT auth, structured logs, sleep endpoint",
    version="0.1.0",
)

# Inner: auth. Outer: logging (registered last runs first on incoming request).
app.add_middleware(AuthMiddleware)
app.add_middleware(RequestLoggingMiddleware)


class TokenRequest(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int


class BookFilterRequest(BaseModel):
    author: str | None = None
    title: str | None = None
    published_year_min: int | None = None
    published_year_max: int | None = None


@app.get("/health")
def health():
    log.info("health_checked")
    return {"status": "ok"}


@app.post("/auth/token", response_model=TokenResponse)
def issue_token(body: TokenRequest):
    log.info("login_attempt", username=body.username)
    if not authenticate_user(body.username, body.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )
    token = create_access_token(subject=body.username)
    log.info("login_success", username=body.username)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=ACCESS_TOKEN_EXPIRE_MINUTES,
    )


@app.get("/whoami")
def whoami(request: Request):
    sub = getattr(request.state, "user_sub", None)
    log.info("whoami", subject=sub)
    return {"sub": sub}


@app.get("/sleep")
def sleep_microseconds(
    request: Request,
    microseconds: float = Query(
        ...,
        gt=0,
        le=10_000,
        description="Microseconds for the worker thread to sleep",
    ),
):
    """
    Blocks the thread handling this request (sync route → thread pool worker).
    Useful for timeouts, concurrency, and load experiments.
    """
    seconds = microseconds / 1_000_000.0
    sub = getattr(request.state, "user_sub", None)
    log.info("sleep_start", microseconds=microseconds, seconds=seconds, subject=sub)
    time.sleep(seconds)
    log.info("sleep_end", microseconds=microseconds, seconds=seconds, subject=sub)
    return {"slept_microseconds": microseconds, "slept_seconds": seconds}


@app.get("/books")
def list_books(
    request: Request,
    author: str | None = Query(None),
    title: str | None = Query(None),
    published_year_min: int | None = Query(None),
    published_year_max: int | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    filters: BookFilterRequest | None = Body(None),
):
    if filters is not None:
        author = author if author is not None else filters.author
        title = title if title is not None else filters.title
        published_year_min = (
            published_year_min if published_year_min is not None else filters.published_year_min
        )
        published_year_max = (
            published_year_max if published_year_max is not None else filters.published_year_max
        )

    filters: list[str] = []
    params: list[object] = []

    if author:
        filters.append("author ILIKE %s")
        params.append(f"%{author}%")
    if title:
        filters.append("title ILIKE %s")
        params.append(f"%{title}%")
    if published_year_min is not None:
        filters.append("published_year >= %s")
        params.append(published_year_min)
    if published_year_max is not None:
        filters.append("published_year <= %s")
        params.append(published_year_max)

    where_clause = f"WHERE {' AND '.join(filters)}" if filters else ""
    query = f"""
        SELECT id, title, author, published_year, isbn
        FROM books
        {where_clause}
        ORDER BY author, published_year, title
        LIMIT %s OFFSET %s
    """

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT COUNT(*) FROM books {where_clause}",
                    params,
                )
                total_count = int(cur.fetchone()[0])
                cur.execute(query, [*params, limit, offset])
                rows = cur.fetchall()
    except psycopg.Error:
        log.exception("books_query_failed")
        raise HTTPException(status_code=500, detail="Database query failed")

    books = [
        {
            "id": row[0],
            "title": row[1],
            "author": row[2],
            "published_year": row[3],
            "isbn": row[4],
        }
        for row in rows
    ]
    log.info(
        "books_listed",
        subject=getattr(request.state, "user_sub", None),
        count=len(books),
        total_count=total_count,
        has_author_filter=bool(author),
        has_title_filter=bool(title),
        published_year_min=published_year_min,
        published_year_max=published_year_max,
        limit=limit,
        offset=offset,
    )
    return {
        "count": len(books),
        "total_count": total_count,
        "limit": limit,
        "offset": offset,
        "items": books,
    }


@app.get("/")
def root():
    log.info("root_accessed")
    return {"message": "POST /auth/token for JWT; then call protected routes with Authorization: Bearer <token>"}
