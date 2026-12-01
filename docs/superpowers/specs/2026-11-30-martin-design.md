# Pokémon personalizado "Martin": diseño

Aprobado por el usuario el 2026-11-30.

## Intención

Un easter egg para el socio del usuario, Martin, que dio su consentimiento por escrito. Si alguien busca "Martin" en la Pokédex, aparece como un Pokémon más, con humor sobre lo que lo caracteriza: el desarrollo de software, el liderazgo, decir tonterías y la fiesta.

## Objetivos

- Que aparezca **solo si se busca por su nombre**: `martin`, `MARTIN`, `  Martin ` y `martín` con tilde.
- Buscar el número `0` sigue respondiendo 400.
- Con las flechas no se llega a él, pero desde su ficha la flecha ▶ lleva a Bulbasaur (#1).
- La ficha tiene el mismo formato que la de cualquier Pokémon de la búsqueda.

## No objetivos

- Que aparezca en los GET `/api/pokemon/<nombre>/{stats,abilities,moves}/`. El front solo usa la búsqueda.
- Agregar más Pokémon personalizados, aunque el formato de datos (una lista) lo permitirá.

## Anti-objetivos

- Que se pueda descubrir sin buscarlo. Por eso el JSON deja de estar en `static/` y no se puede descargar.

## Contenido (inventado por Claude, aprobado por el usuario)

- **Número:** 0.
- **Tipo:** `dev-fiestero`.
- **Altura y peso:** 90 / 90, que el front muestra como 9 m / 9 kg.
- **Foto:** `static/img/martin.webp`, a 300 px, generada a partir de `gun.jpg`, que se conserva.
- **Habilidades (ninguna oculta):**
  - desarrollo de software
  - liderazgo nato
  - decir tonterías
  - drogarse a lo loco lol wtf jajaja
- **Stats:** cafeína 100 · debugging 95 · liderazgo 90 · tonterías 999 · fiesta 999 · horas de sueño 3.
- **Movimientos** (nombre, nivel, tipo, poder, precisión, PP):

| Movimiento | Nv. | Tipo | Poder | Prec. | PP |
|---|---|---|---|---|---|
| punch | 1 | normal | 40 | 100 | 35 |
| kick | 10 | lucha | 60 | 95 | 25 |
| commit sin tests | 15 | siniestro | 70 | 60 | 20 |
| junta que pudo ser un correo | 20 | psíquico | -- | 100 | 10 |
| deploy en viernes | 30 | fuego | 120 | 50 | 5 |
| tonteríazo | 35 | hada | 90 | 100 | 15 |
| viaje astral lol | 40 | psíquico | 200 | 30 | 1 |
| afterparty infinita | 45 | veneno | 100 | 85 | 10 |
| gun-blast | 50 | acero | 150 | 70 | 5 |

## Enfoques

- **(a) Backend (elegido):** la búsqueda revisa primero los Pokémon personalizados y, si no hay coincidencia, consulta PokeAPI. Comparte la forma de la respuesta, el manejo de errores y los tests.
- **(b) Front:** interceptar la búsqueda en el JS. Descartado: duplica lógica, deja a Martin fuera de los tests y obliga a publicar los datos.

## Diseño

- **Datos:** `custom_pokemon.json` se mueve de `static/data/` a `pokeapp/data/`, que no se publica. La lista contiene la ficha completa con la forma de la búsqueda.
- **Búsqueda:**
  - `services.find_custom_pokemon(query) -> dict | None` compara solo el nombre, sin importar mayúsculas, espacios externos ni tildes (con `unicodedata`).
  - `get_full_pokemon` la llama **antes** de `normalize_name`, porque la validación actual rechaza la "í".
  - El archivo se lee una sola vez por proceso.
- **Front:** el número `0` se trata como un Pokémon válido. Hoy `if (STATE.currentId)` lo toma como "sin Pokémon" y desactivaría las flechas.
- **Foto:** se usa `{% static %}`. Como la ruta la sirve el backend, la ficha usa la URL versionada con `static()`.
