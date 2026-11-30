// Comunicación con el backend: una petición por búsqueda y errores diferenciados.

export class PokemonError extends Error {
    constructor(message, statusCode = null) {
        super(message);
        this.name = this.constructor.name;
        this.statusCode = statusCode;
    }
}

export class ValidationError extends PokemonError {}         // 400: entrada inválida
export class NotFoundError extends PokemonError {}           // 404: no existe
export class RateLimitError extends PokemonError {}          // 429: límite de peticiones
export class UpstreamError extends PokemonError {}           // 502/503/504: PokeAPI no responde
export class ServerError extends PokemonError {}             // 500: fallo interno
export class UnexpectedResponseError extends PokemonError {} // 403 CSRF, HTML, etc.
export class NetworkError extends PokemonError {}            // sin conexión con nuestro servidor

const ERROR_BY_STATUS = {
    400: ValidationError,
    404: NotFoundError,
    429: RateLimitError,
    500: ServerError,
    502: UpstreamError,
    503: UpstreamError,
    504: UpstreamError,
};

const SEARCH_URL = "/api/pokemon/search/";

/** JSON de la respuesta, o null si el servidor respondió otra cosa (p. ej. HTML de un 403). */
async function readJsonBody(response) {
    const contentType = response.headers.get("content-type") || "";
    if (!contentType.includes("application/json")) return null;
    try {
        return await response.json();
    } catch {
        return null;
    }
}

/** Devuelve el JSON si todo fue bien; si no, lanza el error que corresponde al código HTTP. */
export async function handleApiResponse(response) {
    const data = await readJsonBody(response);
    if (response.ok && data) return data;

    const ErrorClass = (data && ERROR_BY_STATUS[response.status]) || UnexpectedResponseError;
    const message = (data && data.message) || `Respuesta inesperada del servidor (HTTP ${response.status}).`;
    throw new ErrorClass(message, response.status);
}

export async function fetchWithValidation(url, options = {}) {
    let response;
    try {
        response = await fetch(url, options);
    } catch {
        throw new NetworkError("No hay conexión con el servidor. Revisa tu internet.");
    }
    return handleApiResponse(response);
}

/** Datos completos del Pokémon (stats, habilidades y movimientos incluidos). */
export function searchPokemon(query, csrfToken) {
    const body = new FormData();
    body.append("pokemon", String(query));
    return fetchWithValidation(SEARCH_URL, {
        method: "POST",
        headers: { "X-Requested-With": "XMLHttpRequest", "X-CSRFToken": csrfToken },
        body,
    });
}
