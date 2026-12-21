# Recordatorios a evaluadores (HU-033)

Este documento registra la política de envío de los recordatorios (SDGC-383) y cómo se conectan con el servicio de correo del backend (SDGC-288). La generación y el envío están en `backend/articulos/recordatorios.py` (SDGC-287), las reglas de quién recibe recordatorio en `backend/articulos/control_recordatorios.py` (SDGC-290) y la ejecución periódica en `.github/workflows/recordatorios-evaluadores.yml` (SDGC-279).

## 1. Política de envío (SDGC-383)

Decisión del Product Owner del 4 de diciembre de 2026.

| Regla | Valor | Variable de entorno |
|---|---|---|
| Anticipación: desde cuándo se recuerda | 2 días (48 horas) antes del cierre del plazo de evaluación | `RECORDATORIO_ANTICIPACION_DIAS=2` |
| Intervalo mínimo entre dos recordatorios a la misma asignación | 24 horas | `RECORDATORIO_INTERVALO_HORAS=24` |
| Máximo de recordatorios por asignación y fecha límite | 2 | `RECORDATORIO_MAXIMO_POR_EVALUACION=2` |
| Frecuencia de ejecución del proceso | Cada hora, en el minuto 0 (UTC) | `cron: '0 * * * *'` en el workflow |

Con estos valores, cada evaluación pendiente recibe **como máximo dos recordatorios**:

| Momento | Qué pasa |
|---|---|
| Más de 48 h antes del cierre | No se envía nada (`lejanos` en el resumen) |
| Al entrar en las últimas 48 h | Primer recordatorio |
| 24 h después del primero | Segundo recordatorio, el último aviso |
| Ejecuciones siguientes | No se envía nada (`repetidos` en el resumen) |
| Después del cierre | No se envía nada: el plazo venció |

Un evaluador asignado cuando faltan menos de 48 horas recibe un solo recordatorio, en la siguiente ejecución.

### Quién recibe recordatorio

- El evaluador asignado al artículo que todavía no registró su evaluación, haya aceptado o no la asignación.
- Solo si el plazo de evaluación de la conferencia está vigente, el artículo está habilitado y el evaluador está activo y tiene correo.
- Cada correo va a un solo evaluador y solo trae el título del artículo y la fecha límite, en la zona horaria de la conferencia. Nunca lleva autores ni datos de otros jurados.

### Cómo se evitan los duplicados

- Cada intento queda guardado en la tabla `recordatorio_evaluador` con su estado (`ENVIADO` o `FALLIDO`), la fecha de envío y la fecha límite.
- No se envía un recordatorio si ya hay uno `ENVIADO` a la misma asignación en las últimas 24 horas.
- No se envían más de 2 recordatorios `ENVIADO` para la misma asignación y la misma fecha límite. Así no llega un tercer correo justo en el momento del cierre, aunque la ejecución coincida con la hora exacta.
- Un envío `FALLIDO` no cuenta: se reintenta en la siguiente ejecución, una hora después.
- Si el comité amplía la fecha límite, el conteo empieza de nuevo con la fecha nueva.
- Ejecutar el proceso varias veces seguidas es seguro: las reglas anteriores impiden repetir correos.

### Por qué estos valores

- **48 horas** dan tiempo suficiente para que el evaluador entre al sistema y complete la evaluación, que incluye calificaciones por dimensión, comentarios y decisión.
- **El segundo aviso a las 24 horas** es el último recordatorio antes del cierre. Un aviso más cercano ya no le daría tiempo real de evaluar.
- **Máximo dos** evita que los correos se vuelvan molestos y que terminen en spam, y cuida la cuota diaria de envíos de Brevo.
- **Cada hora** es suficiente porque los plazos se manejan por días. Además, la ejecución es idempotente.

### Cómo cambiar la política

Se cambian las variables de entorno del backend en Render, sin tocar el código. Después hay que actualizar este documento.

## 2. Integración con el servicio de correo (SDGC-288)

