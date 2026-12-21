import { useEffect, useState } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { Marca } from "../../components/Marca";
import { infoEstado } from "../../articulos/estados";
import {
  listarArticulos,
  obtenerCriteriosFiltrado,
  listarArticulosPropios,
  consultarDeshabilitacionArticulo,
  deshabilitarArticulo,
} from "../../articulos/solicitudes";
import { useAutenticacion } from "../../autenticacion/useAutenticacion";
import { ROLES_DISPONIBLES } from "../../autenticacion/roles";
import { DetalleArticuloModal } from "./DetalleArticuloModal";

const MODOS = {
  todos: {
    seccion: "Gestión",
    etiqueta: "Comité o Administrador",
    titulo: "Artículos postulados",
    descripcion:
      "Consulta las propuestas recibidas y el estado de cada artículo.",
    conFiltros: true,
    conAutor: true,
  },
  propios: {
    seccion: "Mi espacio",
    etiqueta: "Autor",
    titulo: "Mis artículos",
    descripcion: "Consulta tus propuestas y en qué etapa va cada una.",
    conFiltros: false,
    conAutor: false,
  },
};

const COLUMNAS_CON_AUTOR =
  "lg:grid-cols-[minmax(240px,1.5fr)_150px_185px_115px_135px]";
const COLUMNAS_SIN_AUTOR =
  "lg:grid-cols-[minmax(220px,1.4fr)_175px_115px_135px_235px]";

