import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Marca } from "../../components/Marca";
import { useAutenticacion } from "../../autenticacion/useAutenticacion";
import {
  consultarRevisionFinal,
  registrarRevisionFinal,
} from "../../evaluaciones/solicitudes";
import { formatearFecha } from "../../evaluaciones/utilidades";

const claseInsignia =
  "inline-flex items-center rounded-full px-3 py-1 text-xs font-bold";

function Insignia({ valor }) {
  let clases = "bg-soft text-fg";

  if (valor === "FAVORABLE") {
    clases = "bg-emerald-100 text-emerald-800";
  } else if (valor === "NO_FAVORABLE") {
    clases = "bg-red-100 text-red-800";
  }

  return (
    <span className={`${claseInsignia} ${clases}`}>{valor || "Pendiente"}</span>
  );
}

export function RevisionFinalArticulo() {
  const { idArticulo } = useParams();
  const { sesion } = useAutenticacion();

  const [resultado, establecerResultado] = useState({
    clave: "",
    datos: null,
    error: "",
  });

  const [intento, establecerIntento] = useState(0);
  const [decision, establecerDecision] = useState("");
  const [comentarios, establecerComentarios] = useState("");
  const [guardando, establecerGuardando] = useState(false);
  const [errorAccion, establecerErrorAccion] = useState("");
  const [mensajeExito, establecerMensajeExito] = useState("");

  const clave = `${idArticulo ?? ""}|${intento}`;
  const cargando = resultado.clave !== clave;
  const datos = cargando ? null : resultado.datos;
  const error = cargando ? "" : resultado.error;

  useEffect(() => {
    if (!idArticulo || !sesion?.tokenAcceso) return undefined;

    let activo = true;

    consultarRevisionFinal(sesion.tokenAcceso, sesion.rolActivo, idArticulo)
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
    establecerIntento((actual) => actual + 1);
    establecerErrorAccion("");
  }

  async function enviarRevision(evento) {
    evento.preventDefault();

    if (!decision) {
      establecerErrorAccion("Selecciona una decisión para continuar.");
      return;
    }

    establecerGuardando(true);
    establecerErrorAccion("");
    establecerMensajeExito("");

    try {
      const respuesta = await registrarRevisionFinal(
        sesion?.tokenAcceso,
        sesion?.rolActivo,
        idArticulo,
        {
          decision_aval: decision,
          comentarios: comentarios.trim(),
        },
      );

      establecerMensajeExito(respuesta.mensaje);
      establecerDecision("");
      establecerComentarios("");

      // Volver a consultar para mostrar el estado actualizado y el historial.
      establecerIntento((actual) => actual + 1);
    } catch (errorRegistro) {
      establecerErrorAccion(errorRegistro.message);
    } finally {
      establecerGuardando(false);
    }
  }

  const entrega = datos?.ultima_entrega;
  const plazo = datos?.plazo_revision_final;
  const avales = datos?.avales_finales ?? [];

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
            Cargando revisión final...
          </p>
        ) : !datos ? null : (
          <>
            <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight sm:text-4xl">
              {datos.articulo.titulo}
            </h1>

            <p className="mt-2 text-sm text-muted">
              Estado actual: {datos.articulo.estado}
            </p>

            {mensajeExito && (
              <p
                role="status"
                aria-live="polite"
                className="mt-6 border border-emerald-200 bg-emerald-50 p-3 text-sm font-semibold text-emerald-900"
              >
                {mensajeExito}
              </p>
            )}

            <section className="mt-6 border border-line bg-panel p-5 sm:p-7">
              <h2 className="font-display text-xl font-bold">
                Entrega final del artículo
              </h2>

              {!entrega ? (
                <p className="mt-3 text-sm text-muted">
                  Todavía no existe una entrega final registrada para este
                  artículo.
                </p>
              ) : (
                <>
                  <p className="mt-2 text-sm text-muted">
                    Entrega número {entrega.numero_entrega} ·{" "}
                    {formatearFecha(entrega.fecha_entrega)}
                  </p>

                  <div className="mt-5 grid gap-4 md:grid-cols-2">
                    <article className="border border-line p-4">
                      <h3 className="font-semibold">
                        Versión final del artículo
                      </h3>

                      <p className="mt-2 break-words text-sm text-muted">
                        {entrega.nombre_version_final || "Documento sin nombre"}
                      </p>

                      {entrega.url_version_final ? (
                        <a
                          href={entrega.url_version_final}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="mt-4 inline-flex rounded-full bg-[#02111B] px-5 py-2 text-sm font-semibold text-white transition hover:bg-[#162B3A]"
                        >
                          Visualizar PDF
                        </a>
                      ) : (
                        <p className="mt-3 text-sm text-red-700">
                          No fue posible obtener el PDF.
                        </p>
                      )}
                    </article>

                    <article className="border border-line p-4">
                      <h3 className="font-semibold">
                        Cesión de derechos firmada
                      </h3>

                      <p className="mt-2 break-words text-sm text-muted">
                        {entrega.nombre_cesion || "Documento sin nombre"}
                      </p>

                      {entrega.url_cesion_firmada ? (
                        <a
                          href={entrega.url_cesion_firmada}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="mt-4 inline-flex rounded-full bg-[#02111B] px-5 py-2 text-sm font-semibold text-white transition hover:bg-[#162B3A]"
                        >
                          Visualizar PDF
                        </a>
                      ) : (
                        <p className="mt-3 text-sm text-red-700">
                          No fue posible obtener el documento.
                        </p>
                      )}
                    </article>
                  </div>
                </>
              )}
            </section>

            <section className="mt-6 border border-line bg-panel p-5 sm:p-7">
              <h2 className="font-display text-xl font-bold">
                Plazo de revisión final
              </h2>

              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="text-sm font-semibold text-muted">
                    Fecha de inicio
                  </p>
                  <p className="mt-1">{formatearFecha(plazo?.fecha_inicio)}</p>
                </div>

                <div>
                  <p className="text-sm font-semibold text-muted">
                    Fecha límite
                  </p>
                  <p className="mt-1">{formatearFecha(plazo?.fecha_fin)}</p>
                </div>
              </div>

              <p className="mt-4">
                <Insignia
                  valor={plazo?.abierto ? "PLAZO ABIERTO" : "PLAZO CERRADO"}
                />
              </p>
            </section>

            <section className="mt-6 border border-line bg-panel p-5 sm:p-7">
              <h2 className="font-display text-xl font-bold">
                Registrar revisión final
              </h2>

              {!datos.puede_revisar ? (
                <p className="mt-3 text-sm text-muted">
                  Este artículo no se encuentra habilitado para registrar una
                  nueva revisión final.
                </p>
              ) : (
                <form onSubmit={enviarRevision} className="mt-5 space-y-5">
                  <div>
                    <label
                      htmlFor="decision-aval"
                      className="mb-2 block text-sm font-semibold"
                    >
                      Decisión
                    </label>

                    <select
                      id="decision-aval"
                      value={decision}
                      onChange={(evento) =>
                        establecerDecision(evento.target.value)
                      }
                      required
                      className="w-full rounded-lg border border-line bg-page px-3 py-3 text-sm"
                    >
                      <option value="">Selecciona una decisión</option>
                      <option value="FAVORABLE">Favorable</option>
                      <option value="NO_FAVORABLE">No favorable</option>
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="comentarios-revision"
                      className="mb-2 block text-sm font-semibold"
                    >
                      Comentarios
                    </label>

                    <textarea
                      id="comentarios-revision"
                      value={comentarios}
                      onChange={(evento) =>
                        establecerComentarios(evento.target.value)
                      }
                      rows={4}
                      className="w-full rounded-lg border border-line bg-page px-3 py-3 text-sm"
                      placeholder="Escribe los comentarios de la revisión (opcional)."
                    />
                  </div>

                  {errorAccion && (
                    <p
                      role="alert"
                      className="text-sm font-semibold text-red-700"
                    >
                      {errorAccion}
                    </p>
                  )}

                  <button
                    type="submit"
                    disabled={guardando || !decision}
                    className="btn btn-primary rounded-full px-6 py-3 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {guardando ? "Registrando..." : "Registrar revisión"}
                  </button>
                </form>
              )}

              {!datos.puede_revisar && errorAccion && (
                <p role="alert" className="mt-3 text-sm text-red-700">
                  {errorAccion}
                </p>
              )}
            </section>

            <section className="mt-6 border border-line bg-panel p-5 sm:p-7">
              <h2 className="font-display text-xl font-bold">
                Historial de revisiones finales
              </h2>

              {avales.length === 0 ? (
                <p className="mt-3 text-sm text-muted">
                  Todavía no hay decisiones de revisión final registradas.
                </p>
              ) : (
                <div className="mt-4 space-y-4">
                  {avales.map((aval) => (
                    <article
                      key={aval.id_aval}
                      className="border border-line p-4"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <h3 className="font-semibold">{aval.revisor}</h3>
                        <Insignia valor={aval.decision_aval} />
                      </div>

                      <p className="mt-2 text-xs text-muted">
                        {formatearFecha(aval.fecha_aval)}
                      </p>

                      <p className="mt-3 whitespace-pre-wrap text-sm">
                        {aval.comentarios || "Sin comentarios."}
                      </p>
                    </article>
                  ))}
                </div>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}
