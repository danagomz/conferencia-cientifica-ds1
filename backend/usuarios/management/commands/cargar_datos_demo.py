"""Carga datos de demostración para grabar el video y probar el sistema (Entrega 3).

    python manage.py cargar_datos_demo                 # carga todo (usuarios, conferencia y artículos)
    python manage.py cargar_datos_demo --con-agenda    # además deja configurada la agenda
    python manage.py cargar_datos_demo --con-pdfs      # sube un PDF de ejemplo a Supabase Storage
    python manage.py cargar_datos_demo --reiniciar     # borra la conferencia demo y la vuelve a crear
    python manage.py cargar_datos_demo --forzar        # necesario si la base es PostgreSQL (Supabase)

Se puede ejecutar varias veces sin duplicar nada: lo que ya existe se conserva.
Los datos se guardan en la base de datos, así que duran mientras la base no se borre
(en Supabase duran siempre; en SQLite de Render se pierden si el servicio reinicia, y basta con
volver a correr el comando).

La conferencia demo deja TODAS las etapas abiertas a la vez para que cada persona pueda grabar
su parte sin esperar fechas: postular, evaluar, entregar versión corregida, avalar, programar la
agenda y entregar documentos finales. (La pantalla de plazos valida el orden cronológico, así que
para mostrar «configurar plazos» usa «Conferencia de Pruebas QA» o una conferencia nueva.)
"""
import os
from datetime import date, timedelta
from types import SimpleNamespace

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from articulos.estado_aval import ESTADO_CON_AVAL_PRESENTACION
from articulos.estado_aval_publicacion import ESTADO_CON_AVAL_PUBLICACION
from articulos.models import (
    Articulo, AsignacionEvaluador, AutorArticulo, Aval, DecisionComite, EntregaFinalArticulo,
    EvaluadorLinea, Evaluacion, VersionArticulo,
)
from conferencias.configuracion_agenda import guardar_configuracion, validar_configuracion
from conferencias.models import Conferencia, LineaTematica, Plazo
from usuarios.models import PerfilUsuario
from usuarios.roles import ADMIN, AUTOR, COMITE, asignar_roles

NOMBRE_CONFERENCIA = 'Congreso Demo de Informática'
EDICION = 'Demo 2027'

LINEAS = [
    ('Sistemas Inteligentes', 'Aprendizaje automático, redes neuronales, búsqueda y sistemas basados en conocimiento.'),
    ('Tecnologías en Informática', 'Infraestructura, redes, bases de datos y tecnologías de la información.'),
    ('Educación en Informática', 'Enseñanza y aprendizaje de la computación y la informática.'),
    ('Sistemas de Software', 'Procesos, arquitectura, pruebas y calidad de los sistemas de software.'),
    ('Software en la práctica', 'Experiencias, casos y aplicaciones del desarrollo de software en la industria.'),
]

# (correo, nombre, apellido, institución, roles)
USUARIOS = [
    ('admin@pruebas.co', 'Ana', 'Gómez', 'Universidad del Valle', (ADMIN,)),
    ('comite@pruebas.co', 'María', 'López', 'Universidad del Cauca', (COMITE,)),
    ('comite2@pruebas.co', 'Jorge', 'Ramírez', 'Universidad del Valle', (COMITE,)),
    ('comite3@pruebas.co', 'Sofía', 'Herrera', 'Universidad Javeriana', (COMITE,)),
    ('comite4@pruebas.co', 'Andrés', 'Mejía', 'Universidad Nacional', (COMITE,)),
    ('autor@pruebas.co', 'Carlos', 'Pérez', 'Universidad Nacional', (AUTOR,)),
    ('autor2@pruebas.co', 'Daniela', 'Ruiz', 'Universidad de los Andes', (AUTOR,)),
    ('autor3@pruebas.co', 'Felipe', 'Castro', 'Universidad del Norte', (AUTOR,)),
    ('destino@pruebas.co', 'Laura', 'Torres', 'Universidad Javeriana', (AUTOR,)),
    ('multirol@pruebas.co', 'Multirol', 'Pruebas', 'Universidad del Valle', (ADMIN, AUTOR)),
]

