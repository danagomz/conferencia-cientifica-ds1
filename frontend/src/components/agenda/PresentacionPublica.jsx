// SDGC-387 (HU-024): tarjeta pública de una presentación programada.
// Muestra título, autores, horario, sala y línea temática; no muestra
// correos ni datos de evaluadores.
import {
  horarioPublico,
  nombresPublicosAutores,
} from "../../agenda/datosPublicosPresentacion";

export function PresentacionPublica({ presentacion, sesion, numero }) {
  const autores = nombresPublicosAutores(presentacion?.articulo);
  const horario = horarioPublico(presentacion);
  const sala = sesion?.sala?.nombre || "No disponible";
  const lineaTematica = sesion?.linea_tematica?.nombre || "No disponible";

  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
      <div className="min-w-0 flex-1">
        <p className="text-xs font-bold uppercase tracking-wider text-highlight">
          Presentación {numero}
        </p>
        <h3 className="mt-1 font-display text-base font-bold leading-snug text-fg">
          {presentacion?.articulo?.titulo || "Título no disponible"}
        </h3>

        <div className="mt-3">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted">
            {autores.length === 1 ? "Autor" : "Autores"}
          </p>
          {autores.length > 0 ? (
            <ul
              aria-label="Autores de la presentación"
              className="mt-1.5 flex flex-wrap gap-2"
            >
              {autores.map((nombre, indice) => (
                <li
                  key={`${nombre}-${indice}`}
                  className="rounded-full border border-line bg-page px-3 py-1 text-xs font-semibold text-fg"
                >
                  {nombre}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-1 text-sm text-muted">Autores no disponibles</p>
          )}
        </div>
      </div>

      <dl className="grid shrink-0 gap-2 text-sm sm:w-56">
        <div>
          <dt className="text-xs text-muted">Horario</dt>
          <dd className="font-mono font-bold tabular-nums text-fg">
            {horario || "No disponible"}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Sala</dt>
          <dd className="font-semibold text-fg">{sala}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Línea temática</dt>
          <dd className="font-semibold text-fg">{lineaTematica}</dd>
        </div>
      </dl>
    </div>
  );
}
