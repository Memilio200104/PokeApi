# pokedexdj: Pokédex (Django + PokeAPI)

Pokédex con estética Game Boy Advance. Producción: https://pokeapi.emilioariza.site (VPS, Docker + gunicorn, puerto 8002). También corre en local.

## Stack y estructura

- Django 4.2.16, Python 3.13, SQLite (sin modelos propios), gunicorn en Docker.
- `pokedex/`: proyecto (settings, urls, wsgi). `pokeapp/`: app única (views, urls, template `home.html`).
- Frontend sin framework: `static/js/main.js`, `static/css/main.css`, assets en `static/` (audio, video, img, `data/custom_pokemon.json`).
- Endpoints (todos devuelven JSON): `POST /api/pokemon/search/`, `GET /api/pokemon/<nombre>/{moves,stats,abilities}/`.
- Cada búsqueda del front dispara 4 peticiones al backend, y cada una vuelve a llamar a PokeAPI (más hasta 20 peticiones secuenciales extra para los movimientos).
- `pokeenv/` es el entorno virtual local (no tocar ni analizar).

## Problema conocido

Con cualquier consulta aparece "Ocurrió un problema de comunicación con el servidor." (local y VPS). Ese texto sale de `handlePokemonError` en `static/js/main.js` para CUALQUIER error que no sea de validación o 404: respuesta no JSON (403 CSRF, 400 DisallowedHost, 500 con HTML), el 502 de `ExternalAPIError`, o fallo de red. Diagnosticar con evidencia (consola/red del navegador y logs de Django/gunicorn); no adivinar.

Hallazgos a verificar (hipótesis, no confirmados):
- `settings.py` hace `import environ` pero `requirements.txt` no incluye `django-environ` (el build de Docker podría fallar o usar otra imagen).
- `whitenoise` está en requirements pero no en `MIDDLEWARE`; `STATIC_ROOT` apunta a una carpeta fuera del proyecto.
- `DEBUG=True`, `SECRET_KEY` hardcodeada, `ALLOWED_HOSTS=[]`.
- `CSRF_TRUSTED_ORIGINS` con default `['*']` (inválido en Django 4.x; requiere `https://dominio`) y sin `SECURE_PROXY_SSL_HEADER` detrás del proxy/HTTPS.
- `urllib.request.urlopen` sin `timeout`; cualquier fallo hacia pokeapi.co termina en 502 genérico.
- `requirements.txt` con basura de `pip freeze`/pipreqs (`pipreqs`, `docopt`, `yarg`) y `requests` sin usar.
- Dockerfile: corre como root, `EXPOSE`/comentarios inconsistentes, sin `.dockerignore`.

## Reglas de trabajo (obligatorias)

- Responde siempre en español.
- NUNCA te incluyas como coautor ni autor: ningún `Co-Authored-By`, ninguna línea "Generated with Claude Code" ni enlaces de sesión en commits, PRs o código. Los commits llevan solo el mensaje.
- No hagas commit ni push salvo que yo lo pida. Commits pequeños con formato `tipo: descripción`.
- No leas ni imprimas `.env` ni secretos. Si necesitas una variable, pregúntame su nombre, no su valor. Verifica que `.env`, `db.sqlite3` y `pokeenv/` estén en `.gitignore`.
- En el VPS: solo comandos de lectura sin preguntar. Antes de cambiar configuración, reiniciar servicios o reconstruir contenedores, explícame qué harás y espera mi confirmación. Haz respaldo antes de tocar nginx, `.env` o el compose.
- Cambios mínimos y verificables: tras cada cambio, ejecútalo o pruébalo. No agregues dependencias sin justificarlas.
- Mantén las respuestas JSON de error con la forma `{"error": true, "message": "..."}`.

## Calidad de código

- Código legible, sin duplicación, funciones pequeñas, nombres claros; docstrings y comentarios en español solo donde aporten.
- Errores diferenciados y distinguibles en el front: no encontrado, entrada inválida, sin conexión, límite de peticiones, error del servidor.
- Configuración por entorno con variables (`DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`); nada de secretos en el repo.
- Accesibilidad básica y diseño responsive.

## Comandos (a confirmar al explorar)

- Local: activar `pokeenv`, `python manage.py runserver`.
- Docker: `docker compose up -d --build` (puerto 8002).
- Tests: `python manage.py test`.

## Acceso al VPS y despliegue

- Acceso por SSH con llave, usando el alias `pokedex-vps` (ver `deploy/vps.conf`). Usa siempre `ssh -o BatchMode=yes pokedex-vps "..."`; nunca intentes contraseñas ni otra forma de autenticarte.
- Lectura libre en el VPS (`docker compose ps/logs/images`, `cat` de configs, `curl` locales, `git status`). Cualquier escritura (rebuild, restart, `git pull`, editar nginx o `.env`, borrar algo) requiere mi confirmación explícita y un respaldo previo.
- Nunca imprimas el `.env` del VPS; si necesitas saber qué variables existen, muestra solo los nombres (`sed 's/=.*//' .env`).
- Despliegue estándar: `/desplegar` (usa `deploy/remote.sh` y `deploy/smoke_test.py`).
- Dockerfile y docker-compose.yml estaban ignorados por git (ya se corrigió el `.gitignore`): en el VPS existen como archivos sin versionar. Antes del primer `git pull` que los incluya, compáralos y respáldalos.
- El `.env` entra a la imagen por `COPY . /app/`. Si agregas `.dockerignore` que lo excluya, carga las variables con `env_file` en el compose.

## Despliegue y acceso al VPS

- Acceso por SSH con llave, alias `pokedex-vps` (definido en `~/.ssh/config` del usuario). Datos en `deploy/vps.conf` (no versionado). Usa siempre `ssh -o BatchMode=yes`; si pide contraseña, detente y avisa.
- Comandos de solo lectura en el VPS (`docker compose ps/logs/images`, `cat` de configs, `curl` a localhost, `git status/log`): puedes correrlos sin preguntar.
- Cualquier cosa que cambie el VPS (reconstruir o reiniciar contenedores, `git pull`, editar archivos, nginx, `.env`, `sudo`): explica qué harás y espera mi confirmación. Nunca borres archivos ni volúmenes en el VPS.
- El flujo de despliegue está en `/desplegar` (`.claude/commands/desplegar.md`): `deploy/remote.sh` (status | deploy | rollback, se envía por `ssh ... 'bash -s' -- ... < deploy/remote.sh`) y `deploy/smoke_test.py` (pruebas de humo contra producción).
- `Dockerfile` y `docker-compose.yml` antes estaban en el `.gitignore` (igual que todo archivo nuevo, por un `*` en la línea 2, ya corregido). En el VPS seguramente existen sin versionar: compáralos antes del primer pull.
- El `.env` entra hoy a la imagen por `COPY . /app/`. Si agregas `.dockerignore` que lo excluya, carga el `.env` con `env_file` en el compose.
