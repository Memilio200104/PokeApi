// Uso: node tests/js/api.test.mjs  (desde la raíz del repo)
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const src = readFileSync(new URL("../../static/js/api.js", import.meta.url), "utf8");
const api = await import("data:text/javascript," + encodeURIComponent(src));

const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
const html = (status) => new Response("<!DOCTYPE html><h1>Forbidden</h1>", { status, headers: { "content-type": "text/html" } });

async function errorOf(promise) {
  try { await promise; } catch (e) { return e; }
  throw new Error("no lanzó error");
}

const cases = [
  [json(400, { message: "a" }), api.ValidationError],
  [json(404, { message: "b" }), api.NotFoundError],
  [json(429, { message: "c" }), api.RateLimitError],
  [json(500, { message: "d" }), api.ServerError],
  [json(502, { message: "e" }), api.UpstreamError],
  [json(504, { message: "f" }), api.UpstreamError],
  [html(403), api.UnexpectedResponseError],
  [html(400), api.UnexpectedResponseError],
];
for (const [response, ErrorClass] of cases) {
  const status = response.status;
  const error = await errorOf(api.handleApiResponse(response));
  assert.ok(error instanceof ErrorClass, `${status} -> ${error.name}`);
  assert.equal(error.statusCode, status);
  console.log("OK", status, "->", error.name);
}
const html403 = await errorOf(api.handleApiResponse(html(403)));
assert.match(html403.message, /HTTP 403/); console.log("OK mensaje 403 incluye el código");

globalThis.fetch = async () => { throw new TypeError("Failed to fetch"); };
assert.ok((await errorOf(api.fetchWithValidation("/x"))) instanceof api.NetworkError); console.log("OK red caída -> NetworkError");

let calls = [];
globalThis.fetch = async (url, options) => { calls.push([url, options]); return json(200, { name: "Pikachu", moves: [] }); };
const data = await api.searchPokemon("pikachu", "tok");
assert.equal(data.name, "Pikachu");
assert.equal(calls.length, 1, "una sola petición por búsqueda");
assert.equal(calls[0][0], "/api/pokemon/search/");
assert.equal(calls[0][1].method, "POST");
assert.equal(calls[0][1].headers["X-CSRFToken"], "tok");
assert.equal(calls[0][1].body.get("pokemon"), "pikachu");
console.log("OK searchPokemon hace 1 petición POST con CSRF");
console.log("TODO OK");
