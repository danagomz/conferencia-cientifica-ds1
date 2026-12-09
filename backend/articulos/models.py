
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class Articulo(models.Model):
    id_articulo = models.AutoField(primary_key=True)

    id_conferencia = models.ForeignKey(
        'conferencias.Conferencia',
        on_delete=models.PROTECT,
        db_column='id_conferencia',
        related_name='articulos'
    )

    id_linea = models.ForeignKey(
        'conferencias.LineaTematica',
        on_delete=models.PROTECT,
        db_column='id_linea',
        related_name='articulos'
    )

    id_usuario_registra = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        db_column='id_usuario_registra',
        related_name='articulos_registrados'
    )

    titulo = models.CharField(max_length=255)
    resumen = models.TextField()
    palabras_clave = models.TextField()
    fecha_postulacion = models.DateTimeField(default=timezone.now)
    estado_articulo = models.CharField(max_length=30)
    habilitado = models.BooleanField(default=True)

    fecha_deshabilitacion = models.DateTimeField(null=True, blank=True)

    id_usuario_deshabilita = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        db_column='id_usuario_deshabilita',
        related_name='articulos_deshabilitados',
        null=True,
        blank=True
    )

    archivo_cesion_path = models.CharField(
        max_length=500,
        null=True,
        blank=True
    )

    fecha_cesion = models.DateTimeField(null=True, blank=True)

    id_usuario_carga_cesion = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        db_column='id_usuario_carga_cesion',
        related_name='cesiones_cargadas',
        null=True,
        blank=True
    )

    class Meta:
        db_table = 'articulo'
        verbose_name = 'Artículo'
        verbose_name_plural = 'Artículos'

    def __str__(self):
        return self.titulo


class AutorArticulo(models.Model):
    id_autor_articulo = models.AutoField(primary_key=True)

    id_articulo = models.ForeignKey(
        Articulo,
        on_delete=models.CASCADE,
        db_column='id_articulo',
        related_name='autores'
    )

    id_usuario = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        db_column='id_usuario',
        related_name='autorias',
        null=True,
        blank=True
    )

    nombres = models.CharField(max_length=150)
    apellidos = models.CharField(max_length=150)
    email = models.EmailField(max_length=254)
    institucion = models.CharField(max_length=200)
    orden_autoria = models.PositiveIntegerField()
    es_responsable = models.BooleanField(default=False)

    class Meta:
        db_table = 'autor_articulo'
        verbose_name = 'Autor de artículo'
        verbose_name_plural = 'Autores de artículos'
        constraints = [
            models.UniqueConstraint(
                fields=['id_articulo'],
                condition=models.Q(es_responsable=True),
                name='uq_un_responsable_por_articulo'
            )
        ]

    def __str__(self):
        return f"{self.nombres} {self.apellidos}"


class VersionArticulo(models.Model):
    id_version = models.AutoField(primary_key=True)

    id_articulo = models.ForeignKey(
        Articulo,
        on_delete=models.CASCADE,
        db_column='id_articulo',
        related_name='versiones'
    )

    numero_version = models.PositiveIntegerField()
    tipo_version = models.CharField(max_length=50)
    archivo_pdf_path = models.CharField(max_length=500)
    nombre_archivo = models.CharField(max_length=255)
    tamano_bytes = models.PositiveBigIntegerField()
    fecha_carga = models.DateTimeField(default=timezone.now)

    id_usuario_carga = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        db_column='id_usuario_carga',
        related_name='versiones_cargadas'
    )

    observaciones = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'version_articulo'
        verbose_name = 'Versión de artículo'
        verbose_name_plural = 'Versiones de artículos'

    def __str__(self):
        return f"{self.id_articulo.titulo} - Versión {self.numero_version}"


class AsignacionEvaluador(models.Model):
    """Asociación entre un artículo y un evaluador del comité científico (HU-015, SDGC-201)."""

    ESTADO_ASIGNADA = 'ASIGNADA'
    ESTADO_ACEPTADA = 'ACEPTADA'  # SDGC-222: el evaluador aceptó evaluar el artículo

    id_asignacion = models.AutoField(primary_key=True)

    id_articulo = models.ForeignKey(
        Articulo,
        on_delete=models.CASCADE,
        db_column='id_articulo',
        related_name='asignaciones_evaluador'
    )

    id_evaluador = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        db_column='id_evaluador',
        related_name='asignaciones_como_evaluador'
    )

    id_usuario_asigna = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        db_column='id_usuario_asigna',
        related_name='asignaciones_realizadas'
    )

    fecha_asignacion = models.DateTimeField(default=timezone.now)
    estado_asignacion = models.CharField(max_length=30, default=ESTADO_ASIGNADA)

    class Meta:
        db_table = 'asignacion_evaluador'
        verbose_name = 'Asignación de evaluador'
        verbose_name_plural = 'Asignaciones de evaluadores'
        constraints = [
            models.UniqueConstraint(
                fields=['id_articulo', 'id_evaluador'],
                name='uq_evaluador_por_articulo'
            )
        ]

    def __str__(self):
        return f"{self.id_articulo.titulo} - {self.id_evaluador.email}"


