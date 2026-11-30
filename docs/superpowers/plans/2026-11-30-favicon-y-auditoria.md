# Favicon y mejoras de la auditoría: plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Agregar el favicon y aplicar todas las mejoras aprobadas en la auditoría (rendimiento, robustez, seguridad, Docker, código, UX, tests y documentación) sin cambiar la estética.

**Architecture:**
- `pokeapp/services.py` concentra el cliente de PokeAPI (con timeout, reintento y caché) y el parseo.
- `pokeapp/exceptions.py` contiene los errores de la aplicación.
- Las vistas quedan delgadas. El POST de búsqueda devuelve el pokémon completo y los movimientos se piden en paralelo.
- Los estáticos los sirve WhiteNoise con nombres versionados. nginx solo hace proxy a `127.0.0.1:8002`.

**Tech Stack:** Django 4.2.16, Python 3.13, django-environ, WhiteNoise 6.12, gunicorn, JS sin framework (módulos ES), Docker Compose y nginx.

**Spec:** `docs/superpowers/specs/2026-11-30-favicon-y-auditoria-design.md`

## Global Constraints

- **Mensajes y estilo:** todo en español (mensajes, comentarios y commits con formato `tipo: descripción`). En los commits, sin `Co-Authored-By` ni enlaces de sesión.
- **Commits y despliegue:** no hacer commit ni push sin que el usuario lo pida. No tocar el VPS sin respaldo y confirmación.
- **Errores JSON:** siempre `{"error": true, "message": "..."}`.
- **Dependencias:** no agregar ninguna de Python.
- **Archivos intocables:** no borrar `static/data/custom_pokemon.json` ni `static/img/gun.jpg`. No leer `.env` ni `pokeenv/`.
- **Endpoints:** se mantienen `POST /api/pokemon/search/` y `GET /api/pokemon/<nombre>/{moves,stats,abilities}/`.
- **Aislamiento en producción:** nada de lo que se haga en el VPS puede afectar a los demás proyectos (GcsCoop, Inmunolife, JimmyGames, QuantumQwerty) ni a la configuración general.
  - Solo se edita `/etc/nginx/sites-available/PokeApi`, nunca `nginx.conf`, `conf.d/` ni otros sitios.
  - Nada de `docker system/image/volume prune` ni comandos globales de Docker. Solo `docker compose` dentro de `/opt/pokevenv/PokeApi`.
  - Sin cambios en el firewall, certbot ni paquetes del sistema.
  - Antes de `systemctl reload nginx` (recarga sin cortar las conexiones), siempre `nginx -t`.
- **Tests:** comando `DEBUG=True <python> manage.py test`. El intérprete es `…/scratchpad/venv-limpio/Scripts/python.exe`. JS: `node <scratchpad>/jstest/*.mjs`.

## Review Focus

1. **Segunda búsqueda del mismo pokémon:** no debe llamar a PokeAPI. Lo cubre `test_segunda_busqueda_usa_cache` (Task 2).
2. **Un movimiento que falla entre 20:** no debe tumbar la búsqueda; se omite y se registra en el log. Lo cubre `test_movimiento_que_falla_se_omite` (Task 3).
3. **`0` o `-5`:** deben devolver 400, sin llamar a PokeAPI. Lo cubre `test_id_no_positivo_devuelve_400` (Task 2).
4. **Render de la página con `DEBUG=False`:** sin manifest de estáticos no debe dar 500. Lo cubren los tests de la home y `collectstatic` en el build de Docker (Task 1 y Task 6).
5. **Errores 5xx o caídos de PokeAPI:** no deben guardarse en caché. Lo cubre `test_errores_no_se_guardan_en_cache` (Task 2).

---

### Task 1: Configuración (seguridad, logging, caché, estáticos) y sin admin

**Files:**
- Modify: `pokedex/settings.py`
- Modify: `pokedex/urls.py`
- Modify: `pokeapp/tests.py`

