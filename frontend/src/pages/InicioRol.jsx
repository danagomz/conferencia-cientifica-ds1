import { useEffect, useState } from "react";
import { useAutenticacion } from "../autenticacion/useAutenticacion";
import { ROLES_DISPONIBLES, RUTA_ELEGIR_ROL } from "../autenticacion/roles";
import { Link, useNavigate } from "react-router-dom";
import { Marca } from "../components/Marca";
import { obtenerConferenciasConfigurables } from "../autenticacion/solicitudes";
import { consultarIndicadoresConferencia } from "../dashboard/solicitudesIndicadores";
import Chart from "react-apexcharts";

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

  // SDGC-333: Cinco tarjetas superiores (número grande + texto de apoyo)
  const indicadoresDashboard = [
    {
      titulo: "Usuarios registrados",
      valor: datosDisponibles
        ? formatearCantidad(datosUsuarios?.total_habilitados)
        : "—",
      descripcion: datosDisponibles
        ? `${formatearCantidad(contarRol("ADMIN"))} administradores · ${formatearCantidad(contarRol("COMITE"))} comité · ${formatearCantidad(contarRol("AUTOR"))} autores`
        : descripcionSinDatos,
      colorValor: "text-fg",
      barra: "bg-[#02111B]",
    },
    {
      titulo: "Artículos postulados",
      valor: datosDisponibles ? formatearCantidad(totalArticulos) : "—",
      descripcion: datosDisponibles
        ? `De ${formatearCantidad(datosParticipacion?.autores)} autores`
        : descripcionSinDatos,
      colorValor: "text-fg",
      barra: "bg-[#465B65]",
    },
    {
      titulo: "Revisiones pendientes",
      valor: datosDisponibles
        ? formatearCantidad(datosRevision?.pendientes)
        : "—",
      descripcion: datosDisponibles
        ? `${formatearCantidad(datosRevision?.pendientes_por_aceptar)} por aceptar · ${formatearCantidad(datosRevision?.aceptadas_sin_evaluar)} aceptadas sin evaluar`
        : descripcionSinDatos,
      colorValor: "text-[#B9382C]",
      barra: "bg-[#B9382C]",
    },
    {
      titulo: "Avance de las evaluaciones",
      valor: datosDisponibles
        ? `${formatearCantidad(datosRevision?.avance_porcentaje)}%`
        : "—",
      descripcion: datosDisponibles
        ? `${formatearCantidad(datosRevision?.completadas)} de ${formatearCantidad(datosRevision?.asignaciones_total)} asignaciones completadas`
        : descripcionSinDatos,
      colorValor: "text-[#2E6F40]",
      barra: "bg-[#2E6F40]",
    },
    {
      titulo: "Listos para presentar",
      valor: datosDisponibles ? formatearCantidad(articulosListos) : "—",
      descripcion: datosDisponibles
        ? `${formatearCantidad(porcentajeListos)}% de los artículos`
        : descripcionSinDatos,
      colorValor: "text-fg",
      barra: "bg-[#A88716]",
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

  const colorEstadoCarga = errorDashboard
    ? "bg-[#B9382C]"
    : cargandoDashboard
      ? "animate-pulse bg-[#A88716]"
      : datosDisponibles
        ? "bg-[#2E6F40]"
        : "bg-[#465B65]";

  const filasPorEstado = datosArticulos?.por_estado ?? [];
  const estadosEnOrden = [
    "REGISTRADO",
    "ACEPTADO",
    "RECHAZADO",
    "CON AVAL PARA PRESENTACIÓN",
    "CON AVAL PARA PUBLICACIÓN",
  ];

  const estadosAdicionales = [
    ...new Set(
      filasPorEstado
        .map((fila) => fila.estado_articulo?.trim())
        .filter(
          (estado) => estado && !estadosEnOrden.includes(estado.toUpperCase()),
        ),
    ),
  ];

  const estadosGraficados = [...estadosEnOrden, ...estadosAdicionales];

  const etiquetasEstado = {
    REGISTRADO: "Registrado",
    ACEPTADO: "Aceptado",
    RECHAZADO: "Rechazado",
    "CON AVAL PARA PRESENTACIÓN": "Con aval presentación",
    "CON AVAL PARA PUBLICACIÓN": "Con aval publicación",
  };

  const coloresPorEstado = {
    REGISTRADO: "#405762",
    ACEPTADO: "#2E6F40",
    RECHAZADO: "#B9382C",
    "CON AVAL PARA PRESENTACIÓN": "#02111B",
    "CON AVAL PARA PUBLICACIÓN": "#263B45",
  };

  const filasPorLinea = [...(datosArticulos?.por_linea ?? [])].sort(
    (a, b) => b.total - a.total,
  );

  const conteoEstado = (estado) =>
    filasPorEstado.find(
      (fila) =>
        fila.estado_articulo?.trim().toUpperCase() === estado.toUpperCase(),
    )?.total ?? 0;

  // ---------- Cálculo correcto de ejes (SIEMPRE empiezan en 0 y sin negativos) ----------
  const calcularEjePositivo = (valores) => {
    const maxReal = Math.max(...valores.map((v) => Number(v) || 0), 0);

    if (maxReal <= 0) {
      return { min: 0, max: 4, tickAmount: 4, step: 1 };
    }

    // Si el máximo es pequeño (1, 2, 3), fijamos escala limpia de enteros
    if (maxReal <= 4) {
      return { min: 0, max: 4, tickAmount: 4, step: 1 };
    }

    // Si es mayor, redondeamos hacia arriba a un múltiplo limpio
    const paso = Math.max(1, Math.ceil(maxReal / 4));
    const maxLimpio = paso * 4;
    return { min: 0, max: maxLimpio, tickAmount: 4, step: paso };
  };

  const partirEtiqueta = (texto) => {
    const limpio = String(texto ?? "").trim();
    if (limpio.length <= 22) return limpio;
    const palabras = limpio.split(" ");
    if (palabras.length === 1) return limpio;
    const mitad = Math.ceil(palabras.length / 2);
    return [
      palabras.slice(0, mitad).join(" "),
      palabras.slice(mitad).join(" "),
    ];
  };

  const decisionesRevision = datosRevision?.decisiones ?? {};
  const pendientesPorAceptar = datosRevision?.pendientes_por_aceptar ?? 0;
  const aceptadasSinEvaluar = datosRevision?.aceptadas_sin_evaluar ?? 0;
  const evaluacionesCompletadas = datosRevision?.completadas ?? 0;
  const totalAsignaciones = datosRevision?.asignaciones_total ?? 0;

  const seriesEstado = estadosGraficados.map(conteoEstado);
  const seriesLinea = filasPorLinea.map((fila) => fila.total);
  const seriesDecisiones = [
    decisionesRevision.aceptar ?? 0,
    decisionesRevision.rechazar ?? 0,
  ];

  const ejeEstado = calcularEjePositivo(seriesEstado);
  const ejeLinea = calcularEjePositivo(seriesLinea);
  const ejeDecisiones = calcularEjePositivo(seriesDecisiones);

  const opcionesBarras = {
    chart: {
      type: "bar",
      toolbar: { show: false },
      fontFamily: "inherit",
      animations: { enabled: true, speed: 400 },
      parentHeightOffset: 0,
    },
    plotOptions: {
      bar: {
        horizontal: true,
        borderRadius: 6,
        borderRadiusApplication: "end",
        barHeight: "52%",
        dataLabels: { position: "top" },
      },
    },
    dataLabels: {
      enabled: true,
      offsetX: 18,
      textAnchor: "start",
      style: {
        fontSize: "13px",
        fontWeight: 700,
        colors: ["#02111B"],
      },
      formatter: (valor) => (valor > 0 ? formatearCantidad(valor) : ""),
    },
    grid: {
      borderColor: "#DCE4E8",
      strokeDashArray: 4,
      xaxis: { lines: { show: true } },
      yaxis: { lines: { show: false } },
      padding: { top: 0, right: 32, bottom: 0, left: 6 },
    },
    xaxis: {
      axisBorder: { show: false },
      axisTicks: { show: false },
      labels: {
        style: { colors: "#344750", fontSize: "13px" },
        formatter: (valor) =>
          Number.isInteger(valor) ? formatearCantidad(valor) : "",
      },
    },
    yaxis: {
      labels: {
        maxWidth: 230,
        minWidth: 120,
        trim: false,
        style: {
          colors: "#102A36",
          fontSize: "13px",
          fontWeight: 600,
        },
      },
    },
    tooltip: { theme: "light" },
    legend: { show: false },
  };

  // SDGC-334: Cuatro gráficos en cuadrícula 2 × 2 con los tipos exactos
  const graficosDashboard = [
    {
      // 1. Barras horizontales en el orden del proceso
      titulo: "Artículos por estado",
      subtitulo: "¿En qué etapa está cada artículo?",
      tipo: "bar",
      series: [{ name: "Artículos", data: seriesEstado }],
      opciones: {
        ...opcionesBarras,
        colors: estadosGraficados.map(
          (estado) => coloresPorEstado[estado.toUpperCase()] ?? "#465B65",
        ),
        plotOptions: {
          ...opcionesBarras.plotOptions,
          bar: {
            ...opcionesBarras.plotOptions.bar,
            distributed: true,
            dataLabels: { position: "top" },
          },
        },
        xaxis: {
          ...opcionesBarras.xaxis,
          min: ejeEstado.min,
          max: ejeEstado.max,
          tickAmount: ejeEstado.tickAmount,
          categories: estadosGraficados.map((estado) =>
            partirEtiqueta(etiquetasEstado[estado.toUpperCase()] ?? estado),
          ),
        },
        tooltip: {
          y: {
            formatter: (valor, { dataPointIndex }) => {
              const estado = estadosGraficados[dataPointIndex];
              const fila = filasPorEstado.find(
                (articulo) =>
                  articulo.estado_articulo?.trim().toUpperCase() ===
                  estado?.toUpperCase(),
              );
              return `${formatearCantidad(valor)} artículos${
                fila ? ` (${fila.porcentaje}%)` : ""
              }`;
            },
          },
        },
      },
      hayDatos: seriesEstado.some((valor) => valor > 0),
      mensajeVacio: "No hay artículos registrados en esta conferencia.",
      altura: 250,
    },
    {
      // 2. Barras horizontales de mayor a menor
      titulo: "Artículos por línea temática",
      subtitulo: "¿Qué líneas reciben más postulaciones?",
      tipo: "bar",
      series: [{ name: "Artículos", data: seriesLinea }],
      opciones: {
        ...opcionesBarras,
        colors: ["#02111B"],
        xaxis: {
          ...opcionesBarras.xaxis,
          min: ejeLinea.min,
          max: ejeLinea.max,
          tickAmount: ejeLinea.tickAmount,
          categories: filasPorLinea.map((fila) =>
            partirEtiqueta(fila["id_linea__nombre"]),
          ),
        },
        tooltip: {
          y: {
            formatter: (valor, { dataPointIndex }) => {
              const fila = filasPorLinea[dataPointIndex];
              return `${formatearCantidad(valor)} artículos${
                fila ? ` (${fila.porcentaje}%)` : ""
              }`;
            },
          },
        },
      },
      hayDatos: seriesLinea.some((valor) => valor > 0),
      mensajeVacio: "No hay artículos por línea temática para mostrar.",
      altura: 250,
    },
    {
      // 3. Dos barras: Aceptar y Rechazar
      titulo: "Recomendaciones de los evaluadores",
      subtitulo: "¿Los evaluadores recomiendan más aceptar o rechazar?",
      tipo: "bar",
      series: [{ name: "Recomendaciones", data: seriesDecisiones }],
      opciones: {
        ...opcionesBarras,
        colors: ["#17613A", "#A92720"],
        plotOptions: {
          ...opcionesBarras.plotOptions,
          bar: {
            ...opcionesBarras.plotOptions.bar,
            distributed: true,
            barHeight: "42%",
            dataLabels: { position: "top" },
          },
        },
        xaxis: {
          ...opcionesBarras.xaxis,
          min: ejeDecisiones.min,
          max: ejeDecisiones.max,
          tickAmount: ejeDecisiones.tickAmount,
          categories: ["Aceptar", "Rechazar"],
        },
        tooltip: {
          y: {
            formatter: (valor) => `${formatearCantidad(valor)} evaluaciones`,
          },
        },
      },
      hayDatos: seriesDecisiones.some((valor) => valor > 0),
      mensajeVacio: "Aún no hay recomendaciones registradas.",
      altura: 250,
    },
    {
      // 4. Barra apilada al 100 % con tres partes
      titulo: "Estado de la revisión",
      subtitulo: "¿Cuánto falta por evaluar?",
      tipo: "bar",
      series: [
        { name: "Por aceptar", data: [pendientesPorAceptar] },
        { name: "Aceptadas sin evaluar", data: [aceptadasSinEvaluar] },
        { name: "Completadas", data: [evaluacionesCompletadas] },
      ],
      opciones: {
        chart: {
          type: "bar",
          stacked: true,
          stackType: "100%",
          toolbar: { show: false },
          fontFamily: "inherit",
          parentHeightOffset: 0,
        },
        plotOptions: {
          bar: { horizontal: true, borderRadius: 6, barHeight: "40%" },
        },
        dataLabels: {
          enabled: true,
          style: {
            fontSize: "13px",
            fontWeight: 700,
            colors: ["#FFFFFF", "#FFFFFF", "#FFFFFF"],
          },
          formatter: (valor) => (valor > 0 ? `${Math.round(valor)}%` : ""),
        },
        colors: ["#8A6B08", "#405B68", "#174B35"],
        grid: {
          borderColor: "#DCE4E8",
          strokeDashArray: 4,
          xaxis: { lines: { show: true } },
          yaxis: { lines: { show: false } },
          padding: { top: 0, right: 16, bottom: 0, left: 6 },
        },
        xaxis: {
          min: 0,
          max: 100,
          tickAmount: 5,
          categories: ["Asignaciones"],
          axisBorder: { show: false },
          axisTicks: { show: false },
          labels: {
            formatter: (valor) => `${Math.round(valor)}%`,
            style: { colors: "#344750", fontSize: "13px" },
          },
        },
        yaxis: {
          labels: {
            maxWidth: 230,
            minWidth: 120,
            trim: false,
            style: {
              colors: "#102A36",
              fontSize: "13px",
              fontWeight: 600,
            },
          },
        },
        tooltip: {
          y: {
            formatter: (valor) => `${formatearCantidad(valor)} asignaciones`,
          },
        },
        legend: {
          position: "bottom",
          horizontalAlign: "left",
          fontSize: "13px",
          fontWeight: 600,
          markers: { size: 6, shape: "circle" },
          itemMargin: { horizontal: 10, vertical: 4 },
          labels: { colors: "#263B45" },
        },
      },
      hayDatos: totalAsignaciones > 0,
      mensajeVacio: "Esta conferencia aún no tiene asignaciones de revisión.",
      altura: 250,
    },
  ];

  const esPlaceholderValor = (valor) => {
    const texto = String(valor ?? "").trim();
    return (
      texto === "" ||
      texto === "—" ||
      texto === "-" ||
      texto === "..." ||
      /^_+$/.test(texto)
    );
  };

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
        <aside className="fixed inset-y-0 left-0 z-50 w-[82vw] max-w-72 border-r border-[#DCE4E8] bg-[#FBFCFC] shadow-2xl shadow-[#02111B]/10 lg:sticky lg:top-0 lg:h-dvh lg:w-72 lg:max-w-none lg:shadow-none">
          <div className="flex h-full flex-col">
            <div className="flex min-h-20 items-center justify-between border-b border-[#D0DADF] px-5">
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
              className="flex-1 space-y-1.5 overflow-y-auto px-3 py-6"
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
                  className="flex min-h-11 items-center rounded-xl border border-transparent px-4 text-sm font-medium text-[#344750] transition-all hover:border-[#C8D4D9] hover:bg-white hover:text-[#02111B] hover:shadow-sm"
                >
                  {opcion.texto}
                </Link>
              ))}
            </nav>
          </div>
        </aside>
      )}

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 border-b border-[#D0DADF]/90 bg-[#FBFCFC]/95 backdrop-blur-xl">
          <div className="flex min-h-[76px] flex-col items-stretch justify-center gap-3 px-4 py-3 sm:flex-row sm:items-center sm:justify-between sm:px-6 md:px-8 lg:px-10">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                onClick={() => establecerBarraAbierta((abierta) => !abierta)}
                aria-label={
                  barraAbierta ? "Cerrar barra lateral" : "Abrir barra lateral"
                }
                aria-expanded={barraAbierta}
                className="group inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-fg transition-colors hover:bg-[#A88716]/35 hover:text-brand focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-highlight/40"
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
                <p className="truncate text-xs text-muted">
                  {informacion.nombre}
                </p>
              </div>
            </div>

            <div className="flex w-full flex-wrap items-center justify-end gap-2 text-xs sm:w-auto sm:flex-nowrap sm:gap-4 sm:text-sm">
              {variosRoles && (
                <button
                  type="button"
                  onClick={() => navegar(RUTA_ELEGIR_ROL)}
                  className="whitespace-nowrap font-semibold underline underline-offset-4 transition-colors hover:text-highlight"
                >
                  Cambiar de rol
                </button>
              )}
              <button
                type="button"
                onClick={cerrarSesion}
                className="whitespace-nowrap rounded-full border border-line px-4 py-2 font-bold transition hover:border-highlight hover:bg-[#A88716]/35"
              >
                Cerrar sesión
              </button>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] px-3 py-5 sm:px-5 sm:py-7 md:px-7 md:py-8 lg:px-10 lg:py-10">
          {/* Cabecera limpia con barra de acento lateral */}
          <section className="relative overflow-hidden rounded-[24px] border border-[#C8D4D9] bg-gradient-to-br from-white via-white to-[#F1F5F5] p-5 shadow-[0_12px_36px_-28px_rgba(2,17,27,0.28)] sm:rounded-[28px] sm:p-7 md:p-8">
            <span
              aria-hidden="true"
              className="absolute inset-y-0 left-0 w-1.5 bg-gradient-to-b from-[#02111B] via-[#315565] to-[#A8B9B9]"
            />
            <div className="flex flex-col justify-between gap-5 pl-2 sm:flex-row sm:items-center">
              <div className="min-w-0">
                <p className="inline-flex items-center gap-2 rounded-full border border-[#C8D4D9] bg-[#F4F7F7] px-3 py-1.5 text-[10px] font-bold uppercase tracking-[0.14em] text-[#344750] sm:px-3.5 sm:tracking-[0.16em]">
                  <span className="h-1.5 w-1.5 rounded-full bg-[#2E6F40]" />
                  {informacion.nombre}
                </p>
                <h1 className="mt-3 text-[23px] font-bold leading-tight tracking-[-0.04em] text-[#102A36] sm:mt-4 sm:text-[30px] md:text-[34px]">
                  Panel de {informacion.nombre.toLowerCase()}
                </h1>
                <p className="mt-2 max-w-2xl text-[13px] leading-6 text-[#43545D] sm:mt-2.5 sm:text-sm">
                  {informacion.descripcion}
                </p>
              </div>

              <Link
                to="/perfil/editar"
                className="inline-flex min-h-11 shrink-0 items-center justify-center self-start rounded-xl border border-[#C9D5DA] bg-white px-5 text-[13px] font-semibold text-[#173542] shadow-sm transition hover:border-[#173542] hover:bg-[#173542] hover:text-white sm:self-auto"
              >
                Actualizar mis datos
              </Link>
            </div>
          </section>

          <section
            aria-labelledby="titulo-resumen"
            aria-busy={cargandoDashboard}
            className="mt-6 sm:mt-8"
          >
            {/* Barra de contexto del dashboard */}
            <div className="flex flex-col gap-4 rounded-[20px] border border-[#C8D4D9] bg-white p-4 shadow-[0_8px_28px_-24px_rgba(2,17,27,0.3)] sm:flex-row sm:items-center sm:justify-between sm:rounded-[22px] sm:p-5 md:p-6">
              <div className="min-w-0">
                <h2
                  id="titulo-resumen"
                  className="text-[17px] font-bold tracking-[-0.025em] text-[#102A36] sm:text-[19px]"
                >
                  {rol === "AUTOR" ? "Resumen" : "Indicadores generales"}
                </h2>
                {rol !== "AUTOR" && (
                  <p
                    aria-live="polite"
                    className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted"
                  >
                    <span
                      className={`inline-block h-2 w-2 shrink-0 rounded-full ${colorEstadoCarga}`}
                    />
                    {estadoCargaDashboard}
                  </p>
                )}
              </div>

              {rol !== "AUTOR" && (
                <div className="w-full sm:w-[340px] md:w-[370px]">
                  <label
                    htmlFor="conferencia-dashboard"
                    className="mb-2 flex items-center justify-between text-[10px] font-bold uppercase tracking-[0.14em] text-[#344750]"
                  >
                    <span>Conferencia activa</span>
                    {conferenciasDashboard.length > 0 && (
                      <span className="rounded-full bg-soft px-2 py-0.5 text-[10px] font-bold text-muted">
                        {conferenciasDashboard.length}{" "}
                        {conferenciasDashboard.length === 1
                          ? "disponible"
                          : "disponibles"}
                      </span>
                    )}
                  </label>
                  <div className="relative">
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
                      className="min-h-12 w-full appearance-none rounded-xl border border-[#B9C8CF] bg-[#F9FBFB] pl-4 pr-9 text-[13px] font-semibold text-[#173542] shadow-sm transition focus:border-[#527482] focus:bg-white focus:outline-none focus:ring-4 focus:ring-[#527482]/10 disabled:cursor-not-allowed disabled:opacity-60"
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
                    <span className="pointer-events-none absolute inset-y-0 right-3 flex items-center text-[10px] text-muted">
                      ▼
                    </span>
                  </div>
                </div>
              )}
            </div>

            {errorDashboard && (
              <div
                role="alert"
                className="mt-4 flex items-start gap-2.5 rounded-xl border border-[#B9382C]/30 bg-[#B9382C]/5 p-3 text-sm text-[#B9382C] sm:p-4"
              >
                <span aria-hidden="true" className="mt-0.5 font-bold">
                  ⚠
                </span>
                <div className="flex-1">
                  <p className="font-bold">
                    No se pudieron cargar los indicadores
                  </p>
                  <p className="mt-0.5 text-[#B9382C]/90">{errorDashboard}</p>
                </div>
              </div>
            )}

            {!cargandoConferenciasDashboard &&
              conferenciasDashboard.length === 0 &&
              !errorDashboard &&
              rol !== "AUTOR" && (
                <p
                  role="status"
                  className="mt-4 rounded-xl border border-dashed border-line bg-panel p-4 text-sm text-muted"
                >
                  No hay conferencias activas para consultar.
                </p>
              )}

            {rol === "AUTOR" ? (
              <div className="mt-5 grid grid-cols-1 gap-3 sm:mt-6 sm:grid-cols-2 sm:gap-4 xl:grid-cols-3">
                {tarjetasDashboardAutor.map((titulo) => (
                  <article
                    key={titulo}
                    aria-label={titulo}
                    className="flex min-h-32 flex-col justify-between rounded-2xl border border-line bg-panel p-4 shadow-xs sm:min-h-36 sm:p-5"
                  >
                    <p className="text-[11px] font-bold uppercase tracking-wider text-muted">
                      {titulo}
                    </p>
                    <div className="my-4 h-8 w-16 animate-pulse rounded-md bg-soft" />
                    <p className="text-xs text-muted">Indicador pendiente</p>
                  </article>
                ))}
              </div>
            ) : (
              <>
                {/* SDGC-333: Cinco tarjetas en una fila (responsive) */}
                <div className="mt-5 grid grid-cols-1 gap-3 sm:mt-6 sm:grid-cols-2 sm:gap-4 lg:grid-cols-3 xl:grid-cols-5">
                  {indicadoresDashboard.map((indicador) => {
                    const esPlaceholder = esPlaceholderValor(indicador.valor);

                    return (
                      <article
                        key={indicador.titulo}
                        aria-label={indicador.titulo}
                        className="group relative flex min-h-[164px] flex-col justify-between overflow-hidden rounded-[20px] border border-[#C8D4D9] bg-white p-4 shadow-[0_8px_26px_-24px_rgba(2,17,27,0.35)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[#B9C9CF] hover:shadow-[0_18px_34px_-25px_rgba(2,17,27,0.35)] sm:min-h-[176px] sm:rounded-[22px] sm:p-5 sm:hover:-translate-y-1"
                      >
                        <span
                          aria-hidden="true"
                          className={`absolute inset-y-5 left-0 w-[3px] rounded-r-full ${indicador.barra}`}
                        />

                        <div>
                          <div className="flex items-start justify-between gap-2">
                            <h3 className="min-h-8 pr-2 text-[10px] font-bold uppercase leading-[1.5] tracking-[0.13em] text-[#344750]">
                              {indicador.titulo}
                            </h3>
                            <span
                              aria-hidden="true"
                              className={`h-2 w-2 shrink-0 rounded-full ${indicador.barra}`}
                            />
                          </div>

                          {esPlaceholder ? (
                            <div
                              aria-label="Cargando indicador"
                              className="mt-3 h-9 w-20 animate-pulse rounded-lg bg-soft sm:h-10 sm:w-24"
                            />
                          ) : (
                            <p
                              className={`mt-3 text-[30px] font-bold leading-none tracking-[-0.055em] tabular-nums sm:text-[36px] md:text-[39px] ${indicador.colorValor}`}
                            >
                              {indicador.valor}
                            </p>
                          )}
                        </div>

                        <p className="mt-4 border-t border-[#D9E1E5] pt-3 text-[11px] leading-[1.6] text-[#344750] sm:mt-5 sm:pt-3.5">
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

                {/* SDGC-334: Cuatro gráficos en cuadrícula 2 × 2 */}
                <section
                  aria-labelledby="titulo-graficos-dashboard"
                  className="mt-8 sm:mt-10 md:mt-12"
                >
                  <div className="mb-5 flex flex-col gap-2 border-b border-[#CCD7DC] pb-4 sm:mb-6">
                    <div>
                      <h2
                        id="titulo-graficos-dashboard"
                        className="text-[17px] font-bold tracking-[-0.025em] text-[#102A36] sm:text-[19px]"
                      >
                        Gráficos del estado de la conferencia
                      </h2>
                      <p className="mt-1 text-[11px] leading-5 text-[#3F515A]">
                        Distribución de postulaciones, líneas temáticas y avance
                        de revisión
                      </p>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-4 sm:gap-5 xl:grid-cols-2">
                    {graficosDashboard.map((grafico) => (
                      <article
                        key={grafico.titulo}
                        className="flex flex-col overflow-hidden rounded-[20px] border border-[#C8D4D9] bg-white shadow-[0_10px_30px_-26px_rgba(2,17,27,0.4)] transition-all duration-200 hover:-translate-y-0.5 hover:shadow-[0_18px_38px_-28px_rgba(2,17,27,0.35)] sm:rounded-[22px]"
                      >
                        <div className="border-b border-[#D2DCE1] bg-[#F8FAFA] px-4 py-3.5 sm:px-5 sm:py-4 md:px-6 md:py-4.5">
                          <h3 className="text-[13px] font-bold tracking-[-0.01em] text-[#173542] sm:text-[14px]">
                            {grafico.titulo}
                          </h3>
                          <p className="mt-1 text-[11px] leading-5 text-[#3F515A]">
                            {grafico.subtitulo}
                          </p>
                        </div>

                        <div className="flex min-h-[14rem] w-full flex-1 flex-col justify-center px-2 py-4 sm:min-h-[15rem] sm:px-4 sm:py-5 md:px-5">
                          {cargandoDashboard ? (
                            <div
                              role="status"
                              aria-label="Consultando datos de la conferencia"
                              className="space-y-3.5 px-2 py-4"
                            >
                              {[80, 60, 45, 70, 50].map((ancho, i) => (
                                <div
                                  key={i}
                                  className="flex items-center gap-3"
                                >
                                  <div className="h-3 w-24 animate-pulse rounded bg-soft" />
                                  <div
                                    className="h-3 animate-pulse rounded bg-soft"
                                    style={{ width: `${ancho}%` }}
                                  />
                                </div>
                              ))}
                            </div>
                          ) : errorDashboard ? (
                            <p
                              role="alert"
                              className="mx-2 rounded-lg border border-[#B9382C]/30 bg-[#B9382C]/5 p-4 text-center text-sm text-[#B9382C]"
                            >
                              {errorDashboard}
                            </p>
                          ) : !datosDisponibles ? (
                            <div
                              role="status"
                              className="mx-2 flex min-h-40 items-center justify-center rounded-xl border border-dashed border-line bg-page/50 p-5 text-center text-sm text-muted sm:min-h-48 sm:p-6"
                            >
                              Selecciona una conferencia para consultar sus
                              gráficos.
                            </div>
                          ) : !grafico.hayDatos ? (
                            <div
                              role="status"
                              className="mx-2 flex min-h-40 items-center justify-center rounded-xl border border-dashed border-line bg-page/50 p-5 text-center text-sm text-muted sm:min-h-48 sm:p-6"
                            >
                              {grafico.mensajeVacio}
                            </div>
                          ) : (
                            <div className="w-full overflow-x-auto">
                              <Chart
                                key={`${idConferenciaDashboard}-${grafico.titulo}`}
                                type={grafico.tipo}
                                options={grafico.opciones}
                                series={grafico.series}
                                height={grafico.altura}
                                width="100%"
                              />
                            </div>
                          )}
                        </div>
                      </article>
                    ))}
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
