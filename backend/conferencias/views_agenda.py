
from django.db import transaction
from django.db.models import Prefetch, Max
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from articulos.models import Articulo, AutorArticulo
from articulos.estado_aval import ESTADO_CON_AVAL_PRESENTACION

from .models import (
    Conferencia,
    PresentacionAgenda,
    SesionAgenda,
)
from .permissions import EsMiembroComiteActivo
from .serializers_agenda import (
    AgendaEdicionSerializer,
    PresentacionAgendaSerializer,
)
from .disponibilidad_presentacion import problemas_disponibilidad
from .conflictos_presentacion import problemas_de_duplicidad
from .conflictos_autores import problemas_de_conflicto_autores
from .lineas_sesion_agenda import articulo_cabe_en_sesion
from .validaciones_agenda import hay_cruce
from .aviso_cambios_agenda import avisar_cambio_presentacion, foto_presentacion


class ActualizarPresentacionAgendaSerializer(serializers.Serializer):
    """Datos opcionales para modificar una presentación de la agenda."""

    id_sesion = serializers.IntegerField(required=False)
    id_articulo = serializers.IntegerField(required=False)
    hora_inicio = serializers.TimeField(required=False)
    hora_fin = serializers.TimeField(required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError(
                'Debe enviar al menos un campo para actualizar.'
            )
        return attrs


class ConsultarAgendaEdicionView(APIView):
    """Consulta la agenda vigente o en preparación para el comité científico."""

    permission_classes = [EsMiembroComiteActivo]

    def get(self, request, id_conferencia):
        conferencia = get_object_or_404(
            Conferencia.objects
            .select_related('configuracion_agenda')
            .prefetch_related(
                'dias_agenda__sesiones__id_sala',
                'dias_agenda__sesiones__id_linea',
                'dias_agenda__sesiones__id_tipo_presentacion',
                Prefetch(
                    'dias_agenda__sesiones__presentaciones__id_articulo__autores',
                    queryset=AutorArticulo.objects.order_by('orden_autoria'),
                ),
                'dias_agenda__descansos',
            ),
            id_conferencia=id_conferencia,
            )

        serializer = AgendaEdicionSerializer(conferencia)
        return Response(serializer.data)


class ActualizarPresentacionAgendaView(APIView):
    """Mueve o modifica una presentación, validando antes de guardar."""

    permission_classes = [EsMiembroComiteActivo]

    def patch(self, request, id_conferencia, id_presentacion):
        entrada = ActualizarPresentacionAgendaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data

        with transaction.atomic():
            presentacion = get_object_or_404(
                PresentacionAgenda.objects
                .select_for_update()
                .select_related('id_sesion', 'id_articulo'),
                pk=id_presentacion,
                id_sesion__id_dia__id_conferencia_id=id_conferencia,
                )

            # SDGC-391: datos antes del cambio, para avisar a los autores si la agenda ya
            # está publicada.
            programacion_anterior = foto_presentacion(presentacion)
            articulo_anterior = presentacion.id_articulo

            sesion = get_object_or_404(
                SesionAgenda.objects.select_related(
                    'id_dia',
                    'id_sala',
                    'id_linea',
                    'id_tipo_presentacion',
                ),
                pk=datos.get('id_sesion', presentacion.id_sesion_id),
                id_dia__id_conferencia_id=id_conferencia,
            )

            articulo = Articulo.objects.filter(
                pk=datos.get('id_articulo', presentacion.id_articulo_id),
                id_conferencia_id=id_conferencia,
                habilitado=True,
                estado_articulo=ESTADO_CON_AVAL_PRESENTACION,
            ).first()

            if articulo is None:
                raise ValidationError({
                    'articulo': [
                        'El artículo debe pertenecer a la conferencia, '
                        'estar habilitado y tener aval para presentación.'
                    ]
                })

            hora_inicio = datos.get(
                'hora_inicio',
                presentacion.hora_inicio,
            )
            hora_fin = datos.get(
                'hora_fin',
                presentacion.hora_fin,
            )

            errores = {}

            if not articulo_cabe_en_sesion(articulo, sesion):
                errores['sesion'] = [
                    'El artículo no pertenece a la línea temática de la sesión.'
                ]

            disponibilidad = problemas_disponibilidad(
                articulo,
                sesion,
                hora_inicio,
                hora_fin,
                excluir_presentacion=presentacion,
            )
            if disponibilidad:
                errores['horario'] = disponibilidad

            duplicidad = problemas_de_duplicidad(
                articulo,
                excluir_presentacion=presentacion,
            )
            if duplicidad:
                errores['articulo'] = duplicidad

            conflictos_autores = problemas_de_conflicto_autores(
                articulo,
                sesion,
                hora_inicio,
                hora_fin,
                excluir_presentacion=presentacion,
            )
            if conflictos_autores:
                errores['autores'] = conflictos_autores

            conflictos_sesiones = []
            otras_sesiones = SesionAgenda.objects.filter(
                id_sala_id=sesion.id_sala_id,
                id_dia_id=sesion.id_dia_id,
            ).exclude(pk=sesion.pk)

            for otra in otras_sesiones:
                if hay_cruce(
                        sesion.hora_inicio,
                        sesion.hora_fin,
                        otra.hora_inicio,
                        otra.hora_fin,
                ):
                    conflictos_sesiones.append(
                        f'La sesión elegida se cruza con otra sesión '
                        f'de la sala «{sesion.id_sala.nombre}».'
                    )

            if conflictos_sesiones:
                errores['sala'] = conflictos_sesiones

            if errores:
                raise ValidationError(errores)

            campos_actualizados = []

            if presentacion.id_sesion_id != sesion.pk:
                siguiente_orden = (
                                          PresentacionAgenda.objects
                                          .filter(id_sesion=sesion)
                                          .aggregate(maximo=Max('orden'))['maximo'] or 0
                                  ) + 1

                presentacion.id_sesion = sesion
                presentacion.orden = siguiente_orden
                campos_actualizados.extend(['id_sesion', 'orden'])

            if presentacion.id_articulo_id != articulo.pk:
                presentacion.id_articulo = articulo
                campos_actualizados.append('id_articulo')

            if presentacion.hora_inicio != hora_inicio:
                presentacion.hora_inicio = hora_inicio
                campos_actualizados.append('hora_inicio')

            if presentacion.hora_fin != hora_fin:
                presentacion.hora_fin = hora_fin
                campos_actualizados.append('hora_fin')

            if campos_actualizados:
                presentacion.save(update_fields=campos_actualizados)

        # SDGC-391: el correo se envía después de guardar (fuera de la transacción), así un
        # fallo del correo nunca deshace el cambio de la agenda.
        avisos = {'enviados': 0, 'fallidos': 0}
        if campos_actualizados:
            avisos = avisar_cambio_presentacion(
                sesion.id_dia.id_conferencia,
                programacion_anterior,
                foto_presentacion(presentacion),
                articulo_anterior,
                presentacion.id_articulo,
            )

        datos = dict(PresentacionAgendaSerializer(presentacion).data)
        datos['avisos_autores'] = avisos
        return Response(datos)