**Interfaces:**
- Produces:
  - `settings.CACHES['default']`: `LocMemCache`.
  - `settings.POKEAPI_CACHE_SECONDS = env.int('POKEAPI_CACHE_SECONDS', 86400)`.
  - `STORAGES['staticfiles']`: `whitenoise.storage.CompressedManifestStaticFilesStorage`.
  - `STATIC_ROOT = BASE_DIR / 'staticfiles'`.

- [ ] **Step 1: Escribir los tests que fallan.**
  - `test_cookies_seguras_y_hsts_sin_debug`: importar `pokedex.settings` con `DEBUG=False` mediante `importlib.reload` y `mock.patch.dict(os.environ)`. Comprobar `CSRF_COOKIE_SECURE is True`, `SESSION_COOKIE_SECURE is True` y `SECURE_HSTS_SECONDS == 3600`.
  - `test_admin_no_existe`: `GET /admin/` debe dar 404.
- [ ] **Step 2: Correr la suite y confirmar que esos dos fallan.**
- [ ] **Step 3: Implementar en `settings.py`.**
  - Con `not DEBUG`: `CSRF_COOKIE_SECURE`, `SESSION_COOKIE_SECURE`, y `SECURE_HSTS_SECONDS = env.int('SECURE_HSTS_SECONDS', 3600)`.
  - `LOGGING`: handler de consola en el logger raíz y en `pokeapp`, con nivel `env('LOG_LEVEL', default='INFO')`.
  - `CACHES` en memoria y `POKEAPI_CACHE_SECONDS`.
  - `whitenoise.middleware.WhiteNoiseMiddleware` justo después de `SecurityMiddleware`.
  - `STORAGES` con el manifest comprimido y `STATIC_ROOT` dentro del proyecto.
  - Quitar `django.contrib.admin` de `INSTALLED_APPS` y de `pokedex/urls.py`.
  - Los tests que renderizan la home usan `@override_settings(STORAGES=...StaticFilesStorage)` mediante una clase base `PlainStaticTestCase`, porque en los tests no hay manifest.
- [ ] **Step 4: Verificar.** La suite pasa completa. `DEBUG=False SECRET_KEY=x <python> manage.py check --deploy` no muestra W004, W012 ni W016 (W008 se acepta porque nginx ya redirige a HTTPS).
- [ ] **Step 5: Commit** (solo si el usuario lo pide): `feat: endurecer configuración, logging, caché y estáticos con WhiteNoise`.

### Task 2: Servicio de PokeAPI con caché, reintento y validación

**Files:**
- Create: `pokeapp/exceptions.py`. Se mueven ahí `PokemonException`, `InvalidPokemonName`, `PokemonNotFound`, `ExternalAPIError`, `ExternalAPITimeout` y `RateLimitExceeded`.
- Create: `pokeapp/services.py`
- Create: `pokeapp/tests/__init__.py`, `pokeapp/tests/test_services.py`
- Move: `pokeapp/tests.py` → `pokeapp/tests/test_views.py`, con el helper `fake_response` en `pokeapp/tests/helpers.py`.

**Interfaces:**
- Produces (en `services.py`):
  - `normalize_name(query: str) -> str`. Lanza `InvalidPokemonName` si queda vacío, no cumple `^[a-z0-9-]+$` o es un número ≤ 0.
  - `get_json(url: str) -> dict`. Usa caché con clave `pokeapi:<url>` y TTL `POKEAPI_CACHE_SECONDS`, timeout de 8 s y **un** reintento tras 0,5 s solo ante 5xx o timeout. Ni los errores ni el 404 se guardan en caché.
  - `fetch_pokemon(query: str) -> dict` (JSON crudo).
  - Parseo: `parse_summary(raw) -> dict` (`number, name, type, height, weight, sprite`), `parse_stats(raw) -> list`, `parse_abilities(raw) -> list` y `level_up_moves(raw) -> list[dict]` (ordenados por nivel, como el `_parse_moves` actual).

