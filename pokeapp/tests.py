import json
import socket
import urllib.error
from unittest import mock

from django.test import Client, SimpleTestCase, override_settings
from django.urls import reverse

URLOPEN = "pokeapp.views.urllib.request.urlopen"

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


def fake_response(payload):
    """Simula la respuesta de urlopen (también como context manager)."""
    response = mock.MagicMock()
    response.read.return_value = json.dumps(payload).encode()
    response.__enter__.return_value = response
    return response


def http_error(code):
    return urllib.error.HTTPError("https://pokeapi.co", code, "error", {}, None)


class PokemonSearchTests(SimpleTestCase):
    def search(self, query):
        return self.client.post(reverse("pokemon_search"), {"pokemon": query})

    def requested_url(self, urlopen):
        request = urlopen.call_args.args[0]
        return request.full_url

    @mock.patch(URLOPEN)
    def test_busca_por_numero(self, urlopen):
        urlopen.return_value = fake_response(PIKACHU)
        response = self.search("25")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Pikachu")
        self.assertTrue(self.requested_url(urlopen).endswith("/pokemon/25"))

    @mock.patch(URLOPEN)
    def test_normaliza_mayusculas_y_espacios_alrededor(self, urlopen):
        urlopen.return_value = fake_response(PIKACHU)
        response = self.search("  PIKACHU  ")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.requested_url(urlopen).endswith("/pokemon/pikachu"))

    @mock.patch(URLOPEN)
    def test_espacios_internos_se_convierten_en_guiones(self, urlopen):
        urlopen.return_value = fake_response(PIKACHU)
        self.search("Mr Mime")
        self.assertTrue(self.requested_url(urlopen).endswith("/pokemon/mr-mime"))

    @mock.patch(URLOPEN)
    def test_consulta_a_pokeapi_usa_timeout(self, urlopen):
        urlopen.return_value = fake_response(PIKACHU)
        self.search("pikachu")
        self.assertIsNotNone(urlopen.call_args.kwargs.get("timeout"))

    @mock.patch(URLOPEN)
    def test_entrada_vacia_devuelve_400(self, urlopen):
        response = self.search("   ")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"], True)
        urlopen.assert_not_called()

    @mock.patch(URLOPEN)
    def test_caracteres_invalidos_devuelven_400_sin_llamar_a_pokeapi(self, urlopen):
        response = self.search("pika<chu>/../")
        self.assertEqual(response.status_code, 400)
        urlopen.assert_not_called()

    @mock.patch(URLOPEN, side_effect=http_error(404))
    def test_pokemon_inexistente_devuelve_404(self, urlopen):
        response = self.search("noexiste")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"], True)

    @mock.patch(URLOPEN, side_effect=http_error(429))
    def test_limite_de_peticiones_de_pokeapi_devuelve_429(self, urlopen):
        response = self.search("pikachu")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error"], True)

    @mock.patch(URLOPEN, side_effect=socket.timeout("timed out"))
    def test_timeout_de_pokeapi_devuelve_504(self, urlopen):
        response = self.search("pikachu")
        self.assertEqual(response.status_code, 504)
        self.assertEqual(response.json()["error"], True)

    @mock.patch(URLOPEN, side_effect=urllib.error.URLError("sin red"))
    def test_sin_conexion_con_pokeapi_devuelve_502(self, urlopen):
        response = self.search("pikachu")
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], True)


@override_settings(ALLOWED_HOSTS=["pokeapi.emilioariza.site"])
class CsrfBehindProxyTests(SimpleTestCase):
    """Reproduce producción: nginx termina HTTPS y reenvía X-Forwarded-Proto."""

    PROXY_HEADERS = {
        "HTTP_HOST": "pokeapi.emilioariza.site",
        "HTTP_X_FORWARDED_PROTO": "https",
    }

    @mock.patch(URLOPEN)
    def test_busqueda_desde_el_navegador_pasa_csrf_detras_de_proxy(self, urlopen):
        urlopen.return_value = fake_response(PIKACHU)
        client = Client(enforce_csrf_checks=True)
        client.get(reverse("home"), **self.PROXY_HEADERS)
        token = client.cookies["csrftoken"].value

        response = client.post(
            reverse("pokemon_search"),
            {"pokemon": "pikachu"},
            HTTP_ORIGIN="https://pokeapi.emilioariza.site",
            HTTP_X_CSRFTOKEN=token,
            **self.PROXY_HEADERS,
        )

        self.assertEqual(response.status_code, 200)
