// Uso: node tests/js/nav.test.mjs  (desde la raíz del repo)
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
const { canStep } = await import("data:text/javascript," + encodeURIComponent(readFileSync(new URL("../../static/js/nav.js", import.meta.url), "utf8")));
assert.equal(canStep(0, 1, false), true, "desde Martin (#0) ▶ va a Bulbasaur");
assert.equal(canStep(0, -1, false), false, "desde #0 no hay anterior");
assert.equal(canStep(1, -1, false), false, "desde Bulbasaur ◀ no vuelve a Martin");
assert.equal(canStep(null, 1, false), false, "sin Pokémon no se navega");
assert.equal(canStep(5, 1, true), false, "no navega mientras carga");
assert.equal(canStep(5, -1, false), true);
console.log("TODO OK");
