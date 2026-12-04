from django.apps import AppConfig


class ArticulosConfig(AppConfig):
    name = 'articulos'

    def ready(self):
        import articulos.signals