COMITE_CORREOS = ['comite@pruebas.co', 'comite2@pruebas.co', 'comite3@pruebas.co', 'comite4@pruebas.co']
AUTORES_CORREOS = ['autor@pruebas.co', 'autor2@pruebas.co', 'autor3@pruebas.co', 'destino@pruebas.co']

DIMENSIONES = ['Originalidad', 'Calidad técnica', 'Claridad', 'Pertinencia']

# Estados de los artículos de demostración (qué pasa en cada etapa):
#   REG  = registrado, sin evaluadores
#   REV  = en revisión (asignados, con 0, 1 o 2 evaluaciones)
#   ACE  = aceptado por el comité, sin versión corregida
#   COR  = aceptado con versión corregida entregada y 0 o 1 avales
#   AVAL = con aval para presentación (listo para la agenda)
#   ENT  = con aval para presentación y entrega final hecha (falta la revisión final)
#   PUB  = con aval para publicación
#   REC  = rechazado
# (título, línea, estado, autor, extra)
ARTICULOS = [
    # Registrados, sin evaluadores: sirven para asignar evaluadores en vivo.
    ('Detección de fraude en transacciones con aprendizaje federado', 0, 'REG', 0, {}),
    ('Arquitectura de microservicios para historias clínicas electrónicas', 3, 'REG', 1, {}),
    ('Gamificación en la enseñanza de estructuras de datos', 2, 'REG', 2, {}),
    # En revisión.
    ('Redes neuronales para predicción de demanda eléctrica', 0, 'REV', 0, {'asignados': 3, 'aceptados': 1, 'evaluaciones': 0}),
    ('Pruebas automatizadas de interfaces web con visión por computador', 3, 'REV', 1, {'asignados': 3, 'aceptados': 3, 'evaluaciones': 1}),
    ('Optimización de consultas en bases de datos distribuidas', 1, 'REV', 3, {'asignados': 3, 'aceptados': 3, 'evaluaciones': 2}),
    # Aceptados sin versión corregida (el autor la entrega en vivo).
    ('Evaluación del aprendizaje con analítica de datos educativos', 2, 'ACE', 0, {'decisiones': ('ACEPTAR', 'ACEPTAR', 'ACEPTAR')}),
    ('Despliegue continuo en pequeñas empresas de software', 4, 'ACE', 2, {'decisiones': ('ACEPTAR', 'ACEPTAR', 'RECHAZAR')}),
    # Aceptados con versión corregida y avales pendientes (el evaluador avala en vivo).
    ('Seguridad en redes de sensores para agricultura de precisión', 1, 'COR', 1, {'avales': 0}),
    ('Modelos de lenguaje para clasificar requisitos de software', 0, 'COR', 3, {'avales': 1}),
    # Con aval para presentación: alimentan la agenda (varias líneas).
    ('Aprendizaje por refuerzo aplicado a la planificación de rutas', 0, 'AVAL', 0, {}),
    ('Chatbots educativos para cursos de programación', 2, 'AVAL', 1, {}),
    ('Calidad del código en proyectos de software libre', 3, 'AVAL', 2, {}),
    ('Redes definidas por software en campus universitarios', 1, 'AVAL', 3, {}),
    ('Casos de refactorización en sistemas bancarios heredados', 4, 'AVAL', 0, {}),
    ('Clasificación de imágenes médicas con redes convolucionales', 0, 'AVAL', 1, {}),
    ('Evaluación de la usabilidad de plataformas de aprendizaje virtual', 2, 'AVAL', 2, {}),
    ('Pruebas de rendimiento en arquitecturas orientadas a eventos', 3, 'AVAL', 3, {}),
    ('Migración de aplicaciones a la nube: lecciones aprendidas', 4, 'AVAL', 0, {}),
    ('Almacenes de datos para análisis de salud pública', 1, 'AVAL', 1, {}),
    # Con entrega final hecha: el comité hace la revisión final en vivo.
    ('Detección temprana de vulnerabilidades con análisis estático', 3, 'ENT', 2, {}),
    ('Ontologías para la recomendación de contenidos académicos', 0, 'ENT', 3, {}),
    # Con aval para publicación.
    ('Metodologías ágiles en equipos distribuidos de desarrollo', 4, 'PUB', 0, {}),
    # Rechazados.
    ('Sistema de reconocimiento de voz sin conjunto de datos propio', 0, 'REC', 1, {'decisiones': ('RECHAZAR', 'RECHAZAR', 'ACEPTAR')}),
    ('Tablero de notas con tecnologías obsoletas', 4, 'REC', 2, {'decisiones': ('RECHAZAR', 'RECHAZAR', 'RECHAZAR')}),
]

