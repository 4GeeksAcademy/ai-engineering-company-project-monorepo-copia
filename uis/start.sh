#!/bin/sh
# =============================================================================
# start.sh — Inicia todas las aplicaciones de interfaz en un mismo contenedor
# =============================================================================
# Puertos:
#   3000 → uis/landing   (sitio público HTML estático, servido con serve)
#   3001 → uis/backoffice (Next.js, recarga en caliente)
#   3002 → uis/talent-pipeline-tracker (Next.js, recarga en caliente)
# =============================================================================

set -e

echo "=== Iniciando landing (estático) en puerto 3000 ==="
cd /uis/landing
serve -l 3000 &
PID_LANDING=$!

echo "=== Iniciando backoffice (Next.js) en puerto 3001 ==="
cd /uis/backoffice
npx next dev -p 3001 &
PID_BO=$!

echo "=== Iniciando talent-pipeline-tracker (Next.js) en puerto 3002 ==="
cd /uis/talent-pipeline-tracker
npx next dev -p 3002 &
PID_TPT=$!

echo "=== Todos los servicios iniciados ==="
echo "  landing              → http://localhost:3000"
echo "  backoffice           → http://localhost:3001"
echo "  talent-pipeline      → http://localhost:3002"

# Trap SIGTERM / SIGINT para parada limpia
cleanup() {
    echo "=== Deteniendo servicios ==="
    kill $PID_LANDING $PID_BO $PID_TPT 2>/dev/null
    wait
    echo "=== Todos los servicios detenidos ==="
}
trap cleanup TERM INT

# Espera a que cualquier proceso hijo termine
wait