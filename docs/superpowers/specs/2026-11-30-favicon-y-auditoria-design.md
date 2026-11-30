# Favicon y mejoras de la auditoría: diseño

Aprobado por el usuario el 2026-11-30 (favicon completo + todos los puntos de la auditoría, salvo borrar `static/data/custom_pokemon.json` y `static/img/gun.jpg`, que se conservan para el futuro Pokémon personalizado "Martin").

## Intención

La Pokédex ya funciona en producción. Ahora se quiere que sea rápida, segura, mantenible y accesible, sin cambiar su estética Game Boy, y darle identidad con un favicon.

## Objetivos

- **Favicon (U3):** un Pokédex en pixel art con la paleta del sitio: carcasa `#ff7b00`, pantalla `#2a9d8f`, borde `#333` y luz azul. Archivos `favicon.svg`, `favicon.ico` (16 y 32) y `apple-touch-icon.png` (180), generados con un script de Python estándar que no se queda en el repo. Los `<link>` van en `home.html` y `/favicon.ico` redirige al estático.
- **Rendimiento:**
  - R1: una sola petición por búsqueda y movimientos en paralelo.
  - R2: caché de 24 h para pokémon y movimientos.
  - R3: estáticos con nombres versionados, caché larga y compresión (WhiteNoise), fondo en WebP y audio con `preload="none"`.
  - R4: un reintento ante 5xx o timeout.
- **Robustez:**
  - B1: `GET /health/`.
  - B2: `LOGGING` a consola.
  - B3: los IDs ≤ 0 se rechazan con 400.
- **Seguridad:**
  - S1: gunicorn solo escucha en `127.0.0.1` del VPS.
  - S2: HSTS y cookies `Secure` cuando `DEBUG=False`.
  - S3: sin `/admin/`.
- **Docker:**
  - D1: `.dockerignore` y `env_file`.
  - D2: usuario sin privilegios, `HEALTHCHECK` y `STATIC_ROOT` dentro del proyecto.
  - D3: dejar de versionar `db.sqlite3` y `.pyc`.
- **Código:**
  - C1: `pokeapp/services.py` separado de las vistas.
  - C2: front en módulos ES y sin estilos inline.
  - C3: borrar `gb-bg.png` y `.gitignore.bak` y crear el placeholder que falta.
- **UX:**
  - U1: fuente Press Start 2P autoalojada.
  - U2: estado de carga, `aria-live`, `<label>` y botón "Saltar intro".
- **Pruebas y documentación:** tests con `unittest.mock` y un README que explique cómo correrlo en local, las variables de entorno y el despliegue.

## No objetivos

- El Pokémon "Martin" (será la siguiente tarea).
- Cambiar el diseño visual.
- Agregar base de datos o modelos.
- Agregar dependencias de Python. La caché usa `LocMemCache`, la concurrencia `concurrent.futures` y la compresión el WhiteNoise que ya está instalado.

## Restricciones

- Errores JSON con la forma `{"error": true, "message": "..."}`.
- Los GET `/api/pokemon/<nombre>/{moves,stats,abilities}/` se mantienen, porque el README del curso los presenta como requisito.
- Cualquier cambio en el VPS (nginx, compose, rebuild) se hace con respaldo previo y confirmación explícita.

## Enfoques considerados

- **Estáticos:**
  - (a) nginx con `expires` sobre la carpeta fuente. Es simple, pero al no tener nombres versionados, los navegadores seguirían usando un `main.js` viejo después de cada despliegue.
  - (b) WhiteNoise con `CompressedManifestStaticFilesStorage`. Los nombres llevan hash, la caché es de un año y los archivos se sirven comprimidos con gzip. Nginx solo hace proxy. **Elegido** porque resuelve la caché sin que haga falta forzar la recarga.
- **Una sola petición:**
  - (a) que el POST de búsqueda devuelva todo y los GET se mantengan;
  - (b) un endpoint nuevo.
  - **Elegido (a)**: el front hace 1 petición en vez de 4 y no se rompe la API existente.
- **Concurrencia de movimientos:** `ThreadPoolExecutor` con 8 hilos (ya forma parte de Python), elegido frente a `asyncio`, que obligaría a cambiar el cliente HTTP y las vistas.

## Lo que queda a criterio del implementador

Los nombres internos, el orden de las reglas de CSS y los textos de ayuda de accesibilidad.
