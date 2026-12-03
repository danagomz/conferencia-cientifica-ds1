// SDGC-212 (HU-016, CA-106): el evaluador consulta los artículos que le asignaron y los que aceptó evaluar.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Marca } from "../../components/Marca";
import { useAutenticacion } from "../../autenticacion/useAutenticacion";
import {
  ESTADO_ACEPTADA,
  ESTADO_ASIGNADA,
  aceptarEvaluacion,
  listarMisAsignaciones,
} from "../../evaluaciones/solicitudes";
import {
  formatearFecha,
  rutaDetalleAsignacion,
  textoVersion,
} from "../../evaluaciones/utilidades";

const FILTROS = [
  { valor: "", texto: "Todos" },
  { valor: ESTADO_ASIGNADA, texto: "Por aceptar" },
  { valor: ESTADO_ACEPTADA, texto: "Aceptados" },
];

const insignia = "inline-flex px-2 py-1 text-xs font-bold";

function InsigniaAsignacion({ estado }) {
  return estado === ESTADO_ACEPTADA ? (
    <span className={`${insignia} bg-emerald-100 text-emerald-800`}>
      Aceptada
    </span>
  ) : (
    <span className={`${insignia} bg-amber-100 text-amber-800`}>
      Por aceptar
    </span>
  );
}

function InsigniaEvaluacion({ asignacion }) {
  if (asignacion.estado_asignacion !== ESTADO_ACEPTADA) {
    return <span className="text-muted">—</span>;
  }
  return asignacion.ya_evaluo ? (
    <span className={`${insignia} bg-sky-100 text-sky-800`}>Ya evaluado</span>
  ) : (
    <span className={`${insignia} bg-slate-200 text-slate-700`}>Pendiente</span>
  );
}

function TextoPlazo({ plazo }) {
  if (!plazo) return <span className="text-muted">Sin plazo configurado</span>;
  return (
    <div>
      <p>{formatearFecha(plazo.fecha_fin)}</p>
      <span
        className={`${insignia} mt-1 ${plazo.abierto ? "bg-emerald-100 text-emerald-800" : "bg-red-100 text-red-800"}`}
      >
        {plazo.abierto ? "Abierto" : "Cerrado"}
      </span>
    </div>
  );
}

