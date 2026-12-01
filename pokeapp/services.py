"""Integración con PokeAPI: peticiones HTTP (timeout, reintento, caché) y parseo de datos."""

import copy
import json
import logging
import re
import socket
import time
import unicodedata
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, wait
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.templatetags.static import static

from .exceptions import (
    ExternalAPIError,
    ExternalAPITimeout,
    InvalidPokemonName,
    PokemonException,
    PokemonNotFound,
    RateLimitExceeded,
)

logger = logging.getLogger(__name__)

POKEAPI_BASE_URL = 'https://pokeapi.co/api/v2'
TIMEOUT_SECONDS = 8
RETRY_DELAY_SECONDS = 0.5
REQUEST_HEADERS = {'User-Agent': 'pokedexdj/1.0'}
# Nombres de PokeAPI: palabras en minúsculas/dígitos unidas por un guion ("mr-mime", "ho-oh", "25").
VALID_NAME = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')
NUMERIC_ID = re.compile(r'^-?[0-9]+$')


class _Retryable(Exception):
    """Fallo transitorio (5xx o timeout) que merece un segundo intento."""

    def __init__(self, error):
        super().__init__(str(error))
        self.error = error


def normalize_name(query):
    """Convierte la entrada del usuario al formato de PokeAPI o lanza InvalidPokemonName."""
    normalized = '-'.join(str(query or '').lower().split())
    if not VALID_NAME.match(normalized):
        raise InvalidPokemonName()
    if NUMERIC_ID.match(normalized) and int(normalized) <= 0:
        raise InvalidPokemonName()
    return normalized