function formatearFecha(valor) {
  const fecha = new Date(valor.length === 10 ? `${valor}T00:00:00` : valor);
  return fecha.toLocaleDateString("es-CO", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

function FilasEsqueleto({ columnas, conAutor, conAcciones }) {
  return (
    <div role="status" className="divide-y divide-line bg-panel">
      <span className="sr-only">Cargando artículos…</span>
      {Array.from({ length: 5 }, (_, i) => (
        <div
          key={i}
          aria-hidden="true"
          className={`grid grid-cols-1 gap-3 px-6 py-4 sm:items-center sm:gap-4 ${columnas}`}
        >
          <div className="h-4 w-4/5 animate-pulse rounded bg-soft" />
          {conAutor && (
            <div className="h-4 w-24 animate-pulse rounded bg-soft" />
          )}
          <div className="h-5 w-36 animate-pulse rounded bg-soft" />
          <div className="h-4 w-20 animate-pulse rounded bg-soft" />
          <div className="h-5 w-20 animate-pulse rounded bg-soft" />
          {conAcciones && (
            <div className="h-7 w-24 animate-pulse rounded bg-soft" />
          )}
        </div>
      ))}
    </div>
  );
}

function EstadoVacio() {
  return (
    <div className="flex flex-col items-center gap-2 bg-panel px-6 py-16 text-center">
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        fill="none"
        className="h-10 w-10 text-fg"
      >
        <path
          d="M7 3h7l5 5v13H7z M14 3v5h5 M10 13h6 M10 17h6"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <p className="text-sm font-semibold text-fg">
        No hay artículos registrados
      </p>
      <p className="max-w-xs text-xs text-muted">
        Las propuestas que se reciban aparecerán en este listado.
      </p>
    </div>
  );
}

function EstadoVacioAutor() {
  return (
    <div
      role="status"
      className="flex flex-col items-center gap-2 bg-panel px-6 py-16 text-center"
    >
      <p className="text-sm font-semibold text-fg">
        Todavía no tienes artículos registrados
      </p>
      <p className="max-w-xs text-xs text-muted">
        Cuando registres una propuesta, aparecerá aquí con su estado.
      </p>
      <Link
        to="/autor/articulos/nuevo"
        className="mt-3 inline-flex min-h-9 items-center rounded-md bg-brand px-4 py-2 text-xs font-semibold text-brand-fg transition-colors hover:bg-brand-hover"
      >
        Registrar un artículo
      </Link>
    </div>
  );
}

function EstadoSinCoincidencias() {
  return (
    <div
      role="status"
      className="flex flex-col items-center gap-2 bg-panel px-6 py-16 text-center"
    >
      <p className="text-sm font-semibold text-fg">
        No se encontraron artículos con esos filtros
      </p>

      <p className="max-w-xs text-xs text-muted">
        Cambia los criterios o utiliza el botón “Limpiar filtros”.
      </p>
    </div>
  );
}

function ListadoArticulos({ modo = "todos" }) {
  const config = MODOS[modo] ?? MODOS.todos;
  const columnas = config.conAutor ? COLUMNAS_CON_AUTOR : COLUMNAS_SIN_AUTOR;
  const { sesion } = useAutenticacion();

  const ubicacion = useLocation();
  const [parametros, establecerParametros] = useSearchParams();
  const idDetalle = parametros.get("detalle");

  const rutaInicioRol = sesion?.rolActivo
    ? ROLES_DISPONIBLES[sesion.rolActivo]?.rutaInicio
    : null;

  const [articulos, setArticulos] = useState([]);
  const [cargando, setCargando] = useState(true);

  const [error, setError] = useState("");
  const [intento, setIntento] = useState(0);

  const [lineaSeleccionada, setLineaSeleccionada] = useState("");
  const [estadoSeleccionado, setEstadoSeleccionado] = useState("");
  const [sinEvaluadores, setSinEvaluadores] = useState(false);
  const [criterios, setCriterios] = useState({ lineas: [], estados: [] });
  const [lineaExpandida, setLineaExpandida] = useState(null);
  const [articuloParaDeshabilitar, setArticuloParaDeshabilitar] =
    useState(null);
  const [consultaDeshabilitacion, setConsultaDeshabilitacion] = useState(null);
  const [cargandoDeshabilitacion, setCargandoDeshabilitacion] = useState(false);
  const [procesandoDeshabilitacion, setProcesandoDeshabilitacion] =
    useState(false);
  const [errorDeshabilitacion, setErrorDeshabilitacion] = useState("");
  const [resultadoDeshabilitacion, setResultadoDeshabilitacion] =
    useState("");
  const [mensajeOperacion, setMensajeOperacion] = useState(null);

  useEffect(() => {
    let activo = true;

    const solicitud =
      modo === "propios"
        ? listarArticulosPropios(
            sesion?.tokenAcceso,
            sesion?.rolActivo,
          )
        : listarArticulos(sesion?.tokenAcceso, {
            idLinea: lineaSeleccionada,
            estado: estadoSeleccionado,
            sinEvaluadores,
            modo,
          });

    solicitud

      .then((datos) => {
        if (activo) setArticulos(datos);
      })
      .catch((error) => {
        if (activo) {
          setError(
            error instanceof Error
              ? error.message
              : "No se pudo cargar el listado. Intenta de nuevo.",
          );
        }
      })
      .finally(() => {
        if (activo) setCargando(false);
      });

    return () => {
      activo = false;
    };
  }, [
    intento,
    sesion?.tokenAcceso,
    lineaSeleccionada,
    estadoSeleccionado,
    sinEvaluadores,
    modo,
    sesion?.rolActivo,
  ]);

  useEffect(() => {
    if (!config.conFiltros) return undefined;

    let activo = true;

    obtenerCriteriosFiltrado(sesion?.tokenAcceso)
      .then((datos) => {
        if (activo) setCriterios(datos);
      })
      .catch(() => {
        // Si falla, el listado sigue funcionando y los filtros quedan en "todos".
      });

    return () => {
      activo = false;
    };
  }, [sesion?.tokenAcceso, modo, config.conFiltros]);

  function cerrarDetalle() {
    const nuevosParametros = new URLSearchParams(parametros);
    nuevosParametros.delete("detalle");
    establecerParametros(nuevosParametros);
  }

  function reintentar() {
    setError("");
    setCargando(true);
    setIntento((n) => n + 1);
  }

  async function prepararDeshabilitacion(articulo) {
    setMensajeOperacion(null);
    setArticuloParaDeshabilitar(articulo);
    setConsultaDeshabilitacion(null);
    setErrorDeshabilitacion("");
    setResultadoDeshabilitacion("");
    setCargandoDeshabilitacion(true);

    try {
      const datos = await consultarDeshabilitacionArticulo(
        sesion?.tokenAcceso,
        articulo.id,
        sesion?.rolActivo,
      );
      setConsultaDeshabilitacion(datos);
    } catch (errorConsulta) {
      setErrorDeshabilitacion(
        errorConsulta instanceof Error
          ? errorConsulta.message
          : "No se pudo consultar la disponibilidad para deshabilitar el artículo.",
      );
    } finally {
      setCargandoDeshabilitacion(false);
    }
  }

  function cerrarDeshabilitacion() {
    if (cargandoDeshabilitacion || procesandoDeshabilitacion) return;
    setArticuloParaDeshabilitar(null);
    setConsultaDeshabilitacion(null);
    setErrorDeshabilitacion("");
    setResultadoDeshabilitacion("");
  }

  async function confirmarDeshabilitacion() {
    if (
      !articuloParaDeshabilitar ||
      !consultaDeshabilitacion?.puede_deshabilitar ||
      procesandoDeshabilitacion
    ) {
      return;
    }

    setErrorDeshabilitacion("");
    setProcesandoDeshabilitacion(true);
    try {
      const resultado = await deshabilitarArticulo(
        sesion?.tokenAcceso,
        articuloParaDeshabilitar.id,
        sesion?.rolActivo,
      );
      setResultadoDeshabilitacion(resultado.mensaje);
      setMensajeOperacion({ tipo: "exito", texto: resultado.mensaje });
      setArticulos((actuales) =>
        actuales.filter(
          (articulo) => articulo.id !== articuloParaDeshabilitar.id,
        ),
      );
    } catch (errorOperacion) {
      const mensaje =
        errorOperacion instanceof Error
          ? errorOperacion.message
          : "No se pudo deshabilitar el artículo.";
      const estadoHttp = errorOperacion?.status;
      const bloqueado = estadoHttp === 403 || estadoHttp === 409;

      setErrorDeshabilitacion(mensaje);
      setMensajeOperacion({
        tipo: bloqueado ? "bloqueo" : "error",
        texto: mensaje,
      });

      if (estadoHttp === 409) {
        setConsultaDeshabilitacion((actual) => ({
          ...actual,
          puede_deshabilitar: false,
          mensaje,
        }));
        setArticulos((actuales) =>
          actuales.filter(
            (articulo) => articulo.id !== articuloParaDeshabilitar.id,
          ),
        );
      }

      if (estadoHttp === 409 || !estadoHttp || estadoHttp >= 500) {
        setCargando(true);
        setError("");
        setIntento((actual) => actual + 1);
      }
    } finally {
      setProcesandoDeshabilitacion(false);
    }
  }

  const total = articulos.length;
  const hayFiltrosActivos =
    config.conFiltros &&
    Boolean(lineaSeleccionada || estadoSeleccionado || sinEvaluadores);

  function limpiarFiltros() {
    setCargando(true);
    setError("");
    setLineaSeleccionada("");
    setEstadoSeleccionado("");
    setSinEvaluadores(false);
  }

  return (
    <div className="relative min-h-screen bg-page font-sans text-fg antialiased selection:bg-brand selection:text-brand-fg">
      <div className="fixed inset-x-0 top-0 z-50 h-1 bg-gradient-to-r from-brand via-highlight to-brand" />

      <div className="pointer-events-none fixed inset-0 -z-10 bg-[radial-gradient(ellipse_at_top,var(--color-soft)_0%,transparent_60%)] opacity-60" />

      <header className="sticky top-1 z-40 border-b border-line bg-panel/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
          <Marca compacta />

          <div className="hidden items-center gap-2 text-xs text-muted sm:flex">
            <span className="relative flex h-2 w-2">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-brand opacity-40" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-brand" />
            </span>
            <span className="font-medium text-fg">Artículos</span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-10">
        <nav className="mb-6 flex items-center gap-2 text-xs text-muted">
          <svg
            aria-hidden="true"
            viewBox="0 0 16 16"
            fill="none"
            className="h-3.5 w-3.5 shrink-0 text-muted"
          >
            <path
              d="M2 5.5A1.5 1.5 0 0 1 3.5 4h3l1.5 1.5h5A1.5 1.5 0 0 1 14.5 7v5.5A1.5 1.5 0 0 1 13 14H3.5A1.5 1.5 0 0 1 2 12.5v-7z"
              stroke="currentColor"
              strokeWidth="1.4"
              strokeLinejoin="round"
            />
          </svg>

          {rutaInicioRol ? (
            <Link
              to={rutaInicioRol}
              className="group inline-flex items-center rounded-md px-2 py-1 -mx-2 text-muted transition-all duration-200 hover:bg-surface-hover hover:text-fg hover:underline hover:underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {config.seccion}
              <svg
                aria-hidden="true"
                viewBox="0 0 16 16"
                fill="none"
                className="ml-1 h-3 w-3 opacity-0 -translate-x-1 transition-all duration-200 group-hover:translate-x-0 group-hover:opacity-100"
              >
                <path
                  d="M10 3L5 8l5 5"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </Link>
          ) : (
            <span>{config.seccion}</span>
          )}

          <svg
            aria-hidden="true"
            viewBox="0 0 16 16"
            fill="none"
            className="h-3 w-3 shrink-0 text-line"
          >
            <path
              d="M6 4l4 4-4 4"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>

          <span className="font-semibold text-fg">Artículos</span>
        </nav>
        <section className="mb-8">
          <p className="text-xs font-bold uppercase tracking-widest text-brand">
            {config.etiqueta}
          </p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-brand">
            {config.titulo}
          </h1>
          <div className="mt-3 h-1 w-12 rounded-full bg-brand" />
          <p className="mt-3 max-w-2xl text-sm text-muted">
            {config.descripcion}
          </p>
        </section>
        <section className="overflow-hidden bg-panel shadow-md">
          <div className="h-1 w-full bg-gradient-to-r from-brand via-highlight to-brand" />

          {mensajeOperacion && (
            <div
              role={mensajeOperacion.tipo === "exito" ? "status" : "alert"}
              className={`flex items-start justify-between gap-4 border-b px-5 py-4 text-sm ${
                mensajeOperacion.tipo === "exito"
                  ? "border-emerald-300 bg-emerald-50 text-emerald-950"
                  : mensajeOperacion.tipo === "bloqueo"
                    ? "border-amber-300 bg-amber-50 text-amber-950"
                    : "border-red-300 bg-red-50 text-red-950"
              }`}
            >
              <p>{mensajeOperacion.texto}</p>
              <button
                type="button"
                onClick={() => setMensajeOperacion(null)}
                aria-label="Cerrar mensaje"
                className="shrink-0 rounded px-2 py-1 font-bold transition-colors hover:bg-black/5"
              >
                ×
              </button>
            </div>
          )}

          {config.conFiltros && (
            <div className="grid gap-4 border-b-2 border-line bg-soft/40 px-4 py-5 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end sm:px-6">
              <div>
                <label
                  htmlFor="filtro-linea"
                  className="mb-2 block text-xs font-bold uppercase tracking-wider text-fg"
                >
                  Línea temática
                </label>

                <select
                  id="filtro-linea"
                  value={lineaSeleccionada}
                  onChange={(evento) =>
                    setLineaSeleccionada(evento.target.value)
                  }
                  className="select select-bordered min-h-12 w-full rounded-sm border-2 border-highlight bg-panel px-4 text-sm font-medium text-fg shadow-sm outline-none focus:border-brand focus:outline-none focus:ring-4 focus:ring-highlight/25"
                >
                  <option value="">Todas las líneas</option>

                  {criterios.lineas.map((linea) => (
                    <option key={linea.valor} value={linea.valor}>
                      {linea.etiqueta}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label
                  htmlFor="filtro-estado"
                  className="mb-2 block text-xs font-bold uppercase tracking-wider text-fg"
                >
                  Estado
                </label>

                <select
                  id="filtro-estado"
                  value={estadoSeleccionado}
                  onChange={(evento) =>
                    setEstadoSeleccionado(evento.target.value)
                  }
                  className="select select-bordered min-h-12 w-full rounded-none border-2 border-highlight bg-panel px-4 text-sm font-medium text-fg shadow-sm outline-none focus:border-brand focus:outline-none focus:ring-4 focus:ring-highlight/25"
                >
                  <option value="">Todos los estados</option>

                  {criterios.estados.map((estadoFiltro) => (
                    <option key={estadoFiltro.valor} value={estadoFiltro.valor}>
                      {infoEstado(estadoFiltro.valor).etiqueta}
                    </option>
                  ))}
                </select>
              </div>

              {sesion?.rolActivo === "COMITE" && (
                <label className="flex min-h-12 cursor-pointer items-center gap-3 border-2 border-highlight bg-panel px-4 text-sm font-semibold text-fg">
                  <input
                    type="checkbox"
                    checked={sinEvaluadores}
                    onChange={(evento) =>
                      setSinEvaluadores(evento.target.checked)
                    }
                    className="checkbox checkbox-sm rounded-none border-highlight"
                  />
                  Sin evaluadores
                </label>
              )}

              <button
                type="button"
                onClick={limpiarFiltros}
                disabled={!hayFiltrosActivos}
                className="btn btn-outline min-h-12 rounded-none border-2 border-highlight bg-panel px-5 text-sm font-bold text-brand shadow-sm transition hover:border-brand hover:bg-brand hover:text-brand-fg disabled:cursor-not-allowed disabled:border-line disabled:bg-soft disabled:text-muted disabled:opacity-60"
              >
                Limpiar filtros
              </button>
            </div>
          )}

          <div
            className={`hidden gap-4 border-b border-line bg-panel px-6 py-3 text-[11px] font-bold uppercase tracking-wider text-muted lg:grid ${columnas}`}
          >
            <span>Título</span>
            {config.conAutor && <span>Autor</span>}
            <span>Línea Temática</span>
            <span>Fecha</span>
            <span>Estado</span>
            {modo === "propios" && <span>Acciones</span>}
          </div>

          {cargando ? (
            <FilasEsqueleto
              columnas={columnas}
              conAutor={config.conAutor}
              conAcciones={modo === "propios"}
            />
          ) : error ? (
            <div
              role="alert"
              className="flex flex-col items-center gap-3 bg-panel px-6 py-12 text-center"
            >
              <p className="text-sm font-medium text-fg">{error}</p>

              <button
                type="button"
                onClick={reintentar}
                className="rounded-md border border-line px-4 py-2 text-xs font-semibold transition-colors hover:bg-soft"
              >
                Reintentar
              </button>
            </div>
          ) : total === 0 && !hayFiltrosActivos ? (
            modo === "propios" ? (
              <EstadoVacioAutor />
            ) : (
              <EstadoVacio />
            )
          ) : total === 0 ? (
            <EstadoSinCoincidencias />
          ) : (
            <div className="divide-y divide-line bg-panel">
              {articulos.map((art) => {
                const estado = infoEstado(art.estado);
                const nombres = art.autores.map((autor) => autor.nombre);
                const autores =
                  nombres.length > 1
                    ? `${nombres[0]} +${nombres.length - 1}`
                    : (nombres[0] ?? "");

                const correoActual = sesion?.usuario?.correo
                  ?.trim()
                  .toLowerCase();

                const esAutorDelArticulo = art.autores.some(
                  (autor) =>
                    autor.email?.trim().toLowerCase() === correoActual,
                );
                const coautores = art.autores.filter(
                  (autor) => autor.email?.toLowerCase() !== correoActual,
                );

                return (
                  <div
                    key={art.id}
                    className={`group relative grid cursor-pointer grid-cols-1 gap-3 px-6 py-4 transition-colors hover:bg-soft/50 focus-within:bg-soft/50 lg:items-center lg:gap-4 ${columnas}`}
                  >
                    <div className="min-w-0">
                      <Link
                        to={`${ubicacion.pathname}?detalle=${art.id}`}
                        aria-label={`Consultar detalle de ${art.titulo}`}
                        title={`Consultar detalle de ${art.titulo}`}
                        className="block min-w-0 text-sm font-semibold text-fg outline-none transition-colors after:absolute after:inset-0 group-hover:text-highlight focus-visible:after:ring-2 focus-visible:after:ring-inset focus-visible:after:ring-highlight lg:truncate"
                      >
                        {art.titulo}
                      </Link>
                      {sesion?.rolActivo === "COMITE" && (
                        <div className="mt-2.5 flex flex-wrap items-center gap-2">
                          <Link
                            to={`/comite/evaluaciones/${art.id}`}
                            onClick={(evento) => evento.stopPropagation()}
                            className="relative z-20 inline-flex min-h-8 items-center whitespace-nowrap rounded-full border border-highlight bg-panel px-3.5 py-1 text-xs font-bold text-brand transition-colors hover:border-brand hover:bg-brand hover:text-brand-fg"
                          >
                            Ver asignación
                          </Link>
                          <Link
                            to={`/gestion/evaluadores/asignar/${art.id}`}
                            onClick={(evento) => evento.stopPropagation()}
                            className="relative z-20 inline-flex min-h-8 items-center whitespace-nowrap rounded-full border border-highlight bg-panel px-3.5 py-1 text-xs font-bold text-brand transition-colors hover:border-brand hover:bg-brand hover:text-brand-fg"
                          >
                            {art.evaluadores_asignados === 0
                              ? "Asignar evaluadores"
                              : art.evaluadores_asignados < 3
                                ? "Completar evaluadores"
                                : "Ver evaluadores asignados"}
                          </Link>

                          <Link
                            to={`/comite/articulos/${art.id}/evaluaciones`}
                            onClick={(evento) => evento.stopPropagation()}
                            className="relative z-20 inline-flex min-h-8 items-center whitespace-nowrap rounded-full border border-highlight bg-panel px-3.5 py-1 text-xs font-bold text-brand transition-colors hover:border-brand hover:bg-brand hover:text-brand-fg"
                          >
                            Revisar evaluaciones y avales
                          </Link>
                          {art.estado === "CON AVAL PARA PRESENTACIÓN" && (
                            <Link
                              to={`/comite/articulos/${art.id}/revision-final`}
                              onClick={(evento) => evento.stopPropagation()}
                              className="relative z-20 inline-flex min-h-8 items-center whitespace-nowrap rounded-full border border-highlight bg-panel px-3.5 py-1 text-xs font-bold text-brand transition-colors hover:border-brand hover:bg-brand hover:text-brand-fg"
                            >
                              Revisión final de publicación
                            </Link>
                          )}

                          {art.estado === "CON AVAL PARA PUBLICACIÓN" && (
                            <Link
                              to={`${ubicacion.pathname}?detalle=${art.id}`}
                              onClick={(evento) => evento.stopPropagation()}
                              className="relative z-20 inline-flex min-h-8 items-center whitespace-nowrap rounded-full border border-black-300 bg-blue-50 px-3.5 py-1 text-xs font-bold text-blue-900 transition-colors hover:bg-blue-100"
                            >
                              Ver resultado de publicación
                            </Link>
                          )}
                          {!esAutorDelArticulo && Boolean(correoActual) && (
                            <button
                              type="button"
                              onClick={(evento) => {
                                evento.stopPropagation();
                                prepararDeshabilitacion(art);
                              }}
                              className="relative z-20 inline-flex min-h-8 items-center whitespace-nowrap rounded-full border border-red-300 bg-panel px-3.5 py-1 text-xs font-bold text-red-800 transition-colors hover:bg-red-800 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-700"
                            >
                              Deshabilitar artículo
                            </button>
                          )}
                          {art.evaluadores_asignados !== undefined && (
                            <span className="inline-flex w-fit items-center whitespace-nowrap text-xs font-semibold text-muted">
                              {art.evaluadores_asignados}/3 evaluadores
                            </span>
                          )}
                        </div>
                      )}
                      {!config.conAutor && coautores.length > 0 && (
                        <p className="mt-1 text-xs text-muted lg:truncate">
                          Coautores:{" "}
                          {coautores.map((autor) => autor.nombre).join(", ")}
                        </p>
                      )}
                    </div>

                    {config.conAutor && (
                      <span className="text-sm text-muted">
                        <span className="font-semibold text-fg lg:hidden">
                          Autor:{" "}
                        </span>
                        {autores}
                      </span>
                    )}

                    <div className="relative min-w-0">
                      <button
                        type="button"
                        onClick={(evento) => {
                          evento.stopPropagation();
                          setLineaExpandida((actual) =>
                            actual === art.id ? null : art.id,
                          );
                        }}
                        title={art.linea}
                        aria-label={`Ver línea temática completa: ${art.linea}`}
                        aria-expanded={lineaExpandida === art.id}
                        className="relative z-10 inline-flex max-w-full items-center rounded-full border border-line bg-soft/40 px-2.5 py-1 text-xs font-medium text-fg transition-colors hover:border-highlight hover:bg-panel focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-highlight/40"
                      >
                        <span className="block max-w-40 truncate lg:max-w-[175px]">
                          {art.linea}
                        </span>
                      </button>
                      {lineaExpandida === art.id && (
                        <span
                          role="tooltip"
                          className="absolute left-0 top-full z-30 mt-2 w-max max-w-[min(18rem,calc(100vw-3rem))] rounded-lg border border-line bg-panel px-3 py-2 text-xs font-medium leading-5 text-fg shadow-lg"
                        >
                          {art.linea}
                        </span>
                      )}
                    </div>

                    <span className="text-xs tabular-nums text-muted">
                      <span className="font-semibold text-fg lg:hidden">
                        Fecha:{" "}
                      </span>
                      {formatearFecha(art.fecha)}
                    </span>

                    <div className="min-w-0">
                      <span
                        className={`inline-flex max-w-full items-center whitespace-normal break-words border-y border-r border-l-6 px-2 py-0.5 text-left text-[10px] font-bold uppercase leading-tight tracking-wider ${estado.clases}`}
                      >
                        {estado.etiqueta}
                      </span>
                    </div>

                    {modo === "propios" && (
                      <div className="relative z-10 flex flex-wrap gap-2">
                        <Link
                          to={`/autor/articulos/${art.id}/editar`}
                          aria-label={`Editar el artículo ${art.titulo}`}
                          className="inline-flex min-h-8 items-center whitespace-nowrap rounded-full border border-highlight bg-panel px-3.5 py-1 text-xs font-bold text-brand transition-colors hover:border-brand hover:bg-brand hover:text-brand-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-highlight"
                        >
                          Editar
                        </Link>
                        <Link
                          to={`/autor/articulos/${art.id}/versiones`}
                          aria-label={`Gestionar versiones de ${art.titulo}`}
                          className="inline-flex min-h-8 items-center whitespace-nowrap rounded-full border border-highlight bg-panel px-3.5 py-1 text-xs font-bold text-brand transition-colors hover:border-brand hover:bg-brand hover:text-brand-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-highlight"
                        >
                          Gestionar versiones
                        </Link>

                        <Link
                          to={`/autor/articulos/${art.id}/retroalimentacion`}
                          aria-label={`Ver decisión y evaluaciones de ${art.titulo}`}
                          className="inline-flex min-h-8 items-center whitespace-nowrap rounded-full border border-highlight bg-panel px-3.5 py-1 text-xs font-bold text-brand transition-colors hover:border-brand hover:bg-brand hover:text-brand-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-highlight"
                        >
                          Ver retroalimentación
                        </Link>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
          <div className="border-t border-line bg-soft/40 px-4 py-4 text-xs text-muted sm:px-6">
            <span aria-live="polite">
              {cargando
                ? "Cargando artículos…"
                : error
                  ? "No fue posible consultar los artículos."
                  : `Mostrando ${total} artículos`}
            </span>
          </div>
        </section>
        <DetalleArticuloModal
          key={idDetalle ?? "sin-detalle"}
          idArticulo={idDetalle}
          alCerrar={cerrarDetalle}
        />{" "}
        {articuloParaDeshabilitar && (
          <div
            className="fixed inset-0 z-[60] flex items-center justify-center bg-black/50 p-4"
            onMouseDown={(evento) => {
              if (evento.target === evento.currentTarget) {
                cerrarDeshabilitacion();
              }
            }}
          >
            <section
              role="dialog"
              aria-modal="true"
              aria-labelledby="titulo-deshabilitar-articulo"
              className="w-full max-w-xl rounded-xl bg-panel p-6 shadow-2xl"
            >
              <div className="flex items-start justify-between gap-4">
                <div>
                  <p className="text-xs font-bold uppercase tracking-widest text-brand">
                    Acción del comité
                  </p>
                  <h2
                    id="titulo-deshabilitar-articulo"
                    className="mt-2 text-xl font-bold text-fg"
                  >
                    Deshabilitar artículo
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={cerrarDeshabilitacion}
                  disabled={cargandoDeshabilitacion}
                  aria-label="Cerrar"
                  className="rounded-md px-2 py-1 text-xl leading-none text-muted transition-colors hover:bg-soft hover:text-fg disabled:cursor-not-allowed"
                >
                  ×
                </button>
              </div>

              <p className="mt-4 text-sm font-semibold text-fg">
                {articuloParaDeshabilitar.titulo}
              </p>
              {cargandoDeshabilitacion ? (
                <p role="status" className="mt-4 text-sm text-muted">
                  Consultando si el artículo puede deshabilitarse…
                </p>
              ) : errorDeshabilitacion ? (
                <p role="alert" className="mt-4 text-sm text-red-800">
                  {errorDeshabilitacion}
                </p>
              ) : consultaDeshabilitacion?.puede_deshabilitar ? (
                <>
                  <div className="mt-4 rounded-lg border border-red-300 bg-red-50 p-4 text-sm text-red-950">
                    <p className="font-bold">Acción irreversible</p>
                    <p className="mt-1">
                      {consultaDeshabilitacion.advertencia}
                    </p>
                  </div>
                  <p className="mt-3 text-sm text-muted">
                    El historial del artículo se conservará. Confirma solo si
                    deseas continuar.
                  </p>
                </>
              ) : (
                <p role="alert" className="mt-4 text-sm text-red-800">
                  {consultaDeshabilitacion?.mensaje ??
                    "No es posible deshabilitar este artículo."}
                </p>
              )}

              {resultadoDeshabilitacion && (
                <p
                  role="status"
                  className="mt-4 rounded-lg border border-emerald-300 bg-emerald-50 p-3 text-sm font-semibold text-emerald-950"
                >
                  {resultadoDeshabilitacion}
                </p>
              )}

              <div className="mt-6 flex justify-end">
                <div className="flex flex-wrap justify-end gap-3">
                  <button
                    type="button"
                    onClick={cerrarDeshabilitacion}
                    disabled={
                      cargandoDeshabilitacion || procesandoDeshabilitacion
                    }
                    className="inline-flex min-h-10 items-center rounded-full border border-line bg-panel px-5 text-sm font-semibold text-fg transition-colors hover:bg-soft disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    {resultadoDeshabilitacion ? "Cerrar" : "Cancelar"}
                  </button>
                  {!resultadoDeshabilitacion && (
                    <button
                      type="button"
                      onClick={confirmarDeshabilitacion}
                      disabled={
                        cargandoDeshabilitacion ||
                        procesandoDeshabilitacion ||
                        !consultaDeshabilitacion?.puede_deshabilitar
                      }
                      className="inline-flex min-h-10 items-center rounded-full border border-red-800 bg-red-800 px-5 text-sm font-bold text-white transition-colors hover:bg-red-950 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      {procesandoDeshabilitacion
                        ? "Deshabilitando…"
                        : "Sí, deshabilitar artículo"}
                    </button>
                  )}
                </div>
              </div>
            </section>
          </div>
        )}
      </main>
    </div>
  );
}

export default ListadoArticulos;
