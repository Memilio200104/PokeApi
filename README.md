# Pokédex con PokeAPI (Django)

Pokédex con estética Game Boy Advance que consulta la [PokeAPI](https://pokeapi.co/). Empezó como proyecto final del curso de Clean Code de Mastermind y hoy está en producción en **https://pokeapi.emilioariza.site**.

## Arquitectura

| Archivo | Responsabilidad |
|---|---|
| `pokeapp/services.py` | Integración con PokeAPI: peticiones HTTP con timeout, un reintento ante fallos pasajeros y caché de 24 h; normalización de la entrada y parseo de los datos. Es el único lugar que conoce la URL de PokeAPI. |
| `pokeapp/data/custom_pokemon.json` | Pokémon personalizados (easter eggs). Solo aparecen buscándolos por su nombre exacto (sin importar mayúsculas ni tildes); fuera de `static/` para que no se puedan descargar. |
| `pokeapp/exceptions.py` | Errores controlados de la app. Cada uno conoce su mensaje y su código HTTP. |
| `pokeapp/views.py` | Vistas delgadas. `BasePokemonView.dispatch` convierte cualquier error en `{"error": true, "message": "..."}`. |
| `pokeapp/urls.py`, `pokedex/urls.py` | Rutas de la app, `/health/` y `/favicon.ico`. |
| `static/js/api.js` | Peticiones al backend y errores diferenciados (400, 404, 429, 5xx, sin conexión y respuestas inesperadas). |
| `static/js/nav.js` | Reglas de navegación con las flechas (el #0 personalizado lleva a Bulbasaur). |
| `static/js/render.js` | HTML de resultados. Todo dato que viene del servidor se escapa. |
| `static/js/main.js` | Estado y eventos de la interfaz. |

`models.py` está vacío a propósito. La app es un intermediario de una fuente externa, y persistir sus datos duplicaría la "única fuente de verdad"; para la velocidad está la caché.

### Endpoints

| Método y ruta | Respuesta |
|---|---|
| `POST /api/pokemon/search/` (campo `pokemon`) | Todo lo que muestra la Pokédex en una sola petición: datos, `stats`, `abilities` y `moves` (hasta 20 movimientos por nivel, pedidos en paralelo). |
| `GET /api/pokemon/<nombre>/stats/` | Estadísticas base. |
| `GET /api/pokemon/<nombre>/abilities/` | Habilidades, indicando si son ocultas. |
| `GET /api/pokemon/<nombre>/moves/` | Movimientos aprendidos por nivel, con tipo, poder, precisión y PP. |
| `GET /health/` | `{"status": "ok"}` para Docker y el despliegue (no llama a PokeAPI). |

### Errores

| Código | Cuándo |
|---|---|
| 400 | Entrada vacía, con caracteres no válidos o un ID ≤ 0. |
| 404 | El Pokémon no existe. |
| 429 | PokeAPI limitó las peticiones. |
| 502 | No se pudo conectar con PokeAPI. |
| 504 | PokeAPI tardó demasiado (timeout de 8 s, con un reintento). |
| 500 | Error interno (queda en los logs). |

## Correr en local

Requisitos: Python 3.13.

```bash
python -m venv pokeenv
pokeenv\Scripts\activate            # Linux/macOS: source pokeenv/bin/activate
pip install -r requirements.txt
```

Crea un archivo `.env` en la raíz con:

```
DEBUG=True
```

Con eso basta en local. Después:

```bash
python manage.py runserver          # http://127.0.0.1:8000
```

### Variables de entorno

| Variable | Por defecto | Uso |
|---|---|---|
| `DEBUG` | `False` | `True` solo en desarrollo. |
| `SECRET_KEY` | clave de desarrollo si `DEBUG=True` | **Obligatoria en producción**: sin ella, la app no arranca con `DEBUG=False`. |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | En producción: el dominio (con y sin `www`), `127.0.0.1` y `localhost` (el health check los usa). |
| `CSRF_TRUSTED_ORIGINS` | vacío | Orígenes extra, con formato `https://dominio`. El propio dominio ya funciona detrás de nginx con HTTPS. |
| `SECURE_HSTS_SECONDS` | `3600` sin debug | Duración de HSTS. Súbela cuando todo el dominio sea estable en HTTPS. |
| `POKEAPI_CACHE_SECONDS` | `86400` | Tiempo que se cachean las respuestas de PokeAPI. |
| `LOG_LEVEL` | `INFO` | Nivel de los logs de consola. |

## Tests

```bash
python manage.py test               # requiere DEBUG=True en el .env o en el entorno
```

Pruebas del front (Node, sin dependencias):

```bash
node tests/js/api.test.mjs
node tests/js/nav.test.mjs
node tests/js/render.test.mjs
```

Los tests usan `unittest.mock` y nunca llaman a la PokeAPI real. Cubren:
- búsqueda y validación de entrada;
- los errores 400, 404, 429, 502 y 504;
- caché y reintento;
- movimientos en paralelo;
- CSRF detrás de un proxy HTTPS;
- configuración de producción, health check y favicon;
- versionado de estáticos.

## Docker

```bash
docker compose up -d --build        # escucha solo en 127.0.0.1:8002
```

- Las variables llegan desde `.env` por `env_file`. El `.env` **no** entra a la imagen (`.dockerignore`). El archivo es **obligatorio**: si falta, `docker compose up` se detiene con `env file .env not found`, que es preferible a arrancar sin `SECRET_KEY`.
- La app corre con gunicorn (3 workers) y un usuario sin privilegios. Docker comprueba `/health/` cada 30 s.
- Los estáticos los sirve WhiteNoise: nombres con hash, gzip y caché de un año.

## Despliegue (VPS)

Producción corre en un VPS compartido con otros proyectos. nginx termina HTTPS y hace proxy a `127.0.0.1:8002`.

1. Lleva los cambios a `main` en GitHub.
2. Desde Claude Code, ejecuta `/desplegar`. Lo que hace:
   - corre los tests y la prueba de humo en local;
   - revisa el estado del VPS;
   - despliega con `deploy/remote.sh` (`git pull` + `docker compose up -d --build` + health check en `/health/`);
   - repite la prueba de humo en producción.
3. A mano:
   ```bash
   ssh pokedex-vps 'bash -s' -- status   /opt/pokevenv/PokeApi main 8002 < deploy/remote.sh
   ssh pokedex-vps 'bash -s' -- deploy   /opt/pokevenv/PokeApi main 8002 < deploy/remote.sh
   ssh pokedex-vps 'bash -s' -- rollback /opt/pokevenv/PokeApi main 8002 < deploy/remote.sh
   python deploy/smoke_test.py         # usa PROD_URL de deploy/vps.conf
   ```

`remote.sh deploy` aborta si algún `proxy_pass` de nginx no va a `127.0.0.1:8002` o si nginx sirve `/static/` sin respaldo hacia la app (`try_files $uri @pokedex_app`): la app escucha solo en localhost y sus estáticos llevan hash. Si se hace rollback a una versión anterior a ese cambio (`b127f51` o previas), hay que restaurar también el respaldo de nginx.

Reglas del VPS: solo se toca el bloque de nginx de PokeApi y el `docker compose` de este proyecto. Nada de `docker * prune` ni de configuración global. Siempre respaldo antes de cambiar algo y `nginx -t` antes de recargar.

## Prácticas de Clean Code aplicadas

- **Separación de capas:** la integración con PokeAPI (`services.py`) no conoce las vistas, y las vistas no conocen URLs ni formatos de PokeAPI. Cambiar de proveedor solo toca el servicio.
- **Control de flujo con excepciones:** una jerarquía de `PokemonException`, donde cada error lleva su código HTTP. `dispatch` las captura en un solo lugar, sin `if/else` anidados.
- **Sin duplicación:** las tres vistas GET comparten `PokemonDetailView` y solo definen qué extraen.
- **Nombres claros y funciones pequeñas.** Hay docstrings en el contrato público y comentarios solo cuando explican el *por qué* (por ejemplo, el límite de 20 movimientos o el `SECURE_PROXY_SSL_HEADER`).

## Créditos

- Fuente [Press Start 2P](https://fonts.google.com/specimen/Press+Start+2P), con licencia SIL Open Font License (`static/fonts/OFL.txt`).
- Datos de [PokeAPI](https://pokeapi.co/).
