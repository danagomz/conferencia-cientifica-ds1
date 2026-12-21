from zoneinfo import available_timezones

from rest_framework import serializers

from .models import Conferencia

MENSAJE_FECHA_FIN_ANTERIOR = 'La fecha de fin no puede ser anterior a la fecha de inicio.'
MENSAJE_CONFERENCIA_REPETIDA = 'Ya existe una conferencia con el mismo nombre y la misma edición.'
MENSAJE_ZONA_HORARIA = 'Selecciona una zona horaria válida, por ejemplo America/Bogota.'


class ConferenciaSerializer(serializers.ModelSerializer):
    """Serializador para registrar, consultar y actualizar conferencias.

    SDGC-405 (HU-034): validaciones del registro.
    - Nombre, edición, descripción, fechas y zona horaria son obligatorios (CA-264).
    - La fecha de fin no puede ser anterior a la de inicio (CA-265).
    - No puede haber dos conferencias con el mismo nombre y edición, sin importar mayúsculas
      ni espacios sobrantes (CA-266).
    - La zona horaria debe ser un nombre de la lista IANA, por ejemplo America/Bogota.
    - Toda conferencia nueva queda en BORRADOR y con la agenda sin publicar (CA-267); el estado
      de la agenda solo cambia con el endpoint de publicar, no desde este serializador.
    """

    class Meta:
        model = Conferencia
        fields = [
            'id_conferencia',
            'nombre',
            'edicion',
            'descripcion',
            'fecha_inicio',
            'fecha_fin',
            'estado',
            'zona_horaria',
            'agenda_publicada',
            'fecha_publicacion_agenda',
        ]
        read_only_fields = [
            'id_conferencia', 'agenda_publicada', 'fecha_publicacion_agenda',
        ]
        # La unicidad de nombre y edición se valida en `validate` con mensaje propio.
        validators = []

    def validate_zona_horaria(self, valor):
        if valor not in available_timezones():
            raise serializers.ValidationError(MENSAJE_ZONA_HORARIA)
        return valor

    def validate(self, datos):
        instancia = self.instance

        def valor(campo):
            if campo in datos:
                return datos[campo]
            return getattr(instancia, campo, None)

        fecha_inicio, fecha_fin = valor('fecha_inicio'), valor('fecha_fin')
        if fecha_inicio and fecha_fin and fecha_fin < fecha_inicio:
            raise serializers.ValidationError({'fecha_fin': [MENSAJE_FECHA_FIN_ANTERIOR]})

        nombre, edicion = valor('nombre'), valor('edicion')
        if nombre and edicion:
            repetidas = Conferencia.objects.filter(
                nombre__iexact=nombre.strip(), edicion__iexact=edicion.strip(),
            )
            if instancia is not None:
                repetidas = repetidas.exclude(pk=instancia.pk)
            if repetidas.exists():
                raise serializers.ValidationError({
                    'nombre': [MENSAJE_CONFERENCIA_REPETIDA],
                    'edicion': [MENSAJE_CONFERENCIA_REPETIDA],
                })
        return datos

    def create(self, datos):
        # Toda conferencia nueva empieza en borrador y con la agenda sin publicar.
        datos['estado'] = 'BORRADOR'
        datos['agenda_publicada'] = False
        datos['fecha_publicacion_agenda'] = None
        return super().create(datos)
