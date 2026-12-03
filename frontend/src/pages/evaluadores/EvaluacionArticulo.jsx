// SDGC-211 (HU-016): formulario con el que el evaluador registra su evaluación.
// Se llega desde «Ver artículo» → «Registrar evaluación» (/comite/evaluaciones/:idArticulo/evaluar).
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Marca } from "../../components/Marca";
import { useAutenticacion } from "../../autenticacion/useAutenticacion";
import {
  obtenerEvaluacionesArticulo,
  registrarEvaluacionArticulo,
} from "../../articulos/solicitudes";
import {
  ESTADO_ACEPTADA,
  abrirPdfEnPestanaNueva,
  consultarArticuloAsignado,
  listarMisAsignaciones,
} from "../../evaluaciones/solicitudes";
import {
  formatearFecha,
  rutaDetalleAsignacion,
  textoVersion,
} from "../../evaluaciones/utilidades";
import { validarFormularioEvaluacion } from "./validarFormularioEvaluacion";

const DIMENSIONES_INICIALES = [
  "Originalidad",
  "Rigor metodológico",
  "Claridad y organización",
  "Relevancia",
];

export function EvaluacionArticulo() {
  const { idArticulo } = useParams();
  const { sesion } = useAutenticacion();
  const [resultado, establecerResultado] = useState({
    clave: "",
    asignacion: null,
    articulo: null,
    evaluaciones: [],
    plazoEvaluacionAbierto: false,
    error: "",
  });
  const [intento, establecerIntento] = useState(0);
  const [evaluacionRegistrada, establecerEvaluacionRegistrada] = useState(null);
  const [guardando, establecerGuardando] = useState(false);
  const [abriendoPdf, establecerAbriendoPdf] = useState(false);
  const [errorAccion, establecerErrorAccion] = useState("");
  const [comentarios, establecerComentarios] = useState("");
  const [decision, establecerDecision] = useState("");
  const [erroresFormulario, establecerErroresFormulario] = useState({});
  const [calificaciones, establecerCalificaciones] = useState(
    Object.fromEntries(
      DIMENSIONES_INICIALES.map((dimension) => [dimension, ""]),
    ),
  );

  // Cargando se deduce la petición vigente aún no tiene resultado guardado.
  const clave = `${idArticulo}|${intento}`;
  const cargando = resultado.clave !== clave;
  const {
    asignacion,
    articulo,
    evaluaciones,
    plazoEvaluacionAbierto,
  } = resultado;
  const error = errorAccion || (cargando ? "" : resultado.error);

  useEffect(() => {
    let activo = true;

    async function cargar() {
      const asignaciones = await listarMisAsignaciones(
        sesion.tokenAcceso,
        sesion.rolActivo,
      );
      const miAsignacion =
        asignaciones.find(
          (item) => String(item.articulo.id) === String(idArticulo),
        ) ?? null;

      if (!miAsignacion || miAsignacion.estado_asignacion !== ESTADO_ACEPTADA) {
        return {
          asignacion: miAsignacion,
          articulo: null,
          evaluaciones: [],
          plazoEvaluacionAbierto: false,
        };
      }

      const [detalle, respuesta] = await Promise.all([
        consultarArticuloAsignado(
          sesion.tokenAcceso,
          sesion.rolActivo,
          idArticulo,
        ),
        obtenerEvaluacionesArticulo(sesion.tokenAcceso, idArticulo),
      ]);
      return {
        asignacion: miAsignacion,
        articulo: detalle,
        evaluaciones: respuesta.evaluaciones,
        plazoEvaluacionAbierto: respuesta.plazoEvaluacionAbierto,
      };
    }

    cargar()
      .then((datos) => {
        if (activo) establecerResultado({ clave, ...datos, error: "" });
      })
      .catch((errorCarga) => {
        if (activo)
          establecerResultado({
            clave,
            asignacion: null,
            articulo: null,
            evaluaciones: [],
            plazoEvaluacionAbierto: false,
            error: errorCarga.message,
          });
      });

    return () => {
      activo = false;
    };
  }, [clave, idArticulo, sesion.tokenAcceso, sesion.rolActivo]);

  function reintentar() {
    establecerErrorAccion("");
    establecerIntento((valor) => valor + 1);
  }

  async function abrirPdf() {
    establecerAbriendoPdf(true);
    establecerErrorAccion("");
    try {
      await abrirPdfEnPestanaNueva(
        sesion.tokenAcceso,
        sesion.rolActivo,
        idArticulo,
        asignacion.version.id,
      );
    } catch (errorPdf) {
      establecerErrorAccion(errorPdf.message);
    } finally {
      establecerAbriendoPdf(false);
    }
  }

  async function entregarEvaluacion(evento) {
    evento.preventDefault();
    establecerErrorAccion("");
    const errores = validarFormularioEvaluacion({
      calificaciones,
      comentarios,
      decision,
      dimensiones: DIMENSIONES_INICIALES,
    });
    establecerErroresFormulario(errores);
    if (Object.keys(errores).length > 0) return;

    establecerGuardando(true);
    try {
      const respuesta = await registrarEvaluacionArticulo(
        sesion.tokenAcceso,
        idArticulo,
        {
          id_version: asignacion.version.id,
          comentarios: comentarios.trim(),
          decision,
          calificaciones_por_dimension: Object.entries(calificaciones).map(
            ([dimension, calificacion]) => ({
              dimension,
              calificacion: Number(calificacion),
              comentario: "",
            }),
          ),
        },
      );
      establecerEvaluacionRegistrada(respuesta.evaluacion);
    } catch (errorSolicitud) {
      establecerErrorAccion(
        errorSolicitud instanceof Error
          ? errorSolicitud.message
          : "No fue posible registrar la evaluación",
      );
    } finally {
      establecerGuardando(false);
    }
  }

  const evaluacionPropia =
    evaluacionRegistrada ??
    evaluaciones.find(
      (evaluacion) =>
        evaluacion.id_asignacion === asignacion?.id_asignacion &&
        String(evaluacion.id_version) === String(asignacion?.version?.id),
    );
  const propiaEntregada = Boolean(evaluacionPropia);
  const plazo = asignacion?.plazo_evaluacion ?? null;
  const plazoAbierto =
    plazo?.abierto === true && plazoEvaluacionAbierto === true;
  const puedeEvaluar =
    Boolean(asignacion?.version) && plazoAbierto && !propiaEntregada;

  return (
    <div className="min-h-dvh bg-page font-sans text-fg">
      <header className="sticky top-0 z-40 border-b border-line bg-panel/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-5 sm:px-8">
          <Marca compacta />
          <Link
            to="/comite/evaluaciones"
            className="text-xs font-semibold text-muted transition hover:text-fg"
          >
            Volver a mis asignaciones
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-5 py-8 sm:px-8 lg:py-10">
        <nav
          aria-label="Migas de pan"
          className="mb-6 flex items-center gap-2 text-xs text-muted"
        >
          <Link to="/comite" className="transition hover:text-fg">
            Comité
          </Link>
          <span aria-hidden="true">/</span>
          <Link to="/comite/evaluaciones" className="transition hover:text-fg">
            Mis evaluaciones
          </Link>
          <span aria-hidden="true">/</span>
          <span className="font-semibold text-fg">Evaluación</span>
        </nav>

        {error && (
          <div
            role="alert"
            className="mb-6 flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-red-900"
          >
            <p className="min-w-0 flex-1 text-sm font-semibold">{error}</p>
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
          <div role="status" className="space-y-4">
            <div className="h-8 w-64 animate-pulse rounded bg-soft" />
            <div className="h-64 animate-pulse rounded-2xl bg-soft" />
          </div>
        ) : !asignacion ? (
          resultado.error ? null : (
            <div className="rounded-2xl border border-line bg-panel p-6">
              <p className="font-semibold">
                No tiene una asignación para evaluar este artículo.
              </p>
              <Link
                to="/comite/evaluaciones"
                className="btn mt-4 rounded-full border-line bg-panel text-fg"
              >
                Ver mis asignaciones
              </Link>
            </div>
          )
        ) : asignacion.estado_asignacion !== ESTADO_ACEPTADA ? (
          <section className="rounded-2xl border border-line bg-panel p-6">
            <p className="font-bold">Asignación pendiente de aceptar</p>
            <p className="mt-2 text-sm leading-6 text-muted">
              Acepte la asignación desde el detalle antes de registrar su
              evaluación.
            </p>
            <Link
              to={rutaDetalleAsignacion(idArticulo)}
              className="btn mt-5 min-h-12 rounded-full border-0 bg-brand px-5 text-brand-fg hover:bg-brand-hover"
            >
              Ir al detalle de la asignación
            </Link>
          </section>
        ) : (
          <div className="animate-rise">
            <section className="rounded-2xl border border-line bg-panel p-5 shadow-sm sm:p-7">
              <p className="text-xs font-bold uppercase tracking-widest text-brand">
                Evaluación asignada
              </p>
              <h1 className="mt-2 text-2xl font-bold tracking-tight text-brand sm:text-3xl">
                {asignacion.articulo.titulo}
              </h1>
              <div className="mt-5 grid gap-4 sm:grid-cols-3">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-muted">
                    Línea temática
                  </p>
                  <p className="mt-1 text-sm font-semibold">
                    {articulo?.linea || "No registrada"}
                  </p>
                </div>
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-muted">
                    Versión a evaluar
                  </p>
                  <p className="mt-1 text-sm font-semibold">
                    {textoVersion(asignacion.version)}
                  </p>
                </div>
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-muted">
                    Plazo de evaluación
                  </p>
                  <p
                    className={`mt-1 text-sm font-semibold ${plazoAbierto ? "text-fg" : "text-red-800"}`}
                  >
                    {plazo
                      ? `${plazoAbierto ? "Abierto" : "Cerrado"} · hasta ${formatearFecha(plazo.fecha_fin)}`
                      : "Sin plazo configurado"}
                  </p>
                </div>
              </div>
              <div className="mt-6 flex flex-col gap-3 sm:flex-row">
                <button
                  type="button"
                  onClick={abrirPdf}
                  disabled={!asignacion.version || abriendoPdf}
                  className="btn min-h-11 rounded-full border-line bg-panel px-5 font-semibold text-fg disabled:opacity-60"
                >
                  {abriendoPdf ? "Abriendo PDF…" : "Abrir PDF en otra pestaña"}
                </button>
                <Link
                  to={rutaDetalleAsignacion(idArticulo)}
                  className="btn min-h-11 rounded-full border-line bg-panel px-5 font-semibold text-fg"
                >
                  Ver información del artículo
                </Link>
              </div>
            </section>

            {propiaEntregada ? (
              <section
                role="status"
                aria-live="polite"
                className="mt-6 animate-rise overflow-hidden rounded-2xl border border-line bg-panel shadow-sm"
              >
                <div className="bg-brand px-5 py-5 text-brand-fg sm:px-7">
                  <div className="flex items-center gap-3">
                    <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-brand-fg text-brand">
                      <svg
                        aria-hidden="true"
                        viewBox="0 0 24 24"
                        fill="none"
                        className="h-5 w-5"
                      >
                        <path
                          d="M5 12.5l4 4L19 7"
                          stroke="currentColor"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    </span>
                    <div>
                      <p className="text-xs font-bold uppercase tracking-widest">
                        Confirmación
                      </p>
                      <h2 className="mt-1 text-xl font-bold">
                        Evaluación registrada
                      </h2>
                    </div>
                  </div>
                </div>

                <div className="p-5 sm:p-7">
                  <p className="text-sm leading-6 text-muted">
                    Su evaluación quedó asociada al artículo y a la versión
                    seleccionada.
                  </p>

                  <dl className="mt-5 grid gap-4 border-y border-line py-5 sm:grid-cols-3">
                    <div>
                      <dt className="text-xs font-bold uppercase tracking-wider text-muted">
                        Versión
                      </dt>
                      <dd className="mt-1 font-semibold text-fg">
                        Versión {evaluacionPropia.numero_version}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs font-bold uppercase tracking-wider text-muted">
                        Decisión
                      </dt>
                      <dd className="mt-1 font-bold text-fg">
                        {evaluacionPropia.decision}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs font-bold uppercase tracking-wider text-muted">
                        Estado
                      </dt>
                      <dd className="mt-1 font-semibold text-fg">Registrada</dd>
                    </div>
                  </dl>

                  {evaluacionPropia.comentarios && (
                    <div className="mt-5">
                      <p className="text-xs font-bold uppercase tracking-wider text-muted">
                        Comentarios generales
                      </p>
                      <p className="mt-2 whitespace-pre-line text-sm leading-6 text-fg">
                        {evaluacionPropia.comentarios}
                      </p>
                    </div>
                  )}

                  <div className="mt-6 flex justify-end">
                    <Link
                      to="/comite/evaluaciones"
                      className="btn min-h-12 rounded-full border border-brand bg-panel px-5 font-semibold text-brand transition hover:bg-brand hover:text-brand-fg"
                    >
                      Volver a mis asignaciones
                    </Link>
                  </div>
                </div>
              </section>
            ) : (
              <>
                {!plazoAbierto && (
                  <p
                    role="status"
                    className="mt-6 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm font-semibold text-red-900"
                  >
                    {plazo
                      ? "El plazo de evaluación está cerrado: ya no puedes registrar tu evaluación."
                      : "La conferencia aún no tiene plazo de evaluación configurado."}
                  </p>
                )}
                <form
                  onSubmit={entregarEvaluacion}
                  noValidate
                  className="mt-6 space-y-6"
                >
                  <section className="rounded-2xl border border-line bg-panel p-5 sm:p-7">
                    <h2 className="text-lg font-bold">
                      Calificaciones por dimensión
                    </h2>
                    <p className="mt-1 text-sm text-muted">
                      Seleccione una calificación de 1 a 5.
                    </p>
                    {erroresFormulario.calificaciones && (
                      <p
                        id="error-calificaciones"
                        role="alert"
                        className="mt-3 text-sm font-semibold text-fg"
                      >
                        {erroresFormulario.calificaciones}
                      </p>
                    )}
                    <div className="mt-5 grid gap-3 sm:grid-cols-2">
                      {DIMENSIONES_INICIALES.map((dimension) => (
                        <label
                          key={dimension}
                          className="rounded-xl border border-line bg-page p-4"
                        >
                          <span className="block text-sm font-semibold">
                            {dimension}
                          </span>
                          <select
                            value={calificaciones[dimension]}
                            onChange={(evento) => {
                              establecerCalificaciones((actuales) => ({
                                ...actuales,
                                [dimension]: evento.target.value,
                              }));
                              establecerErroresFormulario((actuales) => {
                                const siguientes = { ...actuales };
                                delete siguientes.calificaciones;
                                return siguientes;
                              });
                            }}
                            className="select mt-3 min-h-11 w-full rounded-none border-2 border-highlight bg-panel"
                            disabled={!puedeEvaluar || guardando}
                            aria-invalid={Boolean(
                              erroresFormulario.calificaciones,
                            )}
                            aria-describedby={
                              erroresFormulario.calificaciones
                                ? "error-calificaciones"
                                : undefined
                            }
                          >
                            <option value="">Seleccionar</option>
                            {[1, 2, 3, 4, 5].map((valor) => (
                              <option key={valor} value={valor}>
                                {valor}
                              </option>
                            ))}
                          </select>
                        </label>
                      ))}
                    </div>
                  </section>

                  <section className="rounded-2xl border border-line bg-panel p-5 sm:p-7">
                    <label
                      className="block text-lg font-bold"
                      htmlFor="comentarios"
                    >
                      Comentarios generales
                    </label>
                    <textarea
                      id="comentarios"
                      value={comentarios}
                      onChange={(evento) => {
                        establecerComentarios(evento.target.value);
                        establecerErroresFormulario((actuales) => {
                          const siguientes = { ...actuales };
                          delete siguientes.comentarios;
                          return siguientes;
                        });
                      }}
                      rows="7"
                      disabled={!puedeEvaluar || guardando}
                      placeholder="Describa fortalezas, aspectos por mejorar y observaciones..."
                      className="mt-4 w-full resize-y rounded-none border-2 border-highlight bg-panel p-4 text-sm leading-6 outline-none transition focus:border-brand focus:ring-4 focus:ring-highlight/20"
                      aria-invalid={Boolean(erroresFormulario.comentarios)}
                      aria-describedby={
                        erroresFormulario.comentarios
                          ? "error-comentarios"
                          : undefined
                      }
                    />
                    {erroresFormulario.comentarios && (
                      <p
                        id="error-comentarios"
                        role="alert"
                        className="mt-3 text-sm font-semibold text-fg"
                      >
                        {erroresFormulario.comentarios}
                      </p>
                    )}
                  </section>

                  <section className="rounded-2xl border border-line bg-panel p-5 sm:p-7">
                    <fieldset>
                      <legend className="text-lg font-bold">
                        Decisión exclusiva
                      </legend>
                      <p className="mt-1 text-sm text-muted">
                        Seleccione una sola opción.
                      </p>
                      {erroresFormulario.decision && (
                        <p
                          id="error-decision"
                          role="alert"
                          className="mt-2 text-sm font-semibold text-fg"
                        >
                          {erroresFormulario.decision}
                        </p>
                      )}
                      <div className="mt-4 grid gap-3 sm:grid-cols-2">
                        {[
                          ["ACEPTAR", "Aceptar"],
                          ["RECHAZAR", "Rechazar"],
                        ].map(([valor, etiqueta]) => (
                          <label
                            key={valor}
                            className={`cursor-pointer rounded-xl border p-4 transition ${
                              decision === valor
                                ? "border-brand bg-soft ring-2 ring-brand/10"
                                : "border-line hover:border-highlight"
                            }`}
                          >
                            <input
                              type="radio"
                              name="decision"
                              value={valor}
                              checked={decision === valor}
                              aria-label={etiqueta}
                              onChange={(evento) => {
                                establecerDecision(evento.target.value);
                                establecerErroresFormulario((actuales) => {
                                  const siguientes = { ...actuales };
                                  delete siguientes.decision;
                                  return siguientes;
                                });
                              }}
                              className="radio border-highlight"
                              aria-invalid={Boolean(erroresFormulario.decision)}
                              aria-describedby={
                                erroresFormulario.decision
                                  ? "error-decision"
                                  : undefined
                              }
                            />
                            <span className="ml-3 font-semibold">
                              {etiqueta}
                            </span>
                          </label>
                        ))}
                      </div>
                    </fieldset>
                  </section>

                  <div className="flex flex-col-reverse gap-3 border-t border-line pt-5 sm:flex-row sm:items-center sm:justify-between">
                    <p className="text-xs text-muted">
                      La evaluación no podrá modificarse una vez finalizado el
                      plazo.
                    </p>
                    <button
                      type="submit"
                      disabled={!puedeEvaluar || guardando}
                      className="btn min-h-12 rounded-full border-0 bg-brand px-6 font-semibold text-brand-fg hover:bg-brand-hover disabled:opacity-50"
                    >
                      {guardando ? "Entregando..." : "Entregar evaluación"}
                    </button>
                  </div>
                </form>
              </>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
