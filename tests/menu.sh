#!/bin/bash

# Configurații
VENV_DIR=".venv"
ALLURE_RESULTS="../allure-results"
API_URL="http://127.0.0.1:8080"
ENV_FILE="../.env"

# Culori pentru output
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m' # No Color

function setup_venv() {
    if [ ! -d "$VENV_DIR" ]; then
        echo -e "${GREEN}[*] Creare mediu virtual...${NC}"
        python3 -m venv "$VENV_DIR"
    fi
    echo -e "${GREEN}[*] Instalare/Actualizare dependinte...${NC}"
    "$VENV_DIR/bin/pip" install --upgrade pip -q
    "$VENV_DIR/bin/pip" install -r requirements.txt -q
}

function wait_for_api() {
    echo -e "${GREEN}[*] Verificare disponibilitate API la $API_URL...${NC}"
    MAX_RETRIES=5
    COUNT=0
    while ! curl -s "$API_URL/health" > /dev/null; do
        ((COUNT++))
        if [ $COUNT -ge $MAX_RETRIES ]; then
            echo -e "${RED}[!] API-ul nu raspunde dupa $MAX_RETRIES incercari. Abort.${NC}"
            exit 1
        fi
        echo "Inca astept API-ul... ($COUNT/$MAX_RETRIES)"
        sleep 3
    done
    echo -e "${GREEN}[+] API Online!${NC}"
}

function run_tests() {
    setup_venv
    wait_for_api
    
    if [ ! -f "$ENV_FILE" ]; then
        echo -e "${RED}[!] Fisierul .env nu a fost gasit in radacina!${NC}"
        exit 1
    fi

    echo -e "${GREEN}[*] Pornire suita de teste ISTQB (Pytest + Allure)...${NC}"
    # Incarcare variabile din .env si rulare pytest
    export $(grep -v '^#' "$ENV_FILE" | xargs)
    "$VENV_DIR/bin/python3" -m pytest --alluredir="$ALLURE_RESULTS" .
}

function show_report() {
    echo -e "${GREEN}[*] Construire container raport Allure (fara Java local)...${NC}"
    
    # Mergem in radacina proiectului pentru a avea contextul corect
    cd ..
    
    # Stergem containerul vechi daca exista
    docker rm -f allure-report-container 2>/dev/null
    
    # Build la imaginea de raport
    docker build -t allure-report -f tests/Dockerfile.report .
    
    echo -e "${GREEN}[+] Raportul este gata! Acceseaza: http://localhost:5050${NC}"
    
    # Rulam containerul
    docker run -d --name allure-report-container -p 5050:5050 allure-report
}

function clean() {
    echo -e "${GREEN}[*] Curatare fisiere temporare...${NC}"
    rm -rf "$VENV_DIR" "$ALLURE_RESULTS" .pytest_cache
    find . -type d -name "__pycache__" -exec rm -rf {} +
}

# Logica de selectie (Case)
case "$1" in
    test)
        run_tests
        ;;
    report)
        show_report
        ;;
    clean)
        clean
        ;;
    all)
        run_tests
        show_report
        ;;
    *)
        echo "Utilizare: $0 {test|report|clean|all}"
        echo "  test   - Instaleaza dependintele si ruleaza pytest"
        echo "  report - Desfide raportul Allure in browser"
        echo "  clean  - Sterge .venv si rezultatele"
        echo "  all    - Ruleaza testele si apoi deschide raportul"
        exit 1
esac
