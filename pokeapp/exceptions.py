"""Errores controlados de la aplicación: cada uno conoce su mensaje y su código HTTP."""


class PokemonException(Exception):
    """Clase base para errores controlados de la API de Pokémon."""

    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.status_code = status_code


class InvalidPokemonName(PokemonException):
    def __init__(self):
        super().__init__("Proporciona un nombre o ID de Pokémon válido.", 400)


class PokemonNotFound(PokemonException):
    def __init__(self):
        super().__init__("Pokémon no encontrado en la base de datos.", 404)


class RateLimitExceeded(PokemonException):
    def __init__(self):
        super().__init__("Demasiadas consultas a PokeAPI. Espera un momento y reintenta.", 429)


class ExternalAPIError(PokemonException):
    def __init__(self):
        super().__init__("No se pudo conectar con PokeAPI. Inténtalo más tarde.", 502)


class ExternalAPITimeout(PokemonException):
    def __init__(self):
        super().__init__("PokeAPI tardó demasiado en responder. Inténtalo de nuevo.", 504)
