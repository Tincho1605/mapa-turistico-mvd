#!/usr/bin/env bash
# Corre todas las pruebas: backend, utilidades, datos diarios, seguridad HTTP, funcionales, fases, capas, mapa, novedades, actividades, rediseño y la auditoría visual (Playwright).
set -e
cd "$(dirname "$0")/.."
node --test backend/server.test.js
node tests/pruebas_util.mjs
python3 tests/pruebas_datos_diarios.py
python3 tests/servir.py app 8790 & SRV=$!; trap 'kill $SRV' EXIT; sleep 1
python3 tests/pruebas_seguridad.py http://127.0.0.1:8790
python3 tests/pruebas_funcionales.py http://127.0.0.1:8790/ capturas
python3 tests/pruebas_fase2.py http://127.0.0.1:8790/
python3 tests/pruebas_seguridad_capa.py http://127.0.0.1:8790/
python3 tests/pruebas_tutorial_capas.py http://127.0.0.1:8790/
python3 tests/pruebas_mapa_lugares.py http://127.0.0.1:8790/
python3 tests/pruebas_novedades.py http://127.0.0.1:8790/
python3 tests/pruebas_actividades.py http://127.0.0.1:8790/
python3 tests/pruebas_rediseno.py http://127.0.0.1:8790/
python3 tests/pruebas_cerca.py http://127.0.0.1:8790/
python3 tests/auditoria_visual.py http://127.0.0.1:8790/
python3 tests/auditoria_visual.py http://127.0.0.1:8790/ --oscuro