class EvaluadorLinea(models.Model):
    """Línea temática en la que un miembro del comité tiene experiencia (HU-015, SDGC-195).

    Permite relacionar la línea temática de un artículo con las áreas de conocimiento de los
    evaluadores (CA-105A). Corresponde a la entidad EVALUADOR_LINEA del modelo de datos.
    """

    id_evaluador_linea = models.AutoField(primary_key=True)

    id_usuario = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        db_column='id_usuario',
        related_name='lineas_experiencia'
    )

    id_linea = models.ForeignKey(
        'conferencias.LineaTematica',
        on_delete=models.CASCADE,
        db_column='id_linea',
        related_name='evaluadores_con_experiencia'
    )

    class Meta:
        db_table = 'evaluador_linea'
        verbose_name = 'Línea de experiencia del evaluador'
        verbose_name_plural = 'Líneas de experiencia de los evaluadores'
        constraints = [
            models.UniqueConstraint(
                fields=['id_usuario', 'id_linea'],
                name='uq_linea_por_evaluador'
            )
        ]

    def __str__(self):
        return f'{self.id_usuario.email} - {self.id_linea.nombre}'

class Evaluacion(models.Model):
    id_evaluacion = models.AutoField(primary_key=True)

    id_asignacion = models.ForeignKey(
        AsignacionEvaluador,
        on_delete=models.PROTECT,
        db_column='id_asignacion',
        related_name='evaluaciones'
    )

    id_version = models.ForeignKey(
        VersionArticulo,
        on_delete=models.PROTECT,
        db_column='id_version',
        related_name='evaluaciones'
    )

    comentarios = models.TextField()
    calificaciones_por_dimension = models.JSONField(default=list, blank=True)
    decision = models.CharField(max_length=50)
    fecha_evaluacion = models.DateTimeField(default=timezone.now)
    estado_evaluacion = models.CharField(max_length=50)
    tipo_evaluacion = models.CharField(max_length=50)

    class Meta:
        db_table = 'evaluacion'
        verbose_name = 'Evaluación'
        verbose_name_plural = 'Evaluaciones'

    def __str__(self):
        return f'Evaluación {self.id_evaluacion}'


class Aval(models.Model):
    """Aval emitido sobre una versión de un artículo."""

    TIPO_PRESENTACION = 'PRESENTACION'
    TIPO_PUBLICACION = 'PUBLICACION'

    TIPOS_AVAL = (
        (TIPO_PRESENTACION, 'Presentación'),
        (TIPO_PUBLICACION, 'Publicación'),
    )

    DECISION_FAVORABLE = 'FAVORABLE'
    DECISION_NO_FAVORABLE = 'NO_FAVORABLE'

    DECISIONES_AVAL = (
        (DECISION_FAVORABLE, 'Favorable'),
        (DECISION_NO_FAVORABLE, 'No favorable'),
    )

    id_aval = models.AutoField(primary_key=True)

    id_version = models.ForeignKey(
        VersionArticulo,
        on_delete=models.PROTECT,
        db_column='id_version',
        related_name='avales'
    )

    id_usuario_emite = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        db_column='id_usuario_emite',
        related_name='avales_emitidos'
    )

    id_asignacion = models.ForeignKey(
        AsignacionEvaluador,
        on_delete=models.PROTECT,
        db_column='id_asignacion',
        related_name='avales',
        null=True,
        blank=True
    )

    tipo_aval = models.CharField(
        max_length=30,
        choices=TIPOS_AVAL
    )

    decision_aval = models.CharField(
        max_length=30,
        choices=DECISIONES_AVAL
    )

    comentarios = models.TextField()
    fecha_aval = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'aval'
        verbose_name = 'Aval'
        verbose_name_plural = 'Avales'

    def __str__(self):
        return f'Aval {self.id_aval} - {self.decision_aval}'



