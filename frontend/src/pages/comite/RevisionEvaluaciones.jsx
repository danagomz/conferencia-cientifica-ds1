// SDGC-223
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Marca } from "../../components/Marca";
import { useAutenticacion } from "../../autenticacion/useAutenticacion";
import {
  TOTAL_EVALUACIONES_REQUERIDAS,
  consultarDecisionComite,
  consultarEvaluacionesComite,
  registrarDecisionComite,
} from "../../evaluaciones/solicitudes";
import { formatearFecha } from "../../evaluaciones/utilidades";

const claseInsignia =
  "inline-flex items-center rounded-full px-2.5 py-1 text-xs font-bold";

function mayoriaDe(conteo) {
  if (conteo.aceptar >= 2) return "ACEPTADO";
  if (conteo.rechazar >= 2) return "RECHAZADO";
  return null;
}

function InsigniaDecision({ valor }) {
  const clases =
    valor === "ACEPTAR" || valor === "ACEPTADO"
      ? "bg-emerald-100 text-emerald-800"
      : valor === "RECHAZAR" || valor === "RECHAZADO"
        ? "bg-red-100 text-red-800"
        : "bg-soft text-fg";

  return (
    <span className={`${claseInsignia} ${clases}`}>
      {valor ?? "Sin mayoría"}
    </span>
  );
}