Los recordatorios usan `send_mail` de Django, igual que el PIN de recuperación (SDGC-108) y la notificación de la decisión del comité (SDGC-379). El correo sale por el backend configurado en `EMAIL_BACKEND`:

| Entorno | `EMAIL_BACKEND` | Resultado |
|---|---|---|
| Local | `django.core.mail.backends.console.EmailBackend` (por defecto) | El correo se imprime en la consola |
| Render | `usuarios.correo_brevo.BrevoEmailBackend` | El correo se envía por la API HTTPS de Brevo |

El remitente es `DEFAULT_FROM_EMAIL`, el correo del sistema `sgestorc.conferencias@gmail.com`, que está verificado en Brevo.

El recorrido completo es: **GitHub Actions (cada hora)** → `POST /api/recordatorios/ejecutar/` con la clave `X-Recordatorios-Token` → `generar_y_enviar_recordatorios()` → `send_mail` → **API de Brevo** → correo del evaluador. Las pruebas de `backend/articulos/tests_correo_recordatorios.py` revisan ese recorrido con la llamada a Brevo simulada.

### Configuración necesaria

**Backend en Render** (Environment):

| Variable | Valor |
|---|---|
| `EMAIL_BACKEND` | `usuarios.correo_brevo.BrevoEmailBackend` (ya está configurada para el PIN) |
| `BREVO_API_KEY` | Clave de la API de Brevo (ya está configurada) |
| `DEFAULT_FROM_EMAIL` | `Sistema de Gestión de Conferencias <sgestorc.conferencias@gmail.com>` |
| `RECORDATORIOS_TOKEN` | Clave larga y aleatoria. Se genera con `python -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `RECORDATORIO_ANTICIPACION_DIAS`, `RECORDATORIO_INTERVALO_HORAS`, `RECORDATORIO_MAXIMO_POR_EVALUACION` | Opcionales. Sin ellas se usan 2, 24 y 2 |

Si `RECORDATORIOS_TOKEN` está vacía, el endpoint responde 404 y no se envía ningún recordatorio.

**Repositorio en GitHub** (Settings → Secrets and variables → Actions):

| Secret | Valor |
|---|---|
| `BACKEND_URL` | URL del backend sin barra final, por ejemplo `https://conferencia-cientifica-ds1-pruebas.onrender.com` |
| `RECORDATORIOS_TOKEN` | La misma clave configurada en Render |

### Importante: el workflow solo corre desde la rama por defecto

GitHub ejecuta los workflows programados (`schedule`) y muestra el botón **Run workflow** solo si el archivo del workflow está en la rama por defecto del repositorio, que es `main`. Mientras el trabajo esté solo en `develop`, la ejecución automática cada hora no va a correr.

Mientras tanto, para probar en el entorno de pruebas se puede llamar el endpoint a mano:

```bash
curl -X POST -H "X-Recordatorios-Token: <clave>" https://<backend>/api/recordatorios/ejecutar/
```

La respuesta es un resumen como este:

```json
{"revisadas": 3, "enviados": 1, "fallidos": 0, "lejanos": 2, "repetidos": 0}
```

- `revisadas`: evaluaciones pendientes con plazo vigente.
- `enviados` y `fallidos`: correos enviados en esta ejecución y correos que Brevo no aceptó.
- `lejanos`: evaluaciones cuyo cierre todavía está a más de 48 horas.
- `repetidos`: evaluaciones que ya recibieron su recordatorio hace menos de 24 horas o que ya recibieron los 2.

En local se puede usar `python manage.py enviar_recordatorios`, que imprime el mismo resumen.

### Verificación del envío

1. Crear en el entorno de pruebas una conferencia con el plazo de evaluación cerrando dentro de las próximas 48 horas y un artículo con un evaluador asignado que tenga un correo real.
2. Llamar el endpoint con `curl`. El resumen debe mostrar `"enviados": 1`.
3. Revisar que el correo llegó a la bandeja del evaluador. Si no llegó, revisar el registro en Brevo (Transactional → Logs).
4. Volver a llamar el endpoint. Ahora debe mostrar `"enviados": 0` y `"repetidos": 1`.
