---
description: Despliega en el VPS por SSH y hace pruebas en producción
---

Despliega los cambios actuales en el VPS y verifica producción. Respeta CLAUDE.md (sin coautoría en commits, no leer .env). Lee la configuración de `deploy/vps.conf` (VPS_SSH, VPS_APP_DIR, DEPLOY_BRANCH, APP_PORT, PROD_URL). Si falta VPS_APP_DIR, pídemela y detente.

Detente y espera mi confirmación en cada punto marcado con [CONFIRMAR].

## 1. Antes de desplegar (local)
- Corre `python manage.py test` y `python manage.py check --deploy`. Si algo falla, no despliegues.
- Levanta el servidor local y corre `python deploy/smoke_test.py http://127.0.0.1:8000`. Todo debe pasar.
- Muéstrame `git status` y un resumen de los cambios que se van a desplegar.

## 2. Conexión y estado del VPS (solo lectura)
- Prueba la conexión: `ssh -o BatchMode=yes <VPS_SSH> "echo conexion-ok"`. Si pide contraseña o falla, detente y dime qué falta (no intentes otra forma de autenticarte).
- Estado actual: `ssh <VPS_SSH> 'bash -s' -- status <VPS_APP_DIR> <DEPLOY_BRANCH> <APP_PORT> < deploy/remote.sh`
- Revisa con comandos de solo lectura cómo está montado: si es un clon de git, qué archivos sin versionar tiene (`git status --short --untracked-files=all` en el VPS) y cómo llegan las variables de entorno al contenedor.
- Corre `python deploy/smoke_test.py` contra producción para tener la línea base de "antes".

### Primera vez: Dockerfile y docker-compose.yml
Antes no se versionaban (estaban en el .gitignore), así que en el VPS probablemente existen como archivos sin versionar. Si ahora van en el repo, `git pull` fallará por "untracked working tree files would be overwritten". En ese caso:
- Compara los del VPS con los locales (`ssh <VPS_SSH> "cat <VPS_APP_DIR>/Dockerfile"`) y dime las diferencias.
- [CONFIRMAR] Respalda los del VPS (`cp Dockerfile Dockerfile.bak-<fecha>` y lo mismo con el compose) y muévelos fuera del camino para que el pull los traiga del repo.
- Ojo con el `.env`: hoy entra a la imagen por el `COPY . /app/`. Si agregaste un `.dockerignore` que lo excluye, el compose debe cargarlo con `env_file: .env`, o producción se quedará sin configuración.

## 3. Publicar el código
- [CONFIRMAR] Commit de los cambios (mensajes `tipo: descripción`, SIN Co-Authored-By ni "Generated with Claude Code").
- [CONFIRMAR] Push y llevar los cambios a `<DEPLOY_BRANCH>` (merge o PR, lo que te indique).

## 4. Desplegar
- En nginx, todo `proxy_pass` debe ir a `http://127.0.0.1:<APP_PORT>`, y si existe `location ^~ /static/` debe tener respaldo hacia la app (`try_files $uri @pokedex_app` + `location @pokedex_app`), porque la app escucha solo en 127.0.0.1 y WhiteNoise sirve los estáticos con hash. `remote.sh deploy` lo comprueba y aborta (código 4) si no. Si hay que cambiarlo:
  - [CONFIRMAR] Respalda `/etc/nginx/sites-available/PokeApi` en `/root/backups/pokeapi-<fecha>/`, edita SOLO ese bloque, corre `nginx -t` y, solo si pasa, `systemctl reload nginx` (si falla, restaura el respaldo y no recargues). Hazlo ANTES del deploy y conserva el bloque /static/ con el respaldo: el contenedor anterior escucha en 0.0.0.0 (incluye 127.0.0.1) y no sirve estáticos, así que nginx debe seguir sirviendo los de disco; los nuevos con hash caen a la app. No hay corte. El VPS es compartido: no toques nginx.conf, conf.d ni otros sitios.
- [CONFIRMAR] `ssh <VPS_SSH> 'bash -s' -- deploy <VPS_APP_DIR> <DEPLOY_BRANCH> <APP_PORT> < deploy/remote.sh`
- Si aborta por cambios locales en el VPS, muéstramelos y no los descartes sin mi permiso.

## 5. Pruebas en producción
- `python deploy/smoke_test.py` (usa PROD_URL). Todas deben pasar.
- Revisa `ssh <VPS_SSH> "cd <VPS_APP_DIR> && docker compose logs --tail=100"` buscando errores o tracebacks.
- Si puedes, abre la URL en el navegador, busca "2" y "pikachu" y confirma que no hay errores en la consola.
- Compara con la línea base de "antes".

## 6. Si algo falla
- Muéstrame la evidencia (salida de las pruebas y logs) y tu diagnóstico.
- [CONFIRMAR] Rollback: `ssh <VPS_SSH> 'bash -s' -- rollback <VPS_APP_DIR> <DEPLOY_BRANCH> <APP_PORT> < deploy/remote.sh` y vuelve a correr las pruebas.
- Si el rollback vuelve a una versión anterior a WhiteNoise/127.0.0.1 (commit `b127f51` o previos), restaura también el respaldo de nginx (`/root/backups/pokeapi-<fecha>/PokeApi`), `nginx -t` y `systemctl reload nginx`; si no, el sitio queda sin estáticos o sin proxy.

Al terminar, resume: commit desplegado, resultado de las pruebas antes/después y cualquier pendiente.
