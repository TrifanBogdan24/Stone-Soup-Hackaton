import pytest
import requests
import allure

@allure.feature("Books Management")
@allure.story("Pagination and Filtering")
class TestBooksAPI:

    @allure.title("BVA: Test limit boundaries for books listing")
    @pytest.mark.parametrize("limit, expected_status", [
        (1, 200),    # Boundary Min
        (500, 200),  # Boundary Max
        (501, 422),  # Out of bounds (Expected: Pydantic error)
        (0, 422),    # Below Min
    ])
    def test_books_limit_bva(self, api_url, valid_token, limit, expected_status):
        headers = {"Authorization": f"Bearer {valid_token}"}
        
        with allure.step(f"Requesting books with limit={limit}"):
            response = requests.get(f"{api_url}/books", params={"limit": limit}, headers=headers)
        
        with allure.step(f"Verify status code is {expected_status}"):
            # ANOMALIE POSIBILA: Dacă aplicația returnează 200 pentru limit=501, testul va pica aici.
            assert response.status_code == expected_status

    @allure.title("Security: Access without Bearer prefix")
    def test_auth_invalid_format(self, api_url, valid_token):
        headers = {"Authorization": valid_token} # Lipsește cuvântul 'Bearer '
        response = requests.get(f"{api_url}/whoami", headers=headers)
        
        assert response.status_code == 401
        assert response.json()["detail"] == "Missing or invalid Authorization header"
