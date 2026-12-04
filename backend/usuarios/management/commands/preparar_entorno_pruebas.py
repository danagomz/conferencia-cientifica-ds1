import os
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from articulos.models import EvaluadorLinea
from conferencias.models import Conferencia, LineaTematica, Plazo
from usuarios.models import PerfilUsuario
from usuarios.roles import ADMIN, AUTOR, COMITE, asignar_roles

LINEAS = [
    ('Sistemas Inteligentes', 'Aprendizaje automático, redes neuronales, búsqueda y sistemas basados en conocimiento.'),
    ('Tecnologías en Informática', 'Infraestructura, redes, bases de datos y tecnologías de la información.'),
    ('Educación en Informática', 'Enseñanza y aprendizaje de la computación y la informática.'),
    ('Sistemas de Software', 'Procesos, arquitectura, pruebas y calidad de los sistemas de software.'),
    ('Software en la práctica', 'Experiencias, casos y aplicaciones del desarrollo de software en la industria.'),
]

LINEAS_QA = [
    ('Redes y comunicaciones', 'Arquitectura de redes, protocolos y sistemas distribuidos.'),
    ('Interacción humano-computador', 'Diseño de interfaces, usabilidad y experiencia de usuario.'),
    ('Ciencia de datos', 'Análisis, visualización y minería de datos.'),
]

USUARIOS = [
    ('admin@pruebas.co', 'Admin', 'Pruebas', ADMIN),
    ('comite@pruebas.co', 'Comité', 'Pruebas', COMITE),
    ('comite2@pruebas.co', 'Comité 2', 'Pruebas', COMITE),
    ('autor@pruebas.co', 'Autor', 'Pruebas', AUTOR),
    ('multirol@pruebas.co', 'Multirol', 'Pruebas', (ADMIN, AUTOR)),
]


class Command(BaseCommand):
    help = (
        'Deja un entorno de pruebas listo: usuarios (administrador, comité y autor), '
        'una conferencia con líneas temáticas y un plazo de postulación vigente. '
        'Se puede ejecutar varias veces sin duplicar nada. '
        'Se niega a correr sobre una base PostgreSQL (la real) salvo que se use --forzar.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--forzar', action='store_true',
                            help='Permite ejecutarlo aunque la base de datos sea PostgreSQL.')

    @staticmethod
    def _lineas(conferencia, lineas):
        for nombre, descripcion in lineas:
            LineaTematica.objects.get_or_create(
                id_conferencia=conferencia, nombre=nombre, defaults={'descripcion': descripcion},
            )

    def handle(self, *args, **opciones):
        if settings.DATABASES['default']['ENGINE'].endswith('postgresql') and not opciones['forzar']:
            raise CommandError(
                'La base de datos es PostgreSQL (¿la real?). Este comando es solo para entornos '
                'de pruebas con SQLite. Usa --forzar si estás seguro.'
            )
        clave = os.environ.get('PRUEBAS_PASSWORD', 'Prueba#12345')
        for correo, nombre, apellido, rol in USUARIOS:
            usuario, creado = User.objects.get_or_create(
                username=correo,
                defaults={'email': correo, 'first_name': nombre, 'last_name': apellido},
            )
            if creado:
                usuario.set_password(clave)
                usuario.save()
            PerfilUsuario.objects.get_or_create(usuario=usuario, defaults={'institucion': 'Univalle'})
            asignar_roles(usuario, [rol] if isinstance(rol, str) else list(rol))

        ahora = timezone.now()
        hoy = date.today()

        # Conferencia básica: solo la etapa de postulación, abierta.
        conferencia, _ = Conferencia.objects.get_or_create(
            nombre='Congreso de Pruebas', edicion='2027',
            defaults={
                'descripcion': 'Conferencia para las pruebas del sistema.',
                'fecha_inicio': hoy + timedelta(days=90),
                'fecha_fin': hoy + timedelta(days=93),
                'estado': 'ACTIVA',
                'zona_horaria': 'America/Bogota',
            },
        )
        self._lineas(conferencia, LINEAS)
        # Los comités de pruebas tienen experiencia en dos líneas, para probar la selección por tema.
        # Ambos comparten líneas para que se puedan asignar juntos al mismo artículo.
        lineas_comite = LineaTematica.objects.filter(
            id_conferencia=conferencia, nombre__in=[LINEAS[0][0], LINEAS[3][0]]
        )
        for correo in ('comite@pruebas.co', 'comite2@pruebas.co'):
            comite = User.objects.get(username=correo)
            for linea in lineas_comite:
                EvaluadorLinea.objects.get_or_create(id_usuario=comite, id_linea=linea)
        Plazo.objects.get_or_create(
            id_conferencia=conferencia, tipo_plazo=Plazo.POSTULACION,
            defaults={'fecha_inicio': ahora - timedelta(days=5), 'fecha_fin': ahora + timedelta(days=60)},
        )

        # Conferencia QA: las 6 etapas con fechas, en orden cronológico
        qa, _ = Conferencia.objects.get_or_create(
            nombre='Conferencia de Pruebas QA', edicion='2027',
            defaults={
                'descripcion': 'Conferencia con todas las etapas configuradas para las pruebas QA.',
                'fecha_inicio': hoy + timedelta(days=100),
                'fecha_fin': hoy + timedelta(days=103),
                'estado': 'ACTIVA',
                'zona_horaria': 'America/Bogota',
            },
        )
        self._lineas(qa, LINEAS_QA)
        etapas = [  # (etapa, desde qué día, hasta qué día) contados desde hoy
            (Plazo.POSTULACION, -5, 30),
            (Plazo.EVALUACION, 31, 50),
            (Plazo.VERSIONES_CORREGIDAS, 51, 65),
            (Plazo.AVALES, 66, 75),
            (Plazo.PRESENTACION, 76, 85),
            (Plazo.DOCUMENTOS_FINALES, 86, 95),
        ]
        for etapa, desde, hasta in etapas:
            Plazo.objects.get_or_create(
                id_conferencia=qa, tipo_plazo=etapa,
                defaults={'fecha_inicio': ahora + timedelta(days=desde),
                          'fecha_fin': ahora + timedelta(days=hasta)},
            )
        self.stdout.write(self.style.SUCCESS(
            f'Entorno de pruebas listo: {len(USUARIOS)} usuarios y 2 conferencias '
            f'("{conferencia.nombre}" y "{qa.nombre}").'
        ))

