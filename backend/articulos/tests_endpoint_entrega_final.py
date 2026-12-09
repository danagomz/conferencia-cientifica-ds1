from datetime import timedelta
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APITestCase
from storage3.utils import StorageException

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .entrega_final import (
    MENSAJE_DESHABILITADO, MENSAJE_SIN_CESION, MENSAJE_SIN_VERSION_FINAL,
    MENSAJE_SOLO_RESPONSABLE,
)
from .estado_aval import ESTADO_CON_AVAL_PRESENTACION
from .habilitacion_entrega_final import MENSAJE_ESTADO_NO_HABILITADO, MENSAJE_SIN_AVAL
from .models import AutorArticulo, Aval, EntregaFinalArticulo, VersionArticulo
from .plazo_entrega_final import MENSAJE_NO_INICIADO, MENSAJE_SIN_PLAZO, MENSAJE_VENCIDO
from .tests_consulta import crear_articulo

PDF = b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\n'


def pdf(nombre='archivo.pdf', contenido=PDF):
    return SimpleUploadedFile(nombre, contenido, content_type='application/pdf')


class EntregaFinalEndpointTests(APITestCase):
    """SDGC-253: el autor responsable entrega la versión final y el documento de derechos."""

    def setUp(self):
        self.ahora = timezone.now()
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.articulo = crear_articulo(
            self.conf, self.linea, self.autor, estado=ESTADO_CON_AVAL_PRESENTACION
        )
        self.version = VersionArticulo.objects.create(
            id_articulo=self.articulo, numero_version=2, tipo_version='CORREGIDA',
            archivo_pdf_path='a/2.pdf', nombre_archivo='2.pdf', tamano_bytes=10,
            id_usuario_carga=self.autor,
        )
        for i in range(2):
            usuario = usuario_con_rol(f'eva{i}@x.co', 'COMITE')
            Aval.objects.bulk_create([Aval(
                id_version=self.version, id_usuario_emite=usuario,
                tipo_aval=Aval.TIPO_PRESENTACION, decision_aval=Aval.DECISION_FAVORABLE,
            )])
        self.plazo = Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.DOCUMENTOS_FINALES,
            fecha_inicio=self.ahora - timedelta(days=1), fecha_fin=self.ahora + timedelta(days=5),
        )
        self.url = f'/api/articulos/{self.articulo.pk}/entrega-final/'
        self.client.force_authenticate(self.autor)

        patcher_final = patch(
            'articulos.entrega_final.subir_pdf_version_final',
            side_effect=lambda a, n, c: f'articulos/{a}/entregas_finales/{n}/version_final/x.pdf',
        )
        patcher_cesion = patch(
            'articulos.entrega_final.subir_pdf_cesion_firmada',
            side_effect=lambda a, n, c: f'articulos/{a}/entregas_finales/{n}/cesion_derechos/x.pdf',
        )
        self.subir_final = patcher_final.start()
        self.subir_cesion = patcher_cesion.start()
        self.addCleanup(patcher_final.stop)
        self.addCleanup(patcher_cesion.stop)

    def entregar(self, **archivos):
        datos = {'version_final': pdf('final.pdf'), 'cesion_firmada': pdf('cesion.pdf')}
        datos.update(archivos)
        datos = {k: v for k, v in datos.items() if v is not None}
        return self.client.post(self.url, datos, format='multipart')

    def test_entrega_correcta_guarda_ambos_documentos(self):
        respuesta = self.entregar()
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.data['entrega']['numero_entrega'], 1)
        entrega = EntregaFinalArticulo.objects.get()
        self.assertEqual(entrega.id_articulo, self.articulo)
        self.assertEqual(entrega.id_usuario_carga, self.autor)
        self.assertEqual(entrega.nombre_archivo_final, 'final.pdf')
        self.assertEqual(entrega.nombre_archivo_cesion, 'cesion.pdf')
        self.assertIn('version_final', entrega.archivo_final_path)
        self.assertIn('cesion_derechos', entrega.archivo_cesion_path)

    def test_nueva_entrega_conserva_el_historial(self):
        self.entregar()
        respuesta = self.entregar()
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.data['entrega']['numero_entrega'], 2)
        self.assertEqual(EntregaFinalArticulo.objects.filter(id_articulo=self.articulo).count(), 2)

    def test_entregar_no_cambia_el_estado_del_articulo(self):
        self.entregar()
        self.articulo.refresh_from_db()
        self.assertEqual(self.articulo.estado_articulo, ESTADO_CON_AVAL_PRESENTACION)

    def test_falta_la_version_final(self):
        respuesta = self.entregar(version_final=None)
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['version_final'], [MENSAJE_SIN_VERSION_FINAL])
        self.assertEqual(EntregaFinalArticulo.objects.count(), 0)

    def test_falta_el_documento_firmado(self):
        respuesta = self.entregar(cesion_firmada=None)
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['cesion_firmada'], [MENSAJE_SIN_CESION])
        self.subir_final.assert_not_called()

    def test_faltan_ambos_y_se_informan_juntos(self):
        respuesta = self.client.post(self.url, {}, format='multipart')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('version_final', respuesta.data)
        self.assertIn('cesion_firmada', respuesta.data)

    def test_archivo_que_no_es_pdf_se_rechaza_en_su_campo(self):
        respuesta = self.entregar(cesion_firmada=pdf('cesion.pdf', b'no es un pdf'))
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('cesion_firmada', respuesta.data)
        self.assertNotIn('version_final', respuesta.data)
        respuesta = self.entregar(version_final=pdf('final.txt'))
        self.assertIn('version_final', respuesta.data)

    def test_sin_aval_para_presentacion_se_rechaza(self):
        Aval.objects.all().delete()
        respuesta = self.entregar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['articulo'], [MENSAJE_SIN_AVAL])

    def test_estado_no_habilitado_se_rechaza(self):
        self.articulo.estado_articulo = 'ACEPTADO'
        self.articulo.save()
        respuesta = self.entregar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['articulo'], [MENSAJE_ESTADO_NO_HABILITADO])

    def test_plazo_no_configurado_no_iniciado_y_vencido_se_rechazan(self):
        self.plazo.fecha_inicio = self.ahora + timedelta(days=1)
        self.plazo.fecha_fin = self.ahora + timedelta(days=3)
        self.plazo.save()
        self.assertEqual(self.entregar().data['plazo'], [MENSAJE_NO_INICIADO])
        self.plazo.fecha_inicio = self.ahora - timedelta(days=5)
        self.plazo.fecha_fin = self.ahora - timedelta(days=1)
        self.plazo.save()
        self.assertEqual(self.entregar().data['plazo'], [MENSAJE_VENCIDO])
        self.plazo.delete()
        self.assertEqual(self.entregar().data['plazo'], [MENSAJE_SIN_PLAZO])
        self.assertEqual(EntregaFinalArticulo.objects.count(), 0)

    def test_articulo_deshabilitado_se_rechaza(self):
        self.articulo.habilitado = False
        self.articulo.save()
        respuesta = self.entregar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['articulo'], [MENSAJE_DESHABILITADO])

    def test_solo_el_autor_responsable_puede_entregar(self):
        coautor = usuario_con_rol('coautor@x.co', 'AUTOR')
        AutorArticulo.objects.create(
            id_articulo=self.articulo, id_usuario=coautor, nombres='Luis', apellidos='Gil',
            email='luis@x.co', institucion='Univalle', orden_autoria=2, es_responsable=False,
        )
        for usuario in (coautor, usuario_con_rol('otro@x.co', 'AUTOR')):
            self.client.force_authenticate(usuario)
            respuesta = self.entregar()
            self.assertEqual(respuesta.status_code, 403)
            self.assertEqual(str(respuesta.data['detail']), MENSAJE_SOLO_RESPONSABLE)

    def test_comite_y_sin_sesion_no_pueden_entregar(self):
        self.client.force_authenticate(usuario_con_rol('comite@x.co', 'COMITE'))
        self.assertEqual(self.entregar().status_code, 403)
        self.client.force_authenticate(None)
        self.assertIn(self.entregar().status_code, (401, 403))

    def test_articulo_inexistente_da_404(self):
        respuesta = self.client.post(
            '/api/articulos/99999/entrega-final/',
            {'version_final': pdf(), 'cesion_firmada': pdf()}, format='multipart',
        )
        self.assertEqual(respuesta.status_code, 404)

    def test_falla_del_almacenamiento_da_502_y_no_guarda_nada(self):
        self.subir_cesion.side_effect = StorageException('fallo')
        respuesta = self.entregar()
        self.assertEqual(respuesta.status_code, 502)
        self.assertEqual(EntregaFinalArticulo.objects.count(), 0)

    def test_get_informa_habilitacion_plazo_formato_e_historial(self):
        datos = self.client.get(self.url).data
        self.assertTrue(datos['habilitado'])
        self.assertTrue(datos['plazo_entrega_final']['abierto'])
        self.assertFalse(datos['formato_transferencia_disponible'])
        self.assertEqual(datos['entregas'], [])
        self.conf.formato_transferencia_path = 'conferencias/1/formatos/f.pdf'
        self.conf.save()
        self.entregar()
        datos = self.client.get(self.url).data
        self.assertTrue(datos['formato_transferencia_disponible'])
        self.assertEqual(len(datos['entregas']), 1)
        self.assertEqual(datos['entregas'][0]['numero_entrega'], 1)

    def test_get_solo_para_el_autor_responsable(self):
        self.client.force_authenticate(usuario_con_rol('otro@x.co', 'AUTOR'))
        self.assertEqual(self.client.get(self.url).status_code, 403)
