import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { listarArticulosPropios } from "../articulos/solicitudes";

const ESTADOS_GRAFICO = [
  ["REGISTRADO", "Registrado", "#5D737E"],
  ["EN_REVISION", "En revisión", "#E6E49F"],
  ["ACEPTADO", "Aceptado", "#02111B"],
  ["RECHAZADO", "Rechazado", "#9CA3AF"],
  ["CON AVAL PARA PRESENTACIÓN", "Aval para presentación", "#6B8E23"],
  ["CON AVAL PARA PUBLICACIÓN", "Aval para publicación", "#2F855A"],
];

function datosDistribucionEstados(porEstado) {
  return ESTADOS_GRAFICO
    .map(([codigo, etiqueta, color]) => ({
      codigo,
      etiqueta,
      color,
      total: porEstado[codigo] ?? 0,
    }))
    .filter((estado) => estado.total > 0);
}

function calcularIndicadores(articulos) {
  const porEstado = {};

  for (const articulo of articulos) {
    porEstado[articulo.estado] = (porEstado[articulo.estado] ?? 0) + 1;
  }

  const finales = new Set([
    "ACEPTADO",
    "RECHAZADO",
    "CON AVAL PARA PRESENTACIÓN",
    "CON AVAL PARA PUBLICACIÓN",
  ]);

  const enRevision = porEstado.EN_REVISION ?? 0;
  const finalizados = articulos.filter((articulo) =>
    finales.has(articulo.estado),
  ).length;

  return {
    total: articulos.length,
    enRevision,
    finalizados,
    distribucionEstados: datosDistribucionEstados(porEstado),
    porcentajeFinalizados: articulos.length
      ? Math.round((finalizados * 100) / articulos.length)
      : 0,
    porEstado,
  };
}

export function DashboardAutor({ sesion }) {
  const [articulos, establecerArticulos] = useState([]);
  const [cargando, establecerCargando] = useState(true);
  const [error, establecerError] = useState("");
  const [intento, establecerIntento] = useState(0);

  useEffect(() => {
    if (sesion?.rolActivo !== "AUTOR") return undefined;

    let activo = true;
    establecerCargando(true);
    establecerError("");

    listarArticulosPropios(sesion.tokenAcceso, sesion.rolActivo)
      .then((datos) => {
        if (activo) establecerArticulos(datos);
      })
      .catch((errorConsulta) => {
        if (activo) {
          establecerError(
            errorConsulta instanceof Error
              ? errorConsulta.message
              : "No fue posible cargar el dashboard.",
          );
        }
      })
      .finally(() => {
        if (activo) establecerCargando(false);
      });

    return () => {
      activo = false;
    };
  }, [sesion?.tokenAcceso, sesion?.rolActivo, intento]);

  const indicadores = useMemo(
    () => calcularIndicadores(articulos),
    [articulos],
  );

  if (cargando) {
    return (
      <section aria-label="Indicadores del autor" aria-busy="true">
        <div className="grid gap-4 sm:grid-cols-3">
          {Array.from({ length: 3 }, (_, indice) => (
            <div
              key={indice}
              className="min-h-36 animate-pulse border border-line bg-soft/50 p-5"
            />
          ))}
        </div>
      </section>
    );
  }

  if (error) {
    return (
      <section
        role="alert"
        className="border border-red-300 bg-red-50 px-5 py-8 text-center"
      >
        <p className="text-sm font-medium text-red-950">{error}</p>
        <button
          type="button"
          onClick={() => establecerIntento((actual) => actual + 1)}
          className="mt-4 rounded-md border border-red-300 px-4 py-2 text-xs font-bold text-red-950"
        >
          Reintentar
        </button>
      </section>
    );
  }

  if (indicadores.total === 0) {
    return (
      <section
        role="status"
        className="flex flex-col items-center border border-line bg-panel px-6 py-12 text-center"
      >
        <p className="text-sm font-bold text-fg">
          Todavía no tienes artículos registrados
        </p>
        <p className="mt-2 max-w-md text-xs leading-5 text-muted">
          Cuando registres una propuesta, aquí aparecerán sus indicadores y el avance de revisión.
        </p>
        <Link
          to="/autor/articulos/nuevo"
          className="mt-5 inline-flex min-h-11 items-center rounded-md bg-brand px-5 text-sm font-semibold text-brand-fg"
        >
          Registrar un artículo
        </Link>
      </section>
    );
  }

  return (
    <section aria-label="Indicadores del autor">
      <div className="grid gap-4 sm:grid-cols-3">
        <article className="border border-line bg-panel p-5 shadow-sm">
          <p className="text-xs font-bold uppercase tracking-wider text-muted">
            Mis artículos
          </p>
          <p className="mt-5 text-4xl font-bold text-brand">
            {indicadores.total}
          </p>
          <p className="mt-2 text-xs text-muted">Propuestas asociadas a tu cuenta</p>
        </article>

        <article className="border border-line bg-panel p-5 shadow-sm">
          <p className="text-xs font-bold uppercase tracking-wider text-muted">
            En revisión
          </p>
          <p className="mt-5 text-4xl font-bold text-brand">
            {indicadores.enRevision}
          </p>
          <p className="mt-2 text-xs text-muted">Artículos actualmente en revisión</p>
        </article>

        <article className="border border-line bg-panel p-5 shadow-sm">
          <p className="text-xs font-bold uppercase tracking-wider text-muted">
            Propuestas finalizadas
          </p>
          <p className="mt-5 text-4xl font-bold text-brand">
            {indicadores.porcentajeFinalizados}%
          </p>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-soft">
            <div
              className="h-full rounded-full bg-brand"
              style={{ width: `${indicadores.porcentajeFinalizados}%` }}
            />
          </div>
          <p className="mt-2 text-xs text-muted">
            {indicadores.finalizados} de {indicadores.total} completadas
          </p>
        </article>
      </div>
    </section>
  );
}
