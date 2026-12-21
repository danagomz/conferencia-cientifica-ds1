
from django.db import models


class Conferencia(models.Model):

    ESTADOS = [
        ('BORRADOR', 'Borrador'),
        ('ACTIVA', 'Activa'),
        ('FINALIZADA', 'Finalizada'),
    ]

    id_conferencia = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=200)
    edicion = models.CharField(max_length=50)
    descripcion = models.TextField()
    fecha_inicio = models.DateField()
    fecha_fin = models.DateField()
    estado = models.CharField(
        max_length=20,
        choices=ESTADOS,
        default='BORRADOR'
    )
    zona_horaria = models.CharField(max_length=50)
    agenda_publicada = models.BooleanField(default=False)
    fecha_publicacion_agenda = models.DateTimeField(
        null=True,
        blank=True
    )
    formato_transferencia_path = models.CharField(
        max_length=500,
        null=True,
        blank=True
    )


    class Meta:
        db_table = 'conferencia'
        verbose_name = 'Conferencia'
        verbose_name_plural = 'Conferencias'
        constraints = [
            models.UniqueConstraint(
                fields=['nombre', 'edicion'],
                name='uq_nombre_edicion_conferencia'
            )
        ]

    def __str__(self):
        return f"{self.nombre} - {self.edicion}"


class LineaTematica(models.Model):
    """Línea temática disponible en una conferencia (HU-030, SDGC-276)."""

    id_linea = models.AutoField(primary_key=True)
    id_conferencia = models.ForeignKey(
        Conferencia,
        on_delete=models.CASCADE,
        db_column='id_conferencia',
        related_name='lineas_tematicas'
    )
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True)
    habilitada = models.BooleanField(default=True)

    class Meta:
        db_table = 'linea_tematica'
        verbose_name = 'Línea temática'
        verbose_name_plural = 'Líneas temáticas'
        constraints = [
            models.UniqueConstraint(
                fields=['id_conferencia', 'nombre'],
                name='uq_nombre_linea_por_conferencia'
            )
        ]

    def __str__(self):
        return self.nombre


class Plazo(models.Model):
    """Fechas de una etapa del proceso de una conferencia (HU-030, SDGC-274)."""

    POSTULACION = 'POSTULACION'
    EVALUACION = 'EVALUACION'
    VERSIONES_CORREGIDAS = 'VERSIONES_CORREGIDAS'
    AVALES = 'AVALES'
    PRESENTACION = 'PRESENTACION'
    DOCUMENTOS_FINALES = 'DOCUMENTOS_FINALES'

    # El orden de esta lista es el orden cronológico que deben respetar las etapas.
    TIPOS = [
        (POSTULACION, 'Postulación de artículos'),
        (EVALUACION, 'Evaluación'),
        (VERSIONES_CORREGIDAS, 'Entrega de versiones corregidas'),
        (AVALES, 'Registro de avales para presentación'),
        (PRESENTACION, 'Presentación'),
        (DOCUMENTOS_FINALES, 'Entrega de documentos finales para publicación'),
    ]

    id_plazo = models.AutoField(primary_key=True)
    id_conferencia = models.ForeignKey(
        Conferencia,
        on_delete=models.CASCADE,
        db_column='id_conferencia',
        related_name='plazos'
    )
    tipo_plazo = models.CharField(max_length=30, choices=TIPOS)
    fecha_inicio = models.DateTimeField()
    fecha_fin = models.DateTimeField()
    descripcion = models.TextField(blank=True)

    class Meta:
        db_table = 'plazo'
        verbose_name = 'Plazo'
        verbose_name_plural = 'Plazos'
        constraints = [
            models.UniqueConstraint(
                fields=['id_conferencia', 'tipo_plazo'],
                name='uq_un_plazo_por_etapa_y_conferencia'
            )
        ]

    @classmethod
    def orden_de(cls, tipo):
        return [t for t, _ in cls.TIPOS].index(tipo)

    def __str__(self):
        return f"{self.get_tipo_plazo_display()} ({self.id_conferencia})"


class ConfiguracionAgenda(models.Model):
    """Configuración general de horarios de una conferencia."""

    id_configuracion = models.AutoField(primary_key=True)

    id_conferencia = models.OneToOneField(
        Conferencia,
        on_delete=models.CASCADE,
        db_column='id_conferencia',
        related_name='configuracion_agenda'
    )

    hora_inicio_jornada = models.TimeField()
    hora_fin_jornada = models.TimeField()

    class Meta:
        db_table = 'configuracion_agenda'
        verbose_name = 'Configuración de agenda'
        verbose_name_plural = 'Configuraciones de agenda'

    def __str__(self):
        return f"Configuración de agenda - {self.id_conferencia}"


class DiaAgenda(models.Model):
    """Día de programación de una conferencia."""

    id_dia = models.AutoField(primary_key=True)

    id_conferencia = models.ForeignKey(
        Conferencia,
        on_delete=models.CASCADE,
        db_column='id_conferencia',
        related_name='dias_agenda'
    )

    fecha = models.DateField()
    orden = models.PositiveSmallIntegerField()

    class Meta:
        db_table = 'dia_agenda'
        verbose_name = 'Día de agenda'
        verbose_name_plural = 'Días de agenda'
        constraints = [
            models.UniqueConstraint(
                fields=['id_conferencia', 'fecha'],
                name='uq_fecha_dia_agenda'
            ),
            models.UniqueConstraint(
                fields=['id_conferencia', 'orden'],
                name='uq_orden_dia_agenda'
            ),
        ]
        ordering = ['orden']

    def __str__(self):
        return f"Día {self.orden} - {self.fecha}"