- [ ] **Step 1: Escribir los tests que fallan** en `test_services.py`, con `mock.patch("pokeapp.services.urllib.request.urlopen")` y `cache.clear()` en `setUp`:
  - `test_segunda_busqueda_usa_cache`: dos `fetch_pokemon("pikachu")` producen `urlopen.call_count == 1`.
  - `test_errores_no_se_guardan_en_cache`: primero `HTTPError 500` dos veces (falla con `ExternalAPIError`), después 200. Un nuevo `fetch_pokemon` devuelve datos.
  - `test_reintenta_una_vez_ante_5xx`: `side_effect=[http_error(503), fake_response(PIKACHU)]` devuelve datos y `call_count == 2`. Parchear `time.sleep`.
  - `test_no_reintenta_404`: `call_count == 1` y lanza `PokemonNotFound`.
  - `test_id_no_positivo_devuelve_400`: `normalize_name("0")` y `normalize_name("-5")` lanzan `InvalidPokemonName`.
  - `test_level_up_moves_ordena_y_filtra`: con 3 entradas (`level-up` 5, `machine` 0, `level-up` 1) devuelve los nombres en orden `[nv1, nv5]`.
- [ ] **Step 2: Correrlos y confirmar** que fallan con `ModuleNotFoundError: pokeapp.services`.
- [ ] **Step 3: Implementar** `exceptions.py` y `services.py`. `views.py` importa de ahí y pierde su propio código de fetch y parseo, salvo los movimientos (Task 3).
- [ ] **Step 4: Verificar.** La suite completa pasa, incluidos los 11 tests de vistas que ya existían.
- [ ] **Step 5: Commit:** `refactor: extraer servicio de PokeAPI con caché, reintento y validación`.

### Task 3: Una petición por búsqueda, movimientos en paralelo y health check

**Files:**
- Modify: `pokeapp/services.py`, `pokeapp/views.py`, `pokeapp/urls.py`
- Test: `pokeapp/tests/test_services.py`, `pokeapp/tests/test_views.py`

**Interfaces:**
- Consumes: `fetch_pokemon`, `get_json`, `level_up_moves` y los `parse_*` de la Task 2.
- Produces:
  - `fetch_move_details(moves: list[dict], limit: int = 20) -> list[dict]` con `ThreadPoolExecutor(max_workers=8)`. Conserva el orden por nivel y cada elemento trae `name, level, type, power, accuracy, pp` (`"--"` si viene nulo). Omite el movimiento que lance `PokemonException` y lo registra con `logger.warning`.
  - `get_full_pokemon(query: str) -> dict`: el resumen más `stats`, `abilities` y `moves`.
  - Vistas: `PokemonSearchView` devuelve `get_full_pokemon`. Las 3 vistas GET comparten una base que arma `{"name", "number", <clave>: ...}`, y la parte variable de cada una es una función.
  - `HealthView`: `GET /health/` responde `{"status": "ok"}` con 200 y no llama a PokeAPI.

- [ ] **Step 1: Escribir los tests que fallan.**
  - `test_movimiento_que_falla_se_omite`: con 3 movimientos donde el 2.º da `URLError`, devuelve 2 y en orden.
  - `test_movimientos_limitados_a_20`: con 25 movimientos, `len == 20`.
  - `test_busqueda_devuelve_stats_habilidades_y_movimientos`: el POST responde con las claves `stats`, `abilities` y `moves`.
  - `test_health_responde_ok_sin_pokeapi`: 200, `{"status": "ok"}` y `urlopen.assert_not_called()`.
  - `test_get_stats_abilities_moves_siguen_funcionando`: los 3 GET dan 200 y conservan su forma actual.
- [ ] **Step 2: Correrlos y confirmar** que fallan.
- [ ] **Step 3: Implementar.**
- [ ] **Step 4: Verificar.** La suite pasa. Con `runserver`, `curl` a la búsqueda de `pikachu` dos veces: la segunda tarda menos de 0,1 s gracias a la caché.
- [ ] **Step 5: Commit:** `perf: una petición por búsqueda, movimientos en paralelo y /health/`.

