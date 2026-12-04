from datetime import timedelta
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APITestCase
from storage3.utils import StorageException

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .models import (
    AsignacionEvaluador,
    AutorArticulo,
    DecisionComite,
    Evaluacion,
    VersionArticulo,
)
from .tests_consulta import crear_articulo


class CargarVersionArticuloTests(APITestCase):

    def setUp(self):
        self.conf = crear_conferencia()
        ahora = timezone.now()

        self.plazo_postulacion = Plazo.objects.create(
            id_conferencia=self.conf,
            tipo_plazo=Plazo.POSTULACION,
            fecha_inicio=ahora - timedelta(days=1),
            fecha_fin=ahora + timedelta(days=5),
        )
        self.plazo_versiones = Plazo.objects.create(
            id_conferencia=self.conf,
            tipo_plazo=Plazo.VERSIONES_CORREGIDAS,
            fecha_inicio=ahora - timedelta(days=1),
            fecha_fin=ahora + timedelta(days=5),
        )

        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='Inteligencia artificial',
        )

        self.autor = usuario_con_rol('responsable@x.co', 'AUTOR')
        self.otro_autor = usuario_con_rol('coautor@x.co', 'AUTOR')
        self.usuario_ajeno = usuario_con_rol('ajeno@x.co', 'AUTOR')
        self.evaluador = usuario_con_rol('evaluador@x.co', 'COMITE')

        self.articulo = crear_articulo(
            self.conf, self.linea, self.autor
        )

        AutorArticulo.objects.create(
            id_articulo=self.articulo,
            id_usuario=self.otro_autor,
            nombres='Carlos',
            apellidos='Gómez',
            email='coautor@x.co',
            institucion='Univalle',
            orden_autoria=2,
            es_responsable=False,
        )

        self.url = (
            f'/api/articulos/{self.articulo.id_articulo}/versiones/'
        )

    def archivo_pdf(self, nombre='articulo.pdf'):
        return SimpleUploadedFile(
            nombre,
            b'%PDF-1.4 contenido de prueba',
            content_type='application/pdf',
        )

    def registrar_decision_aceptada(self):
        self.articulo.estado_articulo = DecisionComite.DECISION_ACEPTADO
        self.articulo.save(update_fields=['estado_articulo'])

        DecisionComite.objects.create(
            id_articulo=self.articulo,
            id_usuario_decide=self.evaluador,
            decision=DecisionComite.DECISION_ACEPTADO,
            fundamentos='El artículo cumple los criterios de aceptación.',
            total_aceptaciones=1,
            total_rechazos=0,
        )

    @patch(
        'articulos.views.subir_pdf_articulo',
        return_value='articulos/1/versiones/1/archivo.pdf',
    )
    def test_autor_responsable_puede_cargar_version(self, subir):
        self.client.force_authenticate(self.autor)

        respuesta = self.client.post(
            self.url,
            {'archivo': self.archivo_pdf()},
            format='multipart',
        )

        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(VersionArticulo.objects.count(), 1)

        version = VersionArticulo.objects.get()
        self.assertEqual(version.id_articulo, self.articulo)
        self.assertEqual(version.numero_version, 1)
        self.assertEqual(version.tipo_version, 'ORIGINAL')
        self.assertEqual(version.nombre_archivo, 'articulo.pdf')
        self.assertEqual(version.id_usuario_carga, self.autor)
        subir.assert_called_once()

    @patch(
        'articulos.views.subir_pdf_articulo',
        side_effect=[
            'articulos/1/versiones/1/archivo1.pdf',
            'articulos/1/versiones/2/archivo2.pdf',
        ],
    )
    def test_nueva_version_conserva_las_versiones_anteriores(self, subir):
        self.client.force_authenticate(self.autor)

        primera_respuesta = self.client.post(
            self.url,
            {'archivo': self.archivo_pdf('articulo.pdf')},
            format='multipart',
        )
        self.assertEqual(primera_respuesta.status_code, 201)

        asignacion = AsignacionEvaluador.objects.create(
            id_articulo=self.articulo,
            id_evaluador=self.evaluador,
            id_usuario_asigna=self.autor,
            estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
        )

        version_original = VersionArticulo.objects.get(
            id_articulo=self.articulo,
            numero_version=1,
        )

        evaluacion = Evaluacion.objects.create(
            id_asignacion=asignacion,
            id_version=version_original,
            comentarios='Comentarios sobre la versión original.',
            calificaciones_por_dimension=[],
            decision='ACEPTAR',
            estado_evaluacion='REGISTRADA',
            tipo_evaluacion='INDIVIDUAL',
        )

        self.registrar_decision_aceptada()

        segunda_respuesta = self.client.post(
            self.url,
            {'archivo': self.archivo_pdf('articulo_corregido.pdf')},
            format='multipart',
        )

        self.assertEqual(segunda_respuesta.status_code, 201)

        versiones = VersionArticulo.objects.filter(
            id_articulo=self.articulo
        ).order_by('numero_version')

        self.assertEqual(versiones.count(), 2)

        primera_version, segunda_version = list(versiones)

        self.assertEqual(primera_version.numero_version, 1)
        self.assertEqual(primera_version.tipo_version, 'ORIGINAL')
        self.assertEqual(primera_version.nombre_archivo, 'articulo.pdf')
        self.assertEqual(
            primera_version.archivo_pdf_path,
            'articulos/1/versiones/1/archivo1.pdf',
        )

        self.assertEqual(segunda_version.numero_version, 2)
        self.assertEqual(segunda_version.tipo_version, 'CORREGIDA')
        self.assertEqual(
            segunda_version.nombre_archivo,
            'articulo_corregido.pdf',
        )
        self.assertEqual(
            segunda_version.archivo_pdf_path,
            'articulos/1/versiones/2/archivo2.pdf',
        )

        self.assertEqual(primera_version.id_usuario_carga, self.autor)
        self.assertEqual(segunda_version.id_usuario_carga, self.autor)
        self.assertEqual(
            primera_version.id_articulo_id,
            self.articulo.id_articulo,
        )
        self.assertEqual(
            segunda_version.id_articulo_id,
            self.articulo.id_articulo,
        )

        self.assertEqual(evaluacion.id_version, primera_version)
        self.assertEqual(primera_version.evaluaciones.count(), 1)
        self.assertEqual(segunda_version.evaluaciones.count(), 0)
        self.assertEqual(
            evaluacion.comentarios,
            'Comentarios sobre la versión original.',
        )

        subir.assert_called()
        self.assertEqual(subir.call_count, 2)

    @patch(
        'articulos.views.subir_pdf_articulo',
        return_value='articulos/1/versiones/1/archivo.pdf',
    )
    def test_rechaza_version_corregida_si_articulo_no_esta_aceptado(self, subir):
        self.client.force_authenticate(self.autor)

        primera_respuesta = self.client.post(
            self.url,
            {'archivo': self.archivo_pdf('articulo.pdf')},
            format='multipart',
        )
        self.assertEqual(primera_respuesta.status_code, 201)

        with patch('articulos.views.subir_pdf_articulo') as subir_segunda:
            segunda_respuesta = self.client.post(
                self.url,
                {'archivo': self.archivo_pdf('articulo_corregido.pdf')},
                format='multipart',
            )

        self.assertEqual(segunda_respuesta.status_code, 400)
        self.assertIn('articulo', segunda_respuesta.data)
        self.assertEqual(VersionArticulo.objects.count(), 1)
        subir_segunda.assert_not_called()

    @patch(
        'articulos.views.subir_pdf_articulo',
        return_value='articulos/1/versiones/1/archivo.pdf',
    )
    def test_rechaza_version_corregida_si_no_existe_plazo(self, subir):
        self.client.force_authenticate(self.autor)

        primera_respuesta = self.client.post(
            self.url,
            {'archivo': self.archivo_pdf('articulo.pdf')},
            format='multipart',
        )
        self.assertEqual(primera_respuesta.status_code, 201)

        self.registrar_decision_aceptada()
        self.plazo_versiones.delete()

        with patch('articulos.views.subir_pdf_articulo') as subir_segunda:
            segunda_respuesta = self.client.post(
                self.url,
                {'archivo': self.archivo_pdf('articulo_corregido.pdf')},
                format='multipart',
            )

        self.assertEqual(segunda_respuesta.status_code, 400)
        self.assertIn('plazo', segunda_respuesta.data)
        self.assertEqual(VersionArticulo.objects.count(), 1)
        subir_segunda.assert_not_called()

    @patch(
        'articulos.views.subir_pdf_articulo',
        return_value='articulos/1/versiones/1/archivo.pdf',
    )
    def test_rechaza_version_corregida_si_plazo_esta_vencido(self, subir):
        self.client.force_authenticate(self.autor)

        primera_respuesta = self.client.post(
            self.url,
            {'archivo': self.archivo_pdf('articulo.pdf')},
            format='multipart',
        )
        self.assertEqual(primera_respuesta.status_code, 201)

        self.registrar_decision_aceptada()
        self.plazo_versiones.fecha_fin = (
            timezone.now() - timedelta(days=1)
        )
        self.plazo_versiones.save(update_fields=['fecha_fin'])

        with patch('articulos.views.subir_pdf_articulo') as subir_segunda:
            segunda_respuesta = self.client.post(
                self.url,
                {'archivo': self.archivo_pdf('articulo_corregido.pdf')},
                format='multipart',
            )

        self.assertEqual(segunda_respuesta.status_code, 400)
        self.assertIn('plazo', segunda_respuesta.data)
        self.assertEqual(VersionArticulo.objects.count(), 1)
        subir_segunda.assert_not_called()

    def test_rechaza_primera_version_con_plazo_vencido(self):
        self.plazo_postulacion.fecha_fin = timezone.now() - timedelta(days=1)
        self.plazo_postulacion.save(update_fields=['fecha_fin'])

        self.client.force_authenticate(self.autor)

        with patch('articulos.views.subir_pdf_articulo') as subir:
            respuesta = self.client.post(
                self.url,
                {'archivo': self.archivo_pdf()},
                format='multipart',
            )

        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('venció', str(respuesta.data))
        self.assertEqual(VersionArticulo.objects.count(), 0)
        subir.assert_not_called()

    def test_rechaza_primera_version_antes_del_inicio_del_plazo(self):
        self.plazo_postulacion.fecha_inicio = timezone.now() + timedelta(days=1)
        self.plazo_postulacion.save(update_fields=['fecha_inicio'])

        self.client.force_authenticate(self.autor)

        with patch('articulos.views.subir_pdf_articulo') as subir:
            respuesta = self.client.post(
                self.url,
                {'archivo': self.archivo_pdf()},
                format='multipart',
            )

        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('no ha comenzado', str(respuesta.data))
        self.assertEqual(VersionArticulo.objects.count(), 0)
        subir.assert_not_called()

    def test_coautor_no_responsable_no_puede_cargar(self):
        self.client.force_authenticate(self.otro_autor)

        respuesta = self.client.post(
            self.url,
            {'archivo': self.archivo_pdf()},
            format='multipart',
        )

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(VersionArticulo.objects.count(), 0)

    def test_usuario_no_asociado_no_puede_cargar(self):
        self.client.force_authenticate(self.usuario_ajeno)

        respuesta = self.client.post(
            self.url,
            {'archivo': self.archivo_pdf()},
            format='multipart',
        )

        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(VersionArticulo.objects.count(), 0)

    def test_rechaza_carga_sin_archivo(self):
        self.client.force_authenticate(self.autor)

        respuesta = self.client.post(
            self.url,
            {},
            format='multipart',
        )

        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(VersionArticulo.objects.count(), 0)

    def test_articulo_inexistente_no_permite_cargar(self):
        self.client.force_authenticate(self.autor)

        respuesta = self.client.post(
            '/api/articulos/999999/versiones/',
            {'archivo': self.archivo_pdf()},
            format='multipart',
        )

        self.assertEqual(respuesta.status_code, 404)
        self.assertEqual(VersionArticulo.objects.count(), 0)

    @patch(
        'articulos.views.subir_pdf_articulo',
        side_effect=StorageException('Error de almacenamiento'),
    )
    def test_fallo_de_supabase_no_crea_version(self, subir):
        self.client.force_authenticate(self.autor)

        respuesta = self.client.post(
            self.url,
            {'archivo': self.archivo_pdf()},
            format='multipart',
        )

        self.assertEqual(respuesta.status_code, 502)
        self.assertEqual(VersionArticulo.objects.count(), 0)
        self.assertIn(
            'No fue posible almacenar',
            respuesta.data['mensaje'],
        )
        subir.assert_called_once()