# PDF mínimo válido, para que la descarga funcione cuando se usa --con-pdfs.
PDF_EJEMPLO = (
    b'%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n'
    b'2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n'
    b'3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 144]/Contents 4 0 R'
    b'/Resources<</Font<</F1 5 0 R>>>>>>endobj\n'
    b'4 0 obj<</Length 58>>stream\nBT /F1 14 Tf 20 70 Td (Articulo de demostracion) Tj ET\nendstream\nendobj\n'
    b'5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n'
    b'trailer<</Root 1 0 R/Size 6>>\n%%EOF\n'
)


class Command(BaseCommand):
    help = (
        'Carga datos de demostración: usuarios por rol, una conferencia con todas las etapas abiertas '
        'y artículos en todos los estados (registrados, en revisión, aceptados, con avales, con '
        'entrega final, rechazados). Se puede ejecutar varias veces sin duplicar nada.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--forzar', action='store_true',
                            help='Permite ejecutarlo aunque la base de datos sea PostgreSQL (Supabase).')
        parser.add_argument('--reiniciar', action='store_true',
                            help='Borra la conferencia demo (y sus artículos) y la vuelve a crear.')
        parser.add_argument('--con-agenda', action='store_true',
                            help='Deja configurada la agenda (días, salas y descansos).')
        parser.add_argument('--con-pdfs', action='store_true',
                            help='Sube un PDF de ejemplo a Supabase Storage para que se puedan descargar.')
        parser.add_argument('--clave', default=None,
                            help='Contraseña de las cuentas demo (por defecto la variable '
                                 'PRUEBAS_PASSWORD o Prueba#2026).')

    # ------------------------------------------------------------------ utilidades
    def _usuarios(self, clave):
        usuarios = {}
        for correo, nombre, apellido, institucion, roles in USUARIOS:
            usuario, _ = User.objects.get_or_create(
                username=correo, defaults={'email': correo, 'first_name': nombre, 'last_name': apellido},
            )
            usuario.email = correo
            usuario.first_name = nombre
            usuario.last_name = apellido
            usuario.is_active = True
            usuario.set_password(clave)
            usuario.save()
            PerfilUsuario.objects.update_or_create(usuario=usuario, defaults={'institucion': institucion})
            asignar_roles(usuario, list(roles))
            usuarios[correo] = usuario
        return usuarios

    def _conferencia(self, hoy, ahora):
        conferencia, _ = Conferencia.objects.get_or_create(
            nombre=NOMBRE_CONFERENCIA, edicion=EDICION,
            defaults={
                'descripcion': 'Conferencia de demostración con datos en todas las etapas del proceso.',
                'fecha_inicio': hoy + timedelta(days=30),
                'fecha_fin': hoy + timedelta(days=32),
                'estado': 'ACTIVA',
                'zona_horaria': 'America/Bogota',
            },
        )
        lineas = []
        for nombre, descripcion in LINEAS:
            linea, _ = LineaTematica.objects.get_or_create(
                id_conferencia=conferencia, nombre=nombre, defaults={'descripcion': descripcion},
            )
            lineas.append(linea)
        # Todas las etapas abiertas a la vez, para poder grabar cualquier parte en cualquier momento.
        etapas = [
            (Plazo.POSTULACION, 20), (Plazo.EVALUACION, 30), (Plazo.VERSIONES_CORREGIDAS, 40),
            (Plazo.AVALES, 50), (Plazo.PRESENTACION, 60), (Plazo.DOCUMENTOS_FINALES, 70),
        ]
        for tipo, dias_fin in etapas:
            Plazo.objects.update_or_create(
                id_conferencia=conferencia, tipo_plazo=tipo,
                defaults={'fecha_inicio': ahora - timedelta(days=40),
                          'fecha_fin': ahora + timedelta(days=dias_fin)},
            )
        return conferencia, lineas

    @staticmethod
    def _experiencia(usuarios, lineas):
        # Cada miembro del comité domina cuatro de las cinco líneas (así hay varios por línea).
        for i, correo in enumerate(COMITE_CORREOS):
            for j, linea in enumerate(lineas):
                if j != i % len(lineas):
                    EvaluadorLinea.objects.get_or_create(id_usuario=usuarios[correo], id_linea=linea)

    @staticmethod
    def _borrar_conferencia_demo():
        conferencia = Conferencia.objects.filter(nombre=NOMBRE_CONFERENCIA, edicion=EDICION).first()
        if conferencia is None:
            return
        articulos = Articulo.objects.filter(id_conferencia=conferencia)
        Aval.objects.filter(id_version__id_articulo__in=articulos).delete()
        Evaluacion.objects.filter(id_version__id_articulo__in=articulos).delete()
        AsignacionEvaluador.objects.filter(id_articulo__in=articulos).delete()
        articulos.delete()  # versiones, autores, decisiones y entregas caen en cascada
        conferencia.delete()

    # ------------------------------------------------------------------ artículos
    def _articulo(self, conferencia, lineas, usuarios, ahora, indice, datos, ruta_pdf):
        titulo, i_linea, estado, i_autor, extra = datos
        existente = Articulo.objects.filter(id_conferencia=conferencia, titulo=titulo).first()
        if existente:
            return existente, False

        registra = usuarios[AUTORES_CORREOS[i_autor % len(AUTORES_CORREOS)]]
        # Fechas repartidas en las últimas semanas, para que los gráficos tengan evolución.
        fecha = ahora - timedelta(days=28 - indice, hours=indice % 5)
        estado_inicial = {
            'REG': 'REGISTRADO', 'REV': 'EN_REVISION', 'ACE': 'ACEPTADO', 'COR': 'ACEPTADO',
            'AVAL': ESTADO_CON_AVAL_PRESENTACION, 'ENT': ESTADO_CON_AVAL_PRESENTACION,
            'PUB': ESTADO_CON_AVAL_PRESENTACION, 'REC': 'RECHAZADO',
        }[estado]
        articulo = Articulo.objects.create(
            id_conferencia=conferencia, id_linea=lineas[i_linea], id_usuario_registra=registra,
            titulo=titulo,
            resumen=f'Resumen de «{titulo}». Artículo de demostración con datos de ejemplo.',
            palabras_clave='demostración, informática, ' + lineas[i_linea].nombre.lower(),
            fecha_postulacion=fecha, estado_articulo=estado_inicial, habilitado=True,
        )
        AutorArticulo.objects.create(
            id_articulo=articulo, id_usuario=registra, nombres=registra.first_name,
            apellidos=registra.last_name, email=registra.email,
            institucion=registra.perfil.institucion if hasattr(registra, 'perfil') else 'Univalle',
            orden_autoria=1, es_responsable=True,
        )
        if indice % 3 == 0:
            AutorArticulo.objects.create(
                id_articulo=articulo, id_usuario=None, nombres='Camila', apellidos='Vargas',
                email=f'camila.vargas{indice}@ejemplo.co', institucion='Universidad del Quindío',
                orden_autoria=2, es_responsable=False,
            )

        if estado == 'REG':
            return articulo, True

        original = self._version(articulo, 1, 'ORIGINAL', registra, fecha, ruta_pdf)
        admin = usuarios['admin@pruebas.co']
        evaluadores = [usuarios[c] for c in COMITE_CORREOS]
        # Los evaluadores de cada artículo van rotando.
        rotados = evaluadores[indice % 4:] + evaluadores[:indice % 4]
        elegidos = rotados[:3]

        if estado == 'REV':
            for n, evaluador in enumerate(elegidos[:extra['asignados']]):
                aceptada = n < extra['aceptados']
                asignacion = AsignacionEvaluador.objects.create(
                    id_articulo=articulo, id_evaluador=evaluador, id_usuario_asigna=admin,
                    fecha_asignacion=fecha + timedelta(days=1),
                    estado_asignacion=(AsignacionEvaluador.ESTADO_ACEPTADA if aceptada
                                       else AsignacionEvaluador.ESTADO_ASIGNADA),
                )
                if n < extra['evaluaciones']:
                    self._evaluacion(asignacion, original, 'ACEPTAR', fecha + timedelta(days=3))
            return articulo, True

        # A partir de aquí el comité ya evaluó (3 evaluaciones sobre la versión original).
        decisiones = extra.get('decisiones', ('ACEPTAR', 'ACEPTAR', 'ACEPTAR'))
        asignaciones = []
        for evaluador, decision in zip(elegidos, decisiones):
            asignacion = AsignacionEvaluador.objects.create(
                id_articulo=articulo, id_evaluador=evaluador, id_usuario_asigna=admin,
                fecha_asignacion=fecha + timedelta(days=1),
                estado_asignacion=AsignacionEvaluador.ESTADO_ACEPTADA,
            )
            self._evaluacion(asignacion, original, decision, fecha + timedelta(days=3))
            asignaciones.append(asignacion)
        mayoria = 'ACEPTADO' if decisiones.count('ACEPTAR') >= 2 else 'RECHAZADO'
        DecisionComite.objects.create(
            id_articulo=articulo, id_usuario_decide=usuarios['comite@pruebas.co'], decision=mayoria,
            fundamentos=('El comité acepta el artículo por su aporte y la calidad de su desarrollo.'
                         if mayoria == 'ACEPTADO' else
                         'El comité rechaza el artículo: la contribución no alcanza el nivel requerido.'),
            total_aceptaciones=decisiones.count('ACEPTAR'), total_rechazos=decisiones.count('RECHAZAR'),
            fecha_decision=fecha + timedelta(days=5),
        )
        if estado in ('ACE', 'REC'):
            return articulo, True

        corregida = self._version(articulo, 2, 'CORREGIDA', registra, fecha + timedelta(days=8), ruta_pdf,
                                  'Versión corregida según las observaciones del comité.')
        if estado == 'COR':
            self._avales(corregida, asignaciones[:extra['avales']], fecha + timedelta(days=10))
            return articulo, True

        # AVAL, ENT y PUB: dos avales favorables; la señal del modelo pasa el artículo a
        # «con aval para presentación».
        self._avales(corregida, asignaciones[:2], fecha + timedelta(days=10))
        articulo.refresh_from_db()
        if articulo.estado_articulo != ESTADO_CON_AVAL_PRESENTACION:
            articulo.estado_articulo = ESTADO_CON_AVAL_PRESENTACION
            articulo.save(update_fields=['estado_articulo'])

        if estado in ('ENT', 'PUB'):
            EntregaFinalArticulo.objects.create(
                id_articulo=articulo, numero_entrega=1,
                archivo_final_path=ruta_pdf, nombre_archivo_final='articulo-final-demo.pdf',
                tamano_archivo_final=len(PDF_EJEMPLO),
                archivo_cesion_path=ruta_pdf, nombre_archivo_cesion='cesion-derechos-demo.pdf',
                tamano_archivo_cesion=len(PDF_EJEMPLO),
                fecha_entrega=fecha + timedelta(days=15), id_usuario_carga=registra,
            )
        if estado == 'PUB':
            Aval.objects.create(
                id_version=corregida, id_usuario_emite=usuarios['comite4@pruebas.co'],
                tipo_aval=Aval.TIPO_PUBLICACION, decision_aval=Aval.DECISION_FAVORABLE,
                comentarios='Documentos finales completos. Se avala la publicación.',
                fecha_aval=fecha + timedelta(days=18),
            )
            Articulo.objects.filter(pk=articulo.pk).update(estado_articulo=ESTADO_CON_AVAL_PUBLICACION)
        return articulo, True

    @staticmethod
    def _version(articulo, numero, tipo, usuario, fecha, ruta_pdf, observaciones=None):
        return VersionArticulo.objects.create(
            id_articulo=articulo, numero_version=numero, tipo_version=tipo,
            archivo_pdf_path=ruta_pdf, nombre_archivo=f'articulo-{articulo.pk}-v{numero}.pdf',
            tamano_bytes=len(PDF_EJEMPLO), fecha_carga=fecha, id_usuario_carga=usuario,
            observaciones=observaciones,
        )

    @staticmethod
    def _evaluacion(asignacion, version, decision, fecha):
        nota = 4 if decision == 'ACEPTAR' else 2
        return Evaluacion.objects.create(
            id_asignacion=asignacion, id_version=version,
            comentarios=('Buen trabajo, con una contribución clara.' if decision == 'ACEPTAR'
                         else 'La contribución es limitada y falta rigor en la evaluación.'),
            calificaciones_por_dimension=[
                {'dimension': d, 'calificacion': nota, 'comentario': ''} for d in DIMENSIONES
            ],
            decision=decision, fecha_evaluacion=fecha,
            estado_evaluacion='REGISTRADA', tipo_evaluacion='INDIVIDUAL',
        )

    @staticmethod
    def _avales(version, asignaciones, fecha):
        for asignacion in asignaciones:
            Aval.objects.create(
                id_version=version, id_usuario_emite=asignacion.id_evaluador, id_asignacion=asignacion,
                tipo_aval=Aval.TIPO_PRESENTACION, decision_aval=Aval.DECISION_FAVORABLE,
                comentarios='Las correcciones atienden las observaciones.', fecha_aval=fecha,
            )

    # ------------------------------------------------------------------ extras
    def _subir_pdf(self):
        """Sube un PDF de ejemplo a Supabase Storage. Devuelve su ruta o None si no se pudo."""
        from articulos.storage import subir_pdf_articulo
        try:
            return subir_pdf_articulo('demo', 'ejemplo', PDF_EJEMPLO)
        except Exception as error:  # el comando sigue sin PDF real
            self.stdout.write(self.style.WARNING(
                f'No se pudo subir el PDF de ejemplo ({error}). Se usarán rutas sin archivo.'
            ))
            return None

    def _agenda(self, conferencia):
        fechas = [conferencia.fecha_inicio + timedelta(days=n) for n in range(3)]
        datos = validar_configuracion({
            'hora_inicio_jornada': '08:00', 'hora_fin_jornada': '17:00',
            'duracion_presentacion_minutos': 30,
            'dias': [f.isoformat() for f in fechas],
            'salas': [{'nombre': 'Auditorio principal', 'capacidad': 150},
                      {'nombre': 'Sala 2', 'capacidad': 80}],
            'descansos': [{'nombre': 'Café', 'hora_inicio': '10:00', 'duracion_minutos': 20},
                          {'nombre': 'Almuerzo', 'hora_inicio': '12:30', 'duracion_minutos': 60}],
            'reemplazar_propuesta': True,
        }, conferencia)
        with transaction.atomic():
            guardar_configuracion(conferencia, datos)

    # ------------------------------------------------------------------ principal
    def handle(self, *args, **opciones):
        if settings.DATABASES['default']['ENGINE'].endswith('postgresql') and not opciones['forzar']:
            raise CommandError(
                'La base de datos es PostgreSQL (¿Supabase?). Usa --forzar si quieres cargar los '
                'datos de demostración ahí. Las cuentas demo quedarán con una contraseña conocida: '
                'cámbiala o desactívalas después de grabar.'
            )
        clave = opciones['clave'] or os.environ.get('PRUEBAS_PASSWORD') or 'Prueba#2026'
        ahora = timezone.now()
        hoy = date.today()

        with transaction.atomic():
            if opciones['reiniciar']:
                self._borrar_conferencia_demo()
            usuarios = self._usuarios(clave)
            conferencia, lineas = self._conferencia(hoy, ahora)
            self._experiencia(usuarios, lineas)

        ruta_pdf = None
        if opciones['con_pdfs']:
            ruta_pdf = self._subir_pdf()
        if ruta_pdf is None:
            ruta_pdf = 'demo/ejemplo.pdf'

        creados = 0
        for indice, datos in enumerate(ARTICULOS):
            with transaction.atomic():
                _, nuevo = self._articulo(conferencia, lineas, usuarios, ahora, indice, datos, ruta_pdf)
            creados += 1 if nuevo else 0

        if opciones['con_agenda']:
            self._agenda(conferencia)

        total = Articulo.objects.filter(id_conferencia=conferencia).count()
        self.stdout.write(self.style.SUCCESS(
            f'Datos de demostración listos en «{conferencia.nombre}»: {total} artículos '
            f'({creados} nuevos) y {len(usuarios)} cuentas.'
        ))
        self.stdout.write(
            'Cuentas (contraseña: la indicada con --clave, PRUEBAS_PASSWORD o Prueba#2026): '
            + ', '.join(c for c, *_ in USUARIOS)
        )
        if not opciones['con_pdfs']:
            self.stdout.write(self.style.WARNING(
                'Sin --con-pdfs los artículos no tienen un PDF real: descargarlos dará error.'
            ))
