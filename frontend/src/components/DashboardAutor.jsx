
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import Chart from "react-apexcharts";
import { consultarIndicadoresAutor } from "../articulos/solicitudes";

const ESTADOS_GRAFICO = [
  ["REGISTRADO", "Registrado", "#5D737E"],
  ["EN_REVISION", "En revisión", "#E6E49F"],
  ["ACEPTADO", "Aceptado", "#02111B"],
  ["RECHAZADO", "Rechazado", "#9CA3AF"],
  ["CON AVAL PARA PRESENTACIÓN", "Aval para presentación", "#6B8E23"],
  ["CON AVAL PARA PUBLICACIÓN", "Aval para publicación", "#2F855A"],
];

function datosDistribucionEstados(porEstado) {
  return ESTADOS_GRAFICO.map(([codigo, etiqueta, color]) => ({
        codigo,
        etiqueta,
        color,
        total: porEstado[codigo] ?? 0,
  })).filter((estado) => estado.total > 0);
}

function calcularIndicadores(datos) {
  const porEstado = datos.articulos_por_estado ?? {};

  const finales = new Set([
    "ACEPTADO",
    "RECHAZADO",
    "CON AVAL PARA PRESENTACIÓN",
    "CON AVAL PARA PUBLICACIÓN",
  ]);

  const total = datos.total_articulos ?? 0;
  const enRevision = porEstado.EN_REVISION ?? 0;

  const finalizados = Object.entries(porEstado)
      .filter(([estado]) => finales.has(estado))
      .reduce((suma, [, cantidad]) => suma + cantidad, 0);

  return {
    total,
    enRevision,
    finalizados,
    distribucionEstados: datosDistribucionEstados(porEstado),
    porcentajeFinalizados: total
        ? Math.round((finalizados * 100) / total)
        : 0,
    porEstado,
    evaluaciones: datos.evaluaciones ?? {},
  };
}

export function DashboardAutor({ sesion }) {
  const [datosDashboard, establecerDatosDashboard] = useState(null);
  const [cargando, establecerCargando] = useState(true);
  const [error, establecerError] = useState("");
  const [intento, establecerIntento] = useState(0);

  useEffect(() => {
    if (sesion?.rolActivo !== "AUTOR") return undefined;

    let activo = true;

    consultarIndicadoresAutor(sesion.tokenAcceso, sesion.rolActivo)
        .then((datos) => {
          if (activo) establecerDatosDashboard(datos);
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
      () =>
          calcularIndicadores(
              datosDashboard ?? {
                total_articulos: 0,
                articulos_por_estado: {},
                evaluaciones: {},
              },
          ),
      [datosDashboard],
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
              onClick={() => {
                establecerCargando(true);
                establecerError("");
                establecerIntento((actual) => actual + 1);
              }}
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
            Cuando registres una propuesta, aquí aparecerán sus indicadores y el
            avance de revisión.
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
            <p className="mt-2 text-xs text-muted">
              Propuestas asociadas a tu cuenta
            </p>
          </article>

          <article className="border border-line bg-panel p-5 shadow-sm">
            <p className="text-xs font-bold uppercase tracking-wider text-muted">
              En revisión
            </p>
            <p className="mt-5 text-4xl font-bold text-brand">
              {indicadores.enRevision}
            </p>
            <p className="mt-2 text-xs text-muted">
              Artículos actualmente en revisión
            </p>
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

        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <article className="rounded-2xl border border-line bg-panel p-4 shadow-xs sm:p-5">
          <h3 className="text-sm font-bold text-fg">Distribución por estado</h3>
            <p className="mt-1 text-xs text-muted">
              Solo se muestran tus artículos asociados a la cuenta.
            </p>
            <div className="mt-3 min-h-72">
              <Chart
                  type="donut"
                  width="100%"
                  height={260}
                  series={indicadores.distribucionEstados.map(
                      (estado) => estado.total,
                  )}
                  options={{
                    labels: indicadores.distribucionEstados.map(
                        (estado) => estado.etiqueta,
                    ),
                    colors: indicadores.distribucionEstados.map(
                        (estado) => estado.color,
                    ),
                    legend: {
                      position: "bottom",
                      fontFamily: "DM Sans, system-ui, sans-serif",
                      labels: { colors: "#3F4045" },
                    },
                    dataLabels: { enabled: true },
                    plotOptions: {
                      pie: {
                        donut: {
                          labels: {
                            show: true,
                            total: {
                              show: true,
                              label: "Artículos",
                              color: "#02111B",
                              formatter: () => String(indicadores.total),
                            },
                          },
                        },
                      },
                    },
                  }}
              />
            </div>
          </article>

          <article className="rounded-2xl border border-line bg-panel p-4 shadow-xs sm:p-5">
          <h3 className="text-sm font-bold text-fg">Avance de revisión</h3>
            <p className="mt-1 text-xs text-muted">
              Estado de las asignaciones y evaluaciones de tus artículos.
            </p>
            <div className="mt-3 min-h-72">
              <Chart
                  type="bar"
                  width="100%"
              height={265}
                  series={[
                    {
                      name: "Evaluaciones",
                      data: [
                        indicadores.evaluaciones.pendientes_aceptacion ?? 0,
                        indicadores.evaluaciones.asignaciones_aceptadas ?? 0,
                        indicadores.evaluaciones.total_evaluaciones ?? 0,
                      ],
                    },
                  ]}
                  options={{
                chart: {
                  toolbar: { show: false },
                  fontFamily: "DM Sans, system-ui, sans-serif",
                },
                colors: ["#4A606A", "#B45309", "#02111B"],
                    plotOptions: {
                      bar: {
                    borderRadius: 6,
                        distributed: true,
                        horizontal: false,
                        columnWidth: "42%",
                    dataLabels: {
                      position: "top",
                    },
                  },
                },
                dataLabels: {
                  enabled: true,
                  offsetY: -22,
                  style: {
                    colors: ["#02111B"],
                    fontSize: "14px",
                    fontWeight: 700,
                      },
                    },
                    legend: { show: false },
                    xaxis: {
                      categories: [
                        "Pendientes de aceptación",
                        "Asignaciones aceptadas",
                        "Evaluaciones registradas",
                      ],
                      axisBorder: { show: true, color: "#CBD5E1" },
                      axisTicks: { show: false },
                      labels: {
                        style: {
                      colors: "#02111B",
                      fontSize: "12px",
                      fontWeight: 700,
                        },
                      },
                    },
                    yaxis: {
                      min: 0,
                  max: (max) => (max > 0 ? max + 1 : 4),
                      forceNiceScale: true,
                      labels: {
                    style: { colors: "#334155", fontWeight: 600 },
                        formatter: (valor) => String(Math.round(valor)),
                      },
                    },
                    grid: {
                  borderColor: "#CBD5E1",
                      strokeDashArray: 3,
                    },
                  }}
              />
            </div>
          </article>
        </div>
      </section>
  );
}
