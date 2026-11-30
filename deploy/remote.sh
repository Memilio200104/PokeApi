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
# Bloque de nginx de ESTE proyecto (el VPS es compartido: nunca se lee ni toca otro).
NGINX_SITE="${NGINX_SITE:-/etc/nginx/sites-available/PokeApi}"

cd "$APP_DIR"

compose() {
  if docker compose version >/dev/null 2>&1; then docker compose "$@"; else docker-compose "$@"; fi
}

# Solo lectura. La app escucha solo en 127.0.0.1 y sirve sus estáticos con hash (WhiteNoise):
# - todo proxy_pass del bloque debe ir a 127.0.0.1 (si no: 502, sitio caído);
# - si nginx aún sirve /static/ desde disco, debe tener respaldo hacia la app
#   (try_files $uri @pokedex_app); si no, los estáticos con hash darían 404.
nginx_ready() {
  if ! grep -Eq "proxy_pass[[:space:]]+http://127\.0\.0\.1:${PORT}" "$NGINX_SITE" \
     || grep -oE "proxy_pass[[:space:]]+[^;]+" "$NGINX_SITE" | grep -vq "http://127\.0\.0\.1:${PORT}"; then
    echo "ABORTADO: en nginx ($NGINX_SITE) todo proxy_pass debe ir a http://127.0.0.1:${PORT}. Cámbialo (con respaldo y nginx -t) antes de desplegar."
    return 1
  fi
  if grep -Eq "location[[:space:]]+\^~[[:space:]]+/static/" "$NGINX_SITE" \
     && ! grep -Eq 'try_files[[:space:]]+[$]uri[[:space:]]+@pokedex_app' "$NGINX_SITE"; then
    echo "ABORTADO: nginx ($NGINX_SITE) sirve /static/ sin respaldo hacia la app; usa 'try_files \$uri @pokedex_app' o quita ese bloque."
    return 1
  fi
  echo "nginx listo: proxy a 127.0.0.1:${PORT} y estáticos versionados servidos por la app"
}

health() {
  local code=""
  for i in $(seq 1 40); do
    code=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT}/health/" || true)
    if [ "$code" = "200" ]; then echo "HEALTH OK: HTTP 200 en ${i}s"; return 0; fi
    sleep 1
  done
  echo "HEALTH FALLÓ: último código HTTP '${code}'"
  compose logs --tail=80
  return 1
}

rebuild() {
  compose up -d --build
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
    nginx_ready || exit 4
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
