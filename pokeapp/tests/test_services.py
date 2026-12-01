from unittest import mock

from pokeapp import services
from pokeapp.exceptions import ExternalAPIError, InvalidPokemonName, PokemonNotFound

from .helpers import PIKACHU, URLOPEN, PokeTestCase, fake_response, http_error, level_up_entry


@mock.patch("pokeapp.services.time.sleep")
class GetJsonTests(PokeTestCase):
    @mock.patch(URLOPEN)
    def test_segunda_busqueda_usa_cache(self, urlopen, _sleep):
        urlopen.return_value = fake_response(PIKACHU)
        services.get_pokemon("pikachu")
        services.get_pokemon("pikachu")
        self.assertEqual(urlopen.call_count, 1)

    @mock.patch(URLOPEN)
    def test_errores_no_se_guardan_en_cache(self, urlopen, _sleep):
        urlopen.side_effect = [http_error(500), http_error(500), fake_response(PIKACHU)]
        with self.assertRaises(ExternalAPIError):
            services.get_pokemon("pikachu")
        self.assertEqual(services.get_pokemon("pikachu")["number"], "25")

    @mock.patch(URLOPEN)
    def test_reintenta_una_vez_ante_5xx(self, urlopen, _sleep):
        urlopen.side_effect = [http_error(503), fake_response(PIKACHU)]
        self.assertEqual(services.fetch_pokemon("pikachu")["id"], 25)
        self.assertEqual(urlopen.call_count, 2)

    @mock.patch(URLOPEN)
    def test_timeout_al_conectar_se_reintenta_y_da_504(self, urlopen, _sleep):
        import urllib.error
        from pokeapp.exceptions import ExternalAPITimeout
        urlopen.side_effect = urllib.error.URLError(TimeoutError("timed out"))
        with self.assertRaises(ExternalAPITimeout):
            services.fetch_pokemon("pikachu")
        self.assertEqual(urlopen.call_count, 2)

    @mock.patch(URLOPEN, side_effect=http_error(404))
    def test_no_reintenta_404(self, urlopen, _sleep):
        with self.assertRaises(PokemonNotFound):
            services.fetch_pokemon("noexiste")
        self.assertEqual(urlopen.call_count, 1)


@mock.patch("pokeapp.services.time.sleep")
class ParsedCacheTests(PokeTestCase):
    """La caché guarda solo lo que muestra la Pokédex, no el JSON crudo (RAM del VPS)."""

    @mock.patch(URLOPEN)
    def test_cache_guarda_datos_parseados_no_el_json_crudo(self, urlopen, _sleep):
        from django.core.cache import cache
        urlopen.return_value = fake_response(PIKACHU)
        services.get_pokemon("pikachu")
        cached = cache.get("pokemon:pikachu")
        self.assertEqual(cached["name"], "Pikachu")
        self.assertNotIn("sprites", cached)
        self.assertNotIn("version_group_details", str(cached))

    @mock.patch(URLOPEN)
    def test_detalle_de_movimiento_se_cachea(self, urlopen, _sleep):
        from .helpers import move_detail
        urlopen.side_effect = lambda request, timeout: fake_response(move_detail())
        moves = services.level_up_moves({"moves": [level_up_entry("m1", 1)]})
        services.fetch_move_details(moves)
        services.fetch_move_details(moves)
        self.assertEqual(urlopen.call_count, 1)


class NormalizeNameTests(PokeTestCase):
    def test_id_no_positivo_devuelve_400(self):
        for query in ("0", "-5", "--5", "²"):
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
    def test_movimientos_lentos_no_superan_el_presupuesto_de_tiempo(self, urlopen):
        import time as real_time
        from .helpers import move_detail

        def respond(request, timeout):
            if request.full_url.endswith("/lento/"):
                real_time.sleep(1.5)
            return fake_response(move_detail())

        urlopen.side_effect = respond
        moves = services.level_up_moves({"moves": [level_up_entry("rapido", 1), level_up_entry("lento", 2)]})
        start = real_time.monotonic()
        with mock.patch("pokeapp.services.MOVES_TIME_BUDGET_SECONDS", 0.3):
            result = services.fetch_move_details(moves)
        self.assertLess(real_time.monotonic() - start, 1.0)
        self.assertEqual([m["name"] for m in result], ["rapido"])

    @mock.patch(URLOPEN)
    def test_movimiento_con_json_inesperado_se_omite(self, urlopen):
        from .helpers import move_detail

        def respond(request, timeout):
            if request.full_url.endswith("/raro/"):
                return fake_response({"sin_tipo": True})
            return fake_response(move_detail())

        urlopen.side_effect = respond
        moves = services.level_up_moves({"moves": [level_up_entry("ok", 1), level_up_entry("raro", 2)]})
        self.assertEqual([m["name"] for m in services.fetch_move_details(moves)], ["ok"])

    @mock.patch(URLOPEN)
    def test_movimientos_limitados_a_20(self, urlopen):
        from .helpers import move_detail
        urlopen.side_effect = lambda request, timeout: fake_response(move_detail(power=None))
        moves = services.level_up_moves({"moves": [level_up_entry(f"m{i}", i) for i in range(1, 26)]})
        result = services.fetch_move_details(moves)
        self.assertEqual(len(result), 20)
        self.assertEqual(result[0]["power"], "--")
        self.assertEqual([m["level"] for m in result], list(range(1, 21)))
