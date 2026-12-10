#!/bin/sh
# Imprime estado compacto de contenedores y nada de secretos.
set -eu
cd "$(dirname "$0")/.."
if [ "${1:-}" = app-a ]; then f=compose.app-a.yml; else f=compose.app-b.yml; fi
sudo docker compose -f "$f" ps
