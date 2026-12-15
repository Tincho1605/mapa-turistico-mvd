#!/usr/bin/env bash
# Corre todas las pruebas: backend, seguridad HTTP y funcionales (Playwright).
set -e
cd "$(dirname "$0")/.."
node --test backend/server.test.js
python3 tests/servir.py app 8790 & SRV=$!; trap 'kill $SRV' EXIT; sleep 1
python3 tests/pruebas_seguridad.py http://127.0.0.1:8790
python3 tests/pruebas_funcionales.py http://127.0.0.1:8790/ capturas
