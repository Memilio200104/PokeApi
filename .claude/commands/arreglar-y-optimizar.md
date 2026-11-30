---
description: Diagnostica y corrige el error de comunicación y luego optimiza todo el proyecto
---

Mi Pokédex (Django + PokeAPI) muestra "Ocurrió un problema de comunicación con el servidor." con CUALQUIER consulta, tanto en local como en mi VPS (https://pokeapi.emilioariza.site, Docker + gunicorn). Quiero arreglarlo y luego optimizar y mejorar todo el código.

Lee CLAUDE.md y respétalo (en especial: no te pongas como coautor en nada, no hagas commit/push sin que te lo pida, no leas el .env). Trabaja en fases y detente al final de cada una con un resumen corto.

## Fase 1: Diagnóstico (causa raíz, sin adivinar)
1. Revisa `pokeapp/views.py`, `pokedex/settings.py`, `static/js/main.js`, Dockerfile, docker-compose.yml y requirements.txt.
2. Levanta el proyecto en local y reproduce el error. Mira la respuesta real de cada endpoint (código HTTP y cuerpo) con `curl` o el cliente de pruebas de Django, y los logs. Distingue si falla: el POST de búsqueda (¿403 CSRF?, ¿400 DisallowedHost?), la llamada del backend a pokeapi.co (¿502?, ¿SSL?, ¿timeout?) o el parseo en el front.
3. Revisa las hipótesis de CLAUDE.md y descarta cada una con evidencia.
4. Para el VPS, dime qué comandos de solo lectura quieres que corra yo (`docker logs`, `docker compose ps`, config de nginx, `curl` desde el contenedor a pokeapi.co) y por qué. No cambies nada allí.
5. Entrégame la causa raíz demostrada (local y VPS pueden tener causas distintas) y el arreglo propuesto.

## Fase 2: Corrección
- Aplica el arreglo mínimo y pruébalo con: número ("2"), nombre ("pikachu"), mayúsculas, con espacios, inexistente y vacío.
- Haz que el front distinga los errores: 404, entrada inválida, 502/sin conexión, 429/límite de peticiones, 500. Que un 403/HTML inesperado no se muestre como falla de comunicación sin pista.
- Dame los pasos exactos para desplegarlo en el VPS y comprobar que funciona.

## Fase 3: Auditoría priorizada
Antes de cambiar nada más, lista los problemas por impacto/esfuerzo en estas áreas y espera mi visto bueno:
- Rendimiento: unificar las 4 peticiones por búsqueda, no repetir llamadas a PokeAPI, caché (Django cache con TTL o `lru_cache`) de pokémon y movimientos, `timeout` y reintentos, llamadas concurrentes para los movimientos, compresión y cabeceras de caché de estáticos (WhiteNoise bien configurado), video/audio/imágenes pesadas.
- Robustez: logging útil, health check, manejo de errores centralizado, validación de entrada (el `replace(' ', '%20')` manual, IDs fuera de rango).
- Seguridad/configuración: `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `SECURE_PROXY_SSL_HEADER`, cookies seguras, HSTS, sin secretos en el repo.
- Dependencias y Docker: requirements limpio y fijado (falta `django-environ`, sobran `pipreqs`/`docopt`/`yarg`/`requests`), imagen ligera, usuario no root, `.dockerignore`, `collectstatic` correcto, healthcheck.
- Código: duplicación en `views.py`, mejor estructura (servicio para PokeAPI separado de las vistas), `main.js` modular, limpieza de código muerto.
- UX/accesibilidad: estados de carga, teclado, contraste, responsive.
- Pruebas: tests con `unittest.mock` para PokeAPI (búsqueda, errores, 404, timeout) y para las vistas.
- Documentación: README con cómo correr en local y desplegar en el VPS.

## Fase 4: Implementación
Aplica lo aprobado en cambios pequeños, probando cada uno, y corre los tests. Al final resume qué se arregló, qué se mejoró y qué queda pendiente. No hagas commit ni push; yo te lo pediré.
