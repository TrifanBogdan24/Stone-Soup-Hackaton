import os

JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "change-me-in-production")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

# Demo users: username -> plain password (interview fixture only)
DEMO_USERS = {
    "admin": os.environ.get("DEMO_ADMIN_PASSWORD", "admin"),
    "demo": os.environ.get("DEMO_USER_PASSWORD", "demo"),
}
