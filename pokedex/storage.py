from whitenoise.storage import CompressedManifestStaticFilesStorage


class StaticFilesStorage(CompressedManifestStaticFilesStorage):
    """WhiteNoise (hash + compresión) que además versiona los `import` de los módulos JS.

    Sin esto, main.<hash>.js seguiría importando "./api.js" sin hash y el navegador
    podría quedarse con una versión vieja tras un despliegue.
    """

    support_js_module_import_aggregation = True
