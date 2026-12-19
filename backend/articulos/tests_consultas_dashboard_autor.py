from django.test import TestCase

from conferencias.models import LineaTematica
from conferencias.tests_lineas import crear_conferencia, usuario_con_rol


from .models import (
    AsignacionEvaluador,
    AutorArticulo,
    Evaluacion,
    VersionArticulo,
)
from .consultas_dashboard_autor import (
    consultar_articulos_por_estado,
    consultar_avance_evaluaciones,
    consultar_indicadores_autor,
)
from .tests_consulta import crear_articulo


class ConsultarArticulosPorEstadoTests(TestCase):
    """Pruebas de SDGC-346: consulta de estados de artículos propios."""

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='IA'
        )

        self.autor1 = usuario_con_rol('autor1@x.co', 'AUTOR')
        self.autor2 = usuario_con_rol('autor2@x.co', 'AUTOR')

        crear_articulo(
            self.conf, self.linea, self.autor1,
            titulo='Artículo aceptado', estado='ACEPTADO'
        )
        crear_articulo(
            self.conf, self.linea, self.autor1,
            titulo='Artículo registrado', estado='REGISTRADO'
        )
        crear_articulo(
            self.conf, self.linea, self.autor1,
            titulo='Artículo en revisión', estado='EN_REVISION'
        )

        crear_articulo(
            self.conf, self.linea, self.autor2,
            titulo='Artículo de otro autor', estado='ACEPTADO'
        )

    def test_consulta_cuenta_articulos_por_estado(self):
        resultado = list(consultar_articulos_por_estado(self.autor1))

        self.assertEqual(
            resultado,
            [
                {'estado_articulo': 'ACEPTADO', 'total': 1},
                {'estado_articulo': 'EN_REVISION', 'total': 1},
                {'estado_articulo': 'REGISTRADO', 'total': 1},
            ]
        )

    def test_no_incluye_articulos_de_otros_autores(self):
        resultado = list(consultar_articulos_por_estado(self.autor1))

        total = sum(item['total'] for item in resultado)

        self.assertEqual(total, 3)

    def test_no_duplica_articulo_del_registrante_que_tambien_es_autor(self):
        resultado = list(consultar_articulos_por_estado(self.autor1))

        total = sum(item['total'] for item in resultado)

        self.assertEqual(total, 3)

    def test_autor_sin_articulos_recibe_lista_vacia(self):
        autor_sin_articulos = usuario_con_rol('autor3@x.co', 'AUTOR')

        resultado = list(
            consultar_articulos_por_estado(autor_sin_articulos)
        )

        self.assertEqual(resultado, [])

    def test_coautor_consulta_el_estado_del_articulo(self):
        articulo = crear_articulo(
            self.conf, self.linea, self.autor2,
            titulo='Artículo compartido', estado='EN_REVISION'
        )

        AutorArticulo.objects.create(
            id_articulo=articulo,
            id_usuario=self.autor1,
            nombres='Ana',
            apellidos='Uno',
            email='autor1@x.co',
            institucion='UV',
            orden_autoria=2,
            es_responsable=False,
        )

        resultado = list(consultar_articulos_por_estado(self.autor1))

        estados = {
            item['estado_articulo']: item['total']
            for item in resultado
        }

        self.assertEqual(estados['EN_REVISION'], 2)