export function MisAsignaciones() {
  const { sesion } = useAutenticacion();
  const [filtro, establecerFiltro] = useState("");
  const [resultado, establecerResultado] = useState({
    clave: "",
    asignaciones: [],
    error: "",
  });
  const [errorAccion, establecerErrorAccion] = useState("");
  const [mensajeExito, establecerMensajeExito] = useState("");
  const [aceptando, establecerAceptando] = useState(null);
  const [intento, establecerIntento] = useState(0);

  // «Cargando» se deduce: la petición vigente aún no tiene resultado guardado.
  // Así el efecto solo llama a setState cuando responde el servidor, nunca de forma síncrona.
  const clave = `${filtro}|${intento}`;
  const cargando = resultado.clave !== clave;
  const asignaciones = resultado.asignaciones;
  const error = errorAccion || (cargando ? "" : resultado.error);

  useEffect(() => {
    let activo = true;
    listarMisAsignaciones(sesion.tokenAcceso, sesion.rolActivo, filtro)
      .then((datos) => {
        if (activo)
          establecerResultado({ clave, asignaciones: datos, error: "" });
      })
      .catch((errorCarga) => {
        if (activo)
          establecerResultado({
            clave,
            asignaciones: [],
            error: errorCarga.message,
          });
      });
    return () => {
      activo = false;
    };
  }, [clave, filtro, sesion.tokenAcceso, sesion.rolActivo]);

  async function aceptar(asignacion) {
    establecerAceptando(asignacion.id_asignacion);
    establecerErrorAccion("");
    establecerMensajeExito("");
    try {
      await aceptarEvaluacion(
        sesion.tokenAcceso,
        sesion.rolActivo,
        asignacion.articulo.id,
      );
      establecerMensajeExito(
        `Aceptaste evaluar «${asignacion.articulo.titulo}».`,
      );
      // Se vuelve a pedir la lista: si el filtro es «Por aceptar», la fila sale sola.
      establecerIntento((valor) => valor + 1);
    } catch (errorAceptar) {
      establecerErrorAccion(errorAceptar.message);
    } finally {
      establecerAceptando(null);
    }
  }

  return (
    <div className="min-h-dvh bg-page font-sans text-fg">
      <header className="border-b border-line bg-panel">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-4 sm:px-8">
          <Marca compacta />
          <div className="flex items-center gap-4 text-sm">
            <span className="hidden text-muted sm:inline">
              {sesion.usuario.nombre}
            </span>
            <Link
              to="/comite"
              className="rounded-full border border-line px-4 py-2 font-semibold transition hover:bg-[#E6E49F]/35 hover:text-[#02111B]"
            >
              Volver al panel
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-5 py-8 sm:px-8 sm:py-12">
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-highlight">
          Evaluación de artículos
        </p>
        <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight sm:text-5xl">
          Artículos por evaluar
        </h1>
        <p className="mt-3 max-w-3xl leading-relaxed text-muted">
          Aquí ves los artículos que te asignaron. Acepta la asignación para
          consultar el artículo y su PDF.
        </p>

        {error && (
          <div
            role="alert"
            className="mt-6 flex items-start gap-3 border border-red-200 bg-red-50 p-4 text-red-900"
          >
            <p className="min-w-0 flex-1 font-semibold">{error}</p>
            <button
              type="button"
              onClick={() => {
                establecerErrorAccion("");
                establecerIntento((valor) => valor + 1);
              }}
              className="btn btn-sm rounded-full border-red-300 bg-transparent text-red-900"
            >
              Reintentar
            </button>
          </div>
        )}
        {mensajeExito && (
          <div
            role="status"
            aria-live="polite"
            className="mt-6 flex items-start gap-3 border border-emerald-200 bg-emerald-50 p-4 text-emerald-900"
          >
            <p className="min-w-0 flex-1">{mensajeExito}</p>
            <button
              type="button"
              onClick={() => establecerMensajeExito("")}
              aria-label="Cerrar mensaje"
              className="text-xl leading-none"
            >
              ×
            </button>
          </div>
        )}

        <div
          role="group"
          aria-label="Filtrar por estado de la asignación"
          className="mt-8 flex flex-wrap gap-2"
        >
          {FILTROS.map((opcion) => (
            <button
              key={opcion.valor || "todos"}
              type="button"
              onClick={() => establecerFiltro(opcion.valor)}
              aria-pressed={filtro === opcion.valor}
              className={`rounded-full border px-4 py-2 text-sm font-semibold transition ${
                filtro === opcion.valor
                  ? "border-brand bg-brand text-brand-fg"
                  : "border-line bg-panel hover:bg-[#E6E49F]/35"
              }`}
            >
              {opcion.texto}
            </button>
          ))}
        </div>

        <section className="mt-4 border border-line bg-panel">
          {cargando ? (
            <p role="status" className="p-5 text-muted">
              Cargando tus asignaciones…
            </p>
          ) : asignaciones.length === 0 ? (
            <p className="p-5 text-muted">
              {filtro === ""
                ? "Aún no tienes artículos asignados."
                : "No tienes artículos en este estado."}
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[44rem] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-muted">
                    <th className="p-3 font-semibold">Artículo</th>
                    <th className="p-3 font-semibold">Versión</th>
                    <th className="p-3 font-semibold">Plazo de evaluación</th>
                    <th className="p-3 font-semibold">Asignación</th>
                    <th className="p-3 font-semibold">Mi evaluación</th>
                    <th className="p-3 font-semibold">
                      <span className="sr-only">Acciones</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {asignaciones.map((asignacion) => {
                    const aceptada =
                      asignacion.estado_asignacion === ESTADO_ACEPTADA;
                    return (
                      <tr
                        key={asignacion.id_asignacion}
                        className="border-b border-line last:border-b-0"
                      >
                        <td className="p-3 font-semibold">
                          {aceptada ? (
                            <Link
                              to={rutaDetalleAsignacion(asignacion.articulo.id)}
                              className="text-brand underline underline-offset-2"
                            >
                              {asignacion.articulo.titulo}
                            </Link>
                          ) : (
                            asignacion.articulo.titulo
                          )}
                        </td>
                        <td className="p-3">
                          {textoVersion(asignacion.version)}
                        </td>
                        <td className="p-3">
                          <TextoPlazo plazo={asignacion.plazo_evaluacion} />
                        </td>
                        <td className="p-3">
                          <InsigniaAsignacion
                            estado={asignacion.estado_asignacion}
                          />
                        </td>
                        <td className="p-3">
                          <InsigniaEvaluacion asignacion={asignacion} />
                        </td>
                        <td className="p-3 text-right">
                          {aceptada ? (
                            <Link
                              to={rutaDetalleAsignacion(asignacion.articulo.id)}
                              className="btn btn-sm rounded-full border-line bg-panel text-fg"
                            >
                              Ver artículo
                            </Link>
                          ) : (
                            <button
                              type="button"
                              onClick={() => aceptar(asignacion)}
                              disabled={aceptando !== null}
                              className="btn btn-sm rounded-full border-brand bg-brand font-semibold text-brand-fg hover:border-brand-hover hover:bg-brand-hover disabled:opacity-60"
                            >
                              {aceptando === asignacion.id_asignacion
                                ? "Aceptando…"
                                : "Aceptar evaluar"}
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
