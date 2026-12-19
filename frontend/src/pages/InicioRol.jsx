import { useEffect, useState } from "react";
import { useAutenticacion } from "../autenticacion/useAutenticacion";
import { ROLES_DISPONIBLES, RUTA_ELEGIR_ROL } from "../autenticacion/roles";
import { Link, useNavigate } from "react-router-dom";
import { Marca } from "../components/Marca";
import { obtenerConferenciasConfigurables } from "../autenticacion/solicitudes";
import { consultarIndicadoresConferencia } from "../dashboard/solicitudesIndicadores";

// Pantalla de inicio de cada rol.
export function InicioRol({ rol }) {
  const navegar = useNavigate();
  const { sesion, cerrarSesion } = useAutenticacion();
  const informacion = ROLES_DISPONIBLES[rol];
  const variosRoles = sesion.roles.length > 1;

  const esDashboardAdministrativo = ["ADMIN", "COMITE"].includes(rol);

  const [
    resultadoConferenciasDashboard,
    establecerResultadoConferenciasDashboard,
  ] = useState(null);
  const [idConferenciaDashboard, establecerIdConferenciaDashboard] =
    useState("");
  const [
    resultadoIndicadoresDashboard,
    establecerResultadoIndicadoresDashboard,
  ] = useState(null);

  const tokenDashboard = sesion?.tokenAcceso;

  const respuestaConferenciasActuales =
    resultadoConferenciasDashboard?.token === tokenDashboard
      ? resultadoConferenciasDashboard
      : null;

  const conferenciasDashboard =
    respuestaConferenciasActuales?.conferencias ?? [];

  const cargandoConferenciasDashboard =
    esDashboardAdministrativo && !respuestaConferenciasActuales;

  const conferenciaSeleccionadaDisponible = conferenciasDashboard.some(
    (conferencia) =>
      String(conferencia.id_conferencia) === String(idConferenciaDashboard),
  );

  const respuestaIndicadoresActuales =
    resultadoIndicadoresDashboard?.token === tokenDashboard &&
    resultadoIndicadoresDashboard?.rolActivo === rol &&
    String(resultadoIndicadoresDashboard?.idConferencia) ===
      String(idConferenciaDashboard)
      ? resultadoIndicadoresDashboard
      : null;

  const datosIndicadoresDashboard = respuestaIndicadoresActuales?.datos ?? null;

  const cargandoIndicadoresDashboard =
    esDashboardAdministrativo &&
    conferenciaSeleccionadaDisponible &&
    !respuestaIndicadoresActuales;

  const errorDashboard =
    respuestaIndicadoresActuales?.error ??
    respuestaConferenciasActuales?.error ??
    "";

  const [barraAbierta, establecerBarraAbierta] = useState(
    () => window.innerWidth >= 1024,
  );
  useEffect(() => {
    function cerrarConEscape(evento) {
      if (evento.key === "Escape") {
        establecerBarraAbierta(false);
      }
    }

    document.addEventListener("keydown", cerrarConEscape);

    return () => {
      document.removeEventListener("keydown", cerrarConEscape);
    };
  }, []);

  useEffect(() => {
    if (!esDashboardAdministrativo) return undefined;

    let activo = true;

    obtenerConferenciasConfigurables(tokenDashboard)
      .then((conferencias) => {
        if (!activo) return;

        establecerResultadoConferenciasDashboard({
          token: tokenDashboard,
          conferencias,
          error: "",
        });

        establecerIdConferenciaDashboard((actual) => {
          const actualSigueDisponible = conferencias.some(
            (conferencia) =>
              String(conferencia.id_conferencia) === String(actual),
          );

          return actualSigueDisponible
            ? actual
            : String(conferencias[0]?.id_conferencia ?? "");
        });
      })
      .catch((error) => {
        if (!activo) return;

        establecerResultadoConferenciasDashboard({
          token: tokenDashboard,
          conferencias: [],
          error:
            error instanceof Error
              ? error.message
              : "No fue posible cargar las conferencias activas.",
        });
      });

    return () => {
      activo = false;
    };
  }, [esDashboardAdministrativo, tokenDashboard]);

  useEffect(() => {
    if (
      !esDashboardAdministrativo ||
      !idConferenciaDashboard ||
      !conferenciaSeleccionadaDisponible
    ) {
      return undefined;
    }

    let activo = true;

    consultarIndicadoresConferencia({
      token: tokenDashboard,
      rolActivo: rol,
      idConferencia: idConferenciaDashboard,
    })
      .then((datos) => {
        if (!activo) return;

        establecerResultadoIndicadoresDashboard({
          token: tokenDashboard,
          rolActivo: rol,
          idConferencia: String(idConferenciaDashboard),
          datos,
          error: "",
        });
      })
      .catch((error) => {
        if (!activo) return;

        establecerResultadoIndicadoresDashboard({
          token: tokenDashboard,
          rolActivo: rol,
          idConferencia: String(idConferenciaDashboard),
          datos: null,
          error:
            error instanceof Error
              ? error.message
              : "No fue posible consultar los indicadores.",
        });
      });

    return () => {
      activo = false;
    };
  }, [
    esDashboardAdministrativo,
    idConferenciaDashboard,
    conferenciaSeleccionadaDisponible,
    rol,
    tokenDashboard,
  ]);

  const opcionesAutor = [
    {
      texto: "Registrar un artículo",
      ruta: "/autor/articulos/nuevo",
    },
    {
      texto: "Mis artículos",
      ruta: "/autor/articulos",
    },
    { texto: "Agenda general", ruta: "/agenda" },
  ];

  const opcionesAdministracion = [
    {
      texto: "Consultar artículos",
      ruta: "/gestion/articulos",
    },
    {
      texto: "Consultar usuarios",
      ruta: "/gestion/usuarios",
    },
    {
      texto: "Crear usuario",
      ruta: "/gestion/usuarios/nuevo",
    },
    {
      texto: "Configurar fechas y líneas temáticas",
      ruta: "/configuracion-conferencia",
    },
    {
      texto: "Configurar agenda del evento",
      ruta: "/gestion/agenda",
    },
    { texto: "Agenda general", ruta: "/agenda" },
  ];

  // SDGC-212 solo el comité evalúa artículos --> el administrador no
  const opcionesComite = [
    {
      texto: "Mis evaluaciones",
      ruta: "/comite/evaluaciones",
    },
    ...opcionesAdministracion,
  ];

  const opciones =
    rol === "AUTOR"
      ? opcionesAutor
      : rol === "COMITE"
        ? opcionesComite
        : opcionesAdministracion;

  const tarjetasDashboardAutor = [
    "Mis artículos",
    "Artículos en revisión",
    "Próximas fechas",
  ];

  const datosDisponibles = Boolean(datosIndicadoresDashboard);
  const datosUsuarios = datosIndicadoresDashboard?.usuarios;
  const datosParticipacion = datosIndicadoresDashboard?.participacion;
  const datosArticulos = datosIndicadoresDashboard?.articulos;
  const datosRevision = datosIndicadoresDashboard?.revision;

  const contarRol = (nombreRol) =>
    datosUsuarios?.por_rol?.find((fila) => fila.rol === nombreRol)?.total ?? 0;

  const totalArticulos = datosArticulos?.total_articulos ?? 0;
  const estadosListosParaPresentar = [
    "CON AVAL PARA PRESENTACIÓN",
    "CON AVAL PARA PUBLICACIÓN",
  ];

  const articulosListos = (datosArticulos?.por_estado ?? [])
    .filter((fila) =>
      estadosListosParaPresentar.includes(
        fila.estado_articulo?.trim().toUpperCase(),
      ),
    )
    .reduce((total, fila) => total + fila.total, 0);

  const porcentajeListos =
    totalArticulos > 0
      ? Number(((articulosListos / totalArticulos) * 100).toFixed(1))
      : 0;

  const formatearCantidad = (cantidad) =>
    Number(cantidad ?? 0).toLocaleString("es-CO");

  const descripcionSinDatos = errorDashboard
    ? "No se pudieron consultar los datos"
    : idConferenciaDashboard
      ? "No hay datos disponibles para esta conferencia"
      : "Selecciona una conferencia activa";

  const indicadoresDashboard = [
    {
      titulo: "Usuarios registrados",
      valor: datosDisponibles
        ? formatearCantidad(datosUsuarios?.total_habilitados)
        : "—",
      descripcion: datosDisponibles
        ? `${formatearCantidad(contarRol("ADMIN"))} administradores · ${formatearCantidad(contarRol("COMITE"))} comité · ${formatearCantidad(contarRol("AUTOR"))} autores`
        : descripcionSinDatos,
    },
    {
      titulo: "Artículos postulados",
      valor: datosDisponibles ? formatearCantidad(totalArticulos) : "—",
      descripcion: datosDisponibles
        ? `De ${formatearCantidad(datosParticipacion?.autores)} autores`
        : descripcionSinDatos,
    },
    {
      titulo: "Revisiones pendientes",
      valor: datosDisponibles
        ? formatearCantidad(datosRevision?.pendientes)
        : "—",
      descripcion: datosDisponibles
        ? `${formatearCantidad(datosRevision?.pendientes_por_aceptar)} por aceptar · ${formatearCantidad(datosRevision?.aceptadas_sin_evaluar)} aceptadas sin evaluar`
        : descripcionSinDatos,
    },
    {
      titulo: "Avance de las evaluaciones",
      valor: datosDisponibles
        ? `${formatearCantidad(datosRevision?.avance_porcentaje)}%`
        : "—",
      descripcion: datosDisponibles
        ? `${formatearCantidad(datosRevision?.completadas)} de ${formatearCantidad(datosRevision?.asignaciones_total)} asignaciones completadas`
        : descripcionSinDatos,
    },
    {
      titulo: "Listos para presentar",
      valor: datosDisponibles ? formatearCantidad(articulosListos) : "—",
      descripcion: datosDisponibles
        ? `${formatearCantidad(porcentajeListos)}% de los artículos`
        : descripcionSinDatos,
    },
  ];

  const cargandoDashboard =
    cargandoConferenciasDashboard || cargandoIndicadoresDashboard;

  const estadoCargaDashboard = errorDashboard
    ? "No se pudieron cargar los datos"
    : cargandoDashboard
      ? "Consultando datos..."
      : datosDisponibles
        ? "Datos actualizados desde el sistema"
        : "Esperando una conferencia";

  const graficosDashboard = [
    "Artículos por estado",
    "Artículos por línea temática",
    "Recomendaciones de los evaluadores",
    "Estado de la revisión",
  ];
  return (
    <div className="flex min-h-dvh overflow-x-hidden bg-page font-sans text-fg">
      {barraAbierta && (
        <button
          type="button"
          aria-label="Cerrar barra lateral"
          onClick={() => establecerBarraAbierta(false)}
          className="fixed inset-0 z-40 bg-[#02111B]/30 lg:hidden"
        />
      )}

      {barraAbierta && (
        <aside className="fixed inset-y-0 left-0 z-50 w-[82vw] max-w-72 border-r border-line bg-panel shadow-xl lg:sticky lg:top-0 lg:h-dvh lg:w-72 lg:max-w-none lg:shadow-none">
          <div className="flex h-full flex-col">
            <div className="flex min-h-20 items-center justify-between border-b border-line px-5">
              <Marca compacta />
              <button
                type="button"
                onClick={() => establecerBarraAbierta(false)}
                aria-label="Cerrar barra lateral"
                className="inline-flex h-10 w-10 items-center justify-center rounded-lg text-muted transition hover:bg-soft hover:text-fg lg:hidden"
              >
                <svg
                  aria-hidden="true"
                  viewBox="0 0 24 24"
                  fill="none"
                  className="h-5 w-5"
                >
                  <path
                    d="M6 6l12 12M18 6 6 18"
                    stroke="currentColor"
                    strokeWidth="1.7"
                    strokeLinecap="round"
                  />
                </svg>
              </button>
            </div>

            <nav
              aria-label="Navegación principal"
              className="flex-1 space-y-1.5 overflow-y-auto px-3 py-5"
            >
              {opciones.map((opcion) => (
                <Link
                  key={opcion.ruta}
                  to={opcion.ruta}
                  onClick={() => {
                    if (window.innerWidth < 1024) {
                      establecerBarraAbierta(false);
                    }
                  }}
                  className="flex min-h-11 items-center rounded-xl px-4 text-sm font-semibold text-fg transition-colors hover:bg-[#E6E49F]/35 hover:text-brand"
                >
                  {opcion.texto}
                </Link>
              ))}
            </nav>
          </div>
        </aside>
      )}

      <div className="min-w-0 flex-1">
        <header className="border-b border-line bg-panel">
          <div className="flex min-h-20 flex-col items-stretch justify-center gap-3 px-3 py-3 sm:flex-row sm:items-center sm:justify-between sm:px-8">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                onClick={() => establecerBarraAbierta((abierta) => !abierta)}
                aria-label={
                  barraAbierta ? "Cerrar barra lateral" : "Abrir barra lateral"
                }
                aria-expanded={barraAbierta}
                className="group inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-fg transition-colors hover:bg-[#E6E49F]/35 hover:text-brand focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-highlight/40"
              >
                {barraAbierta ? (
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 24 24"
                    fill="none"
                    className="h-5 w-5 transition-transform group-hover:scale-105"
                  >
                    <path
                      d="M5 5l14 14M19 5 5 19"
                      stroke="currentColor"
                      strokeWidth="1.8"
                      strokeLinecap="round"
                    />
                  </svg>
                ) : (
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 24 24"
                    fill="none"
                    className="h-5 w-5"
                  >
                    <path
                      d="M4 6h16M4 12h16M4 18h16"
                      stroke="currentColor"
                      strokeWidth="1.7"
                      strokeLinecap="round"
                    />
                  </svg>
                )}
              </button>

              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-fg">
                  {sesion.usuario.nombre}
                </p>
                <p className="text-xs text-muted">{informacion.nombre}</p>
              </div>
            </div>

            <div className="flex w-full items-center justify-end gap-2 text-xs sm:w-auto sm:gap-4 sm:text-sm">
              {variosRoles && (
                <button
                  type="button"
                  onClick={() => navegar(RUTA_ELEGIR_ROL)}
                  className="font-semibold underline underline-offset-4 transition-colors hover:text-highlight"
                >
                  Cambiar de rol
                </button>
              )}
              <button
                type="button"
                onClick={cerrarSesion}
                className="rounded-full border border-line px-4 py-2 font-bold transition hover:border-highlight hover:bg-[#E6E49F]/35"
              >
                Cerrar sesión
              </button>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8 lg:px-12 lg:py-10">
          <section className="flex flex-col justify-between gap-4 rounded-2xl border border-line bg-panel p-6 shadow-xs sm:flex-row sm:items-center">
            <div>
              <p className="text-xs font-bold uppercase tracking-widest text-brand">
                {informacion.nombre}
              </p>
              <h1 className="mt-1 text-2xl font-bold tracking-tight text-brand sm:text-3xl">
                Panel de {informacion.nombre.toLowerCase()}
              </h1>
              <span className="mt-2.5 block h-1.5 w-14 rounded-full bg-highlight" />
              <p className="mt-2.5 max-w-2xl text-sm leading-6 text-muted">
                {informacion.descripcion}
              </p>
            </div>

            <Link
              to="/perfil/editar"
              className="inline-flex min-h-11 shrink-0 items-center justify-center rounded-full border border-brand px-5 text-sm font-semibold text-brand transition hover:bg-soft"
            >
              Actualizar mis datos
            </Link>
          </section>

          <section aria-labelledby="titulo-resumen" className="mt-8">
            <div className="flex flex-col gap-4 border-b border-line pb-5 sm:flex-row sm:items-end sm:justify-between">
              <div>
                <h2 id="titulo-resumen" className="text-xl font-bold text-fg">
                  {rol === "AUTOR" ? "Resumen" : "Indicadores generales"}
                </h2>
                {rol !== "AUTOR" && (
                  <p className="mt-1 flex items-center gap-2 text-xs text-muted">
                    <span className="inline-block h-2 w-2 rounded-full bg-emerald-500" />
                    {estadoCargaDashboard}
                  </p>
                )}
              </div>

              <div className="w-full sm:w-80">
                <label
                  htmlFor="conferencia-dashboard"
                  className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-muted"
                >
                  Conferencia activa
                </label>
                <select
                  id="conferencia-dashboard"
                  value={idConferenciaDashboard}
                  onChange={(evento) =>
                    establecerIdConferenciaDashboard(evento.target.value)
                  }
                  disabled={
                    cargandoConferenciasDashboard ||
                    conferenciasDashboard.length === 0
                  }
                  className="min-h-11 w-full rounded-xl border border-line bg-panel px-3.5 text-sm font-medium text-fg shadow-xs transition focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
                >
                  <option value="">Selecciona una conferencia</option>
                  {conferenciasDashboard.map((conferencia) => (
                    <option
                      key={conferencia.id_conferencia}
                      value={String(conferencia.id_conferencia)}
                    >
                      {conferencia.nombre} · {conferencia.edicion}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {errorDashboard && (
              <p
                role="alert"
                className="mt-4 rounded-xl border border-red-300 bg-red-50/60 p-3.5 text-sm text-red-700"
              >
                {errorDashboard}
              </p>
            )}

            {!cargandoConferenciasDashboard &&
              conferenciasDashboard.length === 0 &&
              !errorDashboard && (
                <p role="status" className="mt-4 text-sm text-muted">
                  No hay conferencias activas para consultar.
                </p>
              )}

            {rol === "AUTOR" ? (
              <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {tarjetasDashboardAutor.map((titulo) => (
                  <article
                    key={titulo}
                    aria-label={titulo}
                    className="flex min-h-36 flex-col justify-between rounded-xl border border-line bg-panel p-5 shadow-xs"
                  >
                    <p className="text-xs font-bold uppercase tracking-wider text-muted">
                      {titulo}
                    </p>
                    <div className="my-4 h-8 w-16 animate-pulse rounded-md bg-soft" />
                    <p className="text-xs text-muted">Indicador pendiente</p>
                  </article>
                ))}
              </div>
            ) : (
              <>
                <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
                  {indicadoresDashboard.map((indicador, indice) => {
                    const valorTexto = String(indicador.valor ?? "").trim();
                    const esPlaceholder =
                      valorTexto === "" ||
                      valorTexto === "—" ||
                      valorTexto === "-" ||
                      valorTexto === "..." ||
                      /^_+$/.test(valorTexto);

                    return (
                      <article
                        key={indicador.titulo}
                        aria-label={indicador.titulo}
                        className="group relative flex flex-col justify-between overflow-hidden rounded-xl border border-line bg-panel p-5 shadow-xs transition-all hover:-translate-y-0.5 hover:border-brand/40 hover:shadow-md"
                      >
                        <span
                          aria-hidden="true"
                          className={`absolute inset-x-0 top-0 h-1 ${
                            indice === 0 ? "bg-brand" : "bg-highlight/70"
                          }`}
                        />

                        <div>
                          <h3 className="text-[11px] font-bold uppercase tracking-wider text-muted">
                            {indicador.titulo}
                          </h3>

                          {esPlaceholder ? (
                            <div
                              aria-label="Cargando indicador"
                              className="mt-4 h-9 w-20 animate-pulse rounded-lg bg-soft"
                            />
                          ) : (
                            <p className="mt-3 text-4xl font-extrabold tracking-tight tabular-nums text-fg">
                              {indicador.valor}
                            </p>
                          )}
                        </div>

                        <p className="mt-4 border-t border-line/60 pt-3 text-xs leading-relaxed text-muted">
                          {esPlaceholder ? (
                            <span className="inline-block h-3.5 w-32 animate-pulse rounded bg-soft" />
                          ) : (
                            indicador.descripcion
                          )}
                        </p>
                      </article>
                    );
                  })}
                </div>

                <section
                  aria-labelledby="titulo-graficos-dashboard"
                  className="mt-10"
                >
                  <div className="mb-4">
                    <h2
                      id="titulo-graficos-dashboard"
                      className="text-lg font-bold text-fg"
                    >
                      Gráficos del estado de la conferencia
                    </h2>
                    <p className="text-xs text-muted">
                      Distribución de postulaciones, líneas temáticas y avance
                      de revisión
                    </p>
                  </div>

                  <div className="grid gap-5 lg:grid-cols-2">
                    {graficosDashboard.map((grafico, indice) => {
                      const titulo =
                        typeof grafico === "string" ? grafico : grafico.titulo;
                      const subtitulo =
                        typeof grafico === "string" ? null : grafico.subtitulo;

                      return (
                        <article
                          key={titulo}
                          aria-labelledby={`titulo-grafico-dashboard-${indice}`}
                          className="flex flex-col rounded-xl border border-line bg-panel p-6 shadow-xs"
                        >
                          <div className="mb-4 flex items-start justify-between gap-2">
                            <div>
                              <h3
                                id={`titulo-grafico-dashboard-${indice}`}
                                className="text-base font-bold text-fg"
                              >
                                {titulo}
                              </h3>
                              {subtitulo && (
                                <p className="mt-0.5 text-xs text-muted">
                                  {subtitulo}
                                </p>
                              )}
                            </div>
                            <span className="shrink-0 rounded-full bg-soft px-2.5 py-1 text-[11px] font-semibold text-muted">
                              En tiempo real
                            </span>
                          </div>

                          <div
                            role="status"
                            className="flex min-h-60 flex-1 flex-col items-center justify-center rounded-lg border border-dashed border-line bg-page/60 p-6 text-center text-xs text-muted"
                          >
                            <span>
                              Espacio reservado. El gráfico ApexCharts se
                              integrará en SDGC-343.
                            </span>
                          </div>
                        </article>
                      );
                    })}
                  </div>
                </section>
              </>
            )}
          </section>
        </main>
      </div>
    </div>
  );
}
