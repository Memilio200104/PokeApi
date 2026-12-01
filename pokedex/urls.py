"""
URL configuration for pokedex project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.templatetags.static import static
from django.urls import include, path
from django.views.generic import RedirectView


class FaviconRedirectView(RedirectView):
    """/favicon.ico (lo piden navegadores y bots) -> estático versionado.

    La URL se calcula en cada petición: con DEBUG=False, static() necesita el
    manifest de collectstatic y no debe evaluarse al importar las URLs.
    """

    # Temporal (302): el destino lleva hash y cambia en cada despliegue; un 301 quedaría
    # guardado para siempre en el navegador apuntando a un archivo que ya no existe.
    permanent = False

    def get_redirect_url(self, *args, **kwargs):
        return static('favicon.ico')


urlpatterns = [
    path('favicon.ico', FaviconRedirectView.as_view()),
    path('', include('pokeapp.urls')),
]
