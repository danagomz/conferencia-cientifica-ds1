from datetime import timedelta
from unittest.mock import patch

from django.utils import timezone
from rest_framework.test import APITestCase
from storage3.utils import StorageException

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .estado_aval import ESTADO_CON_AVAL_PRESENTACION
from .estado_aval_publicacion import ESTADO_CON_AVAL_PUBLICACION
from .models import AutorArticulo, Aval, EntregaFinalArticulo
from .plazo_revision_final import MENSAJE_NO_INICIADO, MENSAJE_SIN_PLAZO, MENSAJE_VENCIDO
from .revision_final import (
    MENSAJE_ESTADO_NO_REVISABLE, MENSAJE_SIN_DOCUMENTOS, MENSAJE_YA_CON_AVAL,
    MENSAJE_YA_REVISADA,
)
from .revisor_final import MENSAJE_ES_AUTOR, MENSAJE_NO_ES_COMITE
from .tests_avales import crear_version
from .tests_consulta import crear_articulo


class RevisionFinalEndpointTests(APITestCase):
    """SDGC-263 y SDGC-389: el revisor final registra su decisión sobre la entrega final."""

    def setUp(self):
        self.ahora = timezone.now()
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.articulo = crear_articulo(
            self.conf, self.linea, self.autor, estado=ESTADO_CON_AVAL_PRESENTACION
        )
        self.version = crear_version(self.articulo, self.autor)
        self.entrega = self.entregar(1, self.ahora - timedelta(hours=2))
        self.plazo = Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.DOCUMENTOS_FINALES,
            fecha_inicio=self.ahora - timedelta(days=1), fecha_fin=self.ahora + timedelta(days=3),
        )
        self.url = f'/api/articulos/{self.articulo.pk}/revision-final/'
        self.client.force_authenticate(self.comite)

    def entregar(self, numero, fecha):
        return EntregaFinalArticulo.objects.create(
            id_articulo=self.articulo, numero_entrega=numero, fecha_entrega=fecha,
            archivo_final_path=f'f{numero}.pdf', nombre_archivo_final=f'final{numero}.pdf',
            tamano_archivo_final=10, archivo_cesion_path=f'c{numero}.pdf',
            nombre_archivo_cesion=f'cesion{numero}.pdf', tamano_archivo_cesion=10,
            id_usuario_carga=self.autor,
        )

    def decidir(self, decision='FAVORABLE', comentarios='Todo en orden'):
        return self.client.post(
            self.url, {'decision_aval': decision, 'comentarios': comentarios}, format='json'
        )

    def estado(self):
        self.articulo.refresh_from_db()
        return self.articulo.estado_articulo

    def test_aval_favorable_registra_y_cambia_el_estado(self):
        respuesta = self.decidir()
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.data['estado_articulo'], ESTADO_CON_AVAL_PUBLICACION)
        aval = Aval.objects.get()
        self.assertEqual(aval.tipo_aval, Aval.TIPO_PUBLICACION)
        self.assertEqual(aval.decision_aval, Aval.DECISION_FAVORABLE)
        self.assertEqual(aval.id_usuario_emite, self.comite)
        self.assertEqual(aval.id_version, self.version)
        self.assertIsNone(aval.id_asignacion)
        self.assertEqual(aval.comentarios, 'Todo en orden')
        self.assertEqual(self.estado(), ESTADO_CON_AVAL_PUBLICACION)

    def test_un_solo_aval_basta_sin_los_evaluadores_originales(self):
        self.assertEqual(self.decidir().status_code, 201)
        self.assertEqual(Aval.objects.count(), 1)

    def test_aval_no_favorable_se_registra_sin_cambiar_el_estado(self):
        respuesta = self.decidir('NO_FAVORABLE', 'Falta firma')
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.data['estado_articulo'], ESTADO_CON_AVAL_PRESENTACION)
        self.assertEqual(self.estado(), ESTADO_CON_AVAL_PRESENTACION)
        self.assertEqual(Aval.objects.get().decision_aval, Aval.DECISION_NO_FAVORABLE)

    def test_desfavorable_se_acepta_como_sinonimo(self):
        respuesta = self.decidir('desfavorable')
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(Aval.objects.get().decision_aval, Aval.DECISION_NO_FAVORABLE)

    def test_comentarios_son_opcionales(self):
        respuesta = self.client.post(self.url, {'decision_aval': 'FAVORABLE'}, format='json')
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(Aval.objects.get().comentarios, '')

    def test_decision_invalida_o_ausente(self):
        for cuerpo in ({}, {'decision_aval': ''}, {'decision_aval': 'TAL VEZ'}):
            respuesta = self.client.post(self.url, cuerpo, format='json')
            self.assertEqual(respuesta.status_code, 400)
            self.assertIn('decision_aval', respuesta.data)
        self.assertEqual(Aval.objects.count(), 0)

    def test_sin_documentos_finales_no_se_puede_revisar(self):
        self.entrega.delete()
        respuesta = self.decidir()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['articulo'], [MENSAJE_SIN_DOCUMENTOS])
        self.assertEqual(Aval.objects.count(), 0)
        self.assertEqual(self.estado(), ESTADO_CON_AVAL_PRESENTACION)

    def test_entrega_incompleta_no_se_puede_revisar(self):
        EntregaFinalArticulo.objects.filter(pk=self.entrega.pk).update(archivo_cesion_path='')
        respuesta = self.decidir()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['articulo'], [MENSAJE_SIN_DOCUMENTOS])

    def test_articulo_en_otro_estado_no_se_revisa(self):
        self.articulo.estado_articulo = 'ACEPTADO'
        self.articulo.save()
        respuesta = self.decidir()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['articulo'], [MENSAJE_ESTADO_NO_REVISABLE])

    def test_articulo_ya_con_aval_para_publicacion(self):
        self.decidir()
        respuesta = self.decidir()
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['articulo'], [MENSAJE_YA_CON_AVAL])
        self.assertEqual(Aval.objects.count(), 1)

    def test_plazo_no_configurado_no_iniciado_y_vencido(self):
        self.plazo.fecha_inicio = self.ahora + timedelta(days=1)
        self.plazo.fecha_fin = self.ahora + timedelta(days=2)
        self.plazo.save()
        self.assertEqual(self.decidir().data['plazo'], [MENSAJE_NO_INICIADO])
        self.plazo.fecha_inicio = self.ahora - timedelta(days=4)
        self.plazo.fecha_fin = self.ahora - timedelta(days=1)
        self.plazo.save()
        self.assertEqual(self.decidir().data['plazo'], [MENSAJE_VENCIDO])
        self.plazo.delete()
        self.assertEqual(self.decidir().data['plazo'], [MENSAJE_SIN_PLAZO])
        self.assertEqual(Aval.objects.count(), 0)

    def test_misma_entrega_no_se_revisa_dos_veces_pero_una_nueva_si(self):
        self.assertEqual(self.decidir('NO_FAVORABLE').status_code, 201)
        respuesta = self.decidir('FAVORABLE')
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(respuesta.data['articulo'], [MENSAJE_YA_REVISADA])
        # El autor vuelve a entregar: se puede revisar la nueva entrega.
        self.entregar(2, timezone.now() + timedelta(minutes=1))
        respuesta = self.decidir('FAVORABLE')
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(self.estado(), ESTADO_CON_AVAL_PUBLICACION)
        self.assertEqual(Aval.objects.count(), 2)

    def test_otro_miembro_del_comite_tambien_puede_revisar(self):
        self.client.force_authenticate(usuario_con_rol('comite2@x.co', 'COMITE'))
        self.assertEqual(self.decidir().status_code, 201)

    def test_autor_y_administrador_no_pueden_revisar(self):
        for usuario in (self.autor, usuario_con_rol('admin@x.co', 'ADMIN')):
            self.client.force_authenticate(usuario)
            respuesta = self.decidir()
            self.assertEqual(respuesta.status_code, 403)
            self.assertEqual(str(respuesta.data['detail']), MENSAJE_NO_ES_COMITE)
        self.assertEqual(Aval.objects.count(), 0)

    def test_comite_que_es_autor_del_articulo_no_puede_revisar(self):
        AutorArticulo.objects.create(
            id_articulo=self.articulo, id_usuario=self.comite, nombres='Luis', apellidos='Gil',
            email='luis@x.co', institucion='Univalle', orden_autoria=2, es_responsable=False,
        )
        respuesta = self.decidir()
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(str(respuesta.data['detail']), MENSAJE_ES_AUTOR)

    def test_sin_sesion_y_articulo_inexistente(self):
        self.client.force_authenticate(None)
        self.assertIn(self.decidir().status_code, (401, 403))
        self.client.force_authenticate(self.comite)
        respuesta = self.client.post(
            '/api/articulos/99999/revision-final/', {'decision_aval': 'FAVORABLE'}, format='json'
        )
        self.assertEqual(respuesta.status_code, 404)

    def test_aval_de_presentacion_no_se_confunde_con_el_final(self):
        Aval.objects.create(
            id_version=self.version, id_usuario_emite=self.comite,
            tipo_aval=Aval.TIPO_PRESENTACION, decision_aval=Aval.DECISION_FAVORABLE,
        )
        self.assertEqual(self.decidir().status_code, 201)

    @patch('articulos.revision_final.crear_url_firmada_pdf', side_effect=lambda r: f'https://u/{r}')
    def test_get_devuelve_entrega_con_enlaces_plazo_e_historial(self, _url):
        datos = self.client.get(self.url).data
        self.assertTrue(datos['puede_revisar'])
        self.assertTrue(datos['plazo_revision_final']['abierto'])
        self.assertEqual(datos['ultima_entrega']['numero_entrega'], 1)
        self.assertEqual(datos['ultima_entrega']['url_version_final'], 'https://u/f1.pdf')
        self.assertEqual(datos['ultima_entrega']['url_cesion_firmada'], 'https://u/c1.pdf')
        self.assertEqual(datos['avales_finales'], [])
        self.decidir('NO_FAVORABLE', 'Falta firma')
        datos = self.client.get(self.url).data
        self.assertFalse(datos['puede_revisar'])
        self.assertEqual(datos['avales_finales'][0]['decision_aval'], 'NO_FAVORABLE')
        self.assertEqual(datos['avales_finales'][0]['comentarios'], 'Falta firma')

    @patch('articulos.revision_final.crear_url_firmada_pdf', side_effect=StorageException('x'))
    def test_get_con_falla_de_almacenamiento_devuelve_enlaces_vacios(self, _url):
        datos = self.client.get(self.url).data
        self.assertIsNone(datos['ultima_entrega']['url_version_final'])
        self.assertIsNone(datos['ultima_entrega']['url_cesion_firmada'])

    def test_get_sin_entrega_no_se_puede_revisar(self):
        self.entrega.delete()
        datos = self.client.get(self.url).data
        self.assertFalse(datos['puede_revisar'])
        self.assertIsNone(datos['ultima_entrega'])

    def test_get_solo_para_el_revisor_autorizado(self):
        self.client.force_authenticate(self.autor)
        self.assertEqual(self.client.get(self.url).status_code, 403)
