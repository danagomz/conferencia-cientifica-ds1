import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useAutenticacion } from "../../autenticacion/useAutenticacion";
import { Marca } from "../../components/Marca";
import { formatearTamano } from "../../articulos/formatearTamano";
import {
  obtenerDecisionAutor,
  obtenerEvaluacionesArticulo,
  obtenerHistorialVersiones,
} from "../../articulos/solicitudes";
import { formatearFecha } from "../../evaluaciones/utilidades";

function mayoriaDe(conteo) {
  if (conteo.aceptar >= 2) return "ACEPTADO";
  if (conteo.rechazar >= 2) return "RECHAZADO";
  return "Sin mayoría";
}

function InsigniaDecision({ valor }) {
  const clases =
    valor === "ACEPTADO" || valor === "ACEPTAR"
      ? "bg-emerald-100 text-emerald-800"
      : valor === "RECHAZADO" || valor === "RECHAZAR"
        ? "bg-red-100 text-red-800"
        : "bg-soft text-fg";

  return (
    <span
      className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-bold ${clases}`}
    >
      {valor || "Sin decisión"}
    </span>
  );
}

function evaluacionesDeVersion(version, evaluaciones) {
  const idVersion = version.id ?? version.id_version;

  return evaluaciones.filter((evaluacion) => {
    if (idVersion != null && evaluacion.id_version != null) {
      return String(evaluacion.id_version) === String(idVersion);
    }

    return Number(evaluacion.numero_version) === Number(version.numero_version);
  });
}

function ListaEvaluaciones({ evaluaciones }) {
  if (evaluaciones.length === 0) {
    return (
      <p className="mt-4 text-sm text-muted">
        Esta versión todavía no tiene evaluaciones registradas.
      </p>
    );
  }

  return (
    <div className="mt-4 grid gap-4 md:grid-cols-2">
      {evaluaciones.map((evaluacion, indice) => {
        const calificaciones = Array.isArray(
          evaluacion.calificaciones_por_dimension,
        )
          ? evaluacion.calificaciones_por_dimension
          : [];

        return (
          <article
            key={
              evaluacion.id_evaluacion ?? `${evaluacion.id_version}-${indice}`
            }
            className="border border-line p-4"
          >
            <div className="flex items-center justify-between gap-3">
              <h4 className="font-bold">Evaluación {indice + 1}</h4>
              <InsigniaDecision valor={evaluacion.decision} />
            </div>

            <p className="mt-2 text-xs text-muted">
              Registrada el {formatearFecha(evaluacion.fecha_evaluacion)}
            </p>

            <h5 className="mt-4 text-sm font-semibold">Comentarios</h5>
            <p className="mt-1 whitespace-pre-wrap text-sm leading-6">
              {evaluacion.comentarios || "Sin comentarios registrados."}
            </p>

            <h5 className="mt-4 text-sm font-semibold">Calificaciones</h5>
            {calificaciones.length === 0 ? (
              <p className="mt-1 text-sm text-muted">
                No se registraron calificaciones por dimensión.
              </p>
            ) : (
              <ul className="mt-1 divide-y divide-line border-t border-line">
                {calificaciones.map((item, indiceCalificacion) => (
                  <li
                    key={`${item.dimension}-${indiceCalificacion}`}
                    className="py-2 text-sm"
                  >
                    <div className="flex justify-between gap-3">
                      <span>{item.dimension}</span>
                      <span className="font-semibold">
                        {item.calificacion}/5
                      </span>
                    </div>
                    {item.comentario && (
                      <p className="mt-1 whitespace-pre-wrap text-xs text-muted">
                        {item.comentario}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </article>
        );
      })}
    </div>
  );
}

function HistorialVersiones({ versiones, evaluaciones }) {
  const ordenadas = [...versiones].sort(
    (a, b) => Number(a.numero_version) - Number(b.numero_version),
  );

  if (ordenadas.length === 0) {
    return (
      <p className="mt-4 text-sm text-muted">
        No hay versiones registradas para este artículo.
      </p>
    );
  }

  return (
    <ol className="mt-5 space-y-4">
      {ordenadas.map((version) => {
        const evaluacionesVersion = evaluacionesDeVersion(
          version,
          evaluaciones,
        );

        return (
          <li
            key={version.id ?? version.id_version ?? version.numero_version}
            className="border border-line bg-panel p-4 sm:p-5"
          >
            <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
              <div className="min-w-0">
                <h3 className="font-bold">
                  Versión {version.numero_version} · {version.tipo_version}
                </h3>
                <p className="mt-1 break-words text-sm text-muted">
                  {version.nombre_archivo}
                </p>
              </div>

              <div className="shrink-0 text-xs text-muted sm:text-right">
                <p>{formatearFecha(version.fecha_carga)}</p>
                <p className="mt-1">{formatearTamano(version.tamano_bytes)}</p>
              </div>
            </div>

            {version.observaciones && (
              <div className="mt-4 border-l-2 border-highlight pl-3">
                <h4 className="text-sm font-semibold">Observaciones</h4>
                <p className="mt-1 whitespace-pre-wrap text-sm leading-6">
                  {version.observaciones}
                </p>
              </div>
            )}

            <div className="mt-5 border-t border-line pt-4">
              <h4 className="text-sm font-bold">
                Evaluaciones y comentarios de esta versión
              </h4>
              <ListaEvaluaciones evaluaciones={evaluacionesVersion} />
            </div>
          </li>
        );
      })}
    </ol>
  );
}

export function RetroalimentacionArticulo() {
  const { id } = useParams();
  const { sesion } = useAutenticacion();

  const [intento, establecerIntento] = useState(0);
  const [resultado, establecerResultado] = useState({
    clave: "",
    articulo: null,
    decision: null,
    evaluaciones: [],
    error: "",
  });

  const clave = `${id ?? ""}|${intento}`;
  const cargando = resultado.clave !== clave;
  const error = cargando ? "" : resultado.error;

  useEffect(() => {
    if (!id) return undefined;

    let activa = true;

    async function cargar() {
      const [articulo, decision, datosEvaluaciones] = await Promise.all([
        obtenerHistorialVersiones(sesion?.tokenAcceso, id),
        obtenerDecisionAutor(sesion?.tokenAcceso, id),
        obtenerEvaluacionesArticulo(sesion?.tokenAcceso, id),
      ]);

      return {
        articulo,
        decision,
        evaluaciones: datosEvaluaciones.evaluaciones,
      };
    }

    cargar()
      .then((datos) => {
        if (activa) {
          establecerResultado({
            clave,
            ...datos,
            error: "",
          });
        }
      })
      .catch((errorCarga) => {
        if (activa) {
          establecerResultado({
            clave,
            articulo: null,
            decision: null,
            evaluaciones: [],
            error:
              errorCarga instanceof Error
                ? errorCarga.message
                : "No se pudo cargar el historial y la retroalimentación.",
          });
        }
      });

    return () => {
      activa = false;
    };
  }, [clave, id, sesion?.tokenAcceso]);

  function reintentar() {
    establecerIntento((actual) => actual + 1);
  }

  const evaluacionesOriginales = resultado.evaluaciones.filter(
    (evaluacion) => Number(evaluacion.numero_version) === 1,
  );

  const conteoOriginal = evaluacionesOriginales.reduce(
    (total, evaluacion) => {
      if (evaluacion.decision === "ACEPTAR") total.aceptar += 1;
      if (evaluacion.decision === "RECHAZAR") total.rechazar += 1;
      return total;
    },
    { aceptar: 0, rechazar: 0 },
  );

  return (
    <div className="min-h-dvh bg-page font-sans text-fg">
      <header className="border-b border-line bg-panel">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-4 sm:px-8">
          <Marca compacta />
          <Link
            to="/autor/articulos"
            className="rounded-full border border-line px-4 py-2 text-sm font-semibold transition hover:bg-soft"
          >
            Volver a mis artículos
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-5 py-8 sm:px-8 sm:py-12">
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
            Cargando decisión, versiones y evaluaciones…
          </p>
        ) : !error && resultado.articulo ? (
          <>
            {!resultado.decision && (
              <section className="border border-amber-200 bg-amber-50 p-5 text-amber-950">
                <h1 className="font-display text-xl font-bold">
                  Decisión pendiente
                </h1>
                <p className="mt-2 text-sm">
                  El comité todavía no registra la decisión. Puedes consultar
                  aquí las versiones y evaluaciones disponibles.
                </p>
              </section>
            )}

            {resultado.decision && (
              <>
                <p className="text-xs font-bold uppercase tracking-[0.18em] text-highlight">
                  Retroalimentación del comité
                </p>
                <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight sm:text-4xl">
                  {resultado.decision.titulo || resultado.articulo.titulo}
                </h1>

                <section className="mt-6 border border-line bg-panel p-5 sm:p-7">
                  <h2 className="font-display text-xl font-bold">
                    Decisión final
                  </h2>
                  <p className="mt-4">
                    <InsigniaDecision valor={resultado.decision.decision} />
                  </p>
                  <p className="mt-4 text-sm text-muted">
                    Registrada el{" "}
                    {formatearFecha(resultado.decision.fecha_decision)}
                  </p>
                  <div className="mt-5 border-t border-line pt-4">
                    <h3 className="text-sm font-bold">Fundamentos</h3>
                    <p className="mt-2 whitespace-pre-wrap text-sm leading-6">
                      {resultado.decision.fundamentos}
                    </p>
                  </div>

                  {resultado.decision.decision === "ACEPTADO" && (
                    <Link
                      to={`/autor/articulos/${id}/versiones`}
                      className="btn mt-5 min-h-11 rounded-full border-brand bg-brand px-5 font-semibold text-brand-fg hover:bg-brand-hover"
                    >
                      Gestionar versión corregida
                    </Link>
                  )}
                </section>
              </>
            )}

            <section className="mt-6 border border-line bg-panel p-5 sm:p-7">
              <h2 className="font-display text-xl font-bold">
                Evaluaciones de la versión original
              </h2>
              <p className="mt-2 text-sm text-muted">
                Se muestran sin identificar a los jurados.
              </p>

              <div className="mt-5 grid gap-4 sm:grid-cols-3">
                <div>
                  <p className="text-2xl font-bold">
                    {evaluacionesOriginales.length} / 3
                  </p>
                  <p className="text-sm text-muted">Evaluaciones recibidas</p>
                </div>
                <div>
                  <p className="text-2xl font-bold">
                    {conteoOriginal.aceptar} – {conteoOriginal.rechazar}
                  </p>
                  <p className="text-sm text-muted">Aceptan – rechazan</p>
                </div>
                <div>
                  <p className="text-2xl font-bold">
                    {mayoriaDe(conteoOriginal)}
                  </p>
                  <p className="text-sm text-muted">Mayoría</p>
                </div>
              </div>
            </section>

            <section className="mt-6 border border-line bg-panel p-5 sm:p-7">
              <h2 className="font-display text-xl font-bold">
                Historial de versiones y comentarios
              </h2>
              <p className="mt-2 text-sm text-muted">
                Las evaluaciones y sus comentarios aparecen bajo la versión a la
                que pertenecen. Las versiones anteriores se conservan.
              </p>

              <HistorialVersiones
                versiones={resultado.articulo.versiones ?? []}
                evaluaciones={resultado.evaluaciones}
              />
            </section>
          </>
        ) : null}
      </main>
    </div>
  );
}
