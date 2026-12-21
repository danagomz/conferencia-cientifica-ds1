// SDGC-247 (HU-019): consulta consolidada de avales por parte del comité.
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Marca } from "../../components/Marca";
import { useAutenticacion } from "../../autenticacion/useAutenticacion";
import { consultarAvalesComite } from "../../evaluaciones/solicitudes";
import { formatearFecha } from "../../evaluaciones/utilidades";

const claseInsignia =
  "inline-flex items-center rounded-full px-3 py-1 text-xs font-bold";

function Insignia({ valor }) {
  let clases = "bg-soft text-fg";

  if (valor === "FAVORABLE" || valor === "CON_AVAL_PARA_PRESENTACION") {
    clases = "bg-emerald-100 text-emerald-800";
  } else if (
    valor === "NO_FAVORABLE" ||
    valor === "SIN_AVALES_SUFICIENTES" ||
    valor === "VENCIDO"
  ) {
    clases = "bg-red-100 text-red-800";
  }

  const etiqueta = valor === "AVALO" ? "AVALÓ" : valor;

  return (
    <span className={`${claseInsignia} ${clases}`}>{etiqueta || "—"}</span>
  );
}

export function ConsultaAvalesComite() {
  const { idArticulo } = useParams();
  const { sesion } = useAutenticacion();

  const [resultado, establecerResultado] = useState({
    clave: "",
    datos: null,
    error: "",
  });

  const [intento, establecerIntento] = useState(0);

  const clave = `${idArticulo ?? ""}|${intento}`;
  const cargando = resultado.clave !== clave;
  const { datos } = resultado;
  const error = cargando ? "" : resultado.error;

  useEffect(() => {
    if (!idArticulo) return undefined;

    let activo = true;

    consultarAvalesComite(sesion?.tokenAcceso, sesion?.rolActivo, idArticulo)
      .then((respuesta) => {
        if (activo) {
          establecerResultado({
            clave,
            datos: respuesta,
            error: "",
          });
        }
      })
      .catch((errorConsulta) => {
        if (activo) {
          establecerResultado({
            clave,
            datos: null,
            error: errorConsulta.message,
          });
        }
      });

    return () => {
      activo = false;
    };
  }, [clave, idArticulo, sesion?.tokenAcceso, sesion?.rolActivo]);

  function reintentar() {
    establecerIntento((valor) => valor + 1);
  }

  const plazo = datos?.plazo_aval;
  const totales = datos?.totales;

  return (
    <div className="min-h-dvh bg-page font-sans text-fg">
      <header className="border-b border-line bg-panel">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-4 sm:px-8">
          <Marca compacta />

          <Link
            to={`/comite/articulos/${idArticulo}/evaluaciones`}
            className="rounded-full border border-line px-4 py-2 text-sm font-semibold transition hover:bg-[#E6E49F]/35 hover:text-[#02111B]"
          >
            Volver a evaluaciones
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-5 py-8 sm:px-8 sm:py-12">
        {error && (
          <div
            role="alert"
            className="mb-6 flex items-start gap-3 border border-red-200 bg-red-50 p-4 text-red-900"
          >
            <p className="min-w-0 flex-1 font-semibold">{error}</p>

            <button
              type="button"
              onClick={reintentar}
              className="btn btn-sm rounded-full border-red-300 bg-transparent text-red-900"
            >
              Reintentar
            </button>
          </div>
        )}

        {cargando ? (
          <p
            role="status"
            className="border border-line bg-panel p-5 text-muted"
          >
            Cargando los avales…
          </p>
        ) : !datos ? null : (
          <>
            <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight sm:text-4xl">
              Consulta de avales
            </h1>

            <p className="mt-2 text-muted">{datos.articulo.titulo}</p>

            <section className="mt-6 border border-line bg-panel p-5 sm:p-7">
              <h2 className="font-display text-xl font-bold">
                Resultado general
              </h2>

              <div className="mt-4">
                <Insignia valor={datos.resultado} />
              </div>

              <p className="mt-3 text-sm text-muted">
                Estado actual del artículo: {datos.articulo.estado}
              </p>
            </section>

            <section className="mt-6 border border-line bg-panel p-5 sm:p-7">
              <h2 className="font-display text-xl font-bold">
                Resumen de avales
              </h2>

              <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div className="border border-line p-4">
                  <p className="text-sm text-muted">Favorables</p>
                  <p className="mt-1 text-2xl font-bold tabular-nums">
                    {totales.favorables}
                  </p>
                </div>

                <div className="border border-line p-4">
                  <p className="text-sm text-muted">No favorables</p>
                  <p className="mt-1 text-2xl font-bold tabular-nums">
                    {totales.no_favorables}
                  </p>
                </div>

                <div className="border border-line p-4">
                  <p className="text-sm text-muted">Pendientes</p>
                  <p className="mt-1 text-2xl font-bold tabular-nums">
                    {totales.pendientes}
                  </p>
                </div>

                <div className="border border-line p-4">
                  <p className="text-sm text-muted">Mínimo requerido</p>
                  <p className="mt-1 text-2xl font-bold tabular-nums">
                    {totales.minimo_favorables}
                  </p>
                </div>
              </div>

              <p className="mt-4 text-sm text-muted">
                Total de evaluadores originales: {totales.total_evaluadores}
              </p>
            </section>

            <section className="mt-6 border border-line bg-panel p-5 sm:p-7">
              <h2 className="font-display text-xl font-bold">
                Estado del plazo de avales
              </h2>

              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                <div>
                  <p className="text-sm font-semibold text-muted">
                    Fecha de inicio
                  </p>
                  <p className="mt-1">{formatearFecha(plazo.fecha_inicio)}</p>
                </div>

                <div>
                  <p className="text-sm font-semibold text-muted">
                    Fecha límite
                  </p>
                  <p className="mt-1">{formatearFecha(plazo.fecha_fin)}</p>
                </div>
              </div>

              <div className="mt-4">
                <Insignia valor={plazo.estado} />
              </div>
            </section>

            <section className="mt-6 border border-line bg-panel p-5 sm:p-7">
              <h2 className="font-display text-xl font-bold">
                Avales de los evaluadores originales
              </h2>

              {datos.evaluadores.length === 0 ? (
                <p className="mt-4 text-muted">
                  No hay evaluadores originales registrados para este artículo.
                </p>
              ) : (
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full min-w-[700px] border-collapse text-left text-sm">
                    <thead>
                      <tr className="border-b border-line text-muted">
                        <th className="px-3 py-3 font-semibold">Evaluador</th>
                        <th className="px-3 py-3 font-semibold">Correo</th>
                        <th className="px-3 py-3 font-semibold">Estado</th>
                        <th className="px-3 py-3 font-semibold">Decisión</th>
                        <th className="px-3 py-3 font-semibold">Fecha</th>
                        <th className="px-3 py-3 font-semibold">Comentarios</th>
                      </tr>
                    </thead>

                    <tbody>
                      {datos.evaluadores.map((evaluador) => (
                        <tr
                          key={evaluador.id_usuario}
                          className="border-b border-line"
                        >
                          <td className="px-3 py-4 font-semibold">
                            {evaluador.nombre}
                          </td>

                          <td className="px-3 py-4">
                            {evaluador.email || "—"}
                          </td>

                          <td className="px-3 py-4">
                            <Insignia valor={evaluador.estado} />
                          </td>

                          <td className="px-3 py-4">
                            {evaluador.decision_aval ? (
                              <Insignia valor={evaluador.decision_aval} />
                            ) : (
                              "—"
                            )}
                          </td>

                          <td className="px-3 py-4">
                            {formatearFecha(evaluador.fecha_aval)}
                          </td>

                          <td className="px-3 py-4">
                            {evaluador.comentarios || "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}
