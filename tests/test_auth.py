import pytest
import requests
import allure
import os

@allure.feature("Authentication")
@allure.story("JWT Token Issuance")
class TestAuthAPI:

    @allure.title("EP: Successful login with valid credentials")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_login_success_ep(self, api_url):
        payload = {
            "username": "admin",
            "password": "admin"
        }
        
        with allure.step("Sending POST request to /auth/token"):
            response = requests.post(f"{api_url}/auth/token", json=payload)
            
        with allure.step("Verify 200 OK and token presence"):
            assert response.status_code == 200
            data = response.json()
            assert "access_token" in data
            assert data["token_type"] == "bearer"
            # Verificam daca expires_in_minutes respecta valoarea din .env (default 60)
            assert data["expires_in_minutes"] == 60

    @allure.title("EP: Login failure with incorrect password")
    @pytest.mark.parametrize("user, pwd", [
        ("admin", "wrong_pass"),
        ("non_existent_user", "admin"),
        ("", "")
    ])
    def test_login_failure_ep(self, api_url, user, pwd):
        payload = {"username": user, "password": pwd}
        
        with allure.step(f"Attempting login with {user}:{pwd}"):
            response = requests.post(f"{api_url}/auth/token", json=payload)
            
        with allure.step("Verify 401 Unauthorized"):
            assert response.status_code == 401
            assert response.json()["detail"] == "Incorrect username or password"

    @allure.title("Edge Case: Malformed JSON payload")
    def test_login_malformed_json(self, api_url):
        headers = {"Content-Type": "application/json"}
        invalid_json = "{ 'username': 'admin', 'password': 'admin' " # Lipsește acolada de închidere
        
        with allure.step("Sending malformed JSON string"):
            response = requests.post(f"{api_url}/auth/token", data=invalid_json, headers=headers)
            
        with allure.step("Verify 422 Unprocessable Entity (FastAPI default)"):
            assert response.status_code == 422

    @allure.title("BVA: Username length validation")
    def test_login_min_length_bva(self, api_url):
        # Conform Pydantic: username: str = Field(min_length=1)
        # Testam limita de 0 caractere (ar trebui sa dea 422, nu 401)
        payload = {"username": "", "password": "some_password"}
        
        response = requests.post(f"{api_url}/auth/token", json=payload)
        
        with allure.step("Check if Pydantic rejects empty string before Auth logic"):
            assert response.status_code == 422
