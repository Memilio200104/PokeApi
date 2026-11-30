#!/usr/bin/env python3
"""Pruebas de humo contra la Pokédex desplegada (solo biblioteca estándar).

Uso:
    python deploy/smoke_test.py                 # usa PROD_URL de deploy/vps.conf
    python deploy/smoke_test.py http://127.0.0.1:8000

Termina con código 1 si alguna prueba falla, para usarlo después de desplegar.
"""
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_URL = "https://pokeapi.emilioariza.site"
TIMEOUT_SECONDS = 30
SLOW_SECONDS = 5


def load_base_url():
    if len(sys.argv) > 1:
        return sys.argv[1].rstrip("/")
    conf = Path(__file__).with_name("vps.conf")
    if conf.exists():
        for line in conf.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("PROD_URL="):
                return line.split("=", 1)[1].strip().strip('"').rstrip("/")
    return DEFAULT_URL


class Response:
    def __init__(self, status, body, content_type, seconds):
        self.status = status
        self.body = body
        self.content_type = content_type
        self.seconds = seconds

    def json(self):
        if "json" not in self.content_type:
            raise ValueError(f"no es JSON ({self.content_type}): {self.snippet()}")
        return json.loads(self.body)

    def snippet(self, size=160):
        text = self.body.decode("utf-8", "replace")
        return " ".join(text.split())[:size]


class Client:
    def __init__(self, base_url):
        self.base_url = base_url
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookies))

    def request(self, path, form=None, headers=None):
        body = urllib.parse.urlencode(form).encode() if form is not None else None
        request = urllib.request.Request(
            self.base_url + path,
            data=body,
            headers={"User-Agent": "pokedex-smoke-test", **(headers or {})},
        )
        start = time.monotonic()
        try:
            with self.opener.open(request, timeout=TIMEOUT_SECONDS) as resp:
                status, raw, ctype = resp.status, resp.read(), resp.headers.get("Content-Type", "")
        except urllib.error.HTTPError as err:
            status, raw, ctype = err.code, err.read(), err.headers.get("Content-Type", "")
        return Response(status, raw, ctype, time.monotonic() - start)

    def csrf_token(self):
        return next((c.value for c in self.cookies if c.name == "csrftoken"), "")

    def search(self, query):
        return self.request(
            "/api/pokemon/search/",
            form={"pokemon": query},
            # Origin como lo envía el navegador en un fetch POST: sin él, Django omite
            # la verificación de origen y la prueba no detecta el 403 de CSRF.
            headers={
                "X-CSRFToken": self.csrf_token(),
                "Referer": self.base_url + "/",
                "Origin": self.base_url,
            },
        )


def expect(response, status):
    if response.status != status:
        raise AssertionError(f"HTTP {response.status} (esperado {status}): {response.snippet()}")
    return response


def check_home(client):
    resp = expect(client.request("/"), 200)
    assert b"pokemon-form" in resp.body, "la página no contiene el formulario"
    assert client.csrf_token(), "no se recibió la cookie csrftoken"
    return resp


def check_health(client):
    resp = expect(client.request("/health/"), 200)
    assert resp.json() == {"status": "ok"}, f"cuerpo inesperado: {resp.snippet()}"
    return resp


def check_static(path):
    def run(client):
        return expect(client.request(path), 200)
    return run


def check_search(query, expected_name, expected_number=None):
    def run(client):
        resp = expect(client.search(query), 200)
        data = resp.json()
        assert data.get("name") == expected_name, f"name={data.get('name')!r}"
        if expected_number:
            assert data.get("number") == expected_number, f"number={data.get('number')!r}"
        assert data.get("sprite"), "sin sprite"
        for key in ("stats", "abilities", "moves"):
            assert isinstance(data.get(key), list), f"la búsqueda no trae {key}"
        return resp
    return run


def check_search_error(query, status):
    def run(client):
        resp = expect(client.search(query), status)
        data = resp.json()
        assert data.get("error") is True and data.get("message"), f"cuerpo inesperado: {data}"
        return resp
    return run


def check_endpoint(path, key, min_items):
    def run(client):
        resp = expect(client.request(path), 200)
        items = resp.json().get(key)
        assert isinstance(items, list) and len(items) >= min_items, f"{key}: {items!r:.80}"
        return resp
    return run


CHECKS = [
    ("Health check", check_health),
    ("Página principal + cookie CSRF", check_home),
    ("Estático main.js", check_static("/static/js/main.js")),
    ("Estático main.css", check_static("/static/css/main.css")),
    ("Buscar '2' (número)", check_search("2", "Ivysaur", "2")),
    ("Buscar 'pikachu'", check_search("pikachu", "Pikachu", "25")),
    ("Buscar '  PIKACHU ' (mayúsculas/espacios)", check_search("  PIKACHU ", "Pikachu")),
    ("Buscar inexistente -> 404", check_search_error("noexiste-xyz", 404)),
    ("Buscar vacío -> 400", check_search_error("", 400)),
    ("Stats de ivysaur", check_endpoint("/api/pokemon/ivysaur/stats/", "stats", 6)),
    ("Habilidades de ivysaur", check_endpoint("/api/pokemon/ivysaur/abilities/", "abilities", 1)),
    ("Movimientos de ivysaur", check_endpoint("/api/pokemon/ivysaur/moves/", "moves", 1)),
]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    base_url = load_base_url()
    print(f"Pruebas de humo contra {base_url}\n")
    client = Client(base_url)
    failures = 0
    for name, check in CHECKS:
        try:
            resp = check(client)
            slow = "  (LENTO)" if resp.seconds > SLOW_SECONDS else ""
            print(f"[ OK  ] {name}  {resp.seconds:.2f}s{slow}")
        except Exception as err:  # noqa: BLE001 - se reporta cualquier fallo
            failures += 1
            print(f"[FALLA] {name}: {err}")
    total = len(CHECKS)
    print(f"\n{total - failures}/{total} pruebas correctas")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