class ConsultarAvanceEvaluacionesTests(TestCase):
    """Pruebas de SDGC-348: avance de evaluaciones de artículos propios."""

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='IA'
        )

        self.autor = usuario_con_rol('autor348@x.co', 'AUTOR')
        self.otro_autor = usuario_con_rol('otro348@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin348@x.co', 'ADMIN')
        self.evaluador1 = usuario_con_rol('eva1348@x.co', 'COMITE')
        self.evaluador2 = usuario_con_rol('eva2348@x.co', 'COMITE')

        self.articulo = crear_articulo(
            self.conf, self.linea, self.autor,
            titulo='Artículo propio'
        )
        self.articulo_ajeno = crear_articulo(
            self.conf, self.linea, self.otro_autor,
            titulo='Artículo ajeno'
        )

        self.version1 = self.crear_version(
            self.articulo, self.autor, 1
        )
        self.version2 = self.crear_version(
            self.articulo, self.autor, 2
        )

    def crear_version(self, articulo, usuario, numero):
        return VersionArticulo.objects.create(
            id_articulo=articulo,
            numero_version=numero,
            tipo_version='ORIGINAL' if numero == 1 else 'CORREGIDA',
            archivo_pdf_path=f'a/{articulo.pk}/v{numero}.pdf',
            nombre_archivo=f'v{numero}.pdf',
            tamano_bytes=1000,
            id_usuario_carga=usuario,
        )

    def crear_asignacion(self, evaluador, articulo=None, estado=None):
        datos = {
            'id_articulo': articulo or self.articulo,
            'id_evaluador': evaluador,
            'id_usuario_asigna': self.admin,
        }

        if estado:
            datos['estado_asignacion'] = estado

        return AsignacionEvaluador.objects.create(**datos)

    def crear_evaluacion(self, asignacion, version, decision):
        return Evaluacion.objects.create(
            id_asignacion=asignacion,
            id_version=version,
            comentarios='Evaluación de prueba',
            decision=decision,
            estado_evaluacion='REGISTRADA',
            tipo_evaluacion='INDIVIDUAL',
            calificaciones_por_dimension=[],
        )

    def test_consulta_asignaciones_y_evaluaciones_sin_identificar_jurados(self):
        aceptada = self.crear_asignacion(
            self.evaluador1,
            estado=AsignacionEvaluador.ESTADO_ACEPTADA,
        )
        self.crear_asignacion(
            self.evaluador2,
            estado=AsignacionEvaluador.ESTADO_ASIGNADA,
        )

        self.crear_evaluacion(
            aceptada, self.version1, 'ACEPTAR'
        )
        self.crear_evaluacion(
            aceptada, self.version2, 'RECHAZAR'
        )

        resultado = list(consultar_avance_evaluaciones(self.autor))

        self.assertEqual(len(resultado), 1)

        avance = resultado[0]

        self.assertEqual(avance['id_articulo'], self.articulo.pk)
        self.assertEqual(avance['total_asignaciones'], 2)
        self.assertEqual(avance['pendientes_aceptacion'], 1)
        self.assertEqual(avance['asignaciones_aceptadas'], 1)
        self.assertEqual(avance['total_evaluaciones'], 2)
        self.assertEqual(
            avance['decisiones'],
            {'aceptar': 1, 'rechazar': 1}
        )

        self.assertNotIn('id_evaluador', avance)
        self.assertNotIn('email_evaluador', avance)

    def test_no_incluye_articulos_de_otros_autores(self):
        self.crear_asignacion(
            self.evaluador1,
            articulo=self.articulo_ajeno,
        )

        resultado = list(consultar_avance_evaluaciones(self.autor))

        self.assertEqual(
            [item['id_articulo'] for item in resultado],
            [self.articulo.pk]
        )

    def test_autor_sin_articulos_recibe_lista_vacia(self):
        autor_sin_articulos = usuario_con_rol(
            'autor348vacio@x.co', 'AUTOR'
        )

        resultado = list(
            consultar_avance_evaluaciones(autor_sin_articulos)
        )

        self.assertEqual(resultado, [])

class ConsultarIndicadoresAutorTests(TestCase):
    """Pruebas de SDGC-350: indicadores generales del autor."""

    def setUp(self):
        self.conf = crear_conferencia()
        self.linea = LineaTematica.objects.create(
            id_conferencia=self.conf,
            nombre='IA'
        )

        self.autor = usuario_con_rol('autor350@x.co', 'AUTOR')
        self.otro_autor = usuario_con_rol('otro350@x.co', 'AUTOR')
        self.admin = usuario_con_rol('admin350@x.co', 'ADMIN')
        self.evaluador = usuario_con_rol('eva350@x.co', 'COMITE')

        self.articulo1 = crear_articulo(
            self.conf, self.linea, self.autor,
            titulo='Artículo aceptado', estado='ACEPTADO'
        )
        self.articulo2 = crear_articulo(
            self.conf, self.linea, self.autor,
            titulo='Artículo en revisión', estado='EN_REVISION'
        )
        self.articulo_ajeno = crear_articulo(
            self.conf, self.linea, self.otro_autor,
            titulo='Artículo ajeno', estado='REGISTRADO'
        )

    def test_calcula_indicadores_de_articulos_propios(self):
        resultado = consultar_indicadores_autor(self.autor)

        self.assertEqual(resultado['total_articulos'], 2)
        self.assertEqual(
            resultado['articulos_por_estado'],
            {'ACEPTADO': 1, 'EN_REVISION': 1}
        )

    def test_autor_sin_articulos_recibe_indicadores_en_cero(self):
        autor_vacio = usuario_con_rol('autor350vacio@x.co', 'AUTOR')

        resultado = consultar_indicadores_autor(autor_vacio)

        self.assertEqual(resultado['total_articulos'], 0)
        self.assertEqual(resultado['articulos_por_estado'], {})
        self.assertEqual(
            resultado['evaluaciones'],
            {
                'total_asignaciones': 0,
                'pendientes_aceptacion': 0,
                'asignaciones_aceptadas': 0,
                'total_evaluaciones': 0,
                'decisiones': {'aceptar': 0, 'rechazar': 0},
            }
        )

    def test_no_incluye_indicadores_de_otros_autores(self):
        resultado = consultar_indicadores_autor(self.autor)

        self.assertNotIn(
            'REGISTRADO',
            resultado['articulos_por_estado']
        )
        self.assertEqual(resultado['total_articulos'], 2)
