// Estado de la Pokédex y eventos de la interfaz.
import {
    NetworkError,
    NotFoundError,
    RateLimitError,
    ServerError,
    UnexpectedResponseError,
    UpstreamError,
    ValidationError,
    searchPokemon,
} from "./api.js";
import { renderError, renderLoading, renderPokemon } from "./render.js";

const MUSIC_DELAY_MS = 4000;

const DOM = {
    video: document.getElementById("intro"),
    skipIntro: document.getElementById("skip-intro"),
    pokedex: document.getElementById("pokedex-content"),
    music: document.getElementById("bg-music"),
    form: document.getElementById("pokemon-form"),
    input: document.getElementById("pokemon-input"),
    submit: document.querySelector("#pokemon-form button[type=submit]"),
    result: document.getElementById("pokemon-result"),
    navArrows: document.getElementById("nav-arrows"),
    prevBtn: document.getElementById("prev-btn"),
    nextBtn: document.getElementById("next-btn"),
    csrfToken: document.querySelector('input[name="csrfmiddlewaretoken"]'),
};

const STATE = { currentId: null, isLoading: false };

const ERROR_PREFIX = new Map([
    [ValidationError, "Atención"],
    [NotFoundError, "Sin resultados"],
    [RateLimitError, "Límite alcanzado"],
    [UpstreamError, "PokeAPI no disponible"],
    [ServerError, "Error del servidor"],
    [UnexpectedResponseError, "Error inesperado"],
    [NetworkError, "Sin conexión"],
]);

function showError(error) {
    console.error(`[${error.name}]`, error.statusCode ?? "", error.message);
    const prefix = ERROR_PREFIX.get(error.constructor);
    renderError(DOM.result, prefix ? `${prefix}: ${error.message}` : "Ocurrió un error inesperado en la Pokédex.");
    DOM.navArrows.classList.add("hidden");
}

function setLoading(loading) {
    STATE.isLoading = loading;
    DOM.input.disabled = loading;
    DOM.submit.disabled = loading;
    DOM.submit.textContent = loading ? "Buscando..." : "Buscar";
    DOM.result.setAttribute("aria-busy", String(loading));
    updateArrows();
}

function updateArrows() {
    DOM.prevBtn.disabled = STATE.isLoading || !STATE.currentId || STATE.currentId <= 1;
    DOM.nextBtn.disabled = STATE.isLoading || !STATE.currentId;
}

async function showPokemon(query) {
    if (!query || STATE.isLoading) return;
    setLoading(true);
    renderLoading(DOM.result, query);
    try {
        const data = await searchPokemon(query, DOM.csrfToken ? DOM.csrfToken.value : "");
        STATE.currentId = parseInt(data.number, 10);
        renderPokemon(DOM.result, data);
        DOM.navArrows.classList.remove("hidden");
    } catch (error) {
        showError(error);
    } finally {
        setLoading(false);
    }
}

function showPokedex() {
    DOM.video.pause();
    DOM.video.classList.add("hidden");
    DOM.skipIntro.classList.add("hidden");
    DOM.pokedex.classList.remove("hidden");
    DOM.input.focus();
}

const step = (delta) => {
    if (STATE.currentId && !STATE.isLoading && STATE.currentId + delta >= 1) {
        showPokemon(STATE.currentId + delta);
    }
};

function initializeEvents() {
    DOM.video.addEventListener("ended", showPokedex);
    DOM.skipIntro.addEventListener("click", showPokedex);
    DOM.video.addEventListener("click", () => {
        if (DOM.video.muted) {
            DOM.video.muted = false;
            DOM.video.volume = 0.5;
            DOM.video.play();
        }
    });

    window.addEventListener("load", () => {
        setTimeout(() => {
            DOM.music.volume = 0.5;
            DOM.music.play().catch((err) => console.log("Autoplay bloqueado:", err));
        }, MUSIC_DELAY_MS);
    });

    DOM.prevBtn.addEventListener("click", () => step(-1));
    DOM.nextBtn.addEventListener("click", () => step(1));

    document.addEventListener("keydown", (event) => {
        // No robar las flechas mientras se escribe en el buscador.
        if (DOM.pokedex.classList.contains("hidden") || event.target === DOM.input) return;
        if (event.key === "ArrowLeft") step(-1);
        if (event.key === "ArrowRight") step(1);
    });

    DOM.form.addEventListener("submit", (event) => {
        event.preventDefault();
        showPokemon(DOM.input.value.trim());
    });

    DOM.input.addEventListener("click", () => DOM.input.select());
}

initializeEvents();
