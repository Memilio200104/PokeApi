from pathlib import Path
from unittest import mock

from django.conf import settings
from django.urls import reverse

from pokeapp import services

from .helpers import PIKACHU, URLOPEN, PokeTestCase, fake_response, http_error


class MartinTests(PokeTestCase):
    def setUp(self):
        super().setUp()
        services._load_custom_pokemon.cache_clear()

    def search(self, query):
        return self.client.post(reverse("pokemon_search"), {"pokemon": query})

    @mock.patch(URLOPEN)
    def test_martin_se_encuentra_por_nombre(self, urlopen):
        for query in ("martin", "MARTIN", "  Martin ", "martín"):
            with self.subTest(query=query):
                response = self.search(query)
                self.assertEqual(response.status_code, 200)
                data = response.json()
                self.assertEqual((data["name"], data["number"], data["type"]), ("Martin", "0", "dev-fiestero"))

    @mock.patch(URLOPEN)
    def test_martin_no_llama_a_pokeapi(self, urlopen):
        self.search("martin")
        urlopen.assert_not_called()

    @mock.patch(URLOPEN)
    def test_ficha_completa(self, urlopen):
        data = self.search("martin").json()
        self.assertEqual(len(data["abilities"]), 4)
        self.assertTrue(all(a["is_hidden"] is False for a in data["abilities"]))
        self.assertIn("drogarse a lo loco lol wtf jajaja", [a["name"] for a in data["abilities"]])
        self.assertEqual(len(data["stats"]), 6)
        levels = [m["level"] for m in data["moves"]]
        self.assertEqual(len(levels), 9)
        self.assertEqual(levels, sorted(levels))
        self.assertTrue(data["sprite"].endswith("martin.webp"))

    @mock.patch(URLOPEN)
    def test_cero_sigue_siendo_invalido(self, urlopen):
        self.assertEqual(self.search("0").status_code, 400)

    @mock.patch(URLOPEN, side_effect=http_error(404))
    def test_nombres_parecidos_no_son_martin(self, urlopen):
        for query in ("martina", "mar tin"):
            with self.subTest(query=query):
                self.assertEqual(self.search(query).status_code, 404)

    @mock.patch(URLOPEN)
    def test_json_ausente_no_rompe_la_busqueda(self, urlopen):
        urlopen.return_value = fake_response(PIKACHU)
        with mock.patch.object(services, "CUSTOM_POKEMON_FILE", Path("no/existe.json")):
            services._load_custom_pokemon.cache_clear()
            self.assertEqual(self.search("pikachu").status_code, 200)
        services._load_custom_pokemon.cache_clear()

    def test_json_no_se_publica(self):
        self.assertTrue((settings.BASE_DIR / "pokeapp/data/custom_pokemon.json").exists())
        self.assertFalse((settings.BASE_DIR / "static/data/custom_pokemon.json").exists())


class CustomLoadingTests(PokeTestCase):
    """Carga del archivo de Pokémon personalizados: errores sin cachear y fichas inválidas descartadas."""

    def setUp(self):
        super().setUp()
        services._load_custom_pokemon.cache_clear()

    def tearDown(self):
        services._load_custom_pokemon.cache_clear()
        super().tearDown()

    def search(self, query):
        return self.client.post(reverse("pokemon_search"), {"pokemon": query})

    @mock.patch(URLOPEN, side_effect=http_error(404))
    def test_error_de_carga_no_se_cachea(self, urlopen):
        with mock.patch.object(services, "CUSTOM_POKEMON_FILE", Path("no/existe.json")):
            self.assertEqual(self.search("martin").status_code, 404)
        # Con el archivo de nuevo disponible, Martin vuelve sin reiniciar el proceso.
        self.assertEqual(self.search("martin").status_code, 200)

    @mock.patch(URLOPEN, side_effect=http_error(404))
    def test_ficha_invalida_se_descarta_al_cargar(self, urlopen):
        import json
        import tempfile
        valid = json.loads(services.CUSTOM_POKEMON_FILE.read_text(encoding="utf-8"))[0]
        broken = {"name": "Roto", "type": "x"}  # le faltan number, sprite, stats, moves...
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "custom.json"
            path.write_text(json.dumps([valid, broken]), encoding="utf-8")
            with mock.patch.object(services, "CUSTOM_POKEMON_FILE", path), \
                    self.assertLogs("pokeapp.services", level="ERROR") as logs:
                self.assertEqual(self.search("roto").status_code, 404)  # no 500: va a PokeAPI
                self.assertEqual(self.search("martin").status_code, 200)  # la válida sigue
        self.assertTrue(any("Roto" in line for line in logs.output))
