import json
import urllib.error
from unittest import mock

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

URLOPEN = "pokeapp.services.urllib.request.urlopen"

PIKACHU = {
    "id": 25,
    "name": "pikachu",
    "types": [{"type": {"name": "electric"}}],
    "height": 4,
    "weight": 60,
    "sprites": {"front_default": "https://example.com/25.png"},
    "stats": [{"stat": {"name": "hp"}, "base_stat": 35}],
    "abilities": [{"ability": {"name": "static"}, "is_hidden": False}],
    "moves": [],
}

# En los tests no existe el manifest de collectstatic: se usan nombres sin hash.
PLAIN_STATIC = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


def fake_response(payload):
    """Simula la respuesta de urlopen (también como context manager)."""
    response = mock.MagicMock()
    response.read.return_value = json.dumps(payload).encode()
    response.__enter__.return_value = response
    return response


def http_error(code):
    return urllib.error.HTTPError("https://pokeapi.co", code, "error", {}, None)


def level_up_entry(name, level, method="level-up"):
    return {
        "move": {"name": name, "url": f"https://pokeapi.co/api/v2/move/{name}/"},
        "version_group_details": [
            {"move_learn_method": {"name": method}, "level_learned_at": level}
        ],
    }


def move_detail(type_name="normal", power=40, accuracy=100, pp=35):
    return {"type": {"name": type_name}, "power": power, "accuracy": accuracy, "pp": pp}


@override_settings(STORAGES=PLAIN_STATIC)
class PokeTestCase(SimpleTestCase):
    """Base de los tests: estáticos sin manifest y caché vacía en cada test."""

    def setUp(self):
        super().setUp()
        cache.clear()
