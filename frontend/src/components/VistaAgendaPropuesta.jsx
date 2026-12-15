// SDGC-312 (HU-022): vista de la agenda guardada para que el comité la revise.
// Muestra días, descansos, sesiones (sala, línea temática, tipo y horario),
// presentaciones con sus autores, artículos sin ubicar y problemas detectados.
// La programación se muestra en solo lectura; la publicación es explícita.

function formatearFecha(fecha) {
  const valor = new Date(`${fecha}T00:00:00`);
  if (Number.isNaN(valor.getTime())) return fecha;
  const texto = valor.toLocaleDateString("es-CO", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

function Presentacion({ presentacion }) {
  const { articulo } = presentacion;
  const autores = articulo.autores.map((autor) => autor.nombre).join(", ");

  return (
    <li className="rounded-lg border border-line bg-page p-3 text-sm">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="font-bold tabular-nums text-highlight">
          {presentacion.hora_inicio} – {presentacion.hora_fin}
        </span>
        <span className="font-semibold text-fg">{articulo.titulo}</span>
      </div>
      <p className="mt-1 text-xs text-muted">
        {autores || "Sin autores registrados"}
      </p>
    </li>
  );
}

function Sesion({ sesion }) {
  const nombreOriginal = sesion.tipo_presentacion.nombre.trim();
  const nombresCorregidos = {
    "Presentación demo?": "Presentación demo",
    "Presentaci?n demo": "Presentación demo",
  };
  const nombreTipoPresentacion =
    nombresCorregidos[nombreOriginal] ?? nombreOriginal;
  return (
    <article className="rounded-xl border border-line bg-soft/30 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h4 className="text-sm font-bold text-fg">{sesion.sala.nombre}</h4>
          <p className="mt-0.5 text-xs text-muted">
            Línea temática:{" "}
            <span className="font-semibold text-fg">
              {sesion.linea_tematica.nombre}
            </span>
          </p>
        </div>
        <div className="text-right text-xs text-muted">
          <p className="font-semibold tabular-nums text-fg">
            {sesion.hora_inicio} – {sesion.hora_fin}
          </p>
          <p>
            {nombreTipoPresentacion} ·{" "}
            {sesion.tipo_presentacion.duracion_minutos} min
          </p>
        </div>
      </div>

      {sesion.presentaciones.length === 0 ? (
        <p className="mt-3 text-xs text-muted">
          Esta sesión no tiene presentaciones asignadas.
        </p>
      ) : (
        <ul className="mt-3 space-y-2">
          {sesion.presentaciones.map((presentacion) => (
            <Presentacion
              key={presentacion.id_presentacion}
              presentacion={presentacion}
            />
          ))}
        </ul>
      )}
    </article>
  );
}

function Dia({ dia }) {
  return (
    <section
      aria-label={`Día ${dia.orden}`}
      className="rounded-2xl border border-line bg-page p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-display text-lg font-bold text-fg">
          Día {dia.orden} · {formatearFecha(dia.fecha)}
        </h3>
        <span className="text-xs text-muted">
          {dia.sesiones.length}{" "}
          {dia.sesiones.length === 1 ? "sesión" : "sesiones"}
        </span>
      </div>

      {dia.descansos.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2">
          {dia.descansos.map((descanso) => (
            <span
              key={descanso.id_descanso}
              className="inline-flex items-center gap-2 rounded-full border border-pending-line bg-pending px-3 py-1.5 text-xs text-pending-fg"
            >
              <span className="font-bold tabular-nums">
                {descanso.hora_inicio} – {descanso.hora_fin}
              </span>
              <span>{descanso.nombre}</span>
            </span>
          ))}
        </div>
      )}

      {dia.sesiones.length === 0 ? (
        <p className="mt-4 text-sm text-muted">
          Este día no tiene sesiones configuradas.
        </p>
      ) : (
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          {dia.sesiones.map((sesion) => (
            <Sesion key={sesion.id_sesion} sesion={sesion} />
          ))}
        </div>
      )}
    </section>
  );
}

export function VistaAgendaPropuesta({
  agenda,
  cargando,
  error,
  alPublicar,
  publicando,
  generando,
  errorPublicacion,
  mensajePublicacion,
}) {
  if (cargando) {
    return (
      <p role="status" className="mt-8 text-sm text-muted">
        Consultando la agenda guardada…
      </p>
    );
  }

  if (error) {
    return (
      <p role="alert" className="mt-8 text-sm text-red-700">
        {error}
      </p>
    );
  }

  if (!agenda) return null;

  const publicada = agenda.agenda_publicada;
  const hayProgramacion = agenda.total_presentaciones > 0;

  return (
    <section
      aria-labelledby="titulo-agenda-guardada"
      className="mt-8 rounded-2xl border border-line bg-panel p-5 shadow-sm sm:p-7"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-highlight">
            Agenda guardada
          </p>
          <h2
            id="titulo-agenda-guardada"
            className="mt-1 font-display text-2xl font-bold text-fg"
          >
            Propuesta de agenda para revisión
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-muted">
            {publicada
              ? "Esta agenda ya fue aprobada y publicada."
              : "Revisa la programación antes de aprobarla. Mientras no se publique, solo la ve el comité."}
          </p>
        </div>

        <span
          className={`inline-flex w-fit shrink-0 rounded-full border px-3 py-1.5 text-xs font-bold ${
            publicada
              ? "border-brand bg-brand text-brand-fg"
              : "border-pending-line bg-pending text-pending-fg"
          }`}
        >
          {publicada ? "Agenda publicada" : "Propuesta · No publicada"}
        </span>
      </div>

      <dl className="mt-5 grid gap-3 sm:grid-cols-3">
        <div className="rounded-lg bg-soft/40 p-3">
          <dt className="text-xs text-muted">Presentaciones programadas</dt>
          <dd className="mt-1 text-lg font-bold">
            {agenda.total_presentaciones}
          </dd>
        </div>
        <div className="rounded-lg bg-soft/40 p-3">
          <dt className="text-xs text-muted">Artículos sin ubicar</dt>
          <dd className="mt-1 text-lg font-bold">{agenda.total_pendientes}</dd>
        </div>
        <div className="rounded-lg bg-soft/40 p-3">
          <dt className="text-xs text-muted">Problemas detectados</dt>
          <dd className="mt-1 text-lg font-bold">{agenda.problemas.length}</dd>
        </div>
      </dl>

      {errorPublicacion && (
        <p
          role="alert"
          className="mt-5 rounded-xl border border-red-300 bg-red-50 p-4 text-sm text-red-800"
        >
          {errorPublicacion}
        </p>
      )}

      {mensajePublicacion && (
        <p
          role="status"
          className="mt-5 rounded-xl border border-line bg-page p-4 text-sm text-muted"
        >
          {mensajePublicacion}
        </p>
      )}

      {!publicada && agenda.lista_para_publicar && (
        <div className="mt-5 rounded-xl border border-line bg-page p-4">
          <p className="text-sm text-muted">
            La agenda está lista. Al publicarla, ya no podrás generar otra
            propuesta para esta conferencia.
          </p>
          <button
            type="button"
            onClick={alPublicar}
            disabled={publicando || generando}
            className="mt-4 inline-flex min-h-11 items-center justify-center gap-2 rounded-full border border-brand bg-brand px-5 text-sm font-semibold text-brand-fg transition-colors hover:border-brand-hover hover:bg-brand-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-highlight disabled:cursor-not-allowed disabled:opacity-70"
          >
            {publicando && (
              <span
                aria-hidden="true"
                className="loading loading-spinner loading-sm"
              />
            )}
            {publicando ? "Publicando agenda…" : "Aprobar y publicar agenda"}
          </button>
        </div>
      )}

      {agenda.problemas.length > 0 && (
        <div
          role="alert"
          className="mt-5 rounded-xl border border-red-300 bg-red-50 p-4 text-sm text-red-800"
        >
          <p className="font-bold">
            La agenda tiene problemas que deben revisarse:
          </p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {agenda.problemas.map((problema) => (
              <li key={problema}>{problema}</li>
            ))}
          </ul>
        </div>
      )}

      {!publicada && hayProgramacion && agenda.problemas.length === 0 && (
        <p
          role="status"
          className="mt-5 rounded-xl border border-line bg-page p-4 text-sm text-muted"
        >
          No se detectaron problemas: la agenda está lista para que el comité la
          revise.
        </p>
      )}

      {!hayProgramacion && (
        <p className="mt-5 rounded-xl border border-line bg-page p-4 text-sm text-muted">
          Todavía no hay presentaciones programadas. Genera una propuesta para
          verla aquí.
        </p>
      )}

      {agenda.dias.length === 0 ? (
        <p className="mt-6 text-sm text-muted">
          Esta conferencia no tiene días de agenda configurados.
        </p>
      ) : (
        <div className="mt-6 space-y-5">
          {agenda.dias.map((dia) => (
            <Dia key={dia.id_dia} dia={dia} />
          ))}
        </div>
      )}

      {agenda.articulos_pendientes.length > 0 && (
        <section aria-labelledby="titulo-sin-ubicar" className="mt-6">
          <h3 id="titulo-sin-ubicar" className="font-bold">
            Artículos con aval sin ubicar
          </h3>
          <ul className="mt-3 grid gap-2 md:grid-cols-2">
            {agenda.articulos_pendientes.map((articulo) => (
              <li
                key={articulo.id}
                className="rounded-lg border border-line bg-page p-3 text-sm"
              >
                <span className="font-semibold">{articulo.titulo}</span>
                <span className="mt-1 block text-xs text-muted">
                  {articulo.motivo}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </section>
  );
}
