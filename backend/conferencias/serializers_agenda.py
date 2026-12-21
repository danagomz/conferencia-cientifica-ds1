
from rest_framework import serializers

from articulos.models import Articulo, AutorArticulo

from .models import (
    Conferencia,
    ConfiguracionAgenda,
    DiaAgenda,
    SalaAgenda,
    TipoPresentacionAgenda,
    SesionAgenda,
    DescansoAgenda,
    PresentacionAgenda,
    LineaTematica,
)


class AutorAgendaSerializer(serializers.ModelSerializer):
    class Meta:
        model = AutorArticulo
        fields = [
            'id_autor_articulo',
            'nombres',
            'apellidos',
            'email',
            'institucion',
            'orden_autoria',
            'es_responsable',
        ]


class ArticuloAgendaSerializer(serializers.ModelSerializer):
    autores = serializers.SerializerMethodField()

    class Meta:
        model = Articulo
        fields = ['id_articulo', 'titulo', 'autores']

    def get_autores(self, obj):
        return AutorAgendaSerializer(obj.autores.all(), many=True).data


class ConfiguracionAgendaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConfiguracionAgenda
        fields = ['hora_inicio_jornada', 'hora_fin_jornada']


class SalaAgendaSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalaAgenda
        fields = ['id_sala', 'nombre', 'capacidad', 'descripcion', 'habilitada']


class LineaTematicaAgendaSerializer(serializers.ModelSerializer):
    class Meta:
        model = LineaTematica
        fields = ['id_linea', 'nombre', 'descripcion']


class TipoPresentacionAgendaSerializer(serializers.ModelSerializer):
    class Meta:
        model = TipoPresentacionAgenda
        fields = [
            'id_tipo_presentacion',
            'nombre',
            'duracion_minutos',
            'es_presentacion_larga',
        ]


class PresentacionAgendaSerializer(serializers.ModelSerializer):
    articulo = ArticuloAgendaSerializer(source='id_articulo', read_only=True)

    class Meta:
        model = PresentacionAgenda
        fields = [
            'id_presentacion',
            'id_sesion',
            'orden',
            'hora_inicio',
            'hora_fin',
            'articulo',
        ]


class DescansoAgendaSerializer(serializers.ModelSerializer):
    class Meta:
        model = DescansoAgenda
        fields = [
            'id_descanso',
            'nombre',
            'hora_inicio',
            'hora_fin',
            'descripcion',
        ]


class SesionAgendaSerializer(serializers.ModelSerializer):
    sala = SalaAgendaSerializer(source='id_sala', read_only=True)
    linea_tematica = LineaTematicaAgendaSerializer(
        source='id_linea',
        read_only=True,
    )
    tipo_presentacion = TipoPresentacionAgendaSerializer(
        source='id_tipo_presentacion',
        read_only=True,
    )
    presentaciones = PresentacionAgendaSerializer(many=True, read_only=True)

    class Meta:
        model = SesionAgenda
        fields = [
            'id_sesion',
            'hora_inicio',
            'hora_fin',
            'sala',
            'linea_tematica',
            'tipo_presentacion',
            'presentaciones',
        ]


class DiaAgendaSerializer(serializers.ModelSerializer):
    sesiones = SesionAgendaSerializer(many=True, read_only=True)
    descansos = DescansoAgendaSerializer(many=True, read_only=True)

    class Meta:
        model = DiaAgenda
        fields = ['id_dia', 'fecha', 'orden', 'sesiones', 'descansos']


class AgendaEdicionSerializer(serializers.ModelSerializer):
    configuracion = serializers.SerializerMethodField()
    dias = DiaAgendaSerializer(source='dias_agenda', many=True, read_only=True)

    class Meta:
        model = Conferencia
        fields = [
            'id_conferencia',
            'nombre',
            'edicion',
            'estado',
            'agenda_publicada',
            'fecha_publicacion_agenda',
            'configuracion',
            'dias',
        ]

    def get_configuracion(self, obj):
        try:
            configuracion = obj.configuracion_agenda
        except ConfiguracionAgenda.DoesNotExist:
            return None

        return ConfiguracionAgendaSerializer(configuracion).data
