import socket
import urllib.error
from unittest import mock

from django.test import Client, SimpleTestCase, override_settings
from django.urls import reverse

from .helpers import PIKACHU, URLOPEN, PokeTestCase, fake_response, http_error


class PokemonSearchTests(PokeTestCase):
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
class CsrfBehindProxyTests(PokeTestCase):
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


class ProductionSettingsTests(SimpleTestCase):
    """Carga settings.py como en producción (DEBUG=False) sin tocar la configuración activa."""

    def load_settings(self, **env):
        import importlib
        import os
        import pokedex.settings as settings_module
        with mock.patch.dict(os.environ, {"DEBUG": "False", "SECRET_KEY": "x", **env}):
            return importlib.reload(settings_module)

    def tearDown(self):
        import importlib
        import pokedex.settings as settings_module
        importlib.reload(settings_module)

    def test_cookies_seguras_y_hsts_sin_debug(self):
        prod = self.load_settings()
        self.assertIs(prod.CSRF_COOKIE_SECURE, True)
        self.assertIs(prod.SESSION_COOKIE_SECURE, True)
        self.assertEqual(prod.SECURE_HSTS_SECONDS, 3600)


class AdminRemovedTests(PokeTestCase):
    def test_admin_no_existe(self):
        self.assertEqual(self.client.get("/admin/").status_code, 404)


class FullSearchAndDetailTests(PokeTestCase):
    @mock.patch(URLOPEN)
    def test_busqueda_devuelve_stats_habilidades_y_movimientos(self, urlopen):
        urlopen.return_value = fake_response(PIKACHU)
        data = self.client.post(reverse("pokemon_search"), {"pokemon": "pikachu"}).json()
        self.assertEqual(data["stats"], [{"name": "hp", "base_stat": 35}])
        self.assertEqual(data["abilities"], [{"name": "static", "is_hidden": False}])
        self.assertEqual(data["moves"], [])
        self.assertEqual(data["name"], "Pikachu")

    @mock.patch(URLOPEN)
    def test_get_stats_abilities_moves_siguen_funcionando(self, urlopen):
        urlopen.return_value = fake_response(PIKACHU)
        for name, key in (("pokemon_stats", "stats"), ("pokemon_abilities", "abilities"), ("pokemon_moves", "moves")):
            with self.subTest(endpoint=name):
                response = self.client.get(reverse(name, args=["pikachu"]))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(set(response.json()), {"name", "number", key})


class HealthTests(PokeTestCase):
    @mock.patch(URLOPEN)
    def test_health_responde_ok_sin_pokeapi(self, urlopen):
        response = self.client.get("/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        urlopen.assert_not_called()


class FaviconTests(PokeTestCase):
    def test_favicon_ico_redirige_al_estatico(self):
        response = self.client.get("/favicon.ico")
        # Temporal: el destino lleva hash y cambia en cada despliegue.
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].endswith("favicon.ico"))

    def test_home_enlaza_favicon(self):
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn('rel="icon"', html)
        self.assertIn("apple-touch-icon", html)


class PlaceholderTests(PokeTestCase):
    def test_home_indica_placeholder_versionado(self):
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn('data-placeholder="/static/img/pokemon-placeholder.svg"', html)