### Task 4: Favicon

**Files:**
- Create: `static/favicon.svg`, `static/favicon.ico`, `static/apple-touch-icon.png`
- Script en `<scratchpad>/gen_favicon.py` (no se versiona).
- Modify: `pokeapp/templates/home.html`, `pokedex/urls.py`
- Test: `pokeapp/tests/test_views.py`

**Interfaces:**
- Produces: la ruta `favicon.ico`, que es un `RedirectView` permanente a `static('favicon.ico')`.

- [ ] **Step 1: Escribir los tests que fallan.**
  - `test_favicon_ico_redirige_al_estatico`: `GET /favicon.ico` da 301 y su `Location` termina en `favicon.ico`.
  - `test_home_enlaza_favicon`: la home contiene `rel="icon"` y `apple-touch-icon`.
- [ ] **Step 2: Correrlos y confirmar** que fallan (404 y la cadena no aparece).
- [ ] **Step 3: Generar los iconos.**
  - Una matriz de 16×16 con la paleta de la spec. El SVG usa `<rect>` por píxel y `shape-rendering="crispEdges"`.
  - Los PNG se escriben con `zlib` y `struct`, escalando con vecino más cercano a 32 y 180.
  - El ICO incrusta los PNG de 16 y 32.
  - Agregar los `<link>` en el `<head>`.
- [ ] **Step 4: Verificar.** Los tests pasan. Abrir `favicon.svg` y los PNG con la herramienta Read para revisarlos visualmente.
- [ ] **Step 5: Commit:** `feat: agregar favicon pixel art de Pokédex`.

### Task 5: Front modular, accesible y con una sola petición

**Files:**
- Create: `static/js/api.js` (clases de error, `ERROR_BY_STATUS`, `readJsonBody`, `handleApiResponse`, `fetchWithValidation` y `searchPokemon(query, csrfToken) -> Promise<Object>`).
- Create: `static/js/render.js` (`renderPokemon`, `renderError`, `renderLoading` y la cuadrícula de movimientos).
- Create: `static/img/pokemon-placeholder.svg`
- Modify: `static/js/main.js` (solo estado y eventos), `static/css/main.css` (las clases que reemplazan los estilos inline), `pokeapp/templates/home.html` (`type="module"`, `<label class="visually-hidden">`, `aria-live="polite"` en `#pokemon-result` y botón `#skip-intro`).
- Test: `<scratchpad>/jstest/errores.test.mjs`, adaptado para importar `api.js` directamente (ya no necesita `vm`).

- [ ] **Step 1: Adaptar la prueba de Node y agregar casos.**
  - Importar `api.js` como módulo y conservar los 10 casos actuales.
  - `searchPokemon` hace **un solo** `fetch` (contando las llamadas con un `fetch` falso).
- [ ] **Step 2: Correrla y confirmar** que falla porque `api.js` no existe.
- [ ] **Step 3: Implementar.**
  - Mover el código de `main.js` sin cambiar su comportamiento.
  - Todo texto que venga del servidor se inserta con `textContent` o escapado.
  - `onerror` usa `/static/img/pokemon-placeholder.svg`.
  - El botón "Saltar intro" oculta el video y muestra la Pokédex, igual que `onended`.
- [ ] **Step 4: Verificar.**
  - La prueba de Node pasa y `node --check` pasa en cada archivo.
  - `runserver` y `deploy/smoke_test.py http://127.0.0.1:8000` dan 11/11.
  - En el navegador del usuario o con curl: la home carga los 3 módulos con 200.
- [ ] **Step 5: Commit:** `refactor: front en módulos, sin estilos inline y accesible`.

### Task 6: Assets ligeros, fuente y Docker