class DecisionComite(models.Model):
    """Decisión final del comité sobre un artículo y sus fundamentos (HU-017, SDGC-221)."""

    DECISION_ACEPTADO = 'ACEPTADO'
    DECISION_RECHAZADO = 'RECHAZADO'

    id_decision = models.AutoField(primary_key=True)

    id_articulo = models.OneToOneField(
        Articulo,
        on_delete=models.CASCADE,
        db_column='id_articulo',
        related_name='decision_comite'
    )

    id_usuario_decide = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        db_column='id_usuario_decide',
        related_name='decisiones_comite'
    )

    decision = models.CharField(max_length=30)
    fundamentos = models.TextField()
    total_aceptaciones = models.PositiveSmallIntegerField()
    total_rechazos = models.PositiveSmallIntegerField()
    fecha_decision = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'decision_comite'
        verbose_name = 'Decisión del comité'
        verbose_name_plural = 'Decisiones del comité'

    def __str__(self):
        return f'{self.id_articulo.titulo}: {self.decision}'


class NotificacionDecision(models.Model):
    """Correo enviado a un autor con la decisión del comité y su consulta (HU-017, SDGC-379)."""

    ESTADO_ENVIADA = 'ENVIADA'
    ESTADO_FALLIDA = 'FALLIDA'

    id_notificacion = models.AutoField(primary_key=True)

    id_decision = models.ForeignKey(
        DecisionComite,
        on_delete=models.CASCADE,
        db_column='id_decision',
        related_name='notificaciones'
    )

    id_autor = models.ForeignKey(
        AutorArticulo,
        on_delete=models.SET_NULL,
        db_column='id_autor_articulo',
        related_name='notificaciones_decision',
        null=True,
        blank=True
    )

    destinatario = models.EmailField(max_length=254)
    asunto = models.CharField(max_length=255)
    estado_envio = models.CharField(max_length=30)
    fecha_envio = models.DateTimeField(default=timezone.now)
    fecha_consulta = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'notificacion_decision'
        verbose_name = 'Notificación de decisión'
        verbose_name_plural = 'Notificaciones de decisión'

    def __str__(self):
        return f'{self.destinatario} - {self.estado_envio}'


class RecordatorioEvaluador(models.Model):
    """Recordatorio por correo enviado a un evaluador con una evaluación pendiente (HU-033, SDGC-287)."""

    ESTADO_ENVIADO = 'ENVIADO'
    ESTADO_FALLIDO = 'FALLIDO'

    id_recordatorio = models.AutoField(primary_key=True)

    id_asignacion = models.ForeignKey(
        AsignacionEvaluador,
        on_delete=models.CASCADE,
        db_column='id_asignacion',
        related_name='recordatorios'
    )

    destinatario = models.EmailField(max_length=254)
    asunto = models.CharField(max_length=255)
    estado_envio = models.CharField(max_length=30)
    fecha_envio = models.DateTimeField(default=timezone.now)
    fecha_limite = models.DateTimeField()

    class Meta:
        db_table = 'recordatorio_evaluador'
        verbose_name = 'Recordatorio a evaluador'
        verbose_name_plural = 'Recordatorios a evaluadores'

    def __str__(self):
        return f'{self.destinatario} - {self.estado_envio}'

class EntregaFinalArticulo(models.Model):
    """Historial de entregas finales de un artículo (HU-020, SDGC-252)."""

    id_entrega = models.AutoField(primary_key=True)

    id_articulo = models.ForeignKey(
        Articulo,
        on_delete=models.CASCADE,
        db_column='id_articulo',
        related_name='entregas_finales'
    )

    numero_entrega = models.PositiveIntegerField()

    # PDF de la versión final del artículo.
    archivo_final_path = models.CharField(max_length=500)
    nombre_archivo_final = models.CharField(max_length=255)
    tamano_archivo_final = models.PositiveBigIntegerField()

    # Formato de transferencia de derechos firmado.
    archivo_cesion_path = models.CharField(max_length=500)
    nombre_archivo_cesion = models.CharField(max_length=255)
    tamano_archivo_cesion = models.PositiveBigIntegerField()

    fecha_entrega = models.DateTimeField(default=timezone.now)

    id_usuario_carga = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        db_column='id_usuario_carga',
        related_name='entregas_finales_cargadas'
    )

    class Meta:
        db_table = 'entrega_final_articulo'
        verbose_name = 'Entrega final de artículo'
        verbose_name_plural = 'Entregas finales de artículos'
        constraints = [
            models.UniqueConstraint(
                fields=['id_articulo', 'numero_entrega'],
                name='uq_entrega_final_articulo_numero'
            )
        ]
        ordering = ['numero_entrega']

    def __str__(self):
        return (
            f'{self.id_articulo.titulo} - '
            f'Entrega final {self.numero_entrega}'
        )
