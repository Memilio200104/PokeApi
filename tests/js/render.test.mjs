// Uso: node tests/js/render.test.mjs  (desde la raíz del repo)
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
const { renderPokemon } = await import("data:text/javascript," + encodeURIComponent(readFileSync(new URL("../../static/js/render.js", import.meta.url), "utf8")));

function fakeContainer(placeholder) {
    const img = { listeners: 0, addEventListener() { this.listeners++; } };
    const moves = { innerHTML: "" };
    return {
        dataset: placeholder ? { placeholder } : {},
        innerHTML: "",
        img,
        querySelector(selector) { return selector === "img" ? (this.innerHTML.includes("<img") ? img : null) : moves; },
    };
}
const base = { name: "X", number: "1", type: "t", height: 1, weight: 1, abilities: [], stats: [], moves: [] };

let c = fakeContainer("/static/img/ph.abc.svg");
renderPokemon(c, { ...base, sprite: null });
assert.match(c.innerHTML, /src="\/static\/img\/ph\.abc\.svg"/); console.log("OK sin sprite usa el placeholder versionado");

c = fakeContainer(undefined);
renderPokemon(c, { ...base, sprite: null });
assert.doesNotMatch(c.innerHTML, /src=""/); console.log("OK sin sprite ni placeholder no genera src vacío");
assert.equal(c.img.listeners, 0);

c = fakeContainer(undefined);
renderPokemon(c, { ...base, sprite: "/s.png" });
assert.match(c.innerHTML, /src="\/s\.png"/);
assert.equal(c.img.listeners, 0, "sin placeholder no hay a dónde ir en onerror"); console.log("OK sin placeholder no registra onerror");

c = fakeContainer("/ph.svg");
renderPokemon(c, { ...base, sprite: "/s.png" });
assert.equal(c.img.listeners, 1); console.log("OK con placeholder registra onerror");
console.log("TODO OK");
