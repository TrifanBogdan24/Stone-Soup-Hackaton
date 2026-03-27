from datetime import datetime, timedelta, timezone

import structlog
from jose import JWTError, jwt
from passlib.context import CryptContext

from config import ACCESS_TOKEN_EXPIRE_MINUTES, DEMO_USERS, JWT_ALGORITHM, JWT_SECRET_KEY

log = structlog.get_logger(__name__)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def authenticate_user(username: str, password: str) -> bool:
    expected = DEMO_USERS.get(username)
    if not expected:
        log.warning("auth_unknown_user", username=username)
        return False
    # Support both plain demo passwords and optional bcrypt hashes in env later
    if expected.startswith("$2"):
        ok = verify_password(password, expected)
    else:
        ok = password == expected
    if not ok:
        log.warning("auth_bad_password", username=username)
    return ok


def create_access_token(*, subject: str, expires_delta: timedelta | None = None) -> str:
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {"sub": subject, "exp": expire}
    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    log.info("token_issued", subject=subject)
    return token


def decode_token(token: str) -> dict:
    return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])


def validate_token(token: str) -> str | None:
    try:
        payload = decode_token(token)
        sub = payload.get("sub")
        if not isinstance(sub, str):
            return None
        return sub
    except JWTError as e:
        log.warning("token_invalid", error=str(e))
        return None
