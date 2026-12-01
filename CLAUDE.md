# pokedexdj: Pokédex (Django + PokeAPI)

Pokédex con estética Game Boy Advance. Producción: https://pokeapi.emilioariza.site (VPS compartido, Docker + gunicorn en `127.0.0.1:8002` detrás de nginx con HTTPS). También corre en local.

## Stack y estructura

- Django 4.2.16, Python 3.13, sin modelos propios (SQLite no se usa ni se versiona), gunicorn en Docker, WhiteNoise para estáticos.
- `pokedex/`: proyecto (`settings.py` por variables de entorno, `urls.py` con `/favicon.ico`, `storage.py` con estáticos versionados).
- `pokeapp/`:
  - `services.py`: integración con PokeAPI (timeout, reintento, caché de datos parseados, movimientos en paralelo) y Pokémon personalizados.
  - `exceptions.py`: errores de la app con su código HTTP.
  - `views.py`: vistas delgadas.
  - `tests/`: tests de Django con `unittest.mock`.
  - `data/custom_pokemon.json`: Pokémon personalizados (easter egg "Martin", #0, solo se encuentra buscándolo por su nombre). Está fuera de `static/` para que no se pueda descargar.
- Frontend sin framework, en módulos ES: `static/js/api.js` (peticiones y errores), `render.js` (HTML escapado), `nav.js` (flechas), `main.js` (estado y eventos). Estilos en `static/css/main.css`; fuente Press Start 2P autoalojada; favicon pixel art.
- Endpoints (todos JSON): `POST /api/pokemon/search/` (todo en una petición), `GET /api/pokemon/<nombre>/{moves,stats,abilities}/`, `GET /health/`.
- `pokeenv/` es el entorno virtual local (no tocar ni analizar).

## Historial: el error "problema de comunicación" (resuelto)

Lo causaba un 403 de CSRF detrás de nginx (faltaban `SECURE_PROXY_SSL_HEADER` y un `CSRF_TRUSTED_ORIGINS` válido) y el front lo mostraba como mensaje genérico. Se corrigió y el front distingue 400, 404, 429, 5xx, sin conexión y respuestas inesperadas. Diseño y planes posteriores en `docs/superpowers/`.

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

## Comandos

- Local: activar `pokeenv`, `.env` con `DEBUG=True`, `python manage.py runserver`.
- Tests de Django: `python manage.py test` (requiere `DEBUG=True` en el `.env` o el entorno).
- Tests del front: `node tests/js/api.test.mjs`, `node tests/js/nav.test.mjs`, `node tests/js/render.test.mjs` (sin dependencias).
- Docker: `docker compose up -d --build` (escucha solo en `127.0.0.1:8002`; variables por `env_file: .env`, que no entra a la imagen).

## Acceso al VPS y despliegue

- Acceso por SSH con llave, alias `pokedex-vps` (definido en `~/.ssh/config` del usuario). Datos en `deploy/vps.conf` (no versionado). Usa siempre `ssh -o BatchMode=yes pokedex-vps "..."`; nunca intentes contraseñas ni otra forma de autenticarte; si pide contraseña, detente y avisa.
- Lectura libre en el VPS (`docker compose ps/logs/images`, `cat` de configs, `curl` a localhost, `git status/log`).
- Cualquier cosa que cambie el VPS (reconstruir o reiniciar contenedores, `git pull`, editar archivos, nginx, `.env`, `sudo`, borrar algo) requiere mi confirmación explícita y un respaldo previo (en `/root/backups/pokeapi-<fecha>/`). Nunca borres archivos ni volúmenes en el VPS.
- Nunca imprimas el `.env` del VPS; si necesitas saber qué variables existen, muestra solo los nombres (`sed 's/=.*//' .env`).
- El VPS es compartido con otros proyectos (GcsCoop, Inmunolife, JimmyGames, QuantumQwerty): nada puede afectarlos ni a la configuración general. Solo se toca `/etc/nginx/sites-available/PokeApi` y el `docker compose` de `/opt/pokevenv/PokeApi`; nada de `docker * prune`, `nginx.conf`, `conf.d`, firewall ni certbot; siempre `nginx -t` antes de recargar.
- Despliegue estándar: `/desplegar` (`.claude/commands/desplegar.md`), que usa `deploy/remote.sh` (status | deploy | rollback, enviado por `ssh ... 'bash -s' -- ... < deploy/remote.sh`) y `deploy/smoke_test.py` (pruebas de humo contra producción). `remote.sh deploy` aborta si nginx no hace proxy a `127.0.0.1:8002`.
