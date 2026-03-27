openssl rand -hex 32


# 1. Validarea Endpoint-ului de Autentificare

```sh
curl -s -X POST http://127.0.0.1:8080/auth/token \
     -H "Content-Type: application/json" \
     -d '{"username": "admin", "password": "admin"}'

export MY_TOKEN="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhZG1pbiIsImV4cCI6MTc3NDYxNDY2OX0.T_HzcyHrHQ8hLqzZueYmn2GXfvRy_hGbQhZBeekADm4"

# 2. Confirmarea Accesului pe Rute Protejate


```
curl -s -X GET http://127.0.0.1:8080/whoami \
     -H "Authorization: Bearer $MY_TOKEN"


curl -X GET "http://127.0.0.1:8080/books?limit=5" \
     -H "Authorization: Bearer $TOKEN"
```