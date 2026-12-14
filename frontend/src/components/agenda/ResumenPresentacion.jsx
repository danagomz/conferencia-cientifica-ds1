// SDGC-293 (HU-023): datos de la presentación seleccionada.
import { formatearFecha, listaAutores, recortarHora } from "../../agenda/utilidades";

export function ResumenPresentacion({ contexto }) {
  if (!contexto) {
    return (
      <section className="rounded-2xl border border-line bg-panel p-5 text-sm text-muted">
        <h2 className="font-display text-lg font-bold text-fg">Presentación seleccionada</h2>
        <p className="mt-2">
          Elige una presentación de la agenda para ver sus datos y modificarla.
        </p>
      </section>
    );
  }

  const { dia, sesion, presentacion } = contexto;
  return (
    <section
      aria-labelledby="titulo-resumen"
      className="rounded-2xl border border-highlight/50 bg-panel p-5 shadow-sm"
    >
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-highlight">
        Presentación seleccionada
      </p>
      <h2 id="titulo-resumen" className="mt-1 font-display text-xl font-bold">
        {presentacion.articulo.titulo}
      </h2>
      <dl className="mt-4 space-y-2 text-sm">
        <div>
          <dt className="text-xs text-muted">Autores</dt>
          <dd>{listaAutores(presentacion.articulo)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Día</dt>
          <dd>{formatearFecha(dia.fecha)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Sala y línea temática</dt>
          <dd>
            {sesion.sala.nombre} · {sesion.linea_tematica.nombre}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Horario</dt>
          <dd className="tabular-nums">
            {recortarHora(presentacion.hora_inicio)} – {recortarHora(presentacion.hora_fin)}
          </dd>
        </div>
      </dl>
    </section>
  );
}
