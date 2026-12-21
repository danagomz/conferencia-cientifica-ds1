from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from conferencias.models import LineaTematica, Plazo
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol

from .consulta_avales_comite import (
    AVALO, PENDIENTE, PLAZO_ABIERTO, PLAZO_NO_INICIADO, PLAZO_SIN_CONFIGURAR, PLAZO_VENCIDO,
    RESULTADO_CON_AVAL, RESULTADO_EN_PROCESO, RESULTADO_SIN_AVALES, RESULTADO_SIN_VERSION,
)
from .models import AsignacionEvaluador, Aval, Evaluacion, VersionArticulo
from .tests_consulta import crear_articulo


class ConsultaAvalesComiteTests(APITestCase):
    """SDGC-247: el comité consulta los avales de los evaluadores originales."""

    def setUp(self):
        self.ahora = timezone.now()
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(id_conferencia=self.conf, nombre='IA')
        self.autor = usuario_con_rol('autor@x.co', 'AUTOR')
        self.comite = usuario_con_rol('comite@x.co', 'COMITE')
        self.articulo = crear_articulo(self.conf, self.linea, self.autor, estado='ACEPTADO')
        self.original = self.version(1, 'ORIGINAL')
        self.evaluadores = [usuario_con_rol(f'eva{i}@x.co', 'COMITE') for i in range(3)]
        for i, usuario in enumerate(self.evaluadores):
            usuario.first_name = f'Eva{i}'
            usuario.last_name = 'Gil'
            usuario.save()
            asignacion = AsignacionEvaluador.objects.create(
                id_articulo=self.articulo, id_evaluador=usuario, id_usuario_asigna=self.comite,
            )
            Evaluacion.objects.create(
                id_asignacion=asignacion, id_version=self.original, comentarios='c',
                decision='ACEPTAR', estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
            )
        self.corregida = self.version(2, 'CORREGIDA')
        self.plazo = Plazo.objects.create(
            id_conferencia=self.conf, tipo_plazo=Plazo.AVALES,
            fecha_inicio=self.ahora - timedelta(days=2), fecha_fin=self.ahora + timedelta(days=2),
        )
        self.url = f'/api/articulos/{self.articulo.pk}/avales/'
        self.client.force_authenticate(self.comite)

    def version(self, numero, tipo):
        return VersionArticulo.objects.create(
            id_articulo=self.articulo, numero_version=numero, tipo_version=tipo,
            archivo_pdf_path=f'a/{numero}.pdf', nombre_archivo=f'{numero}.pdf',
            tamano_bytes=10, id_usuario_carga=self.autor,
        )

    def avalar(self, indice, decision='FAVORABLE', comentarios=''):
        usuario = self.evaluadores[indice]
        return Aval.objects.create(
            id_version=self.corregida, id_usuario_emite=usuario, tipo_aval=Aval.TIPO_PRESENTACION,
            decision_aval=decision, comentarios=comentarios,
        )

    def consultar(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        return respuesta.data

    def test_sin_avales_todos_pendientes_y_en_proceso(self):
        datos = self.consultar()
        self.assertEqual(len(datos['evaluadores']), 3)
        self.assertTrue(all(e['estado'] == PENDIENTE for e in datos['evaluadores']))
        self.assertEqual(datos['totales'], {
            'favorables': 0, 'no_favorables': 0, 'pendientes': 3,
            'total_evaluadores': 3, 'minimo_favorables': 2,
        })
        self.assertEqual(datos['resultado'], RESULTADO_EN_PROCESO)
        self.assertEqual(datos['id_version_corregida'], self.corregida.pk)

    def test_muestra_quien_avalo_decision_y_comentarios(self):
        self.avalar(0, 'FAVORABLE', 'Bien corregido')
        self.avalar(1, 'NO_FAVORABLE', 'Falta algo')
        datos = self.consultar()
        por_email = {e['email']: e for e in datos['evaluadores']}
        primero = por_email['eva0@x.co']
        self.assertEqual(primero['estado'], AVALO)
        self.assertEqual(primero['decision_aval'], 'FAVORABLE')
        self.assertEqual(primero['comentarios'], 'Bien corregido')
        self.assertEqual(primero['nombre'], 'Eva0 Gil')
        self.assertIsNotNone(primero['fecha_aval'])
        self.assertEqual(por_email['eva1@x.co']['decision_aval'], 'NO_FAVORABLE')
        self.assertEqual(por_email['eva2@x.co']['estado'], PENDIENTE)
        self.assertEqual(datos['totales']['favorables'], 1)
        self.assertEqual(datos['totales']['no_favorables'], 1)
        self.assertEqual(datos['totales']['pendientes'], 1)

    def test_dos_favorables_dan_aval_para_presentacion(self):
        self.avalar(0)
        self.avalar(1)
        datos = self.consultar()
        self.assertEqual(datos['resultado'], RESULTADO_CON_AVAL)
        self.assertEqual(datos['articulo']['estado'], 'CON AVAL PARA PRESENTACIÓN')

    def test_dos_no_favorables_ya_no_alcanzan_el_minimo_aunque_el_plazo_siga_abierto(self):
        self.avalar(0, 'NO_FAVORABLE')
        self.avalar(1, 'NO_FAVORABLE')
        datos = self.consultar()
        self.assertEqual(datos['plazo_aval']['estado'], PLAZO_ABIERTO)
        self.assertEqual(datos['resultado'], RESULTADO_SIN_AVALES)

    def test_un_no_favorable_aun_puede_llegar_a_dos(self):
        self.avalar(0, 'NO_FAVORABLE')
        self.assertEqual(self.consultar()['resultado'], RESULTADO_EN_PROCESO)

    def test_plazo_vencido_sin_dos_favorables_no_alcanza(self):
        self.plazo.fecha_fin = self.ahora - timedelta(hours=1)
        self.plazo.save()
        self.avalar(0)
        datos = self.consultar()
        self.assertEqual(datos['plazo_aval']['estado'], PLAZO_VENCIDO)
        self.assertFalse(datos['plazo_aval']['abierto'])
        self.assertEqual(datos['resultado'], RESULTADO_SIN_AVALES)

    def test_estados_del_plazo(self):
        datos = self.consultar()
        self.assertEqual(datos['plazo_aval']['estado'], PLAZO_ABIERTO)
        self.assertTrue(datos['plazo_aval']['abierto'])
        self.plazo.fecha_inicio = self.ahora + timedelta(days=1)
        self.plazo.fecha_fin = self.ahora + timedelta(days=3)
        self.plazo.save()
        self.assertEqual(self.consultar()['plazo_aval']['estado'], PLAZO_NO_INICIADO)
        self.plazo.delete()
        datos = self.consultar()
        self.assertEqual(datos['plazo_aval']['estado'], PLAZO_SIN_CONFIGURAR)
        self.assertIsNone(datos['plazo_aval']['fecha_fin'])

    def test_sin_version_corregida(self):
        self.corregida.delete()
        datos = self.consultar()
        self.assertEqual(datos['resultado'], RESULTADO_SIN_VERSION)
        self.assertIsNone(datos['id_version_corregida'])
        self.assertEqual(datos['totales']['pendientes'], 3)

    def test_solo_cuentan_avales_de_la_version_corregida_vigente(self):
        antigua = self.corregida
        self.corregida = self.version(3, 'CORREGIDA')
        Aval.objects.create(
            id_version=antigua, id_usuario_emite=self.evaluadores[0],
            tipo_aval=Aval.TIPO_PRESENTACION, decision_aval='FAVORABLE',
        )
        self.assertEqual(self.consultar()['totales']['favorables'], 0)

    def test_aval_de_publicacion_no_cuenta(self):
        Aval.objects.create(
            id_version=self.corregida, id_usuario_emite=self.evaluadores[0],
            tipo_aval=Aval.TIPO_PUBLICACION, decision_aval='FAVORABLE',
        )
        self.assertEqual(self.consultar()['totales']['favorables'], 0)

    def test_evaluador_asignado_que_no_evaluo_el_original_no_es_original(self):
        extra = usuario_con_rol('extra@x.co', 'COMITE')
        AsignacionEvaluador.objects.create(
            id_articulo=self.articulo, id_evaluador=extra, id_usuario_asigna=self.comite,
        )
        self.assertEqual(self.consultar()['totales']['total_evaluadores'], 3)

    def test_autor_no_puede_consultar(self):
        self.client.force_authenticate(self.autor)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_sin_sesion_no_puede_consultar(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(self.url).status_code, (401, 403))

    def test_articulo_inexistente_da_404(self):
        self.assertEqual(self.client.get('/api/articulos/99999/avales/').status_code, 404)

    def test_no_modifica_avales_ni_estado(self):
        self.consultar()
        self.assertEqual(Aval.objects.count(), 0)
        self.articulo.refresh_from_db()
        self.assertEqual(self.articulo.estado_articulo, 'ACEPTADO')
