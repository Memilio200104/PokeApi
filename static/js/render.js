// Construcción del HTML de resultados. Todo dato que viene del servidor se escapa.


const escapeHtml = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (char) => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    })[char]);

const humanize = (name) => escapeHtml(String(name).replace(/-/g, " "));

function listHtml(items, formatter, emptyMessage) {
    if (!items || items.length === 0) return `<li>${emptyMessage}</li>`;
    return items.map((item) => `<li>${formatter(item)}</li>`).join("");
}

function moveCardHtml(move) {
    return `
        <li class="move-card">
            <div class="move-card__header">
                <strong class="move-card__name">${humanize(move.name)}</strong>
                <span class="move-card__level">Nv. ${escapeHtml(move.level)}</span>
            </div>
            <div class="move-card__row">
                <span class="move-card__type">Tipo: ${escapeHtml(move.type)}</span>
                <span>PP: ${escapeHtml(move.pp)}</span>
            </div>
            <div class="move-card__row move-card__row--stats">
                <span><strong>Poder:</strong> ${escapeHtml(move.power)}</span>
                <span><strong>Prec:</strong> ${escapeHtml(move.accuracy)}</span>
            </div>
        </li>`;
}

function movesGridHtml(moves) {
    return `
        <h3>Movimientos por Nivel</h3>
        <div class="moves-scroll">
            <ul class="moves-grid">${moves.map(moveCardHtml).join("")}</ul>
        </div>`;
}

function setupMovesToggle(container, moves) {
    if (!moves || moves.length === 0) {
        container.innerHTML = "<p>No hay movimientos disponibles</p>";
        return;
    }

    const label = `Ver Movimientos (${moves.length})`;
    container.innerHTML = `
        <button id="show-moves-btn" type="button" aria-expanded="false" aria-controls="moves-list">${label}</button>
        <div id="moves-list" class="hidden"></div>`;

    const button = container.querySelector("#show-moves-btn");
    const list = container.querySelector("#moves-list");
    button.addEventListener("click", () => {
        const opening = list.classList.contains("hidden");
        if (opening && !list.innerHTML) list.innerHTML = movesGridHtml(moves);
        list.classList.toggle("hidden", !opening);
        button.setAttribute("aria-expanded", String(opening));
        button.textContent = opening ? "Ocultar Movimientos" : label;
    });
}

export function renderPokemon(container, data) {
    // La plantilla indica la URL versionada del placeholder (data-placeholder).
    const placeholder = container.dataset.placeholder || "";
    const spriteSrc = data.sprite || placeholder;
    const name = escapeHtml(data.name);
    const abilities = listHtml(data.abilities, (a) =>
        `${humanize(a.name)} ${a.is_hidden ? "<strong>(Oculta)</strong>" : ""}`, "Sin habilidades");
    const stats = listHtml(data.stats, (s) =>
        `<strong>${escapeHtml(s.name.toUpperCase())}:</strong> ${escapeHtml(s.base_stat)}`, "Sin estadísticas");

    container.innerHTML = `
        <div class="pokemon-info">
            <h2>${name} (#${escapeHtml(data.number)})</h2>
            ${spriteSrc ? `<img src="${escapeHtml(spriteSrc)}" alt="${name}" width="150" height="150">` : ""}
            <div class="basic-info">
                <p><strong>Tipo:</strong> ${escapeHtml(String(data.type).toUpperCase())}</p>
                <p><strong>Altura:</strong> ${escapeHtml(data.height / 10)} m</p>
                <p><strong>Peso:</strong> ${escapeHtml(data.weight / 10)} kg</p>
            </div>
            <div class="extra-info">
                <div class="abilities-box"><h3>Habilidades</h3><ul>${abilities}</ul></div>
                <div class="stats-box"><h3>Stats Base</h3><ul>${stats}</ul></div>
            </div>
            <div class="moves-container"></div>
        </div>`;

    const sprite = container.querySelector("img");
    if (sprite && placeholder) {
        sprite.addEventListener("error", () => { sprite.src = placeholder; }, { once: true });
    }
    setupMovesToggle(container.querySelector(".moves-container"), data.moves);
}

export function renderLoading(container, query) {
    container.innerHTML = '<div class="pokemon-info"><p class="loading"></p></div>';
    container.querySelector(".loading").textContent = `Buscando ${query}...`;
}

export function renderError(container, message) {
    container.innerHTML = '<div class="pokemon-info"><p class="error" role="alert"></p></div>';
    container.querySelector(".error").textContent = message;
}
