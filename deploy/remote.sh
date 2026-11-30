#!/usr/bin/env bash
# Se ejecuta EN EL VPS, enviado por SSH desde tu PC (no hace falta copiarlo al servidor):
#   ssh pokedex-vps 'bash -s' -- <accion> <ruta_app> [rama] [puerto] < deploy/remote.sh
# Acciones:
#   status    Solo lectura: commit actual, cambios locales, contenedores, logs y salud.
#   deploy    git pull --ff-only de la rama + docker compose up -d --build + health check.
#   rollback  Vuelve al commit previo al último deploy y reconstruye.
set -euo pipefail

ACTION="${1:?Falta la acción: status | deploy | rollback}"
APP_DIR="${2:?Falta la ruta del proyecto en el VPS}"
BRANCH="${3:-main}"
PORT="${4:-8002}"
LAST_COMMIT_FILE=".git/last_deploy_commit"

cd "$APP_DIR"

compose() {
  if docker compose version >/dev/null 2>&1; then docker compose "$@"; else docker-compose "$@"; fi
}

health() {
  local code=""
  for i in $(seq 1 40); do
    code=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT}/" || true)
    if [ "$code" = "200" ]; then echo "HEALTH OK: HTTP 200 en ${i}s"; return 0; fi
    sleep 1
  done
  echo "HEALTH FALLÓ: último código HTTP '${code}'"
  compose logs --tail=80
  return 1
}

rebuild() {
  compose up -d --build
  docker image prune -f >/dev/null 2>&1 || true
  health
}

case "$ACTION" in
  status)
    echo "== Directorio: $(pwd)"
    if [ -d .git ]; then
      echo "== Commit: $(git rev-parse --short HEAD) | rama: $(git branch --show-current || echo detached)"
      echo "== Cambios locales en el VPS (git status):"; git status --short
    else
      echo "== AVISO: no es un repositorio git"
    fi
    echo "== Contenedores:"; compose ps
    echo "== Últimos logs:"; compose logs --tail=40
    health || true
    ;;
  deploy)
    if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
      echo "ABORTADO: hay archivos versionados modificados en el VPS:"; git status --short
      exit 2
    fi
    git rev-parse HEAD > "$LAST_COMMIT_FILE"
    echo "Commit anterior: $(git rev-parse --short HEAD)"
    git fetch origin "$BRANCH"
    git checkout "$BRANCH"
    git pull --ff-only origin "$BRANCH"
    echo "Commit nuevo:    $(git rev-parse --short HEAD)"
    rebuild
    ;;
  rollback)
    [ -f "$LAST_COMMIT_FILE" ] || { echo "No hay commit previo registrado"; exit 3; }
    PREVIOUS=$(cat "$LAST_COMMIT_FILE")
    echo "Volviendo a $PREVIOUS"
    git checkout "$PREVIOUS"
    rebuild
    ;;
  *)
    echo "Acción desconocida: $ACTION"; exit 1
    ;;
esac
