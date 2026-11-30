import logging

from django.http import JsonResponse
from django.shortcuts import render
from django.views import View

from . import services
from .exceptions import PokemonException

logger = logging.getLogger(__name__)


class BasePokemonView(View):
    """Vista base: convierte cualquier excepción en una respuesta JSON de error."""

    def dispatch(self, request, *args, **kwargs):
        try:
            return super().dispatch(request, *args, **kwargs)
        except PokemonException as e:
            return self._error_response(str(e), e.status_code)
        except Exception:
            logger.exception("Error crítico del servidor")
            return self._error_response("Error interno del servidor", 500)

    def _error_response(self, message, status):
        return JsonResponse({"error": True, "message": message}, status=status)


class HomeView(View):
    """Renderiza la interfaz web principal de la Pokédex."""

    def get(self, request):
        return render(request, 'home.html')


class HealthView(View):
    """Health check para Docker y el despliegue: no depende de PokeAPI."""

    def get(self, request):
        return JsonResponse({"status": "ok"})


class PokemonSearchView(BasePokemonView):
    """POST: todo lo que muestra la Pokédex (datos, stats, habilidades y movimientos)."""

    def post(self, request):
        return JsonResponse(services.get_full_pokemon(request.POST.get('pokemon', '')))


class PokemonDetailView(BasePokemonView):
    """GET común: {"name", "number", <key>: <extract(pokemon)>}."""

    key = None

    def extract(self, pokemon):
        return pokemon[self.key]

    def get(self, request, pokemon_name):
        pokemon = services.get_pokemon(pokemon_name)
        return JsonResponse({
            "name": pokemon["name"],
            "number": pokemon["number"],
            self.key: self.extract(pokemon),
        })


class PokemonMovesView(PokemonDetailView):
    key = "moves"

    def extract(self, pokemon):
        return services.fetch_move_details(pokemon["level_up_moves"])


class PokemonStatsView(PokemonDetailView):
    key = "stats"


class PokemonAbilitiesView(PokemonDetailView):
    key = "abilities"