class SalaAgenda(models.Model):
    """Sala disponible para las presentaciones de una conferencia."""

    id_sala = models.AutoField(primary_key=True)

    id_conferencia = models.ForeignKey(
        Conferencia,
        on_delete=models.CASCADE,
        db_column='id_conferencia',
        related_name='salas_agenda'
    )

    nombre = models.CharField(max_length=100)
    capacidad = models.PositiveIntegerField()
    descripcion = models.TextField(blank=True)
    habilitada = models.BooleanField(default=True)

    class Meta:
        db_table = 'sala_agenda'
        verbose_name = 'Sala de agenda'
        verbose_name_plural = 'Salas de agenda'
        constraints = [
            models.UniqueConstraint(
                fields=['id_conferencia', 'nombre'],
                name='uq_nombre_sala_conferencia'
            )
        ]

    def __str__(self):
        return self.nombre


class TipoPresentacionAgenda(models.Model):
    """Tipo de presentación y duración configurable."""

    id_tipo_presentacion = models.AutoField(primary_key=True)

    id_conferencia = models.ForeignKey(
        Conferencia,
        on_delete=models.CASCADE,
        db_column='id_conferencia',
        related_name='tipos_presentacion_agenda'
    )

    nombre = models.CharField(max_length=100)
    duracion_minutos = models.PositiveSmallIntegerField()
    es_presentacion_larga = models.BooleanField(default=False)
    descripcion = models.TextField(blank=True)
    habilitado = models.BooleanField(default=True)

    class Meta:
        db_table = 'tipo_presentacion_agenda'
        verbose_name = 'Tipo de presentación'
        verbose_name_plural = 'Tipos de presentación'
        constraints = [
            models.UniqueConstraint(
                fields=['id_conferencia', 'nombre'],
                name='uq_tipo_presentacion_conferencia'
            )
        ]

    def __str__(self):
        return f"{self.nombre} ({self.duracion_minutos} min)"



class SesionAgenda(models.Model):
    """Franja de programación de una línea temática en una sala."""

    id_sesion = models.AutoField(primary_key=True)

    id_dia = models.ForeignKey(
        DiaAgenda,
        on_delete=models.CASCADE,
        db_column='id_dia',
        related_name='sesiones'
    )

    id_sala = models.ForeignKey(
        SalaAgenda,
        on_delete=models.PROTECT,
        db_column='id_sala',
        related_name='sesiones'
    )

    id_linea = models.ForeignKey(
        LineaTematica,
        on_delete=models.PROTECT,
        db_column='id_linea',
        related_name='sesiones_agenda'
    )

    id_tipo_presentacion = models.ForeignKey(
        TipoPresentacionAgenda,
        on_delete=models.PROTECT,
        db_column='id_tipo_presentacion',
        related_name='sesiones'
    )

    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()

    class Meta:
        db_table = 'sesion_agenda'
        verbose_name = 'Sesión de agenda'
        verbose_name_plural = 'Sesiones de agenda'
        ordering = ['id_dia', 'hora_inicio']

    def __str__(self):
        return f"Sesión {self.id_sesion} - {self.hora_inicio}"


class DescansoAgenda(models.Model):
    """Descanso programado dentro de un día de agenda."""

    id_descanso = models.AutoField(primary_key=True)

    id_dia = models.ForeignKey(
        DiaAgenda,
        on_delete=models.CASCADE,
        db_column='id_dia',
        related_name='descansos'
    )

    nombre = models.CharField(max_length=100)
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()
    descripcion = models.TextField(blank=True)

    class Meta:
        db_table = 'descanso_agenda'
        verbose_name = 'Descanso de agenda'
        verbose_name_plural = 'Descansos de agenda'
        ordering = ['hora_inicio']

    def __str__(self):
        return f"{self.nombre} - {self.hora_inicio}"

class PresentacionAgenda(models.Model):
    """Artículo asignado a una sesión de la agenda."""

    id_presentacion = models.AutoField(primary_key=True)

    id_sesion = models.ForeignKey(
        SesionAgenda,
        on_delete=models.CASCADE,
        db_column='id_sesion',
        related_name='presentaciones'
    )

    id_articulo = models.ForeignKey(
        'articulos.Articulo',
        on_delete=models.PROTECT,
        db_column='id_articulo',
        related_name='presentaciones_agenda'
    )

    orden = models.PositiveSmallIntegerField()
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()

    class Meta:
        db_table = 'presentacion_agenda'
        verbose_name = 'Presentación de agenda'
        verbose_name_plural = 'Presentaciones de agenda'
        constraints = [
            models.UniqueConstraint(
                fields=['id_articulo'],
                name='uq_articulo_en_agenda'
            ),
            models.UniqueConstraint(
                fields=['id_sesion', 'orden'],
                name='uq_orden_presentacion_sesion'
            ),
        ]
        ordering = ['id_sesion', 'orden']

    def __str__(self):
        return f"{self.id_articulo.titulo} - {self.hora_inicio}"