**Files:**
- Create: `static/img/gbp-bg.webp` (conversión con Pillow en el venv del scratchpad, sin que pase a ser dependencia), `static/fonts/PressStart2P-Regular.ttf` y su `OFL.txt` (desde `github.com/google/fonts/ofl/pressstart2p`).
- Delete: `static/img/gb-bg.png`, `static/img/gbp-bg.png` (reemplazado) y `.gitignore.bak`.
- Modify: `static/css/main.css` (`@font-face` con `font-display: swap`, fondo en `.webp` y URLs relativas `../img/`), `home.html` (`<audio preload="none">`).
- Create: `.dockerignore` (`.env`, `.env.*`, `.git`, `pokeenv/`, `db.sqlite3`, `__pycache__/`, `*.pyc`, `docs/`, `deploy/`, `.claude/`, `staticfiles/`).
- Modify: `Dockerfile` (usuario `app` sin privilegios, `HEALTHCHECK` con `python -c urllib…/health/`), `docker-compose.yml` (`env_file: .env` y `ports: "127.0.0.1:8002:8002"`), `deploy/remote.sh` (`health()` usa `/health/` y **se elimina `docker image prune -f`**, que es global y afecta a las imágenes de otros proyectos), `deploy/smoke_test.py` (agregar el check de `/health/`).
- Git: `git rm --cached db.sqlite3` y todos los `*.pyc` versionados.

- [ ] **Step 1: Verificar el estado de partida.** `grep` confirma que nada referencia `gb-bg.png`. Anotar el peso actual del fondo (1,93 MB).
- [ ] **Step 2: Hacer los cambios.**
- [ ] **Step 3: Verificar.**
  - `docker build` funciona.
  - `docker run --env-file <archivo temporal con DEBUG=False y SECRET_KEY de prueba>`: `docker inspect` muestra `healthy`, `whoami` da `app`, el `.env` **no** está en la imagen (`docker run … ls -a /app`) y la home da 200.
  - Los estáticos se sirven con hash, `Cache-Control: max-age=315360000` y `Content-Encoding: gzip` (con `Accept-Encoding`).
  - El `.webp` pesa menos de 400 KB.
  - La suite de tests pasa.
- [ ] **Step 4: Commit:** `build: imagen sin secretos ni root, healthcheck y assets ligeros`.

### Task 7: README

**Files:**
- Modify: `README.md`. Conservar las secciones del curso y agregar: requisitos, cómo correrlo en local (venv, `.env` con `DEBUG=True`, `runserver`), la tabla de variables de entorno, los tests, Docker y el despliegue (`/desplegar`, `remote.sh` y el smoke test).

- [ ] **Step 1: Escribir.**
- [ ] **Step 2: Verificar.** Seguir los pasos de "local" en un venv nuevo: `pip install -r requirements.txt`, test y `runserver` dan 200.
- [ ] **Step 3: Commit:** `docs: guía de instalación, configuración y despliegue`.

### Task 8: Despliegue en el VPS (con confirmación en cada paso)

- [ ] **Step 1 [CONFIRMAR]:** push y fast-forward de `main` (lo hace el usuario si el permiso sigue bloqueado).
- [ ] **Step 2 [CONFIRMAR]:** respaldar `/etc/nginx/sites-available/PokeApi` en `/root/backups/pokeapi-<fecha>/` y editarlo:
  - `proxy_pass http://127.0.0.1:8002;`
  - quitar `location ^~ /static/` (ahora sirve WhiteNoise).
  - Después `nginx -t` y `systemctl reload nginx`. Si `nginx -t` falla, se restaura el respaldo y no se recarga.
  - Va **antes** del deploy: el contenedor actual escucha en `0.0.0.0`, que incluye `127.0.0.1`, así que no hay corte. Solo se toca el server block de PokeApi.
- [ ] **Step 3 [CONFIRMAR]:** el usuario corre `/desplegar` (`git pull` y `docker compose up -d --build`).
- [ ] **Step 4: Verificar.**
  - El smoke test en producción da 12/12.
  - `curl http://185.148.129.220:8002/` desde fuera no conecta.
  - `curl -I` de un estático muestra caché larga y gzip.
  - Los logs no tienen tracebacks.
  - El favicon se ve en la pestaña (lo confirma el usuario).
