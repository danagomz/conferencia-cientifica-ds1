// SDGC-212 (HU-016, CA-107): el evaluador ve la información del artículo y de la versión que debe evaluar.
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Marca } from "../../components/Marca";
import { useAutenticacion } from "../../autenticacion/useAutenticacion";
import {
  ESTADO_ACEPTADA,
  abrirPdfEnPestanaNueva,
  aceptarEvaluacion,
  consultarArticuloAsignado,
  listarMisAsignaciones,
} from "../../evaluaciones/solicitudes";
import {
  formatearFecha,
  rutaRegistrarEvaluacion,
  textoVersion,
} from "../../evaluaciones/utilidades";

const etiqueta = "text-sm font-semibold text-muted";

export function DetalleAsignacion() {
  const { idArticulo } = useParams();
  const { sesion } = useAutenticacion();
  const [resultado, establecerResultado] = useState({
    clave: "",
    asignacion: null,
    articulo: null,
    error: "",
  });
  const [errorAccion, establecerErrorAccion] = useState("");
  const [intento, establecerIntento] = useState(0);
  const [aceptando, establecerAceptando] = useState(false);
  const [abriendoPdf, establecerAbriendoPdf] = useState(false);

  const clave = `${idArticulo}|${intento}`;
  const cargando = resultado.clave !== clave;
  const { asignacion, articulo } = resultado;
  const error = errorAccion || (cargando ? "" : resultado.error);

  useEffect(() => {
    let activo = true;

    async function cargar() {
      // El backend no tiene una consulta por artículo: se busca entre mis asignaciones.
      const todas = await listarMisAsignaciones(
        sesion.tokenAcceso,
        sesion.rolActivo,
      );
      const encontrada =
        todas.find((item) => String(item.articulo.id) === String(idArticulo)) ??
        null;

      // Solo se consulta el artículo si el evaluador ya aceptó evaluarlo.
      let detalle = null;
      let errorDetalle = "";
      if (encontrada?.estado_asignacion === ESTADO_ACEPTADA) {
        try {
          detalle = await consultarArticuloAsignado(
            sesion.tokenAcceso,
            sesion.rolActivo,
            idArticulo,
          );
        } catch (errorConsulta) {
          errorDetalle = errorConsulta.message;
        }
      }
      return { asignacion: encontrada, articulo: detalle, error: errorDetalle };
    }

    cargar()
      .then((datos) => {
        if (activo) establecerResultado({ clave, ...datos });
      })
      .catch((errorCarga) => {
        if (activo)
          establecerResultado({
            clave,
            asignacion: null,
            articulo: null,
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

  async function aceptar() {
    establecerAceptando(true);
    establecerErrorAccion("");
    try {
      await aceptarEvaluacion(sesion.tokenAcceso, sesion.rolActivo, idArticulo);
      establecerIntento((valor) => valor + 1);
    } catch (errorAceptar) {
      establecerErrorAccion(errorAceptar.message);
    } finally {
      establecerAceptando(false);
    }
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

  const aceptada = asignacion?.estado_asignacion === ESTADO_ACEPTADA;
  const plazo = asignacion?.plazo_evaluacion ?? null;
  const puedeEvaluar =
    aceptada && !asignacion.ya_evaluo && plazo?.abierto === true;

  return (
    <div className="min-h-dvh bg-page font-sans text-fg">
      <header className="border-b border-line bg-panel">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-4 sm:px-8">
          <Marca compacta />
          <Link
            to="/comite/evaluaciones"
            className="rounded-full border border-line px-4 py-2 text-sm font-semibold transition hover:bg-[#E6E49F]/35 hover:text-[#02111B]"
          >
            Volver a mis asignaciones
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-5 py-8 sm:px-8 sm:py-12">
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
            Cargando el artículo…
          </p>
        ) : !asignacion && resultado.error ? null : !asignacion ? (
          <section className="border border-line bg-panel p-6">
            <h1 className="font-display text-2xl font-bold">
              No tienes este artículo asignado
            </h1>
            <p className="mt-2 text-muted">
              Solo puedes consultar los artículos que te asignaron.
            </p>
          </section>
        ) : !aceptada ? (
          <section className="border border-line bg-panel p-6">
            <h1 className="font-display text-2xl font-bold">
              {asignacion.articulo.titulo}
            </h1>
            <p className="mt-2 text-muted">
              Para consultar el artículo y su PDF primero debes aceptar
              evaluarlo.
            </p>
            <button
              type="button"
              onClick={aceptar}
              disabled={aceptando}
              className="btn mt-5 rounded-full border-brand bg-brand px-6 font-semibold text-brand-fg hover:border-brand-hover hover:bg-brand-hover disabled:opacity-60"
            >
              {aceptando ? "Aceptando…" : "Aceptar evaluar"}
            </button>
          </section>
        ) : (
          <>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-highlight">
              Artículo asignado
            </p>
            <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight sm:text-4xl">
              {asignacion.articulo.titulo}
            </h1>

            <section className="mt-6 border border-line bg-panel p-5 sm:p-7">
              <h2 className="font-display text-xl font-bold">
                Información del artículo
              </h2>
              {articulo ? (
                <dl className="mt-4 grid gap-x-6 gap-y-4 sm:grid-cols-[11rem_1fr]">
                  <dt className={etiqueta}>Conferencia</dt>
                  <dd>{articulo.conferencia}</dd>
                  <dt className={etiqueta}>Línea temática</dt>
                  <dd>{articulo.linea}</dd>
                  <dt className={etiqueta}>Palabras clave</dt>
                  <dd>{articulo.palabras_clave || "—"}</dd>
                  <dt className={etiqueta}>Resumen</dt>
                  <dd className="whitespace-pre-wrap leading-relaxed">
                    {articulo.resumen || "—"}
                  </dd>
                </dl>
              ) : (
                <p className="mt-3 text-muted">
                  No se pudo cargar la información del artículo.
                </p>
              )}
            </section>

            <section className="mt-6 border border-line bg-panel p-5 sm:p-7">
              <h2 className="font-display text-xl font-bold">
                Versión a evaluar
              </h2>
              {asignacion.version ? (
                <dl className="mt-4 grid gap-x-6 gap-y-4 sm:grid-cols-[11rem_1fr]">
                  <dt className={etiqueta}>Versión</dt>
                  <dd>{textoVersion(asignacion.version)}</dd>
                  <dt className={etiqueta}>Archivo</dt>
                  <dd>{asignacion.version.nombre_archivo}</dd>
                  <dt className={etiqueta}>Plazo de evaluación</dt>
                  <dd>
                    {plazo
                      ? `${formatearFecha(plazo.fecha_inicio)} – ${formatearFecha(plazo.fecha_fin)}`
                      : "La conferencia aún no tiene plazo de evaluación configurado."}
                  </dd>
                  <dt className={etiqueta}>Mi evaluación</dt>
                  <dd>
                    {asignacion.ya_evaluo
                      ? "Ya registraste tu evaluación de esta versión."
                      : "Aún no la has registrado."}
                  </dd>
                </dl>
              ) : (
                <p className="mt-3 text-muted">
                  El artículo aún no tiene una versión para evaluar.
                </p>
              )}

              <div className="mt-6 flex flex-col gap-3 sm:flex-row">
                <button
                  type="button"
                  onClick={abrirPdf}
                  disabled={!asignacion.version || abriendoPdf}
                  className="btn min-h-11 rounded-full border-line bg-panel px-6 font-semibold text-fg disabled:opacity-60"
                >
                  {abriendoPdf ? "Abriendo PDF…" : "Abrir PDF en otra pestaña"}
                </button>
                {puedeEvaluar && (
                  <Link
                    to={rutaRegistrarEvaluacion(idArticulo)}
                    className="btn min-h-11 rounded-full border-brand bg-brand px-6 font-semibold text-brand-fg hover:border-brand-hover hover:bg-brand-hover"
                  >
                    Registrar evaluación
                  </Link>
                )}
              </div>
              {aceptada &&
                !asignacion.ya_evaluo &&
                plazo?.abierto === false && (
                  <p className="mt-3 text-sm font-semibold text-red-800">
                    El plazo de evaluación está cerrado.
                  </p>
                )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}