def _request_json(url):
    """Una petición a PokeAPI, traduciendo cada fallo a un error de la aplicación."""
    request = urllib.request.Request(url, headers=REQUEST_HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as err:
        if err.code == 404:
            raise PokemonNotFound()
        if err.code == 429:
            raise RateLimitExceeded()
        logger.error("PokeAPI respondió HTTP %s para %s", err.code, url)
        if err.code >= 500:
            raise _Retryable(ExternalAPIError())
        raise ExternalAPIError()
    except (socket.timeout, TimeoutError):
        logger.error("Timeout consultando PokeAPI: %s", url)
        raise _Retryable(ExternalAPITimeout())
    except urllib.error.URLError as err:
        # urllib envuelve el timeout al conectar en URLError: también es reintentable.
        if isinstance(err.reason, (socket.timeout, TimeoutError)):
            logger.error("Timeout conectando con PokeAPI: %s", url)
            raise _Retryable(ExternalAPITimeout())
        logger.error("Fallo consultando PokeAPI (%s): %s", url, err)
        raise ExternalAPIError()
    except ValueError as err:
        logger.error("Respuesta no válida de PokeAPI (%s): %s", url, err)
        raise ExternalAPIError()


def get_json(url):
    """GET a PokeAPI; reintenta una vez ante 5xx o timeout."""
    try:
        return _request_json(url)
    except _Retryable:
        time.sleep(RETRY_DELAY_SECONDS)
        try:
            return _request_json(url)
        except _Retryable as retry:
            raise retry.error


def _cached(key, producer):
    """Devuelve el valor cacheado o lo calcula. Los errores (excepciones) nunca se cachean."""
    value = cache.get(key)
    if value is None:
        value = producer()
        cache.set(key, value, settings.POKEAPI_CACHE_SECONDS)
    return value


def fetch_pokemon(query):
    """JSON crudo de PokeAPI para un nombre o ID introducido por el usuario (sin caché)."""
    return get_json(f'{POKEAPI_BASE_URL}/pokemon/{normalize_name(query)}')


def parse_summary(raw):
    """Atributos principales del Pokémon."""
    return {
        'number': str(raw['id']),
        'name': raw['name'].capitalize(),
        'type': raw['types'][0]['type']['name'],
        'height': raw['height'],
        'weight': raw['weight'],
        'sprite': raw['sprites']['front_default'],
    }


def parse_stats(raw):
    return [{'name': s['stat']['name'], 'base_stat': s['base_stat']} for s in raw.get('stats', [])]


def parse_abilities(raw):
    return [
        {'name': a['ability']['name'], 'is_hidden': a['is_hidden']}
        for a in raw.get('abilities', [])
    ]


def level_up_moves(raw):
    """Movimientos aprendidos por nivel (nivel > 0), ordenados por nivel."""
    moves = []
    for entry in raw.get('moves', []):
        for detail in entry['version_group_details']:
            if detail['move_learn_method']['name'] == 'level-up' and detail['level_learned_at'] > 0:
                moves.append({
                    'name': entry['move']['name'],
                    'url': entry['move']['url'],
                    'level': detail['level_learned_at'],
                })
                break
    return sorted(moves, key=lambda move: move['level'])


MAX_MOVES = 20
MOVE_WORKERS = 8
# Tiempo máximo para el detalle de los movimientos: con PokeAPI lenta se devuelven los
# que hayan llegado, en vez de que gunicorn corte la petición y el usuario vea un 502.
MOVES_TIME_BUDGET_SECONDS = 10


def get_pokemon(query):
    """Datos parseados del Pokémon (lo que muestra la Pokédex), cacheados en poco espacio."""
    name = normalize_name(query)

    def load():
        raw = get_json(f'{POKEAPI_BASE_URL}/pokemon/{name}')
        return {
            **parse_summary(raw),
            'stats': parse_stats(raw),
            'abilities': parse_abilities(raw),
            'level_up_moves': level_up_moves(raw)[:MAX_MOVES],
        }

    return _cached(f'pokemon:{name}', load)


def _move_info(url):
    details = get_json(url)
    try:
        return {
            'type': details['type']['name'],
            'power': details.get('power') or '--',
            'accuracy': details.get('accuracy') or '--',
            'pp': details.get('pp') or '--',
        }
    except (KeyError, TypeError, AttributeError) as err:
        # Respuesta de PokeAPI con forma inesperada: es un fallo externo, no un bug nuestro.
        logger.warning("Detalle de movimiento con formato inesperado (%s): %r", url, err)
        raise ExternalAPIError()


def _move_detail(move):
    """Detalle de un movimiento, o None si PokeAPI falla para ese movimiento."""
    try:
        info = _cached(f"move:{move['url']}", lambda: _move_info(move['url']))
    except PokemonException as e:
        logger.warning("No se pudo obtener detalle del movimiento %s: %s", move['name'], e)
        return None
    return {'name': move['name'], 'level': move['level'], **info}


def fetch_move_details(moves, limit=MAX_MOVES):
    """Detalle de los primeros `limit` movimientos en paralelo, en orden y con tiempo máximo."""
    executor = ThreadPoolExecutor(max_workers=MOVE_WORKERS)
    futures = [executor.submit(_move_detail, move) for move in moves[:limit]]
    done, pending = wait(futures, timeout=MOVES_TIME_BUDGET_SECONDS)
    if pending:
        logger.warning("%s movimientos superaron el tiempo máximo y se omiten", len(pending))
    # No esperar a los hilos atrasados: terminan solos por su propio timeout.
    executor.shutdown(wait=False, cancel_futures=True)
    results = [future.result() for future in futures if future in done]
    return [move for move in results if move is not None]


# Pokémon personalizados (easter eggs): fuera de static/ para que no se puedan descargar.
CUSTOM_POKEMON_FILE = Path(__file__).resolve().parent / 'data' / 'custom_pokemon.json'


def _simplify(text):
    """Para comparar nombres sin importar mayúsculas, espacios externos ni tildes."""
    decomposed = unicodedata.normalize('NFKD', str(text or '').strip().lower())
    return ''.join(char for char in decomposed if not unicodedata.combining(char))


# Claves obligatorias de cada ficha y de sus listas (mismo formato que devuelve la búsqueda).
CUSTOM_FIELDS = {'number': int, 'name': str, 'type': str, 'height': (int, float),
                 'weight': (int, float), 'sprite': str, 'abilities': list, 'stats': list, 'moves': list}
CUSTOM_LIST_FIELDS = {
    'abilities': ('name', 'is_hidden'),
    'stats': ('name', 'base_stat'),
    'moves': ('name', 'level', 'type', 'power', 'accuracy', 'pp'),
}


def _is_valid_custom(entry):
    if not isinstance(entry, dict):
        return False
    if any(not isinstance(entry.get(key), kind) for key, kind in CUSTOM_FIELDS.items()):
        return False
    return all(
        isinstance(item, dict) and all(key in item for key in keys)
        for field, keys in CUSTOM_LIST_FIELDS.items()
        for item in entry[field]
    ) and all(isinstance(move['level'], int) for move in entry['moves'])


@lru_cache(maxsize=1)
def _load_custom_pokemon():
    """Lee y valida el archivo una vez por proceso. Si no se puede leer lanza la excepción,
    que lru_cache no guarda: el siguiente intento vuelve a leerlo."""
    with open(CUSTOM_POKEMON_FILE, encoding='utf-8') as handle:
        entries = json.load(handle)
    if not isinstance(entries, list):
        raise ValueError('se esperaba una lista de fichas')
    valid = {}
    for entry in entries:
        if _is_valid_custom(entry):
            valid[_simplify(entry['name'])] = entry
        else:
            name = entry.get('name', '?') if isinstance(entry, dict) else '?'
            logger.error("Ficha personalizada '%s' inválida en %s: se ignora", name, CUSTOM_POKEMON_FILE)
    return valid


def _custom_pokemon():
    """Fichas válidas por nombre; si el archivo falla, la Pokédex sigue solo con PokeAPI."""
    try:
        return _load_custom_pokemon()
    except (OSError, ValueError) as err:
        logger.error("No se pudieron cargar los Pokémon personalizados (%s): %s", CUSTOM_POKEMON_FILE, err)
        return {}


def find_custom_pokemon(query):
    """Ficha de un Pokémon personalizado buscado por su nombre exacto (nunca por número)."""
    entry = _custom_pokemon().get(_simplify(query))
    if entry is None:
        return None
    pokemon = copy.deepcopy(entry)
    pokemon['number'] = str(pokemon['number'])
    pokemon['sprite'] = static(pokemon['sprite'])
    pokemon['moves'] = sorted(pokemon['moves'], key=lambda move: move['level'])
    return pokemon


def get_full_pokemon(query):
    """Todo lo que muestra la Pokédex en una sola respuesta."""
    custom = find_custom_pokemon(query)
    if custom is not None:
        return custom
    pokemon = get_pokemon(query)
    data = {key: value for key, value in pokemon.items() if key != 'level_up_moves'}
    data['moves'] = fetch_move_details(pokemon['level_up_moves'])
    return data
