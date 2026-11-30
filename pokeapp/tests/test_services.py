from unittest import mock

from pokeapp import services
from pokeapp.exceptions import ExternalAPIError, InvalidPokemonName, PokemonNotFound

from .helpers import PIKACHU, URLOPEN, PokeTestCase, fake_response, http_error, level_up_entry


@mock.patch("pokeapp.services.time.sleep")
class GetJsonTests(PokeTestCase):
    @mock.patch(URLOPEN)
    def test_segunda_busqueda_usa_cache(self, urlopen, _sleep):
        urlopen.return_value = fake_response(PIKACHU)
        services.fetch_pokemon("pikachu")
        services.fetch_pokemon("pikachu")
        self.assertEqual(urlopen.call_count, 1)

    @mock.patch(URLOPEN)
    def test_errores_no_se_guardan_en_cache(self, urlopen, _sleep):
        urlopen.side_effect = [http_error(500), http_error(500), fake_response(PIKACHU)]
        with self.assertRaises(ExternalAPIError):
            services.fetch_pokemon("pikachu")
        self.assertEqual(services.fetch_pokemon("pikachu")["id"], 25)

    @mock.patch(URLOPEN)
    def test_reintenta_una_vez_ante_5xx(self, urlopen, _sleep):
        urlopen.side_effect = [http_error(503), fake_response(PIKACHU)]
        self.assertEqual(services.fetch_pokemon("pikachu")["id"], 25)
        self.assertEqual(urlopen.call_count, 2)

    @mock.patch(URLOPEN, side_effect=http_error(404))
    def test_no_reintenta_404(self, urlopen, _sleep):
        with self.assertRaises(PokemonNotFound):
            services.fetch_pokemon("noexiste")
        self.assertEqual(urlopen.call_count, 1)


class NormalizeNameTests(PokeTestCase):
    def test_id_no_positivo_devuelve_400(self):
        for query in ("0", "-5"):
            with self.subTest(query=query), self.assertRaises(InvalidPokemonName):
                services.normalize_name(query)

    def test_normaliza_mayusculas_y_espacios(self):
        self.assertEqual(services.normalize_name("  Mr  Mime "), "mr-mime")


class ParseTests(PokeTestCase):
    def test_level_up_moves_ordena_y_filtra(self):
        raw = {"moves": [
            level_up_entry("nv5", 5),
            level_up_entry("tm", 0, method="machine"),
            level_up_entry("nv1", 1),
        ]}
        self.assertEqual([m["name"] for m in services.level_up_moves(raw)], ["nv1", "nv5"])

    def test_parse_summary(self):
        self.assertEqual(services.parse_summary(PIKACHU), {
            "number": "25", "name": "Pikachu", "type": "electric",
            "height": 4, "weight": 60, "sprite": "https://example.com/25.png",
        })


class MoveDetailsTests(PokeTestCase):
    @mock.patch(URLOPEN)
    def test_movimiento_que_falla_se_omite(self, urlopen):
        import urllib.error
        from .helpers import move_detail

        def respond(request, timeout):
            if request.full_url.endswith("/m2/"):
                raise urllib.error.URLError("caído")
            return fake_response(move_detail())

        urlopen.side_effect = respond
        moves = [level_up_entry(f"m{i}", i) for i in (1, 2, 3)]
        result = services.fetch_move_details(services.level_up_moves({"moves": moves}))
        self.assertEqual([m["name"] for m in result], ["m1", "m3"])
        self.assertEqual(result[0], {
            "name": "m1", "level": 1, "type": "normal", "power": 40, "accuracy": 100, "pp": 35,
        })

    @mock.patch(URLOPEN)
    def test_movimientos_limitados_a_20(self, urlopen):
        from .helpers import move_detail
        urlopen.side_effect = lambda request, timeout: fake_response(move_detail(power=None))
        moves = services.level_up_moves({"moves": [level_up_entry(f"m{i}", i) for i in range(1, 26)]})
        result = services.fetch_move_details(moves)
        self.assertEqual(len(result), 20)
        self.assertEqual(result[0]["power"], "--")
        self.assertEqual([m["level"] for m in result], list(range(1, 21)))
