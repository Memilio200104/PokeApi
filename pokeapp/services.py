"""Integración con PokeAPI: peticiones HTTP (timeout, reintento, caché) y parseo de datos."""

import json
import logging
import re
import socket
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.core.cache import cache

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
# Nombres de PokeAPI: minúsculas, dígitos y guiones (p. ej. "mr-mime", "25").
VALID_NAME = re.compile(r'^[a-z0-9-]+$')


class _Retryable(Exception):
    """Fallo transitorio (5xx o timeout) que merece un segundo intento."""

    def __init__(self, error):
        super().__init__(str(error))
        self.error = error


def normalize_name(query):
    """Convierte la entrada del usuario al formato de PokeAPI o lanza InvalidPokemonName."""
    normalized = '-'.join(str(query or '').lower().split())
    is_non_positive_id = normalized.lstrip('-').isdigit() and int(normalized) <= 0
    if not VALID_NAME.match(normalized) or is_non_positive_id:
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
    except (urllib.error.URLError, ValueError) as err:
        logger.error("Fallo consultando PokeAPI (%s): %s", url, err)
        raise ExternalAPIError()


def get_json(url):
    """GET a PokeAPI con caché; reintenta una vez ante 5xx o timeout. Los errores no se cachean."""
    cache_key = f'pokeapi:{url}'
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        data = _request_json(url)
    except _Retryable:
        time.sleep(RETRY_DELAY_SECONDS)
        try:
            data = _request_json(url)
        except _Retryable as retry:
            raise retry.error

    cache.set(cache_key, data, settings.POKEAPI_CACHE_SECONDS)
    return data


def fetch_pokemon(query):
    """JSON crudo de PokeAPI para un nombre o ID introducido por el usuario."""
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


def _move_detail(move):
    """Detalle de un movimiento, o None si PokeAPI falla para ese movimiento."""
    try:
        details = get_json(move['url'])
    except PokemonException as e:
        logger.warning("No se pudo obtener detalle del movimiento %s: %s", move['name'], e)
        return None
    return {
        'name': move['name'],
        'level': move['level'],
        'type': details['type']['name'],
        'power': details.get('power') or '--',
        'accuracy': details.get('accuracy') or '--',
        'pp': details.get('pp') or '--',
    }


def fetch_move_details(moves, limit=MAX_MOVES):
    """Pide en paralelo el detalle de los primeros `limit` movimientos, conservando su orden."""
    with ThreadPoolExecutor(max_workers=MOVE_WORKERS) as executor:
        results = executor.map(_move_detail, moves[:limit])
    return [move for move in results if move is not None]


def get_full_pokemon(query):
    """Todo lo que muestra la Pokédex en una sola respuesta."""
    raw = fetch_pokemon(query)
    return {
        **parse_summary(raw),
        'stats': parse_stats(raw),
        'abilities': parse_abilities(raw),
        'moves': fetch_move_details(level_up_moves(raw)),
    }
