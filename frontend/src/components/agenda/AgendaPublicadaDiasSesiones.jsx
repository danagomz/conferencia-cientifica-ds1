import { useState } from "react";
import { TARJETA_CLARA } from "../../agenda/estilos";

function formatearFechaDia(fechaIso) {
  if (!fechaIso) return "";

  const partes = String(fechaIso).split("-").map(Number);
  if (partes.length !== 3 || partes.some(Number.isNaN)) {
    return String(fechaIso);
  }

  const [anio, mes, dia] = partes;
  const fecha = new Date(anio, mes - 1, dia);

  return fecha.toLocaleDateString("es-CO", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
}

function formatearHoraCorta(valor) {
  return typeof valor === "string" ? valor.slice(0, 5) : "";
}

function formatearAutores(autores) {
  if (!Array.isArray(autores)) return "Autores no disponibles";

  const nombres = autores
    .map((autor) =>
      typeof autor?.nombre === "string" ? autor.nombre.trim() : "",
    )
    .filter(Boolean);

  return nombres.length > 0 ? nombres.join(", ") : "Autores no disponibles";
}

export function AgendaPublicadaDiasSesiones({ dias = [] }) {
  const [indiceDiaSeleccionado, establecerIndiceDiaSeleccionado] = useState(0);
  const listaDias = Array.isArray(dias) ? dias : [];

  if (listaDias.length === 0) {
    return (
      <section className={TARJETA_CLARA}>
        <p className="text-sm text-muted">
          Esta agenda publicada aún no tiene días ni sesiones programadas.
        </p>
      </section>
    );
  }

  const indiceSeguro =
    indiceDiaSeleccionado < listaDias.length ? indiceDiaSeleccionado : 0;
  const diaActual = listaDias[indiceSeguro];
  const sesiones = Array.isArray(diaActual?.sesiones) ? diaActual.sesiones : [];
  const descansos = Array.isArray(diaActual?.descansos)
    ? diaActual.descansos
    : [];

  return (
    <div className="space-y-6">
      <nav
        aria-label="Días de la conferencia"
        className="flex flex-wrap items-center justify-between gap-3"
      >
        <div
          className="flex flex-wrap gap-2"
          role="group"
          aria-label="Seleccionar día"
        >
          {listaDias.map((dia, indice) => {
            const activo = indice === indiceSeguro;
            const numeroDia = dia.numero_dia ?? dia.orden ?? indice + 1;
            const fechaLegible = dia.fecha ? formatearFechaDia(dia.fecha) : "";

            return (
              <button
                key={dia.id_dia ?? `${dia.fecha ?? indice}-${numeroDia}`}
                type="button"
                aria-pressed={activo}
                onClick={() => establecerIndiceDiaSeleccionado(indice)}
                className={
                  activo
                    ? "rounded-full bg-brand px-5 py-2.5 text-sm font-bold text-white shadow-sm transition"
                    : "rounded-full border border-line bg-panel px-5 py-2.5 text-sm font-semibold text-fg transition hover:border-highlight hover:bg-[#E6E49F]/30"
                }
              >
                <span>Día {numeroDia}</span>
                {fechaLegible && (
                  <span
                    className={
                      activo
                        ? "ml-2 font-normal text-white/90"
                        : "ml-2 font-normal text-muted"
                    }
                  >
                    · {fechaLegible}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        <p className="text-xs font-semibold text-muted">
          {sesiones.length} sesión(es) programada(s)
        </p>
      </nav>

      {descansos.length > 0 && (
        <section
          aria-label="Recesos y descansos del día"
          className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4 sm:px-6"
        >
          <p className="text-xs font-bold uppercase tracking-wider text-amber-900">
            Recesos programados en el día
          </p>
          <div className="mt-2.5 flex flex-wrap gap-3">
            {descansos.map((descanso, indice) => (
              <div
                key={descanso.id_descanso ?? indice}
                className="inline-flex items-center gap-2 rounded-lg border border-amber-200 bg-white px-3 py-1.5 text-xs"
              >
                <span className="font-mono font-bold text-amber-900">
                  {formatearHoraCorta(descanso.hora_inicio)} –{" "}
                  {formatearHoraCorta(descanso.hora_fin)}
                </span>
                <span className="font-semibold text-amber-950">
                  {descanso.nombre || "Descanso"}
                </span>
              </div>
            ))}
          </div>
        </section>
      )}

      {sesiones.length === 0 ? (
        <section className={TARJETA_CLARA}>
          <p className="text-sm text-muted">
            No hay sesiones programadas para este día.
          </p>
        </section>
      ) : (
        <div className="space-y-6">
          {sesiones.map((sesion, indiceSesion) => {
            const presentaciones = Array.isArray(sesion.presentaciones)
              ? sesion.presentaciones
              : [];

            return (
              <article
                key={sesion.id_sesion ?? indiceSesion}
                className="overflow-hidden rounded-2xl border border-line bg-panel shadow-sm"
              >
                <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-[#f8fafb] px-6 py-4">
                  <div>
                    <h2 className="font-display text-lg font-extrabold text-fg">
                      Sesión {indiceSesion + 1}
                    </h2>
                    <p className="mt-1 text-sm text-muted">
                      Línea temática:{" "}
                      <span className="font-semibold text-fg">
                        {sesion.linea_tematica?.nombre || "No disponible"}
                      </span>
                    </p>
                  </div>
                  <span className="text-xs font-semibold text-muted">
                    {presentaciones.length} presentación(es)
                  </span>
                </header>

                {presentaciones.length === 0 ? (
                  <p className="px-6 py-4 text-sm text-muted">
                    No hay presentaciones asignadas a esta sesión.
                  </p>
                ) : (
                  <ul className="divide-y divide-line">
                    {presentaciones.map((presentacion, indicePresentacion) => (
                      <li
                        key={presentacion.id_presentacion ?? indicePresentacion}
                        className="px-6 py-4"
                      >
                        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                          <div>
                            <h3 className="text-sm font-semibold text-fg">
                              {presentacion.articulo?.titulo ||
                                "Título no disponible"}
                            </h3>
                            <p className="mt-1 text-sm text-muted">
                              Autores:{" "}
                              {formatearAutores(presentacion.articulo?.autores)}
                            </p>
                            <p className="mt-1 text-sm tabular-nums text-muted">
                              Horario:{" "}
                              {formatearHoraCorta(presentacion.hora_inicio)} –{" "}
                              {formatearHoraCorta(presentacion.hora_fin)}
                            </p>
                          </div>

                          <p className="text-sm text-muted">
                            Sala: {sesion.sala?.nombre || "No disponible"}
                          </p>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
