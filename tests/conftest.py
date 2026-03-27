import pytest
import requests
import os

@pytest.fixture(scope="session")
def api_url():
    return "http://127.0.0.1:8080"

@pytest.fixture(scope="session")
def valid_token(api_url):
    """Obține un token valid la începutul sesiunii de teste."""
    payload = {
        "username": os.environ.get("DEMO_ADMIN_USERNAME", "admin"),
        "password": os.environ.get("DEMO_ADMIN_PASSWORD", "admin")
    }
    response = requests.post(f"{api_url}/auth/token", json=payload)
    return response.json()["access_token"]
