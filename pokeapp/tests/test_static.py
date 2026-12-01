import re
import tempfile

from django.conf import settings
from django.contrib.staticfiles.storage import staticfiles_storage
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings
from django.utils.functional import empty


class CollectstaticTests(SimpleTestCase):
    """collectstatic con el storage de producción (hash + compresión)."""

    def test_imports_de_modulos_js_apuntan_a_archivos_versionados(self):
        with tempfile.TemporaryDirectory() as static_root, \
                override_settings(STATIC_ROOT=static_root, STORAGES=settings.STORAGES):
            staticfiles_storage._wrapped = empty  # fuerza a reconstruir el storage con el nuevo STATIC_ROOT
            call_command("collectstatic", interactive=False, verbosity=0)
            hashed_main = staticfiles_storage.stored_name("js/main.js")
            with staticfiles_storage.open(hashed_main) as handle:
                source = handle.read().decode("utf-8")
        staticfiles_storage._wrapped = empty
        self.assertRegex(source, r'from "\./api\.[0-9a-f]{12}\.js"')
        self.assertRegex(source, r'from "\./render\.[0-9a-f]{12}\.js"')


class CustomSpritesTests(SimpleTestCase):
    """Con el storage de producción, cada sprite de los Pokémon personalizados debe existir."""

    def test_sprites_personalizados_estan_en_el_manifest(self):
        import json
        from pokeapp import services

        sprites = [entry["sprite"] for entry in json.loads(services.CUSTOM_POKEMON_FILE.read_text(encoding="utf-8"))]
        with tempfile.TemporaryDirectory() as static_root, \
                override_settings(STATIC_ROOT=static_root, STORAGES=settings.STORAGES):
            staticfiles_storage._wrapped = empty
            call_command("collectstatic", interactive=False, verbosity=0)
            try:
                for sprite in sprites:
                    with self.subTest(sprite=sprite):
                        staticfiles_storage.stored_name(sprite)  # ValueError si falta en el manifest
            finally:
                staticfiles_storage._wrapped = empty
