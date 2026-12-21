// SDGC-293 (HU-023): agenda vigente con selección de presentación para editarla.
import { formatearFecha, listaAutores, recortarHora, aMinutos } from "../../agenda/utilidades";

function ItemPresentacion({ presentacion, seleccionada, modificada, alSeleccionar }) {
  const { articulo } = presentacion;
  return (
    <li>
      <button
        type="button"
        onClick={() => alSeleccionar(presentacion.id_presentacion)}
        aria-pressed={seleccionada}
        className={`w-full rounded-lg border p-3 text-left text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-highlight ${
          seleccionada
            ? "border-highlight bg-soft"
            : "border-line bg-page hover:border-highlight"
        }`}
      >
        <span className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span className="font-bold tabular-nums text-highlight">
            {recortarHora(presentacion.hora_inicio)} – {recortarHora(presentacion.hora_fin)}
          </span>
          <span className="font-semibold text-fg">{articulo.titulo}</span>
          {modificada && (
            <span className="rounded-full border border-pending-line bg-pending px-2 py-0.5 text-[11px] font-bold text-pending-fg">
              Modificada
            </span>
          )}
        </span>
        <span className="mt-1 block text-xs text-muted">{listaAutores(articulo)}</span>
      </button>
    </li>
  );
}

function SesionEditable({ sesion, seleccionadaId, idsModificadas, alSeleccionar }) {
  return (
    <article className="rounded-xl border border-line bg-soft/30 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h4 className="text-sm font-bold text-fg">{sesion.sala.nombre}</h4>
          <p className="mt-0.5 text-xs text-muted">
            Línea temática:{" "}
            <span className="font-semibold text-fg">{sesion.linea_tematica.nombre}</span>
          </p>
        </div>
        <p className="text-xs font-semibold tabular-nums text-fg">
          {recortarHora(sesion.hora_inicio)} – {recortarHora(sesion.hora_fin)}
        </p>
      </div>

      {sesion.presentaciones.length === 0 ? (
        <p className="mt-3 text-xs text-muted">Esta sesión no tiene presentaciones asignadas.</p>
      ) : (
        <ul className="mt-3 space-y-2">
          {sesion.presentaciones.map((presentacion) => (
            <ItemPresentacion
              key={presentacion.id_presentacion}
              presentacion={presentacion}
              seleccionada={presentacion.id_presentacion === seleccionadaId}
              modificada={idsModificadas.includes(presentacion.id_presentacion)}
              alSeleccionar={alSeleccionar}
            />
          ))}
        </ul>
      )}
    </article>
  );
}

export function AgendaEditable({ agenda, seleccionadaId, idsModificadas = [], alSeleccionar }) {
  if (agenda.dias.length === 0) {
    return (
      <p className="rounded-xl border border-line bg-panel p-5 text-sm text-muted">
        Esta conferencia aún no tiene una agenda en preparación o publicada.
      </p>
    );
  }

  return (
    <div className="space-y-6">
      {agenda.dias.map((dia) => {
        const sesiones = [...dia.sesiones].sort(
          (a, b) => aMinutos(a.hora_inicio) - aMinutos(b.hora_inicio),
        );
        return (
          <section key={dia.id_dia} aria-labelledby={`dia-${dia.id_dia}`}>
            <h3 id={`dia-${dia.id_dia}`} className="font-display text-lg font-bold">
              {formatearFecha(dia.fecha)}
            </h3>
            {dia.descansos.length > 0 && (
              <p className="mt-1 text-xs text-muted">
                Descansos:{" "}
                {dia.descansos
                  .map((d) => `${d.nombre} (${recortarHora(d.hora_inicio)}–${recortarHora(d.hora_fin)})`)
                  .join(" · ")}
              </p>
            )}
            <div className="mt-3 space-y-3">
              {sesiones.length === 0 ? (
                <p className="text-sm text-muted">Sin sesiones programadas.</p>
              ) : (
                sesiones.map((sesion) => (
                  <SesionEditable
                    key={sesion.id_sesion}
                    sesion={sesion}
                    seleccionadaId={seleccionadaId}
                    idsModificadas={idsModificadas}
                    alSeleccionar={alSeleccionar}
                  />
                ))
              )}
            </div>
          </section>
        );
      })}
    </div>
  );
}