export function RevisionEvaluaciones() {
  const { idArticulo } = useParams();
  const { sesion } = useAutenticacion();

  const [resultado, establecerResultado] = useState({
    clave: "",
    datos: null,
    decision: null,
    error: "",
  });
  const [intento, establecerIntento] = useState(0);
  const [fundamentos, establecerFundamentos] = useState("");
  const [errorFormulario, establecerErrorFormulario] = useState("");
  const [errorAccion, establecerErrorAccion] = useState("");
  const [mensajeExito, establecerMensajeExito] = useState("");
  const [guardando, establecerGuardando] = useState(false);

  const clave = `${idArticulo ?? ""}|${intento}`;
  const cargando = resultado.clave !== clave;
  const { datos, decision } = resultado;
  const error = errorAccion || (cargando ? "" : resultado.error);

  useEffect(() => {
    if (!idArticulo) return undefined;

    let activo = true;

    Promise.all([
      consultarEvaluacionesComite(
        sesion?.tokenAcceso,
        sesion?.rolActivo,
        idArticulo,
      ),
      consultarDecisionComite(
        sesion?.tokenAcceso,
        sesion?.rolActivo,
        idArticulo,
      ),
    ])
      .then(([datosEvaluaciones, decisionRegistrada]) => {
        if (activo) {
          establecerResultado({
            clave,
            datos: datosEvaluaciones,
            decision: decisionRegistrada,
            error: "",
          });
        }
      })
      .catch((errorCarga) => {
        if (activo) {
          establecerResultado({
            clave,
            datos: null,
            decision: null,
            error: errorCarga.message,
          });
        }
      });

    return () => {
      activo = false;
    };
  }, [clave, idArticulo, sesion?.tokenAcceso, sesion?.rolActivo]);

  function reintentar() {
    establecerErrorAccion("");
    establecerIntento((valor) => valor + 1);
  }

  const evaluaciones = datos
    ? [...datos.evaluaciones].sort(
        (a, b) =>
          new Date(a.fecha_evaluacion).getTime() -
          new Date(b.fecha_evaluacion).getTime(),
      )
    : [];
  const recibidas = evaluaciones.length;
  const completas = recibidas >= TOTAL_EVALUACIONES_REQUERIDAS;
  const mayoria = datos ? mayoriaDe(datos.conteo) : null;
  const puedeRegistrar = !decision && completas && mayoria !== null;

  async function registrar(evento) {
    evento.preventDefault();

    const texto = fundamentos.trim();
    if (!texto) {
      establecerErrorFormulario(
        "Los fundamentos de la decisión son obligatorios.",
      );
      return;
    }

    establecerErrorFormulario("");
    establecerErrorAccion("");
    establecerMensajeExito("");
    establecerGuardando(true);

    try {
      const respuesta = await registrarDecisionComite(
        sesion?.tokenAcceso,
        sesion?.rolActivo,
        idArticulo,
        { decision: mayoria, fundamentos: texto },
      );

      establecerResultado((actual) => ({
        ...actual,
        decision: respuesta.decision,
      }));
      establecerMensajeExito(respuesta.mensaje);
    } catch (errorRegistro) {
      establecerErrorAccion(errorRegistro.message);
    } finally {
      establecerGuardando(false);
    }
  }

  return (
    <div className="min-h-dvh bg-page font-sans text-fg">
      <header className="border-b border-line bg-panel">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-4 sm:px-8">
          <Marca compacta />
          <Link
            to="/gestion/articulos"
            className="rounded-full border border-line px-4 py-2 text-sm font-semibold transition hover:bg-[#E6E49F]/35 hover:text-[#02111B]"
          >
            Volver a artículos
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
            Cargando las evaluaciones…
          </p>
        ) : !datos ? null : (
          <>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-highlight">
              Decisión del comité
            </p>
            <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight sm:text-4xl">
              {datos.articulo.titulo}
            </h1>
            <Link
              to={`/comite/articulos/${idArticulo}/avales`}
              className="group mt-5 inline-flex items-center gap-2 rounded-full bg-[#02111B] px-6 py-3 text-sm font-semibold text-white shadow-sm ring-1 ring-[#02111B] transition-all duration-200 hover:bg-[#162B3A] hover:shadow-md active:scale-[0.99] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#02111B] focus-visible:ring-offset-2"
            >
              <span className="leading-none">
                Consultar avales de presentación
              </span>
              <span
                aria-hidden="true"
                className="-mt-0.5 inline-block text-xl font-normal leading-none transition-transform duration-200 group-hover:translate-x-1"
              >
                ›
              </span>
            </Link>

            <section
              aria-labelledby="titulo-resumen"
              className="mt-6 border border-line bg-panel p-5 sm:p-7"
            >
              <h2
                id="titulo-resumen"
                className="font-display text-xl font-bold"
              >
                Resumen de evaluaciones originales
              </h2>
              <div className="mt-4 grid gap-4 text-center sm:grid-cols-3">
                <div>
                  <p className="text-3xl font-bold">
                    {recibidas} / {TOTAL_EVALUACIONES_REQUERIDAS}
                  </p>
                  <p className="text-sm text-muted">Evaluaciones recibidas</p>
                </div>
                <div>
                  <p className="text-3xl font-bold">
                    {datos.conteo.aceptar} – {datos.conteo.rechazar}
                  </p>
                  <p className="text-sm text-muted">Aceptan – Rechazan</p>
                </div>
                <div>
                  <p className="pt-1">
                    <InsigniaDecision valor={mayoria} />
                  </p>
                  <p className="mt-2 text-sm text-muted">
                    Resultado según mayoría
                  </p>
                </div>
              </div>
            </section>

            <section
              aria-labelledby="titulo-evaluaciones"
              className="mt-6 border border-line bg-panel p-5 sm:p-7"
            >
              <h2
                id="titulo-evaluaciones"
                className="font-display text-xl font-bold"
              >
                Evaluaciones de la versión original
              </h2>

              {evaluaciones.length === 0 ? (
                <p className="mt-3 text-muted">
                  Aún no hay evaluaciones registradas para la versión original.
                </p>
              ) : (
                <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                  {evaluaciones.map((evaluacion, indice) => (
                    <article
                      key={evaluacion.id_evaluacion}
                      className="border border-line p-4 text-sm"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="font-bold">Evaluación {indice + 1}</h3>
                        <InsigniaDecision valor={evaluacion.decision} />
                      </div>

                      <p className="mt-1 text-xs text-muted">
                        Versión {evaluacion.numero_version} ·{" "}
                        {formatearFecha(evaluacion.fecha_evaluacion)}
                      </p>

                      <p className="mt-3 whitespace-pre-wrap leading-relaxed">
                        {evaluacion.comentarios}
                      </p>

                      <ul className="mt-3 divide-y divide-line border-t border-line">
                        {evaluacion.calificaciones_por_dimension.map((item) => (
                          <li
                            key={item.dimension}
                            className="flex justify-between gap-3 py-1.5"
                          >
                            <span>{item.dimension}</span>
                            <span className="font-semibold">
                              {item.calificacion}/5
                            </span>
                          </li>
                        ))}
                      </ul>
                    </article>
                  ))}
                </div>
              )}

              <p className="mt-4 text-xs text-muted">
                Las evaluaciones se muestran sin identificar a los jurados.
              </p>
            </section>

            <section
              aria-labelledby="titulo-decision"
              className="mt-6 border border-line bg-panel p-5 sm:p-7"
            >
              <h2
                id="titulo-decision"
                className="font-display text-xl font-bold"
              >
                Decisión del comité
              </h2>

              {mensajeExito && (
                <p
                  role="status"
                  aria-live="polite"
                  className="mt-3 border border-emerald-200 bg-emerald-50 p-3 text-sm font-semibold text-emerald-900"
                >
                  {mensajeExito}
                </p>
              )}

              {decision ? (
                <div className="mt-4 space-y-3 text-sm">
                  <p>
                    <InsigniaDecision valor={decision.decision} />
                  </p>
                  <div>
                    <p className="font-semibold text-muted">Fundamentos</p>
                    <p className="mt-1 whitespace-pre-wrap leading-relaxed">
                      {decision.fundamentos}
                    </p>
                  </div>
                  <p className="text-muted">
                    Registrada el {formatearFecha(decision.fecha_decision)} ·{" "}
                    {decision.total_aceptaciones} aceptan,{" "}
                    {decision.total_rechazos} rechazan.
                  </p>
                </div>
              ) : !completas ? (
                <p className="mt-3 border border-amber-200 bg-amber-50 p-3 text-sm font-semibold text-amber-900">
                  Aún no se puede registrar la decisión: se necesitan las{" "}
                  {TOTAL_EVALUACIONES_REQUERIDAS} evaluaciones originales; hay{" "}
                  {recibidas}.
                </p>
              ) : !mayoria ? (
                <p className="mt-3 border border-amber-200 bg-amber-50 p-3 text-sm font-semibold text-amber-900">
                  No se puede determinar una mayoría para las evaluaciones
                  recibidas.
                </p>
              ) : (
                <form onSubmit={registrar} noValidate className="mt-4">
                  <p className="text-sm">
                    La mayoría indica: <InsigniaDecision valor={mayoria} />
                  </p>

                  <label
                    htmlFor="fundamentos"
                    className="mt-4 block text-sm font-semibold"
                  >
                    Fundamentos de la decisión
                  </label>
                  <textarea
                    id="fundamentos"
                    rows="5"
                    value={fundamentos}
                    onChange={(evento) => {
                      establecerFundamentos(evento.target.value);
                      establecerErrorFormulario("");
                    }}
                    disabled={guardando}
                    aria-invalid={Boolean(errorFormulario)}
                    aria-describedby={
                      errorFormulario
                        ? "error-fundamentos"
                        : "ayuda-fundamentos"
                    }
                    placeholder="Explica el sustento de la decisión…"
                    className="mt-2 w-full resize-y rounded-none border-2 border-highlight bg-panel p-3 text-sm leading-6 outline-none transition focus:border-brand"
                  />

                  <p id="ayuda-fundamentos" className="mt-2 text-xs text-muted">
                    No incluyas nombres ni correos de los evaluadores.
                  </p>

                  {errorFormulario && (
                    <p
                      id="error-fundamentos"
                      role="alert"
                      className="mt-2 text-sm font-semibold text-red-800"
                    >
                      {errorFormulario}
                    </p>
                  )}

                  <button
                    type="submit"
                    disabled={!puedeRegistrar || guardando}
                    className="btn mt-4 min-h-11 rounded-full border-brand bg-brand px-6 font-semibold text-brand-fg hover:border-brand-hover hover:bg-brand-hover disabled:opacity-60"
                  >
                    {guardando ? "Registrando…" : "Registrar decisión"}
                  </button>

                  <p className="mt-3 text-xs text-muted">
                    La decisión no se puede cambiar una vez registrada.
                  </p>
                </form>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}
